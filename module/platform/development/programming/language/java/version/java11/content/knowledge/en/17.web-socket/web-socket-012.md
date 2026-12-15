# Java 11 — Timeouts, Subprotocols, and Handshake Error Handling

**Topic:** Java 11 → WebSocket. This lesson focuses on **WebSocket establishment timeouts**, **subprotocol negotiation**, and **diagnosing opening handshake errors** using the standard `java.net.http` API from Java 11. The content relies on knowledge still applicable in Java and WebSocket systems today; avoid old `jdk.incubator.httpclient` APIs, avoid assuming the JDK's WebSocket client API is a WebSocket server, and do not rely on features introduced after JDK 11.

**Goal:** After this lesson, you can configure `HttpClient.newWebSocketBuilder()` with `connectTimeout`, pass subprotocols in priority order, inspect `WebSocket.getSubprotocol()` after connecting, distinguish HTTP handshake errors from TLS/DNS/connect/timeout errors, extract HTTP status from `WebSocketHandshakeException.getResponse()`, control `CompletableFuture`s, and manage `Listener`/close/cancel/reconnect lifecycles without leaking resources.

## 1. The WebSocket Handshake Sits Between HTTP and WebSocket

WebSocket starts with an **opening handshake**. When establishing WebSocket over HTTP/1.1 per RFC 6455, the client sends an HTTP upgrade request; the server confirms with a valid **`101 Switching Protocols`** response. Only **after the handshake succeeds** do both sides exchange **WebSocket frames/messages**. Opening handshake HTTP status codes are not WebSocket close codes.

~~~text
Java 11 WebSocket.Builder.buildAsync(ws/wss URI)
        |
        +-- DNS / proxy / TCP connect / TLS (if wss)
        |
        v
  HTTP WebSocket opening handshake
        |
        +-- 101 + valid Upgrade/Connection/Sec-WebSocket-Accept
        |            |
        |            v
        |     buildAsync completes with WebSocket
        |     getSubprotocol() reflects actual choice
        |     Listener.onOpen → receive/send WebSocket messages
        |
        +-- 401/403/404/426 or 101 with wrong/missing headers
        |            |
        |            v
        |     buildAsync completes exceptionally
        |     may be WebSocketHandshakeException
        |
        +-- connect/TLS/timeout/I/O failure
                     |
                     v
              No connected WebSocket
~~~

The diagram above shows only common branches. **`101` alone is insufficient**: the server must also return `Upgrade: websocket`, `Connection: Upgrade`, `Sec-WebSocket-Accept` computed properly from `Sec-WebSocket-Key`, and other protocol requirements. A `200 OK` response is an ordinary HTTP response, **not** a successful WebSocket handshake.

**Distinguish three failure stages:**

1. **Before handshake:** DNS, TCP connect, proxy, TLS/certificates, or access policies prevent reaching an HTTP response.
2. **During handshake:** an HTTP response arrives, yet the upgrade is invalid/rejected—such as `403`, `404`, `401`, or the server failing to return `101`.
3. **After handshake:** the WebSocket opened, yet message handling, network, idle, close frames, or listener execution encounters errors. These must **not** be misreported as "handshake failed".

## 2. Standard WebSocket Client API in Java 11

JDK 11 includes the `java.net.http` API (JEP 321):

| Type / Method | Role | Key Points to Remember |
| --- | --- | --- |
| `HttpClient.newWebSocketBuilder()` | Creates a WebSocket builder from a configured client. | Creates only the builder; does not open a connection yet. |
| `WebSocket.Builder.connectTimeout(Duration)` | Limits WebSocket establishment duration. | This is a **connection/handshake timeout**, not a session-wide idle timeout. |
| `WebSocket.Builder.subprotocols(String, String...)` | Sends a list of subprotocols in priority order. | Does not force the server to pick the first entry. |
| `WebSocket.Builder.header(name, value)` | Adds application HTTP headers to the handshake. | Must not manually set WebSocket Protocol headers. |
| `WebSocket.Builder.buildAsync(uri, listener)` | Initiates handshake and connection asynchronously. | Returns `CompletableFuture<WebSocket>`; succeeds or fails. |
| `WebSocket.getSubprotocol()` | Retrieves the negotiated subprotocol. | Returns an **empty string** if none was chosen. |
| `WebSocket.Listener` | Receives `onOpen`, text/binary/ping/pong/close/error. | Post-connection `onError` differs from `buildAsync` failure. |
| `WebSocket.sendText/sendBinary/sendPing/sendClose` | Sends frames/messages or starts closing. | Each send returns its own future; manage errors and completion. |
| `WebSocket.abort()` | **Abruptly** closes input/output. | Use only when immediate cancellation is needed; not graceful close. |

Basic imports:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpResponse;
import java.net.http.WebSocket;
import java.net.http.WebSocketHandshakeException;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
~~~

These are **illustrative imports only**; a complete program appears in Section 9. Standard Java SE 11 provides only a **WebSocket client** through these APIs; the JDK's `com.sun.net.httpserver.HttpServer` does not turn into a full WebSocket server simply via `createContext`.

### 2.1. WebSocket URIs vs. HTTP URIs

- `ws://host/path`: WebSocket over an unencrypted non-TLS connection; mainly suitable for localhost, controlled test networks, or explicitly permitted environments.
- `wss://host/path`: WebSocket over TLS, typically the right choice for production environments carrying sensitive data/credentials.
- `https://...` is an HTTP URI, **not** a WebSocket URI to pass to `buildAsync`. Use `wss://` when the server expects WebSocket over TLS.
- RFC 6455's HTTP/1.1 upgrade differs from HTTP/2 ALPN negotiation. Do not confuse `wss` with a promise that the app runs over HTTP/2, and do not manually inject H2 headers to force a WebSocket handshake.

Take endpoints from trusted configuration, never from arbitrary user-supplied strings. For authenticated endpoints, avoid placing tokens in query strings where they leak into logs, browser histories, and observability tools.

## 3. Handshake Timeout: `connectTimeout(Duration)`

Example setting the maximum time to **establish** the WebSocket:

~~~java
HttpClient client = HttpClient.newHttpClient();

