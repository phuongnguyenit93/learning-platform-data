# Service Discovery and Updating Connection Target Lists

In a multi-instance RSocket system, clients typically know a service name like `device-service`, but should never hardcode individual pod IPs or hostnames in source code. Service discovery finds available instances and supplies the information clients need to open connections. When instances are added, removed from the cluster, or transition to not-ready, the target list must be updated so new requests select appropriate instances.

RSocket usually keeps connections open long-term and multiplexes multiple streams over the same connection. Consequently, load balancing occurs primarily when choosing an instance to open a connection or selecting an existing connection for a new request. An already running stream normally remains bound to the opened connection; updating the instance list does not automatically move that stream to another pod. The design must combine discovery, selection, connection pooling, and graceful draining.

## 1. Distinguishing Service Discovery, Load Balancing, and Connection Management

These three responsibilities are related but not identical:

| Component | Question to Answer | Result |
|---|---|---|
| Service discovery | Which instances are currently advertised for the service? | List of endpoints with metadata |
| Load balancing | Among valid endpoints, which one should be picked for the next connection/request? | A target chosen by algorithm and policy |
| Connection manager | Is there already a usable RSocket connection to that target? | Ready requester/socket or a new connect operation |

For example, the registry returns three `device-service` instances. The selector picks an instance in a zone close to the client. The connection manager looks for an active requester to that instance; if none exists, it opens a new TCP/WebSocket connection. That requester is then reused across many interactions.

```mermaid
flowchart TD
    A[Service name: device-service] --> B[Service discovery]
    B --> C[Endpoint snapshot]
    C --> D[Health and policy filters]
    D --> E[Load balancer]
    E --> F[Selected instance]
    F --> G[Connection manager]
    G --> H{Connection usable?}
    H -- Yes --> I[Reuse RSocket connection]
    H -- No --> J[Connect TCP or WebSocket]
    J --> I
    I --> K[Send new request / open stream]
```

Do not lump all three responsibilities into a single method that reads a host list and calls `connectTcp`. Separating them lets the application swap registries or instance selection algorithms without rewriting business handlers.

## 2. Service Discovery Sources

The discovery source depends on the deployment platform:

| Source | How It Works | Appropriate When |
|---|---|---|
| Service registry such as Eureka, Consul, or Nacos | Instances register/deregister and update health/metadata | System uses a centralized registry or Spring Cloud service discovery |
| Kubernetes Service DNS | Service name resolves to a virtual IP or endpoints per cluster configuration | Application runs in Kubernetes and accepts Service-level load balancing |
| Kubernetes headless Service / EndpointSlice | DNS or API supplies specific pod/endpoint addresses | Client needs to pick instances itself or needs per-pod metadata |
| Cloud service discovery | Cloud platform provides service endpoints/health | Application is deployed on the corresponding cloud infrastructure |
| Static configuration | Host/port declared per environment | Local development, testing, or small fixed clusters |

Spring Cloud `DiscoveryClient` provides an API to read instances by service ID when the application integrates an appropriate discovery implementation. Kubernetes DNS can be sufficient for many systems; do not add a separate registry if Service/EndpointSlice already meets requirements. Conversely, if selection needs zone, weight, metadata, or transport type, client-side discovery may need to read specific instance lists.

Do not confuse a logical service name with a connection address. `device-service` is a lookup identifier; `10.2.4.18:7000` or `device-7.internal:7000` is an endpoint that can change over the instance lifecycle.

## 3. Registry and Instance Health/Readiness

An instance should be advertised as a traffic-receiving endpoint only after it is ready to serve. Having an open process port does not necessarily mean the application has finished initializing codecs, security, dependencies, or handlers.

An instance lifecycle typically includes:

1. Process starts and binds the RSocket server.
2. Application finishes initializing required dependencies.
3. Readiness transitions to ready and the instance is registered/added to the traffic-receiving list.
4. Instance serves requests and updates health.
5. On shutdown, instance transitions to not-ready or deregisters before closing its listener.
6. After a drain period, remaining connections are closed and the process exits.

