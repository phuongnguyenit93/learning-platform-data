# worker_processes and CPU Resource Allocation

## 1. Goal: Choosing Worker Count Based on Actual Capacity

Nginx uses a single master process to read configuration and manage the lifecycle of worker processes. Workers accept connections and handle requests using an event-driven, non-blocking I/O model. Each worker runs its own event loop and can manage many concurrent connections; Nginx does not spawn a separate process per client connection.

The **worker_processes** directive determines the number of worker processes. The right value depends on how many CPUs the process is actually permitted to use, the workload, container limits, TLS overhead, I/O, and connection settings.

A host with 32 logical CPUs does not mean a container granted 1.5 CPUs should run 32 workers. Conversely, an Nginx instance serving light content that spends most of its time waiting on the network may not need more workers than available CPUs. Start from resource limits and measure under a production-like load.

~~~mermaid
flowchart TD
    A["Nginx starts"] --> M["Master process"]
    M --> C["Read and validate configuration"]
    M --> W["Spawn worker_processes workers"]
    W --> E1["Worker 1\nEvent loop"]
    W --> E2["Worker 2\nEvent loop"]
    W --> E3["Worker N\nEvent loop"]
    E1 --> R["Accept connections, handle I/O,\nproxy requests and responses"]
    E2 --> R
    E3 --> R
~~~

This lesson belongs to the **Performance** chapter of the **NETWORK_PROXY_NGINX** module. The module covers practical Nginx usage as a web server and reverse proxy with virtual hosts, location, upstream, load balancing, and TLS/HTTPS; content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors in front of backends.

### Learning Objectives

After this lesson, you will be able to:

1. Describe the roles of the master process and worker processes.
2. Explain the event-driven model and why a single worker handles many connections.
3. Configure **worker_processes** with a fixed number or **auto**.
4. Distinguish online CPUs, allowed CPUs (cpuset), and CPU time quota.
5. Read CPU limits in cgroup v1/v2 and understand their impact on containers.
6. Configure **worker_cpu_affinity** when pinning workers to specific CPUs is needed.
7. Distinguish worker count from **worker_connections** and file descriptor limits.
8. Estimate connection capacity without confusing it with throughput.
9. Benchmark and observe CPU, latency, request rate, throttling, and worker counts.
10. Choose safe, verifiable configurations with rollback when changing resource allocations.

## 2. Master Process and Worker Processes

Nginx typically runs with one master process and one or more worker processes.

The **master process** is responsible for:

- Reading and evaluating configuration.
- Opening listener sockets and preparing required resources.
- Spawning, monitoring, and managing worker processes.
- Handling reload, shutdown, and binary upgrade signals.
- Starting helper processes when corresponding features are enabled, such as cache manager/loader.

**Worker processes** perform the work of serving traffic:

- Accepting client connections.
- Reading and writing data over sockets.
- Running the event loop to process I/O events.
- Serving static files or forwarding requests to upstreams.
- Executing HTTP, TLS, and configured module steps.
- Writing logs and closing connections according to policy.

The master does not process individual requests. Increasing worker processes primarily increases the number of event loops that can run in parallel on CPUs; it does not make the master handle requests faster.

### 2.1. Why Can One Worker Handle Many Connections?

Nginx uses OS I/O event notification mechanisms such as epoll on Linux or kqueue on BSD/macOS. A worker does not need to block synchronously on each socket. When one connection has no data ready, the event loop can handle events from other connections.

For example, a single worker can concurrently manage:

- Hundreds of client connections waiting for data.
- Multiple upstream connections returning responses.
- Idle keepalive connections.
- Timers, timeouts, and logging tasks.

This is event-loop concurrency, not one CPU thread per connection. When a worker executes long CPU-bound work or a module/blocking operation occupies the event loop, other connections assigned to that worker may have to wait.

### 2.2. When Does Adding Workers Help?

Adding workers can help when:

- Multiple CPU cores are available and current workers are frequently CPU-busy.
- TLS handshakes, encryption/decryption, regex, compression, or module processing generate significant CPU load.
- One worker is CPU-bound while other CPUs sit idle.
- Many short requests arrive concurrently and can be distributed across multiple event loops.

Adding workers usually does not solve:

- A slow backend or an exhausted upstream connection pool.
- Constrained disk I/O without an appropriate I/O strategy.
- A container CPU quota that is too low.
- File descriptor or socket limits.
- Network bandwidth or kernel packet processing bottlenecks.
- A single request that is slow due to application logic.

If CPU is already throttled by quota, spawning more workers does not make the quota larger. If the backend is the bottleneck, more workers can push more concurrent requests toward the backend and increase pressure.

## 3. worker_processes: Number of Workers

The **worker_processes** directive belongs in the main context, outside the **events**, **http**, and **stream** blocks.

Syntax:

~~~nginx
worker_processes 4;
~~~

Or:

~~~nginx
worker_processes auto;
~~~

The Nginx default is **1**. The **auto** option has been supported since Nginx 1.3.8 and 1.2.5. Nginx documentation notes that the optimal value depends on many factors, including CPU count, storage devices, and load pattern; when uncertain, the number of available CPUs is a reasonable starting point. **auto** attempts to autodetect the number of CPUs.

### 3.1. Choosing a Fixed Number

For example, a machine/VM with 4 available CPUs and a tested workload:

~~~nginx
worker_processes 4;
~~~

Configuring a fixed number is appropriate when:

- You know the exact CPU allocation assigned to Nginx.
- Running in a container with a CPU quota lower than the host's CPU count.
- You want predictable process counts for memory and resource budgeting.
- Benchmarks show a specific worker count performs better.
- Third-party modules impose constraints or requirements.

The worker count does not always have to equal the physical CPU count. Systems with SMT/Hyper-Threading, NUMA, fractional quotas, or competing processes may need different settings.

### 3.2. Using auto

~~~nginx
worker_processes auto;
~~~

**auto** is useful on hosts/VMs where Nginx's detected CPU count matches the resources Nginx is allowed to use. It reduces the need to update configuration when the machine's CPU count changes.

However, distinguish between online CPUs reported by the system and the CPU time quota granted to a container by cgroups. CPU quota limits total CPU time per period; it does not necessarily reduce the number of online CPUs or runnable CPU IDs.

**Do not assume `worker_processes auto` always reads and converts fractional cgroup CPU quotas.** Check the actual worker count after startup in the target container environment. Core documentation describes `auto` as autodetecting CPUs; if special quota/cpuset handling is needed, use explicit configuration or a verified image entrypoint mechanism.

Core documentation does not guarantee that `auto` translates **cpu.max** into a worker count. Upstream Nginx has a tracking issue requesting that `worker_processes auto` respect cgroup CPU bandwidth limits. Always verify release notes and the behavior of the exact binary deployed rather than inferring from the option name.

### 3.3. Starting Guidelines

| Environment | Starting Point | What to Check |
| --- | --- | --- |
| 2-vCPU VM, no other CPU limits | auto or 2 | Actual worker count, CPU usage, and latency |
| Host with 8 online CPUs | auto or 8 | Whether other processes compete for CPU |
| Container allowed to run on only 2 CPUs | 2 or auto after verification | Effective cpuset and spawned worker count |
| Container with 1.5 CPU quota on 16-CPU host | Start testing 1–2 workers, usually benchmark both 1 and 2 | cpu.max, throttling, and actual worker count |
| Low-traffic, low-CPU workload | 1 or auto depending on environment | Do not increase workers without measurable benefit |
| High-CPU TLS/proxy workload | Start according to CPU capacity | Benchmark handshakes, request throughput, and p95/p99 |

These are starting points for testing, not formulas guaranteeing performance. Under a fractional quota, two workers still share the allocated total CPU time; they do not create two full CPUs.

## 4. Online CPUs, cpuset, and CPU Quota Are Three Different Concepts

When Nginx runs directly on a host, online CPU count is usually an intuitive reference. In containers, three types of limits must be separated:

1. **Online CPUs:** logical CPUs active on the operating system.
2. **Cpuset/CPU affinity:** list of CPU IDs a process is allowed to run on.
3. **CPU quota/bandwidth:** total CPU time a cgroup is allowed to consume in each period.

~~~mermaid
flowchart TD
    H["Host with 16 online CPUs"] --> S["Container"]
    S --> P["cpuset.cpus.effective\nCPUs 4-7"]
    S --> Q["cpu.max\n150000 100000"]
    P --> A["Allowed to run only on CPUs 4,5,6,7"]
    Q --> B["Max total CPU time of 1.5 CPUs"]
    A --> W["worker_processes"]
    B --> W
    W --> O["Choose worker count and benchmark"]
~~~

A container can be permitted to run on 4 CPU IDs while only allowed to consume 1.5 CPUs of total CPU time. These are two independent limits:

- Cpuset restricts **where** workers can run.
- Quota restricts the **total amount of CPU time** for the process group.

### 4.1. Cgroup v2: cpu.max

In cgroup v2, the **cpu.max** file has two fields:

~~~text
MAX PERIOD
~~~

Example:

~~~bash
cat /sys/fs/cgroup/cpu.max
~~~

Output:

~~~text
150000 100000
~~~

Units are microseconds. The container can use at most 150,000 microseconds of CPU in every 100,000-microsecond period, equivalent to 1.5 CPUs on average over that period.

Calculating capacity:

~~~text
CPU quota = MAX / PERIOD
          = 150000 / 100000
          = 1.5 CPU
~~~

If the first field is **max**, the cgroup places no CPU quota at that level. Still check parent cgroups because limits may be inherited from an ancestor.

### 4.2. Cgroup v2: cpuset.cpus.effective

Check the effective CPU list:

~~~bash
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

Example:

~~~text
4-7
~~~

Processes in the cgroup can run on CPUs 4, 5, 6, and 7, unless narrower process/thread affinity applies.

**cpuset.cpus.effective** reflects the actual CPUs granted to the cgroup after parent limits are applied. It differs from **cpuset.cpus**, which is the requested configuration list.

### 4.3. Cgroup v2: cpu.stat and Throttling

Check statistics:

~~~bash
cat /sys/fs/cgroup/cpu.stat
~~~

Common fields:

| Field | Meaning |
| --- | --- |
| usage_usec | Total CPU time used |
| user_usec | CPU time in user mode |
| system_usec | CPU time in kernel mode |
| nr_periods | Number of quota periods |
| nr_throttled | Number of throttled periods |
| throttled_usec | Total reported throttled time |

If **nr_throttled** and **throttled_usec** rise rapidly under load, the container is being capped by CPU bandwidth. Latency can rise even if CPU usage observed inside the container does not reach 100% of the entire host.

Read the files in the examples above if cgroup v2 is mounted at `/sys/fs/cgroup` and the process is in the root cgroup of that mount. In environments with nested cgroup paths, use **/proc/self/cgroup** and **/proc/self/mountinfo** to locate the exact cgroup directory of the current process.

