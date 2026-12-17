# Removing an Upstream from Traffic Before Maintenance

## 1. Context: Maintaining a Backend Without Service Disruption

In the **Availability and Retries** chapter of the **NETWORK_PROXY_NGINX** module, Nginx serves as a web server and reverse proxy in front of backends. Operators combine virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting so services stay available during configuration changes or application updates.

Suppose a service has three instances:

```text
                         +-------------------+
Client --> Nginx proxy --+--> api-a :9001     |
                         +--> api-b :9002     |  All serving /api/
                         +--> api-c :9003     |
                         +-------------------+

Goal: maintain api-b while users can still reach the API.
```

Stopping the `api-b` process abruptly can drop in-flight requests running on it; subsequent requests may try connecting to a closed port before being retried. The proper procedure is not "kill the backend and hope Nginx avoids it," but **stop routing new traffic, wait for running work to finish, and only then perform maintenance**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **removing a peer from load-balancing rotation**, **connection draining**, and **stopping the process**.
2. Use the `down` parameter on a `server` inside an HTTP `upstream` group and reload Nginx safely.
3. Verify via `$upstream_addr`, logs, real requests, and connection counts that the peer is no longer chosen for new traffic.
4. Handle WebSockets, gRPC, streams, large downloads, or long-running requests.
5. Build a rolling maintenance procedure across multiple backends, preserving load capacity and clear rollback points.
6. Understand the limits of `max_fails`/`fail_timeout`, `proxy_next_upstream`, and dynamic peer-management features.

> **Scope:** This lesson focuses on Nginx HTTP proxying using `proxy_pass` and an `upstream` group with multiple peers. Service names, IPs, ports, and paths below are illustrative. Never run lab backend-stop commands directly on production environments.

## 2. Terminology: Upstream Group, Peer, Drain, and Shutdown

In Nginx, an `upstream` block defines a pool of target servers. Each `server` line inside the group typically represents one **peer** the load balancer can select.

```nginx
upstream api_pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
    server 10.0.0.13:9000;
}
```

Here, `api_pool` is the **upstream group**; `10.0.0.12:9000` is an **upstream server/peer**. In practice, "removing an upstream" usually means **removing one peer from the group**, not deleting the entire `upstream` definition.

| Concept | Meaning | What is not guaranteed |
| --- | --- | --- |
| **Remove from rotation / out of service** | Do not select that peer for new requests once routing changes take effect | Existing requests/connections have finished |
| **Drain** | Stop accepting new traffic and wait for existing requests/connections to complete per policy | Every connection will finish within a bounded time |
| **Graceful shutdown** | Application stops accepting new work and finishes in-progress work before exiting | Proxies have already stopped sending new requests to the app |
| **Hard stop / kill** | Immediately terminate the process or machine | In-flight requests complete |
| **Failover / retry** | Try another backend on error when conditions allow | All errors or duplicate writes are avoided |

**Standard safe order:**

```mermaid
flowchart LR
    A["Check healthy peer count and remaining capacity"] --> B["Stop selecting peer for maintenance"]
    B --> C["Wait for config/routing convergence"]
    C --> D["Monitor active requests and connections"]
    D --> E["Perform maintenance or restart app"]
    E --> F["Verify peer readiness"]
    F --> G["Return peer to load-balancing rotation"]
    G --> H["Monitor and conclude"]
```

From Nginx's viewpoint, **stopping selection of a peer for new requests** and **waiting for existing connections to finish** are two separate actions. Do not mistake reloading config for a guaranteed "drain all connections" button.

## 3. Basic Method in Nginx Open Source: The down Parameter

### 3.1. Syntax

The `down` parameter is placed on the `server` directive of an HTTP `upstream` group:

```nginx
upstream api_pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000 down;
    server 10.0.0.13:9000;
}
```

Meaning: once Nginx applies the new config, `10.0.0.12:9000` is treated as unavailable for **load-balancing peer selection**. New requests will be chosen from the remaining eligible peers according to algorithm and live state.

Key points to remember:

- `down` is a **parameter on `server` inside `upstream`**, not a standalone directive inside `location`.
- It is an **intentional administrative config state**, requiring no communication error first.
- It **does not stop the backend process itself**. The app on `10.0.0.12` can keep running, while Nginx stops picking it for new requests under the updated group.
- With file-based config, restoring the peer requires **removing `down` and reloading configuration**.
- `down` does not turn Nginx into a system that rescues requests already dispatched to that peer before the change.
- A peer may still receive traffic from **other proxies, bypass paths, or older streams**; stopping selection in one `upstream` does not guarantee zero traffic reaches the backend.

### 3.2. Wrong Context Example

Do not write:

```nginx
# WRONG: "down" is not a standalone directive inside location.
location /api/ {
    down;
    proxy_pass http://api_pool;
}
```

And do not randomly change `proxy_pass` to a single backend URL just to "avoid" a peer, because that can bypass load balancing, URI mapping differences, timeouts, or headers designed around the `upstream` group.

### 3.3. When Only One Peer Exists

If:

```nginx
upstream api_pool {
    server 10.0.0.12:9000 down;
}
```

then the group has no ready peer left to serve requests. There is no healthy backend to fail over to; clients may receive errors like `502 Bad Gateway` or `503 Service Unavailable` depending on Nginx behavior and config.

Therefore, **before removing a peer**, confirm remaining peers are healthy and have enough capacity. Never attempt zero-downtime maintenance on a **single-instance** system without prior capacity/failover architecture.

## 4. How Does Removing a Peer with down Differ from Passive Health Checks?

In this same chapter, `max_fails` and `fail_timeout` serve **passive failure detection**. They and `down` solve different problems:

| Mechanism | Who triggers / decides? | Duration of effect |
| --- | --- | --- |
| `server ... down` | Operator or deployment system actively specifies | Until config is updated/reapplied or management API updates it |
| `max_fails=N fail_timeout=Ts` | Nginx counts unsuccessful upstream communication attempts | Temporarily excluded on threshold; eligible for retry once expired |
| `proxy_next_upstream` | Nginx decides whether to try another peer within **the current request** | Governed by error type, method, attempt caps, and response state |
| Active health check (where available) | Periodic probes or orchestrator | Governed by probe status and matching policy |

Do not use these instead of planned maintenance:

```nginx
# NOT a maintenance drain mechanism:
server 10.0.0.12:9000 max_fails=1 fail_timeout=30s;
```

While a backend is still healthy, it is not excluded merely because passive health parameters are present. To make Nginx stop selecting a peer before maintenance, **change upstream selection** with `down` or an appropriate operational mechanism.

**Retries are not draining either.** If you stop the backend first and rely on `proxy_next_upstream`, the initial requests can hit timeouts; retries raise latency, cannot work once partial response data has been sent, and risk duplicating side-effecting requests.

## 5. Why Reloading Does Not Mean All Old Connections Have Exited

Nginx normally runs a master process and multiple workers. During a config reload:

1. Master reads and validates the new configuration.
2. If valid, it spawns new workers with the new configuration.
3. It instructs old workers to stop accepting new connections and finish in-progress work via graceful shutdown.
4. Old workers exit when done or according to configured shutdown time limits.

```text
Before reload:
  Old worker --in-flight request A--> api-b
  Old worker --upcoming request B---> api-b or api-a/c

After reload:
  New worker --new requests---------> api-a or api-c
  Old worker --in-flight request A--> api-b (until finished/closed)
```

Consequences:

- `nginx -s reload` reporting the reload signal was sent **is not proof that connections to the peer under maintenance have ended**.
- In-flight requests, WebSockets, gRPC streams, Server-Sent Events, or large downloads can keep old connections open for a long time.
- If Nginx sets `worker_shutdown_timeout`, remaining connections on old workers may be closed once the limit expires; this is a **worker graceful-shutdown deadline**, not a session-migration mechanism to another backend.
- Other proxies/LBs may still select that peer even though the Nginx instance you reloaded removed it.

**Never stop the application immediately upon seeing reload exit with code 0.** Monitor both incoming traffic and active connections.

### 5.1. Should You Set worker_shutdown_timeout?

`worker_shutdown_timeout` caps worker graceful shutdown duration on reload/shutdown, preventing old workers from lingering indefinitely. However, if set shorter than WebSocket sessions or long-running jobs, Nginx closes connections when the deadline hits.

Illustrative example:

```nginx
# Lives in the main context, not location.
worker_shutdown_timeout 10m;
```

