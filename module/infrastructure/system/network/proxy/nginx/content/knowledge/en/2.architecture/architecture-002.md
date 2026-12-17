# Nginx Event-Driven Model and Non-Blocking I/O

In the **Architecture** chapter of the **NETWORK_PROXY_NGINX** module, this lesson explains why Nginx can sustain many concurrent network connections when acting as a **web server** or **reverse proxy**. It forms the foundation for understanding `server`, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting in front of backends.

After this lesson, learners will be able to:

- Distinguish **connections**, **HTTP requests**, **worker processes**, and **I/O events**.
- Describe how the master/worker architecture works with the operating system's I/O readiness notification mechanism.
- Explain the cycle of receiving a request, forwarding it to a backend, and returning the response without letting one slow connection block the entire worker.
- Read configuration, interpret resource limits, and recognize situations that can still block a worker.

## 1. The Problem: Many Connections, Not All Busy at Once

A reverse proxy spends a lot of time waiting: waiting for a client to finish sending HTTP headers, waiting for a backend to start responding, waiting for TCP to allow writing more data, waiting for a client to read sent data, or waiting for timers to expire. For most of a connection's lifetime, the CPU **has no useful work to execute** for that connection.

Suppose three clients are active simultaneously:

1. **Client A** has sent a request and is waiting for the backend to reply.
2. **Client B** is downloading a large file but reading very slowly.
3. **Client C** has just sent a small request that can be processed immediately.

If the program makes a *blocking* network call and waits for A or B on a single execution thread, C gets delayed even though C's data is already ready. A thread-per-connection approach avoids this chain waiting, but incurs extra memory and scheduling overhead for many threads.

Nginx primarily solves this by combining two ideas:

- **Non-blocking I/O:** when a socket cannot be read from or written to immediately, the operation returns control to the program instead of holding the thread waiting.
- **Event-driven processing:** the worker registers interest in relevant events, then handles sockets that are ready and resumes pending work.

| Aspect | Thread-Per-Blocking-I/O-Connection Model (Illustrative) | Nginx Event Loop Model |
|---|---|---|
| When client has not sent data yet | Thread may sit waiting in `read()` | Worker continues handling other connections |
| When socket cannot accept more writes yet | Thread may sit waiting in `write()` | Worker keeps remaining data and waits for writable event |
| Primary scheduling unit | Many threads and the OS scheduler | One event loop per worker, combined with multiple workers |
| Per-connection cost | May require a separate thread stack and state | Mainly socket, buffers, and connection/request state |
| Practical limits | Threads, memory, file descriptors, CPU… | File descriptors, memory, CPU, network, backend… |

This compares two typical designs; it does not mean every other web server uses one thread per connection or that Nginx never uses threads under any circumstance.

## 2. Master/Worker Architecture

A typical Nginx deployment has a **master process** and multiple **worker processes**.

- **Master process** reads/validates configuration, manages worker lifecycles, and handles signals such as reload or shutdown. During initialization, it prepares required resources, including listening sockets.
- **Worker process** accepts connections and handles protocols, HTTP requests, reverse proxying, and I/O events. Each worker has its own event loop and can manage very many connections.
- **Operating system** manages sockets and notifies workers which sockets are readable/writable or have notable events.

```mermaid
flowchart TB
    M["Master process<br/>Reads config, manages workers"]
    M --> W1["Worker 1<br/>Event loop + connection state"]
    M --> W2["Worker 2<br/>Event loop + connection state"]
    M --> WN["Worker N<br/>Event loop + connection state"]
    K["Kernel<br/>Sockets and I/O readiness notification"]
    K -. "Event notification" .-> W1
    K -. "Event notification" .-> W2
    K -. "Event notification" .-> WN
```

With `worker_processes auto;`, Nginx chooses the worker count based on available CPUs. Multiple workers are **multiple processes that can run in parallel** across cores; inside one worker, network processing is primarily driven by an event loop. A connection is not automatically given its own thread.

On a successful configuration reload, Nginx can spawn new workers with the updated configuration and let old workers finish remaining work via graceful shutdown. Thus, connection management is also tied to the worker lifecycle.

> **Distinction:** `worker_processes` determines the number of worker processes. `worker_connections` specifies how many connections **each worker** is configured to handle concurrently; neither parameter represents HTTP requests per second.

