# Graceful Server Shutdown and Draining In-Flight Data

A network server must not only start properly, it must also stop properly. When a process is terminated while receiving requests, executing business logic, or sending responses, closing sockets abruptly can lose queued data, cut off responses mid-stream, and leave clients uncertain whether operations executed. **Graceful shutdown** is the process of stopping new work intake, giving in-flight work an opportunity to finish, flushing necessary data, and releasing resources within a bounded time window.

TCP and UDP require different shutdown approaches. TCP has connections and per-peer state; a server can stop accepting new connections and then drain already accepted ones. UDP has no `accept()` or per-client transport connection; a server must stop receiving new datagrams, handle datagrams already queued, and finish or cancel in-flight tasks according to application policy.

This lesson covers the shutdown lifecycle, coordinating listeners, workers, and queues, using FIN/half-close, handling pending UDP datagrams, shutdown deadlines, OS signals, and verification to avoid data loss or hung processes.

## 1. Why is graceful shutdown needed?

Servers frequently need to stop for new deployments, configuration changes, maintenance, autoscaling, node draining, or error recovery. Abruptly killing a process can cause:

- Clients actively sending requests to experience connection resets or mid-stream closes.
- Business operations completed on the server whose responses were not fully sent, leaving clients unaware of outcomes.
- Workers that pulled a datagram from a socket without finishing processing.
- Internal queues still holding unexecuted work.
- Unflushed logs, metrics, or buffered data.
- Connection pools, file descriptors, timers, and threads not released cleanly.

Graceful shutdown establishes a window for the server to finish what can be finished. The procedure still requires a hard bound: if a request hangs or a peer stops responding, the server cannot wait forever. Once the deadline expires, it transitions to forced shutdown and records incomplete work.

### Two goals to balance

1. **Integrity:** accept no new work after shutdown begins; finish in-flight responses and work where feasible.
2. **Termination:** the process must exit before the orchestrator/supervisor deadline, even with uncooperative clients or workers.

Graceful does not guarantee every request succeeds. It is a controlled stopping protocol with clear accounting for completed, cancelled, and timed-out work.

## 2. General shutdown lifecycle

A common sequence consists of these phases:

1. **Initiate stop:** receive a signal or admin command; transition server state to `DRAINING`.
2. **Stop new work intake:** remove the server from service discovery/load balancers and close the listener or stop the datagram receive loop.
3. **Block new admission:** reject new requests at the application layer even if older TCP connections remain open.
4. **Drain in-flight work:** wait for requests, handlers, workers, and queues to finish within the time budget.
5. **Flush and close communication:** send remaining responses, complete application protocol closure, and close sockets by rule.
6. **Release resources:** stop timers, schedulers, thread pools, client pools, logs, and dependent resources.
7. **Terminate process:** if the deadline expires, cancel remaining work by policy and record exact counts of unfinished tasks.

~~~text
                 RUNNING
                    |
           receive shutdown command
                    |
                    v
                 DRAINING
                    |
       +------------+-------------+
       |                          |
  stop new intake           drop readiness
       |                          |
       +------------+-------------+
                    |
                    v
         wait for requests / workers / queues
                    |
          +---------+---------+
          |                   |
      completed        deadline expires
          |                   |
          v                   v
      FLUSH/CLOSE        FORCE STOP
          |                   |
          +---------+---------+
                    |
                    v
                 STOPPED
~~~

Phases can run in parallel with proper synchronization. For example, removing readiness from the load balancer can happen alongside closing the local listener. However, there must be a clear state transition point so new requests do not slip in after draining starts.

## 3. Distinguishing readiness and liveness

In environments with orchestrators or load balancers, readiness and liveness play distinct roles:

- **Readiness:** whether the server is ready to accept new requests.
- **Liveness:** whether the process is still alive and capable of continuing.

When graceful shutdown begins, servers typically flip readiness to false first so the orchestrator stops sending new traffic. Liveness can remain true while draining because the process is still healthy and finishing current requests.

