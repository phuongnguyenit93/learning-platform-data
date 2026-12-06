# Limiting CPU, Memory, and Process Counts by Deployment Capability

In the **Scaling and Resources** chapter of the **DEVOPS_DOCKER_COMPOSE** module, Docker Compose does not just describe which containers to run; it also lets operators declare **resource budgets** for each service: how much CPU it can use at most, how much memory at most, and how many processes/threads it can spawn. These limits are very useful when building reproducible development or integration-testing stacks: a runaway data-processing task should not freeze a developer machine, a buggy worker should not spawn processes endlessly, and multiple replicas require calculating total capacity before scaling out.

However, **declaring limits in Compose YAML does not mean the kernel is enforcing them**. Actual enforcement depends on the Docker Compose CLI, Docker Engine, container type, rootless mode, Linux cgroups, Docker Desktop environment, or another deployment platform. For example, `cpus: "0.50"` caps a container's CPU budget when supported by the runtime, whereas `cpu_shares` is only a **relative weight during CPU contention**, not a hard cap. `mem_limit` is a memory boundary applied via the runtime mechanism; `mem_reservation` does not guarantee that amount of RAM is always reserved. `pids_limit` controls the number of Linux tasks created in the container/cgroup, not HTTP request count or Compose replica count.

This lesson walks through reading each setting accurately, verifying through **`docker compose config` → `docker inspect` → runtime cgroups → `docker stats`**, and practicing on a **Python API + PostgreSQL + controlled load probe** stack. The lab includes a network, named volume, secret, and healthchecks to show how resource limits affect a multi-container application. You will also learn how to pick safe limits, handle OOM/CPU throttling/process-creation failures, and avoid confusing replica scaling with single-container resources.

## 1. Three questions to answer before setting limits

CPU, memory, and PID limits do not provide the same kind of guarantee:

| Question | Config example | Meaning |
| --- | --- | --- |
| **Which hard limits should apply?** | `cpus: "0.50"`, `mem_limit: 192m`, `pids_limit: 64` | The runtime attempts to cap consumption per supported cgroup/Engine controls. |
| **Which priorities/soft targets are needed?** | `cpu_shares: 512`, `mem_reservation: 96m` | Influences priority or pressure handling; **not** equivalent to a hard quota. |
| **Does the target platform enforce them?** | Linux Engine + cgroup v2, Docker Desktop VM, rootless, Swarm… | Must inspect limits after creating the container and observe actual runtime behavior. |

Suppose you set 0.5 CPU and 192 MiB for an API. That **does not mean** the API always receives half a dedicated physical CPU core or has 192 MiB of RAM pre-reserved. A CPU quota sets an average runtime ceiling via scheduler/cgroup accounting; an overloaded host can still slow the app down. A memory limit sets a usage boundary; when the app cannot reclaim memory under pressure, it may be OOM-killed.

### Configuration and enforcement layers

~~~mermaid
flowchart TD
    Y["Compose YAML<br/>cpus / mem_limit / pids_limit"]
    C["docker compose config<br/>Parse and normalize model"]
    E["Docker Engine<br/>Create container and HostConfig"]
    K["Kernel / cgroups / runtime<br/>Enforce quota, memory, PIDs"]
    O["Observe application<br/>docker stats / inspect / logs"]
    Y --> C --> E --> K --> O
    C -.->|"Valid YAML alone is not enough"| O
    K --> P{"Are limits effective?"}
    P -->|"Yes"| T["Measure load and tune"]
    P -->|"No / unsure"| R["Check Engine, rootless, cgroups,<br/>and platform capabilities"]
~~~

**Do not mark a check as PASS just because `docker compose config -q` returns 0.** It validates how Compose parses YAML; it does not test raising memory to the limit, confirm kernel controllers are delegated, or prove another deployment environment applies the same rules.

## 2. CPU: quota, weight, and core pinning are three distinct mechanisms

### 2.1. Limiting CPU with `cpus`

Example:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    cpus: "0.50"
~~~

With supporting Docker Compose/Engine versions, `cpus: "0.50"` expresses a maximum budget equivalent to **0.5 CPU** for the container. A compute-bound process can experience **CPU throttling** once it consumes its quota within a kernel-managed period.

- `cpus: "1.0"`: equivalent to up to roughly one CPU by quota.
- `cpus: "2.0"`: can use up to the equivalent of two CPUs in total, provided the host/VM actually has the capacity and cgroups support it.
- `cpus: "0.25"`: a small budget, useful for observing throttling effects on a simple worker.

**Do not read this as "one dedicated physical core fraction."** A CPU quota is a runtime time ceiling, not an exclusive core reservation, not CPU pinning, and not a latency guarantee. A multi-threaded container can burst across cores briefly and then be throttled once its period quota is spent.

### 2.2. `cpu_shares` is only a relative weight

~~~yaml
services:
  api:
    cpu_shares: 512
~~~

`cpu_shares` defines relative priority when containers contend for CPU per runtime capabilities. It **does not prevent** a container from using more CPU when the host is idle.

For example, two containers with shares 512 and 1024 may receive CPU roughly proportionally when actively contending for the same resource. Actual ratios also depend on cgroup hierarchy, workloads, CPU affinity, and the scheduler; never assume an exact 1:2 split across every workload/host.

To enforce "a container must not average more than ~0.5 CPU," `cpus`/CPU quota fits better than `cpu_shares`. In environments needing fairness across services, both can be combined under an explicit policy, while still measuring results.

### 2.3. Other CPU parameters

Compose may support several related fields:

| Field | Role | Misconception to avoid |
| --- | --- | --- |
| `cpus` | Equivalent CPU limit | Not a number of exclusively allocated physical cores. |
| `cpu_shares` | Priority weight under CPU contention | Not a hard CPU cap. |
| `cpu_period` | CFS quota period in supported Linux setups | Requires scheduler understanding; don't tweak just for "speed." |
| `cpu_quota` | Total CPU time permitted per period | If used with `cpus`, avoid conflicting limits. |
| `cpuset` | Set of logical CPUs allowed to run on | Does not guarantee those CPUs are idle or exist on every host. |
| `deploy.resources.limits.cpus` | Limit declared under Deploy model | Support depends on platform/Compose implementation. |

