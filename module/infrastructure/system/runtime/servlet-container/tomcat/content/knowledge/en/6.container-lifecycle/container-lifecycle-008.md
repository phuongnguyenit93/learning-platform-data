# Graceful Shutdown and In-Flight Requests

Graceful shutdown is the process of taking a Tomcat instance out of serving new requests, giving in-flight requests an opportunity to finish within a defined window, and then stopping the application and releasing resources. The goal is to reduce 5xx errors, avoid cutting off transactions mid-flight, and prevent data loss during deployments, maintenance, or instance scale-in.

A successful Tomcat stop command alone is not enough to prove every business request finished. Multiple layers must coordinate: the load balancer or orchestrator stops routing new traffic, Connectors stop accepting new connections, the application completes active requests and background tasks, and the service manager terminates the JVM after an appropriate timeout. If the wait timeout expires, the system must have a policy for handling remaining work.

## 1. Why Is Graceful Shutdown Needed?

An HTTP request can last from a few milliseconds to several minutes. While processing, an application may be:

- Reading or writing data within a database transaction.
- Calling a payment gateway, inventory service, or external system.
- Generating reports, exporting files, or transferring large payloads.
- Waiting for the result of an asynchronous task.
- Streaming responses or holding long-lived connections such as Server-Sent Events and WebSockets.

If the JVM terminates immediately, requests can suffer connection resets, clients cannot tell whether a transaction committed, or partial work completes without returning a response. For non-idempotent operations, client retries can create duplicate transactions.

Graceful shutdown mitigates this risk by creating a traffic drain phase and a completion grace phase. It cannot guarantee every piece of work succeeds: requests may hang, external dependencies may stop responding, or the platform's termination window may be shorter than actual execution time. Applications still need timeouts, transaction boundaries, idempotency, and recovery mechanisms.

## 2. States to Distinguish

During shutdown, an instance can transition through the following logical states:

| State | Meaning | Expected Behavior |
|---|---|---|
| Ready | Instance eligible to receive traffic | Load balancer may send new requests |
| Draining | Instance leaving the serving pool | Stop routing new requests and wait for active requests |
| Quiescing | Connector or application stops accepting new work | Existing work continues per shutdown policy |
| Stopping | Tomcat stops Context, Engine, Connector, and related components | No additional requests accepted; application releases resources |
| Terminated | JVM has exited | Instance no longer serves traffic |

This is an operational model for structuring procedures, not official Lifecycle state names across all Tomcat classes. In practice, health endpoints, load balancer target state, and process state may update at slightly different times.

## 3. Overall Graceful Shutdown Flow

A safe procedure typically includes the following steps:

1. Mark the instance as ineligible for new traffic—for example, readiness returns unready or the target is deregistered from the load balancer.
2. Wait for the platform to propagate state updates and stop sending new requests to the instance. This interval is commonly called the deregistration delay or drain period.
3. Send the stop request to Tomcat via the service manager or configured shutdown mechanism.
4. Tomcat stops accepting new connections/requests per Connector and child component lifecycles; in-flight requests are given time to finish according to container and application capabilities.
5. The application stops background workers, schedulers, consumers, and managed resources.
6. If the allowed timeout expires, the service manager or orchestrator may send a stronger termination signal. Unfinished requests may then be interrupted.
7. Confirm the process exited, the target left the pool, and replacement instances are ready before concluding the rollout.

```mermaid
flowchart TD
    A[Receive maintenance or deploy command] --> B[Mark instance Not Ready]
    B --> C[Load balancer stops sending new traffic]
    C --> D[Wait drain period]
    D --> E[Instruct Tomcat to stop]
    E --> F[Stop accepting new requests]
    F --> G[Wait for in-flight requests to complete]
    G --> H[Stop workers and release resources]
    H --> I{Stopped within timeout?}
    I -->|Yes| J[JVM exits]
    I -->|No| K[Timeout expired: apply termination policy]
    K --> J
    J --> L[Verify new instance is ready]
```

Exact sequence depends on the platform. Some environments require calling an internal endpoint to flip readiness before issuing stop; others use lifecycle hooks for both. What matters is leaving no gap between removing the instance from the pool and stopping incoming request acceptance.

## 4. How Does Tomcat Stop?

