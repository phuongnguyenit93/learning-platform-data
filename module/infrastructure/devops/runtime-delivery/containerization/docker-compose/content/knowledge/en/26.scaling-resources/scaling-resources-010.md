# Distinguishing Manual Scaling from Autoscaling and Multi-Host Self-Healing

When a Docker Compose application becomes overloaded, an operator can run `docker compose up -d --scale api=3` to scale from one to three containers of the `api` service. That is **manual scaling**: a human or external system specifies the desired replica count. It **does not mean autoscaling**—a mechanism that monitors load and adjusts replica counts according to a policy—and it **certainly does not mean multi-host self-healing**, where an orchestrator detects a failed machine and reschedules workloads onto healthy nodes with sufficient capacity.

Another common misconception is: "I set `restart: always` and `healthcheck`, so Compose will automatically add replicas, replace unhealthy containers, and move containers to another machine if the host dies." All three assumptions are false for the **`docker compose up` model on a standalone Docker Engine**. A restart policy generally only restarts a container on **the current daemon** when its process exits under policy rules; healthchecks provide **status signals**, not cluster orchestration.

This lesson belongs to the **Scaling and Resources** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The goal is using Compose to declare and operate multi-container apps with services, networks, volumes, environment variables, and healthchecks while knowing the practical limits of scaling in reproducible dev/integration-testing stacks. After this lesson, you will be able to distinguish **desired replica count**, **same-host restarts**, **metric-driven autoscaling**, **desired-state self-healing**, and **cross-machine workload rescheduling**, and pick the right tool instead of attributing capabilities to Compose that it does not possess.

> **Scope:** Commands in this lesson target Docker Compose V2, Docker Engine Linux containers, and an isolated lab project. Restart policies, resource limits, and how Docker Engine reports status may vary by version/platform. This is an instructional guide; no Docker runtime actions were executed while authoring STEP 4.

## 1. Five concepts to keep separate

```text
             Load rises / drops
                     │
       ┌─────────────┴─────────────────┐
       ▼                               ▼
 Operator picks N              Controller reads metrics
       │                               │
       ▼                               ▼
 docker compose --scale=N      Autoscaling decides N
       │                               │
       ▼                               ▼
 N containers on connected     N workloads per orchestrator
 Compose daemon                policy

       When a process crashes          When a NODE is lost
                 │                             │
                 ▼                             ▼
        Docker restart policy           Cluster scheduler and
        on the same daemon/host         multi-node reconciliation
```

| Concept | Input signal | Action | Does standalone Compose do it? |
| --- | --- | --- | --- |
| **Manual scaling** | Human/CI chooses `N` | Increases/decreases container count of a service | **Yes**, via `docker compose up --scale service=N`. |
| **Resource limits** | `cpus`, `mem_limit`, `pids_limit` | Constrains resources per container | Yes, within Engine/platform support; **does not** change `N`. |
| **Restart on process exit** | Container exit and `restart` policy | Restarts container on the same daemon | Supported by Docker Engine per policy; not a multi-host feature. |
| **Autoscaling** | CPU, memory, queue length, latency, RPS… | Controller computes target replica count | **No built-in autoscale control loop** in `docker compose up`. |
| **Multi-host self-healing** | Lost task/node, drift from desired state | Scheduler spawns replacement tasks on healthy nodes | **No** with a single standalone Docker Engine and local Compose. |

Never conflate **high availability (HA)** with **scale**. Three replicas on **the same host** still share the same risk of losing the host, power, disk, or Docker daemon. Three replicas across multiple hosts reduce single-host risk, yet still require ingress/load balancing, persistent data replication, quorum, readiness, and failure detection.

### An example with a sudden traffic spike

Suppose an API service currently has one replica:

- An operator sees high CPU and types `--scale api=3`: **manual scaling**, even though triggered by metrics.
- A team-written script polls metrics every 30 seconds and runs `docker compose up --scale ...`: **an external custom control loop built by the team**, not a built-in Compose autoscaler. It remains confined to the daemon Compose controls.
- Kubernetes HPA uses a metrics pipeline and policy to adjust Deployment pod counts: that is **autoscaling** once configured.
- Docker Swarm or Kubernetes reschedules tasks/pods when a node fails in a suitable cluster: that is **multi-node workload recovery**, though it is not instantaneous, does not automatically migrate local data, and does not automatically increase replicas under load.

## 2. What does `docker compose up --scale` actually do?

For a service named `api`, the main syntax is:

```bash
docker compose -p scale-manual-lab -f compose.yaml up -d --scale api=3 api
```

Meaning: Compose reconciles the project and effective configuration, then tries to maintain **three containers of `api` on the Docker daemon the CLI connects to**. If one existed previously, it creates two more; if five existed, scaling down to three removes two excess containers per Compose behavior. This is a decision **at command execution time**, not an ongoing policy that monitors CPU to scale up/down later.

The command can target multiple services:

```bash
docker compose -p scale-manual-lab -f compose.yaml up -d \
  --scale api=3 --scale worker=2
```

This is a **syntax example only**, requiring a Compose file that defines both `api` and `worker`. Do not run it verbatim when a project defines only one service; in the main lab below we scale only `api`.

### Difference between `--scale` and `deploy.replicas`

Compose Specification also defines `deploy.replicas`:

```yaml
services:
  api:
    image: example/api:1.0
    deploy:
      replicas: 3
```

