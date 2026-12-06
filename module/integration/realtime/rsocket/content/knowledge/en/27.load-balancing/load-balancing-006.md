# Impact of Session State and Resume on Switching Servers

## Context: Reconnecting Does Not Mean Resuming the Same Session

RSocket keeps a bidirectional connection open and allows multiple interactions to run concurrently on one connection. In a load-balanced deployment, the load balancer typically picks a node when the client opens the TCP or WebSocket connection. Subsequent RSocket streams are multiplexed on that connection and all go to the selected node.

When the connection drops, the client can reconnect. However, if the new connection is routed to a different node, the new node may not know the old RSocket session, lack the buffer of unacknowledged frames, and not hold the state needed to continue running streams.

RSocket Resume enables two peers to restore a session after a transport interruption, within the bounds of retained Resume state. For Resume to succeed, the node accepting the reconnection must find the corresponding session state. This imposes direct requirements on the load-balancing strategy:

- Route the client back to the exact node owning the session.
- Or share/restore Resume state across nodes consistently.
- If Resume is impossible, create a new session and recover business progress via an application-layer cursor or checkpoint.

This lesson distinguishes connection affinity, RSocket session state, and application state; explains the Resume flow when a client switches backends; compares sticky sessions against shared state; and shows how to design failover, timeouts, rolling deployments, and testing.

## 1. Distinguishing Connection, RSocket Session, and Application State

Three layers of state have different lifecycles and recovery mechanisms.

| Layer | Contents | Lifetime Scope |
|---|---|---|
| Transport connection | Open TCP socket or WebSocket, peer address, and network state | From connect until transport closes |
| RSocket session | Resume token, frame positions, send/receive buffers, and interaction state needed for Resume | While the session remains valid |
| Application state | User identity, subscriptions, cursors, checkpoints, transactions, in-flight work | Per application contract and storage |

A transport connection can close while the RSocket session still remains resumable. Conversely, the session can expire even though the client can still open a new transport connection.

An RSocket session is also not a snapshot of all Java application state. Resume does not automatically restore:

- Objects in the old node's heap.
- An open database transaction.
- Subscriptions to Kafka or a broker if those subscriptions existed only inside the old process.
- Node-local requester registries or caches.
- Partially executed business work whose state has not been persisted.
- Checkpoints the application has not durably written.

Those states must be managed separately. Thus, an HA design must answer two questions: can the protocol session be resumed, and if not, where can the application resume business processing?

## 2. Load Balancers Select Nodes at the Connection Level

A single RSocket connection can carry many request-response, fire-and-forget, request-stream, and request-channel interactions. With a standard TCP proxy or WebSocket proxy, the load balancer picks a backend when establishing the transport connection.

~~~mermaid
flowchart TD
    C["RSocket Client"] --> LB["Load Balancer"]
    LB -->|Connection A| N1["Node A"]
    LB -->|Connection B| N2["Node B"]
    N1 --> S1["Multiple RSocket streams on connection A"]
    N2 --> S2["Multiple RSocket streams on connection B"]
~~~

Streams on the same connection are not automatically split across different nodes. They are multiplexed over the connection and processed by the peer at the other end of that connection.

This has several consequences:

- Load balancing usually happens when creating a new connection.
- A long-lived connection can pin load onto the original node for a long time.
- Connection count does not fully reflect CPU load, stream count, or throughput.
- When a connection drops and the client reconnects, the load balancer may select a different node.
- Selecting a different node does not automatically transfer session state from the old node.

Do not treat a TCP load balancer as an individual RSocket route router. Distributing individual interactions across multiple backends requires a protocol-aware proxy or gateway architecture with an appropriate session management model.

## 3. What Happens When a Client Reconnects and Sends RESUME?

When Resume is enabled and the transport is interrupted, the client can open a new transport and request to continue the old session. Both peers use the resume token and frame positions to determine what state the peer has already received.

General flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant LB as Load Balancer
    participant A as Node A
    participant B as Node B

    C->>LB: Initial connection
    LB->>A: TCP/WebSocket connection
    C->>A: SETUP + Resume configured
    A-->>C: Session active
    C->>A: Multiple RSocket interactions
    Note over C,A: Transport interrupted
    C->>LB: Open new transport and request RESUME
    LB->>B: Select different backend
    C->>B: RESUME token + frame positions
    B->>B: Look up session state
    alt B has valid Resume state
        B-->>C: RESUME_OK
        B-->>C: Replay missing frames
        C-->>B: Continue session
    else B lacks session state
        B-->>C: RESUME_REJECTED or Resume error
        C->>LB: Create new session
        C->>B: New SETUP and business recovery
    end
