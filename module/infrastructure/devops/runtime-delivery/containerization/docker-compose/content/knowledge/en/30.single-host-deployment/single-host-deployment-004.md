# Managing Restarts After Process or Host Failures

## Objectives and Context

In the **Single-Host Deployment** chapter of the **DEVOPS_DOCKER_COMPOSE** module, Docker Compose packages multi-container applications—including APIs, workers, databases, caches, networks, named volumes, environment variables, secrets, and healthchecks—onto a single Docker Engine.

When an application is deployed for the long term, the critical questions are no longer just "did `docker compose up -d` succeed?" but rather:

- If the **API process crashes** overnight, will the container restart?
- If a container is **manually stopped** by an operator, will Docker restart it against their intent?
- If the **Docker daemon or host reboots**, who brings the services back up?
- If Redis/PostgreSQL recovers more slowly than the API, is `depends_on` enough to ensure application readiness?
- Does a restart preserve data in named volumes and in-flight requests?
- If the crash is caused by bad config or a missing secret, does endless restarting actually help?
- How do you distinguish **automatic restart** from `docker compose restart`, **recreate**, and **healthcheck**?
- When the host physically fails, is a single-host Compose project still a high-availability solution?

**Lesson objective:** Design and verify appropriate restart policies for each service, preserve data across process failures and controlled reboots, and understand the limits of deploying **on a single host**.

After this lesson, you will be able to:

1. Explain container lifecycles, the PID 1 process, and the effects of exit codes, signals, and health states.
2. Choose properly between `restart: "no"`, `on-failure`, `always`, and `unless-stopped` for web, cache, database, and one-off job services.
3. Distinguish **Docker Engine restart policies** from the Compose `restart` command and `depends_on.restart: true`.
4. Understand the differences between **process crash**, **manual stop**, **Docker daemon restart**, and **host reboot**.
5. Ensure the Docker daemon starts with the host on the target platform; know when to use a service manager such as systemd.
6. Design startup logic that does not assume databases/caches are always immediately ready after a reboot.
7. Build a Python HTTP API + Redis AOF lab with named volumes, healthchecks, restart policies, and an intentionally failing worker.
8. Verify that an **API crash can self-recover**, whereas **unhealthy** does not necessarily trigger a restart.
9. Monitor `docker compose ps`, `logs`, `events`, `docker inspect`, `RestartCount`, and `OOMKilled`.
10. Prepare a post-reboot runbook and handle restart loops, host port conflicts, and unavailable volumes/secrets.

**Core principle:** `restart:` manages the lifecycle of **containers already existing in the Docker Engine**; it does not recover a host that lost data, does not perform backups, does not guarantee dependencies are ready, and cannot replace a multi-host HA architecture.

## 1. Distinguishing Four Types of Failures

A stack running on a single host faces at least four distinct scenarios.

| Scenario | What Happened | What Can Handle It? | What Still Needs Verification |
| --- | --- | --- | --- |
| API process exits with code 23 | PID 1 terminated; container may become `exited` | Docker Engine with an appropriate restart policy | Why the process failed, whether there is a retry loop |
| Container `running` yet `unhealthy` | Healthcheck failed; PID 1 is still alive | App self-recovery or a separate management system | Do not assume restart happens solely because of unhealthy |
| Docker daemon restart or host reboot | Docker Engine stopped and restarted; containers may need restarting | Docker service/daemon + restart policy; optionally boot orchestration | Whether daemon auto-starts on boot, service dependencies, volumes/secrets |
| Host disk fails or host does not return | Engine and local data may be unreachable | Backups/restore, new host, external DR or HA | RPO/RTO, replication, network and DNS cutover |

~~~mermaid
flowchart TD
    E["Failure on a Docker host"] --> C{"Failure type?"}
    C -->|"PID 1 dies"| P["Engine evaluates restart policy"]
    C -->|"Healthcheck fails"| H["Container may stay running<br/>App/monitor must handle"]
    C -->|"Daemon/host reboot"| B["Docker daemon starts<br/>Then evaluates container policies"]
    C -->|"Host/disk lost"| D["Restore/DR from off-host copies"]
    P --> V["Check readiness + data"]
    H --> V
    B --> V
    D --> V
~~~

**Do not equate "service is back up" with "system is recovered."** An app may accept HTTP traffic while the DB schema is unready, cache data is lost, mounted files are missing, or the API uses an old password.

## 2. Container, Process, and Health Are Three Different Concepts

Every container has a primary process. In Linux containers, that process is typically **PID 1 inside the PID namespace** if the image does not use an init wrapper.

- If the primary process **exits**, the container stops running.
- If the primary process **does not exit but hangs**, the container can stay `running`.
- If a healthcheck is defined, Docker tracks `starting`, `healthy`, or `unhealthy`, independently of whether the process is still alive.
- When Docker **restarts the same container**, the container ID is preserved and the process is started again.
- When Compose **recreates** a container, the container ID changes, even though the service name and named volumes may be preserved.

Example service:

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "app-healthcheck"]
~~~

The `restart` field applies only when the Engine observes the **container process terminating** per policy semantics. It is **not** a continuous controller that restarts every container whose health state turns unhealthy.

### Process Running While Application Is Unusable

An API might report:

~~~text
Docker state:    running
Health:          healthy
HTTP /healthz:   200
HTTP /readyz:    503
Redis:           unavailable
~~~

This is not necessarily contradictory: `/healthz` may measure only API liveness, while `/readyz` checks the ability to handle requests requiring dependencies.

**Operational lesson:** Use appropriate healthchecks, application-level readiness, retries with backoff, and monitoring. Do not merely add a restart policy and believe every dependency failure will heal itself.

## 3. Four Restart Policies of the Docker Engine

In Docker Compose, configured on the **service**:

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
~~~

Common options:

| `restart:` Value | On Non-Zero Process Crash | On Clean Process Exit 0 | After Docker Daemon/Host Restart | When Manually Stopped |
| --- | --- | --- | --- | --- |
| `"no"` | Does not auto-restart | Does not auto-restart | Does not auto-start per policy | Stays stopped |
| `on-failure` | **Yes**, if policy conditions match | No | **Does not auto-start solely due to daemon restart** | Manual stop is not a failure to retry |
| `"on-failure:2"` | Retries on failure, up to two times per policy | No | Does not become `always` | Does not revive from manual stop |
| `always` | Yes | Yes, per Engine semantics | Restarted when daemon returns | Temporarily respected after manual stop; **can start after daemon restart** |
| `unless-stopped` | Yes | Yes, per Engine semantics | Restarted **unless previously stopped manually** | **Preserves stopped state** across daemon restarts |

`restart: "no"` should be quoted for clarity so older YAML parsers do not interpret `no` as a boolean.

**Important note:** This table describes Linux Docker Engine policy for containers managed by the Engine. Actual retry timing/cadence also depends on Engine version, runtime, pre-reboot state, and whether the container started successfully long enough. Do not use this table as a recovery-time SLA.

### 3.1. `"no"`: Suitable for One-Off Jobs or Externally Managed Workloads

~~~yaml
services:
  seed:
    image: example/seed-tool:1.0
    command: ["./seed-once"]
    restart: "no"
~~~

Once a job finishes successfully, it should not exit 0 only to be started again. For migrations, backup jobs, or seeds, retry decisions generally require **application logic and idempotent state**, so `always` cannot be treated as a safe default.

### 3.2. `on-failure`: Retry When Process Reports an Error

~~~yaml
services:
  worker:
    image: example/worker:1.0
    restart: "on-failure:3"
~~~

This choice fits when **non-zero exit codes** are likely transient and the job is designed to be idempotent/retry-safe.

Unsuitable cases:

- A payment worker **lacking an idempotency key** that risks executing twice.
- A migration without version tracking whose re-execution after a crash could corrupt schema.
- An app reading a bad secret, crashing immediately, and forming a restart loop.
- A job finishing cleanly with exit 0: `on-failure` will not restart it, by design.