### 4.4. Cgroup v1: Quota and Period

With cgroup v1, the CPU controller typically provides:

~~~bash
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
~~~

Example:

~~~text
150000
100000
~~~

Similarly, CPU capacity is quota divided by period, i.e., 1.5 CPUs. A negative quota value (typically -1) indicates no limit in that controller.

Mount/path names can vary by runtime, systemd, and how controllers are mounted. Inspect **/proc/self/cgroup** and **/proc/self/mountinfo** before assuming paths.

### 4.5. CPU Shares/Weight Is Not a Fixed Quota

In cgroups, CPU shares/weight divides relative proportions when multiple groups compete for CPU. It is not a hard limit like `cpu.max`.

For example, increasing weight can give a container a larger share of CPU than another container during host contention. If the host is idle, the container can still use spare CPU depending on policy. Do not use CPU shares to deduce the exact number of CPUs Nginx can use.

## 5. Containers: Why Might auto Spawn Too Many Workers?

Nginx documentation describes **worker_processes auto** as autodetecting the number of CPUs. Meanwhile, cgroup CPU quota limits the CPU time a process group can consume. If the host's online CPU count exceeds the container's quota, `auto` may not reflect the fractional capacity granted to the container.

Example:

~~~text
Host:                 32 online CPUs
Container cpuset:     0-7
Container CPU quota:  150000 / 100000 = 1.5 CPU
Nginx auto:           verify actual worker count
~~~

If Nginx spawns workers matching the host's online CPUs, many workers will contend for a single 1.5 CPU quota. This can increase context switching, process memory, and operational complexity without increasing CPU capacity.

### 5.1. Calculating an Initial Worker Count in a Container

A practical heuristic to begin testing:

1. Count online CPUs.
2. Count CPUs in the effective cpuset if present.
3. Calculate quota/period if a quota is set.
4. Pick a worker count that does not exceed allowed CPU IDs and accounts for fractional quota.
5. Benchmark 1 worker and the candidate count near capacity, then choose based on latency/throughput.

Example container with 8 CPU IDs in cpuset but a 1.5 CPU quota:

~~~text
Online CPUs:             32
Effective cpuset CPUs:   8
CPU quota:               1.5
Candidate workers:       1 or 2
~~~

A common starting approach is rounding the quota up to an integer process count, then clamping by cpuset and online CPUs. With 1.5 CPUs, two workers is a reasonable candidate to benchmark; one worker may still perform better depending on workload and overhead.

Do not treat this as a mandatory rule. Worker count does not grant extra quota and does not guarantee all workers run simultaneously. Measure **throttling**, p95/p99, and throughput to decide.

### 5.2. The Official Nginx Docker Image Has Its Own Mechanism

Some versions of the official Nginx Docker image include an optional entrypoint script to automatically tune worker count based on container resources. This mechanism belongs to the **Docker image entrypoint**, not default behavior you can assume for every Nginx build or third-party image.

For images with that script, the environment variable:

~~~text
NGINX_ENTRYPOINT_WORKER_PROCESSES_AUTOTUNE=1
~~~

enables reading online CPUs, cpuset, and cgroup v1/v2 quotas to compute the worker count. The script may modify `nginx.conf`, so verify the image version, whether the entrypoint runs, environment variables, and filesystem write permissions.

If a container uses a read-only root filesystem or a custom image without that script, do not assume the environment variable will work automatically. Set `worker_processes` explicitly in the configuration you manage.

## 6. worker_cpu_affinity: Pinning Workers to CPUs

CPU affinity restricts which CPU IDs a worker process is allowed to run on. It can reduce worker migration between CPUs, improve cache locality, or support NUMA designs in measured workloads.

The **worker_cpu_affinity** directive resides in the main context. Nginx supports it on Linux and FreeBSD.

The **auto** affinity option was introduced in Nginx 1.9.10.

By default, worker processes are not pinned to a specific set of CPUs.

### 6.1. Binding Four Workers to Four CPUs

~~~nginx
worker_processes 4;
worker_cpu_affinity 0001 0010 0100 1000;
~~~

The bitmasks represent the allowed CPU set for each worker:

| Worker | Bitmask | Allowed CPU |
| --- | --- | --- |
| Worker 1 | 0001 | CPU 0 |
| Worker 2 | 0010 | CPU 1 |
| Worker 3 | 0100 | CPU 2 |
| Worker 4 | 1000 | CPU 3 |

Each worker has a corresponding mask. If you specify only two masks while declaring four workers, check syntax/version behavior and design masks properly; the safe approach is defining enough masks or using `auto`.

### 6.2. Automatically Binding Workers to Available CPUs

~~~nginx
worker_processes auto;
worker_cpu_affinity auto;
~~~

The **auto** option of `worker_cpu_affinity` automatically binds workers to detected CPUs. You can restrict the automatic CPU set with an optional mask:

~~~nginx
worker_cpu_affinity auto 01010101;
~~~

This directive is only supported on Linux and FreeBSD. It does not replace CPU quota; affinity determines which CPUs workers run on, not increasing or decreasing the total CPU time a cgroup is allowed to use.

### 6.3. When Should You Use Affinity?

Consider it when:

- Nginx runs on a dedicated host with a stable CPU topology.
- The workload is CPU-bound and measurements show gains from locality.
- Coordination with CPU isolation or NUMA policy is required.
- Each worker is designed to be bound to a specific CPU or CPU group.

