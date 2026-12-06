# Graceful Shutdown and Handling Active Streams

RSocket typically maintains long-lived connections and multiplexes multiple interactions over the same connection. Therefore, stopping an instance is not as simple as closing a socket or terminating the process. If the server stops abruptly, in-flight request-response calls may lose their responses, request-streams get cut off mid-way, request-channels lose one direction of exchange, and clients may all reconnect simultaneously, adding load to remaining instances.

Graceful shutdown requires an ordered workflow: remove the instance from incoming new traffic, block new interactions on existing connections, allow running interactions time to complete, handle expired streams, close transports, and release resources. Clients also need to know how to reconnect, resume, or recover work at the application layer.

This lesson focuses on RSocket TCP/WebSocket with Java and Spring Boot. The goal is to design a controlled shutdown process for request-response, fire-and-forget, request-stream, and request-channel during rolling deployments, scale-in, or instance replacement.

After this lesson, you will be able to:

- Explain why `readiness=false` is not enough to stop an RSocket instance safely.
- Distinguish stopping new connections from stopping new interactions on existing connections.
- Design an admission gate and track active interaction counts.
- Choose how to complete, cancel, or recover each interaction type.
- Set drain deadlines and handle long-lived streams.
- Coordinate readiness, service discovery, load balancers, and container termination.
- Manage the RSocket server lifecycle in Spring Boot.
- Design client reconnect, resume, and application recovery after server shutdown.
- Test rolling deployments, scale-in, and shutdown with many open streams.

## 1. Why Is Graceful Shutdown Needed?

An RSocket connection can live for hours. Over that connection, a client can open many request-response, fire-and-forget, request-stream, and request-channel interactions. A server may be serving thousands of interactions when the orchestrator sends SIGTERM.

If the process stops immediately:

- Request-response may have committed business work while the response never reaches the client.
- Fire-and-forget has no protocol response confirming the server finished processing.
- Request-stream gets cut off before completion.
- Request-channel loses bidirectional exchange.
- Subscribers/listeners and buffers may go uncleaned.
- Simultaneous client reconnects cause a connection storm.
- Load balancers continue routing traffic to the shutting-down instance if readiness has not propagated.

Graceful shutdown lowers the probability of these scenarios by creating a window for the system to stop taking new work and finish old work.

~~~mermaid
flowchart TD
    A[Instance Ready] --> B[Mark Not Ready]
    B --> C[Close interaction admission gate]
    C --> D[Remove from discovery / load balancer]
    D --> E[Drain active interactions]
    E --> F{All drained before deadline?}
    F -->|Yes| G[Close RSocket connections]
    F -->|No| H[Cancel or force close remaining]
    H --> G
    G --> I[Dispose transport and resources]
    I --> J[Process exits]
~~~

Graceful shutdown does not guarantee every interaction always completes. It establishes a deadline and a clear policy for interactions that cannot finish before the deadline expires.

## 2. Two Levels to Stop: Connections and Interactions

Removing an instance from a load balancer usually prevents new connections from being routed to that instance. However, existing RSocket connections can continue sending new interactions.

For example, consider a WebSocket upgraded and kept open since morning. When the pod switches `readiness=false`, the load balancer may stop sending new WebSockets to that pod, yet an already-connected browser can still send new request-response calls over the existing connection.

Thus, manage two levels:

| Level | Action Needed | Goal |
|---|---|---|
| Connection admission | Stop accepting new TCP/WebSocket connections | Avoid creating more sessions on a draining instance |
| Interaction admission | Reject new request/stream/channel on existing sessions | Bound new work during drain |
| Active interactions | Track running requests/streams/channels | Know when it is safe to close |
| Transport shutdown | Close remaining connections after deadline | Release sockets and resources |

~~~mermaid
flowchart LR
    C[Existing RSocket connection] --> A{Admission gate}
    A -->|Open| B[New interaction]
    A -->|Draining| X[Reject new interaction]
    B --> D[Active interaction registry]
    D --> E[Complete / cancel / recover]
~~~

A deployment that only sets `readiness=false` without an admission gate can keep receiving new workload over long-lived connections. This is a common reason drains never finish.

## 3. Readiness, Liveness, and Draining State