No single value fits every system. Decide whether dropping sessions after a timeout is acceptable, how clients reconnect, and how applications checkpoint or retransmit data. If **zero-drop for infinitely long connections** is required, a reload with a forced timeout cannot guarantee that on its own.

## 6. Rolling Maintenance Procedure for One Peer: Before, During, and After

A playbook should define **evidence gates for each step** rather than merely listing commands.

### Step 1. Identify Traffic Paths and Removal Scope

Before making changes:

- Confirm **which exact backend instance** is targeted: name, IP/port, release, role, zone/region.
- Identify **every Nginx instance / gateway / ingress / load balancer** able to send requests to that peer. With multiple proxies, remove the peer across **all relevant routers**, or use centralized orchestration.
- Verify remaining peers have **enough count and capacity** to carry the load. For instance, three peers already running at ~80% utilization may collapse when one is removed.
- Check app health, 5xx errors, p95/p99 latency, active requests/connections, cache misses, and concurrency limits.

Do not rely solely on "the backend answers `/health`"; distinguish **readiness for new requests** from **process liveness**.

### Step 2. Record and Back Up Current Configuration

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl status nginx --no-pager
```

`nginx -T` prints configuration **on disk** along with `include` files, not a full snapshot of runtime state. If someone edited files without reloading, disk config may differ from what workers currently run. Save the **deployed and verified release/commit** as known-good with a rollback plan.

Do not print or publish configs containing secret paths, keys, or sensitive details.

### Step 3. Mark the Peer for Maintenance as down

Before:

```nginx
upstream api_pool {
    zone api_pool 64k;

    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
    server 10.0.0.13:9000;
}
```

After:

```nginx
upstream api_pool {
    zone api_pool 64k;

    server 10.0.0.11:9000;
    server 10.0.0.12:9000 down;   # maintaining api-b
    server 10.0.0.13:9000;
}
```

`zone` is a shared memory zone for an upstream group inside one Nginx instance, sharing group runtime state/config across workers when supported. It **does not** automatically sync `down` across separate Nginx hosts. Nor does having `zone` turn file-based `down` into a runtime drain button.

When using Git/Ansible/Helm/Ingress Controller, edit the **managed declarative source** rather than generated files that could be overwritten.

### Step 4. Validate Syntax and Perform a Controlled Reload

```bash
sudo nginx -t
sudo nginx -s reload
```

Or use `sudo systemctl reload nginx` per your service manager workflow. Use **one consistent procedure** and never reload if `nginx -t` fails.

After reload:

```bash
sudo systemctl status nginx --no-pager
sudo journalctl -u nginx -n 100 --no-pager
sudo tail -n 100 /var/log/nginx/error.log
```

Gate to proceed: Nginx keeps serving requests, no config-load errors occurred, and remaining peers respond normally.

### Step 5. Verify No New Traffic Hits the Removed Peer

To see which peer received requests, log `$upstream_addr` and `$upstream_status`:

```nginx
# Place inside http { ... }:
log_format upstream_maintenance
    '$time_iso8601 request_id=$request_id '
    '"$request" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time';

# Inside server { ... }:
access_log /var/log/nginx/upstream-maintenance.log upstream_maintenance;
```

Send test requests through **the exact production virtual host and path**:

```bash
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/health

