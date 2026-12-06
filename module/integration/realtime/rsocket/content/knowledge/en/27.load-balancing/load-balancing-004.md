# Introduction to rsocket-load-balancer and Load-Based Server Selection

RSocket Java provides `rsocket-load-balancer` for client-side load balancing. Instead of pinning a single server address for the entire application lifecycle, the client maintains a set of RSocket connections to discovered servers and picks a connection for each new interaction.

The library includes two built-in strategies: `RoundRobinLoadbalanceStrategy` distributes requests in a round-robin order; `WeightedLoadbalanceStrategy` factors in availability and usage statistics of each connection. The server list comes from a `Publisher<List<LoadbalanceTarget>>`, allowing an application to wire the library to Eureka, Consul, Kubernetes discovery, or a custom registry and update the pool as topology changes.

## 1. What Is Client-Side Load Balancing?

With RSocket, a client can open connections to multiple server instances. Each connection can multiplex many streams and interactions. Client-side load balancing chooses which connection will receive a new request.

```text
                 Service Discovery
                 orders-service
                       |
                       | instance list
                       v
              LoadbalanceTarget publisher
                       |
                       v
              LoadbalanceRSocketClient
                 /       |       \
                /        |        \
               v         v         v
          RSocket A   RSocket B   RSocket C
             |           |           |
             v           v           v
          Server A    Server B    Server C
```

Each component has a distinct responsibility:

- **Service discovery** finds registered instances and supplies endpoints/transports for connecting.
- **`LoadbalanceTarget`** represents a server with a unique key identifier and a `ClientTransport` used to open an RSocket.
- **`LoadbalanceRSocketClient`** maintains a pool of RSockets and picks one connection for a new interaction.
- **`LoadbalanceStrategy`** decides which RSocket to pick from the currently available set of connections.
- **RSocket server** continues processing requests using standard interaction models and flow control.

`rsocket-load-balancer` is a client-side load balancer. It is neither an L4/L7 proxy in front of the server cluster nor does it automatically register or discover services. The application must supply the target list from a discovery source.

## 2. Adding Dependencies

The module is published under Maven coordinates `io.rsocket:rsocket-load-balancer`. At the time of writing, the latest release on the `rsocket-java` Releases page is `1.1.5`; all RSocket modules should be aligned to the same version.

For Gradle:

```kotlin
dependencies {
    implementation("io.rsocket:rsocket-load-balancer:1.1.5")
    implementation("io.rsocket:rsocket-transport-netty:1.1.5")
}
```

For Maven:

```xml
<dependencies>
    <dependency>
        <groupId>io.rsocket</groupId>
        <artifactId>rsocket-load-balancer</artifactId>
        <version>1.1.5</version>
    </dependency>
    <dependency>
        <groupId>io.rsocket</groupId>
        <artifactId>rsocket-transport-netty</artifactId>
        <version>1.1.5</version>
    </dependency>
</dependencies>
```

If the application uses Spring Boot RSocket, keep Spring dependencies compatible with the RSocket version managed by dependency management. When overriding the RSocket version, align `rsocket-core`, `rsocket-load-balancer`, and transport together; avoid having mismatched RSocket module versions on the classpath.

The load balancing APIs live in the `io.rsocket.loadbalance` package, including `LoadbalanceRSocketClient`, `LoadbalanceTarget`, `LoadbalanceStrategy`, `RoundRobinLoadbalanceStrategy`, and `WeightedLoadbalanceStrategy`.

## 3. LoadbalanceTarget and Target Publisher

`LoadbalanceTarget` holds two pieces of information:

- `key`: a unique identifier of the server instance within the pool.
- `transport`: the `ClientTransport` used to connect to that server, such as TCP or WebSocket.

Create a target using the factory method:

```java
LoadbalanceTarget target = LoadbalanceTarget.from(
        "orders-node-a",
        TcpClientTransport.create("10.20.0.11", 7000)
);
```

`key` should remain stable throughout an instance's lifetime. You can use the instance ID provided by the service registry. Do not share the same key across all nodes; if two endpoints share a key, the pool cannot distinguish them as two independent targets. When an instance is replaced by a new incarnation with a different endpoint, use the new registry-provided identity so the pool recognizes the new target.

