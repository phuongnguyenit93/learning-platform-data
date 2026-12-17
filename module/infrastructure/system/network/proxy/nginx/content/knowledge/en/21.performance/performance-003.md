# worker_connections, worker_rlimit_nofile, and OS Open File Limits

## 1. Why Do Connection and Open File Limits Matter?

Nginx can serve many concurrent clients thanks to its event-driven worker model. Each worker handles many connections within one event loop, but the number of connections is not unlimited. The system must allocate sufficient resources for client sockets, upstream sockets, open files, logs, caches, and other resources.

Three configurations/limits are often confused:

- **worker_connections** sets the maximum number of connections each worker process can handle simultaneously.
- **worker_rlimit_nofile** requests raising the limit on the number of file descriptors (FDs) each worker can open.
- Operating system, service manager, or container limits determine how many FDs a worker is actually permitted to open.

If you increase `worker_connections` while the worker's FD limit remains low, Nginx cannot take advantage of the new setting. If you raise the FD limit while `worker_connections` remains low, the connection ceiling set by Nginx stays unchanged.

```mermaid
flowchart TD
    C["Client connections"]
    N["Nginx worker processes"]
    W["worker_connections<br/>per worker"]
    R["worker_rlimit_nofile<br/>RLIMIT_NOFILE"]
    O["OS / service manager limits<br/>soft + hard NOFILE"]
    F["Available file descriptors"]
    U["Upstream sockets, files,<br/>logs, cache and other FDs"]
    C --> N
    N --> W
    N --> R
    R --> O
    O --> F
    W --> F
    U --> F
```

This lesson belongs to the **Performance** chapter of the **NETWORK_PROXY_NGINX** module. The module covers practical Nginx usage as a web server and reverse proxy with virtual hosts, location, upstream, load balancing, and TLS/HTTPS; extending into caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing issues in front of backends.

**Learning Objectives:**

- Distinguish between connection, request, and file descriptor.
- Identify the proper context and scope of `worker_connections` and `worker_rlimit_nofile`.
- Estimate the connection ceiling from the worker count and per-worker limit.
- Understand why a reverse proxy typically consumes more than one connection per client session.
- Inspect soft/hard limits granted by the OS, systemd, or containers.
- Increase limits in a controlled way, verify new workers, and diagnose FD exhaustion errors.

## 2. Connection, Request, and File Descriptor Are Three Different Concepts

A **connection** is a link managed by Nginx, usually a TCP socket between Nginx and a peer. A **request** is an exchange unit at the application layer, such as an HTTP request. A **file descriptor** is an integer used by a process to reference a socket, file, pipe, or other open resource on Unix-like operating systems.

These three concepts are related but not identical:

| Concept | Example | Meaning |
| --- | --- | --- |
| Client connection | Browser opens TCP to Nginx | A client socket handled by a worker |
| Upstream connection | Nginx opens TCP to the application | A separate socket, distinct from the client socket |
| HTTP request | GET /products | An HTTP operation sent over a connection |
| HTTP/2 stream | A stream inside an HTTP/2 connection | Multiple requests can share a single client connection |
| File descriptor | FD 12 of a worker | Process handle referencing a socket/file |

An HTTP/1.1 keepalive connection can serve multiple requests sequentially. An HTTP/2 connection can carry multiple concurrent streams/requests. Therefore, requests/second or active HTTP requests cannot be used as a direct substitute for connection count.

An FD is not necessarily a socket either. Workers also open log files, static files, cache files, temporary files, UNIX sockets, pipes, and other resources. Thus, the FD count can exceed the number of connections managed by Nginx.

### How Do Nginx Workers Use Connections?

Nginx uses an internal connection structure to track sockets and I/O state. The `worker_connections` directive limits how many connections a single worker can have open simultaneously. This directive includes **both client connections and connections to upstreams**, not just sockets from browsers.

For example, an active reverse proxy request may require:

1. One client → Nginx connection.
2. One Nginx → upstream connection.

