# Safe Reloads, Active Connections, and Worker Shutdown Timeout

## 1. Why Must Reloads Preserve Active Connections?

Nginx typically serves many concurrent requests across a pool of worker processes. When configuration changes, operators need to bring the new configuration into effect without disrupting in-flight requests, uploads/downloads, WebSockets, or gRPC streams.

Nginx supports **graceful reload**: the master process reads the new configuration, validates it, launches new workers, and instructs old workers to stop accepting new connections. Old workers continue processing existing connections and exit once finished. During the transition, new workers handle new connections while old workers drain remaining ones.

This allows reloading configuration without stopping the entire service. However, graceful does not mean every connection lives forever or is never closed. If an indefinitely long connection remains open, old workers can linger for a very long time; if a shutdown timeout is set, Nginx can close remaining open connections when that deadline expires.

Key concepts to distinguish:

- **Reload:** apply new configuration while master stays running and old workers complete in-progress work.
- **Graceful shutdown:** stop accepting new work and wait for current work to finish before exiting.
- **Worker shutdown timeout:** time limit waiting for old workers to exit; upon expiration, Nginx attempts to close remaining open connections.
- **Restart/stop:** halt an instance and start it again or terminate the service; signal handling and wait times determine disruption.
- **Binary upgrade:** replace the Nginx executable; uses a dedicated signal sequence and is not the same as reloading configuration.

```mermaid
sequenceDiagram
    participant O as Operator
    participant M as Nginx master
    participant W1 as Old worker
    participant W2 as New worker
    participant C as Client
    O->>M: HUP / nginx -s reload
    M->>M: Read and validate new config
    alt Config valid
        M->>W2: Spawn new workers
        M->>W1: Request graceful shutdown
        C->>W2: New connections/requests
        W2-->>C: Serve new requests
        W1-->>C: Finish in-flight connections
        W1->>M: Old workers exit
    else Config invalid
        M->>M: Keep current config and workers
    end
```

This lesson belongs to the **Deployment** chapter of the `NETWORK_PROXY_NGINX` module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

**Learning objectives:**

- Describe the roles of master and worker processes during graceful reload.
- Perform safe reloads using `nginx -t` and `nginx -s reload` or `systemd`.
- Explain how old workers stop accepting new connections while continuing to serve existing ones.
- Configure and choose `worker_shutdown_timeout` based on realistic drain durations.
- Distinguish worker shutdown timeouts from client, upstream, and keepalive timeouts.
- Handle long-lived connections such as WebSocket, gRPC, HTTP/2, and streaming.
- Verify old workers have exited, detect failed reloads, and plan rollbacks.

## 2. The Master and Worker Process Model

In the standard process model, Nginx runs one master process and one or more worker processes:

- **Master process** reads configuration, opens listeners/log files, manages workers, and handles control signals.
- **Worker processes** accept connections, process requests, and proxy to upstreams.
- Worker count can be configured via `worker_processes`; `auto` lets Nginx choose based on available CPUs.

Example:

```nginx
worker_processes auto;
worker_shutdown_timeout 60s;

events {
    worker_connections 4096;
}
```

`worker_shutdown_timeout` belongs in the `main` context, at the same level as `worker_processes`, not inside `events`, `http`, or `server`.

`worker_connections` limits concurrent connections each worker can open, not requests per second. Both a client connection and an upstream connection consume connection slots; keepalive connections, WebSockets, and long-running proxy sessions also occupy worker resources.

Master typically runs with privileges needed to bind privileged ports and open files; workers run under the user/group configured via `user`. Old and new workers coexist during graceful reload. Consequently, for a brief window, total processes and connections can exceed steady-state counts.

### Why Is the Master Not Replaced During Config Reload?

Reloading configuration does not require stopping the master. The master keeps its PID and continues managing workers; it spawns a new worker generation from the new configuration and reaps old workers once their connections finish. That is why reloads are generally less disruptive than restarting the whole service.