Do not enable affinity out of habit. The OS scheduler can often distribute workers better when they are not hard-pinned. Pinning wrong CPU IDs in a container can prevent workers from running as intended or confine them to an inappropriate CPU set.

Before pinning, check:

~~~bash
grep Cpus_allowed_list /proc/self/status
lscpu -e=CPU,CORE,SOCKET,NODE
~~~

In containers, cross-check allowed CPUs against the effective cpuset. Avoid copying bitmasks from another host into production.

## 7. worker_connections and worker_rlimit_nofile

Worker count does not directly determine maximum connections. A configuration can spawn many workers with few connections each, or few workers with a high connection limit.

### 7.1. worker_connections

The **worker_connections** directive is inside the **events** context. Its default value is 512.

~~~nginx
events {
    worker_connections 4096;
}
~~~

This directive sets the maximum number of simultaneous connections a single worker can open. Importantly, this number counts **all connections**, including both client connections and upstream connections opened by Nginx when proxying—not just clients.

Reverse proxy example:

~~~text
Client A ── connection 1 ──> Nginx
Nginx    ── connection 2 ──> Backend A

Client B ── connection 3 ──> Nginx
Nginx    ── connection 4 ──> Backend B
~~~

An actively proxied request usually needs at least one client socket and one upstream socket. Therefore, you cannot simply multiply `worker_connections` by `worker_processes` and call it the guaranteed number of served clients.

### 7.2. Estimating Connections

A rough theoretical upper bound:

~~~text
Total connection slots = worker_processes × worker_connections
~~~

With:

~~~nginx
worker_processes 4;

events {
    worker_connections 4096;
}
~~~

The theoretical total is 16,384 connection slots across all workers. However, a reverse proxy needs upstream sockets, and each worker also needs file descriptors for listeners, logs, static files, cache, and internal resources.

If each proxied client connection opens a separate upstream connection, concurrent client connections can be close to half the total slots in a simple scenario. In practice, it also depends on upstream keepalive, HTTP/2 multiplexing, WebSockets, backend socket counts, and other auxiliary connections.

Use this number for initial estimation, then measure and leave headroom.

### 7.3. worker_rlimit_nofile

Nginx cannot open more files/sockets than the worker's file descriptor limit.

The **worker_rlimit_nofile** directive sits in the main context:

~~~nginx
worker_rlimit_nofile 65535;
~~~

It changes the maximum file descriptor limit (`RLIMIT_NOFILE`) for worker processes. However, limits from the service manager, container runtime, shell `ulimit`, or OS can still constrain it.

Check the actual process limits:

~~~bash
cat /proc/NGINX_MASTER_PID/limits
~~~

The PID path varies by Nginx configuration. Find worker PIDs with:

~~~bash
ps -ef | grep '[n]ginx'
~~~

Check open descriptor counts:

~~~bash
ls /proc/WORKER_PID/fd | wc -l
~~~

Replace **WORKER_PID** with the actual worker PID.

### 7.4. Combined Configuration

~~~nginx
worker_processes 4;
worker_rlimit_nofile 65535;

events {
    worker_connections 8192;
}
~~~

Do not crank these values to extremes just to avoid errors. Many connections require memory for sockets, request state, TLS, and upstream state. Check memory limits, FD limits, kernel limits, and actual connection counts.

## 8. Memory and Overhead When Increasing Workers

Each worker is a separate process. Although many structures are shared via shared memory and copy-on-write pages, each worker still incurs overhead:

- Stack and process metadata.
- Event loop and connection state.
- Buffers, request contexts, and TLS state.
- File descriptor table.
- Module-specific state.
- Per-worker caches or structures if used by modules.

Increasing workers from 2 to 16 does not only alter CPU scheduling. It also increases process count, potential file descriptors, memory consumption, and openable connection capacity.

If a container has a tight memory limit, many workers combined with a large `worker_connections` can raise memory pressure or trigger OOM. Monitor RSS/PSS and cgroup memory alongside CPU.

### 8.1. TLS and Connection State

TLS connections typically retain dedicated state and buffers. With many concurrent HTTPS connections, memory can grow significantly even when responses are small.

More workers do not reduce memory per TLS connection. Check:

- Concurrent TLS connection count.
- TLS session reuse/resumption.
- Buffers and timeouts.
- HTTP/2 concurrent streams.
- Container memory limit.
- Upstream connections and keepalive pools.

### 8.2. Thread Pools Are Not worker_processes

Nginx can use **thread_pool** for certain multithreaded file read/send operations without blocking a worker. Thread pools are a separate mechanism; they do not replace worker processes and do not automatically make every module or request multithreaded.

Example thread pool declaration:

~~~nginx
thread_pool file_io threads=8 max_queue=4096;
~~~

Some I/O configurations can use:

~~~nginx
aio threads=file_io;
~~~

Verify supported modules, OS, filesystem type, and AIO directives before enabling. Thread pools can help with suitable file I/O workloads; do not treat them as a way to add workers or bypass CPU quota.

## 9. Sample Configuration for a Reverse Proxy

Starter configuration example for a host with roughly 4 available CPUs, verified with runtime checks:

~~~nginx
worker_processes 4;
worker_rlimit_nofile 65535;

error_log /var/log/nginx/error.log warn;
pid /run/nginx.pid;

events {
    worker_connections 4096;
}

