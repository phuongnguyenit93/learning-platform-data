# Impact of server restarts on resume capability

RSocket Resume enables two peers to continue a communication session after a temporary transport interruption. The client can open a new transport and request to continue the old session using a resume token along with received frame position info. This mechanism works only when the required session state remains intact and the peer receiving the request can restore that exact state.

A server restart alters this critical condition. If resume state is kept solely in the process's memory, stopping the process causes the token, frame positions, replay buffer, and stream state to disappear. The client can still send a Resume request, yet the new server lacks sufficient data to continue the old session. When that happens, the application must establish a new session and restore business streams through its own mechanisms.

Therefore, distinguish temporary connection loss from server process loss. Resume generally handles the former well; server restarts require state retention or reconstruction designed at the deployment and application levels.

## 1. What does Resume restore?

Within an RSocket session, two peers exchange frames across streams identified by their own IDs. When the transport breaks, some frames may have been sent without yet being acknowledged by the peer as successfully received. Resume helps both peers determine the acknowledged communication position and retransmit missing frames.

To do that, both sides must maintain session info, typically including:

- A resume token to identify the session to continue.
- Received or acknowledged frame positions in each direction.
- A buffer holding sent frames that must still be retained for replay.
- Session info and protocol state needed to continue active streams.
- Retention duration for the state and agreed-upon resume parameters.

Resume is not simply reopening an old socket. The client creates a new transport and sends a Resume request with session identification and position state. If the server still holds the corresponding session, it can accept and both sides continue exchanging frames from the appropriate position.

~~~text
Client                                      Server
  |                                           |
  |----------- active session ----------------|
  |<-------------- frames --------------------|
  |                                           |
  X  transport interrupted                    |
  |                                           |
  |--------- open new transport ------------->|
  |------ RESUME(token, positions) ---------->|
  |<------------- RESUME_OK ------------------|  if session is still valid
  |<-------- replay missing frames -----------|
  |--------- continue exchange -------------->|
~~~

If the server no longer holds session state or cannot supply the frames needing replay, it cannot continue the old session. The client must handle the rejected or failed Resume.

## 2. Why can a server restart cause Resume to fail?

Many RSocket implementations store session state and replay buffers in the process's memory. While the server runs, this state survives brief TCP or WebSocket transport drops. However, when the server process stops, that memory is reclaimed.

For example:

1. Client and server establish a session with Resume enabled.
2. Server sends several frames to the client and holds required frames in the replay buffer.
3. Network drops before both sides synchronize all receive positions.
4. Server restarts.
5. The new process starts without the old session state.
6. Client sends `RESUME` with the old token.
7. The new server cannot find the corresponding session or buffer and rejects continuation.

Preserving the same IP address, hostname, port, or resume token is not enough to restore the session. The token only identifies the session; it does not contain all the state required to replay frames and restore streams.

| State before restart | State after restart | Resume capability |
| --- | --- | --- |
| Session and buffer only in RAM | New process, empty RAM | Usually cannot Resume the old session. |
| Token persisted durably, but buffer and frame positions lost | Only the token remains | Insufficient data to continue safely. |
| Session state, positions, and replay buffer persisted consistently and recoverable | New process restores full state | Can Resume if supported by implementation and session is unexpired. |
| Client reconnects to another node without shared session state | Target node does not recognize token | Resume is usually rejected. |
| Session retention period expired | State already deleted | Must create a new session. |

Resume is an optional RSocket extension. Both client and server must support and enable it. Even when both sides enable Resume, recovery across restarts still depends on where state is stored and the implementation's restoration capabilities.

## 3. Distinguishing transport interruptions from process restarts

Two situations appear identical on the client—connection lost—but have different consequences for the session:

| Scenario | Server still running? | Session state in RAM | Likely outcome |
| --- | --- | --- | --- |
| Unstable Wi-Fi or mobile network | Yes | Intact | Client can Resume within the retention window. |
| Proxy closes idle connection | Yes | Intact | Can Resume if state and buffer remain. |
| TCP connection reset | Yes | Intact | Can Resume over a new transport. |
| Server process crashes | No | Lost when process terminates | Resume fails without durable state or a valid replica. |
| Server redeployed on another node | Old node stopped | Depends on architecture | Resume works only if the new node can access required session state. |
| Server restarts after session TTL expires | May have restarted | Session expired | Client must create a new session. |