CompletableFuture<WebSocket> opening =
    client.newWebSocketBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .buildAsync(
            URI.create("wss://ws.example.test/events"),
            new WebSocket.Listener() {});
~~~

This is an **illustrative snippet**: `ws.example.test` is a documentation placeholder, not a verified endpoint. Java 11's `WebSocket.Builder.connectTimeout` accepts a `Duration` **greater than 0**; if unset, the builder assumes an **infinite timeout** for the setup phase. If the connection is not established before the deadline, the future can complete exceptionally with `HttpTimeoutException`.

**Timeout scope is critical:** JDK 11's WebSocket implementation applies this timeout across the entire connection establishment phase, including both the WebSocket opening handshake and the TLS handshake per documentation. That does not mean this timeout monitors every `onText`, every `sendText`, every silent interval without frames, or the WebSocket's post-open lifetime.

### 3.1. Three Different Time Limits

| Time Limit Type | Phase | How Applied |
| --- | --- | --- |
| **Handshake/connect timeout** | From starting connection until `buildAsync` establishes the WebSocket. | `WebSocket.Builder.connectTimeout(Duration)`. |
| **Caller future wait deadline** | Caller refuses to wait longer than N seconds to observe the outcome. | `future.get(N, TimeUnit.SECONDS)`; may throw `TimeoutException` on caller. |
| **Idle/heartbeat/message deadline** | After opening, waiting too long for an event, pong, or business reply. | Managed via bounded timers/supervisors, ping/pong, or app deadlines. |

The first two are **also not identical**: `future.get(7, SECONDS)` limits only **how long the calling thread waits**. When it throws `TimeoutException`, never assume the JDK WebSocket handshake threw `HttpTimeoutException`. The future may still be running; if abandoning the wait, enforce cancellation, status checks, and cleanup policies.

~~~java
CompletableFuture<WebSocket> future = client.newWebSocketBuilder()
    .connectTimeout(Duration.ofSeconds(5))
    .buildAsync(uri, listener);

try {
    WebSocket socket = future.get(7, TimeUnit.SECONDS);
    use(socket);
} catch (TimeoutException e) {
    future.cancel(true);
    reportWaitDeadline(e);
} catch (ExecutionException e) {
    reportHandshakeCause(e.getCause());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    future.cancel(true);
    reportInterrupted(e);
}
~~~

This is an **illustrative snippet** where `uri` and `listener` are defined and `use`/`report...` are application methods; requires importing `ExecutionException`, `TimeUnit`, `TimeoutException`, and the classes above. **Future cancellation does not guarantee every underlying socket/task stops immediately**; manage lifecycle via the client/framework, closing/aborting the connection if a result still arrives later when no longer needed.

### 3.2. Do Not Rely on Sleep to "Guarantee Timeout Failures"

A test that delays the test server's response can reproduce a handshake timeout; however, scheduler/GC/CPU timing can make sleep-based tests flaky. Use a server fixture with a latch confirming it **received the request yet has not returned the handshake**, use generous margins, and assert the **business outcome category** (failed/no-socket). When asserting specifically for `HttpTimeoutException`, run in an environment with controlled timeouts/delays; avoid asserting exact exception messages or strict millisecond timings.

## 4. Subprotocol Is Neither WebSocket Version Nor Extension

A **subprotocol** is an agreed **application-layer protocol name** running inside WebSocket messages. For example, a product might define `events.v2`, `events.v1`, or a well-known protocol like `graphql-transport-ws` depending on what the server actually supports. Subprotocol names must be valid tokens; Java does not inherently understand the JSON, Protobuf, or schema behind those names.

When the builder calls:

~~~java
WebSocket.Builder builder = client.newWebSocketBuilder()
    .subprotocols("events.v2", "events.v1");
~~~

The client sends a prioritized list during the opening handshake, conceptually equivalent to:

~~~http
Sec-WebSocket-Protocol: events.v2, events.v1
~~~

The server may choose **at most one** subprotocol offered by the client—such as `events.v1`—if that is what it supports. There is no guarantee the server must pick `events.v2` just because it appears first. If the server **picks none**, the WebSocket handshake can still succeed, and `getSubprotocol()` will return **`""`**.

~~~java
WebSocket socket = builder.buildAsync(uri, listener).join();
String negotiated = socket.getSubprotocol();

if (!"events.v2".equals(negotiated)
        && !"events.v1".equals(negotiated)) {
    socket.sendClose(WebSocket.NORMAL_CLOSURE,
                     "Unsupported subprotocol");
    throw new IllegalStateException(
        "No supported subprotocol negotiated");
}
~~~

This is an **illustrative snippet**; `uri`/`listener` are provided, and in real systems you must manage the future returned by `sendClose`, waiting for close/cleanup with a deadline. `join()` can wrap handshake errors in `CompletionException`, requiring cause classification. If WebSocket connected yet lacks a required subprotocol, that is a **post-handshake application contract error**, not automatically a `WebSocketHandshakeException`.

### 4.1. What Not to Do with Subprotocols

- **Do not manually add `Sec-WebSocket-Protocol` via `builder.header(...)`**; that is a WebSocket protocol header, and Java 11 provides `subprotocols(...)` specifically while forbidding manually setting protocol-defined headers.
- **Do not confuse with `Sec-WebSocket-Version: 13`**: `13` is the WebSocket protocol version in RFC 6455, distinct from `events.v1`/`events.v2` which version the business contract.
- **Do not confuse with `Sec-WebSocket-Extensions`**: extensions like `permessage-deflate` alter transport encoding, whereas subprotocols define message semantics. Java 11's builder makes no promise of automatically supporting arbitrary server extensions.
- **Do not treat subprotocol names as authentication.** A name like `"admin.v1"` does not prove the user has admin privileges; enforce authentication/authorization independently.
- **Do not silently accept a name from the server that was never offered.** The HTTP client can reject invalid handshakes; applications should still verify the negotiated value matches their contract.
- **Do not treat client-sent order as a mandatory rule forcing server priority.** When a minimum version is required, design explicit version/compatibility policies.

### 4.2. Negotiation Matrix Example

