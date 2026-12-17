# Role of the Master Process and Worker Processes in Nginx

## 1. Why Does Nginx Split into Master and Worker Processes?

Nginx is an event-driven web server and reverse proxy. When serving many concurrent HTTP/HTTPS connections, Nginx typically does not create a dedicated process or thread for each connection. Instead, it uses **one master process for coordination** and **multiple worker processes to handle network traffic**. This architecture suits tasks such as serving static files, routing by virtual host and location, forwarding to upstreams, load balancing, TLS termination, WebSocket, and gRPC.

In the **NETWORK_PROXY_NGINX** module, understanding the boundary between these two process types helps explain why Nginx can handle high concurrency, how configuration changes occur with minimal disruption, and how to isolate root causes when a backend responds slowly.

After this lesson, learners will be able to:

- Distinguish the responsibilities of the master, workers, and optional helper processes.
- Trace the path of a request from the listening port to the backend.
- Explain the mechanisms for starting, supervising workers, reloading, and stopping Nginx.
- Relate worker count, connection limits, and operating system resources to actual serving capacity.
- Use commands and logs to inspect the running architecture.

## 2. The Big Picture

~~~mermaid
flowchart TB
    C["Client: browser or API consumer"]
    S["Listening socket: e.g. 80, 443, 8080"]
    M["Master process<br/>reads config, prepares sockets,<br/>spawns and manages workers"]
    W1["Worker 1<br/>event loop"]
    W2["Worker 2<br/>event loop"]
    WN["Worker N<br/>event loop"]
    U["Upstream backend<br/>application, API service"]
    C --> S
    M -->|spawns and supervises| W1
    M -->|spawns and supervises| W2
    M -->|spawns and supervises| WN
    S -->|worker accepts connections| W1
    S -->|worker accepts connections| W2
    S -->|worker accepts connections| WN
    W1 <-->|proxy request / response| U
    W2 <-->|proxy request / response| U
    WN <-->|proxy request / response| U
~~~

This is a conceptual diagram: the master prepares listening sockets, while workers use the inherited sockets to accept connections according to the operating system mechanism and Nginx configuration. **The master does not sit between the client and workers to forward each request.** During normal operation, the data path flows through workers.

| Component | Main Responsibilities | Directly Serves Requests? |
| --- | --- | --- |
| **Master** | Reads and applies configuration, manages sockets, spawns/supervises workers, handles control signals, coordinates reloads and shutdowns. | Does not handle normal HTTP traffic. |
| **Worker** | Accepts connections, performs TLS handshakes, parses HTTP, selects virtual host/location, serves content, forwards to upstreams, writes logs, and returns responses. | Yes. |
| **Cache manager / cache loader** (when corresponding cache configuration is enabled) | Manages disk cache size and loads cache metadata after startup. | Not a normal HTTP-serving worker. |

Not every deployment displays the same number of processes: worker count depends on configuration, and helper processes only appear when the corresponding feature is enabled.

## 3. Master Process: Lifecycle and Configuration Management

### 3.1. When Nginx Starts

A typical startup sequence on Unix/Linux operating systems:

1. Nginx reads the main configuration and files declared via `include` directives.
2. Nginx validates syntax and prepares required resources: listening sockets, log files, and shared memory zones.
3. The master spawns workers according to the **worker_processes** value. Workers inherit the resources they need from the master.
4. Workers initialize their event loop and begin accepting and processing connections.
5. The master monitors worker lifecycles and receives administrative signals.

In a typical installation, the master process may run with elevated privileges to bind low ports (such as 80/443), and workers then switch to a less-privileged account via the **user** directive. If the master is already started as an unprivileged account, the **user** directive cannot escalate privileges or switch to another account. Permissions on TLS certificate files, logs, cache, and sockets must be configured appropriately for the deployment environment.

### 3.2. What Does the Master Do When a Worker Fails?

The master receives notification when a worker terminates and can normally spawn a replacement worker to maintain the desired count. Connections held by the crashed worker may be dropped; the new worker only accepts new connections. Therefore, **automatic worker restart restores serving capacity but does not guarantee that all in-flight requests will complete**.

If all workers fail repeatedly, merely seeing the master still alive is insufficient to conclude the service is healthy. You must check worker PIDs, the error log, connectivity, and actual responses.

### 3.3. The Master Is Not Where Application Processing Happens

