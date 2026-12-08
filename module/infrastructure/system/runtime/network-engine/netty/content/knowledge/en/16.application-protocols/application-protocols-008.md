# State Machine for Valid Messages

## 1. Why can a syntactically valid message still be invalid?

A Netty server can receive a completely well-formed decoded message: valid header, exact length, schema-compliant payload. Yet that message can still be **invalid at the moment it is received**.

For example, a client sends REQUEST before sending HELLO and authenticating. The request syntax may be valid, but the connection session is not yet permitted to perform business actions. Likewise, a client might send a new request after sending LOGOUT, or send a second AUTH while the first authentication attempt is still awaiting a backend reply.

That is why an application protocol needs a **state machine**. It defines the session's current state, which messages are accepted in that state, and the next state after each event.

Within the **RUNTIME_NETWORK_ENGINE_NETTY** module, the state machine connects codecs and framing with **ChannelPipeline**, **EventLoop**, TCP/UDP, TLS, **ByteBuf**, reference counting, and backpressure. The goal is ensuring the server enforces proper message order, rejects out-of-state messages consistently, and never blocks I/O threads.

~~~text
Client connects
    |
    +---- REQUEST {id=7} --------> Server rejects: no HELLO/AUTH yet
    |
    +---- HELLO {version=1} -----> Server accepts
    |
    +---- AUTH {token=...} ------> Server authenticating
    |
    +---- REQUEST {id=7} -------> Server rejects: AUTH incomplete
    |
    +---- AUTH_OK <-------------- Server confirms ACTIVE session
    |
    +---- REQUEST {id=8} -------> Server processes
    |
    +---- LOGOUT ---------------> Server closes session
~~~

The state machine answers the question: **"Is this message valid in the current state?"** It complements the decoder, which only answers: "Do these bytes form a well-formatted message?"

## 2. Four layers of message validation

Do not lump every check into a single `decode` function. A message can pass through four layers:

| Layer | Question | Example |
| --- | --- | --- |
| Framing | Are there enough bytes to form one frame? | Length prefix, delimiter |
| Syntax/schema | Do the payload structure and data types match? | REQUEST has `requestId` and `operation` |
| Protocol state | Is this message allowed in the current state? | No REQUEST before AUTH |
| Authorization/business | Does the authenticated principal have permission for this action? | User lacks read permission on resource |

A message that passes framing and schema is **not automatically authorized to run**. Conversely, do not use the state machine as a substitute for the decoder: malformed payloads must be rejected before creating trusted message objects.

### Distinguishing state errors from permission errors

- **Invalid state:** client sends AUTH when already ACTIVE, or sends REQUEST while AUTHENTICATING.
- **Invalid permission:** session is ACTIVE, but principal lacks permission to invoke the operation.
- **Invalid schema:** missing required field, wrong type, or length above limit.
- **Transport/security error:** TLS handshake failure, channel inactive, or truncated frame.

Each error category warrants its own response behavior, metrics, and connection close policy.

## 3. Designing a state machine for a connection lifecycle

A protocol with handshake and authentication can use these states:

| State | Meaning | Messages usually allowed from client |
| --- | --- | --- |
| CONNECTED | TCP connected, awaiting HELLO | HELLO |
| AWAIT_AUTH | Version/capabilities negotiated | AUTH |
| AUTHENTICATING | Waiting for auth service | No business commands allowed |
| ACTIVE | Session authenticated and ready | PING, REQUEST, LOGOUT |
| CLOSING | Terminating session | No new requests accepted |
| CLOSED | Connection closed | No messages accepted |

This is an illustrative model; real protocols might add NEGOTIATING, REAUTHENTICATING, DRAINING, or other states. What matters is that **each state has an explicit contract**.

~~~text
                    +------------------+
                    |    CONNECTED     |
                    +--------+---------+
                             |
                         valid HELLO
                             |
                             v
                    +------------------+
                    |    AWAIT_AUTH    |
                    +--------+---------+
                             |
                         valid AUTH
                             |
                             v
                    +------------------+
                    | AUTHENTICATING   |
                    +---+----------+---+
                        |          |
               auth succeeded   auth failed
                        |          |
                        v          v
                 +-------------+  +----------+
                 |    ACTIVE   |  | CLOSING  |
                 +------+------+  +-----+----+
                        |               |
              LOGOUT / fatal error      |
                        |               |
                        v               |
                 +-------------+        |
                 |   CLOSING   |<-------+
                 +------+------+ 
                        |
                 channelInactive
                        |
                        v
                 +-------------+
                 |    CLOSED   |
                 +-------------+
~~~

### State transitions must be explicit and conditional

A transition is described as:

**(current state, event/message) → (next state, action)**

