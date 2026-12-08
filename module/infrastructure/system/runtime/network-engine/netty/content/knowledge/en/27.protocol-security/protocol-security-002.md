# Authenticating Before Allowing Privileged Operations

## 1. Context: A TCP Connection Does Not Imply Trust

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, applications use `EventLoop`, `Channel`, `ChannelPipeline`, and codecs to build asynchronous clients/servers over TCP/UDP. We must also manage `ByteBuf`, reference counting, backpressure, TLS, business tasks, and testing with `EmbeddedChannel` without blocking the EventLoop. When a server exposes commands like reading admin metrics, changing configuration, exporting data, or triggering critical jobs, reading a valid frame is **not enough** to permit execution.

For example, a TCP server receives:

```text
AUTH <credential>
ADMIN GET_METRICS
```

If the handler executing administrative commands runs before the credential is verified, a client can perform privileged operations without logging in. If the server handles `AUTH` asynchronously yet still lets subsequent commands pass through while waiting, a **race between authentication and execution** still exists.

The lesson **"Authenticating Before Allowing Privileged Operations"** belongs to the **Protocol Protection** chapter. Its goal is to design a pipeline boundary guaranteeing that:

- Identity is verified by a trustworthy mechanism before allowing operations that require authentication.
- Permissions are checked **at the specific action/resource**, not only when the socket opens.
- A session pending authentication, failed authentication, expired, or revoked cannot reach privileged handlers.
- Asynchronous authentication callbacks return to the right Channel context without blocking the EventLoop, racing, or retaining released `ByteBuf` instances.
- On overload, timeout, disconnect, or invalid data, the server **fails closed** and releases resources.

After this lesson, learners can implement an authentication gate in Netty, connect it to an authorization handler, and test with clear evidence that privileged operations never run before authentication succeeds.

## 2. Three Concepts to Distinguish: Secure Channel, Identity, and Permission

| Control Layer | Question to Answer | Examples |
|---|---|---|
| **Transport protection** | Are wire bytes encrypted/integrity-protected? Is the peer's identity verified by TLS? | `SslHandler`, trust store, hostname verification, mTLS |
| **Authentication (AuthN)** | Who does this request or connection belong to? Is the identity proof valid and unexpired? | Validly signed token, session, trusted client certificate |
| **Authorization (AuthZ)** | Is that identity allowed to perform this action on this resource right now? | `metrics:read` for tenant A, admin privileges scoped to a project |

**TLS does not automatically turn every client into an administrator.** In standard TLS, the client verifies the server; the server does not necessarily know the client's application identity. mTLS can authenticate a client certificate, yet the server must still map that certificate to a principal and check permissions. Conversely, sending an application token over plaintext TCP can expose credentials on untrusted networks.

In practice, use this order:

```text
TCP connected
    ↓
TLS handshake and peer verification per policy
    ↓
Frame decoding, length and format limits
    ↓
Authentication: verify credential and attach verified identity
    ↓
Authorization: check action + resource + tenant + session state
    ↓
Execute privileged operation
    ↓
Write result via encoder/TLS and audit
```

AuthN and AuthZ are decisions that can change over time: a session authenticated at 10:00 does not mean every operation at 11:00 remains valid if the credential expired or permissions were revoked.

## 3. Defining the Trust Boundary in ChannelPipeline

In Netty, inbound flows from the head of the pipeline toward the tail. For text commands over TCP/TLS, a typical pipeline looks like:

```text
Socket / TCP ciphertext
          │
          ▼
SslHandler                 ← decrypts TLS; passes only valid plaintext forward
          │
          ▼
LineBasedFrameDecoder      ← limits frame length; splits on line boundaries
          │
          ▼
StringDecoder              ← creates String from UTF-8
          │
          ▼
AuthenticationGate         ← BLOCKS all unauthenticated commands
          │
          ▼
PrivilegedCommandHandler   ← checks per-command permissions before execution
          │
          ▼
Business / audit
```

The outbound path back to the socket flows in reverse: `PrivilegedCommandHandler` writes responses through `StringEncoder` and `SslHandler`. Understand that `ctx.writeAndFlush(...)` starts outbound **from `ctx`'s position**, whereas `channel.writeAndFlush(...)` starts from the tail of the pipeline; calling from the wrong position can accidentally bypass encoders or TLS.

### 3.1. Mandatory Properties of an Authentication Gate

A correct gate must satisfy these invariants:

1. **Unauthenticated:** accepts only message types allowed for the authentication phase; never `fireChannelRead` privileged commands downstream.
2. **Verifying:** never lets a second command pass while waiting for the callback; enforce a limit or reject explicitly.
3. **Authentication succeeded:** records a principal verified by the verifier; only then lets business messages proceed.
4. **Expired/revoked/failed:** clears state and closes or requires re-authentication per a well-designed protocol.
5. **Channel closed:** late authentication results must never revive the Channel or attach identity to another session.

Never rely on client-declared command fields like `isAdmin=true`, arbitrary headers, or unverified user info to make permission decisions.

### 3.2. The Gate Must Sit on Every Path to Privileged Operations

If another pipeline (another TCP port, WebSocket route, or HTTP handler) calls a privileged service directly without passing through a gate, the system remains vulnerable. The Netty-level gate is an important defense layer, yet the **business service** should also enforce clear principal/permission contracts to prevent internal call paths from bypassing authentication.