sudo tail -n 100 /var/log/nginx/upstream-maintenance.log
```

For new requests handled by the post-reload config, `$upstream_addr` **should no longer include the IP of the peer marked `down`**. If `10.0.0.12:9000` still appears, inspect timestamps, old workers, pre-reload requests, other locations, other Nginx instances, or bypass routes.

Do not look solely at HTTP 200: a request could have tried a failing peer and retried onto a healthy one while the client saw 200; `$upstream_addr` reveals actual attempts.

### Step 6. Wait for Active Requests and Connections to Finish

Once you confirm zero **new** requests reach the peer:

- Use app/backend metrics: in-flight requests, active connections, running worker jobs, queues, DB transactions.
- Check TCP connections to the backend port, distinguishing **idle** connections from in-flight requests; never guess from socket counts alone.
- For WebSocket, gRPC streaming, or SSE, send a controlled close/reconnect signal so clients reconnect to healthy peers.
- For background queue workers, stop **accepting new jobs** inside the worker/backend itself; marking an HTTP upstream `down` does not stop queue consumers.

Example Linux socket inspection if `ss` is available:

```bash
# Illustrative filter syntax; specify the exact host/port of the peer.
ss -tn '( dst 10.0.0.12 and dport = :9000 )'
```

`ss` output on **one machine** reflects only connections seen by that machine. With multiple proxies, check metrics on the backend and across all traffic sources.

**There is no "wait 30 seconds" rule that fits every workload.** Define concrete criteria like "in-flight requests = 0 over a stable window" and "no critical open sessions remaining," paired with an approved max timeout and handling policy for stragglers.

### Step 7. Perform Maintenance

Once drain gates are met, operators can:

- Stop the application cleanly using the service manager/orchestrator.
- Deploy a new version, update configuration, run compatible migrations, or patch the OS.
- Verify data, dependencies, internal TLS, DB/cache connections, and startup logs.

This lesson does not mandate `kill -9` or forced restarts. **Hard stops** should be used only when risk to active requests/sessions has been explicitly accepted.

### Step 8. Verify Readiness and Return the Peer to Service

Before removing `down`:

1. Confirm the process is running and required ports are open.
2. Call readiness/health endpoints **directly on that peer** over a controlled internal path, avoiding getting a response from another peer.
3. Verify business-meaningful APIs, dependencies, schema compatibility, and startup logs for errors.
4. If the freshly started backend has cold caches/JIT or warm-up needs, assess capacity before sending full traffic.

Then **remove `down`** from the peer and reload:

```nginx
upstream api_pool {
    zone api_pool 64k;

    server 10.0.0.11:9000;
    server 10.0.0.12:9000;         # back in service
    server 10.0.0.13:9000;
}
```

```bash
sudo nginx -t
sudo nginx -s reload
```

Test again through Nginx; verify `$upstream_addr` shows the peer back in rotation, and watch error rates, latency, and load across all backends. With round robin, seeing each peer across several requests is a useful signal; do not assume a short sequence follows a rigid order under real load.

### Step 9. Record Outcomes

Log release/config revisions, removal/restoration timestamps, in-flight count at shutdown, duration, errors/retries, smoke-test results, and any incidents. Proceed to the next peer only after the restored peer is stable and the pool retains sufficient capacity.

## 7. Is Changing weight or Relying on Retries Enough?

### 7.1. Lowering weight Is Not Draining

`weight` adjusts relative preference when distributing requests under supported algorithms. Lowering it from 5 to 1:

```nginx
upstream api_pool {
    server 10.0.0.11:9000 weight=5;
    server 10.0.0.12:9000 weight=1;
    server 10.0.0.13:9000 weight=5;
}
```

means peer `api-b` **can still be selected** for new requests. Reducing weight can shed load before maintenance, yet **does not replace `down`** when you must halt new requests completely.

Never use `weight=0` as a generic trick to disable a peer: depending on version/module, that value is invalid or unsupported as an administrative control. In Nginx HTTP upstreams, use `down` or supported orchestration APIs.

### 7.2. What Is Wrong with Stopping the Backend and Letting Passive Health Detect It?

If you stop `api-b` while it remains in rotation:

- Initial requests still try the dead backend and hit errors or timeouts.
- Failing over to another peer works only under qualifying conditions; side-effecting requests may not retry safely.
- When remaining peers are loaded, retries can trigger a **retry storm**.
- Clients may have already received response headers/body; Nginx cannot seamlessly fail over the rest via standard HTTP retries.

`max_fails`/`fail_timeout` are mechanisms reacting to **failures that already occurred**, not planned peer removal procedures.

### 7.3. What If You Need Changes Completely Without Reloading?

In Nginx Open Source using static file-based upstreams, `down` requires editing configuration and reloading. Some distributions, third-party modules, or orchestration platforms provide **dynamic peer management**; NGINX Plus provides a runtime API and dedicated drain mechanism in supported setups.

Do not assume `drain` is a universal static parameter you can paste into any Nginx Open Source config. In dynamic management systems, drain state can mean "do not pick for new non-sticky requests, while continuing to serve bound/sticky requests," which differs from `down`. Always verify against the exact version, modules, license, and documentation of your platform.

## 8. Multi-Proxy Architecture: Remove a Peer Everywhere

In practice, a backend rarely has only one path reaching it:

```mermaid
flowchart TD
    C["Clients"] --> LB["L4/L7 Load Balancer"]
    LB --> N1["Nginx edge-1"]
    LB --> N2["Nginx edge-2"]
    N1 --> A["api-a"]
    N1 --> B["api-b (maintenance)"]
    N1 --> D["api-c"]
    N2 --> A
    N2 --> B
    N2 --> D