`LoadbalanceRSocketClient` accepts a `Publisher<List<LoadbalanceTarget>>`. Each time the publisher emits a list, that list describes a snapshot of targets the client should load-balance across. The publisher can emit updated snapshots periodically or as servers are added, removed, or change endpoints.

Example for a static cluster:

```java
Flux<List<LoadbalanceTarget>> targets = Flux.just(List.of(
        LoadbalanceTarget.from(
                "orders-a",
                TcpClientTransport.create("10.20.0.11", 7000)),
        LoadbalanceTarget.from(
                "orders-b",
                TcpClientTransport.create("10.20.0.12", 7000)),
        LoadbalanceTarget.from(
                "orders-c",
                TcpClientTransport.create("10.20.0.13", 7000))
));
```

The snapshot above fits a fixed endpoint list. In environments with autoscaling or changing instance IPs/ports, the publisher must continue emitting new snapshots.

## 4. LoadbalanceRSocketClient

`LoadbalanceRSocketClient` implements `RSocketClient`. It is built from a target publisher and a template `RSocketConnector`. The template connector is used to connect to each target's transport, so shared settings such as keepalive, MIME types, authentication metadata, or interceptors apply to connections in the pool.

Creating a client with round-robin:

```java
LoadbalanceRSocketClient client = LoadbalanceRSocketClient
        .builder(targets)
        .connector(RSocketConnector.create()
                .keepAlive(Duration.ofSeconds(30), Duration.ofMinutes(2)))
        .roundRobinLoadbalanceStrategy()
        .build();
```

`roundRobinLoadbalanceStrategy()` is the default strategy, so it can be written more concisely:

```java
LoadbalanceRSocketClient client = LoadbalanceRSocketClient.create(
        RSocketConnector.create(),
        targets
);
```

To use the weighted strategy:

```java
LoadbalanceRSocketClient client = LoadbalanceRSocketClient
        .builder(targets)
        .connector(RSocketConnector.create())
        .weightedLoadbalanceStrategy()
        .build();
```

The builder also accepts a custom `LoadbalanceStrategy` via `.loadbalanceStrategy(strategy)`. The client supports interactions such as request-response, fire-and-forget, request-stream, request-channel, and metadata push.

When the application shuts down, dispose the client to close pool-managed components and connections:

```java
client.dispose();
```

In a Spring application, manage the lifecycle of the client/requester via bean lifecycle rather than creating a new load balancer per request.

## 5. RoundRobinLoadbalanceStrategy

Round-robin selects RSockets from the current list in rotation. Example with three servers:

```text
Request 1  -> Server A
Request 2  -> Server B
Request 3  -> Server C
Request 4  -> Server A
Request 5  -> Server B
Request 6  -> Server C
```

Advantages:

- Easy to understand, minimal configuration.
- Distributes new interactions fairly evenly when servers have comparable capacity.
- Suitable when request workloads are fairly uniform and there are no metrics differentiating server capacity.

Limitations:

- Every request counts equally regardless of processing duration.
- Does not balance based on server CPU, memory, or latency.
- If one server takes much longer to process requests, equal request distribution does not mean equal actual load.

Round-robin works well as a baseline for comparison in load tests. If servers have varying capacities or request processing times fluctuate widely, evaluate the weighted strategy and actual metrics.

## 6. WeightedLoadbalanceStrategy

`WeightedLoadbalanceStrategy` assigns weights to each RSocket based on availability and usage statistics. Weights are used to select connections better able to serve requests.

Metrics provided by the `WeightedStats` API include:

| Metric | Meaning |
| --- | --- |
| `weightedAvailability()` | Weighted availability of the RSocket |
| `pending()` | Number of tracked pending/in-flight requests |
| `predictedLatency()` | Predicted latency based on request statistics |
| `lowerQuantileLatency()` | Lower-quantile latency benchmark |
| `higherQuantileLatency()` | Higher-quantile latency benchmark |

An `RSocket`'s availability is a positive signal representing readiness; higher is better and `0.0` means unavailable. This is not a CPU percentage. Do not interpret availability directly as CPU utilization or memory usage.

