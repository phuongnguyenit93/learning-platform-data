# Limiting Open Connections and Connection Accept Queues

## 1. Network Connections Are Also Finite Resources

A server can accept many concurrent TCP connections, but each held connection typically consumes multiple resources: a socket/FD or handle, kernel memory for TCP state and buffers, Java objects, application buffers, TLS state, and a processing thread or task. If connection count grows unbounded, the process can exhaust file descriptors, run out of memory, increase context switching, or overload downstream dependencies.

The TCP listen backlog is a kernel-level queue for connections waiting for the application to accept. It helps absorb short bursts when incoming connection rates exceed the accept rate. Backlog is not a limit on total connections already accepted by the application, nor does it replace application-level admission control.

In the RUNTIME_RESOURCE_MANAGEMENT module, connection limits must be budgeted alongside FDs, threads, heap/off-heap memory, socket buffers, connection pools, CPU, and container limits. This lesson focuses on:

- The lifecycle of a TCP connection from SYN through accept to close.
- Distinguishing active connections, the accept queue, and the SYN backlog.
- How listen backlog is bounded by the kernel.
- How to bound the number of connections held by the application.
- Budgeting sockets/FDs/memory per process, replica, and host.
- Combining the accept loop with a bounded executor, virtual threads, and admission control.
- Handling overload, timeouts, shutdown, and queue observability.

## 2. Lifecycle of an Inbound TCP Connection

An inbound TCP connection goes through the following high-level stages:

1. The client sends a SYN to the server's address and port.
2. The server kernel processes the handshake request and sends SYN-ACK.
3. The client sends ACK to complete the handshake.
4. The established connection is placed in the accept queue per OS semantics.
5. The server calls accept() and receives a socket representing the connection.
6. The application handles the protocol, reads/writes data, and holds the socket for as long as needed.
7. One side closes the connection; TCP transitions through closing states and releases resources per protocol.

Crucially, a connection may have already completed the TCP handshake before the application calls accept(). It sits waiting in the kernel accept queue. Once accept() returns, the application owns the new socket and must close it when the session ends.

### 2.1. Listener and Accepted Socket Are Two Different Resources

A server typically holds one listening socket bound to a local address/port. Each successful accept returns a separate socket from the kernel for that connection.

A single listener can serve thousands of accepted sockets. The listener does not turn into a client socket; it continues waiting to accept subsequent connections.

Within a process, the listener and each accepted socket typically consume separate descriptors/handles. Therefore, the FD budget must account for listeners, accepted sockets, outbound sockets, and other files/pipes.

### 2.2. Established Does Not Mean the Application Is Processing

At least three groups must be distinguished:

- Connections waiting to complete the handshake.
- Connections already established but still sitting in the accept queue.
- Connections already accepted where the application holds the socket.

These groups consume resources in different places. If the accept queue grows, the accept loop may be slow or blocked. If accepted connections grow, the application may be holding too many sessions, tasks, or sockets. If the SYN queue grows, the issue may lie in the handshake, network, or a SYN flood.

## 3. Listen Backlog and Accept Queue

When a server calls listen(), it asks the kernel to place the socket in a listening state and supplies a backlog value. Backlog represents the requested maximum capacity for connections that have completed the handshake and are waiting for the application to accept, per OS semantics.

On Linux, the listen() backlog parameter bounds the queue of established connections awaiting accept. The effective value is capped by net.core.somaxconn. If the application requests more than somaxconn, the kernel caps it to the configured limit.

### 3.1. Backlog Is Not Max Connections

Suppose the backlog is 256. That does not mean the server can only have 256 TCP connections. Once accept() runs, the socket leaves the accept queue and is held by the application. The server can hold thousands of accepted connections if FDs, memory, CPU, and application limits allow.

Conversely, a server might set max active connections to 500 while backlog is only 64. When the accept loop temporarily falls behind, a burst can fill the accept queue even though the application has not reached 500 active connections.

These limits serve different purposes:

| Limit | What It Protects | When the Threshold Is Reached |
|---|---|---|
| Listen backlog | Established connections awaiting accept in the kernel | New connections may be delayed, retransmitted, dropped, or fail depending on OS/kernel |
| Max accepted connections | Sockets held by the application | The application must wait, reject, or close new connections |
| Worker/queue capacity | Work processing connections | Tasks are queued, rejected, or processed slowly |
| FD limit | Total descriptors of the process | open/accept/socket calls may fail |
| System socket/kernel budget | Host-wide network resources | Multiple processes may be affected |