| Client Sends | Server Actually Picks | Outcome on Client |
| --- | --- | --- |
| `events.v2, events.v1` | `events.v2` | Handshake succeeds, `getSubprotocol()=="events.v2"`. |
| `events.v2, events.v1` | `events.v1` | Handshake succeeds; app decides whether v1 is acceptable. |
| `events.v2` | Picks nothing | WebSocket may open, `getSubprotocol().isEmpty()`. |
| `events.v2` | `chat.v1` (not offered) | Invalid handshake; client must reject. |
| `subprotocols` not called | Picks nothing | WebSocket has no subprotocol; use implicit protocol only if agreed. |

**When changing message schema versions:** server and client must agree on the actually negotiated version. Supporting both `events.v1` and `events.v2` means never emitting v2 JSON after the handshake selected v1; such bugs can still happen even when TCP and WebSocket are completely healthy.

## 5. Opening Handshake Errors: `WebSocketHandshakeException`

JDK 11 provides `java.net.http.WebSocketHandshakeException`, a subclass of `IOException`. This exception reports a **failed opening handshake** and exposes `getResponse()`, returning the server's `HttpResponse<?>` (if available). From that response, you can inspect the HTTP status/headers to diagnose the cause.

~~~java
try {
    WebSocket ws = client.newWebSocketBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .buildAsync(uri, listener)
        .get(7, TimeUnit.SECONDS);
    onConnected(ws);
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    if (cause instanceof WebSocketHandshakeException) {
        WebSocketHandshakeException handshake =
            (WebSocketHandshakeException) cause;
        HttpResponse<?> reply = handshake.getResponse();
        if (reply != null) {
            System.out.println(
                "Handshake rejected, HTTP " + reply.statusCode());
        } else {
            System.out.println("Handshake rejected, response unavailable");
        }
    } else {
        reportOtherConnectFailure(cause);
    }
}
~~~

This is an **illustrative snippet** catching only `ExecutionException` to focus on handshake errors. Complete code must also handle `InterruptedException` and `TimeoutException`; `client`/`uri`/`listener` and `onConnected`/`report...` are application-declared. `getResponse()` can be `null` per documentation (especially if the exception was serialized/deserialized), so check before using it.

When using `join()` instead of `get()`, errors are typically wrapped in `CompletionException`. Never catch only `WebSocketHandshakeException` directly around `join()` while ignoring the wrapper.

### 5.1. Common HTTP Status Codes and Diagnostic Guidance

| Status / Outcome | Possible Meaning | Handling Guidance |
| --- | --- | --- |
| `101` + valid handshake headers | Upgrade to WebSocket succeeded. | Use WebSocket and check `getSubprotocol()`. |
| `200` | Endpoint is serving ordinary HTTP without upgrading. | Check URI/path, router/load balancer, and WS server setup. |
| `301/302/307/308` | Endpoint returns an HTTP redirect. | Check URL/gateway; never assume redirects are followed or credentials forwarded safely. |
| `400` | Request/headers invalid according to server. | Cross-check schema/version/server policy. |
| `401` | Unauthenticated or invalid credentials. | Re-authenticate or refresh credentials with bounded retries. |
| `403` | Server rejected by permissions/policy/`Origin`. | Check access control/allowlist; do not retry continuously. |
| `404` | Path does not map to a WebSocket endpoint. | Check URI, reverse proxy routing, deployment/config. |
| `407` | Proxy requires authentication. | Check `ProxySelector`/`Authenticator` and environment. |
| `426` | Server requires protocol upgrade/change. | Read headers/contract; do not assume repeating the request auto-fixes it. |
| `502/503/504` | Gateway/service unavailable or timed out. | Bounded retry with backoff only when appropriate. |
| No `HttpResponse` | DNS, TCP, TLS, timeout, or I/O error before HTTP response. | Classify cause; never invent a fake `"status=500"`. |

The codes in this table are **diagnostic hints**, never asserting a single exclusive cause for any status. For example, `403` is not necessarily TLS; `401` alone does not prove an expired token without more context. A server can also return `101` with a wrong `Sec-WebSocket-Accept`, in which case the handshake still fails.

### 5.2. When the HTTP Handshake Fails, Does Listener Call `onError`?

`buildAsync(...)` returns a `CompletableFuture<WebSocket>`. **If the opening handshake fails**, the future completes exceptionally and **there is no open WebSocket** for the application to use. Do not place all handshake error handling solely inside `WebSocket.Listener.onError`: that callback is for errors **after the WebSocket has connected / fired `onOpen`**, whereas handshake errors must be handled on the **builder's future**.

Some post-connection errors may route to `onError` instead of `onClose`; never rely on both always being invoked. Each stage reports state differently.

## 6. Timeout Does Not Mean the Server Rejected the Handshake

Distinguish exceptions commonly seen through the future's cause:

| Category | Java Signal | HTTP Status Available? |
| --- | --- | --- |
| HTTP handshake rejected/invalid | `WebSocketHandshakeException` | Readable from `getResponse()`. |
| Setup exceeds `connectTimeout` | `HttpTimeoutException` | Not necessarily any HTTP response. |
| DNS/connect/transport failure | `IOException` and underlying cause | Usually no status. |
| TLS/certificate failure on `wss://` | `SSLHandshakeException`/`SSLException`, usually in I/O branch | Usually no HTTP response. |
| Caller thread exceeds `future.get(timeout)` | `TimeoutException` directly on caller | Not an HTTP handshake response. |
| Caller interrupted | `InterruptedException` from `get` | Must preserve interrupted flag and clean up. |
| Invalid Builder/URI/subprotocol | `IllegalArgumentException` (synchronous or via future) | Input error, not a server rejection. |
| WebSocket already open then disconnected | `Listener.onError` / failed send future | Not an opening handshake error. |

Classification pattern independent of message strings:

~~~java
static String category(Throwable error) {
    if (error instanceof WebSocketHandshakeException) {
        return "HANDSHAKE_REJECTED";
    }
    if (error instanceof java.net.http.HttpTimeoutException) {
        return "HANDSHAKE_TIMEOUT";
    }
    if (error instanceof javax.net.ssl.SSLException) {
        return "TLS_ERROR";
    }
    if (error instanceof java.io.IOException) {
        return "CONNECT_IO_ERROR";
    }
    return "OTHER_ERROR";
}
~~~

