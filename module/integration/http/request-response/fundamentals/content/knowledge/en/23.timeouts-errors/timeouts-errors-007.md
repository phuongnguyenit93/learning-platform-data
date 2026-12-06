# Connection Reset, Truncated Data, and Incomplete Responses

An application sends `GET /reports/42`, receives `HTTP/1.1 200 OK`, and begins downloading a PDF file. After 300 KB, the connection resets. The UI already saw **status 200**, yet the file lacks enough bytes to open. In another case, the server sends JSON partway through the `"items"` field and abruptly closes the stream; the client hits a parse error. The underlying cause may be a **transport-layer reset**, a **cancelled stream**, a **gateway timeout**, **unfinished body framing**, or **truncated compressed data**. Not every failure produces a new `500`/`502`/`504` status.

This lesson belongs to the **Timeouts and Errors** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. To fully understand the HTTP request–response journey across URL, method, status code, headers, body, protocol versions, and connections, we will distinguish **TCP FIN and RST**, **TLS disconnects**, **HTTP/1.1 incomplete bodies per `Content-Length`/`chunked`**, **HTTP/2 and HTTP/3 stream resets**, and issues across client, reverse proxy, and backend. Practical sections cover Java HttpClient, JavaScript Fetch, `curl`, Range-based resumption, safe retries, and multi-hop observability.

## 1. HTTP Status and Response Completeness Are Two Separate Axes

A response can **start properly** yet **end improperly**.

| Symptom | HTTP status received? | Complete body received? | Conclusion |
|---|---|---|---|
| DNS/connect/TLS fails before response | No | No | Failure before HTTP response |
| Received `200 OK` and read full body | Yes | Yes, per HTTP framing | Safe to proceed to parse/validate |
| Received `200 OK`, then stream resets | Yes | Usually no | Transport failure after headers |
| Received `200 OK` with `Content-Length: 1000` but only 400 bytes | Yes | No | Truncated response |
| Received `504 Gateway Timeout` with complete error body | Yes | Yes, though an **error body** | Real HTTP error response |
| Received `504` then error body also truncated | Yes | No | Error status **and** transport failure |
| Received `204 No Content` | Yes | No body per semantics | Complete response **needing no body** |
| Received `304 Not Modified` | Yes | No new body | Client/cache uses stored representation |

**Rule:** a `2xx` code does not guarantee the entire representation arrived; a network error after headers does not let the gateway/client **retroactively swap** the received status. Applications should distinguish **`statusReceived`**, **`bodyComplete`**, **`payloadValid`**, and **`businessSucceeded`** instead of recording `success=true` just because status is 200.

### Timeline of a Truncated Response

```text
t=0 ms     Client starts GET /reports/42
t=120 ms   Receives HTTP/1.1 200 OK
           Content-Type: application/pdf
           Content-Length: 1000000
t=160 ms   Receives first 100000 bytes
t=300 ms   Receives another 200000 bytes
t=350 ms   TCP reset / HTTP stream error
           → Only 300000/1000000 bytes received
           → Must not declare the file completely downloaded
```

In this example, the **HTTP status arrived**, yet **700,000 bytes are missing**. A caller checking only `response.statusCode() == 200` will miss the failure unless it reads the full body and verifies completeness.

## 2. Layering: Did the Error Occur at the Connection or Message Layer?

A response pipeline has these layers:

```mermaid
flowchart TD
    A["Client sends HTTP request"] --> B["Transport: TCP or QUIC"]
    B --> C["TLS / HTTPS when applicable"]
    C --> D["HTTP message or stream framing"]
    D --> E["Content coding: gzip/br if present"]
    E --> F["Media type: JSON, PDF, HTML..."]
    F --> G["Application validates data and uses result"]
    B -.-> H["RST / network loss / connection closed"]
    C -.-> I["TLS alert / security session error"]
    D -.-> J["Missing Content-Length / incomplete chunked / stream reset"]
    E -.-> K["Truncated compressed stream or bad checksum"]
    F -.-> L["JSON parse error / invalid file"]
```

**An error at a lower layer can surface as a symptom at a higher layer.** For example, a connection reset truncates JSON, causing the parser to throw `Unexpected end of JSON input`. Fixing only the JSON parser does not fix the reset.

Ask in order:

1. Did **response status and headers** arrive?
2. Did the connection/stream end **normally or via reset**?
3. Did HTTP framing confirm a **complete message body**?
4. If `Content-Encoding` is present, did the compressed data **decompress completely and validly**?
5. Does the representation match the **`Content-Type`, schema, and integrity** the application needs?

Not every application has visibility into raw TCP packets or HTTP/2 frames; use **HTTP libraries, proxy logs, network traces, or test servers** to classify failures.

## 3. How Do TCP FIN and TCP RST Differ?

For HTTP/1.1 and HTTP/2 over TCP, two common ways a connection ends are **FIN** and **RST**:

| TCP signal | Meaning at TCP layer | Proves HTTP response is complete? |
|---|---|---|
| **FIN** | One side signals no more data will be sent on that connection direction in TCP order | **No**; must check HTTP framing |
| **RST** | Connection was reset/aborted at the TCP layer | **No**; data/app state is very likely unfinished |
| **Timeout due to no data** | Client/proxy wait limit expired per policy | **No**, and does not require an RST packet |
| **Mid-path network failure** | Routing, firewall/NAT, packet loss, intermediary box | **No**; can surface as reset or timeout |

**FIN is not inherently an error.** For HTTP/1.1 bodies delimited by closing the connection, a normal EOF marks the end of the message. However, if `Content-Length` requires more bytes or `chunked` lacks its terminating chunk, closing the connection still yields an **incomplete response**.

**RST does not mean the server actively "returned HTTP 500."** It can originate from the endpoint, OS, or an intermediary device; its direct meaning is **connection aborted**, not an HTTP status. APIs report it as `ECONNRESET`, `Connection reset by peer`, `SocketException`, or `IOException` depending on the platform.

### Reset Can Happen Before or After Sending the Request

```text
Client                   Reverse Proxy                    Origin
  │                            │                            │
  │── GET /orders/42 ────────> │ ── GET /orders/42 ────────> │
  │                            │                            │
  │<── 200 + start of body ─── │ <── 200 + part of body ──── │
  │                            │                   [stream error]
  │<── connection/stream cut ─ │                            │
```

The client may not know whether the reset originated on the **proxy → origin** hop or the **proxy → client** hop. Correlate logs using trace/request IDs instead of assuming from a browser `Connection reset` that the origin server sent the RST directly.