`deploy` expresses deployment intent in the model and is implemented according to platform/Compose CLI support. In Docker Compose V2 supporting replicas, it can govern container count on `up`, while the explicit `--scale` CLI flag takes precedence for that run. **Do not** assume setting `deploy.replicas: 3` gives you Swarm, a Kubernetes scheduler, multi-node HA, or autoscaling.

In this lab verifying **manual scaling**, use `--scale` so operator choice of count is explicit. In production, verify `deploy` support on your target backend and match operational patterns to the platform rather than conflating `docker compose up` with `docker stack deploy`.

### Why can some services scale while others cannot?

An API replica is usually a fairly independent request-serving process. Three replicas sharing the same image, command, and environment can all listen on **port 8000 inside each container** because each container has its own network namespace.

Conversely, these two declarations block scaling:

```yaml
# ANTI-PATTERN: fixed container_name blocks scale > 1.
services:
  api:
    image: example/api:1.0
    container_name: one-fixed-api
```

```yaml
# ANTI-PATTERN: multiple replicas contend for one host IP/protocol/port.
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:18080:8000"
```

A fixed `container_name` prevents Compose from creating multiple containers for that service. A fixed host port `127.0.0.1:18080` cannot be bound simultaneously by multiple containers on the same IP/protocol/port.

**More scalable design:** let Compose auto-name containers, have backends listen on an **internal** port without fixed host ports per replica, and if clients need a single address, place a gateway/reverse proxy in front with proper discovery/load balancing. `expose` is not required for services on the same network to reach a container port; the Docker network and an active listener are what matter.

## 3. Three replicas do not automatically deliver proper load balancing

Suppose `api` has three containers registered under the service name on a Compose network:

```text
External client
        │
        ▼
gateway :80 (single host port)
        │   service DNS / upstream discovery
        ├────────► api-1 :8000
        ├────────► api-2 :8000
        └────────► api-3 :8000
                       │
                 database / queue
```

Docker networking provides service-name DNS; when a service has multiple replicas, querying `api` can return multiple container addresses. However, **having multiple DNS records does not guarantee HTTP clients/proxies split traffic evenly, eject unhealthy endpoints, or refresh changed IPs promptly**. Client DNS caching, keep-alive connection reuse, resolution timing, and upstream selection algorithms all affect behavior.

For example, an Nginx config using static `proxy_pass http://api:8000;` can pin a single resolved upstream IP for the lifetime of that config load. After an API container is recreated with a new IP, the gateway may return `502` even while all three new containers are healthy. Supporting continuous scaling/recreation requires **dynamic upstream resolution/service discovery** or reloading/updating proxy config per platform—never assume load balancing just from sharing a DNS name.

### Prerequisites for an application to replicate safely

| Concern | Single replica | Multiple replicas and risks |
| --- | --- | --- |
| Sessions | Can store in RAM | Requests hitting another replica lose sessions; use shared session stores or tokens. |
| File uploads | Can save inside container | Other replicas cannot see files; use object storage or properly designed shared storage. |
| Cache | Process-local RAM cache | Each replica has an independent cache; handle consistency/invalidation. |
| Cron/periodic jobs | One process runs once | Replicating to three runs jobs **three times**; isolate jobs or use locks/leader election. |
| Queue workers | One worker consumes | Multiple workers require queues/acks/idempotency to prevent duplicate work. |
| DB connections | One pool | N pools can exceed `max_connections`; budget totals and cap each pool. |
| CPU/RAM resources | One container | N containers contend on the same host; adding replicas creates no physical CPU/RAM. |

Never scale a stateful database with `--scale db=3` thinking that builds a replicated PostgreSQL cluster. Three independent PostgreSQL processes do not share leaders, WAL, data, and safe failover automatically. Database HA requires dedicated designs and volume/replication/quorum architectures, rarely achievable with a simple scale flag.

## 4. Per-container resource limits differ from autoscaling decisions

A Compose service can declare limits:

```yaml
services:
  api:
    image: python:3.12-alpine
    cpus: "0.50"
    mem_limit: 256m
    pids_limit: 128
```

Values are interpreted **per container** where supported by Docker Engine and the platform:

- `cpus: "0.50"` caps CPU time at roughly half a core under load and supporting schedulers; it does not pre-reserve or pin half a physical core.
- `mem_limit: 256m` sets a memory ceiling; exceeding it can trigger OOM kills. It does **not mean 256 MiB is always pre-allocated** per container.
- `pids_limit: 128` caps PIDs/tasks in the namespace via kernel controls; helpful against runaway child-process spawning, provided it fits app behavior.

With **three replicas**, combined limit ceilings can reach roughly **3 × 0.5 = 1.5 CPU** and **3 × 256 MiB = 768 MiB** (excluding image, network, daemon, and sibling service overhead). This is a **ceiling/potential demand calculation**, not extra CPU/RAM conjured by Docker.

```text
One host with finite resources
          CPU/RAM
            │
    ┌───────┼────────┐
    ▼       ▼        ▼
  api-1   api-2    api-3
  0.5CPU  0.5CPU   0.5CPU  (limit/replica)
  256m    256m     256m    (limit/replica)
```

Limits **are not autoscaling thresholds**. If the API hits 90% CPU usage, Compose will not scale from three to four containers. If all three experience memory pressure, the host can enter swapping/thrashing/OOM and become even slower after scaling up.

### Checking limits and actual consumption

```bash
docker compose -p scale-manual-lab -f compose.yaml ps -a
docker stats
```

