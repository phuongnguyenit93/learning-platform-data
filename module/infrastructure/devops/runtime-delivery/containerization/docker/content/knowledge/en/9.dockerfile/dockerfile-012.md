# HEALTHCHECK and Health Check Configuration

## 1. Why can a running container still be unhealthy?

A container reported as `running` by Docker Engine only means **its initial process is still alive**. It does not prove the application inside is serving requests properly. For instance, an HTTP process may remain alive while no longer accepting connections, a connection pool may be wedged, a critical worker may have died, or the API may be returning constant errors.

Dockerfiles support the **`HEALTHCHECK`** instruction to specify a periodic check executed **inside the container**. Docker Engine uses the results to assign a health label to the container: `starting`, `healthy`, or `unhealthy`. This is an observability signal, **not a self-healing mechanism**.

In the **Dockerfile** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module, understanding `HEALTHCHECK` connects Docker Engine, images, containers, BuildKit, and Compose with deployment, monitoring, resource control, and incident diagnostics.

After completing this lesson, you will be able to:

- Explain the difference between **container lifecycle state** and **application health state**.
- Write `HEALTHCHECK` in valid shell/exec syntax and know when to use `HEALTHCHECK NONE`.
- Design meaningful, lightweight, time-bounded healthcheck commands/endpoints that do not leak secrets.
- Tune `interval`, `timeout`, `retries`, `start-period`, and `start-interval` based on startup/runtime characteristics.
- Observe health status, probe results, and events via `docker ps`, `docker inspect`, and `docker events`.
- Override healthchecks in `docker run`/Compose and understand the limits of `depends_on: condition: service_healthy`.
- Isolate unhealthy apps without confusing `HEALTHCHECK` with restart policies or orchestrators.

## 2. Where does the healthcheck live in Docker architecture?

`HEALTHCHECK` is declared in the **image** by a Dockerfile, or configured/overridden when creating a **container**. Docker Engine schedules the check command inside the container's environment and stores recent results in health metadata. Results surface in Docker CLI output and state-transition events.

```mermaid
flowchart TB
    DF["Dockerfile: HEALTHCHECK CMD ..."] --> B["BuildKit / docker build"]
    B --> IMG["Image containing default healthcheck"]
    IMG --> CT["Container"]
    OV["docker run / Compose: healthcheck override"] --> CT
    D["Docker Engine"] -->|"Schedules and runs probe"| CT
    CT -->|"Exit code + output"| D
    D --> HS["Health status: starting / healthy / unhealthy"]
    HS --> CLI["docker ps / inspect / events"]
    HS --> ORCH["External monitoring or orchestration, if any"]
```

**Key distinctions:**

- `HEALTHCHECK` does not execute **during image build** merely by appearing in a Dockerfile. It is stored as image config and used by the Engine when containers run.
- Probes run inside the **container's environment**: its filesystem, network namespace, runtime tools, and configured user permissions. Thus `127.0.0.1` in an HTTP healthcheck normally refers to **that container itself**, not the host or another container.
- A container launched from an image can **override or disable** the default healthcheck at creation; different containers from the same image can run different healthchecks.
- Without a healthcheck, a container carries no `healthy/unhealthy` status under this mechanism. `running` never automatically means `healthy`.
- Standalone Docker Engine **does not automatically restart a container merely because it is `unhealthy`**. Automatic replacement, load-balancer removal, or alerting requires explicit mechanisms at the application, monitoring, or orchestration layer.

### 2.1 Lifecycle and health are two separate axes

| Docker container lifecycle | Health status | Meaning |
| --- | --- | --- |
| `running` | `starting` | App is being probed, not yet proven healthy or still in startup period |
| `running` | `healthy` | Recent probes succeeded per configured rules |
| `running` | `unhealthy` | Probes failed past threshold; PID 1 may still be running |
| `running` | No health status | Container has no active healthcheck configured |
| `exited` / `dead` | No longer a healthy running container | Process/container stopped; inspect `State` and exit code for cause |

`healthy` only means **the probe succeeded**—it does not guarantee every feature, transaction, dependency, or security requirement of the app is healthy.

## 3. `HEALTHCHECK` syntax in a Dockerfile

There are two main forms:

```dockerfile
# Declare a health check command
HEALTHCHECK [OPTIONS] CMD command

# Disable any healthcheck inherited from the base image
HEALTHCHECK NONE
```

Here `command` is a syntax placeholder, not literal command text. A Dockerfile does not run two lines simultaneously to maintain "two healthchecks"; **only the last healthcheck takes effect** in image config, including `HEALTHCHECK NONE`.

