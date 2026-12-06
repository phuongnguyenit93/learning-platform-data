# Health Checks, Readiness, and New Connection Admission

An RSocket service can have a running process yet no longer be ready to accept requests: the listener has not finished binding, configuration has not fully loaded, the instance is overloaded, or the application is preparing to shut down. Conversely, an external dependency may experience a transient error while the process and RSocket server remain healthy. Collapsing all of these states into a single `healthy` flag can cause the orchestrator to restart instances unnecessarily or continue routing traffic to a node leaving the cluster.

Operational deployment must separate four questions:

| Concept | Question | Typical Action |
| --- | --- | --- |
| Liveness | Is the process alive and able to recover on its own? | If unrecoverable, restart the instance |
| Readiness | Can the instance handle new traffic right now? | If not ready, stop routing traffic to the instance |
| Startup | Has the instance finished required initialization? | Allow longer startup before liveness checks begin |
| Admission / drain | Does the server accept new connections or interactions, and how many in-flight requests remain? | Reject new work, wait for in-flight work to finish, then stop the server |

Readiness is a signal to the routing system. It does not automatically close the RSocket listener, reject a direct `SETUP`, or terminate running streams. For controlled shutdowns, the application needs a dedicated admission gate and drain procedure.

## 1. Why Does RSocket Need Dedicated Health Checks?

RSocket typically holds a TCP or WebSocket connection open for a long time. Many interactions can multiplex over the same connection; request-response, fire-and-forget, request-stream, and request-channel do not necessarily open a new connection per request.

```text
Kubernetes / Load balancer
          |
          | readiness + service discovery
          v
   RSocket instance A
     | TCP / WebSocket listener
     | RSocket SETUP
     +-----------------------------+
     | connection 1                | connection 2
     |  RR  Stream  FNF             | Channel  Stream
     |                              |
     +---------- handlers ----------+
```

There are two distinct kinds of checks:

- **Health endpoint**, typically HTTP Actuator such as `/actuator/health/readiness`. It reports the state of the process and RSocket listener to Kubernetes or the load balancer.
- **RSocket protocol health check**, which opens an RSocket connection and calls a test route such as `health.ping`. It verifies deeper along the RSocket path, but must be rate- and timeout-bounded so it does not become extra load.

With RSocket running over TCP on port 7000, Actuator can run on an HTTP management port like 8081. Two ports serve two different protocols; a health endpoint on 8081 is reliable only when it also checks the state of the RSocket listener on port 7000.

## 2. Distinguishing Liveness, Readiness, and Startup

### 2.1. Liveness: Can the Process Keep Running?

Liveness should check severe internal failures that prevent the instance from continuing to serve, such as a stuck event loop, a broken critical invariant, or a core component that died with no way to recover in place.

Do not include shared databases, message brokers, service discovery, or system-wide APIs in liveness. If a shared database briefly goes down, Kubernetes could restart every RSocket instance simultaneously. The fresh instances would immediately attempt to reconnect to the failing database, increasing load and triggering a cascading failure.

### 2.2. Readiness: Can the Instance Accept New Traffic?

Readiness reflects serving capacity at the moment of the check. For an RSocket service, readiness typically verifies:

- The RSocket listener is bound and active.
- The application has completed required config loading, migrations, or warm-up.
- The admission gate allows accepting new work.
- Instance-specific dependencies without which business logic cannot operate are ready.
- The instance is not in drain, maintenance, or overload requiring removal from the pool.

Do not include every external dependency in readiness by default. If a shared dependency fails, evaluate whether the application can rely on caches, circuit breakers, fallbacks, or controlled error responses. Mark all instances unready only when truly no requests can be processed safely.

### 2.3. Startup Probe: Allowing Longer Initialization

Startup probes fit when an application needs time to load data, initialize the RSocket listener, warm connection pools, or run startup tasks. Until the startup probe succeeds, Kubernetes holds off running liveness and readiness probes. Thus, you do not need an overly long liveness initial delay just to accommodate a slow startup.

If normal startup takes 20 seconds but occasionally requires 90 seconds, size the startup budget for the measured worst case. Do not set an infinite budget that hides genuine startup failures.

## 3. Spring Boot Actuator for Readiness

Spring Boot provides `ApplicationAvailability` and `LivenessState`/`ReadinessState`. Actuator exposes health groups:

- `/actuator/health/liveness`
- `/actuator/health/readiness`