| Current state | Message/event | Next state | Action |
| --- | --- | --- | --- |
| CONNECTED | Valid HELLO | AWAIT_AUTH | Record version/capabilities |
| CONNECTED | REQUEST | CLOSING or reject | Report out-of-order, close per policy |
| AWAIT_AUTH | AUTH | AUTHENTICATING | Start async authentication |
| AWAIT_AUTH | PING | AWAIT_AUTH or reject | Depends on whether pre-auth heartbeats are allowed |
| AUTHENTICATING | AuthenticationSucceeded | ACTIVE | Bind principal, send welcome |
| AUTHENTICATING | AuthenticationRejected | CLOSING | Send safe error, close |
| ACTIVE | Valid REQUEST | ACTIVE | Dispatch business logic |
| ACTIVE | Valid CANCEL | ACTIVE | Cancel request by `requestId` if still possible |
| ACTIVE | PING | ACTIVE | Reply PONG |
| ACTIVE | LOGOUT | CLOSING | Stop admitting requests, end session |
| CLOSING | Any new request | CLOSING | Drop/reject, do not dispatch |
| Any non-CLOSED state | `channelInactive` | CLOSED | Clean up state and resources |

Avoid implicit transitions. If the protocol allows a message in multiple states, document each case and rationale explicitly.

## 4. Connection state machine vs. request state machine

One connection can be ACTIVE while multiple requests are in flight. Therefore, there are usually **two state layers**:

~~~text
Connection state:
CONNECTED -> AWAIT_AUTH -> AUTHENTICATING -> ACTIVE -> CLOSING -> CLOSED

Request state (per requestId):
RECEIVED -> VALIDATING -> IN_PROGRESS -> RESPONDING -> COMPLETED
                        |             |
                        |             +-> FAILED
                        +-> REJECTED
                        +-> TIMED_OUT
                        +-> CANCELLED
~~~

For example, a client sends three requests on one TCP connection:

- Connection state stays ACTIVE.
- Request id=101 is IN_PROGRESS.
- Request id=102 is COMPLETED.
- Request id=103 is VALIDATING.

Never create a single state enum that mixes per-request states into connection state. Concurrent requests would overwrite each other's state.

### Where should request state be stored?

For a Channel, you can use **`Map<RequestId, PendingRequest>`** inside a per-channel handler. Each entry holds:

- Request ID and operation type.
- Current state.
- Deadline/timer.
- Promise/Future or callback awaiting result.
- Information needed for cancellation and cleanup.
- Byte or resource usage currently held, if applicable.

The map must have a **max entry limit**, timeouts, and cleanup when the channel closes. Never hold requests indefinitely just because the connection stays active.

## 5. Defining messages and transitions before writing handlers

Example demo protocol messages:

| Message | Role | Key fields |
| --- | --- | --- |
| HELLO | Start session and negotiate version | version, clientId, capabilities |
| AUTH | Send authentication credentials | token or credential reference |
| PING | Liveness check | optional timestamp |
| REQUEST | Send business request | requestId, operation, payload |
| CANCEL | Request cancellation of a request | requestId |
| LOGOUT | Intentional session termination | optional reason |
| ERROR | Protocol/business error reply | code, message, optional requestId |

This is an illustrative protocol. Define the real encoding (binary, JSON, Protobuf, etc.), byte order, payload bounds, charset, versioning, and field semantics.

### Validating a message requires more than checking an enum type

A REQUEST can have a valid message type yet still be rejected because:

- `requestId` is empty or collides with an active pending request.
- `operation` is not on the supported list.
- Payload exceeds bounds or fails schema validation.
- Session is not yet ACTIVE.
- Current principal lacks authorization for the operation.
- Maximum in-flight request count is exceeded.
- Deadline expired or request was already canceled.

Therefore, separate `validateSchema`, `validateState`, `authorize`, and `admitRequest` into focused steps.

## 6. Netty state handler: guarding messages before business logic

The state handler typically sits **after framing/decoding** and **before authentication/business handlers**. It receives parsed message objects and decides whether they may proceed.