### 3.1 Shell form: convenient for simple conditions

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD curl --fail --silent --show-error --max-time 2 http://127.0.0.1:8080/health || exit 1
```

This illustrates probing an HTTP app on port 8080:

- `curl --fail` returns a non-zero exit code on HTTP error responses (most 4xx/5xx cases).
- `--max-time 2` caps `curl`'s own execution time; `--timeout=3s` caps the **entire healthcheck** enforced by Docker.
- `--silent --show-error` suppresses progress bars during normal runs while preserving error messages.
- `|| exit 1` converts probe failures explicitly into a non-zero exit code.
- Executes via the shell under Linux Dockerfile semantics; the image **must contain both a shell and curl**.

If the image omits `curl` (such as many minimal Alpine images, distroless, or `scratch`), this healthcheck is broken. Never assume a healthcheck works just because `docker build` succeeded.

### 3.2 Exec form: avoiding shell syntax dependencies

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
```

With a JSON array, Docker runs the target program directly without a shell parsing `&&`, `||`, or shell env vars. Requirements: `python` and `/app/healthcheck.py` exist in the image with proper permissions and dependencies.

**Never put** `|| exit 1` inside an exec-form array expecting Docker to interpret shell operators. For conditional logic, encode it inside the check program or invoke a shell explicitly on images that have one.

### 3.3 `HEALTHCHECK NONE` and configuration inheritance

A base image may already define a healthcheck. If a child Dockerfile starts `FROM` that image, its healthcheck configuration is inherited. You can replace it with an app-appropriate healthcheck or disable it:

```dockerfile
FROM some-base-image:verified
HEALTHCHECK NONE
```

`HEALTHCHECK NONE` only **disables healthcheck config on the output image**; it does not stop the app or alter the base image in the registry. It fits when the base healthcheck is unsuitable and you have a clear alternative; never disable healthchecks just to hide an unhealthy application.

### 3.4 One image cannot hold multiple independent healthchecks

If a stage has two `HEALTHCHECK` instructions, Docker uses only the last one (Dockerfile linters typically warn on duplicates). To test multiple conditions, combine checks inside a single healthcheck script or expose a consolidated app endpoint.

Avoid stuffing every non-critical dependency into a single healthcheck so tightly that one minor auxiliary outage flags every container unhealthy across all scenarios.

## 4. Timing options and failure thresholds

Full illustrative syntax:

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --start-period=30s \
            --start-interval=5s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
```

`--start-interval` is supported in newer Docker Engine versions (starting with Docker Engine 25.0); if an older Engine/builder or Dockerfile frontend rejects it, omit it and verify feature support.

| Dockerfile option | Role | How to choose |
| --- | --- | --- |
| `--interval=30s` | Delay between checks during normal operation; scheduled relative to completion of previous check | Fast enough to detect failures without adding significant load |
| `--timeout=3s` | Max duration for one healthcheck run before treating it as failed | Match reasonable probe latency |
| `--retries=3` | Consecutive failures required to transition to `unhealthy` after startup period | Dampens false positives from brief hiccups |
| `--start-period=30s` | Grace window for newly started containers; failures during this window do not count toward threshold normally | Match realistic warm-up time |
| `--start-interval=5s` | Shorter polling interval during `start-period` on supporting versions | Detects fast startup without polling too aggressively once steady |

Common Dockerfile healthcheck defaults are `interval` 30s, `timeout` 30s, `retries` 3, `start-period` 0s; where `start-interval` is supported, its default is typically 5s. Verify exact behavior against your active Engine/Compose versions rather than assuming all installations share identical defaults.

### 4.1 `start-period` is not a pause button skipping all probes

A common misconception is that `start-period=60s` tells Docker to **wait 60 seconds before running the first probe**. Not true: probes still run during this period. Failures during warm-up receive grace handling so the container isn't prematurely marked unhealthy.

Specifically, if **a probe succeeds during `start-period`**, the container is considered started and healthy; subsequent failures begin counting toward the threshold normally even before `start-period` expires. Therefore, never design an endpoint that returns success prematurely and then fails immediately afterward.

### 4.2 `interval` and `timeout` differ

`interval` controls **polling frequency**; `timeout` caps **single-probe execution duration**. Avoid polling every second against an endpoint that runs heavy database queries.

For example, an endpoint responding in 200 ms might use a 20–30s interval and a few seconds' timeout, though optimal values depend on detection targets, system load, and real app behavior. A single failed probe does not prove a lasting outage; `retries` prevents hair-trigger `unhealthy` transitions.

### 4.3 Estimating failure detection time

Suppose the startup period has passed, probes run every ~10 seconds, and `retries=3`. If the app breaks right after a passing probe, Docker must wait for upcoming intervals and record three consecutive failures before marking it `unhealthy`.

Never treat `interval × retries` as an exact SLA: exact failure timing, probe execution time, timeouts, scheduling jitter, prior state, and Engine version all shift real detection time.

## 5. Exit codes, output, and state transitions

### 5.1 Exit code convention

Docker interprets healthcheck command exit codes by convention:

| Exit code | Meaning |
| --- | --- |
| `0` | Probe succeeded; container transitions to or stays `healthy` |
| `1` | Probe failed; Docker increments consecutive failure count |
| `2` | Reserved value, **do not use** in custom healthchecks |

Ensure your healthcheck program explicitly exits **0 on success, 1 on failure**. Never accidentally return the exit code of an unrelated trailing command; for example, a three-line script ending in `echo` may always exit 0 even when the main check failed.

Docker retains a slice of stdout/stderr from recent probes inside health metadata for diagnostics, yet **only a bounded buffer of recent runs** is kept. Never treat healthcheck output as a full application logging system.

### 5.2 Basic state transitions

```mermaid
flowchart TD
    NEW["New running container + healthcheck"] --> ST["starting"]
    ST -->|"Probe succeeds"| HE["healthy"]
    ST -->|"Exceeds failure threshold after start-period"| UN["unhealthy"]
    HE -->|"Reaches consecutive failures"| UN
    UN -->|"Probe succeeds"| HE
    ST -->|"PID 1 exits"| EX["Container exited"]
    HE -->|"PID 1 exits"| EX
    UN -->|"PID 1 exits"| EX