http {
    sendfile on;
    keepalive_timeout 30s;

    upstream app_backend {
        server 10.0.2.11:8080;
        server 10.0.2.12:8080;
        keepalive 32;
    }

    server {
        listen 80;
        server_name app.example.com;

        location / {
            proxy_pass http://app_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host app.example.com;
        }
    }
}
~~~

Key points to remember:

- `worker_processes` and `worker_rlimit_nofile` are in the main context.
- `worker_connections` is inside `events`.
- HTTP upstream keepalive can reduce opening new connections to the backend, but requires proper HTTP version/Connection header configuration.
- `worker_connections` still counts both client and upstream connections.
- Values like 4/4096/65535 are examples; tune according to CPU, memory, FD limits, and workload.

### 9.1. Sample Configuration in a 1.5 CPU Quota Container

If a container has a 1.5 CPU quota and is not constrained by a smaller cpuset:

~~~nginx
worker_processes 2;
worker_rlimit_nofile 8192;

events {
    worker_connections 2048;
}
~~~

This is a candidate to benchmark, not a requirement to always run two workers. Compare against one worker and monitor CPU throttling. If the CPU quota is already exhausted, adding workers does not increase total capacity.

## 10. Observing Workers and CPU on Linux

Before modifying configuration, record the current state.

### 10.1. Version and Effective Configuration

~~~bash
nginx -v
nginx -V
nginx -T
~~~

- **nginx -v** displays the version.
- **nginx -V** displays compiler options and built modules.
- **nginx -T** tests and prints the entire loaded configuration, including included files.

Be careful when sharing **nginx -T** output because the configuration may contain internal paths or sensitive data.

### 10.2. Counting Worker Processes

~~~bash
ps -eo pid,ppid,psr,pcpu,pmem,comm | grep nginx
~~~

In the output:

- PID is the process ID.
- PPID helps identify the master/worker relationship.
- PSR is the CPU the process last ran on at the time of sampling.
- %CPU indicates CPU usage.
- %MEM is memory percentage.

One master line and multiple worker lines is normal. Count workers by identifying processes whose PPID equals the master PID or by checking the service process tree.

### 10.3. Observing Per-CPU Utilization

If the `sysstat` package is installed:

~~~bash
mpstat -P ALL 1
pidstat -p ALL 1
~~~

You can also use:

~~~bash
top
htop
~~~

What to watch for:

- One worker consistently near 100% CPU while other CPUs are idle: one event loop may be CPU-bound or load is unevenly distributed.
- Multiple workers busy and spare CPU still available: try increasing workers step by step.
- Low CPU usage but high latency: check upstream, disk/network I/O, locks, DNS, and timeouts.
- Rising CPU throttling: check quota/cgroup before adding workers.
- Many workers present but mostly idle: worker count may exceed demand.

### 10.4. Observing cgroups

With cgroup v2, on a standard mount:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpu.stat
~~~

Read additional process details:

~~~bash
cat /proc/self/cgroup
cat /proc/self/status | grep Cpus_allowed_list
~~~

Cgroup paths may differ depending on container runtime and hierarchy. If reading files at the mount root does not match Nginx's cgroup, locate the process path from `/proc/self/cgroup` and `mountinfo`.

## 11. Benchmarking: Measuring worker_processes Changes

Do not pick worker count based solely on a formula. Benchmarks must keep workload and test conditions consistent.

Metrics to track:

| Metric | What to Observe |
| --- | --- |
| Requests/second | Application throughput |
| p50/p95/p99 latency | Typical and tail latency |
| Error rate | 4xx/5xx, timeouts, resets |
| CPU usage | Per-worker and total container |
| CPU throttling | Extent of cgroup quota throttling |
| Active connections | Open connection count |
| File descriptors | Usage vs. `RLIMIT_NOFILE` |
| Memory RSS/PSS | Process and connection cost |
| Upstream latency | Whether the backend is the bottleneck |
| Context switches | Scheduling overhead with many processes |

### 11.1. Benchmark Workflow

1. Record the current configuration and CPU/memory limits.
2. Select a representative workload: static files, reverse proxy, TLS, or a mix.
3. Warm up the system before collecting metrics.
4. Run with identical concurrency, duration, and request dataset.
5. Change a single variable, e.g., `worker_processes` from 1 to 2.
6. Run at least three trials and compare median/tail latency.
7. Monitor CPU throttling, memory, FDs, and error rate.
8. Choose the configuration with consistently strong results, not just high throughput in a single run.
9. Re-test under production-like load and keep a rollback plan ready.

### 11.2. Load Generation Tools

Example with `wrk`:

~~~bash
wrk -t4 -c200 -d60s --latency http://127.0.0.1:8080/
~~~

Meaning:

- **-t4:** use 4 threads to generate load.
- **-c200:** maintain up to 200 connections.
- **-d60s:** run for 60 seconds.
- **--latency:** print latency statistics.

Run the benchmark from another machine if you want to measure a production-like network path. When running the load generator and Nginx on the same host, both processes compete for CPU; document this condition clearly.

### 11.3. Reading Results Properly

Example:

| Workers | Requests/s | p95 | CPU Throttling | Notes |
| ---: | ---: | ---: | ---: | --- |
| 1 | 8,000 | 35 ms | Low | Baseline |
| 2 | 11,000 | 29 ms | Low | Improved |
| 4 | 11,200 | 31 ms | Increasing | Diminishing returns, added overhead |
| 8 | 9,600 | 48 ms | High | Too many workers for quota |

