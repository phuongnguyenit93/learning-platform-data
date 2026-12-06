# Waiting for Application Readiness Before Shifting Traffic

A new release is deployed with Docker. The new container appears in `docker ps` as `Up`, yet the application is still loading configuration, initializing its connection pool, checking the database, and warming caches. If the reverse proxy forwards requests at that moment, users may see HTTP 502/503, timeouts, or incorrect results. Another rollout can be even riskier: the new container returns `200 OK` from `/live`, while business endpoints cannot serve requests because mandatory migrations or dependencies are not ready yet.

The challenge is not merely **starting the container**, but **proving the new version is ready to receive traffic, controlling when routes switch, monitoring post-cutover, and keeping a rollback path**. Docker `HEALTHCHECK` can provide a helpful signal, yet not every Docker deployment mode comes with a load balancer that automatically drains unready containers. A successful `docker compose up -d` also does not mean the service meets business criteria.

This lesson belongs to the **Deployment and Recovery** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, applying Docker Engine, image/container, networking, volume, Dockerfile, BuildKit, Compose, resource control, and supply-chain security concepts to design the workflow for **waiting until an application is ready before shifting traffic**.

Learning objectives:

1. Distinguish **process running, startup, liveness, readiness**, and types of health checks.
2. Understand **Docker health states**, `start_period`, `interval`, `timeout`, `retries`, and the limits of `depends_on: condition: service_healthy`.
3. Build an **active readiness gate** before updating reverse proxies, DNS, load balancers, or deployment routing.
4. Apply blue–green, rolling, and canary strategies to match real infrastructure constraints; never claim zero downtime without measuring.
5. Handle in-flight connections, SIGTERM, draining, database migrations, and safe rollbacks.
6. Practice a two-version lab with a gateway switching backends only after both Docker health and HTTP readiness pass.
7. Build a runbook, rollout stop criteria, and recovery verification evidence.

## 1. Why Does `running` Not Mean `ready`?

Docker manages the container process lifecycle; the application has its own **readiness-to-serve** lifecycle.

```text
Image built
   ↓
Container created
   ↓
PID 1 started (running)
   ↓
App initializes config, listeners, caches, dependencies
   ↓
App is ready for business requests (ready)
   ↓
Eligible for load balancer upstream pool
   ↓
Continuous monitoring; can be pulled from upstream if readiness drops
```

A container can be `running` while:

- The HTTP server opened its socket, yet the database connection pool has no connections yet.
- The JVM is warming up and worker threads are not fully initialized.
- The app still needs to read runtime secrets or volume config before serving.
- Service discovery/DNS cannot resolve a dependency yet.
- A mandatory migration has not finished or the schema is incompatible.
- An ML model or search index has not loaded into memory.
- The app serves `/live` while business routes return 503.

**Rule:** `container start` is a process milestone, not the moment to accept user traffic.

## 2. Four Concepts That Must Stay Separate

| Signal | Answers the Question | Example |
| --- | --- | --- |
| Process/running | Is the main PID still running? | `docker inspect .State.Running` |
| Startup progress | Has the app completed initialization steps? | Data init, conditional migrations, cache warm-up |
| Liveness | Can the process still make progress, or is it irrevocably deadlocked? | `GET /live` |
| Readiness | Is this instance currently capable of serving traffic per contract? | `GET /ready` |
| End-to-end service health | Do users traversing ingress actually complete transactions? | Synthetic transaction from outside the load balancer |

A response pair:

```text
/live  → 200 OK
/ready → 503 Service Unavailable
```

**is not a contradiction**. It can be the exact right state during startup: the app is alive, yet not eligible to take requests.

### Docker `HEALTHCHECK` Does Not Provide Three Separate Probe Types

Docker Engine tracks one primary health state per container when `HEALTHCHECK` is configured: `starting`, `healthy`, `unhealthy`. It does not natively separate startup, liveness, and readiness probes with distinct orchestrator semantics. You **can wire `HEALTHCHECK` to `/ready`**, while remembering it remains **a Docker health signal**, not an automatic routing action in every load balancer.

## 3. Responsibility Diagram Across App, Docker, and Router

```mermaid
flowchart TD
    APP["Application process"] --> LIVE["/live: process can make progress"]
    APP --> READY["/ready: can serve requests"]
    READY --> HC["Docker HEALTHCHECK"]
    HC --> STATE["starting / healthy / unhealthy"]
    READY --> GATE["Deployment readiness gate"]
    GATE --> POLICY{"Threshold + dependencies + version met?"}
    POLICY -->|No| HOLD["Keep old route; wait/investigate"]
    POLICY -->|Yes| SWITCH["Update upstream / traffic weights"]
    SWITCH --> SYN["Synthetic tests via real ingress"]
    SYN --> MON["Monitor and roll back if needed"]
```

These layers relate but **do not replace one another**:

- The application must accurately report its ability to serve.
- Docker can execute a health probe inside the container.
- Automation decides when criteria for deploy/cutover are satisfied.
- The router/LB decides where live requests actually go.
- Monitoring verifies outcomes from the client side.

Without a component executing `SWITCH`, Docker reporting `healthy` **does not automatically shift** traffic on a manually configured reverse proxy.

## 4. Designing Meaningful `/live` and `/ready` Endpoints

A common contract:

```text
GET /live  → 200 when the process can make progress
GET /ready → 200 when the instance can serve workload
GET /ready → 503 when the instance cannot serve yet
```

### `/live` Should Be Lightweight and Stable

Do not fail liveness merely because an external database blips for a few seconds if killing/restarting the app will not fix the outage. A liveness check overly coupled to external services can trigger a **restart storm**.

A liveness check can verify:

- The HTTP event loop or worker can handle a request.
- The process is not stuck in a known deadlock.
- Minimal internal components remain functional.

### `/ready` Must Reflect the Real Serving Path

Readiness may require:

- Mandatory internal resources initialized.
- Active database connection pool if every request needs the DB.
- Required datasets/models/indexes loaded.
- API compatibility with the current schema and dependencies.
- Instance is not in drain/shutdown mode.
- Minimum request-processing components meeting thresholds.

Avoid calling **every external dependency** on every single probe. Probing too many downstream services can mark the whole system unready whenever an optional dependency unrelated to core requests degrades.

### Status Codes and Timeouts

- Typically `200` (or `2xx` per policy) indicates ready.
- `503` is standard for not ready.
- Bounded timeouts prevent probes from hanging indefinitely.
- Return intentional errors without leaking credentials, SQL errors, or stack traces.

**The contract must be tested**: the endpoint returns `200` when the app is genuinely ready and fails when a critical dependency is severed.

## 5. Readiness Is Dynamic Throughout the Lifecycle

An instance ready at 10:00 can **lose readiness** at 10:05 due to:

- Severed database connection pool.
- Internal worker queue hitting overload thresholds.
- Application entering drain mode before shutdown.
- Runtime secret/certificate reload failing.
- Required storage/volume losing write access.
- Backend detecting schema incompatibility.

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Ready: startup + dependencies succeed
    Starting --> Failed: startup fails
    Ready --> NotReady: dependency error / overload / drain
    NotReady --> Ready: recovered
    Ready --> Draining: preparing to stop
    NotReady --> Draining: preparing to stop
    Draining --> Stopped: finished or grace expired
