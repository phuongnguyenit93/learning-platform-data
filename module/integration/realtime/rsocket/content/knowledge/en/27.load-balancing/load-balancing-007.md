# Controlled Draining When Removing a Server from a Cluster

RSocket maintains long-lived connections and multiplexes multiple interactions over a single connection. When a server is removed from a cluster, updating service discovery or removing its address from the load balancer only prevents new connections from being routed to that node; existing open TCP/WebSocket connections can still send requests and hold streams.

Draining is the phase that transitions a node from accepting traffic to leaving the cluster. A safe procedure must mark the node to stop receiving new traffic, notify current requesters to stop initiating new requests, and wait for or actively terminate in-flight interactions before shutting down the server. RSocket `LEASE` supports the second step; readiness, service discovery, stream-handling policies, and graceful shutdown complete the full process.

## Learning Objectives

After this lesson, learners will be able to:

- Explain why removing a node from a load balancer does not automatically close open RSocket connections.
- Distinguish readiness, service discovery, `LEASE`, and graceful shutdown.
- Enable `LEASE` on Java servers and requesters.
- Issue an empty lease to revoke permission for initiating new requests.
- Reject new `SETUP` frames once a node enters the draining state.
- Shift new requests to remaining available nodes using client-side load balancing.
- Handle in-flight request-response, fire-and-forget, request-stream, and request-channel interactions.
- Design grace periods, timeouts, retries, and business-level resumption mechanisms.
- Test removing a node from a cluster without disrupting the entire service.

## 1. Why Drain Instead of Shutting Down the Server Immediately?

RSocket is a stateful protocol. After `SETUP`, a connection can remain open for a long time and carry multiple concurrent streams. For example, a gateway opens one connection to each server in a cluster; that connection might carry status queries, one-way events, and telemetry streams.

If you kill the server immediately when the orchestrator requests instance replacement:

- In-flight request-response calls may fail mid-execution.
- Fire-and-forget calls may have been sent without the client knowing whether the server processed them.
- Request-streams and request-channels may break mid-exchange.
- Clients may repeatedly reconnect to the shutting-down node if service discovery has not updated yet.
- Simultaneous retries may spike load on remaining nodes.

| State | Accepts New Connections | Accepts New Requests on Old Connections | Handles In-Flight Interactions |
|---|---|---|---|
| READY | Yes | Yes | Continues |
| DRAINING | No | No, if requester honors LEASE | Completes or terminates per policy |
| STOPPING | No | No | Final cleanup only |
| STOPPED | No | No | None |

~~~mermaid
stateDiagram-v2
    [*] --> READY
    READY --> DRAINING: readiness false + deregister
    DRAINING --> DRAINING: LEASE zero + wait for in-flight
    DRAINING --> STOPPING: work done or grace period expired
    STOPPING --> STOPPED: close transport and release resources
    STOPPED --> [*]
~~~

## 2. Distinguishing the Four Coordination Mechanisms

No single mechanism performs the entire drain alone.

| Mechanism | Scope | Role When Removing a Node |
|---|---|---|
| Readiness / service discovery | Cluster and load balancer | Stops placing the node on the list for new connections |
| RSocket LEASE | Per RSocket connection | Prevents the requester from starting new requests on that connection |
| Application drain signal | Per stream or business flow | Tells streams/channels to stop at a checkpoint or emit a termination signal |
| Graceful shutdown | Application and transport lifecycle | Waits for a bounded duration and then closes the server |

For instance, a Kubernetes readiness probe can mark a pod as `REFUSING_TRAFFIC`. Service discovery then removes the endpoint from the list of available nodes. However, previously opened RSocket connections still persist. `LEASE` is sent over each connection so requesters know the node no longer accepts new requests.

A TCP/L4 load balancer normally chooses a backend only when creating a connection. It does not automatically move running streams to another backend. With RSocket, you need to coordinate both client-side load balancing and connection lifecycle management.

## 3. How Does LEASE Work?