## 3. How Does Non-Blocking I/O Actually Work?

### 3.1. Readiness: The Socket Can Perform an Operation

With sockets in non-blocking mode, calls such as `accept()`, `recv()`, `send()`, or `connect()` are not allowed to stall the worker indefinitely just because the network is not ready.

For instance, when a socket has no data to read yet, `recv()` may return `EAGAIN` or `EWOULDBLOCK`. This **does not mean the request is broken**; it usually just means: *cannot read more right now, try again when a new event arrives*. Similarly, `send()` might only send part of a buffer, or temporarily be unable to send more.

Nginx uses the operating system's event mechanism to avoid repeatedly polling an unready socket:

- On **Linux**, a common mechanism is `epoll`.
- On **FreeBSD/macOS** and certain BSD systems, the corresponding mechanism is `kqueue`.
- The actual method chosen depends on the OS, build, and Nginx event configuration.

Readiness notification indicates that an I/O operation **can likely make progress**; it does not guarantee a complete HTTP request, full response, or all bytes to be transferred are available. The program still has to check the outcome of each call, process partial data, and handle `EAGAIN`.

### 3.2. Event Loop: Proceed with Whatever Work Is Ready Now

Simplified mental model of a worker:

```text
while (worker_is_running) {
    events = wait_for_io_or_timer_events();

    for (event in events) {
        if (event.readable)
            read_and_process_until_would_block();

        if (event.writable)
            send_pending_data_until_would_block();
    }

    process_expired_timers();
}
```

This is **pseudocode for conceptual understanding**, not the exact source code or internal execution order of Nginx. Nginx also uses posted event queues, phased HTTP handlers, and many internal mechanisms.

The key point is: when an operation cannot make further progress, the worker **saves state to resume later** and moves on to another ready connection. The worker does not need to busy-wait on individual sockets.

### 3.3. Example with Connections A, B, and C

| Time | Event | Worker Action |
|---|---|---|
| T1 | A forwarded request to backend and has not received a response yet | Registers read wait on A's upstream socket, moves to other work |
| T2 | B has no space left in the kernel send buffer | Keeps unsent response data, waits for B's socket to become writable |
| T3 | C has complete HTTP headers ready to process | Reads and processes request C immediately |
| T4 | A's backend returns data | Resumes A's response from the readable upstream socket event |
| T5 | B can accept more data | Resumes sending the remaining data to B |

From the outside, A, B, and C are making progress **concurrently over time** (*concurrency*). That does not mean a single worker runs application code for all three connections **at the exact same instant** across three CPU cores (*parallelism*).

## 4. Lifecycle of an HTTP Request Through a Reverse Proxy

Consider the flow: a client sends `GET /api/items` to Nginx, Nginx forwards it to a backend, and returns the response.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx worker
    participant K as Kernel / event notification
    participant B as Backend
    C->>N: TCP connect and send HTTP request
    N->>K: Watch client and upstream sockets
    N->>B: Connect/send request when socket is ready
    Note over N: Switch to handling other connections
    B-->>K: Response data available
    K-->>N: Upstream socket readable
    N->>N: Read, process headers and buffer if needed
    N-->>C: Send response when client socket is writable
    Note over N: If temporarily unwritable, keep state to continue
