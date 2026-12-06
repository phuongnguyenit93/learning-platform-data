# Resume Failures Caused by Lost State or Insufficient Buffers

## Context: Reconnect Succeeds, Yet the Old Session Cannot Continue

RSocket Resume enables two peers to restore a session after a transport interruption. When Resume succeeds, active interactions can continue and missing frames are retransmitted based on protocol positions. This mechanism is useful for long-lived streams, mobile connections, and realtime applications that must withstand brief network drops.

Resume is conditional. Both client and server must support it, enable Resume, and retain enough state from the prior session. If either side loses the session, no longer recognizes the token, evicts the frame buffer, or has gaps in retained frames, the server can reject the attempt with **ERROR[REJECTED_RESUME]**.

This differs from TCP/WebSocket failing to connect. A new transport may open cleanly while the protocol cannot resume the prior session. In that case, the client must stop attempting Resume for that session, open a new session, and let the application recover business state via cursors/checkpoints if the data source supports it.

This lesson provides a diagnostic procedure using logs and frame positions, ways to find the cause of lost session state or missing frames, buffer estimation, Resume store verification, and safe fallback design.

## 1. Identify the Exact Failure Type

Before changing timeouts or increasing buffers, determine which stage failed.

| Symptom | Likely meaning | First check |
|---|---|---|
| DNS, connect refused, connect timeout | New transport has not connected to the server | DNS, service discovery, firewall, load balancer, and port |
| TCP/WebSocket connects, yet receives REJECTED_RESUME | Server received RESUME, yet cannot continue the prior session | Token, session lookup, session expiry, and frame retention |
| RejectedResumeException in RSocket Java | Server rejected Resume per protocol | Read server reason; inspect state and frame positions |
| ConnectionErrorException or connection-level failure | Connection terminated during setup or Resume | Protocol frame, version, server logs, and transport |
| Resume succeeds, yet duplicate payloads arrive | Frames replayed or application re-executed side effects | Event ID, idempotency, and application checkpoint |
| Resume succeeds, yet stream stops emitting | Session resumed, yet source/application interaction is no longer active | Handler lifecycle, broker subscription, and business state |
| Reconnect opens new session, yet data is missing | Application restarted at wrong cursor or source lacks replay | Checkpoint, event log, and snapshot/resync |

REJECTED_RESUME is a connection-level error, not a per-route error. The protocol specifies that the client must not continue attempting Resume with the same session after receiving ERROR[REJECTED_RESUME]. Repeatedly retrying the same token only adds load and noisy logs; switch to creating a new session instead.

### Distinguish Resume from Standard Reconnect

In RSocket Java, RSocketConnector.resume(Resume) enables Resume on the client; the server must also enable Resume. RSocketConnector.reconnect(Retry) is the mechanism for reconnecting via a new connection. These two options are mutually exclusive in the API described in RSocket Java 1.1.5; when both are configured, Resume takes precedence.

Standard reconnect does not automatically restore in-flight streams and frames from the old session. The application must establish new interactions and recover data per its own contract. Never treat a successful connect call as proof that Resume succeeded.

## 2. Resume Requires State on Both Sides

Resume is not merely cloning a transport connection. It requires protocol state accumulated before and during the connection drop.

Within a session, each side tracks sent and received frame positions. Frames whose positions participate in Resume are retained in a store for potential retransmission. On reconnect, the client sends RESUME with the original SETUP token and the frame positions it still knows.

These positions are protocol implied positions, not stream sequence numbers or business offsets. Per the protocol, REQUEST, CANCEL, ERROR, and PAYLOAD frames advance the implied position; other frame types do not increment implied position. Therefore, do not substitute event sequences or database payload counts for frame positions when investigating Resume.

The server must verify:

1. Whether the token identifies an existing session.
2. Whether the server still holds all frames needing retransmission after the client's last received position.
3. Whether the client still holds all frames needing retransmission after the server's last received position.
4. Whether positions are valid and contiguous for the prior session.