### What Is a Broken Pipe Signal?

`Broken pipe` typically occurs **when writing** to a connection whose receiver has already closed or stopped accepting per transport state. For example, the server is sending a response after the client already aborted due to a timeout, causing the server's next write to fail. This can be a **consequence** of the client leaving, not necessarily the root cause of the timeout.

## 4. Connection Close Does Not Always Mean Message Completion

HTTP/1.1 has several ways to determine body length depending on method, status, and framing. Three typical cases:

1. **Explicit length:** `Content-Length` specifies the HTTP content length.
2. **Transfer-Encoding: chunked:** body is framed as a sequence of chunks ending with a zero-size terminating chunk.
3. **Close-delimited response:** in certain HTTP/1.1 responses without other framing, the body ends when the connection closes.

The third mechanism has an **error-detection limitation**: if the server sends half the data and then closes the connection normally, the client **cannot tell** from framing alone how many bytes were supposed to remain. RFC 9112 notes that close-delimited messages cannot clearly distinguish normal completion from mid-stream truncation. Therefore, whenever possible, use explicit framing, formats with built-in integrity checks, checksums/validators, or contract-declared lengths.

### Why Not Always Read "Until EOF" for Every Response?

Suppose:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 11

hello world
```

`hello world` is **11 ASCII bytes**. The HTTP reader must receive all 11 bytes without waiting for the server to close the keep-alive connection before considering the body complete. Waiting unconditionally for EOF can **hang the client on persistent connections**.

Conversely, if 6 bytes arrive and then the connection closes, the body is short despite `200 OK`.

## 5. HTTP/1.1 `Content-Length`: Received Byte Count Must Match

When `Content-Length` is valid and governs message body framing, it expresses the **octet count** of the content per HTTP framing, **not Java String character count**.

Complete response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 11

hello world
```

Truncated response:

```text
Headers:
  HTTP/1.1 200 OK
  Content-Length: 11

Actual body received before connection closed:
  hello

Received: 5 bytes
Expected: 11 bytes
Missing:  6 bytes
```

When 6 bytes are missing, the client must flag an **incomplete response**. A good HTTP library raises an I/O/framing error rather than silently treating `hello` as a valid body.

### `Content-Length` Is Not Always Present

- `HEAD` may carry metadata describing the representation length of the corresponding GET response, **yet a HEAD response carries no body**.
- Statuses like `204 No Content` and `304 Not Modified` follow dedicated rules and **do not require reading a body**.
- If a body is content-coded with gzip, message `Content-Length` describes the **content-encoded byte length** where applicable; decompressed byte length may differ.
- With HTTP/1.1 `Transfer-Encoding: chunked`, **transfer coding** dictates framing; never use `Content-Length` to count raw chunked bytes. The protocol specifies precedence and rejection rules for conflicting framing metadata; never write a custom parser that accepts both arbitrarily.

**Never compute `Content-Length` by counting characters when using UTF-8.** In typical HTTP clients, let the library compute it accurately from body bytes; if crafting raw requests manually, count bytes after encoding.

## 6. HTTP/1.1 `chunked`: Must Have a Terminating Chunk

A `chunked` response can be represented legibly as:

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

On the real wire, chunk framing lines use **CRLF**. The two data chunks are 5 and 6 bytes; chunk `0` marks the end of data, followed by an empty trailer-section or valid trailer fields and a terminating CRLF.

If the server has only sent:

```text
5\r\nhello\r\n
6\r\n wo
[connection reset]
```

then the message **lacks all 6 bytes of the second chunk and lacks the terminating chunk**. You must not treat `hello wo` as a complete body merely because some valid-looking chunks arrived.

### Chunk Boundaries Are Not Application Records

A JSON document can be split mid-string or mid-token. A single `read()` call can also return bytes spanning chunks; network, chunk, frame, and read boundaries **are not implicitly JSON record boundaries**.

When an application streams JSON Lines, SSE, or multipart, it still has to parse **application-format framing** after the HTTP library finishes handling chunked encoding.

### HTTP/1.1 0-Length Chunk Is Not HTTP 204

The `0` chunk at the end of a chunked body marks the end of the message body. `204 No Content` is an **HTTP status** with its own semantics. Both feature the digit 0, but belong to different layers.

## 7. HTTP/2: `RST_STREAM` and `GOAWAY` Differ from HTTP Statuses

HTTP/2 runs multiple concurrent streams on one connection. One stream can be **reset** while the connection remains able to serve other streams.

| HTTP/2 signal | Role | Is it an HTTP status? |
|---|---|---|
| `END_STREAM` on the appropriate final frame | Marks end of message body/stream per protocol semantics | No |
| `RST_STREAM` | Abnormally cancels/terminates a single stream | No |
| `GOAWAY` | Signals the connection will stop accepting new streams per protocol rules | No |
| `:status: 200` | HTTP response status on a stream | **Yes** |
| `:status: 504` | HTTP response status sent by endpoint/gateway | **Yes** |

Example where a stream already sent response headers:

```text
Stream 11:
  HEADERS (:status=200, content-type=application/json)
  DATA    (partial JSON)
  RST_STREAM (cancelled / stream error)

Connection:
  Stream 13 can keep running depending on the cause.
```

The client saw status 200, yet stream 11 **did not complete normally**. Never convert `RST_STREAM` into `HTTP 504` in telemetry if no actual 504 response status arrived.

### `GOAWAY` and Retries

Upon receiving `GOAWAY`, the client checks the stream ID, whether the request was processed, and HTTP/2 / HTTP semantics. In some cases an unprocessed request can be retried, yet you must never blindly retry a side-effecting `POST` just because `GOAWAY` arrived. HTTP libraries may perform safe automatic retries when appropriate metadata is available; observe actual library policy.

### `Content-Length` in HTTP/2

HTTP/2 does not use chunked transfer coding. A `Content-Length` header (if present) must still match the content length per HTTP/2; an inconsistent message may be treated as malformed. Never conclude the body is complete merely because "one DATA frame arrived."

## 8. HTTP/3 and QUIC: Stream Reset, Not TCP RST

HTTP/3 uses QUIC over UDP, so it has no TCP FIN/RST like HTTP/1.1/HTTP/2 over TCP.

- A QUIC stream can **end normally** via the corresponding end-of-stream signal.
- Either peer can send **`RESET_STREAM`** to terminate sending on a stream, or **`STOP_SENDING`** to ask the peer to stop sending.
- A QUIC connection can also close or hit an idle timeout, affecting multiple streams.
- HTTP statuses still live at the HTTP layer, not as QUIC frame/transport error names.

