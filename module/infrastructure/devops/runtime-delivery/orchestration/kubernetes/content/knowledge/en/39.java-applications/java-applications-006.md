# Graceful Shutdown on SIGTERM and Managing In-Flight Connections

> **Chapter:** Java Applications
>
> **Scope:** Operating Java/Spring Boot applications on Kubernetes according to desired state—especially during Deployment rolling updates, Pod evictions for node maintenance, and scale-downs. Focuses on receiving and handling SIGTERM, stopping new request intake, draining in-flight work, releasing connections, and verifying real availability.

## 1. Why Stopping a Pod Does Not Automatically Mean Clean Shutdown

Suppose `checkout-api` is a Java service processing payments. A new version is deployed and the Deployment must replace old Pods. If a container is killed while still handling transactions:

- Clients may receive `connection reset`, `502`, `503`, or timeouts.
- A transaction may commit to the database before the response reaches the client, causing client retries and duplicate charges if idempotency is missing.
- Message consumers may process a record without committing the offset/acknowledgment.
- WebSockets, gRPC streams, or SSE connections drop abruptly without clean reconnect signaling.
- Temp files, telemetry buffers, traces, and logs fail to flush.
- Database connections, thread pools, or executors close before active requests finish.

Kubernetes provides **graceful termination** to give processes time to exit cleanly, yet it **does not automatically guarantee Java business logic completes**. Kubelet may send signals in the right order while the application still mishandles SIGTERM or exhausts its grace period.

The problem must be solved across three layers simultaneously:

1. **Kubernetes:** marks the Pod terminating, updates endpoints, runs `preStop` if configured, sends SIGTERM, and force-kills after the deadline.
2. **Java / application server:** catches the signal, stops accepting new work, waits for active requests, and closes resources/shutdown hooks.
3. **Client / traffic / data:** stops routing new requests to terminating Pods, handles timeouts/retries/reconnects, and keeps business side effects safe.

### Learning Objectives

After this lesson, you will be able to:

- Describe Pod termination lifecycles, `terminationGracePeriodSeconds`, `preStop`, SIGTERM, and SIGKILL accurately.
- Distinguish **readiness**, endpoint removal, and active persistent TCP connections.
- Configure Spring Boot graceful shutdown and JVM signal handling for container PID 1.
- Design shutdown budgets for HTTP, gRPC, WebSockets, message consumers, long-running jobs, and connection pools.
- Write Deployment manifests combining probes, `preStop`, termination grace periods, and controlled rolling updates.
- Test shutdown under active in-flight traffic and inspect logs, Events, EndpointSlices, and SLIs.
- Recognize hard boundaries: sudden node power loss, SIGKILL, force deletion, or network partitions will not run shutdown hooks.

## 2. Scenarios Where Kubernetes Terminates a Pod

| Trigger | Planned? | Can the Pod receive SIGTERM? | Key caveats |
|---|---|---|---|
| Deployment rolling update | Yes | Normally yes under standard termination | Readiness, rollout strategy, connection draining |
| Deployment/ReplicaSet scale-down | Yes | Normally yes | Pods selected for removal may still hold in-flight requests |
| Normal `kubectl delete pod` | Yes | Normally yes | Grace period can be overridden by flags or policy |
| `kubectl drain` and eviction | Yes | Normally yes while node is healthy | PDB can block eviction; afterward Pod termination runs |
| Liveness failure | Unplanned | Kubelet normally attempts container termination flow | Container-level grace and restart; not a controlled rollout |
| OOMKilled / SIGKILL | No | Not guaranteed | No time to run cleanup |
| Node power loss, kernel panic | No | No | Kubelet/JVM cannot execute shutdown hooks |
| Node/network partition | No | Cannot be assumed | API object state may not reflect processes still running on the node |
| `delete --force --grace-period=0` | Manual, forced | Cannot rely on graceful cleanup | API removes object without waiting for kubelet confirmation; avoid on stateful workloads |

**Important:** graceful termination is **best-effort** under cooperative conditions. It minimizes disruption during planned changes, yet applications still require idempotency, proper transactions, bounded retries, and crash recovery.

## 3. Sequence of Events During Pod Termination

~~~mermaid
sequenceDiagram
    participant C as Controller/API
    participant E as EndpointSlice/traffic
    participant K as Kubelet on node
    participant J as Java process
    participant U as Client
    C->>C: Pod deletion/eviction requested
    C->>K: Pod gets deletionTimestamp + grace period
    C->>E: Endpoint marked terminating
    Note over E: ready=false for terminating endpoint
    K->>K: Starts termination grace countdown
    opt preStop hook configured
        K->>J: Runs preStop inside container
        Note over J: Hook runs inside grace budget
    end
    K->>J: Sends SIGTERM to PID 1
    J->>J: Stops accepting new requests
    J->>J: Drains in-flight work; flushes and cleans up
    E-->>U: Gradually stops routing new connections
    U->>J: Existing requests/connections may still run
    alt Finishes before deadline
        J-->>K: Process exits normally
    else Exceeds grace period
        K->>J: SIGKILL / forced termination
    end
    K->>C: Reports final status when possible
~~~

This diagram shows the primary steps without implying that EndpointSlice updates and preStop/SIGTERM execution occur in lockstep across all nodes or proxies. The API server, kubelet, EndpointSlice controller, kube-proxy, service meshes, and load balancers each introduce independent propagation delays.

### 3.1. `deletionTimestamp` and EndpointSlice

When a Pod undergoes normal deletion:

- The API server marks the Pod with `metadata.deletionTimestamp` and a grace period.
- The EndpointSlice controller reflects the terminating endpoint via endpoint conditions.
- For an endpoint with `terminating=true`, `ready` is normally set to `false` to prevent new traffic; `serving` may indicate to consumers that the endpoint is terminating while still handling existing traffic.
- Proxies and load balancers watch endpoint updates and **gradually** update routing tables.

**Do not assume all clients stop sending traffic the instant `deletionTimestamp` appears.** Established TCP sockets, HTTP keep-alive, HTTP/2 multiplexing, HTTP/gRPC connection pools, DNS caches, and external load balancers can keep sending traffic to the old Pod.

For selector-backed Services, inspect EndpointSlices:

~~~bash
kubectl -n orders get endpointslices \
  -l kubernetes.io/service-name=checkout-api -o yaml
kubectl -n orders get pod <POD_NAME> \
  -o jsonpath='{.metadata.deletionTimestamp}{"\n"}'
~~~

Check `endpoints[].conditions.ready`, `serving`, and `terminating` if exposed. Field availability and semantics vary by Kubernetes version and EndpointSlice type; verify on your actual cluster.

### 3.2. When Does the Grace Period Start?

`terminationGracePeriodSeconds` defines the Pod's total shutdown budget, defaulting to **30 seconds** if unset. Once kubelet begins terminating the Pod, the grace clock starts; **`preStop` execution time counts inside that same budget**, not as extra bonus time.

Overview sequence:

~~~text
Pod termination begins
    |
    +-- Grace countdown starts
    |
    +-- preStop hook runs, if configured
    |
    +-- kubelet sends SIGTERM to container PID 1
    |
    +-- Java/Spring begins graceful shutdown
    |
    +-- process exits before deadline?
          | Yes  -> container terminates cleanly
          | No   -> SIGKILL / forced termination