If both sockets are managed simultaneously by that worker, both occupy slots in the worker's connection limit.

## 3. worker_processes and worker_connections

`worker_processes` sits in the main context and determines the number of worker processes. You can set a fixed number or use `auto` so Nginx selects based on available CPUs.

`worker_connections` sits in the `events` context and sets the connection limit per worker.

Example:

```nginx
worker_processes auto;

events {
    worker_connections 4096;
}
```

If Nginx spawns 4 workers and each worker has `worker_connections 4096`, the theoretical total ceiling is:

\[
4 \times 4096 = 16384
\]

This is the total number of connections Nginx can manage based on worker configuration limits, not yet the guaranteed number of concurrent reverse proxy clients. You must still account for FD limits, upstream connections, open files, kernel resources, RAM, and traffic patterns.

### Reverse Proxy Example Requiring Two Connections

Suppose there are 4 workers, each configured for 4096 connections. In a simple scenario, each active proxy session holds one client socket and one upstream socket:

\[
\frac{4 \times 4096}{2} \approx 8192
\]

Roughly 8192 concurrent proxy sessions is a **rough theoretical estimate** if each session occupies exactly two connections with no other overhead. Actual capacity may be lower due to additional file descriptors, idle upstream keepalive connections, listeners, caches, logs, WebSockets, management connections, and other resource limits.

For static content, a client connection may not need an upstream socket. With HTTP/2, one client connection can carry many streams, while the number of upstream connections depends on concurrency, upstream keepalive, and application handling. Therefore, do not use division by two as an exact capacity formula for every workload.

### Defaults and Practical Limits

The default value of `worker_connections` in Nginx is 512. The chosen value must fit:

- Actual worker count.
- Client and upstream connections per worker.
- The FD limit the worker actually receives.
- Memory allocated for connections and buffers.
- Idle/keepalive sockets and long-lived connections.
- The capacity of the backend and operating system.

Raising `worker_connections` only raises a configuration limit. It does not create additional RAM, FDs, CPU, or backend processing capacity.

## 4. worker_rlimit_nofile: Worker FD Limit

On Linux and Unix-like operating systems, processes use file descriptors to access open sockets and files. A process's FD limit is managed via the `RLIMIT_NOFILE` resource limit, consisting of a soft limit and a hard limit.

Nginx directive:

```nginx
worker_rlimit_nofile 65535;
```

- Declared in the **main context**, not inside `events`, `http`, or `server`.
- Requests Nginx to set the file descriptor limit for worker processes.
- Does not change `worker_connections`; the two limits must be balanced separately.
- The effective value is bounded by the hard limit the process is permitted to use and kernel ceilings. If a worker lacks privileges to raise the hard limit, `worker_rlimit_nofile` cannot exceed the hard limit granted by the service/container.

Complete configuration example:

```nginx
worker_processes auto;
worker_rlimit_nofile 65535;

events {
    worker_connections 8192;
}
```

For each worker, maximum connections cannot exceed `worker_connections`, and open FDs cannot exceed `RLIMIT_NOFILE`. A worker also needs FDs for listeners, logs, static files, caches, upstream sockets, and other resources.

Therefore, do not set `worker_rlimit_nofile` equal to `worker_connections` and assume it is enough. Leave headroom for FDs outside connection slots and measure real workloads.

### Only New Workers Receive the New Limit

`worker_rlimit_nofile` is designed to change workers' `RLIMIT_NOFILE` without restarting the master process. After validating the configuration, reload Nginx to spawn new workers with the applied value; changing limits granted by the service manager usually requires restarting the service so the master process picks up the new limit.

Always inspect the limits of the **running worker PID**, not just the config line. Configuration can be valid while traffic-serving processes still carry old limits if they have not been recreated.

## 5. Soft Limit, Hard Limit, and OS Limits

On Linux, each process has two `RLIMIT_NOFILE` values:

- **Soft limit:** the current limit the process must obey when opening FDs.
- **Hard limit:** the ceiling to which a process can raise its own soft limit if it holds appropriate privileges.

An unprivileged process typically cannot raise its own hard limit. If Nginx requests `worker_rlimit_nofile 65535` while the master process only received a hard limit of 4096 and lacks `CAP_SYS_RESOURCE`, workers cannot reach 65535 through the directive alone.

Beyond per-process limits, there are system-wide limits:

| Limit | Scope | How to Check on Linux |
| --- | --- | --- |
| RLIMIT_NOFILE soft/hard | Per process | `/proc/<pid>/limits`, `prlimit` |
| fs.nr_open | Kernel-allowed ceiling for per-process NOFILE | `sysctl fs.nr_open` |
| fs.file-max | System-wide maximum file handles | `sysctl fs.file-max` |
| Allocated file handles | System-wide | `/proc/sys/fs/file-nr` |
| systemd LimitNOFILE | Process limit granted by service unit | `systemctl show nginx -p LimitNOFILE` |

`fs.file-max` does not substitute for `RLIMIT_NOFILE`. A worker can hit its soft/hard NOFILE even while the system still has spare file handles; conversely, the system can run out of file handles even if a single process has not reached its individual limit.

### Why Might `ulimit -n` in a Terminal Not Change Nginx?

`ulimit -n` displays or adjusts the limit for the current shell and child processes spawned by that shell. Nginx running under systemd, a container runtime, or another supervisor may receive a separate set of limits.

Running `ulimit -n` in a terminal does not automatically change the limits of a running Nginx service. Inspect the exact PID and the service manager that spawned that process.

## 6. Limits Granted by systemd to Nginx

On Linux using systemd, the service unit can restrict FD count via `LimitNOFILE`. Configuration overrides should use a drop-in rather than editing the package's unit file directly.

Check the currently applied value:

```bash
systemctl show nginx -p LimitNOFILE
systemctl cat nginx
```

Create an override:

```bash
sudo systemctl edit nginx
```

Drop-in content:

```ini
[Service]
LimitNOFILE=65535
```

Then reload systemd configuration and restart the service so the master process picks up the new limit:

```bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
```

`LimitNOFILE=65535` sets both soft and hard limits to the same value in systemd syntax. Verify the result on the worker PID after restarting. If Nginx runs under a different unit name, container, or custom supervisor, adjust the service actually managing the process.

systemd notes that file descriptors numbered higher than 1023 cannot be used with the `select(2)` event mechanism on Linux. Nginx on Linux normally uses `epoll`; if increasing NOFILE beyond 1024, verify Nginx uses an appropriate event method and is not forced to `select`.

### Coordination Order of Configuration

Example:

1. systemd grants `LimitNOFILE=65535`.
2. Nginx main context declares `worker_rlimit_nofile 65535`.
3. `events` context declares `worker_connections 8192`.
4. New workers spawn and `/proc/<worker-pid>/limits` is verified.

In systemd/container deployments, grant a sufficiently high hard limit at the service/runtime layer and set `worker_rlimit_nofile` no higher than that value. Only rely on raising hard limits at runtime when `CAP_SYS_RESOURCE` and service policy have been confirmed.

## 7. FD Limits When Nginx Runs in a Container

If Nginx runs in Docker or a container runtime, the FD limit may be set at container creation time. The value in the host shell is not necessarily the value inside the container.

With Docker, you can set `nofile` via runtime flags:

```bash
docker run --ulimit nofile=65535:65535 nginx:stable
```

If using Docker Compose, the corresponding configuration looks like:

```yaml
services:
  nginx:
    image: nginx:stable
    ulimits:
      nofile:
        soft: 65535
        hard: 65535
```

Actual configurations must preserve the service's existing ports, volumes, networks, and command. Do not replace an entire deployment just to add `ulimit`.

After creating the container, verify from inside:

```bash
docker exec <container-name> sh -c 'ulimit -Sn; ulimit -Hn'
```

