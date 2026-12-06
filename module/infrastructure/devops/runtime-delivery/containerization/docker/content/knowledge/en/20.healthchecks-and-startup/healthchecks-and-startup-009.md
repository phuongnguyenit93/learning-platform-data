# Coordinating healthchecks with graceful shutdown and version replacement

An application just started in Docker—its main process is running, yet database connections are unready and the API returns errors. Minutes later, operations releases a new version. Docker sends a stop signal to the old container; the app exits immediately, dropping in-flight requests. The new version may already be `running` yet still receives no traffic. The result is **downtime or lost requests even though both launch and image replacement reported success**.

This lesson belongs to the **Healthchecks and startup** chapter of the Docker module covering Docker Engine, Dockerfiles, BuildKit, Compose, networking, volumes, operational tuning, and security. The focus is **coordinating healthchecks, graceful shutdown, and version replacement** so releases have explicit gates: new versions are verified before taking traffic, old versions stop accepting new requests while draining active work, and teams know when to roll back.

Crucial point: **Docker HEALTHCHECK does not create a zero-downtime deployment pipeline on its own.** It supplies only a container health signal. Smooth replacements also require signal handling, drain timeouts, readiness-aware traffic routing, and proper rollout/rollback workflows. Docker Compose handles part of the app lifecycle, yet is not a zero-downtime rolling-update orchestrator.

## 1. Three phases to coordinate

A release involves three distinct challenges:

| Phase | Question to answer | Related mechanisms |
|---|---|---|
| **Startup** | Has the process finished booting and become ready for requests? | `HEALTHCHECK`, startup grace, dependency readiness |
| **Running** | Can the app still serve meaningful work? | Readiness endpoints, health status, monitoring/alerting |
| **Shutdown / replacement** | Has the old version stopped taking new requests and drained active work? Is the new version eligible for traffic? | `SIGTERM`, draining, stop timeout, reverse proxy/LB, rollout/rollback |

~~~mermaid
flowchart LR
    B["Build + test image v2"] --> S["Create container v2"]
    S --> ST["starting<br/>app initialization"]
    ST --> READY{"Readiness passed?"}
    READY -->|"No"| WAIT["Wait / inspect logs / errors"]
    WAIT --> READY
    READY -->|"Yes"| ROUTE["Shift new traffic to v2"]
    ROUTE --> DRAIN["v1: readiness false<br/>stop accepting new requests"]
    DRAIN --> STOP["SIGTERM + drain<br/>complete in-flight"]
    STOP --> END["v1 exits, v2 serves"]
    READY -.->|"Not passed, timed out"| ROLLBACK["Keep v1 serving<br/>fix or roll back"]
~~~

This diagram illustrates the **desired workflow**, not default behavior performed automatically by Docker CLI. For `ROUTE` to happen, a proxy, load balancer, service discovery layer, or orchestrator must be **configured to recognize instance readiness**.

### 1.1. Running does not mean healthy, and healthy does not guarantee absolute readiness

A container can have a live PID 1 without listening on its port, or before config finishes loading. Docker reporting `running` confirms only that the main process is alive.

Docker adds health states when the image/container declares `HEALTHCHECK`:

- `starting`: healthcheck has not yet passed or is still in the initial evaluation phase.
- `healthy`: most recent check satisfied the probe's criteria.
- `unhealthy`: configured consecutive failure count reached.

**Without HEALTHCHECK**, Docker does not mark containers `healthy`: `docker ps` displays only the running status with no health suffix.

Distinguish **Docker-measured status** from **actual user experience**. A probe checking only an HTTP 200 route can miss business bugs; an overly deep probe can turn unhealthy during minor auxiliary slowdowns even while the app handles core traffic fine.

## 2. Healthcheck, liveness, readiness, and startup probes differ

### 2.1. Liveness: is the app meaningfully alive?

**Liveness** answers "is the process hung or unable to keep serving if left alone?" An endpoint like `/health/live` verifies only that the core processing loop still responds. Never tie non-essential dependencies into liveness, or a transient network blip to that dependency can trigger mass orchestrator restarts.

A sound liveness probe is:

- Fast, cheap, and strictly time-bounded.
- Free of data mutations or destructive calls.
- Independent of external services unless truly required by design.
- Free of sensitive configuration or user data in responses.

### 2.2. Readiness: should the app accept new requests?

**Readiness** answers "is this instance ready to accept traffic yet?" For instance, `/health/ready` returns:

- HTTP `503` while initializing, waiting on mandatory migrations, or draining.
- HTTP `200` once minimum serving prerequisites per app contract are met.

Readiness can incorporate **strictly mandatory** dependencies for serving requests. Avoid heavy probes (large table scans, expensive queries, writes) or requiring every optional downstream to be perfect, preventing needless unavailability.

### 2.3. Startup: give slow starts enough time

Java apps, databases, or services loading large models/caches can take substantial time before readiness succeeds. Treat startup separately to avoid premature unhealthy states.

Docker Engine provides **`HEALTHCHECK --start-period`**: a grace window for startup probe failures. It **does not delay executing probes until the period expires**. A passing probe inside `start-period` can mark the container healthy immediately, after which subsequent failures count toward the threshold.

Some Engine versions add `--start-interval` for a separate startup check cadence. Use it only when your runtime Dockerfile syntax/Engine supports it; the lab uses standard options for broad portability.

### 2.4. Does Docker have three separate probes like Kubernetes?

**Not via the same mechanism.** Docker Engine has a single **`HEALTHCHECK` instruction per image/container**. To expose distinct liveness, readiness, and startup signals, an application can serve **multiple endpoints**, yet Docker executes only the configured probe and tracks one health status. In our lab, Docker's healthcheck probes **readiness**; the liveness endpoint remains available for monitoring or external orchestrators.

Never carry over a naive "`unhealthy` means kill/restart right away" assumption to plain Docker. Design recovery policies separately.

## 3. Docker HEALTHCHECK: configuration and interpretation

Dockerfile example when the image has an appropriate HTTP check tool:

~~~dockerfile
HEALTHCHECK --interval=5s --timeout=2s \
            --start-period=15s --retries=3 \
  CMD ["node", "/app/healthcheck.js"]
~~~

Key flags:

| Option | Meaning | Common mistake |
|---|---|---|
| `--interval=5s` | Spacing between probe runs per Docker scheduling | Thinking probes run continuously or act as an SLA |
| `--timeout=2s` | Probes exceeding this duration count as failed | Setting it too low for real load conditions |
| `--retries=3` | Consecutive failures needed to declare unhealthy | Confusing healthcheck with a restart policy |
| `--start-period=15s` | Failure grace window during startup | Thinking Docker **skips probes** during the first 15s |
| `--start-interval=...` (when supported) | Separate probe interval during startup | Copying to older Engines and breaking builds |
| `CMD [...]` | Probe program running **inside the container** | Calling `curl` when `curl` is not installed |

**Healthcheck exit codes:** `0` passes; `1` typically fails; `2` is reserved by Docker and must not be used arbitrarily. HTTP healthcheck scripts must map HTTP statuses/timeouts/errors to exit codes explicitly. A script calling HTTP that exits 0 even on `503` is broken.

### 3.1. Where do healthchecks execute?

Docker runs the probe inside the container's environment, sharing its network namespace and filesystem. Thus:

- Calling `http://127.0.0.1:8080/health/ready` hits the **container's own loopback**, not the host.
- No `-p` publishing is needed for healthchecks to reach internal listeners.
- Probe tools (`node`, `curl`, `wget`, or custom binaries) must **exist in the runtime image** with execute permissions.
- Probes consume CPU/RAM, issue requests, and generate logs; overly tight intervals or heavy work affect live traffic.
- Response times must stay below timeout even under peak load.

### 3.2. Where does Docker store results?

~~~bash
docker ps
docker inspect CONTAINER_NAME --format '{{json .State.Health}}'
docker inspect CONTAINER_NAME --format '{{json .Config.Healthcheck}}'
~~~

Replace `CONTAINER_NAME` with an actual container defining a healthcheck. `.State.Health` includes `Status`, `FailingStreak`, and recent probe records with timestamps, exit codes, and truncated output.

**Never print passwords/tokens to healthcheck stdout/stderr.** Probe output is saved in Docker metadata and readable via `docker inspect` by anyone with Engine access.

### 3.3. Does `unhealthy` make Docker restart the container?

**Not by default.** In plain Docker Engine:

- A container can stay `running (unhealthy)` indefinitely.
- `restart: always` or `--restart=unless-stopped` reacts to **container exits**, not health transitions to unhealthy.
- Docker Compose `depends_on: condition: service_healthy` waits for a dependency to turn healthy before starting dependents; it **does not continuously supervise and stop/replace the whole stack when health drops**.

An orchestrator or external monitor can trigger actions from health signals, yet that is **policy outside `HEALTHCHECK` itself**.

## 4. Graceful shutdown: from `SIGTERM` to process exit

### 4.1. `docker stop` does not start with `SIGKILL`

For a running container:

~~~bash
docker stop --time 25 CONTAINER_NAME
~~~

sends the configured **stop signal** to the main process (`SIGTERM` by default on Linux). Docker then waits up to the configured timeout (25s here) for the process to exit cleanly. If it still has not exited, Engine **force-kills it with `SIGKILL`**.

The signal can be set in the Dockerfile via `STOPSIGNAL` or at runtime via Docker flags. Regardless of signal choice, the app must handle it. Windows containers and other platforms differ; this lab targets Linux containers.

### 4.2. What does a clean graceful shutdown look like?

Upon receiving `SIGTERM`, the application should:

1. **Set readiness=false** as soon as possible so routers/ingress stop sending new work.
2. Give routing/load balancers time to **update endpoint pools**, if the architecture relies on polling.
3. **Stop accepting new requests/connections** into the process.
4. **Finish or cleanly cancel** in-flight requests, flushing/committing within a bounded deadline.
5. Close queue consumers, connection pools, workers, sockets, and resources.
6. Exit with a clean exit code before Docker's stop timeout expires.

~~~mermaid
sequenceDiagram
    participant LB as Proxy / Router
    participant OLD as Container v1
    participant DOCKER as Docker Engine
    participant CLIENT as Client with active request
    OLD-->>LB: Readiness=false (while draining)
    LB->>LB: Stop sending new requests to v1
    CLIENT->>OLD: In-flight request completes
    DOCKER->>OLD: SIGTERM
    OLD->>OLD: Stop new connections, wait for in-flight
    OLD-->>DOCKER: Clean exit before deadline
    Note over DOCKER,OLD: If past timeout: SIGKILL
~~~

This diagram shows steps that must be **coordinated**. Docker does not automatically push `readiness=false` to every proxy or guarantee the LB stops routing before `SIGTERM` just because an image defines `HEALTHCHECK`. Drain/routing order may be managed by an orchestrator or implemented in your app and proxy stack.

### 4.3. PID 1 and exec form

Dockerfiles should use **exec form** so an intermediate shell does not swallow signals:

~~~dockerfile
# Recommended when the app is the main process
CMD ["node", "app.js"]

# Prone to broken signal handling unless exec is used properly
CMD node app.js
~~~

With shell form, Docker usually starts `/bin/sh -c ...` as PID 1; the shell may not forward signals to child processes. When a startup script is unavoidable, end it with `exec your-program` or handle traps/`wait` properly.

Apps running as PID 1 must also handle zombie/child reaping. Docker `--init` or Compose `init: true` provides a tiny init to forward signals and reap zombies, yet **does not replace application shutdown logic**.

### 4.4. Choosing the stop timeout

Do not guess timeouts arbitrarily:

| Workload type | What to measure | Design stance |
|---|---|---|
| Short HTTP requests | p99 latency, keep-alive and connection draining | Stop accepting new, drain active requests |
| Queue/job workers | Single-job runtime, ACK/retry/idempotency | Stop fetching new jobs; complete or hand back work |
| Databases | Transactions, checkpoints, flushing, recovery | Use official DBMS stop signals/procedures |
| Streaming/WebSockets | Long-lived connections, client reconnects | Provide controlled close/notification protocol |
| Java APIs | Request latency, GC, pools, JVM shutdown hooks | Configure framework graceful shutdown to avoid early SIGKILL |

