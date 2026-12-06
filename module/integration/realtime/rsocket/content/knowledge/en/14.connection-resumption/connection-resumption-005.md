# RESUME, RESUME_OK sequence and syncing received frame positions

RSocket can sustain an interaction when a TCP or WebSocket connection drops and is subsequently re-established. This mechanism is called *connection resumption*. Rather than creating a brand-new RSocket session, the client sends a `RESUME` frame requesting to continue the previous session. The server inspects the session and retained frame window; if continuation is possible, it replies with `RESUME_OK`. Both sides use received frame positions to determine which data needs to be replayed.

In the `INTEGRATION_REALTIME_RSOCKET` module, this mechanism is useful for long-lived realtime streams such as telemetry, device status, or market updates. However, resume is optional and optimistic: it succeeds only if both sides still retain enough state and required frames. Resume preserves the protocol's frame stream; it does not automatically guarantee that a business transaction executes exactly once.

## 1. What scenario does resume solve?

Suppose a client is consuming a request-stream. The server has already sent several payloads, but the client's Wi-Fi drops for a few seconds. With a conventional reconnect, the client creates a new connection and a new session. Old streams do not continue automatically; the application must reopen interactions and figure out on its own what data needs to be queried or resent.

With resume, the client and server retain the old session's state for a configured period. Once the transport is re-established, the client sends `RESUME` carrying the session identification token and frame positions. If the server still has enough data to replay what the client missed, it accepts with `RESUME_OK` and both sides continue exchanging frames on the retained session.

```mermaid
sequenceDiagram
    participant C as RSocket client
    participant S as RSocket server
    C->>S: SETUP (enable resume, send resume token)
    S-->>C: Connection/session established
    S-->>C: PAYLOAD 1
    S-->>C: PAYLOAD 2
    Note over C,S: Transport interrupted; both sides retain session and frame buffer
    C->>S: Open new transport
    C->>S: RESUME (token and positions)
    S-->>C: RESUME_OK (position server received from client)
    S-->>C: Replay frames not yet acknowledged as received by client
    C->>S: Replay frames not yet acknowledged as received by server
    Note over C,S: Continue existing streams
```

Resume is suited for brief transport interruptions when both sides' state remains intact. It is not a recovery mechanism for every kind of failure. If the server restarts while holding sessions only in memory, or if the frames needing replay have already been evicted from the buffer, resume may be rejected.

## 2. Conditions for a session to be resumable

Resume is an optional feature in RSocket. The client must request this capability in `SETUP`, and the server must support and enable resume as well. When either side lacks support, a client cannot retroactively turn an ordinary connection into a resumable session after disconnecting.

For resume to succeed, the following state must typically be preserved:

- The resume token identifying the old session.
- Protocol state of active streams.
- Sent and received frame positions for each direction.
- Frames sent but not yet acknowledged as received by the peer, for replay.
- An unexpired session lifetime and a retry policy when recreating the transport.

Both sides must preserve state throughout the disconnection period. If either side loses the session or no longer holds the required frames, resume cannot fully restore the old streams.

Resume also assumes the connection contract did not change during the interruption. The client must not alter the protocol version, data MIME type, metadata MIME type, or framing parameters as if starting a new session. Those parameters were already agreed upon during initial `SETUP`.

## 3. How is a resume token created and used?

When the client sends the initial `SETUP`, it can set the resume flag and supply a *Resume Identification Token*. This token is sent back verbatim in `RESUME` so the server can locate the corresponding session. The token is an opaque identifier: the client does not need to know any internal structure, and the server should not depend on how the client constructs it.

The token should satisfy these requirements:

- Uniquely identify a single session on the server while the session remains valid.
- Be unpredictable and resistant to third parties forging valid tokens.
- Remain valid only for the lifetime of one specific RSocket connection.
- Resist replay outside the intended session context.
- Not be used concurrently to spin up multiple independent sessions outside server policy.

The server should not accept a new `SETUP` using a token already attached to an active session. A resume token is not a substitute for authentication or authorization credentials. The server must still bind the session to an authenticated principal and enforce appropriate security policies; use TLS to protect the token in transit. Never write the token to routine logs, include it in metric labels, or expose it to other clients.

## 4. What is implied frame position?

