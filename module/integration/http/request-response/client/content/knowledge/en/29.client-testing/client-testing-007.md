# Simulating Connect Failures, Slow Responses, Disconnects, and Truncated Bodies

An HTTP client may work flawlessly when an upstream returns valid JSON in a few milliseconds, yet still fail in production when DNS fails, the target port refuses connections, a proxy stops answering, the server sends headers very slowly, a TCP socket resets, or the response body cuts off mid-stream. Especially dangerous is when the client **receives HTTP 200 yet incomplete data**: handled improperly, the application might persist a corrupted file, store partial records, or execute an unsafe retry.

Testing a reliable HTTP client requires actively injecting faults **at the exact phase of an HTTP exchange**, not merely stubbing HTTP 500. A test saying `GET returns 503` proves status handling, yet **does not** exercise connection establishment, TCP reads, cancellation, resource release, or early EOF detection.

This lesson belongs to the **Client Testing** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, within the scope of designing reliable HTTP clients from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network conditions. Examples use Java 17+, JDK `java.net.http.HttpClient`, Spring `RestClient`/`WebClient`, WireMock, and raw TCP fixtures. For version-dependent APIs, the lesson states its assumptions explicitly to avoid misapplication.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish connection refused, connect timeout, DNS failure, and TLS handshake failure from HTTP error statuses.
2. Separate connect, waiting for headers, reading body, waiting on connection pool, and overall deadline phases.
3. Simulate slow responses via fixed delays and chunked dribble without calling production servers.
4. Simulate socket reset/close before status or during body transmission.
5. Detect truncated responses via `Content-Length`, framing, expected size, and checksums.
6. Write tests verifying failures are not turned into "empty success" or partial data.
7. Classify retryable vs. non-retryable failures by HTTP method, idempotency, and operation state.
8. Test cancellation, closing `InputStream`, releasing `DataBuffer`, and connection pool cleanup.
9. Control test determinism in CI: ephemeral ports, bounded timeouts, no external network dependencies.
10. Build test matrices, telemetry assertions, and fault injection suited to JDK, `RestClient`, and `WebClient`.

## 2. Where in an HTTP Call Do Failures Occur?

A request passes through multiple distinct stages:

~~~text
Application calls client
         |
         v
Resolve DNS / select proxy
         |
         v
Acquire connection from pool
         |
         v
Open TCP connection   ----> connection refused / connect timeout
         |
         v
TLS handshake           --> TLS handshake failure / certificate error
         |
         v
Send headers/body       --> broken pipe / write timeout / upload abort
         |
         v
Wait for response headers -> silent upstream / slow headers
         |
         v
Receive HTTP status     --> 200, 404, 408, 429, 503...
         |
         v
Read response body      --> slow body / premature EOF / reset / bad chunk
         |
         v
Decode & validate       --> invalid JSON / Content-Length or checksum mismatch
         |
         v
Close body / release connection
         |
         v
Return domain result
~~~

Place faults **at the right spot**. For instance, a server accepting TCP and then staying silent without sending HTTP headers tests only **response wait/overall timeout**; it is no longer a **TCP connect timeout** test because connect already succeeded.

### Why Does the Failure Phase Matter?

- If failure happens before sending the request, the server likely knows nothing about the operation.
- If failure happens **after the request body was sent**, the client cannot know whether the server already executed the side effect.
- HTTP 503 is a **valid response with an error status**, unlike a dropped socket.
- EOF inside a response body can leave behind an incomplete file or object.
- If the client keeps an unread response body open, the connection pool remains occupied.

## 3. Comparison Table of Important Failure Modes

| Situation | Where it fails | HTTP response/status? | Typical observation |
| --- | --- | --- | --- |
| DNS fails to resolve | Before connect | No | `UnknownHostException` or wrapper |
| Connection refused | TCP connect rejected immediately | No | `ConnectException`/connection refused |
| Connect timeout | TCP/TLS not established within limit | No | `HttpConnectTimeoutException` or other timeout |
| Invalid TLS certificate | TLS handshake | Typically no HTTP response | `SSLHandshakeException` |
| Server accepts then stays silent | Waiting for response headers | Not yet | Request/response timeout |
| Slow headers | Response headers arrive late | Incomplete | Timeout before receiving response |
| HTTP 429/503 | Response headers received | Yes | Status policy, `Retry-After` |
| Close/reset before headers | Waiting for HTTP status | No complete response | `IOException`, EOF, or reset |
| Close/reset mid-body | Reading body | Possibly already saw 200 | `IOException` or framing/body error |
| Body shorter than `Content-Length` | After headers, before expected bytes | Possibly already saw 200 | Premature EOF, length mismatch |
| Chunked response missing terminator | Parsing framing | Possibly already saw 200 | Protocol/body error |
| Right length, wrong content | Decode/validate | Possibly already saw 200 | Checksum/schema mismatch |
| Slow byte-by-byte trickle | Body delivered very slowly | Possibly already saw 200 | Idle timeout may not fire; overall deadline protects |

Do not assert only the lowest-level exception class across all clients: Spring typically **wraps** `IOException` in `ResourceAccessException`; `WebClient` has `WebClientRequestException`, Reactor Netty errors, or Reactor timeouts; JDK `HttpClient` has `IOException` and subclasses. **Tests should verify business error classification and cleanup behavior**, asserting specific transport exceptions only when the API and version are pinned.

## 4. Two Frequently Confused Scenarios: Connection Refused vs. Connect Timeout

**Connection refused** typically occurs when the OS returns a TCP RST because no process is listening on the target port. It can fail almost instantaneously — **without waiting for connect timeout**.

**Connect timeout** occurs when the client fails to establish a connection within the allotted time: SYNs are dropped, a silent firewall blocks traffic, the route is blackholed, or connect/TLS establishment stretches out per implementation.

~~~text
Connection refused:
Client --- SYN ----> Host:port with no listener
Client <-- RST ----- Host
             |
          Fails fast

Connect timeout:
Client --- SYN ----> [drop silently]
        (no response)
             |
     Connect deadline expires
~~~

### Never Use "Non-Existent" IPs to Simulate Connect Timeout in CI

For example, hardcoding a `10.x.x.x` address or documentation IP hoping it "never answers" is **non-deterministic**: the test machine may have routes, VPNs, fast-reject firewalls, proxies, NAT, or differing network policies. Outcomes vary between unreachable, refused, DNS failure, or timeout.

When testing **real connect timeouts**, use a network proxy capable of controlled connect drops, an isolated network namespace/firewall inside the test harness, or a fault-injection proxy with explicit semantics. For ordinary CI, verify connect-timeout configuration separately and use a **server accepts then stays silent** test to verify response deadlines; never mislabel tests.

## 5. Which Tool Should You Use?