`LEASE` is a frame sent by the responder to the requester. This frame grants the maximum number of requests the requester is allowed to initiate within a TTL window. The requester must respect both the request count and the lease expiration.

A typical lease carries two values:

- `timeToLive`: how long the lease remains valid.
- `numberOfRequests`: how many new requests are permitted during that window.

`LEASE` applies to every request-initiating interaction: request-response, fire-and-forget, request-stream, and request-channel. Once the lease expires or granted requests are exhausted, the requester may not initiate additional requests until it receives a new lease.

The protocol lets the responder stop granting new requests by sending a lease with zero requests or zero TTL. In `rsocket-java`, `Lease.empty()` represents an empty lease.

### Drain Flow via LEASE

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant S as RSocket Server A
    participant C as RSocket Client
    participant B as RSocket Server B
    O->>S: Begin drain
    O->>S: Mark readiness REFUSING_TRAFFIC
    S-->>C: LEASE (0 requests)
    Note over C,S: Do not initiate new requests on connection A
    C->>B: New requests via connection B
    Note over S: Already open requests/streams on A continue per policy
    S-->>C: Complete responses or drain marker
    O->>S: In-flight finished or grace period expired
    S-->>C: Close connection
    O->>S: Stop server
~~~

Key points to remember:

1. The client must advertise in `SETUP` that it honors `LEASE` using the `L` flag.
2. The server can only rely on `LEASE` when the requester negotiated this feature.
3. The newest lease replaces the previous lease on the connection.
4. An empty lease blocks new requests; it does not send `CANCEL` for running streams.
5. `LEASE` does not move connections or streams to another node.
6. `LEASE` does not replace readiness or service discovery because it does not prevent a client from opening a new TCP/WebSocket connection to the node.

If a client does not enable `LEASE` or its implementation does not obey leases, the server still needs to reject requests at the application layer or close connections after the grace period.

## 4. Enabling LEASE on a Java Requester

In `rsocket-java`, `RSocketConnector.lease()` enables the lease-compliance flag in `SETUP`. Example:

~~~java
import io.rsocket.core.RSocketConnector;

RSocketConnector connector = RSocketConnector.create()
        .lease(spec -> spec.maxPendingRequests(0));
~~~

`maxPendingRequests(0)` causes requests to be rejected immediately when no valid lease is available (instead of queuing them while waiting for a lease). The application can catch this error and choose another connection or fail fast if no capacity remains.

If using Spring Boot and `RSocketRequester.Builder`, apply this configuration to the connector via `RSocketConnectorConfigurer`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.rsocket.RSocketConnectorConfigurer;

@Configuration
public class RSocketClientConfiguration {

    @Bean
    RSocketConnectorConfigurer honorServerLease() {
        return connector ->
                connector.lease(spec -> spec.maxPendingRequests(0));
    }
}
~~~

Spring Boot applies `RSocketConnectorConfigurer` beans to the auto-configured requester builder. Subsequent requesters send `SETUP` with lease enabled.

Never assume every RSocket client enables `LEASE` automatically. With JavaScript, mobile clients, or multi-language libraries, verify the implementation supports and honors the `L` flag before relying on leases for draining.

## 5. Issuing Leases on the Server with rsocket-java

`RSocketServer.lease(...)` configures a `LeaseSender` that emits leases per connection. For example, a server granting up to 500 requests over 30 seconds while `READY`:

~~~java
import io.rsocket.core.RSocketServer;
import io.rsocket.lease.Lease;
import reactor.core.publisher.Flux;

import java.time.Duration;

// socketAcceptor is the SocketAcceptor configured for the application.
RSocketServer server = RSocketServer.create(socketAcceptor)
        .lease(spec -> spec.sender(() ->
                Flux.just(Lease.create(
                        Duration.ofSeconds(30),
                        500))));
~~~

In production, servers typically emit leases periodically based on capacity rather than issuing a single static lease. You can lower the request budget in leases as CPU, queues, or active stream counts rise. When the node begins draining, the server emits an empty lease instead of granting new requests.

