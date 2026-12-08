# Graceful Server Shutdown and Draining In-Flight Requests

A server actively serving users cannot always be switched off the instant a stop command arrives. Terminating the process abruptly can cut off a request mid-write, leave incomplete transactions in an inconsistent state, and surface connection errors to clients even during a routine deployment.

**Graceful shutdown** is the process of stopping incoming new work, giving in-flight requests time to finish, releasing resources in the right order, and only then terminating the process. This is an essential part of network programming because connection lifecycles, sockets, execution threads, and downstream dependencies must all be coordinated when a server stops.

This lesson covers designing the shutdown lifecycle for TCP/HTTP servers, handling operating system signals, wait deadlines, long-lived connections, and work queues. The goal is predictable shutdown while avoiding accepting new work once the server is exiting the system.

## 1. Immediate Shutdown vs. Graceful Shutdown

When a server process terminates immediately, the operating system reclaims process resources and closes its sockets. Open connections may be reset or closed before the application finishes writing responses. Exact behavior depends on TCP state, buffered data, and how the process exited.

Graceful shutdown splits termination into controlled steps:

- Stop accepting new connections or requests.
- Signal orchestration systems that the server is no longer ready for traffic.
- Allow running requests to complete within a bounded period.
- Stop workers, consumers, and background tasks in an orderly sequence.
- Close remaining connections once the wait deadline expires.
- Release resources and exit the process.

| Immediate Shutdown | Graceful Shutdown |
|---|---|
| Exits quickly with minimal coordination | Includes a drain phase to finish active work |
| Can interrupt running requests mid-flight | Grants running requests bounded time to complete |
| Clients may see errors or partial responses | Reduces errors during deploys, scale-downs, or maintenance |
| Easily leaves work unacknowledged | Completes, retries, or rejects work per policy |
| Useful for emergency stops | Suitable for planned, routine stops |

Graceful shutdown does not guarantee every request succeeds. A request may run past the allowed window, an external dependency may hang, or the server may hit a critical failure. Shutdown therefore always requires a deadline and a forced-termination fallback after that deadline.

## 2. Lifecycle of a Network Server

A server's lifecycle can be modeled with four states:

```mermaid
stateDiagram-v2
  [*] --> RUNNING
  RUNNING --> DRAINING: Shutdown signal received
  DRAINING --> STOPPING: Drain timeout expired or no requests remain
  STOPPING --> STOPPED: Close sockets and release resources
  STOPPED --> [*]
```

- **RUNNING:** the listening socket is active; the server accepts connections and dispatches requests.
- **DRAINING:** the server is marked not ready; infrastructure stops routing new work to it while already-accepted requests keep running.
- **STOPPING:** the wait timer expired or active work completed; remaining connections are closed and dependencies are shut down.
- **STOPPED:** the process has released resources and exited.

A critical point is separating two actions: **stopping new work** and **finishing accepted work**. Closing only the listener still lets already-established connections send additional requests. Marking readiness false while still accepting every new request can prevent draining from ever finishing.

## 3. Shutdown Signals from the Operating System

On Unix-like operating systems, service managers or operators normally send `SIGTERM` to request process exit. Users can also send `SIGINT` by pressing Ctrl+C in a terminal. Applications register handlers for these signals to initiate graceful shutdown.

`SIGKILL` is fundamentally different: the process cannot catch or delay it. If the stop window expires before the process exits, the manager may resort to forceful termination. Applications must therefore finish within the allotted time and never assume cleanup handlers are guaranteed to run in every scenario.

A common sequence:

1. Receive `SIGTERM` or `SIGINT`.
2. Transition internal state to draining.
3. Report readiness as failing so load balancers or orchestrators stop sending new traffic.
4. Wait briefly for readiness changes to propagate across endpoints and load balancers.
5. Close the listener and wait for running requests.
6. Stop workers/consumers, flush needed data, and close dependencies.
7. If the deadline expires, force-close remaining connections and exit.

The exact order between step 5 and step 6 depends on architecture. For example, a queue consumer may need to stop fetching new messages before waiting for active handlers to finish. An HTTP server may close its listener first while keeping the database pool open until the last handlers complete.

## 4. Readiness and Draining Traffic

Behind a load balancer, reverse proxy, or orchestrator, an instance usually exposes a readiness endpoint such as `/readyz`. When entering the draining state, this endpoint returns not-ready. The orchestrator then removes the instance from the pool receiving new traffic.

Readiness differs from liveness:

- **Readiness:** whether the instance should receive new requests.
- **Liveness:** whether the process is still healthy or needs restarting.