| Tool | Best for | Limitations |
| --- | --- | --- |
| **WireMock** | HTTP statuses, delays, dribble, malformed responses, connection faults | Some socket faults behave differently across OSes |
| **OkHttp MockWebServer** | Request capture, header/body delays, socket policies | API/package differences between 4.x and 5.x |
| **Raw `ServerSocket`** | Byte-for-byte HTTP responses, wrong `Content-Length`, EOF, missing chunk terminator | Requires thread/socket management and hang avoidance |
| **Toxiproxy** | Latency, bandwidth, timeouts, resets on a proxy link | Needs container/service; does not automatically mimic TCP SYN drop everywhere |
| **Linux network namespace/netem/firewall** | Packet loss, delay, blackhole near the network layer | Requires OS/CI privileges and complex setup |
| **Spring `MockRestServiceServer`** | `RestClient`/`RestTemplate` request metadata and statuses | Does not exercise real sockets, TLS, or TCP faults |
| **Mock `ExchangeFunction`** | `WebClient` filters/mapping | Does not exercise Reactor Netty connection pool |
| **Local TLS HTTP server** | TLS truststore, mTLS, cert expiry, hostname mismatch | Needs test certificates and cleanup |

**Effective strategy:** many unit tests for mapping/status, several integration tests with mock HTTP servers for transport faults, and a small set of proxy/network-harness tests for connect timeouts and circuit isolation where the environment permits.

## 6. Setting Up a Stable Test Environment

WireMock examples below assume **WireMock 3.x standalone/library Java API**, JUnit Jupiter 5, and Java 17+. The common test artifact is `org.wiremock:wiremock` at a **project-pinned version**; never use dynamic dependency versions.

Example Gradle (Groovy DSL, replace placeholders with approved versions):

~~~groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter-api:<pin-version>'
    testRuntimeOnly 'org.junit.jupiter:junit-jupiter-engine:<pin-version>'
    testImplementation 'org.wiremock:wiremock:<pin-version>'
}

test {
    useJUnitPlatform()
}
~~~

If using Spring `WebClient`, you need Reactor Netty or the appropriate runtime client connector; WireMock acts as the server, not a replacement for the client's real HTTP connector.

### Anti-Flake Principles

1. Bind **`127.0.0.1`/loopback** and dynamic ports; never hardcode port 8080 or 9000.
2. Give each test independent fixtures; reset stubs/requests before running.
3. Enforce timeouts on both the **client** and the **test runner**; never let threads/sockets hang indefinitely.
4. Separate fault delays from timeouts by enough margin that scheduler jitter cannot invert results.
5. Never assert "exactly 250 ms" in CI; verify outcome category and reasonable wide bounds.
6. Never depend on response ordering in parallel tests sharing a mock server.
7. Stop mock servers, proxies, and custom executors at test end even if assertions fail.
8. Never call the public Internet or real partners in fault-injection tests; use local fixtures.
9. Let retry policy govern total attempts; avoid a mock server enqueuing one response and leaving the test hanging.
10. Retain access to the server request journal and client trace/correlation IDs to debug failures.

## 7. JDK `HttpClient`: Configuring Tests with Distinct Timeouts

In Java 17, create a shared client:

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(300))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/v1/data"))
        .timeout(Duration.ofMillis(500))
        .header("Accept", "application/json")
        .GET()
        .build();
~~~

- `connectTimeout` applies only when opening a new connection; it **does not** affect requests reusing an existing pooled connection.
- `HttpRequest.Builder.timeout` bounds waiting for a response per JDK semantics. With `BodyHandlers.ofInputStream()`, the body may be read **after** `send` returns the response; do not treat it as the sole deadline for streaming an entire file.
- `HttpConnectTimeoutException` is a subclass of `HttpTimeoutException`. Tests must distinguish them by failure phase and context, rather than checking only `instanceof HttpTimeoutException`.
- `HttpClient` reuses connections; do not instantiate a new client on every attempt just to force opening fresh TCP sockets.
- TLS handshakes, HTTP/2, and proxies take different paths than direct HTTP/1.1; test fixtures must match the target under test.

### Minimal WireMock Test Suite for JDK

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.junit.jupiter.api.Assertions.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.github.tomakehurst.wiremock.core.WireMockConfiguration;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class JdkHttpFaultTest {
    private WireMockServer upstream;
    private HttpClient client;

    @BeforeEach
    void startServer() {
        upstream = new WireMockServer(
                WireMockConfiguration.options().dynamicPort());
        upstream.start();
        client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofMillis(300))
                .build();
    }

    @AfterEach
    void stopServer() {
        if (upstream != null) upstream.stop();
    }

    private HttpRequest newGetRequest(String path, Duration timeout) {
        return HttpRequest.newBuilder(
                    URI.create(upstream.baseUrl() + path))
                .timeout(timeout)
                .GET()
                .build();
    }

    @Test
    void fastResponseSucceeds() throws Exception {
        upstream.stubFor(get(urlEqualTo("/ok"))
                .willReturn(aResponse()
                        .withStatus(200)
                        .withBody("ok")));

        var response = client.send(
                newGetRequest("/ok", Duration.ofSeconds(2)),
                HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("ok", response.body());
    }

    @Test
    void slowHeadersTriggerRequestTimeout() {
        upstream.stubFor(get(urlEqualTo("/slow"))
                .willReturn(aResponse()
                        .withStatus(200)
                        .withFixedDelay(1500)
                        .withBody("late")));

        assertThrows(HttpTimeoutException.class,
                () -> client.send(
                        newGetRequest("/slow", Duration.ofMillis(250)),
                        HttpResponse.BodyHandlers.ofString()));
    }
}
~~~

**Characteristic:** `withFixedDelay(1500)` simulates a delayed response, usually before response headers are sent. It is not a connect timeout: WireMock already accepted the TCP connection. `HttpTimeoutException` from the JDK signals an exchange timeout; do not assert that it must be `HttpConnectTimeoutException`.

Note that `WireMockServer` is a test fixture, never for production use. If an HTTP client has built-in retries, ensure the test does not accidentally succeed on a second attempt after timeout.

## 8. Simulating Slow Responses: Headers, Body, and Trickle

Three slow-response patterns must be tested separately:

| Pattern | Simulation | Timeout to test |
| --- | --- | --- |
| **Slow headers** | Accept TCP, hold back HTTP response | Response/request deadline |
| **Slow first body byte** | Send status/headers, wait long before body | Body read/idle/overall deadline |
| **Slow trickle** | Emit a few bytes steadily, tiny chunks | **Overall deadline**, not just idle timeout |

### WireMock: Fixed Delay

~~~java
upstream.stubFor(get(urlEqualTo("/delayed"))
        .willReturn(aResponse()
                .withStatus(200)
                .withFixedDelay(2000)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"ok\":true}")));
~~~

If the client has a deadline under 2 seconds, expect a timeout/error state **before** returning business success.

### WireMock: Chunked Dribble Delay

~~~java
upstream.stubFor(get(urlEqualTo("/slow-body"))
        .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "text/plain")
                .withBody("abcdefghijklmnopqrstuvwxyz")
                .withChunkedDribbleDelay(8, 2400)));
~~~

`withChunkedDribbleDelay(chunks, totalDurationMs)` sends the body piecemeal over time (per WireMock version support). This helps test slow stream consumption, retry budgets, cancellation, and **total deadlines**.

