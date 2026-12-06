# Monitoring Reconnects, Resumes, Leases, and Session Setup Errors

An RSocket connection is more than just open or closed. Throughout its lifecycle, client and server can negotiate session parameters, exchange KEEPALIVE frames, grant and consume leases, lose transport and attempt to resume, or establish a brand-new session. If operations teams only track open sockets, it is difficult to determine why clients keep reconnecting, why requests are blocked before reaching handlers, or why a session cannot recover after a network glitch.

Three layers must be observed separately: **transport**, **RSocket connection/session**, and **interaction/stream**. TCP or WebSocket may fail before RSocket starts; SETUP may be rejected by the server after transport opens; a single stream may fail while the connection remains healthy. Reconnect, RESUME, LEASE, and SETUP events therefore require dedicated metrics, logs, and traces.

This lesson explains how to distinguish reconnects from RSocket resumption, understand the roles of KEEPALIVE and LEASE, interpret session-setup ERROR codes, design telemetry, and test failure scenarios. The material applies to Java, Spring Boot, and realtime applications running over TCP or WebSocket.

After this lesson, you will be able to:

- Distinguish transport reconnects, creating a new RSocket session, and resuming an old session via RESUME.
- Explain the conditions required for RSocket resumption to succeed and cases requiring fallback.
- Interpret RESUME, RESUME_OK, and REJECTED_RESUME.
- Track LEASE, TTL, and granted request budgets.
- Distinguish lease-based admission control from REQUEST_N backpressure.
- Classify TCP, TLS, WebSocket, SETUP, and per-stream errors.
- Monitor INVALID_SETUP, UNSUPPORTED_SETUP, REJECTED_SETUP, CONNECTION_ERROR, and CONNECTION_CLOSE codes.
- Design metrics, logs, traces, and alerts for connection lifecycles.
- Test reconnect storms, resume rejections, lease exhaustion, and setup failures.

## 1. Layered Observation of a Connection

An RSocket interaction passes through several stages. Transport can connect successfully while SETUP is not yet accepted; a connection can be stable while an individual stream still errors.

~~~mermaid
flowchart TD
    A[Client starts connection] --> B[Transport connect]
    B -->|TCP / TLS / WebSocket error| X[Transport failure telemetry]
    B -->|Connected| C[Send SETUP]
    C -->|ERROR on stream 0| Y[Setup failure telemetry]
    C -->|Accepted| D[RSocket session active]
    D --> E[KEEPALIVE and optional LEASE]
    E --> F[Interactions and streams]
    F -->|Stream ERROR| Z[Stream failure telemetry]
    D -->|Transport lost| G[Reconnect decision]
    G --> H{Resume supported and state retained?}
    H -->|Yes| I[Send RESUME]
    I -->|RESUME_OK| D
    I -->|REJECTED_RESUME| J[New session / application recovery]
    H -->|No| J
    J --> C
~~~

Separate at least the following concepts:

| Concept | Meaning | Observation Scope |
|---|---|---|
| Transport connection | Open TCP or WebSocket | Socket, TLS, handshake, close |
| RSocket SETUP | Peers agree on initial parameters | Connection-level protocol |
| RSocket session | Protocol context tied to a connection, optionally supporting resume | Session/resume state |
| Interaction | Request-response, FNF, stream, or channel | Stream ID and route |
| Lease | Permission to send a number of requests within a duration | Per-peer admission control |
| Application workflow | Business work that may span multiple sessions | Request ID, cursor, idempotency |

Do not lump all errors into a single metric named connection_error. If a WebSocket handshake fails, RSocket SETUP never ran. If SETUP is rejected, TCP may have worked fine. If a stream receives APPLICATION_ERROR, the connection can still serve other streams.

## 2. Distinguishing Reconnect, RESUME, and Application Retry

Three actions are frequently grouped under "reconnect" despite having distinct semantics.

| Mechanism | What Happens | Previous Interaction State |
|---|---|---|
| Transport reconnect | Reopens TCP/WebSocket | Does not restore sessions or streams |
| RSocket RESUME | Uses a token and frame positions to continue an old session | Can continue if both sides retain sufficient state |
| Application retry/recovery | Creates new interactions via business logic | Requires request ID, cursor, or idempotency to avoid duplicates |

### Transport Reconnect

The client opens a new transport connection after the old socket closes or times out. If the client sends a new SETUP, it is establishing a new RSocket connection/session. Old interactions do not automatically revive merely because a new transport opened.

The application must decide how to recover:

- Request-response: re-invoke using an idempotency key or query the outcome by request ID.
- Request-stream: open a new stream from a saved cursor or sequence number.
- Request-channel: establish a new channel and restore application state per a dedicated protocol.
- Fire-and-forget: if processing confirmation is required, use an application-layer ACK or lookup/deduplication mechanism.

### RSocket RESUME

RESUME is an optional protocol capability to restore operations over a new transport while preserving session state. By default, do not assume a peer supports resume unless explicitly configured and confirmed. The client uses the resume identification token from the initial SETUP and the frame positions received/retained. The server accepts only if it recognizes the session and still holds enough frames/state to continue.

~~~mermaid
sequenceDiagram
    participant C as RSocket requester
    participant S as RSocket responder
    C->>S: SETUP (resume enabled, token)
    S-->>C: Session active
    C->>S: REQUEST / PAYLOAD frames
    Note over C,S: Transport connection lost
    C->>S: New TCP/WebSocket connection
    C->>S: RESUME (token, positions)
    alt Session state sufficient
        S-->>C: RESUME_OK
        Note over C,S: Continue frame sequence and stream state
    else Cannot recover
        S-->>C: ERROR[REJECTED_RESUME]
        Note over C,S: Client switches to application recovery
    end
~~~

Resumption is not guaranteed to always succeed. It is designed for temporary disconnects while both sides still hold the required state. If the server restarts and loses resume state, the token expires, the buffer no longer contains frames needing replay, or the peer does not support resume, the client cannot restore the old session.

### Application Retry/Recovery

When RESUME is unsupported or rejected, the application can open a new session and perform business recovery. This is a separate workflow:

- Use a stable request ID for commands.
- Use an idempotency key for operations with side effects.
- Use a cursor/sequence for event streams.
- Query state if a prior timeout outcome is uncertain.
- Do not automatically re-send a write command with a new ID.

Do not record an application retry as a successful RESUME. The two events require separate metrics and logs.

## 3. KEEPALIVE and Detecting Lost Connections

SETUP carries KEEPALIVE parameters: the interval at which the requester expects to send KEEPALIVE frames and the maximum time it waits for a response before treating the peer as dead. KEEPALIVE detects dead connections when no business traffic is flowing.

A connection can drop without an explicit FIN/RST, such as when a mobile device switches networks, a NAT mapping expires, or a proxy closes a tunnel. KEEPALIVE detects that condition after a bounded delay.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: KEEPALIVE (periodic)
    S-->>C: KEEPALIVE response
    C->>S: KEEPALIVE (next interval)
    Note over C,S: Response does not arrive within max lifetime
    C->>C: Mark transport/session unavailable
    C->>S: Reconnect or RESUME
~~~

Distinguish among:

- KEEPALIVE, which is an RSocket protocol frame.
- TCP keepalive, which operates at the TCP layer with separate settings.
- WebSocket ping/pong, which are WebSocket control frames.
- Reverse proxy or NAT timeouts, which can close connections independently of the mechanisms above.

Do not set the KEEPALIVE interval longer than a proxy's idle timeout if connections must remain open through that proxy. Nor should it be arbitrarily tiny: thousands of clients could generate excessive probe frames and simultaneous reconnects on flaky networks.

Track:

- KEEPALIVE frames sent and received.
- Number of times max lifetime was exceeded.
- Elapsed time from the last KEEPALIVE to dead-connection detection.
- Close reason from the transport/proxy when available.
- Reconnect rate following KEEPALIVE timeouts.

Protocol KEEPALIVE does not prove the business service is healthy. A process can answer KEEPALIVE while its database or business dependency is down. Separate health checks and business telemetry are required.

## 4. How RSocket RESUME Works

Resumption must be enabled and supported on both sides. In SETUP, the requester sets the resume-enable flag and sends a resume identification token. When transport is lost, the client creates a new transport and sends RESUME instead of SETUP.

RESUME carries the session identifier along with frame positions in both directions. The protocol tracks positions of REQUEST, CANCEL, ERROR, and PAYLOAD frames; RESUME/RESUME_OK use these positions so both sides determine what to continue or replay.

Main steps:

1. Client and server establish the initial session with resume enabled.
2. Both sides maintain resume state and required frames.
3. The old transport is lost.
4. Client opens a new transport.
5. Client sends RESUME with the initial SETUP token and frame positions.
6. Server locates the session and checks whether sufficient data remains to resume.
7. If accepted, the server sends RESUME_OK.
8. Both sides continue from the agreed frame positions.

### Conditions for Successful Resume