```

A passing probe returns the status to `healthy` and resets the consecutive failure counter. New consecutive failures move it toward `unhealthy` at the configured threshold. PID 1 exiting is a container lifecycle event, not merely a healthcheck state.

### 5.3 Unhealthy does not mean restarted

Docker restart policies (`no`, `on-failure`, `always`, `unless-stopped`) react mainly to **container exit** and lifecycle rules. `HEALTHCHECK` only classifies the health of a running container.

Therefore:

- `unhealthy` **does not cause** standalone Docker Engine to send `SIGTERM` or recreate the container.
- A container with `restart: always` and failing probes can sit in `running (unhealthy)` indefinitely while PID 1 stays alive.
- Restarting/replacing unhealthy containers requires an orchestrator or external supervisor with explicit policy.
- Restarting does not fix bad configs, expired secrets, memory leaks, or business bugs; investigate root causes.

## 6. Designing meaningful healthchecks

A good healthcheck answers **"does this container still meet the minimum conditions to fulfill its role?"** without causing significant side effects.

### 6.1 Check levels

| Check level | Example | What it catches | What it misses |
| --- | --- | --- | --- |
| Process check | `pgrep` or worker PID check | Specific process still exists | Deadlocked process, app returning errors |
| TCP connect | Socket connect `127.0.0.1:8080` | Port open and accepting connections | Wrong HTTP routes, business logic failures |
| HTTP endpoint | `GET /health` returns 200 | HTTP app actually serves a minimal request | Deeper business endpoints might still fail |
| Aggregate readiness | Checks app plus **mandatory** dependencies | Service can serve its active role | Cascading `unhealthy` across services on shared dependency blip |
| Real business transaction | DB write, insert-then-delete record | Catches deeper failures | High resource cost, side effects, extra load and false-error sensitivity |

No single health endpoint fits all systems. For web APIs, an explicit HTTP 200 endpoint is common. For queue workers lacking HTTP, use a script checking worker heartbeats, internal state, or required connections.

### 6.2 Liveness vs. readiness

**Liveness** asks whether a process is alive enough to continue or needs restarting. **Readiness** asks whether an instance **should receive traffic or work right now**. These often differ, for example:

- An API warming up caches may be **alive** yet **not ready** for requests.
- A worker may be running cleanly while paused from pulling new messages for maintenance.
- An optional dependency failure shouldn't necessarily pull the entire service out of load balancing.

Dockerfile `HEALTHCHECK` basically exposes **one health state**, not separate liveness/readiness/startup probes as in some orchestrators. When architecture requires separate readiness traffic gating, use orchestrators, load balancers, or monitoring tools with dedicated endpoints.

### 6.3 Properties of a safe check

Ensure checks are:

1. **Lightweight and fast:** never run migrations, backups, full disk scans, or heavy queries every few seconds.
2. **Side-effect free:** prefer read-only/idempotent checks; never create orders, send emails, or mutate business state.
3. **Clearly bounded by timeouts:** configure timeouts both in the probe tool (when supported) and Docker `--timeout` to avoid hanging.
4. **Independent of external networks when unnecessary:** query `127.0.0.1` inside the container to check the local app; test external dependencies only if they strictly define availability.
5. **Free of secret leaks:** never put passwords/tokens directly in the probe command or output; image config and inspect expose command strings.
6. **Honest about runtime tools (no blind `curl`/`sh`):** use tools actually packaged in the runtime image.
7. **Deliberate with exit codes:** tools/scripts must return 0/1 accurately without swallowing errors.
8. **Aware of network namespaces:** probes execute inside the container, so `localhost` means the container's network namespace.
9. **Safe against thundering herds during outages:** if a shared dependency fails, many containers probe simultaneously; choose sensible intervals and thresholds.

### 6.4 Choosing an HTTP endpoint

A `/health` endpoint for Dockerfile checks should have clear semantics, such as:

- **200** when the HTTP server is working and core components are usable.
- **503** when the app confirms it cannot serve requests.
- No admin authentication required and no config/secrets leaked in responses.
- No expensive deep query per poll; maintain internal status and read it cheaply.
- Restrict endpoint access as needed; never publish a port to the host just so Docker can call it locally inside the container.

## 7. A hands-on HTTP healthcheck Dockerfile

Suppose a simple Python app runs on port 8080. To avoid depending on `curl`, we use the **Python standard library** for both the HTTP server and probe.

### 7.1 File `app.py`

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")
        else:
            self.send_error(404)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

This is a minimal lab HTTP server, not a production app. `0.0.0.0` binds all interfaces inside the container, while the healthcheck connects to `127.0.0.1:8080`.

### 7.2 File `healthcheck.py`

```python
import sys
from urllib import error, request

