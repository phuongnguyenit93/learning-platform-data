# Handling SIGTERM, Draining In-Flight Requests, and Closing Connections

> **Chapter:** Preparing Applications to Run Properly in Containers

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. For an application to run reliably in a container, it must know how to stop properly when the runtime asks the process to terminate.

When a container is redeployed, scaled down, or stopped, the container engine normally sends **SIGTERM** to the main process. The application must catch the signal, stop accepting new work, allow in-flight requests or jobs to finish within a time limit, close connections to dependencies, and exit with a clear status. That process is called *graceful shutdown*.

If the application ignores SIGTERM, closes connections too early, or waits indefinitely, the runtime may force termination with SIGKILL. In that case, in-flight requests can fail, messages may be left partially processed, transactions may remain incomplete, and final logs may not be written. This article explains how to design shutdown sequences for HTTP services and workers, implement them in applications, and coordinate timeouts with Docker or Kubernetes.

## 1. What Is Graceful Shutdown?

Graceful shutdown is the process where an application actively transitions from normal serving state to a controlled exit. The goal is to stop accepting new work, safely complete or handle ongoing work, release resources, and exit before the platform's deadline.

A general sequence:

```mermaid
flowchart TD
    A["Receive SIGTERM"] --> B["Mark application as shutting down"]
    B --> C["Switch readiness to not ready"]
    C --> D["Stop accepting new requests/jobs"]
    D --> E["Drain in-flight requests and jobs"]
    E --> F["Close connections and dependencies"]
    F --> G["Flush logs, metrics, and required data"]
    G --> H["Exit process"]
    E -->|Deadline exceeded| I["Apply timeout policy"]
    I --> F
```

Steps must be coordinated in order. For example, closing the database pool before running HTTP requests finish can cause handlers to fail mid-query. Closing the message broker before a worker acknowledges or returns in-flight messages can prevent the system from completing work cleanly.

Graceful shutdown does not mean keeping every request open forever. The application must enforce a deadline. Work that cannot finish within the allotted time must be canceled cleanly, returned to the queue, marked for retry, or terminated according to business policy.

## 2. Distinguishing Stop Signals and Application States

SIGTERM is a signal requesting the process to terminate. It has no awareness of how many requests, workers, or connections the application currently holds. Application code must translate the OS signal into its own shutdown procedure.

| Component | Role |
|---|---|
| SIGTERM | Requests the application to terminate; usually the default container stop signal |
| SIGINT | Interrupt signal, commonly sent when a user presses Ctrl+C |
| SIGKILL | Forces the kernel to terminate the process; the app cannot catch or handle it |
| Readiness | Tells the platform whether the instance should receive new traffic |
| Liveness | Tells the platform whether the process is still healthy by probe criteria |
| Grace period | Duration the platform waits for the app to exit before forcing termination |

Readiness and liveness serve different purposes. When shutdown starts, the application typically switches readiness to not ready so the orchestrator stops routing new traffic to it. Avoid intentionally failing liveness to trigger restarts while the application is draining; doing so may cause the platform to kill the process before cleanup finishes.

The application should maintain an internal flag such as `shuttingDown`. This state is used to reject or redirect new work, return readiness false, and ensure the signal handler initiates the shutdown workflow only once.

## 3. Designing the Shutdown Sequence for an HTTP Service

For an HTTP service, common steps are:

1. Set the shutdown flag so no additional work is accepted.
2. Transition readiness to not ready.
3. Stop accepting new connections on the listener.
4. Let in-flight requests finish within the allowed time.
5. Handle long-lived connections such as WebSockets, streaming, or HTTP/2 per dedicated policy.
6. Close client connection pools, database pools, and dependencies after handlers complete.
7. Flush logs and telemetry, then exit.

### 3.1. Stop Accepting New Requests

Once shutdown begins, the server must stop accepting new connections or explicitly reject new requests. Depending on the HTTP server, this operation may be called `shutdown`, `close`, `drain`, or `stop accepting`.

Do not simply return readiness false while leaving the listener accepting traffic indefinitely. Readiness updates take time to propagate through endpoint controllers, load balancers, or service meshes. During the transition window, requests may still arrive at the instance. The server must handle that situation safely.

Some systems introduce a brief wait between marking not ready and closing the listener so endpoints finish updating. This wait must be measured and accounted for in the grace period; avoid arbitrary, overly long sleeps.

### 3.2. Draining In-Flight Requests

After stopping new work, the server waits for requests already in progress. An in-flight request may be:

- Reading or writing to a database.
- Calling another service's API.
- Writing files or object storage.
- Sending messages or updating business state.
- Sending a large response or streaming data.

If a process exits mid-transaction, the application must rely on transaction boundaries and retry/idempotency mechanisms to recover. Not every request can always complete safely; requests exceeding the deadline must be canceled per application rules and return an appropriate error if the connection still exists.

### 3.3. Handling Long-Lived Connections

Keep-alive, WebSocket, Server-Sent Events, streaming responses, and gRPC streams live longer than a short request. The server must decide:

- Whether active streams are allowed to complete.
- Whether to send close or reconnect notices to clients.
- Whether a maximum deadline applies to open connections.
- Whether clients can reconnect to another instance.
- Whether status codes or trailers must indicate the server is shutting down.

Without managing long-lived connections, a few clients can keep the server open until the runtime exhausts the grace period and sends SIGKILL.

## 4. Node.js Example: Closing HTTP Server and Waiting for Requests

Node.js provides `server.close()` to stop accepting new connections and wait for active connections to close. Modern Node.js versions also close idle keep-alive connections when `server.close()` is invoked. For older versions or specialized connection types, check the documentation for your version and manage sockets explicitly if needed.

Example illustrating a server with readiness state and a deadline:

```javascript
const http = require("node:http");

let shuttingDown = false;

const server = http.createServer(async (req, res) => {
  if (shuttingDown) {
    res.writeHead(503, { "Connection": "close" });
    res.end("server is shutting down");
    return;
  }

  if (req.url === "/ready") {
    res.writeHead(200);
    res.end("ready");
    return;
  }

  // Handle business request here.
  res.writeHead(200);
  res.end("ok");
});

server.listen(3000);

function closeHttpServer() {
  return new Promise((resolve, reject) => {
    server.close((error) => {
      if (error) reject(error);
      else resolve();
    });
  });
}

let shutdownStarted = false;

async function shutdown(signal) {
  if (shutdownStarted) return;
  shutdownStarted = true;
  shuttingDown = true;

  console.log("received", signal, "- starting graceful shutdown");

  const deadlineMs = 25000;
  const timer = setTimeout(() => {
    console.error("shutdown deadline exceeded");
    // Force close connections only after the drain window expires.
    if (server.closeAllConnections) {
      server.closeAllConnections();
    }
  }, deadlineMs);

  try {
    await closeHttpServer();

    // Close dependencies only after HTTP handlers have completed.
    await databasePool.end();
    await messageClient.close();

    console.log("shutdown completed");
    process.exitCode = 0;
  } catch (error) {
    console.error("shutdown failed", error);
    process.exitCode = 1;
  } finally {
    clearTimeout(timer);
  }
}

process.once("SIGTERM", () => shutdown("SIGTERM"));
process.once("SIGINT", () => shutdown("SIGINT"));
```

In the example, `databasePool` and `messageClient` represent real application clients; replace them with the close APIs of the libraries in use. Dependencies are closed only after the server finishes closing and handlers complete. The timer illustrates a time bound; production applications must ensure the timer can trigger real timeout actions and is not cleared before hung tasks terminate.

In Node.js, `server.closeAllConnections()` is available in supporting versions and closes open HTTP connections; it does not replace managing upgraded sockets such as WebSockets. If the application uses WebSockets or raw TCP, track open sockets, ask them to close, and destroy remaining ones once the deadline expires.

For production services, separate:
- `markNotReady()` to update readiness.
- `stopAccepting()` to close the listener.
- `waitForInflightRequests()` to drain handlers.
- `closeDependencies()` to close databases, brokers, and client pools.
- `flushTelemetry()` to ship remaining logs/metrics.

This separation makes each step testable and prevents a single signal handler from containing opaque, hard-to-observe logic.

## 5. Go Example: Using http.Server.Shutdown

In Go, `http.Server.Shutdown(ctx)` is the API for graceful shutdown. It closes the listener, closes idle connections, and waits for active connections to become idle until completion or context expiration.

Example:

```go
package main

import (
    "context"
    "errors"
    "log"
    "net/http"
    "os"
    "os/signal"
    "syscall"
    "time"
)

func main() {
    mux := http.NewServeMux()
    mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        // Handle request; do not hold resources longer than necessary.
        _, _ = w.Write([]byte("ok"))
    })

    server := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    serveErr := make(chan error, 1)
    go func() {
        err := server.ListenAndServe()
        if !errors.Is(err, http.ErrServerClosed) {
            serveErr <- err
            return
        }
        serveErr <- nil
    }()

    signalCtx, stopSignals := signal.NotifyContext(
        context.Background(),
        syscall.SIGTERM,
        syscall.SIGINT,
    )
    defer stopSignals()

    select {
    case <-signalCtx.Done():
        log.Println("shutdown signal received")
    case err := <-serveErr:
        if err != nil {
            log.Printf("HTTP server failed: %v", err)
        }
        return
    }

    shutdownCtx, cancel := context.WithTimeout(
        context.Background(),
        25*time.Second,
    )
    defer cancel()

    if err := server.Shutdown(shutdownCtx); err != nil {
        log.Printf("graceful shutdown timed out: %v", err)
        if closeErr := server.Close(); closeErr != nil {
            log.Printf("forced server close failed: %v", closeErr)
        }
    }

    // Close database and clients after handlers have drained.
    // Example: database.Close(), transport.CloseIdleConnections().
    log.Println("shutdown complete")
}
```

This is an illustrative skeleton; real programs should coordinate server goroutine errors, stop background workers, and close dependencies in order. `Shutdown` does not wait for hijacked connections such as WebSockets; the application must manage those separately. To stop workers, instruct workers to stop picking up new jobs and wait for active jobs before closing clients or databases used by those workers.

## 6. Java and Spring Boot Applications

For Java applications, the JVM can run shutdown hooks when the process receives SIGTERM. Frameworks typically manage bean lifecycles and allow closing pools, executors, or clients during context shutdown.

Spring Boot supports graceful shutdown for embedded web servers. It can be configured with:

```properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=25s
```

When the ApplicationContext starts closing, the web server stops accepting new requests and allows active requests to complete within the lifecycle phase timeout. Adjust the value to match workload stop time and the external grace period.

Resource-managing beans should close via appropriate lifecycle callbacks such as `@PreDestroy`, `DisposableBean`, or Spring lifecycle mechanisms. For example, a bean can close a client it owns:

```java
@Component
public class ExternalClientLifecycle {

    private final ExternalClient client;

    public ExternalClientLifecycle(ExternalClient client) {
        this.client = client;
    }

    @PreDestroy
    public void close() {
        client.close();
    }
}
```

Do not close shared database pools or clients before web requests and workers have finished. Define lifecycle ordering and dependencies between beans. If using executors or scheduled tasks, configure them to stop accepting new tasks and await active tasks for a bounded period.

Test by sending SIGTERM to the container and observing shutdown logs. Ensure actual stop time fits within `spring.lifecycle.timeout-per-shutdown-phase` and the Docker or orchestrator grace period.

## 7. Stopping Background Workers and Safely Handling Messages

HTTP requests are not the only workload needing draining. Workers typically pull jobs from message brokers, queues, or schedulers. Upon receiving SIGTERM, the worker must stop fetching new jobs before closing the broker connection.

Common sequence:

1. Mark the worker as shutting down so readiness or management status reflects it accurately.
2. Pause the consumer or stop polling/receiving new messages.
3. Wait for in-flight jobs to finish within the deadline.
4. For unfinished jobs, apply the queue system's retry, nack/requeue, or visibility timeout policy.
5. Commit/ack finished jobs according to exact broker semantics.
6. Close consumers, producers, broker connections, and other dependencies.

Never ack a message before processing finishes if the system requires at-least-once delivery; if the process dies after acking but before persisting results, the message can be lost from the queue while work remains incomplete. Conversely, if a job finishes without an ack, the message may be redelivered. Design idempotent handlers to handle redelivery safely.

Pseudocode example:

```text
on SIGTERM:
    mark_not_ready()
    stop_receiving_new_messages()

    wait_until_inflight_jobs_finish(deadline)

    for each unfinished_job:
        release_or_requeue(unfinished_job)

    close_consumer()
    close_database_pool()
    flush_logs()
    exit
```

If workers process jobs longer than the grace period, consider splitting jobs into smaller steps, saving checkpoints, or supporting resume. Increasing the grace period may allow some jobs to finish, but does not replace recovery design for abrupt termination.

## 8. Closing Connections in the Proper Order

Outbound connections commonly include database pools, HTTP clients, message brokers, caches, object storage, telemetry exporters, and file handles. Closing them too early can fail active requests.

Reference order for an HTTP service:

| Phase | Action | Reason |
|---|---|---|
| 1 | Mark not ready | Limit new traffic from the orchestrator |
| 2 | Stop accepting new requests | Begin draining at the listener |
| 3 | Wait for in-flight requests | Handlers may still need dependencies |
| 4 | Stop workers and schedulers | Prevent generating more work during shutdown |
| 5 | Close database/broker/client pools | Release connections once work has stopped |
| 6 | Flush logs and telemetry | Record shutdown outcome |
| 7 | Exit | Complete process lifecycle |

