# Backlog, Connection Queues, and OS TCP Limits

## 1. Why Understand Backlog?

When Nginx receives many TCP connections in a short span, the kernel must accept packets, complete the TCP handshake, and hold completed connections until the Nginx process calls `accept()`. If incoming connection rates exceed how fast Nginx accepts them, queues can fill up. Clients may then experience timeouts, retransmissions, resets, or rising latency.

This symptom is often broadly called a "full backlog," yet a TCP listener has multiple queues with different roles. Additionally, Nginx enforces per-worker connection and file descriptor limits. Raising backlog alone without addressing worker limits or backend capacity may simply shift the bottleneck elsewhere.

In the **NETWORK_PROXY_NGINX** module, understanding backlog and OS TCP limits helps design listeners, balance workers, handle traffic bursts, and pinpoint bottlenecks across client, Nginx, and upstream.

**Learning Objectives:** after this lesson, learners can distinguish between the SYN queue and accept queue, explain listen backlog, `somaxconn`, and `tcp_max_syn_backlog`, configure appropriate `worker_connections`/file descriptors, inspect queues with `ss`, track listen overflows, and build a measurement-driven tuning workflow.

## 2. Distinguishing TCP Listener Queues

When a client opens a TCP connection to a listening port, the kernel handles the handshake before Nginx receives the socket via `accept()`. On Linux, distinguish two primary queues:

1. **SYN queue (incomplete connection queue):** holds state for connection requests currently undergoing the TCP handshake.
2. **Accept queue (completed connection queue):** holds connections that have finished the handshake and are waiting for the application to call `accept()`.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as Linux TCP kernel
    participant N as Nginx worker
    C->>K: SYN
    K->>C: SYN-ACK
    Note over K: Handshake state awaiting ACK sits in SYN queue
    C->>K: ACK
    Note over K: Connection completes, moves to accept queue
    N->>K: accept()
    K-->>N: Accepted socket
    Note over N: Nginx begins handling connection
~~~

### 2.1. SYN Queue

The SYN queue tracks connections that have not yet completed the handshake. On Linux, the related limit is controlled by `net.ipv4.tcp_max_syn_backlog`. Actual limits and kernel management also depend on kernel version, memory, and SYN cookies.

If the server receives many SYNs without completing ACKs, the SYN queue can face pressure. Causes include packet loss, unresponsive clients, unstable networks, or a SYN flood.

### 2.2. Accept Queue

Once the handshake finishes, the connection waits in the accept queue for the application to call `accept()`. On Linux, this queue's length is bounded by the `backlog` argument passed to the `listen()` system call and capped from above by `net.core.somaxconn`.

Nginx can request a backlog length via the `backlog=` parameter in the `listen` directive. This limits completed connections waiting to be accepted, not the maximum number of active TCP connections.

### 2.3. Application Queues Are Not TCP Backlog

After Nginx accepts a socket, the connection leaves the accept queue. The HTTP request is then handled inside the event loop, where it may wait on CPU, upstream, disk I/O, or other resources. Application/backend work queues are a separate layer.

Therefore:

- Full accept queue: Nginx is not calling `accept()` fast enough for completed handshakes.
- Worker out of connections/file descriptors: Nginx cannot open more sockets even though the kernel may have accepted some connections.
- Overloaded upstream: Nginx accepts clients, but the backend processes slowly or stops accepting new connections.
- Busy CPU/event loop: Nginx accepts and processes slowly, causing the accept queue to grow.

## 3. listen backlog in Nginx

### 3.1. Configuring Backlog

In an HTTP server:

~~~nginx
server {
    listen 80 backlog=2048;
    server_name app.example.test;
}
~~~

With HTTPS:

~~~nginx
server {
    listen 443 ssl backlog=2048;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;
}
~~~

For TCP proxying in the `stream` context, listening socket backlog principles also apply:

~~~nginx
stream {
    upstream database_pool {
        server 10.0.0.11:3306;
    }

    server {
        listen 3306 backlog=2048;
        proxy_pass database_pool;
    }
}
~~~

