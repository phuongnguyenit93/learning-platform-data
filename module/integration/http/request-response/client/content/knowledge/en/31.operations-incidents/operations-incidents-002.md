# Connection Refused, Connection Reset, and Broken Pipe

## 1. Three Easily Confused Network Errors Occurring at Different Stages

An HTTP client sends requests to the Inventory API and intermittently logs:

```text
java.net.ConnectException: Connection refused

java.net.SocketException: Connection reset

java.net.SocketException: Broken pipe
```

All three can appear as I/O errors, yet they describe different situations:

- **Connection refused:** the client cannot establish a TCP connection to the destination. Typically a TCP RST is returned immediately when the client sends SYN because there is no listener or a network policy actively rejects it.
- **Connection reset:** an active TCP connection/exchange in use is unexpectedly reset by the peer or an intermediary device. The client may already have sent the request, be reading the response, or be streaming the body.
- **Broken pipe:** the application is writing data to a socket that the other side has already closed/reset; the operating system reports the write operation cannot continue.

These are signals at the **TCP/socket layer**. On their own, they do not state:

- Whether the HTTP server received or processed the business request.
- Whether a POST created an invoice/payment/shipment.
- Whether the entire request body reached the server.
- Whether an immediate retry is safe.
- Whether the fault belongs to the application, load balancer, proxy, firewall, or provider.

This lesson belongs to the **Operations and Incidents** chapter of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module. The module covers designing reliable HTTP clients for service integration, from URI/headers/methods/responses to authentication, timeouts, retries, and connection management, practicing JDK HttpClient, Spring RestClient/WebClient, and testing abnormal network conditions.

After this lesson, you will be able to:

1. Distinguish refused, reset, and broken pipe from DNS, timeout, TLS, and HTTP status errors.
2. Explain the TCP handshake, FIN/RST, half-close, stale keep-alive, and connection pooling.
3. Diagnose errors by request phase, host/port, proxy, load balancer, and server logs.
4. Handle errors in JDK HttpClient, RestClient, and WebClient without hiding the root cause.
5. Design bounded retries, deadlines, idempotency, and replayable request bodies.
6. Reproduce errors using test servers/fault injection and build production runbooks.

> **Scope:** Examples use Java 17+, Spring Framework 6.x/Spring Boot 3.x, JDK HttpClient, and Reactor Netty. Exact exception classes/messages depend on the OS, JDK, HTTP connector, TLS provider, and where the error originates. This article describes an analytical approach and does not treat a single exception string as sole proof of root cause.

## 2. Quick Map: Does the Error Happen Before or After the TCP Connection Forms?

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant N as Network / Proxy
    participant S as Server
    C->>N: TCP SYN
    alt No listener / reject
        N-->>C: TCP RST
        Note over C: Connection refused
    else TCP handshake succeeds
        N->>S: SYN / SYN-ACK / ACK
        C->>S: HTTP request bytes
        alt Peer or middlebox resets connection
            S--xC: TCP RST
            Note over C: Connection reset
        else Peer closes socket then client writes
            S-->>C: TCP FIN
            C->>S: Write to closed socket
            Note over C: Broken pipe / write failure
        else Normal response
            S-->>C: HTTP response
        end
    end
```

The diagram provides intuition; not every packet trace follows that exact simple order. An RST can originate from a server process, kernel, firewall, or proxy; a FIN can arrive before the application detects the socket is no longer usable. With TCP, an error may be detected **on an I/O operation after the peer closed**, not necessarily the instant FIN/RST arrives.

### 2.1. Comparing the Symptoms

| Symptom | When typically seen | What it says | What it does not prove |
| --- | --- | --- | --- |
| Connection refused | `connect()`/TCP handshake | Cannot connect to destination socket | Does not prove the provider business service received the request |
| Connection reset | After connection starts or during data exchange | Connection was unexpectedly reset | Does not tell how far the server processed the request |
| Broken pipe | While writing request/body | Write to a closed/unusable connection | Does not prove the request was not processed |
| Connect timeout | Waiting too long for handshake | Connect outcome not received in time | Not the same as refused; packets may be dropped/filtered |
| Read/response timeout | Sent or waiting too long for response | Data not received within timeout policy | Does not prove the server did not process it |
| DNS failure | Before TCP connect | Host could not be resolved | Not refused/reset |
| TLS handshake failure | After TCP connect | TLS negotiation/trust/identity failed | Not HTTP 401/403 |
| HTTP 502/503/504 | Receiving HTTP response | Gateway/server returned status | Not a TCP socket exception at the caller |

### 2.2. Classification by Layer

```text
DNS:
  UnknownHostException / resolver error

TCP connect:
  ConnectException / connection refused / connect timeout

Established TCP I/O:
  SocketException: connection reset / broken pipe

TLS:
  SSLHandshakeException / certificate / protocol failure

HTTP:
  401 / 403 / 429 / 502 / 503 / 504

Application contract:
  JSON decode / validation / business error
```

A gateway can turn an upstream TCP failure into HTTP 502/503 for the client. In that case the caller sees an HTTP response while the gateway logs hold the original socket exception. You must identify **at which hop the exception occurred**.

## 3. TCP Lifecycle: SYN, ACK, FIN, and RST

HTTP/1.1 typically runs over TCP (unless using another transport); HTTP/2 can also run over TCP/TLS. To read socket errors, you must understand connection lifecycles:

### 3.1. Three-Way TCP Handshake

```text
Client                         Server
  | -------- SYN -------------> |
  | <------ SYN + ACK --------- |
  | -------- ACK -------------> |
  |                              |
  |       TCP established        |
```

After the handshake, both sides can send bidirectional byte streams. TCP knows nothing about HTTP requests, JSON, invoices, or business transactions; it only delivers ordered bytes.

### 3.2. Graceful Close with FIN

FIN signals that one side has no more data to send in that direction. TCP supports half-close: one direction has ended while the other direction can still send/receive data until fully closed.

```text
Client                         Server
  | -------- FIN -------------> |
  | <-------- ACK -------------- |
  | <-------- FIN -------------- |
  | -------- ACK -------------> |
  |       connection closed     |