Illustrative example using **`ChannelInboundHandlerAdapter`**:

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class ProtocolStateHandler
        extends ChannelInboundHandlerAdapter {

    public enum State {
        CONNECTED,
        AWAIT_AUTH,
        AUTHENTICATING,
        ACTIVE,
        CLOSING,
        CLOSED
    }

    private State state = State.CONNECTED;

    public State state() {
        return state;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof ClientMessage)) {
            reject(ctx, msg, "UNEXPECTED_MESSAGE_TYPE");
            return;
        }

        ClientMessage message = (ClientMessage) msg;

        if (!isAllowed(message)) {
            reject(ctx, msg, "MESSAGE_NOT_ALLOWED_IN_" + state);
            return;
        }

        if (message instanceof Hello &&
                !isSupportedVersion((Hello) message)) {
            reject(ctx, msg, "UNSUPPORTED_PROTOCOL_VERSION");
            return;
        }

        // Transition state only after message passes validation.
        if (message instanceof Hello) {
            state = State.AWAIT_AUTH;
        } else if (message instanceof Authenticate) {
            state = State.AUTHENTICATING;
        } else if (message instanceof Logout) {
            state = State.CLOSING;
        }

        ctx.fireChannelRead(msg); // Transfer ownership downstream.
    }

    private boolean isAllowed(ClientMessage message) {
        switch (state) {
            case CONNECTED:
                return message instanceof Hello;
            case AWAIT_AUTH:
                return message instanceof Authenticate;
            case AUTHENTICATING:
                return false; // Waiting for internal auth result.
            case ACTIVE:
                return message instanceof Ping
                    || message instanceof Request
                    || message instanceof Cancel
                    || message instanceof Logout;
            case CLOSING:
            case CLOSED:
            default:
                return false;
        }
    }

    private boolean isSupportedVersion(Hello hello) {
        // Replace with versions the server actually supports.
        return hello.version() == 1;
    }

    private void reject(
            ChannelHandlerContext ctx, Object msg, String code) {

        // Rejected message must not continue down the pipeline.
        ReferenceCountUtil.release(msg);

        if (state == State.CLOSING || state == State.CLOSED) {
            return;
        }

        state = State.CLOSING;
        ctx.writeAndFlush(new ProtocolError(code))
            .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {

        if (event instanceof AuthenticationSucceeded) {
            if (state != State.AUTHENTICATING) {
                return; // Stale/out-of-state event.
            }
            state = State.ACTIVE;
            ctx.writeAndFlush(new WelcomeMessage());
            ctx.fireUserEventTriggered(event);
            return;
        }

        if (event instanceof AuthenticationRejected) {
            if (state != State.AUTHENTICATING) {
                return;
            }
            state = State.CLOSING;
            ctx.writeAndFlush(new ProtocolError("AUTH_FAILED"))
                .addListener(ChannelFutureListener.CLOSE);
            return;
        }

        ctx.fireUserEventTriggered(event);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        state = State.CLOSED;
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        state = State.CLOSING;
        ctx.close();
    }
}
~~~

**ClientMessage**, **Hello**, **Authenticate**, **Ping**, **Request**, **Logout**, **AuthenticationSucceeded**, **AuthenticationRejected**, **ProtocolError**, and **WelcomeMessage** are application-defined DTOs/events. The example focuses on transitions; the encoder must know how to serialize `ProtocolError` and `WelcomeMessage` into outbound bytes.

### Why shouldn't the state handler parse raw bytes?

The state handler works solely on decoded message types and payloads. It should not read **`ByteBuf`**, scan for delimiters, or interpret length fields. Separating responsibilities ensures:

- Decoders can test framing/schemas independently.
- State machines are easy to test with DTOs.
- Business handlers never receive out-of-state requests.
- Framing errors and protocol-state errors are metered separately.

### Why call ReferenceCountUtil.release() on the reject path?

The handler does not forward rejected messages. If a message is a **`ByteBuf`** or reference-counted holder, the handler terminates that inbound reference's lifetime and must release it per ownership rules. For plain DTOs, **`ReferenceCountUtil.release()`** is a no-op.

When forwarding via **`ctx.fireChannelRead(msg)`**, the state handler does not release it; ownership moves downstream.

## 7. Asynchronous authentication: never stall the EventLoop while waiting

Authentication often calls external services. Never make blocking JDBC/HTTP calls inside **`channelRead()`** while waiting for a result. The state handler transitions to `AUTHENTICATING`, and an auth handler initiates an async operation.

~~~text
ProtocolStateHandler
   |
   | AUTH allowed; state = AUTHENTICATING
   v
AuthenticationHandler
   |
   | authenticateAsync()
   v
Auth service / worker
   |
   | completes on backend thread
   v
Channel EventLoop
   |
   | fireUserEventTriggered(AuthenticationSucceeded/Rejected)
   v
ProtocolStateHandler
   |
   +--> ACTIVE or CLOSING
~~~

Example handler:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;

public final class AuthenticationHandler
        extends SimpleChannelInboundHandler<Authenticate> {

    private final AuthService authService;

    public AuthenticationHandler(AuthService authService) {
        this.authService = authService;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Authenticate request) {

        final CompletionStage<Principal> result;
        try {
            result = authService.authenticateAsync(request);
        } catch (Exception error) {
            publish(ctx, new AuthenticationRejected());
            return;
        }

        result.whenComplete((principal, failure) -> {
            Object event = failure == null
                ? new AuthenticationSucceeded(principal)
                : new AuthenticationRejected();

            publish(ctx, event);
        });
    }

    private static void publish(
            ChannelHandlerContext ctx, Object event) {
        try {
            ctx.channel().eventLoop().execute(() -> {
                if (ctx.channel().isActive()) {
                    ctx.pipeline().fireUserEventTriggered(event);
                }
            });
        } catch (RejectedExecutionException shuttingDown) {
            // EventLoop is shutting down; channel lifecycle handles cleanup.
        }
    }
}
~~~