```

If you set `api-b down` only on edge-1, **edge-2 still routes requests to api-b**. Therefore, "drained" must be verified across the entire data plane or at a centralized coordinator.

A general strategy:

1. Announce the peer under maintenance and desired config revision.
2. Roll out the change to all relevant proxies/controllers in controlled order.
3. Verify every instance loaded the new revision; `nginx -t` succeeded everywhere.
4. Confirm new requests to the target peer drop to 0 from **all trusted sources**.
5. Wait for existing in-flight work/sessions to drain below acceptable bounds before maintenance.
6. After readiness recovers, re-admit the peer across all relevant routers.

When using Kubernetes Service/Ingress, a service mesh, or an external LB, the canonical approach may be changing **readiness/endpoint membership** or LB weights/drain states rather than hand-editing Nginx configs generated by a controller—manual edits can be overwritten immediately.

### 8.1. Sessions and Sticky Routing Issues

Systems using sticky sessions, `ip_hash`, `hash`, or cookie affinity bind clients to specific peers. Removing a peer forces affected clients onto other peers, exposing issues if sessions exist solely in the old instance's RAM.

With `ip_hash`, Nginx's `down` parameter preserves the peer's slot in the hash table rather than deleting the line, minimizing unnecessary key remapping. Even so, **that does not mean clients keep local sessions**, since the removed peer obviously cannot serve new requests.

For near-zero-disruption maintenance, prefer shared session stores, stateless tokens, or application session recovery. Never use affinity as an excuse to keep sending new requests to a machine undergoing maintenance.

## 9. Long-Lived Connections: WebSocket, gRPC, SSE, and Downloads

### 9.1. WebSocket

After HTTP Upgrade, WebSocket is a long-lived connection. Setting a peer `down` for new workers **does not automatically migrate upgraded sessions to another peer**. To maintain `api-b`:

- Stop admitting new WebSocket sessions to `api-b`.
- Let the application emit a graceful close/reconnect hint when supported by contract.
- Have clients reconnect with backoff/jitter, restoring state or re-subscribing.
- Enforce a drain deadline and close lingering connections deliberately.

### 9.2. gRPC and Streaming

gRPC supports unary calls, server streaming, client streaming, and bidirectional streaming. For long streams, switching peers mid-stream via HTTP proxy retries is normally unfeasible. Distinguish the `grpc_pass` module and gRPC/client retry policies; never apply HTTP `proxy_next_upstream` blindly everywhere.

During maintenance, clients/apps must close streams safely, resume from valid offsets/sequences, or issue idempotent retries after disconnect.

### 9.3. Large File Downloads

If clients are downloading multi-GiB files from `api-b`, a hard stop cuts transfers short. `Range` and `If-Range` help clients **resume the exact file version** when supported, though they do not replace waiting for active transfers to finish. If files differ across backends, routing a range resume to another peer can corrupt the final checksum.

### 9.4. Long Requests and Background Jobs

An HTTP POST report can spawn work lasting minutes. Even if the client receives 202 early, the backend may keep processing queued jobs. `down` controls peer selection solely at the Nginx HTTP layer; it does not halt schedulers or message consumers on the node under maintenance.

Implement an application **quiesce procedure**: stop pulling new jobs, finish running jobs or checkpoint cleanly, and only then stop the process.

## 10. Self-Contained Lab: Two Backends and One Nginx Proxy

The goal is observing the difference **before** and **after** setting `down`. Everything binds to `127.0.0.1` on lab ports to avoid affecting external networks.

### 10.1. Prepare Two HTTP Backends

In two Linux terminals with Python 3:

```bash
mkdir -p /tmp/nginx-maint-a /tmp/nginx-maint-b
printf 'backend-a\n' > /tmp/nginx-maint-a/index.html
printf 'backend-b\n' > /tmp/nginx-maint-b/index.html
```

Terminal A:

```bash
cd /tmp/nginx-maint-a
python3 -m http.server 19101 --bind 127.0.0.1
```

Terminal B:

```bash
cd /tmp/nginx-maint-b
python3 -m http.server 19102 --bind 127.0.0.1
```

Verify:

```bash
curl -sS http://127.0.0.1:19101/
curl -sS http://127.0.0.1:19102/
```

Expected output: `backend-a` and `backend-b` respectively.

### 10.2. Create a Dedicated Lab Nginx Config

Save the following to `/tmp/nginx-maint-lab.conf` in a **test environment**:

```nginx
worker_processes 2;
pid /tmp/nginx-maint-lab.pid;
error_log /tmp/nginx-maint-lab-error.log notice;

