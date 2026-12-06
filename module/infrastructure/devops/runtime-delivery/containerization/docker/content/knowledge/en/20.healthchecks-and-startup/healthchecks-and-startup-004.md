# The starting, healthy, and unhealthy states and how to inspect results

A container showing `Up 5 minutes` in `docker ps` does not guarantee the application inside can serve requests. The main process may still be alive while the HTTP server is unresponsive, the database has not finished initializing, or the application is deadlocked processing work. Conversely, a newly created container may be unready during its first few seconds without actually being broken.

Docker **`HEALTHCHECK`** adds another status channel beyond standard lifecycle states. When a healthcheck is configured, Docker tracks `starting`, `healthy`, and `unhealthy`. Operators need to **read status, consecutive failure count, and individual probe results accurately**, while understanding that healthchecks do not automatically replace restart policies, monitoring, or orchestration-level readiness.

This lesson belongs to the **Healthchecks and startup** chapter of the Docker module, connecting Dockerfiles, Docker Engine, Docker Compose, container networking, resources, and operational troubleshooting. Its goal is to design checks matching the behavior you need to observe, interpret states properly, and diagnose unexpected results.

> **Lab environment:** Docker Engine or Docker Desktop using Linux containers, with Docker CLI and permission to build images. Examples use `python:3.13-alpine` with the Python standard library, so **there is no need to install `curl` inside the image**. Names prefixed `health-lab-*` are strictly for exercises. Never alter production service healthchecks for experimentation.

## 1. Two distinct state groups: lifecycle and health

Docker tracks **container lifecycle** (such as `created`, `running`, `paused`, `restarting`, `exited`) and, when a healthcheck is present, an **independent health state**.

| Observation | Question answered | Example |
| --- | --- | --- |
| `.State.Status` | Which lifecycle state is the container in? | `running`, `exited` |
| `.State.Running` | Is the container's main process still running? | `true`, `false` |
| `.State.Health.Status` | How did recent healthchecks evaluate it? | `starting`, `healthy`, `unhealthy` |
| `.State.Health.FailingStreak` | How many counted consecutive healthcheck failures occurred? | `0`, `1`, `2` |
| `.State.Health.Log` | What exit codes and outputs did recent probe runs return? | `ExitCode`, `Output`, `Start`, `End` |

Valid combinations:

- Container `running` and health `starting`: main process is running, not yet confirmed passing by healthcheck.
- Container `running` and health `healthy`: most recent passing probe transitioned health state to healthy.
- Container `running` and health `unhealthy`: main process can still be running even though probes failed past the threshold.
- Container `running` **without a healthcheck**: no healthy/unhealthy conclusion exists; `docker ps` shows only `Up ...` without `(healthy)`.
- Container `exited`: main process stopped; do not judge current availability from stale healthcheck results.

**Do not equate "running" with "ready."** A healthcheck also measures only what the probe actually checks, not a certification that every business feature works.

## 2. Meaning of starting, healthy, and unhealthy

| Health status | Operational meaning | What NOT to infer |
| --- | --- | --- |
| `starting` | Container has a healthcheck configured and is in the pre-confirmation phase, typically right after launch | "Process hasn't started," or "Docker definitely waits the full start-period before running probes" |
| `healthy` | A probe succeeded; healthcheck returned exit code 0 | All external dependencies and business flows are flawless |
| `unhealthy` | Consecutive probe failures reached the `retries` threshold | Container definitely stopped or Docker auto-restarted it |
| No healthcheck / `none` | Image/container has no active healthcheck configured | "Healthy" or "Broken"—it is simply **unchecked** |

When HEALTHCHECK is defined, status begins at `starting`. A **passing** check transitions it to `healthy` whether previously `starting` or `unhealthy`. From `healthy`, a single failure is usually not enough to turn `unhealthy` if `--retries` is greater than 1.

```mermaid
stateDiagram-v2
    [*] --> starting: Container created/started with HEALTHCHECK
    starting --> healthy: Probe exit 0
    starting --> unhealthy: Enough counted failures
    healthy --> unhealthy: Enough consecutive failures
    unhealthy --> healthy: One probe exit 0
    healthy --> healthy: Subsequent probes pass
    unhealthy --> unhealthy: Probes keep failing
    starting --> starting: Probe fails during grace period
```

This diagram shows health state while the container is running; stopping, deleting, or restarting the container belongs to the **container lifecycle**, not a fourth health state.

