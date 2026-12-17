# Distinguishing `stop`, `quit`, `reload`, and `restart` in Process Management

When changing Nginx configuration, administrators usually want changes applied while in-flight connections keep running smoothly. That is why four operations must be distinguished: **`stop`** for fast shutdown, **`quit`** for graceful shutdown, **`reload`** to load new configuration while continuing to serve, and **`restart`** to stop and start the service again.

Misunderstanding these operations can disrupt active requests, drop WebSocket connections, leave Nginx down after a faulty config edit, or cause confusion when the system is managed by `systemd`/Docker. This lesson belongs to the **Installation** section of the `NETWORK_PROXY_NGINX` module, applying to Nginx as a web server and reverse proxy in front of applications, including scenarios with virtual hosts, `location`, `upstream`, TLS/HTTPS, caching, access control, rate limiting, and logging.

## 1. How Does Nginx Manage Processes?

Nginx typically runs a **master process** and one or more **worker processes**:

~~~mermaid
flowchart TD
    O["Operator<br/>nginx -s / systemctl"] -->|"Management signal"| M["Nginx master"]
    M --> W1["Worker 1"]
    M --> W2["Worker 2"]
    M --> WN["Worker N"]
    C["Browser / client"] -->|"HTTP(S)"| W1
    C -->|"HTTP(S)"| W2
    W1 -->|"proxy_pass"| A["Backend API"]
    W2 -->|"proxy_pass"| A
    WN -->|"proxy_pass"| A
~~~

- **Master** coordinates worker lifecycles, loads configuration, and receives administrative signals. Normally the master does not handle individual HTTP requests directly.
- **Workers** accept and process connections, serve static files, or forward requests to backends; they may hold many HTTP keep-alive, WebSocket, or streaming connections.
- **Service manager** (e.g., `systemd`) is a layer outside Nginx that controls how the service is started, stopped, and monitored.

The `nginx -s ...` command sends a signal to the running Nginx master. `systemctl restart nginx` asks `systemd` to execute a service stop-then-start lifecycle; this mechanism differs from sending an Nginx management signal.

You can inspect processes on Linux with:

~~~bash
ps -eo pid,ppid,stat,cmd | grep '[n]ginx'
~~~

Output typically includes `nginx: master process` and `nginx: worker process` lines. In containers, process layout may differ, such as the master being PID 1; signal management still needs to be understood in light of the actual running processes.

## 2. Comparison Table: `stop`, `quit`, `reload`, and `restart`

| Operation | Typical Command | Primary Effect | Loads New Config? | Active Connections | Final State |
| --- | --- | --- | --- | --- | --- |
| **`stop`** | `nginx -s stop` | Fast Nginx shutdown | No | May be cut mid-flight | No longer running |
| **`quit`** | `nginx -s quit` | Graceful shutdown; lets workers finish active work | No | Attempted to finish before workers exit, subject to timeouts | No longer running |
| **`reload`** | `nginx -s reload` | Loads new config and transitions between old/new workers | Yes, if applied successfully | Old workers continue serving existing connections; new workers accept new traffic | Continues running |
| **`restart`** | `systemctl restart nginx` | Stops and restarts service controlled by manager | Yes, if new startup succeeds | May disrupt; depends on how service unit stops processes | Running with new master, or failed on startup |

The first three are built-in Nginx commands corresponding to OS signals:

| Command | Signal Master Receives | Meaning |
| --- | --- | --- |
| `nginx -s stop` | **TERM** | Fast shutdown |
| `nginx -s quit` | **QUIT** | Graceful shutdown |
| `nginx -s reload` | **HUP** | Reload config, launch new workers, gracefully shut down old workers |
| `nginx -s reopen` | **USR1** | Reopen log files, commonly used during log rotation |

**Nginx has no `nginx -s restart` command.** Restart is an operation of `systemd`, Docker, or another manager; if running Nginx manually, starting requires invoking the `nginx` binary, whereas `-s` sends signals to an already-running instance.

## 3. `stop` — Fast Shutdown

Direct control command:

~~~bash
sudo nginx -s stop
~~~

The master receives **TERM** and performs a fast shutdown. Existing connections are not guaranteed enough time to finish. A client downloading a large file may lose its connection, an API request waiting on a backend may not get a response back in time, and a WebSocket session may be closed.

~~~text
Client --- in-flight request ---> Nginx worker --- calls API ---> Backend
                                      |
                               nginx -s stop
                                      |
                             Fast process shutdown
                                      |
                        Client may lose response
~~~