events {
    worker_connections 512;
}

http {
    log_format maint_demo
        '"$request" status=$status '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status"';

    access_log /tmp/nginx-maint-lab-access.log maint_demo;

    upstream lab_pool {
        zone lab_pool 64k;
        server 127.0.0.1:19101;
        server 127.0.0.1:19102;
    }

    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location / {
            proxy_pass http://lab_pool;
            proxy_connect_timeout 1s;
            proxy_read_timeout 5s;
            proxy_next_upstream error timeout;
            proxy_next_upstream_tries 2;
        }
    }
}
```

This is a standalone `main`-level lab file—**do not paste entire `events`/`http` blocks into an `nginx.conf` that already defines them**. Separate PID and log files reduce collisions with system Nginx, though you must still verify ports 18080/19101/19102 are free.

Validate and start **specifically the lab instance**:

```bash
sudo nginx -t -c /tmp/nginx-maint-lab.conf
sudo nginx -c /tmp/nginx-maint-lab.conf
```

### 10.3. Baseline Before Removing Peer

```bash
for i in 1 2 3 4 5 6; do
  curl -sS http://127.0.0.1:18080/
done

tail -n 30 /tmp/nginx-maint-lab-access.log
```

With both backends healthy under default round robin, you will typically see both `backend-a` and `backend-b` across calls. Do not rely on a rigid line-by-line order, because connections, workers, and retries can vary observed ordering.

### 10.4. Mark Backend B as down

In `/tmp/nginx-maint-lab.conf`, edit only the second line of `lab_pool`:

```nginx
upstream lab_pool {
    zone lab_pool 64k;
    server 127.0.0.1:19101;
    server 127.0.0.1:19102 down;
}
```

Validate and reload the exact lab instance:

```bash
sudo nginx -t -c /tmp/nginx-maint-lab.conf
sudo nginx -s reload -c /tmp/nginx-maint-lab.conf
```

Test again:

```bash
for i in 1 2 3 4 5 6 7 8; do
  curl -sS http://127.0.0.1:18080/
done

tail -n 50 /tmp/nginx-maint-lab-access.log
```

Expected result: once the new config takes effect for new requests, responses come from `backend-a` and `19102` is no longer picked. Use `upstream_addr` and timestamps to distinguish older requests from right around the reload.

**Key insight:** Python HTTP server B is still running. You can still call it directly:

```bash
curl -sS http://127.0.0.1:19102/
```

and receive `backend-b`. This proves `down` controls **Nginx's upstream selector**, without stopping the backend or blocking direct access.

### 10.5. Simulate Maintenance and Restore the Peer

Once you confirm Nginx sends no new requests to B, stop **lab terminal B** with `Ctrl+C`. Backend A continues serving requests through the proxy.

Restart backend B and verify directly with `curl http://127.0.0.1:19102/`. Only once B is stable, remove `down` from `server 127.0.0.1:19102;`, run `nginx -t -c ...`, and then `nginx -s reload -c ...`. Send multiple requests through port 18080 and verify B receives traffic again.

Stop the dedicated lab Nginx instance when done:

```bash
sudo nginx -s quit -c /tmp/nginx-maint-lab.conf
```

Do not run `systemctl restart nginx` on the production service to "clean up the lab": the lab file uses its own PID and should be managed with commands pointing to the lab config.

### 10.6. Limitations of the Lab

Python `http.server` only demonstrates balancing across two simple backends; it does not simulate heavy load, TLS, WebSockets, long-running requests, DB state, or complex graceful shutdowns. To test true draining, use an app exposing an **in-flight requests** metric and an intentionally slow endpoint, verifying Nginx stops new requests while in-flight ones finish per policy.

## 11. Rollback and Responding When Removing a Peer Causes Overload

