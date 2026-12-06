# Network-Layer Connection Balancing and Client-Side Request Balancing

RSocket can hold a TCP or WebSocket connection open for a long time and multiplex many interactions over the same connection. This characteristic directly affects how load balancing works. A network-layer load balancer typically selects a backend when a new connection is established; afterward, all request-response, request-stream, or request-channel interactions on that connection continue going to the same backend. By contrast, client-side request balancing allows the client to pick an instance for each new interaction, provided the client maintains connections to multiple instances.

The two approaches solve problems at two different levels. Connection balancing distributes sockets and protects network infrastructure; request balancing distributes business work across instances. An RSocket system can use both, provided you understand where the backend is chosen, when the decision happens, and the scope of an interaction.

This lesson analyzes L4/L7 load balancing, how RSocket multiplexes interactions, client-side instance selection, connection pools, service discovery, health checks, affinity, retries, and graceful draining.

After this lesson, you will be able to:

- Distinguish connection balancing from per-request/interaction balancing.
- Explain why a long-lived RSocket connection can skew load even when connection counts are balanced evenly.
- Understand the limitations of L4 load balancers and HTTP/WebSocket L7 proxies.
- Design client-side load balancing based on service discovery and connection pools.
- Choose round-robin, weighted, least-loaded, or consistent-hash policies based on workload.
- Handle health, timeouts, reconnects, retries, and session affinity.
- Select the proper balancing boundary for request-response, request-stream, and request-channel.
- Design graceful shutdown/draining when scaling or deploying new versions.
- Test load distribution and observe effectiveness per instance.

## 1. Two Levels of Load Balancing

Suppose Inventory Service runs three independent instances. Order Service needs to call the `inventory.check` route over RSocket.

There are two places where an instance can be chosen:

1. A network load balancer accepts a new connection and chooses a backend.
2. A client-side load balancer chooses an instance before sending an interaction.

~~~mermaid
flowchart TD
    C[Order Service / RSocket client] --> N[Network Load Balancer]
    N --> I1[Inventory instance A]
    N --> I2[Inventory instance B]
    N --> I3[Inventory instance C]
    C -. Client-side discovery and selection .-> P[Connection pool per instance]
    P --> I1
    P --> I2
    P --> I3
~~~

| Criterion | Network-side balancing | Client-side request balancing |
|---|---|---|
| Where backend is chosen | Load balancer/proxy | Calling client |
| Distribution unit | Usually TCP/WebSocket connection | New interaction or new request |
| Does client know instances? | Not required | Has instance list or resolver |
| Infrastructure requirements | LB, proxy, health checks | Discovery, connection pool, selection policy |
| Best suited for | Hiding topology, ingress control | Fine-grained work distribution, fewer hops |
| Main limitation | One long connection can pin load to one backend for a long time | Client must manage discovery, connections, and health |

Network balancing and client balancing are not mutually exclusive. For example, browsers connect through a WebSocket gateway balanced at the network layer; backend Java services use client-side balancing to select among multiple internal RSocket servers.

## 2. An RSocket Connection Is the Multiplexing Unit

A single RSocket connection can carry multiple concurrent interactions. After `SETUP` succeeds, requester and responder exchange frames over the same transport connection. Interactions are distinguished by stream ID and can run in parallel.

~~~mermaid
flowchart LR
    C[RSocket client] -->|One TCP connection| S[RSocket server instance A]
    subgraph M[Multiplexed interactions]
        R1[REQUEST_RESPONSE]
        R2[REQUEST_STREAM]
        R3[REQUEST_CHANNEL]
        R4[FIRE_AND_FORGET]
    end
    S --- R1
    S --- R2
    S --- R3
    S --- R4
~~~

If a client opens one connection to instance A and sends 10,000 requests over that connection, all interactions are still handled by instance A. An L4 load balancer does not see each request-response as a new TCP connection to redistribute to instance B or C.

This differs from the stateless HTTP model where a client can create many independent requests and a proxy can pick a backend per HTTP request. With WebSocket, after the HTTP upgrade, the connection becomes a long-lived bidirectional channel. RSocket frames continue flowing over that channel.