### 2.1. When there is no HEALTHCHECK

If an image has no HEALTHCHECK and none is supplied at runtime:

```bash
docker run -d --name health-lab-no-check busybox:1.36 sleep 3600
docker ps --filter name=health-lab-no-check
docker inspect --format '{{json .State.Health}}' health-lab-no-check
docker rm -f health-lab-no-check
```

`.State.Health` may be `null`/absent when no healthcheck exists; do not write queries targeting `.State.Health.Status` assuming it always exists. The API schema defines a `none` enum value, yet when using Docker CLI always inspect actual output for your Engine version.

## 3. How does HEALTHCHECK work?

Docker Engine periodically runs a **probe command inside the container**, inspects its exit code, and stores a rolling history of recent results. The probe may call an HTTP endpoint on loopback, test a local socket, or run an application self-check command.

```mermaid
sequenceDiagram
    participant D as Docker Engine
    participant C as Container / Main process
    participant P as HEALTHCHECK process
    D->>C: start container
    D->>D: Health = starting
    loop On each probe interval
      D->>P: Exec probe inside container
      P->>C: Call endpoint or internal check
      C-->>P: Check result
      P-->>D: ExitCode + stdout/stderr
      D->>D: Update Health.Status and FailingStreak
    end
```

**The probe is not the main process:** when the probe command exits with an error code, it **does not cause PID 1 to exit**. While PID 1 keeps running, the container stays `running` even when `unhealthy`. Conversely, a healthcheck does not replace proper signal handling and graceful shutdown in PID 1.

### 3.1. Probe exit codes

| Exit code | Interpretation per Dockerfile reference | Typical outcome |
| --- | --- | --- |
| `0` | Healthcheck succeeded | Health becomes `healthy`, consecutive failure streak resets |
| `1` | Healthcheck failed | Increments counted failure streak; may transition to `unhealthy` |
| `2` | **Reserved** | Do not use in custom healthchecks |
| Other non-zero codes | Probe failed to execute or condition failed per runtime behavior | Inspect `ExitCode` and `Output`; do not blindly assume the app crashed |

**Best practice:** write probes returning `0` when conditions are met and `1` when not met. Catch HTTP/connection errors and enforce timeouts. Avoid probes returning 0 merely because `echo OK` ran, as that tests virtually nothing about the application.

### 3.2. Dockerfile: shell form and exec form

```dockerfile
# Shell form example; requires /bin/sh and curl in the final image.
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD curl --fail --silent http://127.0.0.1:8080/health || exit 1
```

```dockerfile
# Exec form example; the real healthcheck binary must exist in the image.
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD ["my-app", "health"]
```

Shell form uses the container's default shell; exec form invokes the specified binary directly. Minimal images like `scratch` or distroless typically lack `/bin/sh`, `curl`, or Python: you cannot copy a shell-dependent probe from a builder stage and expect a minimal runtime image to run it. Instead, provide a **health subcommand inside the binary itself** or an intentional probe executable.

### 3.3. How is HEALTHCHECK stored in an image?

Dockerfile `HEALTHCHECK` declares **metadata for Docker to evaluate when a container runs**; it does not run probes during `docker build`. A Dockerfile allows **one effective HEALTHCHECK**; if declared multiple times, the last instruction wins. `HEALTHCHECK NONE` disables a healthcheck inherited from a base image.

```dockerfile
FROM example-with-healthcheck:tag
# Do this only when intentionally dropping the base image's healthcheck.
HEALTHCHECK NONE
```

This is a syntax pattern, not a verified existing image. In production, removing a healthcheck eliminates an observability signal; never use `NONE` merely to "clear an unhealthy warning" when the underlying bug remains unfixed.

## 4. Timing parameters and failure thresholds

| HEALTHCHECK option | Default in Dockerfile reference | Effect |
| --- | --- | --- |
| `--interval` | `30s` | Wait between regular probe cycles |
| `--timeout` | `30s` | A probe running longer than this counts as failed |
| `--retries` | `3` | Number of **counted consecutive failures** to mark `unhealthy` |
| `--start-period` | `0s` | Grace period at container start where failures do not count toward threshold (unless already passed) |
| `--start-interval` | `5s` | Probe interval during start-period; requires Docker Engine 25.0+ |