try:
    with request.urlopen("http://127.0.0.1:8080/health", timeout=1.5) as response:
        sys.exit(0 if response.status == 200 else 1)
except (error.URLError, TimeoutError, OSError):
    sys.exit(1)
```

The script has a single responsibility: call the local endpoint, require status 200, and return exit code 0 or 1. `urlopen` raises exceptions for many HTTP errors, so the script catches URL, timeout, and I/O exceptions.

In real apps, add short non-sensitive diagnostic messages if needed, yet never print tokens or credentials to healthcheck output.

### 7.3 Complete Dockerfile

```dockerfile
FROM python:3.13-slim-bookworm
WORKDIR /app

COPY app.py healthcheck.py ./
USER 65532:65532

EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]

CMD ["python", "/app/app.py"]
```

- The Python base image includes the interpreter needed for the probe.
- `COPY` places both files in `/app`; numeric user `65532` can read default file permissions. This sample app writes no files.
- `EXPOSE` **only documents the intended port** in image metadata; it does not publish host ports.
- `HEALTHCHECK` is stored in image config and runs **after the container starts**.
- `CMD` uses exec form so Python receives runtime signals directly when no other wrapper/init is present.

For supply chain compliance, real pipelines must pick supported base images, verify tags/digests, scan vulnerabilities, enforce permissions, and schedule regular updates. This learning example uses a readable tag without digest pinning.

### 7.4 Build, run, and observe

In a directory containing exactly `Dockerfile`, `app.py`, and `healthcheck.py`:

```bash
docker context show
docker build --pull -t health-http-012:demo .
docker run -d --name health-http-012 -p 127.0.0.1:8080:8080 health-http-012:demo
docker ps --filter name=health-http-012
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' health-http-012
```

Host port 8080 must be free; with a remote Engine, published ports live on the daemon host, not automatically on your CLI laptop. Omit `-p ...` if you only want to observe internal Docker Engine health checks without calling HTTP from the host.

`docker inspect` initially reports `running starting`, then after passing probes transitions to `running healthy`. Because probes are scheduled by interval/start-period, the immediate initial check won't necessarily show `healthy`.

Inspect recent probe runs:

```bash
docker inspect --format '{{json .State.Health}}' health-http-012
docker logs --tail 50 health-http-012
```

`State.Health.Log` contains fields like `Start`, `End`, `ExitCode`, and `Output` for recent healthchecks. `docker logs` shows application output and **does not replace** probe logs in health metadata.

Clean up container:

```bash
docker rm -f health-http-012
```

Image `health-http-012:demo` remains; remove it only when no longer needed. Never run `docker system prune` for a small lab.

## 8. Hands-on transition: `starting` → `unhealthy` → `healthy`

This lab runs a container executing `sleep`, where health depends on the presence of `/tmp/ready`. The purpose is observing the state machine—**not designing a production healthcheck**.

### Step 1 — Test Dockerfile

In a **dedicated lab directory**, create `Dockerfile`:

```dockerfile
FROM alpine:3.21
HEALTHCHECK --interval=5s --timeout=2s --start-period=5s --retries=2 \
  CMD test -f /tmp/ready || exit 1