If liveness turns false too early, the orchestrator may restart or kill the process before draining finishes. If readiness stays true too long, the load balancer continues routing new requests while the server is closing listeners or tearing down workers.

### Avoiding races when draining from a load balancer

Readiness changes do not propagate instantaneously everywhere. Health checkers, service discovery, and load balancers may take time to update. Therefore, the server should:

1. Mark readiness false.
2. Allow the orchestrator a suitable propagation/drain window if required by the architecture.
3. Stop accepting new connections or requests locally.
4. Still properly handle requests that arrived before the update took effect.

This wait must fit inside the overall shutdown budget. Avoid sleeping for an arbitrary long fixed duration without checking state or deadlines.

## 4. Stopping a TCP server: stop accepting, keep existing connections

A TCP server usually has one listening socket and many accepted sockets:

~~~text
Client A ---- TCP connection A ----+
                                   |
Client B ---- TCP connection B ----+---- Server
                                   |       |
Client C ---- TCP connection C ----+   Listening socket
                                           |
                                      accept loop
~~~

The listening socket receives new connection requests. Each `accept()` creates a separate socket for exchanging data with a client. On shutdown:

- Close or cancel the listening socket so no new connections arrive.
- Stop the accept loop and spawn no new handlers.
- Keep valid accepted sockets alive so in-flight requests can finish.
- After draining finishes, close accepted sockets according to the protocol.

Closing the listener does not automatically close all existing accepted sockets. This is crucial so active clients are not disrupted merely because the server stopped accepting new connections.

### Listener and admission gate

A race can happen between the accept loop and the shutdown signal: a connection might just be accepted right as the server switches to `DRAINING`. Thus, do not rely solely on closing the listener. Handlers or the coordinator must verify admission state before starting new requests.

A simple pattern:

~~~text
on_accepted_connection(connection):
    if server_state != RUNNING:
        reject_or_close(connection)
        return

    register_active_connection(connection)
    start_connection_handler(connection)
~~~

In multithreaded implementations, checking state and registering the connection must be synchronized with transitioning to `DRAINING`. If you check state and register without a lock or atomic mechanism, shutdown might observe an active count of 0 and proceed while a new handler was just spawned.

A safe approach uses an admission gate: the "check open and increment active count" action must be atomic with "close gate." Once the gate closes, no new handler can be admitted as active work.

## 5. Draining in-flight requests on TCP

A TCP connection can be long-lived and carry multiple requests. With HTTP/1.1, one connection can be reused for sequential requests; HTTP/2 carries multiple concurrent streams on one connection. Closing connections immediately upon shutdown can interrupt multiple active requests.

The server must know what unit of work it is draining:

- In-flight requests.
- Active streams.
- Connections with active requests or responses.
- Background tasks spawned by requests.

Counting connections alone is insufficient if one connection carries multiple streams or requests. With multiplexed protocols, track active streams/requests and stop admitting new streams once state transitions.

### Example admission and active request counter

~~~text
begin_request():
    lock(admission)
    if state != RUNNING:
        unlock(admission)
        return REJECT

    active_requests += 1
    unlock(admission)
    return ACCEPT

finish_request():
    lock(admission)
    active_requests -= 1
    signal_if_zero(active_requests)
    unlock(admission)

begin_shutdown():
    lock(admission)
    state = DRAINING
    unlock(admission)
~~~

This pseudocode illustrates the principle. Real code must handle exceptions so `finish_request` is always called, using `finally`/`defer` or resource-management scopes. If a handler aborts without decrementing the counter, shutdown could wait forever even though the request ended.

### New requests on existing connections

Once the server enters `DRAINING`, a client might still hold an open TCP connection and send another request. The server should respond per protocol:

- Reject new requests with an appropriate response if the protocol supports it.
- Signal "server shutting down" or "retry elsewhere" if defined.
- With HTTP, send appropriate response status and headers so clients do not reuse the connection.
- Once the final response is sent, close the connection cleanly.

Never silently read a new request and discard it, as the client may wait until timeout.

## 6. FIN, half-close, and orderly TCP closing

