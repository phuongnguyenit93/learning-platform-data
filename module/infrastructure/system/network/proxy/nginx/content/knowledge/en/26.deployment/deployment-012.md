# Draining Traffic, Controlled Shutdown, and Rollback on Failed Deployments

In the **NETWORK_PROXY_NGINX** module, Nginx typically sits at the front line accepting client connections and forwarding requests to backends. When updating applications, configurations, or Nginx itself, version replacements must coordinate with connection lifecycles. Stopping an instance prematurely can sever in-flight requests, abruptly close WebSocket/gRPC streams, and return 502/503/504 errors to clients.

A safe deployment usually involves three sequential actions: **removing the instance from new traffic intake, draining active requests/connections, and only then stopping or replacing the version**. When errors surface after rollout, there must be a clear rollback path to shift traffic back to a known-good version and re-verify service health.

Nginx supports several shutdown behaviors. **Reload** loads new config and lets old workers finish active requests; **graceful quit** stops Nginx after draining workers; **fast stop** terminates rapidly and may cut in-flight requests. These signals are not interchangeable. Drain durations must factor in traffic types, timeouts, long-lived connections, and platform limits.

This lesson focuses on **draining traffic, controlled shutdown, and rollback on failed deployments**, covering readiness, load balancer draining, Nginx reload/quit, worker shutdown timeouts, rolling/blue-green/canary deployments, health verification, config and application rollbacks, plus database migration considerations. The material aligns with Nginx reverse proxies, upstreams, TLS/HTTPS, WebSocket, gRPC, logging, and production operations.

After this lesson, you will be able to:

- Distinguish traffic draining, graceful reload, graceful shutdown, and fast shutdown.
- Remove an Nginx/backend instance from a load balancer before stopping it.
- Understand readiness and liveness within rollout workflows.
- Use proper Nginx signals: reload, quit, stop, and reopen.
- Explain `worker_shutdown_timeout` and bounds on drain duration.
- Handle HTTP keepalive, HTTP/2, WebSocket, and gRPC streaming during rollouts.
- Execute rolling updates, blue-green, and canary deployments step by step.
- Swap upstreams safely while retaining old versions for rollback.
- Design health checks and rollback decision criteria.
- Coordinate application shutdown, connection pools, and background jobs.
- Avoid application rollbacks that break database schemas or data.
- Build a blue/green lab observing new vs. in-flight requests across graceful reloads.

## 1. Why Drain Before Stopping?

### 1.1. Stopping an Instance Drops Active Requests

An Nginx or backend instance may be serving:

- HTTP requests downloading large files.
- API requests waiting on databases.
- Streaming uploads/downloads.
- Long-lived WebSocket connections.
- gRPC streams or long polling.
- Internal requests finishing before sending responses.

Force-killing a process exposes clients to connection resets, 502, 503, or 504 errors. Backends may have completed part of an operation before the connection snapped; improper client retries can trigger duplicate side effects.

### 1.2. What Is Draining?

Draining is stopping new work from arriving at an instance while allowing existing work to finish over a controlled window.

Typical sequence:

1. Mark the instance unready for new traffic.
2. Load balancers/service discovery stop picking that instance for new connections/requests.
3. Wait for active requests and connections to drop to a safe level.
4. Send a graceful shutdown signal to the process.
5. Wait for the process to exit within the termination grace period.
6. Upon expiration, apply the defined force-termination policy.
7. Confirm the instance stopped and receives zero traffic.

Draining does not guarantee every connection finishes naturally. Long-lived connections may need reconnects, session resumption, or protocol-level close notifications.

### 1.3. At Which Layer Should You Drain?

Draining may span multiple layers:

| Layer | Action |
|---|---|
| External load balancer | Set target draining/disabled or deregister from pool |
| Kubernetes Service | Fail readiness probe so Pod leaves active endpoints |
| Nginx upstream | Shift traffic off old backend via new config or upstream control |
| Nginx process | Graceful reload or graceful quit so old workers complete requests |
| Application backend | Stop accepting new requests, finish active requests/jobs, close connections |
| Database/queue | Ensure transactions and message processing finish or remain safely retryable |

Not every architecture uses all layers. Identify which instance is being replaced and which component selects it.

### 1.4. Readiness Differs from Liveness

- **Readiness** answers: should this instance receive new traffic?
- **Liveness** answers: is the process alive, or stuck requiring a restart?

A draining instance stays alive finishing old requests while its readiness reports unready. Never use liveness to signal draining; failing liveness causes orchestrators to kill the process mid-request.

### 1.5. Setting Time Targets

Drain duration depends on:

- Longest permitted request duration.
- HTTP keepalive and connection reuse.
- WebSocket/gRPC streams.
- Uploads/downloads.
- Queues/background tasks.
- Load balancer/orchestrator timeouts.
- Worker shutdown timeouts.
- Client reconnect tolerance.

Never pick drain times arbitrarily. Measure real durations, bound max request lifetimes, and align deadlines across layers.

## 2. Nginx: Reload, Graceful Quit, and Fast Stop

Nginx uses a master process managing worker processes. The master receives signals and directs workers accordingly.

### 2.1. Common Control Operations

