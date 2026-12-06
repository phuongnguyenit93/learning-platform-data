# Control Frames Across the Four Interaction Models

RSocket uses frames to establish connections, open streams, transfer payloads, and control data flow. Within a single TCP or WebSocket connection, multiple streams can coexist; each stream has its own lifecycle and data demand. Alongside request-opening frames such as `REQUEST_RESPONSE`, `REQUEST_FNF`, `REQUEST_STREAM`, and `REQUEST_CHANNEL`, the protocol provides control frames that help both peers agree on how to work together and operate the connection.

This lesson focuses on four foundational frames: `SETUP`, `LEASE`, `KEEPALIVE`, and `REQUEST_N`. They answer four distinct questions: which parameters initialize the connection, how many requests a peer is allowed to open, whether the connection is still active, and how many additional payloads a running stream is permitted to emit. Understanding the boundary between these responsibilities helps you implement Java and Spring Boot clients/servers that align with the reactive model, especially when systems run long-lived streams or many concurrent clients.

## 1. Viewing Frames by Connection Scope and Stream Scope

An RSocket frame has a common header containing stream ID, frame type, and flags. The frame payload depends on the frame type. On byte-stream transports like TCP, the transport also provides length information so the receiver can delimit frame boundaries. When using WebSocket, RSocket frames are carried inside the WebSocket connection according to that transport's rules.

Stream ID indicates which scope a frame affects:

| Scope | Stream ID | Examples |
|---|---:|---|
| Entire connection | `0` | `SETUP`, `LEASE`, `KEEPALIVE`, connection-level `ERROR` |
| An active interaction | Positive integer | `REQUEST_N`, `PAYLOAD`, `CANCEL`, stream `ERROR` |

Thus, `SETUP`, `LEASE`, and `KEEPALIVE` are connection-level control frames. `REQUEST_N` is a stream-level control frame. All four influence how interactions operate, but that does not mean all of them open a new interaction.

In a typical connection, the initiating peer sends `SETUP` before starting interactions. Once the connection is accepted, request frames open independent streams. By stream allocation convention, client-initiated IDs are usually odd and server-initiated IDs are even; stream ID `0` is always reserved for connection-level frames.

## 2. SETUP — Establishing an RSocket Session

`SETUP` is the first frame sent by the initiating peer to begin a new RSocket session. This frame uses stream ID `0` and carries parameters both sides need to know before exchanging requests.

Key information in `SETUP` includes:

- **Protocol version:** major and minor version so the peer knows which RSocket version the sender uses.
- **Keepalive interval:** expected interval between keepalive transmissions.
- **Max lifetime:** maximum duration a peer waits for keepalive activity from the other side before considering the connection lost.
- **Data MIME type:** application data format, such as JSON or a custom binary format.
- **Metadata MIME type:** metadata encoding format, if the application uses metadata.
- **Setup payload:** optional initial payload that may carry information needed before handling the first request.
- **Flags:** indicate whether lease, resume, or setup metadata are used.

`SETUP` only establishes connection context. It does not itself open a business stream and is not equivalent to `REQUEST_RESPONSE`. After the server accepts setup, both sides exchange request frames over the same connection. If setup is invalid or unsupported, the receiving peer can send a connection-level `ERROR` with an appropriate error code, such as setup rejected.

A simple initialization flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    C->>S: TCP / WebSocket connection
    C->>S: SETUP (streamId=0)
    Note over C,S: Version, keepalive, lifetime, MIME types, flags
    alt Valid setup
        Note over C,S: RSocket session ready
        C->>S: REQUEST_* (streamId > 0)
    else Setup rejected
        S-->>C: ERROR (connection-level)
    end