`backlog=2048` asks Nginx to use a backlog of 2048 for the listening socket. According to Nginx documentation, the default is 511 on most platforms; FreeBSD, DragonFly BSD, and macOS use -1. Always check documentation and behavior for your specific build and OS.

### 3.2. Backlog Is Capped by somaxconn

On Linux, if Nginx requests a backlog larger than `net.core.somaxconn`, the kernel caps the effective value at `somaxconn`.

Example:

~~~text
Nginx listen backlog = 4096
net.core.somaxconn    = 1024
Effective accept backlog is capped at 1024
~~~

Increasing `backlog=` in Nginx without increasing or checking `somaxconn` may yield no desired effect.

### 3.3. Backlog Is Not the Concurrent Connection Limit

Backlog is only the number of completed connections waiting for Nginx to call `accept()`. When a worker calls `accept()`, the socket is removed from the queue. A listener with a backlog of 2048 can still serve tens of thousands of open connections if workers, file descriptors, memory, and the system have capacity.

Conversely, raising backlog to 50,000 does not give Nginx more worker connections, CPU, or file descriptors. It only lets the kernel hold a larger queue of waiting connections briefly, which can increase wait times when overloaded.

## 4. Related Linux TCP Limits

| Parameter | Scope of Effect | Role |
| --- | --- | --- |
| `net.core.somaxconn` | Accept queue | Upper bound on application-requested backlog |
| `net.ipv4.tcp_max_syn_backlog` | SYN queue | Limit on incomplete connection requests |
| `net.ipv4.tcp_syncookies` | TCP handshake | Protection mechanism when SYN queue is under pressure |
| `net.ipv4.tcp_abort_on_overflow` | Accept queue overflow | Controls whether the kernel resets connections when the accept queue is full |
| `net.ipv4.ip_local_port_range` | Outbound connections | Ephemeral port range for connections leaving the host |
| `fs.file-max` | System-wide | System-level file descriptor limit |

Not all parameters above control the same queue. In particular, `tcp_max_syn_backlog` does not replace `somaxconn`.

### 4.1. somaxconn

View current value:

~~~bash
sysctl net.core.somaxconn
cat /proc/sys/net/core/somaxconn
~~~

This parameter sets the upper limit for listening socket accept backlogs on Linux. The default has been 4096 since Linux 5.4; older kernels commonly used 128. Check the actual value on your machine instead of assuming all distributions match.

### 4.2. tcp_max_syn_backlog

~~~bash
sysctl net.ipv4.tcp_max_syn_backlog
~~~

This parameter relates to how many SYN requests can be held in incomplete handshake state. Raising it can help absorb legitimate connection bursts, though it also increases memory demand and does not fix a congested accept queue or worker.

When SYN cookies are enabled and the kernel switches to them, `tcp_max_syn_backlog` may no longer act as the logical limit for tracked SYN requests in the usual way. Therefore, read SYN cookie counters too, not just the sysctl value.

### 4.3. SYN Cookies

`net.ipv4.tcp_syncookies` allows the kernel to use SYN cookies in certain situations where the SYN queue overflows. This mechanism helps defend against some forms of SYN floods without retaining per-SYN request state in the conventional manner.

SYN cookies are a protection mechanism, not a substitute for sizing backlog or scaling accept capacity. Do not disable them just to test a load configuration.

### 4.4. tcp_abort_on_overflow

When the accept queue is full, `net.ipv4.tcp_abort_on_overflow` affects how the kernel handles new connections. With default behavior, the kernel generally lets clients retry rather than actively resetting immediately; enabling this parameter can cause connections to be reset when the listener cannot accept fast enough.

On Linux, this parameter defaults to false.

Do not enable it to "fix backlog." It changes how clients observe failures and can cause applications to surface explicit connection resets. Only adjust it when you understand the impact and have a specific operational reason.