| Command | Signal/Behavior | Purpose |
|---|---|---|
| `nginx -s reload` | `HUP` | Load new config and replace worker generation |
| `nginx -s quit` | `QUIT` | Gracefully shut down entire Nginx instance |
| `nginx -s stop` | `TERM` | Fast shutdown |
| `nginx -s reopen` | `USR1` | Reopen log files after rotation |

Signals can be sent directly to the master PID, though operations normally invokes Nginx commands with the right config/prefix or configured service manager.

### 2.2. Graceful Reload

Upon receiving `HUP`/reload, the master process:

1. Validates syntax and tests applying new configuration.
2. If valid, opens needed logs/listeners/files.
3. Spawns new worker processes.
4. Signals old workers to gracefully shut down.
5. Old workers stop accepting new connections and keep serving active ones.
6. Upon completion, old workers exit.

If the new configuration cannot be applied, the master retains the old configuration and keeps serving. Even so, pipelines must verify exit codes, error logs, and health endpoints rather than assuming reload succeeded just because the command ran.

### 2.3. Graceful Quit

`nginx -s quit` requests graceful shutdown of Nginx. The master tells workers to stop accepting new connections, finish active requests/connections, and exit.

Use graceful quit when shutting down an entire instance after traffic has drained away from it.

### 2.4. Fast Stop

`nginx -s stop` triggers fast shutdown. `TERM`/`INT` terminates processes quickly and may cut active requests.

Use fast stop for emergency incident mitigation or scheduled maintenance where interruption is acceptable. Do not use it as default during zero/minimal-downtime deployments.

### 2.5. Reload Is Not Shutdown

Reload swaps worker generations under the running Nginx master; the instance continues serving via new workers. Quit stops the entire Nginx instance.

A rollout may use reload when changing only config/upstreams/certificates. When replacing binaries or container images, spin up new instances, shift traffic, drain old instances, and stop them.

### 2.6. Validate Before Reloading

```bash
nginx -t
nginx -s reload
```

In production, explicitly specify the service's binary/config/prefix:

```bash
nginx -t -c /etc/nginx/nginx.conf
nginx -s reload -c /etc/nginx/nginx.conf
```

If the service uses a custom prefix or PID path, pass those exact flags. Never blindly invoke `nginx` from `PATH` on hosts running multiple Nginx instances.

## 3. Worker Shutdown Timeout and Long-Lived Connections

### 3.1. worker_shutdown_timeout

`worker_shutdown_timeout` caps how long Nginx waits for workers to gracefully shut down:

```nginx
worker_shutdown_timeout 45s;
```

This directive sits in the `main` context. When the timer expires, Nginx attempts to close remaining open connections to finish shutdown.

This value bounds worker drain time. It is not a health check interval and does not guarantee all application transactions committed cleanly.

### 3.2. Choosing Timeouts for Request Profiles

If the timeout is too short:

- Active uploads can break.
- Slow API requests fail to complete.
- WebSocket/gRPC streams drop.
- Clients may retry and cause traffic spikes.

If the timeout is too long:

- Rollouts drag out.
- Old Pods/instances hold resources.
- Orchestrators can hit termination grace limits and force-kill processes.
- Deployments stall waiting on lingering old workers.

Choose timeouts based on SLAs and request/stream caps. For unbounded streams, implement explicit reconnect/close policies rather than waiting forever.

### 3.3. keepalive_timeout Is Not Drain Timeout

`keepalive_timeout` controls how long idle HTTP keepalive connections stay open between requests. It neither bounds active request durations nor replaces `worker_shutdown_timeout`.

### 3.4. Upstream Timeouts

Relevant directives:

```nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 60s;
    proxy_pass http://api_backend;
}
```

- `proxy_connect_timeout` limits time to establish upstream TCP connections.
- `proxy_send_timeout` limits intervals between consecutive writes to upstream.
- `proxy_read_timeout` limits intervals between consecutive reads from upstream.

`proxy_read_timeout` is not a total response deadline. An upstream sending data steadily within intervals can keep the connection open longer.

### 3.5. WebSocket and gRPC

WebSocket and gRPC streaming outlive standard HTTP requests. When draining:

- Stop sending new connections to old instances.
- Direct clients to reconnect to new instances.
- For WebSockets, apps can emit shutdown notifications/close frames beforehand.
- For gRPC, enforce deadlines, safe retries, and stream-level reconnects.
- Do not assume reloads automatically migrate open connections to new workers.

When `worker_shutdown_timeout` expires, remaining connections can close. Test actual client recovery behavior.

## 4. Removing a Backend from an Nginx Upstream

Nginx may serve as a single reverse proxy or load balance across multiple backends. When replacing a backend, stop sending traffic to the old one before stopping its process.

### 4.1. NGINX Open Source: Updating Upstream Config

Initial config:

```nginx
upstream app_backend {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}
```

Replacing the first backend with a new instance:

```nginx
upstream app_backend {
    server 10.20.0.21:8080;
    server 10.20.0.12:8080;
}
```

After config validation and reload, new workers use the updated upstream list. Old workers finish already-accepted requests using the old config. Stop the old backend only after old workers and connections to it drain sufficiently.

### 4.2. The down Parameter

Mark a server disabled in the pool:

```nginx
upstream app_backend {
    server 10.20.0.11:8080 down;
    server 10.20.0.12:8080;
}
```

`down` marks the server permanently unavailable in static upstream config, requiring validation and reload. If all servers are marked `down` or none remain available, requests fail.

