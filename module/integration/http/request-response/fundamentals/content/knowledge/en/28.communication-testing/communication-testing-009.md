# Simulating Slow Responses, Disconnects, and Incomplete Data

An API may execute its business logic properly yet the client still fails while receiving the HTTP response. For example, the server read an order and intended to return JSON:

```json
{"orderId":"ord-907","status":"PAID","items":[1,2,3]}
```

However, the client may **wait endlessly before seeing headers**, receive only the beginning of the body before the connection closes, or receive a complete HTTP response whose JSON lacks a critical field. All three cause API usage failures, even though their causes and detection methods differ.

This lesson belongs to the **Communication Testing** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The goal is to understand the complete HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; and to practice simulating transport failures to analyze timeouts, incomplete responses, caching, redirects, and how client–server pairs preserve accurate semantics.

After this lesson, you will be able to:

1. Distinguish **pre-header latency**, **slow body transfer**, **connection drops**, **truncated bodies**, and **missing business data**.
2. Inject controlled faults in test environments without relying on an unstable network link.
3. Use `curl` and Java to observe timings, statuses, headers, received bytes, and exceptions.
4. Write assertions catching incomplete data even when the status is `200 OK`.
5. Verify how clients handle, cancel operations, report errors, and retry safely.

## 1. Identifying the Stages of an HTTP Call

A request–response passes through multiple stages. Avoid labeling every "slow" scenario with a single word `timeout`, because different timeouts mean different things.

```mermaid
flowchart LR
    A["DNS"] --> B["TCP / QUIC connection"]
    B --> C["TLS / protocol negotiation"]
    C --> D["Send request headers + body"]
    D --> E["Wait for response headers / first byte"]
    E --> F["Read response body"]
    F --> G["Decode / validate data"]
```

| Stage | Typical error or delay | Observation point |
|---|---|---|
| DNS | Domain fails to resolve, slow lookup | No connection to server |
| TCP/QUIC and TLS | Connection fails to establish, TLS handshake incomplete | Connect timeout, TLS error; no HTTP status yet |
| Sending request | Upload stalled, client closes connection mid-upload | Server receives incomplete body or never starts processing |
| Waiting for response headers | Slow origin processing, gateway buffering, upstream timeout | Long Time to First Byte (TTFB); status may not be visible yet |
| Reading response body | Server sends a few bytes then stalls, network drop, proxy cuts stream | `200` may already be seen yet body is incomplete |
| Decoding/checking content | Short body, invalid JSON syntax, missing fields, or bad checksum | HTTP may have completed, yet data is invalid |

**TTFB** is the time observed from the client until the first byte of the response arrives, encompassing components such as DNS, connection, TLS, request transmission, and server wait. Do not treat TTFB as solely the handler's execution time.

### Three Types of Time Limits

- **Connect timeout:** limits the time to complete connection establishment. How libraries include DNS/TLS time may vary.
- **Read/idle timeout:** limits how long to wait for the next data chunk while reading from a connection/stream; typically resets whenever progress occurs.
- **Overall deadline:** limits the total duration of the operation, including retries and backoff waits between retries.

For example, a server sending 1 byte per second for 60 seconds may never trigger a 3-second *idle timeout*, yet will certainly exceed a 10-second *overall deadline*. Tests must make explicit which timeout should fire.

## 2. Distinguishing HTTP Responses from Transport Failures

This is the central point when writing tests.

**Case A — Valid HTTP response:**

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Content-Length: 42
Connection: close

{"title":"Temporary failure","status":503}
```

The client received status, headers, and full body per framing. This is a complete HTTP response describing an error. Tests can assert `503` and the error content per contract.

**Case B — Connection closes before status arrives:**

```text
Client ---- GET /orders/907 ----> Server
Client <--- [socket closed, no status line]
```

The client did not receive a complete HTTP response. Most libraries raise an I/O or connection error; do not invent that the server returned `500` or `503`.

**Case C — Valid status yet incomplete body:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 52

{"orderId":"ord-907","status":
```

If the connection closes here, the HTTP/1.1 client knows the response is incomplete because received body octets are fewer than `Content-Length`. The failure must be caught at the transport/framing layer, even though `200` was observed.

**Case D — HTTP completes, yet business data fails contract:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 17

{"orderId":"907"}
```

Here the body is exactly 17 ASCII bytes, matching `Content-Length`. This response has **valid framing** and parseable JSON, yet if the schema requires `status` and `items`, the content is still **missing business data**. Tests must include assertions at the schema/contract layer.

> Never declare a "successful response" merely because the client saw `200 OK`. Success requires complete framing, valid decoding, and contract-compliant content.

## 3. How Does HTTP Determine a Complete Body?

You must understand the framing of the HTTP version in use before simulating missing data.

### 3.1. HTTP/1.1 with `Content-Length`

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 11

hello world
```