~~~

If `preStop` is still running when grace expires, kubelet may grant a tiny runtime-specific extension, yet **never design around that extension**. Leave a clear buffer in your configured grace period.

### 3.3. `preStop` Is Not SIGTERM

`preStop` is a lifecycle hook executed by kubelet **before sending SIGTERM** during normal termination. It can run a command inside the container or send an HTTP request to the container per spec.

Example short delay:

~~~yaml
lifecycle:
  preStop:
    exec:
      command: ["/bin/sh", "-c", "sleep 8"]
~~~

This technique buys time for routing updates to propagate, though it is **not mandatory for every service**:

- The hook runs while the grace countdown is already ticking.
- During `sleep`, the app **has not yet received SIGTERM** from kubelet under normal flow and can still accept requests; verify proxy behavior.
- The image must include a shell and `sleep`; distroless images typically lack `/bin/sh`.
- If the hook hangs, it burns the time needed for Java shutdown.
- Hooks are not guaranteed to run on node crashes, SIGKILL, or forced deletion.
- Hooks do not replace the server refusing new requests after receiving SIGTERM.

If `preStop` calls an endpoint to put the app into draining mode, make that endpoint idempotent, access-controlled, and unreachable from outside callers so nobody externally triggers shutdown. `httpGet` hooks issue GET requests by definition, so weigh HTTP semantics and attack surface carefully before exposing privileged endpoints.

## 4. SIGTERM, SIGKILL, and PID 1 in Java Containers

### 4.1. SIGTERM Tells the JVM It Is Time to Stop

On Linux, `SIGTERM` requests clean process termination. The JVM normally runs registered shutdown hooks and framework lifecycle shutdown upon receiving SIGTERM.

`SIGKILL` is different: the kernel kills the process immediately, bypassing JVM shutdown hooks. If the app fails to exit before the grace deadline, kubelet/container runtime sends SIGKILL.

Do not treat `SIGTERM` as a guarantee that requests finish; the JVM can only execute whatever shutdown logic the code and framework support within the remaining grace budget.

### 4.2. Why Does PID 1 Matter?

Container entrypoints can be defined in multiple ways.

**Recommended: exec-form ENTRYPOINT so Java is the main process**

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/checkout-api.jar /app/app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Here, the JVM usually runs as PID 1 in the container's PID namespace and receives runtime signals directly.

**Be cautious with shell-form ENTRYPOINT:**

~~~dockerfile
FROM eclipse-temurin:21-jre
COPY target/checkout-api.jar /app/app.jar
ENTRYPOINT java -jar /app/app.jar
~~~

Shell form spawns an intermediate shell; if that PID 1 shell fails to forward SIGTERM, Java never receives the shutdown signal as expected. When using a startup script, run:

~~~sh
#!/bin/sh
set -eu
exec java -jar /app/app.jar
~~~

`exec` replaces the shell process with Java so signals reach the JVM directly. If a container must manage multiple processes, use proper signal forwarding and zombie reaping (such as a minimal init process); never launch ad-hoc background daemons expecting them to receive SIGTERM automatically.

### 4.3. Java Shutdown Hooks

Shutdown hooks suit lightweight actions such as logging, flagging shutdown, or closing app-owned resources:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    System.out.println("SIGTERM/shutdown: cleanup requested");
    // Signal stop intake, close self-owned resources.
    // Avoid unbounded waits or network calls without timeouts.
}, "application-shutdown-hook"));
~~~

Keep in mind:

- Hooks run on normal JVM shutdown paths, not exclusively SIGTERM.
- Hooks do not run on `SIGKILL`, power loss, container `OOMKilled`, or sudden runtime crashes.
- Execution order across multiple shutdown hooks must not be relied upon for business orchestration; ordered dependencies belong in managed lifecycles.
- Hooks can be cut off mid-execution if kubelet's grace period expires.
- Spring Boot already manages lifecycle shutdown; avoid adding competing hooks that close the same connection pools prematurely.

**Best practice:** rely on standard framework lifecycle management for HTTP servers, executors, and bean resources. Add custom hooks only for resources outside framework control, and bound their execution time.

## 5. Spring Boot Graceful Shutdown

### 5.1. Web Application Configuration

For Spring Boot versions supporting graceful shutdown with a compatible embedded web server:

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 40s

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Key points:

- `server.shutdown: graceful` instructs the web server to stop accepting new requests while allowing active ones to finish per server capability.
- `spring.lifecycle.timeout-per-shutdown-phase` bounds **each shutdown lifecycle phase**; it does not mean total process shutdown is guaranteed to stay within 40 seconds.
- `management.endpoint.health.probes.enabled` enables Kubernetes probe endpoints when Actuator is present and configured.
- Embedded Tomcat, Jetty, Reactor Netty, and Undertow differ in exact graceful shutdown behavior; verify your server implementation on your target version.
- If management endpoints run on a separate port, passing probes on the management port **does not prove the main application port is still serving**. When feasible, probe the same listener handling real traffic.

This configuration applies to Spring Boot web apps using Spring Web or WebFlux with Spring Boot Actuator. It does not automatically apply to plain Java, Quarkus, Micronaut, or custom Netty servers.

### 5.2. Readiness and Liveness Have Distinct Goals

- **Readiness probe:** Can this Pod accept new requests? When it fails, the Pod is typically removed from the Service's ready endpoints.
- **Liveness probe:** Can the process still recover only via restart? Overly sensitive liveness checks can trigger restarts under load.
- **Startup probe:** Has the app finished initializing? Protects slow-booting apps from premature liveness kills.

Common Spring Boot Actuator probe endpoints:

~~~text
/actuator/health/liveness
/actuator/health/readiness
~~~

Readiness should reflect true serving readiness rather than turning Ready while pools initialize or essential caches load. Meanwhile, avoid putting transient external dependencies into liveness: a brief database slowdown should trigger traffic reduction or degraded mode, not fleet-wide JVM restarts.

Spring Boot exposes `ApplicationAvailability` with states such as `ReadinessState.ACCEPTING_TRAFFIC` and `ReadinessState.REFUSING_TRAFFIC`. Exact startup/shutdown readiness transitions depend on framework version and application lifecycle. **Never assume readiness flips and endpoint removal takes effect atomically** when SIGTERM arrives.

### 5.3. What Graceful Shutdown Actually Does to Requests

With a supported embedded server:

1. When the Spring context begins closing, the web server enters graceful stop.
2. The server refuses/stops accepting new requests per its implementation.
3. Requests already accepted are allowed to finish within the phase timeout.
4. Once drained or upon phase timeout, the framework closes remaining lifecycle beans.
5. The JVM exits once no non-daemon work keeps it alive and shutdown hooks finish.

**Key distinction:** Spring Boot stops accepting new requests, yet gateways, service meshes, or HTTP keep-alive clients may still hold open sockets to the Pod. Combine endpoint draining, safe client retries, and bounded in-flight execution.

### 5.4. Using `@PreDestroy` Properly

Example Spring bean closing an owned external client:

~~~java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public class ResourceCleanup {
    private final ExternalClient client;

    public ResourceCleanup(ExternalClient client) {
        this.client = client;
    }

    @PreDestroy
    public void close() {
        client.close();  // Bounded timeout inside implementation
    }
}
~~~

`ExternalClient` is an illustrative interface/class; substitute your real client. Never call `Thread.sleep(60000)` inside `@PreDestroy` to "wait for requests" when the framework already manages graceful server shutdown. Understand bean ownership and close order, especially while active requests might still use that resource.

If `client.close()` could hang indefinitely during network failures, enforce a timeout and forced-close fallback. Kubelet will not wait for hung bean cleanup once the grace deadline expires.

## 6. Separating New Requests from In-Flight Work

Design two distinct behaviors:

- **Stop admission:** servers/routers stop accepting new requests or messages into a terminating Pod.
- **Drain in-flight:** already-started requests/transactions get a bounded window to complete, respond, commit state, or hand off cleanly.

### 6.1. Synchronous HTTP Requests

Short requests finish in tens of milliseconds, while uploads or slow downstream calls can take tens of seconds.

Illustrative test endpoint:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SlowEndpoint {
    @GetMapping("/work")
    public ResponseEntity<String> work(
        @RequestParam(defaultValue = "1500") long ms
    ) throws InterruptedException {
        long boundedMs = Math.max(0, Math.min(ms, 20000));
        Thread.sleep(boundedMs); // Simulates in-flight request only
        return ResponseEntity.ok("finished after " + boundedMs + "ms");
    }
}
~~~

This snippet is strictly for Spring MVC labs; **do not use blocking sleeps inside production handlers** without clear reason, and never inside reactive/event-loop servers.

Requests accepted before server shutdown starts should finish if budget permits. Still, never promise 100% completion: sockets drop, clients time out, or backends crash.

### 6.2. HTTP Keep-Alive and HTTP/2

A TCP connection can serve many HTTP requests over keep-alive. HTTP/2 multiplexes multiple streams over one connection. Completing one request does not close the socket; clients or proxies may send follow-up requests on the same connection.

Mitigations:

- Graceful server protocol handlers should stop accepting new requests/streams.
- Gateways/ingresses/service meshes must remove terminating backends and drain pools.
- Clients should perform safe retries on closed-connection errors without retrying endlessly.
- Tune keep-alive/max connection age and idle timeouts to align with rollouts.
- For HTTP/2, ensure protocol-level `GOAWAY` / new-stream refusal is supported by your server/library.

**Readiness False does not sever existing connections.** Network dataplanes often treat established connections (via conntrack or client pools) differently from new endpoint selection.

### 6.3. WebSockets and Server-Sent Events (SSE)

WebSockets and SSE streams can stay open for minutes or hours—far longer than a Pod grace period. Setting `terminationGracePeriodSeconds` to hours to wait them out is impractical.

Proper design:

1. When draining, stop accepting new sessions/streams.
2. Proactively notify clients of impending disconnect (e.g., WebSocket close frame `1001 Going Away` when possible; SSE shutdown event).
3. Checkpoint or persist required session state in shared storage.
4. Clients reconnect automatically to another Pod using a resume token or `Last-Event-ID` where supported.
5. Cap connection-close wait times rather than keeping the JVM alive indefinitely.

Stateful designs storing session state solely in Pod RAM without handoff/recovery cannot achieve seamless failover simply by extending grace periods.

### 6.4. gRPC

For a gRPC Java server, graceful shutdown typically follows:

~~~java
import io.grpc.Server;
import java.util.concurrent.TimeUnit;

public void stopGrpcServer(Server server) throws InterruptedException {
    server.shutdown(); // Stops accepting new RPCs gracefully
    if (!server.awaitTermination(25, TimeUnit.SECONDS)) {
        server.shutdownNow(); // Terminates remaining RPCs after deadline
        server.awaitTermination(5, TimeUnit.SECONDS);
    }
}
~~~

This illustrates an externally managed **gRPC Java server**. Do not wire this into a lifecycle hook without coordinating with framework and Kubernetes shutdown budgets. Account for RPC deadlines/cancellations, long-lived streams, `GOAWAY` behavior, and client retries.

For long-lived gRPC streams, do not assume every stream finishes in tens of seconds; design stream reconnection and idempotent resumption.

## 7. Async Work, Background Jobs, and Message Consumers

### 7.1. HTTP 202 Does Not Mean the Job Finished

Suppose `POST /export` immediately returns HTTP 202 and submits work to a local `ExecutorService`. When the Pod gets SIGTERM:

- The HTTP request already returned, so web-server graceful shutdown may not wait for the background job.
- If the executor is killed abruptly, in-progress jobs vanish even though the client received 202.
- If job state lived only in RAM, an unexpected Pod crash loses the work.

Safer design:

- Persist job requests to a durable queue or database **before** returning 202 when durability is required.
- Have workers pull from the queue with idempotent job IDs and timeouts.
- On shutdown, stop taking new jobs and finish or roll back active jobs within budget.
- Ensure incomplete jobs can be picked up by another Pod.
- Never store sole job state in `emptyDir` if losing it causes business data loss.

### 7.2. `ExecutorService` Shutdown

Pattern for an app-owned executor:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class WorkerDrain {
    public static boolean finishWithin(
        ExecutorService executor,
        long timeoutSeconds
    ) throws InterruptedException {
        executor.shutdown(); // Stops accepting new tasks
        if (executor.awaitTermination(timeoutSeconds, TimeUnit.SECONDS)) {
            return true;
        }
        executor.shutdownNow(); // Attempts to interrupt active tasks
        return false;
    }
}
~~~

Understand that:

- `shutdown()` neither cancels running tasks nor guarantees they finish before the deadline.
- `shutdownNow()` sends interrupts; code that ignores interruption may still keep running.
- `awaitTermination` blocks, so its timeout must fit inside the grace budget.
- Long-running tasks need checkpoints, leases, or idempotency to resume after crashes.
- In Spring, let framework beans/lifecycles manage executors instead of manually shutting down framework-owned pools twice.

An unmanaged `ExecutorService` left open keeps non-daemon threads alive, preventing the JVM from exiting after the web server stops—a frequent cause of Pods hitting SIGKILL at the end of the grace period.

### 7.3. Kafka Consumers and Offset Commits

Clean Kafka consumer shutdown differs from HTTP draining:

1. Mark the consumer to stop fetching new batches.
2. Break out of the `poll` loop safely, e.g., via `KafkaConsumer.wakeup()` from another thread.
3. Finish or record state for records currently being processed.
4. Commit offsets/acks after processing succeeds per chosen delivery semantics.
5. Close the consumer cleanly so consumer group rebalancing proceeds smoothly.

Pseudocode:

~~~text
shutdown_requested = true
consumer.wakeup()

poll_loop:
    try:
        while not shutdown_requested:
            records = consumer.poll(...)
            process_records_with_idempotency(records)
            commit_according_to_processing_policy()
    catch WakeupException:
        if not shutdown_requested:
            rethrow
    finally:
        finish_or_requeue_inflight_with_timeout()
        consumer.close(bounded_timeout)
~~~