If a client sees an error like `QUIC stream reset`, that **does not prove the gateway returned `504`**. Check whether HTTP/3 response headers had a `:status` and whether the body completed.

**HTTP/3 does not use `Transfer-Encoding: chunked`**. Never apply HTTP/1.1 chunked validators to HTTP/3 frame parsers.

## 9. Improper TLS Closure and Truncated Data

HTTPS over TCP adds a TLS layer. TLS protects confidentiality and integrity for data **that was transmitted**, yet does not by itself guarantee the application received **the entire intended response** if the connection breaks.

Scenarios:

- **Clean TLS close:** protocol close alert arrives, and HTTP body framing indicates whether the message is complete.
- **Unexpected TCP reset or EOF while reading TLS:** library may throw a close/EOF/`SSLException`; this can leave the response body truncated.
- **TLS error alert:** may be a protocol/certificate/record issue, not an HTTP response status.
- **TCP ends mid-TLS-record:** the library cannot decrypt the final incomplete content.

**Do not treat `TLS handshake succeeded` as proof of a complete response.** It only confirms the channel was established under negotiated security properties. You still must verify HTTP framing, content coding, and payload integrity.

### Truncation Attacks and Application Framing

Dropping a connection before finishing content creates a **truncation** risk if an application treats EOF as complete even when more data was expected. TLS and HTTP framing provide detection mechanisms under defined circumstances, yet applications still need **expected length, checksums/validators, record terminators, or transactional formats** when completeness matters for security or business integrity.

For a downloaded file, merely "reading several valid TLS records" does not prove the whole file arrived. If final length is unknown ahead of time, validate against the **data contract**.

## 10. Content Coding: Truncated Gzip May Fail Late

Suppose the server sends compressed JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 512

[512 gzipped bytes of JSON]
```

If only 300/512 bytes arrive, the HTTP message is **missing bytes**. Moreover, gzip has its own format: header, compressed payload, and trailer holding CRC32 and ISIZE of uncompressed data (modulo $2^{32}$). A truncated gzip stream or missing trailer can make the decompressor error out even after some JSON text was already decoded.

Distinguish:

| Layer | Example error | Check |
|---|---|---|
| HTTP framing | Received 300/512 bytes per `Content-Length` | Must treat response as incomplete |
| gzip/content coding | Corrupt gzip stream or missing trailer | Decompressor reports error/checksum mismatch |
| UTF-8/JSON parsing | Decompressed JSON missing closing brace | Parse error |
| Schema/business | Syntactically valid JSON missing key fields | Validation error |
| File integrity | Saved bytes fail trusted checksum | Reject file |

**A JSON parser can report EOF before a gzip error surfaces in some pipelines**, depending on decode order and how the library detects failures. Preserve the underlying cause where available; never jump straight to "server sent malformed JSON" when upstream reset the connection.

### Which Bytes Does `Content-Length` Measure?

When `Content-Encoding: gzip` and `Content-Length` apply to a message, the number measures **bytes of the compressed content**. JavaScript Fetch usually exposes the body **already decoded from content coding** by the browser; byte counts read from `response.body` may **not match** `Content-Length` reflecting the compressed representation. Never compare those two numbers directly and falsely report a truncated response without understanding the decoding pipeline.

Likewise, text bodies with multi-byte UTF-8 characters: `String.length` is not the byte count on the wire.

## 11. "Incomplete" Differs from "Invalid" and "No Body"

Three concepts frequently conflated:

1. **Incomplete message:** full HTTP body per framing did not arrive, or the stream ended abnormally.
2. **Complete HTTP body but invalid representation:** all HTTP bytes arrived, yet JSON is malformed, gzip is corrupt, file fails checksum, or schema fails validation.
3. **Body absent by design:** responses like `204`, `304`, or `HEAD` need no body.

Example of a complete HTTP body with invalid JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 5

hello
```

`hello` is exactly 5 ASCII bytes and complete at the **HTTP framing** layer, yet **not valid JSON**. That is a representation/parser error, not necessarily a transport error.

Example of no body per HTTP semantics:

```http
HTTP/1.1 204 No Content

```

A client calling `response.json()` on `204` and failing on an empty body should not conclude "connection reset." Inspect **status/method** before deciding whether a body exists to parse.

### Cache `304 Not Modified`

`304` sends no new body representation. When the cache holds a valid response, the client/cache reuses the stored representation per HTTP caching rules. Never wait on a JSON body for `304` until read timeout.

### Case of `206 Partial Content`

`206` can be **complete for the requested range**, even though it contains only part of the full resource. `Incomplete` here means not receiving all of the **promised range/body**, not failing to download the whole original file when only a slice was requested.

## 12. Proxies/Gateways Can Mask Upstream Errors as Downstream Errors

Consider:

```text
Browser ── HTTPS ──> Gateway ── HTTPS ──> Origin
         hop A                    hop B
```

Origin may:

- Reset the connection to the gateway before responding;
- Return `200` and then cut off the body mid-stream;
- Exceed the gateway's `proxy_read_timeout`;
- Send invalid chunk framing;
- Close cleanly after the full body finishes (normal).

The gateway may react differently:

| Situation at gateway | What the browser may see |
|---|---|
| Upstream fails **before gateway sends response headers** | Gateway may emit `502`, `503`, or `504` depending on failure and policy |
| Upstream returns valid `500` response | Gateway may forward `500` as-is |
| Gateway already sent `200` and part of body, then upstream resets | Browser may see `200` **plus a stream/body error**, not switched to `502`/`504` |
| Browser cancels before gateway finishes sending | Gateway may log client disconnect / non-standard `499`, downstream write failure |
| Proxy buffered full response before sending | Has a chance to detect incomplete upstream body **before** sending to browser, depending on config |

`504 Gateway Timeout` indicates the gateway **did not receive a timely upstream response**; `502 Bad Gateway` indicates the gateway received an invalid upstream response. Real systems map transport errors into various statuses, so **you cannot deduce the exact cause from status alone**.

### Buffering vs. Streaming Changes the Outcome

- **Response buffering enabled:** the proxy can read/hold many upstream bytes before sending to the client. Detecting an early error lets the proxy return an error response instead of forwarding partial content.
- **Unbuffered response streaming:** the proxy may forward `200` and early bytes right away to the client. If upstream drops afterward, it cannot roll back the status; downstream gets a truncated stream.
- **Slow client reads/backpressure:** the proxy may fail writing down to the browser even when upstream sent everything cleanly; that is a **downstream-direction** error, not necessarily an origin crash.