**Critical limit:** `on-failure` is **not** intended to bring a container back up after a host reboot. If that requirement exists, consider `unless-stopped`/`always` for long-running services or separate boot orchestration.

### 3.3. `always`: Long-Running Services That Must Start When Daemon Returns

~~~yaml
services:
  telemetry:
    image: example/telemetry-agent:1.0
    restart: always
~~~

`always` is suitable when a container must run continuously while present in the Engine and no separate disable workflow exists. However:

- If an operator runs `docker compose stop telemetry`, Docker will not immediately restart it to "override the command."
- Docker rules state that a manual stop may be ignored when the daemon restarts or when the container is manually started; therefore, **a manual stop is not a persistent disable across reboots for `always`**.
- To keep a service using `always` permanently off, use an explicit procedure: update the policy/Compose model, remove the service per change plan, or use a proper maintenance mechanism.

### 3.4. `unless-stopped`: Common Choice for Continuous Single-Host Services

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
~~~

Meaning:

- Process crash or self-exit: the Engine normally restarts it if policy conditions apply.
- Host/daemon restart: containers previously permitted to run return automatically when the Docker Engine comes back up.
- Operator intentionally runs `docker compose stop api`: the container **stays stopped** across daemon restarts; to turn it back on, run `docker compose start api` or `up` per runbook.

This is typically the right behavior for long-lived services needing **maintenance windows**: intentionally stop for maintenance without unexpectedly coming back up after a host reboot.

**However:** If a database holds critical data, `unless-stopped` **does not replace backups, WAL recovery, data integrity checks, or replication**.

### 3.5. When Does a Restart Policy Actually Begin Monitoring?

The Docker Engine has a rule that a container must **start successfully**, documented as running long enough (around **10 seconds**), before its restart policy is considered active for normal monitoring. Therefore:

- A process with a bad command exiting almost instantly may not exhibit the same long-term restart loop behavior.
- Do not write tests assuming `on-failure:2` is guaranteed to emit exactly three `start` log lines across every runtime/configuration.
- Observe `RestartCount`, the event stream, timestamps, logs, and actual state on the target Engine.
- A lab app might crash after 11–12 seconds solely to demonstrate the policy; this is **not** advice to artificially delay failures in production code.

## 4. Three Different Meanings of "Restart" in Compose

The word `restart` appears in multiple places, and they are not synonymous.

| Mechanism | Example | Who Triggers It? | Handles App Crashes Automatically? |
| --- | --- | --- | --- |
| Service restart policy | `restart: unless-stopped` | Docker Engine per container lifecycle | **Yes**, when conditions qualify |
| Compose CLI restart | `docker compose restart api` | Operator/pipeline | **No**; it is a one-time command |
| `depends_on.<service>.restart: true` | Dependency long syntax | Certain explicit Compose updates/restarts of a dependency | **No**, does not auto-trigger merely because Engine restarted after a crash |
| `deploy.restart_policy` | Deploy specification | Depends on deployment platform | Does not default to identical service-level restart across all tools |
| systemd `Restart=` | Host unit | systemd | Depends on generated unit; does not replace Docker Engine policy |

Example:

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true
~~~

- `api.restart: unless-stopped` governs **Docker Engine automatically restarting the API container itself**.
- `api.depends_on.db.restart: true` governs **Compose's reaction during certain explicit Compose-driven management operations on `db`**, not automatically restarting the API whenever the Engine restarts `db` after a crash.
- `docker compose restart api` asks to stop/start the API container **right now**, and does not apply updated configs like environment/volumes/command.

**Do not use `docker compose restart` to apply YAML changes.** To apply new configurations, run `docker compose up -d` with the exact `-f`, project name, and environment; Compose can then recreate services as needed.

## 5. On Host Reboot: Docker Daemon Must Return First

In single-host deployments, there are two recovery layers:

~~~mermaid
flowchart TD
    H["Host boots"] --> OS["OS and disk/network stabilize"]
    OS --> E["Docker daemon starts"]
    E --> K{"Containers still exist?<br/>What is restart policy?"}
    K -->|"unless-stopped/always eligible"| S["Engine restarts containers"]
    K -->|"no or on-failure"| N["Not guaranteed to auto-start"]
    K -->|"Ran docker compose down"| M["No container object left for policy to revive"]
    S --> R["DB/cache recovery, networks, secrets"]
    R --> A["API/worker retries + health/readiness"]
    A --> V["Smoke test and monitoring"]
    N --> O["Boot orchestration / operator up"]
    M --> O
    O --> V
~~~

### 5.1. On Linux Using systemd

Check first:

~~~bash
docker context show
docker info --format '{{.ServerVersion}}'
systemctl is-enabled docker
systemctl is-active docker
systemctl status docker
~~~

On many systemd-based Linux distributions, Docker Engine is managed by `docker.service`. If the service **is not enabled**, containers with `restart: unless-stopped` still cannot start **until the Docker daemon is running**.

Enabling the Docker service is a **host administration** action requiring permissions and change control. Reference command—**do not run on shared hosts without approval**:

~~~bash
sudo systemctl enable --now docker
~~~

Depending on the distro, Docker may start via socket activation, another service manager, or cloud-init. Do not judge solely by `systemctl is-enabled` while ignoring `is-active`, actual processes, Docker installation method, and host boot policies.

**Docker Desktop** uses a different VM/application mechanism; `systemctl` commands on the desktop host do not necessarily apply. On macOS/Windows Docker Desktop, configure Desktop/VM autostart per user policy and verify Docker Engine availability after login/boot.

### 5.2. Restart Policies Only Help Containers That **Already Exist**

If a deployment previously ran:

~~~bash
docker compose -p myapp up -d
~~~

and the containers still exist inside the Docker Engine, restart policies can bring them back after a host reboot.

However, if someone previously ran:

~~~bash
docker compose -p myapp down
~~~

then `down` **removed the container objects**. The restart policy **has no containers left to restart**, even though named volumes remain. You must run `docker compose up -d` or use boot orchestration to recreate the project.

**This is the major difference between `stop` and `down`:**

- `stop`: keeps container objects and policies; post-reboot behavior depends on `always`/`unless-stopped` and manual stop state.
- `down`: removes containers/networks; Engine restart policies cannot recreate services from the Compose file.
- `down --volumes`: can also delete persistent data; never use it as a "clean post-reboot startup" step on systems holding data you need to keep.

### 5.3. Do You Need a systemd Unit to Run `docker compose up -d` at Boot?

**Not always.** If you deploy once and keep container objects across reboots, Docker restart policies plus daemon auto-start can be enough for a simple stack.

A systemd unit for `docker compose up -d` is useful when you need:

- To restore the Compose project even if containers were removed while models/secret sources remain.
- A boot procedure enforcing the exact `-f` files, `--env-file`, project name, and WorkingDirectory.
- An explicit "deploy bootstrap" record at host startup.
- Host-level ordering (network mounts, secret sources, disks) before creating containers.

**Illustrative** template—requires adjusting paths and system administrator review:

~~~ini
[Unit]
Description=Single-host Compose stack bootstrap
Requires=docker.service
After=docker.service network-online.target
Wants=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/srv/example-stack
ExecStart=/usr/bin/docker compose -p example-stack -f /srv/example-stack/compose.yaml up -d
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
~~~

**Key points to understand correctly:**

- `/usr/bin/docker` and `/srv/example-stack` are **illustrative paths** and must be verified on the host.
- `Type=oneshot` only runs the **bootstrap command**; it does not supervise individual container PID 1 processes. Docker restart policies remain responsible for process crashes.
- This unit omits `ExecStop=...down` or `down --volumes`, because doing so could disrupt container/data lifecycles during shutdown.
- `network-online.target` does not guarantee DNS, registries, or remote DBs are serving yet; apps still need retries.
- If secrets live on a network mount or provisioning source that starts later, add proper dependencies/ordering and verify.
- Never put passwords directly in `ExecStart`, `Environment=`, or the journal.
- Avoid creating **two competing controllers**: systemd auto-restarting `up -d` and the Engine auto-restarting processes do not solve the same failure; clearly assign ownership for each component.