**AuthService**, **Principal**, and the events are application types. `authenticateAsync()` must genuinely return immediately and execute I/O on an appropriate async client/executor. If it blocks before returning the `CompletionStage`, the handler still stalls the EventLoop.

### Invariants that must hold

- `ProtocolStateHandler` already transitioned to `AUTHENTICATING` before forwarding `Authenticate`.
- When the backend finishes, the event is dispatched onto the Channel's EventLoop before mutating state.
- If the channel is already inactive, the callback never writes responses onto a closed connection.
- Stale events arriving after state has left `AUTHENTICATING` are ignored.
- `Authenticate` in the example is a non-reference-counted DTO. If a request holds a `ByteBuf`, the auth service must copy/retain it properly before `SimpleChannelInboundHandler` auto-releases the input after the callback.

Never allow multiple threads to mutate a state field directly. Confine per-channel state mutations to the same EventLoop, or use a provably thread-safe synchronization model.

## 8. Pipeline ordering and handler responsibilities

A TCP pipeline can be installed as follows:

~~~java
@Override
protected void initChannel(SocketChannel ch) {
    ch.pipeline()
        .addLast("frame",
            new LengthFieldBasedFrameDecoder(4096, 0, 4, 0, 4))
        .addLast("decode", new ProtocolMessageDecoder())
        .addLast("encode", new ProtocolMessageEncoder())
        .addLast("state", new ProtocolStateHandler())
        .addLast("hello", new HelloHandler())
        .addLast("auth", new AuthenticationHandler(authService))
        .addLast("business", new BusinessHandler());
}
~~~

The decoder/encoder, `HelloHandler`, and `BusinessHandler` are application components built to match your wire protocol. Here, `ProtocolStateHandler` verifies the HELLO version is supported before moving to `AWAIT_AUTH`; `HelloHandler` handles negotiation responses and consumes HELLO messages.

Order matters:

| Handler | Inbound | Outbound |
| --- | --- | --- |
| frame | Splits frames from TCP stream | Pass-through |
| decode | ByteBuf frame → DTO | Pass-through |
| encode | Pass-through | DTO → ByteBuf |
| state | Verifies message is valid in current state | May emit ProtocolError/Welcome |
| hello | Processes HELLO/version accepted by state guard | Emits negotiation info |
| auth | Authenticates AUTH messages | Pass-through |
| business | Processes Request/Ping/Cancel/Logout | Emits response DTOs |

Outbound flows backward from TAIL to HEAD. When the state handler calls **`ctx.writeAndFlush(new ProtocolError(...))`**, the encoder sits toward HEAD so it encodes the error response.

**The state handler must sit ahead of business handlers in the inbound direction.** Placing it after business handlers allows out-of-state requests to trigger side effects before being caught.

## 9. Update state only after validation and admission succeed

A common bug is mutating state too early:

~~~java
state = State.ACTIVE;
if (!validateCredentials(request)) {
    reject();
}
~~~

If validation fails, the session was marked ACTIVE momentarily or left in an inconsistent state.

A sound sequence:

1. Check that the message type is allowed in the current state.
2. Check schema and required local preconditions.
3. Move to an intermediate state if an async operation is starting (`AUTHENTICATING`).
4. Transition to the target state only when a valid result event arrives.
5. On error, move to an error/closing state per policy.
6. Clean up timers, pending operations, and owned data.

### Transitions need a clear commit point

For REQUEST, do not mark a request `IN_PROGRESS` merely upon receiving the object. Check:

- Is the Request ID valid and unused?
- Is the connection `ACTIVE`?
- Are pending requests below the limit?
- Is the operation supported?
- Does the principal have permission?
- Is the deadline still valid?

Only after **admission** succeeds should you create the pending entry and dispatch business work. If the worker queue rejects the task, move the request to `REJECTED`/`FAILED` per rules rather than stranding it in `IN_PROGRESS`.

## 10. Request IDs, sequences, and duplicate messages

A connection state machine alone is not enough for every request. The protocol must define ID and ordering semantics.

### Correlation IDs

Every request should carry an ID sufficient to match responses:

~~~text
REQUEST { id=42, operation="GET_PROFILE" }
RESPONSE { id=42, status="OK", payload=... }
~~~

When multiple requests run concurrently, responses may finish out of order:

~~~text
Request arrival:  41 ---- 42 ---- 43
Backend complete:       42 ---- 43 ---- 41
Response:         42 ---- 43 ---- 41
~~~

If the protocol allows out-of-order responses, clients match by ID. If strict in-order responses are required, the server must maintain a **bounded** result queue/reorder buffer and must never buffer results unboundedly when an earlier request stalls.

### Duplicate request IDs

When receiving an ID already pending, the server needs a clear policy:

- Reject duplicates.
- Return a cached result if the operation is idempotent and the protocol supports it.
- Use an idempotency key to prevent executing side effects twice.
- Permit ID reuse only after the earlier request completes and any caching window has elapsed.

Never assume TCP byte ordering guarantees a request will not be retried at the application layer. Clients can retry after reconnects or timeouts.

### Sequence numbers and replay

Protocols requiring replay protection can carry sequence numbers/nonces checked against a valid window. Simply checking `sequence > previous` may fail if out-of-order delivery is allowed; define semantics carefully. TLS protects the channel, yet does not replace business-layer idempotency or replay policies.

## 11. State machines and timeouts

Intermediate states normally carry deadlines:

| State/operation | Example deadline | On expiration |
| --- | --- | --- |
| CONNECTED awaiting HELLO | Handshake deadline | Close uninitialized session |
| AWAIT_AUTH | Auth submission deadline | Reject/close |
| AUTHENTICATING | Authentication timeout | Move to CLOSING, discard late results |
| Request IN_PROGRESS | Request deadline | Mark TIMED_OUT, best-effort cancel |
| CLOSING | Graceful close deadline | Force close channel if incomplete |

Exact durations depend on your protocol and service; this table illustrates where deadlines belong.

Timeout events should execute on the EventLoop:

~~~java
ScheduledFuture<?> timeout = ctx.executor().schedule(
    () -> {
        if (state == State.AUTHENTICATING) {
            state = State.CLOSING;
            ctx.writeAndFlush(new ProtocolError("AUTH_TIMEOUT"))
                .addListener(ChannelFutureListener.CLOSE);
        }
    },
    3, TimeUnit.SECONDS);
~~~

This is a skeleton: cancel the timer when authentication finishes and handle executor shutdown. If the backend responds after timeout, `AuthenticationSucceeded` must never revert `CLOSING` back to `ACTIVE`.

**Timeouts do not automatically cancel backend side effects.** Once auth or an RPC has been dispatched, cancellation is best-effort; late callbacks must check state/tokens before modifying session state.

## 12. Heartbeats and idle events must not arbitrarily mutate protocol state

PING/PONG verifies liveness, but the protocol must specify in which states it is permitted:

- Is PING allowed before authentication?
- Does PING reset the idle timeout?
- Does PONG carry a correlation ID or timestamp?
- Are continuous PINGs rate-limited?
- During CLOSING, are PONGs still sent?

A simple policy: accept PING only in `ACTIVE`, reply PONG, and leave state unchanged. If heartbeats are needed during handshake, add explicit rules/transitions for `CONNECTED` or `AWAIT_AUTH`.

**`IdleStateHandler`** emits **`IdleStateEvent`** when no reads/writes occur within the configured window. The state or heartbeat handler must decide whether to send a ping, mark suspect, or close. Never confuse "no bytes for an interval" with "protocol received LOGOUT."

## 13. State machine and Channel lifecycle

Netty lifecycle callbacks are also events in the state machine:

- `channelActive`: channel is active at the transport layer; can start the HELLO deadline.
- `channelInactive`: connection is no longer active; state must become terminal `CLOSED`.
- `exceptionCaught`: pipeline error; transition to `CLOSING` and apply policy.
- `handlerRemoved`: handler removed; if it owns per-channel state, clean up or transfer state cleanly.
- `closeFuture`: allows external managers to observe when the channel closes.

**`Channel.isActive()`** does not mean the session is authenticated. `CLOSED` is a protocol/lifecycle state, distinct from a TCP socket's active state.

### Cleaning up pending requests on channel close

When `channelInactive()` fires:

1. Reject new requests.
2. Clear the channel's pending registry.
3. Cancel timers.
4. Request cancellation of running backend tasks if supported by the API.
5. Release retained ByteBufs owned by the handler or map.
6. Never write responses onto a closed channel.
7. Ensure late callbacks never complete wrong requests or leak resources.

Workers holding their own retained reference must release it in `finally`; channel close must not release a reference actively used by a worker.

## 14. State handlers must be per-channel; never share state across clients

A handler holding a field:

~~~java
private State state = State.CONNECTED;
~~~

stores state for **that single handler instance**. If that instance is shared across multiple channels, client A sending HELLO can make client B appear to have passed handshake.

Therefore, stateful handlers are instantiated freshly inside `ChannelInitializer`:

~~~java
ch.pipeline().addLast("state", new ProtocolStateHandler());
~~~

Never mark that state handler **`@Sharable`**. If sharing a single handler instance is desired, store state per channel (e.g., `AttributeKey`) with thread-safe access, though per-channel instances are usually simpler.

One EventLoop can manage many channels; that does not mean channel states are shared. Each channel has its own pipeline, contexts, and session state.

## 15. TLS handshake and application state are two distinct state machines

With TLS, there are at least two state layers:

~~~text
Transport/TLS:
TCP_CONNECTED -> TLS_HANDSHAKING -> TLS_ESTABLISHED -> TLS_CLOSED

Application:
CONNECTED -> HELLO -> AWAIT_AUTH -> AUTHENTICATING -> ACTIVE -> CLOSING
~~~

Applications should process sensitive messages only after the TLS handshake and peer/certificate verification complete per security policy.

**`SslHandler.handshakeFuture()`** reports TLS handshake completion. Never treat `channelActive()` as proof TLS is ready. Inbound pipelines typically place `SslHandler` before frame and message decoders so the application sees plaintext:

~~~text
Inbound:
TCP -> SslHandler -> FrameDecoder -> MessageDecoder -> StateHandler

Outbound:
State/Business -> MessageEncoder -> SslHandler -> TCP
~~~

A TLS handshake failure is a transport/security failure, not an application `AUTH_FAILED`. Keeping both state machines separate improves logging, metrics, and error reporting.

## 16. TCP and UDP: state machines have different meanings

### TCP

A TCP connection usually maps to one per-channel state machine. TCP preserves byte order, not message boundaries; framing decoders must emit complete messages before the state handler runs.

A connection can maintain long-lived state across many requests. On `channelInactive`, session state transitions to `CLOSED` and cleans up.

### UDP

UDP lacks TCP's connection stream. Each datagram can be processed independently; if the protocol needs sessions, the application must identify peers using a session ID or peer identity:

~~~text
Datagram { sessionId, sequence, messageType, payload }
                  |
                  v
          SessionRegistry[sessionId]
                  |
          validate expiry / sequence
                  |
             state machine
~~~

Considerations:

- Avoid relying solely on `IP:port` as long-term identity if clients can switch ports or NAT mappings.
- Sessions must have expiry times and count limits.
- Sequence numbers/nonces detect replay or stale datagrams per defined semantics.
- Datagrams can be lost, duplicated, or reordered; the state machine must define which messages can be retried.
- Fragmentation/reassembly requires message IDs, fragment counts, deadlines, and memory caps.

Never blindly apply a TCP state machine to datagrams as if every datagram arrived once and in order.

## 17. Protocol errors and session close policies

Not every out-of-state message requires the same reaction. Define severity tiers:

| Error | Example | Possible policy |
| --- | --- | --- |
| Syntax/frame error | Negative length, corrupted payload | Close immediately; framing untrusted |
| Severe ordering error | REQUEST before HELLO | ERROR then close |
| Authentication failure | Invalid token | Generic error, close or limit retries |
| Unauthorized | Principal lacks permission for operation | Return business error, may keep session |
| Duplicate request | ID already pending | Reject or idempotent replay |
| Overload | In-flight/queue full | BUSY, throttle, or reject |
| Request timeout | Backend missed deadline | Return timeout if channel still active |
| Client logout | Valid LOGOUT message | Graceful close |
| Internal error | Bug or service unavailable | Safe error code, log details internally |

Never send stack traces or authentication internals to clients. Responses should carry stable error codes; internal logs hold correlation IDs and sanitized root causes.

### Transitioning monotonically to CLOSING

A safe state machine does not allow `CLOSING` to revert to `ACTIVE`. Once closing begins:

- Admit no new requests.
- Cancel/reject admission for pending work.
- Optionally send a final response if the protocol permits.
- Set a graceful close deadline.
- Finally, `channelInactive` moves state to `CLOSED`.

A late authentication-success callback must never resurrect a connection already in `CLOSING`.

## 18. Backpressure and state limits

A state machine can be logically sound yet still abused if clients generate excessive work in `ACTIVE`.

Recommended limits:

- Max in-flight requests per channel.
- Global request limit.
- Max frame and payload sizes.
- Max messages per batch and events per second.
- Bounded worker queues and explicit rejection policies.
- Deadlines for auth, requests, and closing.
- Outbound watermarks and response quotas.
- Limits on UDP sessions, fragments, and reassembly bytes.

**`Channel.isWritable()`** signals outbound pressure against write buffer watermarks, not pending backend request counts. Track `pendingRequests`, worker queue depth, queue wait times, and retained bytes separately.

Under overload, an admission handler can reject new requests before dispatch. If temporarily calling **`setAutoRead(false)`**, define a clear condition to re-enable reads; otherwise the channel can stall and the state machine will never receive messages needed to proceed.

## 19. Testing the state machine with EmbeddedChannel

State machines can be tested without real sockets. Tests should verify both forwarded and rejected messages.

The example below assumes DTOs `Hello`, `Authenticate`, `Request`, `Ping`, `Logout`, `AuthenticationSucceeded`, `ProtocolError`, and `WelcomeMessage` are defined to match the state handler in section 6.

~~~java
import io.netty.channel.embedded.EmbeddedChannel;

public final class ProtocolStateMachineCheck {