```

A **one-shot** readiness gate before cutover does not handle a backend losing readiness later. Production still needs continuous LB health checks, service monitoring, and active traffic-withdrawal/rollback policies.

## 6. What Signal Does Docker `HEALTHCHECK` Provide?

In a Dockerfile you can declare:

```dockerfile
HEALTHCHECK \
  --interval=5s \
  --timeout=2s \
  --start-period=20s \
  --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1).close()"
```

This assumes the image has Python and an HTTP endpoint listening on port 8080. Distroless/scratch images may lack a shell or Python, requiring a small binary health probe or suitable mechanism—**never install arbitrary tooling that widens the production image's attack surface**.

When configured, Docker tracks health state transitions:

```text
starting → healthy → unhealthy → healthy
```

Standard healthcheck exit codes:

- `0`: probe succeeded.
- `1`: probe failed.
- `2`: reserved by Docker healthcheck conventions; do not assign custom meanings to it.

After enough consecutive failures, the state transitions to `unhealthy`. **Docker Engine does not kill or restart a container by default merely because it is `unhealthy`**, nor does it automatically reconfigure external LBs to drop that container.

## 7. Understanding Healthcheck Timing Accurately

| Attribute | Meaning | Common Mistake |
| --- | --- | --- |
| `interval` | Delay between Docker-scheduled probes | Assuming probes run on exact wall-clock seconds |
| `timeout` | Time limit for a single probe execution | Letting the HTTP client hang longer than probe timeout |
| `retries` | Consecutive failures before turning unhealthy | Treating it as total startup attempts |
| `start_period` | Grace window during container startup | Thinking Docker skips probing during this period |
| `start_interval` | Probe cadence during startup on supported Engines | Assuming every Docker Engine/Compose version supports it |

`start_period` **does not pause probing**. During that window, failures are forgiven under grace rules; if a probe **succeeds early**, Docker marks startup complete and subsequent failures count normally.

### Timing Example

```text
T+0s   Container starts; health = starting
T+3s   /ready returns 503
T+6s   /ready returns 503
T+9s   Cache warm-up completes; /ready returns 200
T+9s   Docker transitions health to healthy
T+11s  /ready returns 503 (dependency failure)
T+...  After enough consecutive failures, transitions to unhealthy
```

Key takeaway: if startup has multiple phases and an early probe succeeds before all dependencies are ready, an **overly permissive** `/ready` can cause premature `healthy` status.

**Never tune `start_period`/`retries` to mask an application that violates its readiness contract.**

## 8. Verifying with `docker inspect` and `docker events`

Read-only commands:

```bash
docker ps
docker inspect CONTAINER_NAME --format \
  'status={{.State.Status}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}'
```

Health log:

```bash
docker inspect CONTAINER_NAME --format \
  '{{json .State.Health.Log}}'
```

Watch events:

```bash
docker events \
  --filter container=CONTAINER_NAME
```

Do not dump unfiltered production `docker inspect` output into public CI logs: `.Config.Env`, mounts, and labels can expose internal metadata or secrets.

### Is `healthy` Alone Enough for Cutover?

No. Verify additionally:

- Are you inspecting the **exact right container/version**?
- Does the healthcheck hit `/ready`, or just `test -f /tmp/started`?
- Can ingress actually reach the backend?
- Do the HTTP gateway path and TLS/auth work?
- Are data migrations and dependency contracts compatible?
- Are error rates and latency under real load within thresholds?

A `healthy` container can still cause a reverse proxy to return 502 if the proxy targets the wrong host/port or networking is blocked.

## 9. How Far Does Compose `depends_on: service_healthy` Go?

Example:

```yaml
services:
  database:
    image: postgres:17
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: example/api:1.0
    depends_on:
      database:
        condition: service_healthy
```

This is an **illustrative snippet**, lacking production secrets, volumes, and full Postgres config.

In Docker Compose versions supporting long-form `depends_on`, `condition: service_healthy` tells Compose to wait until the dependency reports healthy before creating/starting the dependent service per tool semantics.

**Important limitations:**

1. It mainly solves **startup dependency ordering**.
2. It does not make the app resilient if the DB fails after startup.
3. It does not perform traffic switching on an external LB.
4. It does not guarantee `api` is ready once `database` is healthy.
5. It does not replace `api`'s own healthcheck/readiness.
6. It is not a multi-host rolling-upgrade orchestrator.
7. `depends_on` semantics differ across tools consuming Compose files, such as Swarm's `docker stack deploy`.

Never abuse `sleep 30` or `depends_on` as proof of business readiness.

## 10. Why Is `docker compose up -d` Not "Deployment Complete"?

`docker compose up -d` returns once Compose finishes creating/starting containers as requested. It **does not prove**:

- The app's HTTP listener is serving requests.
- Migrations/database compatibility succeeded.
- External LBs added the service to upstream pools.
- WebSocket/gRPC/backend traffic works.
- User transactions across ingress succeed.
- Monitoring has observed long enough to catch regressions.

Supported Docker Compose versions offer `docker compose up --wait` and a timeout to wait until services reach running/healthy per tool semantics. That is a useful **startup signal**, yet still does not replace an **end-to-end readiness gate and traffic cutover logic**.

### Watch Out for Command Names

`docker wait` waits for a container to **stop**, not to become **healthy**. Likewise, `docker compose wait` in supported versions waits for containers to exit, not a readiness gate equivalent to `up --wait`.

**Never use `docker wait CONTAINER` to wait for application readiness**: it will block until the application terminates.

## 11. Three Layers to Verify Before Shifting Routes

A deployment flow can require passing all three layers:

| Layer | Evidence |
| --- | --- |
| Container | Running state, exact image ID/digest, no restart loops |
| Instance | `/ready` consistently returns HTTP 200; `/version` confirms right build |
| Network path | Requests from the ingress vantage point reach candidate with valid port/TLS/DNS |

Only once all three pass should automation execute:

```text
Set LB upstream candidate
or
Switch reverse proxy routing
or
Change traffic weights
or
Promote deployment slot
```

**A published port does not mean users are routed there** if a reverse proxy still points to the old backend. Conversely, switching proxy upstreams before the candidate is ready causes errors even if the app would have been ready seconds later.

## 12. Blue–Green Deployment: Separating "Preparation" from "Traffic Shift"

Blue–green runs two environments concurrently:

```mermaid
flowchart LR
    USER["Client"] --> GATEWAY["Gateway / Load balancer"]
    GATEWAY -->|"Before cutover"| BLUE["Blue - currently serving"]
    GATEWAY -. "After readiness gate" .-> GREEN["Green - new version"]
    GREEN --> DEP["Compatible dependencies/database"]
    BLUE --> DEP
    CHECK["Readiness gate + tests"] --> GREEN
    CHECK --> DECISION{"Policy met?"}
    DECISION -->|"Yes"| GATEWAY
    DECISION -->|"No"| KEEP["Keep blue serving"]