Readiness answers whether the instance should receive new traffic. Liveness answers whether the process is alive and needs a restart.

When beginning graceful shutdown:

- Transition readiness to false.
- Keep liveness healthy during the drain window.
- Update service registry or endpoint discovery.
- Wait for load balancers/ingress to update endpoints.
- Block new interactions at the server.
- Exit the process only after drain completes or the deadline expires.

Do not fail liveness as soon as draining starts. If the orchestrator sees liveness fail, it may kill the process before in-flight interactions finish.

Suggested lifecycle states:

| State | Readiness | Liveness | Accept New Connections | Accept New Interactions |
|---|---|---|---|---|
| STARTING | false | true | Per policy | No |
| READY | true | true | Yes | Yes |
| DRAINING | false | true | No | No |
| FORCING_CLOSE | false | true | No | No |
| STOPPED | false | false/process exit | No | No |

Readiness must flip to false early enough for endpoint propagation to complete. Still, readiness propagation does not replace an RSocket-layer admission gate.

## 4. Phased Graceful Shutdown Workflow

A practical workflow can be divided into phases:

1. **Announce drain:** mark the instance draining and `readiness=false`.
2. **Stop new interactions:** close the admission gate immediately so existing connections cannot open more interactions.
3. **Withdraw endpoint:** remove the instance from service discovery/load balancer and wait for propagation.
4. **Stop new connections:** stop accepting new connections while keeping existing connections alive during the drain window if the transport supports separating the listener.
5. **Drain active work:** wait for request-responses and completable streams to finish.
6. **Apply deadline policy:** cancel, close, or checkpoint expired interactions.
7. **Close connections:** send appropriate connection-close signals if supported by the protocol stack, then close the transport.
8. **Dispose resources:** release listeners, schedulers, sinks, pools, and dependencies.
9. **Exit:** complete lifecycle callbacks so the process exits.

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant L as Load balancer / Discovery
    participant S as RSocket server
    participant C as Existing clients
    O->>S: SIGTERM / drain request
    S->>S: readiness = false
    S->>S: Close interaction admission gate
    S->>L: Withdraw instance
    L-->>S: Endpoint propagation window
    S->>S: Stop accepting new connections
    C->>S: Existing stream continues
    S->>S: Wait for active work
    alt Work completes before deadline
        S->>C: Complete interaction
    else Deadline expires
        S->>C: Close/cancel remaining work
    end
    S->>C: Connection close / transport close
    S->>O: Lifecycle stop completed
~~~

Each phase needs its own timeout or a shared budget. Do not let waiting for load balancer propagation consume the entire time reserved for active streams.

## 5. Admission Gate for New Interactions

An admission gate is the application mechanism deciding whether a new interaction is allowed to start. The gate must be checked on every route that can create work.

Example simple counter:

~~~java
public final class DrainGate {

    private final AtomicBoolean accepting = new AtomicBoolean(true);
    private final AtomicInteger active = new AtomicInteger();
    private final Sinks.Empty<Void> drained = Sinks.empty();

    public boolean tryEnter() {
        if (!accepting.get()) {
            return false;
        }

        active.incrementAndGet();

        if (!accepting.get()) {
            leave();
            return false;
        }

        return true;
    }

    public void leave() {
        int remaining = active.decrementAndGet();

        if (remaining == 0 && !accepting.get()) {
            drained.tryEmitEmpty();
        }
    }

    public void stopAccepting() {
        accepting.set(false);

        if (active.get() == 0) {
            drained.tryEmitEmpty();
        }
    }

    public Mono<Void> awaitDrained() {
        return drained.asMono();
    }

    public int activeCount() {
        return active.get();
    }

    public boolean isAccepting() {
        return accepting.get();
    }
}
~~~

This mechanism demonstrates an admission gate and counter. In a real application, add policies for when the gate has already drained before subscribers wait, emit error handling, metrics, and lifecycle resets if the object is reused. Usually each process lifecycle drains only once.

### Wrapping Interactions with the Gate

For request-response:

~~~java
public Mono<InventoryResult> check(InventoryRequest request) {
    return Mono.defer(() -> {
        if (!drainGate.tryEnter()) {
            return Mono.error(new ServiceDrainingException());
        }

        return Mono.defer(() -> inventoryService.check(request))
            .doFinally(signal -> drainGate.leave());
    });
}
~~~

