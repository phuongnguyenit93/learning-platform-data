# Simulating DNS, Port, File Permission, and Unready Dependency Faults

In the **Integrated Exercises** chapter of module **DEVOPS_DOCKER_COMPOSE**, the goal is not merely writing a valid `compose.yaml`, but **identifying, reproducing, isolating, and resolving faults in running multi-container applications**. An "API unreachable" symptom can stem from an unresolvable service DNS name, two containers claiming the same host port, a process lacking write permission to a path, or a database/cache that is `running` yet not yet accepting connections. All four can produce a similar user-facing symptom while having completely different root causes and fixes.

This lab provides a **Python HTTP API + Redis** stack with networks, named volumes, variable interpolation, healthchecks, `depends_on`, and an optional smoke test. After proving a healthy baseline, you will **inject each fault intentionally via override files**, record symptoms, run diagnostic commands, fix the configuration, run verification checks, and return the project to a clean state. No host Python installation is required because all code runs inside containers.

> **Safety:** All stop, recreate, or port-collision steps must target strictly an **isolated lab Docker project with test data**. Never apply fault overrides, `down`, or `--force-recreate` to customer-facing Compose projects. Never run `down --volumes` or `docker system prune` to fix simple bugs. With a remote Docker Engine, host ports and bind mounts belong to **the daemon's host**, not automatically to the laptop running the CLI.

## 1. Required Outcomes

After completing this lesson, learners can:

1. Verify the **exact Docker context, Compose project, `-f` file list, `--env-file` values, and profiles** before intervening.
2. Distinguish a **DNS resolution failure** from a **connection failure to a resolved service**, without hardcoding container IPs to work around it.
3. Explain why an **already-allocated host port** prevents publishing a port, while service-to-service traffic uses `api:8000` instead of host ports.
4. Diagnose **read-only bind mounts**, UID/GID ownership, and distinguish `PermissionError` from Docker Engine/SELinux restrictions.
5. Compare `depends_on.condition: service_started` vs. `service_healthy`, and recognize a dependency that is **running yet not ready**.
6. Understand that `docker compose config --quiet` validates only the model, whereas `ps`, `logs`, health endpoints, probes, and exit codes verify runtime behavior.
7. Apply **intentional negative tests**: predict the failure point, prove the observed error, prove the fix, and verify recovery.
8. Preserve the Redis named volume across recreations and standard teardowns without accidentally deleting data while testing other faults.

### Map of the Four Scenarios

| Scenario | How Fault Is Injected | Primary Symptom | Decisive Check |
|---|---|---|---|
| **DNS** | API points `REDIS_HOST=cache-does-not-exist.invalid` | `/live` 200; `/ready` 503 with DNS reason | `getaddrinfo` inside **API container** and network membership |
| **Port** | Enable `port_holder` publishing `127.0.0.1:8096` while API holds it | Compose reports port already allocated / address in use; service fails to start | `docker compose port`, `docker ps`, and host port bindings |
| **File permission / read-only** | Override replaces named log volume with read-only `./logs` bind mount | API exits with `Read-only file system` traceback opening log | `config` effective mounts, `logs api`, and mount/UID metadata |
| **Unready dependency** | Redis intentionally runs `sleep 18`; API waits only on `service_started` | Web is `running` and `/live` 200 yet `/ready` stays 503 before turning 200 | HTTP timeline, Redis healthcheck, and `depends_on` condition |

**Never guess the root cause from HTTP 503 alone.** Treat it as a signal to classify further with DNS, TCP/port, filesystem, or lifecycle evidence.

## 2. Architecture and Network Boundaries

```mermaid
flowchart LR
    H["Client on Docker host"] -->|"127.0.0.1:8096 (dev override only)"| A["api:8000 — Python"]
    S["smoke — test profile"] -->|"http://api:8000"| A
    A -->|"DNS cache → TCP 6379"| R["cache — Redis"]
    R --> V[("cache_data — AOF")]
    A --> L[("api_logs — log volume")]
    F["faults/*.yaml"] -.->|"Merge one fault at a time"| A
    F -.-> R
    F -.-> P["port_holder — port-fault profile"]
    P -.->|"Competes for host port 8096"| H
```

Two networks are used:

- **`frontend_net`:** API and smoke communicate using service DNS `api`. The API publishes to host loopback **only when merged with** `overlays/local.yaml`.
- **`backend_net`:** API and Redis communicate using DNS `cache`. Redis **does not publish port 6379 to the host**; `backend_net` sets `internal: true` to curb unwanted connectivity, without replacing Redis authentication in production.

**Important:** `localhost` inside the API is the API container itself, not Redis; `localhost` inside `smoke` is the smoke container, not the API. Services on the same network call `cache:6379` or `api:8000` instead of hardcoded container IPs or host ports.

## 3. Lab Tree and Preparation

Create this structure in a fresh working directory:

```text
compose-fault-lab/
├── compose.yaml
├── env/
│   └── lab.env
├── app/
│   ├── server.py
│   └── smoke.py
├── overlays/
│   └── local.yaml
├── faults/
│   ├── dns.yaml
│   ├── port.yaml
│   ├── readonly.yaml
│   └── startup.yaml
└── logs/                    # empty; used by the read-only fault
```

Inside `compose-fault-lab`, create directories `app`, `env`, `overlays`, `faults`, and `logs`. Shell examples assume **Bash on Linux/macOS/WSL2**, Docker Compose V2, and Docker Engine running **Linux containers**. If using PowerShell, adapt function, loop, and variable syntax; if Docker Desktop uses a remote context, confirm where `localhost` ports bind.

### `env/lab.env`

```dotenv
API_PORT=8096
APP_REV=baseline
```

This file contains **only non-sensitive values** interpolated by the Compose CLI. If the shell already has `export API_PORT=...`, the shell value can take precedence over the file. Run `docker compose config` to verify the actual host port instead of trusting the env file blindly.

**Secrets note:** The lab's Redis has no password and sits on an internal project network. Production requires authentication, proper TLS/network policies, and a secret manager; never store DB passwords in lab files or dump credential-bearing `docker compose config` into CI logs.

## 4. Writing a Python App with Distinct Liveness and Readiness

Create `app/server.py`:

```python
import json
import os
import signal
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PORT = int(os.environ.get("PORT", "8000"))
REDIS_HOST = os.environ.get("REDIS_HOST", "cache")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
APP_REV = os.environ.get("APP_REV", "baseline")
LOG_PATH = os.environ.get("LOG_PATH", "/var/log/lesson/startup.log")


def redis_request(*items):
    request = b"*" + str(len(items)).encode() + b"\r\n"
    for item in items:
        raw = str(item).encode("utf-8")
        request += b"$" + str(len(raw)).encode() + b"\r\n" + raw + b"\r\n"

    with socket.create_connection((REDIS_HOST, REDIS_PORT), timeout=1.5) as sock:
        sock.settimeout(1.5)
        sock.sendall(request)
        with sock.makefile("rb") as stream:
            response = stream.readline().strip()

    if response.startswith(b"+"):
        return response[1:].decode("utf-8")
    if response.startswith(b":"):
        return int(response[1:])
    raise RuntimeError("Redis response was not supported")


def check_redis():
    try:
        socket.getaddrinfo(REDIS_HOST, REDIS_PORT)
    except socket.gaierror:
        return False, "dns_resolution_failed"

    try:
        if redis_request("PING") == "PONG":
            return True, "ready"
    except (OSError, RuntimeError):
        return False, "connect_or_response_failed"
    return False, "unexpected_ping_result"


class Handler(BaseHTTPRequestHandler):
    def json_response(self, code, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        route = self.path.split("?", 1)[0]

        if route == "/live":
            self.json_response(200, {"process": "running", "rev": APP_REV})
            return

        if route == "/ready":
            ready, reason = check_redis()
            self.json_response(
                200 if ready else 503,
                {"ready": ready, "reason": reason},
            )
            return

        if route == "/version":
            self.json_response(200, {"rev": APP_REV})
            return

        if route == "/counter":
            try:
                value = redis_request("INCR", "lab:count")
                self.json_response(200, {"count": value})
            except (OSError, RuntimeError):
                self.json_response(503, {"error": "cache_unavailable"})
            return

        self.json_response(404, {"error": "not_found"})


def main():
    # Mandatory file write at startup: used to demonstrate read-only mount errors.
    with open(LOG_PATH, "a", encoding="utf-8") as output:
        output.write("api_boot rev=" + APP_REV + "\n")

    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)

    def stop(signum, frame):
        print(f"[api] received signal={signum}", flush=True)
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    print(f"[api] listening port={PORT} rev={APP_REV}", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
```

**How to read the behavior:**

- `/live` returns 200 whenever the HTTP process responds, **without checking Redis**.
- `/ready` returns 200 when `REDIS_HOST` resolves and Redis answers PONG; on bad DNS it returns 503 `dns_resolution_failed`; if DNS resolves yet connecting/replying fails, it returns 503 `connect_or_response_failed`.
- `/counter` increments a test key in the Redis AOF named volume. This is a **state-mutating path**; never use it as a production healthcheck.
- `main()` writes `startup.log` before binding HTTP. With a read-only log mount, the API exits with `OSError`/`PermissionError` or `Errno 30: Read-only file system`. Failing **before the web server starts** lets us diagnose it cleanly via `logs api`.
- The Python HTTP server and minimal RESP implementation are **strictly for the lab**, lacking production authentication, TLS, or retries. Returning diagnostic `reason` strings helps learning; production endpoints should not leak internal topology or stack traces to the Internet.

### `app/smoke.py`

```python
import json
import os
import time
import urllib.error
import urllib.request


BASE_URL = os.environ.get("BASE_URL", "http://api:8000")
EXPECTED_REV = os.environ.get("EXPECTED_REV", "baseline")


def fetch(route):
    with urllib.request.urlopen(BASE_URL + route, timeout=3) as response:
        return response.status, json.load(response)


def main():
    # Bounded retry to tolerate small startup latency without hanging CI forever.
    for attempt in range(20):
        try:
            status, data = fetch("/ready")
            if status == 200 and data.get("ready") is True:
                break
        except (OSError, urllib.error.URLError, ValueError):
            pass
        time.sleep(1)
    else:
        raise SystemExit("SMOKE_FAIL: API not ready before timeout")

    status, info = fetch("/version")
    if status != 200 or info.get("rev") != EXPECTED_REV:
        raise SystemExit(
            f"SMOKE_FAIL: expected={EXPECTED_REV} actual={info}"
        )

    print(f"SMOKE_PASS rev={EXPECTED_REV}", flush=True)


if __name__ == "__main__":
    main()
```

`smoke` **does not increment the Redis counter**. It exits `0` only when readiness and revision match expectations. This does not prove all business behavior; real projects also need integration tests, authorization checks, and monitoring.

## 5. `compose.yaml` — Baseline Model

Create `compose.yaml` in the lab root:

```yaml
name: integrated-fault-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 3s
      timeout: 2s
      retries: 12
      start_period: 3s
    networks:
      - backend_net

  api:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "-u", "server.py"]
    environment:
      PORT: "8000"
      REDIS_HOST: cache
      REDIS_PORT: "6379"
      APP_REV: ${APP_REV:-baseline}
      LOG_PATH: /var/log/lesson/startup.log
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: api_logs
        target: /var/log/lesson
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 3s
      timeout: 3s
      retries: 6
      start_period: 3s
    stop_grace_period: 10s
    networks:
      - frontend_net
      - backend_net

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    working_dir: /app
    command: ["python", "smoke.py"]
    environment:
      BASE_URL: http://api:8000
      EXPECTED_REV: ${APP_REV:-baseline}
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      api:
        condition: service_healthy
    networks:
      - frontend_net

volumes:
  cache_data:
  api_logs:

networks:
  frontend_net:
  backend_net:
    internal: true
```

**Intentional design:**

- No `ports` in base. Service-to-service calls traverse the Docker network, letting CI run multiple projects without web port collisions.
- `cache` uses Redis AOF on named volume `cache_data` without publishing `6379`.
- `api` uses a **read-only source bind mount** and a **writable** `api_logs` named volume, letting us inject log-mount faults without touching source code.
- `depends_on: service_healthy` in the baseline makes the API wait until Redis passes its healthcheck before starting.
- `smoke` runs only when targeted directly or via profile `test`.
- `frontend_net` serves API/smoke; `backend_net` connects API/Redis. `internal: true` does not replace production authorization and network policies.

### `overlays/local.yaml` — Lab-Only Host Port

```yaml
services:
  api:
    ports:
      - "127.0.0.1:${API_PORT:-8096}:8000"
```

If port 8096 is already occupied on your Docker host, change `API_PORT` in `env/lab.env` to a free port and **update all curl URLs accordingly**. The port-conflict scenario collides against whatever `API_PORT` value is interpolated, not necessarily 8096.

### Keep the Same Flag Set Throughout the Lab

Inside **one Bash session** in `compose-fault-lab`, define a helper function:

```bash
compose() {
  docker compose \
    --env-file ./env/lab.env \
    -p integrated-fault-lab \
    -f compose.yaml -f overlays/local.yaml \
    "$@"
}
```

From here, `compose config --quiet` invokes `docker compose` with the full file list, project, and env. To inject a fault, run `compose -f faults/dns.yaml ...`, appending `-f` **after the base and local overlay**. Because a Bash function lives only in the current shell, redefine it if you open a new terminal or invoke the full `docker compose` command.

**Never reorder `-f`:** `-f compose.yaml -f overlays/local.yaml -f faults/....yaml`. Most relative paths across multiple `-f` files resolve relative to the first base file; `./logs` in a fault override resolves from `compose-fault-lab`, **not `faults/logs`**.

## 6. Running Baseline and Capturing Healthy Evidence First

### 6.1. Preflight

```bash
docker context show
docker compose version
docker info --format '{{.OSType}}/{{.Architecture}}'

compose config --quiet
compose config
```

Before starting:

1. Docker Engine must run in **Linux containers mode** on the intended host.
2. `./app/server.py` and `./app/smoke.py` exist; `create_host_path: false` prevents Compose from creating missing bind paths automatically.
3. `compose config` shows `api` attached to `frontend_net` and `backend_net`, `REDIS_HOST: cache`, the named log volume, and published port `127.0.0.1:8096` from the local overlay.
4. `cache` defines its healthcheck and volume, with no host port `6379`.
5. No fault overlays or extra profiles are enabled during baseline.
6. If `COMPOSE_PROFILES` is set in your shell/env, unset unwanted profiles before proceeding.

**`config --quiet` checks only parsing, merging, and interpolation**—not Docker DNS, host port availability, or container mount permissions. Full `config` output in other projects can expose secrets, so never post it to public CI logs.

### 6.2. Start the Core Stack

```bash
compose up -d
compose ps --all
compose logs --timestamps --tail=80 api cache
```

Give healthchecks time to settle. On machines supporting `docker compose up --wait`, you can use `--wait --wait-timeout 60` as a readiness gate, though it **neither guarantees zero downtime nor auto-rolls back on error**.

Test from the **Docker host**:

```bash
curl -i http://127.0.0.1:8096/live
curl -i http://127.0.0.1:8096/ready
curl -i http://127.0.0.1:8096/version

compose port api 8000
compose --profile test run --rm smoke
```

Expected results:

| Check | Expected Healthy Baseline |
|---|---|
| `/live` | 200, process running |
| `/ready` | 200, `ready=true`, `reason=ready` |
| `/version` | `rev=baseline` |
| `compose port api 8000` | `127.0.0.1:8096` (or your overridden `API_PORT`) |
| `compose --profile test run --rm smoke` | Prints `SMOKE_PASS rev=baseline`, exits 0 |
| `compose ps --all` | `api` and `cache` running/healthy; one-off `smoke` removed by `--rm` |

### 6.3. Verify Network and Named Volume

```bash
compose exec api python -c 'import socket; print(socket.getaddrinfo("cache", 6379)[0][4])'
compose exec cache redis-cli PING

curl -i http://127.0.0.1:8096/counter
compose exec cache redis-cli GET lab:count
```

`getaddrinfo("cache", 6379)` returns the Docker DNS IP **inside the API container**. That IP can change on recreation; **never copy it into env vars or `/etc/hosts`**. `redis-cli PING` returns `PONG`, and the counter increments inside `cache_data`.

**`GET lab:count` is not guaranteed to be `1`** if the volume persisted from an earlier practice run. Never run `down --volumes` just to force it back to 1; record your actual baseline.

## 7. Methodical Principle for Investigating Intentional Faults

For every fault:

1. **Hypothesis:** Is the fault in DNS, host port, filesystem, or startup dependency?
2. **Negative expectation:** Which command or endpoint should fail, and with which exit code or HTTP status?
3. **Execute inside the lab project:** Merge strictly one fault override; decide whether recreation or starting an optional service is needed.
4. **Objective observation:** Run `config`, `ps --all`, `logs`, HTTP probes, and DNS/port/mount checks.
5. **Fix the root cause:** Never hardcode IPs, never `chmod 777`, never wipe volumes, and never raise timeouts endlessly.
6. **Positive post-fix verification:** Health and smoke pass, logs are clean, and Redis data remains intact.
7. **Document findings:** Timestamp, `-f` list, expected vs. actual, root cause, corrective action, and prevention.

### Evidence Ladder

| Evidence | What It Tells You | What NOT to Infer |
|---|---|---|
| `compose config --quiet` PASS | YAML/merge/interpolation valid | Host port is free, DNS works, or mounts are writable |
| `compose ps --all` | Container lifecycle states | Business logic works properly |
| `/live` 200 | API process is serving HTTP | Redis is ready |
| `/ready` 503 with DNS reason | API cannot resolve configured hostname | Host-wide Docker DNS is broken; might just be a typo |
| Port bind error | A service failed to publish its host port | Internal Docker network ports also failed |
| Traceback `Read-only file system` | Process cannot write to that specific mount/path | Need broad `chmod` or `privileged` |
| `service_started` | Dependency container started | App inside dependency accepts connections |
| Smoke PASS | Checked assertions passed at probe time | All transactions, secrets, and prod data are safe |

## 8. Fault 1 — Wrong DNS Service Name

### 8.1. `faults/dns.yaml`

Create the file:

```yaml
services:
  api:
    environment:
      REDIS_HOST: cache-does-not-exist.invalid
```

`cache-does-not-exist.invalid` is deliberate: `.invalid` is reserved for invalid domain names, ensuring resolution fails. Compose still defines service `cache`, the network still exists, and Redis stays healthy. **Only the hostname the API tries to reach is wrong.**

### 8.2. Activate on the API While Leaving Redis Untouched

With baseline running:

```bash
compose -f faults/dns.yaml config --quiet

compose -f faults/dns.yaml \
  up -d --no-deps --force-recreate api
```

Meaning:

- `-f faults/dns.yaml` **adds a final override layer**.
- `--force-recreate api` ensures the API picks up the new environment; do not use `restart api`, which does not apply updated container environments.
- `--no-deps` leaves baseline Redis untouched.
- Valid `config` does not guarantee the DNS hostname matches a real service.

### 8.3. Observe and Classify

```bash
compose -f faults/dns.yaml ps --all
compose -f faults/dns.yaml logs --tail=80 api
curl -i http://127.0.0.1:8096/live
curl -i http://127.0.0.1:8096/ready
```

Normally `/live` stays 200 while `/ready` returns 503:

```json
{"ready": false, "reason": "dns_resolution_failed"}
```

Check DNS inside the API's actual network namespace:

```bash
compose -f faults/dns.yaml \
  exec api python -c 'import socket; print(socket.getaddrinfo("cache", 6379)[0][4])'

compose -f faults/dns.yaml \
  exec api python -c 'import socket; socket.getaddrinfo("cache-does-not-exist.invalid", 6379)'
```

The first succeeds because API and Redis share `backend_net`. The second **raises `socket.gaierror` and exits non-zero**, proving the configured hostname is wrong. Meanwhile `compose exec cache redis-cli PING` still returns `PONG`: Redis itself is healthy.

### 8.4. Fix and Verify

Drop the fault override and recreate the API from the baseline model:

```bash
compose up -d --no-deps --force-recreate api

curl -i http://127.0.0.1:8096/ready
compose --profile test run --rm smoke
```

Expect `/ready` 200 and `SMOKE_PASS rev=baseline`. Inspect `compose config` to verify `REDIS_HOST: cache`.

**Root-cause lesson:** when the Compose service name is `cache`, use that name (or an explicitly configured network alias) from services on the same network. Never work around DNS errors with static container IPs, which change on recreation. For real DNS errors, check shared network membership, custom aliases, network attachments, and Docker context—never assume every `Name or service not known` means "daemon DNS is broken".

### 8.5. Exercise Variant

Try `REDIS_HOST=localhost` and predict the result. `localhost` inside the API container is not Redis. `getaddrinfo("localhost")` normally **succeeds**, yet TCP 6379 gets `connection refused`, causing `/ready` to return `connect_or_response_failed`—**a different error class than DNS failure**. This cleanly separates "hostname resolved, target not listening" from "hostname failed to resolve".