TCP supports closing each direction independently. Sending FIN signals that no more bytes will be sent in that direction. The other side can still send data in the reverse direction until its side closes as well.

~~~text
Server                                      Client
  |                                           |
  |----------- response bytes -------------->|
  |                                           |
  |---------------- FIN -------------------->|
  |                                           |
  |<--------------- ACK ---------------------|
  |                                           |
  |<----------- final data (if any) ----------|
  |<--------------- FIN ---------------------|
  |                                           |
  |---------------- ACK -------------------->|
  |                                           |
~~~

FIN does not mean "immediately discard all data." TCP preserves byte order; bytes sent before FIN continue processing in sequence space. The application must finish writing responses and flush upper-layer buffers before closing the send direction.

In Java, `Socket.shutdownOutput()` sends EOF on the outbound direction while still permitting reads from the peer. In POSIX APIs, `shutdown(fd, SHUT_WR)` serves the same role. `close()` releases the socket and usually ends both directions once closing completes; exact timing and remaining data handling depend on the API and socket state.

### Suggested closing order

1. Stop accepting new requests on the connection.
2. Complete in-flight requests/responses.
3. Flush application buffers, serializers, and TLS if present.
4. Send FIN or shut down the send direction when the protocol is done.
5. If the protocol expects final bytes from the peer, continue reading for a bounded window.
6. Close the socket upon completion or deadline expiry.

Never call `shutdownOutput` before the final response is completely written. Closing output too early can cause the client to hit EOF before receiving the full response.

### Note on TLS

With TLS, closing the TCP socket does not replace TLS `close_notify`. TLS has its own session-closure alert to indicate application data ended cleanly. The TLS library must be instructed to close/flush via its API before closing the underlying TCP socket. Closing TCP abruptly can make the peer treat the TLS stream as truncated or report a read error.

## 7. Stopping a UDP server: no accept to drain

UDP has no listening connections or per-client accepted sockets. A single UDP socket bound to a port can receive datagrams from many peers. Thus, graceful UDP shutdown focuses on:

- Stopping receipt of new datagrams from the socket.
- Identifying which datagrams were already received and queued.
- Completing or cancelling active handlers.
- Sending responses for admitted requests if deadline permits.
- Stopping workers and closing the socket.

~~~text
Peer A ---- UDP datagram ----+
Peer B ---- UDP datagram ----+---- UDP socket
Peer C ---- UDP datagram ----+         |
                                      receive loop
                                          |
                                      work queue
                                          |
                                    worker pool
                                          |
                                      response
~~~

Because there is no per-peer transport connection state, the server cannot count "open UDP connections" the TCP way. If the application maintains custom UDP sessions, it can track application-layer sessions, which are defined by the protocol itself.

### Stopping intake and handling queued datagrams

When shutdown starts, the receive loop must stop pushing new datagrams into the queue. Datagrams already received and owned by the queue should follow policy:

- Finish already-received requests if sufficient time remains.
- Discard stale or low-value telemetry datagrams.
- Reject/cancel unstarted work if the remaining deadline is insufficient.
- Record metrics and logs for datagrams dropped during shutdown.

Closing the UDP socket can cause a blocking receive call to fail with a socket error. That is a common way to wake a blocked receive loop on shutdown. With NIO, `Selector.wakeup()` or an equivalent cancellation mechanism lets the event loop exit cleanly.

Do not let workers keep pulling endlessly from the queue after entering `DRAINING`. Close admission first, then drain the queue until empty or the deadline expires.

### Sending UDP responses after receiving requests

If a datagram was already received and a handler is building a response, the server can send the response before closing the socket. However, UDP does not guarantee the response reaches the client. If responses are critical, the application protocol needs ACKs, request IDs, retries, and deduplication. Graceful shutdown only gives the server a chance to transmit the datagram; it adds no delivery guarantee.

## 8. Queues and worker pools need stopping rules

Many servers use a queue between the I/O loop and workers:

~~~text
Socket receive
      |
      v
Bounded work queue
      |
      +------> Worker 1
      +------> Worker 2
      +------> Worker 3
      |
      v