For request-stream:

~~~java
public Flux<PriceTick> watch(WatchRequest request) {
    return Flux.defer(() -> {
        if (!drainGate.tryEnter()) {
            return Flux.error(new ServiceDrainingException());
        }

        return Flux.defer(() -> priceFeed.watch(request))
            .doFinally(signal -> drainGate.leave());
    });
}
~~~

`doFinally` runs when the interaction completes, errors, or cancels. Each successful `tryEnter` must pair with exactly one `leave`. If a handler constructs nested publishers, place the counter at the interaction boundary, not per emitted item.

In larger applications, wrap this logic in an interceptor or a shared coordinator layer to avoid forgetting the gate on a route.

## 6. Rejecting New Interactions Clearly

When an instance is draining, clients need a clear signal that the new interaction was not accepted for processing. You can return an application error with a stable code like `SERVICE_DRAINING`, plus a retry hint or fresh discovery endpoint.

If the protocol implementation supports rejection semantics guaranteeing the responder has not processed the request, map it appropriately to the `REJECTED` error code. Verify how your Spring/RSocket version represents this error; a plain exception may be translated into `APPLICATION_ERROR` instead of protocol `REJECTED`.

Do not emit a generic error message that misleads the client into thinking the server committed a command. Conventions should distinguish:

- Request not received: the client can pick another instance.
- Received and in progress: outcome may be indeterminate if the connection drops.
- Committed but response lost: the client needs an idempotency key or status lookup.

For request-response commands with side effects, keep the same request ID/idempotency key when retrying against another instance.

## 7. Handling Each Interaction Model

Each interaction has a different lifecycle and drain policy.

| Interaction | What to Wait For | Policy at Deadline |
|---|---|---|
| Request-response | Handler finishes and response is emitted | If uncommitted, cancel safely; if outcome unclear, client queries/retries idempotently |
| Fire-and-forget | Server-side work is accepted and processed | Rely on application work tracker/outbox; client has no protocol confirmation response |
| Request-stream | Stream completes or is checkpointed | Natural completion, or cancel and client resumes/reopens from cursor |
| Request-channel | Input/output interaction finishes | Complete channel, checkpoint then reconnect, or cancel whole interaction |

### Request-Response

Request-response calls are usually short. Once the gate closes, accept no new requests while letting running requests finish. Track processing duration and in-flight counts.

If the deadline expires, cancelling the publisher may not roll back side effects already executed. For write operations, use transactions and idempotency.

### Fire-and-Forget

Fire-and-forget returns no response payload confirming completion. The server may still run handlers asynchronously after receiving the request. Thus, client sent counts alone cannot tell whether work finished.

If FNF is used for critical commands:

- Persist the work to a durable queue/outbox before internal acknowledgement.
- Track running handler counts.
- Ensure shutdown waits for work within budget.
- Clients use business events/acks or status queries when confirmation is needed.

If FNF only carries droppable telemetry, the drain policy may permit dropping at the deadline.

### Request-Stream

Streams can outlive the drain window. Decide which streams are allowed to complete, which need checkpoints/cursors, and which can be cancelled.

A real-time price subscription can end quickly by sending a terminal signal after the producer stops emitting. A large historical stream may need a cursor so the client reopens from the last processed item.

Never migrate a live stream to another server simply by swapping connections. The interaction is bound to the current responder; continuing requires valid RSocket `RESUME` or opening a fresh stream at the application layer.

### Request-Channel

Request-channel carries two bidirectional streams inside one interaction. Draining must address both inbound and outbound:

- Stop accepting new channels.
- Decide whether to keep reading input on existing channels.
- Complete output when conditions are met.
- Checkpoint processed messages.
- Cancel the channel when the deadline expires.

Closing output alone without handling input completion/cancellation can leave resources held on client or server.

## 8. Handling Long-Lived Streams

Long-lived streams are the biggest challenge in graceful shutdown. If the server waits for every stream to complete naturally, draining might never finish.

Common strategies:

| Strategy | Approach | Best Fit |
|---|---|---|
| Natural completion | Stop emitting new data, complete stream | Finite streams |
| Bounded drain | Wait up to a fixed duration | Streams likely to finish soon |
| Checkpoint and resume | Save cursor and reopen after reconnect | Long event streams |
| Application re-subscribe | Client opens new stream from last received sequence | Real-time subscriptions |
| Cancel at deadline | Cancel remaining streams | Recoverable streams |
| Persist and replay | Write events to broker/store | Zero data loss requirements |

For event streams, use persistent sequences or offsets. The client stores the last successfully processed position and sends the cursor when reopening. Do not store only the last received item if the client can receive an item without yet committing processing.

Example subscription payload:

~~~json
{
  "topic": "prices",
  "partition": "A",
  "afterSequence": 18420
}
~~~

The new server starts emitting from the sequence after the processed position. Define inclusive/exclusive semantics clearly and handle duplicates.

## 9. Graceful Completion vs. Cancel

Complete and cancel differ:

- Complete: publisher finishes naturally; downstream receives the completion signal.
- Error: publisher terminates with an error.
- Cancel: subscriber no longer wants data; upstream must stop and clean up.

During drain, prefer completion if the business flow can finish naturally. Use cancel when the client departs, the deadline expires, or the work is no longer needed.

Example server stopping an event source and completing the stream:

~~~java
Sinks.Many<PriceTick> priceEvents =
    Sinks.many().multicast().onBackpressureBuffer(512);

Flux<PriceTick> watchPrices() {
    return priceEvents.asFlux();
}

void stopPriceProducer() {
    priceEvents.tryEmitComplete();
}
~~~

`tryEmitComplete` only terminates the sink; upstream publishers and downstream subscribers must handle terminal signals and clean up. If a sink is shared among multiple consumers, decide whether completion is a service-level action or scoped to one partition.

Do not complete a shared source too early while active requests still need to read from it.

## 10. Tracking Active Interactions

The drain coordinator needs to know how many interactions remain and how long they have been running.

Suggested metrics:

| Metric | Meaning |
|---|---|
| `rsocket.drain.state` | Ready/draining/stopped state |
| `rsocket.interactions.active` | Active interactions |
| `rsocket.interactions.started` | Total accepted interactions |
| `rsocket.interactions.completed` | Completed interactions |
| `rsocket.interactions.cancelled` | Cancelled interactions |
| `rsocket.interactions.rejected` | Gate-rejected interactions |
| `rsocket.interactions.duration` | Interaction duration |
| `rsocket.drain.duration` | Total drain duration |
| `rsocket.drain.remaining` | Remaining interactions |
| `rsocket.drain.forced` | Force-closed interactions |
| `rsocket.connection.active` | Open connections |
| `rsocket.connection.closed` | Connections closed during drain |

Restrict tags to service, route template, interaction type, transport, and outcome. Never put unique stream IDs or request IDs in metric labels.

Log every state transition:

~~~json
{
  "event": "rsocket.drain.started",
  "service": "inventory-service",
  "instance": "inventory-7",
  "activeInteractions": 42,
  "activeConnections": 8,
  "deadlineSeconds": 30
}
~~~

Log on completion:

~~~json
{
  "event": "rsocket.drain.completed",
  "service": "inventory-service",
  "durationMs": 18420,
  "completedInteractions": 39,
  "cancelledInteractions": 3,
  "remainingInteractions": 0
}
~~~

These are sample logs. Populate fields from actual counters; never infer completed interaction counts solely from closed connection counts.

## 11. Drain Coordinator with Deadline

A coordinator orchestrates drain steps and deadlines. The example below uses a transport abstraction because listener/connection closing APIs vary across RSocket TCP, WebSocket, and how Spring Boot initializes servers.

~~~java
public interface RSocketTransportLifecycle {

    Mono<Void> stopAcceptingNewConnections();

    Mono<Void> signalConnectionClose();

    Mono<Void> closeRemainingConnections();

    Mono<Void> disposeServer();
}
~~~

These methods are an application adapter contract, not built-in API names standard to every RSocket library.

Coordinator:

~~~java
public class RSocketDrainCoordinator {

