# Validating Data by Protocol Session State

> **Chapter:** Protocol Protection  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; managing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding EventLoop blocking.  
> **Focus:** A syntactically valid message is **not necessarily allowed at the current moment**. The server must validate data against server-managed session state: whether TLS is established, version negotiated, authenticated, which business phase is active, and whether the session is closing.

## 1. Why Is Syntax Validation Alone Not Enough?

Suppose a TCP client sends `DATA 1 abc`. The decoder split the frame properly, contents have only valid characters, the sequence number is a positive integer, and the payload is within size limits. Yet if the client has not completed `AUTH`, the server **must not process `DATA`**. Conversely, a well-formed `AUTH` message must also be rejected if the session is already in `READY` and the protocol disallows re-authentication.

That is the difference between **per-message validation** and **stateful protocol validation**. A good parser protects data structure; a good state machine protects **ordering, permissions, and state-transition semantics**.

Typical attack/failure patterns:

- **Skipping authentication:** sending `DATA` right after connect or after `HELLO`, hoping business handlers check only format.
- **Out-of-order messages:** `AUTH` before `HELLO`, or sending a commit command before a transaction is finalized.
- **Replay/sequence manipulation:** resending an already processed request, skipping sequence numbers, or replaying stale replies from an old session.
- **Pipelining during async auth:** multiple requests pass down the pipeline before the auth result returns.
- **Client-spoofed state:** sending flags like `authenticated=true`, `phase=READY` hoping the server trusts them.
- **Half-open session abuse:** intentionally holding a session in handshake/auth to occupy slots or memory.
- **Exploiting race conditions:** sharing a stateful handler across multiple `Channel`s or mutating state from worker threads off the `EventLoop`.

**Principle:** security-relevant state must be created and updated **on the server**, driven by verified events—never by client-declared state.

### 1.1. What Learners Will Achieve After This Lesson

1. Distinguish framing, syntax validation, semantic validation, authorization, and stateful validation.
2. Model a protocol as a finite-state machine (FSM) with valid transitions and error states.
3. Use one Netty handler instance per `Channel` to store session state consistently on the `EventLoop`.
4. Accept only messages valid for the current state; out-of-order messages must be rejected in a controlled manner.
5. Combine TLS, authentication, sequence validation, timeouts, frame/WIP limits, and data processing rules.
6. Design negative tests: skipping AUTH, out-of-state commands, replay, malformed frames, timeouts, and reconnects.

## 2. Multiple Validation Layers Must Work Together

| Layer | Example Checks | Security Question |
| --- | --- | --- |
| **Transport/TLS** | TLS handshake complete; client verifies server cert/hostname | Talking to the right peer over a protected channel? |
| **Framing** | Bounded `LengthFieldBasedFrameDecoder` or `LineBasedFrameDecoder` | Has the byte stream formed a complete, bounded message? |
| **Syntax** | Valid command, required fields, numeric types, encoding, length | Does the message match the published grammar? |
| **Semantics** | Positive sequence, valid value ranges, supported version | Are values meaningful and permitted? |
| **Session state** | `DATA` only in `READY`; `AUTH` only after `HELLO` | Is the message valid *at this point in time*? |
| **AuthN & AuthZ** | Valid token/cert; principal permitted to run command | Who sent it and are they authorized for this operation? |
| **Resources/limits** | Deadlines, per-session WIP, byte budgets, rate limits | Can one session exhaust resources? |
| **Business consistency** | Idempotency, transaction phase, data version checks | Does the message trigger a valid business state change? |

A decoder seeing a valid frame **does not replace** authorization. A valid JWT **does not replace** transaction-order checks. Successful TLS **does not automatically place** the session into an authenticated business state.

In Netty, separate responsibilities cleanly: decoders delimit messages; validators check grammar; session handlers hold state, verify transitions, and invoke business logic; costly steps are offloaded properly.

## 3. FSM Model for a Netty Session

Consider a demo TCP protocol using TLS and UTF-8 line-based messages. Server rules:

1. TLS connection must complete verification before reading application commands.
2. Client sends `HELLO 1` to negotiate protocol version 1.
3. After server replies `HELLO_OK`, client sends `AUTH <token>`.
4. If authentication succeeds, server replies `AUTH_OK` and enters `READY`.
5. In `READY`, only `PING`, `DATA <seq> <payload>`, or `QUIT` are accepted.
6. Any unrecoverable violation moves the server to `CLOSING`, returns a brief error if possible, and closes the channel.