### 4.3. Never Stop a Backend Before Removing It from the Pool

Stopping a backend while Nginx still picks it exposes new requests to 502 or connection refused errors. Proper sequence:

1. Bring the new backend up healthy.
2. Shift or reduce traffic off the old backend.
3. Reload/update the load balancer.
4. Confirm new requests no longer hit the old backend.
5. Drain in-flight requests.
6. Stop the old backend.

### 4.4. Passive Health Checks

NGINX Open Source offers passive failure handling via parameters such as `max_fails` and `fail_timeout`:

```nginx
upstream app_backend {
    server 10.20.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=3 fail_timeout=10s;
}
```

This relies on errors observed in live traffic; it is not periodic active probing. Verify behavior across upstream types and server counts.

### 4.5. NGINX Plus

NGINX Plus adds features such as active health checks, dynamic upstream management APIs, and slow start per configuration/release. Never assume those features exist in NGINX Open Source.

Even with Plus, applications and orchestrators still need readiness/drain policies. Health checks report probe results; they do not confirm long-lived connections finished.

## 5. Removing an Nginx Instance from an External Load Balancer

When Nginx sits behind an external load balancer, drain Nginx at the load balancer before sending quit to the process.

### 5.1. General Sequence

1. Put the target into draining state or deregister it via LB API/controls.
2. Wait for propagation and deregistration delay per provider behavior.
3. Confirm no new connections reach the target.
4. Wait for active connections to drop or reach deadline.
5. Send graceful quit to Nginx.
6. Wait for the master process to exit.
7. Confirm the target is no longer healthy/registered.
8. Only then terminate the instance or release resources.

### 5.2. Do Not Rely Solely on Zero Connection Count

Some load balancers pool or keepalive connections to Nginx. Connection counts may stay non-zero briefly even with zero active requests. Conversely, a single active long request can hold critical work despite low connection counts.

Combine signals: request rate, active request metrics, connection states, upstream activity, logs, and deregistration timers.

### 5.3. External LBs May Close Connections

Drain behavior varies by provider. Some LBs let existing connections finish; some close connections after deregistration timeouts; some offer distinct draining behavior for HTTP/2 or WebSockets.

Read provider documentation and test with live protocols. Never assume every LB preserves WebSockets/gRPC indefinitely.

## 6. Rolling Deployments

Rolling deployments replace instances in small batches while remaining instances continue serving.

### 6.1. Sequence

1. Select an instance to replace.
2. Confirm remaining capacity absorbs live traffic.
3. Pull the old instance from traffic.
4. Wait for draining.
5. Stop the old instance.
6. Start the new version.
7. Wait for readiness/health checks to pass.
8. Add the new instance into the pool.
9. Monitor error rates and latency.
10. Proceed to the next instance.

### 6.2. Capacity During Rollouts

With 4 replicas each handling up to 100 req/s, do not assume 3 replicas always suffice while one drains. Budget headroom for peak traffic, retries, and concurrent deployments.

Replacing too many instances in parallel causes capacity starvation and 502/503s even when the new version is bug-free.

### 6.3. Kubernetes Rolling Update

Example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-edge
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: nginx-edge
  template:
    metadata:
      labels:
        app: nginx-edge
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: nginx
          image: registry.example.test/nginx-edge:1.4.2
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 1
```

This example illustrates strategy and readiness. The readiness endpoint must reflect actual serving capability. If Nginx serves traffic on 443 while health runs on 8080, configure listeners/sidecars consistently.

### 6.4. preStop and Termination Grace

Kubernetes runs `preStop` hooks before sending termination signals. Hook execution counts toward `terminationGracePeriodSeconds`.

A sample hook might:

- Allow `EndpointSlice`/load balancers time to propagate removal.
- Trigger Nginx graceful quit.
- Wait for the master process to exit.
- Ensure total duration stays below the grace period.

Example needing adjustment for PID path, config path, and worker timeouts per image:

```yaml
spec:
  terminationGracePeriodSeconds: 70
  containers:
    - name: nginx
      lifecycle:
        preStop:
          exec:
            command:
              - /bin/sh
              - -c
              - |
                sleep 5
                nginx -s quit
                while kill -0 "$(cat /var/run/nginx.pid)" 2>/dev/null; do
                  sleep 1
                done