Actually enabling a systemd unit requires root privileges, file access controls, and system modification. The lab in this lesson **neither creates nor enables this unit**.

## 6. Post-Reboot: Dependencies Can Appear in Arbitrary Order

Suppose the Compose model is:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U labapp -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    image: example/api:1.0
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
~~~

During `docker compose up`, Compose knows the dependency graph and can wait for `db` to reach `service_healthy` before starting the API.

**However, when the Docker Engine automatically restarts containers after a daemon/host reboot, it does not necessarily invoke `docker compose up` to enforce the entire dependency graph.** Containers may return on different schedules; PostgreSQL might still be replaying WAL or not ready yet.

Therefore, the application must:

1. **Retry connections** when the database/cache is not serving yet.
2. Set **timeouts** so it never hangs forever, and **backoff/jitter** to avoid thundering-herd retries.
3. **Distinguish liveness from readiness** so it does not report ready prematurely.
4. Handle **connections dropping after being established**, not only startup retries.
5. Verify **schema/migrations** and required data before accepting business traffic.
6. Avoid executing non-idempotent jobs a second time after a crash.

### Python Retry Example for Redis Connection

~~~python
import random
import socket
import time


def connect_with_retry(host="cache", port=6379, max_attempts=20):
    delay = 0.5
    for attempt in range(1, max_attempts + 1):
        try:
            return socket.create_connection(
                (host, port), timeout=2
            )
        except OSError:
            if attempt == max_attempts:
                raise
            time.sleep(delay + random.uniform(0, delay / 3))
            delay = min(delay * 2, 5.0)
~~~

This example illustrates **bounded retry with exponential backoff and jitter**, not a full production Redis client. Close sockets when done, add health/metrics, and handle reconnects if an active connection drops.

**Do not add a hard-coded `sleep 30` to every container** as a fix for dependency readiness. A slow host might need more than 30 seconds, while a fast host wastes time waiting. Use conditions and result-driven retries.

## 7. Data and Secrets Across Restarts/Reboots

A process restart does not mean all data is reset.

| Data Location | After Process Restart | After Host Reboot | After `down` | After `down --volumes` |
| --- | --- | --- | --- | --- |
| Application RAM | Lost | Lost | Lost | Lost |
| Writable layer of **same container** | Usually kept | Can be kept if container object remains | Lost when container is removed | Lost |
| Named volume `db_data` | Kept | Kept if host disk/storage remains | Kept by default | **Can be deleted** |
| Host file bind mount | Kept if host file/mount remains | Requires host filesystem/mount ready | Not deleted by `down` | Not deleted by `down -v` |
| Redis AOF/RDB on volume | Depends on flush/persistence | Depends on data synced to storage | Named volume kept by default | Volume can be lost |
| File-backed secret | Host source file must stay valid | Source and host permissions needed on create/recreate | Host file not auto-deleted | Host file not auto-deleted |
| Docker container logs | Depends on logging driver and retention | Can persist if Engine storage keeps them | Old container metadata/logs may be removed | Same, other data may be lost |

**Redis warning:** Enabling AOF and a named volume **does not** mean every write has definitely fsynced before a sudden host power loss. With the common `appendfsync everysec` setting, there can be a window of recent data loss on abrupt failure. Determine RPO and suitable persistence/backup policies.

**PostgreSQL warning:** A DB with a volume does not become HA automatically. PostgreSQL requires checkpoint/WAL recovery after crashes; major version upgrades also require checking data formats, backups, restores, and migrations. Never share one volume between the DB and API.

**Secret warning:** If an app reads a token at startup, a restart may make it read the updated file (if source/mount permits). However, changing `POSTGRES_PASSWORD_FILE` **does not automatically rotate** the role password inside an already initialized PostgreSQL cluster. Manage secret rotation and server credentials separately.

## 8. Lab: Python HTTP API, Persistent Redis, and Intentionally Failing Worker

Lab objectives:

- Build a two-tier API–Redis app with healthchecks and a named volume.
- When the **API crashes with exit code 23**, the Engine restarts it per `unless-stopped`.
- When the **operator stops the API**, it does not automatically revive against the command.
- When the API is **unhealthy yet still running**, the policy does not auto-restart solely for health status.
- Redis uses AOF on a named volume; data survives clean restarts.
- An optional worker uses `on-failure:2` to observe bounded retries.
- Two optional services `always_probe` and `unless_probe` help illustrate differences after manual stops and daemon restarts—**no host reboot is required to complete the lab**.

**Do not expose this lab to the public Internet:** the `POST /lab/crash` endpoint intentionally terminates the API process; it **has no production authentication**. Publish only to `127.0.0.1` on the Docker host, use demo data, and do not run on a Docker Engine holding real applications without isolation.

### 8.1. Requirements and Directory

Requires Docker Engine/Desktop running Linux containers, Docker Compose V2, and ability to pull `python:3.12-alpine` and `redis:7-alpine`. Host TCP port **18541** must be free.

Create in a new directory:

~~~text
single-host-restart-lab/
├── compose.yaml
└── app.py
~~~

Commands use Linux/macOS/WSL shells; on PowerShell, adjust quoting and shell variable syntax for advanced steps. **Do not reboot, restart the Docker daemon, or run systemd on shared machines** for the core lab.

### 8.2. Write the Python API `app.py`

~~~python
import os
import signal
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

UNHEALTHY_FLAG = Path("/tmp/lab-unhealthy")


def cache_ready():
    try:
        with socket.create_connection(("cache", 6379), timeout=2) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            result = conn.recv(64)
        return result.startswith(b"+PONG")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Do not print Authorization, cookies, or request bodies.
        pass

    def send_text(self, code, message):
        body = message.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            if UNHEALTHY_FLAG.exists():
                self.send_text(503, "forced-unhealthy\n")
            else:
                self.send_text(200, "alive\n")
            return

        if self.path == "/readyz":
            ready = cache_ready()
            self.send_text(
                200 if ready else 503,
                "ready\n" if ready else "cache-unavailable\n"
            )
            return

        if self.path == "/":
            self.send_text(
                200,
                f"environment={os.environ.get('APP_ENV', 'lab')}\n"
                f"pid={os.getpid()}\n"
                f"cache_ready={cache_ready()}\n"
            )
            return

        self.send_text(404, "not-found\n")

    def do_POST(self):
        if self.path != "/lab/crash":
            self.send_text(404, "not-found\n")
            return

        if self.headers.get("X-Lab-Confirm") != "crash":
            self.send_text(403, "lab-confirm-required\n")
            return

        print("app: intentional process exit 23", flush=True)
        # For lab use only. Exits entire process immediately without sending HTTP body.
        os._exit(23)


server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)


def shutdown_on_term(signum, frame):
    print("app: SIGTERM received", flush=True)
    # shutdown() must be called from a different thread than serve_forever().
    threading.Thread(target=server.shutdown, daemon=True).start()


signal.signal(signal.SIGTERM, shutdown_on_term)
print(f"app: started pid={os.getpid()}", flush=True)
server.serve_forever(poll_interval=0.2)
server.server_close()
print("app: gracefully stopped", flush=True)
~~~

**Explanation of special details:**

- Array-form command in Compose below keeps Python as the main process rather than wrapping it in a shell that does not forward SIGTERM.
- `/healthz` is used for **liveness**. When `/tmp/lab-unhealthy` exists, the probe returns HTTP 503 while the process keeps running.
- `/readyz` checks Redis reachability, not just whether Python is alive.
- `POST /lab/crash` checks confirmation header `X-Lab-Confirm: crash` and calls `os._exit(23)`. This intentionally triggers a **non-zero process exit** to observe Engine policy.
- Because `os._exit` terminates the process immediately, `curl` may report **Empty reply from server**. That is expected in this test, not a reason to enable `privileged`.
- `SIGTERM` enters the handler to stop the HTTP server gracefully; unlike `SIGKILL`, which cannot be caught.
- Python data lives in RAM; the lab does not use the API's writable layer to store business data.
- The demo API lacks TLS, real authentication, request quotas, or protection against external users. **Never deploy the crash endpoint to production.**