Specifically, never add a handler capable of triggering privileged commands **before** the authentication gate in the inbound pipeline. If the design dynamically modifies the pipeline on protocol upgrade, ensure the gate is installed before any business bytes are dispatched.

## 4. Choosing an Appropriate Authentication Protocol

There are several ways for a server to receive identity proof. Choose based on client type, trust level, and operational needs.

| Mechanism | Usage | What Must Be Checked |
|---|---|---|
| **Opaque token** | Client sends token; server looks up/verifies via auth service | Token exists, unexpired, not revoked, audience/scope |
| **Signed JWT** | Server verifies signature using trusted keys and claims | Algorithm allowlist, issuer, audience, `exp`/`nbf`, key rotation; never trust unverified claims |
| **Session cookie** | Common for HTTP/WebSocket via browsers | Session validity, cookie flags, Origin/CSRF per threat model |
| **mTLS client certificate** | Client presents cert during TLS handshake | Chain trust, validity period, cert policy, identity mapping, authorization |
| **Challenge-response** | Server issues nonce, client proves key/secret possession | Unpredictable nonce, expiry, single-use, session binding; replay protection |

This lesson's example uses an **opaque credential** checked asynchronously by a `CredentialVerifier`. This focuses on the state machine and pipeline; generating, storing, signing, or looking up tokens belongs to a dedicated auth service. The example does **not** roll custom cryptography or store raw passwords.

### 4.1. Credentials Are Not Data to Log

Never log full `AUTH <credential>` lines, secrets, private keys, cookies, Authorization headers, or raw TLS plaintext. For auditing, log `requestId`, verified principal, action, resource, normalized deny reason, and timestamp. Limit credential length upfront to avoid wasting RAM and CPU.

### 4.2. Preventing Replay and Token Sharing

A stolen bearer token can be reused while still valid. TLS protects data in transit but does not solve tokens leaked from logs or devices. For high-risk operations, consider short-lived tokens, revocation, audience binding, mTLS, proof-of-possession, or suitable challenge/nonce schemes. Requests with side effects also need idempotency keys, resource version checks, and business-layer replay protection.

## 5. Connection State Machine and When Commands Are Allowed

Suppose the illustrative TCP protocol has two message types:

```text
AUTH <opaque-token>
ADMIN GET_METRICS
```

Convention: each message ends with a newline, only **one** authentication attempt per Channel, and admin commands are evaluated only after authentication succeeds. The example policy closes the Channel if the client sends out of order or presents an invalid token. This is a **fail-closed** choice, not a requirement that every protocol close the socket on auth failure.

```mermaid
stateDiagram-v2
    [*] --> TLS_PENDING: TCP connected
    TLS_PENDING --> WAIT_AUTH: TLS handshake success
    TLS_PENDING --> CLOSED: TLS failed/timeout
    WAIT_AUTH --> VERIFYING: Valid AUTH received
    WAIT_AUTH --> CLOSED: Other command / auth timeout
    VERIFYING --> AUTHENTICATED: Verify success + principal valid
    VERIFYING --> CLOSED: Verify failure / extra command / close
    AUTHENTICATED --> CLOSED: Expired / error / disconnect
    AUTHENTICATED --> AUTHENTICATED: Command authorized individually
    CLOSED --> [*]
```

The critical invariant is that **before AUTHENTICATED, no business message is forwarded to privileged handlers**. Even if the client sends `AUTH` and `ADMIN GET_METRICS` in the same TCP packet, the decoder may emit two consecutive frames; while the token is being verified, the second frame must be blocked.

### 5.1. Never Block Waiting for Auth Results on the EventLoop

Wrong:

```java
// WRONG when running inside channelRead0() on the EventLoop.
boolean ok = authService.verifyBlocking(token);
if (ok) {
    ctx.fireChannelRead(command);
}
```

If verification queries a database, identity service, or expensive hashing algorithm, the EventLoop stalls. Use a genuinely async API or offload to a bounded executor. When the verifier finishes, route the callback back to `channel.eventLoop()` to update state safely.

A `CompletionStage` returned by a verifier **does not guarantee the callback runs on the EventLoop**. Callbacks may run on a worker thread or inline on the thread that completed the future.

## 6. Netty Example: Pipeline with TLS, Decoder, and Authentication Gate

Illustrative code uses **Netty 4.1** with **Java 17+** (because of `record`). Services may run Java 21, though Netty itself does not require virtual threads to implement this logic.

### 6.1. Principal and Verifier Contract

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.CompletionStage;

record VerifiedIdentity(
        String subjectId,
        Set<String> permissions,
        Instant expiresAt) {
    VerifiedIdentity {
        Objects.requireNonNull(subjectId);
        Objects.requireNonNull(permissions);
        Objects.requireNonNull(expiresAt);
        permissions = Set.copyOf(permissions);
    }
}