```

This is a reference pattern, not copy-paste config for every image. Ensure the PID path is accurate; adjust if located elsewhere. Tune `sleep` to cluster propagation latency. If the hook errors or times out, `kubelet` proceeds with termination per grace period and may kill the process.

### 6.5. SIGTERM and Nginx Containers

Nginx treats `TERM`/`INT` as fast shutdown. Runtimes/orchestrators typically send `TERM` when stopping containers. Identify which signal your platform sends and how the image/entrypoint handles it. Never assume `STOPSIGNAL` in images is honored identically by every orchestrator.

You can use a wrapper process catching `TERM`, sending `QUIT` to Nginx master, and waiting for workers to drain, or use controlled `preStop` hooks. Test behavior on your live container runtime.

### 6.6. Readiness Does Not Drain Existing Connections

Failing readiness removes the Pod from endpoints for new traffic. It does not close connections already established to the Pod. Coordinate endpoint propagation, LB deregistration, Nginx graceful shutdown, and app draining.

## 7. Blue-Green Deployments

Blue-green maintains two parallel environments/version groups:

- **Blue:** current live serving version.
- **Green:** newly built and separately verified version.

### 7.1. Workflow

1. Keep blue serving production.
2. Stand up green with the new image/config.
3. Run readiness, smoke tests, and TLS/upstream checks.
4. Shift partial or full traffic to green.
5. Monitor metrics and logs.
6. If healthy, promote green as active.
7. Keep blue ready throughout the rollback window.
8. Once the rollback window closes, drain and stop blue.

### 7.2. Switching Traffic via Nginx Upstream

Before:

```nginx
upstream app_backend {
    server 127.0.0.1:19081;
}
```

After:

```nginx
upstream app_backend {
    server 127.0.0.1:19082;
}
```

Run `nginx -t` then reload. New workers route new requests to green. Old workers finish already-accepted requests with blue. Never stop blue immediately after reload; wait for draining and verify.

### 7.3. Blue-Green Rollback

If green fails:

1. Point upstream or load balancer selectors back to blue.
2. Run config/manifest validation.
3. Reload or roll out rollback config.
4. Verify new requests reach blue.
5. Monitor error rates and latency.
6. Keep green isolated after pulling traffic for root-cause investigation.

Rollbacks need speed without skipping validation. A mistyped upstream name or already-stopped blue prevents service recovery.

### 7.4. Blue-Green Limitations

Blue-green requires capacity to run both versions concurrently and requires compatible data/database schemas. If green writes data under a new schema blue cannot read, switching back to blue breaks data handling.

Design backward-compatible expand/contract migrations before deploying.

## 8. Canary Deployments

Canary exposes a new version to a small traffic share before scaling up.

### 8.1. Weight-Based Routing

Nginx upstreams support server weights:

```nginx
upstream app_backend {
    server 127.0.0.1:19081 weight=90;
    server 127.0.0.1:19082 weight=10;
}
```

Weights represent relative request distribution, not exact 90/10 splits over small samples. Keepalive, long-lived connections, session affinity, and retries shift observed distributions.

### 8.2. Cohort-Based Canary

Specific user/tenant cohorts can be routed to canary via gateways or routing layers holding trusted identity. Never trust client-supplied canary headers if they allow users to pick arbitrary backend versions.

Keep cohorts sticky enough for clean metric comparisons. Avoid bouncing a single user across versions on consecutive requests when session state requires affinity.

### 8.3. Gradual Traffic Ramping

Example rollout schedule:

| Stage | Canary Share | Continuation Criteria |
|---|---:|---|
| Smoke | Internal only | Health and core flows PASS |
| Canary 1 | 1% | No spike in critical errors |
| Canary 2 | 5% | Latency/error rates within thresholds |
| Canary 3 | 25% | Business metrics stable |
| Rollout | 50% then 100% | No notable regressions |

Percentages and durations are examples. Tune to traffic volume, risk, rollback speed, and error detection latency.

### 8.4. Slow Start

NGINX Plus provides slow start in certain upstream configs to gradually ramp traffic weights toward newly recovered/added backends. Do not assume this exists in NGINX Open Source. In OSS, ramp weights incrementally via config/reload or use supporting load balancers/orchestrators.

## 9. Health Checks and Rollback Criteria

### 9.1. Health Checks Must Verify Real Readiness

A strong readiness endpoint confirms the instance can serve requests:

- Process started.
- Configuration loaded.
- Mandatory dependencies ready.
- Application workers accepting requests.
- Backend not draining.

Avoid tying readiness to non-essential dependencies where a minor outage would take down the entire fleet.

### 9.2. Liveness Must Not Depend on Flaky Dependencies

If liveness checks databases or external APIs, dependency hiccups cause orchestrators to restart Pods continuously, widening outages. Liveness checks whether the process itself is wedged/broken; readiness checks serving capability.

### 9.3. Smoke Tests

Once green is ready:

- Verify TLS certificate and hostname.
- Call health endpoints.
- Call a critical read-only API.
- Check upstream status/latency.
- Verify authentication/authorization.
- Confirm logs show no startup errors.
- Verify request ID/correlation propagation.

Smoke tests should use safe test data without hard-to-reverse side effects.

### 9.4. Choosing Rollback Metrics

Monitor:

- HTTP 5xx rate.
- 502/503/504 errors from Nginx.
- p95/p99 request latency.
- Upstream connect/header/response times.
- Connection resets and TLS handshake failures.
- CPU/memory/restart counts.
- Queue depth and saturation.
- Failed business transaction rates.
- Error rates segmented by version/route/cohort.

Example illustrative policy: roll back if 5xx breaches a defined threshold over consecutive windows or p95 climbs substantially above baseline. Never apply one threshold to every API; define SLOs and baselines ahead of rollout.

### 9.5. Deployment Markers

Include version/build ID/deployment ID in logs or metrics. When errors rise, correlate exactly when traffic hit the new version. Never put secrets or PII in deployment metadata.

## 10. Nginx Configuration Rollback

### 10.1. Retain Config Generations

Every deployment should produce an explicit artifact/config version. Never edit live production files directly without keeping a known-good copy.

Example:

```text
releases/
  nginx-2026-12-01/
    nginx.conf
  nginx-2026-12-06/
    nginx.conf