The master does not execute API logic, call backends on behalf of workers, or process individual HTTP request bodies. This separation of duties keeps control operations, such as configuration reloads, isolated from the request-processing path. When one worker is busy with many connections or heavy tasks, other workers can still proceed with their work within available resources.

## 4. Worker Process: Where Connections and Requests Are Handled

### 4.1. How Does One Worker Handle Many Connections?

A worker uses an **event loop** together with the operating system's I/O event notification mechanism, typically `epoll` on Linux or `kqueue` on BSD systems. When a socket has no data ready yet, the worker can continue handling other sockets without keeping a dedicated thread blocked per connection.

Simplified lifecycle of a connection:

1. The worker accepts a ready TCP connection on the listening socket.
2. If HTTPS is used, the worker performs the TLS handshake and decrypts data according to the SSL/TLS configuration.
3. The worker reads and parses the HTTP request; applies `server` block, `location`, rewrite, access control, rate limit, and related directives.
4. For static content, the worker reads/sends data. For reverse proxy, the worker opens or reuses a connection to the upstream and forwards the request.
5. The worker receives the backend response, applies appropriate processing such as headers, caching, or logging, and sends it to the client.
6. If HTTP keep-alive remains active, the worker can keep the connection to serve the next request; otherwise, the connection is closed.

WebSocket connections can remain open for a long time after protocol upgrade; gRPC over HTTP/2 can also keep multiple streams over a long-lived connection. That makes **connection hold time** important alongside requests per second.

The event-driven model allows handling many connections with fewer threads than the "one thread per connection" model. However, it should not be assumed that every operation in every Nginx build runs strictly single-threaded: certain features, such as thread pools for file I/O tasks, can use helper threads when configured.

### 4.2. Where Does a Reverse Proxy Request Travel?

For example, a client sends **GET /api/products** to Nginx:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant W as Nginx worker
    participant B as Backend API
    C->>W: Connect and send GET /api/products
    Note over W: Select server/location; apply rules
    W->>B: Proxy request via upstream
    B-->>W: HTTP 200 + JSON
    Note over W: Process headers, log, cache if configured
    W-->>C: HTTP 200 + JSON
~~~

The master prepared the infrastructure for workers to operate, but does not participate in each arrow of this request/response sequence. When the backend is slow, the worker waits on I/O events from the backend and continues serving other connections; however, waiting connections still consume file descriptors and memory.

### 4.3. Relationship Between Workers and CPU

Each worker is a separate process with its own address space and can be scheduled by the operating system on a CPU core. For network I/O-bound workloads, a single worker can manage very many connections. For CPU-intensive workloads such as TLS handshakes, encryption, or content processing, CPU core count and load distribution across workers have a noticeable impact.

Setting **worker_processes auto** lets Nginx determine the worker count based on detected CPUs. This is a reasonable starting point, though in containers with CPU quotas, high TLS workloads, or shared resources, real measurements are still required. Increasing worker count indefinitely does not scale throughput indefinitely due to context-switching overhead, memory usage, and backend limits.

## 5. Illustrative Configuration

The following example shows an HTTP reverse proxy with two backends. This is a learning configuration assuming the host has an **nginx** account, appropriate log/PID directories, and two applications listening on ports 9001 and 9002. Paths and user must be adjusted per operating system; serving real HTTPS requires adding **listen 443 ssl**, TLS certificates, and private keys.

~~~nginx
user nginx;
worker_processes auto;
pid /run/nginx.pid;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    upstream api_backends {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        keepalive 32;
    }

    server {
        listen 8080;
        server_name example.local;
        access_log /var/log/nginx/access.log combined;

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_pass http://api_backends;
        }
    }
}
~~~

In this configuration:

| Directive | Relation to Process Architecture |
| --- | --- |
| **worker_processes auto** | Determines how many workers the master spawns and manages. |
| **worker_connections 2048** | Sets the limit on concurrent connections **each worker** can open, subject to system limits. |
| **events** | Contains connection and event-handling settings for workers. |
| **upstream api_backends** | Declares a backend group for workers to pick targets and forward requests. |
| **keepalive 32** inside upstream | Allows caching idle upstream connections per worker, up to the configured limit and applicable version behavior; it does not mean only 32 requests can be handled. |
| **server / location / proxy_pass** | Describes rules that workers apply when processing requests; does not spawn a separate master or worker per location. |
| **error_log / access_log** | Records errors and traffic; entries can originate from different processes. |