The numbers above are only illustrative of how to read results, not a standard Nginx benchmark. In real environments, results depend on CPU, kernel, network, TLS, backend, request size, and load generator.

## 12. Lab: Comparing 1 and 2 Workers on Local Nginx

The lab creates an isolated Nginx instance in a temporary directory without altering any production Nginx service configuration. Use Linux or a lab environment with Nginx, write access to a temporary directory, `curl`, and `wrk`.

### 12.1. Create Directories

~~~bash
mkdir -p /tmp/nginx-worker-lab/conf
mkdir -p /tmp/nginx-worker-lab/html
mkdir -p /tmp/nginx-worker-lab/logs
~~~

Create a static file:

~~~bash
dd if=/dev/zero of=/tmp/nginx-worker-lab/html/sample.bin bs=1024 count=4
~~~

### 12.2. Create an Isolated Nginx Configuration

Create **/tmp/nginx-worker-lab/conf/nginx.conf**:

~~~nginx
worker_processes 1;
worker_rlimit_nofile 4096;

error_log logs/error.log notice;
pid logs/nginx.pid;

events {
    worker_connections 1024;
}

http {
    access_log logs/access.log;
    sendfile on;

    server {
        listen 127.0.0.1:18080;
        server_name localhost;
        root html;

        location / {
            try_files $uri =404;
        }
    }
}
~~~

The configuration uses the lab prefix so PIDs/logs and static files do not mix with any production instance.

### 12.3. Validate and Start

~~~bash
nginx -p /tmp/nginx-worker-lab/ -c conf/nginx.conf -t
nginx -p /tmp/nginx-worker-lab/ -c conf/nginx.conf
~~~

Check the response:

~~~bash
curl -I http://127.0.0.1:18080/sample.bin
~~~

If Nginx fails to start, read:

~~~bash
cat /tmp/nginx-worker-lab/logs/error.log
~~~

### 12.4. Run a Single-Worker Baseline

~~~bash
wrk -t2 -c100 -d30s --latency http://127.0.0.1:18080/sample.bin
~~~

In another terminal, observe:

~~~bash
ps -eo pid,ppid,psr,pcpu,pmem,comm | grep nginx
~~~

Record requests/second, latency, CPU, and worker count. Run repeatedly to establish a stable baseline.

### 12.5. Switch to Two Workers

Edit the lab configuration:

~~~nginx
worker_processes 2;
~~~

Validate and reload the lab instance:

~~~bash
nginx -p /tmp/nginx-worker-lab/ -c conf/nginx.conf -t
nginx -p /tmp/nginx-worker-lab/ -c conf/nginx.conf -s reload
~~~

Re-run the same `wrk` command with the same concurrency and duration as the baseline. Compare requests/second, p95/p99, CPU, and memory.

### 12.6. Test CPU Affinity on Linux

If the lab runs on Linux and the CPU masks match permitted CPUs:

~~~nginx
worker_processes 2;
worker_cpu_affinity 0001 0010;
~~~

Validate the configuration, reload, and observe the workers:

~~~bash
ps -eo pid,ppid,psr,pcpu,comm | grep nginx
taskset -cp WORKER_PID
~~~

Replace **WORKER_PID** with an actual worker PID. The example masks are only valid if CPU 0 and CPU 1 are actually permitted for the process. In a container or VM with a different cpuset, do not copy these masks without checking first.

Compare against the unpinned configuration. If there is no improvement or results worsen, remove affinity and let the scheduler distribute workers automatically.

### 12.7. Stop and Clean Up the Lab

~~~bash
nginx -p /tmp/nginx-worker-lab/ -c conf/nginx.conf -s quit
~~~

After confirming the lab processes have stopped, delete **/tmp/nginx-worker-lab** according to environment policy. Do not send stop commands to the production Nginx PID.

## 13. Common Mistakes

| Symptom or Practice | Why It Is Inappropriate | How to Handle It |
| --- | --- | --- |
| Setting `worker_processes` to host CPU count in a container | Container may have a smaller quota/cpuset than the host | Inspect cgroups, choose workers based on effective resources, and benchmark |
| Assuming `auto` always reads fractional CPU quotas | Core docs describe `auto` as detecting CPUs; quota is a separate CPU time limit | Check actual worker count, `cpu.max`, and `cpu.stat` |
| Increasing `worker_processes` to fix slow upstreams | Workers do not make the backend process faster | Measure upstream latency, connection pools, and backend capacity |
| Raising `worker_connections` while forgetting FD limits | Workers cannot open the required number of sockets | Check `worker_rlimit_nofile`, service `ulimit`, and process limits |
| Taking `workers × worker_connections` as exact client capacity | `worker_connections` counts upstream and other connections too | Estimate by proxy type and measure active connections |
| Pinning all workers with a bitmask copied from another host | CPU IDs may not be permitted or NUMA topology may differ | Check cpuset, affinity, and benchmark |
| Setting huge `worker_connections` in a low-memory container | Numerous connection states/buffers can increase memory usage | Monitor memory, connection concurrency, and OOM |
| Using negative `worker_priority` to force Nginx faster | Can starve other processes without adding capacity | Keep default unless operationally justified and benchmarked |
| Enabling `thread_pool` expecting all requests to run multithreaded | Thread pools only serve specific supported I/O operations | Review exact AIO/thread pool use cases |
| Looking only at host-wide average CPU | One worker may be saturated or the container may be throttled | Inspect per-PID, per-CPU, and cgroup `cpu.stat` |
| Benchmarking once and finalizing | Results are skewed by warm-up, caches, network, and background load | Run multiple trials; compare median and tail latency |