### 8.3. Create `compose.yaml`

~~~yaml
name: single-host-restart-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 10s
    stop_grace_period: 20s

  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/opt/lab/app.py"]
    volumes:
      - ./app.py:/opt/lab/app.py:ro
    environment:
      APP_ENV: single-host-lab
      PYTHONDONTWRITEBYTECODE: "1"
    ports:
      - "127.0.0.1:18541:8000"
    depends_on:
      cache:
        condition: service_healthy
    restart: unless-stopped
    stop_grace_period: 15s
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 2
      start_period: 10s

  retry_worker:
    image: python:3.12-alpine
    profiles: [fault]
    restart: "on-failure:2"
    command:
      - python
      - -u
      - -c
      - |
        import os
        import time

        print("retry_worker: started pid=" + str(os.getpid()), flush=True)
        time.sleep(11)
        print("retry_worker: intentional exit 23", flush=True)
        raise SystemExit(23)

  always_probe:
    image: python:3.12-alpine
    profiles: [policy]
    restart: always
    command:
      - python
      - -u
      - -c
      - |
        import time

        print("always_probe: running", flush=True)
        while True:
            time.sleep(3600)

  unless_probe:
    image: python:3.12-alpine
    profiles: [policy]
    restart: unless-stopped
    command:
      - python
      - -u
      - -c
      - |
        import time

        print("unless_probe: running", flush=True)
        while True:
            time.sleep(3600)

volumes:
  redis_data:
~~~

**Why use different policies?**

| Service | Policy | Reason |
| --- | --- | --- |
| `cache` | `unless-stopped` | Redis must run continuously, yet operators may pause it for maintenance |
| `app` | `unless-stopped` | API runs continuously, restarted by Engine after process crashes |
| `retry_worker` | `on-failure:2` | Demonstrates retry limit when a job intentionally exits with code 23 |
| `always_probe` | `always` | Control sample when studying manual stop and daemon reboot |
| `unless_probe` | `unless-stopped` | Control sample for preserving manual-stop state |

**Why not run the probes by default?** The two policy test services belong to profile `policy`, and `retry_worker` belongs to profile `fault`. Plain `docker compose up -d` starts only `app` and `cache`, avoiding unnecessary failing workers.

**Why omit `container_name`?** So Compose namespaces by project and avoids fixed-name collisions on a shared Engine.

**Why only port `127.0.0.1:18541`?** The demo API contains a crash endpoint and must not be exposed on other host interfaces. Redis sits only on the internal Compose network without publishing port 6379 to the host.

**Why use a named volume?** Redis AOF writes to `/data`. Named volume `redis_data` preserves data across recreates and normal `down`; it is not a backup itself.

### 8.4. Validate the Model Before Starting

From the lab directory:

~~~bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
docker compose config --profiles
docker compose config
~~~

Verify:

- `app` and `cache` are core services.
- `fault` and `policy` are optional profiles.
- `app` and `cache` have `restart: unless-stopped`.
- `retry_worker` has `restart: on-failure:2`.
- `always_probe` and `unless_probe` have different policies.
- `redis_data` mounts properly at `/data`.
- Only `app` publishes a loopback port, with no Redis port on the host.
- `depends_on.condition: service_healthy` makes Compose wait for cache readiness during `up`.

`config --quiet` only validates the model. It does not prove image pulls succeed, volumes have disk space, processes hold PID 1, or healthchecks run cleanly.

### 8.5. Run App and Cache; Verify Readiness

~~~bash
docker compose up -d
docker compose ps --all
docker compose logs --timestamps --tail=40 app cache
~~~

On the Docker host:

~~~bash
curl -i http://127.0.0.1:18541/healthz
curl -i http://127.0.0.1:18541/readyz
curl -i http://127.0.0.1:18541/
~~~

Once cache is healthy, expect HTTP 200 with `alive`, `ready`, and a body containing `environment=single-host-lab`.

If `curl` from your laptop fails while `ps` shows app healthy, check the Docker context: `127.0.0.1` in a published port is the **Docker host's loopback**, not necessarily the CLI machine if the Engine is remote.

### 8.6. Write Redis Data to Test Persistence

~~~bash
docker compose exec cache redis-cli SET lesson:restart persisted
docker compose exec cache redis-cli GET lesson:restart
~~~

Expected:

~~~text
OK
persisted
~~~

Redis in the lab enables AOF and uses a named volume; however, do not assume a succeeding SET guarantees **immediate fsync** across all power-loss scenarios. We will verify primarily via **clean stops and restarts**, without cutting host power.

To locate the physical named volume:

~~~bash
docker compose config --volumes
docker volume ls --filter "label=com.docker.compose.project=single-host-restart-lab"
~~~

Physical volume names are usually prefixed by the project, such as `single-host-restart-lab_redis_data`, though you should retrieve the real name from Docker rather than guessing in other setups.

### 8.7. Open the Event Stream Before Triggering Failures

**Terminal A**:

~~~bash
docker compose events --json
~~~

**Terminal B** is used for the next test steps.

Useful events include `die`, `start`, `restart`, `stop`, `health_status`, and `destroy`. `docker compose events --json` emits one JSON object per line, not a single large JSON array.

If you cannot open two terminals, view recent events still retained by the Engine:

~~~bash
docker compose events --since 10m --json
~~~

Note that Docker events are **not a durable audit system**; there is no guarantee all older events stay in the Engine. Production needs dedicated collectors, metrics, and log retention.

### 8.8. Record Container ID and Restart Count Before Crashing

In a POSIX shell:

~~~bash
CID="$(docker compose ps -q app)"
printf 'container-id=%s\n' "$CID"
docker inspect --format 'id={{.Id}} status={{.State.Status}} restarts={{.RestartCount}} started={{.State.StartedAt}}' "$CID"
~~~

Check the policy recorded by the Engine:

~~~bash
docker inspect --format '{{json .HostConfig.RestartPolicy}}' "$CID"
~~~

Expected output includes `Name: unless-stopped`.

**Distinction:** `docker compose config` shows the intent in the file, whereas `docker inspect .HostConfig.RestartPolicy` shows the policy stored by the Docker Engine on the actual container. A container created from an older config can differ from a newly edited file until `up` runs again.

### 8.9. Crash the API Intentionally and Observe Engine Auto-Restart

Ensure the API has been running stably; if just started, inspect `ps` and endpoints before testing.

~~~bash
curl -i --max-time 5 \
  -X POST \
  -H "X-Lab-Confirm: crash" \
  http://127.0.0.1:18541/lab/crash
~~~

`curl` may return an error like **Empty reply from server** because `os._exit(23)` terminates the process before sending an HTTP response. This is **intentional** in the lab.

Observe:

~~~bash
docker compose ps --all
docker compose logs --timestamps --tail=50 app
docker inspect --format 'id={{.Id}} status={{.State.Status}} exit={{.State.ExitCode}} restarts={{.RestartCount}} started={{.State.StartedAt}}' "$CID"
~~~

Expected after the Engine applies the policy:

- Container ID `CID` **does not change**, because the process restarts inside the same container object.
- Logs show `app: intentional process exit 23`, followed by `app: started pid=...` again.
- `RestartCount` increments; `StartedAt` updates.
- The event timeline shows process `die` and `start`/`restart` events.
- `/healthz` and `/readyz` return to HTTP 200 once Python and Redis are ready.

**Do not assume the current exit code will stay 23** after the app restarts: `.State.ExitCode` in inspect is a snapshot of the most recent state and updates across lifecycle transitions. Use events/logs to confirm the exit 23 event.