The **worker_processes** and **events** directives belong to the global/coordination layer; HTTP rules live in **http**, **server**, and **location**. A host with dozens of virtual hosts or locations still shares the same Nginx worker pool rather than running a dedicated worker per website.

### Do Not Confuse `worker_connections` with Maximum Users

Suppose Nginx has 4 workers and **worker_connections 2048**. The arithmetic product is **4 × 2048 = 8192 connections** by worker configuration limit, but **it is not a guarantee of serving 8,192 concurrent clients**:

- A reverse proxy request can simultaneously hold both a client-side connection and an upstream-side connection; both consume connection/file descriptor resources.
- Keep-alive, WebSocket, HTTP/2, and backend processing time determine how many connections remain open.
- Process file descriptor limits (e.g., **ulimit -n** or **worker_rlimit_nofile**), memory, CPU, backlog, and backend capacity may be lower than the configured limit.
- Real traffic should be measured in concurrency, requests/second, latency, and error rate rather than just reading two worker parameters.

Therefore, the first tuning step is identifying the bottleneck: worker CPU, connection/file descriptor count, upstream timeouts, disk speed, or the backend itself.

## 6. Reload and Shutdown: Why Can Configuration Change with Minimal Disruption?

The master receives control signals. On **reload**, the master attempts to read the new configuration, prepare required resources, and start a new generation of workers. Once the new generation is ready, old workers are instructed to stop accepting new connections and try to finish in-flight requests. If the new configuration cannot be applied, the master keeps the old configuration and running workers.

~~~mermaid
flowchart LR
    A["Master + old workers"] -->|reload/HUP| B["Master validates and applies config"]
    B -->|success| C["Spawn new workers"]
    C --> D["Old workers stop accepting new connections"]
    D --> E["Finish active connections then exit"]
    B -->|failure| F["Continue with old config and workers"]
~~~

Common operational sequence on Linux:

~~~bash
# Check syntax and configuration loadability.
sudo nginx -t

# Only reload after validation succeeds.
sudo nginx -s reload

# Check processes and service response.
ps -o pid,ppid,user,stat,cmd -C nginx
curl -i http://127.0.0.1:8080/
~~~

The **nginx -s** commands require permission to send signals to the master and must target the matching configuration/PID path of the running Nginx instance. On systems using systemd, equivalent operations are typically performed through the service manager according to the distribution's unit.

| Operation | Typical Signal | Key Effect to Remember |
| --- | --- | --- |
| **nginx -s reload** | HUP | Master loads config, spawns new workers if valid; old workers drain gradually. |
| **nginx -s quit** | QUIT | Graceful shutdown, giving existing requests/connections a chance to complete. |
| **nginx -s stop** | TERM | Fast shutdown request; in-flight requests may be terminated. |
| **nginx -s reopen** | USR1 | Reopens log files, commonly used after log rotation. |

**Limits of graceful reload:** long-lived connections such as WebSocket or streams can keep old workers alive longer than expected. The **worker_shutdown_timeout** directive can set a deadline for old workers to exit; upon expiry, remaining connections may be closed. Hence "minimal-disruption reload" does not mean "connections are never dropped." Applications should support reconnecting when appropriate.

## 7. Observing Master and Workers in Practice

On Linux, you can inspect the parent-child relationship with:

~~~bash
ps -o pid,ppid,user,stat,cmd -C nginx
pgrep -a nginx
~~~

Illustrative output (PIDs and accounts vary by host):

~~~text
  PID  PPID USER   STAT CMD
 1200     1 root   Ss   nginx: master process /usr/sbin/nginx
 1201  1200 nginx  S    nginx: worker process
 1202  1200 nginx  S    nginx: worker process
~~~

Here, PID 1200 is the master, and the two workers have **PPID 1200**. To monitor other key signals:

~~~bash
# Identify which ports Nginx is listening on.
sudo ss -lntp

# Read operational errors: permissions, sockets, timeouts, upstreams...
sudo tail -f /var/log/nginx/error.log

# View access log, if the corresponding path is configured.
sudo tail -f /var/log/nginx/access.log

# View the full configuration after processing include directives.
sudo nginx -T
~~~

The **nginx -T** command can print sensitive paths or configuration values, so only share its output after reviewing it. In containers, log paths and how Nginx runs may differ; many images send logs to stdout/stderr. When Nginx runs in the foreground with **daemon off;**, the normal master/worker model can still exist.