**Stop timeouts must cover realistic draining yet remain finite.** If requests can run unboundedly, enforce deadlines and clean aborts. Inflating timeouts huge never substitutes for proper draining.

## 5. Lab app: a Node.js API using standard library only

To see both readiness and graceful shutdown clearly, we build a small HTTP server using the **Node.js standard library**. The server:

- Starts and waits a few seconds to simulate resource warm-up.
- Exposes `/health/live` and `/health/ready`.
- Exposes `/version` to identify which artifact is serving.
- Exposes `/work` simulating a slow request.
- On `SIGTERM`: flips readiness to false, pauses briefly for upstream drain propagation, stops accepting new connections, and waits for active requests within a bounded deadline.

### 5.1. Lab directory layout

~~~text
graceful-health-lab/
├── Dockerfile
├── .dockerignore
├── app.js
├── healthcheck.js
└── compose.yaml          # Created in Section 10
~~~

**Safety note:** keep the lab folder and image/container names dedicated to this exercise. Never run stop/rm against production services sharing names. Endpoints have no auth or sensitive data and publish solely to host loopback.

### 5.2. `app.js`

~~~javascript
'use strict';

const http = require('node:http');

const port = Number(process.env.PORT || 8080);
const version = process.env.APP_VERSION || 'dev';
const startupMs = Number(process.env.APP_STARTUP_MS || 4000);

let ready = false;
let stopping = false;
let activeRequests = 0;

const server = http.createServer((req, res) => {
  const pathname = new URL(req.url, 'http://localhost').pathname;

  const respond = (status, text) => {
    res.writeHead(status, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end(text + '\n');
  };

  if (pathname === '/health/live') {
    return respond(200, 'alive');
  }

  if (pathname === '/health/ready') {
    return respond(ready && !stopping ? 200 : 503,
                   ready && !stopping ? 'ready' : 'not-ready');
  }

  if (!ready || stopping) {
    return respond(503, 'draining-or-starting');
  }

  if (pathname === '/version') {
    return respond(200, version);
  }

  if (pathname === '/work') {
    activeRequests += 1;
    res.on('close', () => {
      activeRequests = Math.max(0, activeRequests - 1);
    });

    // Simulate 6 seconds of work, no external API calls.
    setTimeout(() => {
      if (!res.destroyed && !res.writableEnded) {
        respond(200, 'work-complete-' + version);
      }
    }, 6000);
    return;
  }

  return respond(404, 'not-found');
});

server.listen(port, '0.0.0.0', () => {
  console.log('listening port=' + port + ' version=' + version);
});

setTimeout(() => {
  ready = true;
  console.log('ready version=' + version);
}, startupMs);

function shutdown(signal) {
  if (stopping) return;
  stopping = true;
  ready = false;

  console.log('signal=' + signal + ' readiness=false active=' + activeRequests);

  // Demo: give upstream 2 seconds to observe drain signal.
  // Not a guarantee that a real proxy has already updated.
  setTimeout(() => {
    server.close(() => {
      console.log('graceful-exit active=' + activeRequests);
      process.exit(0);
    });

    // App's own deadline, shorter than the lab's Docker stop timeout.
    setTimeout(() => {
      console.error('drain-deadline-exceeded active=' + activeRequests);
      process.exit(1);
    }, 18000).unref();
  }, 2000);
}

process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));
~~~

How it works:

- Initially, `/health/live` returns 200 since the server runs, while `/health/ready` returns 503 until startup finishes.
- Once the startup timer fires, readiness turns true; `/version` and `/work` start serving.
- `/work` simulates a 6-second request, long enough to observe an in-flight request during shutdown.
- Upon `SIGTERM`, the app sets `stopping=true` and readiness=false; after 2 seconds, it calls `server.close`. On modern Node.js, `server.close` stops accepting new connections and waits for active requests to finish per HTTP server semantics.
- The app enforces an extra 18-second deadline after closing begins; the lab's Docker stop timeout is 25s, keeping bounds clear. These are **demo values**; measure and tune for real deployments.
- Never call `process.exit(0)` immediately inside a signal handler: doing so drops active requests.

**Lab limitation:** `ready=false` only helps if routing components **actively poll and honor readiness**. Logging it does not automatically make an external proxy stop routing. Simulated startup and draining illustrate mechanics without proving production zero downtime.

### 5.3. Healthcheck script `healthcheck.js`

~~~javascript
'use strict';

const http = require('node:http');

const req = http.get('http://127.0.0.1:8080/health/ready', (res) => {
  res.resume();
  process.exit(res.statusCode === 200 ? 0 : 1);
});

req.setTimeout(1500, () => {
  req.destroy(new Error('healthcheck timeout'));
});

req.on('error', () => {
  process.exit(1);
});
~~~

Intentional design:

- Connects to `127.0.0.1` **inside the container**, requiring no published port.
- Requires **HTTP 200** for exit code 0; `503` produces exit code 1.
- Enforces a timeout so probes cannot hang indefinitely.
- Contains no usernames/passwords, logs no response bodies, and needs no `curl` in the runtime image.

Do not assume `/health/ready` is security-critical-free. If exposed externally, restrict information disclosure; exposing excessive metadata helps attackers map architecture and state.

### 5.4. Complete Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine

WORKDIR /app
ARG APP_VERSION=1.0.0
ENV APP_VERSION=$APP_VERSION
ENV PORT=8080
ENV APP_STARTUP_MS=4000

COPY --chown=node:node app.js healthcheck.js ./

USER node
EXPOSE 8080
STOPSIGNAL SIGTERM

HEALTHCHECK --interval=5s --timeout=2s \
            --start-period=10s --retries=3 \
    CMD ["node", "/app/healthcheck.js"]

CMD ["node", "app.js"]
~~~

The image uses **exec-form CMD** so Node runs directly as PID 1 in standard setups. `STOPSIGNAL SIGTERM` sets the stop signal. `USER node` drops privileges; the demo only reads `/app` and binds port 8080.

`ARG APP_VERSION` carries a **non-sensitive version string**. Never use `ARG` to bake passwords/tokens into images; use BuildKit secret mounts when build-time secrets are needed.

### 5.5. `.dockerignore`

~~~text
.git/
node_modules/
npm-debug.log*
.env
.env.*
*.log
tmp/
~~~