If both sides hold sufficient state, the server can send RESUME_OK. If continuation is impossible, the server can send ERROR[REJECTED_RESUME].

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    participant CS as Client Resume Store
    participant SS as Server Resume Store

    C->>CS: Retain sent/unacknowledged frames
    S->>SS: Retain sent/unacknowledged frames
    Note over C,S: Transport interrupted
    C->>S: Open new transport + RESUME(token, positions)
    S->>SS: Look up session and retained frames
    S->>C: Validate positions retained by client
    alt Both sides have full contiguous frame ranges
        S-->>C: RESUME_OK(server position)
        S-->>C: Retransmit missing frames
        C-->>S: Continue session
    else Missing session or frames
        S-->>C: ERROR[REJECTED_RESUME]
        Note over C,S: End Resume attempts for old session
    end
~~~

The Resume protocol assumes both peers preserve state across the disconnection window. It does not assume a peer can lose all state and rebuild the session from the resume token alone. That is why process restarts with heap-only stores usually break Resume.

## 3. Understand Frame Positions in RESUME

RESUME carries the session identification token and bidirectional frame positions. Two key fields in RESUME are:

- **Last Received Server Position:** the last position the client received from the server.
- **First Available Client Position:** the earliest client-side frame position the client still retains for retransmission.

The server also tracks its own frame position and the latest position received from the client. RESUME_OK returns the last position the server received from the client.

Illustrative example:

| Information | Assumed value | Meaning |
|---|---:|---|
| Client received from server | 900 | Client received contiguously through server frame 900 |
| Client retains sent frames from | 420 | Earliest client frame still available for retransmission |
| Server received from client | 418 | Server received contiguously through client frame 418 |
| Server retains sent frames from | 880 | Earliest server frame still available for retransmission |

In this example, the server must hold frames from 901 onward if it sent them before the drop. The client must hold frames from 419 onward if the server has not received them. The numbers only illustrate relationships; exact values and formatting depend on the implementation.

### Why Even a Small Gap Breaks Resume

Frame positions are implied positions ordered by frame sequence, not arbitrary business offsets. If a store drops one frame in the middle of the retransmission range, the peer cannot pretend subsequent frames still form a contiguous sequence.

A store might hold the newest frames while missing an older frame. That is still insufficient for Resume. Data recency does not substitute for frame-range contiguity.

In RSocket Java 1.1.5, ResumableFramesStore.resumeStream() emits stored frames in order; the contract requires the publisher to terminate with an error if frames are non-contiguous. This is an important clue when inspecting custom stores or implementation logs.

## 4. Cause Group A: Server No Longer Recognizes the Session

### 4.1 Server Process Restarted

If Resume state resides only in memory, a server restart wipes:

- The mapping from resume token to session.
- Unacknowledged frame buffers.
- Sent/received frame positions.
- Interaction state needed to continue the session.

The client still holds the old token and can open a new transport, yet the restarted server has no data to locate that session. A syntactically valid token does not mean session state still exists.

**How to check:**

1. Compare the server restart timestamp with the client disconnect timestamp.
2. Verify whether the node receiving RESUME is the same node that handled the initial SETUP.
3. Verify whether the Resume store is in-memory or backed by persistence/shared storage.
4. Check whether sessions were cleaned up during shutdown.
5. Correlate session-created, session-expired, session-disposed, and resume-rejected logs.

If business requirements demand surviving process restarts, an in-memory store cannot meet that requirement. You need an implementation capable of recovering session state or application-level recovery from a durable source.

### 4.2 Client Reconnected to a Different Node

In a cluster, a load balancer can route the new transport to another node. If the session exists only in the original node's memory, the new node cannot continue the session.

| Scenario | Possible outcome |
|---|---|
| Reconnects to same node, session valid | Resume can succeed |
| Reconnects to different node, no shared state | Session not found |
| Reconnects to different node, shared store holds full state | Resume can succeed if supported by implementation and state is consistent |
| Old node died, shared store only saved token | Insufficient to restore frames/session |
| Old node alive, yet session expired | Resume rejected |