```

In HTTP keep-alive practice, the server may close an idle connection with FIN to free resources. The client pool might not update its state in time or the FIN may still be in flight to the client; the next borrow can hit a race if the stale connection is reused.

### 3.3. Abort/Reset with RST

RST resets the connection immediately rather than gracefully closing it. It can be sent when:

- A port with no listener receives a SYN.
- A process/server performs an abortive socket close.
- A firewall/security appliance rejects via TCP reset.
- A load balancer/proxy no longer has a valid backend/connection.
- A peer receives a segment invalid for its state machine or connection state is lost.
- A middlebox expires state/times out and actively resets.

RST can occur before or after the client has sent part of the request. **A TCP reset is not a business transaction boundary.**

### 3.4. FIN and RST Are Not Synonymous

| FIN | RST |
| --- | --- |
| Gracefully signals closing the send direction | Aborts/resets the connection |
| Data may still be read in the reverse direction | Subsequent I/O operations normally fail |
| Common on keep-alive idle timeouts | Common on aborts, policy rejects, or corrupted connection state |
| Can create a stale pooled socket race | Can cause an immediate reset on read/write |

Do not lump everything into a generic “peer closed connection” error category if your runbook needs to distinguish graceful close, reset, timeout, and stale-pool reuse.

## 4. Connection Refused: TCP Connect Finds No Suitable Listener

`Connection refused` usually occurs before any HTTP request is sent. The client calls `connect()` to an IP/port; the target system or network path returns a rejection response, typically an RST.

### 4.1. Common Causes

1. The HTTP server has not started or crashed/restarted.
2. The service is listening on a different port than the client calls.
3. The process binds only to `127.0.0.1` while the client connects via an interface/container IP.
4. Docker/Kubernetes Service `targetPort`/port mapping is wrong.
5. Pod is not ready or has no healthy endpoints.
6. Firewall/network policy actively rejects traffic.
7. Load balancer/proxy has no listener on the configured port.
8. DNS resolves to a stale address or wrong environment.
9. Service mesh sidecar/proxy is not ready or listener config mismatches.

### 4.2. Connection Refused vs Timeout

- **Refused:** fast rejection response; typically the client learns the port/connection is not accepted.
- **Timeout:** SYN or handshake gets no result within the wait window; packets may be dropped, blackhole-routed, silent-dropped by a firewall, congested, or the host unresponsive.

A firewall can `REJECT` (client gets refused/reset) or `DROP` (client waits until timeout). An exception alone cannot conclusively prove a firewall blocked traffic.

### 4.3. JDK HttpClient Example

```java
import java.net.ConnectException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("http://127.0.0.1:18081/health"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

try {
    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
    System.out.println(response.statusCode());
} catch (ConnectException error) {
    // Destination refused the TCP connection.
    // No HTTP response exists for this attempt.
    throw new IllegalStateException(
            "Inventory endpoint refused connection", error);
} catch (InterruptedException error) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Call interrupted", error);
} catch (java.io.IOException error) {
    throw new IllegalStateException("HTTP I/O failed", error);
}
```

`ConnectException` may be wrapped inside another `IOException` depending on JDK/transport; in production, inspect the cause chain and classify by exception types/phase. Do not parse message strings as the sole source of truth.

### 4.4. Refused Can Happen Due to Wrong Host Config Even When the Service Is Healthy

Example:

```text
Provider service listens:
  10.20.4.18:8443

Client accidentally calls:
  10.20.4.18:8080

Result:
  Connection refused
```

Check scheme/host/port, container service mapping, listener binding, and DNS before changing timeouts or retry policies.

## 5. Connection Reset: Connection Aborted During Data Exchange

`Connection reset` typically indicates a TCP RST was received or the connection state was reset. It can happen:

- Right after a successful connect but before the request.
- While sending request headers/body.
- After the server receives the full request but before sending the response.
- While the client reads response headers/body.
- When a proxy/load balancer closes a connection the client is still using.

**When the client detects the error is not necessarily when the cause happened.** An RST may have arrived earlier and only surface on the next read.

### 5.1. Common Causes

| Group | Scenario |
| --- | --- |
| Server process | Crash, forced socket close, restart/deploy |
| Server limits | Out of workers/resources, request/body exceeds limit, or policy abort |
| Load balancer | Backend removed, idle timeout, connection draining, reset policy |
| Reverse proxy | Upstream reset, proxy timeout, upstream pool exhausted |
| Firewall/NAT | Connection state expired or device actively reset |
| Network path | Packet loss/state mismatch, failover, route/interface change |
| Protocol | Client/server disagree on HTTP framing/protocol behavior |
| Stale pool | Client reuses keep-alive socket already closed by peer/middlebox |
| TLS termination | TLS proxy/LB closes/resets connection during exchange |

Not every connection reset is a “server crash.” Correlate timestamps, source/destination IP:port, load balancer target health, proxy upstream logs, and packet captures when needed.

### 5.2. Did the Server Process the Request?

Suppose the client sends a POST:

```text
Client                  Billing API
  | ---- POST headers ----> |
  | ---- request body ----> |
  |                         |  Create invoice
  | <----- TCP RST ---------X
  |
  | Client sees: connection reset
```

The server may have committed the invoice while the response was reset before reaching the client. The client **cannot deduce the business outcome from a reset**.

This is an unknown-outcome state:

- Do not assume the request failed.
- Do not issue a new POST with a different idempotency key.
- Query the operation using a business/idempotency key if the provider supports it.
- Retry only if the operation is idempotent or the provider guarantees idempotency.
- If it cannot be determined, route to reconciliation/manual review per business policy.

### 5.3. Large or Streaming Request Bodies

Reset during upload can happen after the client sends part of the body:

- Provider enforces a request size limit.
- Gateway closes requests exceeding quota/time limits.
- Client streams the body slower than timeout policy allows.
- Server stops receiving the body because the request was canceled.
- Connection is reset mid-upload.

Do not auto-retry a non-replayable body stream (an already-consumed file/network stream). If retrying is required, you need a re-openable body source, correct content length/framing, and enough remaining deadline.

### 5.4. HTTP/2 Stream Reset Differs from TCP Connection Reset

HTTP/2 multiplexes multiple streams over one TCP connection. A single stream can be reset via HTTP/2 `RST_STREAM` while the TCP connection stays alive and other streams keep working.

| Event | Blast radius |
| --- | --- |
| HTTP/2 `RST_STREAM` | One stream/request |
| HTTP/2 `GOAWAY` | Signals connection accepts no new streams; in-flight streams follow last-stream-id |
| TCP RST | Entire TCP connection; all streams on the connection may be affected |
| TLS connection close | Corresponding TLS/TCP channel |

Do not call every HTTP/2 stream failure a TCP reset. Connectors may translate protocol-specific resets into exception messages like `stream reset` or generic `IOException`; use transport metrics/logs to identify the layer.

### 5.5. A Gateway Can Return HTTP 502 Instead of a Reset

If the caller connects to a gateway, the gateway may:

- Keep the client connection open and return HTTP 502/503/504.
- Reset the client-side TCP connection.
- Reset the upstream connection while turning it into an HTTP response.

The caller only sees the status or socket error of the **client → gateway hop**. To find a gateway → provider failure, inspect gateway logs/metrics. Traces need spans for each hop in multi-proxy architectures.

## 6. Broken Pipe: Client Writes to a Closed Socket

`Broken pipe` is typically a write-side error: the application/transport attempts to send bytes, but the peer has closed the connection or the connection is no longer valid. On POSIX, writing to a closed pipe/socket can return `EPIPE`; Java usually wraps this in `SocketException`, though OS/JDK may report another message such as `Connection reset by peer`.

### 6.1. Typical Keep-Alive Scenario

```mermaid
sequenceDiagram
    participant C as HTTP Client Pool
    participant S as Server
    C->>S: Request A
    S-->>C: Response A
    Note over C,S: Connection idle in keep-alive pool
    S-->>C: FIN (idle timeout)
    Note over C: Socket appears reusable until close state is processed
    C->>S: Request B bytes
    Note over C: Broken pipe / reset while writing