```

Sequence:

1. **Blue** continues serving live requests.
2. Deploy **green** without **routing external traffic** to it yet.
3. Green starts, completes initialization, and passes Docker healthchecks.
4. The deployment gate calls `/ready` and business endpoints from a path authorized to reach the candidate.
5. Run smoke tests, compatibility checks, and verify image/version.
6. Perform controlled route/weight switching.
7. Monitor user-facing success, error rate, and latency.
8. Keep blue running long enough to allow rollback if needed.
9. Remove blue only after the observation window and data/rollback verification.

**Blue–green is not automatically zero downtime.** Avoiding disruption depends on the router, replica counts, in-flight connections, data model, and live traffic behavior.

## 13. Rolling Deployment: Readiness Must Participate in Every Step

With multiple replicas, rolling updates replace a batch of instances at a time:

```text
T0: A-old, B-old, C-old  (3 replicas serving)
T1: A-new starts, not ready yet
T2: A-new ready; traffic shifted per policy
T3: A-old drains and stops
T4: B-new proceeds ...
```

Configure **max unavailable**, **surge/overlap capacity**, **batch size**, and **health gates** per the orchestrator actually used. Standalone Docker Compose lacks a dedicated orchestrator's rolling update API/semantics; it may require an external gateway/LB or Compose-project-level blue–green.

### Common Mistakes

- Stopping old before new is ready, reducing capacity.
- Router marking a backend ready solely because its TCP port opened.
- Healthchecks omitting critical dependencies.
- Replacing too many replicas at once, spiking DB connection pools.
- Failing to wait for in-flight requests to finish.
- Rolling back the app after an incompatible DB schema change.

**Mandatory condition:** enough spare capacity must exist for old and new to **coexist** during overlap. If the host lacks CPU/RAM/ports, pick another strategy or schedule a maintenance window.

## 14. Canary Deployment: Shifting a Traffic Slice, Not Just Starting a Container

Canary routes a **percentage of traffic** to the new version—say 5% initially—ramping up under policy as metrics hold.

```text
Clients
  ↓
Traffic router/LB
  ├── Majority → stable release
  └── Small share → canary release
```

Canary makes sense when:

- The traffic router supports weights or cohort routing.
- Metrics are split by version to compare canary vs. stable.
- A readiness gate cleared the canary before it took traffic.
- Traffic volume is high enough to evaluate while bounding blast radius.
- Approved thresholds and rollback triggers exist.

**Docker `HEALTHCHECK` does not create percentage-based canary routing.** Your router/ingress must actually support and be configured for it.

### Metrics to Monitor

- HTTP success rate, 5xx, timeouts.
- p95/p99 latency, queue wait times.
- CPU/memory/OOM/restarts.
- DB errors/connection pool exhaustion.
- Job retries/duplicate processing.
- Business transaction correctness.
- Auth/token/session migration failures.
- Gateway/LB telemetry, not just container telemetry.

## 15. Readiness Gate: Single Check or Stability Window?

An app can return `/ready=200` once and `503` moments later. Two complementary protections exist:

1. **Startup gate:** verifies candidate readiness before cutover.
2. **Continuous health policy:** LB/automation withdraws or reduces traffic if the candidate degrades later.

For critical releases, require `N` consecutive successes or a stability window, for example:

```text
Ready 200 → wait 3s → Ready 200 → wait 3s → Ready 200
→ Proceed to smoke tests and cutover
```

These numbers are examples, not universal standards. Too many probes can load the DB or needlessly delay rollouts. Base policy on SLOs, startup time distributions, and risk.

### Always Enforce an Overall Timeout

Never wait forever:

```text
Candidate not ready by deadline
  → HALT route switch
  → Keep previous version
  → Collect logs/metrics
  → Investigate or roll back candidate resources
```

A pipeline without a deadline can hang indefinitely while holding overlap resources under pressure.

## 16. "Ready" Does Not Mean "Right Version"

An HTTP 200 can come from:

- The old backend due to DNS/proxy caching.
- Another service occupying the port.
- A new container whose image tag still resolved to the old digest.
- A new replica while the gateway still targets an old replica.
- A proxy's `/ready` endpoint rather than the real backend.

Therefore, readiness gates should also verify **identity/version**:

```text
Approved image digest
Git commit/release ID
Instance version/build ID
Target host/port/network
Actual gateway upstream target
```

Use `GET /version` returning a **non-sensitive** release ID, or compare controlled labels/metadata.

**Never expose private Git URLs, signing secrets, credentials, or full environment variables** just to build a `/version` endpoint for health gates.

## 17. Dependency Readiness: Deciding What Is Mandatory

A classification model:

| Dependency | Role | Impact on `/ready` |
| --- | --- | --- |
| Primary DB required for every request | Critical | Fail readiness if unusable |
| Cache with DB fallback | Optional for correctness, critical for performance under load | Decide per SLO/load |
| Metrics collector temporarily unreachable | Not directly on the request path | Usually should not mark app unready |
| Message queue for a queue-only worker | Critical for worker | Worker readiness must check consumer/connection |
| Search index mandatory for search API | Critical for search endpoints | Per-capability/service readiness |
| External analytics/tracking | Non-critical | Should not pull the whole service out of traffic when analytics fails |

**Never run migrations or write business data inside readiness probes.** Probes should be lightweight, bounded by timeout, and safe to repeat frequently.

### Avoiding Readiness Cascading Failures

If every replica runs a heavy DB query every second, healthchecks themselves can overload an already struggling DB. Use cached dependency/connection state, rate limiting, and well-designed failure policies.

## 18. Cutover and In-Flight Connections

Switching a gateway backend does not make existing connections disappear instantaneously.

Traffic types to account for:

- HTTP keep-alive.
- WebSockets.
- gRPC streaming.
- Long-polling.
- Server-Sent Events.
- In-flight DB transactions via API.
- Long file uploads.
- Background jobs / in-flight queue messages.

Depending on the gateway, a route switch typically affects **new requests or new connections**. Existing connections can still target blue; deleting blue immediately resets in-flight user transactions.

### Graceful Drain

Clean withdrawal sequence for an instance:

1. Mark **not ready** or draining in the routing plane.
2. Wait for the LB to stop sending new requests to the instance.
3. Let in-flight requests/jobs finish within a grace budget.
4. Send a controlled stop signal, typically `SIGTERM`.
5. App stops accepting new work and completes in-flight work where feasible.
6. Resort to `SIGKILL` only after an appropriate timeout per runtime policy.
7. Verify data/queue acknowledgments and clean up.

`docker stop` sends the stop signal and waits a timeout before force-killing, with defaults and flags depending on OS/Engine. Compose offers `stop_grace_period` to set the wait before force kill. **Configuring a timeout does not make the app handle `SIGTERM` properly**; PID 1 and application code must support it.

## 19. Dockerfile and PID 1 Impact on Shutdown

For real applications:

```dockerfile
CMD ["node", "server.js"]
```

Exec form runs the application as the main process, receiving signals directly without an intermediate shell wrapper failing to forward them.

In shell form:

```dockerfile
CMD node server.js
```

a shell process can become PID 1 depending on image/Engine semantics. If the shell does not forward signals, graceful shutdown may not occur.

Applications should:

- Handle `SIGTERM`.
- Flip readiness to false before closing or before draining starts.
- Bound in-flight requests with timeouts.
- Stop pulling new jobs and handle ACKs/retries properly.
- Flush logs/state within limits and preserve transactional semantics.

**Never use `STOPSIGNAL SIGKILL` to "stop faster" on a stateful API**; it skips application cleanup.

## 20. Database Migrations and Rollback: The Hardest Boundary

Two versions may run side by side:

```text
Blue API v1  ─┐
              ├── Current database schema