**Never promise exactly-once purely from graceful shutdown.** If a record commits to the DB before offset commit completes, a restart can redeliver it. Build idempotency, deduplication, or transactional semantics matched to Kafka and your datastore.

### 7.4. JMS, RabbitMQ, Scheduled Jobs, and Leader Election

Different workloads follow different shutdown rules:

| Workload type | On shutdown start | What to protect |
|---|---|---|
| RabbitMQ manual ack | Stop accepting new deliveries, finish or requeue | ACK only after side effects succeed; keep duplicate-safe |
| JMS listener | Stop listener container, complete active transactions | Session/transaction rollback and redelivery |
| In-Pod scheduled tasks | Stop new triggers, check running job | Prevent duplicate execution across replicas |
| Kubernetes CronJob | Pod/Job has its own lifecycle, completion/termination policy | Job idempotency, checkpoints, deadlines |
| Leader-elected worker | Release/stop renewing lease, stop new work | Clean leader handoff, fencing if stateful |
| File-processing worker | Flush output and rename atomically when possible | Prevent partial files from appearing as valid output |
| Telemetry exporter | Flush batches and close exporter with timeout | Do not stall shutdown indefinitely for monitoring |

On SIGTERM, "closing all connections immediately" drops ACKs, transactions, and traces. Follow a clear sequence: **stop admission -> finish/mark work -> flush/commit -> close resources -> exit**.

## 8. Calculating the Shutdown Time Budget

### 8.1. A Conservative Budgeting Rule

Let:

- `G`: `terminationGracePeriodSeconds`.
- `P`: expected `preStop` duration.
- `D`: budget for draining active requests/jobs and graceful server shutdown.
- `C`: cleanup/flush/close time needed beyond `D`.
- `M`: margin for scheduling delays, latency spikes, GC pauses, or variance.

A simple design inequality:

~~~text
G >= P + D + C + M
~~~

This is a **conservative budget**, not a hard real-time guarantee. Phases may overlap; in Spring, `timeout-per-shutdown-phase` applies per phase, so multiple `SmartLifecycle` phases can exceed a single phase's timeout. Measure real elapsed timings instead of relying solely on formulas.

Example allocation:

~~~text
preStop / routing buffer:          8 s
graceful web + worker drain:      40 s
cleanup / telemetry flush:         8 s
margin:                           14 s
--------------------------------------
terminationGracePeriodSeconds:    70 s
~~~

Do not copy these numbers blindly across every app. If p99 requests take 2 seconds with no long streams, a smaller budget suffices. For 15-minute export jobs, use checkpoints and redelivery rather than keeping Pods terminating for 15 minutes.

### 8.2. Aligning Timeouts Across Layers

| Timeout / Limit | Purpose | Relationship to shutdown |
|---|---|---|
| `terminationGracePeriodSeconds` | Max time Pod gets before SIGKILL | Final ceiling for normal termination |
| `preStop` duration | Routing buffer / drain preparation | Counts **inside** grace period |
| `spring.lifecycle.timeout-per-shutdown-phase` | Budget per Spring lifecycle phase | Account for multiple phases plus cleanup |
| Ingress/LB connection draining timeout | Lets active connections finish during backend removal | Align with server drain deadline |
| Client request timeout/deadline | Max time client waits for a response | If shorter than server work, client retries while server still runs |
| DB/socket timeouts | Bounds downstream dependency calls | Prevents hung dependencies from blocking shutdown |
| gRPC deadline | Bounds RPC duration | Must support cancellation and safe retries |
| Worker lease/visibility timeout | When another worker can claim an unfinished job | Prevents two workers writing unsafely simultaneously |
| Deployment `progressDeadlineSeconds` | Flags stalled rollouts | Does not directly alter Pod grace period |
| PDB | Regulates voluntary evictions | Does not tune Java shutdown duration |

### 8.3. Measure the Long Tail

If 99% of HTTP requests finish in 500 ms yet 1% take 45 seconds, a 20-second grace period clips the slower requests.

Options include:

1. Increasing grace slightly if workload and rollout impact allow.
2. Converting long requests to async endpoints backed by a durable queue and job-ID polling.
3. Offloading background work to dedicated workers/Jobs.
4. Adding checkpoints/resume for uploads, streams, and batch jobs.
5. Enforcing request deadlines upfront so in-flight work cannot run unbounded.

Avoid inflating grace periods excessively without considering rollout speed, node drains, maintenance windows, and recovery times.

## 9. Sample Deployment Manifest for Spring Boot

The example below assumes a Java/Spring Boot image built with Actuator and the settings from Section 5. **`registry.example.invalid` is only a placeholder**; replace it with a real tested image. Resource and timeout values illustrate how layers align.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: orders
spec:
  replicas: 3
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 70
      containers:
        - name: app
          image: registry.example.invalid/checkout-api:graceful-v1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 384Mi
            limits:
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 8"]
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
  namespace: orders
spec:
  selector:
    app: checkout-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

### 9.1. Why These Settings?

- `replicas: 3` adds redundancy; still insufficient if all three Pods land on one failing node/zone. Consider topology spread or anti-affinity.
- `maxSurge: 1` lets the rollout start one extra Pod when cluster capacity allows.
- `maxUnavailable: 0` instructs the controller to preserve desired availability during Pod replacement.
- `minReadySeconds: 5` counts a Pod Available only after remaining Ready continuously.
- `startupProbe` gives the JVM warm-up room, keeping liveness from interfering mid-boot.
- `readinessProbe` gates new Service traffic; the endpoint must reflect actual serving ability.
- `livenessProbe` avoids transient external dependencies that could restart every replica simultaneously.
- `preStop sleep 8` creates a propagation buffer before SIGTERM, requiring `/bin/sh` and `sleep` in the image.
- `terminationGracePeriodSeconds: 70` budgets time for `preStop`, Spring graceful shutdown, and cleanup.
- Requests/limits must be benchmarked under load; size JVM heap and native headroom within the memory limit to avoid OOMKilled.

**Image note:** for distroless or shell-less JRE images, replace `preStop` with a suitable mechanism such as a secured HTTP hook or an existing binary. Never inject a shell solely for `sleep` if hardening policies prohibit it.

### 9.2. Probes Do Not Replace `server.shutdown`

A Pod may leave EndpointSlice on readiness failure while the JVM still receives requests over open connections or direct Pod IP calls. Conversely, Spring graceful shutdown stops new requests on SIGTERM before proxies finish updating endpoints.

Therefore, **combine both** readiness/endpoint draining and server graceful shutdown. Relying on only one leaves a gap during handoff.

### 9.3. What Happens with `maxUnavailable=0`?

With three replicas and `maxUnavailable: 0`, the Deployment controller keeps three replicas available throughout a rolling update. Yet this is **not an absolute zero-downtime guarantee**:

- Node capacity may be exhausted, leaving new Pods Pending.
- Readiness may turn green before dependencies are warm.
- Clients may hold stale connections to terminating Pods.
- Application or dependency bugs can happen independently of rollouts.
- For requests with side effects, non-idempotent retries can corrupt business state even with all replicas available.