## 5. worker_connections and File Descriptor Limits

Kernel backlog does not replace internal connection limits inside Nginx. Each worker has a connection cap governed by `worker_connections`.

### 5.1. Basic Configuration

~~~nginx
worker_processes auto;
worker_rlimit_nofile 65535;

events {
    worker_connections 8192;
}
~~~

`worker_connections` sets the maximum number of connections one worker can open simultaneously. This includes both client-side connections and upstream connections, plus any other socket connections managed by the worker.

In a simple reverse proxy, an active request usually requires at least one client socket and one upstream socket. Thus, you cannot assume `worker_connections 8192` means 8192 active proxy clients per worker.

### 5.2. File Descriptor Limits

Each socket uses a file descriptor. Nginx also needs descriptors for log files, static files, cache files, and other resources.

Limits that must be coordinated:

- `worker_connections` in `events`.
- `worker_rlimit_nofile` in the main context.
- `RLIMIT_NOFILE` limit the worker is allowed to receive.
- systemd `LimitNOFILE` if Nginx runs as a service.
- `fs.file-max` system-wide.

Check process limits:

~~~bash
ps -o pid,ppid,stat,cmd -C nginx
cat /proc/<worker-pid>/limits
ls /proc/<worker-pid>/fd | wc -l
~~~

Replace `<worker-pid>` with an actual worker PID from the process list. When operating multiple instances or containers, verify the exact PID and namespace.

### 5.3. Estimating Capacity

Theoretical total connections under Nginx configuration are roughly:

\[
C_{\text{theoretical}} =
N_{\text{workers}} \times \text{worker\_connections}
\]

This is only a raw configuration ceiling, not actual client capacity. Real capacity is bounded by file descriptors, CPU, RAM, socket buffers, upstream connections, TLS traffic, backends, and OS resources.

If each concurrent proxied client needs a socket to the backend, active clients can be significantly lower than total `worker_connections`. Upstream keepalive can reuse backend sockets and cut churn, though it does not eliminate connection limits.

## 6. Worker Accept and Connection Distribution

Nginx uses worker processes and event loops to accept, read, and write sockets. When multiple workers share a listener, how the kernel wakes workers and distributes connections can impact burst performance.

### 6.1. accept_mutex

The `accept_mutex` directive controls whether workers take turns acquiring the right to accept new connections. Depending on Nginx version, listener config, and OS, this mechanism can reduce multiple workers waking up simultaneously when few new connections arrive.

Do not enable or disable `accept_mutex` purely from a generic rule. Measure CPU, connections per worker, accept latency, and throughput on your running Nginx version.

In modern Nginx versions, `accept_mutex` defaults to `off`. Nginx documentation also notes it is unnecessary on systems supporting `EPOLLEXCLUSIVE` or when using `reuseport`.

### 6.2. multi_accept

The `multi_accept` directive lets a worker accept multiple new connections in one event loop iteration. When off, a worker accepts one new connection per event cycle.

~~~nginx
events {
    worker_connections 8192;
    multi_accept off;
}
~~~

Enabling `multi_accept` can help a worker drain a burst of pending connections quickly, though it can also concentrate more work onto one worker at a given moment. It is not a way to expand backlog or total capacity.

### 6.3. reuseport

On Linux and OSes supporting `SO_REUSEPORT`, Nginx can create a dedicated listening socket per worker:

~~~nginx
server {
    listen 80 reuseport backlog=4096;
}
~~~

The kernel distributes incoming connections across those sockets. This can reduce accept contention in some workloads, though it is not universally better for every system. Verify OS compatibility, worker balance, and how multiple addresses/listeners are deployed.

When using `reuseport`, do not assume a single backlog value represents total service capacity: each worker has its own listener, so inspect each socket/worker during diagnostics.

For listeners using `reuseport`, `accept_mutex` is no longer the primary coordination mechanism across workers for that listener. Do not enable both expecting additive gains; benchmark your actual configuration to pick the right distribution strategy.