### Idle/Read Timeout Is Not the Same as Total Deadline

Suppose idle timeout is 1 second and the server sends one byte every 700 ms. No gap ever exceeds 1 second, so **idle timeout may never trigger** even if 10 KiB takes hours to download. A 3-second overall deadline must still terminate the operation upon expiry.

A good test uses a controlled clock/scheduler or a local server dripping real body chunks and asserts that **the operation terminates by the overall deadline**; never check `responseTimeout` alone and assume it bounds the whole transaction across every library.

## 9. "Disconnect" Failures Must Distinguish Before vs. After Response Headers

Scenarios:

~~~text
A. Reset before response:
Client -> Request sent -> [RST / EOF] -> No HTTP status

B. Reset mid-headers:
Client <- "HTTP/1.1 20..." then close -> Incomplete status line

C. Reset mid-body:
Client <- HTTP/1.1 200 OK, Content-Length: 1000
Client <- 200 bytes, then RST/FIN -> 200 headers seen, body incomplete

D. Close after exact Content-Length:
Client <- HTTP/1.1 200 OK, Content-Length: 1000
Client <- 1000 bytes, then FIN -> Normal success per framing
~~~

**Do not treat every "connection close" as an error.** HTTP/1.1 may legitimately send `Connection: close` after a complete response. Only when framing/body/contract is violated or I/O fails is it an error.

### WireMock Fault Injection

WireMock supports common fault enum values:

| Fault | Typical behavior |
| --- | --- |
| `Fault.EMPTY_RESPONSE` | Closes without returning an HTTP response |
| `Fault.RANDOM_DATA_THEN_CLOSE` | Sends invalid non-HTTP bytes then closes |
| `Fault.MALFORMED_RESPONSE_CHUNK` | Sends response followed by a corrupt chunk |
| `Fault.CONNECTION_RESET_BY_PEER` | Attempts a socket RST; behavior can vary by OS |

Example:

~~~java
import com.github.tomakehurst.wiremock.http.Fault;

upstream.stubFor(get(urlEqualTo("/reset"))
        .willReturn(aResponse()
                .withFault(Fault.CONNECTION_RESET_BY_PEER)));

upstream.stubFor(get(urlEqualTo("/empty"))
        .willReturn(aResponse()
                .withFault(Fault.EMPTY_RESPONSE)));

upstream.stubFor(get(urlEqualTo("/bad-chunk"))
        .willReturn(aResponse()
                .withFault(Fault.MALFORMED_RESPONSE_CHUNK)));
~~~

**Important on Windows:** WireMock notes that `CONNECTION_RESET_BY_PEER` uses `SO_LINGER=0` and can behave differently from Linux/macOS—even hanging instead of resetting. Never assert the exact exception string `"Connection reset by peer"` across all OSes. For cross-platform CI, prefer `EMPTY_RESPONSE`/raw TCP fixtures and assert **no business success, bounded completion, complete cleanup**; reserve exact TCP RST assertions for controlled environments.

### Reset Is Not HTTP 500

Without complete response headers, do not wrap the failure as `status=500` as though the server returned 500. In metrics, use categories such as `CONNECT_RESET`, `UPSTREAM_EOF`, `IO_FAILURE`, and status `IO_ERROR`/`UNKNOWN` per convention; keep it distinct from real upstream HTTP 5xx responses.

## 10. Truncated Bodies: HTTP 200 Can Still Be a Failure

Consider the response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1000
Connection: close

hello
~~~

HTTP headers declare a 1000-byte body yet only 5 bytes are transmitted. The client must detect the **incomplete body**. Detection may happen in the HTTP parser, while reading the `InputStream`, during JSON decoding, or during application size/checksum checks.

Forms of missing data:

- **`Content-Length` mismatch:** body has fewer bytes than declared in the header.
- **Incomplete chunked transfer:** missing terminating chunk `0\r\n\r\n`, or mismatched chunk size.
- **Truncated compressed body:** cut gzip stream, incomplete CRC/trailer, or decoder failure.
- **Truncated JSON:** response ends mid-string/object/array, parser fails to finish.
- **Streaming NDJSON:** early records are valid yet the stream stops mid-way through the last record.
- **Response with no declared length:** clean EOF may be treated as valid message completion at the HTTP layer; the application needs **expected size/checksum/record count** from the contract to detect truncation.

### HTTP Framing Does Not Replace Application Integrity

Even with `Content-Length: 1000` and all 1000 bytes delivered, the server can still return **corrupted content**. For files/artifacts, verify an expected SHA-256 from a trusted manifest; for JSON, verify schema, required fields, record totals, pagination completeness, and semantic constraints.

Never treat `HTTP 200 + InputStream EOF` as a "valid file" when the contract specifies a checksum or exact size.

## 11. Raw TCP Fixture Simulating Byte-for-Byte Truncated Bodies

Sometimes HTTP mock frameworks auto-fix `Content-Length` or emit valid framing on your behalf. For tests targeting premature EOF specifically, use `ServerSocket` to control every byte on the wire.

The example below starts a **one-shot HTTP/1.1 server** on loopback returning `Content-Length: 1000` while sending only `hello`. Code assumes Java 17+ and JUnit Jupiter.

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class TruncatedBodyTest {

    @Test
    void rejectsShortBodyEvenAfterHttp200() throws Exception {
        try (ServerSocket server = new ServerSocket(
                0, 1, InetAddress.getByName("127.0.0.1"))) {
            server.setSoTimeout(3000);
            ExecutorService worker =
                    Executors.newSingleThreadExecutor();

            try {
                Future<?> sent = worker.submit(() -> {
                    try (Socket socket = server.accept()) {
                        socket.setSoTimeout(2000);

                        // Read request headers for proper client-server exchange.
                        int matched = 0;
                        byte[] terminator = {'\r', '\n', '\r', '\n'};
                        while (matched < terminator.length) {
                            int value = socket.getInputStream().read();
                            if (value == -1) {
                                throw new IOException("Request EOF");
                            }
                            matched = value == terminator[matched]
                                    ? matched + 1
                                    : value == terminator[0] ? 1 : 0;
                        }

                        byte[] wire = (
                                "HTTP/1.1 200 OK\r\n"
                              + "Content-Type: application/octet-stream\r\n"
                              + "Content-Length: 1000\r\n"
                              + "Connection: close\r\n"
                              + "\r\n"
                              + "hello").getBytes(StandardCharsets.US_ASCII);
                        socket.getOutputStream().write(wire);
                        socket.getOutputStream().flush();
                        // Close socket before reaching 1000 bytes.
                    } catch (IOException error) {
                        throw new java.io.UncheckedIOException(error);
                    }
                });

                URI uri = URI.create(
                        "http://127.0.0.1:" + server.getLocalPort() + "/data");
                HttpClient client = HttpClient.newBuilder()
                        .connectTimeout(Duration.ofSeconds(1))
                        .version(HttpClient.Version.HTTP_1_1)
                        .build();

                HttpRequest request = HttpRequest.newBuilder(uri)
                        .timeout(Duration.ofSeconds(3))
                        .GET()
                        .build();

                // IOException may arise in send() or during
                // readAllBytes() on early EOF, depending on JDK body handler.
                assertThrows(IOException.class, () -> {
                    HttpResponse<java.io.InputStream> response = client.send(
                            request, HttpResponse.BodyHandlers.ofInputStream());
                    try (var body = response.body()) {
                        byte[] bytes = body.readAllBytes();
                        if (bytes.length != 1000) {
                            throw new IOException("Truncated body");
                        }
                    }
                });

                sent.get(3, TimeUnit.SECONDS);
            } finally {
                worker.shutdownNow();
            }
        }
    }
}
~~~