To know which frames the peer has received, RSocket maintains a separate cumulative position for each direction of the connection. This is an *implied position*: the position is not written inside each regular frame, but inferred from frame ordering and encoded lengths.

Key points:

1. Each side maintains its sent frame position and received frame position for the corresponding direction.
2. Positions start at `0` and increment by the frame data counted toward resume.
3. Positions are measured by encoded frame length, excluding the frame-length prefix field; if fragmentation is used, it is calculated after fragmentation is applied.
4. This is a cumulative byte offset in one direction's frame stream—not a message count, request count, or business sequence.
5. Positions do not form a shared counter across both directions. Client → server and server → client have independent positions.

Interaction frames counted toward the resume position include request frames (`REQUEST_RESPONSE`, `REQUEST_FNF`, `REQUEST_STREAM`, `REQUEST_CHANNEL`), `REQUEST_N`, `CANCEL`, `ERROR`, and `PAYLOAD`. Other control frames such as `SETUP`, `KEEPALIVE`, `RESUME`, `RESUME_OK`, and `METADATA_PUSH` do not advance the implied position under this rule.

Because positions are inferred from a contiguous frame stream, the transport must deliver data in order and never pass incomplete frames to the processing layer. TCP and WebSocket satisfy this ordered-delivery requirement when properly framed.

## 5. What information does the RESUME frame carry?

`RESUME` is a connection-level frame, always using stream ID `0`. The client sends this frame immediately after opening a new transport to request continuation of the old session. While awaiting the outcome, the client must not send other regular interaction frames.

Main fields of `RESUME`:

| Field | Meaning |
| --- | --- |
| Major/Minor Version | Protocol version of the session being resumed. |
| Resume Identification Token | The token used in the initial `SETUP`. |
| Last Received Server Position | The last position the client successfully received from the server on the old session. |
| First Available Client Position | The earliest client frame position still retained for potential replay. |

These two positions serve opposite directions. `Last Received Server Position` tells the server how far the client has received in the server → client direction. `First Available Client Position` tells the server from what mark the client can still replay data in the client → server direction.

`RESUME` does not carry an application-level list of requests to rerun. It carries session identification and position markers so both sides can restore the existing frame streams.

## 6. Which marker does RESUME_OK confirm?

If the server determines the session is still valid and required data remains stored, it replies with `RESUME_OK`. This is also a connection-level frame with stream ID `0`.

`RESUME_OK` carries the `Last Received Client Position` field: the last position the server successfully received from the client during the previous session. The client uses this marker to determine which client → server frames need to be replayed.

You can remember the relationship between the two frames as follows:

| Frame | Position sent | Recipient uses it to know |
| --- | --- | --- |
| `RESUME` | Last Received Server Position | How far the client received from the server. |
| `RESUME` | First Available Client Position | From what marker the client still retains client → server frames. |
| `RESUME_OK` | Last Received Client Position | How far the server received from the client. |

After `RESUME_OK`, both sides continue using the synchronized positions. The client can replay client → server frames starting from the marker confirmed by the server; the server can replay server → client frames starting from the marker reported by the client. New frames append to existing positions rather than resetting counters to the start of the session.

## 7. Step-by-step RESUME and RESUME_OK sequence

The resume process can be broken down into these steps:

1. **Initial session creation:** the client sends `SETUP` with the resume flag and token. Both sides initialize session state, position counters, and frame stores.
2. **Normal exchange:** both sides send/receive frames belonging to the session. Outbound frames are stored for potential replay until the peer acknowledges receipt.
3. **Transport loss detected:** the old TCP/WebSocket closes or errors. The client retains the token and session state within the allowed window; the server likewise retains the corresponding session.
4. **New transport created:** the client opens a new TCP/WebSocket connection to a server that can locate the old session.
5. **Send RESUME:** this is the first frame on the new connection. The client sends the token, the last position received from the server, and the earliest position still retained on the client side.
6. **Server validation:** the server verifies the token, session expiration, stream state, and ability to replay required frames in both directions.
7. **Response:** if continuation is possible, the server sends `RESUME_OK` with the last position received from the client. If not, the server sends an appropriate error, typically `REJECTED_RESUME` or `CONNECTION_ERROR`.
8. **Replay and continue:** after `RESUME_OK`, both sides replay missing frames according to the agreed markers, then resume exchanging new frames.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C,S: Old session has token and frame buffer
    C->>S: New transport
    C->>S: RESUME(token, lastServer=760, firstClient=320)
    S->>S: Locate session and check bidirectional buffers
    S-->>C: RESUME_OK(lastClient=500)
    C->>S: Replay client frames after position 500
    S-->>C: Replay server frames after position 760
    Note over C,S: Continue same session