## 14. Symptom-Based Troubleshooting

### 14.1. Nginx Spawns More Workers Than Expected

Possible causes:

- `worker_processes` is set to `auto`.
- Host online CPUs exceed container quota.
- Container image has an entrypoint that modifies the config.
- Multiple Nginx instances or master processes exist.
- Reading the wrong config file compared to the running instance.

Check:

~~~bash
nginx -T
ps -ef | grep '[n]ginx'
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

If using the official Docker image, check the entrypoint and autotune variable; if using a different image, do not assume identical behavior.

### 14.2. High CPU Usage Without Throughput Increase

Check:

- Which worker is busy on CPU.
- Whether CPU throttling is rising.
- Whether TLS handshakes or compression consume significant CPU.
- Whether the backend is returning responses fast enough.
- Whether requests use heavy regex or CPU-intensive modules.
- Whether the load generator can produce enough load.

Adding workers only helps if actual spare CPU capacity exists or current load is unevenly distributed.

### 14.3. Low CPU Usage With High Latency

Possible waits on:

- Upstream responses.
- DNS resolution.
- Disk I/O.
- Network.
- Connection pools.
- Backend locks or queues.

Adding workers rarely fixes these causes. Measure request time and upstream response time in HTTP access logs; inspect error logs, backend metrics, and network.

### 14.4. Error: worker_connections Exceed Open File Resource Limit

Messages may resemble:

~~~text
worker_connections are not enough
worker_connections exceed open file resource limit
~~~

Check:

- `worker_connections` in `events`.
- `worker_rlimit_nofile` in the main context.
- systemd `LimitNOFILE` or `ulimit`.
- Process limits at `/proc/WORKER_PID/limits`.
- Open descriptor counts per worker.
- Open upstream/client sockets and static files.

Do not raise `worker_connections` if `RLIMIT_NOFILE` is lower. Also do not raise `RLIMIT_NOFILE` while forgetting OS/container limits.

### 14.5. Workers Experiencing CPU Throttling

Check cgroup v2:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

If quota is low and throttling is rising, re-evaluate the CPU limit or worker count. Adding workers does not increase quota. If possible, coordinate with container/orchestrator resource limit configuration.

### 14.6. Affinity Reduces Performance

Causes:

- Mask points to disallowed CPUs.
- Multiple workers pinned to the same CPU.
- Unfavorable NUMA memory locality.
- One CPU heavily loaded while others sit idle.
- The scheduler loses flexible scheduling ability.

Remove affinity, re-run benchmarks, and compare. Do not treat CPU pinning as a mandatory optimization step.

## 15. Reload and Graceful Shutdown When Changing Workers

When changing `worker_processes` or CPU affinity, Nginx must load the new configuration and spawn workers accordingly.

Check before reloading:

~~~bash
nginx -t
~~~

Then reload using the service manager or appropriate command for the instance:

~~~bash
nginx -s reload
~~~

The master process starts new workers with the new configuration and asks old workers to shut down gracefully. Old workers can continue serving existing connections while draining.

The **worker_shutdown_timeout** directive sets the maximum time to wait for workers to shut down gracefully; when expired, Nginx attempts to close remaining open connections to complete shutdown.

This directive has existed since Nginx 1.11.11.

~~~nginx
worker_shutdown_timeout 30s;
~~~

Choose the timeout based on traffic type. WebSocket, gRPC streaming, or long TCP connections may need a different drain period than short HTTP requests. Changing workers should not unexpectedly cut off clients if applications need graceful reconnects.

## 16. Pre-Production Checklist

### CPU Capacity

1. Determine online CPUs on the host.
2. Check effective CPU affinity/cpuset for Nginx.
3. Check cgroup v1/v2 CPU quota.
4. Distinguish CPU quota from CPU shares/weight.
5. Inspect `cpu.stat` to detect throttling.
6. In containers, verify whether `worker_processes auto` fits actual limits.

### Workers and Affinity

7. Choose fixed `worker_processes` or `auto` according to the environment.
8. Verify actual worker process count after start/reload.
9. Enable `worker_cpu_affinity` only with justification and benchmark proof.
10. Never use bitmasks incompatible with cpuset.
11. Assess memory/process overhead when increasing workers.
12. Check dedicated thread pools if file I/O workloads warrant them.

### Connections and File Descriptors

13. Size `worker_connections` based on client and upstream sockets.
14. Remember `worker_connections` counts all connections per worker.
15. Set `worker_rlimit_nofile` appropriately.
16. Verify `LimitNOFILE`/`ulimit` and process limits.
17. Monitor descriptor usage, active connections, and memory.
18. Leave headroom for listeners, logs, cache, and auxiliary connections.

### Benchmarking and Operations

19. Capture a baseline before making changes.
20. Change only one variable per test round.
21. Measure requests/s, p95/p99, error rate, and upstream latency.
22. Measure per-worker CPU, cgroup throttling, and memory.
23. Repeat benchmarks with production-like workloads.
24. Run `nginx -t` before reloading.
25. Keep a rollback plan and monitor after changes.
26. Verify graceful shutdown for long-lived connections.