If the new configuration is invalid or cannot be applied, the master preserves the running configuration and continues using current workers. Hence `nginx -t` before reloading is an important check, though you still need to inspect logs after reloading to catch errors opening sockets, certificates, or resources.

## 3. Graceful Reload Procedure

On Linux, common control commands are:

```bash
sudo nginx -t
sudo nginx -T
sudo nginx -s reload
```

- `nginx -t` checks syntax and the ability to open required config files.
- `nginx -T` prints the entire loaded configuration along with include files to review server blocks, upstreams, and directives.
- `nginx -s reload` sends `HUP` to the master process using Nginx's active PID file.

With `systemd`:

```bash
sudo nginx -t
sudo systemctl reload nginx
sudo systemctl status nginx
```

`systemctl reload nginx` relies on the OS service unit file. Most Nginx packages configure reload to send `HUP` to the master, yet verify your environment's service unit instead of assuming all units behave identically.

### What Happens When HUP Arrives?

1. Master receives the `HUP` signal.
2. Master parses the new configuration and tries opening required logs/listeners.
3. If valid, master spawns new worker processes.
4. Old workers are asked to gracefully shut down.
5. New workers accept new connections.
6. Old workers keep serving active connections; when no work remains, they exit.
7. If the new configuration cannot be applied, master logs an error and keeps running the old configuration.

A successful reload does not mean all old workers exited immediately. Monitor processes and logs long enough to confirm draining completes.

### What If the New Configuration Is Broken?

Nginx can reject the new configuration and keep serving with the old one. Common causes include syntax errors, unreadable certificates/keys, new ports already occupied by another process, or missing include files.

After a failed reload:

- Inspect error logs and journal.
- Inspect the running config and recently edited files.
- Fix the issue and re-run `nginx -t`.
- Reload again only after validation succeeds.
- Confirm new workers spawned and requests follow the intended config.

Never manually kill old workers simply because they are still visible after a reload; they may still be serving legitimate connections.

## 4. Lifecycle of Old Workers During Graceful Shutdown

When master instructs old workers to stop:

- Workers stop accepting new connections from listeners.
- In-flight requests/connections continue being served.
- When work finishes, workers release resources and exit.
- New workers are already ready to take new connections in the same instance.

Process state progression:

| Phase | Old Workers | New Workers |
| --- | --- | --- |
| Before reload | Accepting and serving connections | Do not exist yet |
| Immediately after reload | Graceful shutdown, draining old connections | Start up and accept new connections |
| During drain | Keep serving existing requests/connections | Serve new traffic |
| After drain completes | Exit | Continue running |

Old workers do not hand off open sockets to new workers. Connections already accepted by an old worker remain bound to that worker until closed or finished. Thus, a single long-lived connection can keep an old worker alive well beyond normal HTTP request durations.

### Keepalive and Active Requests

HTTP keepalive reuses a TCP connection across sequential requests. During graceful shutdown, old workers must finish active requests and may close idle keepalive connections to complete shutdown. Clients can open fresh connections to new workers and resume requests per client reconnect/retry logic.

`keepalive_timeout` governs idle keepalive connection waits. It is not an overall exit deadline for old workers and does not cap an actively executing request.

## 5. worker_shutdown_timeout: Bounding Drain Duration

Directive:

```nginx
worker_shutdown_timeout 60s;
```

Configured in the `main` context. It sets the graceful shutdown deadline for worker processes. When time expires, Nginx attempts to close open connections so workers can exit.

- Without a timeout, workers may keep waiting until relevant connections end.
- With a short timeout, workers exit sooner, yet long requests or sessions may be cut off.
- With a long timeout, requests have a better chance to finish, yet old workers linger longer holding connections and memory.
- This directive caps worker shutdown duration, not normal request processing durations during steady state.

`worker_shutdown_timeout` was introduced in Nginx 1.11.11. Verify your deployed version/package before adding it; older binaries report an unknown directive during `nginx -t`.

### How to Choose a Timeout?

No single value fits every system. Consider:

- The p99 duration of the longest HTTP request expected to finish.
- Large upload/download durations.
- Drain times for WebSocket/gRPC/SSE.
- Client retry/reconnect policies.
- Termination grace periods of `systemd` or container orchestrators.
- Acceptable rate of interrupted connections during deployments.

Example:

```nginx
worker_shutdown_timeout 2m;
```

`2m` means old workers get roughly up to two minutes for graceful shutdown; it does not guarantee requests lasting longer than two minutes finish. Once the deadline passes, remaining connections can be closed.

### Do Not Confuse with Other Timeouts

| Directive | Purpose | Replaces `worker_shutdown_timeout`? |
| --- | --- | --- |
| `worker_shutdown_timeout` | Graceful shutdown limit for workers | — |
| `keepalive_timeout` | Wait time for idle HTTP keepalive connections | No |
| `client_body_timeout` | Interval between consecutive client body reads | No |
| `send_timeout` | Interval between consecutive response writes to client | No |
| `proxy_connect_timeout` | Time to establish upstream connection | No |
| `proxy_send_timeout` | Interval between consecutive request writes to upstream | No |
| `proxy_read_timeout` | Interval between consecutive response reads from upstream | No |
| `grpc_read_timeout` | Interval between consecutive response reads from gRPC upstream | No |

Read/write timeouts usually measure intervals between successive I/O operations, not total request duration. For example, `proxy_read_timeout 60s` does not mean a response must complete in 60 seconds as long as the upstream keeps sending data steadily.

## 6. Long-Lived Connections: WebSocket, gRPC, SSE, and HTTP/2

Long-lived connections complicate graceful shutdown because they can outlive reloads for long periods.

### WebSocket

WebSocket keeps a TCP connection open after an HTTP Upgrade. The old worker holding that connection keeps managing it; new workers cannot take over that socket.

Example WebSocket proxy:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_backend {
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
}