`docker stats` displays live CPU/memory/network/I/O for containers reported by the daemon, potentially including containers **outside the lab project**. Never use a single point-in-time reading as sufficient proof for production sizing. On Docker Desktop, VM CPU/RAM limits are also an important ceiling.

To verify specific resource limits, grab container IDs with `docker compose ps -q api` and run `docker inspect`. Certain resource fields and enforcement vary across kernels/cgroups/Engines; verify on real containers rather than reading YAML alone.

## 5. Restart policies and healthchecks are not a self-healing orchestrator

### `restart: on-failure` reacts to process error exits

Example:

```yaml
services:
  api:
    image: python:3.12-alpine
    restart: "on-failure:3"
```

When the container's **main process** exits non-zero from a crash, Docker Engine can restart the container per policy up to the configured retry limit. This differs from an operator explicitly running `docker compose stop`: intentional stops generally suppress restart policies until the container/daemon is restarted under Engine rules.

Common policies:

| Policy | Main meaning | What it does not guarantee |
| --- | --- | --- |
| `"no"` | Never auto-restart per policy | No recovery from process crashes. |
| `always` | Attempts to restart per Engine rules whenever stopped, except special manual stop handling | Does not move containers to another host. |
| `unless-stopped` | Like `always`, but honors manual stop state across daemon restarts per policy rules | Does not replace a health-aware cluster scheduler. |
| `"on-failure:3"` | Restarts when PID 1 exits non-zero, up to max attempts | Does not restart merely because healthcheck is `unhealthy`. |

These belong to **the Docker Engine's restart mechanism on the active daemon**. If the entire host loses power or fails to boot, standalone Docker Compose cannot migrate that host's workloads to another machine.

### `healthcheck` emits a status signal, not replica adjustments

A healthcheck might run:

```yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"
  interval: 5s
  timeout: 3s
  retries: 3
```

When the endpoint returns HTTP 503, the container can transition to `unhealthy` while **its process keeps running**. Under `docker compose up` on standalone Docker Engine, **the Engine does not restart a container by default just for being `unhealthy`**, nor does Compose continuously reconcile by replacing it or scaling up. External monitors can read health status and act, but that is extra machinery you must build.

If the app crashes completely and PID 1 exits non-zero, the restart policy can fire. If the app deadlocks while PID 1 stays alive and healthchecks fail, `on-failure` is not triggered by the `unhealthy` label alone.

### Self-healing does not automatically mean data consistency

Even when a container restarts cleanly, in-RAM application state is lost, in-flight requests may abort, queue jobs may be redelivered, and connection pools must reconnect. True resilience requires **readiness, bounded retries, idempotency, queue acks, transactions, and graceful shutdown**. Restart policies are only one small piece.

## 6. Lab: scale three API replicas on a single daemon

The lab uses only **one `compose.yaml` file** and `python:3.12-alpine`—no custom image builds, no database, no published host ports, and no volumes needing preservation. The `api` service exposes three endpoint groups:

- `GET /id`: returns the container's hostname to identify the replica.
- `GET /health`: returns HTTP 200 normally; can be toggled to 503 to simulate `unhealthy`.
- `POST /debug/unhealthy`, `POST /debug/healthy`, and `POST /debug/crash`: **lab-only endpoints** to trigger failing healthchecks or a non-zero PID 1 exit.

The `probe` service is a one-off Python client on the same network under profile `tools`; invoke it directly via `docker compose run --rm -T probe` without enabling the whole profile. **Never leave debug/crash endpoints in production.** Never run crash experiments on Docker contexts shared with other users or real data.

### Step 1 — Create `compose.yaml`

In a fresh directory, save:

```yaml
services:
  api:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import json
        import os
        import socket
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        healthy = True

        class Handler(BaseHTTPRequestHandler):
            def respond(self, status, payload):
                data = json.dumps(payload).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path == "/id":
                    self.respond(200, {"container": socket.gethostname()})
                elif self.path == "/health":
                    self.respond(
                        200 if healthy else 503,
                        {"healthy": healthy, "container": socket.gethostname()},
                    )
                else:
                    self.respond(404, {"error": "not_found"})

            def do_POST(self):
                global healthy
                if self.path == "/debug/unhealthy":
                    healthy = False
                    self.respond(200, {"healthy": False})
                elif self.path == "/debug/healthy":
                    healthy = True
                    self.respond(200, {"healthy": True})
                elif self.path == "/debug/crash":
                    self.respond(202, {"status": "crashing"})
                    print("intentional nonzero exit", flush=True)
                    os._exit(17)
                else:
                    self.respond(404, {"error": "not_found"})

        print("API started; hostname=" + socket.gethostname(), flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    restart: "on-failure:3"
    cpus: "0.50"
    mem_limit: 256m
    pids_limit: 128
    networks:
      - lab_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 4s

  probe:
    image: python:3.12-alpine
    profiles: ["tools"]
    command: ["python", "-c", "print('probe ready')"]
    networks:
      - lab_net

networks:
  lab_net: {}
```

**Why this example can scale:**

1. `api` has no fixed `container_name`.
2. Each container listens on `0.0.0.0:8000` **inside its own network namespace**, without publishing a shared host port.
3. Replicas share the same image and config, with distinct hostnames/container IDs. The `healthy` flag lives in **each process's RAM**, so one replica can become unhealthy without affecting others.
4. `restart: "on-failure:3"` demonstrates restarting when PID 1 intentionally executes `exit 17`; it is not an autoscaler.
5. Resource limits apply per instance within Engine support. There is no `deploy.replicas`, since you specify replica count via CLI.
6. `probe` shares `lab_net` with `api` and connects by service name; no host ports or sensitive credentials exist.