`stop` is appropriate when the true goal is halting quickly, such as an emergency requiring immediate traffic termination. It is **not the default operation** after editing `server_name`, `location`, `upstream`, or TLS certificates, because normal config edits can be applied via `reload`.

`systemctl stop nginx` shares the final goal of stopping the service, yet **does not necessarily use exact `TERM` nor share identical fast-shutdown behavior**. A service unit may define custom `ExecStop`, `KillSignal`, or timeouts. Inspect the unit in use to know how it treats connections.

## 4. `quit` — Graceful Shutdown

Command:

~~~bash
sudo nginx -s quit
~~~

The master receives **QUIT** and begins graceful shutdown. Workers stop accepting new work per the shutdown flow, attempt to finish active requests/connections, and then exit. For short HTTP requests, this usually finishes much faster than a large file transfer or long-lived streaming session.

For example, during server maintenance, `quit` gives active visitors' responses a chance to complete before the process exits. However, **`quit` still stops Nginx from serving once shutdown completes**. If you want to apply a new config while continuing to serve traffic, use `reload`.

"Graceful shutdown" does not guarantee every connection lives forever:

- WebSockets, gRPC streaming, Server-Sent Events, or long polling can last a very long time.
- Service/container managers may enforce a stop timeout and force-kill the process.
- Nginx provides the **`worker_shutdown_timeout`** directive to cap graceful worker shutdown duration.

Example directive in the **main** context at the top level of configuration:

~~~nginx
# Main context, not inside http/server/location.
worker_shutdown_timeout 30s;
~~~

Once the timeout expires, Nginx attempts to close remaining open connections so workers exit. The **`30s`** value here is illustrative only; choosing a limit must consider request duration, client reconnect behavior, and protocol traits.

When using Nginx with `systemd` configured with an auto-restart policy, manually sending `nginx -s quit` may interact with the manager's restart policy. When intending the service to stay stopped, control it through the tool that owns the service lifecycle.

## 5. `reload` — Changing Configuration While Continuing to Serve

This is the most frequently used operation after editing Nginx files:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

**`nginx -t`** validates syntax and referenced resources within Nginx's checking scope. It does not apply changes to the running process. **`nginx -s reload`** sends **HUP** to the master requesting it load and apply the new configuration.

Upon receiving `HUP`, the master executes this cycle:

1. Re-reads the configuration.
2. Validates correctness and attempts to open required resources such as log files or listening sockets.
3. If the config can be applied, spawns new workers using the new configuration.
4. Tells old workers to stop accepting new connections, finish active work, and exit.
5. Continues coordinating the service using the existing master and new worker pool.

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant M as Master
    participant Wc as Old Workers
    participant Wm as New Workers
    O->>M: HUP (nginx -s reload)
    M->>M: Read, validate, and try applying config
    alt Applied successfully
        M->>Wm: Spawn with new config
        Wm-->>Wm: Accept new connections
        M->>Wc: Request graceful shutdown
        Wc-->>Wc: Finish active connections
        Wc-->>M: Exit
    else Cannot apply
        M-->>M: Keep old active config
        M-->>O: Log error for inspection
    end
~~~

Thanks to this mechanism, reload **generally minimizes disruption** for ordinary HTTP requests. Briefly, the machine may host both old and new workers. For long-lived connections like WebSocket or gRPC streaming, old workers may linger after reload; if `worker_shutdown_timeout` is set, those connections may be closed when it expires.

### What If the New Configuration Has an Error?

When the Nginx master fails to apply a new config, it normally **keeps the old config and old workers**, continuing to serve. That is a critical advantage over `restart`, which can halt the service before the new startup fails.

Example:

~~~text
Before reload: config A valid, site running
Edit file:     config B has syntax/config error
nginx -t:      FAILED
Do not reload and do not restart; fix B, test again
~~~

Even if `reload` is invoked, the `signal process started` line only reports that the signal was sent; **it does not guarantee the master applied the new configuration**. Check error logs and run real test requests after reloading.

### Changes Commonly Applied via `reload`

| Change | What to Verify After Reload |
| --- | --- |
| Adding virtual hosts, changing `server_name` or `location` | Access right `Host`, port, and path |
| Changing `proxy_pass`, `upstream`, or load-balancing algorithm | Which URI the backend receives, whether 502/504 occurs |
| Renewing certificates or updating TLS/HTTPS config | Certificate matches domain, trust chain, and handshake |
| Changing timeouts, rate limits, or access permissions | Normal traffic and throttled/blocked requests behave as expected |
| Enabling/tuning proxy caching and compression | Headers, cache hit/miss, data privacy |
| Modifying logging and metrics | Logs go to right file with right fields, request IDs correlate |
| Editing WebSocket or gRPC proxy settings | Handshake/streaming and connection persistence |