Leases are per-connection state. If a server holds 100 client connections, each connection must receive the drain signal. Never send one lease to one connection and assume every requester in the cluster has received it.

### Dynamic Lease Management Across Connections

A coordinator can emit an initial lease for each connection and broadcast an empty lease when draining starts. Use a replay sink so active connections receive the signal while late-subscribing connections also observe the latest state.

~~~java
import io.rsocket.lease.Lease;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;

import java.time.Duration;

public final class DrainLeaseCoordinator {

    private final Object monitor = new Object();
    private boolean draining;

    private final Sinks.Many<Lease> leases =
            Sinks.many().replay().latest();

    public DrainLeaseCoordinator() {
        emit(Lease.create(Duration.ofSeconds(30), 500));
    }

    public boolean isDraining() {
        synchronized (monitor) {
            return draining;
        }
    }

    public Flux<Lease> leasesForConnection() {
        return leases.asFlux();
    }

    public void publishCapacityLease(int requestBudget) {
        synchronized (monitor) {
            if (!draining) {
                emit(Lease.create(Duration.ofSeconds(30), requestBudget));
            }
        }
    }

    public void beginDrain() {
        synchronized (monitor) {
            if (!draining) {
                draining = true;
                emit(Lease.empty());
            }
        }
    }

    private void emit(Lease lease) {
        Sinks.EmitResult result = leases.tryEmitNext(lease);
        if (result.isFailure()) {
            throw new IllegalStateException("Cannot publish RSocket lease: " + result);
        }
    }
}
~~~

The replay publisher keeps the latest lease for each connection subscriber. When `READY`, the coordinator emits an initial lease and a capacity controller invokes `publishCapacityLease(...)` periodically or when load changes. When `beginDrain()` is called, the monitor serializes it with new lease issuance, sets `draining`, and emits an empty lease. This ensures a normal lease cannot be emitted after the empty lease. A connection already accepted whose lease sender subscribes slightly late still receives the empty lease; `@ConnectMapping` rejects new `SETUP` frames.

In a real system, the capacity controller must not call `publishCapacityLease(...)` after draining begins. Check `EmitResult` and fail explicitly if the sink rejects a lease; also record metrics and ensure the coordinator lives for the full lifecycle of the RSocket server.

### Wiring the Coordinator into a Spring Boot Server

For a standalone RSocket server created by Spring Boot via an embedded Netty server, use `RSocketServerCustomizer` to attach the lease sender:

~~~java
import org.springframework.boot.rsocket.server.RSocketServerCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RSocketLeaseConfiguration {

    @Bean
    RSocketServerCustomizer leaseCustomizer(
            DrainLeaseCoordinator coordinator) {

        return server -> server.lease(
                spec -> spec.sender(coordinator::leasesForConnection));
    }
}
~~~

`RSocketServerCustomizer` has existed since Spring Boot 2.3.0. If the application mounts RSocket WebSocket onto a WebFlux server using `spring.rsocket.server.mapping-path`, verify the extension point for your Spring Boot version to ensure the lease sender is attached to the actual `RSocketServer` serving the endpoint. The customizer example above applies to standalone server configuration.

## 6. Rejecting New SETUP Frames While DRAINING

`LEASE` governs requests on an already negotiated connection. It does not automatically reject a new TCP/WebSocket connection. Therefore, the server needs a state check gate when handling `SETUP`.

In Spring, `@ConnectMapping` handles `SETUP` frames. If the handler returns an error for a new connection, Spring rejects that connection:

~~~java
import io.rsocket.exceptions.RejectedSetupException;
import org.springframework.messaging.rsocket.annotation.ConnectMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
public class ConnectionDrainController {

    private final DrainLeaseCoordinator drainCoordinator;

    public ConnectionDrainController(
            DrainLeaseCoordinator drainCoordinator) {
        this.drainCoordinator = drainCoordinator;
    }

