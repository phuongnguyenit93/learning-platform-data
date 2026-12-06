# Graceful Shutdown and Completing In-Flight Requests

When deploying a new version of a REST API, an older Pod or Java process must stop to make way for the new version. If the process is killed right in the middle of handling `POST /v1/orders`, users may hit connection errors even though the order was already written to the database. **Graceful shutdown** lets the application stop accepting new work, spend a bounded amount of time finishing in-flight requests, and close resources cleanly. It improves deployment experience, yet does not automatically guarantee every request succeeds or every operation executes only once.

Within the `INTEGRATION_API_REST` module, this topic bridges operations with REST design: HTTP methods, idempotency, timeouts, status codes, API testing, readiness, and client retry logic all govern what happens during a deployment.

After this lesson, you will be able to:

- Describe the sequence from a stop signal until in-flight requests finish or the wait deadline expires.
- Configure graceful shutdown in Spring Boot and coordinate it with readiness, Service/Ingress, and `terminationGracePeriodSeconds` in Kubernetes.
- Distinguish synchronous HTTP requests from `@Async` tasks, queues, SSE/WebSockets, and long-running operations.
- Design safe retries, idempotency, observability, and non-disruptive deployment tests.

## 1. Why Graceful Shutdown Matters

Suppose a client sends an order creation request to the API:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: order-request-7e4

{"productId":42,"quantity":2}
```

The application authenticates the user, checks inventory, persists the order, and returns `201 Created` with `Location: /v1/orders/853`. If a deployment begins while the process is writing data, three main outcomes exist:

1. **Stop after response completes:** client receives `201` and knows the order was created.
2. **Stop before transaction completes:** client gets an error or dropped connection; backend rolls back or uses recovery mechanisms.
3. **Transaction commits, but response never reaches client:** client does not know whether the action succeeded and may resend the request.

Graceful shutdown increases the odds of outcome 1 by *draining* in-flight requests. Outcome 3 can still occur due to network drops, timeouts, or shutdown budget expiration. Therefore, critical write APIs still require **idempotency keys, unique constraints, transactions, and reconciliation**.

### Immediate Termination vs. Bounded Shutdown

| Shutdown mode | Typical behavior | Impact on REST API |
| --- | --- | --- |
| Abrupt termination (`SIGKILL`, OOM kill, host power loss) | Process gets no chance to run cleanup hooks | Requests can be severed anytime; recovery relies on data and client design |
| Receives `SIGTERM` without drain configuration | App exits immediately or drops connections with active requests | Causes connection resets and `502/503` from proxies |
| Graceful shutdown | Stops or limits new requests, waits for in-flight requests within a time budget, closes resources | Reduces errors during rollouts; never an unbounded completion guarantee |

**Rule:** graceful shutdown is a **bounded best-effort drain**. Never set an infinite timeout keeping a process alive forever; the orchestrator still needs to reclaim resources if requests hang.

## 2. Lifecycle of a Controlled Stop

For a REST API behind a gateway and Kubernetes, a target sequence is:

```text
Serving traffic
    |
    v
Orchestrator decides to terminate instance/Pod
    |
    +--> Signals instance is leaving rotation (readiness / endpoint removal)
    |        |
    |        +--> Allow routing updates to propagate if needed
    |
    +--> Sends SIGTERM to application process
             |
             v
        Application begins graceful shutdown
             |
             +--> Stops accepting new requests/connections per server support
             +--> Waits for accepted requests and managed tasks to finish
             +--> Closes pools, listeners, and resources per lifecycle
             |
             +--> Finished before deadline? -- Yes --> Exits cleanly
                                            |
                                            No
                                            v
                              Deadline expired: forced kill / interrupted errors
