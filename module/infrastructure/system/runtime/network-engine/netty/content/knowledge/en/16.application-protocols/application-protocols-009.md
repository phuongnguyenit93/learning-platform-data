# Protocol Error Responses and Connection Close Decisions

In the **Application Protocols** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, a Netty server must handle valid requests, malformed input, unsupported commands, authentication failures, overload, and transport faults. When an error occurs, two separate decisions must be made:

1. **What should be sent back to the peer?** An application error code, a brief message, a retry hint, or nothing if no protocol has been established yet.
2. **Can the connection continue?** Keep it open for subsequent requests, pause inbound reads, close after sending an error, or close immediately?

Not every error warrants closing the TCP connection. A properly framed request with invalid arguments can usually be rejected while keeping the connection open for the next request. Conversely, if a length field is corrupted and the server can no longer tell where the next frame starts, continuing to parse can misalign the entire stream. In that case, closing the connection is the safe choice.

> **Decision principle:** Keep the connection open only when the server can still reliably determine message boundaries, session state, and how to proceed safely. When framing or security state is no longer trustworthy, terminate the connection. When only a single request is invalid, return a request-level error and preserve the session per policy.

This article uses Netty 4.1.x, TCP line framing for illustrative examples, and standard Channel/Future APIs. It aligns with building asynchronous network clients and servers: organizing `ChannelPipeline`, codecs, EventLoop, error handling, TLS, backpressure, and resource lifecycles.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish framing errors, syntax errors, business errors, authentication errors, overload errors, and internal errors.
2. Decide when to send an error response and keep the connection open, send an error and close, or close immediately.
3. Design an error envelope with stable codes, request IDs, and safe retry hints.
4. Understand why `writeAndFlush(...).addListener(ChannelFutureListener.CLOSE)` is needed to send an error before closing.
5. Avoid calling `ctx.close()` immediately before an error response has flushed.
6. Handle decoder errors, oversized frames, TLS handshake failures, and mid-frame EOFs.
7. Manage in-flight requests, late responses, cancellations, and cleanup on Channel close.
8. Apply rate limits, backpressure, and threshold-based closing after repeated violations.
9. Test error responses, connection preservation, and close-after-write using `EmbeddedChannel`.

## 2. Classifying errors at each layer

A Netty server typically involves multiple layers in processing a request:

```text
TCP transport
   ↓
TLS (if enabled)
   ↓
Framing decoder
   ↓
Message decoder / schema parser
   ↓
Authentication / authorization
   ↓
Business validation
   ↓
Application handler
```

Errors at each layer have different blast radii. Avoid collapsing every exception into a single "close on error" branch without understanding the current state.

| Error group | Example | Can continue? | Typically suitable policy |
| --- | --- | --- | --- |
| Transport | Socket reset, I/O failure, peer close | Usually no | Clean up state and end Channel |
| TLS handshake/record | Bad certificate, handshake failure, invalid record | Cannot run application protocol normally | Close TLS connection |
| Framing | Negative length, oversized frame, missing delimiter within limit | Usually no unless resync is possible | Send error if still safe, then close |
| Syntax/schema | Missing field, malformed command inside a complete frame | Yes | Return `MALFORMED_REQUEST`, keep session below threshold |
| Semantic/business | Negative amount, disallowed order state | Yes | Return business error, keep session |
| Authentication | Expired token, invalid credentials | Policy-dependent | Reject request; rate-limit or close after retries |
| Authorization | User lacks permission for operation | Usually yes | Return `FORBIDDEN`, never leak sensitive resources |
| Unsupported feature/version | Unsupported command or version | Depends on negotiation | Return `UNSUPPORTED`, may close if incompatible |
| Overload | Queue full, quota exhausted, service busy | Yes once load drops | Return `BUSY`/`RESOURCE_EXHAUSTED`, pause or bounded reject |
| Internal failure | Bug, dependency failure, unexpected state | Depends on impact | Return generic error if request safe; log details internally |

### 2.1. The single most important decision question

Before picking a close policy, answer:

- Did the server read a complete frame and know exactly where the request ended?
- Can the server skip the bad request and still find the exact first byte of the next frame?
- Are session and authentication states still trustworthy?
- Does the fault affect only the current request, or has it corrupted Channel/decoder/cryptographic state?
- Are other requests running concurrently on the same Channel?
- Can an error response be written within current memory/backpressure limits?
- Does keeping the connection open allow the peer to keep burning CPU, memory, or guessing credentials?

If framing is desynchronized, **never try to guess and parse the next request**. An error response cannot repair a byte stream whose boundaries are lost.

## 3. Two independent axes: error response and connection lifecycle

Error responses belong to the application protocol; closing the connection belongs to transport/session lifecycle. These two decisions combine in multiple ways:

| Response | Connection | Scenario |
| --- | --- | --- |
| Error response sent | Kept open | Malformed syntax inside complete frame; unsupported command |
| Error response sent | Closed after write completes | Oversized frame where decoder can still safely send a brief error |
| No error response | Closed immediately | TCP reset, TLS handshake failure pre-protocol, severely broken stream |
| Success response sent | Closed after write | Client sends `QUIT` or session ends orderly |
| No immediate response | Kept open but paused | Server overloaded with explicit backpressure and timeouts |

