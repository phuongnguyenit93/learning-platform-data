# Experimenting with network drops, successful resume, and falling back to a new session

RSocket can restore an active session after a transport connection is interrupted, provided both peers have enabled resume and still retain sufficient required state. This process uses `RESUME` and `RESUME_OK` frames to reattach the old session while replaying frames not yet acknowledged by the peer. If the session has expired, the resume buffer no longer holds enough data, or the peer no longer retains session state, the application must create a new RSocket session via `SETUP`.

This lesson walks through a repeatable experiment to observe both branches: successful resume and fallback to a new session. The key is keeping the application processes alive during the resume attempt, severing the link in between to trigger a transport error, and then comparing frames, stream IDs, and data sequences before and after reconnecting.

## Learning objectives

After this lesson, learners can:

- Distinguish transport reconnect, RSocket session resume, and creating a new session.
- Explain the roles of the resume token, resume buffer, frame positions, and session retention duration.
- Design a network-drop experiment that preserves session state on both peers.
- Identify `RESUME`, `RESUME_OK`, and `REJECTED_RESUME` errors.
- Verify that running streams continue after resume and understand the limits when resume fails.
- Design fallback using `SETUP`, restore subscriptions, and prevent duplicate business processing.
- Read logs, metrics, and test results to diagnose failures.

## 1. Three distinct outcomes after network loss

When TCP or WebSocket drops, an application should not call every reconnection "resume." There are three distinct outcomes:

| Outcome | What happens | Stream state |
|---|---|---|
| Transport reconnect to resume | Opens a new transport and sends `RESUME` with the old session's token | Old logical session and streams can continue if the server accepts |
| Resume failed | Server no longer holds the session or cannot replay enough frames | Old session cannot continue; old streams are not restored automatically |
| Creating a new session | Opens a new transport and sends `SETUP` | Starts a fresh session; the application must re-initialize needed interactions |

Resume is not merely opening a new socket. Client and server must identify the right old session, still hold protocol state, and have enough unacknowledged frames to resynchronize both sides.

## 2. Prerequisites for resume to work

Resume must be enabled right at session setup time. In the `SETUP` frame, the client sets the resume flag (`R`) and sends a resume identification token. The server must support resume and accept that request. Both sides must retain session state along with the frames needed for replay.

Practical prerequisites include:

1. Both client and server use implementations that support RSocket resumption.
2. The client enables resume in configuration before sending `SETUP`.
3. The session was established with a valid, unique, protected resume token.
4. Both peers still hold the old session's state when the transport breaks.
5. Frames needing replay remain in the resume buffers on both sides.
6. The outage duration falls within the valid session window.
7. The client reconnects to the right peer or a cluster capable of locating the corresponding session state.

If the client did not set the resume flag in `SETUP`, that connection does not magically gain resume capability later. Merely supplying a token on reconnect cannot convert an ordinary session into a resumable one.

### Resume token and frame positions

The resume token is an identifier for the server to locate the old session. The token is not a business access token and does not replace authentication. Generate sufficiently random tokens, bind them to the right session, and never log the raw token value.

To synchronize data, the protocol tracks received frame positions in each direction. When sending `RESUME`, the client supplies the resume token and the position info needed for both sides to determine which frames were received and which still need replay. The server returns `RESUME_OK` when accepting reattachment and supplies corresponding position info. Missing frames are then replayed in protocol order.

These positions belong to the connection's resumption mechanism; they are not business sequence numbers inside payloads. The application should still maintain its own event IDs or sequence numbers if business reconciliation is required.

## 3. Frames to observe

Resumption frames operate at connection scope and therefore use stream ID `0`.

| Frame | Frame type | Role |
|---|---:|---|
| `SETUP` | `0x01` | Establishes a new session; can enable resume via flag `R` and token |
| `RESUME` | `0x0D` | Requests reattaching to an existing session using resume token and frame position info |
| `RESUME_OK` | `0x0E` | Server accepts resume and confirms synchronization info |
| `ERROR[REJECTED_RESUME]` | Error code `0x00000004` | Indicates the resume request cannot be accepted |
| `REQUEST_STREAM` / `PAYLOAD` | Stream-level | Opens interactions or carries stream data once the session is active |

There is no new `SETUP` in the successful resume branch. The client sends `RESUME` over the new transport to restore the existing session. Conversely, when falling back to a new session, the client must perform `SETUP` and cannot keep using the old session's stream IDs and state as though no interruption occurred.

## 4. Setting up the experiment environment

Use three components so you can sever the link without stopping either peer:

- **RSocket server:** exposes a request-stream emitting data with monotonically increasing sequences.
- **RSocket client:** subscribes to the stream and records received sequences.
- **Fault-injecting TCP proxy:** forwards the client-server connection and lets you cut or disrupt the link on demand.

You can use Toxiproxy or an equivalent test proxy. Configure the client to connect through the proxy rather than directly to the server. When injecting a fault, change proxy state to sever the TCP stream while keeping the client process, server process, and in-memory RSocket state alive.

Do not use graceful `dispose` on the RSocket session to simulate network loss. Actively closing the session can release the state resume depends on. The goal of the experiment is to break the transport path while both peers still retain session state.

### Test data

The server emits items with increasing sequence numbers, for example:

~~~java
Flux<Reading> readings(String deviceId) {
    return Flux.interval(Duration.ofMillis(100))
            .map(sequence -> new Reading(deviceId, sequence));
}
~~~

The client records each received sequence. You can use a single request-stream and keep it running throughout the experiment.

For request-channel, extend the test by sending sequenced commands from client to server while the server emits acknowledgements on an output stream. That lets you observe data in both directions on the same channel.

## 5. Configuring resume before connecting

At the RSocket Java layer, resume is configured on the connector before opening a connection. Builder method names and token provisioning can vary by `rsocket-java` version; use the API from your project's actual dependency.

Example illustrating the configuration concept:

~~~java
Resume resume = new Resume()
        .sessionDuration(Duration.ofMinutes(2))
        .streamTimeout(Duration.ofMinutes(2));

RSocketConnector connector = RSocketConnector.create()
        .resume(resume);
~~~

This configuration illustrates session and stream retention times. In a real application, also inspect how the implementation generates or supplies resume tokens, how the resume store/buffer is configured, and how the connector resolves transports when reconnecting.

These two durations mean different things:

- **Session duration:** how long the implementation retains a resumable session after connection interruption.
- **Stream timeout:** time limit a stream can remain alive during resumption, depending on the implementation.

Do not set these durations too short if the network flickers frequently. Conversely, keeping sessions too long increases retained sessions and memory buffers. Measure actual load to pick bounds.

## 6. Experiment A: network drop and successful resume

The goal is to prove the old stream continues on the same logical session after the transport reopens.

### Step 1: Open a resumable session

Start the server and client with resume enabled on both sides. The client connects through the proxy, completes `SETUP`, and starts a request-stream. Record:

- Connection timestamp and session state.
- Resume token as a hash or shortened identifier; never log the raw token.
- Stream ID of the request-stream.
- First and last sequences received.
- Setup frame and keepalive details.

Let the stream run long enough to accumulate data before the cut.

### Step 2: Cut the transport abruptly

Use the proxy to cut the TCP connection or create a short blackhole. Do not stop the client or server. Both processes must stay alive to hold resume state.

During the outage, the server keeps generating data. Unacknowledged frames must be retained in the resume buffer as long as capacity remains. The client also keeps the state needed to send resume info.

Record the disconnect timestamp, outage duration, and how much data the server continued emitting.

### Step 3: Restore the link

After an interval shorter than the session duration, restore the proxy. The client opens a new transport and sends `RESUME` with the old session's token.

If the server still holds the session and the buffer has sufficient data, the server replies `RESUME_OK`. Both sides sync frame positions and replay missing frames.

### Step 4: Verify stream continuation

Look for these indicators:

- `RESUME` followed by `RESUME_OK`, with no new `SETUP`.
- The request-stream's stream ID stays unchanged.
- The client receives the missed data in protocol order.
- The stream continues emitting new data after replay finishes.
- No new subscription was needed just to continue the resumed stream.

Sequence diagram:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Fault proxy
    participant S as RSocket server
    C->>P: Transport connection
    P->>S: Forward connection
    C->>S: SETUP (R flag, resume token)
    C->>S: REQUEST_STREAM (stream ID 1)
    S-->>C: PAYLOAD 1, 2, 3
    Note over P: Cut link, keep both processes alive
    S-xP: Subsequent frames retained in resume buffer
    Note over C,S: Transport interrupted
    C->>P: Open new transport
    P->>S: Forward new connection
    C->>S: RESUME (token and frame positions)
    S-->>C: RESUME_OK
    S-->>C: Replay missing frames
    S-->>C: Next PAYLOAD on stream 1
~~~

### Expected result

The logical session is not replaced. The physical transport changed, yet active streams continue from the saved session state. Replayed data and new data are processed in protocol frame order.

## 7. Experiment B: rejected resume and creating a new session