    @ConnectMapping
    Mono<Void> onConnect() {
        if (drainCoordinator.isDraining()) {
            return Mono.error(
                    new RejectedSetupException("server is draining"));
        }

        return Mono.empty();
    }
}
~~~

This handler keeps `SETUP` short and makes no reverse requests to the client. This example assumes the application does not use `METADATA_PUSH`. `@ConnectMapping` can also handle metadata push; if the application uses it, distinguish frame types and do not return `RejectedSetupException` for a metadata push as if it were a new `SETUP`.

In a system where readiness checks and `SETUP` can race, the draining flag must be updated atomically before emitting the empty lease. That guarantees a connection arriving right at the state transition is still rejected.

## 7. Combining Readiness and Service Discovery

As soon as draining starts, the node must block `SETUP` locally; then readiness tells load balancers and service discovery to stop selecting the node for new connections. With Spring Boot Actuator, transition readiness to `REFUSING_TRAFFIC`:

~~~java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;

public void refuseNewTraffic(ApplicationContext context) {
    AvailabilityChangeEvent.publish(
            context, ReadinessState.REFUSING_TRAFFIC);
}
~~~

The readiness probe must actually be consumed by the load balancer, Kubernetes, or service registry. Changing readiness state with nothing observing it allows traffic to keep reaching the node.

The procedure should begin with the local gate on the node before updating cluster state:

1. Call `beginDrain()` to enter `DRAINING`, reject new `SETUP`s, and emit empty `LEASE`s to existing connections.
2. Mark readiness as `REFUSING_TRAFFIC`.
3. Have the service registry or load balancer remove the node from the new-connection endpoint list.
4. Wait for the propagation window so clients and proxies refresh their lists.
5. Monitor and drain open interactions.

Never mark liveness as failed just to remove a node. Liveness failure can cause the orchestrator to restart or kill the process immediately, breaking the drain process. Readiness controls traffic reception; liveness indicates the process is alive and can continue cleanup.

## 8. Client-Side Load Balancing Shifts Requests to Other Nodes

RSocket Java provides the `io.rsocket.loadbalance` package to maintain a pool of RSocket connections across multiple targets and choose a connection per request. `LoadbalanceRSocketClient` has been available since `rsocket-core` 1.1.0. `WeightedLoadbalanceStrategy` considers availability and usage statistics when selecting connections.

The example below assumes service discovery emits periodic target list snapshots:

~~~java
import io.rsocket.core.RSocketConnector;
import io.rsocket.loadbalance.LoadbalanceRSocketClient;
import io.rsocket.loadbalance.LoadbalanceTarget;
import io.rsocket.transport.netty.client.TcpClientTransport;
import reactor.core.publisher.Flux;

import java.time.Duration;
import java.util.List;

Flux<List<LoadbalanceTarget>> targetSnapshots =
        Flux.interval(Duration.ZERO, Duration.ofSeconds(5))
                .concatMap(tick -> discoveryService.currentPoolTargets())
                .map(instances -> instances.stream()
                        .map(instance -> LoadbalanceTarget.from(
                                instance.id(),
                                TcpClientTransport.create(
                                        instance.host(), instance.port())))
                        .toList());

RSocketConnector connector = RSocketConnector.create()
        .lease(spec -> spec.maxPendingRequests(0));

LoadbalanceRSocketClient client =
        LoadbalanceRSocketClient.builder(targetSnapshots)
                .connector(connector)
                .weightedLoadbalanceStrategy()
                .build();
~~~

`discoveryService.currentPoolTargets()` is an illustrative application-defined API; it returns the pool snapshot, including draining targets until existing interactions finish. The connector enables `LEASE` so the client honors capacity granted by each server.

When server A emits an empty lease, RSocket connection A's availability drops to 0. The weighted strategy can then pick available connections like B. Keep connection A in the pool snapshot during draining so existing streams continue; remove A from the snapshot only after draining finishes. Removing the target from the pool too early can cause the implementation to dispose the connection and cut running interactions. At the service discovery layer used for new connections, A must still be marked unavailable right from the start.