Never equate "called write" with "peer received the response." A successful `ChannelFuture` means Netty completed the transport write, not that the client application read and processed the bytes. When business confirmation is needed, the protocol must define an application-layer ACK.

### 3.1. Error response while keeping the connection open

Suppose the client sends:

```text
REQ req-17 PING
REQ req-18 UNKNOWN
REQ req-19 PING
```

The server can reply:

```text
RES req-17 OK PONG
RES req-18 ERR UNKNOWN_COMMAND
RES req-19 OK PONG
```

The second request failed at the command level, yet framing and request ID remained valid. The server rejects that single request and continues serving subsequent ones.

### 3.2. Error response followed by close

Suppose a peer sends an oversized frame. The server can send a generic error if a safe outbound path remains:

```text
RES - ERR FRAME_TOO_LARGE
```

Once the write finishes, the server closes the Channel. The `-` marks that no reliable request ID could be parsed from the broken frame. Never echo peer-controlled lengths or payloads inside error responses.

### 3.3. Immediate close

When a TLS handshake fails to complete, no application protocol has been established. Sending a plaintext application error line makes no sense and can leak details. Let the TLS layer handle the failure and close according to TLS policy.

Similarly, if the socket was reset or the peer already closed, sending a response is impossible. Clean up state and record the event.

## 4. Designing stable error responses

Error responses are part of your public protocol. Clients should rely on **stable error codes**, not descriptive prose that changes across versions or locales.

A general error envelope can contain:

| Field | Purpose | Rule |
| --- | --- | --- |
| `requestId` | Match response to request | Echo only a parsed and validated ID |
| `status` | `OK` or `ERR` | Stable enum value |
| `code` | Machine-readable error code | Must not vary with log text |
| `message` | Brief human-readable summary | Never include stack traces, SQL, paths, or secrets |
| `retryable` | Hint whether retrying may succeed | Must align with idempotency and actual state |
| `retryAfterMs` | Suggested wait under overload | Bounded and optional depending on error |

Illustrative JSON example:

```json
{
  "requestId": "req-42",
  "status": "ERR",
  "code": "RESOURCE_EXHAUSTED",
  "message": "Server is temporarily busy",
  "retryable": true,
  "retryAfterMs": 500
}
```

Not every protocol needs all fields. Binary protocols can encode them as enums and integers; text protocols can use a concise response line. What matters is that clients can branch reliably on `code`.

### 4.1. What should error codes represent?

| Code | Meaning | Client handling hint |
| --- | --- | --- |
| `MALFORMED_REQUEST` | Invalid request syntax/schema | Fix request; do not retry verbatim |
| `FRAME_TOO_LARGE` | Frame exceeded limit | Shrink payload; connection typically closes |
| `UNSUPPORTED_VERSION` | Protocol version unsupported | Select compatible version |
| `UNKNOWN_COMMAND` | Command does not exist | Check API/protocol |
| `UNAUTHENTICATED` | Unauthenticated or invalid credentials | Re-authenticate through safe flow |
| `FORBIDDEN` | Insufficient permissions | Do not retry with same privileges |
| `INVALID_ARGUMENT` | Invalid parameter value | Fix input data |
| `CONFLICT` | Conflicting business state | Read latest state before deciding |
| `BUSY` | Service temporarily unable to accept work | Retry with backoff if operation is safe |
| `DEADLINE_EXCEEDED` | Timeout/deadline missed | Query status if request had side effects |
| `CANCELLED` | Request canceled per contract | Do not assume side effects rolled back |
| `INTERNAL_ERROR` | Unclassified internal failure | Use request ID to inspect support logs |

### 4.2. Never turn error messages into information leaks

Never return to clients:

- Stack traces or internal class names.
- SQL queries, connection strings, hostnames, or file paths.
- Tokens, credentials, or sensitive certificate details.
- Verbatim request payloads if they might carry secrets.
- States letting attackers enumerate valid vs. nonexistent accounts when hiding existence is required.
- Details of internal services or topology.

Clients need `code` and `requestId`; operators need detailed logs inside controlled observability systems. Never conflate those two audiences in a single error string.

### 4.3. Retryable does not mean retrying is unconditionally safe

If the server replies `BUSY`, retrying after backoff may make sense. However, if a request partially executed side effects, timeouts or disconnects give the client no proof that the operation rolled back.

For order creation, payments, or data mutations, use an **idempotency key** or request ID with clear semantics. Error responses should distinguish "never admitted," "admitted but incomplete," and "completed" when clients must decide whether to retry.

## 5. Rules for keeping vs. closing a connection

Use the matrix below as a starting point. Your specific protocol must still document all edge cases.