If compiled with the **stub_status** module, you can add an endpoint to track total active connections and Reading/Writing/Waiting states. Example inside an internally restricted **server**:

~~~nginx
location = /nginx_status {
    stub_status;
    allow 127.0.0.1;
    deny all;
}
~~~

**stub_status** provides a connection-level view, while **ps/top** or OS metrics reveal CPU, RSS, worker PIDs, and file descriptors. Do not infer worker count solely from the connection count shown in `stub_status`.

## 8. Common Scenarios and How to Analyze Them

| Symptom | How It Relates to Master/Worker | Practical Check |
| --- | --- | --- |
| Old worker PIDs remain after reload | Old workers may be finishing requests or holding long-lived connections. | Compare PIDs before/after reload; check WebSockets and **worker_shutdown_timeout**. |
| Master is alive but many requests fail | Workers may be crashing repeatedly or hitting resource limits. | Check worker count, error log, CPU/RAM, and file descriptor limits. |
| Seeing **worker_connections are not enough** | A worker reached its open connection limit. | Observe client/upstream connection counts, **worker_connections**, **ulimit -n**, and connection hold duration. |
| Many HTTP **502 Bad Gateway** errors | Worker did not receive a valid upstream response; cause may be backend, network, or protocol. | Read error log, verify upstream is listening, check connectivity and **proxy_pass** config. |
| Many HTTP **504 Gateway Timeout** errors | Worker waited on upstream beyond configured timeout. | Measure backend latency and timeouts like **proxy_connect_timeout**, **proxy_read_timeout**. |
| High worker CPU, rising latency | TLS, HTTP parsing, compression, content processing, or network load may cause saturation. | Compare per-PID worker CPU, traffic, profile, and backend latency before increasing worker count. |
| Worker cannot open logs or static files | Worker account may lack permissions, even though master started with higher privileges. | Check **user**, directory/file permissions, and **permission denied** errors. |

For example, when an upstream drops connections and Nginx returns **502**, "increasing `worker_processes`" generally will not fix the root cause. First verify that the backend is actually running, the address/port are correct, and inspect the error log. Similarly, when seeing WebSocket connections persist across a reload, treat it as a consequence of old worker draining before concluding the reload is hung.

## 9. Mini Lab: Verify Each Process's Role Yourself

Assuming you have a test machine with a running Nginx instance and appropriate administrative privileges:

1. Run **ps -o pid,ppid,user,stat,cmd -C nginx** and identify the master PID, worker PIDs, and their PPID relationship.
2. Record the PID list, then validate syntax with **nginx -t** and reload with **nginx -s reload**. Observe how worker PIDs change while the master usually keeps its PID.
3. Call a test virtual host or reverse proxy endpoint with **curl**. Cross-check the access log and error log if errors occur.
4. Read **worker_processes** and **worker_connections** in the active configuration. Explain why their product does not equal guaranteed concurrent requests.
5. If using WebSocket or long-lived connections, observe old workers after reload and explain why they can stay alive for some time.

Only perform reloads in a test environment or where you are authorized to modify the service. There is no need to intentionally kill workers in a live production system to prove self-recovery.

### Self-Check Questions

1. Why does an Nginx instance with 100 virtual hosts not need to spawn 100 workers?
2. What must the master do when receiving HUP, and how do old workers handle open connections?
3. In a reverse proxy, why can a single client consume more than one file descriptor on the Nginx side?
4. If the backend is slow while workers remain healthy, what is the next diagnostic step?
5. Why might response times fail to improve when increasing **worker_processes** if the backend is already overloaded?

## 10. Key Takeaways

- **The master manages configuration and process lifecycle; workers directly serve HTTP/HTTPS traffic.**
- **Each worker handles many connections using an event loop**, leveraging asynchronous I/O without needing one process per client.
- On a successful reload, **a new generation of workers takes over new traffic** while old workers are instructed to drain gracefully; long-lived connections must be accounted for.
- **Worker count and connection count are technical limits, not throughput guarantees.** Tuning Nginx requires measuring OS resources, connection hold times, TLS overhead, and backend capacity.
- When troubleshooting a reverse proxy, distinguish process-management issues, worker overload, and upstream errors; combine PIDs, logs, metrics, and real request testing.