For node maintenance via the Eviction API, **PodDisruptionBudget (PDB)** plays a distinct role. Deployment rollouts are not governed directly by PDB eviction limits; do not confuse PDB with rolling update `maxUnavailable`.

## 10. Readiness, Termination, and Multi-Layer Routing

### 10.1. Service Is Not the Only Router

A real request path may look like:

~~~mermaid
flowchart LR
    U["Client"] --> L["External Load Balancer"]
    L --> I["Ingress / Gateway"]
    I --> M["Service mesh proxy<br/>if present"]
    M --> S["Service / Endpoints"]
    S --> P["Java Pod"]
    P --> D["DB / queue / dependencies"]
~~~

Each hop may maintain connection pools, endpoint caches, and distinct drain rules. Some architectures have ingresses/gateways watch EndpointSlices directly; others route through kube-proxy or Service VIPs. Never apply a single assumption about connection draining across every stack.

### 10.2. Readiness False Does Not Cancel Active Requests

Once marked unready, a Pod generally stops receiving new connections once routing tables converge. However:

- Requests already inside the process still must complete or fail cleanly.
- Existing TCP sockets do not close automatically.
- HTTP keep-alive and HTTP/2 multiplexing can keep sending traffic over open sockets.
- Service meshes may enforce independent drain timers.
- External or direct-Pod callers may cache discovery entries longer.

Explicitly define when the app **stops admitting new work** and when it **closes old sockets** rather than expecting "red readiness" to solve everything.

### 10.3. Common 502/503 Failure Window

~~~text
t0  Pod deletion requested.
t1  EndpointSlice marks endpoint terminating/ready=false.
t2  An ingress/proxy still holds an open connection to the Pod.
t3  preStop finishes; kubelet sends SIGTERM.
t4  Spring Boot stops accepting new requests.
t5  Proxy reuses the open connection for a new request.
t6  Proxy hits connection close/refusal or timeout.
t7  Client sees 502/503 if proxy does not safely retry.
~~~

Shrink this failure window via coordinated server/grace settings, readiness, proxy drain timers, bounded retries, and connection reuse tuning. Never assume a fixed `sleep` solves all cases, as sync delays and proxy behaviors vary by platform.

### 10.4. Retries Are Safe Only When Business Semantics Allow

For normal `GET` requests, retries are usually safe if read semantics hold. For `POST /payments`, the server may have committed a transaction right before the socket closed during shutdown.

Safe patterns include:

- Client-generated idempotency keys persisted atomically by the server.
- Unique database constraints/transactions preventing duplicate writes.
- Outbox/inbox patterns for messages and external side effects.
- Client retries with exponential backoff, jitter, and finite deadlines.
- Correlation/trace IDs logged end-to-end to trace original requests and retries.
- Status-query protocols letting clients check whether an ambiguous request committed.

**Graceful shutdown reduces dropped connections; it never replaces transactional correctness.**

## 11. Closing Resources in the Right Order in Java

A logical shutdown order:

~~~text
1. Receive shutdown signal / start draining
2. Stop new request, stream, poll, or scheduled intake
3. Wait for in-flight requests/jobs with a deadline
4. Commit/ack/hand off active work per policy
5. Flush telemetry, outputs, and buffers with timeouts
6. Close DB/HTTP clients, message consumers, thread pools
7. Close application context and exit
~~~

This is a business ordering guide, not the literal order of every Spring bean lifecycle phase. Spring Boot runs multiple shutdown phases with dependency ordering and `SmartLifecycle` stages. Verify exact behavior via logs and realistic load tests.

### 11.1. Database Connection Pools

With HikariCP or similar pools:

- Do not close the pool inside `preStop` while HTTP requests may still hit the Pod.
- Do not close the pool before active requests/jobs finish their transactions.
- Configure connect/read/query timeouts so failing dependencies cannot hang forever.
- When shutdown hits its deadline, rely on DB/driver rollback semantics for incomplete transactions.
- Never extend grace indefinitely just to wait on a dead socket.

### 11.2. Outbound HTTP Clients and Downstream Dependencies

A Java API may accept fast inbound requests while calling slow downstream services. During shutdown:

- Stop admitting new inbound requests.
- Let in-flight outbound calls complete within the shared deadline.
- Closing outbound HTTP pools prematurely breaks active inbound requests.
- If a downstream hangs longer than remaining grace, enforce deadlines, circuit breakers, and fallback recovery.
- Log the shutdown cause and correlation IDs rather than only "shutdown completed".

Multi-tier service chains rolling simultaneously can hit cascading disconnects; test client-server interactions end-to-end rather than a single JVM in isolation.

### 11.3. Telemetry and Logging

Logs, traces, and metrics typically batch asynchronously. On shutdown:

- Flush with bounded timeouts.
- Prevent exporters from blocking forever when observability backends are down.
- Confirm centralized logging captures shutdown start/finish markers.
- If the log collector DaemonSet restarts concurrently, expect potential telemetry gaps.
- Never treat missing "shutdown completed" logs as proof SIGTERM wasn't sent; log buffers may have been lost.

## 12. Distinguishing Graceful Termination from Error Restarts

### 12.1. Normal SIGTERM

During controlled rolling updates or planned evictions, expect:

- Pod transitions to `Terminating`.
- `deletionTimestamp` is populated.
- EndpointSlice marks the endpoint terminating.
- Java logs show application context shutdown.
- Process exits cleanly before the deadline.
- Replacement Pod starts, passes Ready, and serves traffic.

### 12.2. OOMKilled, CrashLoopBackOff, and Liveness Restarts

When a container is OOMKilled:

- Kernel/cgroup forcibly kills the process.
- Shutdown hooks never run.
- `kubectl describe pod` shows `Last State: Terminated` with `Reason: OOMKilled`.
- Inspect JVM heap, direct buffers, thread stacks, metaspace, native memory, and memory limits.
- Graceful shutdown cannot fix memory leaks or bad sizing.

When a liveness probe fails repeatedly:

- Kubelet restarts the container per policy.
- The container receives grace time per Kubernetes lifecycle/probe settings.
- Liveness restarts create churn and outages if wired to external dependencies.
- Fix the root cause instead of raising thresholds to mask failures.

### 12.3. Node Outage

On node power loss or network partition, the JVM receives no SIGTERM from kubelet. Pods may transition to NotReady/Unknown once the control plane detects node loss, though processes on a partitioned node can keep running.

For stateless workers, controllers schedule replacements when allowed. For databases or leader-elected workloads, use fencing/leases/ownership locks to prevent split-brain dual writers. **Never use force deletion to "ensure shutdown hooks run"**; force deletion provides no such guarantee.

## 13. Observing and Troubleshooting Pods That Fail to Terminate Cleanly

### 13.1. Essential Kubernetes Commands

~~~bash
kubectl -n orders get deployments checkout-api
kubectl -n orders get pods -l app=checkout-api -o wide
kubectl -n orders describe pod <POD_NAME>
kubectl -n orders get pod <POD_NAME> -o yaml
kubectl -n orders get events --sort-by=.lastTimestamp
kubectl -n orders get endpointslices \
  -l kubernetes.io/service-name=checkout-api -o yaml
~~~

Key signals:

| Signal | Interpretation |
|---|---|
| `metadata.deletionTimestamp` | Pod deletion/termination was requested |
| `metadata.deletionGracePeriodSeconds` | Effective grace period applied to deletion, if present |
| `spec.terminationGracePeriodSeconds` | Configured grace period in the Pod spec |
| `status.containerStatuses[].lastState` | Prior container termination reason and exit code, if available |
| `conditions.Ready` | Current Pod readiness reported by Kubernetes |
| EndpointSlice `ready/serving/terminating` | Indicates whether Service routing reflects terminating status |
| Deployment `availableReplicas` | Controller-reported available Pods, not request success rate |
| Events | FailedScheduling, probe failures, termination, or runtime errors |
| App logs | SIGTERM/lifecycle markers, in-flight counts, timeouts, cleanup |

Once a Pod is deleted, its logs may vanish from the API. Do not rely on running `kubectl logs` post-deletion; ship logs to centralized storage.

### 13.2. Checking PID 1

If the container is still running and you have permission:

~~~bash
kubectl -n orders exec <POD_NAME> -c app -- ps -o pid,ppid,args
~~~

Minimal/distroless images may lack `ps` or a shell. Never alter production images just to bundle tools; use an approved ephemeral debug container or verify the Dockerfile/build and startup logs.

With an exec-form Java ENTRYPOINT, expect Java as PID 1; a shell PID 1 failing to forward signals is an immediate red flag.

### 13.3. Isolating Shutdown Timeout Causes

| Symptom | Likely Cause | Investigation Path |
|---|---|---|
| Pod vanishes right at grace expiry | Long `preStop`, hung lifecycle phase, non-exiting threads | Timeline logs, `preStop` duration, Spring shutdown phases |
| No SIGTERM log | Java never received signal, no hook, lost logs | PID 1, entrypoint, node state, runtime, log exporter |
| 502/503 spikes during rollout | Routing lag or connection reuse to terminating Pod | EndpointSlice, ingress/mesh drain, keep-alive, retries |
| In-flight requests severed | Too short grace, non-graceful server, client timeout | Compare p99 duration, server timeouts, grace, termination logs |
| Background jobs lost on Pod exit | HTTP drained but local executor lacked durability | Queues/checkpoints/idempotency, executor lifecycle |
| Kafka duplicates after restart | Processed record before offset commit | Idempotency, commit policy, rebalance/session timeouts |
| Unusually long `Terminating` | Finalizers, unresponsive kubelet/node, volume unmount | Pod metadata, node conditions, volumes, controllers |
| SIGKILL/OOMKilled seen | Exceeded grace or memory pressure | Exit reason, memory, `preStop`, resource limits |
| Spring never exits JVM | Non-daemon threads, custom executors, hung hooks | Thread dump pre-termination, executor shutdown |
| Readiness OK while backend broken | Probe checks too little functionality | Readiness semantics and SLIs; decouple liveness |

### 13.4. Do Not Interpret Exit Codes 143/137 Simplistically

Exit code `143` commonly matches `128+15` (SIGTERM) on Linux, and `137` matches `128+9` (SIGKILL). Still, wrappers, shells, or apps can emit custom codes, so **exit codes alone never prove root cause**.

Always cross-check `Reason`, Events, container logs, Pod deletion timestamps, and rollout history. `137` can stem from OOMKilled or post-grace timeout kill; never jump to conclusions from one number.

## 14. Rolling Update Preparation Runbook for Java Services

### Step 1 — Define SLOs and Request Classes

Catalog:

- Standard HTTP/gRPC requests and p50/p95/p99 durations.
- Uploads, exports, streams, WebSockets, SSE, and long batches.
- Side effects: payments, DB writes, queue publishes, consumer ACKs.
- Client timeouts/deadlines, retries, and idempotency policies.
- Per-request dependencies and cleanup durations.

Any job outliving your grace budget belongs in durable async processing with checkpoints rather than open HTTP requests.

### Step 2 — Verify Java Receives SIGTERM

Check Dockerfile/ENTRYPOINT, PID 1, and lifecycle logs. In lab, trigger Kubernetes termination and verify:

- Does a "shutdown started" log appear?
- Does the Spring web server stop taking new requests?
- Do active requests complete before the deadline?
- Do executors, consumers, connection pools, and telemetry close cleanly?

Never run `kill -9` or `kubectl delete --force` in production to "test shutdown"—those bypass graceful handling entirely.

### Step 3 — Configure Probes and Timeouts

- Add a `startupProbe` if JVM warm-up needs protection.
- Align readiness with traffic-serving ability, separate from liveness.
- Enable `server.shutdown=graceful` with a well-budgeted lifecycle timeout.
- Size `terminationGracePeriodSeconds` for `preStop`, in-flight drain, and cleanup with margin.
- Align ingress/service mesh/client timeouts and connection draining.
- Eliminate unbounded waits in thread pools and shutdown hooks.

### Step 4 — Prepare the Rollout

~~~bash
kubectl -n orders get deployment checkout-api -o yaml
kubectl -n orders get pods -l app=checkout-api -o wide
kubectl -n orders get pdb
kubectl -n orders get endpointslices \
  -l kubernetes.io/service-name=checkout-api
~~~

Verify enough Ready replicas and spare capacity for `maxSurge`; confirm failure-domain spread for HA. Remember PDBs govern voluntary evictions like node drains, not rolling update strategies.

### Step 5 — Monitor During Rollout

When rolling out a new image via an approved pipeline/GitOps flow:

~~~bash
kubectl -n orders rollout status deployment/checkout-api --timeout=300s
kubectl -n orders get pods -l app=checkout-api -w
~~~

Watch dashboards simultaneously for 5xx/connection resets/timeouts, p95/p99 latency, active requests, consumer lag, DB pool usage, and telemetry.

**Never declare success solely from `rollout status`.** Controllers may report full availability while clients still reuse connections to terminating Pods or a business endpoint fails.

### Step 6 — Post-Rollout Verification

- All desired Pods are Ready on the target revision image.
- No old Pods remain stuck terminating.
- EndpointSlice lists only expected healthy backends.
- Graceful shutdown logs appear with expected drain durations.
- No abnormal spikes in 5xx, timeouts, or duplicate business operations.
- No orphaned messages/jobs missing redelivery.
- Rollback readiness verified, including database schema compatibility.

## 15. Hands-On Lab: Verifying a Java Pod Under In-Flight Load

This lab requires a **test namespace** and a student-built Spring Boot image; never touch production workloads. `registry.example.invalid/...` is a placeholder. `cluster-admin` privileges are not needed.

### 15.1. Prepare the Lab Application

Create a Spring Boot project matching your JDK with:

- Spring Web (MVC) for the `/work` endpoint.
- Spring Boot Actuator for `/actuator/health/liveness` and `/actuator/health/readiness`.

Use the `SlowEndpoint` controller from Section 6.1 and configure `application.yaml`:

~~~yaml
server:
  port: 8080
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

Add a lifecycle logger for timeline correlation:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.ContextClosedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class ShutdownLogger {
    private static final Logger log =
        LoggerFactory.getLogger(ShutdownLogger.class);

    @EventListener(ContextClosedEvent.class)
    public void onContextClosing() {
        log.info("JAVA_SHUTDOWN_START context closing");
    }
}
~~~