~~~

Resume is more than TCP reconnect. The client must send protocol-level Resume information; the server must locate the matching session and hold enough state to continue.

If node B lacks node A's session state, it cannot reconstruct buffers and frame positions merely from a token resent by the client. In that case, Resume is rejected or cannot complete. The client must handle that result with an appropriate fallback.

### Which Frames Can Be Replayed?

Resume uses the frame positions received by each peer to identify what data needs retransmission. Frames still in the Resume buffer and not yet acknowledged at the protocol layer by the peer can be replayed.

This is protocol-level recovery. It does not mean every event has been committed to the consumer's database. A payload may have reached the application, yet the process crashed before committing; or the application committed, yet frame reception state was not preserved as expected during a failure. Therefore, business data still requires event IDs, idempotency, and checkpoints if losing or duplicating side effects is unacceptable.

## 4. State Required for Successful Resume

A session may need to retain information such as:

- Resume token identifying the session.
- Sent and received frame positions in each direction.
- Buffer of sent frames not yet acknowledged by the peer.
- Information needed to continue open interactions.
- Timeout state, session duration, and buffer limits.
- Other protocol state used by the implementation to restore the session.

Exact data structures depend on the RSocket implementation. Applications should never create a naive record holding only the token and assume full session state has been backed up.

### Default Resume Store vs. Shared Store

If the Resume store resides only in node memory, a session can only resume when a reconnect returns to the node still holding that state and before the state expires.

To support reconnecting to a different node, the implementation needs a mechanism to share or restore Resume state across nodes. Some implementations expose an SPI or extension to replace the Resume store; shared-store support and exact data requirements depend on the version.

A shared store must retain everything the implementation requires, not just a token-to-node mapping. If session buffers or frame positions are not shared properly, the target node still cannot Resume safely.

### Consistency Requirements for Shared State

A shared store must handle concurrent operations properly:

- Writing new frames and updating send positions.
- Recording frames received by the peer.
- Evicting acknowledged data.
- Reading and restoring the session upon reconnect.
- Preventing two nodes from claiming ownership of the same session simultaneously.
- Expiring sessions and freeing buffers.

If asynchronous replication causes node B to read stale state, B may replay missing or wrong frames. If two nodes process the same token concurrently, they can overwrite each other's state. Atomic ownership or leases, ordered updates, and proper fencing policies are required.

Never build a custom shared Resume store out of a simple key-value table without fully understanding the implementation's contract. The Resume store is part of protocol state, so consistency bugs can cause failures harder to recover from than a failed reconnect.

## 5. Strategy 1: Sticky Sessions or Connection Affinity

Sticky sessions attempt to route reconnects from the same client back to its original node.

Example:

~~~mermaid
flowchart LR
    C["Client A"] --> LB["Load Balancer"]
    LB -->|Affinity key A| N1["Node A"]
    C2["Client B"] --> LB
    LB -->|Affinity key B| N2["Node B"]
~~~

If Node A is still running and retains the session state, a client reconnecting to Node A has a chance to Resume successfully without sharing state across nodes.

### Ways to Create Affinity

Depending on transport and infrastructure, you can use:

- Cookie affinity for WebSocket handshakes if cookies are preserved across reconnects.
- Hashing by source address or a stable identifier visible to the proxy.
- TLS client certificate identity if the proxy can leverage authenticated identities.
- A routing key at the gateway or service discovery layer.
- A session directory mapping a session identifier to its owning node.

Not every method fits every transport. With a standard TCP proxy, the load balancer cannot see HTTP cookies. With WebSocket, cookies can be used during the handshake, whereas the resume token travels inside RSocket frames after the WebSocket has upgraded. A standard HTTP proxy cannot inspect the token inside frames to choose a backend unless it understands the RSocket protocol.

Source IP hashing also has limitations: many clients may share a NAT, IP addresses change across network transitions, and a group of clients can skew load onto one node.

### Sticky Sessions Do Not Solve Node Failure