### 3.1. States and Transition Conditions

| Server-Held State | Allowed Message/Event | Transition Condition | Next State |
| --- | --- | --- | --- |
| `TLS_HANDSHAKE` | TLS handshake event | TLS succeeded and policy satisfied | `WAIT_HELLO` |
| `WAIT_HELLO` | `HELLO 1` | Valid version, valid grammar | `WAIT_AUTH` |
| `WAIT_AUTH` | `AUTH <token>` | Valid credential within deadline | `READY` |
| `READY` | `PING` | No permission change | `READY` |
| `READY` | `DATA <seq> <payload>` | Valid sequence and payload | `READY` |
| `READY` | `QUIT` | Clean shutdown requested | `CLOSING` |
| **Any active state** | Syntax error, wrong order, critical timeout | Must not execute business logic | `CLOSING` |
| `CLOSING` | No more commands accepted | Cancel timers, close Channel, clear session state | Terminated |

```mermaid
stateDiagram-v2
    [*] --> TLS_HANDSHAKE
    TLS_HANDSHAKE --> WAIT_HELLO: TLS handshake OK
    TLS_HANDSHAKE --> CLOSING: TLS error/timeout
    WAIT_HELLO --> WAIT_AUTH: HELLO 1
    WAIT_AUTH --> READY: Valid AUTH
    READY --> READY: PING / DATA valid sequence
    READY --> CLOSING: QUIT
    WAIT_HELLO --> CLOSING: Other command or deadline
    WAIT_AUTH --> CLOSING: Bad AUTH / other command / deadline
    READY --> CLOSING: Malformed / replay / permission violation
    CLOSING --> [*]: Channel closed
```

The FSM should be expressed as a **transition table** or equivalent policy, rather than scattered `if` statements missing a default branch. Every undefined case must have deterministic behavior, typically rejecting and closing on severe protocol violations (*fail closed*).

### 3.2. What "State" Is and Is Not

- `channel.isActive()` is transport state; it cannot substitute for `authenticated` or `READY`.
- Successful TLS handshake allows application data over a protected channel, yet application authentication remains a separate step.
- A valid auth token establishes identity per the chosen mechanism; attach **server-defined principal/permissions**, never trust client-sent roles.
- Session state is normally **per Channel**; reconnecting creates a new Channel/session. If resumption is needed, use a designed, verified, policy-bound session ticket or token.
- The demo sequence number only prevents duplicate/out-of-order messages **within one active session**. It does not prevent replays across reconnects; a server-side idempotency key/ledger is required for that.

## 4. Defining Grammar and Validating Input Before State Transitions

A protocol must specify clear rules for bytes, length caps, commands, delimiters, numbers, and payloads. The demo uses `\n`-terminated lines (accepting CRLF if normalized by the decoder), with these valid frames:

| Command | Format | Valid State | Example |
| --- | --- | --- | --- |
| HELLO | `HELLO 1` | `WAIT_HELLO` | `HELLO 1` |
| AUTH | `AUTH <token>` | `WAIT_AUTH` | `AUTH Abcd1234_secretDemo` |
| PING | `PING` | `READY` | `PING` |
| DATA | `DATA <seq> <payload>` | `READY` | `DATA 1 sample_01` |
| QUIT | `QUIT` | `READY` | `QUIT` |

Demo conventions: accept only printable ASCII characters (0x20–0x7E), disallow control bytes in payloads; token is alphanumeric/`_`/`-`, length 16–128; `DATA` payload is 1–128 chars of the same charset; `seq` is a positive decimal integer without leading zeros, max 18 digits, matching the next expected session number.

**Do not blindly call `trim()` or `split("\\s+")` to "leniently accept" arbitrary format variants.** If the contract permits only one space, strings like `AUTH  token` or `DATA 1 payload extra` should be rejected unless the grammar intentionally allows them. Parsers can enforce a canonical representation so multiple distinct byte strings are never interpreted as the same message.

### 4.1. Framing Is the First Barrier

TCP is a byte stream, not a message stream. Without a framing decoder, one `channelRead()` may receive half a message or multiple messages glued together.

For line protocols, use:

```java
ch.pipeline().addLast(
        "frame", new LineBasedFrameDecoder(4096));
ch.pipeline().addLast(
        "text", new StringDecoder(StandardCharsets.UTF_8));
```