**Why does the test check `bytes.length != 1000`?** A transport/JDK may throw `IOException` on missing framing; if it does not, the application must still reject when actual byte count mismatches expected length. The test therefore checks an **end-to-end invariant** instead of coupling entirely to one exception subtype.

### Fixture Limitations

- The server serves **only one connection**. The client must not have auto-retries enabled that could issue a second call outside the fixture.
- `get(3, TimeUnit.SECONDS)` catches a stuck worker; on timeout, teardown closes the socket and executor.
- `readAllBytes()` is only for small test bodies, **never** copy it verbatim for large files. Production code must stream with `maxBytes`.
- The code tests raw HTTP/1.1 directly; TLS, proxies, and HTTP/2 need dedicated fixtures.
- Closing the socket after a partial body sends FIN; testing true TCP RST requires `SO_LINGER` or a traffic proxy in a suitable environment.
- This test verifies truncated-body detection yet does **not** verify temp-file cleanup; add a storage integration test for that.

## 12. Truncated HTTP Chunked Transfer

HTTP/1.1 chunked transfer uses this framing:

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked

5
hello
0

~~~

In real wire format, each line ends with CRLF. The zero-size terminating chunk signals the body is complete. If the socket closes after:

~~~text
HTTP/1.1 200 OK\r\n
Transfer-Encoding: chunked\r\n
\r\n
5\r\n
hello\r\n
~~~

without sending `0\r\n\r\n`, the response is incomplete. A raw mock server can reproduce this exact scenario. The client must raise a protocol/IO failure or the validation layer must reject the result rather than returning business success.

**Note:** Do not confuse HTTP/1.1 chunked framing with how transport splits TCP packets; one HTTP chunk can span multiple TCP segments, and HTTP/2 does not use `Transfer-Encoding: chunked` via the same mechanism.

## 13. When `Content-Length` Is Absent: Another Contract Is Needed

An HTTP/1.1 response with `Connection: close` and no `Content-Length`/chunking can use EOF to mark message end. If the server sends half the data and closes "cleanly" per framing, the client cannot know from the protocol alone that the other half is missing.

Solutions by use case:

| Use case | Verification method |
| --- | --- |
| Artifact/file | Trusted expected size and SHA-256 |
| Single JSON object | Parse entire document, required fields, semantic checks |
| CSV import | Expected record count, checksum, or manifest |
| NDJSON streaming | End-of-stream marker or sequence/checkpoint per contract |
| Paginated API | Next cursor, `hasMore`, `totalCount`, or consistency token |
| Binary protocol | Length prefix, checksum, sequence, final frame |
| Infinite event stream | Idle heartbeat and cancellation, do not require EOF like a file |

For artifacts, a safe pipeline:

~~~text
HTTP stream
    |
    v
Temp file + running SHA-256
    |
    v
Read to EOF / verify framing
    |
    v
Compare actualBytes == expectedBytes
    |
    v
Compare SHA-256 with trusted manifest
    |
  +----+
  |    |
 Match Mismatch/error
  |       |
  v       v
Publish  Delete temp
~~~

**Unverified** data must never appear under the final filename or enter business state as complete.

## 14. Spring `RestClient`: Testing Read Timeouts Against a Real Server

`RestClient` can use various `ClientHttpRequestFactory` implementations. For meaningful tests, **pin the request factory** rather than assuming every HTTP implementation handles timeouts identically.

Example with Spring Framework 6.1+, Java 17, and WireMock:

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.github.tomakehurst.wiremock.core.WireMockConfiguration;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

class RestClientSlowResponseTest {

    @Test
    void slowServerIsRejectedByReadTimeout() {
        WireMockServer upstream = new WireMockServer(
                WireMockConfiguration.options().dynamicPort());
        upstream.start();

        try {
            upstream.stubFor(get(urlEqualTo("/slow"))
                    .willReturn(aResponse()
                            .withStatus(200)
                            .withFixedDelay(1500)
                            .withBody("late")));

            SimpleClientHttpRequestFactory transport =
                    new SimpleClientHttpRequestFactory();
            transport.setConnectTimeout(Duration.ofMillis(300));
            transport.setReadTimeout(Duration.ofMillis(250));

            RestClient client = RestClient.builder()
                    .baseUrl(upstream.baseUrl())
                    .requestFactory(transport)
                    .build();

            assertThrows(ResourceAccessException.class,
                    () -> client.get()
                            .uri("/slow")
                            .retrieve()
                            .body(String.class));
        } finally {
            upstream.stop();
        }
    }
}
~~~

### Why Is This Not a Connect Timeout?

WireMock already bound and accepted the TCP connection. `withFixedDelay` delays the response, while `setReadTimeout` limits waiting for data on the underlying `URLConnection`. The test verifies failure during the **response read/wait phase**, not `HttpConnectTimeoutException`.

`SimpleClientHttpRequestFactory` does not represent Apache HttpClient 5 or Reactor Netty. In production, test the **exact request factory** used by your application. In Spring Framework 6.2+, `HttpComponentsClientHttpRequestFactory` supports response/read timeouts, yet semantics follow Apache HttpClient and its own pool; verify per version.

Do not assert only `ResourceAccessException` while ignoring the cause: DNS, TLS handshakes, and connection refused can all be wrapped as I/O errors. Adapters should classify reason codes when possible, without hardcoding OS-specific message strings.

## 15. Spring `WebClient`: Slow Responses, Timeouts, and Cancellation

`WebClient` returns `Mono`/`Flux`; a request typically executes only upon subscription. Reactor's `timeout(Duration)` bounds waiting for a signal from the publisher, yet placing it on `Flux` vs. `Mono` has different semantics.

Example with JUnit + `reactor-test`:

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.github.tomakehurst.wiremock.core.WireMockConfiguration;
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class WebClientDelayTest {

    @Test
    void slowResponseTimesOut() {
        WireMockServer upstream = new WireMockServer(
                WireMockConfiguration.options().dynamicPort());
        upstream.start();
        try {
            upstream.stubFor(get(urlEqualTo("/slow"))
                    .willReturn(aResponse()
                            .withStatus(200)
                            .withFixedDelay(1500)
                            .withBody("late")));

            WebClient client = WebClient.builder()
                    .baseUrl(upstream.baseUrl())
                    .build();

            Mono<String> operation = client.get()
                    .uri("/slow")
                    .retrieve()
                    .bodyToMono(String.class)
                    .timeout(Duration.ofMillis(250));

            StepVerifier.create(operation)
                    .expectError(TimeoutException.class)
                    .verify(Duration.ofSeconds(3));
        } finally {
            upstream.stop();
        }
    }
}
~~~