Sticky sessions only improve the odds of returning to the same node while it remains healthy. They do not restore state after the owner node dies. If cross-node Resume is required, implement a state-sharing/recovery mechanism compatible with the implementation.

### 4.3 Session Expired

Resume sessions have their own lifetime. Servers do not keep sessions indefinitely after a transport disconnects.

If the client retries after the session has been cleaned up, the token is no longer recognized. Compare:

- Server session duration.
- When the client began reconnecting.
- Retry backoff, retry count, and max elapsed time.
- TTL of the session directory or shared store.
- Cleanup policy when keepalive or transport closes.

The client's retry window must fit inside the server's session retention window while remaining wide enough for real reconnection latency. Increasing client retry duration without increasing server retention will not make Resume succeed.

### 4.4 Token Mismatch or Modification

The resume token must match the token from the initial SETUP. Common mistakes:

- Client generates a fresh token on each retry.
- Client uses a token from a different connection.
- Session directory overwrites tokens due to collisions.
- Token is truncated, mis-encoded, or altered during storage/retrieval.
- Token is invalidated by security policy.
- Multiple connections unexpectedly share the same token.

Treat tokens as opaque data. Never parse or mutate token contents unless specified by the implementation. In logs, record only a fingerprint/hash sufficient to correlate client and server; never log raw tokens since tokens can allow session hijacking.

### 4.5 Peers No Longer Share Session Configuration

Resume assumes session protocol settings remain compatible between SETUP and RESUME. Changes that can invalidate continuation include:

- Incompatible protocol versions.
- Changed data MIME type.
- Changed metadata MIME type.
- Payload encoding/decoding changes between application versions.
- Mismatched Resume configuration between client and server.
- Session restored by new code whose format is incompatible with old state.

During rolling deployments, preserve configuration and format compatibility across the entire Resume window. If compatibility cannot be maintained, reject Resume cleanly and open a new session with the updated protocol/application version.

## 5. Cause Group B: Buffer No Longer Holds Enough Frames

### 5.1 Buffer Too Small for Emission Rate

Suppose a server emits data at a high continuous rate. When the transport drops, the peer cannot receive new frames; the server must buffer sent frames for retransmission. If the buffer holds only a few seconds of data while the client stays offline longer, older frames may vanish from the store.

A rough estimate of required retention capacity:

\[
B \approx R \times T \times F
\]

Where:

- \(B\): estimated buffer size for one direction.
- \(R\): retained frame byte rate per second.
- \(T\): maximum outage duration to tolerate.
- \(F\): headroom factor for bursts, metadata, and overhead.

For example, one direction averaging 2 MB/s, needing to tolerate a 20-second outage with a 1.5 headroom factor:

\[
B \approx 2 \times 20 \times 1.5 = 60\ \text{MB}
\]

This estimates one session in one direction. Calculate client-to-server and server-to-client separately, then multiply by concurrent sessions. In practice, keepalives and peer-received positions allow frames to be released earlier; however, until acknowledgements arrive, budget conservatively.

Never apply a single buffer number to every workload. Large payloads, long metadata, traffic bursts, and concurrent connection counts all drive memory requirements.

### 5.2 Buffer Eviction or Overflow

Once the store hits its limit, the implementation may fail to keep all necessary frames. Exact behavior depends on the implementation: refusing to store frames, terminating the session, rendering Resume impossible, or failing at replay time.

Never assume buffers grow infinitely or evict old frames while still permitting Resume. Once the oldest frame in the needed retransmission range is evicted, Resume cannot restore a contiguous stream.

**How to check:**

- Per-session and total store capacity.
- Frame bytes written vs. frame bytes released.
- Number of times the store hit capacity.
- Oldest and newest retained frame positions.
- Count of cleaned-up or evicted sessions.
- Actual client offline duration versus actual frame rate.