| Condition | Response | Connection policy | Rationale |
| --- | --- | --- | --- |
| Complete frame, syntax error | `MALFORMED_REQUEST` | Keep, increment violation counter | Boundaries remain clear |
| Valid request, invalid business argument | `INVALID_ARGUMENT` | Keep | Only this request failed |
| Unsupported command | `UNKNOWN_COMMAND` | Keep or negotiate version | Next request can still parse |
| Negative/overflowing length or oversized frame | Optional generic error | Usually close after write | Stream can no longer be trusted |
| Incomplete header bytes | No response yet | Wait within deadline | Normal TCP fragmentation |
| EOF mid-frame | Usually no response | Close/cleanup | Incomplete request |
| TLS handshake failure | No application error | Close | No secure application channel yet |
| Single auth failure | `UNAUTHENTICATED` | Policy-dependent | May permit bounded re-auth |
| Repeated violations/auth failures | Optional final error | Close or rate-limit | Curb brute force and abuse |
| Queue full before task admitted | `BUSY` | Keep if within quota; may pause | Allows controlled client retry |
| Internal exception corrupting session state | `INTERNAL_ERROR` if safe | Close | Avoid running with broken state |
| Client sends valid `QUIT` | `BYE` | Close after write | Orderly termination |

### 5.1. Recoverable request errors

Keep the connection open when all of these hold:

- The frame was decoded completely.
- The request ID or next frame boundary remains unambiguous.
- The decoder is not in a discard/malformed state.
- Session state is intact.
- The error response is small and writable.
- Continuing violates no security or rate-limit policy.

### 5.2. Errors that break framing synchronization

Close whenever the server cannot determine with certainty where the next frame starts. Examples:

- A length field declares a frame beyond the maximum limit.
- A custom decoder detects an invalid length.
- Delimiter framing exceeds max length and the protocol has no reliable resynchronization.
- A binary parser encounters an unrecoverable header structure.
- The client closes mid-frame with no resume mechanism.

Never skip an arbitrary number of bytes to "try parsing onward." That can cause the server to interpret payload bytes as commands or authorization fields.

### 5.3. Security faults and repeated violations

A single unauthorized request may warrant just returning `FORBIDDEN`. However, the following signals require stricter action:

- Multiple malformed requests within one session.
- Credential guessing or token probing.
- Repeatedly sending oversized messages.
- Flooding invalid inputs at high rates.
- Intentionally holding partial frames open to exhaust memory.
- Repeating rejected operations despite explicit error responses.

Use violation counters, token buckets, per-IP/per-account rate limits, and connection admission control. Bound counters and update them on the Channel's owning executor. Never let a single harmless mistake tear down healthy connections indiscriminately.

## 6. Close immediately vs. close after sending response?

This is a crucial Netty implementation detail.

### 6.1. Why writeAndFlush followed immediately by close is broken

Dangerous pattern:

```java
ctx.writeAndFlush("ERR FRAME_TOO_LARGE\n");
ctx.close();
```

`writeAndFlush()` is asynchronous. Calling `ctx.close()` right afterward can close the transport before the write completes; the client may never receive the error response.

### 6.2. Using ChannelFutureListener.CLOSE

Proper pattern to send a response and then close:

```java
ctx.writeAndFlush("ERR FRAME_TOO_LARGE\n")
    .addListener(ChannelFutureListener.CLOSE);
```

`ChannelFutureListener.CLOSE` closes the Channel once the write completes, whether the write succeeds or fails. To keep the connection open on success and close only on failure, use `CLOSE_ON_FAILURE`:

```java
ctx.writeAndFlush("ERR UNKNOWN_COMMAND\n")
    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
```

Never call `sync()` or `await()` to wait for writes inside a handler. Listeners are driven by Netty Futures; synchronous waiting on the EventLoop can block the very thread needed to process I/O and complete the Future.

### 6.3. Write Future success is not an application ACK

When a write Future succeeds, Netty/transport has completed writing the bytes. That does not prove the peer application parsed or committed the response. If the protocol requires confirmation, the client must send a separate ACK or follow-up carrying the correlation ID.

For close-after-write, TCP preserves byte order prior to FIN, though the application should still account for clients disconnecting or resetting before the response arrives.

## 7. TCP protocol example with error responses and close policy

This example uses a simple ASCII line protocol:

```text
Request:
REQ <requestId> <command>\n

Success response:
RES <requestId> OK <value>\n

Error response:
RES <requestId> ERR <errorCode>\n

Commands:
PING  → PONG
CLOSE → BYE then close connection
Other command → UNKNOWN_COMMAND, keep connection
Malformed syntax → MALFORMED_REQUEST
Three malformed requests → send final error then close
Frame over limit → FRAME_TOO_LARGE then close
```

Request IDs accept only `A-Z`, `a-z`, `0-9`, underscore, and hyphen, up to 32 characters. If no valid ID exists, the server uses `-` to indicate correlation is unavailable. Error codes are fixed strings; arbitrary user input is never echoed.

### 7.1. Pipeline

```text
Inbound:
TCP bytes
  → LineBasedFrameDecoder(max 256)
  → StringDecoder(US_ASCII)
  → ProtocolHandler

Outbound:
ProtocolHandler
  → StringEncoder(US_ASCII)
  → TCP socket
```

`LineBasedFrameDecoder` determines each request's boundary. If a line is too long, the framing decoder raises `TooLongFrameException`; the server does not treat the remainder as a valid request. `StringDecoder` turns frames into Strings; the handler processes only bounded requests.

### 7.2. Netty 4.1 server code

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;