- Both requester and responder support resumption.
- The resume token is valid and maps to an existing session.
- The server retains session state long enough for the client to attempt resume.
- Required frames still reside in the buffer/resume store.
- The client's reported frame positions align with the data range the server still holds.
- The new transport connects to the peer holding the session state or where state is shared/restored.

If a client connects to a different instance that lacks the resume state, RESUME may be rejected. Sticky routing or shared resume state can help, but must be explicitly implemented.

### REJECTED_RESUME and Fallback

Upon receiving ERROR[REJECTED_RESUME], the client must not keep retrying RESUME for that session. The application must terminate the resume path and decide whether to establish a new session.

A safe fallback procedure:

1. Record the resume rejection with a sanitized reason.
2. Mark the old session as unrecoverable.
3. Create a new connection using SETUP if policy allows.
4. Restore subscriptions via cursor/sequence.
5. Retry commands only with a stable idempotency key or query state first.
6. Emit a dedicated metric for application recovery after resume failure.

### Lease After Resume

Leases are not implicitly inherited across a session resume. After successful resumption, LEASE semantics must be restarted on the new connection with a LEASE frame from the responder. Clients must therefore watch for a lease grant after resume rather than assuming old request quotas remain valid.

## 5. Observing Resume Tokens and Resume Buffers

The resume identification token is used to look up sessions. Do not write raw tokens to logs, traces, or metric labels. If events must be correlated, use a hashed session reference or an internal identifier that cannot be used to resume.

Signals to track:

| Signal | Meaning |
|---|---|
| resume enabled | SETUP requested resumption |
| resume attempts | Number of times the client initiated RESUME |
| resume accepted | Server sent RESUME_OK |
| resume rejected | Server rejected the session |
| resume latency | Time from RESUME initiation to outcome |
| reconnect downtime | Duration of interaction/session interruption |
| replayed frames/bytes | Volume of replayed frames if exposed by the implementation |
| resume buffer usage | Amount of retained frame data |
| resume state expired | Sessions whose recovery window expired |

Not every implementation exposes full buffer positions or replayed byte counts. When no official API/metric exists, you can instrument at the transport/interceptor layer or measure only resume attempts, latency, and outcomes. Do not infer replayed frame counts from business request counts.

### Structured Log Example

~~~json
{
  "event": "rsocket.resume.completed",
  "service": "order-service",
  "remoteService": "inventory-service",
  "transport": "tcp",
  "outcome": "accepted",
  "durationMs": 42,
  "sessionRef": "sha256:8b6d...",
  "resumeBufferBytes": 16384
}
~~~

sessionRef in the example is a hashed observation identifier, not the resume token. Do not log payloads, authentication metadata, or original tokens.

## 6. What Is LEASE?

LEASE is RSocket's admission control mechanism. A responder grants a peer a number of requests permitted to be initiated within a time-to-live (TTL). The LEASE frame carries the TTL and granted request count. Once the peer exhausts its quota or the TTL expires, it must wait for a new lease before sending additional requests if SETUP negotiated honoring leases.

LEASE is not:

- A limit on response items within a request-stream.
- A replacement for Reactive Streams REQUEST_N backpressure.
- An automatic semaphore protecting all internal resources.
- Proof that a request was processed successfully.
- An automatic queue holding requests until a new lease arrives.

~~~mermaid
sequenceDiagram
    participant R as Requester
    participant S as Responder
    R->>S: SETUP (L flag: will honor lease)
    S-->>R: LEASE (TTL, request count)
    R->>S: REQUEST_RESPONSE
    R->>S: REQUEST_STREAM
    Note over R: Request budget decreases
    Note over R: Budget exhausted or TTL expires
    R->>R: Stop sending new requests
    S-->>R: LEASE (new TTL, request count)
    R->>S: Next request
~~~

The L flag in SETUP indicates that the requester will honor leases. If set, the requester must wait for a LEASE before sending requests. If unset, the requester can send requests immediately without being constrained by peer leases under this mechanism.

Either side can act as requester or responder depending on interaction direction; a lease applies to the direction in which the peer is granted permission to send requests. Do not confuse the direction of lease grants with the direction of response payloads.

## 7. Tracking Lease Grants, TTL, and Request Budgets

A lease carries two key operational pieces of information:

- TTL: how long the lease remains valid.
- Request count: how many new requests are permitted during that window.

When observing, record:

- Number of LEASE frames received/sent.
- Granted TTL (distribution or histogram).
- Granted request count.
- Requests consumed under the lease.
- Remaining requests if exposed by the implementation.
- Number of quota exhaustion events.
- Wait time for a new lease.
- Requests rejected or queued at the application layer due to lacking a lease.

Request count is a budget for initiating new interaction requests, not for PAYLOAD frames. A request-stream consumes one request unit upon initiation, even though it may subsequently emit many response items according to demand.

### When a Lease Expires

If the TTL expires or the request budget is exhausted, the requester must not initiate further requests until the next valid lease arrives. The protocol does not dictate whether the application should queue, reject, or drop pending work—that is the application's responsibility.

A client may choose to:

- Queue commands in a bounded queue.
- Return an overload/retry-after error to the caller.
- Drop telemetry that is safe to lose.
- Slow down the producer or reject new work.
- Route requests to another peer with an active lease, if business logic and routing allow.

Do not hold an unbounded queue when leases stop being renewed. Queues must have bounds, deadlines, and metrics to prevent admission control from turning into memory exhaustion.

### Leases After Reconnect/Resume

After creating a new session, leases are renegotiated via SETUP. After RESUME, lease semantics must likewise be restarted with a new LEASE frame. Clients must reset admission state to "no quota" until a new grant arrives if they honor leases.

## 8. Distinguishing LEASE from REQUEST_N and Backpressure

Both mechanisms regulate flow, but in opposite directions and at different levels.

| Mechanism | What Does It Regulate? | Direction of Effect |
|---|---|---|
| LEASE | Number of new interaction requests permitted within TTL | Responder grants permission to requester |
| REQUEST_N | Number of response items a requester is ready to receive on a stream | Subscriber/requester controls demand |
| Application queue | Work waiting before sending a request | Application logic |
| Connection limit | Number of transport connections/sessions | Infrastructure or client pool |

For example, a client holds a lease of 20 requests for 5 seconds. The client opens a request-stream, then requests 100 response items using REQUEST_N. The lease consumes one request to initiate the stream; REQUEST_N controls how many items the server may emit next according to demand.

Do not increase the request budget simply because a subscriber requested more response items. Conversely, receiving a larger lease does not automatically increase subscriber demand.

## 9. SETUP as the Protocol Session Boundary

Once transport connects, the client sends a SETUP frame on Stream ID 0. SETUP carries protocol parameters and connection capabilities such as:

- Protocol major/minor version.
- KEEPALIVE interval and max lifetime.
- Resume enable flag and resume token if used.
- Lease flag if the requester will honor leases.
- Data MIME type.
- Metadata MIME type.
- Implementation/application setup payload.

The server accepts or rejects SETUP. If rejected, the server sends a connection-level ERROR (Stream ID 0) and closes the connection. Distinguish codes by phase:

| Phase | Error Code | Meaning |
|---|---|---|
| SETUP | INVALID_SETUP | SETUP is invalid |
| SETUP | UNSUPPORTED_SETUP | One or more SETUP parameters are unsupported |
| SETUP | REJECTED_SETUP | Server rejected setup per policy |
| RESUME | REJECTED_RESUME | Cannot accept restoring the old session |
| Connection lifecycle | CONNECTION_ERROR | Connection is terminated; peer may close immediately |
| Connection lifecycle | CONNECTION_CLOSE | Connection will close once active streams finish per protocol |

SETUP errors differ from interaction errors. An ERROR with Stream ID 0 pertains to the connection, including session setup. An ERROR with Stream ID greater than 0 pertains to a specific stream.

### Common Causes of SETUP Failure

- Client and server have incompatible protocol versions.
- Data or metadata MIME type is unsupported.
- Server rejects the setup payload or required metadata.
- Client requests resume, but the server does not support it.
- Security or admission policy rejects the connection.
- Server is draining or no longer accepting new sessions.

Log the error code and a sanitized reason from the ERROR frame, without writing internal details or credentials to logs.

## 10. Distinguishing Transport Errors from SETUP Errors

A connection can fail before RSocket sends SETUP. Those errors are not RSocket ERROR frames.

| Layer | Example Errors | Observable Signals |
|---|---|---|
| DNS | Hostname cannot be resolved | UnknownHostException, DNS failure |
| TCP | Connection refused, reset, timeout | ConnectException, SocketException |
| TLS | Invalid certificate, handshake failure | SSLHandshakeException |
| HTTP/WebSocket | Upgrade rejected, wrong path, invalid Origin | HTTP status/handshake exception |
| RSocket SETUP | Invalid/unsupported/rejected setup | ERROR stream ID 0 |
| RSocket RESUME | Session cannot be restored | ERROR[REJECTED_RESUME] |
| Interaction | Route, validation, or business error | ERROR stream ID > 0 or application onError |

