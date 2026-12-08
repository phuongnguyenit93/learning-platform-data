# Handshake Timeouts, Error Reporting, and Closing TLS Connections in Netty

## 1. The Problem: A Connected TCP Socket Is Not Yet Secure TLS

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, we build asynchronous network clients and servers using Netty, leveraging `EventLoop`, `Channel`, `ChannelPipeline`, and codecs for TCP, HTTP, or WebSocket. When adding TLS, `SslHandler` handles handshaking, encryption, and decryption at the transport layer. A newly established TCP connection **does not mean** the TLS connection is complete, has authenticated the right peer, or is ready to accept business data.

Imagine a Netty server serving a WSS service. One client sends `ClientHello` and then stops communicating; if the server does not bound handshake duration, connection resources can remain tied up for a long time. Another client sends an invalid certificate; the server must reject it quickly and log the failure under control. When ending a valid session, the server must also manage sending a TLS `close_notify` alert, waiting for a reply within a bound, and closing the socket so resources are not held indefinitely.

This lesson focuses on **three tightly coupled operational responsibilities**:

1. Setting and understanding the deadline for TLS handshake completion in Netty.
2. Identifying, categorizing, and observing handshake errors, I/O errors, and certificate validation failures.
3. Closing connections at the right protocol layer, managing `close_notify`, close timeouts, and `Channel` resource cleanup.

After this lesson, you can configure `SslHandler`, write handlers consuming TLS events, distinguish timeout types, and build an appropriate closing workflow for both raw TLS over TCP and HTTPS/WSS.

## 2. Lifecycle of a TLS-Enabled Channel

For direct TLS over TCP (not an upgrade protocol like STARTTLS), the pipeline is typically arranged as:

```text
SocketChannel
  └─ SslHandler                ← TLS records, handshake, encrypt/decrypt
       └─ TlsLifecycleHandler ← Monitors handshake/close/error
            └─ HTTP codec / TCP frame decoder
                 └─ Business handlers
```

For WSS, **TCP connect → TLS handshake → HTTP Upgrade → active WebSocket** must complete in sequence. Each step can fail and has its own timeout.

```mermaid
stateDiagram-v2
    [*] --> TCP_CONNECTED: TCP connect succeeds
    TCP_CONNECTED --> TLS_HANDSHAKING: SslHandler starts handshake
    TLS_HANDSHAKING --> TLS_READY: Handshake succeeds
    TLS_HANDSHAKING --> FAILED: Timeout / TLS alert / auth failure / EOF
    TLS_READY --> APPLICATION_ACTIVE: HTTP Upgrade or protocol init completes
    TLS_READY --> CLOSING: Application-initiated close
    APPLICATION_ACTIVE --> CLOSING: Application-initiated close
    APPLICATION_ACTIVE --> FAILED: I/O error / decryption error
    CLOSING --> CLOSED: close_notify / deadline / socket closed
    FAILED --> CLOSED: Resource cleanup
    CLOSED --> [*]
```

Several signals must be distinguished:

| Signal | What Does It Indicate? | What Does It Not Guarantee? |
| --- | --- | --- |
| `channelActive()` | TCP channel is active | That TLS finished handshaking or certificates are valid |
| `SslHandshakeCompletionEvent.SUCCESS` | TLS handshake completed per TLS engine | That HTTP Upgrade or application login completed |
| `SslHandler.handshakeFuture()` succeeds | TLS handshake can be considered successful | That the peer will stay alive indefinitely |
| `SslHandler.sslCloseFuture()` | Inbound TLS closure state as observed by the handler | That HTTP/WebSocket close handshake completed fully |
| `channelInactive()` | Channel is no longer active | That the peer sent `close_notify` cleanly |
| `ChannelFuture` of `writeAndFlush()` succeeds | Netty completed the write operation across the outbound pipeline | That the remote application read and processed the data |

**Principle:** start operations requiring authenticated TLS only after receiving handshake success. For WSS, wait additionally for the WebSocket upgrade completion event before sending business WebSocket frames.

## 3. What Is a Handshake Timeout?

The TLS handshake exchanges messages and performs cryptography so two peers agree on TLS version, cipher suite, authenticate certificates, and derive session keys. It is an **asynchronous** process: Netty reads bytes from the socket, `SslHandler` decrypts TLS records, and advances the handshake as enough data arrives.

**Handshake timeout** bounds the duration `SslHandler` permits the handshake to continue. It protects the system against hung peers, broken networks, or connections intentionally lingering in the handshake state too long.