public final class ProtocolErrorServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("lineFrame",
                                new LineBasedFrameDecoder(
                                    256, true, true))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.US_ASCII))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.US_ASCII))
                            .addLast("protocol",
                                new ProtocolHandler());
                    }
                })
                .bind("127.0.0.1", 9102)
                .sync() // Wait only on main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9102");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    static final class ProtocolHandler
            extends SimpleChannelInboundHandler<String> {
        private static final Pattern REQUEST_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,32}");
        private static final int MAX_VIOLATIONS = 3;

        // Handler runs on the child Channel's executor.
        private int violations;
        private boolean closing;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {
            if (closing) {
                return; // Base handler still auto-releases message.
            }

            String[] fields = line.split(" ", -1);
            String requestId = fields.length >= 2
                    && REQUEST_ID.matcher(fields[1]).matches()
                ? fields[1]
                : "-";

            if (fields.length != 3
                    || !"REQ".equals(fields[0])
                    || "-".equals(requestId)
                    || fields[2].isEmpty()) {
                rejectMalformed(ctx, requestId);
                return;
            }

            String command = fields[2];

            if ("PING".equals(command)) {
                writeResponse(ctx,
                    "RES " + requestId + " OK PONG\n", false);
            } else if ("CLOSE".equals(command)) {
                writeResponse(ctx,
                    "RES " + requestId + " OK BYE\n", true);
            } else {
                // Valid syntax, unsupported command.
                writeResponse(ctx,
                    "RES " + requestId + " ERR UNKNOWN_COMMAND\n",
                    false);
            }
        }

        private void rejectMalformed(
                ChannelHandlerContext ctx, String requestId) {
            violations++;
            boolean close = violations >= MAX_VIOLATIONS;

            writeResponse(ctx,
                "RES " + requestId + " ERR MALFORMED_REQUEST\n",
                close);
        }

        private void writeResponse(
                ChannelHandlerContext ctx,
                String response,
                boolean closeAfterWrite) {
            if (closeAfterWrite) {
                // Mark immediately to skip requests already in this read batch.
                closing = true;
            }

            ChannelFuture write = ctx.writeAndFlush(response);
            if (closeAfterWrite) {
                write.addListener(ChannelFutureListener.CLOSE);
            } else {
                write.addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            if (closing) {
                ctx.close();
                return;
            }

            closing = true;

            if (isFramingFailure(cause)) {
                // No trustworthy request ID at the framing layer.
                ctx.writeAndFlush("RES - ERR FRAME_TOO_LARGE\n")
                    .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            // Never send internal exception details to clients.
            System.err.println("Protocol channel failure: "
                + cause.getClass().getSimpleName());
            ctx.close();
        }

        private static boolean isFramingFailure(Throwable cause) {
            for (Throwable current = cause;
                    current != null;
                    current = current.getCause()) {
                if (current instanceof TooLongFrameException
                        || current instanceof CorruptedFrameException) {
                    return true;
                }
            }
            return false;
        }
    }
}
```

### 7.3. Explaining the server's design decisions

- `REQ id PING`: valid syntax, replies `OK PONG`, keeps connection open.
- `REQ id UNKNOWN`: valid syntax, unsupported command; replies `UNKNOWN_COMMAND`, keeps connection open.
- `BROKEN`: lacks valid request structure; replies `MALFORMED_REQUEST`. After three violations, marks `closing` immediately, sends the final response, and closes.
- Line exceeding 256 bytes: `LineBasedFrameDecoder` throws `TooLongFrameException`; server sends a generic error without request ID and closes after write.
- Other exceptions: log internal error class, close Channel, and reveal no stack traces to peers.
- `CLOSE`: sends `BYE` and closes after write.
- Handler extends `SimpleChannelInboundHandler<String>`; `String` is not reference-counted and the handler does not retain payloads past callbacks.
- `closing` is updated only on the Channel's executor, so `synchronized` is unnecessary here. If state is touched from another business executor, serialize onto the EventLoop or synchronize appropriately.

**Example limitations:** This is a minimal text protocol to highlight policy. It lacks authentication, TLS, multiplexed concurrent requests, global rate limiting, metrics, and schema version negotiation. `LineBasedFrameDecoder` bounds line length; production applications also need timeouts against slow-drip peers.

### 7.4. Java test client

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class ProtocolErrorClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9102);
             BufferedReader in = new BufferedReader(
                 new InputStreamReader(
                     socket.getInputStream(), StandardCharsets.US_ASCII));
             BufferedWriter out = new BufferedWriter(
                 new OutputStreamWriter(
                     socket.getOutputStream(), StandardCharsets.US_ASCII))) {

            socket.setSoTimeout(3000);

            send(out, "REQ req-1 PING");
            System.out.println(in.readLine());

            send(out, "REQ req-2 UNKNOWN");
            System.out.println(in.readLine());

            send(out, "REQ req-3 PING");
            System.out.println(in.readLine());

            send(out, "REQ req-4 CLOSE");
            System.out.println(in.readLine());
            // After BYE, the server closes the connection orderly.
        }
    }

    private static void send(BufferedWriter out, String line)
            throws Exception {
        out.write(line);
        out.write("\n");
        out.flush();
    }
}
```

Expected output:

```text
RES req-1 OK PONG
RES req-2 ERR UNKNOWN_COMMAND
RES req-3 OK PONG
RES req-4 OK BYE
```