Because the app has zero external dependencies, the Dockerfile copies only those two JavaScript files, keeping unrelated data and local secrets out of the image.

## 6. Lab A — Build, watch `starting → healthy`, and test endpoints

Work inside `graceful-health-lab`.

### 6.1. Build image v1

~~~bash
docker build --progress=plain \
  --build-arg APP_VERSION=1.0.0 \
  -t graceful-lab:1.0.0 .
~~~

The resulting image has healthcheck and shutdown handling. Building **does not run a container yet**; `docker image inspect` verifies metadata:

~~~bash
docker image inspect graceful-lab:1.0.0 \
  --format '{{json .Config.Healthcheck}}'

docker image inspect graceful-lab:1.0.0 \
  --format '{{json .Config.StopSignal}}'
~~~

### 6.2. Run with an explicit stop timeout

~~~bash
docker run -d \
  --name graceful-v1 \
  --stop-timeout=25 \
  -p 127.0.0.1:18080:8080 \
  graceful-lab:1.0.0
~~~

`-p 127.0.0.1:18080:8080` binds solely to IPv4 host loopback for the lab; it is not meant for public user traffic.

### 6.3. Observe health status

Right after creation:

~~~bash
docker ps --filter name=graceful-v1
docker inspect graceful-v1 --format '{{json .State.Health}}'
docker logs --tail 20 graceful-v1
~~~

Initially health may show `starting`; once ready and a probe passes, it shifts to `healthy`. Actual timing depends on scheduling and image pull speed, so do not require visually catching every state.

To watch continuously in a diagnostic terminal:

~~~bash
docker events \
  --filter container=graceful-v1 \
  --filter event=health_status
~~~

`docker events` streams until you press Ctrl+C; it **does not alter the container**. If your tool/version does not filter as expected, continue checking via `inspect`.

### 6.4. Call HTTP endpoints

~~~bash
curl -i http://127.0.0.1:18080/health/live
curl -i http://127.0.0.1:18080/health/ready
curl -i http://127.0.0.1:18080/version
~~~

In PowerShell, if `curl` aliases `Invoke-WebRequest`, use `curl.exe`. Expected summary once ready:

~~~text
GET /health/live  -> HTTP 200, alive
GET /health/ready -> HTTP 200, ready
GET /version      -> HTTP 200, 1.0.0
~~~

This is an **interpreted summary**, not exact raw `curl -i` output (which includes status lines, headers, and bodies).

### 6.5. Read Docker healthcheck logs

~~~bash
docker inspect graceful-v1 \
  --format '{{json .State.Health.Log}}'
~~~

Output lists recent probe attempts and exit codes. During slow startup, early probes may return 503, yet `--start-period` governs how those failures count. Once one passes, health becomes `healthy`.

Never paste full production container health logs containing sensitive info into public tickets.

## 7. Lab B — Observe graceful shutdown and in-flight requests

### 7.1. Open two terminals

**Terminal A:** once `graceful-v1` is healthy, send a ~6-second request:

~~~bash
curl -v http://127.0.0.1:18080/work
~~~

**Terminal B:** after seeing the request start yet **before it finishes**, run:

~~~bash
docker stop --time 25 graceful-v1
docker logs --tail 30 graceful-v1
~~~

Avoid deleting the container or running `docker kill`; the goal is observing graceful shutdown signals.

Normally, logs show:

~~~text
signal=SIGTERM readiness=false active=1
graceful-exit active=0
~~~

And Terminal A receives `work-complete-1.0.0` before the container exits. **Not an absolute guarantee**, because Docker host port-forwarding, client timeouts, or proxies can close connections during teardown; the lab proves the app **waits for in-flight requests**, rather than simulating a full production LB.

### 7.2. What if a request runs too long?

The demo app bounds drain duration, and Docker enforces a 25-second stop timeout. If requests/connections fail to finish before the deadline, the app exits non-zero or Docker sends `SIGKILL`.

In production, determine:

- p95/p99 and maximum request latency.
- Time needed for the load balancer to pull an endpoint from rotation.
- Timeouts across clients, ingress/proxies, apps, and Docker/orchestrators.
- Which operations are idempotent and safe to retry.
- How long-lived WebSockets/streams/queue jobs are handled.

**Raising timeouts does not guarantee zero lost requests.** Application design must explicitly handle cancellation, handoff, and confirmation.

### 7.3. Comparing `SIGTERM` and `SIGKILL`

~~~bash
# SIGTERM with wait window: gives app a chance to shut down cleanly
docker stop --time 25 graceful-v1

# Conceptual only: direct kill bypasses graceful handlers
# NEVER run against services processing live data.
docker kill --signal=SIGKILL CONTAINER_NAME
~~~

The second command is **illustrative only**, not a lab step to execute; replace the placeholder with a disposable container only if testing in an authorized environment.

After stopping, the container remains inspectable:

~~~bash
docker inspect graceful-v1 \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}}'
~~~

`stop` does not delete images or named volumes. Clean container exit also does not prove an external database committed everything; design transactions/acks at the proper layer.

## 8. Health status is not a self-healing policy

### 8.1. Unhealthy yet still running

Suppose `/health/ready` returns 503 past the retry limit. Docker marks the container `unhealthy` while PID 1 continues running.

~~~bash
docker ps --format 'table {{.Names}}\t{{.Status}}'
docker inspect CONTAINER_NAME \
  --format '{{json .State.Health}}'
~~~

Do not expect Docker to auto-restart it. If the process stays alive with stuck logic, `--restart=always` does not trigger on healthcheck failures because restart policies govern **process/container exits**.

### 8.2. Why shouldn't you blindly "restart if unhealthy"?

A DB-dependent readiness probe returns 503 during a database upgrade. Restarting a hundred containers simply because the shared dependency slowed down makes things worse:

- Spikes reconnect traffic and cold starts.
- Wipes caches and raises CPU/RAM usage.
- Drops in-flight requests or uncommitted work.
- Triggers restart loops even though the fault lies externally.

Separate policies clearly:

- **Readiness:** remove instance from traffic rotation when needed.
- **Liveness:** consider restarting only when the process truly cannot recover.
- **Startup:** give slow boots adequate time instead of failing early.
- **Restart/repair:** decided by the orchestrator or operations policy, never inferred blindly from a single HTTP status.