The header declares **11 bytes (octets)** of message body. If the server sends `hello` and closes the socket, the client receives only 5/11 bytes: the response is **incomplete**. Never treat a partial body as complete simply because TCP reported a clean close.

If the response uses `Content-Encoding: gzip`, `Content-Length` describes the **number of bytes of the encoded/compressed representation on the wire**, not the character count after decompression. Compare byte counts at the exact representation layer the header describes.

### 3.2. HTTP/1.1 with `Transfer-Encoding: chunked`

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
6
 world
0

```

On the wire, each chunk is separated by `\r\n`. The snippet above is formatted for readability. The termination sequence must include a zero-size chunk and a valid ending, typically:

```text
0\r\n
\r\n
```

If the socket closes after a chunk but before the terminating chunk, the body is truncated. Never send both `Content-Length` and `Transfer-Encoding: chunked` in tests to avoid message ambiguity.

### 3.3. HTTP/1.1 with Close-Delimited Body

Some HTTP/1.1 responses delimit the end of the body by closing the connection when neither `Content-Length` nor chunked is used. In this mode, the client may **not be able to distinguish** a clean server close from a premature close from framing alone. You must check known sizes, data formats, checksums, or application boundaries. This is one reason not to rely blindly on reading until EOF.

### 3.4. HTTP/2 and HTTP/3

HTTP/2 uses data frames along with stream-ending flags; HTTP/3 uses QUIC streams. Clients must recognize proper stream completion. Stream resets or abnormal termination can signal errors independently of a `:status = 200` header received earlier.

When `Content-Length` is present in HTTP/2/3, total DATA bytes must be consistent with the declared value. If a stream ends normally yet the JSON body is missing fields, the HTTP layer cannot automatically detect the application-contract error. Do not mechanically apply HTTP/1.1 chunked concepts to HTTP/2/3.

### 3.5. An Empty Body Can Be Completely Valid

`HEAD` responses contain no response body; `204 No Content` and `304 Not Modified` likewise carry no content in the response per their semantics. `1xx` responses are provisional. Never write an assertion claiming "every success status must have a body".

For `206 Partial Content`, the body intentionally contains only a slice of the resource; verify `Range`/`Content-Range` and the returned slice size. A valid `206` download is **not** a "truncated transfer" error. Conversely, a `200 OK` body promising the full resource that cuts off unexpectedly is an error.

## 4. Designing Controlled Fault Injection

**Fault injection** intentionally introduces latency, connection drops, or data corruption in a test environment to verify whether clients/servers handle them properly.

Define faults along three axes:

| Axis | Options | Meaning |
|---|---|---|
| **Location** | Client ↔ gateway; gateway ↔ origin; origin ↔ DB | Identifies which hop failed and who emitted the response |
| **Timing** | Before sending request; after headers; mid-body; after server commit | Tests failures before and after business side effects |
| **Action** | Delay; throttle; drop data; FIN close; RST reset; hold open without sending | Distinguishes timeouts, EOFs, framing errors, and network failures |

A test design should specify exact parameters:

```text
Test case: BODY_TRUNCATED_CONTENT_LENGTH
Fault point: server -> client direction, after response headers
Condition: HTTP/1.1 200 response, Content-Length = 1000
Intervention: transmit only 400 bytes, then close connection
Observation: client saw status 200 yet reports incomplete body error
Assertion: do not parse/commit the 400 bytes as a successful response
```

Saying only "unstable network" makes tests hard to reproduce and unclear on expected outcomes.

### Two Ways to Inject Faults

- **Test stub/mock HTTP server:** controls status, headers, exact body bytes, and write timing. Ideal for testing HTTP clients, parsers, timeouts, and application error classification.
- **Network-controlling proxy in staging:** placed between client and gateway/origin, injecting latency, disconnects, or throttling. Ideal for testing real paths including reverse proxies, CDNs, retries, and per-hop timeouts.

A plain HTTP/1.1 test server cannot replace real HTTP/2/3 tests. Use endpoints/proxies supporting those versions to test stream resets, multiplexing, and QUIC.

## 5. Building a Sample HTTP Server to Reproduce Faults

The Java example below uses **JDK 11+**, listening exclusively on `127.0.0.1:18080` on a development machine. It simulates six scenarios without needing a database or external service. This server is strictly for HTTP/1.1 testing, not a production web server.

Create `HttpFaultServer.java` to practice:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class HttpFaultServer {
    private static final byte[] GOOD_BODY =
            "{\"ok\":true,\"items\":[1,2,3]}"
                    .getBytes(StandardCharsets.UTF_8);

    public static void main(String[] args) throws IOException {
        ExecutorService workers = Executors.newCachedThreadPool();
        try (ServerSocket server = new ServerSocket(
                    18080, 50, java.net.InetAddress.getByName("127.0.0.1"))) {
            System.out.println("Listening at http://127.0.0.1:18080");
            while (true) {
                Socket socket = server.accept();
                workers.execute(() -> handle(socket));
            }
        } finally {
            workers.shutdownNow();
        }
    }

    private static void handle(Socket socket) {
        try (Socket s = socket) {
            s.setSoTimeout(5000);
            BufferedReader reader = new BufferedReader(
                    new InputStreamReader(
                            s.getInputStream(), StandardCharsets.US_ASCII));

            String firstLine = reader.readLine();
            if (firstLine == null) return;
            String line;
            while ((line = reader.readLine()) != null && !line.isEmpty()) {
                // Skip headers; only simple GET requests are used in tests.
            }
            String path = firstLine.split(" ")[1];
            OutputStream out = s.getOutputStream();

            switch (path) {
                case "/disconnect":
                    // Close socket before sending status line.
                    return;

                case "/slow-headers":
                    Thread.sleep(2500);
                    sendFixedHeaders(out, GOOD_BODY.length);
                    out.write(GOOD_BODY);
                    out.flush();
                    return;

                case "/slow-body":
                    sendFixedHeaders(out, GOOD_BODY.length);
                    out.write(GOOD_BODY, 0, 8);
                    out.flush();
                    Thread.sleep(2500);
                    out.write(GOOD_BODY, 8, GOOD_BODY.length - 8);
                    out.flush();
                    return;

                case "/truncate-length":
                    // Declare more bytes than actually sent, then close connection.
                    sendFixedHeaders(out, GOOD_BODY.length + 10);
                    out.write(GOOD_BODY);
                    out.flush();
                    return;

                case "/truncate-chunked":
                    // Missing terminating chunk 0\r\n\r\n.
                    out.write(("HTTP/1.1 200 OK\r\n"
                            + "Content-Type: text/plain\r\n"
                            + "Transfer-Encoding: chunked\r\n"
                            + "Connection: close\r\n\r\n"
                            + "3\r\nabc\r\n")
                            .getBytes(StandardCharsets.US_ASCII));
                    out.flush();
                    return;

                case "/bad-json":
                    byte[] bad = "{\"ok\":true,\"items\":[1,2"
                            .getBytes(StandardCharsets.UTF_8);
                    sendFixedHeaders(out, bad.length);
                    out.write(bad);
                    out.flush();
                    return;

                default:
                    sendFixedHeaders(out, GOOD_BODY.length);
                    out.write(GOOD_BODY);
                    out.flush();
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        } catch (IOException ex) {
            // In scenarios where the client timed out or closed the socket,
            // writing the rest of the response may throw IOException.
        }
    }

    private static void sendFixedHeaders(OutputStream out, int length)
            throws IOException {
        String headers = "HTTP/1.1 200 OK\r\n"
                + "Content-Type: application/json\r\n"
                + "Content-Length: " + length + "\r\n"
                + "Connection: close\r\n\r\n";
        out.write(headers.getBytes(StandardCharsets.US_ASCII));
        out.flush();
    }
}
```