If the API does not recover automatically, inspect the actual policy, Engine logs, whether the container ran long enough, and whether another config interferes. Never enable `privileged` to fix restart policies.

### 8.10. Unhealthy Differs from a Process Crash

Create a flag file **only inside the lab's app container**:

~~~bash
docker compose exec app sh -c 'touch /tmp/lab-unhealthy'
docker compose ps --all
~~~

After a few `interval: 5s`, `retries: 2` cycles, inspect:

~~~bash
docker compose ps --all
docker compose top app
docker compose logs --timestamps --tail=20 app
curl -i http://127.0.0.1:18541/healthz
~~~

Expected:

- `app` remains **running**.
- Health transitions to **unhealthy**.
- `/healthz` returns HTTP 503.
- `RestartCount` **does not automatically increment just because the healthcheck is unhealthy**.

Clear the flag and wait for the next probe:

~~~bash
docker compose exec app sh -c 'rm /tmp/lab-unhealthy'
curl -i http://127.0.0.1:18541/healthz
docker compose ps --all
~~~

Once the probe passes, health returns to `healthy` without needing a restart or recreate.

**Takeaway:** If you want a system to continuously replace unhealthy instances, design matching monitoring/controllers or use an appropriate orchestrator. Standard restart policies trigger on **process exit**, not health state.

### 8.11. Manually Stop the API and Verify `unless-stopped`

~~~bash
docker compose stop app
docker compose ps --all
~~~

Expect service `app` to enter `exited` state; it **does not immediately auto-restart**, despite `restart: unless-stopped`.

In events/logs, you can observe `SIGTERM`, log `app: gracefully stopped`, and exit code 0.

Key misunderstandings to avoid:

- `docker compose stop` is a **manual stop**, not a process crash.
- `restart: unless-stopped` intentionally respects maintenance stops and preserves the stopped state across daemon restarts.
- When the operator needs the API back, they must run `docker compose start app` or an approved `up`, rather than waiting for an imaginary watchdog.

Start it back up:

~~~bash
docker compose start app
docker compose ps --all
curl -i http://127.0.0.1:18541/readyz
~~~

`start` does not create a new container if the container object still exists. Named volumes/Redis remain intact.

### 8.12. Test Stopping and Restoring Redis

Stop only the dependency:

~~~bash
docker compose stop cache
docker compose ps --all
curl -i http://127.0.0.1:18541/healthz
curl -i http://127.0.0.1:18541/readyz
~~~

Expected:

- API stays running and `/healthz` returns 200.
- `/readyz` returns 503 because Redis is unreachable.
- The restart policy does not auto-start cache due to the **manual stop**.
- The API does not necessarily restart; it must handle an unavailable dependency.

Start cache again:

~~~bash
docker compose start cache
docker compose ps --all
curl -i http://127.0.0.1:18541/readyz
docker compose exec cache redis-cli GET lesson:restart
~~~

Once Redis is ready, `/readyz` returns to 200, and key `lesson:restart` should still be `persisted` across the clean stop/AOF.

If an immediate request returns 503, inspect `docker compose ps` and healthchecks, then retry. **Never delete the Redis volume** just to make the endpoint pass.

### 8.13. Observe `on-failure:2` on the Optional Worker

Enable the `fault` profile and start only the worker:

~~~bash
docker compose --profile fault up -d retry_worker
docker compose --profile fault ps --all
docker compose --profile fault logs --timestamps --tail=30 retry_worker
~~~

The worker runs for about 11 seconds before exiting 23. The Docker Engine can restart it per `on-failure:2`. Continue observing events/logs as the worker transitions states:

~~~bash
docker compose --profile fault logs --timestamps --tail=100 retry_worker
docker compose --profile fault ps --all
~~~

In a POSIX shell:

~~~bash
WORKER_CID="$(docker compose --profile fault ps --all -q retry_worker)"
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} restarts={{.RestartCount}} started={{.State.StartedAt}}' "$WORKER_CID"
~~~

Once retries finish, the worker settles in `exited` with code 23 after exhausting its retry budget. If it still shows `restarting` or `running`, check elapsed time and logs; do not conclude it retries "infinitely" before sufficient time passes.

**Important:** Even though `on-failure:2` caps retries, it **does not make a side-effecting job idempotent**. In production, retryable workers require job acknowledgments, deduplication, and proper transactional boundaries.

### 8.14. Two Policy Probes for Host/Daemon Restart Scenarios

**Do not reboot your machine or restart the Docker daemon during the regular lab.** If you have a **dedicated sandbox host** authorized for controlled reboot testing, you can use two stateless services:

~~~bash
docker compose --profile policy up -d always_probe unless_probe
docker compose --profile policy ps --all
~~~

Intentionally stop both:

~~~bash
docker compose --profile policy stop always_probe unless_probe
docker compose --profile policy ps --all
~~~

Both containers still exist with manual-stop history:

- `always_probe` uses policy `always`.
- `unless_probe` uses policy `unless-stopped`.

**Optional test solely on an approved disposable host:** After capturing state, an administrator performs a **Docker daemon restart or host reboot per lab environment procedure** (not required as part of the lesson commands). When Docker Engine returns, inspect:

~~~bash
docker compose --profile policy ps --all
docker compose --profile policy logs --timestamps --tail=20 always_probe unless_probe
~~~

Under standard Engine semantics, `always_probe` can auto-start after a daemon restart, while `unless_probe` remains stopped due to manual stop. Actual outcomes depend on daemon auto-start, live-restore/platform, and how the restart/reboot was performed. **Record actual observations** rather than citing descriptions if you did not run the test.

If you lack a sandbox host or permission to bounce the daemon, **skip daemon restarts completely**. You can still learn the rules from the policy table and HostConfig inspection.

Bring the probe back as intended:

~~~bash
docker compose --profile policy start unless_probe
docker compose --profile policy ps --all
~~~

To stop the probes, run `docker compose --profile policy stop ...`, or `down` once observation is complete. Do not use `down --volumes` just to test policy differences.

### 8.15. Properly Scoped Cleanup, Preserving Data as Required

When finished studying restart policies:

~~~bash
docker compose --profile fault --profile policy down
~~~

Include both profiles so Compose covers the optional services created. Named volume `redis_data` is preserved by default.

If you only want to stop services while retaining container objects and policies:

~~~bash
docker compose --profile fault --profile policy stop
~~~

**Do not run both commands back-to-back out of habit**; pick the one matching your goal:

- `stop` retains containers, useful for testing manual-stop policies afterward.
- `down` removes containers/networks; appropriate when wrapping up the lab, though the Engine then has no containers left to auto-restart.
- Only when confirmed that lab Redis data may be discarded should you consider `down --volumes`; never use on real databases or data.

## 9. Post-**Host Reboot** Recovery Checklist — No Reboot Required to Learn

If you manage a real single-node host, prepare a checklist before rebooting, then execute it within a change window.

### 9.1. Pre-Reboot (Pre-Flight)

1. **Scope and timing:** confirm host, Docker context, maintenance window, and affected systems.
2. **Backups:** verify database backups, uploaded files, named volumes, RPO/RTO, and restore capability; never treat `down` as a backup.
3. **Container ownership:** `docker compose ls --all`, `ps --all`; know which projects must come back up.
4. **Restart policies:** inspect `docker inspect .HostConfig.RestartPolicy` for each critical service.
5. **Manual-stop state:** which services were intentionally stopped? `unless-stopped` should not unexpectedly revive them.
6. **Docker daemon boot:** confirm service manager/desktop brings the Engine back up.
7. **Storage mounts:** confirm volume drivers, disk mounts, NFS/object storage gateways, file permissions, and secret sources are available post-reboot.
8. **Images/artifacts:** confirm image digests are present locally, or whether the host can pull if boot orchestration requires it.
9. **Environment/config:** record Compose model version, `-f` files, profiles, and required `--env-file`.
10. **Health/readiness:** prepare smoke tests for API, DB, Redis, workers, and gateway.
11. **Traffic coordination:** avoid accepting write requests before the DB finishes recovery.
12. **Rollback/restore runbook:** designate who owns recovery if the host fails to return, disk fails, or schemas mismatch.