Typical scenarios:

- A client connects TCP and never sends `ClientHello`.
- A server or proxy responds too slowly and fails to deliver enough data to finish the handshake.
- A peer drops midway or an intermediary drops the connection.
- Client certificate verification in mTLS stalls due to high load or poor execution setup.
- A blocked `EventLoop` delays handshake processing or timers.

`SslHandler` provides the API:

```java
sslHandler.setHandshakeTimeoutMillis(8_000);
// Equivalent configuration semantics:
// sslHandler.setHandshakeTimeout(8, TimeUnit.SECONDS);
```

In this example, 8 seconds is an **illustrative value**, not a TLS requirement or optimal setting for every network. Actual timeouts depend on network latency, client devices, TLS provider, proxy infrastructure, server load, and business requirements.

### 3.1. Do Not Confuse with Other Timeouts

| Timeout | Applicable Layer | When Does It Matter? |
| --- | --- | --- |
| TCP connect timeout | Client-side TCP/Netty bootstrap | Socket cannot connect to peer yet |
| **TLS handshake timeout** | `SslHandler` | Socket exists, TLS handshake has not finished |
| HTTP request / WebSocket upgrade timeout | Application protocol | TLS is ready, but the next protocol step has not finished |
| Idle timeout | Reads/writes on an active connection | No activity per policy, peer is not necessarily dead |
| Application heartbeat timeout | Application | Peer did not answer heartbeat within dedicated deadline |
| **TLS close_notify flush/read timeout** | Closing TLS connection | Terminating an active TLS session |

Setting only a handshake timeout and assuming all hangs are handled is insufficient. For example, a connection can finish the handshake and then never send an HTTP request, holding resources indefinitely; that belongs to the application's request/idle timeout policy.

## 4. Configuring SslHandler and Server Pipeline

The following example uses Netty 4.1 and immediate TLS upon connection. It assumes the server's certificate chain and private key are deployed at dedicated paths, the certificate matches the private key, and `SslContext` is built at server startup.

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;

import java.io.File;

public final class SecureWebSocketServerInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext tlsContext;

    public SecureWebSocketServerInitializer(SslContext tlsContext) {
        this.tlsContext = tlsContext;
    }

    public static SslContext createTlsContext() throws Exception {
        return SslContextBuilder.forServer(
                new File("secrets/server-fullchain.pem"),
                new File("secrets/server-key.pem"))
                .build();
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        SslHandler tls = tlsContext.newHandler(ch.alloc());

        tls.setHandshakeTimeoutMillis(8_000);
        tls.setCloseNotifyFlushTimeoutMillis(3_000);
        tls.setCloseNotifyReadTimeoutMillis(2_000);

        ch.pipeline()
                .addLast("tls", tls)
                .addLast("tlsLifecycle", new TlsLifecycleHandler())
                .addLast("http", new HttpServerCodec())
                .addLast("httpAggregator", new HttpObjectAggregator(65_536))
                .addLast("ws", new WebSocketServerProtocolHandler("/ws"));
        // WebSocket business handlers are appended after "ws".
    }
}
```

Configuration significance:

- **Each channel gets a new `SslHandler`.** Never share `SslHandler` or `SSLEngine` across connections. `SslContext` is suitable for reuse.
- **`SslHandler` sits ahead of HTTP/WebSocket codecs.** Downstream protocols receive only decrypted TLS plaintext, never raw TLS records.
- **Set timeouts before adding the handler to the pipeline.** The handshake can begin as soon as the channel is active; pre-configuring avoids a gap between start and deadline setup.
- **Three timeouts serve different goals.** `setHandshakeTimeoutMillis` bounds the handshake; the two `close_notify` parameters bound safe closure.
- **Build context outside the EventLoop.** Never read private keys, trust stores, or invoke blocking secret managers inside `initChannel` per connection. The static context helper is illustrative; build once, validate, and pass into the initializer.

With TLS 1.3 and TLS 1.2, protocol versions, cipher suites, and certificate validation also depend on the provider/JDK and security policy. These timeouts do not replace certificate chain checks or client-side hostname verification.

## 5. Tracking Handshake Results via Events

`SslHandler` emits `SslHandshakeCompletionEvent` into the pipeline when the handshake succeeds or fails. This is a natural way for business handlers to know TLS is ready.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

public final class TlsLifecycleHandler extends ChannelInboundHandlerAdapter {

    private boolean handshakeReported;

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object event)
            throws Exception {
        if (event instanceof SslHandshakeCompletionEvent) {
            SslHandshakeCompletionEvent completion =
                    (SslHandshakeCompletionEvent) event;

            // Each Channel uses its own handler instance, not @Sharable.
            if (!handshakeReported) {
                handshakeReported = true;

                if (completion.isSuccess()) {
                    // Record success metrics here.
                    // For WSS, still wait for WebSocket HTTP Upgrade.
                } else {
                    Throwable cause = completion.cause();
                    // Categorize cause and log/record metrics safely.
                    // Never send verbatim certificate errors back to client.
                    ctx.close();
                }
            }
        }

        // Let downstream handlers observe the event if needed.
        super.userEventTriggered(ctx, event);
    }
}
```