To test syntax errors, open a fresh connection and send `BROKEN` three times. The server replies with three `MALFORMED_REQUEST` errors and then closes. To test oversized frames, send a line longer than 256 bytes and observe `FRAME_TOO_LARGE` before EOF if the response write completes.

This client uses blocking I/O solely for testing the protocol; never copy this style into a Netty EventLoop.

## 8. Handling decoder errors and business errors at the right layer

### 8.1. Framing decoder throws an exception

When a decoder throws an error, downstream business handlers can receive it in `exceptionCaught` if positioned after the decoder. When the decoder can no longer track frame boundaries, the policy is normally to close.

Never catch and swallow the error so the decoder keeps reading untrusted bytes. With length prefixes, one corrupted length shifts every subsequent byte offset.

### 8.2. Semantic validation returns responses rather than throwing exceptions

When a request is completely framed but has invalid arguments:

```java
if (amount <= 0) {
    ctx.writeAndFlush("ERR INVALID_AMOUNT\n");
    return; // Request failed; Channel remains usable.
}
```

Avoid throwing exceptions for predictable user input errors. Normal validation should return explicit error responses without stack-trace and exception overhead on the hot path.

### 8.3. Internal exceptions require different handling than protocol errors

If business code throws `NullPointerException` or hits an unexpected internal state, never expose `cause.getMessage()` to the client. Emit a generic `INTERNAL_ERROR` if the request state is safe and the protocol permits it, and log full details server-side with the request ID. If Channel/request state is corrupted, close.

Never let exceptions escape handlers without a policy. Likewise, never catch `Throwable` and continue blindly; fatal JVM errors must be handled according to severity and runtime environment.

## 9. TLS: errors before and after the application protocol starts

TLS adds a layer ahead of application framing:

```text
Socket bytes
   ↓
SslHandler: handshake + decrypt/encrypt
   ↓
Length/line frame decoder
   ↓
Application protocol handler
```

### 9.1. Handshake failure

Before the handshake finishes, the server has no authenticated application channel. A plaintext line such as `ERR AUTH_FAILED` is inappropriate. Handle `SslHandshakeCompletionEvent` or the handshake Future, record metrics/logs as needed, and close per TLS policy.

Do not expose certificate validation internals to peers if doing so leaks sensitive details. Clients expect standard TLS alerts from the TLS stack, not homegrown application errors.

### 9.2. Application protocol errors after TLS handshake

Once TLS succeeds, application handlers can send error responses through the pipeline. `SslHandler` encrypts outbound writes flowing backward toward transport.

Pipelines are typically registered in inbound order:

```java
ch.pipeline()
    .addLast("tls", sslHandler)
    .addLast("frame", new LineBasedFrameDecoder(256, true, true))
    .addLast("decode", new StringDecoder(StandardCharsets.US_ASCII))
    .addLast("encode", new StringEncoder(StandardCharsets.US_ASCII))
    .addLast("protocol", new ProtocolHandler());
```

Inbound flows through TLS first and then framing; outbound flows from the protocol handler back through the encoder and then TLS. If TLS/record state is broken, never try to send an application response over an invalid secure channel.

### 9.3. Do not confuse application authentication with TLS authentication

TLS certificate authentication and application login/authorization are two separate layers. TLS success does not automatically grant permission for every command. Conversely, an application credential error after TLS does not necessarily require immediate close if policy permits bounded re-authentication.

## 10. Overload, timeouts, and backpressure

When a server runs out of capacity, immediately closing every connection can trigger a retry storm. Yet keeping connections open and admitting unbounded work worsens the overload.

An overload policy can combine:

- Cap concurrent in-flight requests per Channel.
- Cap total in-flight bytes and tasks in bounded executors.
- When queues are full, reject new safely parsed requests with `BUSY`.
- If brief waiting is acceptable, pause inbound reads via `setAutoRead(false)` and resume when capacity returns.
- Enforce wait deadlines; never hold requests in memory indefinitely.
- Close or rate-limit peers that persistently exceed quotas.
- Keep error responses small to avoid adding outbound pressure.

### 10.1. isWritable and inbound pausing

`channel.isWritable()` reflects outbound buffer pressure against watermarks. If the server cannot flush responses because a peer reads slowly, generating more responses grows the outbound queue.

`setAutoRead(false)` throttles new inbound reads, but pause reasons must be coordinated. If multiple handlers toggle auto-read independently, one handler re-enabling reads prematurely can break another's backpressure. Designate a single flow-control owner or track explicit pause reasons.

### 10.2. Error responses also consume resources

An attacker can send thousands of malformed requests to force the server to build thousands of error replies. Therefore:

- Cap error response sizes.
- Rate-limit error responses.
- Increment violation counters and close past a threshold.
- Never echo peer payloads or long messages.
- Never generate stack traces for expected input errors.
- If outbound is already unwritable, prefer closing or dropping per policy over queuing infinite errors.

### 10.3. Deadlines and timeouts are not identical

Read-idle timeout measures intervals with no inbound activity; request deadlines measure processing duration for a specific request. A client dripping one byte every few seconds can evade idle timeouts while never completing a frame within deadline. Enforce per-phase timeouts or overall deadlines.

