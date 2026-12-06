# Impact of Long-Lived Connections on Load Distribution Across Servers

RSocket typically keeps a transport connection open for a long duration and multiplexes multiple streams over the same connection. When a client connects over TCP or WebSocket to a server cluster behind a load balancer, the load balancer usually selects a backend at connection establishment time. Subsequent RSocket requests and streams on that connection continue to go to the same backend.

Therefore, **distributing new connections evenly does not mean distributing processing load evenly**. One node may hold fewer connections, yet each connection carries many streams or high traffic; another node may hold many idle connections. When scaling out, new nodes usually receive only new connections, while existing connections remain pinned to current nodes. To achieve good load distribution, you must account for connection count, active stream count, traffic volume, processing time, session affinity, resumption, and node draining procedures.

## 1. Connection, Session, and Stream Are Three Different Layers

When designing load balancing for RSocket, distinguish three concepts:

| Concept | Meaning | Impact on Load Balancing |
|---|---|---|
| Transport connection | A TCP or WebSocket connection between client and server/gateway. | Usually the unit on which an L4/L7 load balancer selects a backend. |
| RSocket session | Protocol state bound to an RSocket connection; may support resumption if both peers support it. | May require affinity or shared state when reconnecting/resuming. |
| RSocket stream | An interaction such as request-response, request-stream, fire-and-forget, or channel. | Multiple streams can be multiplexed over the same connection and the same backend. |

One connection can carry multiple concurrent streams:

```text
Client
  |
  | TCP / WebSocket connection
  v
Load balancer
  |
  +--------------------------> RSocket node A
                                 |
                                 +-- stream 1: request-response
                                 +-- stream 3: telemetry stream
                                 +-- stream 5: request-channel
                                 +-- stream 7: fire-and-forget
```

If the load balancer picks node A for this connection, the streams on that connection are not automatically distributed to node B or C. This is a consequence of multiplexing streams over a single transport connection.

## 2. When Does a Load Balancer Typically Select a Backend?

For RSocket over TCP, an L4 load balancer typically selects a backend when establishing the TCP connection. For RSocket over WebSocket, an L7 proxy handles the HTTP Upgrade handshake and then maintains a long-lived WebSocket tunnel to the selected backend.

```text
Browser / Java client
        |
        | open TCP or WebSocket
        v
Load balancer
        |
        | select backend once for the connection
        v
   RSocket node B
        |
        +-- all streams on the connection
        +-- all subsequent requests
        +-- interaction metadata and payloads
```

A standard HTTP load balancer does not inspect individual RSocket frames inside a WebSocket tunnel. It can route the handshake based on host, path, headers, or cookies, but once the tunnel is established, it typically does not distribute individual request-responses or individual streams to different backends.

Only a proxy that understands the RSocket protocol and is designed to handle multiplexing can apply policies at the stream level. Do not assume a standard HTTP round-robin configuration will balance individual RSocket requests.

## 3. Why Do Long-Lived Connections Cause Load Skew?

Round-robin or least-connections algorithms are typically applied when a new connection arrives. With short-lived HTTP requests, a request completes and the connection can be reused or closed; over time, many new requests have the opportunity to reach different nodes. With RSocket, a connection can live for hours or days, so the initial decision has a long-lasting effect.

Several causes create skew:

- **Different connection arrival times:** a node that receives many connections during a given period may continue holding them long after cluster load shifts.
- **Different connection lifetimes:** old connections do not automatically move to new nodes when replicas are added.
- **Different stream counts:** one connection may carry one idle stream or thousands of active streams.
- **Uneven traffic:** some clients emit telemetry continuously, while others only send commands occasionally.
- **Different processing costs:** a stream may run heavy queries, hold large buffers, or call slow downstream dependencies.
- **Idle connections:** a large socket count can increase memory/file descriptor usage even when CPU is low.

For example, three nodes each holding 100 connections does not mean equal load:

| Node | Connections | Active streams | Inbound traffic | CPU |
|---|---:|---:|---:|---:|
| A | 100 | 1,800 | 80 MB/s | 78% |
| B | 100 | 420 | 18 MB/s | 31% |
| C | 100 | 260 | 9 MB/s | 19% |

Connection counts are equal, yet node A is much hotter. If autoscaling or distribution relies solely on connection count, the system will miss this imbalance.

## 4. Round-Robin Does Not Automatically Balance Streams on a Connection

Suppose a load balancer distributes 6 new connections using round-robin:

```text
Connection 1 -> Node A
Connection 2 -> Node B
Connection 3 -> Node C
Connection 4 -> Node A
Connection 5 -> Node B
Connection 6 -> Node C
```

Later, connection 1 opens 500 streams while connection 2 opens only 2 streams. Connection distribution remains even, but actual load is uneven.

Round-robin is useful when connections have relatively similar workloads and are created/closed frequently. It poorly reflects load when connections are long-lived and differ significantly in stream count or throughput.

Least-connections can be better when connection count correlates with socket holding cost. However, it still observes only connections, not necessarily stream count, bytes, CPU, or latency. A heavy connection and an idle connection are counted identically if the algorithm only counts sockets.

## 5. Load Balancing Layers

No single algorithm fits every RSocket architecture. You need to identify which layer can actually redistribute work.

| Layer | Distribution unit | Policy examples | Limitations |
|---|---|---|---|
| DNS/client discovery | Endpoint or node address when client connects | Multiple DNS A records, service discovery | Clients may cache DNS and hold connections for a very long time. |
| L4 load balancer | TCP connection | Round-robin, least connections, weighted backend | Does not understand RSocket streams inside the connection. |
| L7 WebSocket proxy | WebSocket handshake/tunnel | Host/path/header/cookie routing | After Upgrade, usually keeps the tunnel to a single backend. |
| RSocket-aware proxy | Can understand protocol/streams if supported by implementation | Route-based or stream-based policies | Requires a dedicated proxy; verify semantics and resumption support. |
| Client-side connection pool | Selecting a connection from a pool | Round-robin, least-loaded, consistent hash | Client must manage multiple connections and state. |
| Application/service layer | Business work or messages/events | Key-based partitioning, worker queues, consumer groups | Does not replace transport connection balancing. |

When investigating an incident, determine at which layer the backend was chosen. If a WebSocket gateway already bound the tunnel to node A, changing an algorithm in the service layer will not automatically move that tunnel's streams to node B.

## 6. Sticky Sessions and Connection Affinity

An open TCP/WebSocket connection naturally has affinity to the backend that accepted it. Sticky sessions at L7 typically use a cookie or a routing key during the handshake to re-select the same backend when the client opens a new connection.

Affinity is necessary if the server holds state only in local memory, for example:

- Session or subscription state is not stored in a shared location.
- The RSocket resumption replay buffer exists on only one node.
- A workflow holds local resources or actor state.
- Temporary data can only be accessed on the node that created it.

However, sticky sessions also have downsides: a hot node may continue receiving reconnects from the group of clients pinned to it; new nodes do not absorb load from old connections. Affinity improves state continuity but reduces flexible redistribution.

If the application is stateless or state is kept in a shared store, you can consider distributing new connections more freely. Even then, you still must properly handle the state of in-flight streams and connection resumption.

## 7. Connection Resumption Needs to Be Routed to the Right Node

RSocket resumption can continue a session after a transport interruption, but the server needs to locate the corresponding session state and replay buffer. If a client reconnects through a load balancer and gets routed to a different node, the new node may not know the resume token or have the replay data.

There are two main architectural approaches:

**Maintain affinity to the old node:** the load balancer uses routing affinity or a discovery mechanism so `RESUME` requests return to the node still holding the session. You must handle cases where the old node is dead or the session has expired.

**Share/distribute resumption state:** nodes can look up session and replay state from a shared store or cluster mechanism, if the RSocket implementation supports it. Not every library/server provides this capability simply by enabling resumption.