### 3.2. Backlog Is a Burst Buffer, Not Throughput

Increasing backlog can absorb a rapid burst of incoming connections while the accept loop is busy. It does not make the server process requests faster and does not increase capacity of databases or HTTP dependencies.

If backlog is too large, clients may wait longer in the queue instead of receiving early overload feedback. Latency increases and kernel resources are held longer. Choose backlog based on expected bursts, accept rate, and latency targets—not just the largest possible number.

## 4. SYN Backlog Differs from Accept Queue

The TCP handshake has incomplete and completed states. On Linux, the incomplete SYN queue is controlled separately from the accept queue.

- The SYN backlog holds connection requests currently in an incomplete handshake state.
- The accept queue holds connections already established and waiting for the application to call accept().

net.ipv4.tcp_max_syn_backlog relates to incomplete connection requests on Linux. net.core.somaxconn caps the listen backlog for completed connections awaiting accept.

SYN cookies may be used by the kernel under certain conditions to reduce state needed for SYN requests. They do not replace application-level limits on accepted connections.

When diagnosing, do not conclude the accept loop is slow solely from high SYN queue numbers. Distinguish handshake/network issues from the application not accepting fast enough.

## 5. Backlog in Java ServerSocket and ServerSocketChannel

Java allows passing backlog when binding a listener:

    ServerSocket server = new ServerSocket(port, backlog);

Or with NIO:

    ServerSocketChannel channel = ServerSocketChannel.open();
    channel.bind(new InetSocketAddress(port), backlog);

Backlog is the requested number of pending connections for the listener. Actual values depend on the OS, network stack, and provider. If backlog is less than or equal to 0, the implementation may use a platform default.

Do not treat the Java parameter as a guarantee that the kernel will allocate that exact number of slots. On Linux, the request may be capped by somaxconn. On other platforms, semantics and limits may differ.

### 5.1. Socket Options Do Not Replace Backlog

SO_RCVBUF and SO_SNDBUF control socket receive/send buffer sizes per OS semantics. They do not set max accepted connections and do not replace listen backlog.

SO_REUSEADDR, SO_REUSEPORT, and keepalive also solve different problems. Do not increase these socket options as a generic fix for a full backlog.

## 6. Limiting Open Connections at the Application Layer

The application needs a dedicated limit on the number of accepted and held sockets. A semaphore, controlled counter, or connection manager can be used.

Example:

    Semaphore connectionSlots = new Semaphore(500);

    if (!connectionSlots.tryAcquire()) {
        rejectConnection();
        return;
    }

    try {
        handleConnection(socket);
    } finally {
        connectionSlots.release();
    }

This example illustrates one slot per connection being handled. In real code, close the socket before returning the slot and ensure the slot is released if the executor rejects the task or the task is canceled before starting.

### 6.1. Does the Permit Represent an Accepted Connection or an Operation?

Clarify semantics:

- If a permit represents an accepted connection, hold the permit across the socket's entire lifetime, even when the session is idle.
- If a permit represents only a request in progress, release the permit after each request, though keep-alive sockets may still remain open long-term.
- If a permit represents a worker slot, it only bounds running work; it does not bound total idle sockets.

An HTTP keep-alive server can have few active requests running yet very many open sockets. Therefore, request concurrency and open connection count must have separate metrics and limits.

### 6.2. Admission Before or After Accept?

There are two strategies:

**Acquire before accept:** the accept loop only calls accept when a slot is available. When slots are exhausted, the kernel accept queue absorbs bursts. Clients may wait longer and the queue may fill up.

**Accept then acquire:** the server accepts the socket and tries to acquire a permit; if no capacity remains, it closes immediately or returns a protocol error if possible. This drains the backlog faster, though sockets are briefly created and the process needs FD headroom.

Choose based on goals: queuing connections, failing fast, or protecting the accept loop. Never block the accept loop on business logic or waiting on dependencies.

## 7. FD and Socket Budgeting