This is a **logically self-contained illustrative Java method** that can live in a class with the matching imports. In practice, errors may be wrapped in `ExecutionException`/`CompletionException`, so **unwrap the right number of cause layers** before classifying; guard against cyclic causes and preserve the full chain for secure internal logs.

### 6.1. Do Not Disable Certificate Verification to "Fix a WebSocket Timeout"

With `wss://`, untrusted certificates, hostname mismatches, wrong SNI/trust stores, or TLS-intercepting proxies can cause TLS failures. The fix is checking the certificate chain, hostname, trust store, system clock, and proxy per security policy. **Never** install a trust-all `SSLContext` or disable hostname verification in production to push a handshake through; doing so introduces MITM risk.

## 7. Handshake Headers: Application Headers Allowed, Protocol Headers Reserved

You may need to add application authentication headers, for example:

~~~java
WebSocket.Builder b = client.newWebSocketBuilder()
    .connectTimeout(Duration.ofSeconds(5))
    .header("Authorization", "Bearer " + accessToken)
    .subprotocols("events.v2", "events.v1");
~~~

This is an **illustrative snippet** where `accessToken` was safely retrieved from a credential manager; never hardcode tokens, never log them, and never expose uncontrolled URIs/redirects. Builder permits **additional HTTP headers**, yet forbids manually adding headers defined in the WebSocket Protocol, such as `Upgrade`, `Connection`, `Sec-WebSocket-Key`, `Sec-WebSocket-Version`, and `Sec-WebSocket-Protocol`.

Required WebSocket headers are generated and verified by the implementation. Generating `Sec-WebSocket-Key` or computing `Sec-WebSocket-Accept` in a **production client** is unnecessary; the raw local server in the demo section does that only to **simulate a controllable handshake**.

**Authorization vs. subprotocol:** subprotocol is a business protocol name; it grants no access rights. The server must still authenticate, validate `Origin`/policies, and authorize before allowing sensitive messages. If the server returns `401`, do not loop endlessly with the stale token; use a bounded credential-refresh policy while protecting secrets.

## 8. Listener Lifecycle: `onOpen`, `onError`, `onClose`, and Demand

Once `buildAsync` succeeds, a `WebSocket.Listener` receives callbacks:

~~~java
WebSocket.Listener listener = new WebSocket.Listener() {
    private final StringBuilder partial = new StringBuilder();

    @Override
    public void onOpen(WebSocket socket) {
        socket.request(1);
    }

    @Override
    public CompletionStage<?> onText(
            WebSocket socket, CharSequence part, boolean last) {
        partial.append(part);
        if (last) {
            handleCompleteMessage(partial.toString());
            partial.setLength(0);
        }
        socket.request(1);
        return CompletableFuture.completedFuture(null);
    }

    @Override
    public CompletionStage<?> onClose(
            WebSocket socket, int status, String reason) {
        recordClose(status, reason);
        return CompletableFuture.completedFuture(null);
    }

    @Override
    public void onError(WebSocket socket, Throwable error) {
        recordFailure(error);
    }
};
~~~

This is an **illustrative snippet** where `handleCompleteMessage`, `recordClose`, and `recordFailure` are application methods; requires importing `java.util.concurrent.CompletionStage`/`CompletableFuture`. In production, enforce a total character cap when assembling `partial` instead of accumulating messages unboundedly. If processing messages asynchronously, return an appropriate `CompletionStage` to manage data lifetimes safely.

Key points from the Java 11 contract:

- `onOpen` arrives only once the WebSocket is connected; default `onOpen` calls `request(1)`, but if **overridden**, you must call it explicitly to receive callbacks.
- `request(1)` requests **one receive callback invocation**, **not one complete message**. A text message can be delivered across multiple calls with `last=false` followed by `last=true`.
- `onText`/`onBinary`/`onPing`/`onPong` need `request(n)` to keep receiving; requesting once and never replenishing makes the stream look "hung" despite a successful handshake.
- `onClose` signals a Close message was received and WebSocket input is closed. `onError` signals an error and terminates callbacks; never treat every `onError` as an HTTP handshake error status.
- The implementation automatically replies Pong to incoming Pings per protocol; `sendPing` completion means the Ping frame was sent, **not** that a matching Pong was received. Track `onPong` and a dedicated deadline if you need a heartbeat.
- `Listener` callbacks have guaranteed ordering **per single WebSocket**, yet sharing one listener across multiple WebSockets can interleave callbacks from different sockets. Avoid unsynchronized shared mutable state.

### 8.1. Graceful Close vs. Abrupt Abort Differ

~~~java
socket.sendClose(WebSocket.NORMAL_CLOSURE, "bye")
    .whenComplete((s, error) -> {
        if (error != null) {
            reportSendCloseFailure(error);
        }
    });
~~~

This is an **illustrative snippet**; `reportSendCloseFailure` is application-provided. `sendClose` initiates graceful closure, completing its future when the send finishes—**it does not guarantee the peer replied or all resources were reclaimed the instant the future completes**. Wait on `onClose`/lifecycle with a reasonable timeout if business logic requires a full close handshake.

`socket.abort()` abruptly closes input and output; use it when the connection is broken, past deadline, or the application must cancel immediately. It does not imply a close frame was received by the peer. Never report "normal closure" when you actually called `abort`.

## 9. Complete Java 11 Demo: Successful Subprotocol and HTTP 403 Handshake

The following demo deliberately uses a **raw `ServerSocket` on loopback** to control every byte of the HTTP upgrade handshake. The fixture has two branches:

1. The server reads `Sec-WebSocket-Key`, computes `Sec-WebSocket-Accept` per RFC 6455, and returns **101** with the client-offered subprotocol `demo.v1`. The WebSocket client verifies `getSubprotocol()`.
2. The server returns **403 Forbidden** instead of upgrading; `buildAsync` completes exceptionally. The client unwraps `WebSocketHandshakeException` and reads `getResponse().statusCode()`.