Useful read-only commands:

~~~bash
docker context show
docker compose ls --all
docker compose ps --all
docker compose config --quiet
docker compose config --services
docker compose config --volumes
~~~

For a specific container ID:

~~~bash
docker inspect --format '{{json .HostConfig.RestartPolicy}}' <CONTAINER_ID>
docker inspect --format 'status={{.State.Status}} restarts={{.RestartCount}}' <CONTAINER_ID>
~~~

Do not paste full `docker inspect` or `docker compose config` outputs into public tickets/logs if they contain sensitive environment variables, secrets, or paths.

### 9.2. Post-Reboot (Post-Flight)

1. **Is the Docker daemon running?** If not, troubleshoot the service manager, disks/mounts, and daemon logs first.
2. **Which containers are actually running?** Distinguish `exited`, `restarting`, `created`, `healthy`, and `unhealthy`.
3. **Did policies behave as expected?** `always`/`unless-stopped` and manual-stop history.
4. **Are networks and ports available?** DNS, bridge networks, gateway, host port conflicts.
5. **Have database/storage recovered?** WAL replay, file ownership, volume drivers, and disk quotas.
6. **Are secrets and configs targeting the right inputs?** File sources, read permissions, secret/server credential versions.
7. **Is the API ready?** Test health, readiness, and minimal business flows—not just `running`.
8. **Did workers/job queues drop or duplicate tasks?** Idempotency, checkpoints, retry backlogs.
9. **Are logging/monitoring working?** Missing telemetry is itself a separate operational gap.
10. **Record recovery duration and manual steps** to improve the runbook.

On systemd Linux:

~~~bash
systemctl is-active docker
journalctl -u docker --since "15 minutes ago" --no-pager
~~~

Inside the project directory:

~~~bash
docker compose ps --all
docker compose logs --timestamps --since 15m --tail=100
docker compose top
~~~

If the host just rebooted and lacks boot orchestration to recreate containers previously removed with `down`, you may need to run **`docker compose up -d` with the exact Compose model and project name** after verifying permissions/secrets/volumes; treat that as an intentional deployment action, not a blind default step.

**Note:** Non-systemd hosts or Docker Desktop must have equivalent daemon startup verification. Never run `sudo systemctl restart docker` in production just to "see if policies work."

## 10. Handling Restart Loops in a Controlled Way

A restart policy can inadvertently mask errors. Example:

~~~text
API starts
  -> reads wrong secret
  -> exits 1
  -> Engine restarts
  -> reads wrong secret
  -> exits 1
  -> ...
~~~

Proper response steps:

1. **Inspect logs and exit reasons** before increasing retry limits.
2. **Verify secrets/configs exist** inside the container, without printing actual values.
3. **Verify dependencies:** DNS, ports, DB credentials, schema, migrations.
4. **Verify resources:** CPU/RAM/pids/disk; do not assume exit code 137 is definitely OOM.
5. **Separate transient errors from permanent errors.** Slow DB startup can be retried; malformed config should fail fast and alert.
6. **Add backoff at the application layer** for transient connections rather than spinning the whole process tightly.
7. **Alert if restart counts climb abnormally** or health fails past a threshold.
8. **Never auto-restart non-idempotent side-effecting workers** without deduplication safeguards.
9. **Set log retention policies** so a restart loop does not fill the disk.
10. **Document the root cause fix** and verify post-rollout rather than stopping as soon as the container flips to running.

### Exit 137 and OOMKilled

Command:

~~~bash
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' <CONTAINER_ID>
~~~

- `exit=137` can relate to `SIGKILL`, including operator-sent signals or stop-timeout kills.
- `OOMKilled=true` is stronger evidence of a Docker-recorded OOM kill.
- Correlate with `docker events`, cgroup/host metrics, `docker stats`, and logs.
- Never cut power or force OOM on a shared host as a lab exercise.

### Why Not Put `restart: always` on Every Job?

A migration service can succeed and exit 0. If set to `always`, Docker can keep restarting the process, re-running jobs or causing side effects. Classify each service individually:

| Service | Suggested Policy | Conditions |
| --- | --- | --- |
| HTTP API / worker daemon | `unless-stopped` or `always` | Retries, graceful shutdown, health, and logs |
| Single-instance PostgreSQL/Redis | `unless-stopped` usually fits | Persistent storage, readiness, backup, and recovery |
| One-off migration/seed job | `"no"` or controlled retry | Version tracking, idempotency, and orchestration |
| Per-task queue worker | Depends on design; separate daemon policy from job retry | Avoid duplicates, ack/visibility timeouts |
| Temporary debug tool/profile | `"no"` | Do not auto-start after host reboot |
| Critical infrastructure agent | `always` or `unless-stopped` per maintenance | Clear owner policy and monitoring |

**These are guidelines, not universal rules.** For example, a database managed by a specialized operator may require Docker Engine not to restart it independently; follow that platform's lifecycle instead.

## 11. Availability, RPO/RTO, and Single-Host Limits

Restart policies improve recovery times for **container/process** errors, yet **do not** create host redundancy.

| Risk | How Much Does `restart:` Help? | Additional Measures |
| --- | --- | --- |
| API process crash | Can restart it | Retries, request idempotency, monitoring |
| Redis process crash | Can restart it | AOF/RDB, backups, recovery verification |
| PostgreSQL process crash | Can restart it | WAL/data integrity, backups, replication if needed |
| Unhealthy while process lives | Usually does not auto-restart | App recovery, external alerts/controllers |
| Temporary Docker daemon stop | Policy applies once daemon returns | Daemon auto-start, host operations |
| Host reboot | Containers can return | Boot readiness, mounted storage, secret availability |
| Local disk/volume loss | **Does not** recover data | Off-host backups, snapshots/restore |
| Complete host loss | **Does not** fail over | Another host, HA/DR, external DB/storage |
| Region/network outage | Does not solve | Multi-region HA / networking solutions |
| Revoked or expired secret | Restarts may loop auth failures | Rotation workflow, versioned secrets, alerts |

**RPO** is the maximum acceptable data loss; **RTO** is the maximum allowable recovery time. A single host can achieve an RTO suitable for dev/internal tools, yet will not meet strict SLAs simply because every service has `unless-stopped`.

If no single point of failure is required, consider:

- Multiple hosts / availability zones.
- Load balancers and health-aware traffic routing.
- Database replication/failover.
- Appropriate object storage or distributed storage.
- Off-host backups and periodic restore drills.
- Monitoring, alerting, and on-call rotation.
- An orchestrator or deployment platform matching your needs.

**Do not spin up three API replicas on one Docker host and claim host failure is eliminated.** All three still share one physical machine.

## 12. Security When Designing Self-Recovery

A process crash can stem from bad input handling or application exploitation. Restarting restores availability, not security patches.

Practical rules:

- Never use `privileged: true` or mount the Docker socket just so containers can restart themselves.
- Grant **least privilege** to apps, secrets, database users, and writable mounts.
- Select verified images/tags/digests; never rely on surprise `latest` pulls at boot.
- Keep passwords out of `command`, URLs, logs, and Git-committed Compose files.
- Ensure secret sources/provisioning are available at boot/recreate.
- With file-backed Compose secrets, protect the host files; local Compose is **not a KMS**.
- Attach apps only to necessary networks; do not publish DB/cache ports to the host unnecessarily.
- Set resource limits so a restart loop cannot starve the entire host.
- Never auto-delete volumes or reset the DB on startup failure.
- When an application is exploited, restarting does not replace incident response: isolate, investigate, patch, and rotate any potentially exposed credentials.