    private final DrainGate gate;
    private final RSocketTransportLifecycle transport;
    private final Duration propagationDelay;
    private final Duration drainTimeout;

    public Mono<Void> drain() {
        return markNotReady()
            .then(Mono.fromRunnable(gate::stopAccepting))
            .then(Mono.delay(propagationDelay))
            .then(transport.stopAcceptingNewConnections())
            .then(transport.signalConnectionClose())
            .then(
                gate.awaitDrained()
                    .timeout(drainTimeout)
                    .onErrorResume(TimeoutException.class, error ->
                        cancelRemainingInteractions()
                    )
            )
            .then(transport.closeRemainingConnections())
            .then(transport.disposeServer());
    }

    private Mono<Void> markNotReady() {
        return Mono.fromRunnable(() -> readiness.setRefusingTraffic());
    }

    private Mono<Void> cancelRemainingInteractions() {
        return interactionRegistry.cancelAll();
    }
}
~~~

This is a skeleton showing order. In real implementations:

- `stopAcceptingNewConnections` should keep existing connections open if the transport supports separating the listener from accepted channels.
- `signalConnectionClose` runs only if the protocol implementation exposes an appropriate API.
- `cancelRemainingInteractions` must cancel subscriptions cleanly and release resources.
- `interactionRegistry` must synchronize with `DrainGate` so no new interactions slip through.
- `readiness` and `interactionRegistry` are application dependencies, not globals.
- Each step needs its own timeout and logging so a hung infrastructure call does not deadlock shutdown.

Never block on the event loop. Lifecycle threads can wait boundedly if required by the framework, or use asynchronous callbacks to signal completion.

## 12. Spring Boot and RSocket Server Lifecycle

Spring Boot supports graceful shutdown for embedded web servers. However, do not assume HTTP graceful shutdown settings automatically drain every RSocket TCP session and long-lived stream.

Common web server configuration:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 45s
~~~

This lets Spring manage graceful shutdown of the embedded web server according to the server implementation's capabilities. If RSocket is served over WebSocket on the same web server, shutting down the HTTP server can affect WebSocket connections; test exact behavior for your version and transport.

For a standalone RSocket TCP server or sessions/streams needing custom policies, implement a lifecycle component to:

1. Switch readiness to false.
2. Close the admission gate.
3. Wait for active interactions.
4. Cancel interactions past the deadline.
5. Close the RSocket transport.
6. Signal lifecycle completion.

You can integrate via `SmartLifecycle` or an appropriate lifecycle manager. Skeleton example:

~~~java
@Component
public class RSocketGracefulLifecycle implements SmartLifecycle {

    private final RSocketDrainCoordinator coordinator;
    private final AtomicBoolean running = new AtomicBoolean(true);
    private final AtomicBoolean callbackInvoked = new AtomicBoolean();
    private final AtomicReference<Mono<Void>> drainOperation =
        new AtomicReference<>();

    private Mono<Void> drainOnce() {
        Mono<Void> current = drainOperation.get();
        if (current != null) {
            return current;
        }

        Mono<Void> candidate = coordinator.drain().cache();
        return drainOperation.compareAndSet(null, candidate)
            ? candidate
            : drainOperation.get();
    }

    @Override
    public void start() {
        running.set(true);
    }

    @Override
    public void stop(Runnable callback) {
        drainOnce()
            .doFinally(signal -> {
                running.set(false);
                if (callbackInvoked.compareAndSet(false, true)) {
                    callback.run();
                }
            })
            .subscribe(
                ignored -> {},
                error -> log.error("RSocket drain failed", error)
            );
    }

    @Override
    public void stop() {
        drainOnce()
            .doFinally(signal -> running.set(false))
            .subscribe();
    }

    @Override
    public boolean isRunning() {
        return running.get();
    }

    @Override
    public boolean isAutoStartup() {
        return true;
    }

    @Override
    public int getPhase() {
        return Integer.MAX_VALUE;
    }
}
~~~

This is an illustrative skeleton. Choose the phase so lifecycles stop in proper dependency order: the RSocket server should drain while dependencies needed by handlers remain active. High `SmartLifecycle` phases usually start later and stop earlier, so account for the application's actual ordering.