The goal is to verify the recovery branch when the old session can no longer resume.

There are several ways to create a controlled failure condition:

- Keep the network down longer than the configured session duration.
- Cause the resume buffer to lose enough frames needed for replay.
- Restart the server if resume state lives only in process memory.
- Supply a mismatched token or another session's token in the test environment.
- Disable resume on the server or use a server implementation without support.

### Step 1: Create session and stream as in Experiment A

Establish a resumable session, open a request-stream, and record the token, stream ID, and last received sequence.

### Step 2: Make the old session unresumable

Cut the network and wait past the session duration, or make the server lose resume state in an isolated test environment. Never do this in production.

### Step 3: Send RESUME and observe rejection

When the client attempts to reattach, the server cannot find a matching session or cannot satisfy the replay request. The server may return `ERROR[REJECTED_RESUME]` (code `0x00000004`) and close the connection.

Implementations may represent detailed errors differently in logs, but the protocol outcome is that the old session does not continue.

### Step 4: Create a new session via SETUP

The application opens a new transport connection and performs `SETUP` as a fresh session. After setup succeeds, the application must:

1. Mark streams belonging to the old session as lost or abnormally terminated.
2. Read the last reliably processed business checkpoint.
3. Create new request-stream or request-channel interactions.
4. Pass an offset, sequence, or cursor so the server continues from the appropriate point.
5. Use event IDs and idempotency keys to avoid duplicate side effects if commands must be resent.
6. Record a new session generation to distinguish traces of the new session from the old one.

You cannot continue an old interaction simply by reusing its stream ID. A new session has its own stream ID space and must open fresh interactions; a numeric ID such as `1` can be reused in the new session without being the resumed old stream.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Fault proxy
    participant S as Server
    C->>S: SETUP (resume enabled)
    C->>S: REQUEST_STREAM (stream ID 1)
    S-->>C: PAYLOAD up to sequence 20
    Note over P: Cut network past session expiration
    C->>S: RESUME (old token)
    S-->>C: ERROR[REJECTED_RESUME]
    Note over C,S: Old session unrecoverable
    C->>S: Open new transport connection
    C->>S: SETUP (new session)
    C->>S: New REQUEST_STREAM (stream ID in new session)
    S-->>C: PAYLOAD from business checkpoint
~~~

## 8. Distinguishing protocol replay from business redelivery

Resume replays missing frames based on protocol positions exchanged by both peers. This mechanism lets streams continue within the same session without requiring the application to manually recreate every request.

However, resume does not replace transactions or business confirmation mechanisms. Frame positions reflect protocol-level frame receipt; they do not prove an operation committed in a database or an external side effect completed.

When resume succeeds, the implementation handles frame replay per session state and avoids replaying frames already acknowledged at the protocol layer. Yet if the application switches to a new session, no resume state remains to reconcile against. Replaying from a checkpoint may resend an operation already executed before the network drop.

For operations with side effects, apply:

- Unique event IDs to identify each operation.
- Idempotency keys in the API or consumer.
- Checkpoints updated only after business processing succeeds.
- Deduplication where side effects are applied.
- Rules for determining the continuation point after creating a new session.

## 9. Resume buffer and outage duration

Resume must retain frames unacknowledged by the peer. Consequently, required memory depends on outbound throughput, disconnect duration, and frame sizes.

An initial estimate per transmission direction:

~~~text
required buffer bytes
    >= peak outbound bytes per second
       * tolerated interruption seconds
       + burst margin
~~~

For example, suppose one direction peaks at 256 KB/second and needs to tolerate a 10-second outage. Just the data during the outage requires roughly 2.56 MB of buffer, excluding bursts and overhead. Both client and server must be sized since either side may have to hold sent, unacknowledged frames.

If the buffer overflows or the session expires, resume can be rejected. Increasing buffers and session duration tolerates longer outages at the cost of more memory and more retained sessions. Bound limits based on load, concurrent connections, and target outage tolerance.

## 10. Common cases where resume fails

| Cause | Symptom | Resolution |
|---|---|---|
| Resume not enabled in `SETUP` | No resume token/session state | Enable resume on both sides before establishing the session |
| Invalid or missing token | Server rejects `RESUME` | Check token mapping and session lifecycle |
| Session expired | Resume rejected after prolonged outage | Tune session duration or switch to a new session |
| Resume buffer missing needed frames | Unable to sync frame positions | Increase bounded buffer or reduce throughput/bursts |
| Server process restarted | In-memory resume state lost | Use supported persistence if available; otherwise open a new session |
| Client reconnects to node lacking session state | Target node does not recognize token | Use sticky routing or share resume state per deployment capabilities |
| One peer does not support resume | `SETUP` or `RESUME` rejected | Align implementation/configuration on both sides |
| Incompatible protocol version or setup params | Connection setup error | Check version, MIME types, and capabilities |