Reloading Nginx **does not deploy new backend code** and does not restart apps, databases, or Redis. If an API returns HTTP 500 due to an application bug, reloading the proxy will not fix the root cause.

## 6. `restart` — Stopping and Starting the Service Again

On Linux using `systemd`:

~~~bash
sudo systemctl restart nginx
~~~

`systemd` orchestrates **stopping the service** per the unit config, then **starting it again**. On success, Nginx runs a fresh master and workers. Unlike `reload`, `restart` has a stop–start transition window that may cause client disruptions or reconnects.

Actual impact depends on the service unit, shutdown handling, startup duration, and architecture: some units stop gracefully; some environments sit behind a load balancer with multiple replicas. Thus you cannot state every restart drops every connection immediately, yet **never assume restart is a non-disruptive operation**.

A particular risk is a failed restart:

~~~text
Nginx running with config A
    |
    +-- Edit file into untested config B
    |
    +-- systemctl restart nginx
             |
             +-- Old service stops
             |
             +-- Startup with B fails
             |
             +-- Site may become unavailable
~~~

Therefore, **always run `nginx -t` before restarting** and choose `restart` only when reinitializing the service lifecycle is needed, such as certain binary changes, startup flag updates, environment changes, or defined operational procedures. Some Nginx binary upgrade workflows have dedicated handoff procedures, so not every upgrade strictly requires a full restart.

When the service is not running, use **`systemctl start nginx`** to start it. **`nginx -s reload`** is inappropriate because no master is running to receive `HUP`.

## 7. Different Control Tools

### 7.1. On Linux with `systemd`

~~~bash
# Read config without affecting active connections.
sudo nginx -t

# Reload config when the service supports reload.
sudo systemctl reload nginx

# Control full service lifecycle.
sudo systemctl stop nginx
sudo systemctl start nginx
sudo systemctl restart nginx

# Check status and logs.
systemctl is-active nginx
sudo systemctl status nginx
sudo journalctl -u nginx -n 80 --no-pager
~~~

**`systemctl reload nginx`** works only if the service unit supports reload. Many packages configure `ExecReload` to send `HUP` to Nginx, though exact behavior is defined by the unit. You can inspect:

~~~bash
systemctl cat nginx
systemctl show nginx -p ExecReload -p ExecStop -p KillSignal
~~~

When `systemd` manages the service, generally use `systemctl` to move the service to its desired target state. Avoid mixing direct signal commands with service manager start/stop commands without understanding the unit configuration.

### 7.2. When Nginx Is Run Directly

~~~bash
sudo nginx
sudo nginx -s reload
sudo nginx -s quit
sudo nginx -s stop
~~~

The **`-s`** commands locate the target master via its PID file and matching configuration. If the instance was started with a non-default config file, you may need to pass **`-c /path/to/nginx.conf`** consistently when testing/controlling it. A "PID not found" error does not necessarily mean Nginx crashed; it can simply mean the wrong config was passed or the instance is stopped.

### 7.3. When Running Nginx in a Container

~~~bash
# "web-nginx" is an example name only.
docker exec web-nginx nginx -t
docker exec web-nginx nginx -s reload

# This replaces the lifecycle of the entire container.
docker restart web-nginx
~~~

Containers may not have `systemd`; **`docker stop/restart`** controls the container process using signals and grace periods defined by the image/runtime. Do not assume `docker stop` equals `nginx -s stop` or `nginx -s quit`. With Kubernetes, `rollout restart` replaces pods per the deployment strategy; that also differs from sending `HUP` to Nginx running inside an existing pod.

Reload only reads config files actually visible to the process; if config lives inside an immutable image or an un-updated volume, reload will not fetch new versions from an external management system.

## 8. Proper Configuration Modification Workflow

Suppose you change a `location /api/` block to forward requests to a new upstream group. The typical operational workflow is:

~~~mermaid
flowchart TD
    A["Edit config file"] --> T["nginx -t"]
    T --> Q{"Valid?"}
    Q -->|"No"| E["Read error, fix config"]
    E --> T
    Q -->|"Yes"| R["Reload right master/service"]
    R --> L["Check logs and status"]
    L --> H{"New requests work properly?"}
    H -->|"Yes"| OK["Done"]
    H -->|"No"| F["Analyze and restore stable config"]