CMD ["sleep", "300"]
```

`test` is a built-in shell/utility available in Alpine. The check inspects a file; it needs no curl, networking, or HTTP process.

### Step 2 — Build and start test container

```bash
docker build -t health-lab-012:demo .
docker run -d --name health-lab-012 health-lab-012:demo
docker ps --filter name=health-lab-012
docker inspect --format '{{.State.Health.Status}}' health-lab-012
```

If a container name collides, **never delete non-lab objects**. Rename the lab resource consistently across all commands.

Initially you see `starting`. Once `/tmp/ready` remains missing past the startup window for enough consecutive probes, the status moves to `unhealthy`; the container stays `running` because `sleep 300` has not exited.

### Step 3 — Make the healthcheck pass

```bash
docker exec health-lab-012 touch /tmp/ready
docker inspect --format '{{json .State.Health}}' health-lab-012
```

The new file lives in the container's writable layer. On the next probe run, `test -f /tmp/ready` succeeds and the status transitions to `healthy`. If inspecting immediately after `docker exec` still shows `unhealthy`, the next scheduled probe simply hasn't fired yet.

### Step 4 — Make the probe fail again

```bash
docker exec health-lab-012 rm /tmp/ready
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' health-lab-012
```

After enough consecutive failures, health status returns to `unhealthy`. You see that lifecycle and health status are independent: `running unhealthy` is a valid state.

To watch state-transition events live, open another terminal **before** creating/deleting the file:

```bash
docker events --filter 'type=container' --filter 'container=health-lab-012'
```

The Engine emits events such as `health_status: healthy` or `health_status: unhealthy`. Stop the stream with `Ctrl+C`. Not every consecutive probe emits a transition event: distinguish **individual probe outcomes** from **state-transition events**.

### Step 5 — Clean up experiment

```bash
docker rm -f health-lab-012
```

Deleting the container does not delete pulled/built images. When ready, remove only the lab image if no containers reference it:

```bash
docker image rm health-lab-012:demo
```

Never run `docker volume rm` or prune on a shared Engine to clean up this test; this experiment uses no volumes.

## 9. Observing and diagnosing container health

### 9.1 Docker CLI checks

```bash
docker ps -a
docker inspect --format '{{json .Config.Healthcheck}}' my-container
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' my-container
docker inspect --format '{{json .State.Health.Log}}' my-container
docker logs --tail 100 my-container
```

Replace `my-container` with an actual name or ID. These assume the container **has a healthcheck**. On containers without healthchecks, reading `.State.Health.Status` can error or return meaningless output; inspect full `docker inspect` output or verify `State.Health` exists first.

Explanation:

- `Config.Healthcheck` shows the container's active probe configuration.
- `State.Status` reflects lifecycle (`running`, `exited`...).
- `State.Health.Status` reflects probe health assessment.
- `State.Health.Log` holds recent runs, exit codes, and truncated output.
- `docker logs` provides application evidence; a failed probe does not force the app to print a stack trace to container logs.

### 9.2 Watching `docker events`

```bash
docker events \
  --filter 'type=container' \
  --filter 'container=my-container'