When `WeightedLoadbalanceStrategy` is used via `LoadbalanceRSocketClient`, the strategy automatically configures `WeightedStatsRequestInterceptor` on the connector to track request lifecycles and update statistics. The application does not need to create `weightedStatsResolver` manually in this case.

Create the strategy via factory:

```java
WeightedLoadbalanceStrategy strategy = WeightedLoadbalanceStrategy.create();
```

Or customize the number of attempts to pick a pair of RSockets with non-zero availability:

```java
WeightedLoadbalanceStrategy strategy = WeightedLoadbalanceStrategy.builder()
        .maxPairSelectionAttempts(8)
        .build();
```

The default `maxPairSelectionAttempts` is 5. When the pool has more than two connections, the strategy tries to randomly pick a pair of connections with non-zero availability; if attempts exceed the limit, the last selected pair is used. The weighted strategy selects based on request statistics and availability, not as a direct cluster-wide CPU/memory controller.

### 6.1. When Should You Choose Weighted?

The weighted strategy is worth trying when:

- Servers have differing hardware specs or processing capacities.
- Request processing times vary significantly.
- A server occasionally slows down due to GC, downstream issues, or background load.
- The client generates enough traffic for latency and pending statistics to be meaningful.

Do not expect the weighted strategy to produce identical distribution across all servers. A faster server may receive more requests; this may be the desired outcome when minimizing latency and utilizing available capacity.

## 7. Availability Does Not Mean CPU Load

`RSocket.availability()` provides a readiness signal for connection selection. The weighted strategy also tracks request lifecycle and latency on the client side. These two signals are more informative than pure round-robin, but do not automatically replace server monitoring.

If business logic needs to select by CPU, memory, queue depth, or tenant limits, you must design additional feedback from the server or a custom strategy. For example, servers can advertise availability based on application load acceptance state, or the registry can supply periodically updated metadata/weights.

Do not feed stale CPU metrics or overly slow health checks into decisions without accounting for update delay. A newly overloaded server may continue receiving requests until the registry emits a new snapshot. Set appropriate thresholds, hysteresis, and refresh intervals to prevent constant target oscillation.

## 8. Connecting with Spring RSocketRequester

Since version 5.3, Spring Framework supports load balancing directly via `RSocketRequester.Builder.transports(...)`. This method takes:

- `Publisher<List<LoadbalanceTarget>>`: publisher supplying target snapshots, which can update periodically.
- `LoadbalanceStrategy`: strategy for choosing a target.

Example using a static target list:

```java
RSocketRequester requester = RSocketRequester.builder()
        .transports(targets, new RoundRobinLoadbalanceStrategy());
```

Business code then uses the requester normally:

```java
Mono<OrderView> order = requester
        .route("orders.find")
        .data(new FindOrder("ORD-2026-018"))
        .retrieveMono(OrderView.class);
```

You can swap round-robin for the weighted strategy without changing route calls:

```java
RSocketRequester requester = RSocketRequester.builder()
        .transports(targets, WeightedLoadbalanceStrategy.create());
```

With Spring `RSocketRequester`, the framework manages data/metadata serialization and provides a high-level request API. Configuration for `RSocketStrategies`, authentication metadata, keepalive, and interceptors still must match the server.

## 9. Updating the Target List from Spring Cloud Discovery

`rsocket-load-balancer` does not call Eureka, Consul, or the Kubernetes API on behalf of the application. A common integration pattern is to use `ReactiveDiscoveryClient` from Spring Cloud Commons to fetch `ServiceInstance` objects, map them into `LoadbalanceTarget`, and emit periodic snapshots. The application needs the discovery starter/implementation matching its registry.

The example below assumes the registry returns the RSocket TCP port in `ServiceInstance.getPort()`. If the application registers HTTP and RSocket ports separately, store the RSocket port in registry metadata and read that field instead of `getPort()`.

