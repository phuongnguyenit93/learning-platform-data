# Listening Servers, Accept Queues, and Handling Overload

In the `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS` module, learners study how the operating system manages processes, threads, resources, and network communication. This lesson belongs to the **Network Programming** chapter and explains what happens from the moment a server opens a TCP port to await connections until the application receives a socket and processes requests. The focus is on the `listen()` parameter and connection queues, because this is where people frequently confuse pending connections, active connections, and application processing capacity.

A server may still be running yet fail to accept new connections quickly enough. Clients may then wait a long time, time out, or be rejected even though the server process has not stopped. Understanding socket lifecycles, kernel queues, and application work queues helps pinpoint whether a bottleneck lies in the TCP handshake, the `accept()` loop, workers, or system resources.

## 1. Lifecycle of a TCP Server

A TCP server typically executes the following steps:

1. Create a socket with `socket()`.
2. Bind the socket to an address and port with `bind()`.
3. Transition the socket to the listening state with `listen()`.
4. Wait for incoming connections and retrieve each one with `accept()` or `accept4()`.
5. Hand the connected socket to processing logic, a worker thread, or an event loop.
6. Read/write data, close the connection, and release resources.

The listening socket is the entry point for new connections. When `accept()` succeeds, the operating system returns a new socket representing the connection to one specific client. The listening socket stays open to accept subsequent connections; each new socket has its own state, peer address, and lifecycle.

On the TCP side, a connection typically goes through a three-way handshake:

```text
Client                         Server
  | -------- SYN -------------> |
  | <------ SYN + ACK --------- |
  | -------- ACK -------------> |
  |                             |  Connection finishes handshake
  |                             |  waiting for app accept()
  | <==== TCP data ===========> |
```

Completing the TCP handshake and the application calling `accept()` are two separate events. The kernel can finish the handshake and hold the established socket in a queue waiting for the application to retrieve it. Consequently, a server can have many connections whose handshakes completed that have not yet been accepted by the program.

## 2. `listen()` and the Meaning of Backlog

On BSD/POSIX-style socket interfaces, `listen()` has the form:

```c
int listen(int sockfd, int backlog);
```

The `backlog` parameter asks the operating system to allocate queuing capacity for connections waiting for the application to call `accept()`. It is a limit or hint on the length of the pending connection queue, according to operating system semantics. It is not the number of workers, the server's maximum concurrent connections, or the total number of clients the application can serve over its lifetime.

For example, a server calls `listen(fd, 128)`. That does not mean the server is restricted to 128 active clients. Connections already retrieved via `accept()` and being handled by workers are no longer in that accept-wait queue. A server can maintain far more active connections than `backlog`, subject to file descriptor limits, memory, application policies, and operating system capacity.

Nor is the `backlog` value necessarily honored verbatim by the operating system. On Linux, `backlog` is capped at `net.core.somaxconn`; if an application requests a larger value, the kernel clamps it to this setting. Other operating systems have their own rules and caps. Therefore, do not assume a constant in source code yields the exact same queue depth across every host.

Backlog absorbs brief bursts where connections arrive faster than the application calls `accept()`. It does not speed up request processing and cannot compensate for sustained application overload.

## 3. The SYN Queue and the Accept Queue

On Linux, two states/queues are commonly described separately:

- **SYN queue (incomplete-handshake queue):** tracks connection requests mid-TCP handshake, commonly observed in states such as `SYN-RECV`.
- **Accept queue (completed-handshake queue):** holds sockets that finished the handshake but have not yet been picked up by the application via `accept()`.

In the common Linux model, the `backlog` argument to `listen()` bounds the queue of completed-handshake connections awaiting `accept()`. The SYN queue has its own mechanism and limits, tied to `net.ipv4.tcp_max_syn_backlog`. `net.core.somaxconn` caps the maximum backlog an application may request for the accept queue. These are Linux implementation details and should not be assumed verbatim across all operating systems.