A regular `RSocketRequester` represents a single specific connection; it does not automatically distribute individual requests across multiple servers. If client-side load balancing is needed, use an appropriate client pool/strategy or integrate a load-balancing layer at the application tier.

If all targets run out of leases or become unavailable, the client needs an explicit policy: fail fast, wait within a bound for capacity, or return an overload error. When a pool has more than two connections, `WeightedLoadbalanceStrategy` tries to favor a pair with positive availability within a bounded number of attempts; once exhausted, it may fall back to the last selection. If strict fail-fast is needed when no target is available, add a guard or custom strategy checking availability before dispatch. Never build an unbounded queue on the client, as that simply moves overload from server memory to client memory.

## 9. What Happens to In-Flight Requests?

`LEASE` only prevents initiating new requests. It does not cancel already open streams, send `CANCEL`, or migrate stream state to another node.

| Interaction | When Node Begins Draining | Recommended Policy |
|---|---|---|
| Request-response | Accepted requests continue processing | Let complete within grace period |
| Fire-and-forget | No response to confirm business execution | Use event IDs, idempotency, and outbox for safe retries |
| Request-stream | Stream can outlive zero lease | Complete at checkpoint, emit drain marker, then client opens new stream |
| Request-channel | Both sides can continue sending `PAYLOAD` on current stream | Emit stop signal, stop accepting new batches, and close at checkpoint |

A connection may stop initiating new requests while still carrying many `PAYLOAD` frames for active request-channels. Therefore, `LEASE` is not a mechanism that caps all bytes or messages on existing streams.

### Request-Response

For short request-responses, let handlers complete. Track in-flight request counts and remaining processing time. If the grace period expires, close connections or return retryable errors; clients only retry safe commands or those carrying an idempotency key.

### Fire-and-Forget

Fire-and-forget returns no business ACK. If the client loses the connection after sending, it cannot know whether the server committed the side effect. During draining, critical events should carry stable event IDs, consumers should deduplicate, and producers should persist to an outbox before resending through another node.

### Request-Stream

Long-lived streams should use checkpoints or cursors. The server can emit a final event such as `DRAINED` with the last sequence and then complete the stream. The client connects to another node and opens a new stream from the last received sequence.

Illustrative handler example:

~~~java
@MessageMapping("telemetry.readings")
public Flux<ReadingEvent> readings(
        @Payload ReadingQuery query) {

    return readingService.stream(query.deviceId())
            .takeUntilOther(drainCoordinator.onDrain())
            .concatWith(Mono.fromSupplier(() ->
                    ReadingEvent.drained(
                            checkpointStore.lastSequence(query.deviceId()))));
}
~~~

`onDrain()` and `lastSequence(...)` are application-defined APIs. Checkpoints must represent data sent/acknowledged per the contract. Using only the producer's latest sequence that the client has not received yet can cause missed data.

### Request-Channel

For channels, both client and server can send payloads over the same interaction. When draining, the server should stop requesting new batches, instruct the client to finish the current batch, record the checkpoint, and close the channel. The client opens a new channel on an available node and resumes from the checkpoint.

## 10. Grace Period and When to Close the Server

The grace period is the duration the node gives already-accepted work before closing the transport. Its duration must reflect actual latency and stream lifetimes.

An implementable sequence:

1. **Enter `DRAINING`:** block new `SETUP`s and emit empty leases to current connections.
2. **Disable readiness:** node is no longer chosen by service discovery for new connections.
3. **Wait for propagation:** allow proxies and client-side pools to update endpoints.
4. **Drain in-flight work:** wait for request-responses and streams to complete or stop at checkpoints.
5. **Deadline:** once the grace period expires, cancel remaining streams per policy and log interrupted interactions.
6. **Shut down server:** close the RSocket server, WebSocket/TCP transport, and dependent resources.

Spring Boot configuration:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 45s
~~~