Technical example illustrating the Linux CPU quota concept with an explicit period:

~~~yaml
services:
  api:
    cpu_period: 100000
    cpu_quota: 50000
~~~

This specifies roughly 50,000 CPU microseconds per 100,000-microsecond period where enforced by the runtime. **Do not put both this example and `cpus: "0.50"` in the main lab** to avoid maintaining two quota sources. For most dev/test stacks, `cpus` is clearer.

## 3. Memory: hard limit, soft reservation, and swap

### 3.1. `mem_limit`: memory limit

~~~yaml
services:
  api:
    mem_limit: 192m
~~~

`mem_limit` sets the container's memory limit via Docker Engine/cgroups when supported. When the application exceeds the threshold and the kernel cannot reclaim enough pages within the cgroup, processes may be **OOM-killed**, causing the container to exit or a child process to be killed.

Keep these distinctions clear:

- **Declaring a limit** does not mean that amount of RAM is pre-allocated to the container.
- **A process's RSS** does not always equal total cgroup-accounted memory, because page cache, memory-mapped files, and other components count as well.
- A service can be OOM-killed even if an earlier `docker stats` snapshot showed usage below the limit; brief spikes can happen between samples.
- If memory is capped too tightly, PostgreSQL, JVM, Node.js, or Python may start fine and fail only during real tasks.

Set memory limits based on **load testing, peaks, caches/buffers, and failure handling**, not just image size or idle consumption.

### 3.2. `mem_reservation`: not a hard limit or guaranteed RAM

~~~yaml
services:
  api:
    mem_limit: 192m
    mem_reservation: 96m
~~~

`mem_reservation` is a **soft reservation/soft limit** mechanism whose effect depends on the runtime and memory pressure. It does not guarantee the kernel "locks aside" 96 MiB for the API, nor does it force the API to stop at 96 MiB. The container can still use more than the reservation, up to the `mem_limit` hard cap.

Do not treat `mem_reservation` as an SLA for always-available RAM. In some orchestration platforms, reservations also feed into scheduling/admission control; understand that specific platform's mechanics instead of transferring assumptions from another environment.

### 3.3. `memswap_limit` and the effect of swap

In some Linux Engine configurations, memory limits pair with a **memory + swap** limit. Reference example:

~~~yaml
services:
  api:
    mem_limit: 192m
    memswap_limit: 384m
~~~

When supported and swap is enabled, `memswap_limit` usually represents **combined memory and swap** for the container—not 384 MiB of swap on top of 192 MiB of RAM. Enforcement depends on host/VM swap, cgroup controllers, and Docker version.

Do not rely on swap as a primary fix for memory leaks. Swap may prevent immediate crashes in some scenarios at the cost of high latency and unpredictable throughput. In test environments, you can test swap policies as needed, while measuring **latency and load tolerance** on the real application.

### 3.4. Watch out for OOM-kills and persistent data

An OOM-killed process typically **gets no chance to run graceful shutdown**. For APIs/workers, in-flight requests or jobs can be cut off; for databases, proper transactions/WAL/recovery are essential. Named volumes keep data already durably persisted per DB semantics, yet **do not automatically guarantee** in-RAM jobs retry or uncommitted writes survive.

Never try to fix an OOM by running `docker compose down --volumes`. That can wipe database data without solving the memory issue.

## 4. `pids_limit`: limits processes/threads, not request counts

On Linux, a container can spawn new processes via fork/exec or spawn threads. The PID cgroup controller limits the number of **tasks** accounted in the cgroup, typically covering both processes and threads.

~~~yaml
services:
  worker:
    pids_limit: 64
~~~

This limit helps contain runaway process/thread creation bugs (such as fork bombs), but understand its scope:

- **Not equivalent** to Compose `replicas`.
- **Not equivalent** to concurrent HTTP requests; an event-loop server can handle many requests with few threads, while a JVM can create many threads even under low request load.
- **Not** a general user-account limit; it applies per cgroup/container hierarchy and remains bounded by host limits.
- If an app tries to create more tasks at the limit, process/thread creation fails, commonly with errors like `Resource temporarily unavailable`.
- A container with multiple subprocesses, thread pools, database backends, or monitoring agents needs enough headroom. Setting `pids_limit: 8` on a complex system can trigger random failures.

An unlimited value such as `-1` may be accepted by some configs/runtimes, yet **does not remove host system limits**. This lab uses sensible finite numbers to learn observation without creating uncontrolled process floods.

## 5. Compose has two syntax groups for resource limits

### 5.1. Direct fields under `services`

For Docker Compose running standard containers, a clear declaration is:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    cpus: "0.50"
    mem_limit: 192m
    mem_reservation: 96m
    pids_limit: 64
~~~

This form is used throughout the lab because it is straightforward to read in the service model and cross-check against Docker Engine.

### 5.2. `deploy.resources` in the Compose Deploy Specification

Another way to express it:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    deploy:
      resources:
        limits:
          cpus: "0.50"
          memory: 192M
          pids: 64
        reservations:
          memory: 96M
~~~

This is a **separate example**; do not paste it on top of the main lab. `deploy.resources.limits` and `deploy.resources.reservations` express limits and reservations under the deploy structure.

**Caution on deployment capability:**

- The Compose Specification includes the Deploy Specification; **target deployment platforms may not support all deploy attributes**. Never claim every local Compose version ignores `deploy`, nor claim every implementation enforces them identically.
- On modern Docker Compose CLI versions, several `deploy.resources` values can map to Docker Engine container settings. **Inspect the result after container creation** rather than relying on folklore that "deploy is always ignored."
- With Docker Swarm, `docker stack deploy` and orchestrator resource limits have different scheduling/runtime behavior from local Compose. Do not use results from one CLI as proof for the other.
- If declaring both `mem_limit` and `deploy.resources.limits.memory`, or `cpus` and `deploy.resources.limits.cpus`, corresponding values **must be consistent** per Compose rules. A practical, reviewable convention is to **pick one primary style** for your target environment.
- Differences can exist on Windows containers, rootless, VMs, or systems lacking a controller. Always test on the target runtime.