```

Key steps:

1. **Accept connection:** the worker accepts the connection from the listening socket, creates connection state, and watches read events.
2. **Receive request:** when the client socket is ready, the worker reads data incrementally, parses HTTP, and selects `server`/`location` per configuration.
3. **Select upstream:** if `location` uses `proxy_pass`, the worker picks a backend from the `upstream` group and opens or reuses an upstream connection.
4. **Forward request:** the worker sends the request to the backend over a non-blocking socket. If connecting or writing is not yet ready, it resumes when the appropriate event fires.
5. **Receive response:** the worker reads headers and body from the backend. Depending on buffering mode, data may reside in Nginx buffers, spill to temporary disk files, or stream incrementally to the client.
6. **Send to client:** the worker watches writability on the client socket. Once sent, the connection may be kept alive for reuse or closed according to protocol and configuration.

On a typical proxy path, Nginx manages **at least two active network connections** for one proxied request: one on the client side and one on the backend side. A request can finish while the connection stays alive, and a keep-alive connection can carry multiple sequential requests.

### Distinguishing Connection, Request, and Stream

- **TCP connection:** a transport-layer channel that exists for a duration and has a corresponding socket/file descriptor.
- **HTTP request:** a single application interaction; an HTTP/1.1 keep-alive connection can serve multiple requests sequentially over time.
- **HTTP/2 stream:** requests/responses can be multiplexed over a single TCP connection, so the number of active requests and sockets need not be equal.
- **WebSocket:** after upgrading over HTTP/1.1, the connection can remain open long-term for bidirectional transfer; the event loop still waits on read/write events on both sockets.
- **gRPC:** typically uses HTTP/2 and may use long-lived streaming; Nginx handles I/O by events and requires appropriate protocol forwarding configuration, such as `grpc_pass`.

With HTTP/3, if Nginx is built and configured with QUIC support, the transport uses UDP with its own handshake and stream management. The principle of event-driven I/O still applies, though HTTP/3 should not be equated with a traditional TCP connection.

## 5. Buffering, Backpressure, and Slow Clients

A practical reverse proxy challenge is **the backend producing data faster than the client can receive it**. A single successful `send()` does not mean the client has read the entire response.

With `proxy_buffering on;`, Nginx tries to read the response from the backend promptly, using buffers and temporary files when needed. This typically frees the backend earlier when clients are slow, at the cost of Nginx memory or disk I/O and potential added latency for data meant to stream immediately.

With `proxy_buffering off;`, the response is forwarded incrementally as Nginx receives it from the upstream; Nginx generally does not try to read the full backend response as fast as possible. If the client cannot keep up, pressure propagates back to the upstream and holds the backend connection longer.

```text
Fast backend
    |
    v
[Upstream socket] -> [Nginx Buffer] -> [Client socket] -> Slow client
                          |
                          +--> May use temp files when buffering is enabled
```

**Backpressure** is the condition where a slow consumer forces the producer to slow down or pause sending more data. It manifests as full buffers, `send()` temporarily unable to write, the worker stopping reads, or the upstream connection having to wait. This is necessary throttling behavior to prevent unbounded memory consumption.

Choosing buffering on or off depends on traffic patterns:

| Scenario | Consideration |
|---|---|
| Normal JSON/HTML from backend | Buffering is usually beneficial when clients are slow and the backend should finish quickly |
| Server-Sent Events, continuous streaming data | May need buffering disabled for the specific streaming endpoint |
| Large downloads | Must account for buffers, temp files, disk throughput, and client receive rate |
| WebSocket | After the protocol upgrade tunnel is established, bidirectional traffic follows different mechanics than regular HTTP response buffering |

Non-blocking sockets prevent the worker from stalling on network waits, but **do not eliminate buffer, bandwidth, or memory limits**.

## 6. Illustrative Configuration

The following minimal configuration follows `nginx.conf` structure. Assume two HTTP backends are running on `127.0.0.1:9001` and `127.0.0.1:9002`; Nginx receives requests on port `8080`.

```nginx
worker_processes auto;

events {
    worker_connections 4096;
}