### Caution with Boot Scripts and Docker Engine Privileges

Anyone permitted to call the Docker daemon can control containers, mounts, and extensive host resources. A `systemd` unit running `docker compose up` as root must enforce:

- Compose files with strictly restricted write permissions.
- Secret files only in approved paths.
- Verified fixed project names and environments.
- Trusted image references/digests.
- Auditing of unit and deployment changes.
- Never interpolating untrusted variables/paths into root commands.

**Do not turn host administration into a "restart all containers" HTTP endpoint inside a business API.** Operational actions belong on authenticated, authorized, audited control channels.

## 13. Common Troubleshooting

| Symptom | Possible Causes | Checks and Fixes |
| --- | --- | --- |
| API crashes and does not come back | `restart: "no"`, manual stop, container exited too fast before monitoring kicked in, or policy not applied | `config`, `inspect .HostConfig.RestartPolicy`, logs/events |
| `restart: on-failure` skips exit 0 | Policy retries only on non-zero exit | Match policy to service type; do not treat one-off jobs as daemons |
| Host reboots and no containers run | Docker daemon not up, containers were `down`ed, policy `no`/`on-failure`, or manually stopped | Check daemon, `ps -a`, policies, and boot orchestration |
| `always` service revives after daemon restart despite manual stop | `always` semantics on daemon restart | Use `unless-stopped` or an explicit disable workflow |
| `unless-stopped` stays off after reboot | It had been manually stopped previously | Check history; intentionally `start`/`up` |
| Container restart-loops due to missing secret | Persistent config error | Fix secret source/permissions/server credentials; do not escalate privileges |
| `running` yet `unhealthy` | Probe failing while PID 1 stays alive | Health.Log, endpoint, timeouts, Redis/DB readiness |
| Redis restarts and API returns 503 | Startup/dependency race or stale connection | App retry/reconnect, inspect Redis health and readiness |
| API restarts yet still uses old config | `restart` does not recreate container with updated YAML | Run `up -d` with exact model/files/env |
| After `down`, policy does not recreate containers on boot | Container objects were deleted | Run `up` manually or use boot orchestration |
| `down --volumes` wiped Redis/DB data | Project named volumes deleted | Restore backup; never pass `-v` to fix restarts |
| Changed PostgreSQL tag and DB fails to start | Incompatible data format/PGDATA or major version | Read tag docs, back up/upgrade properly; never delete data |
| `on-failure:2` does not immediately log exactly two restarts | Process exited too quickly, retries still underway, Engine semantics differ | Read events, `RestartCount`, timestamps |
| Host boots with Docker daemon `inactive` | Service manager not enabled, mount/disk/daemon failure | Check systemd/desktop, daemon logs, host storage |
| Host port conflict after reboot | Another process started first, two projects publish same port | `ps`, Compose config, host port bindings, service manager |
| Container gets SIGKILL after stop timeout | PID 1 ignores/doesn't forward SIGTERM, grace period too short | `stop_grace_period`, exec form, signal handler, process tree |
| Exit code 137 assumed to be OOM | Could be manual/timeout SIGKILL | Check `OOMKilled`, event signals, host metrics |
| Named volume intact yet DB unready | Crash recovery, mount permissions, disk full, or corruption | DB logs, WAL/recovery, disk/permissions, backups |
| Latest Redis keys missing after power loss | AOF flush policy doesn't sync every write immediately | RPO, appendfsync, persistence metrics, and backups |
| API connection storm after boot | All replicas retry without backoff | Bounded retries, exponential backoff + jitter, pool limits |
| Worker duplicates job after restart | Missing idempotency/ack | Queue semantics, deduplication, transactional processing |
| Logs vanished after `down` | Container deleted, Engine-tied log retention | Central logging/retention and capture before cleanup |
| Docker context on wrong host | Commands hit a different Engine | `docker context show`, project/host identity, change approval |
| Docker Desktop closes apps after OS login | Engine/VM does not auto-start | Configure Desktop/VM per machine policy, verify Engine |
| `compose config` valid yet service won't start | Runtime image/mount/secret/disk/network/permissions | `ps -a`, `logs`, Engine logs, `inspect` |

### Non-Destructive Diagnostic Suite

~~~bash
# 1. Right Engine and project?
docker context show
docker compose ls --all

# 2. Compose model and existing services?
docker compose config --quiet
docker compose ps --all

# 3. Lifecycle reasons via logs/events?
docker compose logs --timestamps --since 10m --tail=100
docker compose events --since 10m --json

# 4. Processes still alive?
docker compose top

# 5. Get API ID then inspect policy/state.
docker compose ps -q app
docker inspect --format '{{json .HostConfig.RestartPolicy}}' <APP_CONTAINER_ID>
docker inspect --format 'state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} count={{.RestartCount}}' <APP_CONTAINER_ID>

# 6. Redis data intact?
docker compose exec cache redis-cli GET lesson:restart

# 7. Current host resource usage?
docker stats --no-stream
~~~

If a container has exited, `docker compose ps -q app` may print nothing; use `docker compose ps --all -q app` or a previously captured ID. Do not remove container objects before reading metadata needed for investigation.

## 14. Process for Selecting a Restart Policy

~~~mermaid
flowchart TD
    A["Compose Service"] --> B{"One-off job?"}
    B -->|"Yes"| C["Prefer restart no<br/>or dedicated idempotent retry"]
    B -->|"No"| D{"Must revive after host reboot?"}
    D -->|"No"| E["on-failure or scheduler-managed policy"]
    D -->|"Yes"| F{"Must manual stop persist across reboot?"}
    F -->|"Yes"| G["unless-stopped"]
    F -->|"No"| H["always if aligned with ops policy"]
    C --> Q["Verify runtime + backups + readiness"]
    E --> Q
    G --> Q
    H --> Q
~~~

This is a **starting** decision tree. Services may be managed externally, implement internal self-healing, or carry completely different constraints. Always test in a comparable environment and document the rationale.

### Checklist Before Approving a Single-Host Deployment

1. **Right project and Docker context**; never reuse one fixed project name across independent environments.
2. **Right image/digest** and version compatibility; never depend on uncontrolled `latest` tags.
3. **Every service has a justified restart policy**, rather than blindly setting `always` on all jobs.
4. **Docker daemon auto-start plan** exists for the chosen host/OS.
5. **Post-manual-stop behavior** of `always` vs. `unless-stopped` is understood.
6. **Startup does not assume ordering after daemon restart**; apps implement retry/backoff.
7. **Meaningful healthchecks**, separating liveness and readiness where needed.
8. **Stateful dependencies store data in proper volumes**, never in a DB container writable layer.
9. **Off-host backups and restore tests exist**, not merely a local named volume.
10. **RPO/RTO are known**, without advertising single-host as HA.
11. **Graceful shutdown:** PID 1, SIGTERM, `stop_grace_period`, flushing, and finishing in-flight work.
12. **Workers have idempotency/ack** to avoid duplicate execution on restart.
13. **No restart loops from static config/secret errors**; proper alerts and guardrails.
14. **CPU/RAM/PID limits**, disk capacity checks, and log rotation.
15. **Configs and secrets ready after boot**, with file/mount permissions verified.
16. **Published ports and networks** do not collide after restarts/recreations.
17. **Config deployment process** uses `up`, not confused with `restart`.
18. **Manual operations are audited**, never unexpectedly reviving maintenance-stopped services.
19. **Startup/restart metrics monitored** with enough logs to pinpoint root causes.
20. **Host reboot runbook** with designated owner and post-boot smoke tests.
21. **Never use `down --volumes`** unless explicitly authorized to destroy data.
22. **Separate host-failure/restore plan** outside restart policies.

## 15. Knowledge Self-Check

**Q1.** What does `restart: unless-stopped` do when the Python API exits with code 23?  
**Answer:** The Docker Engine can automatically restart the process/container per policy if monitoring/restart criteria are met.