Resume state is typically tied to a specific implementation and deployment model. Never assume a load balancer can send a reconnect to any arbitrary node and that node will still find the session. If state resides only in one process's memory, reconnects must reach that exact node while the session remains valid.

## 11. Observing and logging in the experiment

To distinguish the success and failure branches, emit structured logs with these fields:

| Log field | Purpose |
|---|---|
| `connection_id` | Identifies the transport connection; gets a new value after reconnect |
| `session_id_hash` | Identifies the session without exposing the resume token |
| `session_generation` | Distinguishes old and new sessions |
| `frame_type` | Observes `SETUP`, `RESUME`, `RESUME_OK`, `ERROR`, and `PAYLOAD` |
| `stream_id` | Identifies whether the stream was continued or newly opened |
| `frame_position` | Tracks protocol position if exposed by the implementation |
| `event_sequence` | Reconciles data at the application layer |
| `disconnect_duration_ms` | Compares against session duration |
| `resume_result` | `success`, `rejected`, or `fallback-new-session` |

A successful resume typically produces a log sequence like:

~~~text
transport.disconnected session=abc
transport.connected connection=conn-2
rsocket.resume.sent session=abc
rsocket.resume.accepted session=abc
stream.resumed streamId=1
payload.received sequence=24
~~~

A failed resume with fallback may produce a sequence like:

~~~text
transport.disconnected session=abc
transport.connected connection=conn-3
rsocket.resume.rejected reason=session_expired
rsocket.setup.sent session=new
rsocket.setup.accepted session=new
stream.opened streamId=1 sessionGeneration=2
~~~

These are illustrative logs, not mandatory message strings for every implementation. Never log raw resume tokens, credentials, or sensitive payloads.

## 12. Test matrix to execute

| Test case | How to set conditions | Expected result |
|---|---|---|
| Short outage | Cut transport shorter than session duration, buffer sufficient | `RESUME`/`RESUME_OK`, old stream continues |
| Near-limit outage | Cut right near session expiration boundary | Identify timeout boundary and stability |
| Long outage | Cut longer than session duration | Resume rejected; application opens a new session |
| Insufficient buffer | Generate high throughput during outage | Resume may be rejected because needed frames are gone |
| Server restart | Restart server while client keeps old token | Verify whether resume state is durable or not |
| Wrong token | Use a token not belonging to the test session | Resume rejected |
| Resume disabled | Establish session without `R` flag | Cannot resume that session |
| New session | After rejected resume, send fresh `SETUP` and open new stream | New stream runs from business checkpoint |

For every case, record outage duration, emitted frames or bytes, buffer bytes, stream IDs, event sequences, and final outcome. Do not merely verify that the socket reopened; prove the right frame types were exchanged and data behaved properly.

## 13. Decision workflow after connection loss

Application-layer recovery logic can be structured in this order:

1. Detect transport loss and stop sending new requests on the old transport.
2. Check whether the session enabled resume and remains within the configured window.
3. Try opening a new transport and sending `RESUME` with the old session's token.
4. If `RESUME_OK` arrives, continue using the restored streams.
5. If `REJECTED_RESUME` arrives or resume cannot complete within the window, mark the old session unusable.
6. Create a new transport/session via `SETUP`.
7. Restore subscriptions and commands from business checkpoints, using idempotency/deduplication where needed.
8. Record metrics for successful resumes, rejected resumes, and fallbacks.

Do not loop sending `RESUME` with the same token indefinitely once the server explicitly rejects it. Once the old session can no longer recover, transition to the new-session workflow.

## Conclusion

A resumption experiment requires cutting the transport path while keeping both processes and session state alive. When resume succeeds, the client sends `RESUME`, the server replies `RESUME_OK`, missing frames are replayed, and old streams continue without a new `SETUP`. When the session expires, buffers are insufficient, the token is wrong, or the server loses state, resume is rejected; the application must open a new session via `SETUP` and restore interactions from business checkpoints. Resume restores protocol state, while side-effect correctness still requires event IDs, idempotency, and application-layer reconciliation.

## References

- [RSocket Protocol – Resumption](https://rsocket.io/about/protocol/)
- [RSocket Java](https://github.com/rsocket/rsocket-java)