Tomcat organizes lifecycle across `Server`, `Service`, `Connector`, and Container hierarchies. Upon receiving a valid stop command, Server coordinates stopping Services and child components.

While stopping a Service, Tomcat may pause Connectors before stopping Engine and Connectors. Pausing stops accepting new work at endpoints while application components walk through stop lifecycle transitions. Specific Connector and protocol handler mechanisms vary by version and configuration.

Traditional Tomcat stop commands are invoked via scripts:

```bash
$CATALINA_HOME/bin/shutdown.sh
```

On Windows:

```bat
%CATALINA_HOME%\bin\shutdown.bat
```

These scripts use Server's shutdown configuration—typically the shutdown port and shutdown command in `server.xml`. If the shutdown listener is disabled or unreachable, script commands cannot stop the instance this way. In that case, use the service manager or process management mechanism designed for the instance.

Example shutdown listener configuration:

```xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Service, Connector, and Engine -->
</Server>
```

The shutdown port is a sensitive administrative interface. Never expose it to public networks; restrict bind addresses and access permissions per Tomcat version guidelines. Some setups set `port="-1"` to disable the shutdown port; in that case, an alternative stop mechanism managed by the service manager or operations platform must exist.

Do not confuse the shutdown port with an HTTP Connector. Sending the `SHUTDOWN` string to an HTTP port is not how Tomcat stops. Likewise, never use `kill -9` or forceful Task Kill as routine shutdown because the JVM gets no chance to run shutdown hooks and release resources.

## 5. How Are In-Flight Requests Treated?

An in-flight request may be in various stages:

- Accepted by the Connector but not yet dispatched to a servlet.
- Executing inside a filter or servlet.
- Waiting on a database, HTTP client, or external service.
- Transitioned to asynchronous processing and not yet calling `AsyncContext.complete()`.
- Streaming responses or holding a long-lived connection.

For synchronous requests, the container must manage the servlet lifecycle such that `destroy()` is not invoked concurrently with active `service()` calls on that servlet instance; stopping the application may need to wait for active invocations to finish. Nonetheless, wait durations and handling of hung requests still depend on Connector, Context, application, and platform stop mechanisms.

Asynchronous requests require greater care. A servlet can yield control back to the container via `startAsync()` and complete later via `complete()`, `dispatch()`, or timeout. The application must track async tasks, cancel or finish them per shutdown policy, and prevent indefinite waiting.

For WebSockets, SSE, or streaming responses, connections can outlive ordinary HTTP requests. Decide clearly during draining: close connections immediately, send an application-level signal, allow completion within a window, or instruct clients to reconnect. Do not assume long-lived connections will naturally terminate within a short timeout.

## 6. Draining Traffic at Load Balancers and Reverse Proxies

Tomcat is not the sole component deciding whether new requests reach the instance. If the instance sits behind a load balancer, reverse proxy, ingress, or service mesh, remove it from the pool before stopping.

Typical workflow:

1. The instance's health/readiness endpoint transitions to `NOT_READY`.
2. Control plane updates target state and stops routing new requests.
3. Existing keep-alive connections are handled per proxy policy; new requests arriving over old connections must still be accounted for.
4. Wait the configured deregistration/drain duration.
5. Begin stopping Tomcat.

Some load balancers continue reusing already-open connections or experience propagation delays before updating target status. Hence, readiness false does not guarantee new requests stop arriving instantly. Measure actual platform convergence time and configure a long enough drain period.

Across multi-hop proxies—for example, CDN → ingress → service mesh → Tomcat—each hop may maintain its own connection pool and timeouts. Procedures must account for every layer capable of sending requests to the instance.

## 7. Configuring Graceful Shutdown in Spring Boot with Embedded Tomcat

When Tomcat is embedded inside a Spring Boot application, graceful shutdown can be enabled via application configuration on Spring Boot versions supporting this feature:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

`server.shutdown: graceful` instructs the web server to stop accepting new requests and give in-flight requests time to complete. `spring.lifecycle.timeout-per-shutdown-phase` sets the timeout per phase of Spring's lifecycle processor; it is not the overall timeout of the entire operations stack.

When the Spring ApplicationContext closes, the embedded web server stops according to the application lifecycle. Beans implementing stop callbacks such as `SmartLifecycle`, `DisposableBean`, or `@PreDestroy` can close application-owned executors, schedulers, consumers, and resources. Ordering depends on phases and lifecycle relationships; design so request-accepting components stop before dependencies needed by in-flight requests are closed.