~~~mermaid
flowchart TD
    A["Start tuning"] --> B["Read online CPUs"]
    B --> C["Read effective cpuset"]
    C --> D["Read quota and throttling"]
    D --> E["Pick initial worker_processes"]
    E --> F["Pick worker_connections and FD limit"]
    F --> G["Benchmark representative workload"]
    G --> H{"Latency and throughput better?"}
    H -->|"Yes, stable"| I["Check memory, FDs, throttling"]
    H -->|"No"| J["Revert to previous config\nand find other bottleneck"]
    I --> K{"Resource headroom left?"}
    K -->|"Yes"| L["Gradual rollout"]
    K -->|"No"| J
    L --> M["Monitor production"]
~~~

## 17. Self-Check Questions

**Q1.** How do the responsibilities of the master process and worker processes differ?

**Q2.** Why can a single Nginx worker handle many connections concurrently?

**Q3.** Which context does `worker_processes` belong to?

**Q4.** What is the default value of `worker_processes`?

**Q5.** Does `worker_processes auto` mean Nginx always honors a container's fractional CPU quota?

**Q6.** Distinguish between online CPUs, cpuset, and CPU quota.

**Q7.** What is the format of `cpu.max` and how is CPU capacity calculated?

**Q8.** What does `cpuset.cpus.effective` tell you?

**Q9.** What issue does `cpu.stat` help detect?

**Q10.** Why might a container with a 1.5 CPU quota test two workers, yet not actually have two full CPUs allocated?

**Q11.** What is `worker_cpu_affinity` used for?

**Q12.** Does `worker_cpu_affinity auto` replace CPU quota?

**Q13.** Does `worker_connections` include upstream connections?

**Q14.** Why is `worker_processes` times `worker_connections` not the guaranteed client connection count?

**Q15.** What does `worker_rlimit_nofile` affect?

**Q16.** When Nginx reports that `worker_connections` exceeds the open file resource limit, which limits should be checked?

**Q17.** When can increasing `worker_processes` improve throughput?

**Q18.** When the backend is slow, why might adding workers not help?

**Q19.** How does a thread pool differ from a worker process?

**Q20.** Which metrics should be measured when benchmarking worker counts?

**Q21.** Why is it necessary to monitor throttling in containers?

**Q22.** What effect does `worker_shutdown_timeout` have during reloads?

### Reference Answers

1. Master reads configuration and manages workers; workers perform traffic processing.
2. Because workers use event-driven, non-blocking I/O and an event loop instead of blocking synchronously per socket.
3. Main context.
4. One worker process.
5. Do not assume so; `auto` detects CPUs according to Nginx's capability, while cgroup quota limits CPU time separately.
6. Online CPUs are active CPUs; cpuset is the CPU IDs a process is allowed to run on; quota is total CPU time granted per period.
7. Two numbers, MAX and PERIOD, in microseconds; CPU capacity is approximately MAX divided by PERIOD, and if MAX is `max`, there is no quota at that level.
8. Online CPUs actually granted to the cgroup after applying parent constraints.
9. Total CPU usage and the number of periods/duration throttled due to bandwidth limits.
10. Two workers share the total 1.5 CPU quota; process count does not increase allocated CPU time.
11. Binds workers to a specific set of CPUs to control where workers run.
12. No; affinity restricts CPU IDs, while quota restricts total CPU time.
13. Yes; it counts all worker connections, including connections to upstreams.
14. Because each proxied client typically also requires an upstream socket, along with other descriptors and OS limits.
15. The maximum number of file descriptors a worker can open.
16. `worker_connections`, `worker_rlimit_nofile`, service `ulimit`/`LimitNOFILE`, and process limits.
17. When spare CPU capacity exists and current workers are CPU-bottlenecked.
18. Because wait time is at the backend or I/O; adding workers does not make the upstream process faster.
19. Thread pools handle certain supported multithreaded file I/O tasks; worker processes run the event loop and handle traffic.
20. RPS, p95/p99 latency, error rate, CPU, throttling, memory, FDs, active connections, and upstream latency.
21. Quota can suspend CPU allocation to workers for part of a period, raising latency even when the host has spare CPU.
22. Sets the maximum time old workers have to drain connections before Nginx closes remaining open connections.

## 18. References

- [Nginx Core functionality](https://nginx.org/en/docs/ngx_core_module.html) — `worker_processes`, `worker_cpu_affinity`, `worker_rlimit_nofile`, `worker_shutdown_timeout`, and `thread_pool`.
- [NGINX Control Processes at Runtime](https://docs.nginx.com/nginx/admin-guide/basic-functionality/runtime-control/) — master/worker roles and process control.
- [Docker: Running containers](https://docs.docker.com/engine/containers/run/) — CPU quota, cpuset, and container resource limits.
- [Linux Kernel: Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html) — `cpu.max`, `cpu.stat`, and `cpuset.cpus.effective`.
- [Official NGINX Docker image worker autotune script](https://github.com/nginx/docker-nginx/blob/master/entrypoint/30-tune-worker-processes.sh) — example entrypoint mechanism reading online CPUs, cpuset, and quota to tune worker count.
- [Nginx upstream issue #2031](https://github.com/nginx/nginx/issues/2031) — tracking request for `worker_processes auto` to respect cgroup CPU bandwidth limits.

**Conclusion:** Choose `worker_processes` based on the CPU capacity Nginx is actually permitted to use, then verify with benchmarks. In containers, separate online CPUs, cpuset, and quota; `worker_processes auto` should not be assumed to understand fractional quotas. Combine worker count with `worker_connections` and file descriptor limits, monitor memory/throttling, and use CPU affinity only when data proves a benefit.