Green API v2 ┘
```

If green runs a destructive migration dropping a column blue still needs **before cutover**, rolling back to blue will fail. Green's `/ready` might return `200`, yet the recovery path is broken.

### Expand–Migrate–Contract

Common workflow:

1. **Expand:** add new schema/fields in a way the old version can still read and write.
2. Deploy code supporting both old and new structures.
3. Backfill/migrate data under control and measure completion.
4. Deploy green; test compatibility against the real schema.
5. Shift traffic only when both runtime and schema gates pass.
6. Observe through the rollback window.
7. **Contract:** remove legacy schema only once no clients or rollback paths rely on it.

Not every schema change can stay 100% backward-compatible. When incompatible changes are unavoidable, schedule maintenance downtime and verified backups/restores.

### Image Rollback Differs from Data Rollback

Switching routes from green back to blue **does not undo database writes** performed while green served traffic. Verify schema compatibility, event formats, queue messages, and whether data written by the new version can be handled by the old version.

## 21. Cutover Control Gate Formula

A decision gate can be expressed conceptually as:

\[
\operatorname{CutoverAllowed} =
  \operatorname{CorrectArtifact}
  \land \operatorname{Running}
  \land \operatorname{Healthy}
  \land \operatorname{ReadyEndpoint}
  \land \operatorname{DependencyCompatible}
  \land \operatorname{IngressReachable}
  \land \operatorname{Approval}
\]

This is a logical policy description, **not a built-in Docker feature**.

Responsibilities often split across tools:

| Gate | Who Enforces It? |
| --- | --- |
| Source/build image digest | CI/CD release pipeline |
| Docker health state | Docker Engine/Compose |
| HTTP readiness from right network | Deployment script/monitoring |
| DB schema compatibility | App release tests/operator |
| Router route/weight switch | LB/ingress/automation |
| User-facing availability | Synthetic monitoring and SLO alerts |
| Rollback decision | Automated policy or operator |

Automation that checks only `docker ps` and switches routes evaluates **just a small slice** of this formula.

## 22. Lab Design: Blue–Green with a Route-Switchable Gateway

This lab uses **Docker Compose on a dedicated test Docker Engine**, requiring no registry account or external reverse proxy. Both the app and gateway use **Python's standard library** to focus cleanly on readiness and cutover.

```mermaid
flowchart LR
    H["Host curl :18100"] --> GW["Gateway :8080"]
    GW -->|"routing/active.txt = blue"| B["blue :8080"]
    GW -. "post-cutover" .-> G["green :8080"]
    HB["Host curl :18101"] --> B
    HG["Host curl :18102"] --> G
    B --> N["Compose bridge network"]
    G --> N
```

Each backend also exposes a port on **the Docker host's loopback** for direct checks:

| Service | Host Port | Internal | Purpose |
| --- | --- | --- | --- |
| `blue` | `127.0.0.1:18101` | `blue:8080` | Current application |
| `green` | `127.0.0.1:18102` | `green:8080` | New candidate |
| `gateway` | `127.0.0.1:18100` | `gateway:8080` | Simulated entry point |
| `routing/active.txt` | Not a port | Read-only bind directory into gateway | Active backend name |

**This is an educational GET-only file-routed proxy, not a production reverse proxy.** It lacks TLS, WebSocket, gRPC, circuit breaking, real LB health ejection, or multi-node distribution. Use Nginx/HAProxy/Envoy or managed LBs in real deployments.

### Prerequisites and Safety Limits

- Run only on an authorized test Docker Engine/VM; **never on a host with production workloads**.
- Ports `18100`, `18101`, `18102` must be free.
- Docker Compose plugin installed and able to pull `python:3.12-alpine`.
- Host filesystem supports atomic rename within the same directory for the route file.
- File creation commands use POSIX shell; adapt file operations on PowerShell/Windows.
- No passwords, production DBs, or real customer data.
- Never mount the Docker socket into the gateway or app.
- The `bridge` network is for local lab use only; standalone Compose **is not multi-host/HA**.
- Publishing on loopback reduces exposure, yet check your Engine version and host firewall; older Engines can differ in how loopback-bound ports behave from adjacent networks. Use an isolated VM for a strict safety boundary.

## 23. Lab Project Structure

Create a new directory:

```text
ready-cutover-lab/
├── compose.yaml
├── Dockerfile.app
├── Dockerfile.gateway
├── app.py
├── gateway.py
├── .dockerignore
└── routing/
    └── active.txt
```

Inside `ready-cutover-lab` on a POSIX shell:

```bash
mkdir -p routing
printf 'blue\n' > routing/active.txt
```

The route file contains **strictly one word**—`blue` or `green`—not an arbitrary URL. The gateway enforces a fixed allowlist to prevent arbitrary upstream routing.

`.dockerignore`:

```dockerignore
.git
.env
.env.*
*.pem
*.key
routing/
__pycache__/
*.pyc
```

**Do not copy the route file into the image:** the directory is bind-mounted read-only so routes can switch without rebuilding the gateway.

## 24. Writing the Backend: `app.py` with Startup Delay and Real Readiness

File `app.py`:

```python
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

COLOR = os.environ.get("APP_COLOR", "unknown")
START_DELAY = float(os.environ.get("START_DELAY_SECONDS", "0"))
STARTED = time.monotonic()


def ready():
    return time.monotonic() - STARTED >= START_DELAY


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, body):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/live":
            self.respond(200, "live\n")
        elif path == "/ready":
            if ready():
                self.respond(200, "ready\n")
            else:
                self.respond(503, "starting\n")
        elif path in ("/", "/version"):
            if not ready():
                self.respond(503, "starting\n")
            elif path == "/version":
                self.respond(200, COLOR + "\n")
            else:
                self.respond(200, "backend=" + COLOR + "\n")
        else:
            self.respond(404, "not found\n")


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print(f"starting {COLOR}; delay={START_DELAY}s", flush=True)
    server.serve_forever()
```

### Why This Example Matters

- The HTTP process **listens immediately** once created.
- `/live` returns `200` even while the app is still starting.
- `/ready` returns `503` until elapsed time exceeds `START_DELAY`.
- `/version` also returns `503` while unready, preventing premature claims of usability.
- Post-startup, `/ready=200` and `/version` returns `blue` or `green`.
- Uses `time.monotonic()` to measure elapsed duration rather than a mutable wall-clock timer.

**Limitations:** the delay is simulated; real apps must measure *actual readiness conditions* (DB, credentials, caches, models) rather than sleeping for fixed seconds. The lab backend lacks full graceful SIGTERM draining and does not handle POSTs or transactions.

## 25. Writing the Gateway: `gateway.py` Routing Only Allowed Backends

File `gateway.py`:

```python
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

ROUTE_FILE = Path("/routing/active.txt")
BACKENDS = {"blue": "blue", "green": "green"}


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, body, backend="none"):
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Selected-Backend", backend)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path not in ("/", "/version"):
            self.respond(404, b"not found\n")
            return

        try:
            backend = ROUTE_FILE.read_text(encoding="utf-8").strip()
        except OSError:
            self.respond(503, b"route unavailable\n")
            return

        if backend not in BACKENDS:
            self.respond(503, b"invalid backend\n")
            return

        url = f"http://{BACKENDS[backend]}:8080{path}"

        try:
            with urlopen(url, timeout=2) as response:
                code = response.status
                body = response.read(4096)
        except HTTPError as exc:
            code = exc.code
            body = exc.read(4096)
        except (URLError, TimeoutError, OSError):
            self.respond(502, b"upstream unavailable\n", backend)
            return

        self.respond(code, body, backend)