`server.shutdown=graceful` allows the embedded web server to reject new traffic while completing running requests. `spring.lifecycle.timeout-per-shutdown-phase` limits the duration of each shutdown phase across `SmartLifecycle` beans.

These properties do not automatically emit `LEASE`, count active RSocket streams, or guarantee long-lived streams complete. The application still needs a drain coordinator and explicit policies for RSocket interactions.

In Kubernetes, `terminationGracePeriodSeconds` must be long enough for `preStop`, endpoint propagation delay, application grace period, and cleanup. Never set the orchestrator's timeout shorter than the expected drain window, or the process will be killed before finishing.

## 11. Session Resumption Is Not Moving Streams to a New Node

RSocket session resumption is designed to restore a session after a transport drop, provided both peers still hold sufficient state and resume buffers. It is not a mechanism for automatically migrating streams to an arbitrary server instance.

When removing node A from a cluster:

- If the client reconnects to node B, which lacks session A's state, resumption may be rejected.
- If using a shared resume store and nodes properly share session state, cross-node resume can be designed, though it must be verified with integration tests.
- `LEASE` is not inherited across a new connection; the server must issue new leases after `SETUP`/`RESUME` per protocol.
- Applications still require idempotency and checkpoints for operations with side effects.

For many systems, a more controllable approach is intentionally terminating streams, sending a cursor/checkpoint, and opening a new interaction on an available node.

## 12. Monitoring Drain Progress

Never shut down a node based solely on a fixed sleep duration. Monitor actual indicators:

| Metric | Meaning | Condition to Proceed with Shutdown |
|---|---|---|
| `rsocket_active_connections` | Open connections | Dropped to target threshold |
| `rsocket_active_streams` | Running streams | No critical streams remain |
| `rsocket_inflight_requests` | Accepted requests not yet finished | Zero or within deadline limits |
| `rsocket_lease_zero_sent` | Connections that received an empty lease | Equals number of connections needing drain |
| `rsocket_setup_rejected_draining` | Rejected new `SETUP`s | Rises initially then drops |
| `rsocket_drain_duration` | Drain duration | Within shutdown budget |
| `rsocket_forced_cancellations` | Interactions canceled on deadline expiry | Track and alert |

Monitor by node ID and connection ID to spot connections that fail to drain. Never attach personal data or credentials to metric labels.

If active connection counts do not drop, check whether clients enable `LEASE`, whether pools evict targets, whether streams are bounded, and whether proxies are holding onto old connections.

## 13. Handling Errors and Edge Cases

| Scenario | Cause | Resolution |
|---|---|---|
| Node readiness false yet new requests arrive | Load balancer does not read readiness or endpoint cache is stale | Check service discovery and propagation delay |
| Server emits empty lease yet client keeps sending requests | Client did not set `L` flag or ignores `LEASE` | Reject at application layer, upgrade client |
| New requests fail due to out-of-lease | No available nodes or client did not switch target | Pick another node, fail fast if cluster is overloaded |
| Stream never ends | Stream lacks drain signal or checkpoint | Add stream age limit and terminal marker |
| Request-channel keeps sending `PAYLOAD` | `LEASE` only blocks new requests, not existing streams | Use an application signal to stop the channel |
| Retries repeat side effects | Request was processed before response was lost | Idempotency keys, deduplication, and outbox |
| Client reconnects to the exact draining node | DNS/cache or pool has not updated | Reject `SETUP` and refresh target list |
| Shutdown times out before drain finishes | Grace period is too short | Adjust timeout and `terminationGracePeriodSeconds` |
| Resume to another node fails | Resume state is not shared | Use application checkpoint and open a new interaction |

If legacy clients do not support `LEASE`, you can implement draining by removing the node from discovery, rejecting new `SETUP`s, flagging old connections via an interceptor or application policy so they refuse new requests, and closing connections after the grace period. Test this per client implementation.

## 14. Testing Removing a Node from a Cluster

An integration test should include at least two servers, A and B, and a client capable of opening connections to both.