When shutdown starts, readiness normally flips to false while the process stays alive to finish active requests. If liveness also fails immediately, the orchestrator may restart or kill the process before draining finishes.

Readiness updates do not take effect instantaneously everywhere. Load balancers, DNS caches, proxies, service discovery, and clients may take time to converge. Systems therefore often include a brief drain propagation delay before closing the listener. Base this interval on real infrastructure timings rather than arbitrary guesses or indefinite waits.

Even after readiness turns false, there can still be:

- Previously established TCP connections.
- HTTP keep-alive connections sending another request.
- HTTP/2 connections opening new streams.
- Clients calling the instance IP directly or using stale cached endpoints.
- Requests already forwarded by a proxy right before the readiness update propagated.

Servers should therefore reject or close new work during draining while properly completing requests already in flight.

## 5. Closing Listeners and Handling Open Connections

The listening socket receives new connection requests. Once the listener is closed, the OS stops allowing the application to `accept()` new connections on that socket. However, closing the listener does not automatically finish already-accepted connections.

Servers usually manage at least two groups of sockets:

- **Listening sockets:** awaiting new TCP connections.
- **Connected sockets:** representing established client connections.

Upon entering draining, the server stops accepting new connections. Connected sockets continue according to protocol and application rules. With HTTP, the server can disallow new requests on keep-alive connections, send responses for running requests, and close the connections. With custom protocols, applications need control messages or conventions informing clients the server is stopping.

Closing a TCP socket is a transport-layer action. TCP may exchange FIN/ACK during teardown, yet sending FIN does not replace application-layer completion rules. Closing a connection while data remains unread or unsent can prevent clients from receiving expected results.

## 6. Completing In-Flight HTTP Requests

With HTTP/1.1, connections can be reused via keep-alive. The server must distinguish active requests from new requests arriving on the same connection. During shutdown, the server can finish the active request and close the connection so the client opens a new connection to another instance.

With HTTP/2, one TCP connection can carry multiple concurrent streams. The server should stop accepting new streams and let active streams complete using HTTP/2's graceful shutdown mechanism, typically involving GOAWAY frames. Abruptly closing TCP breaks multiple streams simultaneously.

With WebSockets or long-lived upgraded connections, the initial HTTP request has been upgraded into a bidirectional protocol. Servers must manage these separately: send a close frame, wait for client acknowledgment or task completion within a timeout, and then close the socket. Many HTTP graceful-shutdown APIs do not automatically manage hijacked or upgraded connections.

### Request Deadlines

Every request should have an appropriate time limit. If a request is allowed to run forever, graceful shutdown can stall forever. Combine:

- A global deadline for the shutdown phase.
- Per-request or per-dependency timeouts.
- Timeouts for writing responses.
- Safe cancellation mechanisms once deadlines expire.

Do not cancel all request contexts the instant a shutdown signal arrives if the goal is letting them finish. Instead, let running requests continue until completion or the shared deadline expires. Only after the deadline should the server switch to forced closure per policy.

## 7. Graceful Shutdown Example with Go net/http

Go provides `http.Server.Shutdown(ctx)` to close listeners, close idle connections, and wait for active connections to become idle. If the context expires, it returns an error; the application can call `Close()` to force-close remaining connections.

The example below shows an HTTP server with a readiness endpoint handling `SIGTERM`/`SIGINT`:

```go
package main

import (
    "context"
    "errors"
    "log"
    "net/http"
    "os"
    "os/signal"
    "sync/atomic"
    "syscall"
    "time"
)

func main() {
    var ready atomic.Bool
    ready.Store(true)

    mux := http.NewServeMux()
    mux.HandleFunc("/readyz", func(w http.ResponseWriter, r *http.Request) {
        if !ready.Load() {
            http.Error(w, "draining", http.StatusServiceUnavailable)
            return
        }
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("ready"))
    })

    mux.HandleFunc("/work", func(w http.ResponseWriter, r *http.Request) {
        // Illustrative work; real code needs timeouts and error handling.
        time.Sleep(2 * time.Second)
        _, _ = w.Write([]byte("completed"))
    })

    srv := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    serveErr := make(chan error, 1)
    go func() {
        serveErr <- srv.ListenAndServe()
    }()

    sigCtx, stopSignals := signal.NotifyContext(
        context.Background(),
        syscall.SIGINT,
        syscall.SIGTERM,
    )
    defer stopSignals()

    select {
    case err := <-serveErr:
        if err != nil && !errors.Is(err, http.ErrServerClosed) {
            log.Printf("server stopped: %v", err)
        }
        return
    case <-sigCtx.Done():
        log.Println("shutdown signal received")
    }

    // Stop receiving new traffic via readiness.
    ready.Store(false)

    // Replace this wait with a propagation delay matched to
    // your deployment environment's load balancer/service discovery.
    time.Sleep(2 * time.Second)

    ctx, cancel := context.WithTimeout(
        context.Background(),
        20*time.Second,
    )
    defer cancel()

    if err := srv.Shutdown(ctx); err != nil {
        log.Printf("graceful shutdown timed out: %v", err)
        if closeErr := srv.Close(); closeErr != nil {
            log.Printf("force close failed: %v", closeErr)
        }
    }

    if err := <-serveErr; err != nil &&
        !errors.Is(err, http.ErrServerClosed) {
        log.Printf("listen error: %v", err)
    }
}
```

