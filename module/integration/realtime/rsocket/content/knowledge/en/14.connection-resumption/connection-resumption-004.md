# Frame positions, replay buffers, and session resumption

RSocket can maintain a communication session when a TCP or WebSocket connection is temporarily interrupted. The **connection resumption** mechanism allows two peers to re-establish a transport and continue exchanging missing frames from the old session. To make this possible, each side must track sent/received data positions, hold frames not yet acknowledged by the peer in a **replay buffer**, and identify the session with a **resume token**.

Resumption enables recovery of active RSocket interactions without having to recreate the entire session at the application layer. This is an optional protocol capability; it succeeds only when both peers still retain the session state, the token is valid, and the replay buffer still holds enough data for retransmission.

## 1. Why are frame positions needed?

An RSocket connection can carry multiple concurrent streams. Frames from different streams are interleaved over the same transport. When the connection breaks, one side may have already received several frames while the other side does not know exactly which frame arrived last.

RSocket uses a **position** to determine the progress of the byte stream on a connection. A position is a cumulative offset measured in bytes of transmitted frame data—not a request sequence number and not a stream ID.

| Concept | Meaning | Scope |
|---|---|---|
| Stream ID | Identifies a request-response, request-stream, channel, or fire-and-forget interaction. | One stream on a connection |
| Frame position | Indicates the byte position sent/received in the frame stream for one transmission direction. | The entire data stream in one direction on the connection |
| Resume token | Identifies the session that can be continued after the old transport is lost. | An RSocket session |

For example, frames for stream `1`, `3`, and then stream `1` again may appear sequentially on the same connection. The position keeps increasing by the total bytes of all transmitted frames, without resetting when switching streams:

```text
Client -> Server byte stream

position 0       120              260              410
       |----------|----------------|----------------|
       | frame    | frame          | frame          |
       | stream=1 | stream=3       | stream=1       |
       |----------|----------------|----------------|
```

Positions help the peer determine which data has already been received and which part needs to be replayed. Stream IDs are still used to route frames to the right interaction after recovery.

## 2. Positions are tracked independently per direction

The two transmission directions maintain two separate progress counters. The client tracks bytes sent to the server and bytes received from the server; the server tracks the corresponding counters for the opposite direction.

```text
Client                                      Server
  |                                           |
  |---- frame bytes, client position ------->|
  |                                           |
  |<--- frame bytes, server position --------|
  |                                           |
```

A position is the endpoint of contiguous data in the frame stream, measured in bytes. When analyzing logs, never add the positions of both directions together. For instance, the client having received 8,000 bytes from the server does not mean the server has received 8,000 bytes from the client.

A position is also not a simple frame counter. Two frames of different sizes advance the position by different amounts. When replay is needed, the peer must use the exact frame boundaries and offsets recorded for the session; a stream ID or frame count cannot substitute for a position.

## 3. KEEPALIVE acknowledges receive progress

A `KEEPALIVE` frame both detects unresponsive connections and can carry the **last received position** to inform the peer how far data has been received. This information acts as an acknowledgement for the replay buffer.

Upon receiving confirmation that the peer has received data up to a given position, the sender can release frames older than or equal to that acknowledged position from its replay buffer. Newer frames must still be retained until the next acknowledgement arrives.

```text
Client                                      Server
  |                                           |
  |---- PAYLOAD frames, positions 100-500 --->|
  |                                           |
  |<--- KEEPALIVE, last received = 500 -------|
  |                                           |
  | release acknowledged frames               |
  | from Client -> Server replay buffer       |
```

Position acknowledgement applies to the direction in which data was received. `KEEPALIVE` can request a peer response via the respond flag; keepalives and acknowledgements do not alter the stream IDs of business interactions.

If a peer does not receive a keepalive within the configured time, it can treat the connection as lost and initiate the reconnect/resume flow. The keepalive interval should be tuned to network latency and failure-detection policy; setting it too short can trigger false reconnects during brief network slowdowns.

## 4. What does the replay buffer store?