On timeout, if framing and request ID remain intact, you can reply `DEADLINE_EXCEEDED` and keep the connection. Downstream work still running must be canceled/cleaned up per contract, with late results discarded. Never assume a timeout rolled back side effects.

## 11. Multiple concurrent requests and close policy

One Channel can multiplex several concurrent requests. When one request fails, other independent requests do not necessarily have to close. However, if a framing error desynchronizes the stream, the entire Channel is affected.

| Error scope | Current request | Other requests on same Channel | Channel |
| --- | --- | --- | --- |
| Validation error | Rejected | Continue | Kept |
| Unknown command | Rejected | Continue | Kept |
| Request timeout | Marked timed out/canceled | Continue if independent | Usually kept |
| Decoder framing failure | Cannot trust frame | Cannot parse safely | Closed |
| TLS record failure | Unsafe | Unsafe | Closed |
| Connection reset | Cannot send | Cannot send | Closed |
| Server overload | Rejected/paused | Throttled by quota | Kept or closed per policy |

### 11.1. Closing a Channel does not automatically stop business tasks

Tasks running on a business executor can continue after the client disconnects. On `channelInactive`:

- Mark the session closed.
- Cancel pending timers and queued tasks where possible.
- Signal cancellation tokens for running tasks.
- Release session-owned ByteBufs/references once consumers are done.
- Discard late responses if the Channel is closed.
- Record committed business side effects if reconciliation is needed.

Never release a buffer actively read by a worker merely because the Channel closed. Wait for the consumer to finish per ownership contract or pass an independent snapshot.

### 11.2. Never write responses after close

Every async callback should return to the Channel's executor to verify state before writing:

```java
businessFuture.addListener(result ->
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive() || session.isClosing()) {
            releaseLateResultIfOwned(result);
            return;
        }

        ctx.writeAndFlush(toResponse(result));
    })
);
```

This is pseudocode: `businessFuture`, `session`, `releaseLateResultIfOwned`, and `toResponse` are application-defined. The point is that **late results must be discarded and cleaned up**, never written to an old Channel.

## 12. Close sequencing and Channel lifecycle

A connection can transition through these states:

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> CLOSING: QUIT / fatal protocol error
    OPEN --> OPEN: recoverable request error
    OPEN --> CLOSING: write failure / transport error
    CLOSING --> CLOSED: close future completes
    OPEN --> CLOSED: peer disconnect / reset
    CLOSED --> [*]
```

- `OPEN`: admits and processes requests within quota.
- `CLOSING`: admits no new requests; may be flushing a final response.
- `CLOSED`: releases Channel-bound state and discards late results.

Mark `CLOSING` **before** writing the final response so any trailing requests already inside the inbound batch are skipped. Only one session owner should coordinate closing; other handlers may request closure without racing on ordering.

### 12.1. channelInactive is the cleanup hook

In the session handler:

```java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    session.markClosed();
    session.cancelPendingTimers();
    session.requestCancellationOfRunningWork();
    ctx.fireChannelInactive();
}
```

This is pseudocode since `session` represents application state. If cleanup must run on another executor, hand off cleanly without retaining unbounded references. Never block the EventLoop waiting for all business tasks to finish.

### 12.2. Half-close and protocol shutdown

TCP supports socket-level half-close, so the application protocol must decide whether reading continues after outbound shutdown. If no half-close semantics are defined, treat disconnect/EOF as session termination and clean up.

With TLS, graceful shutdown includes `close_notify`. Never replace the TLS close flow by writing a plaintext application error after TLS state breaks.

## 13. Testing with EmbeddedChannel

`EmbeddedChannel` tests framing, error responses, and close policies without real sockets. Verify both **response contents** and **Channel state**.

### 13.1. Helper for reading outbound ByteBufs

Because the example pipeline uses `StringEncoder`, outbound responses are ByteBufs:

```java
private static String readResponse(EmbeddedChannel channel) {
    ByteBuf response = channel.readOutbound();
    if (response == null) {
        throw new AssertionError("Missing response");
    }

    try {
        return response.toString(StandardCharsets.US_ASCII);
    } finally {
        response.release();
    }
}
```

The test owns the message returned by `readOutbound()` and must release it. Do not release it again after `finishAndReleaseAll()` once removed and released.

### 13.2. Testing a request error that keeps the connection open

```java
EmbeddedChannel channel = new EmbeddedChannel(
    new LineBasedFrameDecoder(256, true, true),
    new StringDecoder(StandardCharsets.US_ASCII),
    new StringEncoder(StandardCharsets.US_ASCII),
    new ProtocolErrorServer.ProtocolHandler()
);