Why keep `handshakeReported` state? A single failure can be observed via the **handshake event**, via `handshakeFuture()`, and subsequently via `exceptionCaught()` or `channelInactive()`. When integrating multiple observation points, unify where metrics are recorded so the same failure is not counted multiple times. This flag illustrates protection inside one handler; if another listener also records metrics, enforce a single unified policy.

In a WSS pipeline, a successful TLS handshake does not prove the HTTP `/ws` route upgraded. `WebSocketServerProtocolHandler.HandshakeComplete` belongs to the **next step** and can have an independent deadline.

### 5.1. Tracking via handshakeFuture

In addition to events, an `SslHandler` exposes `handshakeFuture()`, allowing the component initiating the connection to await the result without adding a separate handler:

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.handler.ssl.SslHandler;

SslHandler tls = channel.pipeline().get(SslHandler.class);
if (tls != null) {
    tls.handshakeFuture().addListener((ChannelFutureListener) future -> {
        if (future.isSuccess()) {
            // TLS handshake succeeded.
            // Next step can be HTTP Upgrade or application auth.
        } else {
            Throwable cause = future.cause();
            // Categorize and record metric (if not already recorded elsewhere).
            future.channel().close();
        }
    });
}
```

This snippet assumes `channel` was created by client/server bootstrap and the TLS handler is already in the pipeline. In a real client, you can register the listener after TCP connect succeeds; if the handshake already completed, Netty's future will still invoke the listener.

**Never call** `future.sync()` or `await()` inside the `EventLoop`: synchronous waits can block other channels and risk deadlocks. Use asynchronous listeners and callbacks.

## 6. Categorizing Handshake Failure Causes

An `SSLHandshakeException` is only the outer symptom. Root causes fall into several categories:

| Failure Category | Typical Indicators | Remediation |
| --- | --- | --- |
| **Handshake timeout** | `SslHandshakeTimeoutException` or handshake timeout message | Check slow network, timeout config, CPU/EventLoop load, silent client |
| **Untrusted certificate chain** | `PKIX path building failed`, `unable to find valid certification path` | Check verifier's trust store and intermediate CAs sent by peer |
| **Hostname mismatch** | `No subject alternative names matching...` | Check DNS/IP SAN, expected host, endpoint identification config |
| **Expired/not-yet-valid cert** | `CertificateExpiredException` or `CertificateNotYetValidException` | Check validity dates, system clock, and renewal workflow |
| **mTLS missing/invalid client cert** | TLS alerts such as `certificate_required`, `bad_certificate`, `unknown_ca` | Check `ClientAuth.REQUIRE`, client key manager, server trust manager |
| **Incompatible version/cipher** | `protocol_version`, `handshake_failure`, `no cipher suites in common` | Check TLS provider, versions, cipher suites, and both sides' configs |
| **Wrong protocol on TLS port** | `NotSslRecordException` | Check whether client sent plaintext HTTP/TCP to an HTTPS/WSS port |
| **Peer disconnected mid-handshake** | `ClosedChannelException`, `EOFException`, or `connection reset` | Check network path, proxy, concurrent timeouts, and client close behavior |
| **Malformed/undecryptable TLS record** | `SSLException`, bad record/MAC alerts | Check corruption, proxy interference, config; never process app data on failed session |

Actual messages vary by TLS version, JDK, OpenSSL provider, and decoder wrapping. For instance, inside `exceptionCaught()` you may see a `DecoderException` wrapping an `SSLException`. Always inspect the **cause chain** before assigning an observed error code.

Do not classify every `SSLException` as "bad certificate." An `SSLException` can reflect ciphertext corruption, abrupt closure, protocol misconfiguration, or integration bugs.

### 6.1. Do Not Return Internal Details to the Peer

For a TLS connection whose handshake did not finish, the server **cannot send a reliable HTTP response** because HTTP is not yet active on the secured channel. The TLS engine may emit an alert when appropriate, but the application should never attempt to send JSON/HTTP over a failed handshake.

Internal logs can record: timestamp, failure category, normalized/bounded peer address, configured server name, request or connection ID, TLS version if known, and sanitized cause. Avoid logging private keys, passwords, plaintext credentials, full client certificates unless necessary, or verbatim error messages containing sensitive data.

Clients should receive a policy-meaningful error, such as "Unable to establish a secure connection" with a stable internal code; never encourage users to disable certificate verification to proceed.

## 7. A Simple Helper for Classifying Errors

The following Java snippet illustrates walking the cause chain to determine observable metric categories. Do not treat exception message strings as long-term API contracts, as messages vary across providers.

```java
import io.netty.handler.ssl.NotSslRecordException;
import io.netty.handler.ssl.SslHandshakeTimeoutException;