`LineBasedFrameDecoder(4096)` caps line length to prevent unbounded accumulation. When a frame exceeds the limit, the decoder throws an exception and the app should close or handle per policy. Never attempt to keep reading a stream once framing synchronization is lost.

For binary protocols, use another suitable decoder such as `LengthFieldBasedFrameDecoder` with `maxFrameLength`; check integer overflow, negative/invalid lengths, checksum/signature fields if present, and endianness rules.

### 4.2. Order Validation Differs from Type Validation

`DATA 1 abc` can pass grammar checks and integer parsing. Yet if state is `WAIT_AUTH`, checking `DATA` only inside a business handler creates an authorization bypass.

**Correct processing sequence** for decoded messages:

```text
TLS/transport OK
    |
    v
Frame complete and under maxFrameLength?
    |
    v
Character set + grammar valid?
    |
    v
Current state permits command?
    |
    v
Identity/authorization, value constraints, sequence/deadline valid?
    |
    v
Execute business logic and transition state via verified event
    |
    v
Return response per contract
```

In the demo, grammar matching sits inside state branches for readability. For larger protocols, build `parse → typed command → state transition`, yet **never trigger business side effects before checking state**.

## 5. Implementing a State-Machine-Protected Netty Server

The sample below uses **Java 17, Netty 4.1.x, TCP + TLS**. It illustrates authentication with a single token from an environment variable; **it is not a production identity-management design**. Sending tokens must occur over verified TLS; real products need token cryptography/policy, lifecycle/revocation, principal-based authorization, auditing, and brute-force protection.

The app expects server TLS certificate `certs/server.pem` and private key `certs/server.key`. Clients must trust the appropriate CA and verify the certificate hostname. Never use trust-all or fall back to plaintext on TLS errors.

### 5.1. Pipeline and Where State Lives

```text
TCP inbound bytes
    ↓
SslHandler                  → verifies TLS, decrypts bytes
    ↓
LineBasedFrameDecoder       → splits lines, frame <= 4096 bytes
    ↓
StringDecoder               → creates UTF-8 String
    ↓
IdleStateHandler            → emits READER_IDLE when no frames arrive
    ↓
SessionHandler (per Channel)→ FSM, grammar, auth, seq, deadline
    ↑
StringEncoder               → encodes outbound Strings
    ↑
Application responses
```

`SessionHandler` **must not** be shared across multiple `Channel`s. The fields `state`, `nextSeq`, and `authDeadline` are used on the Channel's `EventLoop`. If asynchronous I/O authentication is needed, add `AUTH_PENDING` and marshal results back to the Channel's executor before mutating state; the next section covers that case.

### 5.2. Complete Server Java Code