In production code, ensure `stop()` and `stop(Runnable)` do not accidentally run draining twice. Consolidate into a shared `Mono` or idempotent state machine with an overall timeout and error handling before invoking the callback.

## 13. Kubernetes and Container Termination

In Kubernetes, Pod termination involves multiple steps:

- Pod transitions to terminating state.
- EndpointSlice and network components update endpoints.
- `preStop` hook executes if configured.
- Container receives SIGTERM.
- Process has until `terminationGracePeriodSeconds`.
- After the deadline, runtime may send SIGKILL.

`preStop` and the application's SIGTERM handling both consume the `terminationGracePeriodSeconds` budget. Size total time appropriately.

Illustrative configuration:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: rsocket-service
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: 8081
~~~

The `/internal/drain` endpoint is an admin endpoint implemented by the application; Kubernetes does not provide it automatically. It should flip readiness to false and activate the drain state. If `preStop` only sleeps, propagation time may pass without the application necessarily stopping new interactions on existing connections.

Sample budget:

| Phase | Duration |
|---|---:|
| Endpoint propagation | 5 seconds |
| Stop admission and drain | 35 seconds |
| Force close and dispose | 10 seconds |
| Safety margin | 10 seconds |
| Total | 60 seconds |

This is only an example. `terminationGracePeriodSeconds` must exceed the total drain budget plus margin. If streams can run for hours, you cannot wait for all streams to finish during pod termination; use checkpoint/re-subscribe or a cancel policy.

### Readiness Probe

The readiness endpoint must reflect drain state:

~~~java
@GetMapping("/internal/ready")
ResponseEntity<Void> readiness() {
    if (drainGate.isAccepting()) {
        return ResponseEntity.ok().build();
    }

    return ResponseEntity.status(503).build();
}
~~~

The example assumes readiness ties to admission state. Real systems may combine dependencies and lifecycle states into readiness. Liveness should not fail simply because the gate is draining.

## 14. Load Balancers and Long-Lived Connections

Load balancers typically select a backend when a TCP connection or WebSocket handshake is established. Existing connections then stay pinned to the chosen backend.

When an instance begins draining:

- Stop receiving new connections via discovery/LB.
- Notify or gradually close existing connections.
- Block new interactions on old connections.
- Clients reconnect to another healthy instance.

With WebSocket, the HTTP upgrade is already complete, so proxies usually hold the tunnel open to the old backend. Changing readiness does not move an existing tunnel to another backend.

With TCP, closing the listener does not necessarily close accepted sockets if the transport allows separating them. Still, specific server APIs may close both listener and connections. Verify the transport adapter's behavior and test it directly.

If a proxy has timeouts or connection-draining features, align proxy timeouts with the application's drain window. Do not let the proxy drop connections before the server has a chance to signal or finish interactions.

## 15. Client Handling of Connection Close and Reconnect

When the server signals closure or the transport closes, the client must:

1. Stop sending new interactions on the old session.
2. Mark the connection as no longer accepting workload.
3. Wait for or handle results of in-flight interactions.
4. Connect to another healthy instance.
5. Attempt RSocket `RESUME` if enabled and session state remains valid.
6. If resume fails, establish a new session.
7. Recover streams/channels at the application layer using cursors or sequences.
8. Retry commands with stable idempotency keys.

RSocket defines a connection-level error code `CONNECTION_CLOSE` indicating controlled connection closure; `CONNECTION_ERROR` indicates a connection error. Verify how your implementation emits and handles these signals. Do not assume every `dispose` call in a library automatically sends a `CONNECTION_CLOSE` frame.

Clients should not reconnect indefinitely on a fixed delay. Use exponential backoff with jitter and attempt/deadline caps to avoid a thundering herd when multiple instances deploy simultaneously.

## 16. Resume Does Not Replace Application Recovery

RSocket `RESUME` can restore a session when both sides retain sufficient resume state and frame buffers. It does not guarantee a session can resume after a process shuts down and wipes all state.

During a rolling deployment:

- If session state is not shared or persisted, clients reconnecting to a new instance may receive `REJECTED_RESUME`.
- Clients must then create a new session.
- Request-streams need a cursor/offset to reopen from the processed position.
- Request-channels need an application protocol to recover bidirectionally.
- Request-response commands need idempotency or status queries.