These two queues reveal two different bottlenecks:

| Symptom | Possible Bottleneck | What to Check |
|---|---|---|
| Many SYNs arrive but handshakes do not finish | SYN queue, SYN handling, or network load | SYN retransmissions, SYN-RECV, SYN cookies, firewall, and kernel limits |
| Handshakes finish but app fails to pick up connections | Accept queue | Accept-loop speed, process CPU, event loop, and accept errors |
| Accepted connections rise fast while requests lag | Work queue or workers | App queue, processing time, DB, thread pool, and dependent I/O |

### 3.1. SYN Cookies

When a server faces heavy SYN volume and cannot store state for every request, SYN cookies can reduce the need to allocate state per SYN before the handshake finishes. Instead of saving full state for the initial request, the server encodes essential parameters into the sequence number of the SYN-ACK. When the client returns a valid ACK, the server verifies the cookie and completes connection setup.

SYN cookies mitigate the impact of SYN floods on handshake state resources. They do not replace application-layer connection limits, do not increase request processing throughput, and do not protect other resources such as CPU, bandwidth, or memory once connections are established. Some TCP options may be restricted under cookie mode depending on the implementation.

## 4. What Does `accept()` Do?

`accept()` dequeues one pending connection from the listening socket and creates a new socket for it. If the queue is empty and the listening socket is in blocking mode, the call normally waits. If the socket is in nonblocking mode, the call can return an error such as `EAGAIN` or `EWOULDBLOCK` when no connection is waiting.

Minimal Unix example:

```c
for (;;) {
    int client_fd = accept(listen_fd, NULL, NULL);
    if (client_fd >= 0) {
        handle_or_enqueue(client_fd);
        continue;
    }

    if (errno == EINTR) {
        continue;  // call interrupted; retry
    }

    // Log and handle error by error type and server state.
    break;
}
```

In real applications, add detailed error handling, configure new sockets, enforce access control, set timeouts, and manage connection lifecycles. On Linux, `accept4()` can set `SOCK_NONBLOCK` and `SOCK_CLOEXEC` atomically when creating the connected socket. On systems lacking `accept4()`, an application can call `accept()` and then set flags with `fcntl()`; avoid a window where the descriptor lacks close-on-exec if the process might `fork()`/`exec()` concurrently.

Common errors:

- `EINTR`: call interrupted by a signal; usually safe to retry.
- `EAGAIN` or `EWOULDBLOCK`: nonblocking socket currently has no pending connections.
- `ECONNABORTED`: a pending connection was aborted before the application retrieved it; usually safe to continue the loop.
- `EMFILE`: the process hit its own file descriptor limit.
- `ENFILE`: the entire system exhausted file descriptor resources.
- `ENOBUFS` or `ENOMEM`: kernel lacks memory or buffer resources to complete the call.

Do not handle every error with an unbounded retry loop. If `EMFILE` or `ENFILE` persists, tight retries burn CPU without fixing the cause. Rate-limit error logging, throttle acceptance, free descriptors, or recover once resources become available.

## 5. Accept Loops and Connection Dispatching

After `accept()`, the server must decide how the new socket is processed. Common designs:

### 5.1. Single Acceptor and Worker Pool

A dedicated acceptor thread calls `accept()` continuously and pushes sockets onto a work queue for a worker pool. This decouples connection acceptance from request processing and bounds worker count.

The queue between acceptor and workers must be bounded. If the acceptor keeps accepting sockets and appending them to an unbounded queue while workers lag, the application still accumulates overload even if the kernel's accept queue stays empty. When the queue hits its cap, the server needs a clear policy: reject new connections, close lower-priority connections, apply backpressure, or pause accepting depending on the protocol.

### 5.2. Thread per Connection

The server can spawn one thread per connection. This is straightforward and suits small to moderate connection counts, yet each thread consumes stack, scheduling state, and management overhead. At very high connection counts, memory, context-switching, and scheduling costs climb sharply.