### 5.3 Incomplete or Out-of-Order Frame Writes in Store

Custom Resume stores must obey the implementation's contract. Common bugs:

- Writing frames asynchronously yet reporting completion before durability.
- Writing frames from multiple threads without preserving order.
- Dropping a frame when a queue is full.
- Advancing frame position before the frame is persisted.
- Releasing frames using an incorrect peer-received position.
- Restoring stores from inconsistent snapshots.
- Mixing sessions or directions when storing frames.

A store with sufficient byte capacity can still fail Resume if frames are out of order. Resume requires both frame contents and exact frame positions.

### 5.4 KEEPALIVE Position and Frame Release

KEEPALIVE frames can carry the peer's received frame position. Implementations use this to release peer-acknowledged frames from the retransmission buffer.

If KEEPALIVE frames are dropped, blocked, or spaced too far apart, stores retain frames longer than expected and consume extra memory. Conversely, if a store releases frames ahead of what the peer actually received, Resume will be missing frames.

Check simultaneously:

- KEEPALIVE interval and max lifetime.
- Proxy/load balancer idle timeouts.
- Keepalive timeout or connection close logs.
- Frame positions received from the peer.
- The store's releaseFrames policy.

KEEPALIVE position is protocol metadata for managing frame retransmission. It is not an application ACK and does not prove a business database transaction committed.

## 6. Cause Group C: Both Sides Have State, Yet Positions Are Non-Contiguous

This is the hardest group to spot because the token exists and the store contains data.

Signs include:

- Resume store locates the session, yet the replay stream errors.
- Oldest retained frame position exceeds the position the peer needs replayed.
- Newest frame position mismatches the expected implied position.
- Client store holds frames with a gap.
- Server store restored from a snapshot missing frames.
- One node wrote frames while another node read an out-of-sync replica.

### Inspect Frame Ranges in the Store

For each session and direction, compare:

| Value | Diagnostic question |
|---|---|
| Last received position | Up to which position did the peer receive contiguously? |
| First available position | From which position onward can the store still replay? |
| Current frame position | What is the latest recorded frame position? |
| Implied position | What is the current logical stream frame position? |
| Oldest retained frame | What is the oldest unreleased frame? |
| Newest retained frame | What is the newest frame in the buffer? |

If supported by custom stores, inspect framePosition(), frameImpliedPosition(), and resumeStream(). Read the replay stream in tests or controlled diagnostic tools to verify contiguity; never dump sensitive payloads into production logs.

### Never Patch Positions Manually to Force Resume

Never increment or decrement positions to make two sides look aligned. Position is part of protocol state. Skipping a gap causes peers to misinterpret new frames as old ones or vice versa, corrupting streams and causing duplicate or lost side effects.

When a gap is detected, mark the session unresumable, preserve logs/metrics for investigation, and fall back to application recovery from checkpoints. Never mutate live state directly in a shared store unless using a dedicated, tested recovery procedure.

## 7. Ordered Diagnostic Procedure

Use this workflow to isolate causes without changing multiple parameters at once.

~~~mermaid
flowchart TD
    A["Client loses transport"] --> B["Can open new transport?"]
    B -->|No| C["Check DNS, route, proxy, TLS, and port"]
    B -->|Yes| D["Client sends RESUME with old token"]
    D --> E["Does server recognize session?"]
    E -->|No| F["Check token, owner node, restart, and TTL"]
    E -->|Yes| G["Do both sides have contiguous frames?"]
    G -->|No| H["Check buffer limit, eviction, store gap, and positions"]
    G -->|Yes| I["Check protocol/config compatibility and ownership race"]
    F --> J["REJECTED_RESUME: stop retrying old session"]
    H --> J
    I --> J
    J --> K["Create new session"]
    K --> L["Resubscribe from application checkpoint/cursor"]
    L --> M["Deduplicate and resume business ACKs"]
~~~

### Step 1: Record Timestamps and Nodes

