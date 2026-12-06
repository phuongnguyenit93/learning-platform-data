# Scaling API Replicas and Verifying Routing and Resource Limits with Docker Compose

## Objectives and Context

You have an API serving HTTP requests, a gateway receiving client traffic, and Redis holding shared state. As request volume grows, you want more API replicas on **a single Docker host** without opening extra host ports, accidentally duplicating Redis, or letting API replicas write conflicting data. However, seeing three `api` containers in `docker compose ps` is only **part** of the outcome: does the gateway distribute traffic across all three containers, is each replica actually healthy, are resource limits genuinely enforced, and does total load fit within the host's capacity?

This lesson belongs to the **Integrated Exercises** chapter of module `DEVOPS_DOCKER_COMPOSE`. It integrates service declarations, image builds, Docker DNS, networks, named volumes, environment variables, healthchecks, dependencies, lifecycles, profiles, scaling, and observing CPU/RAM/PID limits. This is a **pass/fail integrated lab**, not merely running `up --scale`.

### Required Outcomes

Upon completion, you will be able to:

1. Explain the difference between **scaling API container count** and **scaling the entire system/DB**, as well as single-host scaling limits.
2. Run `docker compose up -d --scale api=3` to run multiple replicas of one service without duplicating three separate service definitions.
3. Design an API that is **stateless at the HTTP handling layer**, storing a shared counter in Redis so every replica sees the same state.
4. Understand prerequisites for scaling a service: omit `container_name` on the API service, avoid publishing one fixed host port per replica, and never mount a single-writer data directory into multiple processes.
5. Use an internal network and hostname `api` so the gateway reaches replicas over Docker DNS; distinguish **service discovery** from **actual load balancing**.
6. Configure an Nginx upstream, recognize that upstream hostname resolution at config-load time may not auto-update when replicas scale up or down, and reload the gateway cleanly once replicas are healthy.
7. Verify replica counts with `docker compose ps -q api`, health status, and container identities with `docker inspect`.
8. Send dozens of requests through the gateway, tally `instance` across responses to confirm traffic distribution, and distinguish observed distribution from a promise of "perfect balance".
9. Declare `cpus`, `mem_limit`, and `pids_limit` on the API; verify enforcement with `docker inspect` and observe `docker stats --no-stream`.
10. Understand **per-container limits**: scaling from 1 to 3 replicas multiplies the API's nominal resource budget; limits are not reservations and do not magically add physical CPU/RAM.
11. Run bounded, moderate CPU load with capped requests and work rather than unbounded stress or intentional OOM on shared hosts.
12. Scale back down to 1 replica, resync the gateway upstream, confirm Redis keeps the counter, and troubleshoot stale IPs, 502s, or unhealthy replicas.
13. Write a runbook and evidence-backed scorecard covering valid config, replica count, request distribution, resource caps, health, shared state, logs, cleanup, and experimental limits.

> **Safety:** Practice only on an authorized lab Docker Engine/host. The example API and Redis have **no authentication**, so Nginx binds only `127.0.0.1` and Redis/API sit strictly on a Docker network. Never expose this stack as-is to the Internet or production. Even with CPU/RAM/PID limits, multiple replicas still consume host resources; never run load tests on a daemon hosting critical workloads.

## 1. Understanding the Scaling Problem Before Opening a Terminal

### 1.1. One Service, Multiple Containers

In Compose, declaring:

~~~yaml
services:
  api:
    image: example/api:approved
~~~

and running:

~~~bash
docker compose up -d --scale api=3
~~~

instructs Compose to run **three containers** from the single `api` service definition. It does **not** generate three YAML blocks, nor does it guarantee three physical servers: all three lab replicas share **one Docker daemon/host**.

Target diagram:

~~~mermaid
flowchart LR
    Client["curl / browser<br/>127.0.0.1:8080"] --> GW["gateway:80<br/>Nginx"]
    GW --> A1["api replica A<br/>:8000"]
    GW --> A2["api replica B<br/>:8000"]
    GW --> A3["api replica C<br/>:8000"]
    A1 --> Redis["redis:6379<br/>shared counter"]
    A2 --> Redis
    A3 --> Redis
    Redis --> Vol[("named volume<br/>redis_data")]
~~~

**Note:** `gateway` remains **one** container in this lab, Redis remains **one** container, and the host remains a **single point of failure**. Adding API replicas can improve API-tier capacity and process resilience in some scenarios, yet **does not** make Nginx, Redis, disk, network, or the host highly available.

### 1.2. Scaling Works Cleanly When the API Is Stateless

If user sessions or counters lived in each API instance's local RAM, requests routed to different replicas would see divergent state. This lab chooses:

- Each API process holds only config, connection pools, and per-request handling.
- The counter lives in **a single Redis** reached by all replicas via hostname `redis`.
- The API returns its container hostname in field `instance` so routing is observable.
- API replicas **do not mount the Redis data directory**. Redis is its own service with its own named volume.

This makes the API **stateless at the HTTP layer**—not the whole system stateless. Redis still holds state and must be protected with volumes, backups, security, and sizing.

### 1.3. Scaling Does Not Automatically Create a Load Balancer

Clients on the same Compose network can query hostname `api`. With multiple replicas, Docker's embedded DNS on user-defined networks typically returns multiple container addresses. Actual **backend selection**, however, depends on the client/proxy, DNS caching, and connection reuse.

For example:

- A client that resolves `api` once and pins the first IP sends every request to one replica.
- Static Nginx `upstream` hostnames typically resolve at config load/reload time; after scaling, the cached list **may not auto-update**.
- A proxy with dynamic service discovery/resolver or an explicit reload sees updated backends and distributes requests.
- HTTP keep-alive, sticky sessions, and long-lived WebSocket/gRPC connections can skew distribution even when upstreams list multiple IPs.

**Lab criterion:** Never just count containers—**count distinct `instance` IDs observed across a batch of responses through the gateway**.

## 2. Technical Constraints Before Scaling

### 2.1. Never Set `container_name` on the API

This configuration is **incompatible with `--scale api=3`**:

~~~yaml
services:
  api:
    image: example/api:approved
    container_name: my-one-api
~~~

`container_name` forces a unique Docker container name. Compose cannot assign that same name to three replicas. Omit it on the API and let Compose manage container identities per project, service, and replica.

Never hardcode assumptions about physical names like `project-api-1` or numeric suffixes in application logic. Here, the app uses its container hostname to identify the replica, and `docker compose ps -q api` lists actual IDs.

### 2.2. Never Publish a Fixed Host Port on Each API Replica

This configuration prevents multiple replicas from binding the same host IP/port:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8000:8000"
~~~

Two containers cannot bind `127.0.0.1:8000` on one host simultaneously. While dynamic host port allocation exists for other setups, this lab **does not publish the API to the host**: only `gateway` publishes `127.0.0.1:8080`, while every API instance listens on **container port 8000** over `backend`.

Likewise, `expose` in Compose is not host `ports` binding; services on the same user-defined network already connect directly to internal listening ports without publishing host ports.

### 2.3. Identical Service Config Does Not Mean Shared Mutable Data Files

Each API replica shares the image, environment, network, and limits while having its own container ID and hostname. If a service declares:

~~~yaml
volumes:
  - ./state:/app/state
~~~

all three replicas share one host path, risking races or corruption unless the app coordinates multi-writer access. Here, **Redis owns the sole named volume**, and APIs never write directly to shared data files.

### 2.4. Do Not Mix `deploy.replicas`, `--scale`, and Autoscaling Without Policy

This lab uses **CLI `--scale api=N`** as the single source of replica count. Omit conflicting `deploy.replicas` fields in the template. `deploy.replicas`, `deploy.resources`, and local Compose compatibility vary by version/implementation; never mistake them for an automated multi-host orchestrator.

`docker compose up --scale` is **manual scaling**. Compose does not watch CPU usage and auto-add replicas like Kubernetes Horizontal Pod Autoscaler. Production automation and HA require controllers, capacity planning, dynamic proxy discovery, and rollback logic.

## 3. Lab Project Structure

~~~text
compose-api-replicas-lab/
├── compose.yaml
├── .env.lab
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── requirements.txt
│   └── server.py
├── nginx/
│   └── default.conf
└── tests/
    ├── distribution.py
    └── load.py
~~~

**Only the code/config files shown in this lesson belong in the lab folder.** Never inspect or edit unrelated module/course files. Shell examples assume Bash on Linux/macOS/WSL with Docker Compose v2.

From a test directory **containing no important data**:

~~~bash
mkdir -p compose-api-replicas-lab/api
mkdir -p compose-api-replicas-lab/nginx
mkdir -p compose-api-replicas-lab/tests
cd compose-api-replicas-lab
~~~

### 3.1. `.env.lab`

~~~dotenv
APP_ENV=lab
API_TAG=local
API_RELEASE=lab-1
WEB_PORT=8080
EXPECTED_REPLICAS=1
REQUESTS=60
LOAD_REQUESTS=40
LOAD_CONCURRENCY=6
CPU_ITERATIONS=150000
~~~

These variables are **non-sensitive**. Some shape the Compose model (image tag, build arg, runtime env, host port); others parameterize the test scripts. `--env-file .env.lab` does not inject every variable into containers automatically—you must map them in `services.<name>.environment`.

Note that `EXPECTED_REPLICAS` **does not change container count**. Actual replica count comes from `--scale api=N`. When scaling from 1 to 3 replicas, we keep `.env.lab` unchanged and pass `-e EXPECTED_REPLICAS=3` **only to the `probe` container** via `docker compose run`; that updates the test expectation without triggering scaling. Forgetting to update it causes a test mismatch even if the gateway routes accurately.