`StepVerifier` requires the `reactor-test` test dependency. This test proves Reactor timeout at the operation layer and the expected error; it **does not yet** prove the socket was released within a specific window. To prove cleanup, add an integration test with Reactor Netty and pool metrics/active connections.

### `Timeout` on `Flux` Can Act Only as an Idle Timeout

~~~java
Flux<DataBuffer> chunks = client.get()
        .uri("/stream")
        .retrieve()
        .bodyToFlux(DataBuffer.class)
        .timeout(Duration.ofSeconds(1));
~~~

If the upstream emits one buffer every 700 ms, each `onNext` resets the timeout timer, allowing the stream to run forever. An **overall deadline** must wrap the entire workflow—including reading, writing, and validating the stream—or use a `Mono<Void>` that completes only after body processing finishes and bound its completion time.

The `Flux<DataBuffer>` snippet illustrates semantics only; if consuming `DataBuffer` directly, release them properly per Spring version on error, cancel, and discard. Do not copy this snippet into production as a complete consumer.

### Reactor Netty `responseTimeout` Is Not an Overall Deadline by Itself

~~~java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 300)
        .responseTimeout(Duration.ofSeconds(1));

WebClient client = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
~~~

Reactor Netty's `responseTimeout` handles response timeouts per transport implementation. It does not replace a total deadline covering pool acquire, backoff, retries, parsing, and fallback. In real tests, you may need a dedicated `ConnectionProvider` disposed by its owner.

## 16. JDK `HttpClient`: `BodyHandler` Determines Completion Timing

### `BodyHandlers.ofString()`

~~~java
var response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

When `send` returns successfully, the body has already been read into a `String`; suitable for small, bounded payloads. Never use it for multi-gigabyte files.

### `BodyHandlers.ofInputStream()`

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    // Caller actively reads and verifies bytes through EOF.
}
~~~

With `ofInputStream()`, `send` may return as soon as response headers arrive, **before the body is fully read**. Consequently:

1. Tests measuring total download time must not measure only around `send()`.
2. Cancellation tests must close the body stream upon stopping.
3. Truncation tests consume the stream and verify expected size/checksum.
4. `HttpRequest.timeout` should not be assumed to be the sole deadline while the caller holds `InputStream`.
5. If a reading thread blocks, an independent deadline and cleanup policy are required.

### `HttpConnectTimeoutException` vs. `HttpTimeoutException`

`HttpConnectTimeoutException` describes exceeding the timeout during the connect phase; `HttpTimeoutException` describes not receiving the response within the limit. Do not expect slow headers from a server that already accepted the socket to produce `HttpConnectTimeoutException`.

## 17. Testing Retries: Faults, Attempt Budgets, and Idempotency

A test showing only "second try succeeds" is insufficient. Verify:

- Total attempts and backoff/jitter follow policy.
- HTTP 400/401/403, schema failures, and cancellations are not retried per policy.
- `Retry-After` is honored while remaining inside the total deadline.
- Non-idempotent mutations are protected by keys or reconciliation.
- Prior responses are closed/cancelled instead of holding connections into the next attempt.
- Metrics distinguish HTTP attempts from logical business operations.

### WireMock Scenario: GET 503 Then 200

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.stubbing.Scenario.STARTED;

upstream.stubFor(get(urlEqualTo("/inventory/SKU-42"))
        .inScenario("temporary-outage")
        .whenScenarioStateIs(STARTED)
        .willReturn(aResponse().withStatus(503))
        .willSetStateTo("recovered"));

upstream.stubFor(get(urlEqualTo("/inventory/SKU-42"))
        .inScenario("temporary-outage")
        .whenScenarioStateIs("recovered")
        .willReturn(aResponse()
                .withStatus(200)
                .withBody("{\"quantity\":7}")));
~~~

After invoking the **application retry policy**:

~~~java
// Placed inside a test class having WireMockServer upstream.
upstream.verify(2, getRequestedFor(
        urlEqualTo("/inventory/SKU-42")));
~~~

Do not assume JDK `HttpClient` or `RestClient` automatically retries HTTP 503 by default. The mock only configures responses; retries must come from real code/test policy. If the tested endpoint uses a transport with built-in retries, check and adjust so attempt counts do not multiply unexpectedly.

### Why Is a POST Timeout After Upload So Dangerous?

The server may have received the full request, created the payment, committed, and **lost the socket before the response reached the client**. The client sees only an `IOException`, yet the server already executed the side effect. Automatically retrying a POST without an idempotency key can create a second transaction.

Tests for lost POST responses must prove **no blind replay**, or with an idempotency key, verify the server creates only one effect for the same key. When the outcome is unknown, choose reconciliation/status queries rather than interpreting a network error as "transaction never ran."

### 429 `Retry-After` and Overall Deadline

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

If only 2 seconds remain in the overall deadline, **do not retry within the current operation**. Tests should verify the policy stops on budget rather than waiting 30 seconds and stalling the suite.

## 18. Cancellation Is Not an HTTP Error Response

Cancellation means the caller **no longer needs the result**; it is not necessarily an upstream failure.

With JDK `sendAsync`:

~~~java
var future = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());

future.cancel(true); // Best effort: does not guarantee instant socket close.
~~~

**Do not treat `future.orTimeout(...)` and `future.cancel(true)` as completely equivalent.** `orTimeout` completes the future exceptionally on expiry; whether the transport halts immediately must be tested per JDK version and usage. A practical overall deadline coordinates cancelling I/O and halting retries.

With `WebClient`, the subscriber can cancel the subscription when the response is no longer needed:

~~~java
import reactor.core.Disposable;

Disposable subscription = client.get()
        .uri("/slow-stream")
        .retrieve()
        .bodyToMono(String.class)
        .subscribe(value -> useResult(value));

// Example when caller no longer needs the result:
subscription.dispose();
~~~

Never call `subscribe()` inside a request-response adapter to "fire and forget," as that loses caller cancellation and error handling. The snippet only illustrates subscription ownership.

### Assertions After Cancellation

- No domain result is published after caller cancellation.
- No new retry attempt is started.
- `InputStream`/`DataBuffer`/temp files are closed/released/deleted.
- Connection pool does not retain active resources indefinitely.
- Context shutdown finishes within its deadline.
- Metrics record `CANCELLED`/`TIMEOUT` instead of a fake HTTP 200.
- If upstream already processed a mutation, the application reconciles instead of assuming rollback.

## 19. Response Bodies, `DataBuffer`, and Connection Pools Must Be Released

Catching `IOException` without closing the body can steadily exhaust the pool, especially with streaming.