Logging only "RSocket connection failed" leaves operators unsure whether to check DNS, firewalls, certificates, reverse proxies, MIME types, or protocol settings. Classify errors right at the boundary where they occur.

## 11. Distinguishing Connection-Level ERROR from Stream-Level ERROR

RSocket uses ERROR frames for both connections and interactions. Stream ID determines the scope:

- Stream ID = 0: connection or setup/resume error.
- Stream ID > 0: error for a single interaction.

Selected stream-level codes:

| Code | Meaning |
|---|---|
| APPLICATION_ERROR | Application logic emitted Reactive Streams onError |
| REJECTED | Responder rejected the request and guarantees it was not processed |
| CANCELED | Responder cancelled the request; processing may have started, so side effects are not guaranteed to be zero |
| INVALID | Request is invalid |

The distinction between REJECTED and CANCELED matters when retrying commands. REJECTED guarantees the responder has not processed the request; CANCELED does not. On timeout or CANCELED, treat the business outcome as indeterminate unless idempotency or a status lookup is in place.

Do not mark the entire connection unhealthy just because one stream hit APPLICATION_ERROR due to invalid input. Conversely, a connection-level CONNECTION_ERROR must be recorded at the session layer and may impact multiple streams.

## 12. Metric Set for Connection Lifecycle

Design metrics by outcome, transport, and event type. Names below are suggestions and can be adapted to your system's conventions.

| Metric | Type | Purpose |
|---|---|---|
| rsocket.connection.attempts | Counter | Transport connect attempts initiated |
| rsocket.connection.established | Counter | Transport connections opened successfully |
| rsocket.connection.closed | Counter | Closed connections |
| rsocket.setup.duration | Timer | Duration from connect to SETUP accepted |
| rsocket.setup.failures | Counter | Rejected or failed SETUP |
| rsocket.reconnect.attempts | Counter | Reconnect attempts |
| rsocket.reconnect.success | Counter | Successful reconnects |
| rsocket.resume.attempts | Counter | RESUME frames/operations initiated |
| rsocket.resume.success | Counter | RESUME_OK received |
| rsocket.resume.rejected | Counter | Rejected RESUME attempts |
| rsocket.resume.duration | Timer | Time to complete resume |
| rsocket.resume.buffer.bytes | Gauge | Resume buffer usage if available |
| rsocket.lease.received | Counter | LEASE frames received |
| rsocket.lease.ttl | Distribution summary/histogram | Granted TTL |
| rsocket.lease.request_budget | Distribution summary/histogram | Granted request count |
| rsocket.lease.exhausted | Counter | Budget exhaustion occurrences |
| rsocket.setup.error | Counter | SETUP errors by code |
| rsocket.connection.error | Counter | Connection-level errors |
| rsocket.stream.error | Counter | Stream-level errors |

### Recommended Tags

Bounded-cardinality tags:

- service
- peer/service name
- transport: tcp or websocket
- outcome: success, timeout, rejected, error
- error_code
- interaction_type
- zone/region
- protocol_version

Do not use high-cardinality values as metric tags:

- session token.
- resume token.
- unique requestId.
- streamId.
- arbitrary userId or tenantId.
- remote ephemeral port.

These values belong in access-controlled logs or traces. Overly high-cardinality metric labels inflate memory and query costs in the metrics system.

## 13. Structured Logs for Reconnect and SETUP

Each lifecycle event should have a stable event name, outcome, and enough context to link steps together.

Reconnect example:

~~~json
{
  "event": "rsocket.reconnect.started",
  "service": "order-service",
  "peer": "inventory-service",
  "transport": "tcp",
  "attempt": 3,
  "reason": "keepalive_timeout",
  "backoffMs": 800
}
~~~

Rejected SETUP example:

~~~json
{
  "event": "rsocket.setup.failed",
  "service": "order-service",
  "peer": "inventory-service",
  "transport": "tcp",
  "errorCode": "UNSUPPORTED_SETUP",
  "protocolVersion": "1.0",
  "dataMimeType": "application/json",
  "metadataMimeType": "message/x.rsocket.composite-metadata.v0"
}
~~~

Exhausted lease example:

~~~json
{
  "event": "rsocket.lease.exhausted",
  "service": "order-service",
  "peer": "inventory-service",
  "remainingRequests": 0,
  "leaseTtlRemainingMs": 120
}
~~~