```

In Kubernetes, marking a Pod terminating and updating endpoints happen concurrently with container shutdown steps; there is no guarantee every proxy stops sending traffic at an exact instant. A `preStop` hook, if configured, runs before kubelet sends `SIGTERM` to the container; **the termination grace period clock is already ticking** while the hook runs. Do not read the diagram as a strictly synchronous sequence across the control plane, load balancer, and JVM.

Related concepts:

- **Readiness** answers whether an instance should take more traffic. When a Pod enters termination, Kubernetes normally pulls its endpoint from new traffic; the app's own health checks must still be tested.
- **Liveness** detects broken containers, not drain coordination. Never intentionally fail liveness to trigger shutdown, as that can cause unintended restarts or kills.
- **Grace period** is the budget for hooks, application drain, and runtime exit. Afterward the orchestrator can force termination; cleanup hooks are not guaranteed to finish.
- **Keep-alive and HTTP/2:** proxies/clients may hold existing connections open. The server must stop accepting new requests/streams per its stack; some servers or gateways emit HTTP/2 `GOAWAY` frames. Never assume flipping readiness immediately closes or drains open connections.

During rolling deployments, enough new instances must become ready before old ones exit. Graceful shutdown governs only **how one instance exits**; replica count, rollout strategy, headroom capacity, and load balancer behavior determine whether the overall service stays available.

## 3. Spring Boot Configuration

### 3.1. Enabling Graceful Shutdown

For Spring Boot using a supported embedded web server (Tomcat, Jetty, Reactor Netty, or Undertow on compatible versions), configure:

```yaml
# application.yml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

management:
  endpoint:
    health:
      probes:
        enabled: true
```

The first two settings mean different things:

- `server.shutdown: graceful` instructs the web server to stop accepting new requests via its supported mechanism and give active requests a chance to finish.
- `spring.lifecycle.timeout-per-shutdown-phase: 30s` sets the maximum wait **per phase** as Spring stops lifecycle beans. It is not a single absolute deadline for the entire JVM exit. Multiple phases, hooks, cleanup tasks, and external delays can extend total shutdown duration.

Exact behavior varies across Spring Boot versions and web servers. Some implementations stop accepting at the network layer, while others return errors to new requests during shutdown. Verify actual behavior through testing rather than assuming from a log message saying graceful shutdown is enabled.

With Spring Boot Actuator on the classpath, configure the readiness probe at `GET /actuator/health/readiness`. This endpoint reflects traffic acceptance via `ApplicationAvailability` when enabled; behavior depends on lifecycle state and configured health contributors. Restrict probe access to internal networks rather than exposing all management endpoints to the Internet.

In Kubernetes, **SIGTERM** normally triggers JVM shutdown so Spring executes shutdown hooks. `kill -9` or `SIGKILL` bypasses this process. Stopping via `System.exit`, signals, or orchestrators can follow different code paths; test the exact shutdown path used in your target environment.

### 3.2. Example Endpoint to Observe In-Flight Requests

The snippet below is strictly for test environments: it intentionally holds a request for 8 seconds to observe shutdown behavior.

```java
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/demo")
class SlowController {

    @GetMapping("/slow")
    ResponseEntity<Map<String, String>> slow() throws InterruptedException {
        Thread.sleep(8_000); // Simulates slow I/O in testing only
        return ResponseEntity.ok(Map.of("status", "completed"));
    }
}
```

In real apps, avoid calling `Thread.sleep` on request threads; enforce timeouts on queries/downstream calls and choose suitable processing models. To test, start the app, call `/v1/demo/slow`, and send SIGTERM before the response completes. When the shutdown budget exceeds the request duration, the client should receive `200 OK` before the JVM exits; when the request exceeds the deadline, the client observes an error or dropped connection. **Verify results on the real server**, never assume from config alone.

### 3.3. Synchronous Requests Differ from Asynchronous Work

The web server tracks active HTTP requests, yet knows nothing automatically about background business work spawned from a request. For example:

```java
@PostMapping("/exports")
ResponseEntity<Void> startExport(@RequestBody ExportRequest request) {
    exportService.startInBackground(request); // Conceptual anti-pattern: returns immediately
    return ResponseEntity.accepted()
            .location(URI.create("/v1/exports/" + request.jobId()))
            .build();
}
```

If `startInBackground` simply schedules an in-memory `@Async` task inside the Pod and returns `202 Accepted`, the client believes the job was accepted—yet if the Pod stops, the unfinished task disappears. For durable work, **persist job state to durable storage or enqueue a message with appropriate acknowledgments** before returning `202`, and provide a status resource like `GET /v1/exports/{id}`. Workers should stop claiming new jobs while draining, finish or return incomplete jobs, and mark completion only after committing results.

`@Async`, `@Scheduled`, custom executors, and Kafka/RabbitMQ consumers each have their own **lifecycles** and drain policies. When needed, manage them via `SmartLifecycle`, ensuring stop callbacks fire upon completion or timeout, and tune executor shutdown settings per your Spring version. `@PreDestroy` works for brief cleanup, not as an arbitrary hook waiting indefinitely on tasks.

## 4. Coordinating with Kubernetes and Reverse Proxies

Reference deployment configuration:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rest-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: rest-api
  template:
    metadata:
      labels:
        app: rest-api
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: rest-api
          image: registry.example.com/rest-api:1.0.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
```