server {
    location /ws/ {
        proxy_pass http://websocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 75s;
    }
}
```

`proxy_read_timeout` caps the interval between reads from the upstream in proxy config; if the upstream sends nothing within that window, the connection closes. WebSocket servers commonly send periodic ping frames to keep connections alive across intermediate timeouts.

During a reload, existing WebSockets keep running until client/server closes or `worker_shutdown_timeout` expires. Applications should support reconnect, session resumption, or state resynchronization after connection closure.

### gRPC and HTTP/2 Streaming

Unary gRPC requests typically finish quickly; streaming gRPC can hold connections/streams open long-term. HTTP/2 multiplexes multiple streams over one TCP connection. While an old worker holds an HTTP/2 connection, active streams can extend drain duration.

Do not set `worker_shutdown_timeout` shorter than the maximum acceptable stream lifetime unless reconnect/resume exists. For gRPC, clients should use proper retry policies, clear deadlines, and stream recovery logic on disconnect.

### Server-Sent Events and Long Downloads/Uploads

SSE keeps responses open long-term. Large downloads and slow uploads also keep old workers busy. Evaluate real p95/p99 durations and product requirements; if infinite waits are unacceptable, set application-level limits and design clients to reconnect or resume transfers.

### Layered Draining

If Nginx sits behind another load balancer, you may drain the instance at the load balancer before fully stopping Nginx. However, an Nginx config reload normally does not require pulling the instance from the pool because the master and listeners keep serving traffic via new workers. Only drain externally when stopping/restarting instances, upgrading binaries, changing addresses, or performing maintenance risking dropped connections.

## 7. Signals: Reload, Graceful Stop, and Fast Stop

Nginx control signals serve distinct purposes:

| Signal | Behavior |
| --- | --- |
| `HUP` | Master reloads configuration and starts new workers; old workers gracefully shut down |
| `QUIT` | Master/workers perform graceful shutdown |
| `TERM` or `INT` | Fast shutdown; terminates processes rapidly |
| `USR1` | Reopen log files, commonly used after log rotation |
| `USR2` | Initiate live binary upgrade procedure |
| `WINCH` | Master instructs workers to gracefully shut down; typically a step in binary upgrade |

Common commands:

```bash
sudo nginx -s reload
sudo nginx -s quit
```

`nginx -s reload` sends `HUP`; `nginx -s quit` sends `QUIT` to the master via the PID file. Never use `kill -9` or `TERM` as a normal reload. `TERM`/`INT` can cut off in-flight request completion and cause client errors.

`USR2` belongs to live executable upgrades involving old/new masters and `.oldbin` PID files; do not treat it as part of routine config reloads. When upgrading binaries, follow the upgrade runbook for your Nginx version.

## 8. Safe Reloading with systemd

A Linux config deployment workflow using `systemd`:

### Step 1 — Prepare Changes

- Save the current config or manage configs in version control.
- Edit only necessary files.
- Verify paths and read permissions for certificates, keys, includes, and upstreams.
- Determine whether listeners/ports change.

### Step 2 — Validate Configuration

```bash
sudo nginx -t
sudo nginx -T
```

Inspect `nginx -t` output; never reload if validation fails. Use `nginx -T` to review effective config after includes so sub-files are not overlooked.

### Step 3 — Reload

```bash
sudo systemctl reload nginx
```

Check the command exit status. If `systemd` reports reload failure, inspect journal and error logs.

### Step 4 — Verify New Workers

```bash
sudo systemctl status nginx
ps -eo pid,ppid,stat,etime,cmd | grep '[n]ginx'
sudo journalctl -u nginx --since '-5 min' --no-pager
```

Normally the master PID remains unchanged, new worker PIDs appear, and old workers show graceful shutdown states while draining. Once old workers exit, only the new generation remains. Exact output varies by platform and Nginx packaging.

### Step 5 — Test Live Requests

```bash
curl -sS -D - http://127.0.0.1/healthz -o /dev/null
curl -sS -D - https://app.example.test/ -o /dev/null
```

Check response codes, error rates, upstream status, and logs. If canary/health endpoints exist, verify every affected virtual host and backend.

### Step 6 — Roll Back If Necessary

If the new configuration introduces application or upstream errors:

1. Restore the previous configuration version from the source of truth.
2. Run `nginx -t`.
3. Reload again to spawn workers with the restored config.
4. Verify requests, certificates, upstreams, and logs.
5. Document the root cause and the faulty change.

If the failed reload was rejected, the old configuration generally remained active; verify via logs and live requests before assuming so.

## 9. Monitoring Old Workers and Open Connections

Use process listings to observe master and workers:

```bash
ps -o pid,ppid,stat,etime,cmd -C nginx
```

- Master process typically shows command `nginx: master process`.
- New workers typically show command `nginx: worker process`.
- Old workers in graceful shutdown may show `worker process is shutting down` depending on build/log/process title.
- Once draining finishes, old worker PIDs disappear.

Check the error log:

```text
signal 1 (SIGHUP) received, reconfiguring
start worker processes
start worker process 12345
gracefully shutting down
worker process 12345 exited
```

These messages are illustrative; exact wording and log levels depend on version/build. Use timestamps and PIDs to correlate reload events with specific workers.

### stub_status

The `stub_status` endpoint reports aggregate connections and requests:

`ngx_http_stub_status_module` is not built into every binary by default. Check `nginx -V 2>&1` for `--with-http_stub_status_module`; without it, the `stub_status` directive will be rejected.

```nginx
server {
    listen 127.0.0.1:8088;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
```

Active/Reading/Writing/Waiting numbers help gauge overall load, yet `stub_status` cannot tell which connections belong to old workers or how much drain time remains. Combine process lists, error logs, and load balancer/application metrics.

Never expose status endpoints publicly; restrict to loopback or management networks with proper ACLs.

### Connection Sockets and Workers

Use `ss` to inspect active sockets:

```bash
sudo ss -tanp
```

Filter by listener or backend ports during investigations. However, sockets may display different owning processes depending on OS, permissions, and shared listeners; do not infer complete request states solely from `ss`.

## 10. Reloading in Docker and Kubernetes

### Docker

In containers, the Nginx master is normally PID 1. Send `HUP` to the master to reload:

```bash
docker kill --signal=HUP nginx-container
```

The container name is an example. Confirm PID 1 is actually the Nginx master or that the entrypoint forwards signals properly. If a shell entrypoint does not `exec` Nginx, signals may fail to reach the master as expected.

`docker stop` defaults to sending `SIGTERM`, waiting a grace period, then sending `SIGKILL` if still running. `SIGTERM` triggers fast shutdown in Nginx. If graceful stop is needed, configure stop signal to `SIGQUIT` or use a lifecycle hook running `nginx -s quit`, with a stop timeout long enough for Nginx to drain. Test on your actual image/runtime since entrypoints and stop signals vary.

### Kubernetes

When a Pod terminates, `kubelet` runs lifecycle hooks (if configured), sends the stop signal to container processes, and waits `terminationGracePeriodSeconds`; once expired, containers may receive `SIGKILL`.

A safe workflow coordinates:

- Readiness probes remove the Pod from new-traffic endpoints before stopping processes.
- A `preStop` hook can wait for Pod removal from `EndpointSlice`/load balancers or send `QUIT` to Nginx when graceful stop is required.
- `terminationGracePeriodSeconds` must cover propagation/drain time plus expected worker shutdown time.
- Applications must handle reconnects for WebSockets, gRPC streams, and interrupted requests.
- Do not set `worker_shutdown_timeout` longer than the orchestrator's grace period if workers are expected to finish before `SIGKILL`.

Readiness `false` does not automatically guarantee all proxies/load balancers stopped sending traffic instantaneously; propagation has latency. Measure and tune wait periods for your actual ingress, service mesh, and cloud load balancer.

### Reloading vs. Pod Replacement

Reloading inside an existing container keeps the master process and current listeners running; Pod replacement stops the entire container and creates a new instance. Never apply identical assumptions to both cases. For rollouts, verify readiness, termination grace, replica capacity, and client reconnect capabilities.

## 11. Lab: Observing Graceful Reload and worker_shutdown_timeout

This lab uses a local Nginx instance to observe worker PIDs before and after reload. Run it on a lab/staging machine; never run stop commands on production Nginx without a plan.

### Step 1 — Record Config and PID

```bash
sudo nginx -T
cat /run/nginx.pid
ps -o pid,ppid,stat,etime,cmd -C nginx
```

PID file paths vary by package; check the `pid` directive in your live config.

### Step 2 — Configure Old Worker Timeout

In the `main` context:

```nginx
worker_processes auto;
worker_shutdown_timeout 45s;
```

Validate configuration:

```bash
sudo nginx -t
```

### Step 3 — Generate a Long-Running Request to Observe

Use a test endpoint or staging backend that produces slower-than-normal responses. Never use `sleep` in production apps or generate heavy load. Open a request with a long enough client timeout to observe it during reload.

You can use a test download endpoint or a test route streaming response chunks. Record the request ID and start time.

### Step 4 — Reload

```bash
sudo nginx -s reload
ps -o pid,ppid,stat,etime,cmd -C nginx
```

Observe:
- Master PID remains unchanged.
- New workers appear.
- Old workers enter graceful shutdown.
- Requests already accepted by old workers have a chance to finish.
- New requests are handled by new workers.

### Step 5 — Test Long-Lived Connections

If the lab has WebSocket or SSE, open a session, reload Nginx, and watch the session. Once `worker_shutdown_timeout` expires, unclosed sessions may terminate. Verify clients reconnect and the application restores state properly.

### Step 6 — Compare Timeouts

Repeat in the lab with different deadlines, such as 15s and 90s. Record:
- Time for old workers to exit.
- Completed requests.
- Closed connections.
- Client reconnect counts.
- Backend error/timeout rates.

Do not pick an optimal timeout from a single run. Use production-like workloads and p95/p99 measurements.

### Step 7 — Revert

Restore the initial lab configuration, run `nginx -t`, reload, and verify old workers exited. Clean up test endpoints and unneeded logs.

## 12. Diagnosing Reload Failures and Hanging Workers

| Symptom | Possible Cause | Investigation and Fix |
| --- | --- | --- |
| `nginx -t` fails | Syntax, include, certificate, or file permission error | Read exact error; fix and retest before reload |
| `systemctl reload` succeeds yet old workers stay | Workers draining requests or long connections | Check process title, error log, WebSocket/gRPC, and worker age |
| Old workers linger very long | Long sessions, open keepalive/streams, or no shutdown timeout | Measure connection lifetime; consider `worker_shutdown_timeout` and reconnects |
| Connections close immediately on reload | Used restart/`TERM` instead of `HUP` or timeout too short | Check signal, unit file, and timeouts |
| New requests still use old config | Reload failed or signal sent to wrong PID | Check master PID, error log, `nginx -T`, and service unit |
| Master PID changed unexpectedly | Service restarted, binary upgraded, or multiple instances | Inspect systemd/container process tree and PID file |
| WebSocket drops after fixed interval | `worker_shutdown_timeout`, `proxy_read_timeout`, or idle timeout | Correlate drop times against each timeout; check ping frames |
| gRPC stream resets | Old worker hit drain deadline or client/proxy timeout/deadline | Inspect `worker_shutdown_timeout`, gRPC timeouts, and retry/resume |
| Container receives `SIGKILL` before drain finishes | Stop/termination grace shorter than drain time | Increase grace period or reduce timeout; check signal/entrypoint |
| Pod receives traffic while terminating | Readiness/`EndpointSlice`/LB propagation incomplete | Check `preStop`, readiness, and propagation delays |
| `unknown directive worker_shutdown_timeout` | Nginx older than 1.11.11 or different binary/package | Check `nginx -v`, `nginx -V`, and package |
| New workers fail to spawn | New config or resource/listener cannot be applied | Check error log; Nginx normally keeps old config/workers on reconfigure failure |
| `stub_status` still shows active connections | Metric covers whole Nginx instance, not just old workers | Combine process lists, logs, and backend metrics |
| Logs do not show old workers exiting | Log level/path or processes exited quickly | Check journal, `error_log`, and PIDs before/after reload |

### Isolation Sequence

1. Identify whether the event was a config reload, service restart, or container/Pod termination.
2. Confirm the master PID and which signal was actually sent.
3. Run `nginx -t` and inspect loaded config with `nginx -T`.
4. Compare worker PIDs before/after and inspect error logs by timestamp.
5. Identify connection types holding old workers: HTTP requests, keepalive, WebSocket, gRPC, SSE, or streams.
6. Cross-check `worker_shutdown_timeout` against I/O timeouts, client deadlines, and orchestrator grace periods.
7. Verify reconnect/retry behavior and backend health after connections close.
8. Tune one parameter at a time, reload in staging, and verify with metrics.

## 13. Self-Check Exercises and Suggested Answers

**Exercise 1.** When master receives `HUP`, what does Nginx do to old workers?

*Hint:* Spawns new workers and instructs old workers to gracefully shut down; old workers finish existing connections and exit.

**Exercise 2.** Does reloading change the master PID?

*Hint:* Normally no. Master keeps running and manages the new worker generation.

**Exercise 3.** If `nginx -t` fails, should you reload?

*Hint:* No. Fix configuration and retest first; if reconfiguration fails, Nginx typically retains the running config.

**Exercise 4.** Does `worker_shutdown_timeout 60s` limit every request to 60 seconds?

*Hint:* No. It is a graceful shutdown deadline for workers; normal requests are not capped at 60s by this directive.

**Exercise 5.** Does `keepalive_timeout` replace `worker_shutdown_timeout`?

*Hint:* No. It controls idle keepalive wait durations, not worker drain deadlines.

**Exercise 6.** Why can WebSockets keep old workers alive for a long time?

*Hint:* WebSockets keep TCP connections open; old workers retain ownership of those connections until closed or shutdown timeout expires.

**Exercise 7.** What should be done so clients do not lose state if WebSockets drop during a deploy?

*Hint:* Design reconnect, token/session resumption, and state resynchronization once the new connection is established.

**Exercise 8.** Is `proxy_read_timeout 60s` the total maximum duration for a response?

*Hint:* No. It limits the interval between upstream reads; continuous incoming data can keep a request open longer.

**Exercise 9.** What is the difference between `QUIT` and `TERM` in Nginx?

*Hint:* `QUIT` triggers graceful shutdown; `TERM`/`INT` triggers fast shutdown.

**Exercise 10.** Does `stub_status` show exactly how many connections remain on old workers?

*Hint:* No. It reports aggregate metrics; use process lists, logs, and metrics at other layers to investigate.

**Exercise 11.** Why do Docker/Kubernetes need a sufficiently long grace period?

*Hint:* The runtime/orchestrator can send `SIGKILL` once the deadline expires; if shorter than drain duration, connections get cut off before workers finish.

**Exercise 12.** Does reloading config require pulling Nginx out of an external load balancer?

*Hint:* Normally no, because listeners and master stay active while new workers accept traffic. Drain externally when stopping/restarting or performing maintenance that removes the instance from the pool.

## 14. Deployment Checklist and Conclusion

- [ ] Identify whether the operation is a config reload, graceful stop, fast stop, or binary upgrade.
- [ ] Run `nginx -t` before every reload and inspect `nginx -T` for complex changes.
- [ ] Send `HUP` via `nginx -s reload` or a verified `systemd` unit.
- [ ] Confirm master PID stays unchanged and new workers spawn.
- [ ] Monitor old workers until exit; never manually kill processes while legitimately draining.
- [ ] Choose `worker_shutdown_timeout` based on p95/p99, uploads/downloads, and long sessions.
- [ ] Understand that timeout expiration can close active connections.
- [ ] Distinguish `keepalive_timeout`, `proxy_read_timeout`, `send_timeout`, and `worker_shutdown_timeout`.
- [ ] Design reconnect/resume for WebSockets, gRPC streams, SSE, and HTTP/2.
- [ ] For Docker/Kubernetes, align signals, entrypoints, readiness, `preStop`, and termination grace periods.
- [ ] Use process lists, error logs, journal, and metrics to verify draining.
- [ ] Keep a known-good config rollback and test live requests after reload.

**Conclusion:** Nginx graceful reload lets the master load new configuration and launch new workers while old workers stop accepting new connections, finish active ones, and exit. `worker_shutdown_timeout` bounds drain duration; upon expiration, remaining connections may be closed. Choose timeouts based on long requests, WebSocket/gRPC/HTTP/2, uploads/downloads, and client reconnect capabilities. Always validate configuration before reloading, confirm old workers exit, and coordinate signals with termination grace periods across `systemd`, Docker, and Kubernetes.

### Official References

- [NGINX — Controlling nginx](https://nginx.org/en/docs/control.html): `HUP`, `QUIT`, `TERM`, `USR1`, `USR2`, and `WINCH` signals.
- [NGINX — Core functionality](https://nginx.org/en/docs/ngx_core_module.html): `worker_processes` and `worker_shutdown_timeout`.
- [NGINX — Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html): master/worker processes and config reloading.
- [NGINX — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): keepalive, send/client timeouts, and HTTP core behavior.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy timeouts and WebSocket proxying.
- [NGINX — ngx_http_v2_module](https://nginx.org/en/docs/http/ngx_http_v2_module.html): HTTP/2 support.
- [Docker — Stop containers](https://docs.docker.com/reference/cli/docker/container/stop/): stop signals, grace periods, and `SIGKILL`.
- [Kubernetes — Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): termination, `preStop`, and `terminationGracePeriodSeconds`.