When using this model, cap thread counts and define behavior at the cap. Unbounded thread spawning can turn a connection burst into out-of-memory errors or CPU thrashing.

### 5.3. Event Loop and Nonblocking I/O

Event-driven servers use nonblocking sockets with multiplexing mechanisms such as `epoll` on Linux, `kqueue` on BSD/macOS, or IOCP on Windows. A small number of threads can monitor many sockets and handle events as they become ready.

This reduces the need for a blocked thread per connection, though it requires explicit protocol state management. A slow callback can stall the event loop and delay every other connection. CPU-bound tasks or long waits therefore usually belong in an appropriate worker pool.

### 5.4. Multiple Acceptors Waiting Together

Some servers run multiple threads or processes waiting on one listening socket, or bind multiple listening sockets to the same port. This can improve multi-core scaling, though thread wakeup behavior, connection distribution, and fairness depend on the operating system and mechanisms such as `SO_REUSEPORT` or `EPOLLEXCLUSIVE` on Linux.

If many threads wake up to race for a single connection and only one succeeds, the rest wake up needlessly—a phenomenon often called the **thundering herd**. Kernel mechanisms and suitable acceptor architectures reduce this; do not assume adding more acceptors always raises throughput.

## 6. Backlog Does Not Solve Sustained Overload

Consider a new-connection arrival rate `λ` (connections/second) and an application accept rate `μ` (connections/second). If `λ` briefly exceeds `μ`, queues grow and backlog helps absorb part of that spike.

If `λ` remains above `μ` over an extended period, any finite queue will eventually fill. Incoming connections may then be delayed, rejected, or forced to retry depending on the operating system and TCP state. Increasing backlog only delays when the queue fills; it does not increase application processing throughput.

At the request-processing layer, with `c` workers each serving an average of `μ_w` requests/second, rough theoretical capacity is `c × μ_w`. As arrival rate approaches capacity, queue wait times rise sharply. If arrival rate exceeds capacity persistently, queues grow continually unless bounded or protected by rejection policies.

For example, a server with 4 workers each handling 50 requests/second has roughly 200 requests/second capacity under measured conditions. If sustained load reaches 260 requests/second, the application queue grows by about 60 requests every second without backpressure or load shedding. Raising TCP backlog does nothing for a growing application-layer request queue.

## 7. Designing for Overload Handling

A server must define when to accept connections, when to reject them, and how to protect vital resources.

### 7.1. Bound Application Queues

Cap both accepted-but-unprocessed sockets and pending requests. Upon reaching thresholds, the server can pause accepting new connections or actively close excess ones. Bounded queues keep memory and latency from growing without limit.

Pick limits based on data sizes, per-connection memory, processing duration, and latency targets. A 1,000-item queue may be cheap for tiny tasks yet memory-heavy if each item holds large buffers or state.

### 7.2. Admission Control and Load Shedding

**Admission control** decides whether to accept additional work given current resources and load. **Load shedding** drops a portion of load during overload to protect higher-priority requests.

For instance, an API can return `503 Service Unavailable` with `Retry-After` when unable to serve requests. Some systems fail early before reading full request bodies, cap connections per client, or prioritize critical traffic. When clients retry, they need backoff with jitter to prevent synchronized retry waves.

### 7.3. Timeouts and Deadlines

Apply timeouts across multiple stages: handshake wait, first-byte wait, request read, processing, and response write. A client that connects and trickles data very slowly can hold sockets and memory long-term while generating little useful work.

Overall deadlines cap how long a request may consume resources. On expiry, the server can cancel work, close the socket, or return an error. Too short a timeout causes false errors for slow clients; too long a timeout retains resources during overload.

### 7.4. Resource Limits per Connection and Client

Every connection can consume a file descriptor, socket memory, buffers, TLS state, timers, and workers. Servers should enforce global connection caps, per-address or per-identity caps, concurrent request caps, and connection-rate limits. Keep clients behind NAT in mind: many legitimate users may share one public IP address.