### 3.2. `.gitignore`

~~~gitignore
.env.local
.env.production
secrets/
artifacts/
__pycache__/
*.pyc
~~~

The lab uses `.env.lab` because it contains no secrets. In real systems, never commit registry passwords, Redis credentials, TLS private keys, or tokens into Compose files, `.env` files, logs, or images. `.gitignore` never revokes secrets already committed.

## 4. Stateless Python API with Shared Redis Counter

### 4.1. `api/requirements.txt`

~~~text
redis==5.2.1
~~~

This pins the dependency explicitly for lab reproducibility. It does not imply production approval or CVE clearance; real pipelines require lockfiles, scanning, base image digest pinning, and controlled updates.

### 4.2. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ARG API_RELEASE=lab-1

WORKDIR /app

ENV API_RELEASE=${API_RELEASE} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY server.py /app/server.py

EXPOSE 8000
CMD ["python", "-u", "/app/server.py"]
~~~

`API_RELEASE` is an illustrative build version label, not a secret. The API does not need root to bind `8000` or read its source. The image is **built once** and all replicas share the same image ID. Scaling does not build three distinct images.

### 4.3. `api/.dockerignore`

~~~dockerignore
__pycache__/
*.pyc
.env
.env.*
secrets/
artifacts/
~~~

Because the build uses `./api` as its context, `.dockerignore` belongs at `api/.dockerignore`. It keeps unnecessary files out of the build context without replacing controls for already-exposed secrets.

### 4.4. `api/server.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
import hashlib
import json
import os
import socket
import time

from redis import Redis
from redis.exceptions import RedisError

INSTANCE = socket.gethostname()
API_RELEASE = os.getenv("API_RELEASE", "unknown")
APP_ENV = os.environ["APP_ENV"]

redis_client = Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        parsed = urlsplit(self.path)
        path = parsed.path

        try:
            if path == "/healthz":
                # Readiness checks Redis, not just the TCP listener.
                redis_client.ping()
                self.send_json(200, {"status": "ready"})

            elif path == "/whoami":
                self.send_json(200, {
                    "instance": INSTANCE,
                    "release": API_RELEASE,
                    "environment": APP_ENV,
                })

            elif path == "/counter":
                value = int(redis_client.get("hit_count") or 0)
                self.send_json(200, {"counter": value})

            elif path == "/cpu":
                params = parse_qs(parsed.query)
                raw_value = params.get("iterations", ["150000"])[0]
                try:
                    iterations = int(raw_value)
                except ValueError:
                    self.send_json(400, {"error": "invalid iterations"})
                    return

                # Prevent unbounded CPU loops via the demo endpoint.
                if not 1000 <= iterations <= 500000:
                    self.send_json(400, {
                        "error": "iterations must be 1000..500000"
                    })
                    return

                started = time.perf_counter()
                digest = hashlib.sha256()
                for _ in range(iterations):
                    digest.update(b"bounded-cpu-lab")
                elapsed = time.perf_counter() - started

                self.send_json(200, {
                    "instance": INSTANCE,
                    "iterations": iterations,
                    "elapsed_seconds": round(elapsed, 3),
                    "digest_prefix": digest.hexdigest()[:12],
                })

            else:
                self.send_json(404, {"error": "not found"})

        except RedisError as exc:
            print("Redis request error:", type(exc).__name__, flush=True)
            self.send_json(503, {"error": "redis unavailable"})

    def do_POST(self):
        if urlsplit(self.path).path != "/hit":
            self.send_json(404, {"error": "not found"})
            return

        try:
            value = int(redis_client.incr("hit_count"))
            self.send_json(200, {
                "instance": INSTANCE,
                "counter": value,
            })
        except RedisError as exc:
            print("Redis write error:", type(exc).__name__, flush=True)
            self.send_json(503, {"error": "redis unavailable"})

    def log_message(self, fmt, *args):
        # Avoid logging bodies/credentials; simple HTTP lab logging.
        print("api:", fmt % args, flush=True)


if __name__ == "__main__":
    print(
        f"API {API_RELEASE} instance={INSTANCE} listening :8000",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

### 4.5. Explaining HTTP Endpoints

| Endpoint | Function | Role in Scaling Exercise |
|---|---|---|
| `GET /healthz` | PINGs Redis, returns 200 if ready | Per-replica healthcheck for **each API container**. |
| `GET /whoami` | Returns container hostname, release, env | Counts which backends actually handled requests. |
| `GET /counter` | Reads shared counter from Redis | Proves state lives outside API replicas. |
| `POST /hit` | Increments counter via Redis `INCR` | Requests to any replica mutate the same key. |
| `GET /cpu?iterations=150000` | Bounded SHA-256 loop up to 500,000 | Creates **bounded** CPU load to observe throttling/stats. |

`INSTANCE` reads the container hostname at process startup, distinguishing replicas of the same service. **Never use PID or request sequence numbers** to identify replicas: every container can run as PID 1 in its own namespace, and requests need not arrive in round-robin order.

The `/cpu` endpoint is **unauthenticated** in the lab. Publish the gateway strictly on loopback, never to the Internet. In real performance tests, avoid exposing unguarded CPU-burn endpoints outside controlled labs.

## 5. Nginx Gateway Routing Across Replicas

File `nginx/default.conf`:

~~~nginx
upstream api_pool {
    # Docker DNS resolves service "api" when Nginx loads/reloads config.
    # When DNS returns multiple IPs, Nginx uses those backend addresses.
    server api:8000;
}

server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://api_pool;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "close";

        proxy_connect_timeout 3s;
        proxy_read_timeout 20s;
    }
}
~~~

With this configuration, Nginx **does not automatically refresh upstream IPs forever**. When replicas scale up/down or API containers change IPs, verify and **reload the gateway** to re-resolve `api`.

Commands:

~~~bash
docker compose -p scale-api-lab --env-file .env.lab \
  -f compose.yaml exec -T gateway nginx -t

docker compose -p scale-api-lab --env-file .env.lab \
  -f compose.yaml exec -T gateway nginx -s reload
~~~

Preconditions: the gateway is running, target API replicas are healthy, and DNS records exist. `nginx -t` only validates syntax/config loadability—it **does not** verify all backends are healthy. If reload fails or traffic still hits only one instance, inspect hostname resolution, Nginx upstreams, logs, and Nginx version; never mark PASS just because three containers exist.

**Why reload instead of mounting the Docker socket?** A Docker-integrated reverse proxy can auto-discover containers, yet requires access to Docker metadata. Mounting the Docker socket carries severe privilege risks; this exercise intentionally uses Docker DNS and controlled reloads so the proxy needs zero Docker daemon access.

### Limits of Static Nginx Proxying

- If started when only 1 API exists, the initial upstream holds 1 IP.
- After scaling up to 3, the gateway may keep using the old IP until reloaded.
- After scaling down to 1, IPs of removed replicas can linger in the old config, causing 502s until reloaded.
- DNS response order, keep-alive, or backend health can still skew request ratios.
- This Nginx/DNS setup does not guarantee zero-downtime rollouts; in-flight requests can still drop.

Systems needing automatic discovery can choose dynamic DNS resolver features in an appropriate Nginx version, another proxy, or an orchestrator—always tested explicitly. Here, **reloading is a mandatory step in the scaling runbook**, teaching learners why router knowledge differs from container count.

## 6. Complete `compose.yaml` for the Stack

~~~yaml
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
      retries: 10
      start_period: 5s

  api:
    image: "scale-lab-api:${API_TAG:-local}"
    build:
      context: ./api
      args:
        API_RELEASE: "${API_RELEASE:-lab-1}"
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV}"
      REDIS_HOST: redis
      REDIS_PORT: "6379"
      PYTHONDONTWRITEBYTECODE: "1"
    read_only: true
    tmpfs:
      - /tmp
    user: "65534:65534"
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
      retries: 10
      start_period: 5s
    cpus: 0.50
    mem_limit: 128m
    pids_limit: 128
    restart: "no"
    stop_grace_period: 10s

  gateway:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test:
        - CMD-SHELL
        - "wget -q -O /dev/null http://127.0.0.1/healthz || exit 1"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  probe:
    image: python:3.12-alpine
    profiles: ["tests"]
    networks:
      - backend
    volumes:
      - ./tests:/tests:ro
    environment:
      EXPECTED_REPLICAS: "${EXPECTED_REPLICAS:-1}"
      EXPECTED_ENV: "${APP_ENV:?Set APP_ENV}"
      EXPECTED_RELEASE: "${API_RELEASE:-lab-1}"
      REQUESTS: "${REQUESTS:-60}"
    depends_on:
      gateway:
        condition: service_healthy
    command: ["python", "-u", "/tests/distribution.py"]

  load:
    image: python:3.12-alpine
    profiles: ["tests"]
    networks:
      - backend
    volumes:
      - ./tests:/tests:ro
    environment:
      LOAD_REQUESTS: "${LOAD_REQUESTS:-40}"
      LOAD_CONCURRENCY: "${LOAD_CONCURRENCY:-6}"
      CPU_ITERATIONS: "${CPU_ITERATIONS:-150000}"
    depends_on:
      gateway:
        condition: service_healthy
    command: ["python", "-u", "/tests/load.py"]

networks:
  backend:

volumes:
  redis_data:
~~~

### 6.1. Why Does This Config Allow `--scale api=3`?