```

Observe `health_status` transitions. This streams from the **Docker daemon the CLI connects to**; across multiple Engines, collect from each source. Docker events and health logs are not long-term persistent stores; retain evidence via dedicated logging/monitoring pipelines.

### 9.3 Common troubleshooting table

| Symptom | Primary possibilities | Verify and fix |
| --- | --- | --- |
| Container `running (unhealthy)` yet PID 1 hasn't exited | Probe failing, app not ready, or wrong check logic | Inspect `State.Health.Log` and app logs; do not assume restart policy is broken |
| `starting` lasts unusually long | Slow startup, failing probes, or mismatched timing | Check `start-period`, `start-interval`, logs, and port status |
| Healthcheck reports `curl: not found` | Runtime image omits curl | Package needed tool appropriately or use an available binary/script |
| HTTP probe gets 404 | Wrong path or app exposes no health endpoint | Verify route, host/port, and health endpoint behavior |
| Probe calls `localhost` yet hits wrong service or fails | Namespace mix-up; app not listening as expected | Check app listening port/IP inside container (`127.0.0.1` vs `0.0.0.0`) |
| Probes repeatedly time out | App hung, CPU/RAM exhausted, endpoint too heavy | Check metrics, probe runtime, lighten probe, tune timing with evidence |
| Container healthy despite API business errors | Endpoint too shallow or hardcoded 200 | Add meaningful readiness checks and business monitoring |
| Container unhealthy due to minor DB outage | Healthcheck depends on too many external parts | Separate mandatory vs. optional dependencies, prevent cascading failures |
| Container unhealthy yet never restarts | Docker Engine does not auto-restart purely on unhealthy | Add supervisor/orchestrator recovery policies if desired |
| Healthcheck works as root yet fails as non-root | File/socket/executable permissions mismatch `USER` | Fix check permissions, mounts, sockets, UID/GID; avoid granting root |
| `docker ps` shows no health status | Image/container lacks healthcheck or wasn't recreated | Check `Config.Healthcheck`, final Dockerfile stage, Compose/run overrides |
| Edited Dockerfile HEALTHCHECK yet old container unchanged | Rebuilding image does not update running containers | Build new image, redeploy/recreate container, verify metadata |
| `docker compose up` reports dependency not healthy | Dependency failed healthcheck or probe broken | Check dependency status/logs, `docker compose config`, fix startup/readiness |
| Resource usage spikes due to healthcheck | Probe polls too fast or does heavy work | Lower frequency/cost, enforce timeouts, monitor resources |

### 9.4 Layer-by-layer root cause isolation

When seeing `unhealthy`, diagnose from outside in:

1. **Right Engine and container?** Check `docker context show` and container ID/name.
2. **Which healthcheck is Docker actually running?** Check `Config.Healthcheck`, not just your local Dockerfile.
3. **Technical probe error or application failure?** Read `State.Health.Log`: missing tool, permission denied, connection refused, timeout, or HTTP 503.
4. **Do app logs corroborate?** Check `docker logs`, metrics, and traces.
5. **Are timings reasonable?** Review startup period, retries, CPU/RAM, network, and warm-up duration.
6. **Do you need to update config and recreate the container?** Edit Dockerfile/Compose, rebuild/apply cleanly, and recreate. Never rely on `docker restart` to pick up new image metadata.
7. **Is data protected?** Never delete volumes or run prune to "fix a healthcheck."

## 10. Configuring HEALTHCHECK via `docker run` and Docker Compose

### 10.1 Overriding at `docker run`

The Docker CLI lets you set healthcheck flags at container creation, e.g.:

```bash
docker run -d --name health-override-012 \
  --health-cmd='test -f /tmp/ready' \
  --health-interval=10s \
  --health-timeout=2s \
  --health-retries=3 \
  alpine:3.21 sleep 300
```

Here the healthcheck is configured **at container creation**, without writing back to `alpine:3.21`. This is for learning; `sleep 300` never creates `/tmp/ready`, so probes will fail until the file is created.

Runtime flags also include `--health-start-period` and on supporting versions `--health-start-interval`. Check `docker run --help` on your installed CLI and Engine compatibility before relying on newer flags.

To disable a healthcheck inherited from an image for a single run:

```bash
docker run --no-healthcheck --rm alpine:3.21 true
```

This illustrates the disable syntax; default Alpine lacks a healthcheck so no behavioral difference shows there. To demonstrate disabling, test against an image that already declares `HEALTHCHECK` and inspect the container config.

### 10.2 Compose healthcheck

Docker Compose provides equivalent configuration:

```yaml
services:
  api:
    image: health-http-012:demo
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "python", "/app/healthcheck.py"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s
```

- `test: ["CMD", ...]` is **Compose** syntax for exec form, distinct from Dockerfile `HEALTHCHECK CMD ["python", ...]`.
- `test: ["CMD-SHELL", "curl ... || exit 1"]` is an option when the runtime image has shell/curl.
- `test: ["NONE"]` disables inherited healthchecks in Compose.
- `restart: unless-stopped` does not mean Docker restarts the container on `unhealthy`.
- `start_interval` is a newer Compose property on supporting versions; avoid adding it if target environments do not yet support it.

Before applying:

```bash
docker compose config
docker compose up -d
docker compose ps
```

Run these only inside a valid Compose project with real images; `up -d` can create/replace real containers, so run only in authorized environments. When changing healthcheck settings in Compose, apply and **recreate containers** so effective healthcheck metadata updates; `docker compose restart` alone does not apply service config edits.

### 10.3 `depends_on: condition: service_healthy`

Compose can wait for a dependency to pass its healthcheck before starting a dependent service when supported by your Compose version:

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: example-only-do-not-use-in-production
      POSTGRES_DB: app
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d app"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: registry.example.com/team/api:1.0
    depends_on:
      db:
        condition: service_healthy
```