If Node A dies, affinity may still try sending the client to A or route it to another node, yet the new node lacks session state. Sticky sessions only help reconnects return to the owner while the owner is alive.

Thus, sticky sessions reduce the probability of cross-node session movement; they are not a full HA mechanism. You need fallback application recovery and potentially shared state to survive node loss.

## 6. Strategy 2: Shared or Replicated Resume State

In this model, nodes access shared Resume state. A client reconnects to Node B; B looks up the session by token, reads frame positions and buffers, and continues the session if the state is still valid.

~~~mermaid
flowchart TD
    C["Client"] --> LB["Load Balancer"]
    LB --> A["Node A"]
    LB --> B["Node B"]
    A <--> R["Shared Resume Store"]
    B <--> R
    A -->|Persist session state| R
    B -->|Restore session state| R
~~~

Benefits:

- Clients can reconnect to different nodes.
- Node failures depend less on session state in the old node's heap.
- Draining or replacing nodes during rolling deployments is easier.
- Distributing new connections is more flexible.

In return, shared state adds latency, consistency, availability, and storage requirements. Every frame may increase reads/writes or buffering depending on the implementation. If the shared store becomes a bottleneck or fails, cluster-wide Resume capability is also affected.

### Not Every Shared Store Is Compatible

Verify whether your RSocket implementation permits customizing the Resume store, what data must be persisted, and what configurations nodes must synchronize. With RSocket Java, inspect the `ResumeStore`/`ResumeStoreFactory` APIs of your exact version before building a custom store.

Do not assume any Redis or database instance can act as a Resume store just by storing the resume token. The store must satisfy the implementation's semantics for frame buffers, positions, and session lifecycles.

### Conditions for Safe Sharing

- All nodes are compatible on protocol version and Resume state format.
- Resume tokens cannot collide or mis-map across sessions.
- A session has only one active owner at a time, or the store enforces safe coordination.
- Position and buffer writes are consistently ordered.
- Session expiry is enforced consistently across the cluster.
- Capacity limits exist for buffers and session counts.
- When the store loses data or is unavailable, clients have a clear fallback path.

## 7. Strategy 3: Routing Reconnects to the Session Owner

Another architecture maintains a session directory:

| Field | Purpose |
|---|---|
| session key/token reference | Safely identifies the session |
| owner node | Node currently holding the session |
| lease/heartbeat | Verifies the owner is still alive |
| expiresAt | Expiration time of the mapping |
| generation/fencing token | Prevents an old owner from continuing to write after replacement |

When a client reconnects, a routing component looks up the owner and forwards the connection to that node.

This can be combined with sticky sessions. If the owner is alive, reconnects return to that node. If the owner has died, the directory marks the owner invalid and takes one of two paths:

1. Restore the session from shared Resume state on a new node.
2. Reject Resume and require the client to create a new session, then recover business work via application checkpoints.

### Limitations of Standard Proxies

The resume token resides inside the RSocket protocol, not as a default HTTP header understood by every load balancer. A standard TCP proxy or WebSocket reverse proxy cannot read and route on the token itself without terminating/parsing the protocol.

If using a protocol-aware gateway to read tokens, protect the token, avoid logging it, restrict access, and ensure the gateway does not break TLS or frame semantics. You can use a separate routing key issued at the connection layer if the architecture supports it, provided that key is authenticated and securely bound to the session.

## 8. Resume and Application Recovery Solve Two Different Problems

Resume continues a protocol session and replays frames still in Resume state. Application recovery restores business work when the session cannot continue or when the application must verify committed data.

| Situation | RSocket Resume | Application Recovery |
|---|---|---|
| Brief TCP drop, session still holds state | Can continue session | May avoid creating new subscriptions |
| Reconnect to another node lacking session state | Fails | Open new session and read from checkpoint |
| Old node dies, state was memory-only | Cannot recover on another node | Recover if event log/checkpoint remains |
| Client committed event but business ACK lost | Resume does not prove commit | Deduplicate event and resend ACK |
| Session expires | Cannot resume old session | Resubscribe from cursor/checkpoint |
| Application handler or broker consumer restarts | Does not automatically restore business objects | Reinitialize from durable state |

A resilient design usually combines both:

1. Use Resume to handle brief transport interruptions.
2. Use application checkpoints to continue when Resume is no longer possible.
3. Use event IDs and idempotency to tolerate duplicates.
4. Use a durable event log or cursor-capable source to replay data.
5. Never treat protocol Resume as an exactly-once guarantee for business side effects.

For example, a client is reading events up to offset 500. Transport drops and reconnects to a different node. If Resume succeeds, the session continues by frame positions. If Resume fails, the client opens a new request-stream using its committed application cursor, say offset 497. Events 498–500 can be replayed; the client deduplicates and only advances its checkpoint after the transaction commits.

## 9. Resume Retention, Buffers, and Reconnect Windows

Resume can succeed only while session state still exists and holds enough data to continue. Configure explicit bounds:

- **Session duration:** how long a session is kept after transport disconnects.
- **Stream timeout:** how long a stream may wait or live per implementation policy.
- **Resume buffer capacity:** how many bytes or frames can be retained for replay.
- **Keepalive interval:** cadence for checking peer liveness.
- **Reconnect retry window:** how long the client keeps attempting to reconnect.
- **Store retention:** how long a shared store retains session state.

Bounds must align. If the client retries for 10 minutes while the server retains sessions for only 2 minutes, most retries will fail to Resume. If sessions are held too long, buffers and metadata across many sessions can exhaust memory or store capacity.

### Buffer Estimation

A rough estimate for the send buffer is:

\[
B \approx \lambda \times \bar{s} \times T
\]

Where:

- \(\lambda\): rate of frames or payloads generated per second.
- \(\bar{s}\): average size per frame.
- \(T\): duration data must be retained for Resume.

For example, if one session produces 100 payloads/second averaging 2 KB each and retains data for 30 seconds, the theoretical buffer is roughly 6 MB for that session, excluding overhead and metadata. 1,000 sessions at this rate could require about 6 GB if every session holds its maximum buffer. Measure with real workloads and enforce caps, since not every frame sits in the buffer simultaneously.

### When the Buffer Fills Up

If the peer stays disconnected too long or produces data faster than acknowledgments arrive, the buffer can hit its limit. Depending on policy, the implementation may reject more data, terminate the session, or make Resume impossible. Never assume the buffer grows without limit.

Applications need metrics for buffer occupancy, sessions approaching limits, Resume rejections, and fallback recoveries.

## 10. Configuring Client, Server, and Load Balancer

Resume must be configured on both peers per implementation APIs and capabilities. The client must enable Resume and reconnect under a retry policy; the server must retain session state long enough and supply an appropriate Resume store.

API names and custom store creation vary across RSocket Java versions. Check the Javadoc of your exact artifact before using specific methods or constructors; do not assume a universal `spring.rsocket.resume.*` Spring Boot property exists across all versions.

### Parameters to Align

| Component | Parameter/Policy | Goal |
|---|---|---|
| Client | Resume enabled | Request session continuation on transport reconnect |
| Client | Retries with backoff and jitter | Avoid reconnect storms |
| Client | Resume window | Maximum time client keeps trying |
| Server | Resume enabled | Allow session restoration |
| Server | Session duration | Retain session state long enough |
| Server | Resume store | Persist frame positions and buffers per implementation |
| Both | Resume token/session contract | Identify the exact session |
| Load balancer | TCP/WebSocket timeout | Do not drop active connections unexpectedly |
| Load balancer | Affinity/routing | Route reconnects to the owner or a node with shared state |
| Cluster | Node drain and health checks | Stop accepting new connections cleanly |

Illustrative application configuration model (this is a system parameter model, not standard Spring Boot properties):

~~~yaml
rsocket:
  client:
    resume-enabled: true
    reconnect:
      initial-delay: 500ms
      max-delay: 15s
      jitter: 0.25
      max-elapsed-time: 3m
  server:
    resume-enabled: true
    session-retention: 3m
    resume-buffer-limit: 16MB
  load-balancer:
    connection-affinity: session-owner
    idle-timeout: 90s
~~~

The values above are illustrative. Choose timeouts and buffers based on latency, data production rate, outage tolerance duration, and cluster capacity.

### TCP Load Balancer

For TCP, the load balancer should:

- Keep a single backend for each opened connection.
- Allow long-lived connections and set idle timeouts compatible with keepalive.
- Support reconnecting to the owner when affinity is used.
- Run health checks to stop sending new connections to unhealthy nodes.
- Avoid dropping all connections simultaneously on config or node changes when controlled draining is possible.