```

This is a common race: the server/load balancer idle timeout is shorter than the client pool idle policy. The connection was closed on the peer, yet the client borrows it from the pool before detecting the closure.

### 6.2. Common Causes

1. Client reuses a stale keep-alive connection after server/LB idle timeout.
2. Server closes connection after response while client continues uploading/writing.
3. Client uploads a large body and server aborts due to validation/size/quota.
4. Caller cancels request while producer keeps writing to the body stream.
5. Proxy/load balancer has closed the upstream connection.
6. Network reset already happened and the subsequent write surfaces the error.
7. Application uses a streaming body publisher that ignores cancellation/backpressure.

### 6.3. Broken Pipe Does Not Prove the Server Did Not Receive the Request

If the body was partially or completely sent, the server may have received/committed the data. A TCP ACK confirms bytes were received by the remote TCP stack; it does **not** confirm the application parsed or committed the business transaction. If the client sees a broken pipe on a later write, part of the operation may have occurred.

### 6.4. Separating Body Producer and Socket Writer

In WebClient/JDK streaming:

- The body producer can continue emitting after downstream cancels if not cleaned up properly.
- Connectors may report `AbortedException`, `PrematureCloseException`, `IOException`, or Netty errors depending on version.
- `doFinally(CANCEL)` only reports that the reactive subscription was canceled; verify the upstream producer stops and pooled buffers are released.
- Do not retain an `InputStream`/`DataBuffer` after the request lifecycle ends.

## 7. Stale Keep-Alive Connections and Connection Pools

Connection pooling enables reuse of TCP/TLS connections, reducing handshakes and latency. However, pooled sockets can go stale because a server, proxy, NAT, or load balancer closes idle connections without immediate notice to the client.

### 7.1. Idle Timeouts Must Be Coordinated Across Hops

Example:

```text
Client pool max idle:        90 seconds
Load balancer idle timeout:  60 seconds
Server keep-alive timeout:   75 seconds
NAT state timeout:           55 seconds
```

In this example, the NAT can expire connection state after 55 seconds, earlier than the client expects to reuse it. When the next request uses the stale socket, the client may get a reset/broken pipe.

These are illustrative values; proper configuration must be based on documentation and measurements for every hop.

### 7.2. Measures to Reduce Stale Connections

- Set client pool max idle lower than the shortest known idle timeout along the path, with a safety margin.
- Use idle connection eviction/validation if supported by the transport.
- Set max connection lifetime matching DNS/service discovery/LB draining.
- Honor server keep-alive hints when supported by the client library.
- Enable TCP keepalive where appropriate, remembering TCP keepalive does not replace HTTP pool idle eviction.
- Ensure response bodies are always consumed/closed so connections return cleanly to the pool.
- Recreate clients/pools per lifecycle when endpoint/certificate/network config changes.

### 7.3. TCP Keepalive vs HTTP Keep-Alive

| HTTP persistent connection | TCP keepalive |
| --- | --- |
| Allows multiple HTTP exchanges to reuse one connection | Probes TCP peer when connection is idle per OS timer |
| Managed in HTTP client/server/proxy | Managed in TCP socket/kernel |
| Pool idle timeout/keep-alive timeout | Probe interval/count/time |
| Does not necessarily send packets when idle | Can send probe packets |

TCP keepalive can detect some dead peers, but usually has long timers and depends on OS/network. It does not guarantee detecting every stale state before the next write and cannot replace pool validation/idle timeouts.

### 7.4. Max Connection Lifetime Is Not Idle Timeout

- **Idle timeout:** time a connection sits unused.
- **Max lifetime:** total age of the connection since creation, even if actively used.
- **Connect timeout:** time to establish a new connection.
- **Response timeout:** limit waiting for response/read per transport.

Setting max lifetime too aggressively increases TCP/TLS handshake churn; setting it too high retains old connections after DNS/LB topology changes. Choose based on provider behavior, TLS cost, and metrics.

## 8. Diagnosis: Tracing from Exception to Network Hop

Do not start by increasing timeouts or enabling retries. First, gather a **failure fingerprint** that can be correlated between client and server.

### 8.1. Failure Fingerprint

| Field | What to record |
| --- | --- |
| Timestamp | UTC time, ms/us precision depending on telemetry |
| Provider | Fixed alias such as `inventory`, `billing` |
| Destination | Redacted or allowlisted host/port; never log credentials/query secrets |
| Resolved IP | Actual IP connected to if exposed by transport |
| Proxy/LB hop | Proxy name/route/cluster/backend pool |
| HTTP method/route | Method + route template, no raw identifiers |
| Protocol | HTTP/1.1 or HTTP/2, TLS version if available |
| Request phase | Pool acquire, connect, TLS, write, response headers, body read |
| Exception chain | Top-level class and cause class chain |
| Retry | Internal logical call ID, attempt number, max attempts |
| Timing | Pool wait, connect, TLS, first byte, full body, total |
| Outcome | HTTP response, transport failure, timeout, cancelled, unknown |
| Deployment | Client build, JDK, connector version, pod/instance |

Do not log raw request/response bodies, Authorization, cookies, API keys, client secrets, private keys, or URLs with sensitive queries. Use a validated correlation ID to join client spans with proxy/provider logs.

### 8.2. Per-Error Checklists

**Connection refused**

1. Confirm the final hostname and port the client used.
2. Check DNS/resolved IP, listener process, and bind address.
3. Check container port mapping/Service targetPort/endpoint readiness.
4. Check whether firewall/network policy uses REJECT or DROP.
5. Check proxy/service mesh listener and load balancer frontend.
6. Correlate timestamps with pod restarts/deployments/readiness transitions.

**Connection reset**

1. Identify whether the error happened during connect, write, or read.
2. Check how many request body bytes were sent and whether response headers/body were received.
3. Inspect proxy/LB/server reset counters, idle timeouts, max connection age, and backend draining.
4. Check stale pools, HTTP protocol, and TLS termination.
5. Compare whether only one pod, one backend IP, one AZ, or all instances are affected.
6. If needed, take packet captures on client and server/proxy to find the RST direction.

**Broken pipe**

1. Check whether the client was writing headers or body; is the body producer streaming?
2. Compare pool idle timeout against server/LB/NAT timeouts.
3. Check whether the connection was just borrowed after a long idle period.
4. Check whether the server closed early due to body size, auth, validation, rate limit, or timeout.
5. Verify cancellation/body publisher and response cleanup.
6. Treat POST outcomes as unknown before retrying.

### 8.3. Cause Chains in Java

```text
RestClient:
  ResourceAccessException
    -> IOException
      -> SocketException: Broken pipe

WebClient:
  WebClientRequestException
    -> IOException / Netty transport exception
      -> connection reset / premature close

JDK HttpClient:
  IOException / ConnectException / SocketException
```

These are illustrative shapes, not fixed exception trees. An exception may hold suppressed exceptions; causes vary by connector and JDK.

### 8.4. Classify by Cause Type, Not Exact Message

```java
import java.net.ConnectException;
import java.net.SocketException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;

enum NetworkFailure {
    DNS,
    CONNECT_REFUSED_OR_FAILED,
    SOCKET_RESET_OR_WRITE_FAILURE,
    SOCKET_TIMEOUT,
    OTHER_IO
}

