# Evaluating Edit-Loop Performance and Cross-Machine Reproducibility with Docker Compose

## Learning Objectives

A solid Docker Compose development environment does more than merely run `docker compose up -d`. It must support the developer loop—**edit code → observe result → debug → edit again**—with low latency, while letting teammates or CI spin up the exact same system without guessing undocumented manual steps.

These two goals are related yet distinct:

- **Development feedback loop performance:** from saving a source edit to having the new version actually respond over HTTP, how long does it take and is it stable across iterations?
- **Reproducibility:** given the same commit, config, images/dependencies, and controlled inputs, can another machine bring up the stack, pass tests, and produce equivalent results?

Optimizing only one side creates extremes: bind mounts feel fast for editing yet can lag or hit permission issues on certain machines; pure image builds are deterministic yet make every single-line Python edit slow.

This lesson belongs to the **Development Workflows** chapter of the Docker Compose module. After this lesson, you can:

1. Break the edit loop into **file save, code sync, process reload/restart, dependency startup, and output verification**.
2. Compare three strategies: **rebuild image on every edit**, **bind mount + framework auto-reload**, and **Compose Watch + auto-reload**.
3. Define and measure `edit-to-visible`, p50/p95, cold builds, warm builds, startup-to-ready, HTTP round-trip, and CPU/RAM usage.
4. Build a multi-container lab with a Flask API, Redis, network, named volume, healthchecks, test profile, and loopback-restricted port publishing.
5. Run a single benchmark modifying a Python module and polling HTTP for the new version—never treating "file saved" or "container running" as completion.
6. Design fair experiments: separate cold/warm caches, pin commits, env vars, data state, hardware, Docker context, and execution order.
7. Assess reproducibility across Linux/macOS/Windows/WSL2, understanding file sharing, CPU architectures, DNS, image tags/digests, and dependency locking.
8. Build a handoff checklist and CI smoke test to catch "works on my machine" failures early.
9. Recognize security risks of Flask debug servers, bind mounts, secrets, and host ports in development environments.

> Scope: Docker Compose v2 on Docker Engine. Compose Watch and certain CLI flags require sufficiently recent Compose releases; check `docker compose version` and `docker compose watch --help` before testing. The lab uses public images and illustrative pins; strong real-world reproducibility also requires pinning **all dependencies and image digests**, not merely copying Compose files.

## 1. What Stages Make Up the Edit Loop?

Measure **what the developer actually waits for**. For an HTTP app, a meaningful endpoint is: *the endpoint serves the new content and related tests still pass*.

~~~mermaid
flowchart LR
    A["Edit and save<br/>src/message.py"]
    B["File enters container<br/>COPY / bind / Watch"]
    C["Process loads new code<br/>rebuild+recreate / auto-reload"]
    D["API and dependencies<br/>ready"]
    E["HTTP responds with<br/>new message"]
    F["Business smoke<br/>test"]
    A --> B --> C --> D --> E --> F
~~~

When timing one cycle, you can break it down as:

\[
T_{\text{edit-to-visible}}
  = T_{\text{sync/build}}
  + T_{\text{reload/recreate}}
  + T_{\text{ready}}
  + T_{\text{request/observe}}
\]

This is an analytical model, not a claim that stages are strictly sequential: syncing, reloading, and reconnecting dependencies can overlap. In actual benchmarks, start the timer **just before or right as the edited file is written** and stop **when HTTP returns the new version identifier**.

### Milestones Insufficient to Declare the Loop Complete

| Observed Milestone | What Can Be Concluded | What Cannot Be Concluded Yet |
|---|---|---|
| Editor reports "saved" | Host file was written per editor behavior. | Has the file reached the container? |
| Compose Watch logs sync | Sync tool executed a recorded transfer. | Has Python reloaded the module? |
| Image build succeeds | Build step completed without error. | Is the container running the new image? |
| `docker compose up -d` returns 0 | Compose launched/reconciled services. | Is the app ready or serving new code? |
| Container `running` | PID 1 is alive. | Has new code loaded or have tests passed? |
| Container `healthy` | Current healthcheck condition passed. | Does the edited endpoint return the new result? |
| `GET /message` contains new token | HTTP path saw new code at probe time. | Do all other features still work properly? |
| Smoke/integration tests pass | Tested behaviors succeeded. | Do untested paths, high load, or other environments behave properly? |

That is why this lesson embeds **a changing marker inside source code** and verifies from an HTTP client rather than merely counting builds.

## 2. Three Strategies to Compare

### 2.1. Rebuild Image and Recreate Container on Every Edit

Flow:

~~~text
Edit src/message.py
    ↓
docker compose up -d --build api
    ↓
Docker builds, COPYs new code into image
    ↓
Compose updates/recreates container as needed
    ↓
Wait for API ready and request returns new content
~~~

Pros: code runs inside an image close to how releases are packaged; no reliance on host bind mounts to see code. Cons: every edit incurs build, process recreation, request interruption, and filesystem/image layer overhead.

Docker build cache skips re-running `RUN pip install` on source-only edits if the Dockerfile separates dependency copying from source copying. Still, **a cache hit does not make rebuilds as fast as auto-reload**; container recreation and readiness checks still cost time.

### 2.2. Bind Mount + Framework Auto-Reload

Example override:

~~~yaml
services:
  api:
    volumes:
      - ./src:/app:ro
    command: ["flask", "--app", "app", "run", "--debug", "--host=0.0.0.0", "--port=8000"]
~~~

When you save a host file, it appears through the bind mount inside the container; Flask's debug reloader detects the module change and restarts the serving process.

Pros: no image rebuild on Python edits; simple and intuitive. Cons:

- Bind-mount filesystem speed varies hugely between native Linux and Docker Desktop/Windows/WSL2 shared folders.
- File watchers can miss events; file permissions, UID/GID, or symlinks can cause trouble.
- Updating `requirements.txt` or Dockerfile still requires rebuilding the image to update the Python environment.
- Debug servers and reloaders are **strictly for development**, never for production.

### 2.3. Compose Watch + Auto-Reload

Compose Watch uses `develop.watch` to monitor host sources and run actions like `sync`, `rebuild`, or newer version-specific actions.

~~~yaml
services:
  api:
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app
~~~

With `sync`, Watch copies updated code into the container filesystem without a bind mount. Flask's reloader inside the container handles reloading the module.

Pros: in some setups, especially where host/container shared filesystems are slow, syncing can cut overhead. Cons: adds a running Watch process; depends on Compose version, ignore rules, filesystem events, and real files copied into containers.

**Never claim Watch is always faster than bind mounts.** Benchmark on your team's actual OS, filesystem, and edit patterns. Also never configure Watch `sync` and a bind mount **on the exact same target folder** in one test and credit one mechanism for the observed speed.

### Initial Selection Matrix

| Approach | App Code Edits | Dependency Changes | Strengths | Measurement Risks |
|---|---|---|---|---|
| Rebuild image | Build + update container | Rebuild to install packages | Close to release artifact; easy to audit image contents | Cache/layers, pulls, and recreation dominate latency. |
| Bind mount + reload | Host file visible in container; reloader reloads | Rebuild image | Short loop, minimal ceremony | File sharing/watcher lag, filesystem permissions. |
| Compose Watch `sync` + reload | Watch syncs file; reloader reloads | Build/rebuild via matching rule | Fits Docker Desktop/remote workflows well | Must keep Watch running, manage ignores and versions. |