| Runtime | Resource | What tests must confirm |
| --- | --- | --- |
| JDK `HttpClient` `ofInputStream` | Response `InputStream` | try-with-resources, early close |
| Spring `RestClient.exchange(...)` | Response inside callback | Consumed/closed within lifecycle |
| Spring `WebClient.exchangeToMono` | `ClientResponse` body | Consumed or `releaseBody()` |
| Reactor Netty `DataBuffer` | Pooled buffer | Released exactly once |
| Apache HttpClient 5 `executeOpen` | `CloseableHttpResponse` | Response/handler closed |
| HTTP file downloader | `OutputStream`/temp file | Cleaned up on mismatch/cancel |

### `WebClient` Error Paths Must Not Leave Bodies Unreleased

~~~java
public Mono<String> fetch(WebClient client) {
    return client.get()
            .uri("/v1/data")
            .exchangeToMono(response -> {
                if (response.statusCode().is2xxSuccessful()) {
                    return response.bodyToMono(String.class);
                }
                return response.releaseBody()
                        .then(Mono.error(new IllegalStateException(
                                "Upstream HTTP " + response.statusCode())));
            });
}
~~~

With `retrieve()`, Spring handles many HTTP 4xx/5xx cases by default; with `exchangeToMono()`, application code controls the response body and must understand release rules. Never pass `ClientResponse` outside the handler and forget cleanup.

### Leak Symptoms

- Reactor Netty active connections do not drop after tests.
- Pending acquires grow across tests.
- Open file descriptors/sockets climb.
- Test suite fails to exit because executors/event loops stay alive too long.
- After a timeout error, new requests cannot acquire a connection.

A fake `ExchangeFunction` opens no sockets and therefore **cannot** detect real connection leaks. Test against a local HTTP server, real connector, and metrics/pool stats when checking resource cleanup.

## 20. Classifying Transport Errors vs. HTTP Statuses

Two distinct situations:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Length: 0
~~~

is a **valid response with status 503**.

Whereas:

~~~text
Request sent
TCP connection reset
No HTTP response status
~~~

is a **transport/protocol failure**, not the server returning HTTP 500.

| Type | Reference error category | Retry per policy? |
| --- | --- | --- |
| Connection refused | `CONNECT_REFUSED` | Possibly if budget remains |
| Connect timeout | `CONNECT_TIMEOUT` | Possibly if budget remains |
| Permanent DNS NXDOMAIN | `DNS_RESOLUTION` | Do not retry aggressively |
| Invalid TLS certificate | `TLS_VALIDATION` | No, fix trust/config |
| Slow header/body | `RESPONSE_TIMEOUT` | GET may retry |
| Mid-body disconnect | `RESPONSE_INCOMPLETE` | GET may re-fetch, mutations need reconciliation |
| Truncated artifact | `INTEGRITY_FAILURE` | Never publish; investigate or re-fetch |
| HTTP 429 | `RATE_LIMITED` | `Retry-After` + budget |
| HTTP 503 | `UNAVAILABLE` | May retry with jitter |
| HTTP 400/422 | `REQUEST_REJECTED` | Usually do not retry |
| Invalid JSON | `DECODE_FAILURE` | Never retry infinitely |
| Caller cancelled | `CANCELLED` | Do not retry |

Never map every `IOException` to status 500. When no HTTP response exists, status may be `IO_ERROR` or `UNKNOWN` per metric convention; preserve the cause chain for diagnosis.

## 21. Failure Chains and Retry Budgets

A flaky upstream may exhibit:

~~~text
Attempt 1: TCP reset before headers
Attempt 2: HTTP 503 + Retry-After
Attempt 3: Slow response until timeout
Attempt 4: HTTP 200 with complete body
~~~

Policy must decide whether enough **budget** remains to reach attempt 4. If `maxAttempts = 3`, stopping after attempt 3 is correct. Do not strive for 200 at any cost.

| Operation | Reference attempts | Special risks |
| --- | --- | --- |
| GET inventory | Up to 3 | Deadline/backoff and stale fallback |
| GET artifact | Up to 2 or resume | Checksum/ETag/`Content-Range` |
| POST payment | Default 1 | Uncertain whether side effect committed |
| PUT update | Per contract | True idempotency and callbacks |
| Chunk upload | Per protocol | Session, offset, checksum |

Attempt counts are illustrative; different systems have different SLAs and upstream rate limits. Tests must measure total elapsed time, not merely verify an eventual HTTP 200.

## 22. Layered Deadlines: Test the Exact Phase Being Protected

| Timeout | Phase | Corresponding fault |
| --- | --- | --- |
| DNS resolution | Resolving hostname | Controlled resolver/DNS test fixture |
| Pool acquire | Waiting for connection from pool | Small pool with multiple slow requests |
| TCP connect | Establishing new connection | Controlled SYN drop/blackhole |
| TLS handshake | Negotiating TLS | Server TLS stall, certificate failure |
| Request write | Sending upload body | Server stops reading, buffers fill |
| Response headers | Waiting for status/headers | Server accepts then stays silent |
| Response idle/read | No response bytes for a duration | Pause mid-body |
| Overall deadline | Full operation, retries, decode | Slow trickle or retry chain |
| Freshness policy | Is data still business-valid? | 200 with stale timestamp |

**Never assume** library A's `readTimeout` equals library B's `responseTimeout`. Identical 500 ms settings do not necessarily guard the same phase. Measure and document for your exact runtime/version.

### Deadline Nesting Order

Suppose an operation has a 2-second total deadline; if the client allows 1s connect, 1s response, and 2 retries, total execution can vastly exceed 2 seconds without an outer budget. Tests should confirm:

- No retry starts when remaining budget cannot cover backoff + attempt.
- Pool acquire timeout is not nonsensically larger than the total deadline.
- Caller cancellation prevents new attempts.
- Attempt count stays bounded when the upstream consistently responds slowly.
- No new timeout exception masks an already-identified integrity or contract violation.

## 23. Connection Pool Saturation and Body-Leak Failures

Suppose a pool allows only 2 connections, yet 10 requests hold unread body streams open. Subsequent requests queue on pending acquisition. That is a **resource ownership** bug, not simply a slow upstream.

Illustrative Reactor Netty configuration for discussion:

~~~java
import java.time.Duration;
import reactor.netty.resources.ConnectionProvider;
import reactor.netty.http.client.HttpClient;

ConnectionProvider provider =
        ConnectionProvider.builder("fault-test-pool")
                .maxConnections(2)
                .pendingAcquireMaxCount(3)
                .pendingAcquireTimeout(Duration.ofMillis(300))
                .build();

HttpClient transport = HttpClient.create(provider);
~~~

Test:

1. Local server returns slow bodies, intentionally holding a few exchanges open.
2. Launch N concurrent requests exceeding connections + pending queue.
3. Verify acquire timeout/rejection or backpressure per policy.
4. Cancel/close all open responses.
5. Verify active/pending counts drop and the next request works.
6. Dispose the **test-owned provider** in teardown.