And check the limits of the worker PID inside the container if the image provides a suitable shell/`/proc` filesystem. In Kubernetes, configuration depends on the container runtime and node platform; do not assume `ulimit` in a Pod manifest is a standard field supported across every cluster. Check runtime/node policies and the process's actual limits.

## 8. worker_connections Is Not the Entire System Limit

The effective connection limit is the outcome of multiple constraints. It can be conceptualized as:

\[
C_{\text{effective}} \leq
\min(C_{\text{Nginx}}, C_{\text{FD}}, C_{\text{OS}}, C_{\text{memory}}, C_{\text{network}})
\]

Where:

- \(C_{\text{Nginx}}\): total connection slots based on worker count and `worker_connections`.
- \(C_{\text{FD}}\): ability to allocate file descriptors per worker.
- \(C_{\text{OS}}\): system-wide file handle and OS resource limits.
- \(C_{\text{memory}}\): RAM for connections, buffers, requests, and cache.
- \(C_{\text{network}}\): socket/network stack limits and backend capacity.

This is a mental model for finding bottlenecks, not an exact kernel formula. Limits apply at different scopes and some resources cannot be converted directly into connection counts.

### Backlog Does Not Replace worker_connections

Listen backlog and settings like `net.core.somaxconn` relate to the kernel queue of connections waiting to be accepted. They affect the ability to absorb bursts when new clients connect, but do not increase the number of connections currently handled by workers.

Similarly, `worker_connections` does not increase system-wide file handle limits, does not raise the listen backlog, and does not make the backend process faster.

## 9. Sample Calculation of Connection and FD Limits

Suppose a host has:

- `worker_processes 4;`
- `worker_connections 8192;`
- `worker_rlimit_nofile 65535;`
- systemd `LimitNOFILE=65535`.

Nginx configured connection slot ceiling:

\[
4 \times 8192 = 32768 \text{ connections}
\]

If the workload is reverse proxy and each active session needs one client socket plus one upstream socket, a simple estimate is:

\[
32768 / 2 = 16384 \text{ proxy sessions}
\]

16384 is not yet verified capacity. You must subtract resources used for listeners, idle upstream keepalive sockets, static files, caches, logs, and other connections, while also checking HTTP/2 multiplexing, WebSockets, and the upstream architecture.

### FD Headroom

If a worker has 8192 connection slots but `RLIMIT_NOFILE` is 8192, the worker may run out of FDs for logs, static files, or additional resources. Practical configurations typically require `RLIMIT_NOFILE` to be larger than `worker_connections`.

There is no single headroom multiplier right for every system. Measure FD usage under normal and peak loads, then set limits with enough headroom. Monitor both used FDs and open connections.

## 10. Checking Actual Limits and Usage on Linux

### Checking Worker NOFILE Limits

Find worker PIDs:

```bash
ps -eo pid,ppid,comm,args | grep '[n]ginx: worker process'
```

Read limits for a specific PID:

```bash
cat /proc/<worker-pid>/limits
```

Find the `Max open files` line. That line shows the soft limit and hard limit of that exact worker. You can also use `prlimit` if installed:

```bash
prlimit --pid <worker-pid> --nofile
```

### Counting a Worker's FDs

```bash
ls /proc/<worker-pid>/fd | wc -l
```

This is the number of FDs open at the moment of inspection. It can fluctuate continuously as traffic rises and falls; it does not equal used `worker_connections` slots because a worker may hold FDs that are not connection slots.

To inspect a portion of open FDs:

```bash
ls -l /proc/<worker-pid>/fd
```

Output may contain internal paths and sensitive data. Share only filtered output when requesting diagnostic help.

### Checking System-Wide Limits

```bash
sysctl fs.file-max
sysctl fs.nr_open
cat /proc/sys/fs/file-nr
```