This event marks when the Spring context starts closing—**not proof that all requests finished draining**. Correlate request start/end logs, metrics, and container exit timestamps.

Example Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/grace-demo.jar /app/app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The JAR name is illustrative. Build from your real project, verify the filename, and pin/protect image versions per workflow. Push to a registry accessible by your lab cluster rather than referencing untested images.

### 15.2. Create the Lab Deployment and Service

Save as `lab-java-grace.yaml` after substituting a real `image`:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-java-grace
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: grace-demo
  namespace: lab-java-grace
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: grace-demo
  template:
    metadata:
      labels:
        app: grace-demo
    spec:
      terminationGracePeriodSeconds: 50
      containers:
        - name: app
          image: registry.example.invalid/grace-demo:lab
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
---
apiVersion: v1
kind: Service
metadata:
  name: grace-demo
  namespace: lab-java-grace
spec:
  selector:
    app: grace-demo
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

**Before applying:** confirm the image contains a shell for `preStop`, exposes Actuator endpoints, and does not isolate management onto a separate port. If there is no shell, remove `preStop` and adjust budgets or use a test image with an appropriate binary.

~~~bash
kubectl apply -f lab-java-grace.yaml
kubectl -n lab-java-grace rollout status deployment/grace-demo --timeout=180s
kubectl -n lab-java-grace get pods -l app=grace-demo -o wide
kubectl -n lab-java-grace get service grace-demo
~~~

Expect two Ready Pods and populated Service endpoints. If Pods stay `Pending` or `ImagePullBackOff`, resolve image or capacity issues before testing shutdown.

### 15.3. Generate In-Flight Requests

Run an authorized client Pod in the lab namespace, such as an approved curl test Pod:

~~~bash
kubectl -n lab-java-grace run client \
  --image=curlimages/curl:8.10.1 \
  --restart=Never \
  --command -- sh -c \
  'while true; do curl -sS --max-time 25 -o /dev/null -w "%{http_code} %{time_total}\n" "http://grace-demo/work?ms=10000"; sleep 1; done'
~~~

This quoting targets Bash/sh; PowerShell or CMD require adjusted quoting. The image tag is an example—check registry policy and availability. Stop the client when finished so requests do not run indefinitely.

Inspect output:

~~~bash
kubectl -n lab-java-grace logs pod/client --tail=30
kubectl -n lab-java-grace get pods -o wide
~~~

Since each sample request takes ~10 seconds, requests will reliably be in flight during Pod replacement. For steadier measurements, run requests tagged with correlation IDs and timestamps from a lightweight approved load generator **within the lab namespace only**. High load is unnecessary.

### 15.4. Trigger a Rollout Restart

While the client is sending requests:

~~~bash
kubectl -n lab-java-grace rollout restart deployment/grace-demo
kubectl -n lab-java-grace rollout status deployment/grace-demo --timeout=180s
kubectl -n lab-java-grace get pods -l app=grace-demo -w
~~~

Observe:

- New Pods start and turn Ready before old Pods scale down per strategy.
- Old Pods enter `Terminating`; `preStop` runs.
- Java starts shutting down on SIGTERM; the framework drains accepted requests.
- Client ratio of HTTP 200 vs. timeouts/connection errors.
- Appearance of `JAVA_SHUTDOWN_START` logs and process exit timing.

Once a Pod is deleted, its logs may become inaccessible via `kubectl logs`. Use centralized lab logging or stream logs prior to deletion. `kubectl logs --previous` helps view prior containers in an existing Pod, **not deleted Pods**.

### 15.5. Watch EndpointSlice During Termination

In another terminal:

~~~bash
kubectl -n lab-java-grace get endpointslices \
  -l kubernetes.io/service-name=grace-demo -o yaml
~~~

Look for `conditions.terminating`, `ready`, and `serving` during the transition. Because termination windows can be brief, missing a terminating entry in a single snapshot **does not mean Kubernetes skipped updating state**.

Note: sending requests from a client Pod through the Service tests real routing; `kubectl port-forward` targets one Pod and skips load balancing across endpoints, so never rely solely on port-forward to prove rollout safety.

### 15.6. Controlled Lab Comparisons

To see why graceful configuration matters, **in an isolated lab environment**, vary one variable at a time:

- Lower `terminationGracePeriodSeconds` far below the 10-second request duration.
- Disable `server.shutdown=graceful` in a test build.
- Remove the `preStop` delay and watch the routing handoff window.
- Switch requests to long streams and implement reconnect handling.

Never run disruptive comparison tests in production. Hold load, replica count, client timeouts, and proxy versions constant across runs so multiple changing variables do not muddy conclusions.

**Expected outcome:** well-tuned configuration slashes mid-flight request drops during Pod replacement; still, never promise "zero errors" anywhere without validating client, proxy, and dependency behavior end-to-end.

### 15.7. Cleanup

Stop the lab client and delete the namespace once confirmed it was created solely for this exercise:

~~~bash
kubectl -n lab-java-grace delete pod client --ignore-not-found
kubectl delete namespace lab-java-grace
~~~

Never delete a namespace shared with others or holding retained data.

## 16. Deep-Dive Scenarios

### Scenario A — Server Already Shut Down While Ingress Still Sends Traffic

**Symptom:** app logs shutdown start at 10:00:00, followed by a 2-3 second spike of Ingress `502` errors while the Pod already has a `deletionTimestamp`.

**Analysis:** endpoint propagation lag or proxy connection reuse. Inspect EndpointSlices, ingress/mesh drain timers, keep-alive/HTTP2 settings, and request IDs. A `preStop` buffer can help, though it does not replace client retries or router tuning.

### Scenario B — JVM Receives SIGTERM Yet Pod Still Hits SIGKILL

**Symptom:** logs show `JAVA_SHUTDOWN_START`, then the Pod stalls near the grace limit before being forcibly killed.

**Analysis:** a hung shutdown phase or hook, non-daemon executor threads refusing to stop, un-timed DB client closes, or multiple Spring phases exceeding budget. Measure timelines, capture a thread dump if possible, and verify timeouts on every resource.

### Scenario C — JVM Never Sees SIGTERM

**Symptom:** Pod terminates normally yet logs show no shutdown hook output; process is killed at grace expiry.

**Analysis:** inspect ENTRYPOINT/PID 1 shell, node/kubelet state, and log collection. If a shell fails to forward signals, switch to exec-form or `exec java ...`. Never rely solely on one missing log line to conclude what happened.

### Scenario D — Payment POST Retried Twice

**Symptom:** a request commits a database transaction right before its socket drops during Pod shutdown; the client retries and creates a second transaction.

**Analysis:** graceful shutdown alone cannot ensure exactly-once semantics. Implement idempotency keys, DB transactions/unique constraints, and status lookup APIs when clients miss responses.

### Scenario E — Kafka Consumer Rebalances During Drain

**Symptom:** Pod gets SIGTERM, closes its consumer, and in-flight messages get reassigned to another Pod.

**Analysis:** stop polling on shutdown, bound completion/commits, enforce idempotency on business writes, and align consumer group rebalance/session timeouts. Never try to keep a Pod alive indefinitely to finish an unbounded backlog.