```text
Client reconnect
      |
      | RESUME(token, positions)
      v
Load balancer
      |
      +--> Node A: has session/replay buffer -> RESUME_OK
      |
      +--> Node B: no state -> resume rejected
```

If resume is rejected, the client must open a new session and recover business state using a cursor, subscription intent, or command ID. Do not assume sticky cookies are always sent in every kind of reconnect; verify the actual transport and resume mechanism of the client library.

## 8. Impact When Scaling Out

When a new node is added, the load balancer typically adds it to the pool for new connections after health checks and service discovery update. Existing open connections remain on their old backends.

```text
Before scale out:
  Client A ----> Node 1 (many old connections)
  Client B ----> Node 2 (many old connections)

Add Node 3:
  Client C ----> Node 3 (receives only new connections)
  Client A ----> Node 1 (remains unchanged)
  Client B ----> Node 2 (remains unchanged)
```

As a result, node 3 may stay lightly loaded for a long time while node 1 remains overloaded. Autoscaling more replicas does not automatically migrate existing connections or streams.

Ways to address this:

- Have clients open an appropriately sized connection pool so new connections can be distributed to new nodes.
- Use controlled drain/reconnect policies to gradually release old connections.
- Design stateless services or share state to reduce node dependency.
- Distribute workload at the application queue/partition layer instead of expecting the load balancer to migrate streams.
- Monitor the time required for load to converge after scaling out; do not look solely at replica count.

Do not force all clients to reconnect simultaneously after scaling out. A reconnect storm can spike handshakes, authentication, TLS, and stream initialization load.

## 9. Impact When Scaling In or Deploying a New Version

Scaling in is riskier because the node being removed may hold many long-lived connections. Simply removing the node from service discovery may leave established connections open until the client/server closes them or times out.

A controlled drain procedure:

1. Mark the node so it does not receive new connections via readiness/endpoint discovery.
2. Wait for the load balancer and service registry to stop sending new connections to the node.
3. Mark the application as draining and reject new workload creation if the contract allows.
4. Let in-flight requests/streams finish within a bounded grace period.
5. Send an application signal or close remaining connections according to policy.
6. Clients reconnect with backoff and jitter, attempting to resume if the session is still valid.
7. Verify the node has released connections, streams, and resources before the process exits.

If a node is killed immediately, clients may lose transport and have to resume/reconnect. For requests with side effects, use idempotency keys so retries are safe.

## 10. Graceful Draining in Container Environments

In Kubernetes or similar container platforms, readiness probes usually determine whether a pod still receives new traffic. When deploying:

- Transition readiness to not-ready before stopping the process.
- Use a `preStop`/termination hook to initiate draining if the platform supports it.
- Set `terminationGracePeriodSeconds` long enough for the designed drain window.
- Wait for endpoint propagation and for the load balancer to update its backend pool.
- Close remaining connections before the grace period expires.
- Monitor remaining connection/stream counts during draining.

Readiness does not automatically close open connections. It primarily prevents new connections from being routed to the pod. The application still needs drain logic and timeouts to handle existing connections.

If there is a WebSocket proxy in front, verify whether the proxy continues holding tunnels to the pod after the pod is marked unready. Behavior depends on platform and configuration; do not assume endpoint removal will automatically terminate all WebSockets.

## 11. Client-Side Connection Pool

A client can maintain multiple RSocket connections to the same service rather than funneling every stream into a single connection. When opening a new interaction, the client picks a connection from the pool using round-robin, least-active, or key hashing.

```text
Client connection pool
  |
  +-- connection 1 ----> Load balancer ----> Node A
  +-- connection 2 ----> Load balancer ----> Node C
  +-- connection 3 ----> Load balancer ----> Node B
  +-- connection 4 ----> Load balancer ----> Node A

Each connection can multiplex multiple RSocket streams.
```

A pool gives a client better chances of spreading across nodes, though it does not guarantee every connection lands on a different node. Backend selection still belongs to the load balancer. If sticky routing uses the same cookie or key, multiple connections may still land on the same node.

When building a pool, consider:

- Maximum connections per client/process.
- Concurrent streams and request limits per connection.
- How to select a connection by active streams, latency, or recent errors.
- Independent reconnect/resume per connection.
- File descriptor, memory, and TLS handshake limits on both client and server.
- Properly closing the pool according to the application lifecycle.

Do not create a new connection for every request. That loses the benefits of multiplexing and increases handshake, socket, TLS, keepalive, and server resource overhead.

## 12. Selecting Connections by Load on the Client

If the client manages a pool, it can select a connection based on active stream count or recent latency. Conceptual algorithm example:

```text
for each new interaction:
    candidates = healthy connections
    choose connection with lowest weighted score
    open the RSocket stream on that connection

score(connection) =
    activeStreams * streamWeight
  + pendingRequests * pendingWeight
  + recentLatency * latencyWeight
```

This is an illustrative algorithm, not a standard RSocket API. The client sees only the connections it has opened; it does not necessarily know which backend node is serving a connection unless the load balancer provides that information safely. Thus, picking the connection with fewer streams on the client helps balance within the pool, but does not replace server-side telemetry and capacity management.

If an interaction opens long-lived streams, the pool may need to dedicate certain connections to subscriptions or split pools by workload type. This prevents long-lived streams from exhausting capacity for short requests on a single connection, at the cost of more sockets and operational complexity.

## 13. Partitioning by Business Key

Some systems require every operation on the same aggregate to go to the same partition or owner—for example, all commands for a single device or account. In such cases, consistent hashing or partition routing can provide affinity by business key.

```text
device-01 -> partition 0 -> owner node A
device-02 -> partition 1 -> owner node B
device-03 -> partition 0 -> owner node A
device-04 -> partition 2 -> owner node C
```

Hashing by key helps maintain locality, though adding/removing nodes can change the mapping. Consistent hashing or virtual nodes reduce the number of keys that must move, yet do not eliminate the need for state handoff and handling in-flight requests.

Never use a client-supplied key to bypass authorization. The server must verify the caller is authorized for the tenant/aggregate before routing or executing commands. If partition ownership changes, an epoch/fencing mechanism is required so the old node cannot continue writing data after ownership has transferred.

## 14. Load Balancing by Stream Count and Actual Work

If infrastructure balances only by connection, the application must expose higher-level metrics to detect hot nodes. Useful metrics include:

| Metric | What It Indicates |
|---|---|
| Open connections | Number of existing sockets/transports. |
| Active RSocket streams | Number of active interactions across connections. |
| Streams by interaction model | Ratio of request-response, stream, channel, and fire-and-forget. |
| Inbound/outbound messages and bytes | Actual node throughput. |
| Pending requests/queued work | Backlog pressure and inability to keep up with processing. |
| CPU/event-loop utilization | Processing busyness and risk of event-loop saturation. |
| Heap/direct memory and buffer usage | Cost of holding payloads, connections, and queues. |
| p95/p99 latency | Response quality under load. |
| Error, timeout, cancel, and reconnect rate | Signals of overload or unstable connections. |

Do not use a single metric as a proxy for all load. For instance, low connection count with high bytes/s can indicate a node processing heavy streams; high connection count with low active streams may mainly create memory and file descriptor pressure.

## 15. Lease and Request Issuance Limits

The RSocket protocol has a `LEASE` extension allowing a responder to advertise a limit on how many requests a requester is allowed to initiate within a time window. When supported by the implementation and deployment, it helps the server control admission and reduce overload.

Lease is not a mechanism for automatically migrating running streams to another node and does not replace a load balancer. It throttles opening new requests according to the protocol contract. Verify that both client and server runtimes support it, how leases are configured, and how the application reacts when no lease remains.

Without lease, the application still needs client concurrency limits, backpressure, rate limiting, and server admission control. Do not rely on a load balancer to solve overload inside an already established connection.

## 16. Proxy Timeouts and Keepalive

A WebSocket/RSocket connection can be closed by a proxy or load balancer if there is no traffic within an idle timeout. RSocket `KEEPALIVE` and WebSocket ping/pong serve different roles at different layers:

- WebSocket ping/pong checks the WebSocket transport between two endpoints.
- RSocket `KEEPALIVE` is an RSocket-layer frame so peers track session liveness and can carry position information for resumption.
- TCP keepalive is a TCP/OS-layer mechanism depending on socket and OS configuration.

Timeouts must be compatible with one another. If the proxy idle timeout is shorter than the effective keepalive interval, the tunnel may be closed even though the RSocket runtime thinks the connection is still active. If keepalive is too frequent, the system increases traffic and battery/CPU cost.

Configure and test:

1. Load balancer and WebSocket gateway idle timeouts.
2. RSocket keepalive interval and lifetime on both sides.
3. TCP keepalive if used.
4. Timeouts of intermediate firewalls/NATs/proxies.
5. Behavior when background browser tabs are throttled or devices sleep.

## 17. Failure Isolation and Per-Node Limits

A node receiving too many connections or streams can affect other clients. Limits are needed at multiple levels:

- Maximum connections per node.
- Active streams or requests.
- Concurrent requests to downstream dependencies.
- Payload and buffer sizes.
- Rate limits per principal/tenant/route.
- Timeouts for completable streams and requests.
- Admission control when a node exceeds load thresholds.

When a node is overloaded, rejecting a new request early can be better than accepting every request and slowing down the entire event loop. However, rejection policies must return understandable errors so clients back off; do not let clients retry immediately in a tight loop.

For long-lived streams, set time limits or renewal workflows if business requirements allow. Never cut a stream solely for load balancing without a cursor/replay or application-level recovery contract.

## 18. Example Load-Balanced Architecture Deployment

A typical deployment has browser clients over WebSocket and Java services over TCP or WebSocket:

```text
Browser clients
      |
      | WSS
      v
WebSocket ingress / L7 load balancer
      |
      +--------+---------+
      |        |         |
      v        v         v
    Node A   Node B    Node C
      |        |         |
      +--------+---------+
               |
       Shared application state
       - session/ownership metadata
       - idempotency records
       - event log / cursor store
       - distributed cache (if appropriate)
```

In this architecture:

- Ingress distributes new WebSocket connections to healthy nodes.
- Each connection keeps its selected backend for the lifetime of the tunnel.
- Nodes use shared state for business data requiring cross-node access.
- An event log/cursor lets clients recover subscriptions after a new session.
- Idempotency records allow safe command retries when connections drop.
- Draining removes a node from the new-connection pool and lets old connections finish in a controlled manner.

If RSocket resumption requires local state, you must add affinity or an implementation-compatible state-sharing mechanism; a shared application database does not automatically mean the replay buffer is shared as well.

## 19. Reading an Imbalance Scenario

Suppose a cluster has three nodes and node A is at 85% CPU, while B and C are below 30%. Before adding replicas, check:

1. Does A have more connections, or simply more active streams?
2. Do a few connections have disproportionately high throughput or stream counts?
3. Is there sticky session behavior keeping a group of clients returning to A?
4. Does A hold local session/replay buffers or actor state?
5. Are heavy requests concentrated on the same route/tenant/partition?
6. Are B and C actually healthy and included in the backend pool?
7. Have new connections been distributed to B/C since the latest deploy?
8. Does node A have a downstream backlog or blocked event loop causing latency to rise?

If A has fewer connections but each carries many heavy streams, switching the algorithm from round-robin to least-connections may not solve the issue. You need to distribute new connections, use a client pool, partition workloads, or drain hot connections under a controlled policy.

## 20. Testing Load Balancing with Long-Lived Connections

Testing must simulate connection lifetimes and stream distributions rather than just firing many short requests and measuring response time.

Recommended test scenarios:

1. Open many WebSocket/TCP connections and verify initial backend distribution.
2. Keep connections open long-term, then open additional connections and observe distribution.
3. On a single connection, open many streams; verify all are served by the backend bound to that connection in a typical LB architecture.
4. Create skewed workloads: some connections emit many bytes/streams, others stay idle.
5. Scale out by adding a node and measure how long it takes for load to shift toward the new node.
6. Drain a node holding long-lived connections; verify new connections avoid it and old connections close within the grace period.
7. Abruptly kill a node; verify reconnect, resume, or app-level resync.
8. Test resume when reconnecting to the right node versus when routed to another node.
9. Test retrying commands with side effects using an idempotency key.
10. Increase concurrent clients to measure connection limits, active streams, memory, CPU, and p99 latency.
11. Test proxy idle timeout and keepalive when streams emit no data.
12. Verify that the client pool distributes connections and caps socket count as expected.

Include backend instance IDs in internal logs/metrics to observe which node accepts connections. Avoid putting high-cardinality instance IDs or connection IDs in metric labels if they overload the monitoring system; use logs or traces for per-connection detail.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking round-robin balances individual RSocket streams | A connection with many streams still goes to one node. | Understand whether the load balancer distributes TCP/WebSocket connections or RSocket streams. |
| Measuring only connection count | Misses stream count, throughput, and workload heaviness. | Track active streams, bytes, backlog, CPU, memory, and latency. |
| Scaling out and expecting old connections to move automatically | New nodes receive only new connections. | Drain/reconnect in a controlled manner or use another workload distribution layer. |
| Using sticky sessions for every scenario | Hot nodes keep holding clients and resist redistribution. | Use affinity only when state/session truly requires it. |
| Resuming to an arbitrary node | The new node may lack the session/replay buffer. | Use affinity to the old node or supported distributed resumption state. |
| Using readiness alone for draining | Old connections can remain open on an unready pod. | Implement drain logic, a grace period, and explicit connection closure. |
| Creating one connection per request | Increases socket, handshake, TLS, and keepalive overhead. | Reuse connections and multiplex streams; use a bounded pool when needed. |
| Using a single connection for the entire client workload | One tunnel can become a hotspot or limit fault isolation. | Consider a connection pool and classify workloads. |
| Proxy timeout shorter than keepalive | Tunnels get closed unexpectedly. | Align timeouts across proxy, WebSocket, RSocket, and TCP. |
| Simultaneous reconnects on node restart | Causes a connection storm and handshake overload. | Use exponential backoff, jitter, and reconnect limits. |
| Retrying commands after disconnect without idempotency | Side effects may execute multiple times. | Keep stable idempotency keys and deduplicate on the server. |
| Using connection count as the sole limit | One heavy connection can overload a node despite low socket count. | Combine stream, concurrency, throughput, and resource limits. |

## 22. Design Checklist

Before putting RSocket into a production cluster, determine:

- Does the load balancer distribute at the TCP connection, WebSocket handshake, or RSocket stream level?
- How many streams and how much data can a single connection hold at most?
- Do nodes hold local state that forces sticky sessions?
- How is connection resumption routed back to the right node?
- During scale out, are old connections kept, drained, or reconnected under what policy?
- During scale in/deployment, do readiness and graceful shutdown coordinate with the LB?
- Does the client need a pool of multiple connections; how is the pool bounded and monitored?
- Are active streams, throughput, pending work, CPU, memory, and latency metrics tracked per node?
- Is keepalive compatible with proxy/firewall idle timeouts?
- Do retries have backoff/jitter and idempotency for side effects?
- Have node failure, resume rejection, scale out/in, and connection skew been tested?

## Conclusion

Long-lived RSocket connections change how load balancing works: a load balancer typically chooses a backend when the TCP/WebSocket connection is established and keeps all multiplexed streams on that connection on the same node. Round-robin by connection count therefore does not fully reflect actual load. Systems need visibility into active streams, throughput, backlog, CPU, memory, and latency; should use sticky sessions only when state requires them; must ensure resumption routes back to the node holding session state or uses a supported sharing mechanism; and should drain connections cleanly during scale-in. Client-side connection pools, partition routing, admission control, and idempotent retries can complement transport-level balancing. Only testing with long-lived connections and skewed workloads reveals the true load distribution of an RSocket cluster.