Response queue / socket send
~~~

A proper shutdown must explicitly decide:

1. Does the queue accept more work after entering `DRAINING`?
2. Is work already sitting in the queue completed?
3. Are currently running workers allowed to finish?
4. Where are generated but unsent responses held?
5. When the deadline expires, is unstarted work dropped, persisted durably, or handed off elsewhere?

Queues should have bounded capacity. If queues are unbounded, the server can accumulate too many requests before shutdown and fail to drain within the allotted window. Bounded queues support admission control and cap remaining work.

### Sentinels or cancellation

Some worker pools use sentinel items to tell workers to stop after finishing all items ahead of the sentinel. This works when the queue is closed and no producers remain. If multiple producers can still enqueue, sentinels do not guarantee workers saw all work.

Another approach uses shared cancellation tokens or contexts. Once shutdown begins, workers stop pulling new tasks; running tasks check cancellation at safe checkpoints. Not every operation can cancel instantly: committing transactions or durable writes need their own consistency rules.

### Workers must complete accounting

If the queue tracks an unfinished-task count, every dequeued item must be marked finished whether processing succeeds or fails. If an exception skips decrementing, shutdown waiting for an empty queue may never finish.

Use `finally`/`defer` or task-management APIs to guarantee accounting updates. Record task outcomes as completed, failed, or cancelled rather than decrementing counters silently without status.

## 9. Shutdown deadlines and two-phase stopping

Never wait on requests indefinitely. Upon receiving a shutdown signal, establish an absolute deadline using a monotonic clock:

~~~text
shutdown_deadline = monotonic_now() + grace_period
remaining = shutdown_deadline - monotonic_now()
~~~

All drain steps share the remaining time budget. For example, if the total grace period is 30 seconds and readiness propagation took 5 seconds, only 25 seconds remain for requests and workers.

A common strategy uses two phases:

**Graceful phase:** close admission, drain requests/queues, flush responses, and close connections within the allotted time.

**Forced phase:** once the deadline expires, cancel remaining tasks, close sockets, shut down executors, and exit the process. Log/record metrics indicating how many requests or datagrams remained unfinished.

~~~text
shutdown()
    |
    v
close_admission()
    |
    v
stop_accepting_or_receiving()
    |
    v
wait_until_idle(deadline)
    |
    +---- idle before deadline ----> flush_and_close()
    |
    +---- deadline expires --------> cancel_remaining()
                                      close_resources()
    |
    v
exit
~~~

The application's grace period must be shorter than the maximum time allowed by the orchestrator or process supervisor before a forced kill. If the app sets a 60-second grace period while the orchestrator only waits 30 seconds, the last 30 seconds will never run.

### Multiple shutdown signals

Applications should handle repeated signals systematically:

- The first signal initiates graceful shutdown.
- Subsequent signals may shorten the wait or trigger forced shutdown, depending on operational policy.
- Do not launch multiple parallel shutdown threads that double-close resources.
- The shutdown function should be idempotent: calling it multiple times must not corrupt state or resources.

## 10. Pseudocode example for a server with TCP and UDP

A single process may serve both TCP and UDP. Both I/O paths stop separately yet share the same deadline:

~~~text
begin_shutdown(grace_period):
    deadline = monotonic_now() + grace_period
    state = DRAINING
    readiness = false

    # TCP
    close_tcp_listener()
    stop_accept_loop()
    reject_new_requests_on_existing_connections()

    # UDP
    stop_udp_receive_loop()
    close_udp_admission()

    # Already admitted work
    close_work_queue_for_new_items()
    while active_tasks > 0 or queue_not_empty():
        remaining = deadline - monotonic_now()
        if remaining <= 0:
            break
        wait_for_progress(min(remaining, short_interval))

    if active_tasks == 0 and queue_empty():
        flush_application_output()
        perform_protocol_close_for_tcp_connections()
        close_udp_socket()
        stop_workers()
        close_client_pools()
        state = STOPPED
        return

    cancel_remaining_tasks()
    close_all_tcp_connections()
    close_udp_socket()
    stop_workers_now()
    record_incomplete_work()
    state = STOPPED