**Do not blame every client reset on the backend.** Logs must capture hop, send/receive direction, bytes transferred, and exact timing.

## 13. Java HttpClient: Reading the Full Body and Separating Status from I/O Errors

In Java 11+, `java.net.http.HttpClient` uses `HttpResponse.BodyHandler` to determine how the body is received. Distinguish:

- `HttpResponse.statusCode()` is the **HTTP response status**, if a response arrived.
- `BodyHandlers.ofByteArray()` buffers the body in memory; suitable for **small, finite, size-bounded** representations.
- `BodyHandlers.ofInputStream()` can return `HttpResponse<InputStream>` while the body still needs to be consumed. Receiving `HttpResponse` **does not mean the full body was read**.
- `IOException`/`HttpTimeoutException` can occur from connect, reset, truncated messages, or read timeouts per library semantics; inspect cause/stage.
- `HttpRequest.timeout(Duration)` limits one request per API, **not automatically creating a shared deadline for retries, parsing, or post-HTTP work**.

Simple Java 17 example:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public final class ReadCompleteResponse {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(800))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/orders/42"
            ))
            .header("Accept", "application/json")
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        try {
            HttpResponse<byte[]> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofByteArray()
            );

            int status = response.statusCode();
            if (status != 200) {
                throw new IllegalStateException(
                    "Unexpected HTTP status: " + status
                );
            }

            byte[] body = response.body();
            if (body.length > 1_048_576) {
                throw new IOException("Response too large");
            }

            // Decode to UTF-8 only after HTTP client received body.
            String json = new String(
                body, java.nio.charset.StandardCharsets.UTF_8
            );
            System.out.println(json);

            // Production: parse JSON with a proper library and validate schema.
        } catch (HttpTimeoutException e) {
            System.err.println(
                "Timed out; outcome may be uncertain: " +
                e.getClass().getSimpleName()
            );
        } catch (IOException e) {
            System.err.println(
                "I/O or incomplete response: " +
                e.getClass().getSimpleName()
            );
        }
    }
}
```

**Limitation of this example:** `ofByteArray()` can **already have loaded the entire body into RAM before `body.length` is checked**. Thus a post-check **does not protect memory against an oversized response**. For untrusted data, use a streaming subscriber/stream enforcing byte limits while reading, along with server/proxy limits and proper deadlines.

`api.example.test` is an illustrative host; replace it with an endpoint you control. Depending on library and transport, a truncated response can make `send()` throw before returning `HttpResponse`; do not assume the app **always** gets a status when the body fails.

### Receiving an Incomplete Stream

```java
HttpResponse<java.io.InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

try (java.io.InputStream stream = response.body()) {
    byte[] chunk = new byte[8192];
    long received = 0;
    int count;

    while ((count = stream.read(chunk)) != -1) {
        received += count;
        if (received > 1_048_576) {
            throw new IOException("Response body is too large");
        }
        // Process bytes incrementally, do not parse partial JSON as final.
    }

    // Only here has the read loop observed EOF.
    // The HTTP library is also responsible for verifying framing.
}
```

`read()` returning `-1` only ends the **`InputStream`** per library contract; how strictly missing bodies are caught depends on HTTP framing and implementation. For close-delimited responses with no declared length or validator, **EOF alone does not always prove complete data**.

Manage **idle timeout, overall deadline, and stream cancellation** outside this loop if total time through body processing must be bounded. If the caller abandons reading early, always close the stream to free resources per library semantics.

## 14. Creating a Truncated Response in a Java Test Environment

To understand `Content-Length` mismatches without affecting production, you can stand up a **local HTTP/1.1 TCP server** bound strictly to loopback that declares **100 bytes** yet actually sends **5 bytes** and closes the socket.

Save as `TruncatedResponseDemo.java` and run with JDK 17+ on a test machine:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class TruncatedResponseDemo {
    public static void main(String[] args) throws Exception {
        InetAddress loopback =
            InetAddress.getByName("127.0.0.1");

        try (ServerSocket server = new ServerSocket(
                8097, 1, loopback)) {
            System.out.println(
                "Listening at http://127.0.0.1:8097/demo"
            );

            try (Socket socket = server.accept()) {
                socket.setSoTimeout(3000);
                InputStream input = socket.getInputStream();

                // Read until CRLF CRLF, capped at 8192 header bytes.
                int[] last = new int[4];
                int readCount = 0;
                int ch;

                while ((ch = input.read()) != -1) {
                    last[readCount % 4] = ch;
                    readCount++;

                    if (readCount > 8192) {
                        throw new IllegalArgumentException(
                            "Request headers too long"
                        );
                    }

                    if (readCount >= 4
                            && last[(readCount - 4) % 4] == '\r'
                            && last[(readCount - 3) % 4] == '\n'
                            && last[(readCount - 2) % 4] == '\r'
                            && last[(readCount - 1) % 4] == '\n') {
                        break;
                    }
                }

                String head = "HTTP/1.1 200 OK\r\n"
                    + "Content-Type: text/plain\r\n"
                    + "Content-Length: 100\r\n"
                    + "Connection: close\r\n"
                    + "\r\n";

                OutputStream output = socket.getOutputStream();
                output.write(
                    head.getBytes(StandardCharsets.US_ASCII)
                );
                output.write(
                    "hello".getBytes(StandardCharsets.US_ASCII)
                );
                output.flush();

                // Normal socket close (FIN), without sending all
                // 100 declared bytes. Body is 95 bytes short.
            }
        }
    }
}
```

**This program intentionally produces a broken response**, not an example of how to build a production HTTP server. It accepts only one test connection, does not parse full HTTP requests, and must not be exposed on public networks.

Run:

```bash
java TruncatedResponseDemo.java
```

In another terminal:

```bash
curl --include \
  --output /dev/null \
  --write-out 'status=%{http_code} exit=%{exitcode} received=%{size_download}\n' \
  'http://127.0.0.1:8097/demo'
```

Typical expectations:

- Sent HTTP status is **200**.
- Actual body sent is only **5 bytes** (`hello`), **95 bytes short** of `Content-Length: 100`.
- Many curl versions report **exit code 18** (*partial file/transfer*) upon hitting EOF before the declared byte count.
- A Java HTTP client can throw **`IOException`** or an incomplete-response error rather than returning the 5-byte body as a complete result.

**Important:** the program closes TCP normally; no TCP RST packet is needed to prove **a message is still incomplete even on a "clean" connection close**. To test an actual RST, use a network-test environment with appropriate OS/tools and packet traces, since socket close options do not guarantee identical packet types across OSes.