- No `container_name` on `api`.
- `api` has no fixed host `ports`; all replicas listen on port 8000 **inside their own container namespaces**.
- `api` connects only to `backend`, sharing Docker DNS hostname `api`.
- `api` **does not** mount Redis's data directory; only `redis` mounts `redis_data:/data`.
- All replicas share the same build/image reference and runtime environment while having distinct container IDs and hostnames.
- Healthchecks run **per container**, not once per service name.
- `cpus`, `mem_limit`, and `pids_limit` apply **per replica container** as supported by the target Docker Compose/Engine.

### 6.2. Why Omit `deploy.replicas: 3`?

This lab evaluates manual CLI scaling without mixing another replica-count source into the model. While some Compose versions read `deploy.replicas`, declaring one count in YAML and passing another via `--scale` introduces precedence/compatibility quirks. Keeping **replica count strictly in `up --scale api=N`** and a single service definition in YAML keeps the experiment clear.

### 6.3. Which Resources Do Not Multiply with the API?

| Component | Scaling API 1 → 3 | Notes |
|---|---|---|
| API containers | 1 becomes 3 | Each container gets its own identity and caps. |
| API image | Can remain **one image ID** | Does not build three distinct images. |
| Redis container | Remains 1 | Database is not scaled; can become a bottleneck. |
| Redis named volume | Remains one volume | Preserves counter per project; never run `down -v`. |
| Gateway container | Remains 1 | Needs reload to pick up upstream IPs in lab. |
| `backend` network | One logical project network | Gains more endpoint/container IPs. |
| Host port `8080` | Still one loopback binding | Only gateway publishes it. |
| Healthchecks | Three separate API probes | Gateway health does not replace per-API checks. |
| Physical host CPU/RAM | **Does not increase** | More containers just compete for existing hardware. |

### 6.4. Clear Model Limits

`cpus: 0.50` sets a CPU quota roughly equal to half a logical CPU **per API container** under load—not a hard reservation of half a dedicated core. `mem_limit: 128m` is a per-container hard memory cap; `pids_limit: 128` caps processes/tasks per Engine/cgroup rules.

Support for these fields varies across OS, Engine, and Compose versions; the lab verifies them via `docker inspect` instead of assuming `config --quiet` guarantees enforcement. On Docker Desktop, quotas also sit inside the VM's total resource budget.

### 6.5. `restart: "no"` in the Lab

We set restart policy `no` on the API so failures stay visible instead of silently looping. Production policies may differ alongside monitoring, health alerts, and orchestration. Even with `restart: always` or `unless-stopped`, Compose **never auto-scales extra replicas** under high CPU.

## 7. Writing the Request Distribution and Shared Redis State Test

File `tests/distribution.py`:

~~~python
from collections import Counter
from urllib.request import Request, urlopen
import json
import os

BASE = "http://gateway"
EXPECTED_REPLICAS = int(os.environ["EXPECTED_REPLICAS"])
EXPECTED_ENV = os.environ["EXPECTED_ENV"]
EXPECTED_RELEASE = os.environ["EXPECTED_RELEASE"]
REQUESTS = int(os.environ.get("REQUESTS", "60"))

if not 1 <= EXPECTED_REPLICAS <= 5:
    raise SystemExit("EXPECTED_REPLICAS must be in 1..5")
if not 10 <= REQUESTS <= 200:
    raise SystemExit("REQUESTS must be in 10..200")


def get_json(path):
    with urlopen(BASE + path, timeout=8) as response:
        assert response.status == 200
        return json.load(response)


def post_json(path):
    req = Request(BASE + path, data=b"", method="POST")
    with urlopen(req, timeout=8) as response:
        assert response.status == 200
        return json.load(response)


counts = Counter()

for _ in range(REQUESTS):
    data = get_json("/whoami")
    assert data["environment"] == EXPECTED_ENV, data
    assert data["release"] == EXPECTED_RELEASE, data
    counts[data["instance"]] += 1

before = get_json("/counter")["counter"]

write_instances = Counter()
for _ in range(5):
    response = post_json("/hit")
    write_instances[response["instance"]] += 1

after = get_json("/counter")["counter"]
assert after == before + 5, (before, after)

print("ROUTING_INSTANCES", json.dumps(dict(counts), sort_keys=True))
print("WRITE_INSTANCES", json.dumps(dict(write_instances), sort_keys=True))
print(f"REDIS_COUNTER before={before} after={after}")

if len(counts) != EXPECTED_REPLICAS:
    raise SystemExit(
        f"ROUTING_FAIL expected={EXPECTED_REPLICAS} observed={len(counts)}; "
        "check API health, gateway DNS/upstream and Nginx reload"
    )

print(f"DISTRIBUTION_PASS replicas={len(counts)} requests={REQUESTS}")
~~~

The probe checks three independent layers:

1. **Routing:** Sends 60 requests to `gateway` and counts unique container hostnames returned by `/whoami`. Scaling to three replicas passes only if **three distinct hostnames** answer—not if one backend absorbs all traffic.
2. **Release and environment:** Every response must match `release=lab-1` and `environment=lab`. A stale replica could produce three addresses while violating release consistency.
3. **Shared data:** `GET /counter`, five `POST /hit` calls, and `GET /counter` must increase by exactly 5. This verifies shared Redis state without assuming the counter starts at 0 if the volume persisted.

**Do not force an exact 20/60 split per backend.** Round-robin, DNS, keep-alive, and request timing can skew counts. The test requires **the expected count of distinct responding backends**, zero HTTP errors, matching version/env, and consistent counter updates.

**Limitations:** This probe does not measure availability mid-scale, does not prove linear throughput scaling, and does not verify Redis backups or API authentication. Those require dedicated checks.

## 8. Writing a Small, Bounded CPU Load Script with Stats

File `tests/load.py`:

~~~python
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.request import urlopen
import json
import math
import os
import time

BASE = "http://gateway"
TOTAL = int(os.environ.get("LOAD_REQUESTS", "40"))
CONCURRENCY = int(os.environ.get("LOAD_CONCURRENCY", "6"))
ITERATIONS = int(os.environ.get("CPU_ITERATIONS", "150000"))

if not 1 <= TOTAL <= 120:
    raise SystemExit("LOAD_REQUESTS must be 1..120")
if not 1 <= CONCURRENCY <= 8:
    raise SystemExit("LOAD_CONCURRENCY must be 1..8")
if not 1000 <= ITERATIONS <= 500000:
    raise SystemExit("CPU_ITERATIONS must be 1000..500000")


def one_request():
    started = time.perf_counter()
    with urlopen(
        f"{BASE}/cpu?iterations={ITERATIONS}", timeout=20
    ) as response:
        assert response.status == 200
        data = json.load(response)
    assert data["iterations"] == ITERATIONS
    return data["instance"], time.perf_counter() - started


started_all = time.perf_counter()
counts = Counter()
latencies = []

with ThreadPoolExecutor(max_workers=CONCURRENCY) as executor:
    jobs = [executor.submit(one_request) for _ in range(TOTAL)]
    for future in as_completed(jobs):
        instance, elapsed = future.result()
        counts[instance] += 1
        latencies.append(elapsed)

wall = time.perf_counter() - started_all
latencies.sort()
p95_index = max(0, math.ceil(0.95 * len(latencies)) - 1)

print(
    "LOAD_RESULT",
    f"requests={TOTAL}",
    f"concurrency={CONCURRENCY}",
    f"wall_seconds={wall:.3f}",
    f"rps={TOTAL / wall:.2f}",
    f"p95_seconds={latencies[p95_index]:.3f}",
)
print("LOAD_INSTANCES", json.dumps(dict(counts), sort_keys=True))
print("LOAD_PASS")
~~~

`/cpu` caps iterations at 500,000, while the tester caps requests at 120 and workers at 8. The exercise **does not** allocate unbounded RAM, spawn infinite threads, or intentionally OOM the host to verify memory limits.

This CPU load exists solely to observe `docker stats` and make relative comparisons. **Never treat the lab Python server's RPS as a production benchmark**: it depends on host cores, Docker Desktop VM overhead, CPU quotas, Redis, Nginx, cgroups, warm-up, and load generation.

## 9. Preflight with Docker Compose v2 and a Unified Helper

Commands below assume Bash on Linux/macOS/WSL inside `compose-api-replicas-lab`, with `compose.yaml`, `.env.lab`, API source, Nginx config, and both test scripts created.

### 9.1. Confirm the Right Daemon Before Running

~~~bash
docker context show
docker version
docker compose version
~~~

If the CLI points to a remote daemon, `127.0.0.1:8080` binds on **that daemon's host**, not automatically on your laptop. Never run scale/load tests on an unapproved production daemon.

### 9.2. Compose Wrapper Function

~~~bash
dc() {
  docker compose \
    -p scale-api-lab \
    --env-file .env.lab \
    -f compose.yaml \
    "$@"
}
~~~

Every command must share project name `scale-api-lab` and the same env source. If `scale-api-lab` already exists on a shared daemon, stop and check ownership rather than deleting volumes/containers just to start "fresh".

### 9.3. Validate the Effective Configuration

~~~bash
dc config -q
dc config --services
dc config --images
dc config --volumes
~~~

In `config`, verify:

- `api` has `build: ./api`, `image: scale-lab-api:local`, CPU 0.5, memory 128m, PIDs 128, and **no `container_name` or `ports`**.
- `gateway` publishes loopback 8080, mounts `nginx/default.conf`, and defines a healthcheck.
- `redis` has a named volume and healthcheck.
- `api` belongs to `backend`; `probe`/`load` use profile `tests`.
- No `deploy.replicas` conflicts with CLI `--scale`.

`config -q` validates only the model; it **does not prove containers exist, cgroups enforce limits, or the gateway load-balances**. Some CLIs include profiled services in `config --services`—do not assume they start by default.

## 10. Starting with One API Replica