~~~

This is an illustrative structure. In real code, never read `active_tasks` and `queue_not_empty` without synchronization; never block the event loop; never close sockets in use by workers without cancellation rules; and ensure deadlines propagate to downstream I/O calls.

## 11. Java example: shutdown hook and ExecutorService

Java allows registering a shutdown hook to get an opportunity to clean up resources when the JVM exits normally:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    server.beginDrain();
    server.closeListener();

    executor.shutdown();
    try {
        if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }

    server.closeRemainingConnections();
}));
~~~

This example illustrates structure only. In real applications:

- `beginDrain` must close admission before waiting on workers.
- `closeListener` must stop the accept loop and spawn no new handlers.
- `ExecutorService.shutdown()` stops accepting new tasks while letting submitted tasks continue.
- `awaitTermination` waits within a time bound.
- `shutdownNow()` only interrupts running tasks and returns queued tasks; it does not guarantee every task stops immediately.
- `closeRemainingConnections` must track active sockets and close them after draining or deadline expiration.

Shutdown hooks do not run when a process is forcefully killed, loses power, or suffers a severe runtime crash. Therefore, critical business data requires storage-layer durability/transactions rather than relying on shutdown hooks to persist writes.

## 12. Go example: signals and HTTP server

In Go, `http.Server` provides `Shutdown(ctx)` to stop accepting new connections and wait for active connections to finish within the context deadline. Example:

~~~go
srv := &http.Server{
    Addr:    ":8080",
    Handler: handler,
}

go func() {
    if err := srv.ListenAndServe(); err != nil &&
        err != http.ErrServerClosed {
        log.Printf("server error: %v", err)
    }
}()

sigCtx, stop := signal.NotifyContext(
    context.Background(),
    os.Interrupt,
    syscall.SIGTERM,
)
defer stop()

<-sigCtx.Done()

ctx, cancel := context.WithTimeout(
    context.Background(),
    25*time.Second,
)
defer cancel()

if err := srv.Shutdown(ctx); err != nil {
    log.Printf("graceful shutdown timed out: %v", err)
    _ = srv.Close()
}
~~~

HTTP server `Shutdown` carries HTTP- and TCP-layer semantics: it closes listeners, closes idle connections, and waits for active connections to become idle. If the context expires, the application can call `Close` to force-close connections. Running handlers should also observe the request context to cancel downstream work when appropriate.

If a server also uses separate UDP sockets, manage the receive loop, queues, and workers explicitly. `http.Server.Shutdown` does not stop an independent UDP service running in the same process.

## 13. Operating system signals and orchestrators

On Unix-like systems, `SIGTERM` is commonly used to request orderly process termination. `SIGINT` usually comes from interactive interruption. `SIGKILL` cannot be caught or handled; the process gets no chance to run cleanup.

On Windows, service or console process stopping mechanisms differ from Unix signals. Runtimes/frameworks may translate SCM stop controls or console control events into shutdown callbacks. Use platform APIs rather than assuming `SIGTERM` has identical semantics across operating systems.

In Kubernetes or similar orchestrators, the sequence typically includes:

- The Pod/container is marked terminating.
- The orchestrator begins stopping new traffic or updating endpoints.
- A `preStop` hook may run.
- The runtime sends a termination signal, typically `SIGTERM` on Linux containers.
- The process gets a termination grace period before being forcefully killed.

Applications must include `preStop` duration and endpoint propagation time inside the shutdown budget. Do not wait until `SIGTERM` arrives to drop readiness if the architecture needs time for load balancers to update.

## 14. TCP/UDP scenarios requiring distinct handling