### Choosing a configuration style

| Context | Approach |
| --- | --- |
| Local Docker Compose for Linux containers, CI runners on Docker Engine | Direct `cpus`/`mem_limit`/`pids_limit` can be used, then verified against Engine/cgroups. |
| Project standardized on `deploy.resources` | Stay consistent with project standards and verify enforcement on each platform. |
| Docker Swarm or another orchestrator | Follow that platform's limit/scheduling spec and deploy tools; do not extrapolate from local labs. |
| Docker Desktop on macOS/Windows | Limits act inside Docker's Linux VM; consider VM budget and file sharing. |
| Rootless Engine / controller-restricted hosts | Inspect `docker info`, cgroup delegation, Engine warnings, and actual cgroups. |

## 6. Multi-layer verification workflow

After declaring limits, check in order:

1. **Compose model:** `docker compose config -q` and `docker compose config` to verify syntax, interpolation, and service config.
2. **Engine config:** `docker inspect` on the container to check `HostConfig.Memory`, `HostConfig.NanoCpus`, `HostConfig.PidsLimit`, and related fields.
3. **Kernel/cgroups:** read actual quota/limit files inside the Linux container if mounted and accessible.
4. **Runtime measurement:** run a controlled workload; inspect `docker stats`, logs, and exit/OOM state.
5. **Application:** check latency, error rate, readiness, DB connection count, and business behavior.
6. **Deployment environment:** repeat on target CI/Engine rather than assuming parity with a laptop.

| Step | What it proves | What it does not prove |
| --- | --- | --- |
| `config` | Compose understands the declared configuration | That the kernel is enforcing memory/CPU/PID limits. |
| `inspect HostConfig` | Engine received the corresponding values | That load is sufficient to evaluate app behavior under limits. |
| `/sys/fs/cgroup/*` | Controller exposes quota/limit in that cgroup | That all real workloads will succeed. |
| `docker stats` | CPU, memory, and PIDs sample at observation time | Peaks between samples or definitive OOM cause. |
| App health/integration tests | Selected business flows work under the chosen load | Absolute safety in production. |

**Never substitute one layer for all the others.** For instance, `docker stats` may display a memory limit, yet without load testing and checking OOM behavior you still do not know how the app handles peaks.

## 7. Lab: API + PostgreSQL + controlled resource probe

Lab objectives:

- Run **`api`** with CPU/memory/PIDs limits, HTTP responses, and a healthcheck.
- Run **`db`** with its own limits, secret password, and persistent named volume.
- Use **`probe`** under the `tools` profile to generate bounded CPU load, allocate ~64 MiB of memory, or spawn a few short-lived processes **below limits**—no intentional fork bombs or OOMs.
- Observe declared limits, Engine-recorded values, and kernel-exposed cgroup values.
- Adjust limits, recreate, and re-measure; distinguish **per-container** limits from **stack-wide** budgets.

### 7.1. Project structure

~~~text
compose-resource-lab/
├── compose.yaml
├── .env
├── api/
│   └── app.py
├── probe/
│   └── probe.py
└── secrets/
    └── db_password.txt
~~~

Requires Docker Engine/Docker Desktop running Linux containers, Docker Compose CLI v2, and ability to pull `python:3.12-alpine` and `postgres:16-alpine`. Cgroup/controller layouts can differ across machines; if a field is unsupported by the platform, **record the limitation and warning** rather than forcing destructive commands to "prove" it.

`.env` file:

~~~dotenv
API_HOST_PORT=8080
~~~

This provides Compose interpolation for the host port. It is not automatically injected into containers as a runtime environment variable.

Create `secrets/db_password.txt` **specifically for the lab** with a strong non-empty single-line test password; never reuse real credentials and never commit to Git. You can add `secrets/` to the repository's `.gitignore`. Never print file contents in logs or reports.

### 7.2. Python API: simple endpoints and DB TCP check

Contents of `api/app.py`:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