```

The exact transmission order of replayed frames is managed by the runtime. The application should not manually construct `RESUME` or resend raw frames when using an RSocket library; enable resume on the connector and let the implementation handle the protocol.

## 8. Numerical example of syncing frame positions

Suppose before disconnecting:

- The server had received from the client up to position `500`.
- The client still retains client → server frames from position `320` onward.
- The client had received from the server up to position `760`.
- The server still retains server → client frames from position `700` onward.

The client sends `RESUME` with:

```text
Last Received Server Position = 760
First Available Client Position = 320
```

The server checks the server → client direction: the server retains frames starting from `700`, so it can replay everything after marker `760` that the client has not yet acknowledged receiving.

The server checks the client → server direction: the server received up to `500`, while the client retains frames from `320`, so the client can still replay everything after marker `500` that the server has not yet acknowledged receiving.

The server replies:

```text
RESUME_OK
Last Received Client Position = 500
```

After this response, the client replays client → server frames past marker `500`; the server replays server → client frames past marker `760`. These numbers merely illustrate cumulative position relationships; in practice they are computed from encoded frame lengths, not application-assigned sequences.

If the client only retained frames from `600` while the server had only received up to `500`, the client has lost a segment needing replay. If the server only retained frames from `800` while the client had only received up to `760`, the server has likewise lost a needed segment. In either case, the two sides cannot guarantee gapless continuation, so the server may reject resume.

## 9. Frame buffer and session duration

Resume requires storing frames not yet acknowledged as received by the peer. As the peer reports advancing received positions, older frames can be evicted from the retransmission buffer. Without retaining frames, the server cannot replay data the client missed; retaining them indefinitely can grow memory without bound.

A `ResumableFramesStore` in RSocket Java provides core operations such as saving frames, providing a frame stream for replay, tracking positions, and releasing frames once acknowledged by the peer. `InMemoryResumableFramesStore` is an in-memory implementation. The store can be swapped for a custom implementation if the system needs specialized storage policies and the library version supports it.

Two key operational parameters:

- **Session duration:** how long the server keeps a session after transport loss. Once expired, the token may no longer map to a valid session.
- **Buffer capacity:** the amount of frames or bytes kept for replay. Too small a buffer causes resume to fail on long outages or high throughput; too large a buffer increases memory and storage costs.

Design must balance target outage tolerance, average frame rate, payload size, and concurrent session count. Set total memory limits, per-session limits, and metrics for retained bytes.

## 10. Role of KEEPALIVE in position syncing

The `KEEPALIVE` frame carries a `Last Received Position` field so the sender can report the frame position it has received from the peer. This field helps the peer update receive progress and trim acknowledged segments from the retransmission buffer.

`KEEPALIVE` is not `RESUME_OK` and does not initiate resumption. It is a connection health-maintenance/detection mechanism that can carry useful position progress during normal operation. When the transport drops, `RESUME` and `RESUME_OK` perform the marker synchronization needed to continue the session.

Never treat a `KEEPALIVE` position as a business confirmation. It indicates that frames were received at the protocol layer; it does not prove the application committed a transaction or finished processing side effects.

## 11. In what cases does resume fail?

Resume can be rejected or fail to complete in these situations:

- The server does not support resume or does not have resume enabled.
- The resume token does not exist, has expired, does not match the session, or is not permitted.
- The session was evicted from the server due to exceeding its duration.
- Either the client or the server no longer holds enough frames for replay.
- The client connects to a different instance lacking the corresponding session state.
- Either side lost stream state or the frame store failed.
- Protocol version or framing parameters are incompatible with the old session.

The server can return `ERROR[REJECTED_RESUME]` when it cannot accept a resume request. Per the protocol, after receiving `REJECTED_RESUME`, the client must not keep attempting to resume the same session. If the application still needs to communicate, it can establish a new session via `SETUP` after deciding how to synchronize business state; this is a new connection, not a continuation of the old session.

`CONNECTION_ERROR` may report errors during re-establishment. The client needs to classify causes and avoid infinite resume loops. The transport retry policy should include backoff, jitter, and a time limit.

## 12. Differences between reconnect, retry, and resume

These three mechanisms are often mentioned together, but they are not interchangeable:

| Mechanism | What is restored | What the application must do |
| --- | --- | --- |
| Retry | An operation is resent. | Ensure the operation is safe to repeat; use request IDs/idempotency keys. |
| Reconnect | A new transport/connection and a new session. | Recreate needed requests/streams, query checkpoints, and sync business state. |
| Resume | The old RSocket session along with retained stream/frame state. | Configure both sides and ensure session/buffers survive; handle fallback if resume is rejected. |

In RSocket Java, `RSocketConnector.reconnect(Retry)` and `RSocketConnector.resume(Resume)` are distinct configuration modes; the API documents them as mutually exclusive, with resume taking precedence if both are set. Choose resume when you need to continue active streams and accept frame-storage overhead. Choose reconnect when the server does not support resume or the application intentionally opens a fresh session.

## 13. Configuring resume in Java and Spring

In RSocket Java, `Resume` configures session retention duration, retry policy, and frame store. Both client and server must enable resume. The following example illustrates configuring a client via `RSocketRequester` in Spring:

```java
import java.time.Duration;
import io.rsocket.core.Resume;
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.util.retry.Retry;