interface CredentialVerifier {
    // Verifier returns a principal only after credential verification.
    // Reject via exceptional completion or by returning null.
    CompletionStage<VerifiedIdentity> verify(String opaqueCredential);
}
```

`VerifiedIdentity` is an immutable object originating from a **trusted auth service**, never constructed from unverified client claims. `permissions` represents rights granted to the principal at verification time; some actions require dynamic re-checking closer to execution.

### 6.2. Configuring the Pipeline for Each Channel

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

import java.nio.charset.StandardCharsets;

final class SecureCommandInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext serverTls;
    private final CredentialVerifier verifier;

    SecureCommandInitializer(
            SslContext serverTls, CredentialVerifier verifier) {
        this.serverTls = serverTls;
        this.verifier = verifier;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        SslHandler tls = serverTls.newHandler(ch.alloc());
        tls.setHandshakeTimeoutMillis(10_000);

        // TLS decrypts before protocol decoders process plaintext.
        p.addLast("tls", tls);
        p.addLast("frame", new LineBasedFrameDecoder(4096));
        p.addLast("textIn", new StringDecoder(StandardCharsets.UTF_8));
        p.addLast("textOut", new StringEncoder(StandardCharsets.UTF_8));

        // Each connection gets its own Auth state machine.
        p.addLast("auth", new AuthenticationGate(verifier));

        // Only messages passing the Auth gate reach this handler.
        p.addLast("privileged", new PrivilegedCommandHandler());
    }
}
```

`serverTls` is created once with valid certificate/private key and reused across Channels; `SslHandler` and `AuthenticationGate` are created **fresh per Channel**. Never share an auth-stateful handler instance across connections.

**Pipeline order:** `SslHandler` → frame decoder → text decoder → authentication gate → privileged handler. `StringEncoder` handles outbound responses from the gate or privileged handler. If TLS terminates at a proxy, clearly identify which hops are protected and never rely on `X-Forwarded-*` from untrusted clients to treat a connection as secure.

### 6.3. AuthenticationGate: Block First, Verify Async, Then Forward

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;
import io.netty.util.AttributeKey;

import java.time.Instant;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

final class AuthenticationGate extends SimpleChannelInboundHandler<String> {

    static final AttributeKey<VerifiedIdentity> IDENTITY =
            AttributeKey.valueOf("lesson.security.verifiedIdentity");

    private static final int MAX_TOKEN_CHARS = 2048;
    private static final long AUTH_TIMEOUT_SECONDS = 5;

    private enum Phase {
        WAIT_AUTH, VERIFYING, AUTHENTICATED, CLOSED
    }

    private final CredentialVerifier verifier;
    private Phase phase = Phase.WAIT_AUTH;
    private boolean tlsReady;
    private ScheduledFuture<?> authDeadline;