Each accepted socket typically consumes one FD/handle in the process. Outbound sockets also consume one descriptor each. In addition, the process needs FDs for listeners, logs, configs, pipes, event loops, file uploads, and diagnostic endpoints.

A budget model:

    FD budget
      = listeners
      + max accepted sockets
      + outbound HTTP sockets
      + database connections
      + broker/cache sockets
      + files, logs, pipes and event loop
      + temporary and diagnostic descriptors
      + safety headroom

Illustrative example:

| Group | Expected Count |
|---|---:|
| Listeners and control sockets | 12 |
| Accepted inbound connections | 600 |
| Outbound HTTP connections | 160 |
| Database pool | 40 |
| Broker and cache | 50 |
| Files, logs, pipes, watchers | 80 |
| Base total | 942 |
| 30% headroom | 283 |
| Target budget | 1,225 |

This is only a calculation example. Measure actual peak FDs and check soft RLIMIT_NOFILE for the actual process. Do not set max accepted connections right up against the entire FD limit because the application still needs to open logs, temporary files, outbound sockets, and recovery resources.

### 7.1. Total Capacity Across Replicas

If each replica allows 600 accepted connections and autoscaling can run 8 replicas, the system can create up to 4,800 inbound connections, before counting outbound pools and other processes.

If a dependency can only handle 1,000 concurrent requests, increasing server connection counts does not give the dependency extra capacity. Enforce per-replica quotas, global admission, or limits at the gateway/load balancer.

### 7.2. FD Limits and System-Wide Limits

On Linux, RLIMIT_NOFILE limits per-process FDs. The system also has a global file handle limit. Each container may have limits inherited from the runtime or node.

Inspect the process:

    cat /proc/<pid>/limits
    ls -1 /proc/<pid>/fd | wc -l

Do not use a shell's ulimit as proof of the running JVM's limit. Read /proc/PID/limits of the actual process.

## 8. Socket Memory and Per-Connection Cost

A connection costs more than one FD. The kernel must maintain TCP state, send/receive buffers, timers, and related structures. The application may hold additional state:

- Socket wrappers and connection metadata.
- TLS session state, cipher buffers, and certificate context.
- HTTP parsers, headers, and request state.
- Direct ByteBuffers or pooled buffers.
- Authentication/session context.
- Timers, timeout tasks, and tracing context.
- Threads or virtual-thread continuations if the processing model binds one task per connection.

Socket buffers can autotune and actual usage depends on traffic. Setting overly large buffers or keeping too many idle connections open can substantially increase memory usage.

Do not estimate memory solely by heap object size. Monitor RSS, container memory, socket memory, and direct/off-heap allocations as workload grows.

## 9. Outbound Connection Limits and Ephemeral Ports

Clients opening outbound TCP connections typically use a local ephemeral port. Available port range is bounded by the OS and can be affected by destination count, connection reuse, NAT, and TIME_WAIT.

When opening many short-lived connections to the same destination, an application can face ephemeral port pressure even before the FD limit is exhausted. TIME_WAIT is a post-close TCP state, not an indication that the application's socket FD is still open.

Common mitigations:

- Reuse HTTP/database connections through pools.
- Set appropriate max pool sizes and idle timeouts.
- Avoid creating a new client/pool per request.
- Set connect/read timeouts.
- Monitor connection counts by state and destination.
- Check ephemeral port ranges and NAT/conntrack capacity in the deployment environment.

Do not confuse bind/connect failures from ephemeral port exhaustion with EMFILE caused by running out of process FDs. These two limits must be diagnosed separately.

## 10. Accept Loop and Bounded Worker Executor

An accept loop should do minimal work: accept the socket, perform admission check, and hand off to a worker. Never execute database queries, heavy payload processing, or dependency waits directly on the accept thread.

If the worker queue is unbounded, the server can accept hundreds of thousands of sockets and hold them in the queue, consuming FDs and memory while unprocessed. Use a bounded queue and limit total accepted-but-unfinished connections.