## 9. Fault 2 — Host Port Conflict

Port failures come in two common forms:

- **Host port conflict:** two containers or host processes try to bind the same IP/protocol/port.
- **Wrong port usage:** container A calls `localhost:8096` instead of `api:8000`, or the API isn't listening inside its container.

Here we intentionally create a **host port conflict** without modifying networks or Redis.

### 9.1. `faults/port.yaml`

```yaml
services:
  port_holder:
    image: python:3.12-alpine
    profiles: ["port-fault"]
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:${API_PORT:-8096}:8000"
    networks:
      - frontend_net
```

`port_holder` is a dummy web container competing for **the API's exact host port**. Profile `port-fault` keeps it **off by default** in baseline runs. Do not publish Redis 6379 or use real data.

### 9.2. Trigger the Fault While Baseline API Holds the Port

First confirm the baseline API is healthy and inspect its port:

```bash
compose port api 8000
curl -i http://127.0.0.1:8096/ready
```

Then try starting **only** `port_holder`:

```bash
compose -f faults/port.yaml --profile port-fault \
  config --quiet

compose -f faults/port.yaml --profile port-fault \
  up -d port_holder
```

While the API already binds 8096, the second command **is expected to fail** due to duplicate IP:port publishing. Docker emits messages such as `port is already allocated` or `bind: address already in use` depending on Engine/OS. **A negative test PASSES when the expected error occurs**, not when the CLI exits `0`.

If `port_holder` unexpectedly starts, do not assume Docker is broken. Maybe the baseline API wasn't holding the port, `API_PORT` was overridden, another Docker context was active, or the IP/protocol bindings didn't match. Inspect **the effective config and running containers** rather than guessing.

### 9.3. Check Who Owns the Host Port

```bash
compose ps --all
compose port api 8000

compose -f faults/port.yaml --profile port-fault ps --all

docker ps --format '{{.Names}}  {{.Ports}}'
```

To check host sockets as well:

```bash
# Run on the Linux Docker daemon host itself, not necessarily your laptop:
ss -ltn
```

You can also use `lsof -iTCP:8096 -sTCP:LISTEN` where supported. On Docker Desktop/VMs or remote Docker contexts, proxy/port-forwarding processes live on the VM/host layer—**never inspect `ss` only on your laptop** and assume the daemon host port is free.

### 9.4. Fix Without Killing Unrelated Processes

In the lab, leave the API and Redis networks untouched and remove only the test fault container:

```bash
compose -f faults/port.yaml --profile port-fault \
  rm -sf port_holder

compose ps --all
curl -i http://127.0.0.1:8096/ready
compose --profile test run --rm smoke
```

`rm -sf` targets **strictly `port_holder`** in the lab project; never run `docker rm -f` on containers with unknown owners. In production, allocate an **approved** free port, update host port and proxy/ingress mappings cleanly, or route through one shared gateway. Never blindly kill a host PID holding a port—it may belong to another critical service.

### 9.5. Merge Trap When Changing Ports

If base declares `ports: ["8096:8000"]`, adding `ports: ["8097:8000"]` in an override **does not automatically delete the base mapping**. Compose merges port lists specifically, often keeping **both mappings**. That is why the lab base **publishes no ports**, letting `overlays/local.yaml` add one controlled mapping.

**Always inspect `docker compose ... config` before deploying**, especially when changing `-f` files or removing ports for CI/production. Different project names namespace containers, networks, and volumes—**not host IP:port pairs**.

## 10. Fault 3 — Unwritable File Due to Read-Only Bind Mount

An API can exit immediately on startup even with valid code and images if it writes logs, sessions, or uploads to an unwritable mount. On native Linux, UID/GID and SELinux affect this; on Docker Desktop, file sharing and VM layers add nuances. To keep the lab **reproducible across platforms**, we use an explicit `read_only: true` mount rather than asking everyone to `chmod` host files.

### 10.1. `faults/readonly.yaml`

First ensure `./logs` exists on the host and is an **empty lab folder** (no real data). Create the fault override:

```yaml
services:
  api:
    volumes:
      - type: bind
        source: ./logs
        target: /var/log/lesson
        read_only: true
        bind:
          create_host_path: false
```

In the base file, the API mounts named volume `api_logs` at **the same target** `/var/log/lesson`. Compose merges volume entries by **container target**, so this override replaces the effective mount at that path with a read-only bind mount. Because it is merged after the base file, `./logs` still resolves relative to **the first `compose.yaml` directory**.

**Never alter `./app` or real named volumes to simulate this error.** This override swaps only one demo mount.

### 10.2. Trigger and Observe

```bash
compose -f faults/readonly.yaml config --quiet
compose -f faults/readonly.yaml config

compose -f faults/readonly.yaml \
  up -d --no-deps --force-recreate api

compose -f faults/readonly.yaml ps --all
compose -f faults/readonly.yaml logs --tail=100 api
```

`up -d` may return before the API process crashes; **exit code `0` from `up -d` does not guarantee the app stays up**. Because Python calls `open(LOG_PATH, "a")` before starting the HTTP server, logs show an error like:

```text
OSError: [Errno 30] Read-only file system: '/var/log/lesson/startup.log'
```

The exact exception (`OSError`/`PermissionError`) depends on kernel and failure type. What matters is **spotting the failed write path and read-only effective mount**, not memorizing one literal error string.

### 10.3. Diagnose at the Right Layer

Inspect the effective model from `compose -f faults/readonly.yaml config`:

- `api.volumes` should show target `/var/log/lesson`, host source `./logs`, and `read_only: true`.
- If `api_logs` still appears at that target, check `-f` ordering and actual merge behavior rather than guessing.
- Do not get misled by `/app` (`app/server.py`) being read-only: the app **reads** code from `/app` fine, yet must **write** logs to `/var/log/lesson`.
- Once the container exits, `compose exec api` cannot attach; run `ps --all` and `logs api` first.

You can probe with a one-off container using the broken mount, **strictly in the lab**:

```bash
compose -f faults/readonly.yaml \
  run --rm --no-deps --entrypoint sh api \
  -c 'id; ls -ld /var/log/lesson; touch /var/log/lesson/probe'
```

`touch` **is expected to fail** on the read-only mount; because this attempts a write, use it only on lab folders. `run` omits service host ports by default, avoiding port conflicts with any existing API container; `--no-deps` avoids starting Redis when checking only filesystem behavior.

### 10.4. Fix the Root Cause

Drop the fault override so the API reverts to the writable named log volume:

```bash
compose up -d --no-deps --force-recreate api

compose ps --all
compose logs --tail=80 api
curl -i http://127.0.0.1:8096/ready
compose --profile test run --rm smoke
```

**Never "fix" a read-only mount with `chmod 777`**: if a container mount is read-only, changing file mode bits cannot make the filesystem writable. Fix the mount configuration and designate an authorized writable path.

### 10.5. Real-World Variant: UID/GID and Permissions