In this example:

- `ready.Store(false)` makes the readiness check report that the instance no longer accepts new traffic.
- The two-second wait is illustrative; real deployments should tune it to infrastructure convergence times.
- `Shutdown(ctx)` waits up to 20 seconds for active requests.
- If the deadline expires, `Close()` forcefully closes remaining connections.
- The `serveErr` channel lets the main goroutine observe the return value of `ListenAndServe()`.

In production applications, manage WebSockets, hijacked connections, background goroutines, and external dependencies explicitly. `Shutdown()` does not replace closing those components. Also ensure handlers do not depend on resources closed before requests finish.

## 8. Stopping Worker Pools and Work Queues

Many servers do not process requests directly inside connection-accepting goroutines. They push jobs onto worker pools, channels, or message brokers. On shutdown, stopping the listener alone is not enough: jobs may remain in queues or consumers may keep pulling messages.

A sensible sequence for a worker pool:

1. Stop accepting new requests from the network.
2. Stop enqueuing new jobs.
3. Mark the queue as draining and let workers finish already-queued items.
4. Wait for workers to finish within a bounded timeout.
5. On expiry, cancel remaining work per policy and record unfinished tasks.
6. Close channels/queues and release resources.

With message brokers, consumers should stop fetching new messages first, while only ACKing messages that finished processing and persisted state. If the process dies before ACK, the broker can redeliver the message. Handlers should therefore be idempotent or deduplicated. Never ACK immediately upon receiving a message before work completes, or the broker will assume the message succeeded.

With in-memory queues, decide whether unprocessed items are discarded, persisted durably, or handed off to another instance. Graceful shutdown can only finish work the application holds and has time to complete.

## 9. Order of Closing Dependent Resources

Servers commonly use resources beyond sockets: database pools, cache clients, message brokers, telemetry exporters, async loggers, and worker pools. Closing them in the wrong order can fail the final requests.

A practical rule:

- First stop accepting new work.
- Keep needed dependencies alive while running requests finish.
- Stop workers/consumers and wait for their tasks to end.
- Flush pending logs, metrics, and traces.
- Finally close database pools, broker clients, cache clients, and background resources.

For example, closing the database pool the moment SIGTERM arrives while an HTTP handler is still running causes that handler's final query to fail. Conversely, keeping queue consumers pulling messages after the database closes makes every new message fail.

Exact ordering follows the application's dependency graph. Identify which components depend on which to finish a unit of work, then tear down in reverse startup order or dependency order.

## 10. Overall Deadlines and Platform Stop Windows

Graceful shutdown requires an overall deadline. If every component runs its own independent wait timeout without sharing a budget, total stop time can exceed what the container runtime or service manager grants.

Suppose a deployment environment gives a process 30 seconds to stop. An application could budget:

| Phase | Illustrative Duration |
|---|---:|
| Update readiness and wait for traffic propagation | 5 seconds |
| Finish in-flight requests | 18 seconds |
| Stop workers and flush telemetry | 4 seconds |
| Buffer for closing resources | 3 seconds |
| **Total** | **30 seconds** |

This is only a budgeting example. Measure actual request durations, load-balancer update intervals, and dependency teardown times to choose real values. Every step's deadline must fit within the overall budget rather than resetting a fresh full timeout per step.

In Kubernetes, when a Pod terminates, kubelet executes any `preStop` lifecycle hook and sends the termination signal to container processes; the termination grace period starts counting when termination begins. Readiness and EndpointSlices are also updated to redirect traffic. Because steps can run concurrently and propagate with delay, applications must handle SIGTERM properly and fit drain durations inside `terminationGracePeriodSeconds`. Do not assume `preStop` always finishes after SIGTERM or that each phase gets the entire grace period separately.