In Spring Boot, readiness normally transitions to `ACCEPTING_TRAFFIC` after `ApplicationReadyEvent` and runners finish. On shutdown, readiness transitions to `REFUSING_TRAFFIC`. State can also be updated explicitly when entering maintenance or drain.

Example RSocket TCP configuration with a separate HTTP management port:

```yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000
  lifecycle:
    timeout-per-shutdown-phase: 45s

management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
      group:
        readiness:
          include: "readinessState,rsocketAdmission"
```

`rsocketAdmission` is a custom health contributor built in the next section. It checks the RSocket server's listener/admission state. Without this contributor, the default readiness group only knows Spring Boot's availability state and may not know whether the RSocket TCP listener is actually active.

The example assumes the application includes an HTTP server to expose Actuator. If the application runs only RSocket TCP with no HTTP server, either add an appropriate management web server or use an `exec` probe/sidecar with an RSocket client; merely setting `management.server.port` does not create a health endpoint if the app lacks web infrastructure.

If the application has a primary HTTP server and you want probes on the same port as application traffic, enable:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
```

Spring Boot then also exposes `/livez` and `/readyz` on the main server port. If Actuator sits on a separate management port, target probes at the management port while ensuring the readiness group still checks the real RSocket listener. A healthy management port alone does not prove the RSocket port is healthy.

Expose only the required health endpoints. Do not expose all Actuator endpoints to the Internet and do not leak connection details, credentials, internal addresses, or sensitive exceptions in health responses.

## 4. Health Indicator Tracking RSocket State

A simple admission gate can track listener state and willingness to accept new connections:

```java
@Component
public class RSocketAdmissionGate {

    private final AtomicBoolean listenerBound = new AtomicBoolean(false);
    private final AtomicBoolean accepting = new AtomicBoolean(false);

    public void markListenerBound() {
        listenerBound.set(true);
    }

    public void startAccepting() {
        if (!listenerBound.get()) {
            throw new IllegalStateException("RSocket listener is not bound");
        }
        accepting.set(true);
    }

    public void refuseNewWork() {
        accepting.set(false);
    }

    public boolean isListenerBound() {
        return listenerBound.get();
    }

    public boolean isAccepting() {
        return accepting.get();
    }

    public boolean isReady() {
        return listenerBound.get() && accepting.get();
    }
}
```

Mark the listener bound only after the server actually binds successfully. With a Spring Boot-managed server, update state at the appropriate lifecycle step after the server starts; if bound manually, update immediately after `bind()` succeeds. Clear the bound state if the listener stops or fails. Never set `listenerBound=true` merely because the `ApplicationContext` was created.

Register a health contributor named `rsocketAdmission` for the readiness group:

```java
@Configuration
public class RSocketHealthConfiguration {

    @Bean("rsocketAdmission")
    HealthIndicator rsocketAdmissionHealthIndicator(RSocketAdmissionGate gate) {
        return () -> {
            if (gate.isReady()) {
                return Health.up().build();
            }

            return Health.outOfService()
                    .withDetail("listenerBound", gate.isListenerBound())
                    .withDetail("acceptingNewWork", gate.isAccepting())
                    .build();
        };
    }
}
```

When the listener is unbound or the admission gate is closed, readiness returns an out-of-service state. Spring Boot maps `OUT_OF_SERVICE` to a failing health status for probes. Liveness can remain `UP` because the instance is intentionally draining and should not be restarted.

## 5. Syncing Readiness with Application Lifecycle

Spring Boot automatically transitions readiness to `ACCEPTING_TRAFFIC` once startup completes. The application must synchronize the admission gate with when the RSocket listener is truly ready.

Example lifecycle signaling for a Spring Boot-managed RSocket listener:

```java
@Component
public class RSocketAvailabilityLifecycle {

    private final RSocketAdmissionGate gate;
    private final ApplicationEventPublisher events;