Do not expect resume to succeed once an instance has disposed its session state. If high continuity is required, design externalized state and replay semantics from the start.

## 17. Deadlines and Policies for Expired Interactions

Drain needs a total deadline and optionally per-interaction deadlines.

| Interaction | Suggested Deadline | Action on Expiration |
|---|---|---|
| Short request-response | Seconds to tens of seconds | Cancel if safe; client handles indeterminate outcome |
| Fire-and-forget command | Per business processing time | Finish durable work or persist to outbox |
| Telemetry FNF | Short | Can be dropped per policy |
| Real-time request-stream | Seconds up to drain window | Complete or checkpoint/cancel |
| Historical request-stream | Per batch/cursor | Save checkpoint and reopen |
| Request-channel | Per business protocol | Complete input/output or checkpoint/cancel |

Numbers must reflect your system's latency and requirements. Never set the drain timeout longer than the container's termination grace period.

If interactions can outlast the deadline, proactively design checkpoints. Merely lengthening timeouts will not solve rolling deployments when stream counts never reach zero.

## 18. Draining Producers and Reactor Sinks

If handlers emit data from Reactor `Sinks`, draining must stop producers first and then let subscribers receive already-accepted items.

Typical sequence:

1. Stop accepting commands that generate new events.
2. Stop schedulers/jobs emitting events.
3. Flush data that must be kept to durable storage if any.
4. Complete the sink if it belongs exclusively to the draining instance.
5. Wait for subscribers to receive the terminal signal or hit the deadline.
6. Dispose remaining subscriptions and resources.

Example:

~~~java
public Mono<Void> stopProducer() {
    return Mono.fromRunnable(() -> {
        scheduledProducer.dispose();
        Sinks.EmitResult result = events.tryEmitComplete();

        if (result != Sinks.EmitResult.OK &&
            result != Sinks.EmitResult.FAIL_TERMINATED) {
            log.warn("Could not complete event sink: {}", result);
        }
    });
}
~~~

If a sink is shared across multiple producers or tenants, do not complete the global sink just because one instance stops. Track publisher ownership and stop only sources owned by that instance.

Buffers must be bounded. Draining should not attempt to flush an unbounded queue when consumers have already disconnected.

## 19. Shutdown Sequence Across Multiple Dependencies

An RSocket handler may depend on databases, brokers, caches, schedulers, and HTTP clients. Closing dependencies before interactions finish causes in-flight requests to fail during drain.

Recommended order:

1. Stop receiving new traffic and close the admission gate.
2. Stop producers/jobs capable of generating new interactions or events.
3. Flush/commit durable work and complete data sources owned by the draining instance.
4. Wait for active interactions using dependencies to finish or hit the deadline.
5. Close the RSocket transport.
6. Close outbound clients, database pools, and broker clients.
7. Stop remaining schedulers, executors, and event loops owned by the application.
8. Finish Spring context shutdown.

Exact order depends on your dependency graph. For example, if a scheduler emits events into a stream, stop the scheduler before completing the stream; yet keep the database open until the last handler completes.

## 20. Testing Graceful Shutdown

Test both normal draining and cases where draining cannot complete in time.

| Scenario | What to Verify |
|---|---|
| No interactions | Instance stops quickly |
| In-flight request-response | Request finishes before transport closes |
| In-flight FNF command | Server tracks work and handles per policy |
| Finite stream | Stream completes naturally |
| Infinite stream | Checkpointed/cancelled before deadline |
| In-flight request-channel | Both directions end cleanly |
| Existing connection sends new request | Admission gate rejects |
| Client opens new connection during drain | Load balancer avoids the instance |
| Deadline expires | Remaining interactions cancelled/force-closed |
| Client reconnects | Selects healthy instance and applies jitter |
| RESUME succeeds | Session continues if state remains sufficient |
| RESUME rejected | Application recovery neither loses nor duplicates business work |
| WebSocket browser | Tunnel closes and browser reconnects |
| SIGTERM from Kubernetes | Process exits before termination grace period |
| Liveness during drain | Not restarted prematurely |
| Dependency shutdown | DB/broker stay alive until final handler finishes |

### Testing the Admission Gate