The example below uses a semaphore to cap total running plus queued connection tasks. The worker queue has finite capacity:

    int workerCount = 64;
    int queueCapacity = 128;
    Semaphore inFlight = new Semaphore(workerCount + queueCapacity);

    ThreadPoolExecutor workers = new ThreadPoolExecutor(
        workerCount,
        workerCount,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        new ThreadPoolExecutor.AbortPolicy()
    );

    while (!server.isClosed()) {
        Socket accepted = server.accept();

        if (!inFlight.tryAcquire()) {
            closeQuietly(accepted);
            recordConnectionRejected();
            continue;
        }

        ConnectionTask task = new ConnectionTask(accepted, inFlight);
        try {
            workers.execute(task);
        } catch (RejectedExecutionException rejected) {
            task.discardBeforeRun();
            recordExecutorRejected();
        }
    }

ConnectionTask must own both the socket and the permit. One implementation can manage ownership as follows:

    final class ConnectionTask implements Runnable {
        private final Socket socket;
        private final Semaphore slots;
        private final AtomicBoolean permitReleased = new AtomicBoolean();

        ConnectionTask(Socket socket, Semaphore slots) {
            this.socket = socket;
            this.slots = slots;
        }

        @Override
        public void run() {
            try (Socket connection = socket) {
                handleConnection(connection);
            } catch (IOException failure) {
                recordConnectionFailure(failure);
            } finally {
                releasePermitOnce();
            }
        }

        void discardBeforeRun() {
            closeQuietly(socket);
            releasePermitOnce();
        }

        private void releasePermitOnce() {
            if (permitReleased.compareAndSet(false, true)) {
                slots.release();
            }
        }
    }

run() closes the socket before releasing the permit. discardBeforeRun() is called only for tasks guaranteed not to have started, such as tasks rejected by the executor or returned by shutdownNow(). AtomicBoolean prevents the same task from releasing the permit twice if cleanup is called repeatedly. closeQuietly must record close errors according to the service's logging/metrics policy.

When shutdownNow() returns queued tasks, iterate over the list and call discardBeforeRun() for each ConnectionTask. Running tasks are not in this list; they must respond to interrupt/cancellation and exit through finally.

This example bounds running plus queued connection tasks. If connections are long-lived, worker threads remain tied up for the entire session; this model fits connection handling with controlled lifetimes. For thousands of long-lived sessions, consider NIO/event loops or async frameworks with a dedicated max active connections limit.

### 10.1. Do Not Use an Unbounded Executor Queue

Executors.newFixedThreadPool() typically uses an unbounded queue. If the producer accepts faster than workers process, the queue grows and retains Runnables, sockets, payloads, and object graphs.

Use ThreadPoolExecutor with ArrayBlockingQueue or another bounded queue. When the queue is full, the rejection policy must close the socket and release the permit; never leave sockets abandoned.

### 10.2. CallerRunsPolicy Can Stall the Accept Loop

With CallerRunsPolicy, when the worker queue is full, the submitting thread can execute the task directly. If the submitting thread is the accept loop itself, it will run heavy connection handling instead of continuing to accept, causing backlog growth and accept queue saturation.

For servers, AbortPolicy or a rejection handler that closes the socket and records metrics is easier to control. Do not use CallerRunsPolicy if running tasks on the accept thread can block accepting connections.

## 11. Virtual Threads Do Not Eliminate Connection Limits

Virtual threads reduce thread overhead for blocking I/O workloads, but they do not increase socket, FD, kernel memory, TLS, database, or downstream service capacity.

A virtual-thread-per-connection server can still open too many sockets and retain too many sessions. You still must bound:
- Accepted sockets.
- In-flight requests.
- Outbound connections.
- Operations per dependency.
- Memory for sessions and buffers.
- Idle duration and total connection lifetime.

Do not spawn a virtual thread per connection assuming the JVM will automatically protect resources. Cheaper threads do not make sockets free.

## 12. Timeouts and Idle Connections

A client can open a TCP connection without sending data or keep a keep-alive connection open for too long. If the server sets no timeouts, sockets and session state can be held indefinitely.

Timeouts to distinguish:

- Accept timeout or wait limit for new connections if supported by the server framework.
- Read timeout for blocking sockets.
- Request/header timeout to mitigate slowloris.
- Idle keep-alive timeout.
- Write timeout or send deadline.
- Maximum session lifetime.
- Graceful shutdown deadline.

Java's Socket.setSoTimeout() sets the timeout for blocking reads on Socket; it is not an overall request timeout and does not limit idle connections unless code performs a read. With NIO or async servers, use framework timers/deadlines.