## 3. Designing Measurements Before Provisioning Environments

Do not measure vaguely ("Compose is fast/slow"). Pick concrete metrics:

| Metric | Operational Definition | Unit | Why It Matters |
|---|---|---|---|
| `edit-to-visible` | From writing the Python file change until `GET /message` returns the new marker. | Seconds | Directly captures edit–observe experience. |
| `edit-to-test-green` | From writing the edit until smoke tests verify related behavior. | Seconds | Links speed with correctness. |
| Cold build | Building in an explicitly defined cold cache/environment state. | Seconds | Reveals fresh onboarding/CI cost. |
| Warm build | Building with dependency/base caches warm while source changed. | Seconds | Reflects daily rebuild cycles. |
| Startup-to-ready | From start/recreate command until HTTP health endpoint passes. | Seconds | Evaluates startup and dependency cost. |
| HTTP round-trip | `GET` on a simple endpoint once the app is steady. | Milliseconds | Isolates request latency from edit/reload. |
| p50/p95 | Median and high percentile across repeated runs using the same method. | Seconds | Captures both typical experience and slow outliers. |
| CPU/RAM/disk | Resource usage during idle, watch, and builds. | %, MiB, GB | Prevents trading excessive background load for latency. |
| Reproducibility pass rate | Machines standing up stack + passing smoke test / valid machines tested. | Ratio | Reveals whether the workflow transfers across the team. |

**Test scenarios must match:** identical Python module edit, identical endpoint, same iteration count, same cache state, same project and source layout. For `p95`, collect enough samples (e.g., at least 20–30 runs) and report sample count; 3 runs cannot characterize tail latency reliably.

Across different machines, **hardware and filesystem differences are properties of the environment**, not "benchmark bugs." Record them rather than silently discarding unfavorable numbers.

## 4. Multi-Container Lab: Flask API, Redis, and Smoke Test

The lab is intentionally small so you can run it on multiple machines. Services:

- `redis`: key-value store holding counter state, with a named volume and healthcheck. Redis publishes no host ports.
- `api`: Flask HTTP API exposing `/healthz`, `/message`, and `/counter`, reaching Redis by service name on the network.
- `smoke`: job in profile `tests` checking HTTP and the counter over the internal network; inactive by default.
- `backend`: shared service network.
- `redis_data`: named volume, demonstrating persistent data and reminding you that state can skew cross-machine comparisons.

Python code isolates `message.py` holding `MESSAGE`. The benchmark harness **edits this module**, waits for the endpoint to return the new marker, and repeats.

### 4.1. Project Structure

~~~text
compose-dev-cycle/
├── compose.yaml
├── compose.dev.yaml
├── compose.watch.yaml
├── Dockerfile
├── requirements.txt
├── .dockerignore
├── .env
├── src/
│   ├── app.py
│   └── message.py
└── bench_reload.py
~~~

`compose.yaml` is the image-based baseline model. `compose.dev.yaml` adds only bind mounts and Flask auto-reload. `compose.watch.yaml` adds only Compose Watch and Flask auto-reload. These two overrides **are separate test modes**—never combine both in one invocation.

### 4.2. `requirements.txt`

~~~text
Flask==3.1.0
redis==5.2.1
~~~

This example **pins two direct libraries**, sufficient for learning the lab layout. It is **not a strongly reproducible lockfile** because transitive dependencies can be resolved to different versions over time and across platforms.

For projects demanding high reproducibility, generate a verified lockfile pinning all transitive versions and, where appropriate, hashes, installing via your team's approved lockfile mechanism. Never treat two direct version pins as a bit-for-bit guarantee across OS/architectures.

### 4.3. `Dockerfile`

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY src/ /app/

EXPOSE 8000

CMD ["flask", "--app", "app", "run", "--host=0.0.0.0", "--port=8000"]
~~~

Ordering matters:

1. Copy `requirements.txt` first and install dependencies.
2. Copy `src/` after dependency installation.

When editing only `src/message.py`, `RUN pip install` hits the build cache instead of reinstalling Flask/Redis. When dependencies change, the install step re-runs via cache invalidation.

`PYTHONDONTWRITEBYTECODE=1` avoids writing `__pycache__` inside read-only bind-mounted source folders. Base image `python:3.12-slim` is pinned only to a **minor** tag, not a digest. For stronger reproducibility, pin digests intentionally and record target architectures/platforms.

### 4.4. `.dockerignore`

~~~dockerignore
.git/
.env
.env.*
__pycache__/
**/__pycache__/
*.pyc
bench_reload.py
compose*.yaml
~~~

This keeps unrelated files and sensitive env files out of the build context. `.dockerignore` does not erase secrets already committed to Git history or baked into earlier layers; never put real tokens/passwords in source, Dockerfile `ARG`s, or build logs.

### 4.5. `src/message.py` — Code Mutated by the Benchmark

~~~python
MESSAGE = "v1"
~~~

Each benchmark iteration replaces this line with a unique identifier and waits until the API actually returns that string.

### 4.6. `src/app.py` — Flask API

~~~python
import os

from flask import Flask, jsonify
from redis import Redis
from redis.exceptions import RedisError

from message import MESSAGE

app = Flask(__name__)

redis_client = Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


@app.get("/healthz")
def healthz():
    try:
        redis_client.ping()
    except RedisError:
        return jsonify(status="not-ready", dependency="redis"), 503
    return jsonify(status="ready")


@app.get("/message")
def message():
    return jsonify(message=MESSAGE)


@app.get("/counter")
def get_counter():
    try:
        return jsonify(counter=int(redis_client.get("counter") or 0))
    except RedisError:
        return jsonify(error="redis-unavailable"), 503


@app.post("/counter")
def increment_counter():
    try:
        return jsonify(counter=int(redis_client.incr("counter")))
    except RedisError:
        return jsonify(error="redis-unavailable"), 503
~~~

Notes:

- `/message` intentionally reads a constant from an **imported module**. When you edit `message.py` on the host, the app returns the new value only after code actually reloads. This is better than reading a raw file per request, which wouldn't measure reloader latency.
- `/healthz` pings Redis; the API container isn't marked healthy merely because the Flask process is alive.
- `/counter` provides minimal stateful behavior: mutating Redis state. It separates code responsiveness from live dependency operation.
- The lab uses no authentication. The API publishes only to host loopback; **never expose Flask's debug server to the Internet or production**.
- In real applications, healthchecks should not perform expensive business logic or side effects; `PING` is lightweight for lab use.

### 4.7. `compose.yaml` — Base Configuration

~~~yaml
name: compose-dev-cycle

services:
  redis:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: compose-dev-cycle-api:local
    environment:
      REDIS_HOST: redis
      REDIS_PORT: "6379"
      APP_MODE: "${APP_MODE:-development}"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    networks:
      - backend
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  smoke:
    image: python:3.12-alpine
    profiles: ["tests"]
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import json
        from urllib.request import Request, urlopen
        with urlopen("http://api:8000/healthz", timeout=5) as response:
            assert response.status == 200
        with urlopen("http://api:8000/message", timeout=5) as response:
            assert "message" in json.load(response)
        req = Request("http://api:8000/counter", data=b"", method="POST")
        with urlopen(req, timeout=5) as response:
            assert int(json.load(response)["counter"]) >= 1
        print("smoke passed")