Create `StatefulProtocolServer.java`:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class StatefulProtocolServer {
    private static final int PORT = 9443;

    public static void main(String[] args) throws Exception {
        // Demo token: never hardcode credentials directly in source.
        String expectedToken = System.getenv("NETTY_DEMO_TOKEN");
        if (expectedToken == null
                || !expectedToken.matches("[A-Za-z0-9_-]{16,128}")) {
            throw new IllegalStateException(
                    "NETTY_DEMO_TOKEN must be 16..128 URL-safe chars");
        }

        SslContext tls = SslContextBuilder
                .forServer(new File("certs/server.pem"),
                           new File("certs/server.key"))
                .build();

        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup io = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(boss, io)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            SslHandler ssl = tls.newHandler(ch.alloc());
                            ssl.setHandshakeTimeoutMillis(10_000);

                            ch.pipeline()
                                    .addLast("tls", ssl)
                                    .addLast("frame",
                                            new LineBasedFrameDecoder(4096))
                                    .addLast("text",
                                            new StringDecoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("encode",
                                            new StringEncoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("idle", new IdleStateHandler(
                                            60, 0, 0, TimeUnit.SECONDS))
                                    // Fresh instance per connection!
                                    .addLast("session",
                                            new SessionHandler(expectedToken));
                        }
                    });

            // sync() on main; never call inside EventLoop.
            Channel listener = bootstrap.bind(PORT).sync().channel();
            System.out.println("Stateful protocol server at :" + PORT);
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            io.shutdownGracefully().syncUninterruptibly();
        }
    }

    enum State {
        TLS_HANDSHAKE, WAIT_HELLO, WAIT_AUTH, READY, CLOSING
    }

    static final class SessionHandler
            extends SimpleChannelInboundHandler<String> {
        private static final Pattern DATA = Pattern.compile(
                "DATA ([1-9][0-9]{0,17}) ([A-Za-z0-9_-]{1,128})");
        private static final Pattern TOKEN = Pattern.compile(
                "[A-Za-z0-9_-]{16,128}");

        private final byte[] expectedToken;
        private State state = State.TLS_HANDSHAKE;
        private long nextSeq = 1;
        private ScheduledFuture<?> authDeadline;

        SessionHandler(String token) {
            this.expectedToken = token.getBytes(StandardCharsets.US_ASCII);
        }

        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object event) throws Exception {
            if (event instanceof SslHandshakeCompletionEvent) {
                SslHandshakeCompletionEvent tlsEvent =
                        (SslHandshakeCompletionEvent) event;

                if (!tlsEvent.isSuccess()) {
                    // Disallow command processing if TLS fails.
                    ctx.close();
                    return;
                }
                state = State.WAIT_HELLO;
                authDeadline = ctx.executor().schedule(() -> {
                    if (state != State.READY && state != State.CLOSING) {
                        fail(ctx); // Never keep unauthenticated session forever.
                    }
                }, 15, TimeUnit.SECONDS);
            } else if (event instanceof IdleStateEvent) {
                IdleStateEvent idle = (IdleStateEvent) event;
                if (idle.state() == IdleState.READER_IDLE) {
                    // Idle mark per decoded frame; does not replace
                    // individual business request timeouts.
                    ctx.close();
                    return;
                }
            }

            super.userEventTriggered(ctx, event);
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {
            // Reject Unicode control/unknown bytes in ASCII protocol.
            if (!isVisibleAscii(line) || line.isEmpty()) {
                fail(ctx);
                return;
            }

            switch (state) {
                case WAIT_HELLO:
                    if (!line.equals("HELLO 1")) {
                        fail(ctx);
                        return;
                    }
                    state = State.WAIT_AUTH;
                    reply(ctx, "HELLO_OK\n");
                    return;

                case WAIT_AUTH:
                    if (!line.startsWith("AUTH ")) {
                        fail(ctx);
                        return;
                    }
                    String given = line.substring(5);
                    if (!TOKEN.matcher(given).matches()
                            || !MessageDigest.isEqual(
                                    given.getBytes(StandardCharsets.US_ASCII),
                                    expectedToken)) {
                        fail(ctx);
                        return;
                    }
                    // Only the server establishes READY after verification.
                    state = State.READY;
                    cancelAuthDeadline();
                    reply(ctx, "AUTH_OK\n");
                    return;

                case READY:
                    handleReady(ctx, line);
                    return;

                case TLS_HANDSHAKE:
                case CLOSING:
                default:
                    fail(ctx);
            }
        }

        private void handleReady(ChannelHandlerContext ctx, String line) {
            if (line.equals("PING")) {
                reply(ctx, "PONG\n");
                return;
            }

            if (line.equals("QUIT")) {
                state = State.CLOSING;
                cancelAuthDeadline();
                ctx.writeAndFlush("BYE\n")
                        .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            Matcher m = DATA.matcher(line);
            if (!m.matches()) {
                fail(ctx); // Repeated AUTH/HELLO are also rejected.
                return;
            }

            long seq = Long.parseLong(m.group(1));
            if (seq != nextSeq || nextSeq == Long.MAX_VALUE) {
                fail(ctx); // Replay, skipped number, or seq budget exceeded.
                return;
            }

            String payload = m.group(2);
            // Demo: lightweight work only, never block EventLoop.
            // Production: validate permissions/limits before side effects.
            nextSeq++;
            reply(ctx, "ACK " + seq + "\n");
            // Payload validated but not persisted in demo.
            // This ACK does not represent a durable commit.
        }

        private static boolean isVisibleAscii(String line) {
            for (int i = 0; i < line.length(); i++) {
                char c = line.charAt(i);
                if (c < 0x20 || c > 0x7E) {
                    return false;
                }
            }
            return true;
        }

        private void reply(ChannelHandlerContext ctx, String response) {
            ctx.writeAndFlush(response)
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        private void fail(ChannelHandlerContext ctx) {
            if (state == State.CLOSING) {
                ctx.close();
                return;
            }
            state = State.CLOSING;
            cancelAuthDeadline();
            // Never return raw exceptions or secrets to peer.
            if (ctx.channel().isActive()
                    && ctx.channel().isWritable()) {
                ctx.writeAndFlush("ERR PROTOCOL\n")
                        .addListener(ChannelFutureListener.CLOSE);
            } else {
                ctx.close();
            }
        }

        private void cancelAuthDeadline() {
            if (authDeadline != null) {
                authDeadline.cancel(false);
                authDeadline = null;
            }
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx)
                throws Exception {
            state = State.CLOSING;
            cancelAuthDeadline();
            super.channelInactive(ctx);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Categorized internal log; never put sensitive request/token
            // data into responses sent to clients.
            System.err.println(
                    "Protocol/transport failure: "
                    + cause.getClass().getSimpleName());
            ctx.close();
        }
    }
}
```

### 5.3. Reading the Code Against Security Invariants

- `SslHandler` sits **ahead of** the frame decoder. Only successful `SslHandshakeCompletionEvent` moves state from `TLS_HANDSHAKE` to `WAIT_HELLO`. On TLS failure, close the channel.
- `WAIT_HELLO` accepts only exact `HELLO 1`. No business logic or authentication happens prior to this step.
- `WAIT_AUTH` accepts only `AUTH <token>`. Code uses `MessageDigest.isEqual` to avoid naive string comparison; this comparison **does not replace** TLS, rate limits, or a real token issuance/revocation system.
- `READY` accepts only `PING`, `DATA`, `QUIT`. A repeated `AUTH` command in `READY` is treated as a violation rather than implicitly starting a new auth flow.
- `DATA` requires `seq == nextSeq`, so same-session replays or skipped numbers are rejected. Counters start at 1 per Channel; cross-reconnect exactly-once semantics must be protected at another layer.
- `reply()` writes responses asynchronously and closes on write failure. Demo `ACK` only confirms the server received and validated the message—**not** that business state committed to a database.
- `authDeadline` starts **after TLS handshake**, avoiding conflating TLS negotiation time with client HELLO/AUTH completion time; the deadline cancels on `READY` or close.
- `IdleStateHandler` detects no inbound frames for 60 seconds; it does not replace per-request deadlines or detect peers sending meaningless PINGs.
- Each `Channel` gets its own `SessionHandler`. Never annotate `@Sharable` and share mutable fields like `state` and `nextSeq` across sessions.

**Implementation note:** `payload` in the example validates grammar and state boundaries without persisting to a database. In a real application, enforce authorization per `principal` and resource before calling business handlers; state transitions/sequence commits must bind to trustworthy execution results, not just message receipt.

### 5.4. Valid and Invalid Command Sequences

A valid session (assuming TLS handshake already succeeded):

```text
Client -> HELLO 1
Server -> HELLO_OK
Client -> AUTH Abcd1234_secretDemo
Server -> AUTH_OK
Client -> DATA 1 order_01
Server -> ACK 1
Client -> PING
Server -> PONG
Client -> DATA 2 order_02
Server -> ACK 2
Client -> QUIT
Server -> BYE
[Server closes channel]
```

The following sequence is **invalid** even though `DATA` is syntactically well-formed:

```text
Client -> HELLO 1
Server -> HELLO_OK
Client -> DATA 1 order_01    # Not AUTHed yet
Server -> ERR PROTOCOL
[Server closes channel]
```

Similarly, re-sending `DATA 1 ...` after sequence 1 has already been ACKed is rejected within the same session.

The sample token in the transcript is purely a teaching placeholder. When running demos, use a sufficiently long token matching the convention, store it in an environment variable, never put real tokens in logs, shell history, or transcripts, and never share tokens between test and production environments.

## 6. Asynchrony: Never Transition State Before Verification Finishes

Demo code performs a very fast local token comparison on the `EventLoop`. In production, authentication may call an identity provider, database, or external policy service. **Never block the `EventLoop`** with `Future.get()`, `Thread.sleep()`, blocking HTTP clients, or `sync()` inside handlers.

### 6.1. Intermediate `AUTH_PENDING` State Is Mandatory

A common design bug:

```java
// WRONG: starts async verification yet immediately opens DATA processing.
authService.verifyAsync(token);
state = State.READY;
```

Instead, extend the FSM:

```mermaid
stateDiagram-v2
    WAIT_AUTH --> AUTH_PENDING: Valid AUTH grammar, start verify
    AUTH_PENDING --> READY: verify success + valid principal
    AUTH_PENDING --> CLOSING: verify failed/timeout/cancel
    AUTH_PENDING --> CLOSING: command arrives in wrong state
```

In `AUTH_PENDING`, if the pipeline still receives inbound messages, define explicit behavior: reject or pause reading while keeping a **hard limit** on decoded frames; never push requests into an unbounded business queue. When the verification callback completes, dispatch the result to `ctx.executor()` to update Channel state on the right executor, and check `ctx.channel().isActive()` plus current state before granting permissions.

Pseudocode model:

```java
// Illustrates the concept only; not drop-in code for the demo.
state = State.AUTH_PENDING;
authService.verifyAsync(token).whenComplete((principal, error) -> {
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive() || state != State.AUTH_PENDING) {
            return; // Late callback, session already closed/canceled.
        }
        if (error != null || principal == null) {
            fail(ctx);
            return;
        }
        sessionPrincipal = principal; // Server-verified value.
        state = State.READY;
        reply(ctx, "AUTH_OK\n");
    });
});
```

**Also handle failure to schedule the callback** when the executor is shutting down, `AUTH_PENDING` timeouts, and cleanup of retained data. Running `CompletableFuture` on a thread pool does not make per-Channel state thread-safe.

### 6.2. Which Phase Does a Request Belong to When Workers Return Late?

Suppose a flow has `TRANSFER_BEGIN → TRANSFER_COMMIT`. If a worker finishes after the client already canceled the transaction, the server must not apply the result to a new state merely because the callback carries "success". Use:

- Server-managed `transactionId`, `requestId`, or `generationId`.
- Pre-commit checks: current state, principal, deadline, version, and matching transaction ID.
- Compare-and-set/transaction mechanisms in the data store for durable state.
- Late callbacks must never resurrect closed sessions.

A Channel's FSM validates message ordering at the network layer. For critical data mutations, combine with **transactional consistency** at the business/store layer; in-memory state alone cannot protect across multiple server instances.

## 7. Replay, Sequence Numbers, and Session Recovery

In the example, sequence must increment by 1 per DATA command. This establishes an invariant:

```text
Accept DATA only in READY.
DATA n is valid only if n == nextSeq.
After acceptance, increment nextSeq per rule.
Each session maintains its own server-held counter.
```

Sending `DATA 5 foo` while the server expects `DATA 1` is rejected. Resending `DATA 1 foo` after ACK 1 is also rejected. However, if the connection drops and the client opens a new session, `nextSeq` resets to 1; the same business operation could be resent.

Therefore:

| Goal | Mechanism |
| --- | --- |
| Ordering *within one Channel* | Per-session sequence / FSM |
| Cross-reconnect replay protection | Stable request ID, idempotency ledger, or appropriate replay window |
| Sender spoofing protection | TLS/mTLS, tokens, or message signatures per policy |
| Duplicate commit protection | Unique constraints, idempotent transactions, atomic processing |
| Post-reconnect state recovery | Verified resume token, offset/version, snapshot/reconciliation |
| Expiration/stale session protection | Session expiry, generation/version, revocation and cleanup |

**Sequence numbers alone do not prevent cross-session replay, nor are they cryptographic anti-spoofing.** For operations like payments, ACKs must reflect traceable transaction outcomes. Never blindly retry non-idempotent operations merely because the Channel closed before receiving an ACK.

## 8. Integration with ByteBuf, Backpressure, and TLS

### 8.1. ByteBuf Ownership Model

In the demo, `LineBasedFrameDecoder` creates frames and `StringDecoder` converts them to `String`. `SessionHandler` does not retain inbound `ByteBuf`s across callbacks, so it needs no manual `retain()`/`release()`.

If receiving `ByteBuf` directly via `SimpleChannelInboundHandler<ByteBuf>`, Netty auto-releases the message after `channelRead0()`. When handing parsing/verification to another worker, copy needed data or call `retainedDuplicate()` before handoff, then release the new ownership in the worker's `finally` block and on queue-rejection branches.

Never retain a reference to an auto-released `ByteBuf` inside an async callback without obeying its lifetime contract. Calling `retain()` only extends lifetime—**it does not make a mutable buffer thread-safe**.

### 8.2. Per-Session Limits and Backpressure

An FSM does not protect the server from DoS via floods of valid messages. Also add:

- **Framing bounds:** `maxFrameLength`, payload limits, and decode error handling.
- **Handshake/auth deadlines:** never let thousands of Channels sit in `WAIT_AUTH` forever.
- **Per-principal/IP/connection rate limits:** protect AUTH and sensitive commands; enforce policies without leaking identities.
- **Global/per-Channel WIP:** cap in-flight requests and queues; keep one client from starving workers.
- **Backpressure:** `setAutoRead(false)` at threshold and re-enable at low watermark, while still enforcing hard admission checks on frames already in the pipeline.
- **Outbound flow control:** `Channel.isWritable()` and `WriteBufferWaterMark`; never enqueue responses endlessly for slow-reading peers.
- **Business timeouts:** session idle differs from `AUTH_PENDING`, `TRANSFER_COMMIT`, or specific request deadlines.

Using `CallerRunsPolicy` on a blocking worker pool from a Netty handler can cause tasks to execute directly on the `EventLoop` when the pool fills. Use bounded queues, explicit rejection, and non-blocking offloading.

### 8.3. Importance of TLS

In the sample, `AUTH` carries credentials. Sent over plaintext TCP, anyone observing the link can read and replay the token. Thus the demo mandates `SslHandler`; clients must verify certificate chains and hostnames, never using `InsecureTrustManagerFactory` to "fix" certificate errors.

Even with TLS:

- A successful TLS handshake does not mean the client is authorized to send DATA.
- `HELLO` and `AUTH` still require grammar, state validation, and authorization.
- Heartbeats confirm protocol liveness only, never identity authentication.
- A new connection (even with TLS session resumption) does not inherit old business state unless the protocol explicitly verifies resumption.

## 9. Testing the FSM: Both Happy Paths and Rejection Paths

### 9.1. Negative Test Matrix

| Scenario | Input/Event | Expectation |
| --- | --- | --- |
| Happy path | TLS OK → HELLO → valid AUTH → DATA 1 → DATA 2 → QUIT | Only valid steps processed; clean termination |
| Skip HELLO | `AUTH ...` right after TLS | Not authenticated; `ERR PROTOCOL` and close |
| Skip AUTH | HELLO then `DATA 1 sample` | Business not invoked; close |
| Wrong version | `HELLO 99` | Not negotiated; close |
| Repeated AUTH | Send `AUTH ...` again in READY | Rejected for wrong state |
| Duplicate DATA | `DATA 1 x` twice in one session | Only first valid; second closes |
| Skipped sequence | Server expects 2, receives 5 | Rejected; state unchanged |
| Non-canonical number | `DATA 0001 x`, `DATA -1 x` | Parser rejects |
| Invalid payload | Whitespace, control chars, too long | Rejected |
| Undelimited, oversized frame | Exceeds `maxFrameLength` | Decoder errors, closes |
| Bad/timeout AUTH | Wrong token or missed deadline | Never transitions to READY |
| TLS failure | Invalid cert/TLS channel | No application commands processed |
| Late auth callback | Channel closed before identity provider replies | Does not reopen permissions or write response |
| Valid-command spam | Exceeds WIP/byte/rate budget | Throttle reads or reject, no unbounded queue growth |
| Reconnect and resend old request | Sequence resets on new Channel | Idempotency layer handles cross-session duplicates |

### 9.2. Testing the State Handler with EmbeddedChannel

`EmbeddedChannel` is very useful for testing **session logic** without real sockets. You can inject `String` directly into `SessionHandler` and fire a synthetic `SslHandshakeCompletionEvent.SUCCESS` to simulate handshake completion. The snippet below is test code in the same package, referencing the nested `SessionHandler` class from the demo:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

// Inside test class (same package as server):
String token = "DemoCredential_2026";
EmbeddedChannel ch = new EmbeddedChannel(
        new StatefulProtocolServer.SessionHandler(token));

ch.pipeline().fireUserEventTriggered(
        SslHandshakeCompletionEvent.SUCCESS);
ch.writeInbound("HELLO 1");
Object hello = ch.readOutbound();
if (!"HELLO_OK\n".equals(hello)) {
    throw new AssertionError("Expected HELLO_OK");
}

ch.writeInbound("AUTH " + token);
Object auth = ch.readOutbound();
if (!"AUTH_OK\n".equals(auth)) {
    throw new AssertionError("Expected AUTH_OK");
}

ch.writeInbound("DATA 1 sample");
Object ack = ch.readOutbound();
if (!"ACK 1\n".equals(ack)) {
    throw new AssertionError("Expected ACK 1");
}

ch.finishAndReleaseAll();
```