A discovery registry may filter instances by health status, yet the client should still check essential operational conditions such as whether the endpoint has an RSocket port, supported transport, and valid metadata. Active health checks can be combined with passive health from connection failures, timeouts, or circuit breakers.

Do not use liveness in place of readiness. Liveness answers whether the process needs a restart; readiness answers whether the instance should receive new traffic. A draining instance may still be alive, yet must be excluded from new connection selection.

## 4. Service Instance Metadata

An endpoint record should contain enough information to open a connection and apply policies:

| Field | Purpose | Example |
|---|---|---|
| `instanceId` | Stable identifier during the instance's lifetime | `device-service-pod-a7` |
| `serviceId` | Logical service name | `device-service` |
| `host` | Connectable host or IP | `10.2.4.18` |
| `port` | RSocket TCP port or WebSocket port | `7000` |
| `transport` | Transport type | `TCP`, `WEBSOCKET` |
| `path` | WebSocket mapping path if applicable | `/rsocket` |
| `secure` | Whether TLS is required | `true` |
| `zone` | Deployment zone | `zone-a` |
| `weight` | Relative weight | `100` |
| `status` | Traffic-acceptance status | `READY`, `DRAINING` |

The registry can provide host, port, secure flag, and metadata. With RSocket, agree on a port/path convention: an application might expose HTTP/WebSocket on its web port while running TCP RSocket on a separate port. Do not blindly assume `ServiceInstance.getPort()` is always the RSocket port if the deployment registers an HTTP port.

Discovery metadata is not an authentication source. Clients must not trust an endpoint merely because it advertises `secure=false` or a special role. Security must still be verified with TLS, certificates, and connection/request authentication.

## 5. Kubernetes DNS and Differences Between Service and Headless Service

A Kubernetes Service provides a stable DNS name for a group of pods. With a ClusterIP Service, clients connect to a virtual IP; cluster networking picks a backend for the new TCP connection. With RSocket, once the TCP connection is established, multiple multiplexed streams on that connection typically continue going to the same backend.

A Headless Service (`clusterIP: None`) provides DNS records for individual endpoints rather than a single virtual IP. This can let clients discover pod addresses and pick instances themselves, but clients must handle DNS TTL/caching, pod readiness, endpoint changes, and stale addresses.

| Model | What the Client Sees | Who Picks the Pod? | RSocket Notes |
|---|---|---|---|
| ClusterIP Service | One DNS name/virtual IP | Kubernetes networking on connection open | Each connection pins to one backend; multiple streams on the connection share that backend |
| Headless Service | One or more pod addresses via DNS | Client or DNS resolver depending on usage | Must refresh addresses and exclude unready pods |
| Client-side registry | Explicit list of instances | Client load balancer | Can select by zone, weight, health, and connection count |

JVM and resolver DNS caches can hold addresses longer than the TTL the application expects. If using DNS to discover specific instances, check the caching policy of your runtime and resolver. Do not resolve DNS once at startup and hold pod IPs forever.

## 6. Reading Instance Lists with DiscoveryClient

With Spring Cloud, a common abstraction is `DiscoveryClient`. For example, service ID configured via properties:

```yaml
app:
  rsocket:
    discovery:
      service-id: device-service
      refresh-interval: 10s
      max-stale: 60s
```

An internal model decouples the discovery API from connection logic:

```java
public record RSocketTarget(
    String instanceId,
    String host,
    int port,
    boolean secure,
    String transport,
    String websocketPath,
    String zone,
    int weight
) {}
```

Example mapping from `ServiceInstance`:

```java
List<RSocketTarget> discover(DiscoveryClient discoveryClient,
                             String serviceId) {
    return discoveryClient.getInstances(serviceId).stream()
        .map(instance -> new RSocketTarget(
            instance.getInstanceId(),
            instance.getHost(),
            rsocketPort(instance),
            instance.isSecure(),
            instance.getMetadata().getOrDefault("rsocket.transport", "TCP"),
            instance.getMetadata().getOrDefault("rsocket.path", "/rsocket"),
            instance.getMetadata().getOrDefault("zone", "default"),
            parseWeight(instance.getMetadata().get("weight"))))
        .toList();
}
```