These examples illustrate log fields; log remainingRequests or TTL only if the implementation actually exposes them. Do not manually infer remaining quota by counting requests when multiple producers exist or requests are cancelled mid-flight.

### Do Not Log Secrets

- Do not log resume tokens.
- Do not log authentication tokens or passwords.
- Do not log raw metadata if it contains tenant credentials or PII.
- Do not log stack traces into metric labels.
- Sanitize error data received from peers before logging, as its contents may be untrusted.

Use a hashed session reference when linking events from the same session. Keep the secret hashing key secure and never turn a session reference into a reusable token.

## 14. Tracing Across Connections and Interactions

Connections are long-lived, whereas interactions are short or long-running streams. Do not create one giant span lasting days for an entire connection with every request attached as a child span.

Observe across layers:

- Short event/span for transport connect.
- Event/span for SETUP negotiation.
- Event/span for each reconnect attempt.
- Event/span for each RESUME attempt and outcome.
- Span for request-response or request-FNF.
- Lifecycle span for request-stream/channel under an appropriate policy; for long streams, use events or links to avoid keeping spans open too long.
- Propagate trace context via metadata using your chosen tracing standard.

Trace example:

~~~text
order.create
  ├─ rsocket.connect
  ├─ rsocket.setup
  ├─ inventory.reserve
  ├─ rsocket.transport_lost
  ├─ rsocket.resume
  └─ inventory.reserve.response
~~~

If RESUME restores a stream, link the resume event to the prior trace/request context when supported by the implementation. If application recovery initiates a new interaction, use a span link to the old trace rather than pretending it is the same request execution.

Do not pass trace context in an unstandardized custom format across services. Use W3C Trace Context or your chosen tracing convention and test the extractor/propagator on both sides.

## 15. Example: Instrumenting Connect and SETUP in Spring

RSocketRequester connects asynchronously. You can measure connect/SETUP time where the requester is built using Reactor hooks and Micrometer. The example below measures only the connect operation result; it does not automatically measure individual RESUME or LEASE frames.

~~~java
@Component
public class ObservedRSocketConnector {

    private final RSocketStrategies strategies;
    private final MeterRegistry registry;

    public ObservedRSocketConnector(
            RSocketStrategies strategies,
            MeterRegistry registry) {
        this.strategies = strategies;
        this.registry = registry;
    }

    public Mono<RSocketRequester> connectTcp(
            String host,
            int port) {

        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(registry);

            return RSocketRequester.builder()
                .rsocketStrategies(strategies)
                .connectTcp(host, port)
                .doOnSuccess(requester -> {
                    sample.stop(
                        Timer.builder("rsocket.setup.duration")
                            .tag("transport", "tcp")
                            .tag("outcome", "success")
                            .register(registry)
                    );

                    registry.counter(
                        "rsocket.setup.success",
                        "transport", "tcp"
                    ).increment();
                })
                .doOnError(error -> {
                    sample.stop(
                        Timer.builder("rsocket.setup.duration")
                            .tag("transport", "tcp")
                            .tag("outcome", "error")
                            .register(registry)
                    );

                    registry.counter(
                        "rsocket.setup.failures",
                        "transport", "tcp",
                        "error_type", classify(error)
                    ).increment();
                });
        });
    }

    private String classify(Throwable error) {
        // Map exception classes to a small, stable set of categories.
        return "connect_or_setup";
    }
}
~~~

Metric names and exception classifications should be adapted to your implementation. connectTcp can fail at the transport level or during protocol setup; if you need an exact split, instrument transport connect and RSocket setup at the connector/transport layer where sufficient context is available.

Do not add infinite retries to the connect method. Reconnect policies require backoff, jitter, deadlines, attempt limits, and coordination with the connection pool lifecycle.

## 16. Monitoring LEASE and RESUME at the Protocol Layer

RSocketRequester is an application-level abstraction. It does not necessarily expose every frame detail operators want to observe. If exact metrics are needed for LEASE, RESUME, RESUME_OK, or ERROR frames, you may need instrumentation at RSocketConnector, interceptors, the transport, or the underlying protocol implementation.

When instrumenting at a lower layer:

- Count frames by type and outcome.
- Read error code and stream ID to separate connection from stream errors.
- Measure LEASE TTL and request counts.
- Do not log tokens or sensitive payloads.
- Avoid slowing down the event loop with synchronous logging.
- Do not parse frames twice if the implementation already provides official hooks.
- Pin library versions and test interceptors during upgrades.