import javax.net.ssl.SSLHandshakeException;
import javax.net.ssl.SSLException;
import java.security.cert.CertificateException;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

public final class TlsFailureClassifier {
    private TlsFailureClassifier() {}

    public static String category(Throwable error) {
        if (error == null) {
            return "unknown";
        }

        // Identity set prevents infinite loops on malformed cause chains.
        Set<Throwable> visited =
                Collections.newSetFromMap(new IdentityHashMap<>());

        boolean hasCertificateFailure = false;
        boolean hasHandshakeFailure = false;
        boolean hasGenericSslFailure = false;

        for (Throwable current = error;
             current != null && visited.add(current);
             current = current.getCause()) {

            if (current instanceof SslHandshakeTimeoutException) {
                return "handshake_timeout";
            }
            if (current instanceof NotSslRecordException) {
                return "not_tls_record";
            }
            if (current instanceof CertificateException) {
                hasCertificateFailure = true;
            }
            if (current instanceof SSLHandshakeException) {
                hasHandshakeFailure = true;
            } else if (current instanceof SSLException) {
                hasGenericSslFailure = true;
            }
        }

        if (hasCertificateFailure) return "certificate_validation";
        if (hasHandshakeFailure) return "handshake_failure";
        if (hasGenericSslFailure) return "ssl_error";
        return "transport_or_other";
    }
}
```

This is a **high-level classification** and does not catch every certificate validation failure because some providers translate errors solely into TLS alerts or messages. In a real system, combine root-cause logs, available TLS alert info, metrics from both sides, and classification rules tested against the chosen provider.

## 8. A Timeout Does Not Always Mean the Peer Is at Fault

Suppose the server bounds handshakes to 8 seconds. A client may be geographically distant, on a poor mobile link, or behind a proxy experiencing unusual latency. If the server's `EventLoop` is congested, both reading TLS records and firing timer callbacks are delayed.

Therefore, when handshake timeout rates rise, check:

- Distributions of TCP connect and TLS handshake times by client type, network region, and application version.
- CPU usage, scheduler delay, `EventLoop` lag, and blocking spots such as I/O, `Thread.sleep()`, or blocking queries in handlers.
- Certificate validation, mTLS, and TLS provider load, especially during bursts of new connections.
- Upstream proxy/load balancer limits, frontend idle timeouts, and connections reset before Netty receives full messages.
- Client retry frequency: synchronized retries can worsen overload.

The timeout value must balance tolerating slow networks against holding half-open connections. Wall-clock deadlines also depend on EventLoop scheduling, so Netty timeouts are **operational bounding mechanisms**, not guarantees that every channel closes to the exact millisecond.

To defend against floods of concurrent handshakes, combine connection limits, connection-rate limits, appropriate per-IP quotas, load shedding, and timeouts. Raising or lowering the handshake timeout alone does not stop resource abuse.

## 9. Closing TCP, Closing TLS, and Closing WebSocket Are Three Distinct Operations

An HTTPS/WSS connection spans multiple protocol layers, each with its own termination mechanism:

| Layer | Close Signal | Meaning |
| --- | --- | --- |
| WebSocket | `CloseWebSocketFrame` | Negotiates WebSocket session closure, optionally with a reason code |
| TLS | `close_notify` alert | Sender announces no further application data will follow on this TLS direction |
| TCP | FIN or RST | Ends or aborts socket byte transport |

A WebSocket Close frame can be encrypted as TLS application data and sent before TLS `close_notify`. Likewise, TLS `close_notify` is carried inside a TLS record before closing the transport.

**Never infer** that receiving TCP FIN/RST means the peer sent `close_notify`, or that receiving a WebSocket Close means the TLS closing handshake is complete.

### 9.1. What Is `close_notify` Used For?

`close_notify` is a TLS alert announcing the end of data from the sender. Clean closure helps the peer know the TLS stream ended as intended by the protocol, distinguishing intentional end-of-stream from truncation or transport faults.

In TLS 1.3, sending `close_notify` applies to the respective write direction; both sides may send independent close alerts. How an application handles full-duplex close, half-close, and waiting for the peer's alert depends on the TLS API/provider and upper-protocol policy. Use the mechanisms provided by `SslHandler` rather than hand-crafting raw TLS alert bytes.

Not every failing connection can close "politely." On handshake failure, socket reset, or unrecoverable TLS engine error, the software may need to close the Channel immediately. Never continue writing application data after TLS fails.

## 10. Bounding `close_notify` Timeouts in SslHandler

Netty lets you configure two timeouts for the close phase:

```java
SslHandler tls = sslContext.newHandler(channel.alloc());