## 7. Measuring the Accept Queue on Linux

### 7.1. Using ss

Check a port 80 listener:

~~~bash
ss -lntp 'sport = :80'
~~~

Example:

~~~text
State  Recv-Q  Send-Q  Local Address:Port  Process
LISTEN 180     2048    0.0.0.0:80          users:(("nginx",pid=1200,fd=6))
~~~

For listening sockets on Linux:

- `Recv-Q` shows the current number of connections waiting in the accept queue.
- `Send-Q` shows the maximum backlog limit of the accept queue.

In the example, 180 connections are waiting to be accepted on a listener with a backlog of 2048. This is a point-in-time snapshot; sample continuously as load rises to see whether the queue repeatedly approaches the limit.

Do not read `Recv-Q` on `ESTABLISHED` sockets the same way. For connected sockets, `Recv-Q` means bytes waiting for the application to read.

### 7.2. Monitoring the SYN Queue and Overall TCP State

~~~bash
ss -s
ss -tan state syn-recv
ss -lntp
~~~

`ss -tan state syn-recv` helps observe sockets in `SYN-RECV` state at sampling time. It does not always reflect all SYN requests handled via SYN cookies.

### 7.3. Reading Kernel Counters

On Linux, inspect extended TCP counters:

~~~bash
nstat -az | grep -E 'ListenOverflows|ListenDrops|Syncookies'
~~~

Key counters:

| Counter | General Meaning |
| --- | --- |
| `TcpExtListenOverflows` | Number of times the listen accept queue overflowed |
| `TcpExtListenDrops` | Number of packets/connections dropped in the listen path; can rise for multiple reasons |
| `TcpExtSyncookiesSent` | Number of SYN cookies sent |
| `TcpExtSyncookiesRecv` | Number of ACKs matching SYN cookies received |
| `TcpExtSyncookiesFailed` | Number of SYN cookie verification failures |

Counters are typically cumulative since boot. Compare deltas over a time window alongside connection traffic rather than looking at absolute values alone.

Example:

~~~bash
nstat -az TcpExtListenOverflows TcpExtListenDrops
sleep 10
nstat -az TcpExtListenOverflows TcpExtListenDrops
~~~

If `ListenOverflows` rises while `Recv-Q` repeatedly hits `Send-Q` and connection latency increases, that is strong evidence of accept queue pressure. If `ListenDrops` increases while `ListenOverflows` does not, check other drop causes before concluding the backlog is full.

### 7.4. Process-Level Monitoring

~~~bash
ps -o pid,ppid,stat,cmd -C nginx
cat /proc/<worker-pid>/limits
ls /proc/<worker-pid>/fd | wc -l
~~~

Replace `<worker-pid>` with an actual worker PID. Compare open descriptor counts against the `NOFILE` limit. Do not use the master PID instead of a worker when assessing per-worker limits and usage.

## 8. Controlled Backlog and sysctl Tuning

### 8.1. Start from Evidence

Before increasing values, gather:

- Listener `Recv-Q`/`Send-Q` during peak hours.
- Deltas of `TcpExtListenOverflows` and `TcpExtListenDrops`.
- Connection rate and handshake failure rate.
- CPU, run queue, worker count, and file descriptor counts.
- Client-side accept/connect timing.
- Upstream load, latency, and connection queues.

If the accept queue does not grow and there are no overflows, increasing backlog rarely solves the issue. If the queue fills frequently, determine whether Nginx is failing to accept fast enough due to CPU, workers, event loop, or file descriptors before adjusting.

### 8.2. Example sysctl Configuration

On a dedicated Linux machine with measured load, you can test larger values:

~~~text
# /etc/sysctl.d/99-nginx-listener.conf
net.core.somaxconn = 4096
net.ipv4.tcp_max_syn_backlog = 8192
~~~

Apply:

~~~bash
sudo sysctl --system
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
~~~

These are illustrative values to show configuration syntax, not universal defaults. Both parameters are host-wide and can affect other services. Test in staging or follow your system change process.