A single Docker `HEALTHCHECK` cannot enforce all three policies alone; decide what your probe means and build the consuming system accordingly.

### 8.3. False positives and false negatives

**False positive:** probe returns 200 while core business paths fail—for instance, unconditionally returning `ok` without checking service readiness.

**False negative:** probe is overly sensitive—for instance, a 1-second timeout on an optional dependency marks the app unhealthy even though it can still serve most requests.

Choose timeouts, intervals, retries, and check logic from **service-level objectives**, real metrics, and dependency traits. Avoid infinite retry loops or expensive queries every 1 second.

## 9. Version replacement: a new image never updates running containers automatically

### 9.1. Moving v1 → v2 involves independent steps

1. Build/test image v2 (ideally with CI and scanning).
2. Push v2 to registry with an explicit tag, recording its digest.
3. Pull/create new containers from v2 in the target environment.
4. Wait for real readiness and verify health, `/version`, and logs.
5. Direct router/proxy to send new requests to v2.
6. Mark v1 draining and stop sending new requests to v1.
7. Send stop signal to v1, allowing in-flight drain and cleanup.
8. Retain rollback artifacts/metadata and watch post-rollout metrics.

Orchestrators automate some steps, yet **`docker pull`, `docker restart`, and `docker compose up` do not automatically guarantee all of them**.

### 9.2. Tags, digests, and rollback capability

Mutable tags like `api:latest` can be overwritten, so:

- Use immutable version tags per release policy, such as `api:2.0.0`.
- Record the exact image digest deployed.
- Track commits, test reports, SBOM/scans, and matching runtime configs.
- Never take `docker image ls` showing v2 as proof the running container runs v2.
- Retain v1 or a verified rollback artifact long enough.

Swapping images does not upgrade data inside volumes/databases. When schema migrations break backward compatibility, rolling back the binary alone fails; plan expand/contract schemas, migrations, and backups separately.

### 9.3. Readiness before traffic cutover, graceful stop after cutover

~~~mermaid
sequenceDiagram
    participant CI as CI / Registry
    participant ROUTER as Reverse proxy / LB
    participant V1 as Container v1
    participant V2 as Container v2
    CI->>V2: Deploy image v2
    V2->>V2: Startup, readiness=503
    ROUTER->>V1: New requests continue to v1
    V2->>V2: Ready, probe returns 200
    ROUTER->>V2: Start shifting traffic
    ROUTER->>V1: Stop sending new requests
    V1->>V1: Drain in-flight
    V1->>V1: SIGTERM, bounded cleanup
    Note over V1,V2: v1 exited; v2 verified
~~~

In sound deployments, **routing/draining and stop signals require explicit ordering**, and readiness polling adds latency. Never insert an arbitrary sleep and claim zero downtime; the proxy must actively honor readiness and manage routing safely.

## 10. Lab C — Run v1 and v2 side by side to observe version replacement

This lab runs **two containers on two distinct host loopback ports**. It does not automatically switch traffic for a single production URL; you verify both versions before deciding to cut over.

### 10.1. Build image v2

~~~bash
docker build --progress=plain \
  --build-arg APP_VERSION=2.0.0 \
  -t graceful-lab:2.0.0 .
~~~

Image v1 remains tagged `graceful-lab:1.0.0`. Never overwrite the same tag and call that a rollout strategy.

### 10.2. Launch v2 without colliding on v1's port

~~~bash
docker run -d \
  --name graceful-v2 \
  --stop-timeout=25 \
  -p 127.0.0.1:18081:8080 \
  graceful-lab:2.0.0
~~~

Both containers listen on **8080 internally** while publishing **18080** (v1) and **18081** (v2) on the host, avoiding port conflicts.

If `graceful-v1` was stopped in Lab B, start it again:

~~~bash
docker start graceful-v1
~~~

Run this only if your lab-created v1 container still exists. If deleted, recreate it using Section 6.2; never reuse names of non-lab containers.

### 10.3. Wait for v2 healthy and verify version

~~~bash
docker ps --filter name=graceful-
docker inspect graceful-v2 --format '{{json .State.Health}}'
curl http://127.0.0.1:18080/version
curl http://127.0.0.1:18081/version
~~~

Once both are ready, `/version` outputs `1.0.0` and `2.0.0` respectively. If v2 is `unhealthy`, **do not switch traffic and do not delete v1**; inspect logs, probes, and dependency errors.

You can also inspect status concisely:

~~~bash
docker inspect graceful-v2 \
  --format 'status={{.State.Status}} health={{.State.Health.Status}}'
~~~

`running, healthy` proves only v2's probe passes; follow up with business tests, metrics, and dependency checks.

### 10.4. What is still missing for zero downtime?

In this lab, clients call `localhost:18080` directly. Even when v2 is healthy on `localhost:18081`, requests to 18080 **do not automatically switch** to 18081. You still need:

- A **reverse proxy/load balancer** offering a stable client endpoint.
- Upstreams for v1/v2 or service discovery supporting route updates.
- Configuration that stops routing to v1 and starts routing to v2 **after confirming readiness**.
- Connection handling letting in-flight requests on v1 finish before stopping v1.
- Error/latency monitoring and rollback readiness.

~~~mermaid
flowchart LR
    USER["Client<br/>stable URL"] --> LB["Reverse proxy / Router"]
    LB -->|"Before cutover"| V1["v1:18080<br/>healthy"]
    LB -->|"After v2 ready"| V2["v2:18081<br/>healthy"]
    V1 -.->|"drain, graceful stop"| OFF["Stop v1"]
~~~

**Never claim these Docker lab commands alone deliver zero-downtime deploys.** They demonstrate **running two versions side by side, verifying health/version, and stopping the old version cleanly**. Traffic-switching infrastructure is outside the lab.

### 10.5. Stop and clean up resources properly

Once finished:

~~~bash
docker stop --time 25 graceful-v1 graceful-v2
docker rm graceful-v1 graceful-v2
~~~

If a container was stopped earlier, Docker notes it is not running; verify via `docker ps -a`. Both image tags remain for further tests; if deleting them later, remove only the demo tags after confirming no containers depend on them.