if __name__ == "__main__":
    print("gateway listening on 8080", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

### Routing Behavior

- Every GET reads the **backend name from file**.
- Accepts only `blue` or `green`; invalid contents return 503.
- Compose bridge network DNS resolves `blue`/`green` to the service IP.
- Gateway enforces an upstream timeout and returns 502 if unreachable.
- If the upstream returns 503 while starting, the gateway forwards 503.
- `X-Selected-Backend` aids lab verification and is not a security boundary.

**This is not a general-purpose proxy:** it does not forward request bodies/headers, preserve cookies/auth, support HTTPS, handle long-lived connections, or balance load. Production requires a purpose-built, tested proxy.

## 26. Dockerfiles: Packaging Without Root

File `Dockerfile.app`:

```dockerfile
FROM python:3.12-alpine
WORKDIR /srv
COPY app.py ./app.py
USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "app.py"]
```

File `Dockerfile.gateway`:

```dockerfile
FROM python:3.12-alpine
WORKDIR /srv
COPY gateway.py ./gateway.py
USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "gateway.py"]
```

Both images rely solely on Python's standard library. Port 8080 is non-privileged. The gateway needs **read permission on the `/routing` directory**, which the host creates readable for UID `10001` by default; if your umask is overly restrictive, adjust minimal permissions on the **lab directory** rather than running a privileged container.

For production, use an approved base digest, scan images, pin dependencies, and verify multi-platform support. These Dockerfiles are kept simple to test readiness rather than serving as full security-hardening benchmarks.

## 27. Compose File: Three Services, One Bridge Network, and Healthchecks

File `compose.yaml`:

```yaml
name: ready-cutover-lab

services:
  blue:
    image: ready-cutover-app:lab
    build:
      context: .
      dockerfile: Dockerfile.app
    environment:
      APP_COLOR: blue
      START_DELAY_SECONDS: "0"
    ports:
      - "127.0.0.1:18101:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1).close()"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 10s
    networks:
      - cutover

  green:
    image: ready-cutover-app:lab
    environment:
      APP_COLOR: green
      START_DELAY_SECONDS: "25"
    ports:
      - "127.0.0.1:18102:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1).close()"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 35s
    networks:
      - cutover

  gateway:
    build:
      context: .
      dockerfile: Dockerfile.gateway
    ports:
      - "127.0.0.1:18100:8080"
    volumes:
      - type: bind
        source: ./routing
        target: /routing
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      blue:
        condition: service_healthy
    networks:
      - cutover

networks:
  cutover:
    driver: bridge
```

### Explanation

1. `blue` builds from source and is tagged `ready-cutover-app:lab`.
2. `green` uses the **same image binary** with different config, simulating a release candidate with a slow startup. Real blue–green deployments typically use **two different image digests/versions**.
3. Both backends have healthchecks probing `/ready` inside the container.
4. Green has a `start_period` longer than its simulated startup delay to avoid premature `unhealthy` flags.
5. Gateway depends on blue's health **only when Compose starts gateway**; it does not automatically wait on green when routes change.
6. Gateway mounts the `./routing` directory read-only rather than bind-mounting a single file directly.
7. `create_host_path: false` fails if the directory is missing instead of silently creating it on supported Compose runtimes.
8. All ports publish exclusively to host loopback; nothing is Internet-facing.

**Requires a Docker Compose plugin supporting `name`, long-form `depends_on`, healthchecks, and long bind syntax.** If any field is unsupported, check `docker compose version` and `docker compose config` in the lab; never apply unparsed configs in production.

## 28. Lab Step 1: Verify Context, Build, and Start Blue

Inside `ready-cutover-lab`:

```bash
docker context show
docker compose version
docker compose config
```

`docker compose config` may print interpolated environment variables; the lab has no secrets, yet in production **never post full output publicly**.

Build blue and gateway:

```bash
docker compose build blue gateway
```

Start blue and gateway, **without starting green yet**:

```bash
docker compose up -d blue gateway
```

Because gateway uses `depends_on: service_healthy`, supported Compose versions wait for blue to reach healthy before starting gateway. That is a **startup dependency gate**, not automated blue–green orchestration.

Verify:

```bash
docker compose ps
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18101/ready
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18100/version
```

Expected:

```text
ready
blue
```

If gateway fails to come up, inspect `docker compose ps -a`, logs, and health status; never run `docker compose down -v` to "fix" issues.

## 29. Lab Step 2: Start the Candidate Without Shifting Traffic

Create and start green alone:

```bash
docker compose up -d --no-deps green
```

This command **does not touch the route file**, so the gateway continues reading `blue` from `routing/active.txt`.

Immediately afterward, probe green:

```bash
curl --include --max-time 3 \
  http://127.0.0.1:18102/ready
```

During the startup delay, output will look like:

```text
HTTP/1.0 503 Service Unavailable
...
starting
```

If you wait more than 25 seconds before running the command, green will already be ready and return 200. That is not a lab bug: **readiness changes over time**.

### Comparing Liveness and Readiness

```bash
curl --include --max-time 3 http://127.0.0.1:18102/live
curl --include --max-time 3 http://127.0.0.1:18102/ready
```

During startup, `/live` returns 200 while `/ready` returns 503.

### Observing Docker Health State

```bash
docker compose ps -a
```

```bash
docker inspect \
  "$(docker compose ps -q green)" \
  --format \
  'running={{.State.Running}} health={{.State.Health.Status}}'
```

Green uses `start_period: 35s` to illustrate startup grace; early probe success still transitions health to `healthy` before 35 seconds elapse.

**Never switch traffic to green simply because the container is `running` or `/live` returns 200.**

## 30. Lab Step 3: Build a Bounded Readiness Gate

In a POSIX shell, use the following bounded loop to wait until:

- The green container is marked `healthy` by Docker.
- Green directly returns `/ready=200` over host loopback.
- Green returns `/version=green`, confirming the right candidate.
- A deadline of 60 iterations (~1 second sleep between probes plus probe time).

```bash
candidate_id="$(docker compose ps -q green)"

if [ -z "$candidate_id" ]; then
  echo "BLOCK: green container not found" >&2
  exit 1
fi

ready=0
attempt=1

while [ "$attempt" -le 60 ]; do
  health="$(
    docker inspect --format \
      '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
      "$candidate_id" 2>/dev/null || true
  )"

  version="$(
    curl --silent --show-error --fail --max-time 2 \
      http://127.0.0.1:18102/version 2>/dev/null || true
  )"

  if [ "$health" = "healthy" ] &&
     curl --silent --fail --max-time 2 \
       http://127.0.0.1:18102/ready >/dev/null &&
     [ "$version" = "green" ]; then
    ready=1
    break
  fi

  sleep 1
  attempt=$((attempt + 1))
done

if [ "$ready" -ne 1 ]; then
  echo "BLOCK: green not ready before deadline; keep blue" >&2
  exit 1
fi

echo "PASS: green healthy, ready, expected version"
```

**Note:** run this block as a unit in a POSIX shell, not pasted line by line into PowerShell. `exit 1` can close an interactive shell; in CI it intentionally fails the gate.

### Scenarios Where You Must Keep Blue

- Green is not healthy by the deadline.
- `/ready` returns 503, times out, or refuses connection.
- `/version` returns `blue` or an unexpected release ID.
- `docker inspect` cannot access the right container/daemon.
- Green is in a restart loop causing flapping status.
- Release dependency/migration gates have not passed.

**Fail closed:** if the gate does not pass, do not modify `routing/active.txt`.

## 31. Lab Step 4: Execute an Atomic Route Switch

Only after the readiness gate PASSES, from the project directory on a POSIX host:

```bash
printf 'green\n' > routing/active.next
mv routing/active.next routing/active.txt
```

The gateway mounts the **entire `routing` directory** and re-opens `active.txt` on every request. On filesystems supporting atomic same-directory renames, `mv` updates the route file **atomically** in the file namespace: new requests see either the old file or the new file, never a half-written string.

**Why not bind-mount `active.txt` directly?** A bind mount pointing to a **single file inode** can keep pointing at the old inode when the host replaces the file via rename; the gateway might never see the update. Mounting the directory and reopening the path ensures updates are observed.

### Verify Immediately After Switching

```bash
curl --include --max-time 3 \
  http://127.0.0.1:18100/version
```

Expected:

```text
HTTP/1.0 200 OK
X-Selected-Backend: green
...
green
```

Another check:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18100/
```

Expected:

```text
backend=green
```

If the route file says `green` yet the gateway still returns `blue`, verify the mount is a **directory**, the file was renamed to the right path, and requests hit the right gateway port/context.

## 32. Lab Step 5: Verify Through the Gateway, Not Just the Backend

A pre-cutover readiness gate proves the candidate can serve along the **candidate check path**. Post-cutover, you must prove the **user path** works too.

Probe repeatedly:

```bash
for attempt in 1 2 3 4 5; do
  observed="$(
    curl --silent --show-error --fail --max-time 3 \
      http://127.0.0.1:18100/version
  )" || exit 1

  if [ "$observed" != "green" ]; then
    echo "FAIL: gateway returned unexpected version" >&2
    exit 1
  fi