Per the current Dockerfile reference, the first probe runs after one `interval` from container start; during `start-period`, cadence uses `start-interval` when supported. Subsequent runs are scheduled after the previous probe completes; `timeout` bounds a single execution. Never treat `interval × retries` as an **exact wall-clock deadline** to unhealthy: startup time, probe runtime, timeouts, start-period, and runtime scheduling all contribute.

### 4.1. `start-period` does not mean Docker skips checking

`start-period` is a **window where initial failures are excluded from the failure threshold** so the app has time to bootstrap. Probes **still execute** during this phase. Once a probe succeeds inside `start-period`, Docker treats the container as having started successfully and **subsequent consecutive failures count**, even if the remaining `start-period` has not elapsed.

Example `--start-period=20s --retries=3`:

| Logical step | Probe | Health state / counter |
| --- | --- | --- |
| Just started | No result yet | `starting` |
| Inside grace period, never passed yet | Fail | Usually stays `starting`; failures excluded |
| One pass | Exit 0 | `healthy`, consecutive failures reset to 0 |
| Two failures after that pass | Exit 1, exit 1 | Still `healthy` with `retries=3` |
| Third consecutive failure | Exit 1 | Transitions to `unhealthy` |
| Next pass | Exit 0 | Transitions back to `healthy` |

Avoid heavy healthchecks or overly short intervals. A probe must be fast, time-bounded, and avoid generating noticeable DB/HTTP load across hundreds of containers.

### 4.2. Distinguish start-period and start-interval

`--start-period` sets the **grace duration**, whereas `--start-interval` sets the **probe frequency during that window**. Older Docker Engines may not support `start-interval`; verify versions before putting it into shared Dockerfiles/Compose files.

## 5. Complete lab: observe all three states with Python

This lab creates a simple HTTP service: `/health` returns HTTP **503** when `/tmp/health-lab-ready` is missing and HTTP **200** when it exists. Use `docker exec` to create/delete that file to **actively make probes pass or fail** without stopping the main process.

### 5.1. Create the application in a lab directory

In a new directory on a machine with Docker CLI, create `server.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

READY_FILE = Path("/tmp/health-lab-ready")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/health":
            self.send_error(404)
            return

        is_ready = READY_FILE.exists()
        body = b"ready\n" if is_ready else b"not-ready\n"

        self.send_response(200 if is_ready else 503)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print("HTTP server listening on :8080", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

**Note:** `/tmp/health-lab-ready` is purely a simulated **readiness toggle** for studying state transitions. Production apps must inspect real workload-serving conditions rather than checking an empty marker file as "proof of health."

### 5.2. Self-contained Dockerfile probe without curl

Create `Dockerfile` in the same directory:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine
WORKDIR /app
COPY server.py /app/server.py

EXPOSE 8080/tcp

HEALTHCHECK --interval=5s --timeout=2s --start-period=10s --retries=2 \
  CMD python -c "import http.client,sys; c=http.client.HTTPConnection('127.0.0.1',8080,timeout=1); c.request('GET','/health'); sys.exit(0 if c.getresponse().status==200 else 1)"

CMD ["python", "-u", "/app/server.py"]
```

Here the probe uses `http.client` from the **Python standard library** already in the final image. It makes an HTTP call to `127.0.0.1:8080` **inside the container itself**, without needing a published host port. HTTP 200 yields `exit 0`, 503 yields `exit 1`, and connection failures exit non-zero. `timeout=1` in the HTTP client prevents hanging; `HEALTHCHECK --timeout=2s` is Docker's limit.

`--start-period=10s` keeps initial failures out of `retries` during startup. Probe timing differs across environments; **do not expect the state transition at exactly second 10**.

### 5.3. Build and run

```bash
docker build -t health-lab:1 .

docker run -d --name health-lab-app \
  -p 127.0.0.1:18086:8080 \
  health-lab:1

docker ps --filter name=health-lab-app
docker inspect --format 'lifecycle={{.State.Status}} health={{.State.Health.Status}}' health-lab-app
```

Right after creating the container, health status is normally `starting` (if checked before probes determine another state). Depending on host speed or when you run commands, it may already show `unhealthy`; that is normal for the lab.

`-p 127.0.0.1:18086:8080` only opens HTTP access **on host loopback**. The HEALTHCHECK probe still targets container loopback. If host port 18086 is occupied, pick another free port.

### 5.4. Keep the service unready to observe `unhealthy`

Initially `/tmp/health-lab-ready` does not exist, so the endpoint returns 503. Check with:

```bash
# curl -i still prints HTTP 503; omit --fail when intentionally inspecting errors.
curl -i http://127.0.0.1:18086/health

docker ps --filter name=health-lab-app
docker inspect --format \
  'status={{.State.Health.Status}} failing={{.State.Health.FailingStreak}}' \
  health-lab-app
```

After the grace period and **2 counted consecutive failing probes**, status becomes `unhealthy`. The HTTP server process remains `running` and continues returning 503. No memory pressure, process kills, or Docker config edits are needed to observe failures.

### 5.5. Transition from unhealthy to healthy

Inside the demo container (which includes `touch`):

```bash
docker exec health-lab-app touch /tmp/health-lab-ready

# Endpoint can return HTTP 200 immediately; Docker updates health on the next probe.
curl -i http://127.0.0.1:18086/health
docker inspect --format \
  'status={{.State.Health.Status}} failing={{.State.Health.FailingStreak}}' \
  health-lab-app
```

After the next probe succeeds, Docker transitions `unhealthy → healthy` and resets the failure streak to 0. **Notice the timing difference:** the HTTP endpoint returns 200 **before** Docker updates `Health.Status`, because Docker does not re-probe on every user request.

### 5.6. Transition from healthy back to unhealthy

```bash
docker exec health-lab-app rm /tmp/health-lab-ready
curl -i http://127.0.0.1:18086/health

# Observe across a couple of probe cycles.
docker inspect --format \
  'status={{.State.Health.Status}} failing={{.State.Health.FailingStreak}}' \
  health-lab-app
docker ps --filter health=unhealthy
```

The first failing probe after `healthy` usually only raises `FailingStreak` to 1; once 2 consecutive failures occur, status flips to `unhealthy`. Any passing probe later can bring it back to `healthy`.

**Extra check:** recreate the ready file and verify health recovers without `docker restart`. This demonstrates that Docker evaluates **probe responsiveness**, rather than treating `unhealthy` as permanently broken.

## 6. How to read `docker ps` and `docker inspect`

### 6.1. `docker ps` provides summary info

```bash
docker ps --filter name=health-lab-app
docker ps --filter health=starting
docker ps --filter health=healthy
docker ps --filter health=unhealthy

docker ps --format 'table {{.Names}}\t{{.Status}}'
```

For containers with a HEALTHCHECK, the `STATUS` column can show:

```text
Up 20 seconds (health: starting)
Up 2 minutes (healthy)
Up 3 minutes (unhealthy)
```

These are **illustrations**, not output captured from your machine. `Up ...` is lifecycle info; the parenthetical is health. The `health=...` filter helps locate containers needing attention; never assume "absent from the list" proves a container is healthy if it is stopped or lacks a healthcheck.

### 6.2. `docker inspect` is the detailed source

```bash
# Extract just the health status.
docker inspect --format '{{.State.Health.Status}}' health-lab-app

# Inspect the failure streak.
docker inspect --format '{{.State.Health.FailingStreak}}' health-lab-app

# Inspect the full Health object as JSON.
docker inspect --format '{{json .State.Health}}' health-lab-app

# Inspect the probe config applied to the container.
docker inspect --format '{{json .Config.Healthcheck}}' health-lab-app
```

Example **structure** of `.State.Health`:

```json
{
  "Status": "unhealthy",
  "FailingStreak": 2,
  "Log": [
    {
      "Start": "2026-11-30T11:00:00Z",
      "End": "2026-11-30T11:00:00.100000000Z",
      "ExitCode": 1,
      "Output": "example probe output"
    }
  ]
}
```

This JSON illustrates fields only—**not captured logs** or timestamps from your host. Read properties according to their meaning:

| Field | How to interpret | What else to check |
| --- | --- | --- |
| `Status` | Docker's current health evaluation | Correlate with process state and endpoint behavior |
| `FailingStreak` | Number of **counted** consecutive failures | Compare against `retries` and start-period |
| `Log[].Start` | When the probe started | Are probes running at expected intervals? |
| `Log[].End` | When the probe ended | Any timeouts or abnormal latency? |
| `Log[].ExitCode` | Probe exit status | 0 or 1? Missing executable error? |
| `Log[].Output` | Captured stdout/stderr written by probe | Socket, HTTP, or permission error messages? |

Engine retains only **a small number of recent results**, not infinite history. Output is also capped (the Dockerfile reference currently notes roughly the **first 4096 bytes**). Never print credentials, tokens, or sensitive data to probe stdout/stderr because they become visible via `docker inspect` and telemetry collectors.