Each peer must retain frames it has sent that the peer has not yet acknowledged receiving. These frames are stored in the **replay buffer** along with their positions so they can be replayed in exact order once connectivity is restored.

The replay buffer typically needs to store:

- Serialized bytes/frames ready to send over the transport.
- Start/end positions of the corresponding data segment.
- Transmission order for accurate replay.
- Metadata needed to determine which segments have been acknowledged by the peer and can be evicted.

Example:

```text
Client-side replay buffer (outbound to Server)

+-------------------+-------------------+-------------------+
| Frame A           | Frame B           | Frame C           |
| position 100-220  | position 220-360  | position 360-500  |
+-------------------+-------------------+-------------------+
      ACKed              ACKed             unACKed
   discardable        discardable        must retain
```

Once the peer acknowledges receipt up to position `360`, the client can discard Frames A and B. Frame C remains in the buffer until it is acknowledged or the session retention period expires.

The replay buffer has capacity and retention-time limits. It is not an infinite archive. If the application emits data faster than the peer acknowledges it for an extended period, the buffer can fill up. When not enough frames remain to replay from the position requested by the peer, the session cannot resume safely and must be rejected.

## 5. Resume token identifies the session

To support resumption, the connection initiator includes a **resume token** in the `SETUP` frame. The token is opaque data to the application; the peer uses it to look up the saved session and required state such as the replay buffer, positions, and active streams.

The token is not a user password, stream ID, or business request code. It is a resumable session identifier. Because anyone possessing a valid token can request to continue the corresponding session, the application should treat the token as a sensitive capability:

- Use a suitably unpredictable token if the application generates tokens itself.
- Do not write full tokens to logs, traces, or metrics.
- Protect the connection with TLS when transmitting over untrusted networks.
- Bound session retention time and delete state upon expiration.
- Never reuse a token for an unrelated new session.

A peer receiving a token in `SETUP` must be able to associate that token with the right session state. If the server keeps sessions in a single node's memory, reconnecting to another node may fail to find the token. In multi-node deployments, sticky routing or a suitable resume-state storage/sharing mechanism is required.

## 6. The RESUME and RESUME_OK sequence

When the old transport drops while the session is still valid, a peer opens a new transport and sends a `RESUME` frame. This frame carries the resume token along with the last position that peer received from the other side.

The peer holding the session looks up the token, checks replay availability, and replies with `RESUME_OK` containing the last position it received from the resuming peer. After the handshake succeeds, both sides replay missing frames based on the exchanged positions.

```text
Client                                      Server
  |                                           |
  |        old transport interrupted          |
  X                                           X
  |                                           |
  |========= establish new transport =========|
  |                                           |
  | RESUME (streamId=0, token=T,              |
  |        lastReceivedServerPosition=500) -->|
  |                                           | validate token,
  |                                           | session, and buffer
  |<--- RESUME_OK (streamId=0,                |
  |        lastReceivedClientPosition=900) ---|
  |                                           |
  | replay Client frames after position 900   |
  |------------------------------------------>|
  |                                           |
  |<---------- replay Server frames ----------|
  |                                           |
  |============ resume new frames ============|
```

In this example:

1. The client reports having received data from the server up to position `500`.
2. The server reports having received data from the client up to position `900`.
3. The client replays client-sent frames that the server has not yet acknowledged receiving.
4. The server replays server-sent frames that the client has not yet acknowledged receiving.
5. Once replay finishes, both sides resume sending new frames over the restored transport.

`RESUME` and `RESUME_OK` are connection-level frames using `streamId = 0`. They do not open new business streams. Existing stream IDs and interaction states are restored together with the session.

## 7. What is restored after resume?

When resumption succeeds, RSocket continues the existing session. This means active streams, transmission positions, frames awaiting acknowledgement, and related control state are preserved per session state.

For example, an active request-stream sending data can continue after reconnecting:

```text
Before disconnect:
Client -> Server  REQUEST_STREAM (streamId=1)
Server -> Client  PAYLOAD (streamId=1, position=100)
Server -> Client  PAYLOAD (streamId=1, position=200)

Transport interrupted.

After resume:
Client <-> Server  RESUME / RESUME_OK
Server -> Client  replay missing PAYLOAD for streamId=1
Server -> Client  new PAYLOAD for streamId=1
```

The application does not need to resend `REQUEST_STREAM` just to restore the same interaction if the session resumes successfully. Frame retransmission is the responsibility of the protocol/runtime. If resumption fails and the application must create a new connection/session, business requests may then need to be resent according to a separate policy.

## 8. Frame positions and stream IDs solve two different problems

These two concepts are often confused when reading logs:

| Question | Which information is used? |
|---|---|
| Which request or stream does a frame belong to? | Stream ID |
| How far has the peer received data in this direction? | Position |
| Can the old session continue over a new transport? | Resume token and session state |
| Which frames need to be replayed? | Position combined with replay buffer |

A `PAYLOAD` frame for stream `1` might sit at position `12,000`, while the next frame for stream `3` sits at position `12,500`. On reconnect, the peer uses the position to locate the bytes/frames to replay; once received, the runtime still uses the stream ID to deliver the payload to the right subscriber.

## 9. When is resumption rejected?

Resumption is not guaranteed in every situation. A peer can reject resume if:

- The resume token is invalid or no matching session is found.
- The session retention period has expired or the session was already closed.
- The replay buffer was cleared, overflowed, or no longer holds frames from the requested position.
- The sent position is inconsistent with the session state retained by the peer.
- The peer does not have resumption enabled or has an incompatible protocol configuration.
- Reconnect lands on a node lacking the session state and unable to retrieve it from the previous node.

In these cases, the peer can return an `ERROR` frame with code `REJECTED_RESUME` or an appropriate connection error. The client must treat the old session as unresumable, release associated resources, and decide whether to establish a new session.

Do not automatically treat a resume failure as a reason to replay every business request. For requests with side effects, use idempotency keys or reconciliation mechanisms to prevent duplicate execution when the application switches to a new session.

## 10. Replay buffer capacity and retention limits

The replay buffer must be sized for the throughput and outage duration the system is expected to tolerate. An initial capacity estimate can be based on:

\[
\text{buffer bytes} \approx \text{outbound bytes/second} \times \text{resume window seconds}
\]

For example, if a connection emits an average of `200 KB/s` and needs to retain enough data for a `30 s` outage, the theoretical buffer needs roughly `6 MB` for that direction—excluding overhead, burst spikes, and internal implementation limits.

| Parameter | Impact when set too low | Impact when set too high |
|---|---|---|
| Replay buffer capacity | Easily runs out of space before peer acknowledges; resume fails. | Consumes excessive memory, especially with many concurrent sessions. |
| Session retention duration | Session is evicted before the client can reconnect in time. | Holds state and buffers too long, wasting resources. |
| Keepalive interval | Detects failures slowly if too long; increases overhead if too short. | May detect broken connections later. |
| Reconnect retry window | Gives up before the network recovers. | Holds resources and pending requests for too long. |

Buffers should be bounded by both bytes and time where the implementation supports it. Monitor retained bytes, frames awaiting acknowledgement, oldest frame age, resume success/failure counts, and sessions evicted due to expiration.

## 11. Configuring resumption in RSocket Java

RSocket Java provides an API to configure resume on the connector and server. Resumption must be enabled on the participating peers; configuring TCP connection retries alone is not enough to restore an RSocket session.

Conceptual client configuration example:

```java
RSocketConnector connector = RSocketConnector.create()
    .resume()
    .resumeSessionDuration(Duration.ofMinutes(2))
    .retry(Retry.backoff(10, Duration.ofMillis(500)));

Mono<RSocket> connection = connector.connect(transport);
```

The server side also needs resumption enabled and must retain sessions long enough:

```java
RSocketServer server = RSocketServer.create(socketAcceptor)
    .resume()
    .resumeSessionDuration(Duration.ofMinutes(2));

Mono<CloseableChannel> bound = server.bind(transport);
```