This is an **illustrative deployment example**, not universal timing values for every system. The 10-second `preStop` wait adds buffer for endpoints/gateways to stop sending new requests before the app receives SIGTERM. It **consumes 10 seconds out of the 90-second termination grace period** and requires `/bin/sh` and `sleep` in the image; distroless images typically lack a shell. Where routing already drains quickly and reliably, a wait hook may be unnecessary.

Verify three conditions together:

1. **Routing:** once a Pod starts terminating, do Service, Ingress, API Gateway, or service mesh stop sending new requests early enough? Propagation can lag.
2. **Time budget:** `preStop` duration + shutdown/cleanup phases + longest completable request + safety margin must fit inside `terminationGracePeriodSeconds`. Because steps can overlap, measure the real timeline rather than adding numbers blindly.
3. **Capacity:** do remaining Pods have sufficient CPU, threads, DB connections, and replicas to absorb traffic when a Pod exits rotation? `maxUnavailable: 0` helps cautious rollouts, yet does not replace capacity planning and PodDisruptionBudgets where needed.

### Long-Lived Connection Issues

With HTTP/1.1 keep-alive or HTTP/2 multiplexing, a connection outlives a single request. Readiness alone does not tear down existing connections. Depending on web server, proxy, and drain timing, new requests arriving over an old connection may be rejected or rerouted. Clients must handle connection resets, `503 Service Unavailable`, `GOAWAY`, or timeouts based on request semantics. Never assume every new request migrates transparently to another Pod.

When proxies terminate TLS, measure both client → gateway and gateway → Spring legs. **Spring graceful shutdown does not configure load balancer connection draining**, and gateway timeouts may be shorter than the application's graceful budget.

## 5. Which Requests Can Finish? Which Need Recovery Mechanisms?

| Scenario | When shutdown starts | Sound design approach |
| --- | --- | --- |
| Fast `GET /v1/products/{id}` | Reading data | Let it finish within grace; clients may retry per policy if disconnected |
| `POST /v1/orders` | DB committed, response unsent | Use `Idempotency-Key` with durable result/key storage or duplicate prevention so retries never create a second order |
| `PUT /v1/profile` | Request interrupted | Design PUT idempotently, guard concurrent updates with `ETag`/`If-Match` if needed |
| Large `GET /v1/reports/huge` | Streaming response | Consider pagination, chunked downloads, time caps, and resume support |
| `POST /v1/exports` creating job | Returns `202` before job finishes | Persist job durably; workers use leases/acks/retries and deduplication |
| Long-lived SSE/WebSocket/gRPC stream | Connection can live for hours | Proactively notify closure/instance swap, let clients reconnect and resume from checkpoints |

`202 Accepted` means the request **was accepted for processing**, not that the job finished. Similarly, graceful shutdown does not replace transactions, outboxes, checkpoints, or safe reprocessing.

### Idempotency When the Client Misses the Outcome

Consider an order creation request:

```text
Client             Old Pod                  Database
  | POST key=k         |                        |
  |------------------->| BEGIN/INSERT/COMMIT     |
  |                    |----------------------->|
  |                    |<--- COMMIT succeeds ----|
  |              Pod stops / response lost      |
  | X timeout/reset    |                        |
  |                    |                        |
  | POST key=k to New Pod                       |
  |--------------------------------------------->|
  |          Replay stored result from idempotency store
  |<---------------------------------------------|
```

This is a **logical business diagram**, not an exact HTTP/DB connection diagram. To achieve this behavior, idempotency keys must be stored and checked consistently across Pods, bound to caller/operation scope and payload fingerprint, handle concurrent duplicates, and define expiration rules. Accepting an HTTP header without durable storage is not enough.