// Deadline for flushing the close_notify alert to the transport.
tls.setCloseNotifyFlushTimeoutMillis(3_000);

// Deadline for waiting on peer's close_notify when close-wait applies.
tls.setCloseNotifyReadTimeoutMillis(2_000);
```

Distinguish clearly:

- **Close-notify flush timeout:** bounds how long to wait for flushing the close alert. If the channel cannot drain outbound bytes, Netty needs an escape hatch so the socket is not held forever.
- **Close-notify read timeout:** bounds waiting to receive `close_notify` from the peer on close paths that await peer response. Exact behavior depends on Netty version/API, so verify with real integration tests.
- **Handshake timeout:** applies before TLS becomes ready; does not replace the two close timeouts.

Values of 3 and 2 seconds here are illustrative. Choosing deadlines that are too short can truncate flushing data or cause clients to observe abrupt EOF; deadlines that are too long can retain Channels when peers vanish.

### 10.1. Closing the Channel Through the Pipeline

When the application wants to terminate an established TLS connection, close through the Channel pipeline:

```java
import io.netty.channel.ChannelFutureListener;

// Assumes ctx belongs to a handler downstream of SslHandler in the pipeline.
ctx.close().addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        // Channel closed successfully per Future.
    } else {
        // Record cleanup error if needed; do not retry close indefinitely.
    }
});
```

When a close propagates through `SslHandler` in the outbound pipeline, the handler gets a chance to perform TLS shutdown, including sending `close_notify` when state permits. **Never** craft raw TLS alerts or call `Socket.close()` outside the pipeline to bypass this mechanism during intentional closure.

Note: the snippet above handles **TLS/TCP connection closure** and does not yet perform WebSocket closure with close codes/reasons. For WSS, handle the WebSocket closing sequence before closing the Channel, according to `WebSocketServerProtocolHandler` mechanics and application deadlines.

## 11. Observing Peer `close_notify`

`SslHandler.sslCloseFuture()` lets you observe when inbound TLS closes as recognized by the handler. You can attach a listener to record peer closure, but never treat it as a business acknowledgment confirming all data was processed.

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.handler.ssl.SslHandler;

SslHandler tls = channel.pipeline().get(SslHandler.class);
if (tls != null) {
    tls.sslCloseFuture().addListener((ChannelFutureListener) future -> {
        if (future.isSuccess()) {
            // Observed inbound TLS closure.
        } else {
            // Inbound TLS closure failed/abnormal if reported by the API.
        }
    });
}
```

Some Netty versions also fire `SslCloseCompletionEvent` to report close status. In applications spanning Netty versions, choose a consistently supported monitoring mechanism and test normal closure, abrupt EOF, and resets explicitly.

`sslCloseFuture()` does not replace `Channel.closeFuture()`:

- `sslCloseFuture` tracks the inbound TLS layer.
- `closeFuture` tracks the `Channel` lifecycle.
- An abrupt TCP close from a peer can close the Channel without a valid `close_notify`.

If the application needs business proof that a message was processed, design an application-level acknowledgment; `close_notify` signals only the end of the TLS stream, not database persistence or command completion.

## 12. Controlled Closing Workflow for WSS

A normal WSS client may request closure with a WebSocket Close frame. The server handles it per RFC 6455 before closing the transport. The desired sequence is:

```mermaid
sequenceDiagram
    participant C as WebSocket client
    participant S as Netty server
    Note over C,S: TCP + TLS + WebSocket active
    C->>S: CloseWebSocketFrame (TLS application data)
    S-->>C: CloseWebSocketFrame reply
    Note over S: Close Channel via SslHandler
    S-->>C: TLS close_notify (if flushable)
    C-->>S: TLS close_notify (depending on peer close path)
    Note over C,S: TCP FIN/socket close per timeout
```

This is a **reference sequence**, not a guarantee that every step completes if the peer disconnects. In practice, protocol handlers may handle Close frames and initiate close automatically; deadline design depends on product needs. The application should:

1. Stop accepting new business requests on the closing channel.
2. Give the WebSocket close handshake a bounded chance to finish.
3. Close the Channel through the outbound pipeline so `SslHandler` runs TLS shutdown.
4. Clean up timeout/heartbeat tasks, queues, session state, and application-owned `ByteBuf` references.

**Do not** blindly call `writeAndFlush(CloseWebSocketFrame).addListener(CLOSE)` if policy requires waiting for the peer's Close reply; that can close immediately once the write finishes. To track bidirectional closure, use the protocol handler's close handshake support or a dedicated time-bounded state machine.

## 13. How Should Connections Close When TLS Handshake Fails?

When a handshake fails, the connection has not become an authenticated application session. The proper response is typically:

- Record the failure category via `SslHandshakeCompletionEvent` or `handshakeFuture()`, avoiding double counting.
- Close the `Channel`; do not try to send HTTP/WebSocket messages or keep the client open hoping TLS recovers on the same session.
- Let the TLS provider/Netty send an appropriate alert if protocol state permits. Never assume the peer will necessarily read that alert.
- Clean up application-created resources: timers, queues, pending auth sessions, metric gauges, and retained buffers.

### 13.1. `exceptionCaught` Should Not Swallow Every Exception

A monitoring handler should distinguish already-recorded TLS failures from subsequent business errors. Example:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import javax.net.ssl.SSLException;

public final class ChannelFailureHandler extends ChannelInboundHandlerAdapter {

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        String category = TlsFailureClassifier.category(cause);

        if (cause instanceof SSLException
                || category.equals("handshake_timeout")
                || category.equals("not_tls_record")
                || category.equals("certificate_validation")
                || category.equals("handshake_failure")
                || category.equals("ssl_error")) {
            // Record metric/log by category, checking if already recorded earlier.
            ctx.close();
            return;
        }