`rsocketPort(instance)` and `parseWeight(...)` are application functions implemented according to the instance registration convention. Do not blindly replace them with `instance.getPort()` if the service registers multiple ports. Validate port, transport, path, weight, and instance ID before publishing endpoints.

`DiscoveryClient` is a synchronous API in many implementations. Never perform registry network I/O directly on the Netty event loop. Read discovery on an appropriate scheduler or use a reactive discovery API if the implementation provides one.

## 7. Updating the Target List Without Letting Requests Read Partial State

Never clear the old list and then call the registry to populate the new list. Between those two operations, requests could find no endpoints. If the registry temporarily fails, that approach can even turn a discovery error into a "no service available" state.

A safe pattern is to construct a complete new snapshot, validate it, and then swap the current snapshot via an atomic operation:

```java
@Component
public class RSocketTargetDirectory {
    private final AtomicReference<List<RSocketTarget>> targets =
        new AtomicReference<>(List.of());

    public List<RSocketTarget> snapshot() {
        return targets.get();
    }

    public void replace(List<RSocketTarget> discovered) {
        List<RSocketTarget> next = discovered.stream()
            .filter(this::isValid)
            .filter(this::isReady)
            .toList();
        targets.set(List.copyOf(next));
    }

    private boolean isValid(RSocketTarget target) {
        return target.instanceId() != null
            && !target.instanceId().isBlank()
            && target.host() != null
            && !target.host().isBlank()
            && target.port() > 0
            && target.port() <= 65535
            && target.weight() > 0;
    }

    private boolean isReady(RSocketTarget target) {
        return true; // Replace with the application's readiness/health policy
    }
}
```

An immutable snapshot lets in-flight requests reading the old list complete without seeing mid-mutation collections. Subsequent requests use the new snapshot after `AtomicReference` updates. In production, `isReady` must rely on actual discovery/health state, not return a hardcoded `true`.

If reading the registry fails, keep the last-known-good snapshot within the configured `max-stale` window and track snapshot age. Once past the stale limit, you can stop picking endpoints or switch to degraded mode. If the registry validly returns an empty list, that differs from a query failure; do not keep deregistered endpoints merely to avoid an empty list.

## 8. Scheduling Refreshes and Avoiding Overlapping Refreshes

Instance lists can be updated by polling, registry events/watches, or a combination of both. Polling is simple but introduces detection lag; watches reduce lag but require handling reconnects and initial snapshot synchronization.

Example polling a synchronous `DiscoveryClient`:

```java
@Component
public class RSocketDiscoveryRefresher {
    private final DiscoveryClient discoveryClient;
    private final RSocketTargetDirectory directory;
    private final AtomicBoolean refreshing = new AtomicBoolean();

    @Scheduled(fixedDelayString = "${app.rsocket.discovery.refresh-interval:10s}")
    public void refresh() {
        if (!refreshing.compareAndSet(false, true)) {
            return;
        }

        Mono.fromCallable(() ->
                discover(discoveryClient, "device-service"))
            .subscribeOn(Schedulers.boundedElastic())
            .doOnNext(directory::replace)
            .doOnError(error -> log.warn(
                "RSocket discovery refresh failed", error))
            .doFinally(signal -> refreshing.set(false))
            .subscribe();
    }
}
```

This is an illustrative skeleton; the service ID should be injected from properties rather than hardcoded. Configure `@EnableScheduling`, timeouts on registry calls, and error handling that avoids overwriting the snapshot when a refresh fails. `AtomicBoolean` prevents a new refresh from overlapping a previous one if the registry responds slowly.

Do not refresh the list by creating a new scheduler each time. Use an application-managed scheduler/lifecycle. If the discovery API is already reactive, keep the pipeline reactive instead of wrapping it in `fromCallable`.

## 9. Filtering Endpoints Before Passing to the Selector

Not every instance returned by the registry should receive requests. Before selection, filter by:

- Readiness/health and drain status.
- Service ID and compatible contract version.
- Client-supported transport (`TCP` or `WEBSOCKET`).
- Valid port/path and an actual RSocket listener.
- Zone/region per locality policy.
- Endpoint circuit breaker/passive health.
- Configured weight or capacity.