static NetworkFailure classify(Throwable error) {
    for (Throwable cause = error;
         cause != null;
         cause = cause.getCause()) {
        if (cause instanceof UnknownHostException) {
            return NetworkFailure.DNS;
        }
        if (cause instanceof ConnectException) {
            return NetworkFailure.CONNECT_REFUSED_OR_FAILED;
        }
        if (cause instanceof SocketTimeoutException) {
            return NetworkFailure.SOCKET_TIMEOUT;
        }
        if (cause instanceof SocketException) {
            return NetworkFailure.SOCKET_RESET_OR_WRITE_FAILURE;
        }
    }
    return NetworkFailure.OTHER_IO;
}
```

The names `CONNECT_REFUSED_OR_FAILED` and `SOCKET_RESET_OR_WRITE_FAILURE` are intentionally broad: `instanceof ConnectException` alone does not distinguish all refused/route/connect failures; `SocketException` does not separate reset, broken pipe, closed channel, and other socket errors. Add **phase telemetry, transport-specific exception types, and OS/proxy evidence** before assigning an exact root-cause category.

Do not parse exception messages like `"Connection reset"`/`"Broken pipe"` for core retry logic. Messages change by locale, OS, JDK, native transport, and connector.

### 8.5. Packet Capture When Logs Are Not Enough

When packet-level evidence is required:

- Capture on the client side and a hop near the server if authorized.
- Filter by host/port/time window and connection tuple.
- Look for SYN retransmissions, SYN/RST, FIN, RST, retransmissions, and zero-window.
- Match sequence/ack numbers to verify the RST belongs to that exact TCP flow.
- Inspect TLS handshake alerts if TCP connects but TLS fails.

Packet captures may contain sensitive payloads/metadata; restrict access, retention, and capture scope. With TLS, HTTP payloads are encrypted; packet traces reveal handshake/timing/close behavior without decrypting business requests.

## 9. Handling in Spring RestClient

`RestClient` is a synchronous API. I/O errors are typically wrapped in `ResourceAccessException`; HTTP status errors are a separate branch handled by status handlers/`retrieve()`.

### 9.1. Separating Transport Exceptions and HTTP Status

```java
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.http.HttpStatusCode;

public Stock findStock(String sku) {
    try {
        return inventoryRestClient.get()
                .uri("/v1/stocks/{sku}", sku)
                .retrieve()
                .onStatus(
                        HttpStatusCode::isError,
                        (request, response) -> {
                            throw new InventoryHttpException(
                                    response.getStatusCode().value());
                        })
                .body(Stock.class);
    } catch (ResourceAccessException error) {
        NetworkFailure failure = classify(error);
        throw new InventoryTransportException(failure, error);
    }
}
```

`classify` is the illustrative helper from the previous section. `InventoryHttpException` and `InventoryTransportException` are application/domain-defined exceptions. HTTP 503 is a valid response from an HTTP hop; refused/reset is a transport failure on the hop the client uses. Do not merge both into one `catch` and retry them identically.

### 9.2. Do Not Catch and Return Fake Data

Avoid:

```java
try {
    return adapter.findStock(sku);
} catch (Exception ignored) {
    return new Stock(sku, 0); // dangerous: turns error into "out of stock"
}
```

A connection error does not prove inventory is zero. If caching/fallbacks exist, results must be clearly marked stale/degraded and allowed by domain policy. For payments/inventory reservations, failing closed is usually safer than fabricating business values.

### 9.3. Read Timeout and Connection Refused Do Not Mean the Same Thing

Connection refused is normally detected before the HTTP request is sent. Read timeout/reset/broken pipe can happen after the server received the request. Exception handlers must not rely on a generic `IOException` to assume a request can be safely replayed.

## 10. Handling in Spring WebClient and Reactor Netty

`WebClient` typically expresses transport errors via `WebClientRequestException` or Reactor Netty/Netty exceptions. HTTP 4xx/5xx become error signals only when using `retrieve()` with default status handling or `onStatus` policy; `exchangeToMono()` offers finer response control.

### 10.1. Distinguishing HTTP Status from Transport Failure

```java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

public Mono<Stock> findStock(String sku) {
    return inventoryWebClient.get()
            .uri("/v1/stocks/{sku}", sku)
            .retrieve()
            .bodyToMono(Stock.class)
            .onErrorMap(
                    WebClientRequestException.class,
                    error -> new InventoryTransportException(
                            classify(error), error));
}
```

This example does not catch every `RuntimeException`. If the mapper receives `WebClientResponseException` for HTTP 503, it preserves the separate HTTP error path. Depending on connector, some transport exceptions may be wrapped inside other exception types; test the actual cause chain.

### 10.2. Body Streams Must Be Consumed or Released

When using `exchangeToMono()` or low-level operations, the application is responsible for handling bodies properly. Leaving response bodies unconsumed/unreleased can prevent pooled connections or buffers from being reused/released as expected. Use safe body extraction APIs or explicitly drain/release per Spring/Reactor Netty version.

### 10.3. Cancellation Does Not Guarantee the Remote Operation Stopped

Reactive cancellation can close the local exchange, yet the server may have already received/committed the request. When a caller cancels a POST, the business outcome can still be unknown. Cancellation signals local demand only; idempotency/reconciliation is required for side effects.

## 11. Handling in JDK HttpClient

JDK `HttpClient` reuses connections internally per client instance; therefore, create and reuse clients per lifecycle. Do not create a new client per request to avoid stale connections: doing so increases TCP/TLS handshakes, socket churn, and resource pressure.

### 11.1. Handling Connection Refused and Other I/O Errors

```java
import java.io.IOException;
import java.net.ConnectException;
import java.net.SocketException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

HttpResponse<String> execute(
        HttpClient client, HttpRequest request)
        throws InterruptedException {
    try {
        return client.send(
                request, HttpResponse.BodyHandlers.ofString());
    } catch (ConnectException refused) {
        // Connect phase failed. No HTTP response from this attempt.
        throw new InventoryUnavailableException(
                "Inventory TCP connect failed", refused);
    } catch (SocketException socketFailure) {
        // May be reset, broken pipe, closed socket, or another socket error.
        // Do not assume that the provider did not process the request.
        throw new InventoryTransportException(
                classify(socketFailure), socketFailure);
    } catch (IOException ioFailure) {
        throw new InventoryTransportException(
                classify(ioFailure), ioFailure);
    }
}
```

Exceptions may be wrapped deeper inside `IOException`; the `classify` helper walks the cause chain. The application exceptions in the example are project-defined types.

### 11.2. Request Timeout and Connect Timeout Have Different Roles

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example/api/items"))
        .timeout(Duration.ofSeconds(4))
        .GET()
        .build();
```

- `connectTimeout` bounds the time to establish a new connection.
- `HttpRequest.timeout` is the request timeout per JDK API semantics; it is not the entire business deadline including queues, token acquisition, retries, and domain processing.
- When a connection is reused, connect timeout does not necessarily apply because no new TCP connect occurs.
- A timeout does not indicate whether the server processed a POST.

### 11.3. sendAsync and Cancellation

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

future.whenComplete((response, error) -> {
    if (error != null) {
        Throwable root = error;
        while (root.getCause() != null) {
            root = root.getCause();
        }
        logTransportFailure(root);
        return;
    }
    process(response);
});
```

If the caller exceeds its deadline, it can cancel the future per policy. However, future cancellation is not proof the server stopped processing the request; especially for POSTs, outcome reconciliation is needed. With `BodyHandlers.ofInputStream()`/streaming, close the body stream properly by lifecycle so network resources are not held.

### 11.4. Do Not Change Global System Properties to Fix One Provider

Do not adjust proxy, TLS trust, connection behavior, or timeouts via global system properties just to work around a single dependency. Create a dedicated `HttpClient` with its own proxy selector, SSLContext, connect timeout, and redirect policy for that provider. Global properties can affect other clients in the same JVM.

## 12. Retrying Refused/Reset/Broken Pipe: Retry Only When Proven Safe

Retrying is a **business + transport** decision, not a reflex every time `IOException` appears.

| Error | Request unsent? | Retry candidate? | Conditions |
| --- | --- | --- | --- |
| Connection refused on new connect | Normally no HTTP bytes sent | Possible | Deadline remains, endpoint likely recovers, bounded attempts |
| DNS failure | Not connected | Limited possibility | Transient DNS/config; do not infinitely retry wrong hostname |
| Connect timeout | No HTTP response | Limited possibility | Transient network, deadline and rate budget |
| Reset during upload | Part/all of body may be sent | Only when safe | Replayable body + idempotency |
| Reset reading response | Server may have processed | Only when safe | Idempotent operation or provider idempotency key |
| Broken pipe on write | Part of body may have arrived | Only when safe | Do not assume request uncommitted |
| HTTP 503/504 | HTTP response from hop | Per policy | Method semantics, Retry-After, idempotency |
| TLS certificate validation | HTTP not sent | Usually no | Fix trust/identity/config; retries do not fix bad certificates |

### 12.1. Retry Budget and Overall Deadline

A logical operation has a 4-second deadline:

```text
Overall deadline: 4,000 ms