`file-nr` usually displays allocated file handles, freed-but-unreclaimed handles as reported by the kernel, and the maximum limit. Exact interpretation may vary by kernel version; use it to observe system-wide file handle pressure, not as a substitute for per-process checks.

### Checking systemd Service Limits

```bash
systemctl show nginx -p LimitNOFILE
```

Cross-check three layers: Nginx configuration, limits granted by the service manager, and actual worker limits. If the three layers do not match, address the lowest-limiting layer first.

## 11. Signs a Worker Has Hit Limits

Common messages in error logs:

| Message | Common Meaning | Where to Check |
| --- | --- | --- |
| `worker_connections are not enough` | Worker ran out of configured connection slots or available connection capacity | Check `worker_connections`, worker count, and client/upstream connection counts |
| `accept4() failed (24: Too many open files)` | Worker cannot open more FDs because it hit the process limit (EMFILE) | Check `/proc/PID/limits`, `worker_rlimit_nofile`, and `LimitNOFILE` |
| `socket() failed (24: Too many open files)` | Worker cannot create a new socket due to process FD exhaustion | Check active FDs, upstream connections, logs, and open files |
| `accept4() failed (23: Too many open files in system)` | System ran out of file handles (ENFILE) | Check `fs.file-max` and `/proc/sys/fs/file-nr` |
| `open() ... failed (24: Too many open files)` | Worker cannot open a file due to process FD limit | Check static files, cache, temp files, and `RLIMIT_NOFILE` |
| Upstream connection refused/timeout | Backend or network path may be failing; insufficient evidence of worker FD exhaustion | Check backend, upstream logs, network, and Nginx error logs |

Distinguish two common Linux errors:

- **EMFILE (errno 24):** the current process has reached its own file descriptor limit.
- **ENFILE (errno 23):** the kernel has reached the system-wide file handle limit.

Raising `worker_rlimit_nofile` does not fix ENFILE if `fs.file-max` is exhausted. Raising `fs.file-max` also does not fix EMFILE if a worker's soft/hard NOFILE remains low.

### Why Is `worker_connections are not enough` Not Necessarily EMFILE?

Nginx can hit its configured connection slot ceiling even while the worker still has free FDs. Conversely, a worker can run out of FDs before exhausting `worker_connections` because FDs are also used for files, logs, caches, and other resources. Check both logs and process limits; never change only one number and assume it is fixed.

## 12. Lab: Configuring and Verifying Nginx FD Limits

The lab below is for Linux with systemd. Use a test machine or maintenance window if the service handles traffic. The example sets limits of 65535 and `worker_connections 4096` to observe how layers interact; these are not optimal numbers for every machine.

### Step 1 — Record Initial State

Check Nginx configuration and service limits:

```bash
sudo nginx -t
sudo nginx -T
systemctl show nginx -p LimitNOFILE
```

Find worker PIDs and read limits:

```bash
ps -eo pid,ppid,comm,args | grep '[n]ginx: worker process'
cat /proc/<worker-pid>/limits
ls /proc/<worker-pid>/fd | wc -l
```

Record soft/hard `Max open files` and currently open FDs. Replace `<worker-pid>` with an actual worker PID; do not use the master PID instead of a worker when evaluating worker limits.

### Step 2 — Update Nginx Configuration

In the main context of the main config file, set:

```nginx
worker_processes auto;
worker_rlimit_nofile 65535;
```

In the `events` context, set:

```nginx
events {
    worker_connections 4096;
}
```

If the configuration already has `worker_processes` or `events`, edit the directives inside the existing blocks; do not create a duplicate `events` block. Do not overwrite other Nginx settings.

### Step 3 — Set LimitNOFILE for the systemd Service

Create a drop-in:

```bash
sudo systemctl edit nginx
```

Add:

```ini
[Service]
LimitNOFILE=65535
```

Reload systemd config and restart the service so the master process receives the limit:

```bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
```

If the service is not named `nginx`, substitute the actual unit. Only restart when an appropriate operational plan is in place; reloading/restarting Nginx can replace workers actively serving connections.