done

echo "PASS: gateway routed five checks to green"
```

This is only a **tiny smoke test**. It does not measure p99 latency, session persistence, POST transactions, load, request drops between probes, or WebSocket behavior.

### Evidence to Record

- Deployed commit/image digest.
- Green's Docker health status and readiness timestamp.
- `/ready` and `/version` results before switching.
- Route switch timestamp.
- Post-switch probe results through the gateway.
- Request success/errors and latency per version.
- Proceed vs. rollback decision.

**One `curl` returning 200 does not prove zero downtime.** You need continuous synthetic monitoring/traffic metrics and probe resolution aligned with your SLO.

## 33. Lab Step 6: Roll Back the Route When the New App Fails

Suppose green loses readiness post-cutover. Before stopping any service, verify that route rollback works without rebuilding images:

```bash
printf 'blue\n' > routing/active.next
mv routing/active.next routing/active.txt
```

Verify:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18100/version
```

Expected:

```text
blue
```

Because blue was kept running during the trial window, the gateway can revert to blue immediately for **new requests**. In-flight requests on green may remain incomplete, and if green wrote incompatible schema state, rolling back the route **does not make the data compatible**.

### Optional Negative Test: Simulate Green Outage

**On a lab VM only, after understanding the impact and keeping the rollback path ready:**

```bash
printf 'green\n' > routing/active.next
mv routing/active.next routing/active.txt

docker compose stop green
```

Now the gateway returns `502` because green's upstream is unreachable:

```bash
curl --include --max-time 3 \
  http://127.0.0.1:18100/version
```

Roll back:

```bash
printf 'blue\n' > routing/active.next
mv routing/active.next routing/active.txt
```

Confirm:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18100/version
```

Expect `blue`.

**Never run negative tests in production.** The point is to show that bad cutovers or late failures produce errors requiring rollback—not to claim full zero-downtime resilience.

## 34. Lab Step 7: Observe and Clean Up the Right Project

Gather logs/status:

```bash
docker compose ps -a
docker compose logs --tail 100 blue
docker compose logs --tail 100 green
docker compose logs --tail 100 gateway
```

If green was stopped in the negative test, that state is **intentional**, not Docker auto-ejecting an unhealthy backend from the router. The lab gateway simply follows the route file; it **does not** auto-eject unhealthy upstreams.

Clean up once certain the project is the lab and holds no state you need to keep:

```bash
docker compose down
```

This stops/removes the project's containers and network per Compose semantics; host source files and `routing/` remain intact. `-v` is unnecessary since the lab creates no named volumes—and you should never build the habit of deleting volumes to finish deployments.

**Never run `docker system prune` to clean up a lab** on a shared Engine, and never delete a production proxy or another service's route files.

## 35. Interpreting Lab Results Without Overclaiming

| Observation | Permitted Conclusion |
| --- | --- |
| Green `running`, `/live=200`, `/ready=503` | Process is up, not yet ready |
| Green health `starting` | Docker is in its startup health phase |
| Green health `healthy`, `/ready=200` | Configured probe is passing |
| Gateway still returns blue pre-cutover | Route has not been switched yet |
| Post-rename, gateway `/version=green` | New requests reach green via gateway |
| Stopping green while routed to green → 502 | Lab proxy does not auto-eject unhealthy backends |
| Switching route back to blue → new requests return blue | Basic routing rollback works |
| Blue and green both running | Local overlap capacity exists; does not prove multi-host HA |
| Five probes succeed | Those five probes succeeded; **does not prove zero downtime** |

### Key Lab Limitations

- Blue and green use the **same image** with different env vars, not simulating all version/dependency differences.
- Startup delay simulates a readiness condition without a real DB.
- The gateway does not auto-eject unhealthy backends or split traffic weights.
- Full connection draining and graceful shutdown are absent.
- Running on one Docker host means losing the host loses all services.
- WebSockets, gRPC, TLS, auth, cookies, and POST requests are not covered.
- Renaming the route file teaches **atomic config updates**, not production LB config reloads or active health management.

## 36. What Does Replacing the Lab Gateway with a Production Proxy/LB Require?

In real deployments you may use Nginx, HAProxy, Envoy, a cloud load balancer, or a service mesh. Deployment automation must:

1. **Register the new backend** out of rotation or at weight 0 if supported by the LB.
2. Run readiness checks from the **LB's network** to the backend.
3. Verify app version/digest and TLS/server name/host headers.
4. Apply route/weight updates via API or controlled config reload.
5. Verify the router accepted the new config and reports the upstream healthy.
6. Monitor metrics and real traffic.
7. On failure, revert weights/routes; drain/stop the new version only when safe.
8. Keep the old backend alive through the rollback window.
9. Log audit trails, owners, and decision timestamps.

### Caveats to Keep in Mind

- Some LBs check only TCP connect; configure HTTP readiness when TCP is insufficient.
- Some LBs keep sending requests over existing keep-alive connections; a route switch does not cut every connection instantly.
- DNS cutovers are subject to caching/TTL and are not globally atomic.
- Docker Swarm's ingress routing mesh has its own semantics, distinct from an application HTTP proxy.
- A backend can be healthy inside its container yet unreachable from the LB due to firewalls, TLS, or DNS.
- LBs can poll `/ready` continuously, but this must be explicitly configured—do not assume Docker health state is read automatically.

**Observe from the real traffic network path** instead of only running `curl localhost` on the Docker host.

## 37. Swarm Updates: Limitations of `start-first`

Docker Swarm supports rolling update policies with flags such as:

```bash
docker service update \
  --update-order start-first \
  --update-parallelism 1 \
  --update-delay 10s \
  --update-monitor 30s \
  --update-failure-action rollback \
  SERVICE_NAME