```java
@Configuration
public class OrdersRSocketClientConfiguration {

    private static final Logger log = LoggerFactory.getLogger(
            OrdersRSocketClientConfiguration.class);

    @Bean
    RSocketRequester ordersRequester(
            RSocketRequester.Builder builder,
            ReactiveDiscoveryClient discoveryClient) {

        AtomicReference<List<LoadbalanceTarget>> lastKnownTargets =
                new AtomicReference<>(List.of());

        Flux<List<LoadbalanceTarget>> targetUpdates = Flux.defer(() ->
                discoveryClient.getInstances("orders-service")
                        .map(instance -> LoadbalanceTarget.from(
                                instance.getInstanceId() != null
                                        ? instance.getInstanceId()
                                        : instance.getHost() + ":" + instance.getPort(),
                                TcpClientTransport.create(
                                        instance.getHost(), instance.getPort())))
                        .collectList()
                        .timeout(Duration.ofSeconds(3))
                        .doOnNext(lastKnownTargets::set)
                        .onErrorResume(error -> {
                            log.warn("Unable to refresh RSocket targets list", error);
                            return Mono.just(lastKnownTargets.get());
                        })
                        .flux()
        ).repeatWhen(repeats -> repeats.delayElements(Duration.ofSeconds(5)));

        return builder
                .rsocketConnector(connector -> connector.keepAlive(
                        Duration.ofSeconds(30), Duration.ofMinutes(2)))
                .transports(targetUpdates, WeightedLoadbalanceStrategy.create());
    }
}
```

The update flow works as follows:

1. `Flux.defer` invokes service discovery each time the publisher is resubscribed.
2. Each `ServiceInstance` is converted into a `LoadbalanceTarget` keyed by instance ID with a TCP transport.
3. `collectList()` produces a complete snapshot so the pool receives it atomically.
4. `lastKnownTargets` retains the most recent successful snapshot.
5. If discovery fails or times out, the publisher re-emits the latest snapshot instead of terminating the update stream.
6. `repeatWhen` waits 5 seconds before querying discovery again.

When discovery successfully returns an empty snapshot—for instance, no instances are currently registered—the empty snapshot is emitted and the pool has no targets to pick. When discovery fails transiently—for example, the registry is unreachable—the last successful snapshot is retained. Consider setting a maximum staleness age for old data; do not keep stale endpoints indefinitely if discovery fails for an extended period.

In WebSocket systems, replace `TcpClientTransport` with `WebsocketClientTransport` using the full WebSocket URI, including scheme, host, port, and server mapping path. Use `wss://` when connecting over TLS.

## 10. Why Must the Target Publisher Keep Emitting?

The pool can evict an unhealthy connection from the active connection set. If the target publisher emits only once via `Flux.just(initialTargets)` and then completes, it cannot announce a new instance or a previously failed instance that has recovered.

Example scenario:

```text
T0: Discovery emits [A, B, C]
T1: Client connects to A, B, C
T2: B goes down; pool evicts failed connection B
T3: Discovery emits [A, C, D]
T4: Pool receives new snapshot and can connect to D
T5: B restarts and re-registers
T6: Discovery emits [A, B, C, D]
T7: Pool receives new snapshot and considers B as a target again
```

The publisher must stay alive to emit future snapshots. If the publisher completes after the first emission, the pool never learns about reappearing targets. This can also lead to `Pool is exhausted` errors once every connection in the pool has been evicted without any new snapshot arriving.

Keeping an instance's key stable helps the pool identify targets across snapshots. When an instance changes IP or port, update the transport in the snapshot and ensure the key reflects the exact identity used by the registry.

## 11. Load Balancing Is Neither Retry nor Resumption

These three mechanisms solve different problems:

| Mechanism | Goal | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| Load balancing | Pick an RSocket from the pool for a new interaction | Does not automatically replay a failed request |
| Reconnect | Recreate the connection when transport drops per connector policy | Does not automatically pick a different instance if transport still points to the old endpoint |
| Session resumption | Continue session/streams when both client and server support resume | Not a mechanism for distributing new requests across multiple independent servers |

If a server dies while a request-response is in flight, the request may fail with an error. The caller must decide whether to retry. For operations with side effects, retry only with an idempotency key or duplicate-prevention mechanism.

An already opened request-stream or request-channel stays bound to the RSocket selected for that interaction. Subsequent payloads within the same stream are not redistributed to other servers by the load balancer. When the connection dies, the stream must be handled as an error/cancellation and the application can open a new interaction once an available target exists.