### Step 4 — Verify New Workers

Check configuration and processes:

```bash
sudo nginx -t
systemctl show nginx -p LimitNOFILE
ps -eo pid,ppid,comm,args | grep '[n]ginx: worker process'
```

Re-read limits from the new worker PID:

```bash
cat /proc/<new-worker-pid>/limits
ls /proc/<new-worker-pid>/fd | wc -l
```

Expected output is `Max open files` showing soft/hard limits matching the config, e.g., 65535. If the old value remains, inspect the service unit, drop-in, master hard limit, container runtime, and whether the worker PID is genuinely new.

### Step 5 — Observe Under Load

Generate test traffic to an appropriate endpoint and monitor worker FD counts over time:

```bash
watch -n 1 'for p in $(pgrep nginx); do printf "%s " "$p"; ls /proc/$p/fd 2>/dev/null | wc -l; done'
```

This command counts FDs across found Nginx processes, including master and workers; cross-reference PIDs with `ps` to identify workers. It does not directly measure used connection slots. To inspect TCP sockets, use:

```bash
ss -tan
```

Compare FD and socket counts with error logs, CPU, RAM, and upstream latency. Stop test traffic before putting pressure on shared services.

**Lab cleanup:** Save your desired operational configuration; if this was purely an experiment, restore previous values in Nginx and the systemd drop-in, run `nginx -t`, and restart/reload accordingly. Do not leave test limits as production config without evaluating load and resources.

## 13. Controlled Limit Selection and Optimization Workflow

1. **Measure first:** determine worker count, FDs per worker, client/upstream connections, idle sockets, and error logs under normal and peak loads.
2. **Estimate:** use `worker_processes × worker_connections` as the configured slot ceiling; adjust the estimate for proxy connections and traffic types.
3. **Verify FDs:** set `worker_rlimit_nofile` high enough above expected connections to leave room for logs, files, and caches.
4. **Verify hard limits:** ensure systemd/containers grant sufficiently high soft/hard NOFILE and the kernel allows that value.
5. **Verify system-wide limits:** check `fs.file-max`, memory, socket states, backlog, and backend capacity.
6. **Modify one layer at a time:** update Nginx and the service manager in the right contexts, validating before restarting/reloading.
7. **Verify:** read `/proc/PID/limits`, count FDs, inspect error logs, and run bounded load tests.
8. **Maintain headroom:** never operate near the ceiling; reserve margin for bursts, log rotation, deployments, cache fills, and idle upstream connections.

Do not pick 65535 or a large number merely because online examples use it. The right value depends on worker count, workload, memory, system-wide file handles, and what load the backend can serve.

## 14. Self-Check Exercises and Suggested Answers

**Exercise 1.** Is `worker_connections 2048` configured per worker or for all of Nginx?

*Hint:* Per worker process. The total configured slot ceiling is worker count multiplied by `worker_connections`.

**Exercise 2.** Why can a reverse proxy session consume two connections?

*Hint:* There is a client → Nginx socket and an Nginx → upstream socket. Both are managed by the worker while the proxy session is active.

**Exercise 3.** Does `worker_connections 8192` mean a worker can open up to 8192 arbitrary files?

*Hint:* No. That is Nginx's connection limit. FDs are also used for files, logs, caches, and other resources; `RLIMIT_NOFILE` is a separate limit.

**Exercise 4.** Which context does `worker_rlimit_nofile` belong to?

*Hint:* Main context, at the same level as `worker_processes`; do not place it in `events` or `server`.

**Exercise 5.** If `worker_rlimit_nofile` is 65535 but the systemd hard limit is only 4096, can a worker reach 65535?

*Hint:* No. A process cannot raise above its granted hard limit.

**Exercise 6.** Why might `ulimit -n` in a terminal not change the limit of Nginx running under systemd?

*Hint:* The shell and the systemd service are two process trees that can receive different resource limits.