- Open an interaction and keep it running.
- Call `stopAccepting`.
- Attempt to open a new interaction over the same connection.
- Verify the new interaction is rejected.
- Allow the old interaction to complete.
- Verify the active count reaches 0 and the drain signal completes.

### Testing the Deadline

- Open a stream that never completes.
- Start draining with a short deadline.
- Verify the stream is cancelled when the deadline expires.
- Verify the counter decrements exactly once.
- Verify listeners/buffers/subscriptions are cleaned up.
- Verify transport disposal and process lifecycle callbacks finish.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting only `readiness=false` | Old connections keep sending new interactions | Admission gate or connection drain |
| Closing listener immediately | May also close active connections depending on transport | Verify API and separate listener/accepted channels |
| Waiting forever for all streams | Shutdown hangs | Deadlines and checkpoint/cancel |
| Stopping database before RSocket | In-flight requests fail | Drain handlers before dependencies |
| Failing liveness as soon as drain starts | Orchestrator kills process early | Keep liveness healthy during drain |
| Retrying simultaneously | Reconnect storm | Exponential backoff + jitter |
| Assuming `dispose` sends `CONNECTION_CLOSE` | Client misses expected signal | Check implementation protocol behavior |
| Relying on `RESUME` after process loses state | Resume rejected | Application recovery |
| Not counting FNF work | Commands may be cut short | Durable queue/work tracker |
| Mismatched counter increments/decrements | Drain finishes early or hangs | Exactly one enter/leave per interaction |
| Completing a shared sink | Disrupts other instances | Manage producer/sink ownership |
| Blocking on the event loop | Stalls I/O and triggers mass timeouts | Lifecycle threads/async callbacks |

## 22. Runbook for Stopping an RSocket Instance

1. Confirm replacement instances are healthy with sufficient capacity.
2. Activate drain state, `readiness=false`, and close the admission gate.
3. Confirm the endpoint has been withdrawn from discovery/load balancer.
4. Stop accepting new connections after the propagation window, keeping accepted connections open during the drain window.
5. Monitor active interactions by route and interaction type.
6. Stop producers/schedulers owned by the instance.
7. Wait for request-responses and finite streams to complete.
8. Monitor long-lived streams and checkpoint as needed.
9. At the deadline, cancel remaining interactions per policy.
10. Send a connection-close signal if supported by the transport/protocol implementation.
11. Close connections and dispose the RSocket server.
12. Close dependencies in lifecycle order.
13. Confirm the process exits before the termination grace period.
14. Verify client reconnect, resume, or application recovery.
15. Check drain metrics, errors, and resource cleanup after shutdown.

If draining stalls, inspect which routes remain active, which streams lack deadlines, which publishers fail to complete, and what tasks block the event loop. Do not extend the termination grace period indefinitely to mask a stream leak.

## Key Takeaways

- Long-lived RSocket connections can continue opening interactions after an instance leaves a load balancer.
- `readiness=false` only blocks new traffic via discovery/LB; an admission gate is required for existing connections.
- Track active interactions, not just active connections.
- Request-response, FNF, stream, and channel require distinct drain policies.
- FNF lacks a protocol response confirming completion; critical commands need durable work tracking.
- Long-lived streams need natural completion, cursors/checkpoints, or deadline-based cancellation.
- `CONNECTION_CLOSE` and `CONNECTION_ERROR` have different meanings; check implementation behavior.
- RSocket `RESUME` does not replace application recovery when a process loses session state.
- Keep liveness healthy during drain; only readiness becomes false.
- Drain must finish before `terminationGracePeriodSeconds`, with safety margin.
- Stop RSocket interactions before closing dependencies used by handlers.
- Client reconnects need backoff/jitter and idempotency/cursors to prevent lost or duplicated data.

## References

- [RSocket Protocol — Connection and Error Semantics](https://rsocket.io/about/protocol/)
- [RSocket Protocol Specification](https://github.com/rsocket/rsocket/blob/master/Protocol.md)
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html)
- [Spring Framework — SmartLifecycle](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/SmartLifecycle.html)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Project Reactor — Sinks](https://projectreactor.io/docs/core/release/reference/coreFeatures/sinks.html)