```

This is a **flag template for a real service** that triggers updates/reconciliation; **never run it on production just to test**. When setting these flags, account for Engine/Swarm version, image/version, port mode, resources, and service state.

### What It Can Do

- `start-first`: tries to start the new task before stopping the old task per update policy.
- `parallelism`: caps how many tasks update in a single batch.
- `delay`: pause between update batches per Swarm semantics.
- `monitor`: failure observation window per Swarm update policy.
- `failure-action rollback`: initiates rollback when Swarm detects a failure condition.

### What It Does Not Promise

- `start-first` **does not enforce HTTP readiness gates integrated into traffic routing as strongly as orchestrators built around readiness probes**.
- If a node lacks CPU/RAM, keeping old and new running concurrently can fail.
- Host-mode fixed ports can collide when old and new land on the same node.
- A `Running` task does not mean DB migrations or business APIs are ready.
- Rolling back task images does not roll back database writes.
- Test Swarm routing mesh and external LB behavior with real healthchecks.

For critical services, you still need **application-level readiness, synthetic traffic, monitoring, and a way to throttle/withdraw traffic when needed**.

## 38. Standalone Docker Compose Lacks Native Zero-Downtime Routing

Compose excels at organizing multi-container apps, yet:

```bash
docker compose up -d --build
```

builds and recreates services when image/config changes. If blue already binds a fixed host port, you cannot simply start green on **the same port** without another traffic-routing layer.

Viable approaches:

- Two backends on **different ports** behind a gateway/LB.
- Two Compose projects with distinct names/networks attached to a properly configured external network.
- Reverse-proxy service discovery on a Docker network with proper access controls.
- Another orchestrator/LB infrastructure supporting replicas and rolling releases.
- On a single host lacking overlap capacity, schedule a planned maintenance window.

**`depends_on` does not provide blue–green routing**; it handles only startup ordering.

## 39. When Not to Shift Traffic Even If Healthcheck Reports Healthy

| Scenario | Why You Must Hold the Old Route |
| --- | --- |
| Green returns `/ready=200`, yet `/version` is wrong | Wrong image or config may have been deployed |
| DB schema incompatible with blue or green | Rollback/data correctness is at risk |
| Business smoke test fails | Health endpoint is too shallow |
| Gateway cannot reach candidate | Routing/network/TLS broken |
| Green restarted repeatedly even though currently healthy | Unstable runtime state |
| Memory/CPU near limits during warm-up | Risk of OOM/throttling under traffic |
| Migrations still incomplete | Queries may error or return corrupt data |
| Wrong data volume mounted | `/ready` missed checking the required storage |
| Readiness endpoint leaks secrets | Fix exposure before release |
| Monitoring and rollback route not ready | Blast radius is uncontrolled |
| Blue cannot coexist with green | Capacity/port conflict |
| Release failed security/provenance gates | `healthy` is not supply-chain approval |

**Ready to accept HTTP does not mean policy-approved for release.** Both release gates and runtime gates matter.

## 40. Troubleshooting: Candidate Fails to Reach Readiness

| Symptom | Hypothesis | Verification Action |
| --- | --- | --- |
| Container `Exited` | PID 1 crashed, config/secret error | `docker compose ps -a`, logs, exit code |
| Container `running`, health `starting` too long | Slow startup or `/ready` stuck at 503 | App logs, startup steps, direct probe |
| `unhealthy` before warm-up completes | Wrong `start_period`/probe contract | Timing and startup profile |
| `/live=200`, `/ready=503` | Dependency not ready | Critical DB/queue/cache state |
| `/ready=200` yet gateway returns 502 | Docker DNS/network/port mismatch | Curl from proxy network, route config, logs |
| Health `healthy` yet wrong version | Wrong image/container/port | Digest, environment, `/version` |
| Initially HTTP 200 then 503 | Readiness flapping | Time series, dependency pressure |
| Green healthy yet receives no traffic | Router not switched; weight still 0% | LB config/upstreams/weights |
| Switched yet still returns blue | Cache, wrong gateway, file mount inode | Route config, gateway headers/version |
| 502 after switch | Candidate stopped or proxy timeout | Endpoint health, gateway logs |
| Canary fails only on large payloads | MTU, timeouts, memory, DB locks | End-to-end tracing and load tests |
| Rolled back to blue yet data fails | Schema/event incompatibility | Migration strategy, DB transaction tests |
| Old stopped before new ready | Wrong deployment order | Runbook/automation, batch strategy |
| Healthcheck tool missing | Minimal image lacks shell/curl | Probe binary/runtime support |
| `docker wait` hangs | Wrong semantics: waits for stop | Use readiness polling |
| Compose `--wait` passes yet LB fails | Only checked Docker health | Synthetic ingress probe |

### Minimum Investigation Order

```text
Right Docker context and container/release?
  ↓
Running and health state?
  ↓
/ready from container, then from ingress network?
  ↓
Version/digest and dependencies?
  ↓
Actual gateway config/route/weights?
  ↓
Traffic metrics, logs, and data?
  ↓