networks:
  backend:

volumes:
  redis_data:
~~~

This intentionally publishes only `api` on `127.0.0.1`, leaving Redis with no `ports`. `smoke` calls `http://api:8000` over internal Docker DNS. `redis_data` persists state, and `depends_on.service_healthy` ensures `api` waits for Redis at startup.

Redis and Python images are pinned by **tag**, not immutable digests. That works to illustrate the workflow; for strict reproducibility comparisons, record actual digests and lock matching dependency/builder versions.

### 4.8. `.env`

~~~dotenv
WEB_PORT=8080
APP_MODE=development
~~~

`WEB_PORT` is used only for host port interpolation. `APP_MODE` is passed in `services.api.environment`, so it appears inside the API container's environment.

Variables exported in the shell override `.env` values during Compose interpolation. Before comparing two machines, verify the **effective configuration** with `docker compose config` and inspect active environment sources. Never put real credentials in `.env` and commit it to "sync environments."

## 5. Running the Baseline: Image Rebuild Workflow

From `compose-dev-cycle`, validate first:

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose up -d --build
docker compose ps -a
docker compose port api 8000
~~~

Once Redis is healthy and the Flask API is up, test:

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/message
curl -i http://127.0.0.1:8080/counter
curl -i -X POST http://127.0.0.1:8080/counter
~~~

Expected:

- `/healthz` returns HTTP 200 with `status=ready`.
- `/message` returns JSON containing `"message": "v1"` (whitespace depends on JSON serializer).
- `GET /counter` returns current counter value.
- `POST /counter` increments the counter in Redis and returns the new value.

Smoke job on the network:

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Expected:

~~~text
smoke passed
~~~

If the API fails to become healthy, check:

~~~bash
docker compose logs --tail=100 redis api
docker compose ps -a
~~~

**Baseline has no auto-reload** because the Dockerfile runs standard `flask run` and code was `COPY`'d into the image. If you edit `src/message.py` on the host, the running container **will not see it automatically**. To apply:

~~~bash
docker compose up -d --build --no-deps api
docker compose port api 8000
curl -fsS http://127.0.0.1:8080/message
~~~

`--no-deps` avoids telling Compose to restart/check dependencies during targeted API rebuilds; Redis must **already be running and ready**. This flag suits targeted API benchmarking, not masking missing dependencies.

If a new image built yet the container wasn't recreated or uses an old image, `/message` keeps returning stale code; always confirm via the fresh HTTP response.

## 6. Bind Mount Workflow: Edit Code Without Rebuilding

Create `compose.dev.yaml`:

~~~yaml
services:
  api:
    command:
      - flask
      - --app
      - app
      - run
      - --debug
      - --host=0.0.0.0
      - --port=8000
    volumes:
      - type: bind
        source: ./src
        target: /app
        read_only: true
~~~

Run with **both files in exact order**:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config -q
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
docker compose -f compose.yaml -f compose.dev.yaml ps -a
~~~

Compose reads the base file and merges the override. `/app` inside the API now points to `./src` on the host. Flask `--debug` enables the development reloader; when `src/message.py` changes, the reloader detects it and restarts the app.

Try editing:

~~~python
MESSAGE = "changed-with-bind-mount"
~~~

After saving, poll:

~~~bash
curl -fsS http://127.0.0.1:8080/message
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=50 api
~~~

Expect the response to contain `changed-with-bind-mount` once reloading completes. **Never take a file's presence in the container as proof the reloader loaded the new code**; HTTP must return the new string.

Check the bind mount inside the container:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml exec -T api \
  python -c "from pathlib import Path; print(Path('/app/message.py').read_text())"
~~~

This command reads only **demo code**, not secrets. In real apps, never print sensitive files.

### Why Can Bind Mounts Be Very Fast on Linux Yet Slow on Docker Desktop?

On native Linux, bind mounts access the host filesystem relatively directly. With Docker Desktop, Linux containers run inside a VM accessing host files through a host–VM file sharing layer. Filesystem metadata latency, file count, inotify/file watching, antivirus, and source path location all matter.

On Windows/WSL2, keeping source inside WSL2's Linux filesystem behaves very differently from placing projects on Windows drives mounted under `/mnt/c`. Never publish one universal speed figure across all machines; measure on the exact paths your team uses.

**Security:** Flask's debug server exposes a powerful interactive debugger if reached by untrusted users. Use it only on controlled dev machines with host ports bound to loopback as in this lab. Never include `--debug` in release configs.

## 7. Compose Watch Workflow: Sync Code Then Auto-Reload

Create `compose.watch.yaml`:

~~~yaml
services:
  api:
    command:
      - flask
      - --app
      - app
      - run
      - --debug
      - --host=0.0.0.0
      - --port=8000
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app
          ignore:
            - __pycache__/
            - "*.pyc"
~~~

In this mode, `src/` is copied into the image by the Dockerfile at initial build, and Compose Watch detects changes and syncs files into `/app`. Flask's reloader detects the container-side edits and restarts the app process.

**Key difference from bind mounts:** `compose.watch.yaml` **does not add `volumes: ./src:/app`**. Applying both mechanisms to the same path invalidates isolation and causes conflicting behavior.

Run Watch in a **kept-open** terminal:

~~~bash
docker compose -f compose.yaml -f compose.watch.yaml config -q
docker compose -f compose.yaml -f compose.watch.yaml up --build --watch
~~~

On supported Compose versions, `up --watch` builds/starts the stack and watches changes together. On other versions, run `up -d --build` first, then `docker compose -f compose.yaml -f compose.watch.yaml watch` in another terminal. Check `docker compose watch --help` for your installed version's syntax.

In another terminal, edit `src/message.py`:

~~~python
MESSAGE = "changed-with-compose-watch"
~~~

Then verify:

~~~bash
curl -fsS http://127.0.0.1:8080/message
~~~

Expect the API to return the new code after Watch syncs and Flask reloads. If Watch logs sync while HTTP keeps returning old code, separate **whether the file synced** from **whether the process runs a reloader**.

### When Changing Dependencies

In this lab, `requirements.txt` installs in the Dockerfile. Changing a version in `requirements.txt` cannot be fixed by merely `sync`ing `src`. You must rebuild the image to install the new version.

An extended Watch config can use `rebuild` for Dockerfile/requirements if supported by your Compose version:

~~~yaml
develop:
  watch:
    - action: sync
      path: ./src
      target: /app
    - action: rebuild
      path: ./requirements.txt
~~~

This is an **optional extension**, not required for the main lab. Test actual Compose Watch behavior, event order, and container replacement behavior; never assume new dependencies took effect merely because a watcher is running.

## 8. Repeatable Benchmark: Edit `message.py` and Wait for HTTP New Marker

To avoid measuring by intuition, create `bench_reload.py` in the project directory. This script **runs on the host**, not as a Compose service, using only Python 3's standard library.

The script does:

1. Verify API `/healthz` is ready.
2. Read and save the current contents of `src/message.py`.
3. On each iteration, generate a unique marker and **overwrite the Python source** in that file.
4. For `rebuild`, invoke `docker compose up -d --build --no-deps api` to rebuild/recreate.
5. For `bind` or `watch`, let the active mechanism handle the edit.
6. Poll `GET /message` until the exact marker appears, timing with `time.perf_counter()`.
7. Discard warmups, print p50, p95, min/max, and restore the original file in `finally`.

### 8.1. File `bench_reload.py`

~~~python
#!/usr/bin/env python3

import argparse
import json
import math
import statistics
import subprocess
import time
import uuid

from pathlib import Path
from urllib.request import urlopen

SOURCE = Path("src/message.py")


def get_json(url: str):
    """Return JSON or None while the service is reloading."""
    try:
        with urlopen(url, timeout=1.5) as response:
            return json.load(response)
    except (OSError, ValueError, KeyError):
        return None


def wait_for_health(base: str, seconds: float = 30) -> None:
    deadline = time.perf_counter() + seconds
    while time.perf_counter() < deadline:
        data = get_json(base + "/healthz")
        if data is not None and data.get("status") == "ready":
            return
        time.sleep(0.15)
    raise TimeoutError("API did not become ready")


def wait_for_message(base: str, marker: str, deadline: float) -> None:
    while time.perf_counter() < deadline:
        data = get_json(base + "/message")
        if data is not None and data.get("message") == marker:
            return
        time.sleep(0.15)
    raise TimeoutError("New source code did not become visible over HTTP")