| Scenario | TCP server | UDP server |
|---|---|---|
| Stop new intake | Close listener, stop accept, and close request admission | Stop receive loop and close datagram admission |
| In-flight work | Track requests/streams on accepted connections | Track handlers for already-received datagrams |
| Clients still sending | Reject new requests or close connections per protocol | New datagrams may be dropped or unread once intake stops |
| Completing responses | Flush streams, handle FIN/half-close, and TLS `close_notify` if used | Send response datagrams if deadline remains; no delivery guarantee |
| Active work counting | Connections, requests, or streams; use the right unit | Tasks, queue items, or app sessions; do not count UDP connections |
| Stopping receive I/O | Close listener or cancel accept; accepted sockets managed separately | Close socket or wake selector to exit receive loop |
| Forced stop | Close remaining accepted sockets | Drop remaining queued/unprocessed datagrams, close socket, and record loss |

A UDP application with session logic can send a `SERVER_SHUTTING_DOWN` message or ask clients to switch peers, though that is protocol-specific. UDP has no `FIN` to notify all clients of session closure.

## 15. Observing drain progress

Do not merely log "shutdown started" and "shutdown complete." You need to know what the server is waiting for and whether it is making progress.

Useful metrics:

- Shutdown start time and elapsed duration.
- Readiness state and open listener count.
- Active TCP connections, requests, or streams.
- Received but unprocessed UDP datagrams.
- Queue length and busy worker count.
- Responses waiting to be flushed or sent.
- Counts of completed, failed, cancelled, and timed-out tasks.
- Drain duration percentiles across deployments.

Logs should capture shutdown reason, deadline, remaining request counts per phase, and reasons for escalating to forced shutdown. Avoid logging sensitive payloads; log request IDs, statuses, and error types.

### Diagnosing with system tools

On Linux:

~~~bash
ss -ltnp
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
ss -lunp
~~~

These commands inspect TCP listeners, active connections, closing states, and bound UDP sockets. Prolonged `CLOSE-WAIT` counts can suggest the application failed to close sockets after receiving peer `FIN`. Rising `TIME-WAIT` is not automatically an error; evaluate connection churn rates and which side initiated active close.

In Wireshark, useful filters:

~~~text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.flags.syn == 1 && tcp.flags.ack == 0
udp.port == 9000
~~~

Correlate packet captures with application logs:

- Server sends `FIN` after final response: sign of orderly TCP closure.
- Server sends `RST` before response completes: connection may have closed abruptly or socket was aborted.
- Client sends a new request after server entered `DRAINING`: check admission gate and rejection responses.
- UDP datagrams arrive after the receive loop stopped: determine whether packets dropped at kernel, firewall, or because no receive socket remained.

Packet captures do not tell whether workers finished business logic. Application-layer metrics and logs are needed to confirm processing state.

## 16. Testing graceful shutdown

A shutdown sequence should be tested as a functional flow, not merely checked for exit code 0.

Scenarios to include:

1. Stopping while the server is idle.
2. Stopping while a short TCP request is running.
3. Stopping while a large TCP response is being written.
4. Stopping while a TCP client holds an idle connection.
5. Stopping while HTTP/2 has multiple active streams.
6. Stopping while UDP datagrams sit in the queue.
7. Stopping while a worker is slow or hung.
8. Stopping when a peer loses network connectivity or stops reading responses.
9. Sending two shutdown signals in succession.
10. Grace period expiring and verifying forced shutdown releases resources.

Passing criteria:

- No new work admitted after admission closes.
- Admitted work finishes with a clear completed, failed, or cancelled outcome.
- Completed responses flush before TCP connections close.
- Sockets and workers do not leak after the process stops.
- Shutdown always finishes within the configured deadline.
- Metrics/logs accurately report unfinished requests and datagrams.