**Q2.** Does `restart: on-failure` guarantee the API starts when the server reboots?  
**Answer:** No. `on-failure` does not start containers solely due to a Docker daemon restart.

**Q3.** How do `restart: always` and `unless-stopped` differ when a container was manually stopped before a daemon restart?  
**Answer:** `always` can restart after the daemon restarts, whereas `unless-stopped` preserves the manual-stop state.

**Q4.** If `docker compose down` ran before a reboot, will `restart: always` recreate the container?  
**Answer:** No. `down` deleted the container object; `up` or boot orchestration is required to recreate it.

**Q5.** Are `docker compose stop app` and a process crash treated identically by restart policies?  
**Answer:** No. Manual stops are recognized by the Engine and do not trigger the policy to immediately override the operator.

**Q6.** Will a `running` yet `unhealthy` container auto-restart via `unless-stopped`?  
**Answer:** Normally no. Healthchecks do not terminate PID 1; restart policies react to process/container exits.

**Q7.** Why is `depends_on: condition: service_healthy` insufficient after a Docker host reboot?  
**Answer:** Docker Engine restarts containers individually per policy without necessarily re-running the Compose dependency graph orchestration; apps still need retries.

**Q8.** Does `docker compose restart api` apply newly edited environment variables or secret mounts from YAML?  
**Answer:** No. `restart` does not recreate containers from the updated Compose model; use `up` appropriately.

**Q9.** Does `depends_on.db.restart: true` guarantee the API restarts if the DB process crashes and the Engine restarts it?  
**Answer:** No. It applies to certain explicit Compose actions on the dependency, not propagating every Engine-level crash restart.

**Q10.** Why is `restart: always` usually bad for a one-off migration?  
**Answer:** The job may re-run even after exiting 0, repeating side effects; use orchestration, version tracking, and idempotency instead.

**Q11.** If the Docker daemon does not start after an OS reboot, do container restart policies take effect?  
**Answer:** Not until the Engine returns. Manage the Docker daemon/service manager appropriately.

**Q12.** Do a Redis named volume and AOF guarantee zero bytes lost on sudden host power failure?  
**Answer:** No. It still depends on fsync policy, storage, and backups; define real RPO.

**Q13.** Does `exit 137` always mean insufficient RAM?  
**Answer:** No. It can result from any `SIGKILL`; inspect `OOMKilled`, events, and metrics.

**Q14.** After an API process restarts, does the container ID necessarily change?  
**Answer:** No. Docker restarts the process inside the same container object, usually keeping the ID; `up --force-recreate` creates a new object.

**Q15.** Why does the lab expose `POST /lab/crash` only on loopback?  
**Answer:** That endpoint intentionally kills the process without production authentication; it must never be exposed on a network.

**Q16.** Why does the lab app provide both `/healthz` and `/readyz`?  
**Answer:** To distinguish a live process from whether the Redis dependency is ready for business requests.

**Q17.** When running `docker compose stop cache`, does Compose automatically restart the API to "fix the dependency"?  
**Answer:** Not by default. The app should return an appropriate status, retry/reconnect, and wait for cache recovery.

**Q18.** Why might a restarted one-off worker duplicate a job?  
**Answer:** If it executed a side effect before acknowledging and then crashed, the rerun can repeat it; use idempotency, transactions, and queue semantics.

**Q19.** If a physical host fails completely, does `restart: always` move services to another host?  
**Answer:** No. Single-host Compose does not provide multi-host failover; separate HA/DR/restore is required.

**Q20.** Why should `down --volumes` never be in a runbook for fixing an API crash?  
**Answer:** It can delete database/cache/upload named volumes and lose data without fixing the crash cause.

**Q21.** If you update `POSTGRES_PASSWORD_FILE` on the host and restart an existing DB, does the role password change?  
**Answer:** No. The official image's init variables do not update role passwords on an already-initialized database; rotate inside the DB.

**Q22.** Does a `Type=oneshot` systemd unit running `docker compose up -d` supervise the API process?  
**Answer:** No. It bootstraps Compose; Docker Engine policies or another monitoring system handle process lifecycles.

**Q23.** After a host reboot, what must be checked before declaring the app recovered?  
**Answer:** Docker Engine, container state/health, DB/cache readiness, networks/ports, volume data, secret sources, and business smoke tests.

**Q24.** Why should a restart loop caused by a bad secret never be "fixed" with `privileged: true`?  
**Answer:** It is a config/authentication error; privileged raises security risk without making the secret valid.

**Q25.** Where can you inspect a container's actual active restart policy?  
**Answer:** `docker inspect --format '{{json .HostConfig.RestartPolicy}}' <ID>` using the actual container ID.

**Q26.** Why should `restart: "no"` be quoted?  
**Answer:** To avoid ambiguity with older YAML parsers that treat bare `no` as a boolean.

**Q27.** When `docker compose ps` hides exited containers, how do you inspect them?  
**Answer:** `docker compose ps --all` or `docker ps -a` filtered by project, then check ID/inspect.

**Q28.** If a dev environment lacks Docker Engine auto-start after login, is `unless-stopped` enough?  
**Answer:** No. Docker Desktop/VM/daemon must actually be running before the policy can take effect.

**Remember:** Docker Engine restart policies solve **part of container lifecycle management**, not all of single-host operations. Choose `restart` per service, understand `manual stop` vs. `host reboot`, protect named volumes, configure Docker daemon auto-start, implement retries/readiness, and build evidence-backed runbooks. If a host is lost completely, you need backups/DR or an architecture beyond one host.

## References

- Docker Docs — [Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): `no`, `on-failure`, `always`, `unless-stopped`; manual stop, daemon restart, and monitoring conditions.
- Docker Docs — [Compose Services: `restart`](https://docs.docker.com/reference/compose-file/services/#restart): syntax and semantics of restart policies in Compose.
- Docker Docs — [`docker compose restart`](https://docs.docker.com/reference/cli/docker/compose/restart/): restart behavior and why it does not apply new YAML.
- Docker Docs — [Compose `depends_on` and startup order](https://docs.docker.com/compose/how-tos/startup-order/): `service_healthy` and `depends_on.restart: true`.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): creating/recreating containers and reconciling Compose models.
- Docker Docs — [`docker compose stop`](https://docs.docker.com/reference/cli/docker/compose/stop/), [`start`](https://docs.docker.com/reference/cli/docker/compose/start/), and [`down`](https://docs.docker.com/reference/cli/docker/compose/down/): service lifecycle, differences between stop/down/volumes.
- Docker Docs — [Configure Docker to start on boot](https://docs.docker.com/engine/install/linux-postinstall/#configure-docker-to-start-on-boot-with-systemd): systemd/daemon auto-start on Linux.
- Docker Docs — [Live restore](https://docs.docker.com/engine/daemon/live-restore/): option to keep containers running across daemon restarts, distinct from host reboots and app crashes.
- Docker Docs — [Compose Volumes](https://docs.docker.com/compose/how-tos/volumes/): named volumes and data preservation.
- Docker Docs — [Use secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): providing per-service file-backed secrets and `*_FILE`.
- Docker Docs — [`docker compose events`](https://docs.docker.com/reference/cli/docker/compose/events/), [`ps`](https://docs.docker.com/reference/cli/docker/compose/ps/), [`logs`](https://docs.docker.com/reference/cli/docker/compose/logs/): lifecycle observation and diagnostics.
- Docker Docs — [`docker inspect`](https://docs.docker.com/reference/cli/docker/inspect/) and [`docker stats`](https://docs.docker.com/reference/cli/docker/container/stats/): inspecting actual policies, state, OOMKilled, RestartCount, and resources.
- Docker Official Image — [Redis](https://hub.docker.com/_/redis): AOF/RDB persistence and data directory.
- Docker Official Image — [PostgreSQL](https://github.com/docker-library/docs/blob/master/postgres/README.md): data directory, init scripts, `POSTGRES_PASSWORD_FILE`, and limits when data already exists.