Removing a peer cuts total capacity. If the remaining two peers cannot absorb the traffic, you may see rising timeouts, `502/503/504`, p95/p99 latency spikes, or CPU/memory saturation.

### 11.1. When Maintenance Has Not Started Yet

If backend B is still healthy and was only just marked `down`, quick rollback steps:

1. Restore the known-good configuration or remove `down` on that peer.
2. Run `nginx -t`; never reload if validation fails.
3. Reload per operational procedure.
4. Confirm new requests distribute across peers again and error rates drop.

Avoid "hot-patching" another peer or raising retries unboundedly to fight overload: that obscures root-cause analysis.

### 11.2. When the App Has Already Been Stopped for Maintenance

If peer B is shut down or unready, **never remove `down` just to throw more traffic at it**. Safe options include:

- Pause rolling maintenance of remaining peers.
- Scale capacity on other peers or add genuinely healthy standby capacity.
- Complete B's maintenance, verify readiness, and re-admit it to the pool.
- Apply controlled load shedding at the edge if needed, rather than sending requests to a dead backend.

### 11.3. When Nginx Fails to Apply the New Config

If `nginx -t` fails before reload, **do not send reload**; fix the file first. If the master rejects a reload due to a runtime error, it normally keeps running the old config; inspect error logs to verify instead of assuming the peer left rotation.

Verify **config on disk** matches **live serving state**. A reload command exiting cleanly does not prove every worker is running the new release.

## 12. Common Pitfalls and How to Diagnose Them

| Symptom | Causes to check | Action |
| --- | --- | --- |
| New requests still hit a peer marked `down` | Reloaded wrong instance, old workers, different config, or another proxy un-updated | Compare releases, `nginx -T`, timestamps, and per-instance logs |
| App gets 502/503 right after setting `down` | No healthy peer left or insufficient capacity | Verify ready peer count and capacity before removal |
| Client gets 200 yet maintenance backend keeps connections | Pre-reload requests/connections or bypass traffic | Check in-flight metrics, connection state, and traffic sources |
| `max_fails` never drains a healthy peer | Passive health needs real errors | Use active `down` operation |
| B gets no traffic after maintenance finishes | Forgot to remove `down`, unsynced release, readiness fail | Check config and test B directly before restoring |
| WebSockets drop on backend restart | Open sessions do not auto-migrate peers | Bounded drain, close notices, and client reconnect |
| POST duplicates after retry | Network error after request sent, unsafe retry | Idempotency keys, transactions, and retry policy |
| Only one Nginx edge still sends to B | Multiple instances not updated consistently | Audit every proxy/controller |
| Connections to B never drop to zero | Long polling/streaming, keepalive, background jobs, or other callers | Separate active vs. idle vs. background; use app metrics |
| `nginx -t` succeeds yet traffic routes wrongly | Syntactically valid config matching wrong location/route | Check `$upstream_addr` logs and test live requests |
| Lowered `weight` yet B still gets requests | Weight sets proportion, not down state | Use `down` for complete removal |
| IP removed yet direct traffic persists | Other systems call the backend bypassing Nginx | Inventory callers and close unwanted bypass paths |

### 12.1. Diagnostic Questions in Order

1. **Who is sending requests?** Which proxy, service mesh, internal client, health checker, or background job?
2. **Who is picking the backend?** Which `upstream` group, `location`, or route?
3. **Is the config active?** `nginx -t`, reload logs, release on every instance.
4. **When did the request start?** Before or after drain?
5. **What are the remaining connections?** In-flight requests, idle keepalives, WebSockets, or TCP connections from elsewhere?
6. **Is capacity sufficient?** Are errors from lacking peers or because B has not finished draining?
7. **Is rollback safe?** Has backend B passed readiness and is data state compatible?

Never enable logging of cookies, tokens, passwords, request bodies, or signed URLs just to prove draining. Upstream status logs and request IDs usually suffice to correlate with backend metrics.

## 13. Practice Exercises

### Exercise 1. Distinguishing down and Restart

Given:

```nginx
upstream api_pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000 down;
    server 10.0.0.13:9000;
}
```

**Question:** Is the process on `10.0.0.12` stopped? Could requests still be running on it?

**Answer:** `down` only stops the peer from being selected for new requests under the active config; it does not stop the process. Existing requests/connections or traffic from other proxies may still be active.