This illustrates syntax only—**never deploy this verbatim to production**, as the password is a public sample and the API image is a placeholder. Real apps require secure secret delivery, verified images, and complete service definitions.

**What `service_healthy` does not do:**

- Does not continuously orchestrate replacing instances if the database later turns `unhealthy` after API startup.
- Does not guarantee the database accepts every query or has matching schema; `pg_isready` checks PostgreSQL readiness per that tool's criteria.
- Does not replace bounded retries/backoff in app code when dependencies drop temporarily post-startup.
- Does not prevent business logic bugs or data corruption.

Compose also supports `service_started` and `service_completed_successfully` for other workflows; pick the right semantics instead of abusing healthchecks for migrations or transactions.

## 11. Minimal runtime images, multi-stage builds, and security

### 11.1 Distroless and scratch

Many minimal runtime images omit `/bin/sh`, `curl`, `wget`, `ps`, or Python. A multi-stage Dockerfile can use a full base in the **build stage** while omitting those tools in the **runtime stage**.

This **will fail** in a runtime image lacking shell/curl:

```dockerfile
FROM scratch
COPY --from=build /out/server /server
HEALTHCHECK CMD curl -f http://127.0.0.1:8080/health || exit 1
ENTRYPOINT ["/server"]
```

This is a misconfiguration example. To use `scratch`/distroless properly:

- Have the application binary itself expose a **healthcheck subcommand**, such as `/server healthcheck` returning exit code 0/1 without needing a shell.
- Or intentionally include a statically compiled check binary compatible with target CPU/OS, permissions, and dependencies.
- Consider relying on external orchestrator health probes rather than bloating ultra-minimal images with extra tools.
- Provide CA certificates and filesystem permissions if probes need TLS or files.