This raw server **simulates only the opening handshake**; it does not implement full WebSocket frames, ping/pong, or message loops. Therefore, the demo explicitly calls `abort()` after checking the subprotocol and **sends no application messages**. Never use this fixture as a production server.

Save as **`WebSocketHandshakeDemo.java`**:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpResponse;
import java.net.http.WebSocket;
import java.net.http.WebSocketHandshakeException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.Base64;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class WebSocketHandshakeDemo {
    private static final String GUID =
        "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";

    private WebSocketHandshakeDemo() {
    }

    static String readRequestHeaders(InputStream in)
            throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        byte[] end = {13, 10, 13, 10};
        int matched = 0;

        while (bytes.size() < 16384) {
            int value = in.read();
            if (value == -1) {
                throw new EOFException("Incomplete HTTP request");
            }
            bytes.write(value);
            matched = value == end[matched]
                ? matched + 1 : (value == 13 ? 1 : 0);
            if (matched == end.length) {
                return new String(
                    bytes.toByteArray(), StandardCharsets.US_ASCII);
            }
        }
        throw new IOException("Request headers too large");
    }

    static String headerValue(String request, String name) {
        for (String line : request.split("\r\n")) {
            int colon = line.indexOf(':');
            if (colon > 0 && line.substring(0, colon)
                    .equalsIgnoreCase(name)) {
                return line.substring(colon + 1).trim();
            }
        }
        return null;
    }

    static String webSocketAccept(String key) throws Exception {
        byte[] hash = MessageDigest.getInstance("SHA-1").digest(
            (key + GUID).getBytes(StandardCharsets.US_ASCII));
        return Base64.getEncoder().encodeToString(hash);
    }

    static final class Fixture implements AutoCloseable {
        private final ServerSocket server;
        private final CountDownLatch release = new CountDownLatch(1);
        private final AtomicReference<Throwable> failure =
            new AtomicReference<>();
        private final Thread thread;

        Fixture(boolean accept) throws IOException {
            server = new ServerSocket(0, 1,
                InetAddress.getByName("127.0.0.1"));
            server.setSoTimeout(5000);

            thread = new Thread(() -> {
                try (Socket peer = server.accept()) {
                    peer.setSoTimeout(5000);
                    String request =
                        readRequestHeaders(peer.getInputStream());
                    OutputStream out = peer.getOutputStream();
                    if (accept) {
                        String key = headerValue(
                            request, "Sec-WebSocket-Key");
                        String offered = headerValue(
                            request, "Sec-WebSocket-Protocol");
                        if (key == null || offered == null
                                || !offered.contains("demo.v1")) {
                            throw new IOException("Missing WS headers");
                        }

                        String response =
                            "HTTP/1.1 101 Switching Protocols\r\n" +
                            "Upgrade: websocket\r\n" +
                            "Connection: Upgrade\r\n" +
                            "Sec-WebSocket-Accept: " +
                                webSocketAccept(key) + "\r\n" +
                            "Sec-WebSocket-Protocol: demo.v1\r\n\r\n";
                        out.write(response.getBytes(
                            StandardCharsets.US_ASCII));
                        out.flush();

                        release.await(5, TimeUnit.SECONDS);
                    } else {
                        String response =
                            "HTTP/1.1 403 Forbidden\r\n" +
                            "Content-Length: 0\r\n" +
                            "Connection: close\r\n\r\n";
                        out.write(response.getBytes(
                            StandardCharsets.US_ASCII));
                        out.flush();
                    }
                } catch (Throwable e) {
                    failure.set(e);
                }
            }, "local-ws-handshake-fixture");

            thread.setDaemon(true);
            thread.start();
        }

        URI uri() {
            return URI.create("ws://127.0.0.1:" +
                server.getLocalPort() + "/socket");
        }

        @Override
        public void close() throws Exception {
            release.countDown();
            server.close();
            thread.join(3000);
            if (thread.isAlive()) {
                throw new IllegalStateException(
                    "Fixture thread did not stop");
            }
            if (failure.get() != null) {
                throw new IOException(
                    "Fixture failed", failure.get());
            }
        }
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .build();

        try (Fixture good = new Fixture(true)) {
            WebSocket socket = client.newWebSocketBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .subprotocols("demo.v1", "demo.v2")
                .buildAsync(good.uri(), new WebSocket.Listener() {})
                .get(5, TimeUnit.SECONDS);

            try {
                if (!"demo.v1".equals(socket.getSubprotocol())) {
                    throw new AssertionError(
                        "Wrong subprotocol");
                }
                System.out.println(
                    "selected=" + socket.getSubprotocol());
            } finally {
                socket.abort(); // For raw fixture only.
            }
        }

        try (Fixture forbidden = new Fixture(false)) {
            try {
                WebSocket socket = client.newWebSocketBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .buildAsync(forbidden.uri(),
                                new WebSocket.Listener() {})
                    .get(5, TimeUnit.SECONDS);
                socket.abort();
                throw new AssertionError(
                    "Handshake should have failed");
            } catch (ExecutionException e) {
                Throwable cause = e.getCause();
                if (!(cause instanceof
                        WebSocketHandshakeException)) {
                    throw e;
                }
                HttpResponse<?> response =
                    ((WebSocketHandshakeException) cause)
                        .getResponse();
                if (response == null
                        || response.statusCode() != 403) {
                    throw new AssertionError(
                        "Expected HTTP 403");
                }
                System.out.println(
                    "rejected.status=" + response.statusCode());
            }
        }
    }
}
~~~

Compile and run with **JDK 11**, requiring no external dependencies and no Internet:

~~~bash
javac --release 11 -encoding UTF-8 WebSocketHandshakeDemo.java
java WebSocketHandshakeDemo
~~~

**Exact stdout when loopback is allowed and the fixture operates normally:**

~~~text
selected=demo.v1
rejected.status=403
~~~

**Explanation:**