http {
    log_format upstream_timing
        '$remote_addr "$request" status=$status '
        'request_time=$request_time '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_response_time=$upstream_response_time';

    upstream app_backend {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        keepalive 32;
    }

    server {
        listen 8080;
        server_name localhost;
        access_log logs/access.log upstream_timing;

        location / {
            proxy_pass http://app_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
            proxy_buffering on;
        }
    }
}
```

Reading this configuration from the event-model perspective:

- `worker_processes auto` allows multiple workers to execute in parallel; each worker still manages multiple sockets via an event loop.
- `worker_connections 4096` is the configured connection limit **per worker**, covering client connections, upstream connections, and other connections managed by the worker. It does not mean Nginx is guaranteed to serve 4,096 concurrently proxied clients per worker.
- `upstream app_backend` defines two backends. Without another algorithm declared, Nginx normally load-balances via round-robin among eligible servers.
- `keepalive 32` sets the maximum number of **idle upstream connections cached per worker** for this upstream group; it is not a limit on total active upstream connections.
- `proxy_http_version 1.1` and an empty `Connection` header enable persistent HTTP/1.1 upstream connections; Nginx does not have to open a new TCP connection for every request if an eligible cached connection exists.
- `proxy_connect_timeout` controls the time allowed to establish a connection to the backend. `proxy_read_timeout` controls the wait time **between successive read operations from the upstream**, not a time budget for the entire request.
- `$request_time` and `$upstream_response_time` allow comparing total Nginx processing time against upstream time; they must be interpreted taking upstream retry attempts and logging semantics into account.

Test the configuration after placing the file appropriately in your Nginx environment:

```bash
nginx -t
nginx -s reload
curl -v -H "Host: localhost" http://127.0.0.1:8080/api/items
```

`nginx -t` validates syntax and referenced files before reload. If the backend is not running yet, `curl` may receive **502 Bad Gateway**; that is an upstream connection or response error, not evidence that Nginx's event loop is broken.

### A Capacity Calculation to Avoid Misconceptions

Suppose there are **4 workers**, each configured with `worker_connections 4096`. The total configured limit across workers is roughly **16,384 worker-managed connections**. If each active proxied session simultaneously uses one client socket and one upstream socket, dividing roughly by two gives around **8,192 connection pairs**.

This is only an *illustrative* calculation, **not a guaranteed number of concurrent clients**: idle keep-alive connections, other sockets, file descriptors, OS limits, memory, upstream hold times, uneven worker distribution, and backend limits all change the real outcome. An HTTP/2 request also does not correspond 1:1 to a single socket.

## 7. Operations That Can Still Block a Worker

Non-blocking network I/O does not make every system operation asynchronous. An event loop only works well when handlers yield control promptly.

| Task | Possible Impact | How to Think About It |
|---|---|---|
| Heavy CPU work, slow module code | Worker cannot process other events in the same process in time | Reduce synchronous work on the event loop, distribute load across workers/backends |
| Disk access, file metadata, or slow file reads | Some filesystem operations can block even when network sockets are non-blocking | Evaluate `sendfile`, AIO, or thread pools for supported tasks/OS |
| Compression, TLS processing, complex regexes | Consumes CPU; non-blocking does not eliminate computation time | Monitor worker CPU and profile traffic types |
| Very slow backend | Worker may not be blocked, but requests hold connections, buffers, and timers longer | Check timeouts, concurrency, and upstream capacity |
| Very slow client sending/receiving | Increases open socket count and state memory | Tune timeouts, buffers, and sensible connection/rate limits |

Nginx has optional mechanisms like **thread pools** for certain file I/O operations. This does not contradict the event-driven architecture: socket handling remains primarily event-based, while potentially blocking tasks can be offloaded when supported and configured appropriately.

Similarly, a TLS handshake progresses across multiple non-blocking socket reads/writes, yet cryptographic operations still consume CPU. Enabling HTTPS does not make TLS cost vanish.

## 8. Observing and Diagnosing in Practice

When many requests are slow, identify **where the delay happens**: client side, worker processing loop, upstream connection, or backend.

### 8.1. Useful Measurements

- **Access log:** `$request_time`, `$upstream_connect_time`, `$upstream_header_time`, `$upstream_response_time`, HTTP status, upstream status, and upstream address (when included in `log_format`).
- **Error log:** look for messages such as `worker_connections are not enough`, `too many open files`, `upstream timed out`, or `connect() failed`.
- **Nginx status:** the `stub_status` module (when built/enabled) reports `Active` connections and `Reading`, `Writing`, `Waiting` states.
- **Operating system:** inspect TCP socket counts, file descriptors, per-worker CPU, RAM, and disk I/O.
- **Backend:** monitor latency, work queues, connection pools, and backend CPU; Nginx cannot create processing capacity that the backend lacks.

Note on interpreting `stub_status`: `Waiting` typically includes idle keep-alive connections; `Reading` and `Writing` represent Nginx activity states, not exact read/write byte counters. `Active` is not the number of requests currently executing inside the backend.

Useful Linux inspection commands (choose according to permissions and deployment environment):

```bash
nginx -t
nginx -T
ps -ef | grep nginx
ss -s
ss -tan state established
```

`nginx -T` prints the effective configuration after validation, helping cross-check `events`, `http`, `server`, and `location` blocks. `ss` shows TCP connection states at the OS level; do not equate TCP connection count 1:1 with in-flight requests.

### 8.2. Mapping Symptoms to Causes

| Symptom | Possibilities to Investigate | Next Checks |
|---|---|---|
| Many `Waiting` connections, low CPU | Many clients holding HTTP keep-alive | Check `keepalive_timeout`, file descriptor counts, and traffic sources |
| Many `Writing` connections, slow client reads | Output constrained by clients or network | Check client speed, buffers, bandwidth, and rate limits |
| Increasing `$upstream_connect_time` | Slow TCP connect to backend, overloaded backend, or network issue | Check TCP, listen backlog, upstream address, backend connection count |
| High `$upstream_response_time` | Backend slow to process or slow to return data | Check backend traces/logs, CPU, database, and backend timeouts |
| HTTP **502** | Cannot connect, upstream closed connection, or invalid response… | Read error log and verify backend address/port |
| HTTP **504** | Timeout while interacting with upstream | Cross-check logs, timeouts, and backend latency |
| `worker_connections are not enough` | Worker reached its configured connection limit | Check `worker_connections`, file descriptors, and actual socket counts |
| One worker consistently at high CPU | Worker busy with CPU-heavy tasks or long synchronous module work | Inspect process, request content, and enabled modules |

Raising connection limits is only helpful after verifying process and OS file descriptor limits, memory resources, and backend capacity. Simply increasing `worker_connections` will not resolve an overloaded backend.

## 9. Connecting to Other Nginx Features

Thinking in terms of events and non-blocking I/O explains the behavior of many features you will encounter in practice:

- **Virtual hosts and `location`:** determine how requests are routed after reading/parsing data; do not require a separate worker per route.
- **Upstreams and load balancing:** workers select backends, watch upstream sockets, and can reuse idle connections.
- **Cache:** can reduce requests sent to backends while requiring attention to memory and disk I/O costs.
- **TLS/HTTPS:** connections are event-managed but still incur encryption CPU costs.
- **WebSocket/gRPC:** long-lived connections or streams cause connection counts and request/stream counts to diverge significantly; timeouts and buffering must fit the protocol.
- **Access control and rate limiting:** decide which requests/connections proceed and throttle resource use, complementing high-concurrency handling.
- **Logging:** links overall duration, upstream timing, and socket status to isolate bottlenecks.

The same architecture can serve static sites, proxy APIs, stream long-lived data, or balance multiple backends, but good configuration requires examining the **data path** and **potential wait points** of each traffic type.

## 10. Self-Check

**Question 1.** A worker is proxying request A and A's backend has not replied yet. Why can the worker still process request B?

**Explanation:** the worker registers interest in data on A's upstream socket and continues handling other ready events. Socket A does not stall the worker in a blocking read call.

**Question 2.** Does `worker_connections 4096` guarantee that a worker can proxy 4,096 clients concurrently exchanging data with a backend?

**Explanation:** no. A proxied session typically uses both a client socket and an upstream socket; in addition, file descriptor limits, memory, keep-alive connections, and other resources apply.

**Question 3.** When clients read responses very slowly, does disabling `proxy_buffering` always improve performance?

**Explanation:** no. With buffering disabled, reading from the upstream is tied more closely to the client's send rate, which can hold backend connections open longer. For streaming, however, low per-chunk latency may matter more.

**Question 4.** Nginx uses non-blocking I/O, yet worker CPU hits 100%. Is there a contradiction?

**Explanation:** no. Non-blocking avoids **waiting on network I/O**, while HTTP parsing, TLS, compression, and module code still require CPU. A long-running synchronous task can slow down every connection managed by that worker.

**Question 5.** When `upstream timed out` appears in the log, can we conclude that `epoll` or `kqueue` is malfunctioning?

**Explanation:** not yet. You must check backend reachability, processing latency, upstream limits, and configured timeouts first. Timeouts occur even when the event loop is operating normally.

---

**Practical takeaway:** Nginx achieves high connection concurrency through **multiple workers**, **non-blocking sockets**, **I/O readiness notifications**, and **saving state to resume on subsequent events**. Actual load capacity still depends on CPU, memory, file descriptors, timeouts, buffers, network, and backends; rely on metrics and logs to tune appropriately.