Therefore, you must distinguish:

- **Connection distribution**: distributing socket counts or transport sessions.
- **Interaction distribution**: selecting an instance for each new request or stream.
- **Workload distribution**: distributing by processing cost, in-flight request count, latency, or actual resources.

A system with equal connection counts does not necessarily have equal work. One connection may carry only a few heartbeats; another may carry thousands of streams and requests.

## 3. Load Balancing at L4

An L4 load balancer operates at the transport layer, typically using IP and TCP/UDP information such as source address, destination address, and port. With RSocket over TCP, the load balancer selects a backend when the client opens the TCP connection.

Common algorithms include:

- Round robin: distributes new connections sequentially across backends.
- Least connections: prefers the backend currently holding fewer connections.
- Source hashing: keeps a source IP or tuple on the same backend.
- Weighted distribution: backends with higher weights receive more new connections.

~~~mermaid
flowchart TD
    A[New TCP connection] --> B[L4 load balancer]
    B --> C{Select backend}
    C -->|Connection 1| D[Instance A]
    C -->|Connection 2| E[Instance B]
    C -->|Connection 3| F[Instance C]
    D --> G[Many RSocket interactions]
    E --> H[Many RSocket interactions]
    F --> I[Many RSocket interactions]
~~~

Once a TCP connection is assigned to a backend, RSocket frames on that connection continue going to that backend. An L4 load balancer cannot move half the interactions on a connection to another instance while preserving the RSocket session.

### When Is L4 Appropriate?

L4 is appropriate when:

- You want a stable connection address for many RSocket clients.
- You want to hide the backend instance list.
- You want to control TCP connections, connection caps, and backend health.
- Clients do not need to know internal topology.
- There are enough connections and workloads are fairly uniform.

### Weakness with Long-Lived Connections

If only a few clients open long-lived connections, connection-based round robin can create skewed distribution. For instance, 9 connections split evenly across 3 backends where one connection generates 90% of requests results in balanced socket counts but heavily skewed CPU and request rates.

Least connections does not fully solve this either because an idle connection and a connection carrying many streams both count as one connection. Some load balancers support advanced metrics or algorithms, but L4 still lacks business semantics for individual RSocket interactions.

## 4. Load Balancing at L7 with WebSocket

Browsers typically connect to RSocket over WebSocket or WSS. An L7 proxy sees the HTTP WebSocket handshake request before the upgrade—such as host, path, and permitted headers—and can choose a backend based on that information.

After the upgrade succeeds, the proxy forwards WebSocket data bidirectionally. An RSocket route like `inventory.check` lives inside the RSocket metadata of binary frames, not in the HTTP path of each interaction.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant P as L7 Proxy
    participant S as RSocket Server A
    B->>P: HTTP WebSocket handshake /rsocket
    P->>S: Forward handshake to selected backend
    S-->>P: 101 Switching Protocols
    P-->>B: WebSocket established
    B->>P: RSocket SETUP frame
    P->>S: Forward frame
    B->>P: REQUEST_RESPONSE route=inventory.check
    P->>S: Forward frame on same WebSocket
~~~

A standard HTTP L7 proxy does not re-select a backend for each RSocket route inside a WebSocket. It typically keeps the upgraded connection pinned to the selected backend. Only an RSocket-protocol-aware proxy can make decisions based on per-interaction metadata/routes; this is a specialized capability and should not be assumed of every ingress controller or reverse proxy.

### What Can L7 Balance On?

Before the WebSocket upgrade, a proxy can choose a backend based on:

- Host or domain.
- Endpoint path such as `/rsocket`.
- Permitted cookies or handshake headers.
- TLS SNI when the proxy terminates TLS.
- Backend weight and health status.

Do not put tokens or sensitive data in URL query parameters as routing keys. URLs may appear in access logs, browser history, or observability tools.

### Sticky Sessions

If RSocket session state resides only in one backend's memory, a client may need to return to the same backend when reconnecting or resuming. Sticky sessions can use cookies, source affinity, or routing keys.