## 15. JavaScript Fetch: Receiving `Response` and Failing Later While Reading Body

In browsers, `fetch()` typically resolves `Response` as soon as response headers can be processed; the body may still be downloading. If the body is incomplete or the stream resets, `response.arrayBuffer()`, `response.text()`, `response.json()`, or `ReadableStreamDefaultReader.read()` can reject.

```javascript
async function loadDocument(url) {
  const signal = AbortSignal.timeout(5000);

  let response;
  try {
    response = await fetch(url, {
      method: "GET",
      headers: {
        Accept: "application/octet-stream"
      },
      signal
    });
  } catch (error) {
    // No usable Response received; could be network/abort/CORS.
    throw new Error("Request failed before usable response", {
      cause: error
    });
  }

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  // Important: body-reading promise can fail after status 200.
  try {
    const body = await response.arrayBuffer();
    return body;
  } catch (error) {
    throw new Error(
      "HTTP " + response.status +
      " headers arrived, but body reading failed",
      { cause: error }
    );
  }
}
```

**Do not treat `response.ok === true` as enough to update the UI to "Download complete."** Only after body reading finishes **and** required integrity/schema checks pass should the file/data be published to the user.

### Streaming with a Byte Limit

If the body is large or untrusted, do not call `arrayBuffer()` unboundedly. Use `response.body.getReader()` and check each chunk:

```javascript
async function readSmallBinary(url, expectedSha256Hex) {
  const signal = AbortSignal.timeout(5000);
  const response = await fetch(url, { signal });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  if (!response.body) {
    throw new Error("Missing body stream");
  }

  const maxBytes = 1_048_576;
  const chunks = [];
  let total = 0;
  const reader = response.body.getReader();

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      total += value.byteLength;
      if (total > maxBytes) {
        await reader.cancel("Response exceeded byte limit");
        throw new Error("Response too large");
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }

  const result = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    result.set(chunk, offset);
    offset += chunk.byteLength;
  }

  // SHA-256 needs an independently trusted expected hash source.
  const digest = await crypto.subtle.digest("SHA-256", result);
  const actualHex = [...new Uint8Array(digest)]
    .map(b => b.toString(16).padStart(2, "0"))
    .join("");

  if (actualHex !== expectedSha256Hex.toLowerCase()) {
    throw new Error("Downloaded content failed integrity check");
  }
  return result;
}
```

This example caps the **data stream read by Fetch** at **1 MiB** and verifies SHA-256 against a **known hash from a trusted source**. It requires Web Crypto and `ReadableStream` support.

**Decompression warning:** Browser Fetch normally supplies body bytes already decoded from content coding. The `Content-Length` header can describe the **compressed** representation bytes on the network. Therefore **do not compare `response.headers.get("Content-Length")` directly with `total`** without clarifying which byte representation both represent. Hash comparisons must likewise use the **same representation** defined in the manifest.

The example awaits the full body before `crypto.subtle.digest`; computing the hash **is not automatically cancelled if Fetch's timeout expires after the body finishes reading**. If the business deadline includes hashing/validation, manage elapsed time and cancellation at the application layer.

## 16. `curl`: Separating HTTP Status, Exit Code, and Byte Count

`curl` can finish reading response headers and learn status `200`, yet **still fail downloading the body**.

Illustrative Bash/POSIX command:

```bash
curl --silent --show-error \
  --connect-timeout 1 \
  --max-time 5 \
  --output report.part \
  --write-out 'http=%{http_code} exit=%{exitcode} bytes=%{size_download} total=%{time_total}s\n' \
  'https://files.example.test/reports/42'
```

`files.example.test` is an illustrative address; replace it with an endpoint you control.

| `curl` signal | Common meaning |
|---|---|
| `http=200 exit=0` | Transfer completed per curl; still validate file/hash per contract |
| `http=200 exit=18` | Likely **partial file/transfer**, e.g., body shorter than `Content-Length` |
| `http=200 exit=56` | Likely failure receiving network data |
| `http=000 exit=7` | Connection failed before an applicable HTTP status |
| `http=000 exit=28` | Timed out before an applicable status |
| `http=200 exit=28` | Likely received 200 headers, then timed out on body |
| `http=504 exit=0` | HTTP 504 response received; curl does not treat 5xx as command failure by default |
| `http=504 exit=22` | HTTP 504 received with fail-on-HTTP-status option enabled |

Curl **exit codes are not HTTP statuses**. `000` is curl's display when no applicable HTTP code exists, not `HTTP 000`.

### Saving a Body to a File Does Not Mean It Is Complete

If the command fails mid-way, `report.part` may still exist on disk with partial bytes. Do not rename it to `report.pdf` or mark the download successful merely because a file exists on disk.

A safer flow:

1. Write to a temporary `.part` file.
2. Check the **tool exit code** and **expected HTTP status**.
3. Check **`Content-Type`**, length/range/validators if required by the contract.
4. Verify **checksum/hash from a trusted source** when integrity matters.
5. Only after all checks pass, **move the file to its final path**.

Use `--fail-with-body` when you want curl to return a non-zero exit code on HTTP 4xx/5xx while retaining the error body. However, that option **does not catch all incomplete responses**: combine it with transport error handling and application integrity checks.

### Measuring Phases

```bash
curl -sS -o /dev/null \
  -w 'ttfb=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download} code=%{http_code}\n' \
  'https://files.example.test/reports/42'
```

`time_starttransfer` and `time_total` are cumulative timestamps from transfer start. If TTFB is fast yet total drags out or fails after headers, focus on **body download/streaming/connection** rather than blindly raising server DB timeouts.

## 17. Resuming Downloads with `Range`: Always Verify the Validator

When a file downloads 400 of 1,000 bytes and drops, the client may want to resume rather than re-download from byte 0. For **`GET`** against resources supporting byte ranges, HTTP provides `Range` and `206 Partial Content`. However, **never stitch two downloads together without verifying they belong to the same representation version**.

Suppose the manifest/server indicates the original resource has **strong ETag** `"v7"` and size 1,000 bytes. Having saved the first 400 bytes of that exact representation, the client can send:

```http
GET /reports/42 HTTP/1.1
Host: files.example.test
Range: bytes=400-
If-Range: "v7"
Accept-Encoding: identity
```

If the representation still matches the validator, the server may return:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Range: bytes 400-999/1000
Content-Length: 600
ETag: "v7"