### Scenario F — WebSockets Drop on Every Deploy

**Symptom:** users reconnect en masse even while other Pods are Ready.

**Analysis:** connections outlive grace periods; implement protocol close/reconnect handshakes, externalize session state, and use resume tokens. Raising grace to hours is unsustainable operationally.

### Scenario G — Readiness Fails Due to Database Overload

**Symptom:** all Pods turn NotReady when the DB slows down, leaving the Service with zero Ready endpoints.

**Analysis:** design readiness around real availability goals, keeping Pods serving in degraded mode when viable. Never tie liveness to transient DB health and restart all JVMs.

### Scenario H — `rollout status` Succeeds Yet SLIs Show Rising Errors

**Symptom:** Deployment reports full Available replicas while client p99 and 503s spike.

**Analysis:** rollouts are only one layer. Check ingress/gateway draining, readiness, client pools, new app regressions, dependency latency, and user-facing metrics to find the real cause.

### Scenario I — Pod Dies From Node Power Loss

**Symptom:** no TERM/preStop logs, node turns NotReady, and the old Pod stops serving.

**Analysis:** zero opportunity for graceful shutdown. Rely on HA replicas, failure-domain spread, durable queues, transactional semantics, and crash recovery—not longer grace periods.

## 17. Common Anti-Patterns

| Mistake | Why it causes harm | Replace with |
|---|---|---|
| `ENTRYPOINT java -jar ...` via shell without signal forwarding | JVM may never receive SIGTERM | Exec-form ENTRYPOINT or shell script using `exec` |
| Only raising `terminationGracePeriodSeconds` | Does not fix server/job drain logic or proxy draining | Graceful shutdown, stop admission, measured in-flight drain, deadlines |
| `preStop sleep 60` when grace is also 60s | Leaves zero budget for Java shutdown | Split budget clearly with a sensible buffer |
| Relying solely on readiness false | Existing connections can still send requests | Server/proxy drain, retries, deadlines |
| Relying solely on Spring graceful HTTP server | Background tasks and consumers follow separate lifecycles | Stop intake, commit/checkpoint, executor shutdown |
| Closing Hikari pool immediately on SIGTERM | Active requests lose DB connections mid-flight | Drain dependent work via lifecycle before closing pool |
| Shutdown hooks making un-timed network calls | JVM can hang until SIGKILL | Bounded timeouts, fallbacks, best-effort telemetry |
| Force-deleting Pods to finish rollouts | Bypasses graceful shutdown, risks stateful data | Diagnose slow termination using runbooks and budgets |
| Retrying non-idempotent `POST` blindly | Can create duplicate business side effects | Idempotency keys and transactions |
| Checking every dependency in liveness | Dependency blips restart all replicas | Readiness/degraded modes and process-internal liveness |
| Equating `Running` with serving traffic | Pod may be NotReady or terminating | Ready/EndpointSlice/SLIs |
| Diagnosing solely from exit code 143/137 | Insufficient to separate root causes | Reason, logs, Events, node state, timelines |
| Running stateless-less background jobs solely in Pod RAM | Jobs vanish on Pod restarts | Durable queues, checkpoints, redelivery |

## 18. Production Readiness Checklist

### A. JVM and Application Lifecycle

- [ ] JVM receives SIGTERM directly or via proper init/signal forwarding.
- [ ] Framework graceful shutdown enabled and tested with the actual embedded server.
- [ ] New request admission stops cleanly during termination.
- [ ] In-flight requests measured and bounded by deadlines.
- [ ] Async tasks, executors, schedulers, and message consumers shut down within bounded windows.
- [ ] DB pools and outbound clients close only after dependent work drains.
- [ ] Log/trace/metric flushes use bounded timeouts and cannot hang shutdown.
- [ ] Critical side effects enforce idempotency and proper transaction semantics.

### B. Kubernetes Workload

- [ ] `readinessProbe` accurately reflects serving readiness; does not turn Ready prematurely.
- [ ] `startupProbe` protects JVM warm-up where needed.
- [ ] `livenessProbe` avoids restart loops on transient dependency issues.
- [ ] `preStop` is used only with clear rationale, verified binaries, and measured duration.
- [ ] `terminationGracePeriodSeconds` covers the full budget plus margin.
- [ ] Deployment rollout strategy, capacity headroom, and failure-domain spread are appropriate.
- [ ] PDB protects voluntary evictions where applicable without being confused with rollout controls.
- [ ] Logs before and after Pod termination are captured by centralized observability.

### C. Networking and Clients

- [ ] Routing updates tested via EndpointSlice and Ingress/service mesh.
- [ ] Client keep-alive, HTTP/2/gRPC streams, and connection pooling accounted for.
- [ ] WebSocket/SSE clients handle close frames and reconnect/resume cleanly.
- [ ] Client timeouts, backoff retries, and idempotency aligned end-to-end.
- [ ] No unrecoverable session or job state stored solely in Pod RAM.
- [ ] Error/timeout/latency SLIs and transaction reconciliation tooling in place.

### D. Testing and Operations

- [ ] Rollout restart tested in lab under active in-flight load.
- [ ] Graceful vs. non-graceful shutdown compared in an isolated environment.
- [ ] Full timeline measured: `preStop` -> SIGTERM -> shutdown -> process exit.
- [ ] `Terminating` states, EndpointSlices, and client errors monitored during tests.
- [ ] Node failure/abrupt termination tested safely via appropriate fault techniques.
- [ ] Runbooks exist for rollbacks and interrupted requests/jobs.

## 19. Key Takeaways

1. **SIGTERM is a stop request, not a completion guarantee.** Java must catch the signal and run proper lifecycle logic; SIGKILL and node outages skip cleanup completely.
2. **`preStop` runs before SIGTERM inside the same grace budget.** Excessive sleeping hurts more than it helps.
3. **Readiness, EndpointSlice, and application graceful shutdown solve different pieces.** Stopping new traffic does not automatically finish old open connections.
4. **Spring Boot supports graceful shutdown**, yet `timeout-per-shutdown-phase` applies per phase; the HTTP server alone does not protect background workers or transaction integrity.
5. **In-flight draining needs deadlines.** HTTP, gRPC, WebSockets, SSE, consumers, and long jobs each require tailored strategies.
6. **Business correctness requires idempotency and durable state.** Responses lost after commit trigger retries; graceful shutdown only lowers the odds.
7. **Deployment strategy and replica counts are only part of HA.** You also need headroom, accurate readiness, failure-domain spread, and SLI monitoring.
8. **Validate under real load**, not just via `kubectl rollout status` or exit codes. Inspect logs, EndpointSlices, in-flight metrics, and user error rates.
9. **No single zero-downtime template fits every app.** Tailor choices to request durations, protocols, proxies, transactions, and failure modes.

Operational mental model: **Pod termination requested -> routing gradually stops new intake -> JVM receives SIGTERM -> application completes or hands off active work -> resources close -> process exits within grace -> SLIs and data integrity verified**. When Kubernetes, Java, and clients are engineered together, rolling updates and node maintenance stay safe without blindly inflating wait timers.