In systems running both an HTTP server and workers, the stop order must follow their relationships. You may need to stop schedulers and producers first so no new work is created; then drain consumers, drain HTTP requests, and finally close shared dependencies.

Do not let multiple components independently close a shared client until every component has finished using it. Use a shutdown coordinator to orchestrate phases sequentially instead of letting each component handle SIGTERM and close resources independently.

## 9. Multi-Tier Deadlines and Timeouts

The container grace period is an outer limit. The application should enforce an internal deadline shorter than that limit to leave time for closing dependencies, flushing logs, and exiting.

Illustrative example:

```text
Container termination grace period: 40 seconds
├── Mark not ready and stop accepting new work: 2 seconds
├── Drain in-flight requests/jobs: max 25 seconds
├── Close dependencies: max 8 seconds
└── Flush logs and exit: max 3 seconds
```

Numbers must be based on workload measurements. If the runtime sends SIGKILL after 30 seconds while the application needs 35 seconds to drain, the configuration fails its objective.

Define separately:
- Overall shutdown deadline.
- Request drain timeout.
- Per-dependency close timeout.
- Buffer time to flush logs and finish exiting.

Every phase must adhere to the overall deadline. Avoid giving individual dependencies long independent timeouts whose sum exceeds the grace period.

When the deadline expires, apply an explicit policy: cancel remaining requests, close sockets, requeue unfinished jobs, log the timeout, and exit. Never wait indefinitely because the orchestrator will eventually force-kill anyway.

## 10. Coordinating with Docker

Docker sends the stop signal configured on the image/container. Usually this is SIGTERM. If the process has not exited after the `docker stop` timeout, Docker sends SIGKILL.

Example:

```bash
docker stop --time 40 api-service
```

A default timeout can be configured when creating the container:

```bash
docker run -d \
  --name api-service \
  --stop-timeout 40 \
  api-image:1.0
```

With Docker Compose:

```yaml
services:
  api:
    image: api-image:1.0
    stop_grace_period: 40s
```

`stop_grace_period` should be larger than the internal shutdown deadline plus headroom. If the Dockerfile declares a STOPSIGNAL other than SIGTERM, Docker uses that configured stop signal unless overridden by operational commands.

Ensure the application process actually receives the signal. Prefer exec form for ENTRYPOINT/CMD:

```dockerfile
ENTRYPOINT ["node", "server.js"]
```

If a shell script is the entrypoint, the script should use `exec` to replace the shell with the application after setup finishes. Otherwise, an intermediate shell may hold PID 1 and fail to forward signals as expected by the application. With multiple child processes, consider a small init and test how it forwards signals and reaps zombie processes.

## 11. Coordinating with Kubernetes

When a Pod is terminated, Kubernetes starts the grace period, executes any `preStop` hook, and then sends TERM to processes in the container via the runtime mechanism. When the grace period expires, remaining processes may be force-killed.

Points to note:

- `terminationGracePeriodSeconds` sets the Pod's overall wait duration.
- `preStop` hook execution time counts toward the grace period; hooks do not add extra free time beyond the deadline.
- Applications should switch readiness to not ready and stop accepting new requests when shutdown starts.
- EndpointSlice and load balancer updates have latency; never assume traffic stops instantaneously.
- `preStop` can be used for specific drain actions if needed, while ensuring the application still has sufficient time afterward to handle SIGTERM and exit.

Example configuration:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 40
      containers:
        - name: api
          image: api-image:1.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