The example uses only built-in **Java 11** APIs; the socket binds to the IPv4 loopback address to match test URLs. In the directory containing the file, run:

```bash
javac HttpFaultServer.java
java HttpFaultServer
```

All endpoints use GET with no authentication. **Do not** expose this test server to public networks; it intentionally emits incomplete HTTP. Different path names share the same loopback socket server, isolating differences caused by the emitted responses.

| Path | Simulation mechanism | What the client should observe |
|---|---|---|
| `/ok` | `200` + JSON matching `Content-Length` | Successful, parseable response |
| `/slow-headers` | Waits 2.5 seconds before sending status/headers | Timeout when deadline is below 2.5 seconds |
| `/slow-body` | Sends headers + 8 bytes, pauses 2.5 seconds, sends rest | Slow body; timeout if total limit is insufficient |
| `/truncate-length` | Header declares 10 extra bytes, closes after real body | Client detects byte-count mismatch |
| `/truncate-chunked` | Sends first chunk but omits final 0 chunk | HTTP parser detects incomplete chunked response |
| `/disconnect` | Closes socket before status line | EOF/empty reply error, no HTTP status |
| `/bad-json` | Body matches `Content-Length` yet JSON lacks closing chars | HTTP transfer completes; JSON parser fails |

The example uses a fixed 2.5-second delay to avoid random jitter while learning. If running automated tests in parallel, ensure port 18080 does not collide with other tests, or use a dynamic port managed by the test fixture.

## 6. Using `curl` to Observe Errors at Each Stage

Commands below assume the sample server is running. On PowerShell 5, invoke `curl.exe` if `curl` is aliased to `Invoke-WebRequest`. Examples use Unix shell syntax; substitute `/dev/null` with your platform's null sink when needed.

### 6.1. Baseline: Normal Response

```bash
curl --http1.1 --verbose --include \
  'http://127.0.0.1:18080/ok'
```

Expect `200 OK`, `Content-Length`, and complete JSON. When writing tests for fault endpoints, always run the baseline first to verify client connectivity.