For `GET`/`HEAD`, retries are normally semantically safe yet still require attempt caps, backoff, and deadlines. For `POST`/`PATCH`, understand business semantics; never blindly retry every request after a connection reset. If the server rejects new requests during draining, returning `503` with `Retry-After` may fit, though whether clients see `503` or a transport error depends on architecture and disconnect timing.

## 6. Sizing Shutdown Budgets from Real SLOs

Suppose an API has:

- Normal request p99 ~ 2 seconds, with occasional valid requests running up to 15 seconds.
- Gateway needs a brief window to stop routing traffic to an exiting Pod.
- Internal workers and connection pool closure take extra time.
- Deployment sets `terminationGracePeriodSeconds: 90`.

Do not arbitrarily pick `timeout-per-shutdown-phase: 90s` and `preStop: sleep 30`: together they guarantee forced kills during cleanup. Measure along explicit milestones:

```text
T0: Pod marked terminating
T1: preStop starts / endpoints transition
T2: SIGTERM delivered to application
T3: Spring begins rejecting new work
T4: in-flight requests hit 0; workers stopped claiming new work
T5: JVM exits
T6: termination grace expires if process is still running
```

Configure thresholds so **T5 normally occurs well before T6 with healthy margin**, even under valid load. If a business request has a 5-minute timeout while the Pod gets only 90 seconds to stop, change the design: create a resumable job executable on another instance, reduce execution duration, or add checkpoints; graceful shutdown cannot be stretched to wait 5 minutes.

Graceful shutdown and per-request deadlines are separate budgets. A request with a 15-second deadline should still cancel/abort downstream calls when its deadline expires, even if the Pod has 60 seconds left to drain. Client-side timeouts also do not automatically stop backend execution, which ties directly to idempotency and resource costs.

## 7. Testing Process Termination and Rollouts

### 7.1. Testing a Single Spring Boot Process

On Linux/macOS or inside a container supporting POSIX signals, use **two terminals**:

**Terminal A:** start the app configured with `server.shutdown: graceful`.

```bash
java -jar rest-api.jar
```

**Terminal B:** send a slow request:

```bash
curl -v --max-time 30 'http://localhost:8080/v1/demo/slow'
```

While the request is in flight, send `SIGTERM` from another terminal to the **actual JVM PID**:

```bash
kill -TERM <java-pid>
```

Expected outcome for an 8-second request, 30-second phase timeout, and healthy environment: client receives the full response; JVM exits after draining/cleanup. Repeat with a request exceeding the budget and record what error the client observes. Never use `kill -9` to test graceful shutdown, as it bypasses controlled shutdown. Exact commands and signal behavior depend on OS, shell, and process manager.

### 7.2. Testing in Kubernetes

In **staging**, run at least two Pods, generate concurrent requests, and trigger a rollout or delete a chosen Pod:

```bash
kubectl rollout restart deployment/rest-api
kubectl rollout status deployment/rest-api
kubectl get pods -l app=rest-api -w
```

Inspect requests sent **before, during, and after** the rollout. Record request IDs, handling Pod version, HTTP status, timeouts, finish timestamps, and shutdown logs. Test fast requests, slow requests, DB-writing `POST`s, and async jobs. Never stop at `kubectl rollout status`: a rollout can report success even while clients hit resets or duplicate business records.

### 7.3. Acceptance Test Criteria

| Test | Expectation | How failures surface |
| --- | --- | --- |
| SIGTERM with short in-flight request | Valid request finishes within budget | Client response/logs; traces and HTTP statuses |
| Request arriving after Pod leaves routing | Handled by remaining ready Pod or gets recoverable error | Proxy access logs, Pod ID, `502/503`, resets |
| Request exceeding grace period | Clean timeout/recovery mechanism enforced | Forced kills, timeouts, DB state, retries |
| `POST` commits yet client loses response | Retry with same key creates no duplicate record | Data constraints, idempotency store, race tests |
| `202 Accepted` job still running | Job completes or safely re-executes after restart | Durable job state, ack/lease, dedup |
| Rolling deploy under load | Error rates and p95/p99 stay within SLO | Latency histograms, request counts, remaining capacity |