Attempt 1:   900 ms
Backoff:     150 ms
Attempt 2: 1,200 ms
Remaining: 1,750 ms
```

The next attempt runs only if the remaining budget suffices for a meaningful attempt. Use exponential backoff with jitter, a small max attempts cap, and do not let caller retries stack on top of HTTP client/service mesh/gateway retries.

### 12.2. Retry Only Classified Transient Errors

Do not retry by default:

- Invalid hostname/base URL, wrong port, wrong auth configuration.
- Expired/untrusted/hostname-mismatched TLS certificate.
- Wrong API key, OAuth invalid_client/invalid_scope, 403 permission.
- HTTP 400/404/422 due to invalid request/business data.
- Contract decode/validation errors.
- Caller cancellation or exhausted overall deadline.

Connection refused can be a deploy race or an unready listener; a short retry may be reasonable for GET if the endpoint is undergoing a rolling restart, but it can never fix a wrong port configuration.

### 12.3. Idempotent Methods Do Not Mean Every POST Is Dangerous or Every GET Is Safe

HTTP semantics are the starting point:

- GET/HEAD are typically safe/idempotent by contract, though some legacy APIs have poorly designed side effects.
- PUT/DELETE are semantically idempotent, though implementation/provider contracts must be verified.
- POST is usually non-idempotent without an idempotency key.
- PATCH depends on the patch operation and provider semantics.

Retrying a request with a body also requires the body to be **replayable**. An already-read `InputStream`, a one-shot `Flux<DataBuffer>`, or an upload stream cannot be replayed merely because the method is idempotent.

### 12.4. Idempotency Key Must Be Stable per Logical Operation

```java
String idempotencyKey = command.operationId().toString();

HttpRequest request = HttpRequest.newBuilder()
        .uri(paymentUri)
        .header("Idempotency-Key", idempotencyKey)
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(jsonBody))
        .build();
```

Every retry of the same logical operation must use the same key and the same payload semantics. The provider must guarantee storing the result/idempotency window and returning the same outcome for duplicate attempts. Never generate a new UUID inside a retry loop.

### 12.5. Unknown Outcome and Reconciliation

If reset/broken pipe/timeout occurs after sending a POST:

1. Mark the outcome `UNKNOWN`; do not automatically map it to business failure.
2. Query the provider using the idempotency key or operation reference if the API supports it.
3. If the provider confirms it was not committed, retry per contract.
4. If already committed, return the stored result or continue the workflow.
5. If still undetermined, send to a reconciliation queue/manual review.

Do not issue a second payment/shipment/invoice “just to try again.”

## 13. Classified Retry Policy Example

A minimal retry wrapper for an idempotent GET operation:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public Stock findStockWithRetry(String sku, Deadline deadline) {
    int maxAttempts = 3;
    RuntimeException last = null;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        Duration remaining = deadline.remaining();
        try {
            return inventoryAdapter.findStock(sku, remaining);
        } catch (InventoryTransportException error) {
            last = error;
            if (!isRetryableConnectFailure(error)
                    || attempt == maxAttempts) {
                throw error;
            }

            long capMillis = Math.min(500L, 50L << (attempt - 1));
            long delayMillis =
                    ThreadLocalRandom.current().nextLong(capMillis + 1);
            Duration delay = Duration.ofMillis(delayMillis);
            if (deadline.remaining().compareTo(delay) <= 0) {
                throw new DeadlineExceededException(error);
            }
            sleepInterruptibly(delay);
        }
    }
    throw last;
}
```

This is pseudocode to complete in the application: `Deadline`, exception types, remaining-budget propagation, and `sleepInterruptibly` are abstractions in this lesson. A production retry implementation should use a scheduler/non-blocking backoff with WebClient instead of blocking the event loop; distinguish connect-refused from post-write reset; verify body replayability; record attempt metrics; and avoid backoff overflow.

### 13.1. Do Not Retry Every SocketException

```java
boolean isRetryableConnectFailure(
        InventoryTransportException error) {
    return error.failure()
            == NetworkFailure.CONNECT_REFUSED_OR_FAILED;
}
```

This example allows retrying only classified connect failures. A reset/broken pipe after sending a POST is not automatically made a retry candidate. For GET, the policy may extend to reset/read failures if the body is replayable, deadline remains, and upstream failure is transient; verify provider semantics.

## 14. Diagnosing on Host Machines and in Container Environments

Run checks from the **same network namespace/container/pod** as the application whenever possible. Testing from a laptop does not prove the pod shares the same route, DNS, firewall, or proxy.

### 14.1. Checking Port Listeners on Windows

```powershell
# Test TCP reachability to the destination
Test-NetConnection inventory.example.com -Port 8443

# Inspect local listening TCP sockets
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess

# Inspect process that owns a port
Get-NetTCPConnection -LocalPort 8443 |
    Select-Object LocalAddress, LocalPort, State, OwningProcess
```

`TcpTestSucceeded = False` does not distinguish refused from timeout or routing/firewall failures on its own; inspect `PingSucceeded`, DNS resolution, and packet evidence. Blocked ICMP ping does not prove a TCP port is unreachable.

### 14.2. Checking Port Listeners on Linux

```bash
# Listening sockets and owning processes (permissions may be required)
ss -lntp

# Connections to a destination port
ss -tan '( dport = :8443 or sport = :8443 )'

# Process listening on a port
lsof -nP -iTCP:8443 -sTCP:LISTEN
```

Absence of a listener in the inspected network namespace is useful evidence for connection refused. Containers can listen in their own namespaces; host and container namespaces do not necessarily share the same view.

### 14.3. Using curl to Separate TCP Connect and HTTP Response

```bash
curl -v \
  --connect-timeout 2 \
  --max-time 5 \
  https://inventory.example.com/health
```

`curl -v` displays DNS/connect/TLS/HTTP progress. Do not pass API keys/passwords on the command line since shell history/process lists can expose secrets. Use a health endpoint with no sensitive data; limit output and do not enable verbose logging on production payloads.

### 14.4. Checking TLS After TCP Connect Succeeds

```bash
openssl s_client \
  -connect inventory.example.com:443 \
  -servername inventory.example.com \
  -brief
```

If TCP connect succeeds yet the certificate chain/hostname/protocol is invalid, investigate TLS trust/identity. `openssl s_client` does not fully replicate Java truststores, cipher policies, proxy paths, or mTLS client identities unless configured accordingly.

### 14.5. Checking Kubernetes Services/Endpoints

```bash
kubectl get svc -n integration
kubectl get endpoints -n integration inventory
kubectl get pods -n integration -o wide
kubectl describe pod inventory-xxxxxxxxxx -n integration
```