Sticky sessions have limitations:

- The chosen backend may become overloaded while others sit idle.
- If the backend restarts or is removed, affinity is no longer useful.
- Source IP hashing can funnel many clients behind the same NAT onto a single backend.
- Sticky sessions do not replace durable storage or shared state when HA is needed.

Enable affinity only when session/resume or stateful workflows genuinely require it. With stateless services, flexible distribution usually scales better.

## 5. Why RSocket Often Needs Client-Side Request Balancing

A client can maintain a pool of RSocket connections to multiple instances. For each new interaction, the client picks an instance according to a policy and sends the request over the corresponding connection.

~~~mermaid
flowchart TD
    A[Business call] --> B[Client-side load balancer]
    B --> C[Instance list + health]
    C --> D[Selection policy]
    D --> E[Connection pool]
    E --> F[RSocket connection to A]
    E --> G[RSocket connection to B]
    E --> H[RSocket connection to C]
~~~

For example:

- Request 1 picks instance A.
- Request 2 picks instance B.
- Request 3 picks instance C.
- Request 4 picks instance A.

Each request still uses an established RSocket connection to the selected instance. The client does not need a new TCP handshake per request; it reuses the connection pool.

### Balancing at Interaction Boundaries

Request-response can select an instance when the request begins. Request-stream also picks an instance when the stream is opened; all response items of that stream come from the selected responder. Request-channel is likewise bound to a single responder for the duration of the bidirectional interaction.

Never split individual frames of one stream across multiple backends. Doing so breaks interaction semantics, ordering, and responder local state.

## 6. Service Discovery and Instance Lists

Client-side balancing needs to know which instances can accept requests. List sources can be:

- A service registry such as Consul, Eureka, or Kubernetes service discovery.
- DNS with multiple A/AAAA records.
- Kubernetes EndpointSlice or headless service.
- Static configuration in small environments.
- A platform discovery API.

An instance list should include the necessary fields:

| Field | Purpose |
|---|---|
| `instanceId` | Stable identifier of the instance |
| `host` | Hostname or IP |
| `port` | TCP port |
| `transport` | TCP or WebSocket |
| `zone/region` | Proximity selection or zone isolation |
| `weight/capacity` | Relative weight or capacity |
| `health/readiness` | Whether the instance accepts new workload |
| `version` | Service version if compatibility routing is needed |

Discovery must update as instances scale up/down or are removed. Do not resolve the list once at application startup and keep it forever.

### DNS and Caching

DNS can return multiple addresses, but the JVM, OS, and client libraries may cache results with different TTLs. DNS round robin does not mean each request selects a new IP. If a client keeps a long-lived connection, every request on that connection still goes to the same instance.

For systems needing predictable balancing, define TTLs, refresh strategies, failed-address handling, and how old connections are removed when endpoints disappear.

## 7. Per-Instance Connection Pools

A client-side load balancer should reuse connections to each instance. Opening a new connection per request causes excessive handshakes, sockets, keepalives, and allocations; it also pollutes load balancing with connection setup cost.

A pool can store:

- `RSocketRequester` or RSocket session per instance.
- Connection state and connect timestamp.
- Active interaction count or estimated load metrics.
- Health/circuit breaker state.
- Last-used timestamp and drain deadline.
- Connection/session limits per instance.

~~~mermaid
flowchart LR
    A[Load balancer] --> B[Connection pool]
    B --> C[Instance A: RSocket session]
    B --> D[Instance B: RSocket session]
    B --> E[Instance C: RSocket session]
    C --> F[Concurrent streams]
    D --> G[Concurrent requests]
    E --> H[Channels and streams]
~~~

One connection can multiplex many interactions, so one socket per request is unnecessary. The number of connections needed depends on concurrency limits, throughput, memory, transport, and server capacity.

### Example Creating a Requester for an Instance

In Spring, you can create an `RSocketRequester` bound to each instance address and keep it in a pool:

~~~java
Mono<RSocketRequester> connectTo(
        ServiceInstance instance,
        RSocketStrategies strategies) {

    return RSocketRequester.builder()
        .rsocketStrategies(strategies)
        .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
        .metadataMimeType(COMPOSITE_METADATA)
        .connectTcp(instance.host(), instance.port());
}
~~~