Do not use connection count to infer concurrency when HTTP/2 is enabled: multiplexed streams change the model. If proving HTTP/1.1 pool saturation, pin protocol/version and verify the server actually speaks HTTP/1.1.

### Testing That Broken Connections Are Not Reused

After a socket resets mid-body, send another valid request to the upstream:

- The new request must succeed once upstream has recovered.
- The pool must not hand out the closed/broken connection as healthy.
- Do not create a fresh pool per attempt to hide leaks.
- Do not keep the pending queue blocked past its deadline.

If the transport has automatic retry on stale connections, tests must observe actual wire attempts and ensure method/idempotency suitability.

## 24. Proxy, TLS, and DNS Are Distinct Faults

In environments using proxies/mTLS, the path adds stages:

~~~text
Client -> HTTP proxy -> CONNECT tunnel -> TLS upstream -> HTTP response
~~~

Tests must distinguish:

- Proxy TCP refused vs. upstream origin TCP refused.
- Proxy returning HTTP 407 demanding proxy credentials vs. upstream 401.
- TLS hostname/SAN mismatch and untrusted CA must **fail closed**, never disable verification.
- Rejected mTLS client cert must fail even though the HTTP endpoint exists.
- Slow TLS handshake must be tested in the connect/handshake phase, not just by delaying the HTTP response.
- Cross-host redirects must not leak `Authorization` or `Proxy-Authorization`.
- DNS caching and connection reuse can cause a "DNS failure" test to perform no fresh lookup at all.

Never use production private keys/tokens in tests. Use a test CA/certificates created solely for fixtures. Configure test hostnames and truststores properly so TLS config mistakes are not confused with response timeouts.

## 25. Observability for Fault Injection

Measured states must reflect truth, never turning TCP failures into HTTP 500:

| Fault | Real HTTP status? | Metric/log to record |
| --- | --- | --- |
| Refused | No | `CONNECT_REFUSED` |
| Connect timeout | No | `CONNECT_TIMEOUT` |
| Slow headers timeout | No complete status | `RESPONSE_TIMEOUT` |
| HTTP 503 | Yes: 503 | `UPSTREAM_UNAVAILABLE` |
| HTTP 429 | Yes: 429 | `RATE_LIMITED` + `Retry-After` policy |
| Mid-body reset | Possibly 200 headers seen | `RESPONSE_INCOMPLETE` + `bytesReceived` |
| Truncated artifact | Possibly 200 | `INTEGRITY_FAILURE`, do not publish |
| Caller cancel | Not necessarily | `CANCELLED`, never fake as upstream 5xx |
| Retry recovery | Multiple HTTP attempts | Overall operation success and attempt failures separately |

Never put full URLs, query tokens, user IDs, tenants, correlation IDs, or raw exception messages into metric tags. Use URI templates and low-cardinality error categories; place `correlationId` in redacted logs/traces.

### Testing That Logging Does Not Leak Secrets

A test can send `Authorization` with sentinel `test-sensitive-token`, inject HTTP 503 or connection reset, and assert captured logs/traces do not contain the sentinel. Never dump raw error bodies containing PII into public APIs. When requests fail after HTTP 200 headers, track **body completion** instead of measuring only time-to-headers, otherwise dashboards report false successes.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using HTTP 503 to fake connect timeout | Tests the wrong phase | Inject fault at the exact layer |
| Calling an unused localhost port expecting timeout | Usually refuses fast | Assert connect failure only; timeouts need controlled blackholes |
| Using a "non-existent" IP | CI/VPN/firewalls behave differently | Local fixture or network sandbox |
| 510 ms delay, 500 ms timeout | Flaky due to scheduling jitter | Wider margin |
| Asserting exact exception message text | Varies by OS/JDK/library | Assert error category and invariants |
| Asserting only HTTP 200 | Misses incomplete bodies | Read completely, verify length/checksum |
| Relying solely on `Content-Length` | Matching length can still carry wrong bytes | Trusted digest/schema |
| Using `readAllBytes` on large files | OOM | Streaming, `maxBytes` |
| Not shutting down mock servers | Port/thread leaks | `try`/`finally` or `@AfterEach` |
| Fixture handles 1 request while client retries | Next attempt hangs | Disable retries or prepare fixture for all attempts |
| Returning `Mono.error` in mock only | Never tests sockets/pools | Real transport + local server |
| Testing slow headers only | Misses slow bodies | Body delay/dribble/truncation |
| Having idle timeout only | Slow trickle runs forever | Overall deadline |
| Asserting TCP RST text across Windows/Linux | Socket behavior differs | Platform-aware assertions |
| Retrying POST after unknown response | Duplicate transactions | Idempotency key/reconciliation |
| Skipping post-error cleanup tests | Pool leaks | Track streams/active/pending |
| Conflating 503 with reset | Wrong retries/alerts | Error classification |
| Retrying past deadline | Amplification and slow CI | Single end-to-end budget |

## 27. Comprehensive Test Matrix

| ID | Phase | Fault | Assertion |
| --- | --- | --- | --- |
| C01 | DNS | Fails to resolve | DNS category, no HTTP status |
| C02 | TCP connect | Port refused | Fails fast, do not assert timeout |
| C03 | TCP connect | Controlled SYN drop | Connect timeout |
| C04 | Proxy | Proxy rejects | Classified as proxy error |
| C05 | TLS | Invalid cert | Fails closed |
| C06 | Upload | Server stops reading body | Write timeout/cancel, no unsafe retry |
| H01 | Headers | Accepts then sends no headers | Response deadline |
| H02 | Headers | Long fixed delay | No success returned |
| H03 | Headers | HTTP 503 | Exact status, not labeled reset |
| H04 | Headers | HTTP 429 + `Retry-After` | Budget policy |
| B01 | Body | Slow first byte | Body read/idle timeout |
| B02 | Body | Chunk dribble | Overall deadline |
| B03 | Body | Disconnect mid-body | Partial output not published |
| B04 | Body | `Content-Length` mismatch | Truncation detected |
| B05 | Body | Chunked missing terminator | Framing/protocol error |
| B06 | Body | No declared length | Expected checksum/size if contracted |
| B07 | Body | Truncated gzip | Decoder/checksum failure |
| B08 | Body | Complete bytes, wrong content | Checksum/schema failure |
| R01 | Retry | 503 then 200 | Exact attempt count |
| R02 | Retry | `Retry-After` exceeds deadline | Does not retry |
| R03 | Mutation | POST commits then response lost | No duplicate effect |
| X01 | Cancellation | Cancel mid-stream | Cleanup, no new retry |
| P01 | Pool | Open responses hold connections | Pending bound, recovery |
| P02 | Pool | Reset then follow-up request | Does not reuse broken connection |
| S01 | Shutdown | In-flight request | Bounded graceful shutdown |

A fast set of **smoke tests** can run on every PR; **fault tests** using raw TCP and OS-specific setups run in controlled CI environments; longer **soak tests** hunt connection leaks. Not every scenario must run on every commit, yet integrity and side-effect safeguards must take priority.

## 28. Designing Non-Flaky Tests in CI