    AuthenticationGate(CredentialVerifier verifier) {
        this.verifier = verifier;
    }

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object event)
            throws Exception {
        if (event instanceof SslHandshakeCompletionEvent) {
            SslHandshakeCompletionEvent tlsEvent =
                    (SslHandshakeCompletionEvent) event;
            if (!tlsEvent.isSuccess()) {
                terminate(ctx);
                return;
            }
            tlsReady = true;
            authDeadline = ctx.channel().eventLoop().schedule(() -> {
                if (phase != Phase.AUTHENTICATED) {
                    terminate(ctx);
                }
            }, AUTH_TIMEOUT_SECONDS, TimeUnit.SECONDS);
        }
        ctx.fireUserEventTriggered(event);
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        Channel ch = ctx.channel();

        // Allow application activity only after successful TLS handshake.
        if (!tlsReady || phase == Phase.CLOSED || !ch.isActive()) {
            terminate(ctx);
            return;
        }

        if (phase == Phase.AUTHENTICATED) {
            VerifiedIdentity identity = ch.attr(IDENTITY).get();

            // Expired principal => stop forwarding commands.
            if (identity == null
                    || !identity.expiresAt().isAfter(Instant.now())
                    || line.startsWith("AUTH ")) {
                terminate(ctx);
                return;
            }

            // Only here may business messages pass the auth gate.
            // String is not ReferenceCounted: safe to forward directly.
            ctx.fireChannelRead(line);
            return;
        }

        // Disallow concurrent commands while verifying credentials.
        if (phase != Phase.WAIT_AUTH || !line.startsWith("AUTH ")) {
            terminate(ctx);
            return;
        }

        String token = line.substring("AUTH ".length());
        if (token.isEmpty()
                || token.length() > MAX_TOKEN_CHARS
                || token.chars().anyMatch(Character::isWhitespace)) {
            terminate(ctx);
            return;
        }

        phase = Phase.VERIFYING;
        final CompletionStage<VerifiedIdentity> stage;
        try {
            stage = verifier.verify(token);
            if (stage == null) {
                terminate(ctx);
                return;
            }
        } catch (RuntimeException failure) {
            terminate(ctx);
            return;
        }

        stage.whenComplete((identity, error) -> {
            // Do not assume CompletionStage callback runs on the EventLoop.
            try {
                ch.eventLoop().execute(() -> {
                    if (phase != Phase.VERIFYING || !ch.isActive()) {
                        return; // Timed out/closed or late result.
                    }

                    if (error != null || identity == null
                            || !identity.expiresAt().isAfter(Instant.now())) {
                        terminate(ctx);
                        return;
                    }

                    ch.attr(IDENTITY).set(identity);
                    phase = Phase.AUTHENTICATED;
                    cancelDeadline();

                    ctx.writeAndFlush("OK AUTH\n").addListener(future -> {
                        if (!future.isSuccess()) {
                            terminate(ctx);
                        }
                    });
                });
            } catch (RejectedExecutionException shuttingDown) {
                // EventLoop stopped accepting tasks; cannot activate session.
            }
        });
    }

    private void cancelDeadline() {
        if (authDeadline != null) {
            authDeadline.cancel(false);
            authDeadline = null;
        }
    }

    private void terminate(ChannelHandlerContext ctx) {
        phase = Phase.CLOSED;
        cancelDeadline();
        ctx.channel().attr(IDENTITY).set(null);
        ctx.close(); // Fail closed; do not reveal authentication cause.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        phase = Phase.CLOSED;
        cancelDeadline();
        ctx.channel().attr(IDENTITY).set(null);
        super.channelInactive(ctx);
    }
}
```

**Explanation of key design decisions:**

1. The gate accepts credentials **only after receiving a successful `SslHandshakeCompletionEvent`**. TLS failure closes the connection. `SslHandler`'s handshake timeout and the application auth timeout (5 seconds after TLS succeeds) are two separate mechanisms.
2. Upon receiving syntactically valid `AUTH`, the gate transitions `WAIT_AUTH → VERIFYING` **before** starting verification. Any other frame arriving during `VERIFYING` is never forwarded.
3. `verifier.verify(...)` must be an async API or offload blocking work to an appropriate worker. Never put JDBC or heavy password hashing directly inside `verify` if called from the EventLoop.
4. `whenComplete(...)` may run on another thread, so `phase` and Channel attributes are updated only after dispatching back to `ch.eventLoop()`.
5. Before attaching the principal, the gate checks the Channel is still active, phase is still `VERIFYING`, and the credential is unexpired. Late verification results after timeout cannot reopen the session.
6. The gate stores the verified principal in `Channel.attr(...)` for downstream handlers, never using a `static currentUser`, an improperly propagated `ThreadLocal`, or client-supplied claims.
7. Only in `AUTHENTICATED` does the gate call `ctx.fireChannelRead(line)`. Since the message here is `String`, reference counting does not apply. If forwarding `ByteBuf` or WebSocket frames from `SimpleChannelInboundHandler`, `retain()`/transfer ownership properly.
8. On invalid auth, timeout, or TLS failure, the connection closes and the principal is cleared. The example omits detailed errors like "token does not exist" or "account permissions" to avoid leaking information.

> **Example scope:** the code focuses on an authentication gate in a default pipeline running on the Channel's EventLoop. If attaching handlers to a dedicated `EventExecutorGroup` or mixing callbacks from multiple executors, redefine state-update rules. For protocols needing AUTH retries or token refresh on the same connection, extend the state machine in a controlled way rather than toggling a single boolean flag.

## 7. Authorization Must Still Be Checked on Every Action

Successful authentication only tells us **who is using the connection**. Each message still needs authorization. Below is a handler allowing the illustrative admin command `ADMIN GET_METRICS` only if the principal has `metrics:read`. In a normal pipeline the handler never receives messages bypassing the gate, yet it still checks the principal to guard against misconfiguration or alternate call paths.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.time.Instant;

final class PrivilegedCommandHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String command) {
        VerifiedIdentity identity =
                ctx.channel().attr(AuthenticationGate.IDENTITY).get();

        // Defense in depth: handler does not blindly trust message passed gate.
        if (identity == null
                || !identity.expiresAt().isAfter(Instant.now())) {
            ctx.close();
            return;
        }

        if ("ADMIN GET_METRICS".equals(command)) {
            if (!identity.permissions().contains("metrics:read")) {
                ctx.writeAndFlush("ERR FORBIDDEN\n");
                return;
            }

            // Invoke only lightweight authorized read work here.
            // If this task must wait on DB/SDK, offload from the EventLoop.
            ctx.writeAndFlush("OK METRICS_READY\n");
            return;
        }

        ctx.writeAndFlush("ERR UNKNOWN_COMMAND\n");
    }
}
```

This snippet demonstrates **where permission checks go**, not a real metrics endpoint. When data depends on a tenant, project, or specific resource, `permissions.contains("metrics:read")` alone is insufficient. A complete policy takes the form:

```text
allow(principal, action, resource, tenant, context, time)
```

Where:

- `principal`: verified identity, never taken from untrusted payloads.
- `action`: specific operation such as reading metrics, modifying config, exporting reports.
- `resource`: actual target object being accessed.
- `tenant`: organizational/account boundary requiring isolation.
- `context`: extra conditions such as resource state, client type, or stronger auth requirements.
- `time`: principal expiration, session policy, and revocation status.

**Check permissions immediately before executing privileged actions.** Do not dispatch a command to a worker and let the worker execute before authorization finishes. If authorization must call an external service, it must also be async/bounded, carry a request ID, and re-verify state when the result returns.

### 7.1. Avoiding TOCTOU Vulnerabilities

TOCTOU (time-of-check to time-of-use) occurs when permissions/resources change between check time and execution time. For instance: checking tenant A has config-edit permission, then seconds later a worker task uses the stale permission to edit tenant B's config. Side-effecting operations should verify resource and principal at execution time, considering record version/transaction checks or a policy engine close to the data store.

If the app needs instant permission revocation, a permission list cached at AUTH time will not self-update. Use short-lived tokens, session revocation, permission versions/epochs, or an authorization service checked on each sensitive action.

## 8. Asynchronous Authentication and Protecting the EventLoop