        // Dedicated policy for application errors; minimal example: close connection.
        ctx.close();
    }
}
```

This example illustrates only the close decision, omitting real logging implementation. When `TlsLifecycleHandler` already records handshake metrics, unify per-Channel accounting to avoid duplicate logs/metrics. Do not rely solely on outer `instanceof SSLException`, because exceptions may arrive wrapped inside `DecoderException`.

## 14. Common Mistakes When Configuring Timeouts

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sending application data right at `channelActive` | Business logic runs before peer identity is verified | Wait for `handshakeFuture()`/`SslHandshakeCompletionEvent.SUCCESS` |
| Using `ChannelOption.CONNECT_TIMEOUT_MILLIS` in place of handshake timeout | TCP connect finishes yet handshake can still hang | Configure `SslHandler.setHandshakeTimeoutMillis(...)` |
| Calling `sync()` inside an EventLoop callback to wait for handshake | Blocks other Channels, risks deadlock | Use asynchronous listeners |
| Setting a custom timer and forgetting to cancel it when handshake finishes | Drops healthy connections prematurely | Prefer `SslHandler` timeout APIs; manage custom state/timers carefully |
| Stacking `ReadTimeoutHandler` before and inside TLS indiscriminately | Another timeout closes the channel mid-handshake | Design per-stage deadlines and understand pipeline ordering |
| Checking only TCP `closeFuture()` | Cannot tell whether `close_notify` was received | Monitor inbound TLS close state additionally when needed |
| Disabling hostname verification to "fix" handshake failures | Loses host identity authentication | Issue proper certificates/SANs and configure trust store/endpoint identification |
| Logging raw certificates or secrets | Leaks sensitive material | Log error codes, minimal metadata, and restrict log access |
| Immediately retrying infinitely on trust/certificate errors | Amplifies load while policy failure persists | Separate configuration/auth errors from transient network errors |
| Failing to clean up resources when handshake aborts | Leaks timers, queues, sessions, or buffers | Clean up in `channelInactive`, `handlerRemoved`, and failure callbacks |

When upgrading from HTTP to HTTPS/WSS, also verify whether an upstream proxy **terminates TLS or forwards TLS end-to-end**. If TLS terminates at the proxy, the backend receives plaintext HTTP/WebSocket. Mistakenly placing `SslHandler` on a plaintext backend triggers `NotSslRecordException`; conversely, omitting TLS from the backend when the proxy forwards raw TLS records causes the HTTP decoder to fail on encrypted bytes.

## 15. Testing Timeouts and Connection Closure

Combine **handler unit tests** with **integration tests over real sockets and TLS engines**. `EmbeddedChannel` helps verify user event handling, message forwarding, cleanup, and certain scheduled tasks, but is insufficient to prove certificate validation or real-network `close_notify` behavior.

### 15.1. Scenario Matrix

| Scenario | How to Reproduce | Expected Outcome |
| --- | --- | --- |
| Normal TLS handshake | Client trusts server cert and completes reply | `handshakeFuture` succeeds before deadline |
| Client connects TCP then stays silent | TCP socket opens without sending TLS records | Handshake timeout triggers, Channel closes and cleans up |
| Wrong trust anchor | Client trust store does not trust server | Handshake fails; client sends no business requests |
| Hostname mismatch | Client connects with name missing from SAN | Handshake/endpoint verification fails per client config |
| Client sends plaintext to TLS port | Send raw HTTP `GET /` without TLS | Record/handshake error, Channel closes |
| Peer resets mid-handshake | Client closes socket abruptly | Handshake failure, no leaked tasks or buffers |
| Normal close | Server closes after app finishes, client responds | TLS closure completes, socket closes |
| Peer omits `close_notify` | Client intentionally ignores TLS close alert | Closes by timeout instead of hanging forever |
| Client cuts socket after sending data | RST/FIN without TLS close handshake | Distinguish abnormal close from `close_notify` close |
| Valid WSS Close | Client and server exchange WebSocket Close | No further application frames sent after closing starts |
| Many concurrent client timeouts | Load many incomplete handshakes | EventLoop stays unblocked, active channel count drops after deadline |

### 15.2. Suggestions for Building Integration Tests

1. Create a valid test CA/certificate for `localhost` and configure a test trust store; run the Netty TLS server on a loopback port.
2. Use a Netty client with `SslHandler` and hostname verification enabled; verify the handshake completes.
3. Use a plain TCP client to open a socket and send nothing; wait past the deadline and assert the server closes it. Use short deadlines **only in tests**, allowing margin for scheduler jitter.
4. Use a TLS client with a wrong trust store to verify the failure branch and avoid automatic retries.
5. Initiate close from both sides and inspect `sslCloseFuture()` and `closeFuture()`; test abrupt closes as well.
6. Loop many connections in a load test, observing handshake latency, event-loop lag, incomplete handshakes, and direct memory.

In handler unit tests handling events, you can simulate:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

EmbeddedChannel channel =
        new EmbeddedChannel(new TlsLifecycleHandler());

// Tests event-reaction logic ONLY, NOT a real TLS handshake.
channel.pipeline().fireUserEventTriggered(
        SslHandshakeCompletionEvent.SUCCESS);

channel.finishAndReleaseAll();
```

To test actual `SslHandler` timeouts, you need a real `SslHandler` and handshake progression. If using `EmbeddedChannel` with simulated time tasks, verify your Netty version's support; never assume firing a synthetic `SUCCESS` event tests TLS itself.

## 16. Operational Monitoring and Policy Tuning

Production systems should emit at least these minimal metrics:

| Suggested Metric | Why Is It Needed? |
| --- | --- |
| `tls_handshake_started_total` | Total connections that started a TLS handshake |
| `tls_handshake_succeeded_total` | Completed handshakes |
| `tls_handshake_failed_total{reason}` | Failure categorization without high-cardinality labels |
| `tls_handshake_duration_seconds` | Histogram or quantiles of handshake duration |
| `tls_handshake_inflight` | Channels currently handshaking and holding resources |
| `tls_close_notify_observed_total` | Peers observed terminating TLS with close notification |
| `tls_abrupt_close_total` | Unexpected closes, aiding network/proxy investigations |
| `event_loop_lag_seconds` | Distinguishes slow networks from stalled server processing |

Timeout metrics must separate **connect**, **handshake**, **idle**, **application response**, and **TLS close**. Do not assume the server is under attack solely because timeout rates rise; a misconfigured proxy deployment or regional network loss can look identical.