Gather:

- Masked/anonymized client ID or subscription ID.
- Session fingerprint, never the raw resume token.
- Node handling initial SETUP.
- Node receiving RESUME.
- Transport disconnect timestamp and reconnect timestamp.
- Application, RSocket Java, and protocol configuration versions.
- TCP or WebSocket transport.

If the node receiving RESUME differs from the original node, check affinity or shared store first.

### Step 2: Check Token and Session Lookup

Verify that the token sent in RESUME matches the initial SETUP token. Inspect the session directory, TTL, cleanup logs, and token-to-owner mapping.

If the server cannot find the token, causes include wrong token, expired session, process restart, or target node lacking state. Do not enlarge frame buffers while the server cannot even locate the session.

### Step 3: Check Expiration Windows

Compare reconnection time against server session duration. Account for total retry duration including backoff, jitter, DNS, TLS handshake, and load balancer wait times.

If the session expired, increasing session retention only helps when business requirements truly demand longer Resume windows and the cluster has capacity to retain state.

### Step 4: Inspect Frame Stores on Both Sides

Collect frame position, implied position, oldest/newest retained frames, and store occupancy. Confirm the store was not disposed, cleaned up, or evicted before RESUME arrived.

For custom stores, test contiguity of resumeStream() and verify ordered frame write/release operations.

### Step 5: Check Configuration Compatibility

Compare client and server for:

- Resume enabled on both sides.
- Protocol version.
- Data MIME type and metadata MIME type.
- Payload serialization format.
- Session duration and buffer limits.
- Node/cluster identity and session ownership.
- Cleanup, retry, and keepalive policies.

### Step 6: Decide Between Resume and Application Recovery

If state is intact and the interruption was purely transient transport loss, the client can proceed under implementation retry policy. Once ERROR[REJECTED_RESUME] is received, session state is lost, or an unrecoverable frame gap occurs, switch to a new session and recover business state from a durable cursor/checkpoint.

## 8. Diagnosing Resume Stores in RSocket Java

RSocket Java 1.1.5 places Resume types in package io.rsocket.resume. Key types include:

- ResumableFramesStore: contract storing frames required for Resume.
- InMemoryResumableFramesStore: in-memory frame store implementation.
- ClientRSocketSession and ServerRSocketSession: manage sessions on each side.
- ResumableDuplexConnection: connection wrapper supporting Resume.

RSocketConnector.resume(Resume) enables Resume on the client. RSocketServer.resume(Resume) enables Resume on the server. Neither enables Resume by default unless configured.

### Operations to Observe

ResumableFramesStore defines key operations:

| API | Diagnostic purpose |
|---|---|
| saveFrames(Flux<ByteBuf>) | Saves outbound frames for potential replay |
| resumableFrameReceived(ByteBuf) | Records received frames and advances implied position |
| releaseFrames(long) | Frees frames acknowledged by the peer |
| resumeStream() | Reads stored frames sequentially for replay |
| framePosition() | Local frame position |
| frameImpliedPosition() | Implied frame position |

resumeStream() must signal an error if frames are non-contiguous. This is a critical check for custom stores.

### Why In-Memory Stores Do Not Survive Process Restarts

InMemoryResumableFramesStore stores data inside process memory. When the process stops, that data and related mappings vanish. Client Resume settings cannot reconstruct server frame buffers after a restart.

Surviving node restarts requires a storage/session manager able to restore full state matching the exact RSocket Java version's contract. Saving only the resume token in Redis or a database is insufficient: the implementation also needs frames, positions, ownership, and session lifecycle state.

### Handle ByteBuf Carefully

RSocket Java uses Netty ByteBuf for frames. Custom stores must obey reference-counting rules:

- Retain/copy frames properly when storing beyond callback lifetimes.
- Release frames the exact number of times once no longer needed.
- Never emit an already-released buffer.
- Never mutate buffer contents shared with peers or other pipelines.
- Ensure replayed frames match the exact byte contents and order originally saved.