Compare Service `port`/`targetPort`, endpoint addresses, readiness, pod restarts, and events. Namespace/service/pod names in examples are placeholders; do not run cluster-mutating commands during read-only investigation.

### 14.6. Scoped Packet Capture

```bash
sudo tcpdump -nn -i any \
  'host 10.20.4.18 and tcp port 8443' \
  -w /tmp/inventory-connection.pcap
```

Packet capture may require administrator/root privileges and the file can contain metadata/payloads. Choose a narrow host/port/time window, protect the file, enforce retention limits, and follow operational policy. Never capture broad network traffic without justification.

### 14.7. Comparing Both Ends of a Connection

A client-side trace showing an RST does not identify who emitted the RST. Compare:

- Client pod → proxy/LB frontend.
- Proxy/LB → backend pod.
- Backend listener/process.
- Firewall/NAT state and idle timeouts.

If capturing only on the client, the source IP of the RST might be a middlebox or NAT address, not necessarily the application server.

## 15. Fault Injection: Reproducing Refused, Reset, and Broken Pipe

Network tests need control over when the server closes the connection. Do not just call `assertThrows(IOException.class)`; verify phase, request bytes, retries, outcome, and resource cleanup.

### 15.1. Connection Refused via Local Port with No Listener

In tests, pick an ephemeral port with no listener and call `HttpClient` against it. Avoid hardcoding a fixed port because another process might be using it:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.net.ServerSocket;
import java.net.ConnectException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class ConnectionRefusedTest {
    @Test
    void unusedLocalPortCannotAcceptConnection()
            throws Exception {
        int port;
        try (ServerSocket reservation = new ServerSocket(0)) {
            port = reservation.getLocalPort();
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .build();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "http://127.0.0.1:" + port + "/health"))
                .timeout(Duration.ofSeconds(2))
                .GET()
                .build();

        IOException error = assertThrows(
                IOException.class,
                () -> client.send(
                        request,
                        HttpResponse.BodyHandlers.ofString()));

        assertTrue(hasCause(error, ConnectException.class));
    }

    private static boolean hasCause(
            Throwable error, Class<? extends Throwable> type) {
        for (Throwable current = error;
             current != null;
             current = current.getCause()) {
            if (type.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

This is a local test; between closing the reservation and client connect there is a tiny race if another process grabs the port. In isolated CI, confirm the port has no listener. Exceptions may be wrapped, so test the cause chain rather than an exact top-level exception.

### 15.2. Server Actively Resets via SO_LINGER(0)

A test server can accept a connection, read the request, and then close the socket abortively:

```java
import java.net.ServerSocket;
import java.net.Socket;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

ExecutorService serverThread = Executors.newSingleThreadExecutor();
ServerSocket listener = new ServerSocket(0);
int port = listener.getLocalPort();

Future<?> resetTask = serverThread.submit(() -> {
    try (Socket accepted = listener.accept()) {
        accepted.setSoTimeout(1_000);
        int firstByte = accepted.getInputStream().read();
        if (firstByte < 0) {
            throw new IllegalStateException("Client sent no request bytes");
        }
        accepted.setSoLinger(true, 0);
        // Closing with zero linger requests an abortive TCP close.
    } catch (IOException error) {
        throw new UncheckedIOException(error);
    }
});

try {
    // Call the HTTP client under test using the local listener port.
    // Assert the expected transport failure, then verify the server task.
    resetTask.get(2, TimeUnit.SECONDS);
} finally {
    listener.close();
    serverThread.shutdownNow();
}
```

`SO_LINGER(true, 0)` typically asks the OS to send an RST on socket close; exact client exception and timing depend on bytes, buffering, scheduling, and OS. Use this test to create a controlled reset rather than asserting every runtime throws the exact string `Connection reset`.

### 15.3. Creating a Broken-Pipe/Write-After-Close Test

Broken pipe is often hard to force portably into one exact exception because the client/OS may buffer writes, emit RST, or discover the error on the next read. A reliable test:

1. Server accepts connection and reads request headers.
2. Server closes/resets socket before the client finishes sending a large body.
3. Client uses a streaming request body large enough for multiple writes to occur.
4. Record the exception chain, bytes emitted by producer, and bytes read by server.
5. Assert the request fails at the transport layer and resources are cleaned up.

Do not hardcode an assertion on the exact `"Broken pipe"` message across all OSes. Accept equivalent transport outcomes (reset/write failure) while preserving phase and evidence.

### 15.4. MockWebServer/WireMock and Proxy Fault Tools

Test servers/proxies can simulate:

- Disconnect immediately upon accept.
- Disconnect after receiving the request.
- Close mid-response body.
- Delay response headers/body.
- Hold connection idle then close.
- Return 502/503/504 or redirect.
- Proxy upstream reset and proxy timeout.

Select compatible versions/dependencies; inspect the tool's specific fault policy API. An HTTP mock server does not automatically simulate full DNS failures, kernel TCP behavior, NAT expiry, or TLS/mTLS failures.

### 15.5. Testing Stale Pooled Connections

Integration test design:

1. Client sends request A and receives response over a keep-alive connection.
2. Keep the connection idle longer than the server/mock idle timeout.
3. Server closes the connection.
4. Client sends request B.
5. Observe whether the client opens a new connection or tries the stale connection; record reset/broken pipe if the race occurs.
6. Retry with pool max idle lower than server idle timeout and compare.

Do not expect a stale connection to always trigger an error: the pool/transport might detect closure before reuse or open a fresh connection. The goal is verifying policy under races, not forcing a non-portable outcome.

### 15.6. Testing HTTP/2 Stream Reset Separately from TCP Reset

If production uses HTTP/2, test a server resetting a single stream and verify:

- The request on the reset stream fails per expected policy.
- Other streams on the same connection continue if the connection itself was not reset.
- GOAWAY/draining does not trigger duplicate retries for already-processed streams.
- Metrics distinguish stream reset from TCP connection reset if exposed by transport.

Do not use an HTTP/1.1 mock server to draw conclusions about HTTP/2 behavior.

## 16. Observability: Count Failures by Right Provider and Right Phase

Do not rely on a single counter named `http_client_errors_total` for all providers. Separate refused/reset/broken pipe, HTTP statuses, and timeout phases using bounded-cardinality labels.

### 16.1. Recommended Metrics

| Metric concept | Type | Useful tags | Purpose |
| --- | --- | --- | --- |
| Outbound attempts | Counter | provider, operation, outcome | Actual traffic |
| Transport failures | Counter | provider, phase, error_category | Refused/reset/write failure |
| HTTP responses | Counter | provider, route, status_class | Status returned by HTTP hop |
| Connect duration | Timer | provider | Diagnose TCP connect |
| Pool acquire duration | Timer | provider | Waiting for pooled connection |
| Response/body duration | Timer | provider, route | Response/body speed |
| Active attempts | Gauge | provider, operation | Direct in-flight work |
| Pool pending | Gauge | provider | Queue saturation |
| Connection reset count | Counter | provider, phase | Reset trends |
| Broken pipe/write failure count | Counter | provider, phase | Byte-write failures |
| Retry attempts | Counter | provider, reason, attempt | Retry amplification |
| Unknown outcome | Counter | provider, operation | Undetermined side effects |

Exact metric names depend on Micrometer/Prometheus naming conventions and instrumentation. Labels must use finite sets only: provider alias, operation, route template, phase, category, protocol, status class. Never put full URLs, raw exception messages, order IDs, customer IDs, dynamic IPs, or credentials in metric labels.

### 16.2. Structured Failure Event Logging

```java
log.warn(
        "outbound_transport_failure provider={} operation={} "
        + "route={} phase={} category={} protocol={} attempt={} "
        + "duration_ms={} outcome={}",
        "inventory",
        "get-stock",
        "/v1/stocks/{sku}",
        "WRITE",
        "SOCKET_RESET_OR_WRITE_FAILURE",
        "HTTP/1.1",
        1,
        elapsedMillis,
        "UNKNOWN");
```

Do not log:

- `Authorization`, API keys, cookies, Basic credentials, or private keys.
- Raw bodies, payload streams, or sensitive query strings.
- Full exception messages if they can contain URIs/headers.
- Caller-supplied URLs or internal IPs/hosts if disallowed by policy.

Cause classes, controlled stack traces, and correlation IDs can be stored in protected logs/traces. Never put dynamic messages into metric labels.

### 16.3. Span Attributes and Network Telemetry

If using tracing, useful attributes include:

- Policy-permitted `server.address`/`server.port`.
- `http.request.method`, route template, response status if present.
- `network.protocol.version`, error type, and retry attempt.
- Provider alias, request phase, and outcome classification.

Never attach secrets/headers/bodies to span attributes. Traces can be exported across systems, so redaction must be configured in both instrumentation and exporters.

### 16.4. Separating Exception Rate from Request Failure Rate

HTTP 503 is a response, not a transport exception. A reset may produce no HTTP response. Dashboards should track:

```text
Logical operations:
  succeeded / failed / unknown

HTTP attempts:
  response 2xx / 4xx / 5xx
  transport refused / reset / write failure
  timeout / cancelled

Network resources:
  active / idle / pending connections
  active HTTP/2 streams
```

Counting only 5xx makes refused/reset invisible on the HTTP status dashboard. Counting only IOException makes 503/504 invisible on the transport dashboard.

## 17. Runbook: Handling Connection Refused Incidents

**Symptom:** Some replicas cannot reach Inventory; logs show `Connection refused`, while other replicas succeed.

Steps:

1. Identify provider alias, pod/replica, timestamp, and destination host/port.
2. Check DNS answer/resolved IP from the failing pod itself.
3. Check service listener, bind address, and port mapping.
4. Check Kubernetes endpoints/readiness or load balancer backend target health.
5. Check rollouts/restarts and when endpoints were removed.
6. Check proxy/service mesh listener, routes, egress policy, and firewall reject/drop.
7. Compare a failing pod with a healthy pod: node, AZ, network namespace, sidecar, config version.
8. Verify TCP reachability with tools from the same runtime environment.
9. Do not tweak timeouts to fix a port with no listener.
10. Keep retries tightly bounded for safe operations during rolling restarts; fixing listener/route/config is the root fix.

### 17.1. Questions to Answer

- Are all destination IPs refusing, or only one backend?
- Did errors start right after deploy/scale/rolling restart?
- Does the Service have healthy endpoints yet a wrong target port?
- Is the client calling a proxy whose listener is unready?
- Are DNS caches/service discovery pointing to a stale endpoint?
- Is there a new REJECT network policy or firewall rule?

## 18. Runbook: Handling Connection Reset / Broken Pipe

**Symptom:** Inventory calls intermittently hit reset/broken pipe after running steadily for some time.

1. Classify write-side vs read-side, before/after response headers/body.
2. Check connection age/idle age, pool leased/idle, and reuse rate.
3. Compare client pool idle timeout, server keep-alive timeout, and LB/NAT idle timeout.
4. Check body size/streaming/cancellation and server limits.
5. Check deploys/draining, target health, and connection resets on proxy/LB.
6. Determine HTTP/1.1 vs HTTP/2; distinguish TCP reset from stream reset.
7. Correlate request IDs/idempotency keys with provider logs to determine whether operations committed.
8. Check whether response bodies are consumed/closed and Netty buffers released.
9. If stale pooling is the cause, tune idle eviction/lifetime per hop timeouts and retest.
10. If the network path resets, coordinate with proxy/firewall/NAT/LB owners and gather packet evidence.
11. If business outcome is unknown, reconcile before retrying.
12. Monitor reset/broken-pipe rate, retry amplification, active/pending pool, and duplicate business operations after the fix.

### 18.1. When Should Idle Timeout Be Lowered?

If errors cluster on connections reused after long idle periods, and evidence shows the server/LB closes before the client pool, lowering client max idle/idle eviction can reduce the race. Do not pick an arbitrary number; take the shortest timeout on the path, add a safety margin, and watch TLS handshake overhead.

### 18.2. When Should the Pool Be Increased?

Increasing the pool can help if pending acquires are high, provider latency is stable, upstream quota has headroom, and connection capacity is truly the bottleneck. However, if reset/broken pipe is caused by stale connections, growing the pool can increase stale sockets or connection churn. Confirm root cause before resizing.

### 18.3. When Is Rollback Needed?

Roll back deployment/config if:

- Errors began right after changing connector/JDK/HTTP protocol/pool policy.
- A release changed redirect/TLS/proxy settings and only that version fails.
- New provider endpoint/certificate config is incompatible.
- A new request body publisher/cancellation causes partial writes.

Rollback does not replace reconciling POSTs with unknown outcomes.

## 19. Security and Data Handling When Investigating Network Failures

Socket errors often tempt teams to turn on wire logging to see full requests/responses. That can pose a greater risk than the original incident if logs expose credentials or business data.

### 19.1. What Must Not Be Logged

- Authorization/Bearer tokens, Basic headers, API keys, cookies, client secrets.
- Private keys, keystore passwords, token responses, or secret manager values.
- Raw request/response bodies, especially payment/order/customer data.
- Full URLs with sensitive query parameters.
- Unsanitized exception messages if they contain headers/bodies/URIs.
- Broad packet captures containing unprotected payloads.

### 19.2. What to Log Instead

- Provider alias, operation, and route template.
- Request phase: connect/write/read/response-body/pool.
- Exception class/cause class and normalized error category.
- Protocol, response status if present, attempt number.
- Duration, pool metrics, destination alias, and correlation ID.
- Client/JDK/connector versions, deployment/pod metadata.

If payload inspection is required for investigation, use synthetic data or approved redacted fixtures with restricted access and retention. Do not enable wire logging across all production requests just to hunt a broken pipe.

### 19.3. Do Not Expose Internal Topology to Callers

Do not return raw `Connection refused to 10.x.x.x:8443` or proxy host/IPs to external callers. Map to a stable error code like `DEPENDENCY_UNAVAILABLE` with a correlation ID. Internal logs may retain destination details per access policy.

## 20. Common Anti-Patterns

| Anti-pattern | Why dangerous | Better approach |
| --- | --- | --- |
| Retrying every IOException | Can replay committed POSTs | Classify phase + idempotency |
| Creating a new HttpClient per error | Increases handshake/socket churn | Reuse client, manage lifecycle |
| Increasing timeout on connection refused | No listener; waiting longer doesn't fix port | Check host/port/listener |
| Increasing pool on stale-socket broken pipe | Can increase stale sockets | Check idle timeout and eviction |
| Logging full requests/headers | Leaks tokens/API keys/PII | Structured redacted telemetry |
| Catching Exception and returning default | Turns network failure into wrong business data | Explicit degraded/failure result |
| Retrying POST with a new key | Duplicate invoices/payments/shipments | Stable idempotency key |
| Treating TCP ACK as transaction commit | TCP does not confirm business commit | Provider status lookup/reconciliation |
| Treating every HTTP/2 RST_STREAM as TCP RST | Misclassifies blast radius | Use protocol-aware telemetry |
| Checking only client logs | RST may come from proxy/LB/NAT | Correlate across every hop |
| Relying solely on exception messages | Messages vary by OS/JDK/connector | Cause chain + phase + packet evidence |
| Enabling trust-all to fix TLS | Opens MITM risk, doesn't fix TCP reset | Fix trust/hostname/client identity |
| Disabling keep-alive globally | Handshake overhead and socket churn rise | Tune pool idle/lifetime with metrics |
| Enabling TCP keepalive assuming stale issues vanish | OS timers don't replace pool eviction | Coordinate HTTP idle policy and network |
| Not consuming/closing response bodies | Connections/buffers are not released | Clear body lifecycle |
| Blocking event loop during retry backoff | Stalls many unrelated requests | Non-blocking scheduler/backoff |
| Retrying infinitely on refused | Causes storms during outage/config error | Bounded attempts, jitter, breaker |
| Treating every reset as a server crash | Misses LB/firewall/proxy/NAT | Compare logs and packets across hops |

## 21. Production Checklist for Refused/Reset/Broken Pipe

1. **Provider:** Confirm exact upstream alias, operation, and environment.
2. **Destination:** Confirm scheme/host/port, DNS answer, and resolved IP.
3. **Phase:** Did the error occur at pool acquire, TCP connect, TLS, request write, response read, or body stream?
4. **Exception:** Capture top-level/cause/suppressed exception types; not just messages.
5. **Listener:** Is the service bound to the right interface/port and healthy?
6. **Network path:** Are proxy, LB, firewall, NAT, or service mesh rejecting/resetting/expiring idle state?
7. **Protocol:** HTTP/1.1 or HTTP/2; TCP reset or stream reset?
8. **Connection pool:** Connection age/idle age, active/idle/pending, eviction, body cleanup?
9. **Timeouts:** Are connect/read/response/overall deadlines appropriate?
10. **Payload:** Is the request streaming/large body/replayable?
11. **Outcome:** Could the provider have received/committed the POST? Is there an idempotency key?
12. **Retry:** Is the error category transient, attempts bounded, and deadline remaining?
13. **Cancellation:** Does caller cancel propagate and release sockets/body buffers?
14. **Logs:** Free of secrets, headers, raw bodies, or full sensitive URLs?
15. **Correlation:** Do client, proxy/LB, and provider logs share the request/correlation ID?
16. **Evidence:** Is there a scoped packet capture or reproducible test when needed?
17. **Mitigation:** Bounded queue, rate limit, circuit breaker, fail fast, and domain-appropriate fallback?
18. **Verification:** After fixing, do reset/refused rate, retries, latency, pool, and duplicate business events improve?

## 22. Comprehensive Case Exercise

**Context:** Order Service calls Billing through a reverse proxy. The app uses Spring RestClient with a connection pool and sends POST requests to create invoices.

In production:

- After deploying Billing, some requests report `Connection refused`.
- Once stabilized, sporadic `Connection reset` errors appear.
- After idle traffic periods, logs show `Broken pipe` while uploading bodies.
- Some requests time out, yet Billing support confirms invoices were created.
- The team proposes retrying all `ResourceAccessException` up to 3 times and increasing max connections 4×.

**Questions:**

1. Does `Connection refused` occur before or after the HTTP request? Which configurations should be checked first?
2. Why does `Connection reset` not prove the invoice was not created?
3. How do TCP FIN and TCP RST differ?
4. Why does `Broken pipe` often appear after idle periods with a keep-alive pool?
5. Which timeouts should be compared across client, proxy, LB, and server?
6. Is HTTP/2 `RST_STREAM` the same as TCP RST?
7. Why can retrying all `ResourceAccessException` errors create duplicate invoices?
8. Under what conditions can a POST be safely retried?
9. How do you deterministically reproduce a reset in an integration test?
10. Which metrics tell pool saturation apart from stale connections?
11. How do you determine whether an RST came from the proxy or the backend?
12. Propose a runbook and safe rollout for the fix.

### 22.1. Suggested Solutions

- **Refused:** check host/port/listener, DNS, proxy listener, load balancer backend readiness, and deploy/port mapping. TCP connect failed, so normally no HTTP request reached the origin.
- **Reset:** the server may have received the body and committed the invoice before the response was reset. Client outcome is unknown and must not be mapped to confirmed failure.
- **FIN:** graceful one-way close; **RST:** abort/reset connection. FIN from idle timeout can make a pooled socket stale if the client reuses it before detection.
- **Broken pipe:** often surfaces on write after the peer/LB/NAT closed an idle connection. Compare client pool max idle with hop idle timeouts, check eviction and connection age.
- **HTTP/2:** `RST_STREAM` cancels one stream; TCP RST can abort all streams on the connection.
- **Retrying POST:** only when the provider has an idempotency contract, key is stable, body is replayable, deadline remains, and duplicate attempts return the same operation result.
- **Fault test:** mock server accepts request then abortively closes with `SO_LINGER(0)`, checking phase/cause/body bytes/cleanup; do not assert exact message across OSes.
- **Metrics:** pool pending/active/idle, connection age/reuse, connect latency, write/read failure counts, attempt/logical ratio, timeout phase, and provider status.
- **Root cause:** correlate client/proxy/backend logs; packet captures on both ends to find the RST source. Client-side source address may be a NAT/LB.
- **Rollout:** canary idle eviction/timeout/connector policy changes; retain idempotency/reconciliation; monitor duplicate invoices and retry amplification.

## 23. Summary

**Connection refused, connection reset, and broken pipe are three distinct signals in the TCP socket lifecycle; none of them alone describes the business outcome of a request.**

- **Connection refused** usually occurs during TCP connect when no matching listener exists or network policy actively rejects it. Check host/port, bind address, DNS, proxy/LB listeners, and service readiness.
- **Connection reset** indicates the connection was aborted during exchange. Server, proxy, firewall, NAT, or load balancer can all be the reset source; the request may already have been processed before the client saw the error.
- **Broken pipe** typically occurs when the client writes to a closed socket, common in stale keep-alive reuse, uploads/streaming, or cancellation. Compare idle timeouts, pool eviction, and body lifecycles.
- **TCP FIN/RST differs from HTTP/2 RST_STREAM.** Classify the protocol layer properly before deciding whether one request or the whole connection is impacted.
- **Retries must be safe:** bounded attempts, jitter, overall deadline, replayable body, and stable idempotency key. Unknown-outcome POSTs require lookup/reconciliation, not issuing new transactions.
- **Diagnose across hops:** client exception chain, request phase, pool metrics, proxy/LB/provider logs, and packet evidence when needed.
- **Privacy-aware observability:** log provider/phase/category/timing; never log credentials, raw bodies, or sensitive URLs.
- **Purposeful testing:** refused via unlistened port, reset via fault server, stale keep-alive, partial body, cancellation, and HTTP/2 stream reset.

In the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, a reliable HTTP client must know **where the connection failed, how far the request could have traveled, and what side effects a retry might cause**. Diagnosing the right TCP/HTTP layer and preserving idempotency restores service without introducing data corruption or duplicate transactions.