When configuring client-side retries:

- Transient network errors can retry with exponential backoff and jitter up to a bounded cap.
- Certificate chain, hostname mismatch, and key/cipher mismatches require fixing configuration or reissuing certificates; repeated retries will not fix them.
- If the system implements failover, each endpoint must be verified independently; never disable trust validation to shift traffic.

For controlled server shutdown, stop accepting new connections first, allow in-flight transactions a bounded window to complete, run application close protocols when applicable, and then close Channels through the TLS pipeline within an overall deadline. Finally, clean up resources and shut down the `EventLoopGroup` asynchronously per Netty's model; never block the EventLoop waiting synchronously across all channels.

## 17. Practice Exercises

**Exercise 1 — Handshake deadline.** Build a Netty server with `SslHandler` set to a 5-second timeout. Connect with a raw TCP socket and send zero bytes. Predict when the connection closes, measure the actual duration, and explain any variance.

**Exercise 2 — Three failure classes.** Build three clients: wrong trust store, hostname absent from SAN, and plaintext TCP sent to the TLS port. Classify the failures into metrics without leaking sensitive info or obscuring the root cause.

**Exercise 3 — Safe closure.** Using a valid TLS client/server pair, inspect `handshakeFuture`, `sslCloseFuture`, and `closeFuture` during a clean close. Run a second test snapping the socket shut abruptly; compare signals across both runs.

**Exercise 4 — WSS in protocol order.** Implement a WebSocket server over TLS. Track the TLS handshake and `WebSocketServerProtocolHandler.HandshakeComplete` separately, then execute a proper Close frame exchange. Ensure handlers never send WebSocket messages before HTTP Upgrade.

**Exercise 5 — Blocked EventLoop.** Introduce a controlled blocking task in a test environment to observe handshake timeouts and delayed timers. Refactor so blocking work runs on a dedicated executor, off the `EventLoop`.

## 18. Self-Assessment Questions

1. Why is `channelActive` insufficient to confirm TLS has authenticated the peer?
2. How do handshake timeout and TCP connect timeout differ in timing and root cause?
3. Why should you avoid calling `handshakeFuture().sync()` inside an `EventLoop`?
4. When a handshake fails, should the server attempt to send an HTTP 500 or JSON error body? Why or why not?
5. If a Channel closes TCP, is it certain the peer sent `close_notify`?
6. Why should you avoid counting the same handshake failure in both `SslHandshakeCompletionEvent` and `exceptionCaught`?
7. When must WebSocket be closed at the application layer before closing TLS?
8. Why do Netty timeouts not guarantee every connection closes at the exact millisecond?

**Answer hints:** (1) TCP does not complete TLS; (2) connect bounds opening the socket, handshake bounds TLS authentication; (3) blocks the EventLoop, delaying I/O and risking deadlocks; (4) HTTP is unavailable on a failed TLS channel—log/record metrics and close; (5) no; (6) prevents double counting; (7) once a WSS session is established and you want RFC 6455 clean closure; (8) timeouts depend on the scheduler, EventLoop load, and runtime state.

## 19. Conclusion

TLS handshakes need deadlines and must be observed as an independent stage after TCP connect. In Netty, use `SslHandler.setHandshakeTimeoutMillis(...)`, monitor `SslHandshakeCompletionEvent` or `handshakeFuture()`, classify failure causes, and allow business logic to run only after TLS succeeds. On closure, distinguish WebSocket Close, TLS `close_notify`, and TCP close; configure `close_notify` flush/read deadlines so channels are not held forever.

A well-managed TLS connection has a **clear lifecycle**, safe failure observability, non-blocking EventLoop execution, and deterministic resource cleanup. This is the foundation for running HTTPS/WSS and Netty TCP protocols safely and reliably under real load.

### References

- [RFC 8446 — TLS 1.3: Alerts and Closure](https://www.rfc-editor.org/rfc/rfc8446#section-6.1).
- [RFC 5246 — TLS 1.2: Closure Alerts](https://www.rfc-editor.org/rfc/rfc5246#section-7.2.1).
- [RFC 6455 — WebSocket: Closing Handshake](https://www.rfc-editor.org/rfc/rfc6455#section-7.1.2).
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html).
- [Netty 4.1 API — SslHandshakeCompletionEvent](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandshakeCompletionEvent.html).
- [Netty 4.1 API — SslHandshakeTimeoutException](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandshakeTimeoutException.html).
- [Netty 4.1 API — SslContextBuilder](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