```

For instance, client and server agree on JSON as the data MIME type, a specific metadata format, and a 20-second keepalive interval. Once setup is accepted, request frames on the connection can be decoded according to those parameters. Concrete values must be chosen per application and configuration on both sides; 20 seconds is purely illustrative.

If resume is enabled, setup/resume also involves the resume token and received positions of a resumable session. Resume is a separate session-recovery mechanism and should not be confused with keepalive: keepalive detects whether the connection is still active, whereas resume supports continuing a session when the transport is interrupted if both sides and the transport fully support it.

## 3. LEASE — Granting Request Initiation Rights

`LEASE` is a connection-level control frame used when leasing was enabled during setup. The lease-granting peer informs the other peer that within a given period, it is permitted to initiate a certain number of new requests.

A `LEASE` carries two main limits:

- **TTL (time to live):** validity duration of the lease.
- **Number of requests:** maximum number of new requests permitted to be initiated during the validity window.

The frame may also carry metadata to convey grant-policy context. In basic client/server setups, leases are typically sent from responder to requester. The client may only open new requests within the granted count and time limits. Once the request count is exhausted or TTL expires, the client must wait for the next lease before opening more requests.

For example, the server grants a lease with a 10-second TTL and a quota of 50 requests. During that time the client can initiate up to 50 new requests. If the client uses up the quota in 3 seconds, it must wait for the next grant even though TTL has not expired. If 10 seconds pass and the client only used 20 requests, the remaining quota expires as well.

```mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    S-->>C: LEASE (TTL=10s, requests=50)
    C->>S: REQUEST_RESPONSE (stream 1)
    C->>S: REQUEST_FNF (stream 3)
    Note over C,S: Each new request consumes quota
    C->>S: ... new requests within limit
    Note over C: Quota or TTL exhausted
    Note over C: Wait for next LEASE before new requests
```

Lease controls the ability to open **new requests on the connection**. It does not limit the number of payloads on an already-open stream. If the server wants to rate-limit payloads within a `REQUEST_STREAM`, the appropriate mechanism is flow control via `REQUEST_N`, not issuing new leases per payload.

Leasing is optional. If the client requests that the server honor leases in `SETUP`, both sides must implement this policy consistently. The application needs to define behavior when no lease is available, when quota is exhausted, or when a lease expires: bounded queuing, early rejection, or backpressure policies. Do not silently accumulate unbounded requests in memory while waiting for a lease.

## 4. KEEPALIVE — Monitoring Connection Health

`KEEPALIVE` is a connection-level control frame used to detect when a peer or link has stopped responding. It has stream ID `0` and can be sent periodically while the connection remains active.

The two parameters declared in `SETUP` have distinct meanings:

- **Keepalive interval** indicates the cadence at which a peer expects to send keepalives.
- **Max lifetime** defines the maximum wait time for a frame from the peer before considering the connection lost.

The `KEEPALIVE` frame includes the `RESPOND` flag, a last received position field, and optional data. When `RESPOND` is set, the receiving peer must send back a `KEEPALIVE` reply. The position field has special significance in resume contexts; on non-resume connections, applications usually do not use it for stream recovery.

For example, the client sends periodic keepalives. If the frame has the respond flag set, the server returns a corresponding keepalive. If either side receives no frames from the peer within max lifetime, the connection is considered lost and the transport/session layer must close or recover according to application policy.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    loop While connection is active
        C->>S: KEEPALIVE (RESPOND)
        S-->>C: KEEPALIVE response
        S-->>C: KEEPALIVE (if server sends proactively)
        C->>S: KEEPALIVE response
    end
    Note over C,S: No frame received within max lifetime
    C--xS: Close or mark connection lost
```

Keepalive is not a business heartbeat and does not prove that databases, downstream services, or request-handling logic are healthy. It only checks frame-exchange liveness between the two peers over the RSocket connection. If business health checks are needed, design a dedicated request with meaningful timeouts and results.

Common implementation mistakes:

- Choosing max lifetime too short, causing connections to close on network jitter or temporary device pauses.
- Configuring interval too long, delaying dead-connection detection.
- Using keepalive in place of per-request timeouts, when the two mechanisms measure different durations.
- Assuming keepalive presence means all streams on the connection are processing smoothly.

## 5. REQUEST_N — Throttling Payloads on a Stream

`REQUEST_N` is a stream-level flow-control frame. The subscriber sends this frame to ask the remote publisher to emit up to `N` additional payloads for the corresponding stream. The frame has a non-zero stream ID, `N` must be positive, and the frame carries no business payload.

In Reactive Streams, a subscriber calls `Subscription.request(n)` to express demand. At the RSocket protocol layer, that demand is transmitted via `REQUEST_N`. The publisher must not send more payloads than the remaining demand granted by the peer. As the consumer processes more data, it can request more using another `REQUEST_N`.

For example, a client opens a request-stream with an initial request-N of 2. The server may send at most two payloads without additional demand. After the client finishes processing and wants 5 more payloads, the client sends `REQUEST_N(N=5)` on that same stream ID. The server can then send up to five more payloads per the new demand.