Reference-counting bugs cause use-after-release errors, memory leaks, or corrupt frames. When in doubt, enable Netty leak detection in tests and test the store standalone before cluster deployment.

### Never Use Internal APIs to Patch State

Classes in io.rsocket.internal are implementation details. Never rely on them to alter positions or rebuild sessions manually. Use public APIs and SPIs provided by your exact version; when writing a custom store, verify the ResumableFramesStore contract and run version-specific compatibility tests.

## 9. Estimating and Tuning Buffers

Enlarging buffers fixes frame eviction caused by undersized capacity, yet it will not fix lost sessions after restarts or unrecognized tokens.

### Capacity Sizing Procedure

1. Measure actual frame byte rates in each direction.
2. Define the maximum outage duration requiring Resume.
3. Compute data emitted within that window.
4. Add a safety factor for bursts, metadata, and overhead.
5. Multiply by concurrent sessions.
6. Check memory or storage limits per node and across the cluster.

For example, a session averaging 500 KB/s in one direction, needing to survive a 60-second outage with a factor of 2:

\[
B \approx 500\ \text{KB/s} \times 60\ \text{s} \times 2
= 60\ \text{MB}
\]

With 300 concurrent sessions at similar rates, theoretical capacity already reaches roughly 18 GB in that direction. This is a conservative bound assuming frames have not yet been released via peer positions; measure actual distributions and determine how many sessions peak together.

### Trade-offs When Increasing Buffers

| Tuning | Benefit | Cost/risk |
|---|---|---|
| Increase per-session cache size | Retains more frames during longer outages | Higher memory/storage usage |
| Increase session duration | Gives clients longer reconnect windows | Retains state longer, more lingering sessions |
| Increase keepalive frequency | Detects peer state and updates positions sooner | More control frames and traffic |
| Increase max lifetime | Tolerates more delayed keepalives | Slower dead-connection detection |
| Use durable/shared store | Can survive process or node loss depending on design | Higher latency, I/O, consistency, and ops complexity |

Never tweak keepalive interval as a substitute for session retention. Keepalive detects link liveness and can carry frame positions; session duration governs how long state is retained. The two settings solve different problems.

### Set Total Capacity Caps

Budget total memory by session count and load distribution rather than looking at a single session's cache size. Cap:

- Total retained Resume sessions.
- Maximum store size per node.
- Capacity per tenant or client group.
- Inactive session lifetime.
- Alert thresholds before the store fills.
- Cleanup policy when clients never return.

If the system must evict sessions under overload, establish priority policies and explicitly record which sessions lost Resume capability. Never allow silent eviction that misleads operators into thinking Resume is always available.

## 10. Safe Recovery After REJECTED_RESUME

When the server returns ERROR[REJECTED_RESUME], the client must not continue resuming that session. Switch to application recovery.

General workflow:

1. Record the Resume rejection and session fingerprint.
2. Close/dispose the old connection per client lifecycle.
3. Open a fresh RSocket session with SETUP.
4. Re-authenticate and attach required metadata.
5. Re-subscribe to request-stream or request-channel.
6. Send the last committed business cursor/checkpoint.
7. Receive events following that cursor.
8. Deduplicate any events already processed whose prior ACK was lost.
9. Persist checkpoints only after the business transaction commits.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant L as Durable Event Log
    participant DB as Client Database

    C->>S: RESUME(old token)
    S-->>C: ERROR[REJECTED_RESUME]
    Note over C,S: Do not retry RESUME with old session
    C->>S: New SETUP
    S-->>C: SETUP succeeds
    C->>S: REQUEST_STREAM(committed cursor)
    S->>L: Read events after cursor
    L-->>S: Event 501...
    S-->>C: Event 501
    C->>DB: Check event ID, process, and commit
    DB-->>C: Commit succeeds
    C->>S: Application ACK/checkpoint 501
~~~

### Use Business Cursors, Not Frame Positions