Do not remove an endpoint solely because a single request timed out. A single error could come from the network or caller; use error thresholds, time windows, and ejection durations to avoid flapping. When an endpoint is marked unhealthy, include a controlled retry mechanism to bring it back after health recovers.

Readiness from the registry is usually the primary signal to stop sending new connections. Passive health supplements it with client-side observations: connect failures, abnormal `onClose`, timeouts, or protocol errors. Do not rely on a single source if the system needs fast recovery while avoiding false positives.

## 10. Which Algorithm Should Select an Instance?

After filtering, the selector chooses the target for the next connection or request.

| Algorithm | How It Works | Appropriate When | Limitations |
|---|---|---|---|
| Round-robin | Picks each endpoint in turn | Instances are equivalent and requests are fairly uniform | Ignores actual load |
| Random | Picks randomly | Simplicity desired, reduces synchronized selection | Short-term distribution can skew |
| Weighted round-robin | Larger-weight instances receive a higher selection ratio | Instances differ in specs/capacity | Weights must be updated and validated |
| Least outstanding | Picks the endpoint/connection with fewest in-flight requests | Reliable in-flight metrics are available | Long-lived streams make the metric harder to balance |
| Zone/region affinity | Prefers endpoints close to the caller | Reduces cross-zone latency and cost | Needs fallback when local zone runs out of endpoints |

Example round-robin over a snapshot:

```java
public final class RoundRobinTargetSelector {
    private final AtomicInteger sequence = new AtomicInteger();

    public RSocketTarget select(List<RSocketTarget> targets) {
        if (targets.isEmpty()) {
            throw new NoAvailableRSocketTargetException();
        }
        int index = Math.floorMod(sequence.getAndIncrement(), targets.size());
        return targets.get(index);
    }
}
```

This simple code is suitable for illustration. When the snapshot changes, the index is automatically normalized to the new size. Production needs to combine health filters, avoid re-picking an endpoint that just failed within the same retry chain, and have a fallback if the list is empty.

## 11. Load Balancing Happens per Connection, Not Automatically per Frame

RSocket multiplexes multiple streams over one connection. If a TCP-layer load balancer chooses a backend when the connection opens, all streams on that connection typically go to the same instance. Consequently:

- A connection with hundreds of streams can put far more load on one pod than others.
- Adding a new pod does not automatically move running streams onto the new pod.
- A client may need multiple connections to different instances to distribute load.
- Long-lived request-streams or request-channels usually stay pinned to the chosen endpoint until the interaction ends.

If per-request balancing is needed, the client must select an appropriate connection for each new request from a multi-connection pool. You cannot change the target mid-flight for an already open stream simply by updating the discovery list.

A connection pool can store multiple requesters keyed by `instanceId`. The connection manager should cap connections per instance, detect closed sockets, recreate connections as needed, and dispose unused connections after draining.

## 12. Updating the Connection Pool When Endpoints Are Added or Removed

When the snapshot changes, the connection manager should compare the old and new `instanceId` sets:

| Discovery Change | Connection Manager Action |
|---|---|
| New instance appears | Add to selection pool; connect lazily when a request arrives |
| Instance still exists, unchanged metadata | Keep existing active connection |
| Host/port/transport changed | Treat as a new endpoint; open new connection and drain old connection |
| Instance transitions to `DRAINING`/not-ready | Stop selecting for new requests/connections; give existing streams time to complete |
| Instance is deregistered | Remove from selection; close connection after drain deadline |
| Connection closes abnormally | Mark connection unusable; try another endpoint per retry policy |

You do not necessarily need to connect to every instance immediately on refresh. Lazy connecting avoids opening bursts of sockets to unused instances. For workloads requiring warm pools, pre-create a bounded number of connections in a controlled manner.

When an instance is removed, do not close the connection immediately if requests/streams need to finish. Transition the connection to draining: stop accepting new requests, track in-flight interactions, wait until deadline, and then dispose remaining state. Clients must handle unknown outcomes if commands are interrupted after the server may have committed.