```mermaid
sequenceDiagram
    participant C as Subscriber / Client
    participant S as Publisher / Server
    C->>S: REQUEST_STREAM (stream 1, initial N=2)
    S-->>C: PAYLOAD (stream 1, item 1)
    S-->>C: PAYLOAD (stream 1, item 2)
    Note over S: Initial demand exhausted
    C->>S: REQUEST_N (stream 1, N=5)
    S-->>C: PAYLOAD (stream 1, item 3)
    S-->>C: PAYLOAD (stream 1, item 4)
    S-->>C: PAYLOAD (stream 1, item 5)
    S-->>C: PAYLOAD (stream 1, item 6)
    S-->>C: PAYLOAD (stream 1, item 7)
```

`REQUEST_N` is additive demand, not resetting total quota from scratch. Multiple requests accumulate according to protocol demand rules. Nor does it mean the server must immediately send all N payloads; the publisher can emit fewer if the source lacks data or the stream completes early.

### REQUEST_N Across the Four Interaction Models

| Model | Stream-opening frame | Role of demand |
|---|---|---|
| Request-response | `REQUEST_RESPONSE` | At most one response, so no `REQUEST_N` sequence is needed for extra payloads. |
| Fire-and-forget | `REQUEST_FNF` | No response stream, so there is no response demand to regulate. |
| Request-stream | `REQUEST_STREAM` | Opening frame carries initial request-N; subsequent `REQUEST_N` frames request more response payloads. |
| Request-channel | `REQUEST_CHANNEL` | Channel-opening frame carries initial request-N for the response direction. Both peers can send payloads; demand is granted by the consumer to the producer in each direction. |

With request-channel, treat each data direction as a separate producer/consumer flow. A peer wanting more payloads from the other side sends `REQUEST_N` on the corresponding stream to grant demand for that direction. Consequently, a peer can send data while simultaneously throttling how much data it receives from the other peer.

## 6. Distinguishing LEASE and REQUEST_N

These two frames are often confused because both contain a limit number, yet they control two different levels.

| Criterion | `LEASE` | `REQUEST_N` |
|---|---|---|
| Scope | Entire connection | One stream |
| Goal | Permit opening new requests | Permit emitting more payloads in a running stream |
| Primary limits | Number of new requests and TTL | Number of additional payloads |
| When used | Before or when opening new requests | After the stream is created, when the consumer needs more data |
| Stream ID | `0` | Positive stream ID |

For example, the server grants a lease of 20 requests in 30 seconds. The client opens one request-stream, and the server sends data according to stream demand. The lease only consumes one unit when the client opens that request-stream. While the stream is active, the client uses `REQUEST_N` to request more payloads; those payloads do not consume additional lease quota.

Conversely, if the client has exhausted its lease, it cannot open a new request-stream merely because an old stream finished sending payloads. It needs a new grant to start a new request. Separating these two layers helps design resilient systems: lease regulates request admission, while request-N regulates data emission rate within each interaction.

## 7. A Session Combining These Frames

A realtime connection can use the frames above in the following general sequence:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SETUP (stream 0)
    S-->>C: LEASE (if leasing enabled)
    loop Per keepalive interval
        C->>S: KEEPALIVE
        S-->>C: KEEPALIVE response (when requested)
    end
    C->>S: REQUEST_STREAM (stream 1, initial N)
    S-->>C: PAYLOAD (stream 1)
    C->>S: REQUEST_N (stream 1, additional N)
    S-->>C: PAYLOAD (stream 1)
    S-->>C: PAYLOAD (stream 1)
    C->>S: CANCEL (stream 1, if no longer needed)
```

This is a conceptual example: `LEASE` only appears when leasing was negotiated; keepalives are sent per configuration and can go in either direction; `REQUEST_N` only appears when a stream needs more demand. In real systems, multiple streams interleave frames on the same connection. The stream ID header lets the receiver dispatch frames to the proper stream or handle them as connection-level frames.

## 8. Mapping Frames to Java and Spring APIs

When using RSocket Java or Spring Boot, developers typically work with `Mono`, `Flux`, and request APIs rather than constructing frame bytes manually. The library translates interaction APIs into protocol frames and manages stream IDs, demand, payloads, and cancellation.

Example with Spring `RSocketRequester`:

```java
// Request-response: single result
Mono<Quote> quote = requester
    .route("quote.latest")
    .data(new QuoteQuery("ACME"))
    .retrieveMono(Quote.class);

// Fire-and-forget: send an event, do not wait for a response payload
Mono<Void> sent = requester
    .route("audit.record")
    .data(new AuditEvent("USER_LOGIN"))
    .send();