### 8.3. Aligning Backlog in Nginx

~~~nginx
worker_processes auto;
worker_rlimit_nofile 65535;

events {
    worker_connections 8192;
}

http {
    server {
        listen 80 backlog=4096;
        server_name app.example.test;
    }
}
~~~

The `listen` backlog value should not exceed effective `somaxconn`. `worker_rlimit_nofile` must also match the limit permitted by the service manager.

### 8.4. systemd and LimitNOFILE

If Nginx runs via systemd, set the service's file descriptor limit using a drop-in:

~~~ini
[Service]
LimitNOFILE=65535
~~~

After changing the unit:

~~~bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
~~~

Only restart the service after validating config and following your rollout plan. Verify the actual worker limit once the service is back up.

## 9. Nginx Listeners and Upstreams Have Separate Backlogs

In a reverse proxy, there are at least two TCP legs:

1. Client opens a connection to the Nginx listener.
2. Nginx opens a new connection or reuses one to the backend listener.

Both listeners have separate backlogs. Raising Nginx's backlog does not enlarge the backend's accept queue. If Nginx accepts clients smoothly but the backend cannot accept fast enough, failures still occur on the Nginx-to-upstream leg.

### 9.1. Reading Symptoms on Both Sides

| Observation | Likely Bottleneck |
| --- | --- |
| Nginx accept queue rises and `ListenOverflows` rises | Nginx listener or worker accept |
| Nginx queue is low but upstream connect timeouts rise | Network, routing, firewall, or backend listener |
| Backend accept queue rises | Backend not accepting connections fast enough |
| Nginx workers nearly out of connections/FDs | Nginx capacity, even if backlog has room |
| Backend CPU/queues high while accept queue is low | Backend accepted connections, but processes requests slowly |

### 9.2. Upstream Keepalive Reduces Connection Churn

~~~nginx
upstream app_backend {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
    keepalive 64;
}

location / {
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_pass http://app_backend;
}
~~~

Upstream keepalive maintains an idle connection pool for reuse, reducing TCP handshakes and new connection pressure on the backend. `keepalive 64` is the maximum idle connections kept in each worker's cache for the upstream group, not a total connection limit to the backend.

Keepalive does not eliminate backlogs: when the pool is insufficient or connections expire, Nginx can still open new connections. Account for total connections possible across all workers and Nginx instances.

## 10. Other OS Limits to Check

### 10.1. System-Wide File Descriptors

~~~bash
sysctl fs.file-max
cat /proc/sys/fs/file-nr
~~~

`fs.file-max` is the system-level file handle limit. If a host runs multiple services, Nginx is not the only process consuming descriptors.

### 10.2. Ephemeral Ports for Outbound Connections

Nginx opens outbound connections to upstreams using temporary source ports. With too many short-lived connections to the same destination, the ephemeral port range and `TIME_WAIT` connections can become a limiting factor.

~~~bash
sysctl net.ipv4.ip_local_port_range
ss -tan state time-wait
~~~

Do not confuse ephemeral port exhaustion with a full accept backlog. This is an outbound limit that can prevent Nginx from opening new upstream connections even while the client-facing listener works fine.

### 10.3. Conntrack and NAT

If traffic traverses NAT or a firewall using connection tracking, the conntrack table can become an independent bottleneck. Monitor firewall/kernel metrics and network devices; raising Nginx backlog will not fix a full conntrack table.

### 10.4. UDP Has No TCP Accept Queue

UDP does not perform a TCP handshake and has no accept queue like a TCP listener. UDP sockets have a receive queue and different buffer limits. Therefore, do not use listen backlog or `somaxconn` to explain UDP packet drops; inspect receive buffers, packet rates, CPU, and dedicated UDP counters.

## 11. Signs That Backlog or Connection Limits Are Bottlenecking