current -> releases/nginx-2026-12-06
```

A `current` release symlink is one layout; ensure Nginx reads the right files and include paths resolve within the matching generation.

### 10.2. Pre-Switch Validation

1. Render configs from templates/values.
2. Verify secret paths and certificates.
3. Run `nginx -t` on the new config.
4. Inspect diffs.
5. Switch `current` pointer.
6. Reload Nginx.
7. Check health/logs/traffic.

### 10.3. Reverting Config

If new config fails:

1. Point back to the previous generation.
2. Run `nginx -t`.
3. Reload.
4. Confirm new requests hit the old upstream/config.
5. Verify old workers exit and no broken instances keep serving.

If reloading the broken config failed, Nginx generally keeps running the old config. Regardless, pipelines must inspect exit codes and avoid marking the deploy successful.

### 10.4. Config Rollback vs. App Rollback

Nginx config can redirect to another backend, yet does not revert backend binaries or data. Both proxy configs and applications need matching release IDs and rollback plans.

## 11. Application and Database Rollback

### 11.1. Application Rollback

Keep old images/artifacts immutable, pinned by fixed tags or digests. When rolling back, deploy the exact known-good artifact instead of rebuilding from source hoping to reproduce the binary.

### 11.2. Database Migrations

Rolling back an application does not automatically roll back database schemas. If a new version added columns or changed types, the old version may fail on the altered schema.

Use the expand/contract pattern:

1. **Expand:** add columns/tables/indexes backward-compatible with old code.
2. Deploy new code capable of reading/writing old and new schemas as planned.
3. Backfill data and validate.
4. Shift traffic fully onto new code.
5. Once the rollback window closes, **contract:** drop old fields or constraints in a separate release.

Avoid destructive migrations in the initial deployment whenever fast rollback is required.

### 11.3. Data Written Post-Rollout

If a new version wrote records using new semantics, old code might misread them despite compatible schemas. Use backward-compatible data formats, feature flags, or compensating actions for business data.

### 11.4. Queues and Background Jobs

When draining application workers:

- Stop pulling new messages or pause consumers.
- Finish in-flight messages.
- Ack only after commits succeed.
- Guarantee retry/idempotency if processes get killed.
- Close connection pools.
- Never abandon unresumable jobs mid-flight.

Nginx graceful shutdown does not manage application queue consumers or background workers.

## 12. Backend Graceful Shutdown

Backends need independent shutdown lifecycles. Nginx can stop sending new requests while the application server finishes already-received requests.

An application shutdown sequence:

1. Flip readiness to false.
2. Stop accepting new connections.
3. Complete in-flight requests up to deadline.
4. Reject or hand off new work per policy.
5. Close database/cache/broker connections.
6. Flush telemetry/logs.
7. Exit process.

If backends reuse keepalive connections from Nginx, verify how the app server closes idle keepalive sockets vs. active keepalive requests during draining. Never shut down listeners immediately while active requests remain on keepalive sockets.

### 12.1. Idempotency and Retries

Nginx can retry requests under configured conditions. However, retrying a `POST` that already produced side effects can duplicate actions if the backend committed before the response dropped.

Permit retries only on safe/idempotent methods or use application idempotency keys. Never treat `proxy_next_upstream` as universally safe across all request types.

### 12.2. Client Behavior

Clients need sensible timeouts, retry/backoff, and reconnect logic. If thousands of clients reconnect simultaneously after draining, thundering herds occur. Use jitter/backoff and reserve capacity for reconnect waves.

## 13. Aligning Timeouts Across Components

| Component | Timeout / Deadline | Meaning |
|---|---|---|
| Client | Request deadline | Max time client waits |
| External LB | Deregistration/drain timeout | Keeps target alive during draining |
| Nginx | `proxy_read_timeout` | Max gap between upstream reads |
| Nginx | `worker_shutdown_timeout` | Max duration for worker graceful shutdown |
| Kubernetes | `terminationGracePeriodSeconds` | Grace period before force kill |
| Application | Graceful shutdown timeout | Time app waits for requests/jobs |
| Database | Statement/transaction timeout | Transaction execution bound |
| Queue | Visibility/lease timeout | Duration message/job stays locked |

Values must align coherently. If the LB force-closes at 30s while Nginx workers wait 60s, requests still snap at the LB. If Kubernetes grace period is 20s while worker shutdown timeout is 60s, `kubelet` kills containers before Nginx finishes draining.

Reference alignment for short requests:

- Max request deadline: 25s.
- LB deregistration delay: 35s.
- Nginx `worker_shutdown_timeout`: 40s.
- Application shutdown deadline: 35s.
- Kubernetes termination grace: 50s.

Numbers here illustrate short HTTP requests. WebSocket/gRPC streams require separate policies or planned reconnect/close deadlines.

## 14. Lab: Blue-Green, Graceful Reload, and Rollback with Nginx

This lab runs two Python backends on separate ports behind one Nginx reverse proxy. Initially Nginx forwards to blue. Then upstream switches to green and reloads. In-flight requests finish on blue via old workers while new requests hit green. Finally, it rolls back to blue.

**Requirements:** Linux lab with Nginx, Python 3, and `curl`. Uses loopback: blue 19081, green 19082, Nginx 18082. Files stay under `/tmp/nginx-drain-lab`. Never touch production Nginx PID/config/log paths.

### 14.1. Create Directories

```bash
mkdir -p /tmp/nginx-drain-lab/logs
```

### 14.2. Create the Python Backend

Save `/tmp/nginx-drain-lab/app.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
import os
import sys
import time
import json