If a mount **is writable** yet the container user lacks host-path permissions:

```bash
# Run only while the API container is running:
compose exec api id
compose exec api sh -c 'ls -ld /var/log/lesson; ls -l /var/log/lesson'
```

Analysis:

| Symptom | Likely Cause | Fix Direction |
|---|---|---|
| `Read-only file system` | `:ro` / `read_only: true` mount or read-only rootfs | Use a writable mount for paths needing writes; do not loosen whole rootfs |
| `Permission denied` on writable bind | UID/GID, ACLs, host file sharing, SELinux/AppArmor | Check user/group, owner/mode, and exact host LSM policy |
| Writable on host, fails inside container | Container runs as another UID, userns/rootless, sharing, or LSM | Match ownership/ACLs to runtime process UID |
| Logs fill disk | Volume/filesystem space, inodes, or log retention | Check capacity, log rotation, backups, data owner; never host-prune |
| Bind source path missing | Bad base relative path or missing directory | Check `config` + host path; never let Compose auto-create wrong folders |

In real apps, run **non-root** and grant least-privilege ownership/write permissions on the exact target directory. Never run `chown -R` blindly across a shared data mount, which can break database ownership. For SELinux, evaluate context labels per host policy—never disable SELinux just to run Compose.

## 11. Fault 4 — Dependency Started Yet Not Ready

A `running` Redis service means only that the container process started—**not that Redis has opened its port and is answering PING**. Depending on `service_started` instead of `service_healthy` introduces flaky failures during slow startups, data recovery, or schema migrations.

### 11.1. `faults/startup.yaml`

```yaml
services:
  cache:
    command:
      - sh
      - -ec
      - "sleep 18; exec docker-entrypoint.sh redis-server --appendonly yes"

  api:
    depends_on:
      cache:
        condition: service_started
```

Explanation:

- The Redis container runs `sleep 18` **before actually starting Redis**. `cache` shows `running` while port 6379 is still closed.
- `exec docker-entrypoint.sh redis-server --appendonly yes` invokes the image's standard entrypoint after the delay, preserving normal user/permission setup. This is a **lab delay trick**—never put arbitrary sleeps in production.
- The override relaxes `api.depends_on.cache.condition` from `service_healthy` to `service_started`, letting the API start before Redis is ready.
- Redis retains its PING healthcheck so we can watch it transition from `starting`/`unhealthy` to `healthy`.

### 11.2. Reproduce the Startup Race from Stopped State

For clean observation, run after fixing the first three faults. **Lab project only**:

```bash
compose down

compose -f faults/startup.yaml config --quiet
compose -f faults/startup.yaml up -d

compose -f faults/startup.yaml ps --all
```

`down` removes containers and networks while **preserving named volumes `cache_data` and `api_logs`**. Do not add `--volumes`. This forces a fresh coordinated startup in the lab; never bounce real services without a maintenance window.

### 11.3. Observe Both Endpoints Over Time

Immediately after `up -d`, run a bounded probe loop on the Docker host:

```bash
for i in $(seq 1 30); do
  live="$(curl -s --connect-timeout 1 --max-time 2 \
    -o /dev/null -w '%{http_code}' \
    http://127.0.0.1:8096/live 2>/dev/null || true)"
  ready="$(curl -s --connect-timeout 1 --max-time 2 \
    -o /dev/null -w '%{http_code}' \
    http://127.0.0.1:8096/ready 2>/dev/null || true)"
  printf 'probe=%02d live=%s ready=%s\n' "$i" "$live" "$ready"
  sleep 1
done
```

Expected progression (depending on host speed and timing):

- Very early probes may print `000` before the API binds HTTP; `000` is `curl`'s indicator for **no HTTP status received**, not a real HTTP code.
- While API is running and Redis is still in `sleep`: `live=200`, `ready=503`, body `reason=connect_or_response_failed` because `cache` resolves in DNS yet isn't listening.
- After the delay and Redis startup: `ready=200`; both Redis and API healthchecks transition to `healthy`.

Inspect logs:

```bash
compose -f faults/startup.yaml ps --all
compose -f faults/startup.yaml logs --timestamps --tail=120 cache api

curl -i http://127.0.0.1:8096/ready
```

**If you only caught 200s**, that does not mean no race condition existed—your probe loop may simply have started too late or your machine started quickly. Repeat cleanly after `down` with a reasonable delay, without inflating sleeps infinitely or loading shared hosts.

### 11.4. Fix via Readiness and Fault-Tolerant App Logic

Restore the baseline model so the API waits for `cache` healthy at startup:

```bash
compose -f faults/startup.yaml down

compose config --quiet
compose up -d
compose ps --all
compose --profile test run --rm smoke
```

`depends_on: condition: service_healthy` mitigates startup races **during Compose orchestration**. However, it **does not keep Redis healthy forever** or give the app automatic runtime reconnection. Production requires:

- Healthchecks verifying **real capability to serve required work**, not just process existence.
- Application **bounded retry/backoff, timeouts, connection-pool reconnects, and idempotency** for transient dependency outages.
- Dedicated migration plans (e.g., one-off jobs with `service_completed_successfully` where supported), schema versioning, and rollbacks.
- Monitoring dependency health, error rates, and distinguishing startup failures from runtime outages.
- Never sprinkling arbitrary fixed sleeps to "beat races": fixed sleeps are either too short when slow or wasteful when fast.

### 11.5. Service Healthy Does Not Replace Business Verification

A passing Redis `PING` does not guarantee keyspace contents, ACLs, AOF persistence, or free disk space. A 200 web healthcheck does not prove all APIs, background jobs, and queue consumers work. Always follow up `depends_on` fixes with **smoke tests, logs, and metrics**.

## 12. Combining All Four Faults into One Decision Tree

```mermaid
flowchart TD
    A["Client call to API fails"] --> B{"API container running?"}
    B -->|"No"| C["ps --all + logs api"]
    C --> D{"Log shows file/mount write error?"}
    D -->|"Yes"| E["config volumes, RO, UID/GID, mount source"]
    D -->|"No"| F["Port binding, process crash, image, secrets"]
    B -->|"Yes"| G{"Host curl receives HTTP?"}
    G -->|"No"| H["compose port; host port conflict; daemon context"]
    G -->|"Yes"| I{"GET /ready = 200?"}
    I -->|"Yes"| J["Run smoke + verify business/metrics"]
    I -->|"No"| K{"reason = dns_resolution_failed?"}
    K -->|"Yes"| L["REDIS_HOST, Docker DNS, same network?"]
    K -->|"No"| M["Check cache PING, TCP, readiness timeline"]
    M --> N{"cache started yet unhealthy?"}
    N -->|"Yes"| O["depends_on service_healthy + app retries"]
    N -->|"No"| P["Real DB failure, credentials, ACLs, network, disk"]
```

One failure can mask another. For example, if the API fails to write its log file, it never opens its HTTP port; `curl` then reports connection failure, yet **the root cause is the filesystem**, not port publishing. Triage should therefore begin with **container lifecycle and logs**, then move to networking and dependencies.

### Standard Triage Command Set