## 11. Docker Compose: healthy dependencies, `stop_grace_period`, and image updates

### 11.1. Compose waits for a dependency to turn healthy before starting another service

Example `compose.yaml` in the lab directory, **after cleaning up CLI containers** from Section 10 so port 18080 is free:

~~~yaml
services:
  api:
    image: graceful-lab:1.0.0
    ports:
      - "127.0.0.1:18080:8080"
    stop_signal: SIGTERM
    stop_grace_period: 25s
    healthcheck:
      test: ["CMD", "node", "/app/healthcheck.js"]
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 10s
    init: true

  smoke:
    image: node:22-alpine
    depends_on:
      api:
        condition: service_healthy
    command:
      - node
      - -e
      - >-
        const http=require('node:http');
        http.get('http://api:8080/health/ready',res=>{
          console.log('health-response',res.statusCode);
          res.resume();
          process.exitCode=res.statusCode===200?0:1;
        }).on('error',()=>{process.exitCode=1;});
~~~

Meaning:

- Service `healthcheck` can override the image's instruction; here both use the same script.
- `depends_on: condition: service_healthy` tells Compose to **wait until `api` is healthy** before starting dependent services per supported mechanics.
- `stop_signal` and `stop_grace_period` control how Compose/Engine stops containers and how long it waits.
- `init: true` inserts a tiny init process to forward signals and reap children; Node still handles its own `SIGTERM`.
- `smoke` hits `http://api:8080` via internal Compose DNS without using host port 18080.
- The image/Compose HTTP probe hits `api`'s loopback, while `smoke` uses the network service name.

Run:

~~~bash
docker compose config
docker compose up -d api
docker compose ps
docker compose run --rm smoke
docker compose logs --tail 30 api
~~~

Expected result: `smoke` prints `health-response 200` if `api` became and stayed ready. If `api` turned healthy and immediately crashed, `smoke` still fails: **this is not an atomic transaction between health check and request**.

### 11.2. Does `depends_on: service_healthy` keep services always available?

No. It is a **startup gating condition in Compose**, not a continuous controller that:

- Shifts traffic to another replica when `api` turns unhealthy.
- Auto-restarts a running yet unhealthy container.
- Automatically deploys new versions.
- Auto-rolls back images when health drops.

If `api` becomes unhealthy later, you need monitoring, routing policies, intervention runbooks, or an orchestrator with those capabilities.

### 11.3. Compose restart policy differs from healthcheck

You can add:

~~~yaml
restart: unless-stopped
~~~

to control container **exits**. Yet while PID 1 keeps running and probes return 503, that restart policy **is not an automatic unhealthy handler**. A container restarting repeatedly also needs adequate startup grace to avoid premature unhealthy flags.

### 11.4. Is `docker compose up -d --build` zero-downtime?

**Not guaranteed.** On a single-replica Compose service, changing the image/tag/config often makes Compose **stop and recreate the old container**, causing downtime until the new instance becomes healthy.

Even when running:

~~~bash
docker compose up -d --build
docker compose ps
~~~

command completion does not prove clients suffered zero errors during replacement. On supporting Compose versions, `docker compose up --wait` **waits for services to reach running/healthy before returning**, yet does not provide blue-green routing or protect all active requests.

Zero-downtime deploys require multiple instances, readiness-aware routing, connection draining, and ordered rollouts. Multiple replicas sharing a single fixed host port will collide; normally place a proxy/ingress ahead of replicas on an internal network rather than binding the same host port everywhere.

### 11.5. Applying `stop_grace_period` during service replacement

When Compose recreates a service, `stop_grace_period: 25s` gives the app graceful shutdown time, yet **does not ensure the new version is healthy before stopping the old one**. These are two separate requirements:

1. Stop timeout sufficient for v1 to drain.
2. Routing/start-first/readiness ensuring v2 takes traffic at the right moment.

Having only (1) still causes downtime while v2 starts; having only (2) can still cut off v1's active requests if stopped abruptly.

## 12. Blue-green, rolling updates, and rollbacks

### 12.1. Blue-green deployment

**Blue-green** runs two environments/versions in parallel:

- Blue (v1) serves live traffic.
- Green (v2) starts, passes readiness, and passes smoke tests.
- Router shifts traffic to Green.
- Blue drains and stops once stability is confirmed.
- If Green fails, routing flips back to Blue **provided Blue is still running and data stays compatible**.

In Docker Compose, you can run two separate projects/services behind a reverse proxy. Yet **Compose does not orchestrate zero-downtime cutovers** without external proxy/automation logic. Manage DNS/network aliases, ports, health, and endpoints explicitly.

### 12.2. Rolling updates

**Rolling updates** replace replicas in batches while preserving serving capacity as new versions come online. This usually requires an orchestrator with replicas, readiness, routing, update strategies, and rollbacks.

Conceptual example in **Docker Swarm** (not local Compose):

~~~yaml
deploy:
  replicas: 3
  update_config:
    parallelism: 1
    delay: 5s
    order: start-first
    failure_action: rollback
  rollback_config:
    parallelism: 1
    order: stop-first
~~~

This is an **illustrative snippet for a supporting scheduler**, not a standalone runnable `compose.yaml`. `start-first` requires enough capacity to run new replicas alongside old ones; host-mode port publishing or tight resource caps can block parallel starts. Rollout behavior around health/failures depends on Swarm, monitor configuration, traffic acceptance, and the image.

**Never treat a few lines of `update_config` as proof of zero dropped requests.** Real safety requires load balancers, readiness, signal handling, capacity headroom, and load-tested rollouts.

### 12.3. Conditional rollback

Before releasing, preserve:

| Artifact/data | Why it is needed |
|---|---|
| Image tag **and digest** for v1/v2 | Pin exact deployed artifacts, avoiding mutable tags |
| Matching Docker/Compose config versions | Rolling back an image with incompatible new config fails |
| Database/schema migrations | Binary v1 may break against v2 schemas/data |
| Health/latency/error baselines | Know whether v2 improved or regressed |
| Logs, metrics, traces, and release ID | Troubleshoot failures and verify cutover |
| Reverse-routing procedure | Minimize recovery time if v2 fails |