Auth services can do heavy work: querying databases, calling identity providers, checking credentials, verifying signatures, or hitting rate limiters. Never let these tasks block the EventLoop.

### 8.1. Building a Verifier from a Bounded Worker Pool

The example below wraps an **existing synchronous verification service** running in an executor with a bounded queue. Real credential verification must be performed by a trusted system; this code only illustrates offloading.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

interface BlockingCredentialService {
    VerifiedIdentity verifyBlocking(String token) throws Exception;
}

final class WorkerCredentialVerifier implements CredentialVerifier {
    private final BlockingCredentialService backend;
    private final ThreadPoolExecutor executor;

    WorkerCredentialVerifier(BlockingCredentialService backend) {
        this.backend = backend;
        this.executor = new ThreadPoolExecutor(
                4, 4, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(64),
                new ThreadPoolExecutor.AbortPolicy());
    }

    @Override
    public CompletionStage<VerifiedIdentity> verify(String credential) {
        CompletableFuture<VerifiedIdentity> promise =
                new CompletableFuture<>();

        try {
            executor.execute(() -> {
                try {
                    promise.complete(backend.verifyBlocking(credential));
                } catch (Exception failure) {
                    promise.completeExceptionally(failure);
                }
            });
        } catch (java.util.concurrent.RejectedExecutionException busy) {
            promise.completeExceptionally(busy);
        }
        return promise;
    }

    // Shut down executor at service lifecycle level, not per Channel.
}
```

**Why use `AbortPolicy`?** When the queue is full, tasks are rejected and the gate closes the connection, keeping the system within bounds. Using `CallerRunsPolicy` could unexpectedly run blocking verification **directly on the EventLoop**, defeating offloading.

Combine with per-IP/principal AUTH request limits, backend timeouts, anti-brute-force controls, and global quotas. Do not spawn thousands of worker threads or call `CompletableFuture.supplyAsync(...)` on the default executor hoping downstream copes.

### 8.2. Timeout Does Not Automatically Cancel Backend Work

The gate timer closes an unauthenticated Channel after 5 seconds, yet an in-flight verification query may keep running. Backends must enforce driver/HTTP client timeouts; if cancellation is supported, link request lifecycle to the task safely. Closing a socket does not automatically roll back or immediately terminate a sent database query.

### 8.3. Security When Returning AuthN Results

Never take a `boolean true` result and then trust the name and roles sent by the client. The verifier should return a **server-determined principal** along with permissions or information sufficient for authorization. On failure, keep results generic; never include stack traces, tokens, secrets, or detailed failure reasons in client responses.

## 9. Blocking Pre-Auth Access: Common Race Conditions

### 9.1. Client Sends Multiple Frames Together

```text
TCP receive:
AUTH token-1\nADMIN GET_METRICS\n
              │
              ▼
LineBasedFrameDecoder produces 2 String messages
              │
              ├── AUTH → phase = VERIFYING; starts async verify
              │
              └── ADMIN ... → phase != WAIT_AUTH → closes Channel
```

The privileged command handler can never run "because the token looked valid" before the verifier completes. The `VERIFYING` state is set before the async callback, leaving no window for normal messages during credential checks.

### 9.2. Two Concurrent AUTH Attempts

If a client sends `AUTH A` and then `AUTH B` while A is pending, the example closes the connection. For protocols allowing re-authentication, enforce a **session/generation** rule: the second auth invalidates the first result; stale callbacks must verify generation before updating the principal.

### 9.3. Result Arrives After Channel Close

A late `CompletionStage` completion must never blindly call `channel.attr(...).set(...)` or send `OK AUTH`. The callback must schedule onto the EventLoop, verify `isActive()` and `VERIFYING` phase, and only then update. `channelInactive()` must clear principal and timers.

### 9.4. Reconnection and New Sessions

Never keep a shared `static VerifiedIdentity currentIdentity` across Channels. A new connection must start with fresh state and authenticate per policy; a new Channel must never "inherit" an old Channel's identity merely because it comes from the same IP or self-reports the same ID.

## 10. Protecting Login State and Long-Lived Sessions

Initial authentication is necessary, yet TCP/WebSocket sessions can live for hours. Therefore define:

- **Expiration:** before dispatching privileged commands, check credential/session expiry; for instance, the gate checks `expiresAt` on every message.
- **Revocation:** if permissions/sessions are revoked early, provide updates or re-checks for sensitive actions.
- **Session binding:** ensure identity is bound to the exact Channel/stream and cannot be overwritten by untrusted messages.
- **Reauthentication:** if the protocol allows refresh, use dedicated states and never let sensitive messages slip through during session transition.
- **Logout:** clear principal and block further commands; perform controlled protocol-level close if needed.
- **Privilege changes:** any permission cache must have appropriate TTL/versioning; never rely on stale permissions forever.

User info in `Channel.attr(...)` is **Channel-local** state, not an eternal source of truth. For long-running business tasks, build an immutable `RequestContext` holding the verified principal, request ID, and deadline, and re-check session/version at commit time if the operation is risky.

## 11. Interacting with ByteBuf, Decoders, and Other Protocols

### 11.1. Never Use Auto-Released Data

If an authentication gate receives `ByteBuf` or `WebSocketFrame` instead of `String`, `SimpleChannelInboundHandler<T>` can auto-release the inbound message after `channelRead0(...)`. If forwarding or offloading, transfer ownership properly.

Wrong:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    asyncVerify(input);
    // input may be released right after channelRead0 returns.
}
```