### WebSocket Load Balancer

For WebSocket, it must support HTTP Upgrade and keep connections intact after the handshake. Handshake cookies or headers can assist affinity if the client resends them on reconnect. However, the resume token is exchanged inside RSocket frames after the WebSocket opens; standard HTTP proxies do not inspect that token automatically.

Check proxy idle timeouts, ping/pong support, and whether the proxy preserves bidirectional frames properly. Do not assume an HTTP session or cookie is equivalent to RSocket session Resume.

## 11. Rolling Deployments and Connection Draining

RSocket connections typically outlive HTTP requests. When deploying a new version, old nodes may still hold many active sessions and running streams.

A drain procedure can include:

1. Mark the node so it does not receive new connections.
2. Keep serving existing connections during a grace period.
3. Stop creating new subscriptions or work per policy.
4. Give clients an opportunity to finish or reconnect cleanly.
5. If Resume state is shared, allow reconnecting to new nodes.
6. If Resume state is local only, clients must fall back to application recovery after the old node closes.
7. Close remaining connections before the shutdown deadline.

Do not terminate the process immediately at deploy start if in-memory session state must be preserved. If a fast restart is unavoidable, notify clients or let clients handle Resume rejection and resubscribe from checkpoints.

### Avoiding Reconnect Storms

When a node leaves the cluster, thousands of clients may reconnect nearly simultaneously. Use exponential backoff, jitter, and attempt limits within a window. New servers should also cap connection acceptance rates and session restoration rates.

Never retry continuously with a very short fixed delay. That can overload new nodes the moment they start up.

## 12. Connection-Based Load Balancing Can Skew Load

Because one connection can carry many long-lived streams, round-robin by connection count does not necessarily balance CPU or throughput.

Example:

| Node | Connections | Active streams | Throughput |
|---|---:|---:|---:|
| Node A | 100 | 2,000 | 80 MB/s |
| Node B | 100 | 300 | 12 MB/s |
| Node C | 100 | 450 | 18 MB/s |

Connection counts are equal, yet load varies drastically. When balancing load, measure:

- Active connections and active streams.
- Request/response rates.
- Payload bytes per second.
- CPU, heap, and GC pauses.
- Resume buffer usage.
- Shared store latency and error rates.
- Reconnect and Resume attempt counts per node.
- Pending or rejected Resume sessions.

You can cap streams or load per connection, limit subscriptions per principal, or tune how clients open connections. However, opening many connections just to balance load increases handshake, memory, and session management overhead. Measure before changing.

## 13. When to Choose Sticky Sessions, Shared State, or Application Recovery?

| Condition | Appropriate Strategy |
|---|---|
| Nodes rarely change, sessions are short, fresh reconnect on node death is acceptable | Sticky session + application recovery |
| Need Resume on transport drop while the node stays alive | Affinity to the same node |
| Need to move sessions across nodes while the old node is alive or draining | Shared Resume state or session-owner routing |
| Need to survive complete node death | Shared/replicated Resume state if supported by implementation, plus application recovery |
| No need to keep protocol stream, only need to continue business data | New session + checkpoint/replay can be simpler |
| Data source lacks a durable log/cursor | Redesign the source or accept recovery limitations |

A shared Resume store is not necessary for every system. If streams can reopen quickly from a checkpoint and keeping the exact running interaction alive is unnecessary, application recovery can be simpler and more reliable.

Conversely, if long-lived sessions with many open streams must continue frames without reinitializing interactions, Resume with session affinity/shared state provides clear value.

## 14. Testing Resume and Node Switching

Testing solely with one client/server on localhost does not prove Resume behavior across a load balancer. You need at least two nodes and a proxy or test router capable of switching backends.

| Scenario | Expected Outcome |
|---|---|
| Transport drops then reconnects to same node | Resume succeeds if session is still valid |
| Reconnects to another node, no shared state | Resume is rejected or falls back cleanly |
| Reconnects to another node with shared Resume state | Resume succeeds if state is consistent and unexpired |
| Owner node dies, memory-only state | No Resume; application recovery continues from checkpoint |
| Owner node dies, shared state intact | Another node can recover if implementation supports it and store has full state |
| Session retention expires | Resume rejected, client opens new session |
| Resume buffer fills up | Clear bounded behavior and metrics |
| Shared store slow or failing | No corrupted session state; fallback per policy |
| Two concurrent reconnects using same token | Only one session owner accepted |
| Rolling deployment | Node drain causes no business data loss |
| Simultaneous client reconnects | Backoff/jitter prevents reconnect storms |
| Application ACK lost | Duplicates handled idempotently after replay |