This opens a connection to a specific instance. The pool is responsible for caching the requester, avoiding repeated recreation, tracking connection lifecycle, and disposing the requester when the instance is removed from discovery.

For browsers or WebSocket endpoints, use the corresponding WebSocket connection method on Spring `RSocketRequester`; backend TCP and browser WSS can share the same payload contract over different transports.

## 8. Choosing Client-Side Algorithms

No algorithm is best for all workloads. Choose based on request cost uniformity, instance capacity, and affinity requirements.

| Algorithm | How It Works | Best For |
|---|---|---|
| Round robin | Selects each instance in turn | Homogeneous instances, relatively uniform request cost |
| Weighted round robin | Higher-weight instances receive more requests | Backends with differing capacities |
| Random | Picks randomly | Simplicity, good distribution at high request volumes |
| Least outstanding | Picks the instance with fewest active interactions | Requests with varying processing times |
| Least latency | Prefers instances with lower latency | Reacting to recent service quality |
| Consistent hashing | Same key typically maps to same instance | Cache locality or state affinity |
| Zone-aware | Prefers instances in the same zone | Reducing network latency/cost |

### Round Robin

~~~java
final class RoundRobinSelector {

    private final List<ServiceInstance> instances;
    private final AtomicInteger cursor = new AtomicInteger();

    RoundRobinSelector(List<ServiceInstance> instances) {
        this.instances = List.copyOf(instances);
    }

    ServiceInstance next() {
        if (instances.isEmpty()) {
            throw new IllegalStateException("No healthy instance");
        }

        int index = Math.floorMod(
            cursor.getAndIncrement(),
            instances.size()
        );

        return instances.get(index);
    }
}
~~~

This is a simple example. In production, the instance list must be updated safely when discovery changes; a selector should not hold a stale snapshot forever.

### Weighted Selection

Suppose instance A has twice the capacity of B and C. You can assign weights A=2, B=1, C=1. Over a four-turn cycle, A is picked twice while B and C are each picked once.

Weights should be based on measured capacity or intentional operational configuration. Do not raise weight simply because an instance currently has fewer connections; an instance with fewer connections might still be running very heavy tasks.

### Least Outstanding Interactions

If requests vary in processing time, in-flight interaction count can reflect load better than connection count. Update counters when an interaction starts and when it completes, errors, or cancels.

With long-lived request-streams, a stream may live for many minutes. Counting each stream as one interaction captures resource holding cost, though it does not accurately reflect byte rate or CPU. You can combine interaction count, latency, throughput, and server metrics.

## 9. Example Selecting an Instance per Request

An abstraction can separate discovery, selector, and connection pool:

~~~java
public interface RSocketRequesterPool {
    Mono<RSocketRequester> requesterFor(ServiceInstance instance);
}

public interface InstanceSelector {
    Mono<ServiceInstance> choose(String serviceId);
}
~~~

Client service:

~~~java
public class InventoryClient {

    private final InstanceSelector selector;
    private final RSocketRequesterPool requesterPool;

    public InventoryClient(
            InstanceSelector selector,
            RSocketRequesterPool requesterPool) {
        this.selector = selector;
        this.requesterPool = requesterPool;
    }

    public Mono<InventoryResult> check(
            InventoryCheckRequest request) {

        return selector.choose("inventory")
            .flatMap(requesterPool::requesterFor)
            .flatMap(requester ->
                requester.route("inventory.check")
                    .data(request)
                    .retrieveMono(InventoryResult.class)
            );
    }
}
~~~

This skeleton illustrates responsibility boundaries:

- `InstanceSelector` chooses a healthy instance for a new interaction.
- `RSocketRequesterPool` returns a connected requester or creates a connection as needed.
- `InventoryClient` executes the route through the selected requester.

In a real implementation, the selector and pool must coordinate to avoid picking draining instances, handle races between discovery refresh and connection creation, cap connection attempts, and evict broken connections.