```

This example only illustrates the grace period and readiness probe. The `/ready` endpoint must reflect the application's shutdown state. Do not rely on probes as a substitute for stopping the listener or draining requests inside the server.

During rolling updates, multiple Pods may be replaced according to the Deployment strategy. Readiness, `maxUnavailable`, `maxSurge`, drain duration, and remaining Pod capacity must be coordinated to avoid degrading service excessively.

## 12. PID 1, Entrypoint, and Signal Forwarding

In a container's PID namespace, the main process is normally PID 1. How the application is launched affects signal reception and forwarding.

Exec form:

```dockerfile
CMD ["java", "-jar", "/app/app.jar"]
```

Shell form:

```dockerfile
CMD java -jar /app/app.jar
```

Shell form can spawn an intermediate shell. If the shell does not forward signals, the child application will not receive stop requests. Use exec form or a wrapper script ending with `exec "$@"` so the application becomes the main process.

If the application runs multiple processes, use an appropriate supervisor or init to manage child processes. Do not rely on sending SIGTERM to a shell and hoping all child processes stop properly. Inspect the process tree inside the container and test actual stop behavior.

## 13. Observing and Testing Graceful Shutdown

A test should verify both ordering and timing, not just that the container transitions to exited.

You can perform:

1. Start the application with an endpoint or worker creating controlled long-running work.
2. Send several requests and keep them in flight.
3. Send SIGTERM or run `docker stop`.
4. Observe readiness transition to not ready.
5. Verify new requests are not accepted on the stopping instance.
6. Verify in-flight requests finish or are canceled at the deadline.
7. Verify workers stop taking new jobs and handle active messages with proper semantics.
8. Verify databases, brokers, and HTTP clients close after handlers/workers complete.
9. Check logs, exit code, and total shutdown duration.
10. Test a deadline-exceeded scenario to verify the timeout path works.

Docker observation commands:

```bash
docker stop --time 40 api-service
docker logs --timestamps api-service
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} FinishedAt={{.State.FinishedAt}}' api-service
```

You can log milestones such as `shutdown_started`, `readiness_disabled`, `listener_closed`, `inflight_drained`, `database_closed`, `shutdown_completed`, and `shutdown_timeout`. Never print tokens, sensitive payloads, or personal data in logs solely for shutdown debugging.

Test at least these scenarios:
- No in-flight requests.
- Short requests and long requests.
- Clients holding keep-alive or WebSocket connections.
- Unresponsive dependency during close.
- Workers actively processing messages.
- Repeated SIGTERM signals.
- Drain deadline exceeded.
- Application encountering errors during shutdown.

Handlers should be idempotent: if multiple signals or shutdown calls arrive, do not start multiple competing cleanup routines.

## 14. Common Errors

**Container receives SIGKILL on every deploy.** Check whether the application has a SIGTERM handler, whether the process actually receives the signal, and whether drain time exceeds the grace period.

**In-flight requests fail during shutdown.** The listener or dependencies may have been closed before handlers finished. Reorder steps to stop new work, drain handlers, and only then close dependencies.

**Readiness is false yet requests still arrive.** Endpoint controllers or load balancers take time to update; established connections can also send additional requests. The server must handle draining state and reject or manage new requests safely.

**Workers pick up new jobs while stopping.** Stop consumers/polling first, then wait for in-flight jobs to finish. Do not close the broker connection while workers still need to ack or nack.

**Database connections close too early.** Close pools after HTTP handlers and background workers have stopped. Manage lifecycle ordering across shared components.

**Shutdown hangs indefinitely.** Locate open goroutines/threads, sockets, timers, workers, or client connections. Every step needs a timeout and logs indicating which resource is being awaited.

**Final logs are missing.** Flush loggers/telemetry before exiting; avoid calling `process.exit()` prematurely in Node.js while async writes remain pending.

**Shell receives signal but application does not stop.** Use exec form or `exec` in wrapper scripts; verify the process tree and PID 1.

**Orchestrator grace period is shorter than application deadline.** Adjust internal deadlines and Docker/Kubernetes settings so the application has enough time plus headroom.

## 15. Implementation Checklist

Before releasing a containerized application, verify:

- The application registers a handler for SIGTERM or the configured stop signal.
- The handler initiates shutdown only once and is observable via logs/metrics.
- Readiness switches to not ready when stopping begins.
- The listener stops accepting new requests.
- In-flight requests drain within a bounded time limit.
- WebSockets, streaming, HTTP/2, and long-lived connections have an explicit closing policy.
- Workers stop accepting new jobs and handle ack/retry safely.
- Dependencies close only after components using them have stopped.
- Every cleanup step has a timeout and shutdown has an overall deadline.
- ENTRYPOINT/CMD delivers signals to the right process.
- Docker/Kubernetes grace periods exceed the internal deadline with headroom.
- Both the success path and timeout path have been tested.

## 16. Conclusion

Handling SIGTERM properly allows containerized applications to stop in a controlled manner during deployments, scale-downs, or node shutdowns. The sequence should switch readiness to not ready, stop accepting new work, drain in-flight requests and jobs, close dependencies in order, flush observability data, and exit before the grace period expires.

A lone signal handler is insufficient if listeners, workers, connection pools, and orchestrators do not coordinate. Design phased shutdowns, set deadlines for each step, ensure the main process receives signals, and test with active requests/jobs. This approach reduces mid-flight request failures, prevents duplicate or lost message processing, and stabilizes the container lifecycle.