If the implementation does not expose resume buffer size or replayed frame counts, do not fabricate fake metrics. Document that the metric is unavailable and observe resume outcomes, latency, and downtime at the session level.

## 17. Alerts and Operational Thresholds

Alerts should reflect user impact and recovery health rather than a single isolated event.

| Alert | Signal | What to Check |
|---|---|---|
| Setup failure spike | SETUP error rate rises | Protocol/MIME version, auth policy, rollout |
| Reconnect storm | Reconnect rate spikes sharply | Network, proxy timeout, deploy, keepalive |
| Resume rejection spike | REJECTED_RESUME rises | Server restart, session affinity, buffer/lifetime |
| Resume latency high | RESUME takes too long | Transport, replay volume, server load |
| Lease starvation | Requests frequently wait for leases | Lease TTL/quota, server admission, traffic burst |
| Lease not renewed | No new grant received before expiry | Responder, connection state, implementation |
| Connection churn | Open/close rates rise continuously | Pool lifecycle, health flapping, idle timeout |
| Stream error spike | APPLICATION_ERROR/INVALID rises | Route, schema, business validation |
| Setup latency high | Connect succeeds but setup is slow | Server initialization, TLS/proxy, setup handler |

Base alerts on rates and time windows against a service/transport baseline. For example, one resume rejection per day may be normal; a sharp spike in rejection rate after a rollout may indicate new servers do not share resume state.

## 18. Diagnostic Matrix

| Symptom | Likely Layer | Evidence to Gather |
|---|---|---|
| Cannot open socket | DNS/TCP | Resolution, connect timeout/refused |
| TLS handshake fails | TLS | Certificate chain, hostname, truststore |
| WebSocket fails to upgrade | HTTP/WebSocket | Status code, path, Origin, proxy logs |
| SETUP fails with INVALID_SETUP | RSocket setup | Protocol version, frame parameters |
| SETUP fails with UNSUPPORTED_SETUP | RSocket setup | MIME types, extensions, capabilities |
| SETUP fails with REJECTED_SETUP | Server policy | Setup payload, authentication/admission reason |
| RESUME fails with REJECTED_RESUME | Session recovery | Token lookup, session TTL, retained positions |
| Reconnect succeeds but stream does not resume | Application recovery | Was a new SETUP used instead of RESUME? Was cursor saved? |
| Requests blocked despite healthy connection | Lease | L flag, lease TTL, request budget |
| One stream errors while connection stays open | Stream | Stream ID, route, APPLICATION_ERROR/INVALID |
| Many clients reconnect simultaneously | Network/timeout | Proxy idle timeout, keepalive, backoff/jitter |

Attribute an error to a layer only with evidence. For instance, ECONNRESET is a transport error; UNSUPPORTED_SETUP is a protocol negotiation error; APPLICATION_ERROR is an interaction error. Do not collapse everything into a single "server unavailable" code.

## 19. Testing Reconnect, Resume, and Lease

Testing only the happy path is insufficient to prove lifecycles are properly observed. Simulate transport loss, lost resume state, expired leases, and setup rejections.

| Scenario | Expected Outcome to Verify |
|---|---|
| Temporary TCP/WebSocket loss, state intact | Client reconnects and receives RESUME_OK |
| Server does not support resume | Resume SETUP is rejected per protocol |
| Resume token no longer valid | REJECTED_RESUME, client stops attempting to resume that session |
| Resume buffer lacks needed frames | Resume is rejected or falls back per implementation |
| Server restart loses session state | Client opens new session and runs application recovery |
| Lease flag enabled | Client waits for LEASE before first request |
| Request budget exhausted | Client stops sending new requests until next lease |
| TTL expired | Expired lease is no longer used |
| Resume succeeds | Client awaits a new lease if lease semantics are active |
| Unsupported MIME type | SETUP fails with appropriate error |
| One stream hits APPLICATION_ERROR | Connection continues serving other streams |
| Proxy idle timeout | Keepalive/timeout telemetry points to the layer closing the connection |
| Many clients reconnect at once | Backoff/jitter prevents a reconnect storm |

### Testing Application Reconnect After Resume Rejection

Send a request with an idempotency key, let the server commit, then drop the response or make the session unresumable. The client receives REJECTED_RESUME or a timeout, opens a new session, and either queries status or resends with the same idempotency key. Verify the server executes side effects only once.

### Testing Lease Exhaustion

Use a test peer with a small lease request count. Send the exact number of granted interactions, verify the client stops sending new requests, waits for the next LEASE, and then resumes. Verify that any application-layer queue is bounded and has timeouts.