If using Spring Cloud LoadBalancer, you can reuse Spring Cloud Commons discovery/selection abstractions, but do not assume `RSocketRequester` is automatically load balanced like `WebClient`. You need an adapter or calling layer that actively resolves a `ServiceInstance` and uses the matching requester/connection.

## 10. Balancing by Interaction, Not by Individual Frame

An important point is that the selection unit differs by interaction model:

| Interaction | When Instance Is Selected | Scope Bound to Instance |
|---|---|---|
| Request-response | When the request starts | One request |
| Fire-and-forget | When sending the interaction | One interaction, no response |
| Request-stream | When opening the stream | Entire stream until terminal/cancel |
| Request-channel | When opening the channel | Entire bidirectional interaction |

For request-stream, if backend A is picked and A emits 10,000 items, the client-side balancer does not re-select a backend per item. To switch to another instance, the stream must terminate and a new stream must be opened per application protocol, usually with a cursor or sequence to resume from the last received position.

For request-channel, bidirectional requests and responses belong to the same interaction. You cannot send half of an input stream to A and the other half to B unless the application splits data into independent interactions with explicit IDs and ordering.

## 11. Affinity, State, and RSocket Resume

Some services hold state in connection or session memory. If a client reconnects to another instance, that local state may not exist there.

Cases where affinity should be considered:

- RSocket resume requires the peer to restore session/resume state.
- A workflow is tied to an instance's local state.
- Local caches are high-value and locality is desired.
- Streams must continue from a cursor bound to a specific backend.

There are three approaches:

1. Sticky routing so reconnects return to the same instance.
2. Storing session/workflow state in a shared or replicated store.
3. Designing application-level reconnect: open a new interaction to any instance and continue using a durable cursor/sequence.

RSocket resume and application-level replay are two different mechanisms. Resume restores an RSocket session according to protocol capabilities and configuration; an application cursor restores the business data position. Without state/resume buffers on the new peer, merely switching backends will not restore the session.

Affinity can also reduce load distribution effectiveness. Use it only when session requirements genuinely demand it and have a plan for complete instance loss.

## 12. Health Checks and Removing Failed Instances

Service discovery may return instances present in the registry that can no longer serve requests. Combine:

- Readiness: should the instance accept new requests?
- Liveness: is the process still running?
- Active health checks: periodic checks by client or LB.
- Passive health: tracking connect failures, timeouts, and protocol errors.
- Circuit breaker: temporarily stopping selection of consistently failing instances.
- Recovery probes: bounded retries to bring an instance back into the pool.

Do not treat an open TCP port as sufficient proof that the application is ready. An RSocket server may not have finished initializing codecs, security, dependencies, or handlers.

A client-side balancer should stop selecting an instance when readiness turns false or failure rates cross a threshold. However, distinguish single-request errors from whole-instance failures. Validation errors or business rejections should not mark an instance unhealthy.

## 13. Retries and Circuit Breakers

If connecting or an interaction fails, the client can try another instance. However, retries can produce duplicate side effects if the server already processed the request before the response was lost.

Rules:

- Connection failures before sending payload are usually safer to retry.
- Timeouts after sending a request have an unknown outcome; the server may have committed.
- Write commands need stable idempotency keys across retries.
- Retry only transient errors; do not retry validation, authentication, or business conflicts.
- Use exponential backoff and jitter to avoid simultaneous client reconnects.
- Limit retry attempts and total deadline.
- Circuit breakers prevent clients from continuing to pile load onto failing instances.

~~~java
Mono<InventoryResult> checkWithRetry(
        InventoryCheckRequest request) {

    return checkOnce(request)
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .maxBackoff(Duration.ofSeconds(1))
                .filter(this::isRetryable)
        );
}
~~~

This snippet only illustrates retry policy. To retry on a different instance, each attempt must re-select from healthy instances; simply resubscribing to a `Mono` that already captured the same requester may keep calling the same failing backend.

For an active request-stream, do not automatically switch instances after partial data emission. You need a cursor/sequence and replay rules to avoid missing or duplicating events.