## 12. Connection Pool and Client Scale

`LoadbalanceRSocketClient` manages a pool of RSockets instead of opening a new connection per request. This leverages RSocket multiplexing and lowers transport setup overhead for consecutive requests.

However, connection counts must be calculated across client processes and targets. A client application with many targets can hold many concurrent RSocket connections. If tens of thousands of devices each build pools to every backend instance, total server connection counts can grow rapidly.

Before broad rollout, estimate:

```text
Approximate total connections
  = active client processes
  × connected RSocket targets per pool
```

This is a capacity estimate, not a guarantee of exact internal connection counts for every configuration. Measure actual connection counts with your library version, transport, and client initialization setup.

The formula above assumes one connection per target in each pool. Actual numbers also depend on pool implementation, when targets are connected, health states, and how clients dispose.

With a very large number of clients, consider a gateway/proxy or intermediary layer responsible for holding backend connections so devices only need to connect to one or a few endpoints. Choosing the model depends on latency, isolation, topology, security, and operational needs.

## 13. When to Use RoundRobin, Weighted, or Custom Strategy?

| Strategy | Primary Signal | When to Use |
| --- | --- | --- |
| Round robin | Order in the pool list | Equivalent servers and fairly uniform request load |
| Weighted | RSocket availability and usage statistics | Uneven capacity/latency; want selection based on serving ability |
| Custom `LoadbalanceStrategy` | Application-defined rules | Need affinity, region, tenant, zone, or custom load signals |

A custom strategy can inspect `RSocket.availability()` to filter out connections with zero availability. A minimal example picks the connection with the highest availability:

```java
public final class HighestAvailabilityStrategy implements LoadbalanceStrategy {

    @Override
    public RSocket select(List<RSocket> sockets) {
        return sockets.stream()
                .filter(socket -> socket.availability() > 0.0)
                .max(Comparator.comparingDouble(RSocket::availability))
                .orElseThrow(() -> new IllegalStateException(
                        "No available RSocket in pool"));
    }
}
```

This is merely an illustration using a single signal. It does not track latency or pending requests like the weighted strategy. For complex custom policies, avoid making synchronous calls to discovery, databases, or HTTP services inside `select()`, as it sits on the request selection path and must remain fast and non-blocking.

## 14. Observability and Operations

To confirm whether the load balancer is distributing load effectively, observe both the pool and servers:

- Number of targets in the discovery snapshot and timestamp of the latest snapshot.
- Active, connecting, and evicted RSocket connection counts.
- Requests sent to each server.
- Pending requests, median/quantile latency, and error rates per server.
- Counts of `Pool is exhausted`, connect failures, and reconnects.
- Time from when an instance re-registers until it receives its first request.
- Retry rate and number of requests retried after transport errors.
- Long-lived streams interrupted during server or network incidents.

Do not look solely at total request counts. One server might receive fewer requests yet take longer per request, driving up pending work and latency. Nor should CPU be the only signal; GC, downstream latency, connection limits, and queue depth may be the primary bottlenecks.

## 15. Testing Target Selection and Recovery

Tests should run with a mutable target publisher rather than only a static `Flux.just`.

| Scenario | What to Verify |
| --- | --- |
| Two or three healthy targets | Round-robin distributes new interactions across targets |
| Weighted strategy | Connections with better availability/usage are preferred per tracked stats |
| One target stops | Failed connection is evicted from the active set and new requests use healthy targets |
| Discovery adds instance | New snapshot brings the new target into the pool |
| Discovery removes instance | Unadvertised target is removed on pool update |
| Instance recovers | New snapshot is emitted; verify whether the instance reconnects and re-enters selection |
| Temporary discovery error | Publisher does not complete; stale snapshot retention follows policy |
| No targets remaining | Requests fail cleanly, `Pool is exhausted` metric increments |
| In-flight request when node dies | Stream/request receives an error; do not assume automatic migration to another node |
| Request with side effects | Retries do not create duplicate actions when using an idempotency key |
| Uneven load | Compare latency, pending, and throughput between RoundRobin and Weighted |