**Rollback is not always just pulling the old image.** When migrations write incompatible data or alter external dependencies, you need expand/contract schemas, feature flags, backups/restores, or other strategies.

## 13. Healthchecks with dependencies and startup order

### 13.1. Why simple `depends_on` is not enough

In Compose, writing:

~~~yaml
services:
  web:
    depends_on:
      - db
  db:
    image: postgres:17
~~~

makes Compose **create `db` before `web`** in service order. Yet the DB process starting does not mean it accepts connections, finished schemas, or meets app needs.

To wait on health:

~~~yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_USER: example
      POSTGRES_PASSWORD: example-only-not-production
      POSTGRES_DB: app
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U example -d app"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

  web:
    image: YOUR_WEB_IMAGE
    depends_on:
      db:
        condition: service_healthy
~~~

This is a **Compose structural illustration**, not a production config: the sample password is lab-only, and `YOUR_WEB_IMAGE` must be replaced with a real image. Never commit production passwords in YAML; use proper secrets and credential management.

**Limits of `pg_isready`:** it checks whether PostgreSQL accepts connections per its check logic, **not whether schemas/migrations, account privileges, or business queries are ready**. Real apps still need startup logic and retry/backoff for dependencies rather than relying solely on one Compose gate.

### 13.2. Healthchecks do not replace retries

Networks, DNS, databases, and dependencies fluctuate after Compose finishes starting. If an app tries connecting to the DB once and exits on error, `depends_on: service_healthy` still cannot prevent all race conditions or runtime glitches.

Best practices:

1. Use bounded retry/backoff in the app for transient dependency losses.
2. Set `readiness=false` when critical requests cannot be served.
3. Keep non-essential dependencies out of liveness to prevent restart storms.
4. Set proper timeouts so probes do not hang.
5. Track dependency error rates, latency, and queue depth independently.

### 13.3. Migrations and readiness

If a release must run database migrations before serving, clarify:

- Do migrations run in an isolated job/step or inside every replica?
- Are concurrent migrations safe?
- Is the new schema compatible with v1 during blue-green cutovers?
- If migrations fail, how should readiness behave and is rollback possible?

Never let all replicas run breaking migrations concurrently at startup just because healthchecks report unready. Coordinate migration ordering and locking explicitly.

## 14. Observability, monitoring, and incident troubleshooting

### 14.1. Docker-level inspection commands

~~~bash
docker ps -a
docker inspect CONTAINER_NAME \
  --format '{{json .State.Health}}'
docker logs --tail 100 CONTAINER_NAME
docker inspect CONTAINER_NAME \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}}'
docker events --filter container=CONTAINER_NAME
~~~

Use real container names for `CONTAINER_NAME`; `docker events` streams continuously until Ctrl+C. If a container used `--rm`, inspect metadata disappears on exit; for troubleshooting, keep containers or capture logs/metrics before cleanup.

### 14.2. Common symptom matrix

| Symptom | Likely cause | Verification/fix |
|---|---|---|
| Container `running` yet requests fail | App unready, listener wrong port/interface, or dependency down | Check health endpoint, logs, DNS/network, readiness |
| Container `starting` for long | Slow startup, probe failing, mismatched `start-period` | Health logs, startup metrics, verify probe tool exists |
| `unhealthy` yet does not restart | HEALTHCHECK never auto-restarts; main process alive | Separate health status from restart policies, check logs |
| Probe exits 0 despite HTTP 503 | Script ignores HTTP status or masks error with `|| true` | Test exit codes, map HTTP statuses explicitly |
| Probe reports `curl: not found` | Minimal image omits `curl` | Use bundled binary or copy appropriate probe script |
| Probe targets `localhost` for wrong service | Loopback belongs to the probed container | Hit local endpoint properly; reach other services via service DNS |
| 10s start period yet unhealthy early | Slow startup, early healthy pass then fail, small interval/retries | Measure startup, understand start-period failure counting |
| Compose `web` runs before `db` is ready | `depends_on` waited only for started or DB check too weak | `condition: service_healthy` plus app-side retry/backoff |
| `docker stop` drops requests | App exits immediately, signal missed, timeout too short | Exec-form ENTRYPOINT/CMD, SIGTERM handler, drain, stop grace |
| Container requires `SIGKILL` to exit | Hung requests/children, stalled shutdown hook, short timeout | Logs, in-flight requests, deadlines, test SIGTERM |
| Pulled v2 image yet still running v1 code | Existing containers never swap images automatically | Check image ID/digest, recreate container, verify `/version` |
| `compose up` update causes downtime | Recreated before v2 ready or single replica without router | Blue-green/rolling with readiness-aware router and headroom |
| v2 healthy yet receives no traffic | Proxy hasn't shifted routes, port/ingress mismatch | Check upstream mappings, LB config, service discovery |
| Traffic shifted then v2 fails | Shallow smoke test, dependency or schema mismatch | Canary/metrics, business tests, rollback and DB compatibility |
| Healthcheck spikes CPU | Probe too heavy or interval too tight | Profile probe, cut cost/frequency sensibly |
| Healthcheck output leaks secrets | Script prints credentials or sensitive bodies | Scrub sensitive output, rotate leaked credentials |
| 25s stop timeout vs 60s jobs | Deadline mismatched with task duration | Retry/checkpoint, job draining, measured policy tuning |

### 14.3. Layered investigation steps

1. **Right artifact?** Image ID/digest, Dockerfile `HEALTHCHECK` and `STOPSIGNAL`, `/version` endpoint.
2. **Container running?** `.State.Status`, PID 1, exit code, Docker logs.
3. **Can the probe run?** Binary present, URL matches container namespace, timeouts and HTTP mapping accurate.
4. **Ready or merely alive?** Separate `/health/live` from `/health/ready`; inspect dependencies.
5. **Did Compose/orchestrator wait for readiness?** `depends_on`/health behavior, service launch timing, routing.
6. **Before shutdown, was traffic drained?** Router still sending new requests, long-lived connections?
7. **Did the signal reach the right process?** Exec form, shell wrapper, init, `STOPSIGNAL`, and `stop_grace_period`.
8. **Did the app exit within deadline?** In-flight work, queues, transactions, pools, `graceful-exit` logs.
9. **Is release v2 actually serving traffic?** Inspect image ID, `/version`, LB upstreams, metrics.
10. **Is rollback viable?** v1 artifact, configs, schema compatibility, volume data, and route-reversal plan.