For operations with side effects, test the case where the server commits successfully yet the response never reaches the client. Clients may retry after reconnecting; request IDs or idempotency keys must prevent executing the operation twice.

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Closing all TCP sockets immediately on SIGTERM | In-flight requests are severed and clients lose outcomes | Stop accepting first, drain accepted connections, then close |
| Closing only the listener without blocking new requests on existing connections | Clients keep sending new requests over persistent connections | Enforce an admission gate at request/stream level |
| Waiting for active count to reach 0 without synchronizing handler registration | Race lets new handlers appear after server thought it was idle | Close admission and register work under the same synchronization |
| Waiting on workers indefinitely | Process fails to exit when a task hangs | Use a deadline and forced phase |
| Closing TLS socket without sending TLS `close_notify` | Peer may treat the stream as truncated | Close and flush the TLS layer before closing the underlying TCP socket |
| Treating UDP like TCP with multiple connections | Tracking the wrong unit of work | Drain datagram queues, handlers, and application sessions |
| Stopping UDP receive while forgetting the queue | Already-received datagrams go unprocessed or silently dropped | Define queue drain/cancel policies |
| Calling `shutdownNow` and assuming every thread stops immediately | Tasks ignoring interrupts keep running | Design cooperative cancellation and bounded timeouts |
| Relying on shutdown hooks to save business data | Hooks do not run on crashes or forced kills | Use transactions and durable storage in the request flow |
| Grace period longer than orchestrator allows | Process gets killed before drain completes | Coordinate application deadlines with the termination grace period |

## 18. Implementation workflow

When adding graceful shutdown to a TCP/UDP server, follow this order:

1. **Define states:** `RUNNING`, `DRAINING`, and `STOPPED`; define behavior for repeated shutdown commands.
2. **Create an admission gate:** every new request/stream/datagram must pass the gate before counting as admitted work.
3. **Drop readiness:** signal orchestrators to stop routing new traffic and budget propagation time in shutdown.
4. **Stop work intake:** close TCP listeners, stop UDP receive loops, and stop producers from enqueuing new items.
5. **Track active work:** count requests, streams, datagram handlers, and background tasks; ensure accounting in `finally`/`defer`.
6. **Drain with a deadline:** wait for queues and active work within remaining time; cancel work that cannot finish in time.
7. **Complete protocol closure:** flush responses, TLS `close_notify`, TCP FIN/half-close, or UDP responses per policy.
8. **Release resources:** close sockets, channels, executors, timers, connection pools, and loggers in dependency order.
9. **Forced phase:** when the deadline expires, close remaining items and record unfinished work counts.
10. **Test and observe:** test active requests, dropped peers, full queues, repeated signals, and expired deadlines.

## 19. Key takeaways

- Graceful shutdown stops new work intake, drains admitted work, flushes data, and releases resources within a finite deadline.
- Readiness should turn false when stopping begins; liveness can remain true while the process drains.
- For TCP, closing the listening socket stops new accepts without closing accepted connections. Block new requests/streams on open connections.
- FIN ends one send direction; flush responses and TLS `close_notify` before closing the underlying TCP socket.
- For UDP, there is no per-peer accept or FIN. Stop the receive loop, drain or cancel the datagram queue, and finish running handlers per policy.
- Queues and workers need admission control, bounded capacity, cancellation, and reliable accounting.
- All phases share a single shutdown deadline; on expiration, execute an explicit forced phase.
- Shutdown hooks and `SIGTERM` are only cleanup opportunities during normal exit; they do not replace data durability.
- Count requests, streams, datagram handlers, and queue items accurately; connection count alone cannot represent active work.
- Logs/metrics must reveal drain duration, completed work, cancelled work, and forced-shutdown reasons.

### Self-check

1. Why does closing a TCP listening socket not automatically disrupt existing accepted connections?
2. A client holds an HTTP persistent connection and sends a new request after the server enters `DRAINING`. How should the admission gate handle this?
3. How does `FIN` differ from `RST`, and why must responses be flushed before closing the send direction?
4. With TLS over TCP, why must the TLS layer be closed before closing the TCP socket?
5. A UDP server has no accepted connections. During shutdown, what kinds of work need to be drained or cancelled?
6. Why can closing a UDP socket help wake up a blocked receive loop?
7. If a worker queue has 20 items and 3 busy workers, what decisions must the server make when only 2 seconds remain in the grace period?
8. Why must the active request counter be synchronized with closing admission?
9. Distinguish readiness from liveness while a server is draining.
10. If a server commits a transaction yet shuts down before the response reaches the client, what mechanism lets the client retry safely?