1. The fixture opens a `ServerSocket` on `127.0.0.1` with port 0; the OS assigns an available port. The client sends `ws://` over loopback, using neither HTTPS nor the Internet.
2. `readRequestHeaders` reads up to `\r\n\r\n` and caps input at 16 KiB to avoid hanging indefinitely or reading oversized malformed requests in tests.
3. On accept, the server takes the Java client's `Sec-WebSocket-Key`, appends the fixed RFC 6455 GUID, and applies SHA-1 + Base64 to compute `Sec-WebSocket-Accept`. SHA-1 here is a **mandatory WebSocket handshake computation**, not a recommendation to use SHA-1 for password hashing or security signatures.
4. The server picks `demo.v1` from the client's offered list, so `getSubprotocol()` equals `demo.v1`. The list is prioritized, yet the server remains the decider.
5. The 403 branch returns an HTTP response **without completing the upgrade**. The `buildAsync` future fails; `get(...)` wraps the cause in `ExecutionException`; the program checks `WebSocketHandshakeException` and reads the actual status.
6. `Fixture.close()` releases the server, thread, and socket; a `failure` reference avoids hiding fixture errors. `socket.abort()` closes the test connection since the fixture handles no real WS frames; production code should use a graceful close handshake when possible.
7. The program does not test TLS, proxies, timeouts on silent servers, or subprotocol mismatches; those cases require dedicated integration test fixtures.
8. If the OS forbids creating loopback sockets, the fixture thread times out, or the network is disrupted, the program can fail before printing full stdout. Never assume fixed output when normal runtime prerequisites are unmet.

**Security note:** The raw fixture above demonstrates the handshake at an educational level only; it does not validate all headers, check `Origin`, authentication, WebSocket frames, frame masking, message sizes, or close handshakes. Never copy it into a production WebSocket server.

## 10. Testing with JUnit Jupiter 5.x

You can reuse the Section 9 fixture to build integration tests **independent of the Internet**. Place the class below in **`WebSocketHandshakeDemoTest.java`** in the same package as the demo, configured with Java 11–compatible JUnit Jupiter 5.x and a Maven/Gradle test runner. JUnit is not bundled inside Java SE.

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpResponse;
import java.net.http.WebSocket;
import java.net.http.WebSocketHandshakeException;
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class WebSocketHandshakeDemoTest {
    @Test
    void selectedSubprotocolIsVisible() throws Exception {
        try (WebSocketHandshakeDemo.Fixture fixture =
                 new WebSocketHandshakeDemo.Fixture(true)) {
            HttpClient client = HttpClient.newHttpClient();
            WebSocket socket = client.newWebSocketBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .subprotocols("demo.v1", "demo.v2")
                .buildAsync(fixture.uri(),
                    new WebSocket.Listener() {})
                .get(5, TimeUnit.SECONDS);
            try {
                assertEquals("demo.v1", socket.getSubprotocol());
            } finally {
                socket.abort();
            }
        }
    }

    @Test
    void refusedUpgradeExposesHttpStatus() throws Exception {
        try (WebSocketHandshakeDemo.Fixture fixture =
                 new WebSocketHandshakeDemo.Fixture(false)) {
            HttpClient client = HttpClient.newHttpClient();
            ExecutionException error = assertThrows(
                ExecutionException.class,
                () -> client.newWebSocketBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .buildAsync(fixture.uri(),
                        new WebSocket.Listener() {})
                    .get(5, TimeUnit.SECONDS));

            assertTrue(error.getCause() instanceof
                WebSocketHandshakeException);
            HttpResponse<?> response =
                ((WebSocketHandshakeException) error.getCause())
                    .getResponse();
            assertNotNull(response);
            assertEquals(403, response.statusCode());
        }
    }
}
~~~

These two tests prove **which side selects the subprotocol** and **how to extract the handshake error status from `WebSocketHandshakeException`**, without relying on public networks. When running via a build tool, ensure module `java.net.http` is accessible, the JUnit runner targets Java 11 properly, and loopback resources are permitted.

### 10.1. Extended Test Matrix

| Case | Fixture | What Must Be Checked |
| --- | --- | --- |
| Valid 101 + chosen offered protocol | Server selects `demo.v1` | Future succeeds, `getSubprotocol()=="demo.v1"`. |
| Valid 101 yet no protocol chosen | Server omits `Sec-WebSocket-Protocol` | `getSubprotocol().isEmpty()`; app decides whether to accept. |
| 403 Forbidden | HTTP 403, no upgrade | Future fails with `WebSocketHandshakeException` and status 403. |
| 404 wrong path | HTTP 404 | Reports exact HTTP status; do not assume DNS error. |
| 101 with wrong accept value | HTTP 101 + wrong `Sec-WebSocket-Accept` | Handshake rejected as invalid; no successful WebSocket created. |
| Server picks unoffered protocol | `Sec-WebSocket-Protocol: unknown.v1` | Invalid handshake; app must not use WebSocket. |
| Server silent after request | Server reads request yet sends no HTTP response | `connectTimeout`/deadline fails the attempt; fixture cleans up. |
| TCP connection refused | Port has no listener | Connect/I/O error; never fabricate HTTP 403. |
| Untrusted TLS certificate | WSS fixture with untrusted chain | TLS error; never disable certificate checking. |
| Handshake succeeds then server closes immediately | Server sends WebSocket close/error after 101 | Listener lifecycle; do not classify as HTTP 403. |
| Client cancels mid-handshake | Future canceled before 101 | Leak no resources; do not falsely report connected socket. |
| Idle timeout after connecting | Server connects validly yet emits no events | App heartbeat/deadline; do not use `connectTimeout` as an idle clock. |

### 10.2. Avoiding Flaky Timeout Tests

For silent-server tests, use a `CountDownLatch` to confirm the server **received the HTTP headers**, then hold the connection open past the handshake deadline. Set test timeouts wide enough for CI; if a timeout could stem from fixture startup failure, fail with a fixture error rather than concluding the client timed out on handshake. To keep tests fast and stable, test handshake status/subprotocol with a local server on every commit; test network stalls/packet loss in a resource-controlled integration suite.

## 11. Managing Idle Timeouts and Heartbeats After WebSocket Opens