### 6.3. Inspect recent probe runs

```bash
docker inspect --format '{{json .State.Health.Log}}' health-lab-app

# Compact Go template printing End / ExitCode / Output.
docker inspect --format \
  '{{range .State.Health.Log}}{{println .End .ExitCode .Output}}{{end}}' \
  health-lab-app
```

An empty `Output` does not mean the check failed to run; a probe may return an exit code silently. To investigate, compare `ExitCode`, `Start`/`End` timestamps, whether the app served requests, and relevant logs.

### 6.4. `docker logs` differs from healthcheck logs

`docker logs` mainly reads stdout/stderr **of the container application** saved by the logging driver. In our example, the Python HTTP server may log `GET /health` access lines. Yet probe records like `ExitCode` and `FailingStreak` live in `docker inspect .State.Health`, not necessarily in `docker logs`.

```bash
docker logs --tail 30 health-lab-app
docker inspect --format '{{json .State.Health}}' health-lab-app
```

Use **both** when diagnosing: did the app receive the request and what did it return, and how did Docker interpret the probe into status?

## 7. Watching `health_status` events

Docker Engine emits `health_status` events when health changes, e.g., from `starting` to `unhealthy` or `unhealthy` to `healthy`.

Open a **second terminal** while the lab container is running:

```bash
docker events \
  --filter type=container \
  --filter container=health-lab-app \
  --filter event=health_status
```

In the first terminal, run `docker exec health-lab-app touch /tmp/health-lab-ready` or `rm` to toggle the probe condition. After healthcheck cycles complete, the event terminal displays corresponding transitions. Stop watching with Ctrl+C when finished.

**Events are not permanent logs:** `docker events` is a real-time stream with a bounded buffer. For SLA tracking or historical uptime, send metrics and alerts to a dedicated observability system.

## 8. Why does `unhealthy` not auto-restart a container?

This misconception causes operational surprises:

**Standalone Docker does not automatically restart a container merely because its healthcheck turns `unhealthy`.** Restart policies like `--restart=on-failure`, `always`, or `unless-stopped` govern **container lifecycle and main-process exits**, rather than treating an unhealthy event as an immediate restart trigger.

Example:

```bash
docker run -d --name health-lab-restart \
  --restart unless-stopped \
  health-lab:1

docker inspect --format \
  'status={{.State.Status}} health={{.State.Health.Status}} policy={{.HostConfig.RestartPolicy.Name}}' \
  health-lab-restart
```

The example HTTP server stays running while returning 503. Even after probes mark it `unhealthy`, `RestartPolicy.Name=unless-stopped` does **not** restart the container because the main process has not exited.

With orchestrators (such as Swarm or Kubernetes), replacement policies, readiness/liveness, and self-healing **follow their own rules**. Never blindly carry Docker HEALTHCHECK semantics over to Kubernetes liveness/readiness.

**Recommended approach:** feed health status into monitoring, alerts, load balancers, or policy-driven orchestration. An application may intentionally exit on unrecoverable errors so a restart policy can act, yet that must be deliberate and avoid restart loops that hide root causes.

## 9. Docker Compose: healthcheck and startup ordering

Docker Compose can inherit the image's healthcheck or override it per service:

```yaml
services:
  api:
    build: .
    image: health-lab:1
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import http.client,sys; c=http.client.HTTPConnection('127.0.0.1',8080,timeout=1); c.request('GET','/health'); sys.exit(0 if c.getresponse().status==200 else 1)"
      interval: 5s
      timeout: 2s
      retries: 2
      start_period: 10s

  worker:
    image: busybox:1.36
    command: ["sh", "-c", "echo dependency-ready; sleep 3600"]
    depends_on:
      api:
        condition: service_healthy
```

This example reuses **Section 5's Dockerfile and `server.py`**, not a pre-cloned repository. `api.healthcheck.test` in Compose uses **exec form**, requiring no shell for the probe itself; it produces the same behavior as the image's HEALTHCHECK.

**Key points:**

- Short-form `depends_on` orders startup by default, **without waiting for app readiness**.
- `depends_on: api: condition: service_healthy` requires `api` to become healthy **before starting the dependent worker**.
- If `api` turns `unhealthy` after `worker` is already running, Compose **does not automatically stop or keep restarting `worker`**. Workers must still handle connection errors, retries, and recovery.
- If `api` never reaches healthy, starting `worker` will block or fail; configure healthchecks to match realistic initialization times.