With transient network errors, the server can still keep the session and buffer in memory. When the server restarts, the old process's memory is gone. This is the core distinction when designing a recovery strategy.

## 4. State that must be preserved to Resume after a restart

For a session to continue after a server process is replaced, persisting only the resume token is insufficient. The system must guarantee consistency of protocol state and replay data.

### Resume token and session identification

The token links a Resume request to a previously established session. Tokens should be generated and managed via the implementation's mechanism so they cannot be guessed or leaked. If the token was stored only in RAM, the new server cannot look up the session. If the token was stored in a database while session state disappeared, a successful lookup still cannot replay frames.

### Frame positions

Both peers must know which frames were received and which still need replay. If positions move backward or jump erroneously after a restart, the system can drop or duplicate frames. Therefore, position updates and the buffer must remain consistent; you cannot store a position number without the corresponding data.

### Replay buffer

Unacknowledged frames must be retained until they can be safely discarded. If the buffer is lost during a restart, the server has no content to replay even if the token and positions survive. Buffer size, retention time, and emission rate directly affect how long an outage Resume can tolerate.

### Stream state and application processing

The session also needs protocol state to know which streams are active and how to continue exchanging frames. However, in-memory Java objects such as callbacks, `Publisher` instances, subscriptions to a message broker, transactions, or device listeners are not automatically restored merely by saving frames.

Even if the protocol layer could restore frame positions, the application still needs a way to recreate data sources and business resources after a process restart. For example, a price-tracking stream must re-subscribe to the price source; a job-progress stream must re-read job state from durable storage.

## 5. Controlled server restarts (graceful restart)

Graceful restart lets the server stop accepting new work, allow in-flight interactions a period to finish, and then close sessions and transports. If all streams complete before the process stops, the application may not need Resume for those streams.

A controlled shutdown workflow typically involves:

1. Putting the instance into a draining state so load balancers or service discovery stop routing new requests to it.
2. Stopping acceptance of new interactions per application policy.
3. Giving finite request-responses and streams time to complete within the shutdown timeout.
4. Sending close notices or closing remaining sessions per published policy.
5. Persisting needed business checkpoints before stopping the process.
6. Exiting the process once resources are released.

Graceful restart does not automatically guarantee Resume once the new process starts. If a session is intentionally closed, the client should treat that as session termination and create a new session. If the server stops while sessions still need to continue, Resume state must still be handed off or durably persisted before the old process exits.

With rolling deployments, clarify which node owns each session, whether new nodes can reach old state, and whether draining time covers long-lived streams. Sticky sessions only route clients back to the right node while that node still exists; they do not recover memory lost when a node restarts.

## 6. Abrupt server restarts (crash or host loss)

When a server crashes, loses power, or is forcibly killed by the OS, there is no chance to run a draining workflow. Clients typically detect the failure via transport errors, keepalive timeouts, or request timeouts.

If session state lived only in RAM, the client will not be able to Resume the old session after the server restarts. The application must:

- Recognize that Resume failed or the session no longer exists.
- Discard references to the old session.
- Establish a new RSocket session via `SETUP`.
- Re-subscribe to streams that are still needed.
- Send a cursor, sequence number, or timestamp to continue data from the right business position.
- Deduplicate if the server may replay events already processed prior to the crash.

Do not let clients repeatedly issue Resume requests with the same token once the server confirms the session does not exist. After Resume is definitively rejected, transition to creating a new session under a bounded retry policy.

## 7. Recovering Resume in multi-instance environments

In a cluster, a client may reconnect to a different instance than the one that created the session. If session state exists only locally on the original node, the new node cannot continue that session.

Three common patterns exist:

| Architecture | How it works | Limitations |
| --- | --- | --- |
| Sticky routing | Routes clients back to the node that created the session. | Does not help if that node restarts or disappears. |
| Shared/replicated session state | Nodes can read and restore session state along with the replay buffer. | Requires consistent storage, position synchronization, and ownership handling. |
| Application-layer reconnect | Creates a new session on any node and re-subscribes to streams using a business cursor. | Does not continue the exact old protocol session; requires recovery and deduplication logic. |

To support Resume across nodes or restarts, the shared store must persist sufficient data and the implementation must support restoring from that store. Adding Redis or a database to the stack does not automatically make RSocket Resume distributed. Verify explicitly whether your library supports persistence/replication for sessions and replay buffers.

Without durable state transfer support, the safe and practical choice is usually opening a new session on reconnect and recovering streams at the application layer. For many realtime systems, cursors and durable event logs are easier to operate than trying to serialize an entire process's reactive state.

## 8. Resume timeout, buffer, and outage duration limits

Resume can succeed only while session state remains retained. Setting timeouts too short costs clients the chance to recover after brief network instability. Setting timeouts too long forces the server to keep sessions and replay buffers longer, consuming memory or storage.

Parameters to balance:

- Session duration: how long the server keeps session state after transport loss.
- Replay buffer size: the number of frames or bytes kept for replay.
- Data emission rate: faster streams fill the buffer sooner.
- Outage duration: the client must reconnect before state expires or needed frames leave the buffer.
- Concurrent sessions: total required storage scales with client count and stream count.

For example, if a session emits an average of 200 KB per second and needs to retain data for a 30-second outage, the theoretical buffer may require about 6 MB for that session, excluding overhead. With 500 sessions at the same load, total capacity can reach around 3 GB. This estimates only payload volume; also measure frame overhead, metadata, memory structures, and how the implementation stores buffers.

If the replay buffer fills or needed frames are evicted, Resume can fail even though the session token is still within its expiration window. Hence, TTL and buffer size must be designed together.

## 9. Resume and business recovery are two separate layers

Resume restores frame transmission for an RSocket session. Business recovery restores the semantic meaning of the data and work the application is performing. These two layers are related, but neither replaces the other.

For example, a client tracking job progress:

- A successful Resume lets frame exchange continue in the old session if protocol state remains intact.
- If the server process restarts and Resume fails, the client opens a new session.
- The client sends <code>jobId</code> and <code>lastSeenSequence</code> to ask the server to replay progress from the last received position.
- The server reads the durable event log and emits events with sequences greater than the cursor.
- The client ignores events whose sequences have already been processed to avoid duplicate updates.

Business payload example:

~~~java
public record JobProgressRequest(
    String jobId,
    long lastSeenSequence
) {}

public record JobProgressEvent(
    String jobId,
    long sequence,
    String status,
    int percent
) {}
~~~

A handler can use the cursor to create a new stream:

~~~java
@MessageMapping("jobs.progress.resume")
public Flux<JobProgressEvent> resumeProgress(JobProgressRequest request) {
    return jobEventStore.readAfter(
        request.jobId(),
        request.lastSeenSequence()
    );
}
~~~

This is an example of business-layer resumption, not frame-level RSocket Resume. The event store must retain data long enough for the client to continue; if the data has expired, the server must return a clear result so the client can load a fresh snapshot or start tracking from the current state.

For commands with side effects such as creating an order or charging money, a client resending a request after losing a session does not guarantee the operation has not already executed. Use an idempotency key or unique transaction ID so the server recognizes duplicate submissions. Protocol resume does not replace business exactly-once guarantees.

## 10. Client workflow when Resume fails after restart

The client should distinguish transient errors where Resume can be retried from cases where the session is lost or unrecoverable:

~~~text
Transport interrupted
       |
       v
Attempt transport reconnect
       |
       v
Send RESUME request
       |
       +---- RESUME_OK ----> Continue old session
       |
       +---- rejected / session does not exist
                    |
                    v
             Discard old session
                    |
                    v
               Send SETUP
                    |
                    v
             New session READY
                    |
                    v
       Resubscribe streams with cursor
                    |
                    v
        Deduplicate by sequence
~~~

Not all Resume errors share the same cause. Network timeouts may be transient; an unrecognized session token or an exhausted replay buffer signals the need to switch to a new session. The client should classify errors by codes and states exposed by the implementation rather than only parsing message text.