### 6.2. Slow Response Before Headers

```bash
curl --http1.1 --verbose \
  --connect-timeout 1 \
  --max-time 1 \
  --output /dev/null \
  'http://127.0.0.1:18080/slow-headers'
```

Expect `curl` to report a timeout (typically exit code **28**) because response headers did not arrive within one second. `--connect-timeout` does not trigger here: loopback TCP connection succeeds nearly instantaneously. `--max-time` bounds the overall operation.

Measure separately with a sufficient limit:

```bash
curl --http1.1 --silent --show-error \
  --max-time 5 --output /dev/null \
  --write-out 'status=%{http_code} connect=%{time_connect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'http://127.0.0.1:18080/slow-headers'
```

Expect TTFB around 2.5 seconds on loopback, though actual measurements depend on OS scheduling. If `http_code` shows `000` on pre-header timeout, that is `curl`'s way of showing **no HTTP status was received**, not a real HTTP status code.

### 6.3. Fast Headers, Slow Body

```bash
curl --http1.1 --verbose --no-buffer \
  --max-time 1 \
  'http://127.0.0.1:18080/slow-body'
```

The client may see `200 OK` and part of the JSON before timing out. `--no-buffer` reduces `curl`'s output buffering on display, yet does not replace checking that the body completed. A response with status `200` can still end with a timeout error.

Rerun with `--max-time 5`: the client must read the full body. Two runs confirm the failure came from **wait time** rather than corrupted JSON.

### 6.4. Fewer Bytes Sent Than `Content-Length`

```bash
curl --http1.1 --verbose \
  --output /dev/null \
  --write-out 'status=%{http_code} bytes=%{size_download}\n' \
  'http://127.0.0.1:18080/truncate-length'
```

Expect `200` in headers, yet `curl` reports an incomplete transfer (typically exit code **18**, "partial file"). Actual bytes are fewer than declared. Do not rely on `--fail` to catch this: `--fail` targets HTTP error statuses, whereas this response has status `200`.

Some HTTP clients may let the application read part of the body before throwing an exception. Tests must verify the application **does not save that partial data as a completed result**.

### 6.5. Invalid `chunked` Termination

```bash
curl --http1.1 --verbose \
  'http://127.0.0.1:18080/truncate-chunked'
```

The server sends one valid chunk containing `abc` and closes the socket **before** the terminating chunk. The client may display `abc` yet must still classify the transfer as incomplete. Specific `curl` error codes vary by version and socket closure mode; assert on **failure outcome and framing**, rather than locking tests to an exact message string.

### 6.6. Closing Connection Before Status Line

```bash
curl --http1.1 --verbose \
  'http://127.0.0.1:18080/disconnect'
```

Many `curl` versions report "Empty reply from server" (typically exit code **52**). There is no HTTP status to inspect. A real TCP reset (RST) instead of a normal close may produce "Recv failure" or another error code; these are two distinct network errors.

### 6.7. Valid HTTP Yet Truncated JSON Content

```bash
curl --http1.1 --silent --show-error \
  'http://127.0.0.1:18080/bad-json'
```

Here `curl` may **exit 0**: the server sent the exact declared byte count, the connection closed cleanly, and `curl` does not parse JSON by default. Catching the error requires application-layer parsing. If `jq` is installed:

```bash
curl --http1.1 --silent --show-error \
  'http://127.0.0.1:18080/bad-json' | jq -e .
```

`jq` reports a JSON syntax error. In Java systems, use a JSON parser/schema validator; never conclude "valid body" solely from `Content-Type: application/json`.

### 6.8. Distinguishing HTTP Errors from Transport Errors via Exit Codes

| Observation from `curl` | Fixture interpretation | What to record |
|---|---|---|
| HTTP `200`, exit 0, valid JSON | `/ok` | Complete transfer + valid content |
| Exit 28 | `/slow-headers` or `/slow-body` timed out | Timeout location and total duration |
| Exit 18 (common) | `/truncate-length` | Received bytes vs declared length |
| Exit 52 (common) | `/disconnect` | No response status |
| HTTP `200`, exit 0, JSON parser error | `/bad-json` | HTTP completed, application payload failed |
| HTTP `503`, exit 0 without `--fail` | Server intentionally returned valid HTTP error | Status distinct from transport failure |

Because `curl` exit codes vary by how sockets close, versions, and protocols, stable tests should combine **exit code, status presence, headers, byte counts, content, and timing**.

## 7. Assertion Examples in Java and JUnit 5