### 9.1. Deliberate Compose practice: unblocking startup

Because `server.py` intentionally stays unready until the marker file exists, start **only `api` first**, create the flag, and then start `worker`:

```bash
docker compose config
docker compose up -d api

# Make API ready.
docker compose exec api touch /tmp/health-lab-ready
docker compose ps

# Once API is healthy, Compose can start the dependent worker.
docker compose up -d worker
docker compose logs worker

docker compose down
```

If you run `docker compose up -d` for **both** while `api` keeps returning 503, Compose has no healthy dependency to satisfy the gate; that demonstrates gating directly. Hence the exercise splits the steps to avoid waiting indefinitely.

In real projects, apps normally **become ready automatically** once initialization finishes, without manual `touch` commands. Compose also supports `condition: service_completed_successfully` for one-off init/migration jobs that exit cleanly, unlike continuous services tracked by HEALTHCHECK.

### 9.2. Inherited and overridden healthchecks

An image's HEALTHCHECK is used by Compose by default unless overridden or disabled on the service. Variations:

```yaml
services:
  api:
    image: health-lab:1
    healthcheck:
      disable: true  # Only after evaluating the impact of losing health signals
```

With Docker CLI, `docker run --no-healthcheck` disables the image's healthcheck for that container. Investigate why an image reports unhealthy before turning checks off; disabling usually **hides symptoms** rather than fixing the application.

## 10. Designing reliable probes

A good probe measures a **meaningful condition** while remaining **light, fast, and free of side effects**:

| Design aspect | Do | Avoid |
| --- | --- | --- |
| Endpoint | Internal `/health`, returning HTTP 200 on clear criteria | Endpoints creating orders or writing real data |
| Address | `127.0.0.1:PORT` inside the container when appropriate | Using Docker host `localhost` thinking it targets the container |
| Timeout | Both in probe client and Docker HEALTHCHECK | Probes waiting indefinitely or for very long durations |
| Tooling | Binary/runtime actually present in final image | Calling `curl` absent from `scratch`/distroless |
| Dependencies | Check what is necessary for the **defined health goal** | Depending on external public APIs so every container fails on Internet blips |
| Output | Short, secret-free, helpful for debugging | Printing tokens, Authorization headers, huge stack traces, or PII |
| Frequency | Balance detection speed with resource cost | Very tight intervals causing load or races |
| Retries | Multiple consecutive checks to filter noise | Marking unhealthy on a single transient timeout unless required |

### 10.1. Liveness and readiness are not identical

**Liveness** asks "is the process still functioning well enough to continue?" **Readiness** asks "should this instance accept new requests right now?" The two questions can yield different answers: an app loading a large dataset may be **alive yet unready**.

Docker HEALTHCHECK defaults to **one health state** per container; it lacks separate liveness and readiness probe objects. Decide which state the probe represents, document it clearly, and configure load balancers/orchestrators with matching semantics.

**Distinction example:** if you only need to verify the event loop still responds, the endpoint need not call the database. If the goal is withholding traffic when the database is down, a readiness probe may check DB connectivity or pool health—while avoiding heavy queries that overwhelm the DB when called across replicas.

### 10.2. Avoid "always green" healthchecks

```dockerfile
# WRONG example: shell echoes ok even if the application is dead.
HEALTHCHECK CMD echo ok
```

A check that always exits 0 reports `healthy` even when the app is not listening on its port, fails HTTP requests, or lost its entire handler pipeline. Such a health status is **more misleading than having no healthcheck at all**.

### 10.3. Slow startups and `start-period`

If an API needs roughly a minute to prepare, `start-period=5s` is too short and marks health `unhealthy` during legitimate initialization. Conversely, an overly long `start-period` delays surfacing genuine startup failures.

Choose parameters from **measured startup times, p95/p99 latency, and workload traits**. Separate failures caused by incomplete startup from failures caused by crashes or bad configuration. A `connection refused` during the first second may be expected; the same error persisting for minutes means something else.

## 11. Common issues table and reading results