~~~

### Step 1 — Identify the Instance's Config File

On many packaged installations, the main file is **`/etc/nginx/nginx.conf`** and includes sub-configs; exact paths depend on installation. Run:

~~~bash
sudo nginx -t

# Use only when needing to inspect the full config and included files.
# Output may contain sensitive info; avoid sharing publicly.
sudo nginx -T
~~~

Do not look at a random file on disk and assume it is what the master uses.

### Step 2 — Edit and Validate Config

Example snippet inside a server block:

~~~nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_connect_timeout 3s;
    proxy_read_timeout 30s;
}
~~~

After editing, run **`nginx -t`**. If it fails, read the reported file, line, and cause, fix it, and test again. Never use `restart` to test an unvalidated config.

Passing syntax validation **does not prove the backend is reachable**, DNS points correctly, certificates match the domain, or API routes return expected results; that belongs to post-deploy verification.

### Step 3 — Reload and Verify Real Results

~~~bash
sudo systemctl reload nginx
systemctl is-active nginx
sudo tail -n 80 /var/log/nginx/error.log
sudo journalctl -u nginx -n 80 --no-pager

# Domain and endpoint are illustrative only.
curl -i https://shop.example.test/api/health
~~~

If not using `systemd`, replace the reload command with **`sudo nginx -s reload`** targeting the right instance. Do not run both back-to-back since both send `HUP` to the same master.

Inspect **`Host`**, status code, HTTP response, error logs, and backend logs. When changing `proxy_pass`, verify which exact path the backend receives. When updating TLS, verify the new certificate matches the domain; never mask TLS errors by disabling client certificate verification.

### Step 4 — When Results Are Wrong

If the master fails to load the new config, logs pinpoint the error and the old config may still be active. If the new config loaded yet routes wrongly, restore **the known-working configuration contents**, run `nginx -t`, and reload again.

If the backend is failing SQL queries, connection pools, or not listening on the upstream port, fix the root cause in the backend/network; reloading Nginx only reloads proxy config, not backend business services.

## 9. Considerations for Long-Lived Connections and "Zero Disruption"

For short HTTP requests, `reload` usually has minimal impact because old workers finish quickly while new workers take new requests. For **WebSocket, gRPC streaming, or SSE**, connections can stay open for minutes or hours:

| Operation | Likely Impact on Long-Lived Connections |
| --- | --- |
| `stop` | Can terminate immediately on fast shutdown |
| `quit` | Workers wait for graceful exit, but manager/timeout may force close |
| `reload` | Old workers keep existing connections, but may close them once `worker_shutdown_timeout` expires |
| `restart` | Process/service resets lifecycle; clients need a reconnect strategy |

For chat apps, real-time events, or large uploads, design **reconnect**, **safe retries**, application state persistence, and deployment-layer draining. Nginx cannot guarantee business correctness after a dropped connection: e.g., payment POSTs or event emissions require idempotency or deduplication on the backend.

Reload also cannot promise absolute "zero downtime" when opening new ports, encountering socket conflicts, running low on resources, hitting permission errors, or when external supervisors intervene. Monitor traffic and logs during worker transitions.

## 10. Troubleshooting Common Errors

| Symptom | Where to Look |
| --- | --- |
| `nginx -t` reports error | Check syntax, includes, cert files, read permissions, reported file/line |
| `nginx -s reload` cannot find PID | Is Nginx running; do PID file and config path match the right instance |
| Reload says signal sent, yet config unchanged | Check error log, file actually read by master, HTTP output, and client/CDN caches |
| Nginx fails to start after restart | Check `systemctl status`, `journalctl`, port bind errors, permissions/files, and new config |
| Old workers still present after reload | Active connections may remain; inspect `worker_shutdown_timeout` |
| WebSockets drop on restart | Check shutdown policy and client reconnect behavior |
| 502 persists after reload | Check upstream connection error log, backend/port health, app logs |
| Cannot use `systemctl reload` | Check `ExecReload` in service unit, pick the right control tool |
| `quit` takes unusually long | Check streaming connections, slow clients, service/container timeouts |
| Changed `listen` then reload fails | Check port conflicts, socket privileges, and resource limits |

A rule to remember: **`nginx -t` checks config readability/syntax, whereas `curl` and logs verify real runtime behavior.** These two checks cannot substitute for one another.

## 11. Choosing the Right Operation by Scenario