try {
    channel.writeInbound(Unpooled.copiedBuffer(
        "REQ req-1 PING\n", StandardCharsets.US_ASCII));
    if (!"RES req-1 OK PONG\n".equals(readResponse(channel))) {
        throw new AssertionError("Wrong PING response");
    }

    channel.writeInbound(Unpooled.copiedBuffer(
        "REQ req-2 UNKNOWN\n", StandardCharsets.US_ASCII));
    if (!"RES req-2 ERR UNKNOWN_COMMAND\n".equals(
            readResponse(channel))) {
        throw new AssertionError("Wrong command error");
    }

    if (!channel.isActive()) {
        throw new AssertionError("Recoverable error closed channel");
    }
} finally {
    channel.finishAndReleaseAll();
}
```

This test proves an unsupported command fails only that request; the Channel stays active and ready for subsequent requests.

### 13.3. Testing threshold violations followed by close

```java
channel.writeInbound(Unpooled.copiedBuffer(
    "BROKEN\n", StandardCharsets.US_ASCII));
assertEquals("RES - ERR MALFORMED_REQUEST\n", readResponse(channel));

channel.writeInbound(Unpooled.copiedBuffer(
    "BROKEN\n", StandardCharsets.US_ASCII));
assertEquals("RES - ERR MALFORMED_REQUEST\n", readResponse(channel));

channel.writeInbound(Unpooled.copiedBuffer(
    "BROKEN\n", StandardCharsets.US_ASCII));
assertEquals("RES - ERR MALFORMED_REQUEST\n", readResponse(channel));