The `/debug/*` routes alter app state or terminate the process and **must never be published or shipped in real systems**. In the lab, only containers on `lab_net` are meant to reach them; even so, there is no authentication.

### Step 2 — Validate effective config and start with one replica

From the directory containing `compose.yaml`:

```bash
docker context show
docker compose version
docker compose -p scale-manual-lab -f compose.yaml config --quiet
docker compose -p scale-manual-lab -f compose.yaml up -d api
docker compose -p scale-manual-lab -f compose.yaml ps -a
```

Before running, confirm your Docker context points to a practice environment, not a production/shared daemon with critical workloads. Expect one `api` container to be created and turn `healthy` after a few healthcheck intervals. `probe` has not run because it uses profile `tools` and was not targeted.

Test connectivity from a fresh client container:

```bash
docker compose -p scale-manual-lab -f compose.yaml run --rm -T --no-deps probe \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://api:8000/id", timeout=3).read().decode())'
```

Expect JSON like:

```json
{"container": "some-container-hostname"}
```

`--no-deps` is used here solely to show the client **does not need Compose to start dependencies** (`api` is already up from the prior step). It is not a network isolation mechanism and does not bypass API healthchecks.

### Step 3 — Manually scale from one to three replicas

```bash
docker compose -p scale-manual-lab -f compose.yaml \
  up -d --scale api=3 api

docker compose -p scale-manual-lab -f compose.yaml ps -a
docker compose -p scale-manual-lab -f compose.yaml ps -q api
```

Expect **three `api` containers** in the same project on the same Docker Engine. Each replica may become `healthy` at slightly different times. `ps -q api` verifies three container IDs—do not rely on counting lines in `docker compose config --services` (which lists service definitions, not replicas).

Inspect each replica via Docker Compose V2's `exec --index`:

```bash
docker compose -p scale-manual-lab -f compose.yaml exec -T --index 1 api \
  python -c 'import socket; print(socket.gethostname())'

docker compose -p scale-manual-lab -f compose.yaml exec -T --index 2 api \
  python -c 'import socket; print(socket.gethostname())'

docker compose -p scale-manual-lab -f compose.yaml exec -T --index 3 api \
  python -c 'import socket; print(socket.gethostname())'
```

Expect **three distinct hostnames**, as they are three separate containers. If an index is not ready yet or an older Compose CLI lacks the option, inspect `docker compose ps -a` and update/adjust your CLI rather than assuming scaling failed.

### Step 4 — Inspect service DNS and reach each replica

Run `probe` while all three replicas are running:

```bash
docker compose -p scale-manual-lab -f compose.yaml run --rm -T --no-deps probe \
  python -c 'import socket,urllib.request; ips=sorted({x[4][0] for x in socket.getaddrinfo("api",8000,type=socket.SOCK_STREAM)}); print("addresses:",ips); [print(ip,urllib.request.urlopen("http://"+ip+":8000/id",timeout=3).read().decode().strip()) for ip in ips]'
```

On a standard Compose network, DNS for `api` can return multiple addresses corresponding to replicas. If a query returns a subset due to timing, caching, or implementation, still use `ps` and container/network inspection to confirm replica count; **never rely on a single DNS call always returning three records**.

Calling direct IPs here is **strictly for diagnostics** to prove each IP serves a distinct hostname. Real applications should never hard-code container IPs because they change on recreate; use service discovery and HTTP clients/load balancers that refresh upstreams.

### Step 5 — Adding traffic does not make Compose autoscale

Send multiple requests to `/id` from the client:

```bash
docker compose -p scale-manual-lab -f compose.yaml run --rm -T --no-deps probe \
  python -c 'import urllib.request; [urllib.request.urlopen("http://api:8000/id", timeout=3).read() for _ in range(20)]; print("20 requests sent")'

docker compose -p scale-manual-lab -f compose.yaml ps -q api
```

Expect the container count to stay **three**, not climb to four or five. This is **not a load benchmark**: 20 requests are trivial and may all hit one replica due to DNS/connections; it simply demonstrates that sending traffic **triggers no autoscaling in Compose**. Capacity analysis requires proper load-testing tools measuring latency, CPU, and RPS.

## 7. Lab: unhealthy is not a crash, and a crash is not multi-node recovery

### Step 1 — Intentionally make one replica `unhealthy`

Target **the second replica** specifically with `exec --index 2`:

```bash
docker compose -p scale-manual-lab -f compose.yaml exec -T --index 2 api \
  python -c 'import urllib.request; u="http://127.0.0.1:8000/debug/unhealthy"; print(urllib.request.urlopen(urllib.request.Request(u,data=b""),timeout=3).status)'

docker compose -p scale-manual-lab -f compose.yaml ps -a
```

After enough failed healthchecks, that replica reports `unhealthy` while its container **stays running**, because the Python process did not exit. The other two replicas stay healthy. **Docker Engine does not restart a container merely because healthcheck returns unhealthy**, and local Docker Compose does not spawn a replacement replica like a health-aware orchestrator.

Do not conclude immediately after sending the request if `ps` still shows `healthy`: Docker runs healthchecks according to `interval`, `timeout`, and `retries`. Inspect health logs with `docker inspect` on that container ID.

Restore the second replica's status:

```bash
docker compose -p scale-manual-lab -f compose.yaml exec -T --index 2 api \
  python -c 'import urllib.request; u="http://127.0.0.1:8000/debug/healthy"; print(urllib.request.urlopen(urllib.request.Request(u,data=b""),timeout=3).status)'

docker compose -p scale-manual-lab -f compose.yaml ps -a
```

After a passing healthcheck interval, the replica returns to `healthy` **without being recreated or moved to another host**.

### Step 2 — Intentionally force PID 1 to exit with an error

Perform this only inside a **disposable lab project**. `/debug/crash` calls `os._exit(17)`, terminating the main Python process with a non-zero exit code:

```bash
docker compose -p scale-manual-lab -f compose.yaml exec -T --index 2 api \
  python -c 'import urllib.request; u="http://127.0.0.1:8000/debug/crash"; urllib.request.urlopen(urllib.request.Request(u,data=b""),timeout=3).read()'
```

**The `exec` command may error or disconnect** when the container/process terminates; that is the intended effect of the lab, not a broken HTTP endpoint. Wait for Docker Engine to evaluate the restart policy, then observe:

```bash
docker compose -p scale-manual-lab -f compose.yaml ps -a
docker compose -p scale-manual-lab -f compose.yaml logs --tail=60 api
```

With `restart: "on-failure:3"`, when PID 1 exits with an error and meets policy conditions, Docker Engine restarts **that same container on the same daemon**—it does not create a replica on another machine. Logs for one replica will show `intentional nonzero exit` followed by `API started; hostname=...` after restarting. Inspect `RestartCount` on that container with `docker inspect`:

```bash
docker compose -p scale-manual-lab -f compose.yaml ps -q api
docker inspect CONTAINER_ID --format 'restarts={{.RestartCount}} status={{.State.Status}}'
```

Replace `CONTAINER_ID` with the ID of the crashed replica; `ps -q api` returns multiple IDs, so identify the right one using `ps -a` and container names/labels. Never run `docker kill` in production to test restart policies, and never assume manual stops trigger the same restart behavior as natural crashes.

**Takeaway:** same-host restarts can revive PID 1, yet they do not increase replicas beyond the target `3`, guarantee green healthchecks, replace app readiness, or save workloads if the entire host disappears.

### Step 3 — Scale down to one replica and clean up the lab

```bash
docker compose -p scale-manual-lab -f compose.yaml \
  up -d --scale api=1 api
docker compose -p scale-manual-lab -f compose.yaml ps -a

docker compose -p scale-manual-lab -f compose.yaml down
```

Scaling down instructs Compose to stop/remove excess replicas to converge to one container; **it is not an autoscaler concluding load dropped**. When a replica is handling requests or jobs, scaling down can sever in-flight work unless the app handles stop signals, draining, and retries properly.

This lab has no named volumes, so `down` needs no `--volumes`. In real stacks, never pass `down --volumes` to "reset scale from scratch" when databases/queues/uploads need preservation.

## 8. True autoscaling requires a control loop

A metric-driven autoscaling system generally follows these steps:

```text
Metrics collector (CPU / RPS / queue lag / latency)
                     │
                     ▼
              Controller computes N
              min / max / target
                     │
                     ▼
           Scheduler/Orchestrator
             creates or removes workloads
                     │
                     ▼
            Readiness / traffic
            updates endpoints
                     │
                     ▼
           Observe load after change
                 (loop)
```

Compose `up --scale api=3` performs **a single manual replica-count adjustment**; it has no built-in metric collection, calculations, hysteresis thresholds, cooldowns, anti-flapping, quotas, or continuous multi-node placement like a full autoscaler.

### Replica calculation example (illustrative)

In CPU-utilization autoscaling, a **rough approximation** to grasp the idea is:

\[
\text{desiredReplicas} \approx
\left\lceil \text{currentReplicas}
\times \frac{\text{currentUtilization}}{\text{targetUtilization}} \right\rceil
\]

Suppose `3` replicas are running at `80%` utilization against a `50%` target:

\[
\lceil 3 \times 80/50 \rceil = \lceil 4.8 \rceil = 5
\]

A controller **might** propose scaling up to `5` replicas after checking min/max bounds, metric windows, readiness conditions, resource limits, and stabilization policies. This illustrates the mental model behind metrics-based Kubernetes HPA; **it is not a formula executed by Docker Compose**. Real Kubernetes HPA includes tolerances, missing-metric handling, and stabilization windows; never use this simplified formula to predict exact production behavior.

### Are CPU, queue length, and latency equally suitable?

| Workload | Potentially useful signals | Risks when autoscaling |
| --- | --- | --- |
| Stateless HTTP API | CPU utilization, RPS/replica, latency, error rate | New replicas need warm-up time; DB connection pools multiply. |
| Queue-processing worker | Pending message count, processing lag, throughput | Retries/acks/idempotency must be solid; don't exceed downstream quotas. |
| WebSocket / long-lived connections | Concurrent connections, memory/session state | Scale-down needs draining and sticky-routing awareness if used. |
| CPU-bound jobs | CPU utilization and backlog | May saturate host CPU before more replicas help. |
| Stateful database | Throughput, replication lag, connection utilization | Never scale simply by multiplying containers; requires dedicated DB topology and data mechanisms. |

An HPA changing pod/workload counts does not mean the cluster automatically has enough **nodes**. When nodes lack CPU/RAM, new workloads remain pending. Scaling **node count** is a separate layer—often handled by Cluster Autoscaler, Karpenter, or cloud/cluster tooling—never assume HPA solves both.

## 9. Multi-host self-healing requires a cluster scheduler and desired state