Setting timeouts too low can disconnect legitimate clients; setting them too high allows slow clients to hold connections and buffers for long periods. Base values on protocol, latency, and SLAs.

## 13. Handling Overload and Rejection Policies

When max connections or worker capacity is full, the server needs explicit behavior:

| Policy | How It Works | Trade-Off |
|---|---|---|
| Stop accepting temporarily | Let kernel backlog absorb bursts | Clients wait; queue can fill |
| Accept then close | Accept socket and close immediately when out of slots | Rejects fast, minimal app work |
| Protocol-level reject | Accept, read minimally, and return 429/503 or protocol error | Needs enough capacity to craft response |
| Bounded application queue | Hold finite waiting tasks | Increases latency within bounds |
| Upstream backpressure | Gateway/producer slows down | Requires upstream support |

Do not hold accepted sockets in an unbounded queue. Clients must not retry connections immediately when the server is overloaded; that can trigger a reconnect storm. Use exponential backoff and jitter on clients, or Retry-After in supporting protocols.

If the server simply accepts and closes, clients may see reset or EOF rather than an HTTP status. To return HTTP 503, the server needs enough resources to parse the request and send a short response; even the rejection path must be bounded.

## 14. Graceful Shutdown and Connection Draining

During deployment or shutdown, the server must stop accepting new connections and handle existing ones within a deadline.

A typical sequence:

1. Mark the instance out of rotation at the load balancer/readiness probe.
2. Stop accepting new connections and close the listening socket to wake accept() if blocked.
3. Stop submitting new tasks to the executor.
4. Allow active requests/connections to finish within a grace period.
5. Close idle connections or sessions exceeding the deadline.
6. Call shutdown() on the executor and await termination.
7. If past deadline, call shutdownNow() and clean up unstarted queued tasks.
8. Close remaining sockets, channels, selectors, and resources.
9. Record undrained connections and shutdown timeouts.

If shutdownNow() returns unstarted tasks, the task wrapper must provide a cleanup API to close the socket and release the reserved permit. The finally block inside run() will not run for tasks that never started.

Do not close shared listeners or sockets belonging to other components if the service does not own them. Ownership of listeners, accepted sockets, and worker executors must be explicit.

## 15. Configuring Backlog and Limits on Linux

Parameters commonly reviewed:

- net.core.somaxconn: upper cap on listen backlog accepted by the kernel.
- net.ipv4.tcp_max_syn_backlog: limit related to incomplete SYN requests.
- RLIMIT_NOFILE: per-process FD limit.
- net.ipv4.ip_local_port_range: ephemeral port range for outbound connections.
- Conntrack/NAT capacity: environment network limit if state tracking is present.

Inspecting some values:

    sysctl net.core.somaxconn
    sysctl net.ipv4.tcp_max_syn_backlog
    sysctl net.ipv4.ip_local_port_range
    cat /proc/<pid>/limits

Changing sysctl affects the host or namespace depending on the parameter and runtime. In containers, not all sysctls are permitted from inside a Pod; some must be configured on the node or runtime. Apply changes per operational policy and measure impact.

### 15.1. Framework and Kernel Backlog Must Align

If the application requests a backlog of 2,000 while somaxconn is 512, Linux can cap it down to 512. Increasing backlog in code without checking kernel limits may make no difference.

Some frameworks have separate settings for accept backlog or accept worker counts. Cross-check framework settings with actual kernel values and observe queues under load.

### 15.2. Do Not Increase SYN Backlog to Fix Accepted Connection Leaks

If the process holds too many accepted sockets, raising tcp_max_syn_backlog solves nothing. Lower the active connection limit, idle timeout, worker backlog, or fix the connection leak. Tune the queue that is actually saturating.

## 16. Connection Observability and Diagnostics

Useful metrics:

- Listening sockets and accepted sockets count.
- Active connections by listener, protocol, and endpoint.
- Connections waiting for processing in the application queue.
- Accept count, accept errors, and connection rejections.
- Accept queue occupancy and backlog drops/overflows if exposed by the OS.
- Counts of SYN_RECV, ESTABLISHED, CLOSE_WAIT, TIME_WAIT.
- FD utilization and process soft limit.
- Socket memory, send/receive queues.
- Active worker count, queue depth, and task rejections.
- Connect latency, handshake latency, request latency, and idle duration.
- Connection pool active/idle/pending.
- Shutdown drain duration and unclosed connection count.