Because this test has no real `SslHandler`/socket, it **does not prove TLS handshakes are secure**; we merely simulate the event to test transition logic. Separate integration tests are needed for TLS, framing, certificate validation, timeouts, and wire-byte ordering. For scheduled tasks, use the execution/time-control APIs of your `EmbeddedChannel` version; do not assume `writeInbound()` immediately triggers all timers.

### 9.3. Testing Zero Side Effects Before Authorization

For handlers with real business logic, use mocks/stubs with counters:

1. Send `DATA` in `WAIT_HELLO`/`WAIT_AUTH` and confirm the business service was **never called**.
2. Send DATA with a bad sequence and confirm zero writes to databases or event brokers.
3. Send wrong AUTH and confirm session principal is not set.
4. Close Channel during async auth and confirm late callback does not move state to READY.
5. Run concurrency tests across many `Channel`s with distinct tokens/sequences, confirming one client's state never affects another.
6. Run leak detection at an appropriate level in tests when parsers/handlers pass `ByteBuf`s across threads.

## 10. Observability and Error Handling in Production

Do not count only `bytes_received`; measure events **by state and rejection reason**, with bounded cardinality.

| Metric/Event | Meaning |
| --- | --- |
| `session.state.transitions` | HELLO, AUTH, READY, and CLOSING by reason |
| `session.handshake.duration` | TLS handshake time, separate from auth deadline |
| `session.auth.duration` | Actual authentication duration |
| `session.protocol_violation.count` | Syntax, ordering, sequence/replay, version |
| `session.auth_failures.count` | Auth failures and threshold/rate limits |
| `session.timeout.count` | Setup deadline, idle, request, downstream |
| `session.active_by_phase` | Channels waiting in HELLO/AUTH/READY |
| `business.inflight`, `business.queue.depth` | Detect business-side overload |
| `netty.event_loop.lag` | Detect blocking callbacks and late timers |
| `channel.outbound.unwritable.time` | Slow-reading peer or write buffer backlog |