    private static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ProtocolStateHandler guard = new ProtocolStateHandler();
        EmbeddedChannel channel = new EmbeddedChannel(guard);

        try {
            // 1. CONNECTED permits only HELLO.
            channel.writeInbound(new Hello(1, "demo"));
            check(guard.state() == ProtocolStateHandler.State.AWAIT_AUTH,
                "HELLO should move to AWAIT_AUTH");
            check(channel.readInbound() instanceof Hello,
                "HELLO should be forwarded");

            // 2. AUTH accepted, though REQUEST is still forbidden.
            channel.writeInbound(new Authenticate("test-token"));
            check(guard.state() == ProtocolStateHandler.State.AUTHENTICATING,
                "AUTH should move to AUTHENTICATING");
            check(channel.readInbound() instanceof Authenticate,
                "AUTH should reach AuthenticationHandler");

            // 3. Internal user event simulating async auth success.
            channel.pipeline().fireUserEventTriggered(
                new AuthenticationSucceeded(new Principal("user-1")));
            check(guard.state() == ProtocolStateHandler.State.ACTIVE,
                "Auth success should activate session");
            check(channel.readOutbound() instanceof WelcomeMessage,
                "Server should send welcome");

            // 4. REQUEST forwarded only when ACTIVE.
            channel.writeInbound(new Request("req-1", "GET_PROFILE"));
            check(channel.readInbound() instanceof Request,
                "Active request should be forwarded");

            // 5. LOGOUT moves session to CLOSING.
            channel.writeInbound(new Logout());
            check(guard.state() == ProtocolStateHandler.State.CLOSING,
                "LOGOUT should move to CLOSING");
            check(channel.readInbound() instanceof Logout,
                "LOGOUT should reach business handler");

            // 6. Subsequent messages must not be dispatched.
            channel.writeInbound(new Ping());
            check(channel.readInbound() == null,
                "PING after LOGOUT must not reach downstream");
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

DTO constructors here are illustrative and should match your project's classes. Testing the state guard independently of encoders lets `WelcomeMessage` be read directly as an outbound object.

### Testing wrong message order

Create a fresh `EmbeddedChannel` containing only the state guard and send `Request` before `Hello`:

- `Request` must not be forwarded to the inbound queue.
- Handler moves to `CLOSING` and emits `ProtocolError`.
- Close listener closes the channel.
- No business side effect is invoked.

Write dedicated tests for repeated AUTH, requests during `AUTHENTICATING`, stale auth callbacks after timeout, requests after `LOGOUT`, and `channelInactive` with pending work.

### Testing per-channel isolation

Create two `EmbeddedChannel` instances with two separate `ProtocolStateHandler` instances:

- Channel A receives `HELLO` and moves to `AWAIT_AUTH`.
- Channel B remains in `CONNECTED`.
- A transition on A must never alter B's state.

This catches bugs caused by sharing handler instances or static state across connections.

## 20. Integration testing and operational observability

`EmbeddedChannel` suits state transition logic, but cannot simulate full TCP behavior, TLS, worker concurrency, or network pressure.

Real-socket integration tests should cover:

1. Client connects without sending HELLO; server closes when handshake deadline expires.
2. Client sends REQUEST before HELLO; server rejects.
3. Valid HELLO version, successful AUTH, valid REQUEST.
4. Failed or timed-out AUTH; no REQUEST allowed afterward.
5. Client sends multiple requests with different IDs and backend finishes out of order.
6. Client sends duplicate request IDs or retries after reconnect.
7. Client sends LOGOUT while a request is pending.
8. Client disconnects while backend is working; late callback writes nothing.
9. Malformed length/schema frames verifying close policy.
10. Heavy load with full worker queues, high in-flight counts, and unwritable channels.

Useful metrics:

| Metric | Question answered |
| --- | --- |
| Channels by state | Are sessions getting stuck in AUTHENTICATING? |
| Transitions by type | Which state rules do clients violate most? |
| Invalid message count/code | Protocol errors or client version mismatches? |
| Authentication latency/failure | Is the auth backend slow or failing? |
| Pending requests per channel | Are clients flooding requests? |
| Request timeouts/cancellations | Are backends or networks slow? |
| Duplicate request IDs | Client retries or protocol bugs? |
| EventLoop lag | Are handlers blocking or CPU-heavy? |
| Outbound writable ratio | Is the server experiencing write backpressure? |
| Session cleanup count | Do closed channels clean up state properly? |

Never record tokens, passwords, or private payloads in metric labels or logs. Use bounded error code enums and controlled correlation IDs.

## 21. Common mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Checking only whether a message decodes | Valid-schema requests run out of order | State validation before business handlers |
| Using one `authenticated` boolean for all states | Cannot represent pending auth, closing, or reauth | Enum/state machine with explicit transitions |
| Moving to ACTIVE before auth completes | Unauthenticated requests slip through | `AUTHENTICATING` first, then `ACTIVE` |
| Mutating state directly from worker threads | Races among timeout, close, and auth callbacks | Dispatch events back to channel EventLoop |
| Sharing one state handler across all channels | One client mutates another's state | Per-channel handler instances |
| Allowing REQUEST before HELLO because payload is valid | Violates protocol sequence | Enforce state and transition checks |
| Unbounded pending requests | Unbounded memory/worker queue growth | Admission control, quotas, and deadlines |
| Ignoring late auth callbacks | Resurrects closed or timed-out sessions | Check token/state on EventLoop |
| Relying on TCP ordering for response ordering | Backends finish out of order | Correlation IDs or bounded reorder buffer |
| Treating TLS established as user authenticated | Confuses channel auth with app auth | Separate TLS state and application state |
| Applying TCP connection state to UDP datagrams | False delivery/order assumptions | Session registry with expiry and sequences |
| Closing channel without cleaning pending map/timers | Leaks state and retained buffers | Clean up in `channelInactive`/close |
| Sending exception details to clients | Leaks internals and sensitive data | Stable error codes, internal logs |
| Relying solely on `setAutoRead(false)` for overload | Already-received requests remain; risk of read stall | Cap in-flight/queues and resume reads cleanly |
| Accepting new requests after LOGOUT | Side effects after session ends | Treat `CLOSING` as terminal for admission |

## 22. Practice exercise

**Scenario:** A Netty server uses TCP and TLS. After the TLS handshake, the client must send HELLO version 2, then AUTH. Once authenticated, the client may send multiple concurrent REQUESTs. The client can CANCEL requests or LOGOUT while a request is running.

1. **Once the TLS handshake finishes, is the connection ACTIVE?** No. TLS secures transport; the application protocol still requires HELLO and AUTH.
2. **Where should REQUEST before HELLO be handled?** The state handler after the decoder and before business handlers must reject it.
3. **While AUTH awaits the backend, the client sends REQUEST—what happens?** Under strict policy, reject/drop and optionally close; never dispatch business logic before ACTIVE.
4. **Where should concurrent REQUEST state be stored?** A request-ID map inside the per-channel session, with bounds and timeouts.
5. **How should two out-of-order responses be handled?** Use correlation IDs if the protocol allows out-of-order replies; otherwise use a bounded reorder buffer.
6. **Does CANCEL guarantee the backend stops?** No. Cancellation is best-effort; backend tasks and ByteBuf ownership must clean up via their own contract.
7. **Does LOGOUT during pending requests automatically roll them back?** No. Define a drain/cancel/deadline policy; committed side effects do not auto-rollback.
8. **What if an AUTH-success callback arrives after CLOSING?** Ignore the event based on state/token; never transition back to ACTIVE.
9. **What happens if a stateful `ProtocolStateHandler` is annotated `@Sharable`?** Multiple clients share the same state; instantiate per-channel handlers or store synchronized per-channel state.
10. **Is `EmbeddedChannel` enough to prove production TLS and TCP fragmentation behavior?** No. Real socket integration tests and TLS tests are required.
11. **If a client sends 100,000 requests in ACTIVE, does the state machine protect resources by itself?** No. You still need in-flight caps, bounded worker queues, frame limits, and backpressure.
12. **Is a schema-valid message from an unauthorized principal a state error?** No. That is an authorization/business error, separate from state validation.

### State machine design checklist

- [ ] Separate connection states from per-request states.
- [ ] Define allowed messages/events for each state.
- [ ] Give every transition explicit preconditions, actions, and next state.
- [ ] Validate syntax/schema before state; authorize after establishing principal.
- [ ] Transition to the target state only after async operations genuinely succeed.
- [ ] Confine state mutations to the same EventLoop or a provably safe synchronization model.
- [ ] Create separate stateful handler instances per channel.
- [ ] Use tokens/correlation IDs so stale callbacks cannot complete newer requests.
- [ ] Set deadlines for handshake, auth, requests, and graceful close.
- [ ] Clean up pending requests, timers, and ByteBufs on `channelInactive`.
- [ ] Enforce in-flight limits, queue caps, frame limits, and backpressure.
- [ ] Keep TLS handshake separate from application authentication.
- [ ] Define TCP and UDP semantics separately.
- [ ] Test valid/invalid ordering, timeouts, cancellation, duplicates, close, and multi-channel isolation.
- [ ] Run real socket/TLS integration tests beyond `EmbeddedChannel`.

**Key takeaway:** A state machine gives your protocol **explicit ordering and valid-timing guarantees**. The decoder determines whether a message is well-formatted; the state handler determines whether it is permitted right now; authorization determines whether the principal has permission. Keep state per-channel on the EventLoop, transition only after preconditions succeed, and clean up every request on timeout or close so your Netty server never misprocesses messages, leaks resources, or blocks I/O.