| Test Case | Action | Expected Result |
|---|---|---|
| Drain node A | Mark A `REFUSING_TRAFFIC` | Discovery stops returning A for new connections |
| Lease negotiation | Client sends `SETUP` with `L` flag | A emits initial lease |
| Lease zero | Begin draining A | Client stops initiating new requests on connection A |
| Requests shift nodes | Send requests after A drains | Load balancer selects B |
| New `SETUP` to A | Attempt to open a new connection directly to A | `@ConnectMapping` rejects `SETUP` |
| In-flight request-response | Start request before drain | Request completes within grace period |
| Long-lived stream | Open stream then drain A | Server emits drain marker and client opens new stream on B |
| Active channel | Open bidirectional channel then drain A | In-progress batch finishes, channel closes per policy |
| FNF retry | Send event then drop connection | Consumer deduplicates event ID |
| Deadline expires | Hold an endless stream open | Stream is canceled and forced cancellation metric increments |
| No nodes available | Drain all targets | Client fails fast or waits per bounded policy |
| Rollback drain | Cancel drain before stopping server | Readiness and leases are restored cleanly |

Test both `LEASE`-enabled clients and non-`LEASE` clients. A test running solely with a Java client using `connector.lease()` does not prove other clients in the system obey the protocol.

## 15. Pre-Removal Checklist

- [ ] Readiness transitioned to `REFUSING_TRAFFIC`.
- [ ] Service discovery/load balancer removed the node from the new-connection list.
- [ ] Client requesters enable `LEASE` and send the `L` flag in `SETUP`.
- [ ] Server emits empty leases to every active connection.
- [ ] `@ConnectMapping` rejects new `SETUP` frames in `DRAINING` state.
- [ ] Client-side load balancer has other available nodes.
- [ ] Request-response calls have completion time bounds.
- [ ] Fire-and-forget calls carry event IDs and deduplication on retry.
- [ ] Long-lived streams have drain markers and checkpoints.
- [ ] Request-channels have signals to stop sending new batches.
- [ ] Metrics exist for active connections, streams, in-flight requests, and forced cancellations.
- [ ] Grace period is shorter than the orchestrator's maximum termination timeout.
- [ ] Rollback, non-`LEASE` clients, and full-cluster capacity exhaustion have been tested.

## Conclusion

Removing a server from an RSocket cluster requires coordinating readiness, service discovery, `LEASE`, and graceful shutdown. Readiness prevents new connections; empty `LEASE` prevents connected requesters from initiating new requests; application drain signals help streams/channels end at checkpoints; and the grace period gives in-flight requests time to complete before transport closes. `LEASE` neither cancels nor migrates active streams, so clients need proper reconnect, cursor, and idempotency strategies. When executed in the proper sequence, nodes can be drained one by one while remaining nodes keep serving new requests.

## References

- [RSocket Protocol – LEASE Frame and Lease Semantics](https://rsocket.io/about/protocol/)
- [RSocket Java 1.1.5 – RSocketServer](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [RSocket Java 1.1.5 – RSocketConnector](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocket Java 1.1.5 – Lease](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/lease/Lease.html)
- [RSocket Java 1.1.5 – LoadbalanceRSocketClient](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/loadbalance/LoadbalanceRSocketClient.html)
- [RSocket Java 1.1.5 – WeightedLoadbalanceStrategy](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/loadbalance/WeightedLoadbalanceStrategy.html)
- [RSocket Java 1.1.5 – WeightedLoadbalanceStrategy.Builder](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/loadbalance/WeightedLoadbalanceStrategy.Builder.html)
- [Spring Framework Reference – RSocket and @ConnectMapping](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework API – RSocketConnectorConfigurer](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketConnectorConfigurer.html)
- [Spring Boot Reference – RSocket](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [Spring Boot API – RSocketServerCustomizer](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/rsocket/server/RSocketServerCustomizer.html)
- [Spring Boot Reference – Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html)
- [Spring Boot Reference – Actuator Readiness and Liveness](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