### A single daemon cannot protect against full-host failure

```text
       Docker Engine on Host A
             ┌───────────────┐
             │ api-1 api-2   │
             │ api-3 db      │
             └───────────────┘
                      │
                  Host A lost
                      │
                      ▼
          All 3 replicas and DB are
          unavailable on Host A
```

`restart: unless-stopped` will not make containers appear on Host B. `docker compose up` talking to daemon A has no cluster scheduler to pick B. If A goes completely offline, A's daemon cannot execute restarts at all.

### Multi-node orchestrators reconcile replicas toward desired state

```text
          Orchestrator control plane
              desired replicas = 3
                     │
          ┌──────────┼──────────┐
          ▼          ▼          ▼
        host A      host B      host C
         api-1       api-2       api-3
          │
     host A lost
          │
          ▼
  Controller detects missing task/pod
      and finds a node with capacity
          │
          ▼
  Replacement api is scheduled
  on an available node if eligible
```

In Docker Swarm, a `service` has a desired replica count managed by managers and a scheduler placing tasks across the cluster. In Kubernetes, a Deployment/ReplicaSet maintains desired pod counts while the scheduler places pods onto nodes, and HPA (if deployed with metrics) can **adjust the target replica count** under load. Both platforms differ in features, syntax, and semantics, yet both are fundamentally distinct from `docker compose up` managing containers directly on one daemon.

**Conditions and limits:**

- The cluster must have **multiple healthy nodes with spare capacity**; if all nodes fail or lack capacity, replacement pods/tasks cannot start.
- The control plane/quorum, networking, image registry, DNS, and ingress/load balancing must stay healthy. Control-plane outages limit recovery behavior.
- Node failure detection takes time; never promise "zero downtime" just because you have three replicas.
- Workloads still need health/readiness probes, graceful shutdown, retries, and connection-loss handling; schedulers do not fix application bugs.
- **Local data does not automatically move across machines.** If a replica mounts a host path or local volume, a task rescheduled to another node will not see the old local data. Stateful workloads need dedicated storage topology, replication/backups, and failover.
- Spread replicas across **failure domains** (nodes/racks/zones) using placement/anti-affinity rules rather than piling them on one machine; if all replicas sit on one node, losing that node still takes down the whole service.

### Docker Swarm does not natively include CPU HPA

Docker Swarm maintains desired service replicas, reschedules failed tasks, and supports updates/rollbacks per configuration. However, setting `deploy.replicas` in a Swarm stack **does not mean Swarm automatically scales replicas up/down based on CPU or queue length** like Kubernetes HPA. Metric-driven autoscaling in Swarm generally requires an external controller/tool and explicit operational workflows.

A Docker Compose file can contain `deploy`, yet Swarm's **`docker stack deploy`** and standalone Compose's **`docker compose up`** are not equivalent invocations of the same orchestrator.

## 10. Comparing Compose, Swarm, and Kubernetes by operational need

| Criterion | Docker Compose on one Engine | Docker Swarm service | Kubernetes Deployment + HPA (if configured) |
| --- | --- | --- | --- |
| Managed unit | Containers in a project | Cluster tasks/services | Cluster pods/controllers |
| Adjusting instance count | `up --scale service=N` invoked by human/CI | Updating desired replica count | Manual `replicas` update or automatic HPA adjustment |
| Built-in CPU/queue autoscale | **No** | No built-in CPU HPA equivalent | Available via HPA with metrics pipeline and policies |
| Restart on process crash | Docker Engine restart policy | Orchestrator handles tasks per service state | Pod/container restarts & controller replacement per policy |
| Reschedule onto another node | **No** via local Compose | Possible when cluster has eligible nodes | Possible when scheduler/controllers and cluster qualify |
| Healthcheck and routing | Health signal; proxy/discovery must be designed | Swarm service discovery/routing | Probes, Service/Endpoints, and configured ingress |
| Multi-node stateful storage | Not provided automatically | Needs compatible storage/replication backend | Needs PVC/storage class/StatefulSet or suitable DB service |
| Best suited for | Dev, integration tests, demos, small/simple single-host ops | Certain Docker service clusters | Systems needing multi-node orchestration/policy/metrics ecosystem |

This table is a **conceptual comparison**, not a recommendation to always pick Kubernetes. A low-traffic internal tool on one host can run effectively with Compose if brief downtime and manual recovery are acceptable and backups/monitoring are in place. Conversely, putting three replicas in a Compose file will not satisfy multi-zone SLAs, automatic node failover, and queue-based autoscaling.

### Three questions when choosing a platform

1. **If CPU doubles, who decides the new replica count?** If the answer is an operator or CI script, it is still manual scaling unless an automated controller exists.
2. **If the Docker host running every replica dies completely, where do workloads reappear?** Without a scheduler on another cluster node, there is no multi-node self-healing.
3. **If a replica turns unhealthy while its process stays alive, who removes it from traffic and replaces it?** With standalone Compose/Engine alone, external tooling or manual intervention is needed; healthcheck alone does not do everything.

## 11. Common pitfalls when scaling services in Compose

### Fixed resource names and host ports

As seen earlier, fixed `container_name` and fixed host ports usually block scaling. Watch for variants too:

- Identical custom `hostname` across replicas makes logs hard to tell apart; never rely on hostname as a unique identity if you intentionally set a shared value.
- Fixed `volumes.name` or external volumes can cause replicas to **share data without concurrency control**.
- Bind-mounting the same host directory can create file and permission races, especially with multiple concurrent writers.
- A backend can declare `expose: ["8000"]` without `ports`; services on the same network can still reach `api:8000` when the app listens on the right address.