Example syntax for a binary supporting a subcommand:

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD ["/server", "healthcheck"]
```

This works only if `/server` actually implements a `healthcheck` subcommand returning proper exit statuses; Docker has no built-in magic understanding of that subcommand.

### 11.2 Healthchecks inherit runtime privileges

If a Dockerfile sets `USER 10001:10001`, the healthcheck runs under that user's environment. Failing to read certificates, open files, or reach sockets can make probes fail even while the main app appears to work.

Never fix probe errors by giving the whole container root. Identify the checked resource, grant minimal read/execute permissions, or adjust the probe.

### 11.3 Never embed secrets in HEALTHCHECK

Never hardcode usernames/passwords, API tokens, or secret connection strings directly on the `HEALTHCHECK` line. Instruction strings appear in image metadata, config history, and `docker inspect`; healthcheck stdout/stderr can also land in `State.Health.Log`.

A good healthcheck normally needs no admin credentials. If checking an authenticated dependency, use secure secret delivery and protect logs; never print secret values on probe failure.

### 11.4 Healthcheck as an operational trade-off

Adding a check binary to a runtime image increases size and attack surface; polling too aggressively adds CPU, network I/O, and log churn. Balance **observability/availability** against **operational overhead**.

BuildKit caching and lean images remain valuable, yet never strip all observability just to save a few megabytes. A tiny image that cannot signal broken containers is far costlier in operations.

## 12. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Docker shows `running`, so the API is healthy." | `running` reflects the main process lifecycle; health needs meaningful probes/metrics. |
| "`unhealthy` triggers auto-restart under `--restart=always`." | Standalone Docker Engine does not restart purely due to `unhealthy`. |
| "`start-period` stops Docker from running checks." | Probes still run; startup failures receive grace handling. |
| "A single failed probe makes the container `unhealthy`." | Depends on `retries` and startup window; the container may previously have been `healthy`. |
| "`HEALTHCHECK` already ran when `docker build` succeeded." | Dockerfile stores config; Engine runs probes when containers run. |
| "`HEALTHCHECK CMD curl ...` works on every image." | Runtime image must contain curl and a compatible shell. |
| "A 200 health endpoint means every feature works." | The probe verifies only its designed conditions, not all business logic. |
| "`localhost` in a healthcheck means the host machine." | `127.0.0.1` inside a container normally refers to that container itself. |
| "Editing the Dockerfile and restarting the container applies changes." | You must build a new image and recreate the container to apply new image metadata. |
| "Compose `depends_on: service_healthy` replaces retries." | It mainly coordinates initial startup order, not mid-run dependency drops. |
| "Healthchecks should run heavy database queries every few seconds." | Probes must be lightweight and meaningful; include only truly mandatory dependencies. |
| "Putting passwords in the probe is fine since only Docker reads it." | Config and output can leak via image metadata, inspect, and logs. |
| "We don't need app logs since we have healthchecks." | Healthchecks provide a status signal; logs/traces/metrics diagnose root causes. |

## 13. Controlled healthcheck implementation workflow

1. **Identify workload role:** web API, worker, database, scheduler, batch job, or other service.
2. **Define what healthy means:** observable rules tied to serviceability without unnecessary dependencies.
3. **Pick a runtime-compatible probe:** available tools, non-root permissions, right network namespace, right path/port.
4. **Enforce clear exit codes:** 0/1; enforce execution timeouts and avoid secret output.
5. **Base timings on measurements:** measure startup time, normal latency, and load; tune interval/timeout/retries/start-period.
6. **Add to Dockerfile or container config:** mind inheritance and Compose/run overrides.
7. **Build and test:** observe `starting`, `healthy`; safely induce a failure to verify `unhealthy` and recovery.
8. **Separate policies:** configure lifecycle restart policies; build separate recovery mechanisms if unhealthy containers must be replaced.
9. **Add monitoring:** alert on sustained `unhealthy`, build metric dashboards, collect app logs and event streams.
10. **Control security and cost:** keep credentials out of images, avoid heavy probes, and update base images per policy.
11. **Roll out cleanly:** when editing probes, rebuild images or apply updated Compose configs and recreate containers properly.
12. **Verify post-deploy:** confirm health status reflects real state without causing restart loops or mass false positives.

## 14. Self-check questions

1. **Does `HEALTHCHECK` replace `CMD`/`ENTRYPOINT`?** No. It defines a periodic external check; the app still starts from `CMD`/`ENTRYPOINT`.
2. **Can a container be `running (unhealthy)`?** Yes. PID 1 stays alive while probes fail past the threshold.
3. **Does a `HEALTHCHECK` instruction in a Dockerfile execute at build time?** No; it is stored in image config for the Engine to run at container runtime.
4. **Which exit codes indicate probe success vs. failure?** 0 for success, 1 for failure; 2 is reserved and should not be used.
5. **Does `--start-period` block probes from executing?** No. It gives grace handling for failures while the app initializes.
6. **What happens if a probe succeeds early during `start-period` and then fails?** Docker can begin counting subsequent failures toward the normal threshold.
7. **How does `--interval` differ from `--timeout`?** One sets polling frequency; the other caps each individual probe's runtime.
8. **Why does `curl -f` fail on distroless images?** Those images typically lack curl/shell; use a script/binary present in the runtime image.
9. **Does `HEALTHCHECK NONE` delete the healthcheck from the upstream base image in the registry?** No. It disables inherited healthcheck config on your output image.
10. **Does standalone Docker Engine auto-restart a container for becoming `unhealthy`?** No. Separate supervision/orchestration is required for automated recovery.
11. **Which `docker inspect` fields show health status and recent check results?** `State.Health.Status` and `State.Health.Log` when a healthcheck is configured.
12. **Does `docker logs` always contain probe results?** No. Inspect `State.Health.Log` and events; application logs are separate.
13. **Does `depends_on: service_healthy` recover an API if the DB drops after startup?** No. Applications need retries/timeouts and/or appropriate orchestration.
14. **Why avoid querying an entire database table every 5 seconds in a healthcheck?** High resource cost, tight coupling, and risk of overloading an already struggling system.
15. **If you edit `HEALTHCHECK` in a Dockerfile and only run `docker restart` on an old container, does it pick up the new probe?** No. Build a new image and deploy/recreate the container with the new config.

**Remember:** `HEALTHCHECK` lets Docker Engine **observe container health** via periodic checks; it neither proves all business functionality works nor auto-heals unhealthy apps. Design probes to be **lightweight, accurate, safe, and time-bounded**, understand `starting/healthy/unhealthy`, and pair them with logs, metrics, restart policies, Compose, or an orchestrator.