Specifically, include a fail-recover test: stop one server, verify it is removed; restart it, verify the registry emits a new snapshot and the server is reconnected. There is a public issue in `rsocket-java` reporting a case where a recovered node failed to rejoin the load-balancing pool (issue #1123, reported on 1.1.3). That issue signals the need to regression-test with the exact version you use; do not assume every release behaves identically.

## 16. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Pool is exhausted` | No available RSockets remain or target publisher stopped emitting new snapshots | Check discovery, publisher lifecycle, and connection status |
| New server receives no requests | Publisher emitted only the initial list or registry did not update | Use a periodic refresh publisher and verify proper instance registration |
| Recovered server still not selected | Target not re-added to snapshot or version-specific pool behavior | Run fail-recover tests with the exact artifact; see issue #1123 |
| Requests still fail while another server is healthy | Current request started on the failed connection and was not retried | Apply bounded retries for safe/idempotent operations |
| Uneven CPU distribution | Round-robin only counts requests; weighted stats are not CPU telemetry | Choose weighted or a custom strategy with appropriate feedback |
| Connection spike | Each client process holds pools to many targets | Estimate connection counts, cap targets, or introduce a gateway |
| Discovery failure empties the pool | Publisher emitted an empty list or completed on transient registry errors | Retain the latest snapshot on error with clear timeout/expiry |
| Requester cannot match route | Client/server disagree on MIME type or route metadata | Check `RSocketStrategies` and routing metadata |

## 17. Implementation Checklist

- [ ] Add `rsocket-load-balancer` and transport modules of the same version.
- [ ] Choose `RoundRobinLoadbalanceStrategy` or `WeightedLoadbalanceStrategy` based on workload.
- [ ] Build `LoadbalanceTarget` with a unique, stable key per server instance.
- [ ] Provide a target publisher emitting `List<LoadbalanceTarget>` that updates on topology changes.
- [ ] Never let the publisher complete after the initial snapshot if the service can scale or recover.
- [ ] Set discovery timeouts and define behavior when discovery fails or returns an empty list.
- [ ] Ensure target transports point to the right RSocket port or WebSocket path.
- [ ] Configure shared connector settings: keepalive, authentication, MIME types, and interceptors.
- [ ] For weighted strategy, monitor latency/pending/availability; do not treat availability as CPU percent.
- [ ] Manage dispose/lifecycle of the load-balanced client or requester.
- [ ] Test node down, node recovery, discovery refresh, and pool exhausted.
- [ ] Retry only safe operations or those with idempotency keys.
- [ ] Measure connection counts as client and target counts grow.

`rsocket-load-balancer` helps Java clients select an RSocket from a pool according to a configured strategy. Round-robin is a simple starting point; the weighted strategy leverages availability and request statistics for more adaptive selection. To withstand autoscaling and node failures, the target publisher must keep receiving snapshots from service discovery, and applications must test both nodes leaving the cluster and rejoining it. Load balancing picks where to send new interactions; retry, resume, and stream recovery still require dedicated policies.

## References

- [RSocket Java — `LoadbalanceRSocketClient` API](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/loadbalance/LoadbalanceRSocketClient.html)
- [RSocket Java — `LoadbalanceTarget` API](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/loadbalance/LoadbalanceTarget.html)
- [RSocket Java — `LoadbalanceRSocketClient.Builder` API](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/loadbalance/LoadbalanceRSocketClient.Builder.html)
- [RSocket Java — `WeightedLoadbalanceStrategy` API](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/loadbalance/WeightedLoadbalanceStrategy.html)
- [RSocket Java — `WeightedStats` API](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/loadbalance/WeightedStats.html)
- [Spring Framework — `RSocketRequester.Builder.transports`](https://docs.spring.io/spring-framework/docs/6.0.18/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.Builder.html)
- [Spring Framework — RSocket reference](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [RSocket Java — Releases](https://github.com/rsocket/rsocket-java/releases)
- [RSocket Java — Issue #1123: node recovery and load balancing](https://github.com/rsocket/rsocket-java/issues/1123)
- [RSocket Java — Spring RSocketRequester load balancing discussion](https://stackoverflow.com/questions/65254112/correct-usage-of-loadbalancersocketclient-with-springs-rsocketrequester)