### Node-Switch Test with Shared Store

An integration test should:

1. Start Node A and Node B with compatible Resume configurations.
2. Have the client connect through the load balancer and route to Node A.
3. Open a long-lived request-stream and receive several payloads.
4. Interrupt the transport.
5. Force the load balancer to route the reconnect to Node B.
6. Client sends `RESUME` with the old session's token.
7. Verify Node B locates state and returns `RESUME_OK`.
8. Verify missing frames are replayed per protocol.
9. Verify the stream continues without creating a duplicate business session.

### Fallback Test When Resume Fails

Another test should delete session state or kill Node A completely and then reconnect to Node B:

1. Client is reading up to event cursor 500.
2. Node A is stopped and its Resume state is gone.
3. Client receives Resume rejection or reconnect failure.
4. Client creates a new RSocket session.
5. Client resubscribes from its committed application checkpoint, say 497.
6. Events 498–500 may be replayed.
7. Client deduplicates and avoids repeating side effects.
8. Client continues ACKing new checkpoints.

This test matters more than verifying a single successful Resume because it proves the application still recovers when protocol-level resumption is no longer possible.

## 15. Common Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Thinking reconnect preserves session automatically | Client creates a new session and loses old interactions | Enable Resume on both peers and preserve session state |
| Round-robin reconnect to an arbitrary node | Destination node cannot find the session | Use affinity, owner routing, or shared state |
| Sharing only the resume token | Missing frame buffers and positions needed for Resume | Share full state per implementation contract |
| Thinking sticky sessions survive node death | Local sessions are still lost when owner dies | Add shared state or application recovery |
| Using Resume instead of business checkpoints | Does not guarantee database commit | Use application ACKs, event IDs, and checkpoints |
| Using a simple Redis key as a Resume store | Risk of reordering, races, or missing protocol data | Implement the full Resume store contract of the implementation |
| Using source IP as sole affinity | NAT and network changes cause owner switches or skewed load | Choose a more stable routing identity |
| Assuming HTTP proxies read Resume tokens | Reconnects can hit the wrong node | Use handshake affinity, a session directory, or a protocol-aware gateway |
| Retaining sessions too long with unbounded buffers | Increases heap or shared-store usage | Cap TTL, buffer size, and session counts |
| Idle timeout smaller than keepalive window | Proxy drops active connections | Align timeouts and keepalive |
| Deploying a node and killing it immediately | Loses local session state | Drain, share Resume state, or fall back to checkpoints |
| Simultaneous retries without jitter | Reconnect storm overloads new nodes | Exponential backoff and jitter |
| Measuring only connection count | Misses nodes holding many heavy streams | Measure active streams, throughput, CPU, and buffers |
| Not testing Resume rejection | Clients may get stuck after node failures | Test fallback to new sessions and replay |

## Conclusion

Session state determines whether a client can continue an RSocket session when a load balancer routes a connection to a different server. A new connection is only a new transport; for Resume to succeed, the target node must find the resume token and all required protocol state, including valid frame positions and buffers.

Sticky sessions help clients return to the session-owning node while that node remains alive. Shared Resume state or session-owner routing can support switching nodes, but requires implementation support and consistent storage. When Resume is impossible, clients must create a new session and recover business work from an application checkpoint or cursor while handling duplicates idempotently.

Design load balancing at the connection level, align timeouts with keepalive, drain nodes cleanly, cap Resume windows and buffers, measure load by active streams instead of connection count alone, and test both successful Resume and post-failure fallback. That way, the system can scale horizontally while maintaining control over session and business data continuity.

## References

- [RSocket Protocol — Resume and Session](https://rsocket.io/about/protocol/)
- [RSocket Java](https://github.com/rsocket/rsocket-java)
- [RSocket Core API](https://javadoc.io/doc/io.rsocket/rsocket-core/latest/index.html)
- [Spring Framework — RSocket Messaging](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Project Reactor — Retry and Backpressure](https://projectreactor.io/docs/core/release/reference/)