`connectTimeout` governs connection establishment only. A successfully opened WebSocket can go **silent** because the server stops sending data, a proxy idle timeout fires, the client forgot `request(1)` to keep receiving, the app is awaiting a message, or the network drops silently. Therefore:

- Set a **business deadline**: after N seconds without an expected message, report a business timeout or proactively reconnect.
- When using Ping/Pong as a heartbeat, send Pings on an appropriate cadence, record send timestamps, and monitor `onPong`; never infer from `sendPing(...)` completing that the server replied with Pong.
- Cap connection attempts/reconnects; use backoff with jitter so thousands of clients do not reconnect simultaneously.
- For expired authentication, refresh credentials per policy; do not reconnect forever with an old token.
- If no messages arrive because the listener forgot `request(n)`, fix demand handling rather than blindly increasing timeouts.
- Respect server/proxy idle timeouts, rate limits, and Ping policies; overly frequent heartbeats create unnecessary load.
- The application should distinguish `CONNECTING`, `OPEN`, `CLOSING`, `CLOSED`, and `FAILED` states instead of keeping a single "connected" boolean.

### 11.1. Ping Send Completion Does Not Mean Pong Arrived

~~~java
socket.sendPing(
    java.nio.ByteBuffer.wrap(new byte[]{1, 2, 3}))
    .whenComplete((s, failure) -> {
        if (failure != null) {
            recordSendFailure(failure);
        } else {
            recordPingSent();
        }
    });
~~~

This is an **illustrative snippet** where `record...` methods are application-defined. For a reliable heartbeat, `Listener.onPong` must record the matching Pong (correlating nonce/payload or awaiting-ping state), a timer must watch the deadline, and on expiry close/cancel/reconnect per policy. If a ping is sent before the session is ready, after closing, or on a broken socket, the send future may fail.

## 12. Asynchronous Error Handling and Lifecycle Protection

`buildAsync` returns a **future**, not a synchronous method throwing all exceptions right at the call site. Errors can surface when:

- You pass invalid builder/URI arguments and get a synchronous exception.
- Connection, TLS, or opening handshake fails later and the future completes exceptionally.
- The future succeeds, yet a later `sendText` fails.
- The listener detects an error and calls `onError` after `onOpen`.
- The business layer hits its own wait deadline and cancels the attempt.

Application-level classification should remain distinct:

~~~text
CONNECTING
  |-- invalid args --------------------> CONFIG_ERROR
  |-- no HTTP response, TLS/I/O -------> CONNECT_ERROR
  |-- HttpTimeoutException -----------> HANDSHAKE_TIMEOUT
  |-- WebSocketHandshakeException ----> HTTP_HANDSHAKE_REJECTED
  |-- successful opening handshake ---> OPEN
                                         |-- no agreed subprotocol -> APP_PROTOCOL_UNSUPPORTED
                                         |-- Listener.onError ------> CONNECTION_FAILED
                                         |-- normal close ----------> CLOSED
                                         |-- idle deadline ---------> IDLE_TIMEOUT / reconnect policy
~~~

When a future fails, unwrap `ExecutionException`/`CompletionException` accurately to log **without discarding the cause chain**. Never log raw `Authorization`, tokens, or secret-bearing queries in exception handlers; log route templates, allowed hostnames, HTTP status, negotiated protocol, and error category.

**Be careful with retries:** RFC 6455 handshake GETs typically do not execute business actions like POSTs, yet opening and closing many connections can still create server sessions, billing, or rate-limiting effects. If the failure is 401/403 or an incompatible subprotocol, continuous retrying solves nothing. For transient 503/timeout errors, bounded backoff, jitter, and a total deadline are essential.

## 13. Security for WebSocket Handshakes

1. **Prefer `wss://`** outside controlled test environments; verify certificates, hostnames, trust stores, and TLS policies.
2. **Never trust arbitrary user-supplied URIs.** If a backend service can open WebSockets to external URLs, enforce scheme/host/IP/DNS/redirect/proxy controls to prevent SSRF and internal metadata access.
3. **Authorization does not live in subprotocol names.** `Sec-WebSocket-Protocol: admin.v1` is only a message semantics agreement, granting no admin rights.
4. **Never log credentials.** Keep tokens out of URLs, raw handshake headers, cookies, and queries; log sanitized statuses and error codes.
5. **Validate `Origin` and authentication on the server.** The Java client builder does not replace endpoint protection rules.
6. **Do not trust HTTP 101 blindly.** Validate `Sec-WebSocket-Accept` and protocol/extensions; the JDK handles standard handshake checks.
7. **Cap message sizes** and session/concurrency counts in the app/server; a successful 101 does not prove subsequent data is safe.
8. **Never inject WebSocket protocol headers** via `header` or disable TLS checks to work around handshake errors.
9. **Do not use handshake SHA-1 for identity verification.** `Sec-WebSocket-Accept` only proves the server processed the key per RFC; TLS and application auth provide security.
10. **Never reconnect infinitely** when the server rejects handshakes; honor `Retry-After` when present and enforce rate-limit policies.

## 14. Diagnosing by Symptom

| Symptom | Check First | Do Not Conclude |
| --- | --- | --- |
| `buildAsync` times out | Connect/handshake deadline, DNS, proxy, TLS, whether server returns 101. | "The server definitely returned 403." |
| Future fails with 403 | `getResponse().statusCode()`, auth, permissions, `Origin`, reverse proxy. | "Java WebSocket has a framing bug." |
| Future fails with 200 | Endpoint returns plain HTTP instead of upgrading; path/router, whether WS server is enabled. | "WebSocket connected because HTTP succeeded." |
| Future fails after 101 | `Sec-WebSocket-Accept`, `Upgrade`/`Connection` headers, selected protocol, proxy rewrites. | "101 always means valid." |
| `getSubprotocol()==""` | Whether server picked a protocol, whether client offered any. | "Handshake always fails." |
| Server picked `events.v1` even though v2 was offered first | Server's supported list and selection policy. | "Java always picks the first element." |
| Sending works yet `onText` never fires | Whether `onOpen` calls `request(1)`, whether each callback requests more, unfinished fragments. | "`connectTimeout` is too short." |
| `onError` after several minutes | Network close/reset, message/lifecycle issue, idle policy. | "Opening handshake error." |
| `sendPing` succeeds yet app times out | Whether `onPong` arrived, ping payload/deadline, session state. | "Pong arrived because send future completed." |
| `wss` throws `SSLHandshakeException` | Trust store, chain, hostname, TLS/proxy. | "Just disable certificate validation." |
| Repeated 401/407 | Authentication flow, proxy identity, credential expiry. | "Retrying infinitely will fix it." |
| Closed with `abort` and saw no Close frame | Distinction between `abort` and graceful close, lifecycle. | "Peer received close code 1000." |