A safe approach for small credentials is copying into a `byte[]`/DTO **after enforcing size limits**:

```java
byte[] tokenBytes = new byte[input.readableBytes()];
input.getBytes(input.readerIndex(), tokenBytes);
// Pass copied data to processing task; do not retain input.
```

If you must keep the buffer for a callback, use `retain()`/`retainedDuplicate()` and `release` exactly once on all branches (success, timeout, reject, error). Never log credentials and consider memory retention duration for sensitive data. For Strings holding tokens, Java does not guarantee immediate clearing from heap; minimize retention and avoid unnecessary copies.

### 11.2. Size Limits and Parsing Rules

`LineBasedFrameDecoder(4096)` caps frames at the decoder layer; the gate adds a character limit on credentials. The two limits serve different goals:

- Frame limits stop overly long messages from eating memory before recognition.
- Token/challenge limits stop abnormally large credentials or complex pre-auth requests.
- Support only exact AUTH syntax; disallow embedded newlines, extra spaces, or unexpected fields that could bypass parsers.
- For binary protocols, validate length field, message version, command type, and byte order; avoid having the auth gate and business handler parse differently.

Use a **single unified decoder/canonicalizer** for both the gate and business handlers. If the gate parses commands with a different regex than the business handler, clients can exploit the discrepancy to smuggle privileged commands through an unexpected path.

### 11.3. WebSocket

In WebSocket, HTTP Upgrade happens before WebSocket frames. A successful WSS connection does not authenticate the user. Authenticate at HTTP handshake time (if appropriate) or via a dedicated WebSocket protocol message **before** allowing frames carrying privileged operations.

For browsers, do not assume every client can arbitrarily set an `Authorization` header in the WebSocket constructor. Cookie/session or token mechanisms must be designed with SameSite, Origin/CSRF, and token-exposure-in-URL/log risks in mind. **Origin is not proof of identity**. When the gate manages message data, do not break WebSocket Ping/Pong/Close or heartbeats; control frames generally must follow protocol rules even while business state awaits authentication.

### 11.4. HTTP/1.1 and HTTP/2

HTTP can carry multiple requests over one connection; you cannot always assume "authenticated Channel" means every request shares the same principal. With HTTP/1.1 keep-alive, proxies, or HTTP/2 multiplexing, each request/stream can carry a different credential or security context.

- Check auth/authz **per HTTP request**, or enforce explicit session binding.
- In HTTP/2, track identity and authorization state **per stream** when the protocol allows multiple principals, rather than attaching a single user to the parent Channel by default.
- Never allow an unauthenticated HTTP/2 stream to access privileged handlers just because another stream is logged in.
- HTTP/2 flow control and backpressure must be managed at both stream and connection levels.

### 11.5. UDP

UDP has no connection lifecycle equivalent to TCP `SocketChannel`. Never attach permanent identity to a `DatagramChannel` just because one AUTH datagram arrived. UDP protocols need authentication **per datagram or identified/verified application session**, addressing source-address spoofing, nonces/sequences, and replay protection. When offloading datagrams, preserve `sender()` and manage `ByteBuf` lifetimes properly.

## 12. Backpressure and Resource Limits Before Authentication

Unauthenticated clients require especially strict resource limits because they cannot be trusted to behave properly.

| Pressure Source | Risk | Control |
|---|---|---|
| Many new TCP/TLS connections | Exhausted Channels, memory, TLS handshakes | Connection limits, handshake timeouts, per-source limits where appropriate |
| Very long credentials | Memory/CPU burn in decoder/verifier | Max frame length, max credential size |
| Many concurrent AUTH requests | Overloaded auth service | One auth attempt at a time/Channel, global bounded concurrency |
| Repeated password/token guesses | Brute-force, credential stuffing | Multi-dimensional rate limits, monitoring, appropriate lockout policies |
| Verifier blocking on EventLoop | Slows all Channels on same EventLoop | Bounded-queue worker pool or async API |
| Hung AUTH results | Connections hold resources indefinitely | Auth deadline, backend timeout, close Channel |
| Very slow reading client | Outbound queue grows even on error replies | Bounded write queue, `isWritable`, timeout, fail closed |
| Unbounded business queue | Memory grows even after authentication | Per-user/per-Channel quotas and bounded queues |

**`WriteBufferWaterMark` only signals writability**; it does not block writes automatically. Do not send thousands of error responses when a Channel is unwritable; a simple strategy for auth errors is closing immediately and recording aggregate metrics, without generating long responses containing sensitive details.

With worker pools, never use `CallerRunsPolicy` for blocking verification on the EventLoop; reject early on overload. If waiting at admission is needed, wait off the EventLoop with explicit bounds—never use `Thread.sleep()` or `Future.get()` inside handlers.

## 13. Testing with EmbeddedChannel: Proving the Gate Cannot Be Bypassed

`EmbeddedChannel` tests flow through handlers without real sockets. For an authentication gate waiting on TLS events, unit tests can **inject `SslHandshakeCompletionEvent.SUCCESS` to simulate handshake completion**. This verifies only the state machine; real TLS testing still requires client/server sockets and certificates.

### 13.1. Behavioral Test: No Privileged Commands Before AUTH

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.*;