Example bean managing a dedicated worker:

```java
import jakarta.annotation.PreDestroy;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public class ReportWorker {
    private final ExecutorService executor;

    public ReportWorker(ExecutorService executor) {
        this.executor = executor;
    }

    @PreDestroy
    public void stop() throws InterruptedException {
        executor.shutdown();
        if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    }
}
```

This example illustrates waiting for workers to finish; in real applications, handle interruptions properly, ensure the executor is created and managed by Spring, and avoid calling `shutdownNow()` without evaluating impacts on tasks actively writing data. Annotation API names may differ by namespace and framework version.

`server.shutdown=graceful` is a Spring Boot configuration property. For standalone Tomcat, do not put this property in `server.xml` expecting it to work; use Tomcat's own lifecycle mechanisms together with your service manager and applications.

## 8. Timeouts Must Be Designed Across Layers

Graceful shutdown involves multiple independent timeouts. If an outer layer's timeout is shorter than the time needed inside, the process can be terminated before the application finishes.

| Layer | Example Timeout | Purpose |
|---|---|---|
| Client | Request deadline | Bounds how long the client waits for a response |
| Application | Database/HTTP client timeout | Prevents requests from hanging indefinitely on dependencies |
| Application lifecycle | Spring shutdown phase or worker timeout | Waits for beans and background workers to stop |
| Load balancer | Deregistration delay / connection drain | Stops routing and lets active connections finish |
| Container platform | Termination grace period | Total window from termination start until forceful signal |
| Service manager | Stop timeout | Time waiting for process exit before fallback action |

Illustrative example:

```text
Maximum request deadline:             20 seconds
Application lifecycle phase wait:     30 seconds
Load balancer drain:                  35 seconds
Orchestrator termination grace:       60 seconds
```

These numbers only illustrate how to construct a time budget, not universal recommendations. Base timeouts on p95/p99 latency, longest supported requests, dependency close times, and platform limits.

The total budget must leave headroom for readiness propagation, draining, stopping the web server, closing workers, and JVM exit. If the orchestrator grants only 30 seconds while the application may need 45 seconds to stop, a 45-second Spring timeout will not help: the outer runtime can still kill the process at second 30.

Request timeouts should also be smaller than the maximum policy-defined drain time. If requests can run indefinitely, graceful shutdown cannot offer a bounded completion guarantee.

## 9. Background Tasks, Schedulers, and Message Consumers

In-flight requests are only part of the work inside the JVM. An application may run schedulers, thread pools, message listeners, batch workers, or manually spawned background tasks.

When shutdown begins, the application should:

1. Stop pulling new work from schedulers, queues, or message brokers.
2. Allow running tasks to complete within defined limits.
3. Commit or roll back transactions according to actual outcomes.
4. Acknowledge messages only after work succeeds; if incomplete, let the broker retry per broker mechanics.
5. Close owned connection pools, clients, files, and resources.

Never acknowledge a message before work completes if the system requires processing guarantees. If the process stops between processing and acknowledgment, messages may be redelivered; consumers should be idempotent or have deduplication safeguards.

Do not simply invoke `ExecutorService.shutdownNow()` immediately upon receiving a stop signal. That method asks threads to stop via interruption; tasks stop only if code cooperates with interrupts. It neither rolls back transactions nor automatically repairs business state.

## 10. Graceful Shutdown in Docker and Kubernetes

### 10.1. Docker

When a container receives a stop command, the runtime typically sends `SIGTERM` to PID 1 and waits a grace period before sending `SIGKILL` if the process has not exited. The Java process must receive the signal and have an opportunity to run shutdown hooks.

Docker Compose example:

```yaml
services:
  tomcat:
    image: example/tomcat-app:1.0
    stop_grace_period: 60s
```

`stop_grace_period` is how long Docker waits for the container to stop before forcing termination. Its value should exceed the drain and shutdown duration needed by the application. If the entrypoint uses a shell wrapper, use `exec` so Java becomes the directly signaled process or ensure the wrapper forwards signals properly.

### 10.2. Kubernetes