### Exercise 2. Why Lowering weight Is Not Enough

A team wants to drop `api-b` from `weight=5` to `weight=1` and then immediately shut it down. Explain the risk.

**Answer:** `weight=1` still lets `api-b` be selected; new requests can still start right before shutdown. Remove it completely, confirm new requests stopped, and wait for in-flight work to finish.

### Exercise 3. Reading Logs

After reload, the access log shows:

```text
"GET /api/orders HTTP/1.1" status=200 upstream_addr="10.0.0.11:9000"
"GET /api/orders HTTP/1.1" status=200 upstream_addr="10.0.0.13:9000"
```

**Question:** What do these two lines prove, and what do they **not yet** prove?

**Answer:** Those logged requests used peers A and C. Two lines **do not prove all new requests across every proxy** avoid B, nor do they prove B has zero remaining in-flight connections. Inspect many requests across all instances alongside backend metrics.

### Exercise 4. WebSocket Maintenance

Backend B holds 200 open WebSocket connections that do not close on their own after several minutes. The team already set `down` and reloaded.

**Task:** Outline a controlled plan.

**Suggested answer:** Stop new sessions, monitor connection counts, let the app send close/reconnect notices if supported, enforce a product-approved drain deadline, ensure clients reconnect with backoff/jitter to healthy peers, review `worker_shutdown_timeout`, and never assume Nginx migrates live sessions to another server.

### Exercise 5. Multi-Instance

Two Nginx proxies `edge-1` and `edge-2` both point to three backends. An operator marks `down` only on `edge-1`.

**Question:** Why does the backend undergoing maintenance still receive requests?

**Answer:** `edge-2` still holds config selecting that backend. Coordinate changes across all traffic sources or use centralized management, verifying via backend logs and metrics.

### Exercise 6. Rollback Scenario

After removing B, p99 latency spikes and A/C hit 95% CPU, while B has not yet been taken down for maintenance and remains healthy.

**Task:** Propose ordered actions.

**Suggested answer:** Halt further maintenance steps; inspect metrics/errors; if B is genuinely ready, restore B to the pool, run `nginx -t`, and reload; watch p99/5xx/CPU stabilize, then reschedule maintenance with extra capacity. If B were already stopped, do not re-admit B until readiness passes.

## 14. Pre-Maintenance Upstream Removal Checklist

- [ ] Accurately identified peer, upstream group, service, and every proxy capable of sending traffic.
- [ ] Remaining peers are healthy and have capacity for peak expected load during maintenance.
- [ ] Have a known-good config/release snapshot and rollback plan.
- [ ] Actively excluded the peer using `down` or a supported orchestration mechanism.
- [ ] `nginx -t` passed; reloaded the exact instance and checked error logs post-reload.
- [ ] Verified **new** requests no longer hit the target peer across all traffic sources.
- [ ] Tracked in-flight requests, active connections, queued jobs, and long-lived sessions needing draining.
- [ ] Defined drain deadlines and reconnect/failover plans for WebSocket, gRPC, SSE, and large downloads.
- [ ] Never used retries as a substitute for proactive backend removal; POSTs have idempotency protection.
- [ ] Only stopped/restarted the backend after draining finished; avoided hard kills while critical transactions remained.
- [ ] Backend passes readiness and direct health checks before returning to the pool.
- [ ] Removed `down` in the authoritative config source, validated, and performed a controlled reload.
- [ ] Monitored 5xx, p95/p99, `$upstream_addr`, CPU, connections, and business outcomes.
- [ ] Logged maintenance completion and proceeded to the next peer only after the group stabilized.

---

### Key Takeaways

**Removing an upstream peer from traffic is a workflow, not a single config line.** Inside an Nginx HTTP `upstream` group, `server ... down;` stops picking that peer for new requests once the config takes effect. However, **in-flight requests, long-lived connections, and traffic from other proxies can still persist**.

For safe maintenance, **verify capacity → mark down → test/reload → verify new requests stopped → drain active connections → perform maintenance → verify readiness → return peer → monitor**. `max_fails`, `fail_timeout`, and retries serve different purposes and never replace proactive drain orchestration. Keeping these steps distinct allows an Nginx reverse proxy to preserve availability without dropping data or breaking sessions unnecessarily during maintenance.