## 15. Pre-Deployment Checklist

1. Are `ws`/`wss` URI, endpoint path, network permissions, and proxy clearly defined?
2. Does the handshake have a **finite** timeout via `WebSocket.Builder.connectTimeout`?
3. Are `buildAsync` timeout, caller wait deadline, idle timeout, and send/receive timeouts separated?
4. Are subprotocol tokens valid, prioritized, and supported by the server?
5. After connecting, do you check `getSubprotocol()`, and if empty, how does the business contract handle it?
6. Are HTTP handshake exceptions classified via `getResponse().statusCode()` (when available), separate from TLS/I/O/timeout?
7. Are both pre-`onOpen` future errors and post-connect `Listener.onError` errors handled?
8. Does the listener call `request(n)` properly, assemble fragmented messages, and enforce byte/message budgets?
9. Is `sendClose` used for graceful closure and `abort` only when immediate termination is required?
10. Are authentication/TLS/certificates/`Origin` validated independently of subprotocol names?
11. Are reconnect/backoff/jitter, connection caps, and total deadlines implemented?
12. Do tests include local fixtures for valid 101, 403, unoffered protocols, timeouts, and mid-session socket drops?
13. Do logs record HTTP status, error category, negotiated subprotocol, and timings without leaking raw tokens/headers?
14. Are source code and JUnit/dependencies genuinely compatible with Java 11?

## 16. Practice Exercises

**Exercise 1 — Three deadlines:** Explain why `connectTimeout(Duration.ofSeconds(5))` cannot detect a silent WebSocket 30 minutes after opening. Design a heartbeat with `onPong` and a dedicated application deadline.

**Exercise 2 — Subprotocol:** The client offers `events.v2, events.v1`; the server chooses `events.v1`. What does `getSubprotocol()` return? What happens if the application only accepts schema v2? **Answer:** returns `events.v1`; the handshake may succeed, yet the app must close/reject or fall back to v1 per contract.

**Exercise 3 — None selected:** The client offers a protocol, yet the server omits `Sec-WebSocket-Protocol`. Can a `WebSocket` succeed? **Possible**; `getSubprotocol()==""`. Design a mandatory check if the app requires a protocol.

**Exercise 4 — HTTP 403:** Run `WebSocketHandshakeDemo.java` and explain why `buildAsync(...).get(...)` throws `ExecutionException` instead of creating a WebSocket; where do you retrieve HTTP 403?

**Exercise 5 — Invalid HTTP 101:** Change the fixture's `Sec-WebSocket-Accept` to a wrong string. Predict that the handshake will fail; never check status 101 alone while ignoring required headers.

**Exercise 6 — Timeout:** Modify the fixture to read the request and then return no HTTP response. Configure `connectTimeout` and outer `future.get` timeout; distinguish `HttpTimeoutException` on the future from `TimeoutException` on the waiting thread.

**Exercise 7 — Listener demand:** Override `onOpen` without calling `request(1)`; the WebSocket may open yet deliver no messages to the listener. Fix the code and explain why `request(1)` does not mean "only one message".

**Exercise 8 — Reconnect:** A gateway returns `503` for 1 minute. Design retries with exponential backoff + jitter, a maximum of N attempts/deadline, avoiding connection storms when many clients restart together.

**Exercise 9 — Security:** A service lets users enter any WebSocket URL. List the risks of SSRF, token exposure, and TLS downgrade, and how to enforce an endpoint allowlist.

**Exercise 10 — Close:** Compare `sendClose(1000, "bye")` and `abort()`. Why does send-Close future completion not prove the peer closed gracefully?

**Exercise 11 — Proxy:** WebSocket works on localhost yet returns 200 or 403 through a reverse proxy. Identify the hops and headers/routes to inspect. Never force Upgrade headers manually from the Java client when the builder already manages the handshake.

**Exercise 12 — Tests:** Add JUnit cases where the server returns 404 and where the server selects an unoffered subprotocol. Separate assertions on HTTP status from assertions on the subprotocol contract.

## 17. Official References and Summary

- [Java SE 11 — WebSocket.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Builder.html): `connectTimeout`, `subprotocols`, `header`, and `buildAsync`.
- [Java SE 11 — WebSocket](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.html): `getSubprotocol()`, `request(n)`, `sendPing`, `sendClose`, and `abort`.
- [Java SE 11 — WebSocket.Listener](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Listener.html): callbacks, `onOpen`, `onText` fragment/`last`, `onError`, and `onClose`.
- [Java SE 11 — WebSocketHandshakeException](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocketHandshakeException.html): opening handshake error and `getResponse()`.
- [Java SE 11 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpTimeoutException.html): timeout error during the HTTP connection/request phase.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455): `101 Switching Protocols`, `Sec-WebSocket-Key`/`Accept`, `Sec-WebSocket-Protocol`, frames, and close handshake.
- [JEP 321 — HTTP Client API](https://openjdk.org/jeps/321): WebSocket client in the standard JDK 11 API.

**Remember:** `connectTimeout` limits **connection establishment and the opening handshake**, not idle lifetime. `subprotocols(...)` only proposes names in priority order; **`getSubprotocol()`** reports the application protocol chosen by the server, which may be empty. HTTP handshake errors must be checked on **`buildAsync`'s future**, reading status from `WebSocketHandshakeException.getResponse()` when present; post-connection errors flow through **Listener/send futures**. Manage TLS, deadlines, receive demand, graceful close, and retries as distinct responsibilities so Java 11 WebSockets operate reliably and securely.