## 13. Example Selecting a Target and Opening an RSocketRequester

Separate endpoint selection from the connection factory:

```java
public interface RSocketRequesterFactory {
    Mono<RSocketRequester> connect(RSocketTarget target);
}

public class DeviceClient {
    private final RSocketTargetDirectory directory;
    private final RSocketTargetSelector selector;
    private final RSocketConnectionPool pool;

    public Mono<DeviceStatus> status(DeviceQuery query) {
        return Mono.defer(() -> {
            RSocketTarget target = selector.select(directory.snapshot());
            return pool.getOrConnect(target)
                .flatMap(requester -> requester
                    .route("devices.status")
                    .data(query)
                    .retrieveMono(DeviceStatus.class));
        });
    }
}
```

`RSocketConnectionPool` is an application abstraction managing requesters per target; it should use `instanceId` and an endpoint fingerprint to detect address changes, bound the pool, evict disposed connections, and handle reconnects. `getOrConnect` must ensure concurrent requests to the same target do not create unbounded duplicate connections.

The factory can select transport:

```java
public Mono<RSocketRequester> connect(RSocketTarget target) {
    RSocketRequester.Builder builder = requesterBuilderFactory.create();

    builder.dataMimeType(MimeTypeUtils.APPLICATION_JSON)
        .metadataMimeType(COMPOSITE_METADATA);

    return switch (target.transport()) {
        case "TCP" -> builder.connectTcp(target.host(), target.port());
        case "WEBSOCKET" -> builder.connectWebSocket(
            toWebSocketUri(target));
        default -> Mono.error(new UnsupportedTransportException(
            target.transport()));
    };
}
```

This is a skeleton; `requesterBuilderFactory` must produce builders configured consistently with the application's codecs/security. For WebSocket, `toWebSocketUri` must construct a `ws` or `wss` URI with the exact port/path matching the deployment. Do not guess the path or port from an HTTP endpoint.

## 14. Handling Stale Endpoints and Discovery Failures

Discovery can become temporarily unreachable while existing endpoints remain operational. Applications must distinguish:

- **Refresh succeeded, list has instances:** replace snapshot with validated list.
- **Refresh succeeded, empty list:** registry says zero instances currently exist; stop selecting deregistered endpoints.
- **Refresh failed:** no new data; keep last-known-good snapshot within `max-stale` if policy permits and raise a warning.
- **Snapshot too stale:** stop using endpoints or switch to degraded mode depending on request criticality.
- **Endpoint connect failure:** mark passive unhealthy for a bounded duration, try another target if retrying the operation is safe.

Do not hold old endpoints indefinitely because requests could be routed to deleted pods or reused IPs. Conversely, do not wipe the entire list on a single brief polling failure, which could turn a registry hiccup into a wider outage.

Discovery retries should use backoff and jitter. If every client refreshes on the exact same fixed schedule, the registry can suffer simultaneous request bursts. With watch/stream discovery, reconnect the watch and fetch a fresh full snapshot when gaps are detected.

## 15. Zone Affinity and Weighted Endpoints

If instances carry zone metadata, clients can prefer endpoints in the same zone to reduce latency and cross-zone traffic costs. Policies must fall back to other zones when the nearest zone runs out of healthy endpoints.

Weight can express relative capacity, but should not be taken blindly from a self-reported number if callers do not control that source. Weights should be governed by deployment/configuration or a trusted registry. If weights update dynamically, use snapshot versioning so all requests observe a consistent set of values.

For long-lived streams, zone affinity can create long-lasting connections to one zone and skew load distribution. Monitor stream count, byte rate, and in-flight load per instance rather than counting connections alone.

## 16. Security During Discovery and Connection

Discovery only answers "which addresses can be called"; it does not prove an endpoint is trustworthy or that the caller has access rights.

- Verify the server via TLS certificates and hostname verification when using TLS.
- Never disable certificate validation to work around hostname issues from discovery endpoints.
- Restrict registry access so only authorized workloads can register instances for sensitive services.
- Never read credentials from self-reported instance metadata; use a secret manager and identity provider.
- Authenticate callers and authorize routes on the server as usual.
- Validate transport/port/path against an allowlist to avoid connecting to arbitrary endpoints via tampered metadata.
- Never log tokens, private keys, or URIs containing credentials.