def percentile(values, fraction: float):
    ordered = sorted(values)
    index = max(0, math.ceil(fraction * len(ordered)) - 1)
    return ordered[index]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["rebuild", "bind", "watch"], required=True)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--iterations", type=int, default=20)
    parser.add_argument("--warmups", type=int, default=2)
    args = parser.parse_args()

    if args.iterations < 1 or args.warmups < 0:
        parser.error("iterations must be >= 1 and warmups >= 0")

    base = args.url.rstrip("/")
    original = SOURCE.read_text(encoding="utf-8")
    samples = []

    try:
        wait_for_health(base)
        total = args.warmups + args.iterations

        for i in range(total):
            marker = "edit-" + uuid.uuid4().hex[:12]
            start = time.perf_counter()

            # This is a SOURCE CODE edit, not just a per-request data file change.
            SOURCE.write_text(f'MESSAGE = "{marker}"\n', encoding="utf-8")

            if args.mode == "rebuild":
                subprocess.run(
                    [
                        "docker", "compose", "up", "-d",
                        "--build", "--no-deps", "api",
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                )

            wait_for_message(base, marker, start + 120)
            elapsed = time.perf_counter() - start

            if i >= args.warmups:
                samples.append(elapsed)
                print(f"sample {len(samples):02d}: {elapsed:.3f}s", flush=True)
            else:
                print(f"warmup {i + 1}: {elapsed:.3f}s", flush=True)

        print(f"mode={args.mode}; n={len(samples)}")
        print(f"min={min(samples):.3f}s")
        print(f"p50={statistics.median(samples):.3f}s")
        print(f"p95={percentile(samples, 0.95):.3f}s")
        print(f"max={max(samples):.3f}s")

    finally:
        # Restores only the host source file; rebuilt images do not revert automatically.
        SOURCE.write_text(original, encoding="utf-8")


if __name__ == "__main__":
    main()
~~~

**Explicit benchmark limitations:**

- Measures a **single endpoint**, single API container, and tiny code change. It does not represent large trees with thousands of files.
- Polling every 150 ms introduces quantization error, though it is sufficient for second-scale loop comparisons. Sub-millisecond timing requires different instrumentation.
- The script captures source write + rebuild/reload + HTTP end-to-end; it does not isolate per-stage costs. Collect build timings and logs to attribute bottlenecks.
- For `rebuild`, `docker compose up -d --build --no-deps api` assumes Redis is already running; never use it without dependencies ready.
- For `watch`, the Compose Watch terminal must stay running to sync. Closing the watcher prevents host edits from reaching the container.
- The script **restores `src/message.py` on the host** afterward, yet in `rebuild` mode **the running image/container retains the final marker** until rebuilt. In `bind`/`watch`, restoring triggers one more reload/sync.
- Never run multiple benchmarks modifying the same file concurrently. Isolate projects/sources or run sequentially.
- Never compare runs across changed IDEs, antivirus configs, disk locations, VPNs, build caches, or CPU limits without recording those factors.

### 8.2. Measure `rebuild` Workflow

Ensure base mode with no dev/watch override:

~~~bash
docker compose up -d --build
python3 bench_reload.py --mode rebuild --iterations 20 --warmups 2
~~~

On each edit, the script measures image rebuild, container replacement as needed, and waiting for HTTP to serve the new marker.

Afterward, to realign the container with the restored `MESSAGE = "v1"` source:

~~~bash
docker compose up -d --build --no-deps api
curl -fsS http://127.0.0.1:8080/message
~~~

Never read from an old running container image and assume it matches current source.

### 8.3. Measure `bind` Workflow

Switch to the dev override:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
python3 bench_reload.py --mode bind --iterations 20 --warmups 2
~~~

In this mode, the script **does not** trigger builds after edits. If HTTP doesn't return the new marker within 120 seconds, the benchmark fails: treat that as data to investigate, never classify timed-out samples as "fast" or silently drop them.

### 8.4. Measure Compose Watch Workflow

Open Terminal A:

~~~bash
docker compose -f compose.yaml -f compose.watch.yaml up --build --watch
~~~

Keep Terminal A running so the watcher syncs. In Terminal B:

~~~bash
python3 bench_reload.py --mode watch --iterations 20 --warmups 2
~~~

If your Compose version lacks `up --watch`, check `watch --help` and launch Watch using the supported invocation; **do not include the bind-mount override** during this benchmark mode.

### 8.5. Record Results

Illustrative output **format only** (not actual measured values):

~~~text
mode=bind; n=20
min=<measured value>
p50=<measured value>
p95=<measured value>
max=<measured value>
~~~

Never fabricate numbers claiming "Compose Watch is X times faster." Save real outputs with machine metadata and commit hash; to export CSV/JSON, extend the script while keeping identical start/end definitions and error handling.

## 9. Measure Build, Startup, and Resources Separately from `edit-to-visible`

If bind mode is slow, latency may come from filesystem events, Flask's reloader, or Python startup. If rebuilds are slow, the culprit may be Docker build cache misses, huge build contexts, image pulls, or container replacement. A single aggregate metric cannot pinpoint the bottleneck.

### 9.1. Separate Cold Builds from Warm Builds

**Warm build**: base image and dependency layers are cached; only source changes. Run:

~~~bash
docker compose build api
docker compose up -d api
~~~

Record timing with an appropriate shell utility (such as `time` in Bash). Always query `/message` afterward to verify the new artifact is serving.

**Cold build** needs an explicit definition of "cold": no project layer cache, no local base image, no package download cache, or a specific combination. **Never run `docker builder prune -a` or `docker system prune -a` carelessly on shared machines** to simulate cold caches: it deletes unrelated resources and disrupts teammates. Use an isolated builder/VM/runner or a freshly provisioned environment.

When comparing machines, state explicitly:

- Was the base image already pulled?
- Were build/dependency caches present?
- Were `--pull` or `--no-cache` used?
- How many files and bytes were in the build context?
- Did both registries/networks use the same mirror/proxy policy?

Never compare machine A's build time including an Internet image pull directly against machine B's fully warm-cached build.

### 9.2. Startup-to-Ready

A startup measurement must end at readiness/healthchecks or real HTTP responses, not when `up -d` returns.

Observe with:

~~~bash
docker compose ps -a
docker compose logs --timestamps --tail=100 redis api
curl -fsS http://127.0.0.1:8080/healthz
~~~

Compose v2 releases supporting `docker compose up -d --wait` wait until services become running/healthy, yet **do not replace** business smoke tests. When measuring startup, record the exact command and stopping condition; never mix fresh Redis volume initialization time with a plain Flask restart.

### 9.3. Resource Consumption When Idle and During Edits

Measure at comparable times under identical load:

~~~bash
docker stats --no-stream
docker compose ps -a
docker compose logs --tail=50 api
~~~

Watchers/reloaders can consume CPU or memory even when idle, especially on large source trees. Record CPU/RAM of the Docker daemon/VM and host watcher processes where OS tools allow. `docker stats` reports container metrics and **excludes full host-side Compose Watch process overhead**.

If an approach shaves 0.5 seconds off `edit-to-visible` at the cost of continuous watcher CPU drain, weigh battery life, thermals, machine load, and impact on other services.

## 10. Making Experiments Fair and Repeatable

### 10.1. Pick a Fixed "Unit of Change"

In this lesson, we change only:

~~~python
MESSAGE = "v1"
~~~

to a new marker in an imported file. Never compare:

- Bind mode: editing one line in a small module.
- Rebuild mode: bumping dependency versions and running DB migrations.
- Watch mode: modifying hundreds of files and deleting cache folders.

Those three operations carry completely different costs. To measure dependency edits, design a **dedicated** test—such as bumping one package version in `requirements.txt`, timing the image build, and verifying the package inside the container.

### 10.2. Separate Warm-Ups from Measured Samples

The first iteration can incur image pulls, Python imports, filesystem caching, Redis startup, or Watch initialization. The script excludes `warmups` from summary statistics, yet records them to show cold-start/onboarding costs.

If your goal is measuring a **first-time contributor's experience**, do not report only warm-loop p50. Report both "from clone to green smoke test" and "from save to HTTP visible."

### 10.3. Run Multiple Passes and Rotate Order

Always running `rebuild → bind → watch` introduces bias: warm caches, thermal throttling, pre-scanned antivirus files, booted Docker VM, or cached registry metadata.

Recommendations:

1. Run each mode in independent rounds with timestamps.
2. Rotate mode ordering across rounds, e.g., A/B/C then C/A/B.
3. Ensure no leftover watcher/bind mount from an earlier mode interferes with the next.
4. Define the compared cache state; use clean runners instead of destructive pruning when needed.
5. Compare p50, p95, and timeout/failure rates—never only the fastest run.
6. Retain failed runs for investigation rather than discarding them to make charts look cleaner.

### 10.4. Define Stateful Data Explicitly

The lab has Redis AOF and named volume `redis_data`. If Machine A has `counter=1000` and Machine B has `counter=0`, the same commit yields different `GET /counter` outputs—that is **different state**, not necessarily an irreproducible build.

There are two test styles:

- **Clean-state test:** create a fresh isolated project/volume per approved workflow and confirm the counter starts at a known baseline.
- **Persistence test:** run `POST /counter`, recreate API/Redis under defined rules, and verify the value survives without resetting the volume.

To wipe **all lab data**, `docker compose down -v` deletes named volume `redis_data` and resets the counter. **Use only on disposable lab projects; never copy this command into environments with real DBs.**

## 11. Defining Cross-Machine Reproducibility by Tier

Not every reproducibility target requires the same strictness:

| Tier | Goal | What to Verify |
|---|---|---|
| Boots cleanly | Teammate clones repo and starts stack with ready endpoints. | `config -q`, `up -d --build`, `ps`, and `/healthz`. |
| Equivalent behavior | Controlled requests/smoke tests return matching outcomes. | Test assertions, state/seeds, env vars, feature flags. |
| Equivalent dependencies | Exact same packages and image versions selected. | Lockfiles, image digests, platform, dependency inventory outputs. |
| Strong reproducible build | Artifacts change only when declared inputs change. | Toolchains, digests, build args, timestamps, architectures, supply-chain controls. |
| Comparable performance | Latencies measured identically with matching hardware/OS metadata. | Benchmark protocol, caches, CPU/RAM, filesystems, Docker resource limits. |

This lab primarily achieves **boots cleanly + equivalent behavior** when followed accurately. Achieving **bit-for-bit identical** builds demands controlling compilers/build tools, timestamps, deterministic artifacts, and platform differences.

### 11.1. Lock Dependencies Completely

`Flask==3.1.0` and `redis==5.2.1` pin direct dependencies, yet `pip` resolves transitive libraries like Werkzeug, Jinja2, and related packages dynamically. If transitive versions change over time, two machines building on different days can produce different images.

In real projects:

- Use a lockfile generated by an appropriate Python/package manager tool.
- Pin all transitive dependencies; under stricter policies, include hashes and controlled package registries.
- Review lockfile updates like code changes.
- Inspect `pip freeze` or equivalent inventory tools **inside the actual built container**, rather than assuming from top-level requirements.

Reproducibility must be proven via build/test outputs, not merely by having a lockfile present.

### 11.2. Pin Images by Digest When Needed

Tags like:

~~~dockerfile
FROM python:3.12-slim
~~~

and:

~~~yaml
image: redis:7.4-alpine
~~~

are easy to read, yet mutable tags can point to newer images over time. For strict CI/onboarding comparisons, use verified image digests and record platform/architecture.

Syntax pattern:

~~~text
python:3.12-slim@sha256:<verified-digest>
redis:7.4-alpine@sha256:<verified-digest>
~~~

This is an **illustrative pattern**, not a real digest; never copy `<verified-digest>` into Dockerfiles/Compose. Look up exact digests from trusted registries matching your team's platform.

Also distinguish multi-arch manifest digests from platform-specific `linux/amd64`/`linux/arm64` images. An arm64 machine and an amd64 machine pull different images from one multi-arch tag; performance benchmarks especially must log architecture metadata.

### 11.3. Keep Environment Variables and Compose Files Transparent

A `compose.yaml` file can read variables from the shell, `.env`, `--env-file`, and Compose overrides. Two machines on the same commit with different exported `WEB_PORT` or `APP_MODE` shell variables run different runtime models.

Before comparing, run:

~~~bash
docker compose config -q
docker compose config
docker compose config --services
docker compose config --volumes
~~~

When using overrides, pass the **exact same files in the exact same order**:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Never assume `docker compose config` is safe to publish in every project: if sensitive env vars or build args are interpolated, dumping full config leaks credentials. Filter and handle safely.

### 11.4. Docker Context and Resource Limits

Two machines with identical Docker CLI versions can talk to **different Docker Engines** (local, Docker Desktop VM, remote). Check:

~~~bash
docker context show
docker version
docker compose version
docker info
~~~

This is critical when one machine uses a remote Docker context: bind-mount paths resolve on the Docker daemon's host, not the laptop running the CLI. That can make bind-mount labs fail while image builds/Watch work via different transport.

`docker info` can reveal internal infrastructure metadata unsuitable for public logs; share only fields relevant to the report.

Docker Desktop/VM CPU and RAM caps also affect builds and reloaders. When comparing two machines, record the Docker Engine's allocated vCPUs and RAM limits, not just host hardware specs.

### 11.5. Named Volumes, Seeds, and File Permissions

A clean project with an empty named volume behaves differently from one with a week-old Redis AOF counter. When identical inputs must yield identical outputs:

- Initialize state/seeds deterministically.
- Isolate independent tests by project or define clear demo data resets.
- Never use shared external volumes holding production data for benchmarks.
- Note file ownership (UID/GID) and bind mount differences between Linux and Windows.
- Handle timezones, locales, encodings, and line endings explicitly if the app depends on them.

**Never run `down -v` to "fix everything" without checking which volumes can be deleted.** Data state and volume lifecycles are part of reproducibility, not minor details.

## 12. Two-Machine Verification Procedure

Suppose Machine A runs native Linux and Machine B runs Docker Desktop or WSL2. Collect enough metadata to determine whether differences stem from **code/config** or **environment**.

### 12.1. Input Log Sheet

Each machine records:

| Info Field | Machine A | Machine B |
|---|---|---|
| Commit hash / branch | Fill real value | Fill real value |
| Docker Engine version | Measured value | Measured value |
| Docker Compose version | Measured value | Measured value |
| Docker context/OS/arch | Measured value | Measured value |
| Docker vCPU/RAM limits | Measured value | Measured value |
| Source location | Linux FS / mount / shared folder | Linux FS / mount / shared folder |
| Build image digest and dependency lock | Verified value | Verified value |
| Compose files and `-f` order | Exact invocation | Exact invocation |
| Relevant `.env`/shell vars | Non-sensitive values | Non-sensitive values |
| Cache state: cold/warm | Explicit definition | Explicit definition |
| Redis volume state/seed | Clean or defined seed | Clean or defined seed |

Both machines do not need identical hardware to evaluate **startup/behavioral reproducibility**; however, to compare **performance**, hardware/OS/filesystem differences must be documented and factored into conclusions.

### 12.2. Identical Run Sequence

On each machine, from the exact commit and project directory:

~~~bash
docker compose config -q
docker compose up -d --build
docker compose ps -a
curl -fsS http://127.0.0.1:8080/healthz
curl -fsS http://127.0.0.1:8080/message
docker compose --profile tests run --rm -T smoke
~~~

When all commands pass, you have evidence of **valid config, startup, and basic functionality**. Only then measure the edit loop using the exact override and script.

To benchmark `bind` mode:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
python3 bench_reload.py --mode bind --iterations 20 --warmups 2
~~~

To benchmark `watch` mode, keep a separate watcher terminal running and run the script as shown in section 8.

### 12.3. Unbiased Result Reporting

Report table:

| Machine | Workflow | Valid Samples | Timeouts/Errors | p50 edit→HTTP | p95 edit→HTTP | Notes |
|---|---|---:|---:|---:|---:|---|
| A | Rebuild | Fill | Fill | Fill | Fill | Cache state & CPU |
| A | Bind | Fill | Fill | Fill | Fill | Source path |
| A | Watch | Fill | Fill | Fill | Fill | Watch version |
| B | Rebuild | Fill | Fill | Fill | Fill | Cache state & CPU |
| B | Bind | Fill | Fill | Fill | Fill | Source path |
| B | Watch | Fill | Fill | Fill | Fill | Watch version |

Do not "optimize" the table by dropping timed-out iterations or keeping only the fastest run. Missed watch syncs, failed Docker builds, or un-reloaded code are **loop reliability failures** and must be reported alongside latency.

### 12.4. Acceptance Criteria

Teams should pick thresholds suited to their project size and target hardware. Example **illustrative criteria** (not an industry standard):

- All target machines stand up the stack and pass smoke tests from the same commit/lockfile.
- Zero benchmark timeouts across representative runs.
- `p95 edit-to-visible` for the chosen dev workflow stays below a team-defined threshold (e.g., 3 seconds for a small module) on **target hardware**, not just the fastest laptop.
- Onboarding/cold build time fits within an acceptable team budget.
- Procedures for dependency refresh and state reset are documented—no "secret extra commands."
- No leaked credentials or debug services published beyond intended scope.

If one platform falls short due to filesystem constraints, you can adopt Compose Watch for that platform or recommend placing source in a faster filesystem. Teams don't have to force identical dev workflows on every OS if evidence supports platform-specific setups, provided **dependency, testing, and security semantics remain identical**.

## 13. When Results Differ Between Machines: Diagnostic Steps

### 13.1. Build Passes on Machine A but Fails on Machine B

Check:

1. Same commit, Dockerfile, and `requirements.txt`?
2. Does Machine B use a different architecture unsupported by an image?
3. Did a mutable base image tag resolve to a different digest over time?
4. Do proxies, certificates, registry mirrors, or DNS differ and break `pip`/`apt`/pulls?
5. Does the build context contain untracked local-only files that Machine A relied on unintentionally?
6. Are there unlocked transitive dependencies, different resolver versions, or native compilation requirements?

Never "fix" this by copying Machine A's `site-packages` directly to Machine B without checking ABI, OS, and architecture.

### 13.2. Bind Mode Is Slow or Misses New Code

Check:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.dev.yaml ps -a
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=100 api
~~~

After editing `src/message.py`, inspect the real file inside the container:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml exec -T api \
  python -c "from pathlib import Path; print(Path('/app/message.py').read_text())"
~~~

If the file updated yet HTTP stays old, inspect the Flask reloader, Python imports/caching, which process actually serves HTTP, or which code path runs. If the file didn't update, check mount source/target, Docker context, shared filesystem, permissions, and how the IDE writes files (in-place overwrite, atomic rename, symlinks).

On Docker Desktop/WSL2, try moving the project into the recommended filesystem for Linux containers and re-measure; **record the changed test condition** rather than mixing old and new numbers.

### 13.3. Compose Watch Logs Sync yet API Unchanged

Check:

- Is Watch still running in the terminal or properly managed?
- Were exact `-f compose.yaml -f compose.watch.yaml` flags passed?
- Does `develop.watch.path` point to the real `./src`?
- Is `target` `/app`—where Flask imports modules?
- Did `ignore` accidentally exclude `message.py`?
- Is a bind mount shadowing `/app` so sync writes to a hidden layer?
- Did the file reach the container? Did the reloader log a restart?
- Does your Compose version support the used action without watcher errors?

Split the problem into **sync succeeded** vs. **reload succeeded**. Never mark Watch green from its log alone; the benchmark verifies end-to-end via the `/message` token.

### 13.4. API Is `running` Yet Healthcheck Fails

Redis might be unhealthy, Redis image not running, `api` unable to resolve `redis`, healthcheck hitting the wrong port, missing permissions, or the app returning HTTP 503 because Redis `PING` failed. Inspect:

~~~bash
docker compose ps -a
docker compose logs --tail=100 redis api
docker compose port api 8000
curl -i http://127.0.0.1:8080/healthz
~~~

`depends_on.condition: service_healthy` makes `api` **wait for Redis at startup**, without guaranteeing Redis stays healthy forever. The API and smoke tests still need runtime error handling.

### 13.5. Smoke Test Varies Due to Redis Data

`POST /counter` increments a key; if the Redis volume holds prior data, the counter number changes. The lab smoke test asserts `counter >= 1` because it doesn't assume clean state.

For exact-value assertions, seed/clean dedicated test keys or use isolated volumes per run. Never alter tests to pass unconditionally, and never wipe shared Redis volumes holding someone else's data.

### 13.6. Host Port Collision or Difference

If another process on Machine A already binds port 8080, `up` fails to bind. Override `WEB_PORT`:

~~~bash
WEB_PORT=8081 docker compose up -d --build
docker compose port api 8000
~~~

Prefixing an env var before a command is Bash syntax; in PowerShell, set `$env:WEB_PORT` before invoking Compose. After changing the port, pass `--url http://127.0.0.1:8081` to the benchmark; don't report a broken watcher just because the script polled the old port.

## 14. Reproducible Development Workflow: Splitting Files by Responsibility

A clean layout looks like:

~~~text
compose.yaml         -> runtime topology: api, redis, network, volume, healthcheck
compose.dev.yaml     -> bind mount + auto-reload on dev machines
compose.watch.yaml   -> Compose Watch + auto-reload where filesystems suit
compose.test.yaml    -> override for integration tests/CI when needed
Dockerfile           -> image environment and dependencies
requirements.lock    -> exact dependencies (real projects)
.env.example         -> variable names and non-sensitive defaults
README / runbook     -> standard commands to stand up, test, and clean up
~~~

In this lab, `requirements.lock` and `.env.example` are cited as **recommended real-project components**, not mandatory files to run the provided sample. If your team wraps Compose in a Makefile, Taskfile, or `dev up` script, keep wrappers transparent, preserve exit codes, and avoid depending on secret laptop state.

### Never Let Dev Overrides Alter Core Business Logic

Good override: changes only Flask's command, mounts source, or enables Watch. It **never** swaps `REDIS_HOST` from `redis` to an undocumented IP existing only on one person's laptop, and never adds `privileged` permissions.

If image-based, bind, and Watch modes produce different business results on identical code, treat it as **environment drift** to fix—not mere performance variance.

### Commands Must Be Deterministic and Documented

Two semantically different invocations:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
docker compose -f compose.yaml -f compose.watch.yaml up --build --watch
~~~

Choose an explicit workflow and pass the exact same `-f` list across `config`, `up`, `ps`, and `down` whenever comparing runs. Reordering overrides can alter effective config; never write just "run Compose" without the exact invocation.

## 15. CI Verifies Reproducibility Instead of Just Builds

Pipelines must build from committed code and config, never relying on laptop-only bind mounts. Bash example on a Docker Engine runner:

~~~bash
#!/usr/bin/env bash
set -u

rc=0

docker compose config -q || rc=$?

if [ "$rc" -eq 0 ]; then
  docker compose up -d --build || rc=$?
fi

if [ "$rc" -eq 0 ]; then
  docker compose --profile tests run --rm -T smoke || rc=$?
fi

if [ "$rc" -ne 0 ]; then
  docker compose ps -a
  docker compose logs --no-color --tail=120 redis api
fi

docker compose down || true
exit "$rc"
~~~

Explanation:

- `config -q` validates the model without guaranteeing runtime dependencies.
- `up -d --build` builds the API image and starts Redis/API.
- `smoke` runs after `api` is healthy to verify real HTTP and counter behavior.
- `rc` preserves build/startup/test failures so successful log collection/cleanup never turns FAIL into PASS.
- `down` preserves named volumes by default. On isolated CI runners with disposable data, dedicated pipelines may clean volumes intentionally; never add `down -v` to every pipeline blindly.

Parallel jobs on one daemon require unique project names and non-conflicting host ports. CI should avoid sharing **writable external volumes** across concurrent jobs without explicit design. For clean comparisons, use clean runners or uniquely named state/volumes per job.

### Verify Both Categories of Change

1. **Code edits:** verify source edit → image/artifact changes in build mode; bind/watch returns new content in dev.
2. **Dependency edits:** verify lockfile edit → image rebuilds, in-image package versions match, and smoke/integration tests pass.

Never run tests only against bind mounts and claim the release image contains the same code: an old image can run unnoticed beneath a shadowing bind mount. CI should run at least one **non-dev-override** pass proving the built image holds the right source.

## 16. Security and Consistency in Development Workflows

### 16.1. Never Publish Redis or Debug Servers to the Internet

The lab binds API publishing strictly to loopback:

~~~yaml
ports:
  - "127.0.0.1:${WEB_PORT:-8080}:8000"
~~~

Redis sits on an internal network only. Flask `--debug` includes an interactive debugger that can be dangerous if exposed. **Never default dev debug configs to wildcard `ports: ["8080:8000"]`** without a real need and security review.

Loopback reduces exposure, yet does not replace authentication on sensitive endpoints, and requires evaluating Docker Engine/host firewalls under strict policies.

### 16.2. Never Use Real Secrets in Benchmarks

The benchmark writes to `src/message.py` and polls `/message`. Markers are harmless random strings, **not authentication tokens**. Never perform similar tests by putting passwords into code and reading them over HTTP.

When projects need database credentials, use Compose runtime `secrets` with protected source files or a proper secret store. Never let CI print `docker compose config` containing sensitive interpolated values or full `printenv` outputs into logs.

### 16.3. Mount Only Necessary Directories

`./src:/app:ro` in the lab exemplifies narrow least-privilege mounting. Never mount entire home directories, the Docker socket, or private-key folders into dev containers just to skip a setup step.

Compose Watch `sync` also requires ignore policies: exclude `.env` files holding credentials, app caches, or sensitive files unless genuinely needed. Fast syncing **does not make synced sensitive data safe**.

### 16.4. Reproducible Builds Are Also a Supply-Chain Concern

Lockfiles, digests, trusted registries, dependency update reviews, provenance, and testing rebuilt images directly protect security. Fast `edit-to-visible` numbers say nothing about CVEs, malicious packages, or container privileges. Never sacrifice dependency/secret controls just to shave a few seconds off the edit loop.

## 17. Decision Table: Choosing a Workflow for Your Team

No single workflow is optimal for every project.

| Condition | Usually Suitable Approach | Verification Method |
|---|---|---|
| Small source tree, native Linux, stable bind mounts | Bind mount + auto-reload | p50/p95 `edit-to-visible` and smoke tests. |
| Docker Desktop/WSL2 file sharing is slow | Test Compose Watch `sync`, or place source on a faster filesystem | A/B benchmark on actual source path and workload. |
| Frequent Dockerfile/dependency edits | Optimize layer caching, lockfiles, and build pipeline | Cold/warm builds; don't judge from Python edit times. |
| CI or staging validating actual images | Build/recreate from committed source | Smoke tests on image **without** dev bind mounts. |
| Infrequently used debug tools | Profile-gated service with minimal privileges | Confirm service stays off by default, without treating profiles as ACLs. |
| Multiple machines/OS/architectures | Document environment matrix; pin images/digests/locks; test each platform | Reproducibility pass rate and result metadata. |
| DB/Redis data must persist | Named/external volumes with proper ownership and backups | Restart/recreate tests, state checks, avoid careless `down -v`. |
| Parallel test runs | Dedicated project names, isolated/dynamic ports, isolated state | No hostname/port/volume collisions, preserve exit codes. |

### Evidence-Based Selection Rule

A workflow is genuinely **better** only when it simultaneously satisfies:

- Business correctness and security requirements.
- Acceptable p50/p95 latency across **all supported team machines**, not just the fastest laptop.
- Acceptable error / sync-timeout rates.
- Reproducible onboarding and CI runs.
- CPU/RAM, permissions, and operational overhead within budget.
- Clear troubleshooting paths when broken—never "wipe Docker and try again."

## 18. Practice Labs

### Lab A — Distinguish Stages of the Loop

Someone saves `message.py`, Compose Watch logs "sync complete" at 0.3s, Flask reloads at 0.8s, and HTTP `/message` serves the new marker at 1.2s.

Answer:

1. What is `edit-to-visible` by this lesson's definition?
2. Why not use 0.3s alone as the loop time?
3. If the healthcheck passes while `/message` still returns the old marker, is the measurement complete?

**Pass criterion:** The endpoint must be HTTP serving **the new marker**, not merely file sync completion.

### Lab B — Benchmark All Three Workflows Yourself

Bring up the lab and run sequentially:

~~~bash
python3 bench_reload.py --mode rebuild --iterations 20 --warmups 2
python3 bench_reload.py --mode bind --iterations 20 --warmups 2
python3 bench_reload.py --mode watch --iterations 20 --warmups 2
~~~

**Note:** These are **three separate measurements across three different Compose setups**; configure the matching baseline/override/watcher per section 8 before each command rather than running them back-to-back on the same container setup.

Record p50, p95, min/max, error counts, and Docker/Compose versions. **Pass criterion:** never claim one mode is faster without reliable measurements using identical start–end definitions.

### Lab C — Separate Source Sync from Dependency Builds

Edit one line in `src/message.py`, then bump one package version in `requirements.txt`. Explain which requires reloading and which requires rebuilding. Verify the package version actually updated inside the new image rather than just editing the host file.

**Pass criterion:** Recognize that bind/watch `sync` updates only source; image-baked dependencies do not update from Python file reloads.

### Lab D — Compare Native Linux vs. Docker Desktop

Two machines share the exact commit and Compose files, yet bind p95 on Linux FS is much lower than source placed on a shared host drive in Docker Desktop. Propose checks covering source path, watcher events, I/O metadata, CPU/RAM limits, filesystem, antivirus, and repo location. Test Compose Watch `sync` on the second machine holding everything else constant.

**Pass criterion:** Do not blame "every Docker Compose release is slow"; gather data and control variables.

### Lab E — Reproducing Redis State

Machine A shows `counter=12`, Machine B shows `counter=0` on the same code. Explain why you cannot immediately declare the build irreproducible. Design two test modes: clean state with fixed seed vs. persistent state across recreations.

**Pass criterion:** Never run `down -v` on unowned volumes just to make two counters match.

### Lab F — Catching Stale Images Masked by Bind Mounts

A dev machine runs `compose.dev.yaml` and sees new code, yet CI running `compose.yaml` returns `v1`. List hypotheses covering stale images, build context, `COPY`, `.dockerignore`, build cache, command, and commits. Propose a mandatory image-based test.

**Pass criterion:** Understand that dev bind mounts can mask broken image packaging.

### Lab G — Choosing p50/p95 and Onboarding SLOs

Propose an internal SLO covering: cold clone-to-green, p95 `edit-to-visible` on target hardware, Watch/bind timeout rate, smoke pass rate across two OSes, and idle resource usage. Set realistic thresholds and explain why not to optimize solely for the lowest minimum sample.

### Lab H — Designing Safe CI

Extending the CI script in section 15, add:

- Unique project name per job.
- Collision-free host ports or dynamic endpoint checks.
- Exit-code preservation across log collection and cleanup.
- No Docker socket mounts, no published Redis ports.
- No debug server in production.
- Lockfiles/digests and build metadata logging.
- Volume deletion only when certain all job data is disposable.

**Pass criterion:** CI verifies both correctness and reproducibility without leaking credentials or deleting wrong data.

### Lab I — Testing Reliability When the Watcher Drops Events

Intentionally stop the Watch terminal mid-benchmark in `watch` mode (in the lab only), then edit `message.py`. Observe the timeout and compare host vs. container files. Explain why this must be recorded as a **loop failure**, not discarded from p95 as an "outlier."

### Lab J — Writing a Self-Verifiable Onboarding Guide

Write a concise README guiding a teammate through prerequisites, Compose version, source and lockfiles, sample env files, build/up commands, smoke tests, bind/watch choices, benchmarking, keeping/deleting named volumes, and troubleshooting. Hand it to someone **without the stack set up yet** and require them to follow it without asking "are there any hidden commands?"

## 19. Review Questions

1. Where does `edit-to-visible` start and stop? Why is "file saved" insufficient?
2. At which stage of the edit loop do rebuild, bind mount, and Compose Watch differ?
3. Why can editing `requirements.txt` require rebuilding the image even while Flask's reloader is running?
4. Why are bind mounts heavily affected by OS, Docker Desktop/WSL2, and source path location?
5. Does Compose Watch `sync` automatically reload Python modules, or is the app/reloader still responsible?
6. Why shouldn't you benchmark bind and Watch simultaneously when both target `/app`?
7. Why track p50/p95 and timeout rates instead of comparing only the fastest run?
8. How do cold builds and warm builds differ in caches, images, and dependencies?
9. Does `docker compose up -d` returning 0 prove the HTTP endpoint serves new code?
10. Why can a Redis named volume cause smoke/state outputs to differ across two machines on the same commit?
11. Is pinning direct dependencies equivalent to locking all transitive dependencies?
12. Is pinning an image by tag as strict as pinning by digest? How does architecture factor in?
13. What bind-mount issue can occur when two machines share the exact Docker CLI version yet point to different Docker contexts?
14. Why must `docker compose config` receive the exact same `-f` list and environment sources as `up`?
15. In benchmarks, how should a Watch timeout be handled and reported?
16. Why must Flask `--debug` never be exposed to the Internet or production?
17. Why does `docker stats` fail to capture the full resource cost of host-side Compose Watch?
18. When should you pick bind, Watch, or rebuild workflows based on evidence rather than gut feeling?
19. Why must CI run at least one **image-based pass without dev bind mounts**?
20. What minimum evidence must be preserved for another team to reproduce a "works on my machine, fails on yours" bug?

**Key Takeaways:** A fast development loop must be measured from **source edit to application response running the new code**, backed by smoke tests proving features still work. Reproducibility requires controlling **commits, images/dependencies, effective configs, data state, and execution environments**. Rebuild, bind mounts, and Compose Watch each have their place; measure p50/p95, failure rates, resources, and behavior on actual target machines before choosing a workflow. Docker Compose declares reproducible stacks, yet does not automatically lock every dependency, dataset, permission, or cross-OS filesystem difference for you.