[remaining 600 bytes of the same representation]
```

Before appending, the client must verify:

- Actual status is **`206`**, not `200`.
- `Content-Range` starts at byte **400**, ends at **999**, with total **1000** per contract.
- All **600 bytes** of the new range arrived.
- The representation has not changed: use a **strong ETag** or contract-allowed validator; `If-Range` normally requires an appropriate strong validator.
- Encoding/byte representation matches between old and new parts.
- If a trusted total hash exists, verify it after assembly.

### What If the Server Returns `200 OK`?

The server may **not support Range**, may ignore Range, or `If-Range` no longer matched so it sends the **entire new representation** with `200 OK`. In that case, the client **must not append the `200` body to the old file**; restart/write a fresh file to avoid mixing two versions.

### What If the Server Returns `416 Range Not Satisfiable`?

`416` can appear if the range is invalid or outside the current representation's length. Inspect `Content-Range` and current metadata rather than assuming the old partial file is already complete.

### Content Coding Affects Ranges

Byte ranges apply to the **selected representation**, including content coding if present. With gzipped responses and automatic decompression, the application's "received bytes" count may not match offsets in the encoded representation. To resume safely, agree on **byte representation and coding**. File-download examples often request `Accept-Encoding: identity` and keep a consistent contract, though servers can still switch representations or ignore preferences; always verify the actual response.

### Is `curl -C -` Safe Enough?

Curl supports resuming via `-C -` when the server supports it. However, **automatic resume flags do not replace checking validators/`Content-Range` and file integrity**. Never append unconditionally when the file on the server could have changed.

## 18. File Integrity: Receiving Enough Bytes Does Not Guarantee Valid Data

There are at least three levels of verification:

| Level | Checks | Limitation |
|---|---|---|
| **HTTP message completeness** | Valid framing, `Content-Length`/chunked/end-of-stream | Does not prove representation contains expected content |
| **Representation validity** | PDF parser, JSON parser/schema, gzip trailer/checksum | Can be syntactically valid yet wrong version/content |
| **Content integrity/authenticity per contract** | Hash/digital signature/ETag + appropriate trusted source | Hash is only trustworthy if the expected value itself is authenticated |

If the server sends a full 1,000 bytes **of a different version of the file**, HTTP framing is still complete. You need validators/manifests/hashes to detect content mismatches for business correctness.

### Hashes Must Come from a Trusted Source

If an app downloads a file and the **same untrusted channel** supplies both a tampered file and a fake hash, matching the hash proves nothing against tampering. Hashes guard against accidental corruption and verify consistency when the **expected hash is protected by a trusted contract/source**; stronger origin authenticity may require digital signatures or secure manifest distribution.

### Never Publish Half-Downloaded Files

Best practice is writing to a temporary file:

```text
report.pdf.part  ← downloading, may be incomplete
       │
       ├─ HTTP status right?
       ├─ Framing/end-of-stream right?
       ├─ Content-Type and size valid?
       ├─ Hash/validator right?
       └─ YES → rename/commit as report.pdf
```

With storage systems and databases, an **atomic move/transactional state** may be needed so readers never observe partial files. Never update state to `COMPLETED` before verifying content.

## 19. Retries, Redirects, and Uncertain POST Outcomes

A truncated response can be a transient error, yet retrying is not always safe.

### For GET and HEAD

GET/HEAD carry **safe/idempotent** semantics, so retrying on transient transport errors while budget remains can make sense. Still:

- Bound attempts, apply backoff/jitter, and rate-limit to avoid retry storms.
- Verify file/representation when re-downloading or resuming.
- Count **redirects, fresh DNS/TLS, and body transfer** inside the overall deadline.
- Never mix bytes from different representation versions.
- Handle caching/conditional requests like `304` and `If-None-Match` per semantics.

### For POST, PATCH, and Side-Effecting Operations

A client sends:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":"O-42","amountMinor":1999}
```

The server may record the payment, and then the `201 Created` response resets in transit. The client sees an I/O error yet **cannot be certain the payment failed**.

Do not automatically retry POST to "fix connection reset." You need:

- A **server-implemented** idempotency key;
- Transaction lookup by identifier;
- Outcome reconciliation after timeouts/resets;
- An explicit `PENDING/CONFIRMED/FAILED` state model and replay rules.

**Cancellation is not rollback.** Closing a connection/stream from the browser cannot undo a committed transaction.

### Also Be Cautious Retrying After `502`/`504`

A proxy can emit `502`/`504` after upstream already executed side effects, simply because it failed to receive the response cleanly. Those statuses **do not prove the request never reached the backend**.

### Shared Deadline

```text
Operation budget: 3000 ms
Attempt 1:        1800 ms then reset
Backoff:           200 ms
Remaining:        1000 ms before safety margin
Attempt 2:        <= remaining, do not grant another 3000 ms
```

If insufficient time remains to complete the request/response, do not retry merely to generate extra load. Within one process, measure elapsed time with `System.nanoTime()` (Java) or `performance.now()` (JavaScript), rather than relying solely on a wall clock for intervals.

## 20. Timeouts, Resets, `408`, `502`, and `504`: Distinguishing Signals

| Signal | Nature | What does it indicate? |
|---|---|---|
| Local `HttpTimeoutException` / Abort | Caller-side exception/abort | Caller did not finish within deadline |
| TCP `ECONNRESET`/`SocketException` | Transport error | Connection was reset, carries no automatic HTTP status |
| HTTP/2 `RST_STREAM` | Stream-level signal | One stream cancelled/reset, not an HTTP status |
| QUIC `RESET_STREAM` | Transport stream signal | QUIC stream reset, not automatically a status |
| HTTP `408 Request Timeout` | HTTP response | Server did not receive full request message in time |
| HTTP `502 Bad Gateway` | HTTP response | Gateway received invalid response from upstream per HTTP semantics |
| HTTP `504 Gateway Timeout` | HTTP response | Gateway did not get timely required upstream response |
| HTTP `200` + incomplete body | Status received + body error | Insufficient data to declare response complete |
| `curl exit 18` | Tool reporting partial transfer | Usually received less content than framing/metadata required |

**Never map every connection reset to HTTP 504**. If a client resets before receiving a response, there is no HTTP status to read. If `200` arrived before the reset, the received status remains `200` while the body failed. Only when a gateway generates `502`/`504` before sending headers is that a real HTTP error response.

## 21. Tracing and Logs: Finding Which Side Closed the Connection

Multi-hop diagram:

```text
Browser --HTTPS--> CDN --HTTPS--> Gateway --HTTPS--> Orders
           A               B                C
```