**Exercise 7.** How do `fs.file-max` and `RLIMIT_NOFILE` differ?

*Hint:* `fs.file-max` is the system-wide file handle limit; `RLIMIT_NOFILE` is the per-process FD limit.

**Exercise 8.** What do EMFILE and ENFILE indicate?

*Hint:* EMFILE means the process exhausted its own FDs; ENFILE means the system exhausted file handles.

**Exercise 9.** Does `worker_connections are not enough` necessarily mean the worker hit `RLIMIT_NOFILE`?

*Hint:* No. Connection slots may be exhausted even if FDs remain; inspect both layers.

**Exercise 10.** Does HTTP/2 make dividing `worker_connections` by two an exact capacity formula?

*Hint:* No. Many streams share a single client connection, while upstream connections depend on concurrency and proxy architecture.

**Exercise 11.** After editing `LimitNOFILE` via `systemctl edit`, what is needed for the Nginx master to receive the new limit?

*Hint:* `daemon-reload` and restart the service; then inspect the new worker PIDs.

**Exercise 12.** Does counting `/proc/PID/fd` tell you exactly how many `worker_connections` slots are in use?

*Hint:* No. That is the count of open FDs; some FDs are not connection slots, and Nginx's internal connection accounting may differ.

## 15. Implementation Checklist and Conclusion

- [ ] Determine actual worker count and set `worker_connections` in the `events` context.
- [ ] Remember `worker_connections` is a per-worker limit covering both client and upstream connections.
- [ ] Distinguish connections from HTTP requests, HTTP/2 streams, and file descriptors.
- [ ] Estimate reverse proxy capacity accounting for upstream sockets and other FDs.
- [ ] Set `worker_rlimit_nofile` in the main context with headroom for files/logs/caches.
- [ ] Check soft/hard `RLIMIT_NOFILE` of running workers.
- [ ] Cross-check `LimitNOFILE` granted by systemd or the container runtime.
- [ ] Check `fs.nr_open`, `fs.file-max`, and system-wide file handle pressure.
- [ ] Do not use shell `ulimit` as evidence of service limits.
- [ ] Distinguish EMFILE, ENFILE, and `worker_connections are not enough` via error logs.
- [ ] Run `nginx -t` before reloading/restarting; inspect new worker PIDs after changes.
- [ ] Monitor FDs, sockets, memory, CPU, upstream latency, and keep headroom as load grows.

**Conclusion:** `worker_connections` limits simultaneous connections managed by Nginx per worker; `worker_rlimit_nofile` adjusts the worker FD limit; and the OS, systemd, or container runtime sets soft/hard ceilings a process cannot surpass on its own. Reverse proxies typically use both client and upstream sockets while workers also open files, logs, and caches, so total `worker_connections` is not a guaranteed number of served clients. To choose the right limits, measure the workload, reconcile connection slots with `RLIMIT_NOFILE` and system-wide limits, and verify on new worker PIDs. Raising a single number without inspecting the other layers will not solve the bottleneck.

### Official References

- [NGINX — Core functionality: worker_processes, worker_rlimit_nofile](https://nginx.org/en/docs/ngx_core_module.html): main context directives and worker limits.
- [NGINX — Events module: worker_connections](https://nginx.org/en/docs/ngx_core_module.html#worker_connections): per-worker connection limit.
- [Linux man-pages — getrlimit(2), setrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html): soft limit, hard limit, and `RLIMIT_NOFILE`.
- [Linux kernel — /proc/sys/fs documentation](https://docs.kernel.org/admin-guide/sysctl/fs.html): `fs.file-max` and `fs.nr_open`.
- [systemd.exec — Resource limits](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): `LimitNOFILE` and service resource limits.
- [Docker run — ulimit](https://docs.docker.com/reference/cli/docker/container/run/): configuring ulimit for containers.
- [Docker Compose — ulimits](https://docs.docker.com/reference/compose-file/services/#ulimits): declaring soft/hard ulimit in services.