Kubernetes can invoke a `preStop` hook, send a termination signal to the container, and wait up to `terminationGracePeriodSeconds`. Readiness probes and Service endpoints remove the Pod from traffic-serving endpoints, though endpoint updates and connection closures do not happen instantaneously.

Abbreviated configuration example:

```yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: tomcat
      image: example/tomcat-app:1.0
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 10"]
```

The `sleep` snippet merely illustrates a drain wait window and does not replace application readiness or shutdown logic. In production environments, design readiness so the Pod stops receiving traffic, verify EndpointSlice/ingress propagation time, and then stop the server. `terminationGracePeriodSeconds` must cover both `preStop` execution and process termination time.

With Spring Boot embedded Tomcat, coordinate `server.shutdown=graceful` with the termination grace period. With standalone Tomcat inside a container, ensure termination signals reach the actual Tomcat process and scripts/wrappers do not swallow signals.

## 11. Shutdown Hooks and OS Signals

The JVM supports shutdown hooks so applications or frameworks can run cleanup when the process receives catchable termination signals, such as `SIGTERM` on Unix-like systems or stop commands through a service manager. Tomcat and Spring Boot both wire their own lifecycle/shutdown mechanisms into JVM shutdown.

Shutdown hooks do not run in every scenario. For instance, `SIGKILL`, power loss, kernel crash, or immediate process termination leaves the JVM no opportunity to run hooks. Therefore, never rely on shutdown hooks as the sole guarantee that business data is safely persisted.

Shutdown hooks can also stall if they wait indefinitely on threads or depend on already-closed resources. Keep hooks short, bounded by timeouts, and free of deadlocks across concurrently stopping components.

With Linux service managers, configure `ExecStop` and appropriate stop timeouts, run Tomcat under a dedicated account, and let the service manager send signals properly. With Windows Services, use the service wrapper's stop mechanism to instruct JVM/Tomcat to stop; do not terminate Java processes via Task Manager as a routine procedure.

## 12. Keep-Alive, Async, and Long-Lived Connections

Stopping acceptance of new requests does not mean all sockets are closed. HTTP keep-alive can keep connections open for reuse; clients may send subsequent requests over existing connections. Reverse proxies may also maintain connection pools to Tomcat.

When designing draining, account for:

- Load balancer policy toward already-open keep-alive connections.
- Connector `keepAliveTimeout` and per-connection request limits.
- In-flight requests and follow-up requests on the same connection.
- Async Servlets and `AsyncContext` timeouts.
- WebSockets, SSE, and streaming responses.
- Client retries and reconnection capability after the instance leaves the pool.

For long-lived connections, an application signal may be needed prior to closing—such as telling clients to reconnect or ending a stream at a safe data boundary. With WebSockets, design reconnection, session recovery, and unacknowledged message handling.

Do not adjust `keepAliveTimeout` arbitrarily to fix every drain issue. Too low a value increases connection handshake overhead; too high keeps sockets open longer. Measure actual behavior across clients, proxies, and Connectors.

## 13. Handling Requests That Do Not Finish on Time

Production cannot wait forever. Once the drain timeout expires, systems need an explicit policy:

- Read requests can be canceled and clients asked to retry.
- Write operations must ensure consistent transaction commit/rollback; clients should use idempotency keys when retrying side-effecting calls.
- Long-running jobs should become durable queued jobs instead of holding HTTP requests open excessively long.
- Message consumers should allow unacknowledged messages to be redelivered by the broker and ensure idempotent reprocessing.
- WebSocket/SSE connections need reconnect notifications or recovery protocols.

When timeout expires, terminating the process can interrupt remaining work. Log active requests, elapsed duration, trace IDs, and stop reasons for investigation. Never log sensitive data or secret payloads in shutdown logs.

## 14. Testing Graceful Shutdown

Graceful shutdown must be tested with real requests, not merely by checking a process exit code of 0.

A staging test scenario:

1. Start at least two instances behind a load balancer.
2. Send a deliberately slow request—for example, a test endpoint sleeping 15 seconds before responding.
3. While that request is running, mark one instance unready and initiate drain.
4. Send additional new requests and verify the load balancer routes them to the remaining instance.
5. Observe whether the in-flight request on the draining instance finishes within the timeout.
6. Inspect logs to confirm Context, workers, pools, and JVM stopped in proper order.
7. Repeat with request timeouts, async requests, database transactions, and long-lived connections if used by the application.
8. Test a request exceeding the shutdown timeout to verify termination and recovery policies behave as designed.