    public RSocketAvailabilityLifecycle(
            RSocketAdmissionGate gate,
            ApplicationEventPublisher events) {
        this.gate = gate;
        this.events = events;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void onApplicationReady() {
        // Assumes RSocket server has bound during Boot lifecycle.
        // For manually bound servers, update listenerBound right after bind succeeds.
        gate.markListenerBound();
        gate.startAccepting();
    }

    public void beginDrain() {
        gate.refuseNewWork();
        events.publishEvent(new AvailabilityChangeEvent<>(
                this, ReadinessState.REFUSING_TRAFFIC));
    }
}
```

`beginDrain()` should be invoked by a shutdown coordinator or a protected internal admin hook. No public drain REST endpoint is necessary. In systems where servers restart independently of the Spring Context, wire actual listener stop/error events into the gate so health reflects true state after server failures.

## 6. Readiness Does Not Automatically Block New RSocket Connections

When readiness switches to `REFUSING_TRAFFIC`, Kubernetes marks the Pod unready and removes its IP from the Service's EndpointSlice. Load balancers or service discovery then stop picking that instance for new traffic.

However, readiness is only a routing signal. It does not close existing sockets. With RSocket, this matters especially because clients can hold connections open for a long time and send many interactions over the same connection. A load balancer might not migrate an established connection to another Pod.

Distinguish three admission layers:

| Layer | Prevents What? | Implementation |
| --- | --- | --- |
| Readiness | Routers picking the instance for new traffic | Actuator readiness / Kubernetes Service |
| Connection admission | RSocket peers establishing new sessions | `SETUP` check in `SocketAcceptor` |
| Interaction admission | Clients opening new requests on existing connections | Gate in responder `RSocket` or `LEASE` policy |

### 6.1. Rejecting New SETUPs with SocketAcceptorInterceptor

RSocket Java lets you reject connections while handling `SETUP`. The example below uses Spring Boot's `RSocketServerCustomizer` and RSocket Java's `SocketAcceptorInterceptor`:

```java
@Configuration
public class RSocketAdmissionConfiguration {