// Request-stream: receive multiple results
Flux<Quote> quotes = requester
    .route("quote.stream")
    .data(new QuoteQuery("ACME"))
    .retrieveFlux(Quote.class);

// Request-channel: send a stream and receive a response stream
Flux<ChatReply> replies = requester
    .route("chat.channel")
    .data(outgoingMessages)
    .retrieveFlux(ChatReply.class);
```

These calls illustrate choosing the interaction model at the application layer. `retrieveMono`, `send`, `retrieveFlux`, and bidirectional streams indicate the desired result shape; the library creates the corresponding frames. For streaming, subscriber demand is translated into protocol-layer flow control. When a subscriber cancels, the library can send `CANCEL` for the active stream.

`SETUP` parameters such as MIME types, keepalive, and leasing are typically configured when creating the client/server or transport. Applications should use the configuration provided by their Spring Boot/RSocket version rather than manually crafting `SETUP` per route call. One connection can serve multiple routes and multiple streams after setup succeeds.

## 9. Errors and Situations to Control

Control frames can expose different issues:

- **SETUP rejected:** check protocol version, MIME types, leasing/resume flags, and transport configuration on both sides. Do not send business requests before setup succeeds.
- **No remaining lease:** pause opening new requests or apply a bounded queue; track remaining TTL and quota.
- **Keepalive timeout:** treat the connection as lost, release affected streams, and apply an appropriate reconnect/resume policy.
- **Insufficient demand:** the publisher must not emit more payloads until additional `REQUEST_N` arrives. Check whether the subscriber is consuming/requesting more data or has stalled.
- **Stream cancellation:** when data is no longer needed, cancel the subscription so the library sends `CANCEL` and releases upstream work if possible.
- **Stream-level errors:** handle an individual stream's error within its proper scope; do not assume every payload error requires closing the entire connection.

Keepalive timeout and request timeout are separate concepts. A connection can continue exchanging keepalives normally while a specific request hangs because of a downstream service. Conversely, a request may already complete while the transport connection drops later. Systems need separate metrics and timeouts for each layer.

## 10. Testing and Observability

To properly test this group of frames, verify both application logic and protocol behavior:

1. **Setup:** connection succeeds with expected MIME types; invalid setup returns an appropriate error and prevents opening business requests.
2. **Lease:** when leasing is enabled, client does not open new requests beyond quota or past TTL; subsequent leases allow continuing under the new grant.
3. **Keepalive:** frames are sent at the configured interval; replies are sent when the flag requires them; peer loss exceeding max lifetime triggers lost-connection handling.
4. **Request-N:** publisher does not emit beyond demand; additional demand allows further items; demand on one stream does not affect another stream.
5. **Cancellation:** canceling the subscriber stops unnecessary data emission and releases upstream resources.
6. **Request-channel:** verify demand in both send and receive directions when both peers emit payloads simultaneously.

At the Reactor layer, `StepVerifier` is useful for verifying item counts, order, completion, errors, and cancellation. Integration tests should simulate slow-reading clients, expired leases, network interruptions, keepalive timeouts, and multiple concurrent streams. In production observability, monitor connection count, active stream count, lease-rejected requests, keepalive timeouts, demand/prefetch, buffers, cancellations, and per-route latency.

## 11. Design Principles

- Send `SETUP` exactly once per new session and align MIME types and keepalive parameters on both sides.
- Enable leasing when you need to control how many new requests a peer can open; set quota and TTL to match processing capacity.
- Use keepalive to detect connection loss, alongside separate timeouts for requests and business processing.
- Use `REQUEST_N` to throttle payloads per stream; bound buffers and concurrency in application pipelines.
- Distinguish connection-level frames (`streamId=0`) from stream-level frames (`streamId>0`) when reading logs or packet captures.
- For request-channel, treat demand in both data directions independently and test both directions when client and server emit concurrently.
- On cancellation or disconnect, release subscriptions, streams, and related resources; only enable resume when transport and configuration properly support the requirements.

`SETUP`, `LEASE`, `KEEPALIVE`, and `REQUEST_N` form complementary control layers for RSocket's four interaction models. Setup establishes the session, lease governs request-opening rights, keepalive monitors the connection, and request-N throttles stream payloads. When each frame is used within its proper scope, realtime systems can sustain many streams over one connection, control load, and react cleanly when a peer or network fails.