CompletableFuture<VerifiedIdentity> pending = new CompletableFuture<>();

EmbeddedChannel ch = new EmbeddedChannel(
        new AuthenticationGate(token -> pending),
        new PrivilegedCommandHandler());

try {
    ch.pipeline().fireUserEventTriggered(
            SslHandshakeCompletionEvent.SUCCESS);

    // Client tries to run a privileged command without sending AUTH.
    ch.writeInbound("ADMIN GET_METRICS");

    assertFalse(ch.isActive());     // Gate closes connection.
    assertNull(ch.readOutbound());  // Business produces no response.
} finally {
    ch.finishAndReleaseAll();
}
```

No `StringEncoder` is added in this test because **no outbound response is expected**. If changing the gate to send an error before closing, assert the error response while still proving the business handler did not run. Ideally add a probe/counter in the target handler to count actual invocations.

### 13.2. Async AUTH Test: Gate Opens Only After Verifier Completes

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Set;
import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.*;

CompletableFuture<VerifiedIdentity> pending = new CompletableFuture<>();

EmbeddedChannel ch = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        new AuthenticationGate(token -> pending),
        new PrivilegedCommandHandler());

try {
    ch.pipeline().fireUserEventTriggered(
            SslHandshakeCompletionEvent.SUCCESS);

    ch.writeInbound("AUTH good-token");
    assertNull(ch.readOutbound());   // Still VERIFYING.

    pending.complete(new VerifiedIdentity(
            "operator-1",
            Set.of("metrics:read"),
            Instant.now().plusSeconds(60)));
    ch.runPendingTasks();

    ByteBuf ack = ch.readOutbound();
    assertNotNull(ack);
    try {
        assertEquals("OK AUTH\n",
                ack.toString(StandardCharsets.UTF_8));
    } finally {
        ack.release();
    }

    ch.writeInbound("ADMIN GET_METRICS");
    ByteBuf result = ch.readOutbound();
    assertNotNull(result);
    try {
        assertEquals("OK METRICS_READY\n",
                result.toString(StandardCharsets.UTF_8));
    } finally {
        result.release();
    }
} finally {
    ch.finishAndReleaseAll();
}
```

This test proves three things: credentials must be completed by the verifier before `OK AUTH`, privileged commands only respond after a principal exists, and outbound messages pass through `StringEncoder`. `readOutbound()` transfers `ByteBuf` ownership to the test, so it must call `release()`.

### 13.3. Test AUTH and Privileged Command in the Same Inbound Batch

Simulation:

```java
ch.pipeline().fireUserEventTriggered(
        SslHandshakeCompletionEvent.SUCCESS);
ch.writeInbound("AUTH good-token");
ch.writeInbound("ADMIN GET_METRICS"); // While VERIFYING.
assertFalse(ch.isActive());
```

Even if `pending` later completes successfully, the callback must discard the result; it must never attach the principal or trigger the privileged handler. This test is vital because TCP can coalesce multiple frames into one read, and `LineBasedFrameDecoder` can emit multiple messages in sequence.

### 13.4. Minimum Test Matrix

| Test Case | Expected Outcome |
|---|---|
| Send privileged command before `AUTH` | Gate blocks/closes; privileged service not called |
| Valid `AUTH`, verifier not finished yet | No privileged execution and no premature auth success |
| Invalid credential or verifier failure | Close/fail closed; principal not attached |
| Token already expired when verifier returns | Authentication rejected |
| Principal expired when command arrives | Privileged command not forwarded |
| Repeated `AUTH` while `VERIFYING` | Rejected per policy; no race between two callbacks |
| Client disconnects while verifier is running | Late completion does not revive session |
| Auth timeout | Channel closes, timer cleaned up, post-timeout commands blocked |
| Missing `metrics:read` permission | Returns forbidden; privileged action does not execute |
| Has permission yet wrong tenant/resource | Denied by resource authorization policy |
| Valid token yet TLS handshake failed | Never enters auth phase; business not dispatched |
| Oversized credential or malformed frame | Decoder/gate rejects before expensive auth work |
| Many concurrent connection attacks | Resource limits and workers do not stall EventLoop |
| `ByteBuf`/frame held asynchronously | Properly retained/released or copied, zero leaks |
| WebSocket Ping/Pong/Close pre-Auth | Control frames still handled per protocol contract |
| HTTP/2 multiple streams with different credentials | Identity never leaks across streams |

For integration testing, run real TCP/TLS clients and servers, testing certificates, handshake ordering, timeouts, slow clients, and connection closes. Unit tests with synthetic TLS events **do not prove** production certificate/trust setup is right.

## 14. Observability and Auditing Security Decisions

A strong authentication system must provide sufficient evidence to spot abnormal behavior while avoiding leaking sensitive info.

Useful metrics/audits:

- `auth_attempt_total`, `auth_success_total`, `auth_failure_total`: authentication attempts and outcomes.
- `auth_latency_ms`: verifier duration and backend wait time.
- `auth_timeout_total`, `auth_backend_rejected_total`: expirations or overload.
- `preauth_command_rejected_total`: commands blocked before AUTH.
- `authorization_denied_total` by action/resource category: distinguishes missing permission, wrong tenant, and expired session.
- `late_auth_result_dropped_total`: callbacks arriving after Channel close/timeout.
- `tls_handshake_failure_total`: TLS errors occurring before AuthN.
- `channel_unwritable_ms` and queue depth: response serving capability under backpressure.
- `privileged_action_total`: privileged actions actually executed, with request ID for audit correlation.