If connecting to a pod IP while the certificate was issued for a DNS service name, hostname verification may fail. Design SANs/certificates and server name verification to match the infrastructure; do not solve it by skipping TLS verification.

## 17. Testing Discovery and Endpoint Updates

Testing should cover both list lifecycle and connection lifecycle:

1. Discovery returns multiple valid instances; selector picks targets.
2. Instances missing an RSocket port or using an unsupported transport are filtered out.
3. Not-ready or draining instances are not selected for new connections.
4. Newly added instances appear in the snapshot and can receive new connections.
5. Deregistered instances receive no new requests while active streams drain within deadline.
6. Temporary registry failure preserves the last-known-good snapshot within stale bounds.
7. Successful empty list from registry clears old endpoints per policy.
8. Slow refreshes do not trigger overlapping concurrent refreshes.
9. Two concurrent requests do not create duplicate connections beyond pool limits.
10. Abnormal connection closure triggers selection of another endpoint if retry is safe.
11. Host/port/path change creates a new connection and drains the old one.
12. DNS/EndpointSlice changes are reflected after refresh/cache expiry.
13. Zone affinity falls back when the local zone has no instances.
14. TLS hostname mismatch is rejected and clearly observed.
15. Rolling deployments do not cause all clients to reconnect simultaneously.

You can use a fake `DiscoveryClient` or test registry to drive the instance list. Integration tests should start RSocket servers on multiple ports, update the endpoint directory, and verify new requests reach the expected instances. Unit tests that check only round-robin math do not prove the connection pool evicts disposed requesters or drains properly.

## 18. Metrics and Operations

Track the following metrics:

- Discovered, ready, draining, and filtered instance counts per service ID.
- Current snapshot age, refresh duration, and refresh error rate.
- Endpoint selection counts by instance/zone/weight.
- Active, connecting, disposed, and draining connection counts per instance.
- Stream/in-flight request counts, byte rates, and latencies per endpoint.
- Connect failures, abnormal connection closes, timeouts, and circuit-breaker ejections.
- Zone fallback counts, target retries, and requests rejected due to no available endpoints.
- Drain duration and interactions terminated on deadline expiry.

Do not use dynamic IPs, high-cardinality instance IDs, or user IDs as unbounded metric labels. Normalized endpoints and instance IDs can be recorded in structured logs for investigation without logging credentials. Alert when snapshots go stale, a service has zero ready endpoints, or an instance receives abnormally skewed load.

## 19. Design Rules

1. Use a stable service ID for discovery; never hardcode pod IPs in clients.
2. Choose an appropriate discovery source: registry, Kubernetes Service/EndpointSlice, cloud discovery, or static config for simple setups.
3. Register instances after readiness is achieved and deregister before shutdown.
4. Model endpoints with instance ID, host, port, transport, path, zone, weight, and status.
5. Read discovery off the event loop and validate endpoints before publishing.
6. Update immutable snapshots with an atomic swap; distinguish refresh errors from valid empty lists.
7. Filter readiness/health, transport, and metadata before load balancing.
8. Select an instance when creating a connection or picking a requester from the pool; never assume per-frame rebalancing.
9. Reuse connections within bounds, watch `onClose`, and evict disposed connections.
10. When an instance is removed, stop picking it for new work and drain active streams before disposing.
11. Use backoff/jitter, max-stale, and passive health to handle discovery/network failures.
12. Protect the registry, TLS, hostname verification, and credentials; do not trust discovery metadata as identity.
13. Test additions/removals, stale snapshots, concurrent refreshes, pool updates, failovers, and rolling deployments.

Service discovery provides an endpoint list that changes over the cluster lifecycle; the load balancer selects an appropriate instance; the connection manager turns that choice into a reusable requester/socket. For RSocket, remember that one connection can carry many streams and stay pinned to its selected backend long-term. Safe snapshot updates, per-instance pool management, and controlled drain/reconnect keep clients selecting healthy targets as the system scales or rolls out updates.