### 14.4. Healthchecks are signals, not proof of system safety

Even a proper healthcheck never replaces:

- Unit/integration tests in CI.
- Dependency/image scanning and registry supply-chain checks.
- User-facing metrics, tracing, and alerts.
- Volume backups and controlled database migrations.
- Load testing, graceful-shutdown-under-load tests, and rollback drills.
- Securing endpoints with proper network/firewall/TLS/auth controls.

**Healthy** signals readiness for the probe's narrow criteria, not a certificate of "zero bugs."

## 15. Release checklist for healthchecks and graceful shutdown

Before routing traffic to v2, verify:

- [ ] Image v2 built/tested, clearly identified by tag/digest, and rollback-ready.
- [ ] `HEALTHCHECK` present in runtime image or Compose with existing executable.
- [ ] Probe distinguishes HTTP 200 from 503 with timeouts and accurate exit codes.
- [ ] `start-period`/`interval`/`retries` sized from measured startup times.
- [ ] Readiness reports true only when truly eligible to serve.
- [ ] PID 1 receives stop signals; app handles `SIGTERM` with bounded deadlines.
- [ ] Stop timeout covers expected draining under load.
- [ ] Router/orchestrator knows when to add v2 and drain v1 from upstreams.
- [ ] Capacity headroom exists to run both versions concurrently during rollout when needed.
- [ ] No conflicting published ports, network names, or volume access.
- [ ] Database schemas/migrations stay compatible with rollback plans.
- [ ] Verified in-flight requests, job queues, and long-lived connections.
- [ ] Metrics, health, HTTP errors, and latency monitored post-cutover.
- [ ] Zero credentials or sensitive data in healthcheck output/logs.
- [ ] Runbook in place if v2 fails readiness and traffic must stay on v1.

These items describe an **operational target**; no single Docker command fulfills all of them.

## 16. Case exercise and self-check questions

**Scenario:** A Java API exposes `/health` returning 200 right when the web server opens its port, yet needs another 20 seconds to connect to the database and load data. Its Dockerfile sets `HEALTHCHECK --interval=5s --retries=2` with no start period. CI releases v2 via `docker compose up -d --build` on one replica; v1 stops immediately and users experience ~15 seconds of failed requests. When stopping v1, a shell entrypoint script fails to forward `SIGTERM` to the JVM, forcing Docker to send `SIGKILL`. Operations wants zero interruption without corrupting database records.

### 16.1. Practice tasks

| Step | Evidence to collect | Question to explain |
|---|---|---|
| 1 | Diagram startup → ready → serving → draining → stopped | How does `running` differ from `healthy`/`ready`? |
| 2 | Design `/health/live` and `/health/ready` | Why is a single static-200 endpoint insufficient? |
| 3 | Configure `--start-period`, timeout, and retries | How does startup grace differ from delaying probes? |
| 4 | Write a health script with accurate exit codes | Why must HTTP 503 lead to probe failure? |
| 5 | Run Lab A and inspect `.State.Health` | How do you read `starting`/`healthy`/`unhealthy`? |
| 6 | Send `/work` then run `docker stop --time 25` | How must graceful shutdown handle in-flight work and deadlines? |
| 7 | Compare exec-form CMD vs shell-form | Why do PID 1 and signal forwarding affect graceful shutdown? |
| 8 | Use Compose `depends_on: service_healthy` | What does it help with and what does it **not** do when a dependency turns unhealthy later? |
| 9 | Run v1 and v2 side by side on two host ports | Why does v2 turning healthy not mean traffic has switched? |
| 10 | Design blue-green/rolling with router and rollback | When do you stop v1, and what are schema/volume impacts? |

### 16.2. Self-check questions

- **Does a `running` container mean it is ready to serve?** No; PID 1 can be alive while dependencies or endpoints are unready.
- **Does Docker HEALTHCHECK auto-restart an `unhealthy` container?** Not by default; it tracks health status, not a restart controller.
- **Does `--start-period=20s` delay all probes for 20 seconds?** No; it grants failure grace during startup while probes still run.
- **If a probe gets HTTP 503 yet exits 0, what does Docker see?** Docker records the probe as **passing**; the script maps health wrongly.
- **Does `depends_on: condition: service_healthy` continuously remove unhealthy dependencies from traffic?** No; it is a Compose startup gate, not an LB.
- **Which signal does Docker send first on `docker stop` on Linux?** Normally `SIGTERM` (or configured stop signal), followed by `SIGKILL` after timeout.
- **Why prefer exec-form CMD/ENTRYPOINT?** So the app receives signals directly without an intermediate shell failing to forward them.
- **Does `stop_grace_period: 25s` guarantee zero downtime?** No; it only gives the app shutdown time; v2 readiness and proper routing are still required.
- **Does running v2 on port 18081 automatically replace v1 on 18080?** No; clients/routers must switch routes.
- **Does single-replica `docker compose up -d --build` guarantee start-first?** No; it may stop/recreate and cause downtime.
- **Why should `readiness=false` happen before draining?** To signal upstreams to stop sending new requests, assuming infrastructure honors readiness.
- **Why is rolling back an image not always enough?** Databases/schemas, feature flags, configs, and data may be incompatible with v1.
- **Can overly heavy healthchecks cause outages?** Yes; they add load, false negatives, and resource pressure.
- **What should you do when v2 fails readiness?** Keep v1 serving if possible, check logs/metrics, withhold traffic, fix or roll back cleanly.

**Conclusion:** A Docker version replacement is only truly safe when **healthchecks measure real serving prerequisites, routing honors readiness, the app handles stop signals and drains requests within deadlines, and rollout/rollback plans cover both images and data**. Dockerfiles provide probes and signals, Docker Engine executes health checks and stops, Compose coordinates startup dependencies and service lifecycles, and zero-downtime traffic cutover requires a dedicated orchestrator or reverse proxy. Coordinating these layers cuts startup errors, protects in-flight work during shutdowns, and makes releases verifiable.