With systemd, `TimeoutStopSec` governs how long a service gets before systemd escalates to stronger termination signals per configuration. With other container runtimes, check their stop-timeout policies. Application and platform must share one consistent time budget.

## 11. Common Mistakes During Shutdown

- **Closing only the listener:** already-accepted connections can keep sending new requests or hold incomplete requests.
- **Flipping readiness too late:** load balancers keep routing traffic while the server closes sockets.
- **Closing dependencies too early:** final handlers fail to write to the database, publish messages, or flush logs.
- **No deadline:** a single slow client or hung handler keeps the process alive indefinitely.
- **Deadline shorter than normal processing time:** valid requests are routinely aborted during deploys.
- **Forgetting long-lived connections:** WebSockets, HTTP/2 streams, tunnels, and custom TCP connections need dedicated drain logic.
- **Canceling contexts too early:** every running request aborts the instant a signal arrives, defeating graceful completion.
- **ACKing messages too early:** unpersisted work gets marked complete and lost when the process exits.
- **Ignoring a second shutdown signal:** operators send a second signal yet the app keeps waiting indefinitely. You can define a second signal to trigger immediate force-close.
- **No observability during shutdown:** no visibility into which request stalled exit, which worker stayed busy, or which dependency failed to close.

## 12. Observing and Testing Graceful Shutdown

Treat shutdown as a measurable operational flow. Useful telemetry includes:

- Timestamp of signal receipt and process exit.
- Number of active requests when draining started.
- Counts of requests completed, failed, or canceled by deadline.
- Open TCP, HTTP keep-alive, HTTP/2 stream, and WebSocket counts.
- In-flight messages, unACKed messages, and active workers.
- Teardown duration per dependency and flush errors.

Test these scenarios explicitly:

1. Send a short request and then SIGTERM; verify the response completes.
2. Send a long request and SIGTERM mid-flight; verify it completes within the deadline.
3. Send new connections while the instance is draining; verify it stops accepting or rejects per policy.
4. Keep an open keep-alive or WebSocket connection; verify protocol-compliant closing behavior.
5. Make one handler exceed the deadline; verify the server escalates to force-close and exits.
6. Simulate a slow database/broker close; verify total time stays within budget.
7. Send SIGTERM twice; verify the second-signal policy executes.

On Linux, `ss -tanp` shows TCP sockets and `journalctl` or application logs capture shutdown timestamps. For HTTP, use test clients holding requests longer than normal and inspect client responses. Always verify from the client side too, because server logs stating a handler finished do not prove the client received the full response.

## 13. Illustrative Scenario

An API service runs three instances behind a load balancer. Each instance has an HTTP server, worker pool, and database connection pool. A rolling deployment replaces instances one by one.

If processes are killed immediately, active requests on the replaced instance fail. If an instance keeps receiving new requests right up until exit, the queue needing draining grows continuously.

A clean shutdown flow:

1. The instance flips readiness to false.
2. Service discovery/load balancer removes the instance from active endpoints.
3. After the measured propagation delay, the instance stops accepting new connections.
4. The HTTP server waits for current requests to finish within the deadline.
5. The worker pool stops accepting new jobs and finishes running jobs.
6. Once HTTP handlers and workers have stopped, the app flushes telemetry and closes the database pool.
7. If the overall deadline expires, the app logs remaining work, force-closes connections, and exits.

To validate, operations runs requests of varying durations during rolling upgrades, tracking error rates, request latencies, active requests, and total shutdown time. If errors spike, determine whether new requests still reached the draining instance, long requests exceeded the deadline, or a dependency closed too early.

## 14. Key Takeaways

Graceful shutdown coordinates the lifecycles of listeners, connections, requests, workers, and dependencies. A server must signal that it is leaving rotation, grant accepted work time to finish, close resources in dependency order, and enforce an overall deadline. TCP FIN and closing sockets cover only part of the connection lifecycle; the application must still decide which tasks completed, which may retry, and how clients are notified.

Good shutdown design begins with explicit server states and deadlines. Test under realistic load, including slow requests and long-lived connections, so deployments and scale-downs never turn into service outages.

## Self-Check Questions

1. At which steps does graceful shutdown differ from immediate shutdown?
2. Why is closing the listening socket alone insufficient to finish all in-flight requests?
3. How do readiness and liveness differ during draining?
4. Why must HTTP/2, WebSockets, and keep-alive connections be accounted for when stopping a server?
5. What does Go's `http.Server.Shutdown(ctx)` do when the context expires, and why might `Close()` be needed?
6. How should message queue consumers handle ACKs to avoid losing work?
7. Why must sub-step deadlines fit inside the platform's overall stop deadline?