| Scenario | Reasonable Choice |
| --- | --- |
| Adding virtual host or editing `location`/`proxy_pass` | **`nginx -t`**, then **`reload`** |
| Changing upstream pool or rate limits/timeouts | **`nginx -t`**, then **`reload`** |
| Loading renewed TLS certificate from file | Verify files, **`nginx -t`**, then **`reload`** |
| Editing cache or `log_format` | **`nginx -t`**, then **`reload`** |
| Shutting down for maintenance, letting active requests finish | **`quit`** or service manager graceful stop |
| Halting processes urgently | **`stop`** |
| Spawning a new master lifecycle per admin workflow | **`restart`** via service manager |
| Service is stopped, need to start Nginx | **`start`**, not reload |
| Only reopening log files after rotation | **`nginx -s reopen`**, no restart needed |
| Backend just deployed new code, proxy config unchanged | Usually **no Nginx reload needed** |
| `nginx -t` failed | **Fix config and re-test**, do not reload/restart yet |

Two questions to decide: **Do you want Nginx to keep serving traffic or intentionally stop serving?** And **what changed—the proxy config file, the Nginx process, or the backend application?**

## 12. Hands-On Practice in a Test Environment

The following exercises are for a lab environment where you have permission to edit configs and control Nginx. Never run `stop`/`quit`/`restart` arbitrarily on a server serving real users.

### Exercise A — Observe the Reload Effect

In your lab environment's server block, add a route serving static text only:

~~~nginx
location = /_lab/nginx {
    default_type text/plain;
    return 200 "nginx-lab-v1\n";
}
~~~

Validate, reload, and call the route:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
curl -i http://127.0.0.1/_lab/nginx
~~~

Change **`nginx-lab-v1`** to **`nginx-lab-v2`** in the config, run `nginx -t` and reload, then call `curl` again. The illustrative address assumes the lab server block accepts HTTP on `127.0.0.1:80`; if using another domain, port, or HTTPS, adjust the URL and `Host`. Expected result: new content appears without restarting the service.

### Exercise B — Recognize the Risk of Broken Configs

In the test environment, intentionally place a syntax error in the edited file and run:

~~~bash
sudo nginx -t
~~~

Observe the file/line error message. Restore valid content, re-run `nginx -t`, and reload. The goal is understanding why **test first, then reload** is safer than blindly restarting with an untested config.

### Exercise C — Observe PIDs Across Reload

~~~bash
ps -eo pid,ppid,stat,cmd | grep '[n]ginx'
sudo nginx -t
sudo nginx -s reload
ps -eo pid,ppid,stat,cmd | grep '[n]ginx'
~~~

Normally **the master PID stays the same**, while worker PIDs change. If old workers exit rapidly, you may not catch both generations simultaneously; that is normal. With long-lived connections, old workers may remain for a while.

### Exercise D — Assess WebSocket Impact

Suppose a browser is chatting over a WebSocket connection through Nginx to a backend; predict:

1. If calling **`nginx -s stop`**, is the current connection guaranteed to finish?
2. If calling **`nginx -s quit`**, why might workers wait a long time?
3. If calling **`nginx -s reload`**, is the current connection served by old workers or new workers?
4. If calling **`systemctl restart nginx`**, what mechanism should the client implement?

Hints: `stop` can sever connections; `quit` tries graceful exit yet is constrained by active connections and timeouts; `reload` shifts new traffic to new workers while old workers handle existing ones; `restart` resets service lifecycle so clients need reconnect logic and the backend needs safe state/recovery handling.

## 13. Knowledge Self-Check

1. Why should a routine `location` edit use `reload` instead of `restart`?
2. Which operations correspond to the `TERM`, `QUIT`, and `HUP` signals?
3. When a reload succeeds, how do the master and old/new workers change?
4. If the new config cannot be applied, what does Nginx normally do with the old config?
5. Why is the line `signal process started` insufficient to prove the new config works?
6. Is `nginx -s restart` a valid command? Which command restarts on `systemd`?
7. Is `systemctl stop nginx` guaranteed to be identical to `nginx -s stop`? Where do you check?
8. Why can WebSockets still close after a reload even though reload is called graceful?
9. When updating TLS certificates, what must be checked beyond `nginx -t` passing?
10. Why shouldn't you restart Nginx just to fix HTTP 500 errors caused by backend database queries?

In Nginx operations, **`stop` = fast shutdown; `quit` = graceful shutdown; `reload` = load new config and transition workers while maintaining service; `restart` = stop and start via the process manager**. Clearly distinguishing effects on the master, workers, open connections, and effective config keeps web servers and reverse proxies stable when adjusting upstreams, TLS, caching, access control, and rate limiting.