This configuration pattern follows the RSocket Java 1.1.x API; method names and how a replay store is supplied may change across versions. Check the Javadoc for your exact dependency, especially options for resume duration, retry, and frame store. In production, evaluate buffer limits, where sessions are stored, and the fallback policy when resume fails.

## 12. Resumption does not mean business-layer exactly-once

Resumption replays frames unacknowledged by the peer within the same session and helps the runtime restore delivery order. It does not replace business-layer idempotency mechanisms when the application must open a new session.

For example, suppose a client sends an order-creation request and loses connectivity before receiving the response:

- If the old session resumes successfully, missing frames are replayed by position; the in-flight interaction can continue.
- If the old session cannot resume, the client may not know whether the server processed the request before the disconnect.
- If the client opens a new session and resends the request, the server could create a second order unless the business logic enforces idempotency.

For writes, payments, or resource creation, attach a unique idempotency key to the business request. The server persists the result by key so retried requests return the same result rather than repeating the side effect.

## 13. Testing resumption

A resumption test should establish a real connection between requester and responder, open at least one stream, generate bidirectional frames, and actively disrupt the transport.

Key scenarios:

1. **Successful resume:** briefly drop the transport, reconnect with the old token, verify `RESUME`/`RESUME_OK` and stream continuation.
2. **Replay unACKed frames:** generate traffic awaiting acknowledgement, cut the connection, and verify missing frames are replayed in order.
3. **Do not replay ACKed data:** verify the peer does not re-receive frames prior to the acknowledged position.
4. **Invalid token:** send a nonexistent token and verify resume is rejected.
5. **Expired session:** wait past the retention duration then reconnect; verify the old session is not mistakenly restored.
6. **Insufficient replay buffer:** generate traffic exceeding capacity before resuming; verify the session is rejected rather than continuing with missing data.
7. **Multiple streams:** run concurrent request-response, request-stream, or channel interactions; verify connection-wide positions do not mix up stream IDs.
8. **Reconnect to a different node:** verify sticky routing or session-state sharing in a multi-node setup.
9. **Fallback to a new session:** verify the application applies idempotency or safe retry policies when resume fails.

During measurement, record per-direction positions, bytes in the replay buffer, replayed frame count, reconnect duration, resume outcome, and rejection reasons. Do not log resume tokens or sensitive payloads.

## 14. How to diagnose resume failures

When a client reconnects but the session does not continue, check in order:

1. Verify whether the original connection enabled resumption at `SETUP` time; resume cannot be enabled retroactively after a session has been created.
2. Check whether the token sent in `RESUME` matches a session retained on the peer.
3. Check whether the elapsed time since disconnect exceeded `resumeSessionDuration` or the retention policy.
4. Compare the last received position with the range of positions still held in the peer's replay buffer.
5. Inspect buffer capacity, evicted frames, session eviction, and `REJECTED_RESUME` logs.
6. In multi-node deployments, verify whether the reconnect reached the node owning the session or a node able to retrieve it.
7. If resume is rejected, identify which business requests need re-initiation and apply idempotency for operations with side effects.

Abbreviated log example:

```text
connection lost: session=opaque-token
reconnect attempt: transport=tcp
RESUME sent: lastReceivedServerPosition=12000
RESUME rejected: code=REJECTED_RESUME
reason: requested position is older than retained replay buffer
application action: create new session after reconciliation
```

The requested position falls outside the retained data window, so the peer cannot replay completely. The safe action is to create a new session after the application reconciles business state—never pretend the old stream was restored.

## Conclusion

Connection resumption uses positions to track byte progress per direction, a replay buffer to hold frames unacknowledged by the peer, and a resume token to locate the old session. On reconnect, `RESUME` and `RESUME_OK` exchange last received positions; both sides replay missing frames and continue active streams. Resumption succeeds only while sufficient session state and buffer data remain. Therefore, bound buffer capacity and retention time, track positions and keepalive acknowledgements, protect tokens, and design business idempotency for cases where a new session is required.