| Symptom | Possible cause | Check/fix |
| --- | --- | --- |
| `docker ps` shows `Up` yet app fails | Process alive, does not prove ready | Check `.State.Health`, app logs, and real endpoints |
| Stuck in `starting` forever | Probe never passed, long start-period, probe broken, scheduler lag | Inspect `.State.Health.Log`, timing settings, process state |
| Turns `unhealthy` too early | `start-period` too short or `retries` too low | Measure bootstrap time, tune from data |
| `healthy` yet users still get errors | Probe too shallow, testing only one endpoint | Redefine health contract, add smoke/integration tests |
| `unhealthy` yet Docker does not restart | Restart policy does not trigger on health state alone | Build separate alerting/orchestration/recovery; never assume |
| `ExitCode=127` | Probe command missing or shell not found | Check binaries/shell in **final image** |
| `connection refused` | App not listening on port, wrong address, process error | Check server logs, `0.0.0.0`/`127.0.0.1` binding, and port |
| HTTP 503 while app keeps running | Endpoint reports unready or dependency failing | Check response, readiness logic, upstreams |
| Repeated probe timeouts | Probe too heavy, slow app, tight timeout | Check CPU/memory, latency, and adjust timeouts |
| Health status missing / `null` | Image lacks HEALTHCHECK or it was disabled | Check `.Config.Healthcheck`, `--no-healthcheck`, Compose |
| `docker logs` lacks probe failure details | Probe output is stored in `Health.Log` | Run `docker inspect --format '{{json .State.Health.Log}}'` |
| One failure yet still `healthy` | Below consecutive failure threshold `retries` | Check `FailingStreak`; not a bug |
| Probe works in builder, fails at runtime | Runtime stage lacks curl, shell, CAs, or config files | Test the real final image; match HEALTHCHECK to runtime |
| Flapping healthy/unhealthy | Oscillating endpoint, high load, noisy dependency | Inspect events, probe runtime, choose sensible retries/thresholds |
| Compose worker does not start | `depends_on: condition: service_healthy` not yet met | Check dependency health and init duration |
| Probe fails due to `localhost` | Loopback resolves inside the **probed container** | Use container-local address/port, not host's |

### 11.1. Layered diagnostic workflow

```mermaid
flowchart TD
    A["Container not serving properly"] --> B{"Is PID 1/container still running?"}
    B -->|"No"| C["Inspect exit code, logs, restart policy"]
    B -->|"Yes"| D{"Has HEALTHCHECK?"}
    D -->|"No"| E["Design suitable probe or test endpoint directly"]
    D -->|"Yes"| F["Inspect Status, FailingStreak, Log"]
    F --> G{"What do ExitCode / Output suggest?"}
    G -->|"Command not found"| H["Check tools in final image"]
    G -->|"Connection refused / HTTP error"| I["Check listener, port, readiness, dependency"]
    G -->|"Timeout"| J["Check latency, resources, timeout"]
    H --> K["Fix probe, re-test, and observe"]
    I --> K
    J --> K
```

## 12. Healthchecks, security, and system resources

- **Do not leak sensitive data:** Probe output is stored by Docker in inspect; never print tokens, cookies, or personal data. Avoid embedding secrets directly inside Dockerfile `HEALTHCHECK` instructions because image metadata is readable.
- **Limit resource usage:** An overly frequent healthcheck increases CPU, I/O, log volume, and load on struggling dependencies. Monitor overhead and adjust.
- **Do not publish endpoints unnecessarily:** Probes hitting `127.0.0.1` inside the container usually need no `-p`. If a health endpoint is exposed publicly, enforce appropriate policies.
- **Proper TLS/verification:** If probing over HTTPS, verify the CA trust store; never disable certificate verification just to turn health green.
- **Non-root and minimal runtime:** HEALTHCHECK executes inside the container with its filesystem, user, and available tools. Ensure the probe can access needed files/sockets without requiring root or mounting the Docker socket.
- **No infinite self-restart scripts:** Probes should observe, not silently mutate data or restart processes on every tick. Recovery mechanisms must be separate and bounded.
- **Observe the external path too:** A passing loopback HEALTHCHECK does not prove DNS, firewalls, published ports, load balancers, or external clients work. Monitor from real user vantage points when assessing end-to-end availability.

## 13. Extended practice and self-assessment questions

### 13.1. Exercises