### 7.5. Protecting the Accept Loop on File Descriptor Exhaustion

If a process runs out of descriptors, `accept()` may return `EMFILE`. One Unix technique keeps a spare reserve descriptor open, typically pointing to `/dev/null`. Upon `EMFILE`, the process closes the reserve descriptor, calls `accept()` and immediately closes one pending connection to clear a slot, then reopens the reserve descriptor. This keeps the accept loop from spinning endlessly; it does not replace connection limits or investigating why descriptors ran out.

## 8. Observing Queues and Server Health

Looking at CPU or total connection count alone is not enough to pinpoint bottlenecks. Observe each stage separately:

| Metric | What It Shows |
|---|---|
| SYN-RECV and SYN retransmissions | Are handshakes struggling due to packet loss or abnormal SYN volume? |
| Current accept queue and limit | Is the application pulling connections from the kernel fast enough? |
| Accept rate | Is connections accepted per second keeping up with arrivals? |
| Active socket count | Are too many connections holding resources? |
| Application queue depth | Are workers keeping up with accepted sockets/requests? |
| Worker utilization | Are workers busy, blocked, or waiting on downstream resources? |
| Accept errors | Are `EMFILE`, `ENFILE`, `ECONNABORTED`, `ENOBUFS`, or `ENOMEM` occurring? |
| Request latency and timeouts | Is delay growing at accept wait, worker wait, or backend processing? |
| Rejection and retry rates | Are overload policies working and are clients retrying too aggressively? |

On Linux, `ss -lnt` inspects listening TCP sockets. For listening sockets, `Recv-Q` typically shows completed connections awaiting `accept()`, while `Send-Q` shows the applied backlog cap. Exact display conventions are tool- and OS-specific, so check your version. `ss -ant` inspects connection states; `ss -s` gives summary statistics.

Related Linux sysctls include `net.core.somaxconn`, `net.ipv4.tcp_max_syn_backlog`, and `net.ipv4.tcp_syncookies`. Increase these only when measurements show the queue itself is the bottleneck and the server has enough resources to handle additional connections. Raising backlog when the accept loop or workers are slow merely increases queued connections and latency.

## 9. Controlled Server Shutdown

When deploying a new version or stopping a service, servers should shut down cleanly:

1. Stop taking new connections or deregister the listener from load balancers.
2. Close or disable the listening socket so no further connections enter.
3. Give active connections a bounded drain period to finish.
4. Cancel or reject remaining work once the shutdown deadline expires.
5. Close remaining sockets and release workers and resources.

Killing the process abruptly can cause resets or timeouts on clients, leaving in-flight operations uncertain as to whether changes committed. Application protocols should support request IDs or idempotent operations when clients must retry after dropped connections.

## 10. Key Points to Remember

- The listening socket accepts new connections; each successful `accept()` returns a dedicated socket for one client.
- `listen(backlog)` relates to connections awaiting `accept()`; it is not a cap on total active clients or workers.
- On Linux, distinguish the SYN queue from the accept queue; `somaxconn` caps the accept backlog, while the SYN backlog has separate settings.
- SYN cookies reduce state allocation for initial handshake requests but do not solve application-layer overload.
- Accept loops must handle nonblocking mode, `EINTR`, `EAGAIN`, `ECONNABORTED`, and descriptor/memory exhaustion.
- Application queues after `accept()` must also be bounded. Large backlogs absorb short bursts, not sustained overload exceeding capacity.
- Admission control, load shedding, timeouts, deadlines, and connection limits protect resources under overload.
- Monitoring SYN queues, accept queues, accept rates, worker queues, latency, and system errors locates the exact bottleneck stage.

When a server falls behind on incoming connections, trace the chain from SYN, TCP handshake, accept queue, `accept()` loop, and application queues down to workers and backends. Measuring each stage independently tells you whether to adjust kernel backlogs, optimize the accept loop, or shed load in the application layer.