If the browser sees `Connection reset`, you do not immediately know whether the reset happened on A, B, or C. Possible causes:

- Browser lost network;
- CDN cut the connection due to idle/size limit;
- Gateway timed out on upstream and cut the downstream stream;
- Orders crashed/restarted or reset the stream;
- Browser aborted first due to deadline; gateway/server logged write failure.

Correlate using **trace ID/request ID**, timestamps, and per-hop states.

### A Useful Log Entry

```text
operation=downloadReport
method=GET
route=/reports/{id}
hop=gateway-to-orders
http_version=HTTP_2
response_headers_received=true
upstream_status=200
body_complete=false
bytes_expected=1000000
bytes_received=300000
failure_stage=response_body_read
failure_kind=upstream_stream_reset
elapsed_ms=350
trace_id=...
```

This is an **illustrative log schema**, not HTTP headers. Some fields like `bytes_expected` exist only when the contract/framing declares length; if unknown, log `unknown` rather than guessing.

### Metrics Worth Tracking

| Metric | Helps diagnose |
|---|---|
| `response_headers_received` / `http_status` | Did a real HTTP response arrive? |
| `body_complete` | Did stream/framing finish cleanly? |
| `bytes_sent` / `bytes_received` | Which direction lost data, how much arrived |
| `content_length` / `content_encoding` | Whether representation has explicit length; whether compressed |
| `tcp_reset` / `stream_reset` / `tls_error` | Transport/stream/security layer errors |
| `client_abort` / `upstream_timeout` | Which side stopped waiting |
| `connection_reuse` / `protocol` | HTTP/1.1, HTTP/2, HTTP/3, fresh vs. reused connection |
| `time_to_first_byte` / `total_duration` | Failure before headers or during body |
| `retry_attempt` / `redirect_count` | Whether loops or replays occurred |
| `backend_commit_state` | Whether side effects took place |

**Do not directly sum durations of nested spans** (client total, gateway, handler, DB). Use waterfalls/critical paths to see which event happened before the reset. Log safely: avoid storing tokens, cookies, Authorization, full URLs with secrets, or sensitive raw bodies.

### Finding Which Direction Failed

| Gateway log | Clue to inspect |
|---|---|
| `upstream prematurely closed connection` | Origin/transport closed before response completed |
| `client prematurely closed connection` | Client abort, downstream network, or deadline |
| `upstream timed out while reading response` | Proxy's upstream read idle/response wait |
| `send() failed: broken pipe` | Receiver stopped accepting or connection failed on write |
| `status=499` (NGINX-specific) | Non-standard log code typically tied to client closing early |

These log strings are **common examples**, not industry-wide standard keywords. Check your exact product, version, and config to confirm their meaning.

## 22. Controlled Testing of Transport Errors

Never run reset tests, slow-stream tests, or packet drops against third-party production systems. Use dev/staging, loopback, or authorized test proxies.

| Test case | How to set up scenario | What to verify |
|---|---|---|
| **A. Short `Content-Length`** | Raw server declares 100 bytes then sends 5 bytes | Client reports incomplete despite status 200 |
| **B. Chunked missing terminator** | Server stops before `0` chunk | HTTP parser rejects message as complete |
| **C. Close-delimited body closed** | Server closes early with no declared length | May escape framing detection; needs checksum/contract |
| **D. TCP RST** | Network test tool resets connection | Transport exception, no fabricated status 500 |
| **E. HTTP/2 `RST_STREAM`** | Test proxy resets one stream | Stream fails, other connection streams can continue |
| **F. HTTP/3 QUIC reset** | Test QUIC stream abort | Does not auto-become HTTP 504 |
| **G. Gzip missing trailer** | Truncated gzip body | Decompression/integrity error |
| **H. Truncated JSON** | Connection closes mid-JSON token | Stream and/or parse error |
| **I. Proxy already forwarded 200** | Upstream cuts off after headers | Cannot rewrite sent status to 502 |
| **J. Proxy sees error before headers** | Upstream resets before response | May return 502/504 per policy |
| **K. Client cancels slow download** | Short caller deadline | Server may log broken pipe/abort |
| **L. Resume with Range** | File ETag changes after first download | Server returns 200 or validator mismatch; never wrongly appends |
| **M. GET retry** | Transient error with remaining deadline | Bounded retry/backoff, no duplicate file |
| **N. POST commits then resets** | Server records transaction then drops response | No blind retry, lookup/idempotency |
| **O. HTTP 204/304/HEAD** | Responses semantically lacking a body | Do not confuse "empty body" with incomplete |

### 7-Step Verification Workflow

1. Identify **URL, method, protocol, proxy**, and business end point.
2. Record **actual HTTP status** if present, separated from exceptions/exit codes.
3. Verify **HTTP framing and stream completion** before calling a JSON parser.
4. Measure actual received bytes and compare against **valid declared length**, accounting for content coding.
5. Correlate **client/gateway/origin logs** to pinpoint the hop and direction of reset.
6. For files/responses requiring integrity, verify **validators/hashes and matching representation version**.
7. Only retry when **idempotency, remaining deadline, and retry quota** allow; preserve clear incomplete states.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `200 OK` as completed file | Partial file saved as complete | Check body completion and integrity |
| Treating TCP FIN as always HTTP success | Bytes may still miss `Content-Length` | Check proper framing |
| Treating every TCP RST as HTTP `500` | No real HTTP status exists | Separate transport from responses |
| Treating HTTP/2 `RST_STREAM` as HTTP 504 | Loses stream-level cause | Log stream reset and status separately |
| Treating first chunk as full response | Missing final chunk/terminator | Read through complete framing |
| Reading partial gzip then immediately parsing JSON | Parse error hides I/O cause | Check content decoding |
| Comparing compressed `Content-Length` with JS decoded bytes | False mismatch alarm | Identify representation of each count |
| Writing final filename as download starts | Users see corrupt files | Write `.part` then verify/commit |
| Resuming `206` while ignoring ETag/`Content-Range` | Splices incompatible versions | Strong validators and range checks |
| Appending `200` body after Range request | Doubled/corrupted file | Restart fresh if server returns 200 |
| Retrying POST after reset | Duplicate payments/orders | Idempotency/reconciliation |
| Only raising timeout on resets | Fails to fix framing/network/stream | Tracing and root cause |
| Omitting byte limits | Oversized responses exhaust RAM | Streaming/size/resource limits |
| Treating empty HTTP 204 body as error | Breaks on valid status | Check status/method before parsing |
| Lumping all failures into "malformed JSON" | Masks upstream resets | Keep cause chains and stages |
| Blaming origin solely from browser error | May be CDN/gateway/client error | Multi-hop tracing |