```bash
docker context show
compose config --quiet
compose ps --all
compose logs --timestamps --tail=100 api cache
compose port api 8000
compose exec cache redis-cli PING

curl -i http://127.0.0.1:8096/live
curl -i http://127.0.0.1:8096/ready
```

If the API has exited, `compose exec api` will fail; inspect `logs` or launch a diagnostic one-off `run --rm --no-deps` against the right model. If Redis is stopped, `exec cache` fails; inspect `ps/logs` first. Never blindly restart every container before collecting evidence.

## 13. Do Not Confuse Network Layers: DNS, TCP, Host Ports, and Proxies

| Scenario | Correct Call | Common Mistake |
|---|---|---|
| API → Redis in Compose | `cache:6379` on `backend` network | Calling `localhost:6379` inside API (hits API container itself) |
| Smoke → API | `http://api:8000` on `frontend` network | Calling `127.0.0.1:8096` (hits smoke container's localhost) |
| Docker host → lab API | `http://127.0.0.1:8096` via published port | Omitting `overlays/local.yaml` or colliding on host port |
| Laptop → remote Docker Engine | Approved Engine host URL/tunnel per policy | Assuming laptop `localhost` reaches remote daemon loopback |
| Reverse proxy → Compose API | Upstream by service name/network/container port | Pinning a static container IP that breaks on recreate |
| External host outside network | Approved TLS/firewall ingress only | Publishing admin/Redis on `0.0.0.0` to "test quickly" |

A service name resolves via Docker DNS **only within attached networks**. Two containers in the same project on separate networks **cannot automatically resolve or connect to each other**. Likewise, different projects receive separate default network namespaces; joining external networks requires reviewing boundaries and security.

## 14. File Permissions: Read-Only, UID/GID, Mounts, and Secrets

In the lab, the API writes `/var/log/lesson/startup.log`. Real systems also involve:

- Uploads, local caches, Unix sockets, PID files, or migration markers.
- macOS/Windows host bind mounts with different permission/case-sensitivity semantics than native Linux.
- Rootless Docker / `userns` shifting UID/GID mappings and restricting devices/mounts.
- SELinux/AppArmor denying I/O even when POSIX mode bits look permissive.
- Named volumes having different ownership/permissions than host directories.
- `read_only: true` on a single mount vs. `read_only: true` on the service's root filesystem.
- File-backed Compose secrets that **must stay read-only**—never "fix permissions" by making secrets writable by everyone.
- Printing secret values into `logs`, `docker inspect`, or chat while debugging permissions is dangerous.

### Safer Remediation Than `chmod 777`

1. Identify which **UID/GID** the process runs under via `id` or Docker config.
2. Identify the exact mount source and whether it is read-only.
3. Check owner/mode/ACLs/LSM on the **Docker daemon host**, not just the CLI client machine.
4. Grant minimal permissions to the exact user and directory—never `chmod -R 777` across data.
5. Separate writable paths (`/var/log/lesson`) from read-only code (`/app`).
6. For secrets, use a secret manager or properly permissioned file-backed secrets; prevent apps from overwriting tokens.
7. Recreate the service to apply updated mount configurations; `restart` does not apply YAML changes.
8. Run health/smoke checks afterward and check logs and volume data.

**Note:** `docker compose config` prints interpolated source paths and environments. On real systems, never share full output publicly if it exposes credentials or sensitive metadata.

## 15. Dependency Readiness and Recovery Strategies

A dependency issue is often misdiagnosed as "Docker Compose started in the wrong order". In reality, there are multiple layers:

1. Database container **created**.
2. Database process **started**.
3. Database **listening on TCP**.
4. Database **authenticating and accepting queries**.
5. Database **holding migrated schema and required data**.
6. Application **completing business queries**, including after reconnects.

`service_started` satisfies only layer 2. `service_healthy` depends on **your healthcheck**, which may test only layer 3 or 4—never automatically guaranteeing layers 5–6.

### Meaningful Readiness Examples

- Lab Redis: `redis-cli PING`, with API `/ready` testing Redis connectivity.
- PostgreSQL: `pg_isready` verifies connection acceptance, **not schema/migration completeness**.
- API: readiness endpoint exercising representative dependencies with a timeout and zero side effects.
- Worker: verifies broker connection, active subscriptions, and required downstream dependencies.
- One-shot migration: verifies job exit status and schema version, using locks to prevent concurrent execution.

### When a Dependency Fails After Startup

`depends_on` does not continuously watch and restart downstream containers whenever Redis turns unhealthy. Container restart policies react to process exits, **not healthcheck transitions to `unhealthy`**. Applications must handle disconnects, retry/backoff, circuit breaking, and observability. High availability requires load balancing, replication, and data failover—not more `depends_on` rules.

## 16. Using Fault Models as Controlled CI Tests

Every fault case needs a **precondition, negative assertion, and recovery assertion**—not just "open the browser and see red".

| Case | Precondition | Negative Assertion | Recovery Assertion |
|---|---|---|---|
| DNS | Redis healthy, baseline API ready | DNS override: `/live` 200, `/ready` 503 + `dns_resolution_failed` | Drop override: `/ready` 200, smoke PASS |
| Port | API holds host port | Starting `port_holder` exits non-zero with bind conflict; API stays up | Remove `port_holder`, API and smoke PASS |
| Read-only | API boots and writes log | RO override: API exits with read-only log error | Drop override: API healthy, log mount writable |
| Startup | Cache stopped, clean containers | `service_started` + Redis delay: window where live 200 / ready 503 | Baseline `service_healthy` + smoke PASS |

### Example Portless CI Baseline Script

In CI, pass **only base `compose.yaml`**, omitting `overlays/local.yaml`. The smoke test connects to `api:8000` over the network without needing any fixed host port:

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${CI_JOB_ID:?CI_JOB_ID_is_required}"
PROJECT="fault-ci-${CI_JOB_ID}"

compose_ci() {
  docker compose \
    --env-file ./env/lab.env \
    -p "$PROJECT" \
    -f compose.yaml \
    "$@"
}

cleanup() {
  result=$?
  compose_ci --profile test ps --all || true
  compose_ci --profile test logs --no-color --tail=100 api cache || true
  compose_ci --profile test down || true
  exit "$result"
}
trap cleanup EXIT

compose_ci config --quiet
compose_ci up -d
compose_ci --profile test run --rm smoke
echo "CPU_COMPOSE_BASELINE_PASS"
```

**This skeleton is not a complete production pipeline.** `CI_JOB_ID` must be sanitized into valid Compose project characters; runners can be killed mid-job, requiring CI-level reaper cleanup. Real CI also uses isolated images, test data, scoped test secrets, and job timeouts. Never run fault injection against production Redis data.

### Never Misuse Expected Failures

When running a command expected to fail, CI must verify **the exact failure reason**; never write `docker compose up ... || true` and pass unconditionally. A cleaner pattern:

```bash
# Illustrative pattern; run only inside the lab project:
if compose -f faults/port.yaml --profile port-fault up -d port_holder; then
  echo "FAULT_NOT_REPRODUCED: expected bind conflict" >&2
  exit 1
else
  echo "EXPECTED_FAILURE_OBSERVED: investigate port evidence"
fi
```

Inside `else`, still **verify the failure type** using `ps/logs` and Docker output, then restore the project. A non-zero exit could stem from registry auth errors, pull failures, or a full disk—**not every non-zero code proves a port conflict**.

## 17. Integrated Operations Runbook and Result Template

On-call teams can use a structured template:

```text
CASE_ID             : DNS | PORT | READONLY | DEPENDENCY
PROJECT             : integrated-fault-lab
DOCKER_CONTEXT      : <actual context>
COMPOSE_FILES       : compose.yaml + overlays/local.yaml + <fault file>
TIME_STARTED        : <actual timestamp>
BASELINE_STATE      : <non-sensitive ps/ready/smoke output>
EXPECTED_FAILURE    : <expected code/symptom>
ACTUAL_FAILURE      : <actual observation>
ROOT_CAUSE          : <DNS / published port / mount / readiness>
REPAIR              : <approved remediation step>
RECOVERY_ASSERTIONS : <health/ready/smoke/data>
DATA_IMPACT         : <written / no writes / undetermined>
NEXT_ACTION         : <owner + evidence>
```

Never record passwords, tokens, private keys, full secret-bearing `docker inspect` output, or personal data in reports. In real operations, reference the official incident/change ID and approver rather than inventing dummy tickets.

### Decision Questions Before Fixing

1. **Right host and project?** Check `docker context show`, `-p`, and `-f`.
2. **Disruptive impact?** `up --force-recreate`, `restart`, and `down` can interrupt traffic.
3. **Data in scope?** Never wipe Redis/DB named volumes to fix DNS or port errors.
4. **Root-cause evidence?** Tracebacks, DNS lookups, host ports, or readiness timelines.
5. **Rollback plan?** Baseline command, pre-fault config, and smoke test.
6. **Production approvals?** Service, platform, and data owners per org policy.
7. **Stop triggers?** Wrong context, unbacked data, missing permissions, or unexpected test failures.

## 18. Platform and Compose CLI Gotchas

### 18.1. Docker Desktop, WSL2, and Remote Engines

- `127.0.0.1` binds on the **Docker daemon host/VM**; Docker Desktop adds a port-forwarding layer. With remote contexts, your laptop's `localhost` is not the remote host.
- Bind source `./logs` resolves in the Engine's file-sharing environment. On Docker Desktop, POSIX permissions and metadata map differently from native Linux; using a **read-only mount** makes negative tests much more portable.
- Host utilities like `ss`, `lsof`, and `netstat` may be absent on Windows/macOS or inspect only the laptop rather than the daemon VM/host.
- In Windows containers mode, Linux images (`python:3.12-alpine`, `redis:7-alpine`) **do not follow Linux device/filesystem behavior**.
- With rootless Docker Engine, file permissions and network/port behavior are subject to user-namespace and cgroup limits.

### 18.2. `-f` Ordering and Merge Behavior

An issue may surface only under a specific merge order:

```bash
compose -f faults/dns.yaml config
```

This merges **base → local → DNS fault**. Putting the fault before base lets `REDIS_HOST: cache` in base overwrite the fault. Likewise, reading `faults/readonly.yaml` without running `config` post-merge won't show whether the same-target named volume was replaced.

**Never assume omitting `ports` in an override deletes a `ports` entry from base.** List/mapping fields have explicit merge rules. Keep host ports out of base files when CI or production should not publish them.

### 18.3. CLI `--wait` Does Not Replace Verification Tests

If supported by your CLI:

```bash
docker compose up --help
```

`docker compose up --wait --wait-timeout 60` waits for services to reach `running`/`healthy`. It **cannot fix DNS**, resolve port conflicts, grant mount permissions, guarantee dependencies stay ready, or roll back broken apps. Note also that `docker compose wait` is a different subcommand (blocking until containers stop), not a substitute for `up --wait`.

## 19. Quick Troubleshooting: Symptoms and Verification Paths

| Symptom | Likely Cause | Command / Evidence |
|---|---|---|
| API healthy before fault, `/ready` 503 after editing `REDIS_HOST` | Wrong service name or DNS/network | `compose config`; `exec api python -c socket.getaddrinfo(...)`; network attachments |
| `/ready` 503 while DNS resolves | Redis not listening, crashed, or ACL error | `ps cache`, `logs cache`, `redis-cli PING`, TCP timeout |
| `up -d` reports port allocated | Host IP/protocol/port collision | `compose port`, `docker ps --format`, inspect host sockets on daemon |
| `curl localhost` fails despite healthy API | Port unpublished or client on wrong host | `-f overlays/local.yaml`, `compose port api 8000`, Docker context |
| API exits immediately on startup, `/live` fails | Read-only log mount or process crash | `logs api`, `config` mounts, traceback |
| `touch /var/log/lesson/probe` raises `Errno 30` | Read-only mount | Switch to writable mount; never `chmod 777` |
| `Permission denied` despite `read_only: false` | UID/GID, ACL, SELinux, file sharing | `id`, `ls -ld`, host path/LSM policy |
| Redis container running yet PING fails | Redis delayed or recovering data | `logs cache` and healthcheck |
| API running, `/live` 200, `/ready` 503 then 200 | Startup race under `service_started` | Compare startup overlay vs. baseline `service_healthy` |
| `restart api` does not apply new `REDIS_HOST` | Restart keeps old container environment | `up -d --force-recreate` in the right project/model |
| Smoke hangs or times out | API unhealthy or dependencies unready | `ps/logs`, bounded timeouts, avoid infinite retries |
| Redis counter "lost" after changing project | Volume namespaced per project or deleted | Check `-p`, named volumes/backups; never wipe volumes to test |
| CI jobs A and B collide on ports | Same host port despite distinct `-p` | CI uses portless base or unique allocated ports |
| Valid model yet app fails to run | Config parsing vs. runtime env mismatch | `config` then `ps/logs/health/exec` |
| Negative fault does not reproduce | Fault file omitted, shell env override, or no recreate | Print `config` and verify exact `-f`/flags |
| Docker DNS works yet proxy returns 502 | Upstream routing/health issue | Check gateway, network, readiness; never hardcode IPs |

### A Memorable Seven-Step Triage Sequence

**Identify project → Inspect effective model → Inspect lifecycle → Read logs → Probe DNS/TCP/mounts at the right layer → Fix root cause → Verify health + smoke + data.**

Never expose debug, admin, or Redis ports to the Internet just to investigate. Never enable `privileged: true`, mount the Docker socket, or disable security controls to make a negative test pass.

## 20. Lab Completion Criteria

| Criterion | Passing Condition |
|---|---|
| Reproducible baseline | API + Redis healthy, smoke exits 0, host port appears only via local overlay |
| DNS fault evidenced | Bad hostname triggers `/ready` 503 with DNS reason while Redis stays healthy; removing override restores 200 |
| Port fault evidenced | Starting `port_holder` fails on bind conflict while baseline API keeps serving; cleanup leaves data intact |
| Read-only fault evidenced | API exits failing to write logs on read-only mount; fixing model restores healthy API |
| Startup fault evidenced | Window observed where Redis is running yet not answering PING; `service_started` skips readiness; baseline healthy gate fixes race |
| Zero data loss | Redis key `lab:count` preserved across recreations and standard `down` in the same project |
| Accurate layer diagnosis | Distinguishes Docker DNS vs. connection refusal, host vs. internal ports, file mode vs. read-only mount |
| Operational safety | No production credentials, no `down --volumes`, no broad `chmod`/`privileged`, no killing foreign processes |
| Post-fix verification | `config --quiet`, `ps --all`, `/ready`, smoke, and logs all confirm healthy baseline |
| Clear report | Records expected/actual, root cause, fix, prevention, environment, and Compose flags |

## 21. Progressive Exercises and Self-Test Questions

**Exercise 1 — Build the baseline.** Start `cache` and `api` using `compose.yaml` + `overlays/local.yaml`. Record exact outputs of `config --quiet`, `ps --all`, `/ready`, and `smoke`.

**Exercise 2 — Valid vs. invalid DNS.** Change the hostname to `cache-does-not-exist.invalid`. Why does Redis `PING` inside `cache` still succeed while API readiness fails?

**Exercise 3 — DNS vs. localhost.** Set `REDIS_HOST=localhost`. Why does `getaddrinfo` succeed this time while TCP fails? Distinguish the two `/ready` reason codes.

**Exercise 4 — Docker DNS scope.** Detach the API from `backend_net` in a test override. How does that differ from a DNS typo? How do you verify network membership without hardcoding container IPs?

**Exercise 5 — Environment edits require recreate.** Why is `restart api` insufficient to pick up an updated `REDIS_HOST` in the Compose model? Show how to recreate strictly the API.

**Exercise 6 — Service vs. host ports.** From the `smoke` container, why must you call `http://api:8000` instead of `http://localhost:8096`?

**Exercise 7 — Port conflicts.** Enable `port_holder` on the API's host port. Would `--scale api=2` fix that port conflict? Why do multiple replicas need an ingress/load balancer?

**Exercise 8 — Finding the port owner.** Compare `compose port api 8000`, `docker ps --format`, and `ss -ltn`. On a remote Engine, which host must `ss` run on?

**Exercise 9 — Merging ports.** Suppose an override adds port 8097 while 8096 remains in base. Why shouldn't you assume 8096 disappears? How do you inspect the effective model?

**Exercise 10 — Read-only mounts.** Trigger the `/var/log/lesson` error and inspect the traceback. Why can't `chmod 777` fix a `read_only: true` mount?

**Exercise 11 — UID/GID.** A container process runs as UID 10001 while a host bind directory belongs to another UID with mode `0755`. Predict write access, how to check `id`/`ls -ld`, and how to grant minimal permissions.

**Exercise 12 — Named volumes.** Why is named volume `api_logs` writable in the baseline whereas a read-only bind mount at the same target crashes the app? Relate this to Compose's merge-by-target rule.

**Exercise 13 — Startup races.** Enable `faults/startup.yaml`. During the first 18 seconds, `cache` is `running` yet API `/ready` returns 503. What limit of `service_started` does this prove?

**Exercise 14 — `service_healthy`.** Restore baseline with `service_healthy`. What does Redis `PING` guarantee, and what does it still leave unverified about schemas, data, and service stability?

**Exercise 15 — Retry/backoff.** If Redis turns healthy and dies 10 minutes later, does `depends_on` restart or reconnect the API? What mechanisms should the app implement?

**Exercise 16 — Avoid fixed sleeps.** Why isn't adding `sleep 30` before every API start a robust solution for dependency readiness?

**Exercise 17 — Zero downtime.** Why can `up -d` cause brief downtime while recreating the API? What does `up --wait` help with, and what is still missing for high availability?

**Exercise 18 — Data safety.** Increment the Redis counter and run all four fault drills. Which actions preserve the volume? Why is `down --volumes` unnecessary when fixing DNS, port, or read-only faults?

**Exercise 19 — CI negative tests.** Design assertions for all four faults. How do you avoid `|| true` treating arbitrary errors as expected failures?

**Exercise 20 — Platform differences.** Across Docker Desktop/WSL2 and remote Docker Engines, what differs for host ports, bind mounts, and `ss`? How do you verify your active Docker context?

**Exercise 21 — Secrets.** Someone suggests putting the Redis password into `env/lab.env` and pasting `docker compose config` output into a debug chat. What is the risk, and how should secrets be handled?

**Exercise 22 — Privileges and security.** Why never mount the Docker socket, enable `privileged`, or run `chmod -R 777` to fix permission bugs? Propose a safer root-cause workflow.

**Exercise 23 — Quality healthchecks.** An API keeps returning `/live` 200 while Redis disconnects. How should liveness and readiness differ to prevent needless restart loops?

**Exercise 24 — Runbook.** Build a table for each fault listing hypothesis, repro steps, inspection commands, root cause, fix, verification, rollback, and authorized owner.

**Exercise 25 — Parallel projects.** Two teams use different project names yet both bind `127.0.0.1:8096`. Why do they still collide? What CI pattern solves this better than renaming projects?

**Exercise 26 — Final drill.** Suppose `/live` stops returning 200 under the read-only fault, yet someone suspects DNS. Sketch a decision tree proving the real cause before touching networks.

### Safe Lab Cleanup Without Deleting Data

After restoring the baseline and verifying smoke, stop the lab cleanly:

```bash
compose --profile test down
```

By default `down` removes project containers and networks while **preserving `cache_data` and `api_logs`**. If `port_holder` remains, remove it explicitly via Section 9's service command first. Host `./logs` is likewise untouched by Compose.

**Never run `down --volumes` or `docker volume prune` as a routine error-recovery step.** If you later want to delete test data, verify the exact project/volume, confirm data is no longer needed, and follow retention policies—never on real data.

## 22. Summary

- **Four faults can share the same "API not working" symptom while living in completely different layers:** Docker DNS, host port publishing, filesystem mounts/permissions, and dependency startup/readiness.
- **A valid Compose model does not guarantee a healthy runtime.** Use `config` to inspect merged configuration, `ps/logs` for lifecycles, `exec` for DNS/TCP/filesystems, and health/smoke checks for behavior.
- **Service-to-service calls use DNS names on shared networks and container ports**, never `localhost` or hardcoded container IPs.
- **Host ports are Docker host resources**, not namespaced per Compose project; never kill foreign processes to claim a port.
- **Read-only mounts are real constraints** that broad `chmod` cannot bypass. Separate read-only code from writable logs/data and inspect UID/GID/LSM policies when needed.
- **`service_started` does not equal service ready.** `service_healthy` helps at startup; apps still need timeouts, retries, and reconnects for later outages.
- **Every negative test needs a hypothesis, exact error evidence, a targeted fix, and recovery assertions**—never treat arbitrary non-zero exits as PASS.
- **Protect data, secrets, and hosts:** profiles and overrides isolate fault drills; never reach for `down --volumes`, `privileged`, or the Docker socket to work around basic bugs.