### 10.1. Build and Up

~~~bash
dc up -d --build --scale api=1
dc ps -a
dc logs --timestamps --no-color --tail=80 redis api gateway
~~~

`--build` ensures the lab Dockerfile builds instead of reusing a stale local tag. Redis, Nginx, and Python images may pull on first run.

### 10.2. Helper to Wait for **Every** API Replica to Become Healthy

~~~bash
wait_api_healthy() {
  local wanted="$1"
  local deadline=$((SECONDS + 90))
  local -a ids
  local id status
  local all_ok

  while (( SECONDS < deadline )); do
    mapfile -t ids < <(dc ps -q api)

    if (( ${#ids[@]} == wanted )); then
      all_ok=1

      for id in "${ids[@]}"; do
        status="$(
          docker inspect -f \
            '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
            "$id"
        )" || {
          all_ok=0
          break
        }

        if [ "$status" != "healthy" ]; then
          all_ok=0
          break
        fi
      done

      if (( all_ok == 1 )); then
        echo "API_HEALTHY replicas=$wanted"
        return 0
      fi
    fi

    sleep 2
  done

  echo "TIMEOUT: API replicas not healthy" >&2
  dc ps -a
  dc logs --no-color --tail=100 api redis
  return 1
}
~~~

This function counts running API containers and checks `State.Health.Status` on **each container individually**, rather than assuming a healthy gateway proves all replicas are healthy.

~~~bash
wait_api_healthy 1

dc port gateway 80
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/whoami
curl -i http://127.0.0.1:8080/counter
~~~

`/whoami` returns the real container hostname, release `lab-1`, and environment `lab`. Never hardcode example hostnames in assertions.

### 10.3. Run `probe` Expecting One Replica

~~~bash
dc --profile tests run --rm -T \
  -e EXPECTED_REPLICAS=1 \
  probe
~~~

`run -e EXPECTED_REPLICAS=1` overrides **only the tester container's environment** for that invocation without altering API replica count, letting `.env.lab` stay static across scenarios.

Expect `DISTRIBUTION_PASS replicas=1 requests=60` and the Redis counter incremented by five. The test does not assume the counter starts at 0 if a volume persisted from earlier runs.

### 10.4. Record Initial Container IDs

~~~bash
api_before="$(dc ps -q api)"
redis_before="$(dc ps -q redis)"
gateway_before="$(dc ps -q gateway)"

printf 'api_before=%s\n' "$api_before"
printf 'redis_before=%s\n' "$redis_before"
printf 'gateway_before=%s\n' "$gateway_before"
~~~

At 1 replica, `api_before` is a single ID. After scaling to 3 replicas, `ps -q api` outputs multiple IDs that must be handled as a **list**.

## 11. Scaling from One to Three Replicas

### 11.1. Scale Up Containers

~~~bash
dc up -d --no-build --scale api=3
wait_api_healthy 3
dc ps -a
~~~

This reuses the already-built API image rather than building three images. Redis and gateway stay at one container each since nothing changed for them. Avoid adding `--force-recreate` just to scale, as that widens blast radius unnecessarily.

### 11.2. Count Container IDs and Image IDs

~~~bash
mapfile -t api_ids < <(dc ps -q api)

printf 'Running API replicas: %s\n' "${#api_ids[@]}"

for id in "${api_ids[@]}"; do
  docker inspect --format \
    '{{.Name}} id={{.Id}} image_id={{.Image}} created={{.Created}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
    "$id"
done
~~~

Expect three distinct container IDs, all `healthy`, sharing the same image ID. If a replica is missing or unhealthy, stop here and inspect `dc logs api`, `ps -a`, Docker events, and host resources.

### 11.3. Check Whether the Original API Container Was Retained

~~~bash
original_present=no
for id in "${api_ids[@]}"; do
  if [ "$id" = "$api_before" ]; then
    original_present=yes
  fi
done
echo "Original API container retained: $original_present"
~~~

Normally Compose keeps the existing replica and adds two new ones when image and config are unchanged. However, if the pipeline rebuilt/pulled, interpolated config changed, or `--force-recreate` ran, the original ID may rotate—trust observed container IDs over assumptions.

### 11.4. Host Port Still Belongs Solely to the Gateway

~~~bash
dc port gateway 80
~~~

`dc port api 8000` has no published host port in this lab. Each API binds container port 8000 **inside its own network namespace**, preventing host port collisions.

## 12. Nginx Must Refresh Its Upstream After Scaling

Nginx started when only one API existed, and `server api:8000` inside `upstream` normally resolves DNS on config load. Simply adding containers can leave the gateway **sending every request to the single old IP**.

Once `wait_api_healthy 3` succeeds:

~~~bash
dc exec -T gateway nginx -t
dc exec -T gateway nginx -s reload
dc logs --timestamps --no-color --tail=80 gateway
~~~

**If `nginx -t` fails, never reload.** Fix the config, read logs, and re-test. `nginx -t` does not prove all three backends are healthy; it only checks config loadability.

Docker's embedded DNS on user-defined networks typically returns multiple A records for a multi-replica service; when Nginx reloads and re-resolves, it can populate its backend pool with those addresses. Exact DNS/caching/upstream behavior still depends on versions, networks, and timing. **Always measure response distribution** rather than claiming "DNS exists, so it's balanced".

If `probe` still sees only one instance after reload, check:

1. Are all three API containers healthy and attached to `backend`?
2. Did the gateway reload **after** all three replicas were created and healthy?
3. Does `dc exec -T gateway nginx -T` show the expected upstream?
4. Do gateway logs report `host not found in upstream`, `connect() failed`, `no live upstreams`, or DNS errors?
5. Does a DNS query from inside the network return multiple addresses (using available tools)?
6. Does your Nginx version/upstream configuration support the discovery behavior expected?

Never mount the Docker socket into the gateway just to auto-discover replicas; that introduces severe Docker daemon privilege risk.

## 13. Proving the Gateway Routes Across All Three Replicas

Run:

~~~bash
dc --profile tests run --rm -T \
  -e EXPECTED_REPLICAS=3 \
  probe
~~~

**Illustrative** output (not executed here):

~~~text
ROUTING_INSTANCES {"api-A": 19, "api-B": 21, "api-C": 20}
WRITE_INSTANCES {"api-A": 2, "api-B": 2, "api-C": 1}
REDIS_COUNTER before=5 after=10
DISTRIBUTION_PASS replicas=3 requests=60
~~~

PASS conditions:

- Three distinct actual hostnames observed across 60 HTTP responses through the gateway.
- All responses report the expected release and environment.
- Five `POST /hit` calls increment the Redis counter by exactly five (with no external concurrent writers).
- Zero HTTP errors/timeouts during steady-state probing.

If only one hostname appears, **never lower `EXPECTED_REPLICAS=1` to force a green test**. That defeats the purpose of the lab. Diagnose DNS/upstreams, Nginx reload, and health instead.

Check state directly (without publishing Redis ports):

~~~bash
dc exec -T redis redis-cli GET hit_count
~~~

Because no session state sits in API RAM, any replica reads and increments the shared counter in Redis. Still, Redis remains a single data service and a single bottleneck/SPOF.

## 14. Verifying Resource Limits **Per API Container**

In `compose.yaml`, the API declares:

~~~yaml
services:
  api:
    cpus: 0.50
    mem_limit: 128m
    pids_limit: 128
~~~

These do not create a shared pool across the `api` service; they apply **per replica** as enforced by Docker Compose, the Engine, and cgroups.

### 14.1. Inspect Actual `HostConfig`

~~~bash
mapfile -t api_ids < <(dc ps -q api)

for id in "${api_ids[@]}"; do
  docker inspect --format \
    '{{.Name}} memory_bytes={{.HostConfig.Memory}} nanocpus={{.HostConfig.NanoCpus}} cpu_quota={{.HostConfig.CpuQuota}} cpu_period={{.HostConfig.CpuPeriod}} pids_limit={{.HostConfig.PidsLimit}} oom_killed={{.State.OOMKilled}}' \
    "$id"
done
~~~

Typically:

- `mem_limit: 128m` appears in bytes per Docker suffix conventions.
- `cpus: 0.50` appears in `NanoCpus` (approx. `500000000`) or `CpuQuota`/`CpuPeriod`, depending on implementation.
- `PidsLimit` reports `128`.
- `OOMKilled=false` at a point in time only means no OOM kill has occurred—it **does not prove** memory limits are enforced.

If all CPU quota fields read `0`/unset, inspect Compose/Engine versions, cgroup support, rootless limits, and platform constraints. Never assume YAML fields are enforced solely because `docker compose config -q` passed.

### 14.2. Observing Usage via Docker Stats

~~~bash
docker stats --no-stream "${api_ids[@]}"
~~~

`stats` reports point-in-time CPU%, memory usage/limit, PIDs, and I/O per container. An idle API snapshot reads near 0% CPU. To observe throttling and active resource usage, run the load script in another terminal and sample while it runs.

### 14.3. Nominal API Budget Scales with Replicas Without Adding Physical RAM

| Replicas | Total Nominal CPU Cap | Total Memory Hard Caps | Total Nominal PID Caps |
|---|---:|---:|---:|
| 1 | 0.5 CPU | 128 MiB | 128 |
| 2 | 1.0 CPU | 256 MiB | 256 |
| 3 | 1.5 CPU | 384 MiB | 384 |
| 4 | 2.0 CPU | 512 MiB | 512 |

These are **sums of per-container caps**, not actual usage, guaranteed reservations, or physical host capacity. Redis, Nginx, Docker Engine, the OS, and other processes are **excluded** from the table. `cpus: 0.50` caps a container's CPU time under contention; `mem_limit` can trigger OOM kills if usage exceeds the cgroup limit.

### 14.4. Do Not Assume Linear Throughput Scaling

Three replicas may not run three times faster because:

- The host may lack free CPU cores, causing containers to contend for the same cores.
- Python's GIL constrains CPU-bound concurrency inside **one process**, though separate container processes can run in parallel if CPU cores permit.
- Redis remains a single service; counter writes serialize through Redis.
- The single gateway has its own throughput and connection overhead.
- Connection reuse, request length, disk/network I/O, latency, and CPU throttling all affect throughput.
- `cpus` is a quota cap, not a guarantee of 0.5 CPU when the host is overloaded.

Never use a single throughput measurement as proof of production scalability.

## 15. Running Bounded Load and Observing Metrics

With three API replicas up and the gateway reloaded:

~~~bash
dc --profile tests run --rm -T load
~~~

In a second Bash terminal in the same lab (redefine `dc` there) while `load` is running:

~~~bash
mapfile -t api_ids < <(dc ps -q api)
docker stats --no-stream "${api_ids[@]}"
~~~

Sample load output:

~~~text
LOAD_RESULT requests=40 concurrency=6 wall_seconds=<measured> rps=<measured> p95_seconds=<measured>
LOAD_INSTANCES {"api-A": 13, "api-B": 14, "api-C": 13}
LOAD_PASS
~~~

Recorded figures **must come from your actual run**—never report placeholder numbers in CI reports. If the load job finishes too fast to catch with `stats`, repeat within the bounded caps without raising request counts or concurrency endlessly.

To compare 1 vs. 3 replicas meaningfully, hold the image, request count, iterations, concurrency, and background host load as steady as possible. Record:

| Metric | 1 Replica | 3 Replicas | Interpretation |
|---|---|---|---|
| Healthy API containers | 1 | 3 | Inspect each container |
| Unique backends via gateway | 1 | 3 | Probe after upstream update |
| RPS | Measured | Measured | Depends on host/Redis/gateway |
| p95 latency | Measured | Measured | Valid only for this bounded sample |
| Per-API CPU % | Snapshot | Snapshots | May reflect quota throttling |
| Per-API memory usage/limit | Snapshot | Snapshots | Consider cumulative container sum |
| Redis CPU/memory | Snapshot | Snapshot | Potential bottleneck |
| HTTP failures | Error count | Error count | High RPS means little with errors |

Never run load commands from a production host or multiply concurrency arbitrarily just to "prove 100% CPU".

## 16. CPU Throttling, OOM, and PID Limits: Reading the Signals

### CPU Throttling

`cpus: 0.50` caps each replica's CPU time quota. Under heavy CPU-bound work, the kernel throttles execution, raising latency. `docker stats` displays usage, not dedicated cgroup throttle counters; precise throttle analysis requires platform cgroup metrics and controlled experiments.

### Memory Hard Limit

`mem_limit: 128m` sets a cgroup memory limit via Docker Engine. Exceeding it lets the kernel OOM-kill the process; if a container is recreated/removed, the old container's `OOMKilled` flag may no longer exist to inspect. You do not need to force an OOM crash to learn this.

~~~bash
dc ps -a

for id in "${api_ids[@]}"; do
  docker inspect --format \
    '{{.Name}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
    "$id"
done

dc logs --timestamps --no-color --tail=120 api
~~~

Exit code `137` **does not automatically prove OOM**, as external `SIGKILL` produces the same exit code. Correlate `OOMKilled`, daemon/kernel logs, and failure timestamps.

### PID Limit

`pids_limit: 128` limits tasks/processes inside each container per host mechanics. Do not confuse this with "128 max HTTP requests": a server can reuse a thread/process pool across many requests, or one request can spawn multiple tasks.

### Reservations vs. Hard Caps

If using `mem_reservation` or `deploy.resources.reservations`, verify semantics and support in your exact Compose/Engine version. Reservations act as soft thresholds/hints depending on runtime—**never as `mem_limit`**, and they do not turn local Compose into a multi-host scheduler.

### What Never to Do

Never allocate unbounded RAM, never scale hundreds of containers on a shared host, never mount the Docker socket or set `--privileged` to bypass quota issues, and never disable monitoring. If a host saturates, stop the load test, reduce load within approved bounds, keep logs/metrics, and review host capacity.

## 17. Scaling Down from Three to One Replica and Handling Stale Upstreams

Scaling up is only half the operational story; systems must also **scale down** without losing data or routing requests to deleted containers.

### 17.1. Before Scaling Down

Record container IDs, the counter, and logs while running three replicas:

~~~bash
mapfile -t api_ids_before_down < <(dc ps -q api)
redis_id_before_down="$(dc ps -q redis)"
gateway_id_before_down="$(dc ps -q gateway)"

printf 'API before scale-down: %s\n' "${#api_ids_before_down[@]}"
curl -fsS http://127.0.0.1:8080/counter
dc logs --timestamps --no-color --tail=50 api gateway redis
~~~

These commands neither mutate nor delete data. Do not try to predict which replica index Compose keeps; Compose chooses which containers to remove per its orchestration rules.

### 17.2. Scale Back to One API Container

~~~bash
dc up -d --no-build --scale api=1
wait_api_healthy 1
dc ps -a
~~~

Then **reload the gateway to purge removed upstream IPs**:

~~~bash
dc exec -T gateway nginx -t
dc exec -T gateway nginx -s reload
~~~

If you scale down without reloading, Nginx's static upstream can retain deleted replica IPs, causing `502 Bad Gateway` or connection timeouts even though the remaining API is healthy.

### 17.3. Verify After Scale-Down

~~~bash
dc --profile tests run --rm -T \
  -e EXPECTED_REPLICAS=1 \
  probe

curl -fsS http://127.0.0.1:8080/counter

redis_id_after_down="$(dc ps -q redis)"
gateway_id_after_down="$(dc ps -q gateway)"

printf 'Redis ID unchanged? %s\n' \
  "$([ "$redis_id_before_down" = "$redis_id_after_down" ] && echo yes || echo no)"

printf 'Gateway ID unchanged? %s\n' \
  "$([ "$gateway_id_before_down" = "$gateway_id_after_down" ] && echo yes || echo no)"
~~~

**Expected:**

- `dc ps -q api` outputs one ID, and the API is healthy.
- Distribution `probe` observes one hostname and the counter continues incrementing from its existing value.
- Redis keeps `redis_data`; the gateway reloads its config in place, usually preserving its container ID.
- Redis and gateway container IDs typically stay unchanged when neither image nor config changed.
- Removed API replicas stop receiving new requests after a successful gateway reload, though **requests in flight during removal can fail**.

### 17.4. Draining Is Required for Long-Running Requests

`up --scale api=1` does not guarantee in-flight requests on removed containers finish cleanly. `stop_grace_period` only sets a wait window before forced kill; applications also need signal handling, readiness/draining states, and clean shutdown logic.

Production scale-down workflows require:

1. Marking target replicas out of rotation and stopping new request routing.
2. Waiting for in-flight requests to finish within a bounded window.
3. Updating service discovery / proxy backend pools.
4. Stopping containers with an appropriate grace period.
5. Monitoring 5xx rates, latency, and persistent state.

**This lab does not implement full traffic draining**; never use it to claim zero-downtime scale-downs.

## 18. Observing Divergence Between Replica Count and Routing

To see the risk of "scaled containers that the gateway ignores", in a **disposable lab** compare:

| Stage | Running/Healthy API Containers | Known Nginx Upstream | Routing Check |
|---|---:|---|---|
| After `--scale api=1` | 1 | Usually 1 IP | 1 unique instance |
| Right after `--scale api=3`, **before** reload | 3 | May still be 1 old IP | May still hit 1 instance |
| After `nginx -t` + reload | 3 | Up to 3 IPs if DNS returns all | Expect 3 instances |
| Right after scale down to 1, **before** reload | 1 | May still list 3 IPs | May see 502s |
| After scale-down reload | 1 | Expect 1 live IP | 1 instance |

"May" entries are **not pre-measured guarantees**. Exact symptoms vary by Nginx/Compose/DNS version, caching, and timing. The goal is **measuring and explaining**, not artificially forcing a 502 just to tick PASS.

**Safe practice:** Never scale up and down while serving real users. When inspecting transitional errors, capture bounded HTTP statuses and logs without load floods, then finish with a clean reload and verification.

## 19. Summarizing State and Volumes When Scaling API Replicas

### 19.1. A Stateless API Is an Architectural Choice

API instances report different `instance` IDs while returning the same Redis `counter`. That happens because state was externalized to a shared service—**not** because Compose syncs RAM across replicas.

If a web app manages login sessions:

- Storing sessions in per-replica RAM causes requests landing on other replicas to lose session state.
- Use a shared session store, signed/stateless tokens, or carefully governed sticky sessions.
- Sticky sessions **do not solve** inconsistent file data and do not automatically deliver HA.

### 19.2. Redis Remains One Container and One Volume

In the lab:

~~~yaml
services:
  redis:
    volumes:
      - redis_data:/data
~~~

Scaling the API to three **never** scales Redis to three. Redis AOF and the named volume keep the counter across API recreations and stack stop/start cycles as long as the volume is preserved. Still, a volume **is not a backup**; production needs Redis ACLs/auth, backups/restores, durability tuning, sizing, and potentially replication/failover.

An API can report healthy on Redis `PING` while real business queries fail. Design readiness probes around real dependencies rather than bare open TCP sockets.

### 19.3. Never Mount a Database Data Directory into Three API Containers

Anti-pattern:

~~~yaml
services:
  api:
    volumes:
      - db_files:/var/lib/postgresql/data
~~~

Running three API replicas as "three DB writers" sharing one raw data directory creates severe corruption risks. Database engines require a dedicated server managing their data directory and proper replication topologies to scale. **Scaling API replicas never safely scales a database.**

### 19.4. Named Volumes Follow the Compose Project

`redis_data` is typically named from `-p scale-api-lab`. Deploying later under a different project name creates another volume, making the counter look "lost" even though the old volume persists. Always record Docker context, `-p`, `-f` files, and env sources.

**Never use `down -v` as a default post-lab cleanup** when you want to verify counter continuity across lifecycles.

## 20. Scaling Does Not Mean Infinite Capacity or High Availability

### 20.1. One Host Remains a Single Point of Failure

All three API containers on one host share the same failure domain:

- Host power loss, disk failure, or Docker daemon crash.
- Nginx gateway or port-binding failure.
- Redis failure, OOM, or storage exhaustion.
- Host physical CPU/RAM exhaustion despite per-API caps.
- Bridge network, disk, or host kernel faults.
- Bad config/image deployments hitting all three replicas simultaneously.

Multiple replicas can reduce the impact of **a single API process crashing**, yet local Docker Compose cannot migrate replicas to another host if the machine goes down.

### 20.2. The Gateway Is a Single Routing Node

The gateway decides which backend handles traffic; if Nginx is misconfigured, unhealthy, or un-reloaded, healthy API replicas cannot serve clients.

Production setups require monitored reverse proxies/load balancers, automated service discovery, health-aware routing, and failover aligned with SLOs—none of which appear automatically from `--scale api=3`.

### 20.3. Never Rely Blindly on a Single CPU Threshold to Scale

Even when per-API CPU is high, adding replicas will not help if Redis or storage is the true bottleneck. Base capacity decisions on latency, throughput, error rates, resource metrics, bottleneck analysis, and host capacity limits.

## 21. Easily Confused Operational Commands and Blast Radius

| Command | What Does It Do? | Warning |
|---|---|---|
| `dc up -d --scale api=3` | Reconciles API service to 3 replicas plus dependencies | Does not auto-reload a running static Nginx upstream |
| `dc up -d --no-build --scale api=1` | Scales API down to 1 | Can drop in-flight requests on removed replicas |
| `dc restart api` | Restarts processes of existing API containers | Does not scale and does not apply new images/configs |
| `dc up -d --force-recreate api` | Recreates API containers in command scope | Causes downtime; Nginx may miss new IPs until reloaded |
| `dc up -d --no-recreate` | Keeps existing containers untouched | Will not apply image/env/config changes needing recreate |
| `dc ps -q api` | Outputs container IDs of service | Counting containers does not prove traffic distribution |
| `dc ps -a` | Shows exited and unhealthy containers too | Running does not equal healthy |
| `dc port gateway 80` | Checks gateway host port binding | Does not list API replica IPs/ports |
| `dc exec -T gateway nginx -s reload` | Reloads Nginx config/upstreams | Does not create or scale API containers |
| `docker stats --no-stream ...` | Point-in-time container resource snapshot | Not a full throughput benchmark |
| `dc --profile tests run --rm -T probe` | Runs one-off probe | Needs `-e EXPECTED_REPLICAS=N` to match current scale |
| `dc down` | Removes project containers/network, keeping named volumes by default | Takes stack offline; not zero-downtime |
| `dc down -v` | Can delete `redis_data` named volume | Never use to reset outside verified disposable labs |

### Managing Flags While Scaling

- If a Compose model sets `deploy.replicas` alongside CLI `--scale`, verify version precedence/support; this lab omits `deploy.replicas`.
- `--no-deps` skips starting dependencies when targeting a service; never use it if Redis is not yet running/healthy.
- `--force-recreate` replaces containers and changes IPs; static Nginx upstreams go stale even if replica count stays constant.
- `--wait` (where supported) helps wait for health, yet never replaces distribution probes or resource inspection.
- `restart: unless-stopped` governs process/container restarts, never scaling replicas or updating routers.

## 22. Sample Integration Test Script for Disposable CI

Each CI job needs a unique project name to avoid colliding on volumes, containers, and networks with other jobs. This script demonstrates a **1→3→1 scaling test**, preserving exit codes and capturing logs prior to cleanup. It is **optional** and not required during documentation translation.

Assumed file `ci/scale-check.sh`:

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

project="${1:-scale-ci-local}"

if [[ ! "$project" =~ ^[a-z][a-z0-9-]*$ ]]; then
  echo "Invalid project name" >&2
  exit 2
fi

mkdir -p artifacts

compose=(
  docker compose
  -p "$project"
  --env-file .env.lab
  -f compose.yaml
)

# Prevent concurrent jobs on the same daemon from overwriting one API image tag.
export API_TAG="${project}"

check_healthy() {
  local expected="$1"
  local attempt all_ok id status
  local -a ids

  for ((attempt=1; attempt<=45; attempt++)); do
    mapfile -t ids < <("${compose[@]}" ps -q api)

    if (( ${#ids[@]} == expected )); then
      all_ok=1

      for id in "${ids[@]}"; do
        status="$(
          docker inspect -f \
            '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
            "$id"
        )" || {
          all_ok=0
          break
        }

        if [ "$status" != "healthy" ]; then
          all_ok=0
          break
        fi
      done

      if (( all_ok == 1 )); then
        return 0
      fi
    fi

    sleep 2
  done

  echo "API health did not reach expected count=$expected" >&2
  return 1
}

finish() {
  local original_rc="$1"
  trap - EXIT

  if [ "$original_rc" -ne 0 ]; then
    "${compose[@]}" ps -a \
      > artifacts/failed-ps.txt 2>&1 || true
    "${compose[@]}" logs --no-color --timestamps --tail=200 \
      > artifacts/failed-logs.txt 2>&1 || true
  fi

  # Remove CI project containers/network while keeping volumes by default.
  "${compose[@]}" --profile tests down \
    > artifacts/cleanup.txt 2>&1 || true

  # Never mask the original failure with cleanup's exit code.
  exit "$original_rc"
}

trap 'finish "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"${compose[@]}" config -q \
  > artifacts/config-check.txt 2>&1

"${compose[@]}" up -d --build --scale api=1 \
  > artifacts/up-one.txt 2>&1
check_healthy 1

"${compose[@]}" --profile tests run --rm -T \
  -e EXPECTED_REPLICAS=1 probe \
  > artifacts/probe-one.txt 2>&1

"${compose[@]}" up -d --no-build --scale api=3 \
  > artifacts/up-three.txt 2>&1
check_healthy 3

"${compose[@]}" exec -T gateway nginx -t
"${compose[@]}" exec -T gateway nginx -s reload

"${compose[@]}" --profile tests run --rm -T \
  -e EXPECTED_REPLICAS=3 probe \
  > artifacts/probe-three.txt 2>&1

"${compose[@]}" up -d --no-build --scale api=1 \
  > artifacts/down-one.txt 2>&1
check_healthy 1

"${compose[@]}" exec -T gateway nginx -t
"${compose[@]}" exec -T gateway nginx -s reload

"${compose[@]}" --profile tests run --rm -T \
  -e EXPECTED_REPLICAS=1 probe \
  > artifacts/probe-after-down.txt 2>&1

cat artifacts/probe-one.txt
cat artifacts/probe-three.txt
cat artifacts/probe-after-down.txt

echo "SCALE_CHECK_PASS project=$project"
~~~

### Role of Each CI Check

| Step | Failure Caught |
|---|---|
| `config -q` | Invalid YAML or variable interpolation. |
| `up --build --scale api=1` | Image build or service startup failure. |
| `check_healthy 1` | Single API failed to become healthy within deadline. |
| `probe ... EXPECTED_REPLICAS=1` | Gateway routing, state, or release mismatch. |
| `up --scale api=3` | Failed to create enough containers. |
| `check_healthy 3` | One replica unhealthy despite group starting. |
| `nginx -t` + reload | Proxy failed to load updated upstreams. |
| `probe ... EXPECTED_REPLICAS=3` | Traffic not reaching all three backends or Redis counter error. |
| Scale-down and final probe | Stale IPs, routing errors, or lost state post-scale-down. |
| `trap EXIT` | Captures `ps/logs` on failure while preserving original exit code. |

### Adjustments Needed for Real CI

- **Unique, validated project names per job** (e.g., pipeline/run ID)—never default concurrent jobs to `scale-ci-local` on a shared daemon.
- `artifacts/` should live in an isolated workspace with proper permissions and retention; never dump secrets or full `docker inspect` outputs into public artifacts.
- Per-project `API_TAG` reduces local tag clashes, yet untrusted concurrent jobs still need **isolated runners/daemons**, not just different tags.
- The script uses `down` keeping named volumes to preserve data. For verified disposable CI projects with clear ownership, volume cleanup can run in a **separate approved step** after collecting evidence—never copy `down -v` into production.
- Script assumes Bash, Linux Docker Engine, and a Compose version supporting the lab's fields. Adjust scripts and models if runners use PowerShell or Windows containers.
- Avoid running heavy load generators as a default CI gate on shared runners; keep performance/capacity tests separate.
- `DISTRIBUTION_PASS` on one host does not prove HA or zero downtime.

## 23. Troubleshooting Matrix for Scaling, Routing, and Resources

| Symptom | Common Hypothesis | Verification Step |
|---|---|---|
| `--scale api=3` complains about `container_name` | API sets a fixed container name | Inspect `services.api.container_name` in config and remove it |
| Scaling API fails port bind | API publishes a fixed host port across replicas | Inspect `services.api.ports`; publish only gateway |
| `dc ps -q api` returns only 2 IDs | One replica failed/exited or hasn't started | `ps -a`, logs, events, image/build/resource limits |
| 3 APIs running yet 1 unhealthy | Redis/downstream error or `/healthz` failed | Inspect health logs, Redis health, API logs |
| 3 APIs healthy yet probe sees 1 hostname | Gateway un-reloaded or DNS/upstream lacks all IPs | `nginx -t`/reload, `nginx -T`, Docker DNS, gateway logs |
| Probe sees 2 hostnames when expecting 3 | One backend missing from upstream or errored | Health per ID, Nginx resolution, logs/request counts |
| `/whoami` reports inconsistent version/env | One replica uses stale image/config after partial recreate/pull | `docker inspect .Image` per ID, effective config, build artifact |
| Gateway returns 502 right after scale-down | Nginx cached upstream IP of removed replica | Reload after scale-down; inspect gateway logs |
| Gateway healthy yet distribution probe fails | Healthcheck only hits at least one backend | Never substitute gateway health for distribution tests |
| Counter increments unexpectedly | Concurrent writer in project, bad Redis state, or POST retry | Stop concurrent writers, check Redis logs, requests, project isolation |
| Counter lost after restart | Wrong project/volume, `down -v`, Redis persistence/volume fault | `-p`, `volume inspect`, Redis logs, backups |
| `docker stats` near 0% CPU | Idle or load job finished before snapshot | Run bounded load and sample mid-execution |
| `HostConfig.NanoCpus=0` | Engine uses `CpuQuota/CpuPeriod` or limit unsupported | Inspect all quota fields, Compose/Engine/cgroup versions |
| `mem_limit` set yet stats omit cap | Platform cgroup/rootless/daemon policy differences | Inspect `.HostConfig.Memory` and runtime cgroup |
| CPU/RPS didn't improve at 3 replicas | Host has few cores, Redis/gateway bottleneck, or tight quotas | Per-container metrics, host capacity, latency/error checks |
| PIDs climbing rapidly | App spawning excess threads/tasks or leaking | Stats PIDs, app logs, cgroup limit, concurrency |
| Container exited 137 | Possible OOM or external SIGKILL | `OOMKilled`, daemon/kernel events, logs |
| Load script times out | CPU quota, gateway timeout, host overload, or unready API | Reduce load, inspect p95/errors, CPU stats, service health |
| `docker compose exec gateway nginx -t` fails | Gateway not running or bad Nginx config | `ps -a`, logs, bind source/permissions |
| Docker Desktop differs from Linux host | VM resource caps, file sharing, cgroup version | Desktop settings, Docker context, Engine limits |
| CLI `--scale` conflicts with `deploy.replicas` | Two competing replica sources | Inspect model, CLI version, policy; keep one source |
| `run probe` expects 1 after scaling to 3 | Forgot `-e EXPECTED_REPLICAS=3` | Fix tester command; never lower assertion artificially |
| Tester cannot reach `localhost:8000` | `localhost` inside tester is the tester itself | Use `http://gateway` or service hostname on network |
| Requests hit only old container after recreate | Proxy upstream/IP cache stale | Reload/re-resolve; inspect Docker DNS/Nginx logs |

### Short Investigation Flow

~~~mermaid
flowchart TD
    A["Scale/probe failed"] --> B["Check Docker context and<br/>Compose project/files/env"]
    B --> C["docker compose config -q"]
    C --> D["ps -a and API container ID count"]
    D --> E{"N replicas healthy?"}
    E -->|No| F["API/Redis logs, inspect health,<br/>image and resource limits"]
    E -->|Yes| G["nginx -t + reload<br/>verify upstreams"]
    G --> H["Run distribution probe"]
    H --> I{"N unique instances?"}
    I -->|No| J["DNS/upstream, stale IP,<br/>cache, Nginx logs"]
    I -->|Yes| K["Inspect resource caps,<br/>bounded stats/load"]
    K --> L["Verify Redis counter,<br/>evidence, and lab-scoped PASS"]
~~~

Never start with `docker system prune` or `down -v`. Neither fixes DNS/upstream issues, and both risk data loss.

## 24. Anti-Patterns to Avoid

### A — Scaling an API with `container_name`

Fixed container names prevent Compose from running multiple instances under one name. Let Compose manage IDs and naming.

### B — Publishing the Same Host Port for Every Replica

Three APIs binding `8080:8000` collide. Only the gateway publishes a host port; APIs stay on the backend network.

### C — Scaling Containers and Assuming Load Balancing

The router may still cache a single old IP. Probe unique hostnames and refresh proxy DNS/upstreams.

### D — Using `depends_on` Instead of Readiness and Runtime Monitoring

`depends_on.condition: service_healthy` coordinates startup, **not** per-request routing or automatic removal of unhealthy backends from every proxy.

### E — Keeping Sessions/State in Replica RAM Expecting Consistency

Requests can hit another instance. Use stateless tokens or a shared state store; Compose never syncs process RAM across replicas.

### F — Mounting One DB Data Directory into Three API Containers

Attaching one database file volume to multiple API processes cannot replace database engines/replication and risks corruption.

### G — Assuming `cpus: 0.5` Reserves 0.5 Dedicated Physical CPU Per Container

This is usually a CPU quota, not a guaranteed reservation. Summed quotas can exceed physical host cores.

### H — Assuming `mem_limit: 128m` Is the Total Across Three Replicas

It is a **per-container** cap. Three replicas carry triple the nominal hard cap, excluding Redis and the gateway.

### I — Hammering the Host Until OOM Occurs

Unnecessary. Use `inspect` and bounded CPU load; perform failure injection strictly in authorized isolated/disposable labs.

### J — Using `restart api` to Scale Replicas or Roll Out New Images

`restart` neither scales nor reconciles image/config changes. Use the proper lifecycle command.

### K — Scaling on an Under-Provisioned Host

New replicas add host pressure, slowing Redis/gateway or degrading the whole stack. Capacity planning must include the entire stack.

### L — Disabling Healthchecks When a Replica Fails

A service group can be "running" while returning errors. Investigate API/Redis/limits instead of deleting probes to pass checks.

### M — Believing Compose Autoscales Automatically

The Compose CLI does not add replicas based on CPU/memory thresholds. Manual scaling changes only when an operator/pipeline invokes it.

### N — Running `down -v` Unconditionally for Cleanup

This can wipe the Redis named volume. Only delete disposable project volumes after verifying ownership and retention.

## 25. Integrated Lab Acceptance Matrix

| Item | Required Evidence | Criteria |
|---|---|---|
| Preflight | Docker context/Compose version, `config -q` | Correct lab daemon, valid model |
| Structure | Effective `compose.yaml` | No `container_name`/API host `ports`; right Redis volume & gateway port |
| Build | Docker build/up logs, API image ID | Image built, no secrets in build |
| 1-replica baseline | `ps -q`, health inspect | Exactly 1 API healthy |
| 1-replica routing | `DISTRIBUTION_PASS replicas=1` | Gateway requests match image/env |
| 3-replica scale | IDs, image IDs, health statuses | Exactly 3 healthy APIs, uniform image/version |
| Proxy update | `nginx -t` and reload/logs | Gateway loads config without upstream errors |
| 3-replica routing | `DISTRIBUTION_PASS replicas=3` | 3 unique hostnames; zero probe errors/timeouts |
| Shared Redis data | Counter before/after | Five POSTs increment counter by 5 across replicas |
| CPU cap | Engine inspect per API | 0.5 CPU / matching quota per ID |
| Memory cap | Engine inspect per API | `128m` limit reported per container |
| PID cap | Engine inspect per API | 128 tasks limit reported |
| Resource usage | `docker stats --no-stream` under load | Actual figures measured, not guessed from YAML |
| Bounded load | `LOAD_PASS` output | Requests/concurrency/iterations within guardrails |
| Scale-down | IDs/health + Nginx reload | Back to 1 healthy API, routing 1 unique hostname |
| Persistence | Redis counter post scale-down | Counter continues growing; no data reset |
| Diagnostics | Logs, DNS/health/mount/resource checks | Can diagnose probe failures accurately |
| Cleanup | `down` without `-v` per runbook | No volumes deleted outside scope |

**Condition for PASS:** Never cherry-pick a few "nice" output lines while ignoring routing errors or missing resource caps. If your platform lacks support for a limit field, record **NOT VERIFIED/UNSUPPORTED** instead of claiming PASS. Running commands against a real Docker runtime is the learner's/QA's responsibility in an authorized environment—not implied by reading this Markdown file.

## 26. Tiered Extension Exercises

### Exercise A — Prove the API Service Is Scalable

Remove any `container_name` and API host `ports` if accidentally added. Scale 1→3 and capture three container IDs via `ps -q api`.

**PASS:** Three distinct IDs, identical image ID, every container healthy.

### Exercise B — Distinguish Docker DNS from Routing

Scale the API to three without reloading Nginx yet. Record the `/whoami` histogram, then reload and measure again. Explain why container count does not guarantee refreshed upstreams.

**PASS:** Analysis grounded in real outputs, without claiming 502 or single-backend behavior happens identically across every Engine.

### Exercise C — Count Backends from Responses

Modify the probe to print a per-`instance` histogram **without hardcoding container hostnames** or requiring an exact uniform split.

**PASS:** 3 unique instances when scaled to three at steady state.

### Exercise D — Shared State vs. In-Memory State

Temporarily change `POST /hit` to use a global Python variable instead of Redis, observe counters diverging across replicas (only in a disposable lab copy), then restore Redis `INCR`.

**PASS:** Explains state divergence clearly; never ships the demo mutation to production.

### Exercise E — Compare Per-Container vs. Group Resource Caps

At 1, 2, and 3 replicas, record `.HostConfig.Memory`, `.NanoCpus`/`CpuQuota`/`CpuPeriod`, and `.PidsLimit` for every API container.

**PASS:** Never calls 128m the "service total"; records exact platform results.

### Exercise F — CPU Throttling and Host Capacity

Run the bounded load script at 1 and 3 replicas. Record RPS, p95 latency, CPU stats, and Redis metrics, and explain why throughput did not triple linearly.

**PASS:** Uses only real measurements without tweaking load randomly for prettier charts.

### Exercise G — Scale-Down Drill

Scale from three back to one replica, wait for healthy, reload Nginx, run the probe, and compare counters before/after.

**PASS:** One backend handles requests; Redis volume retains data.

### Exercise H — Resource Failure Investigation

Simulate a single exited API replica in a disposable environment (without forcing OOM), inspect `ps -a`, `logs`, `Health.Status`/exit code, and separate container failure from proxy failure.

**PASS:** Never assumes 137 always means OOM; never runs `down -v` to fix errors.

### Exercise I — Enable Soft Memory Reservations Thoughtfully

Check `mem_reservation` support in your Compose/Engine version, configure it cleanly without conflicting with hard limits, and inspect the result.

**PASS:** Distinguishes reservations from hard caps and notes platform limits.

### Exercise J — CI Deployment with Isolated Projects

Adapt `ci/scale-check.sh` on a disposable runner with per-job unique project names and an approved volume-cleanup strategy.

**PASS:** Jobs never corrupt another job's state; smoke failure exit codes stay intact.

### Exercise K — Advanced Dynamic Service Discovery

Propose updating the gateway automatically when replica IPs change (version-appropriate Nginx resolver/dynamic upstream or discovery-aware proxy), evaluate Docker socket permissions, and test continuous scaling.

**PASS:** Includes a method to verify multi-replica routing afterward; never exposes the Docker API to untrusted workloads.

### Exercise L — Sessions and Sticky Routing

Design an API with login sessions, explaining why Redis/a session store or stateless identity tokens are needed across multiple API replicas.

**PASS:** Never treats sticky routing as data synchronization or automatic HA.

### Exercise M — Moving to Multi-Host

One host crash takes down all three API replicas. Propose multi-host requirements: external load balancers, multi-host scheduling, data replication, secrets, distributed metrics, and network service discovery.

**PASS:** Recognizes Compose's single-host scope and never equates `--scale` with multi-host HA.

### Exercise N — Production Limit Sizing

Given measured host resources and target SLOs, budget resources across API, Redis, gateway, OS headroom, burst traffic, and maintenance.

**PASS:** Accounts for total API replicas without assuming adding replicas adds physical CPU/RAM.

### Exercise O — Healthy Gateway Yet Broken Routing

The gateway healthcheck needs only one healthy backend, yet traffic hits only one instance despite three scaled replicas. Classify the signals and propose acceptance gates.

**PASS:** Distinguishes service readiness, per-replica readiness, and request distribution.

### Exercise P — Preserving Data Across Cleanup

With a Redis counter populated, run standard `down`, then bring the stack back up (with the same `-p`) and verify the counter survives. Explain why `down -v` differs and is dangerous.

**PASS:** Never wipes real data during practice.

### Exercise Q — Test Expectations Do Not Auto-Scale

Set `EXPECTED_REPLICAS=3` in env without running `up --scale api=3`, then run `probe`. Why didn't Compose start extra containers? Then pass `run -e EXPECTED_REPLICAS=1` while one API runs.

**PASS:** Understands the difference between test assertions and desired replica count.

### Exercise R — Upgrading Images While Scaled

Update the API image / `APP_ENV` while three replicas run, observing container IDs and gateway DNS. Design a reload/health/smoke and Redis-safe rollback plan.

**PASS:** Never confuses `restart` with image/config recreation and never claims zero downtime.

## 27. Review Questions

1. Does `docker compose up -d --scale api=3` create three service definitions or three container instances?
2. Why does `container_name` prevent scaling the API?
3. Why can't three API containers bind the exact same fixed host port?
4. Why doesn't the API need a published host port when the gateway shares a user-defined network?
5. How does hostname `api` on a Docker network differ from `localhost`?
6. Why does DNS returning multiple A records not guarantee a client balances requests evenly?
7. What must a static Nginx upstream typically do after replica count changes?
8. Why doesn't `nginx -t` passing prove all three backends receive traffic?
9. How does `gateway healthy` differ from `three API replicas healthy`?
10. Why must the probe tally unique `instance`s instead of checking HTTP 200 alone?
11. Across 60 requests, must each replica receive exactly 20 requests?
12. Why check consistent release/env values across every API response?
13. Why does keeping the counter in Redis let all API replicas share state?
14. What breaks if each API stores sessions in a global Python variable?
15. Should you mount a single Postgres data volume into three API containers to "scale the database"?
16. Does Redis's named volume multiply with the API replica count?
17. Why is a named volume not a backup?
18. Does `EXPECTED_REPLICAS` affect the tester or Compose's desired replica count?
19. What does `docker compose ps -q api` prove, and what does it **not** prove?
20. When should you inspect `docker inspect .State.Health.Status` per container?
21. Is `cpus: 0.50` a per-container cap or a total across the service group?
22. Why do three replicas totaling 1.5 nominal CPU quotas not add physical cores to the host?
23. Does `mem_limit: 128m` across three APIs mean 128 MiB total?
24. Does `pids_limit: 128` mean at most 128 HTTP requests?
25. How does `mem_reservation` differ from `mem_limit`?
26. Is `docker stats --no-stream` a point-in-time measurement or proof of configured caps?
27. Why inspect both `NanoCpus` and `CpuQuota`/`CpuPeriod`?
28. Is exit code 137 alone enough to conclude OOM?
29. Why shouldn't you deliberately trigger OOM on a shared Docker daemon?
30. Why does adding replicas not guarantee triple throughput?
31. Why can Redis and Nginx become bottlenecks?
32. Why can scale-down trigger 502s even when one API remains healthy?
33. Does `stop_grace_period` automatically drain in-flight application requests?
34. Why does single-host Docker Compose not equal high availability?
35. Does `restart: unless-stopped` scale up replicas when CPU rises?
36. Why pin project names in labs/CI and watch the active Docker context?
37. How do `down` and `down -v` differ for the Redis volume lifecycle?
38. How can you tell whether a CI job failed at health, routing, or resource-cap verification?
39. What evidence suffices to report "1→3→1 scaling passed"?
40. If the routing test fails while all three APIs are healthy, what should you check next?

## 28. End-of-Lab Checklist and Handover Evidence

| Question | Evidence to Archive |
|---|---|
| Correct lab host/daemon and authorized permissions? | Docker context, Engine/Compose versions |
| Compose model supports scaling cleanly? | `config -q`, no API `container_name` or API host `ports` |
| Gateway port restricted to loopback? | `docker compose port gateway 80` |
| API/Redis isolated on internal network? | Effective `networks` and service DNS |
| All APIs run matching image/runtime config? | `docker inspect .Image`, release/env responses |
| Scaling 1→3 created exact container count? | `ps -q api`, health per container ID |
| Nginx reloaded after all 3 turned healthy? | `nginx -t`, reload command, gateway logs |
| Routing reached all 3 backends? | `ROUTING_INSTANCES` histogram and PASS |
| Shared Redis counter stayed consistent? | Counter before/after five POSTs |
| Per-container CPU quota enforced? | `HostConfig.NanoCpus` or quota/period |
| Per-container memory hard limit set? | `HostConfig.Memory` |
| Per-container PID limit set? | `HostConfig.PidsLimit` |
| Observed actual resource usage? | `docker stats --no-stream` during load |
| Load generator bounded by guardrails? | Capped requests/concurrency/iterations |
| Scaled down to 1 and reloaded gateway? | IDs, health, proxy reload logs |
| Final probe passes and Redis data intact? | 1-replica probe, counter continuity |
| Can explain stale IP / 502 failures? | Nginx/DNS/health diagnostic notes |
| Did not confuse extra replicas with multi-host HA? | Capacity/topology and SPOF analysis |
| No accidental named volume deletion? | Cleanup ran `down`, not `-v` |
| CI preserves test/health exit codes? | `trap` and post-failure logs |
| Documented experimental limits? | No claims of benchmark, zero-downtime, or production readiness |

## 29. Lab Conclusion

To **scale API replicas and verify routing alongside resource limits**, keep four layers distinct:

1. **Compose scaling:** An `api` service without `container_name` or fixed host port bindings can scale to N containers; `ps` and per-container health show whether N instances are truly running and ready.
2. **Gateway routing:** Docker service DNS and Nginx upstreams govern where traffic goes; after replica changes, this lab requires `nginx -t` and reload, then **counting unique `instance` IDs over HTTP** to prove the backend pool is used.
3. **Shared state:** API replicas never share raw DB files; Redis holds the counter on its own named volume. Scaling the API does not scale Redis or provide backups/HA.
4. **Resource controls:** `cpus`, `mem_limit`, and `pids_limit` apply **per container**; Engine `inspect` confirms caps while `stats` and bounded load observe usage. Adding containers creates neither physical CPU/RAM nor guaranteed linear throughput.

The exercise passes when you **prove all four layers with real output**, complete the 1→3→1 cycle without leaving the gateway pointing at stale IPs or wiping Redis data, and document limits on downtime, capacity, security, and single-host availability.