Frame positions belong to the old RSocket session. On a new SETUP, never pass an old frame position as the new stream's cursor.

Application cursors must be domain values meaningful to the source: event offsets, partition sequences, change tokens, or snapshot versions. If a source lacks durable cursors, design a durable log or snapshot/resync flow; a new connection alone cannot recover lost data.

### Prevent Duplicate Side Effects

An event may already be processed on the client while the business ACK never reached the server before the transport dropped. On resubscribe, that event may be replayed.

Use stable event IDs and idempotency records. Commit business changes and processed markers in the same transaction; emit application ACKs only after commit. For calls to external systems, propagate idempotency keys downstream or use an outbox/inbox pattern.

For request-response commands with unknown outcomes after a connection drop, never auto-retry side-effecting commands blindly without checking status. Use a command ID/idempotency key to query status or re-execute safely.

## 11. What Not to Do When Resume Fails

| Wrong practice | Why dangerous | Proper approach |
|---|---|---|
| Retrying same resume token infinitely after REJECTED_RESUME | Violates protocol and generates wasted load | Open a new session |
| Increasing buffers when token is not even found | Does not fix session lookup | Check owner node, TTL, and token |
| Saving only tokens without frame state | Cannot replay missing data | Persist full state per implementation |
| Using in-memory store while expecting restart survival | Restarts wipe all in-process state | Durable/shared store or application recovery |
| Routing reconnects to random nodes | Target node may lack the session | Affinity or shared state |
| Skipping frame gaps and forcing positions to match | Corrupts ordering or loses/duplicates frames | Reject Resume and resubscribe |
| Setting session TTL to infinity | Unbounded state and buffer retention | Bound TTL to retry window and resource budget |
| Dropping keepalive interval too low | Excess control traffic and CPU overhead | Size to network/proxy timeouts and load |
| Treating RESUME_OK as business ACK | Does not prove transactions committed | Separate application ACK/checkpoint |
| Blindly retrying commands after connection errors | Side effects may already have happened | Idempotency keys and status checks |
| Logging raw resume tokens or sensitive payloads | Exposes session hijacking and data leaks | Log fingerprints and masked metadata |

## 12. Design Logs and Metrics for Fast Root Cause Analysis

Logging only "Resume failed" makes it nearly impossible to distinguish lost sessions from missing frames. Every Resume attempt should emit a structured record.

Recommended log fields:

| Field | Purpose |
|---|---|
| timestamp | Time of attempt |
| session fingerprint | Correlate session without leaking token |
| client/application version | Spot compatibility changes |
| initial node / current node | Detect cross-node reconnects |
| transport | TCP or WebSocket |
| session age | Check TTL |
| last received server position | Client received position |
| first available client position | Earliest frame client still retains |
| server received client position | Server received position |
| oldest/newest retained frame | Inspect frame range |
| store occupancy / limit | Spot buffer pressure |
| resume outcome | RESUME_OK, REJECTED_RESUME, connection error |
| rejection category | Token missing, session expired, frame gap, store unavailable |

Never log raw resume tokens. Never log payload data or authentication metadata in routine diagnostic logs.

Metrics should track:

- Resume attempts, successes, and rejections.
- Rejections broken down by reason.
- Active retained sessions and expired sessions.
- Frame store bytes and occupancy ratio.
- Frames released, dropped, evicted, or failed to write.
- Resume replay bytes and replay duration.
- Session lookup latency.
- Reconnect duration and retry count.
- Sessions per node and cross-node client transitions.

Alert when Resume rejection rates spike suddenly, stores near capacity, session cleanups surge anomalously, or reconnect latencies exceed retry windows.

## 13. Tests That Reproduce Resume Failures

Do not test only the happy path. Deliberately inject state-loss conditions to verify diagnostics and fallback behavior.