API_NAME = os.environ.get("API_NAME", "resource-lab-api")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def database_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=2):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, body):
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/health":
            ready = database_tcp_ready()
            self.send_json(
                200 if ready else 503,
                {"status": "ok" if ready else "db_unreachable"},
            )
            return

        if path == "/info":
            self.send_json(200, {
                "api": API_NAME,
                "db_host": DB_HOST,
                "db_port": DB_PORT,
                "db_tcp_reachable": database_tcp_ready(),
            })
            return

        self.send_json(404, {"error": "not_found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("API ready on container port 8000", flush=True)
    server.serve_forever()
~~~

`/health` only checks TCP connectivity to the database. It **does not attempt SQL authentication with the password**, does not validate schemas, and does not replace real integration tests. The API reaches `db` on the `backend` Compose network; PostgreSQL does not need to be published to the host.

### 7.3. Python Probe: read cgroups and generate bounded load

Contents of `probe/probe.py`:

~~~python
import os
import subprocess
import sys
import time


MODE = os.environ.get("MODE", "info")


def read_cgroup(name):
    path = "/sys/fs/cgroup/" + name
    try:
        with open(path, "r", encoding="utf-8") as stream:
            return stream.read().strip()
    except OSError:
        return "(not available on this cgroup layout)"


def report():
    print("mode=" + MODE, flush=True)
    for key in (
        "cpu.max",
        "memory.max",
        "memory.current",
        "memory.events",
        "pids.max",
        "pids.current",
    ):
        print(key + "=" + read_cgroup(key), flush=True)


def cpu_test():
    deadline = time.monotonic() + 8
    value = 17
    while time.monotonic() < deadline:
        value = (value * 1103515245 + 12345) % 2147483647
    print("CPU test finished; checksum=" + str(value), flush=True)


def memory_test():
    chunks = []
    for _ in range(8):
        chunk = bytearray(8 * 1024 * 1024)
        for offset in range(0, len(chunk), 4096):
            chunk[offset] = 1
        chunks.append(chunk)
    print("Allocated/touched 64 MiB in short-lived probe", flush=True)
    time.sleep(5)
    print("memory.current=" + read_cgroup("memory.current"), flush=True)


def process_test():
    children = []
    try:
        for _ in range(6):
            children.append(
                subprocess.Popen([
                    sys.executable,
                    "-c",
                    "import time; time.sleep(5)",
                ])
            )
        print("Launched 6 short-lived child processes", flush=True)
        print("pids.current=" + read_cgroup("pids.current"), flush=True)
        for child in children:
            child.wait(timeout=10)
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


if __name__ == "__main__":
    report()

    if MODE == "info":
        print("No resource stress in info mode", flush=True)
    elif MODE == "cpu":
        cpu_test()
    elif MODE == "memory":
        memory_test()
    elif MODE == "processes":
        process_test()
    else:
        print("Unknown MODE; choose info/cpu/memory/processes",
              file=sys.stderr)
        sys.exit(2)

    print("Probe completed successfully", flush=True)
~~~

**Why is this test load relatively safe for a learning environment?**

- The CPU loop has an **8-second** deadline and does not run forever.
- The memory test allocates/touches **64 MiB** total, well below the probe's `mem_limit: 128m`; interpreter overhead still applies, so check actual limits and avoid running on severely resource-starved hosts.
- The process test spawns **6 child processes**, waits for them to exit, and cleans up, well below `pids_limit: 48`. It **does not attempt to spawn 48 or 480 processes**.
- `MODE=info` is the default, applying no stress when you just want to inspect cgroups.
- The script prints **metrics/quotas** without accessing or displaying the DB secret.

Paths like `/sys/fs/cgroup/cpu.max`, `memory.max`, and `pids.max` are **cgroup v2** examples. On cgroup v1 machines, controller files live under different paths such as `cpu.cfs_quota_us`, `memory.limit_in_bytes`, and `pids.max` inside per-controller trees. Seeing "not available" **does not automatically prove Compose ignored limits**; compare against Docker Engine/kernel layout.

### 7.4. `compose.yaml` for the lab

~~~yaml
name: resource-lab

services:
  db:
    image: postgres:16-alpine
    cpus: "1.0"
    mem_limit: 512m
    mem_reservation: 256m
    pids_limit: 128
    environment:
      POSTGRES_USER: "app"
      POSTGRES_DB: "appdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    stop_grace_period: 20s

  api:
    image: python:3.12-alpine
    init: true
    user: "10001:10001"
    working_dir: /app
    command: ["python", "-u", "/app/app.py"]
    cpus: "0.50"
    mem_limit: 192m
    mem_reservation: 96m
    pids_limit: 64
    environment:
      API_NAME: "resource-lab-api"
      DB_HOST: "db"
      DB_PORT: "5432"
    volumes:
      - ./api/app.py:/app/app.py:ro
    ports:
      - "127.0.0.1:${API_HOST_PORT:-8080}:8000"
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
    stop_grace_period: 15s

  probe:
    image: python:3.12-alpine
    profiles:
      - tools
    user: "10001:10001"
    working_dir: /work
    command: ["python", "-u", "/work/probe.py"]
    cpus: "0.30"
    mem_limit: 128m
    mem_reservation: 64m
    pids_limit: 48
    environment:
      MODE: "info"
    volumes:
      - ./probe/probe.py:/work/probe.py:ro
    networks:
      - backend
    restart: "no"

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Limits here are **per container**. When only `db` and `api` run, `probe` is not created because it is in the `tools` profile; the declared ceiling budget is `1.0 + 0.50 = 1.50` CPU equivalents and `512 + 192 = 704 MiB` memory, **not exclusively reserved resources**. When `probe` runs concurrently, configured ceilings add up to **1.80 CPU** and **832 MiB** memory, excluding Docker Engine, kernel, uncounted page cache, and other containers.

### 7.5. Role of each component in the stack

| Service | CPU cap | Memory hard limit | Memory reservation | PID limit | Purpose |
| --- | ---: | ---: | ---: | ---: | --- |
| `db` | 1.0 CPU | 512 MiB | 256 MiB | 128 | Persistent database, healthcheck, and secret. |
| `api` | 0.50 CPU | 192 MiB | 96 MiB | 64 | Non-root HTTP service, healthcheck, loopback publish. |
| `probe` | 0.30 CPU | 128 MiB | 64 MiB | 48 | Bounded test load, run only when profile is enabled. |

These are **illustrative values**, not production recommendations for every application. Real PostgreSQL may need more memory/PIDs depending on `shared_buffers`, connection counts, query plans, and maintenance tasks. An API with multiple workers/threads also has a different footprint from a tiny HTTP server.

**Limits are not pooled per service:** `db`, `api`, and `probe` share a network, yet each container gets its own limit enforced by the Engine. There is no "832 MiB pool" that Compose divides fairly across services. If the host runs low on RAM or CPU, containers still compete and can affect each other.

## 8. Preflight before running

Inside `compose-resource-lab`, verify:

~~~bash
test -f ./api/app.py
test -f ./probe/probe.py
test -s ./secrets/db_password.txt
docker compose version
docker compose --profile tools config -q
docker compose --profile tools config
~~~

In an interactive shell, a failing `test` command returns a non-zero exit code **without stopping the shell**; in CI, use `set -e`/exit-code checks so containers are not created when source files are missing.

Inspect the final Compose model:

- `cpus`, `mem_limit`, `mem_reservation`, and `pids_limit` appear on the right services.
- No accidental `deploy.resources` with **conflicting** values.
- `api` has healthcheck/`depends_on`, `DB_HOST=db`, and a loopback host port bind.
- `db` has its secret/file and named volume.
- `probe` only runs when the `tools` profile is enabled or explicitly targeted per Compose CLI rules.

Also check:

~~~bash
docker context show
docker info
~~~

`docker info` displays Engine, cgroup details, and warnings regarding resource management capabilities. Output can include environment info and endpoints; **do not post it verbatim in public** when using organizational machines/accounts.

When using a **remote Docker Engine**, `cpus`/`mem_limit` are enforced on **the machine running the Engine**, not necessarily the laptop where you type Compose commands. Bind-mounted source files must reside where the Engine can access them or use an appropriate sync/sharing mechanism.

## 9. Start API and database, inspect actual limits

~~~bash
docker compose up -d --wait db api
docker compose ps -a
docker compose logs --tail=60 db
docker compose logs --tail=60 api
~~~

When `--wait` is supported by the CLI, Compose waits for services to become running/healthy; otherwise run `docker compose up -d db api` and watch `ps`/`logs`. This starts the stack; **it does not prove quotas are enforced**.

Test the API from the host:

~~~bash
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/info
docker compose port api 8000
~~~

When healthy, `/info` returns something like:

~~~json
{
  "api": "resource-lab-api",
  "db_host": "db",
  "db_port": 5432,
  "db_tcp_reachable": true
}
~~~

If you changed `API_HOST_PORT`, use the actual host port. `db_tcp_reachable: true` is only a TCP probe; it does not prove PostgreSQL credentials or SQL privileges.

### 9.1. Inspect Docker Engine `HostConfig`

Retrieve container IDs from Compose:

~~~bash
docker compose ps -q api
docker compose ps -q db
~~~

Use the **actual ID** in `docker inspect` (replacing `<API_CONTAINER_ID>` with the value returned):

~~~bash
docker container inspect --format \
  'NanoCpus={{.HostConfig.NanoCpus}} Memory={{.HostConfig.Memory}} MemoryReservation={{.HostConfig.MemoryReservation}} PidsLimit={{.HostConfig.PidsLimit}}' \
  <API_CONTAINER_ID>
~~~

On Windows PowerShell, wrap the template in single quotes and pass the ID via a variable/value. `Memory` is normally expressed by the Engine in **bytes**; `NanoCpus` is in nano-CPUs—e.g., `0.50 CPU` corresponds to `500000000` nano-CPUs when the Engine uses this field. `PidsLimit` is the configured task limit. An Engine may express CPU limits via different quota/period fields; do not draw wrong conclusions from one JSON field if runtimes differ.

**Do not convert `192m` using decimal multiplication and expect an exact byte-for-byte string match without checking.** How Docker parses memory suffixes and what values the Engine uses depend on the parser/runtime. The goal here is confirming **values were passed at the expected scale**, then inspecting cgroups.

### 9.2. Inspect cgroups from inside the container

~~~bash
docker compose exec api sh -c 'cat /sys/fs/cgroup/cpu.max 2>/dev/null || true'
docker compose exec api sh -c 'cat /sys/fs/cgroup/memory.max 2>/dev/null || true'
docker compose exec api sh -c 'cat /sys/fs/cgroup/pids.max 2>/dev/null || true'
~~~

On **cgroup v2**, `cpu.max` typically looks like:

~~~text
50000 100000
~~~

meaning a CPU quota of 50,000 in a 100,000-microsecond period, equivalent to 0.5 CPU. Actual numbers may vary if the Engine uses a different period; the quota/period ratio is what matters. `memory.max` normally shows bytes or `max` if uncapped; `pids.max` shows a number or `max`.

If the files do not exist, do not jump to "limits have no effect." On **cgroup v1**, inspect the corresponding controller paths, such as `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `memory.limit_in_bytes`, and `pids.max` under the cgroup v1 hierarchy. With rootless or other container runtimes, mount structure and cgroup delegation can differ.

### 9.3. View `docker stats`

~~~bash
docker stats --no-stream
~~~

Columns typically include CPU %, memory usage/limit, network I/O, block I/O, and PIDs. Use this to observe containers once actually running.

Do not interpret CPU % as an identical absolute constant across machines. In Docker, CPU % reflects utilization scaled to logical CPU capacity and can exceed 100% if a container uses multiple CPU equivalents. When a single busy process is capped at `0.30 CPU`, CPU usage can approach roughly 30% **under suitable load/measurement**, though individual samples need not read exactly 30.0%.

## 10. Run the probe: four safe observation scenarios

The `probe` service has profile `tools` and runs once. You do not need an infinite loop process to "test limits." Each command below creates a temporary container, runs `probe.py`, and removes it with `--rm`.

### 10.1. View cgroup configuration only

~~~bash
docker compose --profile tools run --rm probe
~~~

Output may look like:

~~~text
mode=info
cpu.max=30000 100000
memory.max=134217728
memory.current=...
memory.events=...
pids.max=48
pids.current=...
No resource stress in info mode
Probe completed successfully
~~~

This is an **example on cgroup v2 when limits are enforced**. Output can look completely different on cgroup v1, rootless, or an Engine without controller support. Record what you observe rather than altering kernel/host settings carelessly.

### 10.2. Test CPU quota with bounded load

In **Terminal A**, run:

~~~bash
docker compose --profile tools run --rm -e MODE=cpu probe
~~~

For about 8 seconds the script runs a continuous compute loop. In **Terminal B**, watch while the probe is still running:

~~~bash
docker stats --no-stream
~~~

Under `cpus: "0.30"`, the probe can experience CPU throttling and CPU % typically stays lower than a process free to use an entire logical CPU, though exact numbers depend on host, sampling, and cgroup behavior. For deeper cgroup v2 inspection, check `cpu.stat`, especially throttling counters such as `nr_throttled` and `throttled_usec` when provided by the kernel.

**Never set quota to `0.01` or run infinite stress loops** on hosts doing important work. The purpose is observing the mechanism, not precision cross-platform throughput benchmarking.

### 10.3. Observe memory below the limit

~~~bash
docker compose --profile tools run --rm -e MODE=memory probe
~~~

The script allocates and touches 64 MiB, sleeps 5 seconds, and prints `memory.current` on cgroup v2. In another terminal, watch `docker stats` while it runs.

In the lab, the probe's hard limit is 128 MiB. With low interpreter/runtime overhead, total memory can stay below the limit. However, this outcome **is not guaranteed** if a Docker Desktop VM is low on RAM, platform accounting differs, or the container incurs extra overhead. If you see signs of resource exhaustion, **stop the test and raise limits sensibly** instead of forcing an OOM.

`mem_reservation: 64m` does not stop the test from allocating more than 64 MiB as long as it stays below the hard limit and the runtime allows it. That is practical proof distinguishing **soft reservation** from **hard limit**.

### 10.4. Observe PID count without creating a process flood

~~~bash
docker compose --profile tools run --rm -e MODE=processes probe
~~~

The script spawns at most **6 child processes** for a few seconds, prints `pids.current`, and waits for them to exit. Total PIDs exceed 6 because of the main Python process and any other tasks in the cgroup.

`pids_limit: 48` is a protective ceiling, **not a target to hit by spawning 48 processes**. Never test fork bombs, `while :; do ... & done`, or unbounded process stress payloads just to verify a limit. You can verify PID configuration via `inspect`/`pids.max` without starving the machine of processes.

### 10.5. Distinguish test errors from platform differences

If `docker compose run --rm probe` succeeds yet `cpu.max` prints "not available," you may be on cgroup v1 or a different mount layout; do not alter the script to read forbidden host files. If `docker compose run` fails to create the container due to mount permissions or unsupported resource options, read **the Engine/Compose error** and check configuration/platform support instead of blaming Python logic.

## 11. Scaling changes the total budget, not each replica's limit

Compose can replicate a service, for example:

~~~bash
docker compose up -d --scale worker=3
~~~

This command is **illustrative only** for a scalable `worker` service; the main lab **does not declare a `worker` service**. Replica count alters total host demand even though each replica's individual limit stays fixed.

Suppose a worker service has:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    cpus: "0.50"
    mem_limit: 256m
    pids_limit: 80
    networks:
      - backend
~~~

When scaled to 3 replicas, the combined declared ceilings become:

| Resource | Per replica | 3 replicas |
| --- | ---: | ---: |
| CPU quota | 0.50 CPU | 1.50 CPU |
| Memory hard limit | 256 MiB | 768 MiB |
| PID limit | 80 | 240 max tasks summing across cgroups |
| IP address | One endpoint/container | Each replica gets its own endpoint |

**Do not treat these sums as guaranteed reserved allocations.** The host still has to run the database, API, Docker Engine, and OS; the scheduler may make replicas compete for finite CPU capacity. Also never assume adding replicas scales throughput linearly: database connection pools, lock contention, broker partitions, storage I/O, and networking can become bottlenecks.

### Warning about `ports` when scaling the API

The lab's `api` publishes a fixed `127.0.0.1:8080:8000`. If you try:

~~~bash
docker compose up -d --scale api=2
~~~

two replicas cannot simultaneously bind the same **host IP + host port 8080** in the usual way; Compose/Engine will report a port collision. To scale an HTTP service:

- Remove fixed host ports from individual replicas and place a dedicated **reverse proxy/load balancer** publishing a single port.
- Use routing/service discovery suitable for the platform.
- Ensure the application is stateless or has an appropriate session store/shared storage; never assume each replica owns an independent database.
- Verify healthchecks/readiness and graceful shutdown during scale up/down.
- Budget **total CPU/memory/PIDs and connection counts** before increasing replicas.

**Resource limits and scaling are two orthogonal axes:** limits protect each container; scaling changes container count. Both must be evaluated alongside dependencies.

## 12. Rootless, Docker Desktop, and platform differences

### 12.1. Docker Desktop runs inside Linux VM capacity

On macOS/Windows running Docker Desktop in Linux containers mode, actual CPU/memory comes from the associated Linux VM/WSL environment. A container with `mem_limit: 512m` cannot exceed the VM budget allocated to Desktop.

For example, if the VM only has 2 GiB for Docker and multiple containers hit peak memory together, the host/laptop/VM can run short of memory even when **no individual container exceeds its limit**. Memory limits are not a stack-wide load-balancing mechanism. Compare both the VM budget and total project load.

### 12.2. Rootless Engine and cgroup delegation

Rootless Docker reduces daemon privileges, yet enforcing cgroup CPU/memory/PIDs limits depends on the host kernel, cgroup version, and whether controllers are delegated to the user by systemd/the cgroup manager. A field may parse in the CLI yet fail to take effect if the controller is unavailable.

Check:

~~~bash
docker info
docker compose config
docker compose ps -a
~~~

Then cross-check `docker inspect` and actual cgroups. Read any warnings about `cgroup`/`memory`/`swap`. Never alter controller permissions or host systemd settings on someone else's managed machine just to "follow a lesson"; request proper configuration from an administrator.

### 12.3. Linux containers differ from Windows containers

`cpus`, `mem_limit`, and `pids_limit` in this lesson are explained for **Linux Engine/cgroups**. Windows containers have different resource-limiting mechanisms, process isolation, and runtime constraints; never check `/sys/fs/cgroup` to verify Windows containers.

Kubernetes/Swarm or cloud platforms also add their own admission/scheduling, requests/limits, eviction, and policies. This lesson does not claim all platforms accept identical YAML or enforce it identically to local Docker Compose.

## 13. Symptoms when limits are too tight

### CPU quota too low

- HTTP latency rises under load while the service stays healthy at low request rates.
- Healthchecks begin timing out even though CPU is not "erroring."
- Workers drain backlogs more slowly and queues can build up.
- `cpu.stat` shows rising throttling time on cgroup v2, or `docker stats` shows CPU usage pinned when the workload wants to run continuously.

**Remediation:** measure latency/throughput and throttling, cut per-task CPU cost, tune concurrency, or raise `cpus` within the host budget. Do not blindly bump CPU quota if the real bottleneck is database I/O.

### Memory too low

- Processes are killed abruptly; container exit code is often 137 on SIGKILL.
- `State.OOMKilled` in `docker inspect` may show Docker recorded an OOM; read alongside logs and memory events because exit 137 **does not guarantee OOM**.
- API/DB restarts repeatedly; clients see connection resets.
- Workloads may pass while idle yet fail under load tests or migrations.

**Remediation:** measure peak memory, hunt for leaks or oversized data structures, bound batches/concurrency, account for overhead, and raise the hard limit sensibly. For databases, never delete data volumes. For stateful apps, ensure crash recovery and transaction consistency.

### PID limit too low

- Apps cannot spawn threads/processes; logs show `fork: Resource temporarily unavailable`, `can't start new thread`, or similar driver errors.
- Python/Java/Node worker pools, PostgreSQL backend processes, or supervisors fail to initialize enough child tasks.
- Healthchecks may fail because they cannot spawn the check subprocess, even while the main process is alive.

**Remediation:** measure `pids.current` and thread/worker pool sizes, inspect per-container and system limits (`ulimit`, host PIDs, parent cgroups), and choose a `pids_limit` with headroom. Never use `pids_limit` as a substitute for application concurrency limits.

## 14. Inspect the right layer when containers fail

An investigation sequence:

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose logs --tail=100 api
docker compose logs --tail=100 db
docker stats --no-stream
docker compose ps -q api
docker compose ps -q db
~~~

If the container still exists:

~~~bash
docker container inspect <CONTAINER_ID>
~~~

In the JSON output, check fields such as `HostConfig.Memory`, `HostConfig.MemoryReservation`, `HostConfig.NanoCpus`, `HostConfig.PidsLimit`, `State.ExitCode`, and `State.OOMKilled`. **Do not rely on a single field to draw conclusions**, especially if the container was stopped manually, exceeded its stop timeout, or hit host-level OOM.

| Symptom | Common misconception | Check/fix |
| --- | --- | --- |
| `config -q` passes yet no memory limit at runtime | Treating YAML parsing as enforcement | Check `inspect HostConfig`, cgroups, and Engine warnings. |
| `cpu_shares: 512` yet app uses lots of CPU when host is idle | Thinking shares are a hard cap | Use `cpus`/quota if a hard ceiling is needed. |
| `cpus: 0.5` yet request latency stays high | Thinking CPU quota guarantees performance | Measure throttling, host contention, DB I/O, timeouts. |
| `mem_reservation: 96m` yet process uses 150 MiB | Thinking reservation is a hard limit | Distinguish soft reservation from `mem_limit`. |
| `mem_limit` set yet app still gets OOM-killed | Thinking the limit prevents app crashes | Hard limits trigger kills when exceeded; measure peaks and fix leaks. |
| Exit 137 immediately blamed on memory | Exit 137 can also come from other SIGKILLs | Check `OOMKilled`, `memory.events`, logs, and stop actions. |
| Container fails to spawn threads/processes | Blaming CPU only | Check `pids_limit`/`pids.current`, `ulimit`, and thread pools. |
| `pids.max` missing at example path | Thinking Compose ignores PID limits | Check cgroup v1/v2 and controller mount layout. |
| Docker Desktop gets few resources despite abundant host RAM | Forgetting the VM budget | Inspect Desktop/WSL settings and total load. |
| Rootless accepts YAML yet quotas do not apply | Overlooking controller delegation | Check `docker info`, cgroups, runtime permissions. |
| Scaling API to 2 throws port conflict | Sharing a fixed published host port | Use a proxy/load balancer or adjust publishing strategy. |
| Scaling to 3 workers slows down DB | Counting only CPU/memory, forgetting DB connections | Adjust pools, concurrency, DB sizing, and replica caps. |
| Healthcheck fails when CPU is too low | Assuming endpoint logic is always broken | Inspect CPU time, health timeouts, and load. |
| DB loses data after test cleanup | Running `down --volumes` to "fix" resources | Restore backups if any; design cleanup not to delete data. |
| Worker memory is low yet host runs out of RAM | Per-container limits do not equal host-wide admission control | Sum peaks, reserve headroom for OS/Engine and other projects. |

## 15. Choosing limits using observation and headroom

A practical selection process:

1. **Measure baseline:** start the stack and observe CPU/memory/PIDs while idle and under normal load.
2. **Measure expected load:** run workloads matching real patterns (request concurrency, batch sizes, connection counts, processing times).
3. **Measure peaks/tails:** track p95/p99 latency, peak memory, and peak PIDs—not just one `docker stats` snapshot.
4. **Set safe limits:** memory hard limit must cover peaks with headroom; PID limit must cover thread/process pools plus controlled bursts; CPU cap must align with target throughput/latency.
5. **Test failure paths:** timeouts, dependency restarts, OOM recovery (simulated in an authorized isolated environment), PID exhaustion handling, and graceful shutdown.
6. **Sum across scale:** add per-replica limits plus database, broker, proxy, and OS/VM resources; verify the host/cluster actually has capacity.
7. **Verify on target environment:** real CLI/Engine/cgroups, especially rootless, Desktop, CI runners, or orchestrators.
8. **Monitor and tune:** limits are a starting point, not a permanent "set and forget" configuration.

### Decision example

Suppose testing shows the API normally uses 80 MiB, peaks at 140 MiB, and runs 10–25 thread/process tasks. `mem_limit: 192m` and `pids_limit: 64` **might** be an initial trial point for a small API service, provided there is headroom if traffic grows, the runtime spawns more threads, or code changes. If the API OOMs at a 210 MiB peak, the fix could be **optimizing buffers/concurrency** or raising the limit in balance with the host budget—not disabling all limits.

For databases, raising `mem_limit` requires reviewing `shared_buffers`, caching, and query workloads. Some Java or Node apps have separate heap settings; a container hard limit does not automatically tune the app's heap/GC. PID limits must also match runtime thread pools.

**Do not treat lab numbers as production defaults.** They are chosen so learners can observe mechanisms in a small environment.

## 16. Testing config changes and keeping data safe

To raise API memory in the lab from 192 MiB to 256 MiB, edit only:

~~~yaml
services:
  api:
    mem_limit: 256m
~~~

This is **the snippet to change in the existing file**, not a complete new Compose file. Then verify:

~~~bash
docker compose config -q
docker compose config
docker compose up -d api
docker compose ps -a
docker compose ps -q api
~~~

When effective values change, Compose recreates the container so the Engine applies the new limits. **`docker compose restart api` is not guaranteed to apply changes in Compose YAML**; it typically restarts the already-created container with its old `HostConfig`. Verify the ID, `HostConfig`, and cgroups after `up`.

### Preserving the DB named volume

In the lab:

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=resource-lab"
~~~

`down` stops/removes project containers and networks per default scope while **not deleting the `db_data` named volume**. Calling `down --volumes` can delete the volume and wipe PostgreSQL data—something never needed when tuning API CPU/memory/PIDs.

### Watch out for resource limit changes in CI

If a pipeline uses the same Compose file on laptops and runners, a ceiling that fits one machine may be too high or too low on another. With multiple environment-specific Compose files, inspect the **merged model** using the exact `-f` order and variable interpolation. An override changing only `mem_limit` keeps `cpus`/`pids_limit` from the base file per Compose merge rules; never assume omitting a key in an override removes it.

When CI runs multiple jobs in parallel, use **distinct project names**, skip unnecessary published ports, and budget the full runner host. Resource limits do not replace project isolation and cleanup.

## 17. Practice exercises

**Exercise 1 — Hard vs. soft.** Compare `cpus`, `cpu_shares`, `mem_limit`, `mem_reservation`, and `pids_limit`. Which set ceilings, and which only convey priority or soft reservation?

**Exercise 2 — Reading the budget.** Using the lab's `db`, `api`, and `probe` table, calculate total CPU quota and memory hard limits both without `probe` and with `probe` running concurrently. Why are those totals not pre-reserved RAM/CPU?

**Exercise 3 — Build the lab.** Create `compose.yaml`, `api/app.py`, `probe/probe.py`, and the secret file. Run `docker compose --profile tools config -q`, `up -d --wait db api`, and call `/info` from the host.

**Exercise 4 — Verify via Engine.** Get the API container ID and use `docker inspect` to read `HostConfig.Memory`, `NanoCpus`, and `PidsLimit`. Which values correspond to `192m`, `0.50 CPU`, and `64 tasks`?

**Exercise 5 — Read cgroup v2.** Inside the API container, inspect `cpu.max`, `memory.max`, and `pids.max`. On cgroup v1 where v2 files are absent, which controllers would you inspect instead of concluding no limit exists?

**Exercise 6 — CPU load test.** Run `probe` with `MODE=cpu` in one terminal and `docker stats` in another. Compare `cpus: "0.30"` against CPU usage; explain why stats samples do not always read exactly 30.0%.

**Exercise 7 — Memory reservation.** Run `probe` with `MODE=memory` and watch `memory.current`. Why can it exceed the `64m` reservation while remaining under the `128m` hard limit?

**Exercise 8 — PID count.** Run `probe` with `MODE=processes` and watch `pids.current`. Why does this number not match the exact count of child processes spawned? Why should you not run a fork bomb to hit `pids_limit`?

**Exercise 9 — CPU shares.** Suppose the API has `cpu_shares: 512` and no hard quota. When the host is idle, can it use more than 0.5 CPU? When do shares take effect?

**Exercise 10 — Change memory limit.** Change `api.mem_limit` to `256m`, run `up -d api`, and check `HostConfig`. Why is `restart api` alone not a reliable way to apply the change?

**Exercise 11 — OOM and exit codes.** A container exits with 137. List the evidence to gather before concluding OOM, and explain why a `SIGKILL`ed process cannot perform graceful cleanup.

**Exercise 12 — Scaling and ports.** If scaling the API to 2 replicas while each publishes `127.0.0.1:8080:8000`, what error can occur? Design a proxy publishing a single port in front of multiple replicas.

**Exercise 13 — Rootless/Desktop.** A YAML works on Docker Desktop, yet `pids.max` does not match expectations on rootless Linux. List the layers to inspect: CLI, Engine, cgroup version, controller delegation, mounts, and runtime user.

**Exercise 14 — Deploy syntax.** Express the same `0.50 CPU`, `192 MiB memory`, and `64 PIDs` requirements using `deploy.resources.limits` on a supported platform. Why must you still verify at runtime, and why should you not declare two conflicting sets of values?

**Exercise 15 — CI scenario.** Design a workflow checking the Compose model, startup/health, bounded workload, `docker stats`/inspect, log collection, cleanup, and safe preservation of named volumes. How would you size the runner budget when running three jobs concurrently?

**Exercise 16 — Tuning by p95/p99.** The API is healthy when idle yet times out as request concurrency grows. Propose how to distinguish CPU throttling, memory pressure, PID exhaustion, and a database bottleneck before raising resource limits.

**Exercise 17 — Background jobs.** A worker uses 20 threads while idle but rises to 80 threads under load. Is `pids_limit: 32` appropriate? How would you measure demand, bound concurrency, and select headroom?

**Exercise 18 — Data stewardship.** While adjusting the API's `mem_limit`, a teammate suggests running `docker compose down --volumes` to "clean the environment." Explain why this is unnecessary and risks losing PostgreSQL data.

**Success criteria:** you read and apply `cpus`/`cpu_shares`, `mem_limit`/`mem_reservation`, and `pids_limit` accurately; distinguish hard limits from priority/soft reservations; understand `deploy.resources` does not carry uniform enforcement guarantees; verify via Compose config, Engine `HostConfig`, cgroups, and runtime measurements; run bounded load tests; distinguish OOM from SIGKILL; budget across scale; and protect database data.

## Key takeaways

**CPU, memory, and process limits in Docker Compose only carry operational value when the target platform actually enforces them.** `cpus` sets a CPU quota, not an exclusively reserved core; `cpu_shares` is a relative weight. `mem_limit` sets a memory boundary that can trigger OOM-kills, whereas `mem_reservation` is a soft reservation that does not guarantee dedicated RAM. `pids_limit` caps tasks/processes/threads in the cgroup, not replicas or HTTP requests. Start from real workloads, add headroom, and sum budgets when scaling; then verify along the chain **`docker compose config` → `docker inspect` → cgroups → `docker stats` → integration tests**. With rootless, Docker Desktop, and other platforms, always verify controllers/runtime rather than inferring from YAML. When changing limits, apply via `up` and verify the new container; never delete named volumes to fix resource errors.