Metrics to collect:

| Metric | What to Confirm |
|---|---|
| Active request count | Drops to 0 before process exit, when timeouts permit |
| 5xx and connection reset rates | Do not spike abnormally during deploy/drain |
| Drain duration | Remains within the budgeted timeout |
| Live thread count | No unexpected application threads remain after shutdown |
| Connection pool | Closed or returned to valid state |
| Unacknowledged messages | Redelivered per broker policy |
| JVM/process | Exits before forceful termination deadline |

Never leave sleep endpoints or test hooks in production. Run test scenarios in staging or isolated test environments with synthetic data.

## 15. Common Errors and Investigation Paths

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Requests reset immediately on deploy | Process killed before drain finishes or proxy still sends traffic | Check termination grace period, deregistration delay, and signal flow |
| Readiness is false yet new requests arrive | Control plane not updated, proxy reuses connections, or client bypasses LB | Check EndpointSlice/target state, keep-alive, and direct network paths |
| Tomcat fails to stop before timeout | Hung request, uncompleted async context, or shutdown hook waiting forever | Thread dumps, active requests, async timeouts, and lifecycle logs |
| Process stops yet workers lose data | Background tasks not drained or ack/commit at wrong point | Check schedulers, executors, message consumers, and transaction boundaries |
| Spring Boot stops prematurely | Graceful shutdown not enabled or phase timeout too short | Check `server.shutdown`, lifecycle phase, and platform termination window |
| Shutdown hooks never run | `SIGKILL` used, crash, or wrapper fails to forward signal | Check PID 1, entrypoint, service manager, and exit signal |
| Deploy takes abnormally long | Large drain timeout, long requests, or unclosed connections | Classify requests, check p95/p99, async, SSE/WebSocket, and client retries |
| Duplicate transactions after retry | Client unsure whether prior request committed | Use idempotency keys, transaction logs, and deduplication |

During investigation, capture timestamps: when readiness flipped, when target deregistered, when stop command fired, when Connector stopped accepting requests, and when the JVM exited. This timeline reveals misconfigured timeouts or gaps between layers.

## 16. Production Design Checklist

- Separate readiness from liveness; when shutdown begins, readiness transitions to unready.
- Load balancer or ingress has a measured and tested drain/deregistration delay.
- Requests and dependencies enforce bounded timeouts.
- Long, async, streaming, and WebSocket endpoints define explicit shutdown policies.
- Background workers and message consumers can stop accepting new work and drain or safely retry.
- Database transactions and side effects have clear boundaries; retryable operations enforce idempotency where needed.
- Spring Boot or Tomcat is configured with graceful shutdown matching the deployment model.
- Application, service manager, and orchestrator timeouts align with headroom.
- Stop signals reach the actual Java process; avoid wrappers swallowing signals.
- Logs, metrics, and traces suffice to see which requests remained active at shutdown.
- Both on-time completion and timeout-expiration termination scenarios have been tested.

## 17. Self-Check Questions

1. Why mark an instance unready before stopping Tomcat?
2. Distinguish a load balancer's drain period from an application's shutdown timeout.
3. While a servlet processes a synchronous request, what must the container heed before calling `destroy()`?
4. Why do AsyncContext, WebSocket, and SSE require dedicated shutdown policies?
5. Which configuration does `server.shutdown=graceful` belong to, and does it apply directly to standalone Tomcat?
6. If `terminationGracePeriodSeconds` is shorter than the Spring lifecycle timeout, what can happen?
7. Why should `kill -9` not be used as a routine Tomcat stop procedure?
8. How can a message consumer safely handle process termination between message processing and acknowledgment?

## 18. Conclusion

Graceful shutdown is a coordinated workflow across load balancers, Connectors, Tomcat lifecycle, applications, and service managers. First stop routing new traffic, then give in-flight requests and tasks a bounded window to complete, and finally terminate the JVM. For reliable shutdown, applications must manage async requests, long-lived connections, background workers, and transactions; timeouts must be designed coherently from client to orchestrator. Test graceful shutdown as a real production flow and prepare recovery policies for work unable to finish before the deadline.