| Symptom | Signals to Cross-Check | Possible Cause |
| --- | --- | --- |
| Client connect timeouts spike during traffic bursts | Accept `Recv-Q` nears `Send-Q`; `ListenOverflows` rises | Nginx cannot accept fast enough |
| New connections get reset | Listen queue overflow and `tcp_abort_on_overflow` | Kernel configured to reset on full queue |
| Nginx logs `too many open files` | Worker FDs near `RLIMIT_NOFILE` | Low file descriptor limit |
| Nginx stops taking connections despite spare backlog | `worker_connections` reached or workers busy | Connection/event loop limit |
| Nginx accepts clients but returns 502/504 | High upstream connect time, growing backend queues | Backend or upstream network bottleneck |
| `SYN-RECV` surges | SYN queue/SYN cookie counters change | Incomplete handshakes, packet loss, or SYN flood |
| Many `TIME_WAIT` sockets and upstream connect errors | Ephemeral ports and outbound connection rate | Source port exhaustion or connection churn |
| CPU spikes during TLS connection bursts | High worker CPU, rising accept queue | TLS handshake or connection handling cost |

No single symptom is sufficient to conclude the root cause. Combine queue snapshots, kernel counters, worker limits, FDs, CPU, and latency on both sides.

## 12. Investigation and Optimization Workflow

A practical workflow can follow these steps:

1. **Identify the affected listener:** record IP address, port, protocol, and the process owning the socket.
2. **Sample queues:** run `ss` repeatedly under load; compare `Recv-Q` against `Send-Q`.
3. **Read kernel counters:** track deltas of `ListenOverflows`, `ListenDrops`, and SYN cookies.
4. **Inspect Nginx workers:** check `worker_connections`, open file descriptors, CPU, and connections per worker.
5. **Check OS limits:** `RLIMIT_NOFILE`, `LimitNOFILE`, `fs.file-max`, `somaxconn`, and `tcp_max_syn_backlog`.
6. **Check upstreams:** collect queue and connection metrics on the backend; measure connect time from Nginx.
7. **Adjust one layer at a time:** raise backlog or connection limits only when data confirms that specific layer is constrained.
8. **Re-benchmark:** compare connection success rate, p95/p99 connect latency, request latency, CPU, FDs, and overflow counters.
9. **Keep rollback ready:** record old values, blast radius, and rollback criteria.

### 12.1. Why Not Raise Backlog Indefinitely?

A large backlog helps absorb brief bursts, but does not make the system process faster. If Nginx consistently accepts slower than connections arrive, a huge queue only forces clients to wait longer before timing out. Pending connections also consume kernel memory and worsen response times.

If load exceeds sustainable capacity, solutions may include adding capacity, reducing connection churn, enabling suitable keepalives, optimizing CPU/event loops, scaling backends, or applying admission control at the appropriate layer.

### 12.2. TLS and Connection Churn

With HTTPS, each new connection also requires a TLS handshake. If clients constantly open and close connections, Nginx both accepts TCP and spends CPU on TLS. Client-side keepalive, session resumption, and TLS tuning can reduce overhead, but must be evaluated alongside security requirements and connection retention budgets.

## 13. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only increasing `listen backlog` | Accept queue grows, yet workers still accept slowly | Measure CPU, workers, FDs, and accept rate |
| Raising `backlog` while `somaxconn` is low | Kernel still caps backlog at `somaxconn` | Align both values and inspect actual `Send-Q` |
| Confusing `tcp_max_syn_backlog` with `somaxconn` | Tuning the wrong queue | Distinguish SYN queue from accept queue |
| Treating backlog as max connections | Wrong capacity estimates | Use `worker_connections`, FDs, RAM, and backend limits |
| Inspecting only the Nginx listener | Misses a full backend accept queue | Inspect upstream listeners too |
| Setting `worker_connections` higher than `NOFILE` | Workers cannot open enough sockets | Align `worker_rlimit_nofile` and OS/service limits |
| Enabling `tcp_abort_on_overflow` casually | Clients see resets instead of retries/timeouts | Keep default unless justified |
| Raising `tcp_max_syn_backlog` without measuring | Uses more queue memory without fixing accept queue | Monitor `SYN-RECV` and SYN cookie counters |
| Using TCP backlog to fix UDP drops | Tuning the wrong layer | Check UDP receive buffers and UDP counters |
| Running load tests directly on production | Causes real service overload | Use staging or a controlled test window |