## 14. Graceful Draining During Scaling or Deployment

When an instance is about to shut down, it must stop accepting new interactions while giving in-flight connections/streams time to finish.

Typical draining flow:

1. Mark the instance unready so discovery/LB stops selecting it for new connections.
2. Client-side balancers remove the instance from selection lists.
3. Keep existing connections open during a drain window.
4. Allow short request-responses to complete.
5. Let streams finish naturally or terminate under a deadline/cursor policy.
6. After the deadline, close remaining connections and let clients reconnect with jitter.
7. Dispose resources and stop the process.

~~~mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Draining: Readiness=false
    Draining --> NoNewInteractions: Removed from selection
    NoNewInteractions --> WaitingForActiveStreams
    WaitingForActiveStreams --> Closed: Active count=0
    WaitingForActiveStreams --> ForcedClose: Drain deadline
    ForcedClose --> Closed
    Closed --> [*]
~~~

If a load balancer simply removes a backend from its list while existing connections stay open, it does not automatically migrate running streams. Closing connections must be coordinated with client reconnect, resume, or application cursors.

## 15. Load Balancing by Workload Type

| Workload | Suggested Balancing Approach | Notes |
|---|---|---|
| Short, stateless request-response | Client-side round robin or weighted | Can pick an instance per request |
| Variable-cost request-response | Least outstanding/latency-aware | Requires metrics and counter bounds |
| Fire-and-forget telemetry | L4 or client-side pool | Clarify lack of ACK |
| Long request-stream | Pick instance when opening stream | Needs affinity or cursor on reconnect |
| Request-channel | Pick instance when opening channel | One interaction bound to one responder |
| Stateful session | Sticky/session-aware routing | Have a plan for node loss |
| Durable events | Broker/outbox combined with RSocket API | Do not rely on connection LB to guarantee delivery |

Some systems use a network LB at ingress for browsers and client-side balancing in the backend. This is a sensible combination: ingress simplifies external access; backend clients have service discovery visibility and can balance per interaction.

## 16. Observing Load Balancing Effectiveness

Do not monitor connection counts alone. Measure per instance:

- Open RSocket connections.
- Active interactions by type.
- Request rate and stream count.
- Inbound/outbound payload/byte volume.
- CPU, heap, direct memory, and event-loop utilization.
- p50/p95/p99 latency.
- Connect failures, timeouts, protocol errors, and reconnects.
- Circuit breaker open/close events.
- Retried requests and requests failed over to other instances.
- Streams closed during draining.

A useful dashboard places connection count, active interaction count, throughput, and latency side by side. If connection counts are even while throughput is heavily skewed, clients may be multiplexing too much workload onto a few connections.

Do not attach unique `requestId` or `userId` values to metric labels because cardinality explodes quickly. Use `instanceId`, `serviceId`, `zone`, `interaction type`, and `outcome` as bounded dimensions.

## 17. Testing Load Balancing

Test both the instance selection algorithm and actual transport behavior.

| Scenario | What to Verify |
|---|---|
| Multiple request-responses | Distributed according to selected policy |
| One connection carrying many requests | All interactions on the connection still hit the same backend |
| Multiple client connections through L4 | Connections are distributed per LB algorithm |
| Browser WebSocket through L7 | Backend is selected at handshake and kept for the connection |
| Adding a new instance | Discovery refresh brings the instance into selection |
| Instance `readiness=false` | New requests do not pick that instance |
| Sudden instance loss | Circuit breaker/health removes node and clients reconnect |
| Timeout after server commit | Retry with same idempotency key does not create duplicates |
| Long stream during drain | Stream completes or reconnects per cursor policy |
| One slow instance | Least outstanding/latency policy reacts properly |
| Affinity enabled | Reconnect returns to appropriate node or has clear fallback |
| Too many pooled connections | Pool limits prevent unbounded socket/resource growth |

### Testing Selection Policy