Audit records typically include timestamp, correlation ID, verified principal (if any), action, resource ID, tenant ID, allow/deny, execution result, policy version, and outcome. When no principal exists, log **unauthenticated** rather than logging a client-supplied name. Never log tokens, passwords, session cookies, private keys, or sensitive business payloads.

## 15. Common Implementation Mistakes

| Mistake | Why Dangerous | Remedy |
|---|---|---|
| Placing business handler before authentication gate | Privileged commands can run before identity check | Place gate ahead of all handlers receiving privileged commands |
| Authenticating only on TCP connect | TCP does not identify application user | TLS/mTLS and AuthN matching the protocol |
| Treating mTLS as automatic admin rights | Valid cert does not prove resource permissions | Map principal and enforce separate AuthZ |
| Sending commands to business while verifier runs | Race executes actions before `AUTH` finishes | `VERIFYING` state; forward no business messages |
| Calling blocking verifier directly on EventLoop | Stalls many Channels | Async verifier or bounded worker |
| Using one static variable for all connections' principal | Identity leakage across clients | Scope state per Channel/stream/request |
| Checking roles once for an unbounded session | Expired/revoked rights remain usable | Check per sensitive action, expiration/revocation |
| Trusting `role=admin` in request data | Client self-escalates privileges | Trust only verifier claims and server-side policy |
| AuthN succeeds yet lacks resource-level AuthZ | Cross-tenant access, IDOR | Check action + resource + tenant |
| Logging raw credentials or detailed errors | Leaks secrets, reveals account info | Sanitized structured audit/metrics |
| Setting timeout without cleaning state | Late auth result still attaches principal | Check phase/lifecycle on the EventLoop |
| Passing `ByteBuf` to async without `retain()` | Use-after-release, leaks | Copy DTO or retain/release properly |
| Blocking EventLoop with `Future.get()` | Deadlock/latency, disrupts TLS heartbeats | Completion callbacks |
| Unbounded AUTH/biz queues | DoS, memory pressure | Bounded admission, timeouts, rate limits |
| Attaching identity to parent HTTP/2 Channel by default | Cross-stream identity leakage | Identity per request/stream as needed |
| Using write future completion as proof of business success | Confuses socket write with business commit | Audit at commit point, business idempotency/ACK |

## 16. Practice Exercise: Protecting a Device Control Protocol

**Scenario:** a Netty server accepts TCP/TLS connections from monitoring devices and admin apps. Status-read commands have low privilege, while `ADMIN EXPORT_REPORT` and `ADMIN UPDATE_CONFIG` access sensitive data or change configs. The auth service queries a database asynchronously and occasionally takes 300 ms. Clients may send multiple frames in one TCP read, drop mid-authentication, or present expired credentials.

Design:

1. Inbound/outbound pipeline with `SslHandler`, size-limiting decoder, authentication gate, authorization handler, and business service. Mark where TLS/AuthN/AuthZ are checked.
2. Per-Channel state machine: unauthenticated, verifying, authenticated, closed; show transitions and handling of premature commands.
3. Async/bounded-worker `CredentialVerifier` contract with timeouts and backend-rejection handling without blocking the EventLoop.
4. Policy for attaching principal to Channel/request, enforcing tenant isolation, and checking permissions before `EXPORT_REPORT`/`UPDATE_CONFIG`.
5. How to check credential expiration/revocation on long-lived sessions and slow side effects to avoid TOCTOU.
6. How to pass a credential `ByteBuf` off the EventLoop without using a released buffer; compare pros/cons of copy vs. retain.
7. An `EmbeddedChannel` test proving a privileged command sent right after `AUTH` in the same inbound batch cannot bypass the gate while the verifier has not returned.
8. Test cases for TLS failure, expired token, client disconnect, overloaded auth service, HTTP/2/WebSocket adaptation, and cross-tenant denial.
9. Dashboard with auth failures, pre-auth rejects, permission denies, late completions, and truly succeeded privileged actions; logging no raw credentials.

**Passing criteria:** no privileged operation executes without a verified identity **and** authorization for the action/resource; callbacks never revive closed Channels; EventLoop is never blocked; queues are bounded; all `ByteBuf` ownership is handled correctly.

## 17. Takeaways

- **TLS secures transport, Authentication verifies identity, Authorization decides per-operation permissions.** All three layers are needed when the threat model demands them.
- Place **AuthenticationGate before privileged handlers** and default to **deny** in unauthenticated/verifying/expired states.
- During async verification, **never forward commands before the callback succeeds**; update state on the exact Channel EventLoop.
- Use only **principals produced by trusted verifiers**; verify expiration and policy at action time.
- Never let one connection or HTTP/2 stream borrow another connection/stream's identity.
- Bound frames, attempts, auth duration, tasks, and outbound queues to defend against DoS.
- For `ByteBuf`, understand auto-release; copy or `retain()/release()` when crossing async boundaries.
- Test **negative paths before auth**, late results, races, tenant permissions, and real TLS; do not test only successful logins.

### References

- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 6455 — WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
- [Netty 4.1 — ChannelPipeline](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html)
- [Netty 4.1 — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html)
- [Netty 4.1 — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