VERSION = sys.argv[1]
PORT = int(sys.argv[2])

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlsplit(self.path)

        if parsed.path == "/health":
            self.reply(200, {"status": "ready", "version": VERSION})
            return

        if parsed.path == "/version":
            self.reply(200, {"version": VERSION})
            return

        if parsed.path == "/work":
            query = parse_qs(parsed.query)
            try:
                delay = float(query.get("seconds", ["5"])[0])
            except ValueError:
                self.reply(400, {"error": "invalid_seconds"})
                return

            delay = max(0, min(delay, 20))
            time.sleep(delay)
            self.reply(200, {
                "version": VERSION,
                "completed_after_seconds": delay
            })
            return

        self.reply(404, {"error": "not_found", "version": VERSION})

    def reply(self, status, value):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("version=%s method=%s path=%s" %
              (VERSION, self.command, urlsplit(self.path).path),
              flush=True)

server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
print("backend %s listening on 127.0.0.1:%s" % (VERSION, PORT), flush=True)
server.serve_forever()
```

### 14.3. Start Blue and Green

Open terminal A:

```bash
python3 /tmp/nginx-drain-lab/app.py blue 19081
```

Open terminal B:

```bash
python3 /tmp/nginx-drain-lab/app.py green 19082
```

Both backends bind solely on loopback and expose `/health`, `/version`, and `/work`.

### 14.4. Initial Nginx Config Pointing to Blue

Save `/tmp/nginx-drain-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-drain-lab/nginx.pid;
error_log /tmp/nginx-drain-lab/logs/error.log notice;
worker_shutdown_timeout 30s;

events {
    worker_connections 512;
}

http {
    log_format drain_lab
        '$time_iso8601 request="$request" '
        'status=$status upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time';

    access_log /tmp/nginx-drain-lab/logs/access.log drain_lab;

    upstream app_backend {
        server 127.0.0.1:19081;
    }

    server {
        listen 127.0.0.1:18082;
        server_name drain-lab.local;

        location / {
            proxy_connect_timeout 2s;
            proxy_read_timeout 30s;
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://app_backend;
        }
    }
}
```

### 14.5. Test and Start Lab Nginx

```bash
nginx -t \
  -c /tmp/nginx-drain-lab/nginx.conf \
  -p /tmp/nginx-drain-lab/
```

If valid:

```bash
nginx \
  -c /tmp/nginx-drain-lab/nginx.conf \
  -p /tmp/nginx-drain-lab/
```

### 14.6. Confirm Blue Is Serving

```bash
curl -sS http://127.0.0.1:18082/version
```

Expected output:

```json
{"version": "blue"}
```

### 14.7. Start a Long Request on Blue

Open terminal C:

```bash
curl -sS \
  'http://127.0.0.1:18082/work?seconds=10' \
  -o /tmp/nginx-drain-lab/inflight.json &
```

The request takes roughly 10 seconds. Wait until it begins and check blue's terminal logs before switching upstream.

### 14.8. Switch Upstream to Green

Edit `nginx.conf`, changing the upstream server line:

```nginx
upstream app_backend {
    server 127.0.0.1:19082;
}
```

Then validate and reload:

```bash
nginx -t \
  -c /tmp/nginx-drain-lab/nginx.conf \
  -p /tmp/nginx-drain-lab/ &&
nginx -s reload \
  -c /tmp/nginx-drain-lab/nginx.conf \
  -p /tmp/nginx-drain-lab/
```

### 14.9. Verify New Requests

```bash
curl -sS http://127.0.0.1:18082/version
```

Expected output is version `green`. New workers read the updated upstream config.

### 14.10. Verify the Old Request Drained Cleanly

Wait for the long request to finish, then read the file:

```bash
cat /tmp/nginx-drain-lab/inflight.json
```

Expected output is version `blue`. The request started pre-reload completed on the old worker with the old upstream. Check blue's terminal to verify the request finished.

### 14.11. Roll Back to Blue

If green has errors, revert the upstream:

```nginx
upstream app_backend {
    server 127.0.0.1:19081;
}
```

Validate and reload:

```bash
nginx -t \
  -c /tmp/nginx-drain-lab/nginx.conf \
  -p /tmp/nginx-drain-lab/ &&
nginx -s reload \
  -c /tmp/nginx-drain-lab/nginx.conf \
  -p /tmp/nginx-drain-lab/
```

Verify:

```bash
curl -sS http://127.0.0.1:18082/version
```

Expected output is `blue`. This rolls back upstream config while keeping green running for investigation.

### 14.12. Inspect Logs

```bash
tail -n 30 /tmp/nginx-drain-lab/logs/access.log
```

Inspect upstream addresses/statuses and request times. Confirm pre-reload requests hit blue and post-reload requests hit green/blue matching config state.

### 14.13. Gracefully Quit Nginx

When finished with the proxy:

```bash
nginx -s quit \
  -c /tmp/nginx-drain-lab/nginx.conf \
  -p /tmp/nginx-drain-lab/