channel.runPendingTasks();
if (channel.isOpen()) {
    throw new AssertionError("Channel should close after threshold");
}
```

This snippet assumes a test framework providing `assertEquals`; in a real test class, initialize the Channel as above and release it in `finally`. Adjust `ProtocolHandler` visibility if tests live in a different package.

### 13.4. Testing oversized frames and close-after-write

Build a pipeline with `LineBasedFrameDecoder(16, true, true)` and the error handler. Send a line longer than 16 bytes and verify:

1. The decoder throws `TooLongFrameException`.
2. The handler produces the generic error response.
3. The write Future completes.
4. The close listener closes the Channel.
5. The test reads the outbound buffer, verifies its contents, and releases it.

With `EmbeddedChannel`, callbacks often run only when pending tasks execute; call `runPendingTasks()` as needed. Do not assert `channel.isOpen()` immediately before the close listener has executed in the test harness.

### 13.5. Test matrix

| Test | Expected outcome |
| --- | --- |
| Valid request | OK response, Channel stays open |
| Unknown command | Correct error code, Channel stays open |
| First malformed request | Error response, Channel stays open |
| Malformed past threshold | Final response, Channel closes |
| Oversized frame | Framing error, close policy enforced |
| Write failure | Channel closes, no infinite retry |
| Client disconnect | Session and pending resources cleaned up |
| TLS handshake failure | No plaintext app error sent |
| Late business result | Nothing written to closed Channel |
| Queue full | BUSY/reject/pause per quota |
| Slow-reading peer | Outbound queue bounded, producer throttled |
| Error response from malicious input | No newline/control injection or secret echo |

`EmbeddedChannel` verifies handler and decoder logic. It cannot fully simulate TCP resets, real TLS handshakes, socket buffers, packet loss, or real client process behavior. Cover those with loopback socket or TLS integration tests.

## 14. Observability and operations

Logs and metrics should reveal **error categories, chosen policies, and close outcomes** without flooding storage with raw input data.

Suggested metrics:

- `protocol_errors_total{code=...}`.
- `connections_closed_total{reason=...}`.
- `protocol_violations_per_connection`.
- `frame_too_large_total`.
- `malformed_request_total`.
- `error_response_write_failures_total`.
- `active_connections`.
- `inflight_requests` and `inflight_bytes`.
- `outbound_unwritable_duration`.
- `late_results_dropped_total`.
- `tls_handshake_failures_total`.

Keep label cardinality low. Never place request IDs, user IDs, full IP addresses, or payloads in metric labels. Logs can include validated request IDs in appropriate environments, but never log credentials, tokens, or sensitive raw requests.

### 14.1. Distinguishing peer faults from internal faults

- Peer sends invalid frame: increment protocol violation metric, optionally rate-limit.
- Peer closes socket: usually normal disconnect; not necessarily an ERROR log.
- Write fails because peer closed: record transport failure; do not loop writes.
- Internal exception: log stack trace in controlled internal logging; send generic error code if still safe.
- Overload: log queue depth/reject reason; avoid logging one line per rejected request under heavy load.

### 14.2. Do not turn exceptionCaught into a catch-all business handler

`exceptionCaught` handles exceptions propagating through the pipeline, not routine business parameter validation. Predictable input errors should emit responses inside business handlers. Focus `exceptionCaught` on unexpected/decoder/transport errors and applying close policies.

Once a handler handles an exception, do not call `fireExceptionCaught` unless forwarding responsibility downstream. Unhandled exceptions reaching the pipeline tail are logged by the framework.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Closing Channel on every bad request | Clients lose sessions on recoverable errors | Separate request errors from framing/session errors |
| Keeping Channel open after desynced length error | Mis-parses all subsequent frames | Close whenever boundaries are lost |
| Calling close immediately after write | Error response may never flush | Attach `ChannelFutureListener.CLOSE` |
| Using `sync()` in handler to wait for write | Blocks EventLoop | Use Future listeners |
| Echoing raw input in errors | Injection, huge logs/responses, data leaks | Return fixed codes and validated IDs only |
| Returning stack traces to clients | Exposes internals | Log server-side, send generic response |
| Unbounded violation count | Brute force/abuse on long-lived connections | Strike counters and rate limits |
| Treating `BUSY` as infinite retry | Retry storm | Backoff, jitter, idempotency |
| Closing Channel without cleaning tasks | Tasks/buffers leak memory | `channelInactive`, cancellation, late-result cleanup |
| Releasing ByteBuf still used by worker | Use-after-release | Wait for consumer completion or snapshot |
| Treating write Future success as peer processed | Wrong business state | Explicit application ACK when needed |
| Sending app error before TLS handshake ends | Protocol layer mismatch, info leak | Let TLS layer handle and close |
| Pausing `autoRead` without resuming | Connection hangs | Single flow-control owner tracking pause reasons |
| Logging raw cause messages from untrusted input | Log injection or payload leakage | Log error category and sanitized metadata |

## 16. Practice exercises

**Exercise 1 — Error classification.** For each scenario—unknown command, oversized frame, invalid parameter, expired token, full queue, TLS handshake failure, and socket reset—choose the response, keep/close decision, and explain why.

**Exercise 2 — Error envelope.** Design an error schema with request ID, code, `retryable`, and `retryAfter`. Specify which fields are mandatory, which appear only on `BUSY`, and what must never be returned to clients.

**Exercise 3 — Close-after-write.** Write a handler that sends `FRAME_TOO_LARGE` and closes using `ChannelFutureListener.CLOSE`. Compare with calling `ctx.close()` immediately after `writeAndFlush()`.

**Exercise 4 — Violation threshold.** Add a strike counter for malformed requests. Test that the first and second errors keep the Channel open while the third sends the final error and closes. Verify that trailing requests already in the same inbound batch are ignored once the handler enters `closing`.

**Exercise 5 — Oversized frames.** Configure `LineBasedFrameDecoder` or `LengthFieldBasedFrameDecoder` with a small maximum. Test `TooLongFrameException`, the generic response, and close policy. Try both `failFast=true` and `false`.

**Exercise 6 — TLS.** Place `SslHandler` ahead of the framing decoder. Simulate a handshake failure and a post-handshake application protocol error. Explain why the two cases follow different response policies.

**Exercise 7 — Overload.** Use a bounded executor with a tiny queue. When tasks are rejected, reply `BUSY` or pause inbound reads per quota. Ensure error responses do not queue endlessly when a peer stops reading.

**Exercise 8 — Late results.** Start a business task and close the Channel before completion. Verify the callback writes nothing to the old Channel and buffers/references are cleaned up only after the consumer truly finishes.

**Exercise 9 — Idempotency.** Simulate a committed data-write request whose response was lost. Design request IDs/idempotency keys so client retries do not duplicate side effects.

**Exercise 10 — EmbeddedChannel.** Write tests for OK, `UNKNOWN_COMMAND`, `MALFORMED_REQUEST`, threshold close, oversized frames, and write failures. Release every retrieved outbound ByteBuf.

**Exercise 11 — Error leakage.** Deliberately throw an exception containing a fake file path/SQL/token in its message. Verify the client receives only `INTERNAL_ERROR` while internal logs capture the correlation ID without exposing secrets.

**Exercise 12 — Protocol state machine.** Diagram `OPEN → CLOSING → CLOSED`. Identify who may transition states, how new requests are handled in `CLOSING`, and how running requests are cleaned up in `channelInactive`.

### Self-check questions

1. Why does a request with an invalid parameter usually not require closing the TCP connection?
2. When does a framing error prevent the server from continuing to parse the stream?
3. What is the difference between error-response-then-keep and error-response-then-close?
4. Why use `ChannelFutureListener.CLOSE` after writing?
5. Does a successful write Future prove the peer application processed the response?
6. Why must stack traces or raw requests never be sent in error responses?
7. How do `UNKNOWN_COMMAND` and `MALFORMED_REQUEST` differ?
8. When should you increment a violation counter and close after repeated errors?
9. Why should a TLS handshake failure not return a plaintext application error?
10. Does `maxFrameLength` replace rate limits and deadlines?
11. When a queue is full, why must `BUSY` be paired with backoff and idempotency?
12. Does closing a Channel automatically stop running business tasks?
13. When must late results be dropped rather than written as responses?
14. Which errors belong in `exceptionCaught`, and where should business validation live?
15. Which real transport conditions does `EmbeddedChannel` fail to simulate?

**Conclusion:** Returning an error and closing a connection are two separate decisions. When framing and session state remain synchronized, prefer rejecting the specific request with a stable error code and keeping the session alive if policy allows. When framing, TLS, or Channel state is no longer trustworthy, stop processing and close cleanly; if sending a final error, wait for the write Future to complete before closing. A production-grade protocol also bounds repeated errors, guards internal details, manages overload, tracks running requests, and cleans up resources when the Channel ends.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ChannelHandler](https://netty.io/4.1/api/io/netty/channel/ChannelHandler.html)
- [Netty 4.1 API — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html)
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html)
- [Netty 4.1 API — ChannelFutureListener](https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html)
- [Netty 4.1 API — LineBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html)
- [Netty 4.1 API — TooLongFrameException](https://netty.io/4.1/api/io/netty/handler/codec/TooLongFrameException.html)
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