## 14. Lab Practice: Observing and Changing Backlog

### 14.1. Preparation

Run on a Linux VM or staging host with Nginx. Record initial configuration and sysctl values:

~~~bash
nginx -V
nginx -T
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
sysctl net.ipv4.tcp_abort_on_overflow
~~~

Do not modify production listeners or generate heavy load against systems serving real users.

### 14.2. Configure the Lab Listener

~~~nginx
worker_processes auto;
worker_rlimit_nofile 16384;

events {
    worker_connections 4096;
}

http {
    server {
        listen 8088 backlog=1024;
        server_name localhost;

        location / {
            return 200 "nginx listener lab\n";
        }
    }
}
~~~

Place the config in an isolated lab environment, validate with `nginx -t`, and start/reload the appropriate instance. If running a separate instance, ensure ports and PID/log files do not conflict with running Nginx.

### 14.3. Observe Queues

While sending requests to port 8088, run:

~~~bash
watch -n 1 "ss -lntp 'sport = :8088'"
~~~

Normally the queue stays small because workers accept fast. To observe the backlog grow, you need a controlled concurrency connection test and an adequately isolated environment. Never use SYN flood tools.

### 14.4. Read Counters

~~~bash
nstat -az TcpExtListenOverflows TcpExtListenDrops
~~~

Record values before and after testing. If counters do not rise, you cannot conclude the backlog filled solely because request latency increased; check CPU, FDs, upstreams, and other metrics.

### 14.5. Test Controlled Changes

1. Record the initial `somaxconn` value.
2. Try raising the lab listener backlog to 2048.
3. If necessary, raise `somaxconn` in the VM/staging host so the effective value is not capped.
4. Repeat the exact same workload, duration, and concurrency level.
5. Compare peak queue depth, overflow delta, connect latency, and CPU.
6. Restore original values after the lab if not keeping the new config.

A good result is not merely zero overflows. Ensure latency, CPU, memory, and backend load remain within target bounds.

## 15. Scenario Exercises and Solutions

### Exercise 1 — Backlog 4096, Yet Send-Q Is 128

Nginx is configured with `listen backlog 4096`, but `ss` displays `Send-Q` as 128.

**Answer:** check `net.core.somaxconn`. On Linux, requested backlog is capped by `somaxconn`; the effective value may only be 128. Also verify you are inspecting the right listener/socket.

### Exercise 2 — Recv-Q Is 0, Yet Connect Latency Is High

**Answer:** the accept queue shows no signs of filling at snapshot time. Investigate SYN handshake, packet loss, firewall, DNS, TLS handshake, CPU, and upstreams. Sample during the incident window rather than relying on one snapshot.

### Exercise 3 — ListenOverflows Rising

**Answer:** the kernel recorded accept queue overflows. Cross-check `Recv-Q`/`Send-Q`, CPU, `worker_connections`, FDs, and accept rate. Then determine whether to raise backlog, `somaxconn`, or worker capacity.

### Exercise 4 — High tcp_max_syn_backlog, Yet Overflows Persist

**Answer:** `tcp_max_syn_backlog` relates to the SYN queue; `ListenOverflows` typically reflects the accept queue. Inspect `somaxconn` and Nginx's ability to accept completed connections.

### Exercise 5 — Nginx Runs Out of File Descriptors

Logs report `too many open files` even while the accept queue remains low.

**Answer:** inspect `RLIMIT_NOFILE`, `worker_rlimit_nofile`, `LimitNOFILE`, and `fs.file-max`. Count FDs per worker and check whether `worker_connections` hit its ceiling. Raising backlog will not solve descriptor limits.