Keep old route or roll back before proceeding
```

Never change multiple variables at once—image, schema, proxy, and network—before isolating the failing component.

## 41. Runbook When Cutover Fails

### Scenario

Green was added to upstream, yet the error rate spikes past thresholds.

**Priorities:**

1. Trigger alert/incident and verify the exact release/timestamp.
2. **Reduce or withdraw green traffic** using tested LB/routing controls.
3. Confirm blue remains healthy with sufficient capacity; **do not roll back to blue if blue is also unsafe**.
4. Where possible, keep green isolated from traffic for investigation instead of deleting containers/logs immediately.
5. Check state compatibility, DB writes, in-flight jobs, and migrations before redeploying.
6. Confirm user-facing requests through ingress return within acceptable SLOs.
7. Record image digests, route/weight changes, metrics, traces, and root cause.
8. Only after stabilizing, choose image rollback, hotfix, or re-rollout.

### Stop Conditions and Rollback Signals

Predefine thresholds:

```text
HTTP 5xx rate > error budget
p99 latency breaches threshold over monitoring window
Database transaction failures rise
Unusual spike in queue lag or duplicate messages
OOMKilled or restart loop appears
Candidate /ready flaps
Security policy/identity gate fails
```

These are signal categories; exact thresholds depend on your system's SLO and error tolerance. Never assume every error spike comes from the new release if underlying infrastructure has an independent outage.

## 42. Monitoring Before, During, and After Traffic Shift

| Phase | Signals |
| --- | --- |
| Pre-deploy | Baseline stable image/version, error rate, latency, capacity |
| Candidate startup | Running, Docker health, readiness history, startup latency |
| Candidate gate | Endpoint contract, right digest/version, dependency checks |
| Switch moment | Timestamp, LB config revision, target weights |
| 0–N minutes post-switch | HTTP 5xx, p95/p99 latency, CPU/memory, restarts |
| During rollback window | DB errors, queue lag, downstream latency, business KPIs |
| Draining old | Active connections, drain completion, outstanding jobs |
| Post-release | Sustained SLO, logs, alert integrity, cleanup ownership |

### Each Probe Should Answer Its Specific Question

- `/ready` from inside the container: **does the app consider itself ready**?
- Probe from the proxy network to candidate: **can the router reach the app**?
- Probe through published ingress: **do simulated clients traverse the full path**?
- Synthetic transaction: **does real business logic complete**?
- Per-version metrics: **does green perform as well as blue under live traffic**?

**Never place all probes solely inside the newly deployed container.** If ingress networking or the LB breaks, internal probes will miss the outage.

## 43. Safety and Security Considerations

Deployment mistakes can turn into security incidents:

- Exposing `/ready` to the Internet with stack traces, credentials, or internal topology.
- Granting the gateway access to the Docker socket to auto-discover containers without strict authorization.
- Using `curl -k` in readiness gates, bypassing TLS verification.
- Logging raw secrets in health outputs.
- Using `--privileged` so healthchecks can reach host resources.
- Changing DNS/load balancers via scripts lacking audits or rollbacks.
- Shifting traffic to an artifact that bypassed scanning or signature/provenance policies.
- Deleting the old version before verifying data compatibility.
- Opening all network/public ports to "debug why green isn't ready."
- Giving canary/green overly broad production write credentials prior to approval.

### Good Practices

- Restrict health endpoints to internal networks and appropriate LB auth.
- Use TLS/mTLS where needed and verify certificates along the real path.
- Keep readiness probes read-only—never write data or run migrations.
- Keep CI secrets ephemeral and never bake them into images.
- Never leak secrets in `docker inspect`, CI logs, or status pages.
- Restrict route/weight changes to authorized deployment automation/operators.
- Record immutable release digests and approval decisions.
- Check container memory/CPU and overlap capacity to prevent OOM when traffic shifts.

## 44. Acceptance Checklist Before Shifting Traffic

| Question | Required Evidence |
| --- | --- |
| Is the candidate image the right artifact? | Digest + commit + release ID |
| Did build/security gates pass? | Tests, secret/CVE scans, approvals |
| Is the new container running stably? | Running state, restart count, logs |
| Is readiness separate, not confused with `/live`? | HTTP readiness contract |
| Does the healthcheck use tooling present in the image? | Dockerfile/Compose validation |
| Are startup grace/timeouts reasonable? | Startup profile and logs |
| Does readiness pass from the right network path? | Probe from proxy/LB side |
| Are critical dependencies ready? | DB/queue/cache contract checks |
| Is the schema compatible with blue? | Migration/rollback rehearsal |
| Is the returned version right? | `/version` or release metadata |
| Is capacity enough for both old and new? | CPU/RAM/port/network budgets |
| Does the gateway have a tested switch mechanism? | Route/weight API or config |
| Is there an overall gate timeout? | Pipeline deadline / fail closed |
| Are consecutive stable successes required if appropriate? | Readiness sampling policy |
| Is a connection-draining plan in place? | SIGTERM, grace, LB drain settings |
| Is a fast route rollback available? | Runbook / blue kept alive |
| Are post-switch state/DB writes accounted for? | Expand–contract and recovery plan |
| Are `up -d` and readiness kept distinct? | Deployment automation steps |
| Are user-facing metrics monitored? | External probes, 5xx, latency |
| Are stop criteria clear? | SLO/error budget thresholds |
| Does canary/rolling policy match the tool used? | Router/Swarm/Compose semantics |
| Are probes protected with appropriate auth/TLS? | Endpoint restrictions, cert verification |
| Are owner, timestamp, and audit recorded? | Change ticket and release record |
| Is post-cutover ingress verified? | Synthetic transaction, version |
| Is there an observation window before deleting old? | Monitoring/rollback budget |
| If rolled back, is data still compatible? | DB/event compatibility tests |

**Cutover approval condition:** candidate matches digest, passes startup/readiness and dependency contracts, is reachable from ingress, has capacity, has rollback ready, and is approved. **Release completion condition:** post-cutover monitoring confirms traffic and data behave properly—not just Docker reporting `healthy`.

## 45. Self-Check Questions

1. Why is `docker ps` showing `Up` insufficient to route traffic to an instance?
2. What is the difference between liveness and readiness?
3. Why can `/live=200` and `/ready=503` both be accurate at the same time?
4. How many primary health states does Docker `HEALTHCHECK` track, and what are its limits?
5. Does Docker Engine automatically restart an `unhealthy` container by default?
6. Does `start_period` mean healthchecks are completely skipped during that window?
7. What happens if a healthcheck succeeds early inside `start_period` and later fails?
8. Why should the HTTP client `timeout` be shorter than the healthcheck timeout?
9. Why is `depends_on: condition: service_healthy` not an LB traffic switch?
10. Does a successful `docker compose up -d` prove the HTTP service is ready?
11. Why is `docker wait` not a readiness gate?
12. If Compose supports `up --wait`, what verification does it still omit?
13. How should a readiness endpoint check critical dependencies?
14. Why should migrations never run inside `/ready`?
15. Why can a healthcheck overly dependent on an external DB destabilize the system?
16. How long should blue stay running in a blue–green deployment?
17. What triggers the decision to switch routes in blue–green?
18. Why do rolling updates need overlap capacity?
19. Why can keeping old and new running concurrently cause port conflicts on a single host?
20. What component does a canary deployment need to control traffic weights?
21. Why are per-version metrics required during canary rollouts?
22. Does a one-time readiness gate protect against losing readiness post-cutover?
23. Why is a candidate returning 200 insufficient if the real route still points to blue?
24. How do you prove the right image digest and version are actually answering calls?
25. Why do internal healthchecks not replace external synthetic probes?
26. In the lab, why do blue and green use different host ports?
27. How does the lab simulate readiness, and what are its limitations?
28. Why does the lab gateway accept only `blue` or `green` instead of arbitrary URLs?
29. Why does the gateway mount the `routing/` directory instead of bind-mounting `active.txt` directly?
30. Why rename within the same directory when updating the route file?
31. Why must green pass both Docker health and HTTP `/ready` before cutover?
32. Why check `/version` in addition to `/ready`?
33. Why does the polling gate loop need an overall timeout?
34. When green fails to become ready by the deadline, where should the route stay?
35. After switching, why probe through the gateway?
36. When the gateway returns HTTP 502, what does that show about the router and upstream?
37. Does rolling back the route from green to blue revert database writes?
38. Why should you not delete blue immediately after cutover?
39. What risks do long-lived WebSocket/gRPC connections pose during draining?
40. Does `stop_grace_period` automatically make an app handle `SIGTERM` properly?
41. How do PID 1 and Dockerfile exec form affect shutdown?
42. How does expand–migrate–contract protect rollbacks?
43. Does Docker Swarm `start-first` guarantee an HTTP readiness gate?
44. Why is Swarm update `monitor` not equivalent to validating all business transactions?
45. Does standalone Compose offer native multi-host zero-downtime routing?
46. What causes an LB to return 502 even when Docker reports `healthy`?
47. Why measure CPU/RAM while blue and green coexist?
48. When must a release be blocked even if `/ready=200`?
49. Why must health endpoints never return secrets or stack traces publicly?
50. What evidence must be preserved to investigate a failed cutover?

**Remember:** **Container `running` does not mean application `ready`**. Design `/live` and `/ready` with clear contracts; use Docker `HEALTHCHECK` to observe state, yet **never treat `healthy` or Compose `depends_on` as automatic traffic shifting**. Keep the old version serving, start the new version on a separate path, wait for **exact artifact + healthy + HTTP readiness + dependency/network checks**, and only then switch routes/weights. Post-cutover, **verify via real ingress and monitor SLOs**, maintain a rollback window, drain connections, and protect data with compatible migrations. Never promise zero downtime from a single `curl 200`; **resilience is proven through metrics, tests, and rehearsed rollbacks**.