Java `HttpClient` provides response body handlers and I/O-layer exceptions. The example below assumes `HttpFaultServer` is running on loopback. `HttpRequest.Builder.timeout` bounds request wait time; exceeding it can throw `HttpTimeoutException`. When reading a body with insufficient `Content-Length`, handlers collecting the whole body must not treat partial data as a complete response.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class HttpFaultClientTest {
    private final HttpClient client = HttpClient.newHttpClient();

    private HttpRequest get(String path, Duration timeout) {
        return HttpRequest.newBuilder(
                    URI.create("http://127.0.0.1:18080" + path))
                .timeout(timeout)
                .GET()
                .build();
    }

    @Test
    void normalResponseIsComplete() throws Exception {
        var response = client.send(
                get("/ok", Duration.ofSeconds(5)),
                HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("{\"ok\":true,\"items\":[1,2,3]}",
                response.body());
    }

    @Test
    void delayedHeadersExceedDeadline() {
        assertThrows(HttpTimeoutException.class, () ->
                client.send(
                    get("/slow-headers", Duration.ofMillis(500)),
                    HttpResponse.BodyHandlers.ofByteArray()));
    }

    @Test
    void truncatedFixedLengthIsNotAccepted() {
        IOException error = assertThrows(IOException.class, () ->
                client.send(
                    get("/truncate-length", Duration.ofSeconds(5)),
                    HttpResponse.BodyHandlers.ofByteArray()));

        assertTrue(error.getMessage() != null
                && !error.getMessage().isBlank());
    }

    @Test
    void connectionClosedBeforeStatusIsFailure() {
        assertThrows(IOException.class, () ->
                client.send(
                    get("/disconnect", Duration.ofSeconds(5)),
                    HttpResponse.BodyHandlers.ofByteArray()));
    }
}
```

For `/slow-body`, libraries may apply timeouts at different phases; to assert total duration independently of specific library behavior, place a deadline at the operation orchestration layer and test canceling response body reads. You can use `CompletableFuture.orTimeout(...)` with `sendAsync`, though future timeouts **do not prove the server stopped processing** and do not guarantee sockets close at the exact moment. Verify request/task lifecycles against your specific library and version.

For `/bad-json`, Java `BodyHandlers.ofString()` can receive the entire text without throwing. Parse the JSON and validate the schema—for instance using the project's JSON parser to verify required `orderId`/`status` fields are present. Avoid writing "non-empty body" assertions for APIs with rich contracts.

## 8. Testing Real Paths Through Proxies, Gateways, and CDNs

The loopback fixture above tests the HTTP client against simulated responses. In production, timeouts and disconnects often occur at an intermediary.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN / Edge
    participant G as API Gateway
    participant O as Origin
    C->>E: GET /reports/907
    E->>G: Forward
    G->>O: Forward
    Note over O: Processing takes 8s
    Note over G: Upstream timeout 5s
    G-->>E: 504 Gateway Timeout
    E-->>C: 504 (or transformed response)
    Note over O: May still finish after gateway times out
```

In this scenario, the client sees a **complete HTTP 504 response** if the gateway replies in time. If the client ↔ edge connection itself drops without a final response, the client sees a **transport error**, not `504`. Distinguish these so not every timeout is blamed on the origin.

### Fault Injection Workflow in Staging

1. **Measure baseline** via public URL: method, status, body, `Content-Length`/framing, TTFB, total time, request ID.
2. **Pick a single hop** to simulate: client ↔ edge or gateway ↔ origin. Record who is waiting on whom and each layer's timeout.
3. **Enable one single fault** with measurable values: e.g. delay upstream response by 2.5 seconds with client limit 1 second, or close the stream after exactly 40% of the body.
4. **Call through the public URL again** and inspect what the client actually receives, not just origin logs.
5. **Cross-reference logs/traces** across edge, gateway, and origin using request/correlation IDs: which hop sent headers, how many bytes transferred, who closed first, and whether retries occurred.
6. **Disable the fault and rerun baseline** to confirm environment recovery and avoid polluting subsequent tests.

Depending on your system, you can use dedicated fault-injection network proxies (e.g. Toxiproxy), mock servers, service meshes, or framework fault-simulation features. Parameters matter more than tool names: **where is the delay, how long, how many bytes sent, how is it closed, and what does the client expect to see**.

### Watch Headers and Transformations Across Intermediaries

A reverse proxy may:

- Buffer the entire upstream response before sending to the client. When the origin streams slowly, the client may simply experience a long TTFB rather than seeing partial body chunks.
- Convert HTTP/1.1 `chunked` into HTTP/2 DATA frames. Tests must not demand `Transfer-Encoding: chunked` on an HTTP/2 client.
- Compress responses or modify `Content-Length` while transforming content. Measure bytes on the exact connection segment under test.
- Serve from a CDN cache. A slow origin may not affect cache-hit calls; control cache keys/TTLs within test permissions.
- Generate its own `502`/`503`/`504` errors. HTML error pages from a proxy may not match the JSON schema advertised by the API.

Therefore, tests calling the origin directly can miss the exact bugs users hit.

## 9. Matrix for Testing Delays, Disconnects, and Incomplete Data

Build tests by **fault location**, **expected response**, and **application behavior**. Cases below form a selective framework; systems not using streaming or HTTP/3 need not simulate those features.

| ID | Simulated scenario | Expected observation | Key assertion |
|---|---|---|---|
| **FI-01** | Delay before connection establishment | Connect timeout, no HTTP status yet | Do not fabricate fake result data |
| **FI-02** | Connected, delayed response headers | High TTFB; overall deadline expires | Client reports clear timeout |
| **FI-03** | Fast headers, body stalls midway | Status observed, yet body incomplete | Do not accept partial body as success |
| **FI-04** | Very slow, steady body transmission | Progress occurs, yet exceeds total deadline | Overall deadline still enforced |
| **FI-05** | Connection closed before status line | EOF/empty reply, no status | Do not default-map to fake `500` |
| **FI-06** | Body cut before `Content-Length` | Framing or I/O error | Count received bytes; do not parse partial |
| **FI-07** | Missing final HTTP/1.1 chunk | Incomplete chunked response | Do not treat EOF as valid termination |
| **FI-08** | Complete HTTP, invalid JSON syntax | `200` and transport success | JSON parser must fail |
| **FI-09** | Valid JSON missing required field | `200`, JSON parses | Schema/business validation must fail |
| **FI-10** | Truncated gzip response | Decompression fails or detects incompleteness | Do not return half-decompressed data |
| **FI-11** | Client aborts upload mid-body | Origin sees incomplete request | Do not commit business action on partial body |
| **FI-12** | Server closes while client reads reused connection | I/O error or valid client reconnect | Retry obeys method semantics |
| **FI-13** | HTTP/2 stream reset mid-DATA | Stream error, no complete body | Do not treat `:status 200` as sufficient |
| **FI-14** | Gateway upstream timeout | May receive complete `504` | Distinguish gateway error from client read timeout |
| **FI-15** | Client disconnects after origin commits | Client lacks final result | Retry uses idempotency, avoids duplicate effects |
| **FI-16** | `206 Partial Content` for valid `Range` | Receives exact requested slice | Do not misreport as "incomplete transfer" |
| **FI-17** | Streaming response without heartbeats | Idle timeout or client disconnect | Record complete events, reconnect mechanism |
| **FI-18** | On redirect chain, target responds slowly/drops | Preceding `3xx`, final hop fails | Do not mistake `3xx` for final API result |

For FI-11, a test client can control the body publisher to intentionally send fewer bytes than promised, or close an upload stream in a staging proxy. Never send malformed HTTP framing to production systems; proxies or servers may handle it differently and disrupt pooled connections.

## 10. Testing Incomplete Request Bodies

So far, examples mostly truncated **responses**. There is another direction: a client upload stops before sending the full body. Here, the server must never treat an incomplete payload as valid data.

Example fixed-length request:

```http
POST /v1/import HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 1000

{"records":[ ...
```

If the client sends only 100 bytes and closes the connection, the server may log a body-read error, reject the request, or close the stream; it must never commit a partial import if the contract requires atomicity. This is especially critical for file uploads, payments, and batch data.

If the server returns `413 Content Too Large` before the client finishes sending the body, that may be an **intentional rejection**, not a random incomplete transfer. In HTTP/1.1, `Expect: 100-continue` gives the server a chance to reject early; test how clients handle provisional `100 Continue` responses and final error responses.

### Multipart or Streaming Upload Scenarios

Multipart uploads have boundaries, metadata, and file content; clients can disconnect mid-part. Verify:

- Are all boundaries and required parts present?
- Do actual size and checksum match declared metadata?
- Are temporary files cleaned up when requests fail?
- Are background jobs dispatched only after data is complete?
- If resuming is supported, does the server manage offsets and verify each chunk per contract?

If an API designs chunked uploads confirming each chunk, committing one valid chunk **does not mean** the whole file is complete; explicit state machines and a finalize action are required.

## 11. Testing Missing Data at the Application Layer

A response can have valid framing yet still fail business rules. Separate three verification layers:

1. **Transport/framing:** did the response terminate properly with the declared byte count?
2. **Representation:** did content decompress/decode properly per `Content-Encoding` and `Content-Type`?
3. **Application contract:** does the JSON/XML/Protobuf match the schema, include all fields, use right types, and remain consistent with data?

Example of valid HTTP returning an incomplete object:

```json
{
  "orderId": "ord-907",
  "items": [
    {"sku": "P1", "quantity": 2}
  ]
}
```

If the contract also requires `status`, `totalAmount`, and `currency`, catch missing fields with a schema validator. A JSON array shorter than the row count declared in `X-Total-Count` may also require checking, accounting for **pagination**: items on one page need not equal the overall total.

### Do Not Use Content-Length as a Business Checksum

`Content-Length` only helps verify transmitted bytes when describing body length. If a proxy/app truncates JSON and updates `Content-Length` to the new body length, the HTTP layer sees a valid message. When end-to-end data integrity is required, you may need application-layer hashes/checksums, formats with built-in lengths/signatures, versioning, or item-count checks.

With `Content-Encoding: gzip`, CRC errors or truncated gzip streams may be detected during decompression. Do not assume all libraries throw identical exceptions; test with the exact codec and body handler in use.

### Streaming Has No "Complete Body" Concept Like Fixed JSON

For Server-Sent Events (SSE), responses may keep connections open for long periods without `Content-Length`. Measuring a stream by "whether the entire body arrived" misses the point. Instead, verify events are properly delimited, clients receive each event, idle timeouts trigger when exceeded, and reconnect/resume works via `Last-Event-ID` if supported.

Similarly, `Range` downloads must check `Content-Range`, offsets, total size, and the resource checksum after assembling parts; never fail merely because each response carries one slice of the file.

## 12. Retrying After Timeouts/Disconnects: Watch Business Side Effects

From the client's perspective, a timeout can occur **after the server has finished processing**:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Order Service
    participant D as Database
    C->>G: POST /orders (attempt 1)
    G->>S: Forward request
    S->>D: COMMIT ord-907
    D-->>S: OK
    S-->>G: 201 Created
    Note over G,C: Response lost on return path
    G--xC: Timeout / connection reset
    C->>G: POST /orders (attempt 2, same operation key)
    G->>S: Forward request
    S-->>G: Return existing ord-907
    G-->>C: Result for the same intent
```

If `POST` is retried with a new key or without idempotency, the order can be created twice. Therefore:

- Semantically sound `GET`/`HEAD` are generally safer to retry; `PUT` and `DELETE` are idempotent per HTTP yet still require verifying real side effects.
- `POST` and certain `PATCH` calls can duplicate effects; an idempotency contract or operation-status lookup API is needed.
- Keep the same `Idempotency-Key` across all attempts of one intent when supported by the API.
- Enforce attempt limits, overall deadlines, and backoff; never retry errors indefinitely.
- Measure **committed effect counts**, not just HTTP request counts or final status.

Transport fault tests are good only when the client **does not assume the origin never processed the request**. In payment operations, reconciliation with the payment provider may be required after losing a response.

## 13. Designing Assertions for Repeatable Tests

A test noting only "an error occurred" is weak. State **inputs**, **fault injection point**, **observations**, and **application consequences**.

Example for truncation:

```text
Scenario: FI-06 / truncated fixed-length response
Given:
  GET /v1/report/907 on staging
  Backend intends to return 1,000 bytes, status 200
When:
  Fault proxy forwards headers, forwards 400 bytes, then closes socket
Then:
  HTTP client does not report success at the full-response-read layer
  Application does not save the 400-byte report as a completed file
  Logs contain correlation ID and received_bytes=400, expected_bytes=1000
  No side effect updating status to "download completed"
  With fault disabled, baseline receives full file
```

Example for slow response:

```text
Scenario: FI-02 / slow response headers
Given:
  Connect faster than 100 ms in test environment
  Client overall deadline = 1000 ms
When:
  Server delays sending status line by 2500 ms
Then:
  Client terminates with timeout before receiving final response
  Total elapsed time falls within documented test tolerance
  Logs record "timeout before response headers"
  Error is not turned into fake HTTP status 200
```

Timings in tests always experience jitter; avoid asserting exact `elapsed == 1000 ms`. Use wide enough bounds to avoid false failures from CPU scheduling, GC, or slow CI. With a mock client's virtual timer, you can assert exact event ordering; with real I/O, prioritize **observing behavior** over an exact millisecond.

### What to Save in Reports

| Data | Reason |
|---|---|
| Method, URL/route, HTTP version | Identifies the case under test |
| Fault ID, hop location, delay/byte config | Enables reproduction |
| Request ID or trace ID | Correlates logs across layers |
| HTTP status presence; status if present | Distinguishes error responses from network failures |
| DNS/connect/TLS/TTFB/total timings | Isolates latency source |
| Declared bytes, received bytes, encoding | Verifies truncation |
| Decoder/parser/schema errors | Identifies which layer caught the error |
| Attempt count and business effects | Verifies safe retries |
| Baseline result after disabling fault | Proves failure came from injected fault |

Never log access tokens, passwords, personal data, or full sensitive bodies solely for testing. Log sizes, hashes, and synthetic identifiers instead of raw contents.

## 14. Common Pitfalls

**Pitfall 1 — Treating status 200 as success.** For streamed responses, status arrives before the body finishes; the client can still hit timeouts, EOFs, or decompression errors. Mark completion only after the handler finishes reading and validating required data.

**Pitfall 2 — Treating every connection close as truncation.** A close-delimited HTTP/1.1 response can close normally; `HEAD`/`204`/`304` carry no body; SSE has its own stream lifecycle. Check framing and contract rather than demanding a body everywhere.

**Pitfall 3 — Setting `Content-Length` from Unicode character count.** `Content-Length` is **byte count**, not character count. Use `body.getBytes(StandardCharsets.UTF_8).length` in Java before emitting headers.

**Pitfall 4 — Simulating slowness with `Thread.sleep` after buffering the whole response.** If the framework buffers the response, you are not actually testing slow streaming. Flush between chunks or use a fault proxy at the target hop.

**Pitfall 5 — Truncating the body while sending a reduced `Content-Length`.** Then the message becomes framing-complete. The test falls under **missing application data**, no longer simulating HTTP-detectable truncation.

**Pitfall 6 — Confusing client timeouts with gateway timeouts.** A client hitting `--max-time` before receiving a status differs from a gateway returning `504`. Inspect actual responses and per-layer logs.

**Pitfall 7 — Testing against origin and concluding the public URL works.** CDNs/proxies may buffer, cache, convert HTTP versions, or cut responses with their own timeouts. Test the real path when verifying client experience.

**Pitfall 8 — Retries duplicating transactions after lost responses.** A timeout does not prove the server did not commit. Write operations need proper idempotency/reconciliation.

**Pitfall 9 — Testing only the JSON parser's "happy path".** `curl` exits 0 on a syntactically broken body whose framing is valid. Check schemas, types, required fields, and business invariants.

**Pitfall 10 — Running fault injection on shared resources outside test scope.** Isolate network fault tests to loopback/staging/sandbox with timeouts, fault-disable conditions, and test-data cleanup.

## 15. Practice Exercises

### Exercise A — `200` Followed by Failure After 30% of Body

A proxy forwards a 10 MB file response to a client. The client receives `200 OK` headers and `Content-Length: 10485760`, then the proxy drops the connection after roughly 3 MB.

**Question:** Is this a successful download? How should it be checked?

**Hint:** No. Despite `200`, the body is shorter than declared length; check byte counts and I/O errors. Do not emit "download completed" or use the incomplete file. For resumable downloads, verify `ETag`/`If-Range`, `Range`, and `Content-Range` before assembling parts.

### Exercise B — Server Sends 1 Byte per Second

A client has a 3-second idle timeout and a 10-second overall deadline. The server sends another byte before every 3-second mark, taking 60 seconds to finish.

**Question:** Which timeout must protect the application?

**Hint:** The idle timeout may never trigger because progress continues; the 10-second overall deadline must stop the overly long operation. Test both timers independently.

### Exercise C — Broken JSON Yet `curl` Exits 0

Server returns `200 OK` with body `{"name":"Lan"` and `Content-Length` equal to the sent byte count; the socket closes cleanly.

**Question:** Is this a framing error or a data error?

**Hint:** Framing may be complete; JSON syntax is invalid. Add parser assertions. If JSON is syntactically valid yet lacks required fields, add schema validation.

### Exercise D — Gateway Returns 504 While Origin Keeps Running

Client calls `POST /payments`. The gateway times out at 4 seconds and returns `504`, yet the origin completes the payment at 6 seconds.

**Question:** Should you immediately retry automatically with a brand-new request?

**Hint:** You cannot conclude the first request failed. Use the same operation/idempotency key if guaranteed by the API, or query/reconcile status. Inspect committed payment state to avoid double-charging.

### Exercise E — Sending `chunked` and Closing After One Chunk

Server returns `Transfer-Encoding: chunked`, sends chunk `3\r\nabc\r\n`, and closes without sending `0\r\n\r\n`.

**Question:** Why is receiving the text `abc` not yet success?

**Hint:** Chunked framing requires a valid terminator. Receiving application bytes does not mean the response terminated properly.

## 16. Test Completion Checklist

Before concluding client–server transport fault handling is solid, verify these criteria:

- **Clear baseline:** URL, method, headers, body, HTTP version, normal status, and timing are recorded.
- **Fault point identified:** pre-status, post-headers, mid-body, during upload, post-origin-commit, or at an intermediary hop.
- **Timeouts classified:** connect, idle/read, and overall deadline are not conflated.
- **Responses verified thoroughly:** status is only one part; complete body/framing, valid decoding, and schema/contract compliance are checked.
- **Explicit truncation cases:** `Content-Length` mismatch, missing terminating chunk, stream drops, and missing business data despite complete HTTP.
- **Valid partials not mistaken for errors:** `206 Range`, `HEAD`, `204`/`304`, and streaming are evaluated under their own semantics.
- **Safe retries:** when the prior request outcome is uncertain, retries do not create duplicate business effects.
- **Sufficient observability:** request ID, status if present, timings, byte counts, parser errors, and attempt counts are saved in test logs.
- **Repeatable:** faults use deterministic delays/bytes, include baseline checks, and include fault-teardown/data-cleanup steps.

A good test does not stop at "the client reported a timeout". It must pinpoint **which stage the request was in**, **how much of the response arrived**, **whether HTTP conditions completed**, and **how the application handled that data**.