1. Build `health-lab:1` from `server.py` and the Dockerfile in Section 5; run container `health-lab-app`.
2. Right after startup, record `.State.Status` and `.State.Health.Status`. Explain why a container can be `running` while health is still `starting`.
3. While the ready file is absent, observe `curl -i` returning HTTP 503; after enough counted probe failures, inspect `unhealthy` and `FailingStreak`.
4. Create `/tmp/health-lab-ready` via `docker exec`, observe HTTP 200 appearing before or alongside `healthy`, and explain the timing gap.
5. Delete the ready file and confirm the first failure does not trigger `unhealthy` because `retries=2`; watch the next failure.
6. Run `docker events` in another terminal and record state transition events.
7. Compare `docker logs` with `docker inspect .State.Health.Log`: what information does each source contain?
8. Test Compose `depends_on: condition: service_healthy` and manually trigger API readiness before starting `worker`.
9. Analyze the risks of making a healthcheck depend on an external public API instead of the service's core conditions.
10. For a `scratch` runtime Dockerfile, propose a probe approach requiring neither shell nor `curl`.

### 13.2. Reasoning questions

1. Does `starting` mean PID 1 has not started yet? Why or why not?
2. Does `healthy` guarantee every API, database, and network path is ready?
3. How many passing probes does Docker need to transition `unhealthy → healthy`? Why?
4. How do `--retries=3` and `--start-period=30s` differ in failure counting?
5. Are failing probes in `start-period` always ignored if an earlier probe already passed?
6. Why does `docker ps` sometimes display `Up 2 minutes` without `(healthy)`?
7. If `FailingStreak=1` while status is `healthy`, is that contradictory?
8. Why does `docker run --restart unless-stopped` not restart a container merely because HEALTHCHECK reports unhealthy?
9. A healthcheck needs `curl`, yet the final image lacks `curl`: what ways can you fix it?
10. How do `docker logs` and `Health.Log` differ in source and retention?
11. How does Compose `service_healthy` solve starting before a dependency? Does it automatically recover `worker` if `api` later becomes unhealthy?
12. Why is disabling HEALTHCHECK to clear a red status not an appropriate fix?

### 13.3. Clean up lab resources

Once finished, remove only the objects you created:

```bash
# Use docker compose down if you tested Compose in the lab directory.
docker rm -f health-lab-app health-lab-restart health-lab-no-check
docker image rm health-lab:1
```

Containers may already have been deleted earlier or never created, causing Docker to report not found—do not remove any non-lab containers. Never run `docker system prune` or delete other projects' volumes.

## 14. Checklist for adding HEALTHCHECK to real applications

| Verification question | Passing criterion |
| --- | --- |
| Does the probe check the right goal? | Measures a meaningful condition, not just `echo ok` |
| Does the command run in the final image? | Required binary, user, and permissions exist; no assumed curl/shell |
| Are timeouts sensible? | Probe and HTTP client cannot hang indefinitely |
| Is startup latency accounted for? | `start-period` reflects real bootstrap without masking bugs too long |
| Are retries/interval tuned? | Limits flapping without creating unnecessary load |
| Verified `docker inspect`? | Reads `Status`, `FailingStreak`, and `Log` cleanly |
| Is there an action on unhealthy? | Alerting, traffic draining, incident, or orchestration response; do not assume Docker auto-restarts |
| Is sensitive data controlled? | No secrets in commands/output/health logs |
| Does Compose/CI have proper startup gates? | Uses `service_healthy` where needed, workers still implement retries |
| Are separate end-to-end tests run? | Loopback health does not replace network/host/client verification |

**Conclusion:** `starting`, `healthy`, and `unhealthy` are outcomes of a **scheduled, thresholded check**, not a verdict on the entire system. To make sound decisions, always read **lifecycle state**, **health status**, **failing streak**, **probe logs/exit codes**, and **real application signals** together.

## References

- [Dockerfile reference — HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): states, exit codes, interval, timeout, retries, start-period, start-interval, and stdout/stderr.
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): reading container state and metadata.
- [Docker Engine API — Health schema](https://docs.docker.com/reference/api/engine/version/v1.57/schemas/Health/): `Status`, `FailingStreak`, `Log`.
- [Docker CLI — docker system events](https://docs.docker.com/reference/cli/docker/system/events/): `health_status` events and filters.
- [Docker Docs — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policies acting on container lifecycle/exits.
- [Docker Compose — Startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` and `condition: service_healthy`.
- [Docker Compose — Services](https://docs.docker.com/reference/compose-file/services/): defining `healthcheck.test`, `interval`, `timeout`, `retries`, `start_period`, and `disable`.
- [Docker CLI — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): application stdout/stderr logs, distinct from health results in inspect.