```

Graceful quit lets workers finish active requests within the shutdown timeout. Stop both Python backends with `Ctrl+C` in terminals A and B once Nginx exits.

Never use `nginx -s stop` when demonstrating graceful shutdown.

## 15. Troubleshooting Drain and Rollback Issues

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| Clients get 502 during rollout | Old backend stopped before draining traffic | LB target state, upstream config, app shutdown order |
| Clients get 503 | No healthy upstream left or Nginx lacks available backend | Health checks, upstream list, readiness |
| Clients get 504 | Request exceeded timeout or backend drained too early | `proxy_read_timeout`, app deadline, drain window |
| Active requests reset | Fast stop/`TERM` or worker timeout too short | Signal used, `worker_shutdown_timeout`, runtime grace |
| Nginx reload failed | Broken new config or unreadable file | `nginx -t`, error log, config path |
| Nginx still hits old backend | Reloaded wrong instance or old workers hold connections | Master PID, worker generation, upstream logs |
| Old workers fail to exit | WebSocket/gRPC/long requests still open | Active connections, `worker_shutdown_timeout` |
| Pod gets `SIGKILL` | `terminationGracePeriodSeconds` too short | `kubelet` events, `preStop` duration, worker timeout |
| Readiness false yet requests reach Pod | LB/`EndpointSlice` propagation lag or existing connections | Endpoint state, target drain behavior |
| Rollback fails to restore app | Old image deleted or incompatible DB | Artifact digest, migration plan, data compatibility |
| Canary error rate unclear | Metrics not split by version/cohort | Deployment markers, labels, request metadata |
| Retries duplicate actions | `POST` side effect retried after response drop | Idempotency keys, retry policy, app logs |
| WebSockets close abruptly | Long-lived connections un-drained or un-reconnected | Close frames, client reconnect, timeouts |
| Green healthy yet API fails | Shallow readiness probe | Smoke tests, dependencies, auth, business paths |
| Many instances restart together | Liveness tied to dependency or wide rollout | Probe design, `maxUnavailable`, capacity |
| Missing final log entries | Buffer/collector flush or killed process | Flush intervals, shutdown order, collector durability |

### 15.1. Check Signals and PID

```bash
ps -ef | grep '[n]ginx'
cat /run/nginx.pid
```

PID paths vary by package/config. Confirm the exact master PID before sending signals.

### 15.2. Check Upstreams and Health

```bash
nginx -T
nginx -t
curl -fsS http://127.0.0.1:19081/health
curl -fsS http://127.0.0.1:19082/health
```

Never run config tests against a different instance than the one you plan to reload. Check ports and health directly before adding backends to pools.

### 15.3. Inspect Old Workers

After reloading, old workers may remain alive while draining. Check process lists and error/access logs. If old workers linger unusually long, look for long-lived connections or requests without deadlines.

Never kill old workers just because processes remain visible; identify which connections hold them and their deadlines.

### 15.4. Verify Rollback

After rolling back, verify:

- New requests reach the old version.
- Statuses/latencies return to baseline.
- No new traffic reaches the faulty version.
- Old and new workers/instances are in expected states.
- Databases and queues hold no incompatible state.

## 16. Practice Exercises with Answers

### Exercise 1. What Is Draining?

Does draining mean killing the process immediately after removing an instance from the load balancer?

**Answer:** No. Draining stops new work from arriving while letting in-flight requests/connections complete over a controlled window before shutting down.

### Exercise 2. Readiness and Liveness

When an instance is draining, which probe should report unready?

**Answer:** Readiness. Liveness should still report healthy while the process remains operational.

### Exercise 3. Reload

Does `nginx -s reload` stop the whole Nginx instance?

**Answer:** No. Master loads config and spawns new workers; old workers gracefully shut down after finishing existing connections.

### Exercise 4. Quit vs. Stop

What is the difference between `nginx -s quit` and `nginx -s stop`?

**Answer:** `quit` performs graceful shutdown; `stop` performs fast shutdown and may sever active requests.

### Exercise 5. worker_shutdown_timeout

What problem does this directive solve?

**Answer:** Bounds worker graceful shutdown time. When it expires, Nginx attempts to close remaining open connections to finish shutting down.

### Exercise 6. keepalive_timeout

Does `keepalive_timeout` replace `worker_shutdown_timeout`?

**Answer:** No. It governs idle HTTP keepalive connections, not worker drain deadlines or active requests.

### Exercise 7. Backend Drain

Why remove a backend from the upstream pool before stopping its process?

**Answer:** So new requests are not routed to a stopped backend causing 502/connection refused errors.

### Exercise 8. Upstream down

Does the `down` parameter automatically spin up another backend?

**Answer:** No. It marks that server disabled. You still need healthy remaining backends or updated upstream targets.

### Exercise 9. Passive Health Checks

Are `max_fails`/`fail_timeout` active health checks?

**Answer:** No. They are passive failure handling based on errors seen in live requests.

### Exercise 10. WebSockets

Does an open WebSocket automatically move to a new worker after an Nginx reload?

**Answer:** No. Existing connections stay on old workers until closed or timed out; clients/apps must reconnect/resume.

### Exercise 11. Kubernetes Readiness

Does readiness `false` immediately close existing connections to a Pod?

**Answer:** No. It pulls the Pod from endpoints for new traffic after propagation; existing connections must drain separately.

### Exercise 12. Termination Grace

Why must `terminationGracePeriodSeconds` exceed expected drain time?

**Answer:** So `preStop`, worker shutdown, and app cleanup finish before `kubelet` force-kills the container.

### Exercise 13. Blue-Green

What must be preserved for fast rollback after cutting over to green?

**Answer:** Blue kept running or quickly startable, old artifacts/configs retained, and compatible database/data schemas.

### Exercise 14. Canary

Does `weight` 90/10 guarantee exactly 90% of requests hit blue and 10% hit green in every interval?

**Answer:** No. Weights are relative; small samples, keepalive, affinity, and retries cause live ratios to vary.

### Exercise 15. Database Rollback

Can database migrations always roll back alongside app rollbacks?

**Answer:** No. Destructive migrations or newly written schema data may be incompatible. Use expand/contract and backward-compatible migrations.

### Exercise 16. Retrying POST

Why can retrying `POST` after connection resets cause duplicate actions?

**Answer:** The backend may have committed the side effect while the response dropped. Use idempotency keys and semantics-aware retry policies.

### Exercise 17. Health Checks

Does an endpoint returning 200 prove the entire API works?

**Answer:** No. Readiness/smoke tests must validate critical dependencies and business paths, not merely process liveness.

### Exercise 18. Config Rollback

After switching upstreams back to blue and reloading, is rollback guaranteed successful?

**Answer:** Not yet. Verify new requests reach blue, error rates/latency normalize, and traffic stopped hitting green.

## 17. Traffic Draining, Shutdown, and Rollback Checklist

### Pre-Rollout

- [ ] Old and new artifacts/images are immutably identified.
- [ ] Green/new instances are stood up before draining blue/old.
- [ ] Readiness and smoke tests reflect real serving capability.
- [ ] Remaining capacity absorbs full traffic during draining.
- [ ] Request deadlines and timeouts align across client/LB/Nginx/app.
- [ ] WebSocket/gRPC/streaming have reconnect/close policies.
- [ ] Database migrations stay compatible with both old and new versions.
- [ ] Deployment markers and per-version dashboards exist.

### Draining

- [ ] Target removed from load balancer or endpoint pool.
- [ ] Waited for propagation/deregistration delays.
- [ ] Zero new requests arrive at draining instances.
- [ ] Active requests/connections and upstream logs observed.
- [ ] Backends stop accepting new work while finishing in-flight requests/jobs.
- [ ] Queue consumers and transactions follow shutdown policies.
- [ ] Backends are never stopped before Nginx/LB stops picking them.

### Nginx Shutdown / Reload

- [ ] Distinguished reload, quit, stop, and reopen.
- [ ] Ran `nginx -t` with exact config/binary before reloading.
- [ ] `worker_shutdown_timeout` fits request/stream deadlines.
- [ ] `keepalive_timeout` is not confused with drain timeout.
- [ ] Container/orchestrator signal handling verified.
- [ ] Kubernetes `preStop` and `terminationGracePeriodSeconds` allow adequate time.
- [ ] Confirmed old workers exited after draining.
- [ ] Old workers never killed before understanding remaining open connections.

### Rollback

- [ ] Previous config/upstream generation retained.
- [ ] Old image/artifact digest retained.
- [ ] Commands or procedures exist to shift traffic back to old version.
- [ ] Rollback config validated and reloaded.
- [ ] Verified new requests hit the old version.
- [ ] Verified database/data compatibility.
- [ ] Rollback thresholds defined via SLO/error rates/latency.
- [ ] Broken version kept out of traffic for investigation.
- [ ] Old version deleted only after rollback window closes.

### Post-Rollout

- [ ] Error rates and latency return to baseline.
- [ ] Zero unexpected traffic reaches old instances.
- [ ] Request IDs/logs/metrics identify serving versions.
- [ ] Background jobs, queues, and database connections closed cleanly.
- [ ] Outcomes, root causes, and operational lessons documented.

## 18. Summary

Draining, graceful shutdown, and rollback form one continuous workflow. Before stopping any instance, remove it from new traffic intake, wait for load balancer/orchestrator updates, drain active requests/connections, and then send shutdown signals. Readiness governs new traffic intake; liveness reflects whether the process remains alive. Neither probe replaces the other.

In Nginx, **reload** creates a new worker generation while old workers complete current connections; **quit** gracefully stops the whole instance; **stop** triggers fast shutdown. `worker_shutdown_timeout` bounds worker drain duration, whereas `keepalive_timeout` governs idle HTTP connections. WebSocket/gRPC streams require dedicated deadlines, close/reconnect logic, and drain durations.

Rolling, blue-green, and canary deployments all demand health checks, capacity headroom, per-version metrics, and tested rollback paths. When rolling back, revert traffic to retained artifacts/configs and verify with live requests. Database migrations must remain backward-compatible throughout the rollback window; reverting code alone cannot guarantee data recovery.

A deployment is stable only after new requests reach the target version, old requests drain, error rates/latencies meet targets, and old instances exit cleanly. Retaining logs, request IDs, deployment markers, and previous artifacts enables rapid investigation and recovery when regressions occur.

## References

- [NGINX — Controlling nginx](https://nginx.org/en/docs/control.html)
- [NGINX — Core functionality: worker_shutdown_timeout](https://nginx.org/en/docs/ngx_core_module.html#worker_shutdown_timeout)
- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX — NGINX Plus health checks](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-health-check/)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Deployments and rolling updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Docker — Stop containers](https://docs.docker.com/reference/cli/docker/container/stop/)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