~~~java
@Test
void roundRobinDistributesAcrossHealthyInstances() {
    List<ServiceInstance> instances = List.of(
        instance("a"),
        instance("b"),
        instance("c")
    );

    RoundRobinSelector selector =
        new RoundRobinSelector(instances);

    assertThat(selector.next().instanceId()).isEqualTo("a");
    assertThat(selector.next().instanceId()).isEqualTo("b");
    assertThat(selector.next().instanceId()).isEqualTo("c");
    assertThat(selector.next().instanceId()).isEqualTo("a");
}
~~~

### Testing Connection Affinity

Start three servers with distinct instance IDs. Have a client open one RSocket connection to the LB and send multiple requests on the same requester; verify all requests are handled by the backend that accepted the connection. Then open multiple new connections and observe L4 distribution.

Test client-side balancing separately by sending each request through the selected requester pool; verify new requests can reach different instances according to the selector.

## 18. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| L4 round robin splits individual RSocket requests | It usually splits new connections; interactions on a connection stay on the same backend |
| WebSocket L7 proxy re-selects backends per RSocket route | Standard proxies select at handshake and keep the tunnel |
| One connection equals one request | One RSocket connection multiplexes many interactions |
| Even connection counts are enough | Must observe interactions, throughput, latency, and resources |
| Open a new connection for every request | Creates handshake/socket overhead; use a pool |
| DNS round robin balances per request | DNS caching and connection reuse can pin a client to one endpoint |
| A running stream can be moved to another node | Streams bind to a responder; must resume or open a new stream via cursor |
| Retrying timeouts is always safe | Server may have committed; idempotency keys are needed |
| Sticky sessions are always good | Affinity can create hotspots and hurt failover |
| Removing a node from the registry is enough to drain | Existing connections persist; drain and close policies are needed |
| Spring Cloud LoadBalancer automatically balances `RSocketRequester` | Requires an integration/adapter to select `ServiceInstance` and its matching connection |

## 19. Load Balancing Design Process for RSocket

When deploying a multi-instance RSocket service, follow this order:

1. Identify whether clients connect over TCP, WebSocket, or a gateway.
2. Identify whether the LB distributes connections or interactions.
3. Determine whether RSocket connections multiplex many requests/streams.
4. Choose network LB, client-side LB, or a combination of both.
5. Design service discovery, readiness, and health policies.
6. Build per-instance connection pools and set resource limits.
7. Pick an algorithm matching capacity and workload.
8. Determine which interactions need affinity or state sharing.
9. Define retries, idempotency, circuit breakers, and reconnects.
10. Design draining for short requests and long-lived streams.
11. Measure connections, interactions, throughput, latency, and failures per instance.
12. Test distribution, node failure, timeouts, stream cancellation, and rolling deployments.

Network-layer connection balancing distributes sockets and simplifies access endpoints. Client-side request balancing selects an instance for each new interaction. For RSocket, these two levels must be distinguished because a single long-lived connection can carry many requests and streams. Choosing the right boundary, managing connection pools, and designing retries/affinity around the interaction lifecycle enables effective load distribution while preserving realtime semantics.

## Key Takeaways

- L4 load balancers typically select a backend for a new TCP connection.
- L7 proxies select a backend during the HTTP/WebSocket handshake; upgraded tunnels usually keep the same backend.
- An RSocket connection multiplexes many interactions and does not automatically rebalance individual requests at the network layer.
- Client-side balancing selects an instance for new interactions via a connection pool.
- Request-stream and request-channel bind to one responder for the duration of the interaction.
- Service discovery must keep instances, health, and readiness up to date.
- Round robin fits uniform capacities; weighted/least-outstanding fits uneven workloads.
- Affinity is required when session state demands it, but can create hotspots.
- Retrying timeouts must account for unknown outcomes and idempotency.
- Draining must stop new requests, wait for existing streams, and coordinate reconnects.
- Measure connections, active interactions, throughput, latency, and errors per instance.

## References

- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — RSocketRequester API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.html)
- [Spring Cloud Commons — Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html)
- [NGINX — TCP and UDP Load Balancing](https://docs.nginx.com/nginx/admin-guide/load-balancer/tcp-udp-load-balancer/)
- [HAProxy — Configuration Manual](https://docs.haproxy.org/)