Resume resume = new Resume()
    .sessionDuration(Duration.ofMinutes(2))
    .retry(Retry.fixedDelay(5, Duration.ofSeconds(1)));

RSocketRequester requester = RSocketRequester.builder()
    .rsocketConnector(connector -> connector.resume(resume))
    .tcp("localhost", 7000);
```

This code illustrates the Spring Framework and RSocket Java APIs that support `resume`; exact signatures may vary across dependency versions. The server must also enable resume in `RSocketServer` configuration or the corresponding Spring Boot customizer. Enabling it only on the client is not enough to restore a session.

Server-level RSocket Java example:

```java
import io.rsocket.core.Resume;
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.server.TcpServerTransport;
import java.time.Duration;

Resume serverResume = new Resume()
    .sessionDuration(Duration.ofMinutes(2));

RSocketServer.create()
    .resume(serverResume)
    .bind(TcpServerTransport.create("localhost", 7000))
    .block();
```

The server example omits acceptor setup and application lifecycle to highlight where resume is enabled. In Spring Boot, this can be configured through the `RSocketServerCustomizer` hook of your Spring Boot version. Make sure client and server use session durations and stores aligned with recovery goals.

## 14. Preserving state in multi-instance deployments

A common deployment pitfall is when a client reconnects through a load balancer and is routed to a different server instance. If sessions and frame buffers live only in the original instance's memory, the new instance cannot locate the token or required state and rejects resume.

Several solutions exist:

- **Sticky routing:** direct resume connections back to the exact instance holding the session.
- **Shared session/frame store:** instances can access the same session state and frame buffer by token.
- **Durable store/session recreation:** persist enough data to restore sessions across restarts, if the implementation and application design support it.
- **Controlled fallback:** if the session cannot continue, open a new session and synchronize business state from a checkpoint.

In-memory stores do not survive server process termination. Putting Redis or a database in place to store frames does not automatically turn RSocket Resume into crash-proof recovery; the implementation must preserve continuity of positions, frame order, session metadata, and stream state. Test server restarts and node failover scenarios separately.

## 15. Resume does not guarantee business exactly-once

Resume synchronizes frame reception at the protocol layer. It does not know whether a handler committed to a database, whether a device command executed, or whether an event triggered an external side effect.

For example, the server receives a frame containing a `capture-payment` command, commits successfully, and then disconnects before frame receipt state is fully reflected back to the client. Upon resume, the frame might be replayed to ensure no protocol-level data loss. If the handler does not recognize duplicate commands, the payment could be captured twice.

To protect business logic:

1. Give every command or event a stable ID across reconnect/resume.
2. Persist processing state or outcome by ID on the server and execute idempotently.
3. For ordered data, use a business sequence scoped per aggregate or device.
4. Record the commit and processing state within the same transaction whenever possible.
5. After resume or fallback reconnect, reconcile checkpoints and query status for operations with unknown outcomes.

Do not use implied position in place of an event ID or business sequence. Position is a byte offset of frames within a session; sequence is an application-defined business order.

## 16. Lease and data formatting upon resume

Resume continues an existing session, so it is not the place to change data MIME types, metadata MIME types, encoding, or protocol version. Both sides must continue interpreting frames according to the original contract.

Lease has a specific rule: lease semantics do not carry over implicitly onto the new connection after resume. If the application uses `LEASE` to bound allowed requests, the server must re-establish lease semantics on the new connection via `LEASE` frames per the protocol. Never assume an old lease quota remains valid simply because the session resumed.

## 17. Testing the resume sequence and position syncing

Tests should simulate interruptions at various points, especially after one side has sent frames but before receiving position acknowledgement from the peer.

Scenarios to verify:

- Both client and server enable resume; initial `SETUP` includes a resume token.
- Transport drops while a stream is active; client sends `RESUME` first on the new transport.
- `RESUME` uses the original token and `Last Received Server Position` reflects the last frame the client received.
- `First Available Client Position` reflects the earliest frame the client still retains.
- Server replies `RESUME_OK` with the accurate `Last Received Client Position`.
- Both sides replay frames after confirmed markers without leaving gaps.
- Frame store evicts old frames once acknowledged by the peer and retains unacknowledged frames.
- Resume is rejected when the token is wrong, session expired, or buffer lacks needed frames.
- Client does not send application frames before receiving `RESUME_OK`.
- Client does not retry resuming after `REJECTED_RESUME`; fallback to a new session is tested separately.
- Server restarts or load-balancer node shifts behave consistently with the session storage strategy.
- `KEEPALIVE` positions update receive progress and trim buffers correctly.
- Replay causes no duplicate business side effects thanks to idempotency.
- Leases are re-issued when needed after resume.

Test both TCP and WebSocket if the system supports both transports. Measure resume duration, replayed bytes, rejection counts, and buffer size to determine an appropriate session duration configuration.

## 18. Common pitfalls

**Assuming resume always succeeds.** Resume is optional and optimistic; tokens, sessions, or buffers may no longer be valid.

**Confusing position with message count.** Implied position is calculated from encoded frame lengths per direction, not business sequences.

**Swapping the meanings of the two fields in RESUME.** `Last Received Server Position` states how far the client received from the server; `First Available Client Position` states from where the client still retains outbound frames.

**Misreading RESUME_OK.** `Last Received Client Position` in `RESUME_OK` is the marker the server received from the client, not what the client received from the server.

**Sending application requests before RESUME_OK.** The client must wait for the server to accept resume before resuming normal frame exchange.

**Enabling resume only on the client.** The server must also enable resume and retain corresponding session/frame state.

**Using an unbounded frame store.** Unbounded buffers can exhaust memory; overly small buffers cause resume failures. Clear capacity and session duration limits are required.

**Assuming an in-memory store survives server restarts.** Heap state disappears when a process stops. Resuming across restarts requires purpose-built storage and session recovery.

**Treating resume as exactly-once.** Frame replay does not guarantee business side effects run only once. Use IDs and idempotency.

## 19. Takeaways

- Resume is an optional capability initiated by the client and accepted or rejected by the server.
- Initial `SETUP` must enable resume and supply a session-identifying token.
- `RESUME` is a connection-level frame with stream ID `0`; the client sends the token, `Last Received Server Position`, and `First Available Client Position`.
- `RESUME_OK` is a connection-level response carrying `Last Received Client Position` confirmed by the server.
- Implied position is a cumulative per-direction byte offset computed from encoded frames after fragmentation, not a business sequence.
- Both sides must retain session state and frames unacknowledged by the peer; `KEEPALIVE` positions can help trim the retransmission buffer.
- After `RESUME_OK`, both sides replay missing frames and continue the old session.
- `REJECTED_RESUME` ends resume attempts for that session; falling back via `SETUP` creates a new session and requires business resynchronization.
- Resume does not guarantee exactly-once; idempotency, event IDs, and checkpoints are needed for side effects.
- In multi-instance deployments, session/frame stores must be routed or shared properly; in-memory state does not survive server restarts.

## References

- [RSocket Protocol — Resuming Operation](https://rsocket.io/about/protocol/)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [RSocket Java — RSocketConnector API](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocket Java — ResumableFramesStore API](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/resume/ResumableFramesStore.html)