### Testing SETUP Rejection

Configure a test server to reject a MIME type or setup option. Verify:

- The error is classified as a setup failure.
- Stream ID is identified as connection-level.
- The error code metric increments.
- No tokens or sensitive payloads are logged.
- The client does not infinitely rapid-retry with the same incompatible configuration.

## 20. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| Successful reconnect means the old session recovered | A new SETUP creates a new session; only RESUME attempts to restore an old session |
| RSocket RESUME always succeeds | Resume is optional and depends on retained state |
| REJECTED_RESUME can be retried indefinitely | Stop retrying RESUME for a rejected session; switch to application recovery |
| Lease is response stream backpressure | Lease caps new requests; REQUEST_N controls response demand |
| Old lease quota survives resume | Leases must be re-granted on the resumed connection |
| SETUP errors and TCP errors are the same | TCP/TLS/WebSocket can fail before RSocket SETUP runs |
| Every ERROR frame closes the connection | Stream-level ERROR can terminate only a single interaction |
| CANCELED guarantees the server did not process the request | The server may have started processing; side effects are not guaranteed to be zero |
| KEEPALIVE proves the business service is healthy | It only shows the peer/connection answers protocol keepalive |
| Logging resume tokens helps debugging | Tokens are sensitive data; use a hashed session reference |
| Only open connection count needs to be measured | Setup, reconnect, resume, lease, and stream outcomes must also be measured |

## 21. Workflow for Building Observability

When deploying RSocket to production, follow this order:

1. Define lifecycle events for transport, SETUP, session, RESUME, LEASE, and streams.
2. Separate pre-protocol errors from connection-level and stream-level ERROR frames.
3. Record negotiated transport type, protocol version, and MIME types.
4. Measure reconnect attempts, outcomes, downtime, and backoff.
5. Measure resume attempts, RESUME_OK, REJECTED_RESUME, and buffer usage if available.
6. Measure LEASE TTL, request count, exhaustion, and wait time for new grants.
7. Measure setup duration and classify error codes.
8. Propagate trace context via an agreed metadata convention.
9. Bound metric cardinality; do not put tokens, session IDs, or request IDs in tags.
10. Set alerts for reconnect storms, setup rejections, resume rejections, and lease starvation.
11. Test transport loss, server restarts, buffer expiry, lease exhaustion, and stream errors.
12. Define application recovery with idempotency keys/cursors when protocol resume cannot continue.

Proper lifecycle observation separates network outages from protocol misconfigurations, admission limits from backpressure, and session recovery from business retries. When each layer has dedicated metrics and logs, operators can find root causes, curb reconnect storms, and tell whether data is resuming from an old session or recovering through a new interaction.

## Key Takeaways

- Transport reconnect only reopens TCP/WebSocket; it does not automatically restore old RSocket interactions.
- RESUME is an optional capability requiring valid tokens and sufficient retained state/frame positions on both sides.
- RESUME_OK confirms session continuation; REJECTED_RESUME requires switching to application recovery.
- Leases are not implicitly inherited after resume; a new LEASE is required.
- LEASE grants request counts within a TTL; REQUEST_N throttles response items.
- When SETUP sets the L flag, the requester must wait for LEASE before sending requests.
- SETUP uses Stream ID 0; ERROR on stream ID 0 indicates connection/setup errors, while stream ID > 0 indicates interaction errors.
- TCP/TLS/WebSocket handshake failures occur before RSocket SETUP and must be classified separately.
- KEEPALIVE detects protocol-unresponsive peers and does not replace business health checks.
- Do not log resume tokens or authentication metadata.
- Metrics should separate setup, reconnect, resume, lease, and streams; avoid high-cardinality tags.
- Retrying commands after timeouts requires idempotency keys or status lookups.

## References

- [RSocket Protocol — SETUP, ERROR, RESUME, LEASE, and KEEPALIVE](https://rsocket.io/about/protocol/)
- [RSocket Protocol on GitHub](https://github.com/rsocket/rsocket/blob/master/Protocol.md)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — RSocketRequester API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.html)
- [RSocket Java — SetupFrameCodec API](https://javadoc.io/doc/io.rsocket/rsocket-core/latest/io/rsocket/frame/SetupFrameCodec.html)
- [Micrometer — Concepts and meters](https://docs.micrometer.io/micrometer/reference/concepts/meters.html)
- [OpenTelemetry — Semantic conventions](https://opentelemetry.io/docs/specs/semconv/)