Do not stop at "send SIGTERM while calling the API once". Repeat under realistic concurrency, keep-alive/HTTP/2, gateway routing propagation delays, and slow or failing downstreams.

## 8. Production Observability and Troubleshooting

To prove graceful shutdown works, logs and metrics must correlate shutdown phases with live traffic:

- **Per request:** request/trace ID, method, route, status, duration, timeout info, Pod instance, and retries. Avoid logging tokens, PII, or full sensitive bodies.
- **Per instance:** SIGTERM timestamp, readiness transition, active in-flight count, drain duration, per-phase completion, JVM exit timestamp.
- **Per gateway:** selected upstream Pod, connection resets/timeouts, `502/503/504`, requests hitting terminating Pods, keep-alive/HTTP/2 connection behavior.
- **Per downstream:** DB pool active/waiting counts, blocked requests, queue depth, active job counts, ack/retry outcomes.

Exact metric names depend on Spring Boot, Micrometer, web server, and observability stack; **never assume a metric named "inflight_requests" exists out of the box in every stack**. Where needed, instrument active requests and drain state with low-cardinality labels. Base alerts on error rates, wait times, and repeated forced kills, correlated with rollout logs.

Common diagnostics:

| Symptom | Likely cause | Verification step |
| --- | --- | --- |
| `502` spike for a few seconds during rollout | Proxy still routes to old Pod or connections closed too early | Cross-check proxy logs, Pod termination, preStop, and timeouts |
| Pods consistently hit `SIGKILL` at grace expiration | Requests/workers hang, cleanup too slow, insufficient budget | Timeline T0–T6, thread dumps, executors, downstream deadlines |
| Logs report graceful shutdown complete yet jobs vanish | Jobs ran outside web request lifecycle | Check `@Async`, schedulers, durable queues/acks |
| Duplicate orders created | Client retried after timeout when prior transaction committed | Inspect idempotency keys, unique constraints, transactions |
| p99 spikes without `5xx` | Remaining Pods overloaded during rollout | Check replicas, CPU, pool wait queues, gateway queues, autoscaling |

## 9. Hands-On Exercises

**Exercise 1 — Budget Analysis.** A Pod has `terminationGracePeriodSeconds=35`, `preStop` sleeps 12 seconds, and Spring sets `timeout-per-shutdown-phase=30s`. Valid requests take 25 seconds to finish after SIGTERM. Explain why this risks forced termination; propose how to measure and adjust it. **Hint:** preStop already eats part of the 35-second budget; shutdown also includes cleanup and potentially multiple phases.

**Exercise 2 — Duplicate Orders.** A client sends `POST /v1/orders`; the server commits yet fails to deliver the response due to a rollout. The client retries and creates a second order. Design an idempotency mechanism using client keys, payload fingerprinting, and durable storage constraints; describe the exact response the client should receive on retry.

**Exercise 3 — Prove Draining.** Using `/v1/demo/slow`, Spring Boot Actuator, and at least two staging Pods, record the `SIGTERM` timestamp, in-flight request count, completed responses, and readiness/routing updates. Send requests right before Pod deletion and after it enters terminating state. Show how to distinguish application failures from gateway traffic still hitting an exiting Pod.

**Exercise 4 — Async Jobs.** A REST API returns `202 Accepted` and runs an `@Async` 2-minute report export; the Pod stops after 20 seconds. Propose a `/v1/exports/{id}` resource model, durable job state, queues, acknowledgments, retries, and deduplication. Explain why raising `timeout-per-shutdown-phase` alone does not achieve durability.

**Exercise 5 — Long-Lived Connections.** A client holds an SSE or HTTP/2 stream for 10 minutes while the Pod grace period is 60 seconds. Define stream closure policies, checkpoint/reconnect mechanisms, and proactive close notices where supported by the protocol/application.

**Passing criteria:** clearly separates process shutdown from traffic routing; accurately explains the roles of `SIGTERM`, `readiness`, `preStop`, and `terminationGracePeriodSeconds`; identifies graceful shutdown's limits regarding transactions, retries, and background jobs; and demonstrates via measurements that in-flight requests finish within budget or recover safely if interrupted.