~~~text
Unit:
  mapping, retry predicates, error taxonomy
  fake Clock/VirtualTimeScheduler for backoff logic
          |
          v
HTTP integration:
  WireMock + dynamic loopback port
  slow headers, 503, reset, body truncation
          |
          v
Raw TCP:
  Content-Length missing bytes, incomplete chunked
          |
          v
Network sandbox:
  deterministic connect blackhole, packet loss, TLS/proxy
          |
          v
Resource/soak:
  concurrency, reuse, pool acquire, graceful shutdown
~~~

**Mandatory rules:**

1. Ensure the server is listening before the client sends.
2. Use OS-allocated dynamic ports on loopback, never hardcoded ports.
3. Set deadlines on both the client and the JUnit test runner.
4. Separate fault delays from timeouts by wide margins; never assert exact millisecond clocks.
5. Reset server stubs/scenarios between tests; prevent cross-test state contamination.
6. Use thread-safe counters/latches when measuring attempts.
7. Clean up every fixture/server/provider/executor created by the test.
8. Never hit real services, send emails, or process real payments during fault injection.
9. When using virtual time for Reactor retry/backoff, remember it **does not speed up real TCP networking**.
10. On test failure, record request count/status/error category/cause chain sufficient for diagnosis without leaking credentials.

### `Thread.sleep` Is Not an Assertion

`Thread.sleep(500)` only pauses the test thread. It proves neither that an HTTP request was sent, nor that a response arrived, nor that a timeout policy worked. Use fault servers, signals/latches, and assert **outcomes, attempt counts, response bytes, and cleanup**.

## 29. Lab Exercise

**Scenario:** A Spring Boot application uses `RestClient` to call the Inventory API, `WebClient` to download streaming reports, JDK `HttpClient` to download artifacts, and POSTs to a Payment API through a proxy.

- Inventory GET has a 2-second overall deadline and up to 2 attempts for transient errors.
- Report stream sends one chunk every 500 ms yet must complete within 5 seconds.
- Artifacts have expected length and SHA-256 stored in a trusted manifest.
- Payment POST must never retry blindly if the response is lost after commit.

**Requirements:**

1. Diagram the connect, headers, body, decode, and cleanup timeline for each client.
2. Write tests distinguishing a refused port from a server that accepts and stays silent.
3. Use WireMock to create a delayed response and a 503-then-200 scenario.
4. Use raw TCP to send HTTP 200 `Content-Length: 1000` with only 100 bytes.
5. Ensure artifacts write to temp files and are never published if the digest mismatches.
6. Test that slow trickle cannot exceed the overall deadline.
7. Verify cancellation releases bodies and connection pools.
8. Simulate POST commit followed by socket loss; ensure zero duplicate side effects.
9. Propose metrics distinguishing `RESPONSE_INCOMPLETE` from HTTP 503.
10. Formulate a cross-platform Linux/Windows strategy without asserting OS-specific reset messages.

**Suggested solution:** Use WireMock on a local dynamic port and a raw TCP fixture; distinguish `connectTimeout` from response/idle/overall deadlines; HTTP 503 is an HTTP status, not an `IOException`; truncated response bodies must be rejected even with 200 headers. `WebClient` slow streams need workflow-wide deadlines and `DataBuffer` release on cancel. Files publish only after length + checksum verification. Payments require idempotency keys or reconciliation rather than assuming timeouts mean uncommitted work.

## 30. Self-Check Questions

1. How does connection refused differ from connect timeout?
2. Why is HTTP 503 not a TCP error?
3. Why is a server that accepts and stays silent not a connect timeout?
4. Which phases require separate timeouts?
5. With `BodyHandlers.ofInputStream()`, has `send()` finished reading the body?
6. Why can a slow trickle bypass idle timeouts?
7. How must HTTP 200 with a truncated body be handled?
8. Why is an exact `Content-Length` insufficient to prove integrity?
9. What is a chunked response missing its terminating chunk?
10. Without `Content-Length`, what is needed to know a file is complete?
11. Why avoid asserting exact `"Connection reset by peer"` across OSes?
12. When can a GET that resets mid-body be retried?
13. Why must a POST with a lost response never be retried unconditionally?
14. `Retry-After` is 30 seconds, remaining deadline is 2 seconds: what do you do?
15. Why is a timeout on `Flux<DataBuffer>` not always a total deadline?
16. Does `future.orTimeout()` guarantee the socket closes immediately?
17. When consuming `DataBuffer` directly, how is cancellation handled?
18. Why can a fake `ExchangeFunction` not test connection leaks?
19. Why use dynamic localhost ports in tests?
20. Why verify HTTP/1.1 vs. HTTP/2 when testing connection pools?
21. If logs show HTTP 200 yet the file is incomplete, what else must be measured?
22. Why avoid public "blackhole IPs" in general CI?

**Suggested answers:** (1) Refused gets a fast RST; timeout fails waiting to connect. (2) 503 is a valid HTTP response. (3) TCP connect already succeeded. (4) Pool, connect, TLS, upload, headers, read/idle, overall. (5) Not yet; caller must read the stream. (6) Each chunk resets the idle timer. (7) Fail integrity, never publish. (8) Right byte count can still carry corrupt content. (9) Incomplete response framing. (10) Expected size/checksum/end marker per contract. (11) Socket semantics depend on OS/transport. (12) GET is safe, budget remains, version/validator intact. (13) Server may already have committed. (14) Do not retry. (15) Gaps between `onNext` reset the timer. (16) Not guaranteed; explicit cancellation/cleanup needed. (17) Release buffered resources. (18) Opens no sockets. (19) Avoids port conflicts and external network dependency. (20) HTTP/2 multiplexes multiple streams. (21) Body completion, bytes, checksum, and overall operation outcome. (22) Routes/VPNs/firewalls can produce different failures.

## References

- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/): fixed delays, chunked dribble, and fault enums.
- [WireMock — JUnit Jupiter](https://wiremock.org/docs/junit-jupiter/): managing mock servers in JUnit 5.
- [Oracle Java 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): connect timeout, `BodyHandlers`, and response lifecycle.
- [Oracle Java 21 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): timeout semantics.
- [Oracle Java 21 — HttpConnectTimeoutException](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html): timeout establishing a connection.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient` and client configuration.
- [Spring Framework 6.2 — SimpleClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/6.2.10/javadoc-api/org/springframework/http/client/SimpleClientHttpRequestFactory.html): connect/read timeouts.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive resource cleanup and error handling.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html): `responseTimeout`, `ConnectionProvider`, and pool metrics.
- [Reactor Test — StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): reactive tests.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, idempotency, and statuses.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): framing, `Content-Length`, and chunked coding.

**Takeaway:** A reliable HTTP client must be tested with faults **before connect, after connect, before response headers, mid-body, and after HTTP 200**. Each fault requires proper timeouts, retries, and cleanup. Never publish unverified data; never assume a mutation did not execute merely because the client lost the response. Use deterministic local fixtures, assert invariants, and verify resource lifecycles so network faults never turn into business data corruption.