**Never log tokens, sensitive payloads, session keys, credentials, or raw messages containing personal data.** Instead, log state, command type, reason code, controlled request/correlation ID, peer address per log retention policy, and traces when needed.

When spikes in violations occur:

- Prioritize containing blast radius via controlled reject/close; never reply with stack traces or sensitive data.
- Distinguish client protocol errors from network disconnects, TLS failures, and system overload.
- Watch protocol version rollouts: old and new clients may be incompatible; support controlled negotiation or clear closures.
- If a request already wrote to durable storage yet the response failed, use idempotency/reconciliation instead of blindly re-executing.
- Any relaxation of state validation must undergo security review, negative testing, and rollback monitoring.

## 11. Reinforcement Exercises

### Exercise 1 — Draw a State Machine for a Payment Flow

Design states `NEW → AUTHENTICATED → PAYMENT_PREPARED → PAYMENT_COMMITTED → CLOSED`. Identify which commands are valid in each phase, which require authorization, and transaction deadlines. Describe behavior when `COMMIT` arrives before `PREPARE` or `COMMIT` is resent.

### Exercise 2 — Add Asynchronous AUTH_PENDING

Modify the example to verify tokens on a bounded worker pool or asynchronous identity provider. Add `AUTH_PENDING`, do not block the `EventLoop`, and prevent DATA from passing before auth succeeds. Grant `READY` only if the callback matches the session, is still active, is within deadline, and returns an authorized principal.

### Exercise 3 — Cross-Reconnect Replay Protection

Extend the demo protocol with a stable `requestId` and an idempotency store with a unique constraint. Have a client send `DATA`, drop the connection right before receiving ACK, reconnect, and retry. Prove the server never applies the same business side effect twice.

### Exercise 4 — Switch to a Binary Protocol

Replace line framing with `LengthFieldBasedFrameDecoder` and a typed command decoder. Set upper bounds on frames, payloads, and integer values. Ensure the decoder never mutates state before the session validator confirms the command is valid.

### Exercise 5 — Systematic Negative Testing

Build a test matrix covering all `(state, command)` pairs. For every undefined transition, assert rejection or channel close. Add input fuzzing, max-frame tests, auth timeouts, late worker callbacks, and checks for zero `ByteBuf` leaks.

**Core takeaway:** Protecting a Netty protocol is not just parsing bytes right. Every message must be checked for **valid version, valid data, valid state, valid permissions, and valid resource budgets** before causing side effects. A server-owned FSM updated sequentially on the `EventLoop` and tested on both valid and violating paths is the core defense against auth bypass, out-of-order attacks, replay, and race conditions.