### Exercise 6 — Clients Connect to Nginx, Yet Receive 504

**Answer:** the Nginx TCP listener may be operating normally. Inspect upstream connect time, backend accept queue, routing/firewall, backend CPU, and processing time. Backlog on Nginx does not govern backend listeners.

### Exercise 7 — Raising Backlog Lengthens Queue, Yet Latency Keeps Rising

**Answer:** backlog only absorbs bursts. If arrival rate consistently exceeds accept rate, queues accumulate and clients wait longer. You must increase processing capacity or reduce connection churn instead of raising backlog endlessly.

### Exercise 8 — UDP Listener Dropping Packets While somaxconn Is High

**Answer:** `somaxconn` governs TCP accept backlog on Linux. UDP has no TCP accept queue; inspect socket receive buffers, `net.core.rmem_max`, packet rate, CPU, and UDP drop counters.

## 16. Pre-Production Tuning Checklist

- [ ] Identify the exact listener, IP, port, and Nginx instance.
- [ ] Distinguish SYN queue, accept queue, and application/backend queue.
- [ ] Sample `Recv-Q`/`Send-Q` during peak hours.
- [ ] Track `TcpExtListenOverflows` and `TcpExtListenDrops` deltas.
- [ ] Inspect `SYN-RECV` and SYN cookie counters if handshakes behave abnormally.
- [ ] Check Nginx `listen backlog` and effective `somaxconn`.
- [ ] Check `tcp_max_syn_backlog` separately for the SYN queue.
- [ ] Check `worker_connections` and connections per worker.
- [ ] Check `worker_rlimit_nofile`, `LimitNOFILE`, `RLIMIT_NOFILE`, and `fs.file-max`.
- [ ] Check CPU, RAM, TLS handshakes, and event loop.
- [ ] Check upstream listener/backlog and accept capacity.
- [ ] Check ephemeral ports and conntrack when outbound connections fail.
- [ ] Do not use TCP backlog to diagnose UDP receive queues.
- [ ] Change one layer at a time, re-benchmark, and have a rollback plan.
- [ ] Record rationale, old/new values, measurement results, and blast radius.

## 17. Conclusion

Backlog is a queue for absorbing short-term connection arrivals, not a concurrent client limit, nor does it increase Nginx's processing capacity. On Linux, the SYN queue and accept queue are governed by different parameters: `tcp_max_syn_backlog` relates to incomplete handshakes, while Nginx's `listen backlog` is bounded by `net.core.somaxconn` for completed connections awaiting `accept()`.

To tune properly, inspect queues with `ss`, track `ListenOverflows`/`ListenDrops`, check `worker_connections` and file descriptors, and measure the backend listener as well. If the queue fills because workers cannot accept fast enough, raising backlog only prolongs wait times. Adjust based on evidence, benchmark with identical workloads, and keep rollback ready.

**Backlog absorbs bursts; workers, file descriptors, CPU, network, and backends determine how many connections the system can sustain reliably.**

## 18. References

- [Nginx — Core functionality: listen directive](https://nginx.org/en/docs/http/ngx_http_core_module.html#listen): backlog, reuseport, and listener parameters.
- [Nginx — Stream core module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html#listen): listen backlog for TCP/UDP proxies in the `stream` context.
- [Nginx — Events module](https://nginx.org/en/docs/ngx_core_module.html#events): `worker_connections`, `accept_mutex`, and `multi_accept`.
- [Linux man-pages — listen(2)](https://man7.org/linux/man-pages/man2/listen.2.html): backlog and `somaxconn` limits.
- [Linux kernel — IP sysctl](https://docs.kernel.org/networking/ip-sysctl.html): `tcp_max_syn_backlog`, `tcp_syncookies`, and `tcp_abort_on_overflow`.
- [Linux man-pages — tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html): TCP socket behavior and related parameters.
- [systemd.exec — LimitNOFILE](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): service file descriptor limits.