### `depends_on` and healthchecks do not replace an autoscaler

`depends_on.condition: service_healthy` helps dependent services wait at startup until the API/DB is healthy per the Compose model. It does not continuously monitor instances to keep `3` replicas healthy, measure CPU, or adjust counts when throughput drops.

When scaling backends, per-container healthchecks help diagnostics. However, the gateway/proxy needs a **mechanism to pick healthy endpoints**; a proxy caching a single stale IP will error even while new replicas are running.

### Stateful services, databases, and volumes

**Never run `docker compose up --scale postgres=3` to "build an HA PostgreSQL cluster."** Database replicas require:

1. A proper replication protocol and primary/replica roles.
2. WAL, conflict, failover, and split-brain management per database design.
3. Separate/properly replicated storage plus tested backup/restore.
4. Client routing to the primary and failover handling.

Accidentally letting three PostgreSQL processes share one data directory over a shared volume without DB-supported clustering creates high risk of data corruption. Durable state and distributed databases are a very different problem from manually scaling stateless APIs horizontally.

### Scaling does not add downstream capacity

Scaling an API from 1 to 5 replicas, each with a 20-connection pool, can open up to **100 connections** from the API alone, excluding workers and admin tools. If the database permits fewer connections or becomes the bottleneck, latency gets worse. Likewise, scaling workers does not help when the queue itself or a rate-limited external API caps throughput.

A scaling plan must evaluate **end-to-end chain capacity**, not just container counts:

```text
HTTP clients → gateway → N API replicas → DB pool → PostgreSQL
                                      ↘ queue → workers
```

Measure throughput, latency, and error rates along the chain, set resource limits, and verify concurrency/idempotency rather than assuming increasing N scales capacity linearly.

## 12. Diagnostic matrix for scaling, restarts, and recovery

| Symptom | Likely cause | How to check or fix |
| --- | --- | --- |
| `--scale api=3` creates only one container | Fixed `container_name`, config error, image/startup crash, or insufficient resources | `docker compose config`, `ps -a`, logs, inspect names/container resources. |
| Second replica fails on port publishing | All replicas contend for the same fixed host port | Remove backend host ports; add a gateway and proper discovery. |
| `docker compose config --services` shows one `api` line | Lists **service** names, not replicas | Use `docker compose ps -q api` and `ps -a` to count containers. |
| Three replicas exist yet requests hit only one | DNS/proxy caching, keep-alive/sticky routing | Inspect service DNS, gateway dynamic resolver, and real traffic distribution metrics. |
| Scaled up yet host CPU stays 100% | All replicas share one host; physical CPU or downstream saturated | `docker stats`, host capacity, app profiling; adding nodes needs another platform. |
| `mem_limit` set yet container OOMs | Limit too low or memory leak | Inspect `OOMKilled`, logs, memory profiles; do not just add replicas. |
| Healthcheck reports `unhealthy` without restarting | Process is still running; restart policy does not trigger on health | Read health output and fix root cause; use a controller if health-driven replacement is needed. |
| Process crashes and restarts repeatedly | `restart` policy is firing, bug remains unfixed | Check exit codes/`RestartCount` and logs; never treat restart loops as recovery. |
| Docker host dies, taking all replicas down | All replicas sat on one host with no multi-node scheduler | Review HA/cluster architecture, failure domains, backups, and failover. |
| Scaling DB produces diverging data | Created independent DBs or unsafe shared storage | Stop experiment, protect volumes, design proper DB replication/failover. |
| Scaling down drops jobs | App lacks stop draining/ack/checkpointing | `stop_grace_period`, signal handlers, queue retries/idempotency, business validation. |
| Autoscaler requests new N yet pods stay `Pending` | Cluster lacks nodes with free CPU/RAM or invalid placement | Check scheduler events, quotas, node autoscaler/capacity; do not assume requested count is running. |
| `--scale api=3` runs on the wrong daemon | Docker context/endpoint was switched | `docker context show`, `docker info`; never infer from directory or project name alone. |
| Docker Swarm does not autoscale replicas on CPU | Swarm lacks Kubernetes-style built-in CPU HPA | Deploy/use a suitable metrics controller with rate limits/cooldowns; separate desired count from autoscaling. |

### Layered investigation sequence

```bash
# 1. Confirm which daemon and project you are operating on
docker context show
docker compose -p scale-manual-lab -f compose.yaml config --quiet

# 2. Inspect containers and each replica's health
docker compose -p scale-manual-lab -f compose.yaml ps -a
docker compose -p scale-manual-lab -f compose.yaml ps -q api

# 3. Read service logs after scaling or crashes
docker compose -p scale-manual-lab -f compose.yaml logs --tail=80 api

# 4. Watch live resources if the lab is still running
docker stats
```

Distinguish **desired replicas from the last command**, **existing containers**, **running containers**, and **healthy/ready replicas actually serving traffic**. These counts can diverge during creation, readiness checks, crashes/restarts, or if an operator forgot to re-apply the scale flag.

## 13. Designing reproducible load and resource tests in CI

In CI, a scaling test pipeline might include these stages:

1. **Isolate daemon and project:** select a test Docker context and a unique per-job project name; never hit production endpoints or delete real volumes.
2. **Validate config:** run `docker compose config --quiet` and verify no fixed `container_name` or conflicting host ports block scaling.
3. **Start one replica:** confirm `/id` and container healthchecks work.
4. **Scale to N:** run `up -d --scale api=N api` with a fixed N within runner resource limits; verify N containers exist and all N become ready within a reasonable deadline.
5. **Test traffic distribution:** route requests through the real client/gateway path; record served replica IDs and latency/error rates. **Never rely on a single request** to claim load balancing works.
6. **Fault-test in a disposable environment:** mark one instance unhealthy and verify Compose does not replace it automatically; force one process to exit non-zero and verify same-host restart policy behavior.
7. **Scale down:** verify stop/drain behavior so in-flight requests or queue jobs are not lost against application guarantees.
8. **Collect evidence:** logs, health states, CPU/memory, and test outcomes; redact secrets and never print DB/cloud credentials.
9. **Clean up in scope:** `docker compose down` on the lab project; never delete named volumes carelessly.

**A Compose test file does not prove autoscaling.** Testing a real autoscaler requires deploying the controller and metrics pipeline, generating qualifying load, observing `replicas` updates, scheduler placement, readiness, load distribution, and scale-down stabilization. That is an **orchestration-platform test**, distinct from manual `up --scale`.

### Do not try to prove multi-node HA on a single host

If CI has only one daemon, you can validate Compose syntax, manual scaling, and local restart policies. However, **you cannot prove node-loss failover** by killing a container on that single host. Multi-node HA testing requires an actual multi-node cluster, spread replicas, controlled node failure injection, recovery monitoring, and storage/ingress verification—only run where authorized.

## 14. Operational checklist and self-check questions

- [ ] Distinguish manual scaling (`docker compose up --scale service=N`) from a metric-driven autoscaling controller.
- [ ] Know that standalone Compose spawns containers on **the connected daemon**, not across multiple hosts automatically.
- [ ] Avoid fixed `container_name` or fixed host ports on services meant to scale across replicas.
- [ ] Know that sharing a service name on a Docker network does not guarantee proper load balancing or health-aware proxying.
- [ ] Confirm the app is stateless or handles sessions, caches, uploads, and job concurrency safely before raising N.
- [ ] Understand `cpus`, `mem_limit`, and `pids_limit` are resource caps, not autoscaling triggers.
- [ ] Budget combined capacity across replicas plus downstream dependencies such as DB connection pools, queues, and external APIs.
- [ ] Distinguish `restart` policies on process exit from `unhealthy` healthcheck status.
- [ ] Never equate same-daemon restarts with self-healing when **an entire host** goes down.
- [ ] Never scale databases by multiplying containers without DB-supported replication/HA topology.
- [ ] Understand autoscaling needs metrics, a controller, min/max bounds, stabilization, a scheduler, and cluster capacity.
- [ ] Know Swarm/Kubernetes offer desired-state reconciliation, while Swarm lacks built-in CPU HPA like Kubernetes.
- [ ] Distinguish pod/workload autoscaling from **node autoscaling**.
- [ ] Plan graceful stops, retries, readiness, and data durability across scale up/down and failure recovery.
- [ ] Use isolated test projects/daemons, observe `ps`/logs/metrics, and clean up within the proper scope.

**Question 1:** You run `docker compose up -d --scale api=3`. If traffic doubles later, will Compose automatically create a fourth replica? **No.** That command only sets the replica count for that run. An operator or an external controller must make a new scaling decision.

**Question 2:** Does setting `restart: always` ensure the API moves from Host A to Host B if A loses power? **No.** Restart policies are executed by the local daemon; rescheduling requires a multi-node orchestrator and surviving cluster infrastructure.

**Question 3:** An API has a `healthcheck` returning unhealthy while its process keeps running. Does local Docker Compose automatically kill and replace that replica? **Not by default.** Health status is a signal; Engine restart policies do not fire solely on `unhealthy`.

**Question 4:** Why cannot three `api` containers all publish `127.0.0.1:18080:8000` on one host? **Because they contend for the same host IP/protocol/port.** Have backends listen on an internal port behind a dedicated gateway/load balancer.

**Question 5:** If you run three replicas with `mem_limit: 256m`, has Docker pre-reserved exactly 768 MiB for them? **No.** That is the sum of configured ceilings, not pre-reserved memory or increased host capacity.

**Question 6:** Kubernetes HPA scales replicas from 3 to 5, yet the cluster has no node with sufficient free resources. What happens? **New pods remain pending**, because raising replica counts does not add nodes. Proper capacity or node autoscaling is needed.

**Question 7:** Can you scale PostgreSQL with `--scale db=3` to get an HA database? **No.** Multi-primary/replication/failover/storage require specialized designs; tripling database containers creates three separate DBs or risks severe data corruption if they share PGDATA improperly.

**Question 8:** `docker compose up --scale api=3` succeeds, yet Nginx keeps sending all requests to one old IP. Does that prove scaling failed? **Insufficient to conclude.** Verify container count and health via Compose, then inspect the proxy's DNS/upstream caching and load-balancing config.

**Conclusion:** **Manual scaling** with Docker Compose adjusts a service's container count on the active Docker daemon. **Autoscaling** requires metrics and a controller that actively adjusts replica counts under load; **multi-host self-healing** requires a cluster scheduler, multiple nodes, and reconciliation when workloads or nodes fail. `restart` and `healthcheck` in Compose are valuable for single-host operations, yet they do not turn a single host into a multi-node HA system. Design applications to be safely replicable, manage resources and data carefully, and choose Compose, Swarm, or Kubernetes based on real capacity, uptime, and operational complexity needs.