## 24. Self-Check Exercises

**Question 1.** Client receives HTTP `200 OK` and `Content-Length: 1000`, yet the stream sends only 400 bytes before EOF. Is this a complete response?

**Answer:** No. 600 bytes are missing relative to framing. The body must be treated as incomplete despite status 200.

**Question 2.** Does TCP FIN always mean the HTTP response succeeded?

**Answer:** No. FIN only closes the TCP send direction. The HTTP body can still be short of `Content-Length` or lack its terminating chunk.

**Question 3.** Is TCP RST an HTTP `500` status?

**Answer:** No. TCP RST is a transport signal, not an HTTP response status.

**Question 4.** Does HTTP/2 `RST_STREAM` always close the entire TCP/TLS connection?

**Answer:** No. It can cancel a single stream while other streams on the connection continue, depending on the cause.

**Question 5.** In HTTP/3, does a `RESET_STREAM` error equal `504 Gateway Timeout`?

**Answer:** No. QUIC stream reset belongs to the transport/stream layer; 504 exists only if an actual HTTP 504 response arrives.

**Question 6.** A chunked response received one data chunk, not yet the final `0` chunk. Can the body be declared complete?

**Answer:** No. Complete chunked framing is required, including the terminating chunk and valid trailers.

**Question 7.** An HTTP/1.1 close-delimited response ends via connection close. Can you always detect if the server truncated the body early?

**Answer:** No. Without an independent length, framing, or validator, closing the connection cannot reliably distinguish completion from truncation.

**Question 8.** A `204 No Content` response has no body. Is this an incomplete body error?

**Answer:** No. `204` semantically has no response body.

**Question 9.** Browser received `Response` with `status=200`, and then `response.arrayBuffer()` rejected. Should "Download complete" be displayed?

**Answer:** No. Receiving headers/status is not enough; body download can fail afterward.

**Question 10.** `curl` reports `http=200 exit=18`. Which signal indicates failure?

**Answer:** HTTP status 200 arrived, yet curl exit 18 usually signals a partial transfer. Treat the file as unverified and incomplete.

**Question 11.** A gateway already forwarded `200 OK` and 100 body bytes to the browser, then upstream reset. Can it change that status to `502` inside the same response?

**Answer:** No. An already-sent status cannot be retroactively changed; the browser sees a stream reset or truncated body.

**Question 12.** Server returns `Content-Encoding: gzip`, `Content-Length: 300`. JavaScript Fetch yields 1,200 decompressed bytes. Can you conclude the server declared the wrong `Content-Length`?

**Answer:** No. `Content-Length` describes compressed bytes, whereas Fetch provides decompressed bytes. Never compare two counts from different representations directly.

**Question 13.** When resuming a file with Range from byte 400, the server returns `200 OK` with the whole file. May you append the `200` body to the existing 400-byte file?

**Answer:** No. Restart/overwrite into a new file rather than appending a full body onto an old partial file.

**Question 14.** A `206` response returns `Content-Range: bytes 400-999/1000`. How many bytes must the valid body contain?

**Answer:** 600 bytes, because the inclusive range from 400 through 999 covers 600 byte positions.

**Question 15.** A file downloaded enough bytes per HTTP framing, yet its SHA-256 fails a trusted hash. Can the file be published as valid?

**Answer:** No. Complete framing does not prove contract-level content integrity.

**Question 16.** After `POST /payments`, the `201` response resets and the client does not know the outcome. Can it immediately re-POST?

**Answer:** Not automatically. The server may have committed. Use a supported idempotency key or status lookup/reconciliation.

**Question 17.** Server logs `Broken pipe` while sending body after 3 seconds. Is the server guaranteed to be the first side that caused the failure?

**Answer:** No. The client may have timed out/cancelled earlier, causing the server's write to fail. Check multi-hop timelines.

**Question 18.** Does a pre-response transport error automatically produce an HTTP `504` on the client?

**Answer:** No. 504 must be an actual status sent by an HTTP component acting as a gateway/proxy.

**Question 19.** `304 Not Modified` carries no new JSON body. Did the server truncate the body mid-way?

**Answer:** No. `304` is designed for conditional requests/caching and carries no new representation body.

**Question 20.** Why is saving downloads to `.part` before renaming to the final filename useful?

**Answer:** It avoids exposing an incomplete file as a completed result; you only commit/rename once HTTP transfer and integrity/schema checks pass.

## Key Takeaways

- **HTTP status does not equal a complete body.** `200` can arrive before a stream reset, early EOF, or read timeout.
- **TCP FIN/RST**, **HTTP/2 `RST_STREAM`**, **QUIC `RESET_STREAM`**, and **HTTP statuses 502/504** are signals at different layers and do not replace one another.
- HTTP/1.1 requires checking **`Content-Length` or the chunked terminator**; close-delimited responses have limits for detecting truncation. HTTP/2/3 use their own stream/end-of-stream semantics.
- **Gzip/JSON/PDF** add validity and integrity checks beyond transport framing; for gzip, separate compressed from decompressed bytes.
- **Never publish half-downloaded files.** Use temporary files, verify bytes/ranges/validators/hashes, and commit only when complete.
- **Resuming is safe only on the same representation.** Verify `206`, `Content-Range`, strong `ETag`/`If-Range`, and treat `200` as a fresh download.
- **Reset or timeout does not prove the server did not commit.** Bound retries and apply idempotency, especially for order/payment POSTs.
- When debugging, record **received status, body completeness, I/O errors, byte counts, hop, and trace ID** to locate the exact point of failure.

### References

- [RFC 9110 — HTTP Semantics: representations, Content-Length, range requests, statuses, and idempotence](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1: message framing, incomplete messages, and chunked](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2: streams, RST_STREAM, and GOAWAY](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3: stream semantics](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9000 — QUIC transport: streams and resets](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 9111 — HTTP Caching, conditional requests](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 1952 — GZIP file format](https://www.rfc-editor.org/rfc/rfc1952.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — ReadableStream](https://developer.mozilla.org/en-US/docs/Web/API/ReadableStream)
- [MDN — Range requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Range_requests)
- [curl — Exit codes](https://everything.curl.dev/cmdline/exitcode.html)
- [curl — manpage: --continue-at / --fail-with-body / --max-time](https://curl.se/docs/manpage.html)
- [NGINX — ngx_http_proxy_module (buffering and timeouts)](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