A recovery policy typically includes:

1. Retrying Resume for a finite period with backoff and jitter.
2. Stopping attempts with the old token if the peer rejects Resume because the session does not exist or cannot continue.
3. Establishing a new session via `SETUP`.
4. Restoring each stream per the application contract.
5. Capping total retries and setting an overall timeout for the entire recovery process.

## 11. Testing the impact of server restarts

Resume testing should not merely simulate dropping a socket while the server keeps running. Include process restart scenarios to verify whether the system preserves session state as designed.

Suggested test matrix:

| Scenario | Condition | Expected outcome |
| --- | --- | --- |
| Brief transport drop | Server process still running, session and buffer intact | Resume succeeds within configured limits. |
| Prolonged transport drop | Session TTL expired | Resume fails; client creates a new session. |
| Server restart without persistence | Session state only in RAM | Old Resume is rejected; client falls back to `SETUP`. |
| Server restart with supported persistence | State and replay buffer fully restored | Resume can succeed per implementation capabilities. |
| Reconnect to another node without shared state | Target node does not recognize session | Resume fails; switch to a new session. |
| Replay buffer missing needed frames | Token remains, but replay data is missing | Resume cannot guarantee continuation; create a new session. |
| Long-lived stream with cursor | Old session lost, event store still holds data | Resubscribe and continue from cursor. |
| Request with side effects interrupted | Unknown whether server processed it | Safe retry via idempotency key. |

For real restart tests, run the server in an independently stoppable and restartable process or container. Record the resume token, disconnect timestamp, buffer state, `RESUME` outcome, and events received by the client. When testing persistence, confirm data was durably flushed before stopping the process.

## 12. Observability and operations

To diagnose Resume after restarts, monitor:

- Client Resume attempt count and success rate.
- Resume rejections due to missing or expired sessions.
- Fallbacks to fresh `SETUP`.
- Replay buffer size and utilization.
- Number of sessions retained after transport loss.
- Session age at Resume time.
- Recovery time from transport loss until streams become active again.
- Replayed event count, deduplicated event count, and cursor gaps.

Logs should include a session correlation ID or non-sensitive reference code. Never log raw resume tokens because tokens can enable identifying or continuing a session. Protect tokens like credentials: restrict log access, omit from metric labels, and never expose them to end users.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Saving only the resume token | New server recognizes the token but lacks frames/state to continue. | Persist or reconstruct all needed state per implementation capabilities. |
| Assuming enabling Resume covers server restarts | In-RAM sessions vanish when the process stops. | Test process restarts and verify persistence mechanisms. |
| Relying solely on sticky sessions | Client reconnects to the right node, yet that node restarted. | Use state replication/persistence or business-layer fallback. |
| Routing requests to any random node | Target node lacks old session state. | Provide supported shared state or open a new session. |
| Sizing the buffer too small | Needed replay frames are evicted before Resume. | Size buffers from throughput, session count, and outage duration. |
| Retaining sessions too long | Wastes RAM or storage capacity. | Set TTLs, session quotas, and cleanup. |
| Assuming Resume restores Java Publishers | Broker subscriptions or in-process callbacks are lost. | Recreate application sources from durable data and cursors. |
| Retrying non-idempotent commands | Side effects may run twice after falling back to a new session. | Use idempotency keys and deduplication. |

## 14. Takeaways

- Resume continues an RSocket session after a transport interruption based on token, frame positions, and replay data.
- If session state and replay buffers reside only in RAM, a server restart usually causes resuming the old session to fail.
- Persisting the token alone is not enough; positions, buffers, and protocol state must remain consistent.
- Sticky sessions help route back to the right node, but do not restore state lost when a node restarts.
- Resume across restarts or across nodes is viable only when the implementation supports persisting/restoring all necessary state.
- Graceful shutdown can drain streams; it does not automatically ensure sessions will Resume after the new process starts.
- When Resume fails, the client creates a new session and recovers streams using business cursors or sequences.
- Protocol-layer Resume does not replace event stores, deduplication, or business idempotency.