    @Bean
    RSocketServerCustomizer admissionCustomizer(RSocketAdmissionGate gate) {
        return server -> server.interceptors(registry ->
                registry.forSocketAcceptor(delegate -> (setup, sendingSocket) -> {
                    if (!gate.isAccepting()) {
                        return Mono.error(new RejectedSetupException(
                                "RSocket instance is draining"));
                    }

                    return delegate.accept(setup, sendingSocket);
                }));
    }
}
```

This example targets a Netty RSocket server managed by Spring Boot. If the application exposes RSocket over a WebFlux WebSocket route, apply the admission policy at the appropriate WebSocket/RSocket handler for your Spring version.

The gate is checked when processing RSocket `SETUP`. Over TCP, the TCP handshake may have already finished before the server rejects `SETUP`; the client still receives the setup error and gets no active RSocket session. Clients should handle rejection errors with bounded backoff to avoid repeatedly reconnecting to a draining node.

### 6.2. Blocking New Interactions on Persistent Connections

Blocking `SETUP` alone is not enough. A previously connected client can keep opening request-response, stream, or channel interactions while the server drains. You can wrap the responder with `RSocketProxy` to enforce admission at subscribe time. Add the following inside the same `server.interceptors(registry -> { ... })` callback from the previous customizer:

```java
registry.forResponder(source -> new RSocketProxy(source) {

    @Override
    public Mono<Void> fireAndForget(Payload payload) {
        return Mono.defer(() -> gate.isAccepting()
                ? super.fireAndForget(payload)
                : Mono.error(new RejectedException("Instance is draining")));
    }

    @Override
    public Mono<Payload> requestResponse(Payload payload) {
        return Mono.defer(() -> gate.isAccepting()
                ? super.requestResponse(payload)
                : Mono.error(new RejectedException("Instance is draining")));
    }

    @Override
    public Flux<Payload> requestStream(Payload payload) {
        return Flux.defer(() -> gate.isAccepting()
                ? super.requestStream(payload)
                : Flux.error(new RejectedException("Instance is draining")));
    }

    @Override
    public Flux<Payload> requestChannel(Publisher<Payload> payloads) {
        return Flux.defer(() -> gate.isAccepting()
                ? super.requestChannel(payloads)
                : Flux.error(new RejectedException("Instance is draining")));
    }
});
```

This interceptor can be registered alongside `forSocketAcceptor` in the same `RSocketServerCustomizer`. `Mono.defer`/`Flux.defer` ensures the gate is checked when the interaction starts. Requests already accepted before draining continue running; new requests after the gate closes are rejected.

`RejectedException` and `RejectedSetupException` are protocol-retryable rejections. Clients still need backoff, respect for readiness/service discovery, and retry limits. If immediate retries are undesirable, configure client retry policies suited to draining states.

## 7. Tracking In-Flight Requests for Draining

Connection count alone cannot tell when it is safe to stop the server. A connection might carry zero requests, or a request-stream lasting hours. You must track active interactions, cancellations, and terminal signals.

RSocket Java provides `RequestInterceptor` to observe request lifecycles. Example counting active interactions across the server:

Register this interceptor inside `server.interceptors(registry -> { ... })` of `RSocketServerCustomizer`, alongside the admission interceptors above:

```java
AtomicInteger inFlight = new AtomicInteger();
AtomicLong rejected = new AtomicLong();

server.interceptors(registry -> registry.forRequestsInResponder(socket ->
        new RequestInterceptor() {

            @Override
            public void onStart(int streamId, FrameType requestType, ByteBuf metadata) {
                inFlight.incrementAndGet();
            }

            @Override
            public void onTerminate(int streamId, FrameType requestType, Throwable error) {
                inFlight.decrementAndGet();
            }

            @Override
            public void onCancel(int streamId, FrameType requestType) {
                inFlight.decrementAndGet();
            }

            @Override
            public void onReject(Throwable reason, FrameType requestType, ByteBuf metadata) {
                rejected.incrementAndGet();
            }
        }));
```

`onStart` fires once a request is accepted and begins. The request later ends via either `onTerminate` or `onCancel`; these two callbacks are mutually exclusive. `onReject` only records rejected requests and does not decrement the counter because rejected requests were never counted in `inFlight`.

In production code, place these counters in a shared metrics bean and export gauges/counters via Micrometer. If you need to wait strictly until `inFlight == 0`, synchronize closing admission with incrementing the counter to avoid races between a newly admitted request and drain startup. Use a lock/semaphore or a drain coordinator with atomic admission.

Set a drain deadline. A request-response typically finishes quickly; request-streams and request-channels can run much longer. If a stream does not finish before the deadline, the application needs a concrete policy: emit a business completion signal, cancel the stream, close the session, or force-close the connection. Never hold a Pod indefinitely just because one subscription never completes.

## 8. Graceful Drain Procedure on Shutdown

A controlled shutdown typically follows this order:

1. **Mark unready:** close the admission gate and publish `ReadinessState.REFUSING_TRAFFIC`.
2. **Wait for routing convergence:** give Kubernetes EndpointSlice, service discovery, and load balancers time to update.
3. **Reject new work:** reject new `SETUP`s and new interactions on existing connections.
4. **Track in-flight work:** wait for `inFlight` to drop to 0 or reach the drain deadline.
5. **Close the listener:** stop accepting new transport connections; then close remaining sessions/streams per policy.
6. **Exit the process:** let the Spring lifecycle complete before Kubernetes exhausts the termination grace period.

For an RSocket TCP server managed by Spring Boot, `org.springframework.boot.rsocket.server.RSocketServer` exposes `start()`/`stop()` lifecycle methods. In core RSocket Java, `RSocketServer.bind(...)` returns a `Closeable` that can be disposed to stop the server. These APIs control the server listener; do not assume they automatically wait for all application streams to finish. Combine an admission gate, in-flight tracking, and shutdown tests on your exact transport/version.

Example graceful shutdown configuration for an embedded HTTP server:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 45s
```

`server.shutdown=graceful` applies to Spring Boot's embedded web server. If RSocket runs on a separate TCP listener, manage the RSocket server's lifecycle separately. If RSocket runs over WebSocket on WebFlux, HTTP server graceful shutdown handles the HTTP listener/handshake, but already-upgraded WebSocket sessions remain long-lived connections needing their own drain/cancel policy.

### 8.1. Kubernetes preStop and Termination Grace Period

Kubernetes invokes `preStop` before sending TERM to the container. `preStop` execution time counts toward `terminationGracePeriodSeconds`; it is not added on top of the grace period. Therefore, choose a grace period larger than the sum of:

```text
terminationGracePeriodSeconds
  >= preStop / trigger drain
   + time for load balancers to stop sending traffic
   + wait time for in-flight interactions
   + time to close listener and clean up
   + safety margin
```

The `preStop` hook can invoke an internal drain command or trigger the shutdown coordinator. If waiting for EndpointSlice/LB convergence, use a wait duration measured in the target deployment environment. Do not rely on an arbitrary `sleep` without measuring endpoint propagation time.

Example Kubernetes probe configuration for a management HTTP port:

```yaml
spec:
  terminationGracePeriodSeconds: 90
  containers:
    - name: rsocket-service
      ports:
        - name: rsocket
          containerPort: 7000
        - name: management
          containerPort: 8081
      startupProbe:
        httpGet:
          path: /actuator/health/liveness
          port: management
        periodSeconds: 5
        failureThreshold: 30
        timeoutSeconds: 2
      livenessProbe:
        httpGet:
          path: /actuator/health/liveness
          port: management
        periodSeconds: 10
        failureThreshold: 3
        timeoutSeconds: 2
      readinessProbe:
        httpGet:
          path: /actuator/health/readiness
          port: management
        periodSeconds: 5
        failureThreshold: 2
        timeoutSeconds: 2
```

These values are starting examples, not universal thresholds. The startup budget in the example is roughly 150 seconds per `failureThreshold × periodSeconds`. Readiness must be sensitive enough to remove draining instances quickly; liveness must be stable enough not to restart pods during a brief overload spike.

If Actuator runs on the main HTTP port, `/livez` and `/readyz` can be used once `management.endpoint.health.probes.add-additional-paths=true` is enabled. If the application has RSocket TCP with a separate management HTTP port, keep probes on the management port while ensuring the custom health indicator checks the actual TCP listener.

A `tcpSocket` probe on port 7000 only confirms the TCP port accepts connections. It does not verify RSocket `SETUP`, MIME types, authentication, routes, or request-handling ability. If end-to-end protocol verification is needed, build a lightweight RSocket probe client calling a dedicated health route with a short timeout; never use heavy business routes as health probes.

## 9. Readiness for Dependencies and Overload

Readiness may transition to `REFUSING_TRAFFIC` after startup if the instance can no longer accept new work. Examples:

- A local connection pool is exhausted and cannot recover.
- Memory or internal queues hit admission thresholds.
- The instance is rotating certificates or transport configuration.
- The server is draining for a rolling deployment.
- An instance-exclusive dependency is lost with no fallback.

Do not mark unready merely because CPU ticks up briefly or one request is slow. If all instances go unready simultaneously, the Service may have zero endpoints and clients cannot connect. For brief overloads, consider request limits, backpressure, RSocket `LEASE`, circuit breakers, or partial load shedding before pulling entire instances from the pool.

If using RSocket `LEASE`, both sides must support it and the client must request leases. The server can control how many requests are permitted within a time window. During drain, the server can stop issuing new leases or issue smaller quotas; previously granted leases may remain valid until they expire. `LEASE` is a request-throttling mechanism and does not replace readiness and connection admission.

## 10. Observing Health and the Drain Process

Health endpoints show high-level status. To understand why an instance is unready or why shutdown drags on, collect additional metrics:

| Metric / State | Meaning |
| --- | --- |
| `rsocket_listener_bound` | Listener is bound and managed |
| `rsocket_accepting_connections` | Admission gate permits new `SETUP`s |
| `rsocket_active_connections` | Existing RSocket sessions |
| `rsocket_in_flight_interactions` | Running requests, including open streams/channels |
| `rsocket_rejected_setups_total` | Connection setups rejected during drain |
| `rsocket_rejected_requests_total` | New interactions rejected on existing connections |
| `rsocket_drain_duration_seconds` | Elapsed time from drain start to listener close |
| `rsocket_drain_remaining_interactions` | Interactions still remaining at drain deadline |

Log readiness transitions, when admission closes, active request counts, and force-close reasons. With multiple instances, attach instance IDs and trace/correlation IDs to identify which node clients are still connected to.

## 11. Testing Health, Readiness, and Admission

Do not only verify that `/actuator/health` returns HTTP 200 right after startup. Test states across the lifecycle:

| Scenario | Liveness | Readiness | RSocket Behavior to Verify |
| --- | --- | --- | --- |
| App starting up | Not yet live or not probed | Refusing traffic | Rejects or does not accept new SETUPs |
| RSocket listener bound | UP | Accepting traffic | SETUP and health route succeed |
| Required local dependency unavailable | UP | Refusing traffic | Does not accept business traffic |
| Shared dependency transiently failing, fallback exists | UP | Per app policy | Does not mass-restart instances |
| Instance begins draining | UP | Refusing traffic | New SETUPs are rejected |
| Client connected before drain | UP | Refusing traffic | New interactions rejected or handled per drain policy |
| Stream active during drain | UP | Refusing traffic | Stream waited on, completed, or cancelled at deadline |
| RSocket listener dies unexpectedly | May remain UP if process alive | Refusing traffic | Health indicator detects inactive listener |
| Drain deadline expires | UP until process stops | Refusing traffic | Listener closes, remaining connections cleaned up |

Critical tests:

1. Startup does not flip readiness to UP before the listener binds successfully.
2. Health indicator reports `OUT_OF_SERVICE` when the gate closes.
3. A new client is rejected at `SETUP` after draining begins.
4. Already-connected clients cannot open new interactions when the request admission gate is active.
5. Requests started before drain remain counted and can complete.
6. Cancelling a stream decrements `inFlight` exactly once.
7. A non-completing stream does not hang shutdown forever; drain deadline terminates it per policy.
8. After listener stop, readiness does not return UP until the listener binds again successfully.
9. WebSocket tests verify both new handshakes and already-upgraded sessions before shutdown.
10. Kubernetes `preStop` + TERM finishes within `terminationGracePeriodSeconds` in a production-like environment.

Include integration tests running a real server and real RSocket client to test `SETUP`, persistent connections, and request cancellation. Unit testing the gate alone does not prove the transport rejects connections properly.

## 12. Common Pitfalls and Fixes

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Pod `Ready` but RSocket TCP not bound | Readiness only checks Spring Boot `readinessState` | Add `rsocketAdmission` indicator checking the listener |
| Management health UP while main service fails | Management port separate from main transport | Check RSocket listener inside custom health contributor |
| Liveness restarts all Pods when DB fails | Liveness depends on shared dependency | Remove external dependencies from liveness; use readiness/fallbacks |
| Pod unready yet old clients keep sending requests | Persistent RSocket connections remain open | Add request admission gate or `LEASE` policy |
| Server accepts new SETUPs during drain | Readiness only affects routers | Enforce gate in `SocketAcceptor` |
| Shutdown takes minutes | Request-streams/channels never complete | Count active interactions, enforce drain deadline and cancel policy |
| Clients rapidly reconnect to draining Pod | Setup errors retried immediately | Add backoff/jitter and update discovery/readiness |
| Pod gets SIGKILL before draining completes | `preStop` + drain exceeds grace period | Increase grace period or lower drain deadline; measure each phase |
| WebSocket sessions drop abruptly | HTTP shutdown lacks policy for long-lived sessions | Track sessions and signal reconnect/resume at application layer |
| TCP probe passes while RSocket routes fail | TCP probe only checks open port | Add protocol health client or dedicated test route |

## 13. Deployment Checklist

- [ ] Liveness detects only unrecoverable internal failures.
- [ ] Readiness verifies the RSocket listener and admission gate.
- [ ] Startup probe budget covers realistic startup times.
- [ ] Actuator exposes only needed health endpoints with restricted access.
- [ ] Readiness group includes `readinessState` and the RSocket health contributor.
- [ ] Separate management port does not report false health when the RSocket listener dies.
- [ ] A gate rejects new RSocket `SETUP`s when the instance drains.
- [ ] A policy governs new requests on persistent connections.
- [ ] Active interactions and cancellations are tracked.
- [ ] Drain has a deadline; long-lived streams have completion/reconnect policies.
- [ ] Server listener stops only after draining finishes or deadline expires.
- [ ] `terminationGracePeriodSeconds` covers `preStop`, endpoint propagation, and cleanup.
- [ ] WebSocket upgraded sessions are tested separately.
- [ ] Clients apply proper retry/backoff upon rejected setups/requests.
- [ ] Metrics track listener state, admission, active sessions, in-flight requests, and drain duration.

Health checks tell what state an instance is in; readiness decides whether routers should send new traffic to it; admission gates enforce that decision inside the RSocket server. Combining these three layers with in-flight tracking and a drain deadline lets systems perform rolling updates or maintenance with fewer failed requests while avoiding mass restarts when external dependencies hiccup.

## References

- [Spring Boot — Actuator Endpoints and Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot — Application Availability and Readiness State](https://docs.spring.io/spring-boot/reference/features/spring-application.html)
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html)
- [Spring Boot 3.5 — `RSocketServer` lifecycle API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/rsocket/server/RSocketServer.html)
- [Spring Boot 3.5 — `RSocketServerCustomizer`](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/rsocket/server/RSocketServerCustomizer.html)
- [RSocket Java 1.1.5 — `RSocketServer`](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [RSocket Java 1.1.5 — `SocketAcceptor`](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/SocketAcceptor.html)
- [RSocket Java 1.1.5 — `SocketAcceptorInterceptor`](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/plugins/SocketAcceptorInterceptor.html)
- [RSocket Java 1.1.5 — `RSocketProxy`](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/util/RSocketProxy.html)
- [RSocket Java 1.1.5 — `RequestInterceptor`](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/plugins/RequestInterceptor.html)
- [RSocket Java 1.1.5 — `RejectedSetupException`](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/exceptions/RejectedSetupException.html)
- [RSocket Java 1.1.5 — `RejectedException`](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/exceptions/RejectedException.html)
- [Kubernetes — Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)