| Scenario | Expected outcome |
|---|---|
| Short network drop, both stores intact | Resume succeeds |
| Client loses store while server keeps state | Resume rejected if client lacks frames to replay |
| Server restarts with in-memory store | Old session gone, cannot Resume |
| Reconnect hits node without session | Session lookup fails or Resume rejected |
| Session exceeds retention | Resume rejected |
| Frame buffer overflows and drops required frames | Resume cannot continue |
| Custom store has frame gap | resumeStream() errors; never pretends replay succeeded |
| Wrong token or token from another session | Server does not recognize session |
| Data/metadata MIME type changes | Refuses to resume old session under incompatible settings |
| Receiving REJECTED_RESUME | Client stops retrying Resume with that token |
| Application recovery from checkpoint | New session resumes from cursor without losing saved events |
| Lost business ACK | Event may replay, yet side effects deduplicate |

### Controlled Fault Injection

An integration test can:

1. Start client and server with Resume enabled.
2. Open a request-stream and receive several payloads.
3. Drop the transport while keeping processes and Resume stores intact.
4. Reconnect and assert RESUME_OK.
5. Repeat while clearing the server-side store.
6. Assert REJECTED_RESUME.
7. Open a new session and resubscribe from an application checkpoint.
8. Assert events replay without producing duplicate side effects.

Another test can configure a tiny buffer cap to force missing frames. Verify logs and metrics record the exact cause rather than only asserting the client caught an exception.

For custom stores, test write ordering, release, recovery, and contiguous replay separately. Run tests with many frames, repeated disconnects, and concurrent load to uncover race conditions.

## 14. Production Incident Troubleshooting Checklist

When receiving Resume failure reports, follow these steps in order:

- [ ] Determine whether it is a transport failure or REJECTED_RESUME.
- [ ] Record initial SETUP node and RESUME-receiving node.
- [ ] Compare session fingerprints without logging raw tokens.
- [ ] Confirm Resume is enabled on both client and server.
- [ ] Check whether the session is still within its retention window.
- [ ] Check whether processes/nodes restarted or deployed.
- [ ] Confirm the token sent in RESUME came from the initial SETUP.
- [ ] Compare protocol versions and MIME types.
- [ ] Check whether frame stores still hold enough data in both directions.
- [ ] Inspect frame positions and replay stream contiguity.
- [ ] Check store occupancy, overflow, eviction, and write failures.
- [ ] Check KEEPALIVE and proxy timeouts.
- [ ] Once REJECTED_RESUME arrives, stop retrying the old session.
- [ ] Create a new session and recover from application cursors/checkpoints.
- [ ] Confirm duplicates are handled idempotently.
- [ ] Preserve metrics and logs to document root cause.

## Conclusion

Resume failures generally stem from two conditions: the server no longer recognizes or cannot restore the prior session, or one side lacks enough contiguous frames to continue. The token only identifies a session; it does not replace session state, frame buffers, or protocol positions.

Diagnose in order: transport, token/session lookup, owner node, session retention, frame positions, buffer capacity, and store contiguity. Separate session duration from keepalive timeouts; increase buffers only when evidence confirms frames were evicted for lack of capacity. For custom stores, audit write order, releases, ByteBuf lifecycles, and contiguous replay contracts.

When receiving ERROR[REJECTED_RESUME], stop retrying the old session. Open a new SETUP and recover business progress from durable cursors/checkpoints using event IDs and idempotency to handle replayed data safely. RSocket Resume restores protocol sessions; applications remain responsible for preserving business progress.

## References

- [RSocket Protocol — Resuming Operation](https://rsocket.io/about/protocol/#resuming-operation)
- [RSocket Java 1.1.5 — RSocketConnector](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocket Java 1.1.5 — RSocketServer](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [RSocket Java 1.1.5 — ResumableFramesStore](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/resume/ResumableFramesStore.html)
- [RSocket Java 1.1.5 — InMemoryResumableFramesStore](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/resume/InMemoryResumableFramesStore.html)
- [RSocket Java 1.1.5 — RejectedResumeException](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/exceptions/RejectedResumeException.html)