### 16.1. Linux Diagnostic Commands

Common commands:

    ss -lnt
    ss -s
    ss -tan state established
    ss -tan state syn-recv
    ss -tan state time-wait
    ss -tanp
    cat /proc/net/sockstat
    ls -1 /proc/<pid>/fd | wc -l

For listening sockets, ss -lnt can display queued connections in Recv-Q and max backlog in Send-Q depending on iproute2 formatting. Read alongside listener state and tool version; do not interpret those columns as the application's active connection count.

ss -tanp shows sockets and owning processes when system permissions allow. /proc/net/sockstat provides socket accounting at the network namespace/host level depending on environment.

### 16.2. Signs of a Full Accept Queue

If the accept queue stays near max backlog and grows during traffic bursts, the accept loop may not be keeping up. Check CPU, GC pauses, thread blocking, executor rejections, and time from accept to dispatch.

If SYN_RECV grows without a corresponding increase in the accept queue, investigate handshakes, packet loss, firewalls, SYN floods, and the network path.

### 16.3. Signs of Too Many Accepted Connections

If ESTABLISHED and FD counts climb while the accept queue stays low, the application may be accepting many connections and holding them too long. Check idle timeouts, keep-alive, session lifecycles, close paths, and connection owners.

Rising CLOSE_WAIT often suggests the peer closed while the application has not closed the local socket. TIME_WAIT is normally a post-close TCP state; it does not mean the application still holds open FDs.

## 17. Common Mistakes

1. Treating listen backlog as the limit on total open connections.
2. Confusing the accept queue with the SYN backlog.
3. Increasing backlog without increasing accept or processing capacity.
4. Using an unbounded worker queue and holding sockets in the queue.
5. Having no max accepted connections limit at the application layer.
6. Using request concurrency as a proxy for open keep-alive sockets.
7. Omitting accepted sockets, outbound sockets, and pools from the FD budget.
8. Setting max connections equal to RLIMIT_NOFILE without leaving headroom.
9. Using CallerRunsPolicy causing the accept thread to execute heavy work.
10. Using virtual threads and ignoring socket memory and dependency limits.
11. Not setting read/header/idle timeouts.
12. Failing to clean up sockets when the executor rejects or tasks are canceled before running.
13. Calling shutdownNow() and ignoring returned unstarted tasks.
14. Confusing TIME_WAIT with FD leaks or treating CLOSE_WAIT as normal.
15. Tuning tcp_max_syn_backlog when the real bottleneck is the accept queue.
16. Setting sysctls inside a container without verifying whether those parameters are permitted.

## 18. Design and Review Workflow

When designing a server or investigating connection exhaustion, verify:

1. Identify the listener type and protocol in use.
2. Distinguish SYN backlog, accept queue, accepted connections, and application work queue.
3. Size backlog for target bursts and latency.
4. Check somaxconn and SYN backlog limits on the OS.
5. Set max accepted connections independently of backlog.
6. Calculate FD budget including listeners, inbound, outbound, pools, files, and headroom.
7. Calculate socket memory, TLS/session state, and buffers by connection count.
8. Bound executor queues and define rejection policies.
9. Clean up sockets/permits on accept admission failure, executor rejection, or pre-start task cancellation.
10. Set timeouts for handshake, request, read, keep-alive, and idle sessions.
11. Even with virtual threads, still bound sockets and dependency concurrency.
12. Sum connections across max replicas and downstream quotas.
13. Design graceful draining and pending task cleanup on shutdown.
14. Monitor accept queue, connection states, FDs, socket memory, and worker queues.
15. Test bursts, slow clients, connection leaks, overload, reconnect storms, and shutdown.
16. Verify behavior on the actual deployment OS, container, and network stack.

Connection limits must be designed in layers. Listen backlog absorbs short bursts before the application accepts; admission control caps the sockets the application actually holds; bounded worker queues cap queued work; FD, memory, and network budgets protect the process and host. When these limits are coordinated and measured separately, servers can shed overload cleanly instead of letting connections, FDs, and memory grow unbounded.
