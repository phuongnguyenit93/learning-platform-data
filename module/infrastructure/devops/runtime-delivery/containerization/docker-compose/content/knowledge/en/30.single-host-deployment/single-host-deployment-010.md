# Determining When to Migrate to Another Orchestration Platform

> **Chapter:** Single-Host Deployment  
> **Module:** DEVOPS_DOCKER_COMPOSE — Using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; practicing reproducible dev or integration test stacks, handling dependencies, secrets, persistent data, and runtime incidents.

A system comprising an API, PostgreSQL, Redis, a message broker, and workers can run cleanly from a single `compose.yaml` on one Linux machine. Each service has healthchecks, volumes, networks, and restart policies. As demand grows, the team adds worker replicas via `docker compose up --scale worker=3`. That **does not turn the stack into a multi-host fault-tolerant system**: all three workers still run on the same Docker Engine/host. If that machine loses power, the Docker daemon cannot automatically shift containers onto a standby host.

That raises the question: **Should we move off Docker Compose to another orchestration platform?** Never answer solely by container count, user count, or Kubernetes's popularity. A low-sensitivity internal tool can run cleanly on carefully operated single-host Compose for years. Conversely, a small service requiring **zero interruption when an entire host dies** may need a multi-node platform or managed architecture from day one.

The right decision compares **verifiable requirements** against the **actual capabilities of the current architecture**, factoring in the cost and operational skills required by a new platform. This lesson provides threshold signals, a decision matrix, scenario examples, and a safe Compose lab showing the difference between **scaling containers** and **surviving host failure**. It also covers planning incremental migrations while keeping verified images, protecting persistent data, and controlling rollbacks.

## 1. Learning Objectives and Prerequisites

After this lesson, you will be able to:

1. Explain what Docker Compose does well within a single **Docker Engine/host** and which requirements it does not inherently satisfy.
2. Distinguish **container restart**, **scaling replicas on one host**, **cross-host failover**, **auto-scaling**, and **rolling deployment**.
3. Use **SLOs**, **RTO**, **RPO**, maintenance requirements, growth forecasts, and fault tolerance to evaluate orchestration needs.
4. Identify single-host limits across CPU/RAM/disk, networking, persistent volumes, host ports, and power.
5. Evaluate requirements for multi-node scheduling, service discovery/routing, probes, deployment orchestration, secrets, network policies, and auditing.
6. Understand that moving to Kubernetes, Docker Swarm, Nomad, managed container services, or serverless containers each carry **distinct costs and scopes**; there is no one-size-fits-all default.
7. Run a two-service lab (`api` and `worker`), scale `worker` to three replicas, verify all run on one Docker daemon, and observe the effect of **manually** stopping the API.
8. Build an evidence-backed **decision record** with acceptance criteria and conditions to remain on Compose.
9. Prepare image digests, configs/secrets, healthchecks/readiness, graceful shutdown, data, and observability prior to migration.
10. Plan proof-of-concept testing, rollouts, host-failure testing, data migration, and safe rollbacks.

**Lab prerequisites:** Docker Engine or Docker Desktop running Linux containers, Docker Compose V2, permission to pull `python:3.12-alpine`, and a terminal:

```bash
docker compose version
docker version
docker context show
```

Run the lab **only on a personal/authorized test Docker daemon**. Never cut networks, kill daemons, reboot servers, delete volumes, or simulate host failures on machines serving real systems. Bash examples target Linux/macOS/WSL/Git Bash; PowerShell uses different syntax for some shell commands.

## 2. What Problems Does Docker Compose Solve Well?

Compose models a multi-container application declaratively: services, networks, volumes, configs, secrets, healthchecks, environments, dependencies, and resource constraints. It is particularly effective when the entire stack deploys to a **single Docker Engine** whose lifecycle the team can manage.

| Need | Common Compose Mechanism | Practical Benefit |
|---|---|---|
| Starting interdependent services | `services` and `docker compose up` | Reproducible dev/test stacks and certain single-host systems |
| Inter-service communication | Compose networks, service-name DNS | Avoids hard-coding container IPs |
| Retaining data across container recreations | Managed named volumes / bind mounts | Data survives container lifecycles when configured properly |
| Supplying configuration | `environment`, `env_file`, `configs`, `secrets` | Separates parts of code/images from runtime config |
| Ordering startup | `depends_on` with health/completion conditions | Reduces startup race conditions |
| Basic liveness tracking | `healthcheck`, `docker compose ps`, logs | Catches service-level readiness/process failures |
| Retrying after process exit | Docker restart policies | Auto-restarts under eligible container exit conditions |
| Scaling stateless services on one daemon | `docker compose up --scale worker=3` | Increases container count for that service on the host |
| Deploying pre-released images | `image`, `pull`, `up --no-build` | Avoids rebuilding on the deployment host |
| Tearing down test environments | `docker compose down`, controlled cleanup | Prevents leftover resources after jobs complete |

These capabilities are **substantial**. If real requirements are met by them—and the team maintains solid backups, restores, monitoring, security, and host patching—there is no mandatory technical reason to adopt a more complex platform.

**Limit to state clearly:** A normal `docker compose up` drives a single Docker endpoint/daemon. Having multiple Docker contexts or invoking Compose remotely **does not create a scheduler distributing replicas across hosts and migrating them when one host fails**.

## 3. What Does Container Orchestration Mean?

"Having multiple containers" does not equal "needing multi-node orchestration." An **orchestration platform** can provide one or more of the following, depending on product, version, and configuration:

- **Declarative desired state:** specify target instance/service counts; the control plane monitors and converges toward that state.
- **Scheduling/placement:** choose nodes with adequate resources, matching architectures, labels/taints/constraints, and fault-spreading rules.
- **Reconciliation:** recreate workloads when processes, containers, or nodes fail to meet requirements.
- **Service routing/discovery:** reach replicas whose IPs shift and remove/drain traffic from unready instances.
- **Rollout/rollback:** update versions incrementally, check readiness, and apply failure-handling strategies.
- **Autoscaling:** adjust replica counts by metrics/events when an autoscaler is deployed.
- **Resource/policy governance:** quotas, limits, namespaces/tenants, identities, secrets, and network policies where supported.
- **Operations:** auditing, monitoring, admission/change controls, and fleet-wide automation.

Yet the label "orchestrator" **does not guarantee** fault tolerance, security, autoscaling, or zero downtime out of the box. A **single-node** Kubernetes cluster remains a physical single point of failure. A multi-node cluster running **one replica** on a local-only volume still loses service or data when that node dies.

### 3.1. Distinguishing Five Easily Confused Behaviors

| Behavior | Question to Answer | Single-Host Compose |
|---|---|---|
| **Restart** | Process dies—can the container be started again? | Has Docker restart policies under matching conditions |
| **Scale on one host** | Can we spin up extra `worker` containers for a service? | Yes, via `--scale` within host resource/config bounds |
| **Cross-host reschedule** | Host A dies—do workloads automatically move to Host B? | **Not built in** for a Compose project on one Docker Engine |
| **Traffic-aware rolling update** | Are replicas swapped gradually respecting readiness/availability budgets? | No built-in multi-node rolling/traffic-shift controller like dedicated orchestrators |
| **Autoscale** | Do replica counts change automatically with queue/CPU/RPS and capacity? | No fleet autoscaler built into `compose.yaml` alone |

Sometimes a team builds proxies, load balancers, CI scripts, or watchdogs **outside Compose** to bridge gaps. Always evaluate the **entire system**—Compose **plus custom scripts**—not just YAML files. When homegrown glue becomes harder to maintain than a dedicated platform, that is a strong migration signal.

## 4. Strongest Signal: Requiring Survival When an Entire Host Fails

### 4.1. Restart Policies Do Not Solve Hardware Failures

```text
                LOAD BALANCER / CLIENT
                         |
                         v
            +---------------------------+
            | HOST A / Docker Engine    |
            |                           |
            | api-1   worker-1          |
            | api-2   worker-2          |
            |          worker-3         |
            | db-1 / local volume       |
            +---------------------------+
                         |
                HOST A LOSES POWER
                         |
                         v
             ALL replicas on A lost

        restart policy needs Docker Engine/host
        to come back online to take effect.
```

`restart: unless-stopped` or `restart: always` lets Docker restart **containers on that specific daemon/host** per policy. If the machine's disk dies, network drops, power fails, or VM is deleted, the Docker daemon has no means to recreate workloads on another machine.

**Suggested decision criterion:** If the system must **continue serving automatically after losing a host** without waiting for operators to restore the original host, single-host Compose **cannot satisfy** that requirement. Evaluate spreading workloads across failure domains with load balancing and appropriate orchestration/failover.

Even so, **switching platforms is only part of the answer**: databases, brokers, secrets, storage, and networks must also have failover plans. Placing three API pods across three nodes still fails if every request stalls on one PostgreSQL instance sitting on a dead machine.

### 4.2. SLO, RTO, and RPO Are the Language of Decisions

| Concept | Meaning | How to Apply |
|---|---|---|
| **SLO** (Service Level Objective) | Measurable quality/availability target | E.g., success rate and p95 latency over a time window |
| **RTO** (Recovery Time Objective) | Maximum target duration to restore service after outage | How long would fixing or reprovisioning a dead host take? |
| **RPO** (Recovery Point Objective) | Maximum acceptable data loss measured in time | How much data can backups/replication lose at most? |
| **Error budget** | Permissible error/downtime budget within SLO | Do maintenance and rollouts burn through the budget too fast? |

Illustrative scenarios (**hypothetical** numbers):

- An internal reporting tool can pause for 2 hours after host failure and restore from last night's backup. Single-host Compose can work well if runbooks demonstrably hit the agreed RTO/RPO.
- A payment API must keep serving when a physical server loses power, with a 5-minute RTO and near-zero RPO for transaction records. Single-host Compose with local volumes **falls short**; application, storage, and infrastructure must be designed and tested for those targets.

RTO/RPO are **targets**, not guarantees conferred by writing them into documentation. Rehearse controlled host-loss simulations and restore drills to measure real outcomes; any replacement platform must also prove it meets them.

### 4.3. Automated Recovery vs. Runbook-Driven Recovery

Some systems **do not need** automatic rescheduling. If tens of minutes of downtime are acceptable, you can stay on Compose and invest in:

1. Golden images/VM templates and infrastructure-as-code to provision replacement hosts.
2. Verified image digests stored in a registry.
3. Restore-tested backups/snapshots.
4. Periodically rehearsed restore scripts/routines.
5. DNS/reverse-proxy failover or planned endpoint cutovers.
6. Clear on-call/runbooks and timely monitoring alerts.

If manual recovery **misses RTO** or depends too heavily on one person, you have an operational gap that can justify investing in orchestration.

## 5. Scale Signals: Single Host Outgrows Resources

### 5.1. Adding Replicas Does Not Automatically Increase Total Capacity

```yaml
services:
  worker:
    image: example/worker:demo
    mem_limit: 512m
    cpus: 0.5
```

This is an illustrative snippet, not a runnable lab image. Scaling to three replicas on one host:

```bash
docker compose up -d --scale worker=3
```

creates three containers (if the service is scalable). Yet all three share resources from **one host/VM** and compete with databases, caches, the OS, filesystem cache, log collectors, and neighboring workloads.

| Scenario | Can Compose Scaling Help? | Limits |
|---|---|---|
| Workers process independent messages; host has spare CPU/RAM | **Potentially**, raises concurrency | Needs broker ack/idempotency semantics and total RAM checks |
| Single task needs 2 GiB RAM while container hard limit is 1 GiB | **No**, extra replicas do not give one task 2 GiB | Must change task design or resource limit |
| Host A is nearly out of RAM/disk | Usually no | Extra replicas can trigger OOMs and I/O contention |
| Need to utilize 5 separate Linux machines | Not automatic from one Compose project | Needs multi-host placement/scheduler or external automation |
| Need dynamic scaling by nightly queue depth | Not automatic in core Compose | Needs external autoscaling/controllers |

**Note:** `mem_limit` and `cpus` are caps/throttles, not pre-reserved allocations. Capacity planning must measure **actual usage, peaks, headroom, swap/I/O, and host tolerances**.

### 5.2. When Are Schedulers and Placement Needed?

A platform with a scheduler becomes valuable when you need to:

- Automatically pick nodes with spare CPU/RAM/accelerators/GPUs.
- Place workloads onto nodes matching architectures, drivers, or zones.
- Spread replicas across failure domains (nodes/zones) to avoid correlated outages.
- Isolate sensitive workloads from untrusted batch jobs.
- Reschedule services onto healthy nodes when a node drops.
- Treat multiple hosts as **a single managed capacity pool**.

Compose on one daemon **does not solve multi-host placement**. You can drive multiple Compose projects across machines via external automation, yet you are then building part of an orchestrator yourself and must evaluate its maintenance burden.

### 5.3. Do Not Wait Until CPU Hits 100% to Start Evaluating

Migration evaluations should begin from **demand forecasts and unmeetable constraints**, not only active outage alerts. Ahead of major traffic growth, measure scaling behavior and node-provisioning lead times before saturation hits. Still, there is no universal rule like "over 10 containers means you must adopt Kubernetes."

## 6. Version Updates: Zero-Downtime / Controlled Rollout Requirements

### 6.1. Compose `up` Can Recreate Containers

Example:

```bash
docker compose pull api
docker compose up -d --no-build api
```

When image or config changes, Compose recreates the container to apply the new settings. With a single API replica or fixed host port, this can create an **interruption gap**. `healthcheck` observes availability, yet does not execute a rolling update strategy managing minimum available replicas or traffic shifting.

Do not claim every `docker compose up -d` causes downtime—actual downtime depends on reverse proxies, multiple backend instances behind load balancers, stop/start sequencing, readiness, and traffic shifting. However, **plain Compose lacks built-in multi-node rollout orchestration with availability budgets and traffic routing like a dedicated orchestrator**.

### 6.2. Rollout Requirements That May Drive Migration

| Requirement | Example | Why It Matters |
|---|---|---|
| Maintain N ready instances | Never drop below 2 ready API replicas | Needs ordered replacement and availability budgets |
| Canary | Shift 5% of traffic to new image before ramping up | Needs traffic splitting and metrics |
| Blue/green | Both versions running; instant routing switch with quick rollback | Needs spare capacity and traffic cutover point |
| Automatic rollback | Halt/revert rollout if readiness/SLOs degrade | Needs integration between deployment controller and observability |
| Graceful draining | Wait for active requests/jobs before stopping | Needs app logic, load balancers, and termination configs |
| Narrow change windows | Deploy multiple times daily with minimal disruption | Automation and safety checks bring high value |

An external reverse proxy can enable blue/green on **one host**, yet if the host dies **both blue and green disappear together**. Distinguish **minimizing deploy interruption** from **surviving hardware failures**.

### 6.3. Orchestration Does Not Replace Application Design

Even when a platform supports rolling updates:

- Apps need accurate liveness/readiness probes.
- Shutdown must handle `SIGTERM`, close listeners, and stop accepting new jobs.
- Consumers need ack/retry/idempotency when messages redeliver.
- Database schema migrations must stay compatible across coexisting versions during rollouts.
- Sessions/cart state must be externalized when multiple replicas serve users.

If an application mishandles shutdown, even a stronger platform can still drop requests or duplicate work.

## 7. Routing, Service Discovery, and Load Balancing Across Replicas

### 7.1. Compose DNS Is Not a Complete HTTP Load Balancer

Inside Compose networks, service names let containers find one another. However, **DNS resolution does not replace a gateway/reverse proxy** with readiness filtering, sticky sessions if needed, circuit breaking, and designed traffic strategies.

If you scale a web service declaring:

```yaml
ports:
  - "8080:8080"
```

multiple replicas trying to bind host port 8080 will **collide**. Never scale replicas assuming Compose will synthesize a virtual IP or load balancer on a fixed host port.

### 7.2. When Routing Outgrows a Single Reverse Proxy

Signals favoring an orchestration platform:

- Need automatic load balancing across **multiple hosts** as instances scale up/down.
- Need continuous readiness-based removal of failing instances from traffic.
- Need traffic splitting/canarying or cross-zone failover.
- Multiple teams deploying independent services under shared routing/identity policies.
- Service-to-service policies, egress restrictions, and certificate rotation becoming unwieldy with stitched-together tools.

Still, **an orchestrator does not guarantee low latency or working failover upon installation**. Configure ingress/service networking, TLS, healthchecks, and verify behavior in fault tests.

## 8. Stateful Services: The Hardest Boundary When Migrating Platforms

### 8.1. Single Hosts Usually Use Local Volumes

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

This is a volume snippet, **not runnable** without PostgreSQL bootstrap/credentials. Named volumes preserve data across container recreations **on the same host/volume backend**, yet never automatically copy bytes to another host.

When Host A dies, a scheduler can launch a DB pod/container on Host B, yet **cannot magically make PostgreSQL data on Host A's local disk appear on Host B**. You need cross-node storage, database replication, backup/restore, or a managed HA database.

### 8.2. Data RTO/RPO Requires Dedicated Architecture

| Component | State/Data | Questions to Resolve Before Migrating |
|---|---|---|
| Stateless API | No durable state in local writable layer | Are sessions, uploads, and caches externalized? |
| PostgreSQL/MySQL | Transactional data, WAL, schema | Replication, backups, failover, restore drills, migrations |
| Redis cache | TTL cache, evictions, rebuildable or not | Separate pure cache from irreplaceable business data |
| RabbitMQ/brokers | Queues/messages/acks | Durability, queue topology, consumer recovery, idempotency |
| File uploads | User objects/data | Object storage / replicated filesystem, permissions/retention |
| Configs/secrets | Keys/certs/passwords | Secret store/rotation, identities, CA/trust policies |

**Never use `docker compose down -v` to migrate or roll back a database.** It can wipe named volumes. Platform moves require consistent backups, tested restores, verified permissions, and planned cutovers.

### 8.3. You Can Migrate Only Stateless Tiers First

You do not have to move every service at once. A lower-risk path often looks like:

1. Keep DBs/brokers on managed services or hosts with dedicated HA/backups.
2. Migrate stateless APIs/workers to a scheduled platform.
3. Configure secrets and network identities for the new environment.
4. Test latency, connection pooling, migrations, and cross-node failover.
5. Migrate stateful services only with clear justification and matching storage architecture.

Avoid "big bang migrations" when tier-by-tier transitions shrink blast radius.

## 9. Security and Governance: When Multiple Teams Operate Together

### 9.1. A Shared Host Carries Broad Risks

The Docker daemon holds elevated host privileges. Anyone or any CI job granted Docker socket access may manage other containers, mount host paths, or use privileges exceeding one application's scope. Putting two Compose projects onto two networks **does not create strong multi-tenant isolation**.

As an organization grows, needs may include:

- RBAC/identity isolating teams, namespaces/projects, or environments.
- Approval/admission policies blocking `privileged`, host mounts, or unverified tags.
- Network policies/egress controls and mTLS for sensitive flows.
- Secret managers with rotation, auditing, and no exposure via `docker compose config`.
- Quotas, resource requests/limits, and noisy-neighbor isolation.
- Separating build runners from production runtimes instead of sharing one Docker socket.
- Auditing who changed images, who deployed, and who accessed logs/data.

Governance alone can justify migrating platforms **even with few containers**. Yet verify the target product truly supports and that your team has **properly configured** those controls; a product name alone never secures a workload.

### 9.2. You Do Not Always Need a New Platform for Better Governance

With one host and one team:

- Narrow Docker access tightly and harden the host.
- Enforce GitOps/CI approvals and verified image digests.
- Separate secrets from Compose files and Git.
- Review port exposure, non-root users, capabilities, bind mounts, and resource limits.
- Centralize logs/metrics, backups/restores, and release audits.
- Maintain clear rollback paths.

These controls mitigate substantial risk **without** building a complex cluster.

## 10. Observability and Troubleshooting: What Changes Across Multiple Nodes?

### 10.1. One Host Can Still Be Inspected Directly

In single-host Compose:

```bash
docker compose ps -a
docker compose logs --no-color --tail=100
docker stats --no-stream
```

These help local diagnostics. However, when the host dies, logs in local writable layers or local log drivers become hard to reach. If recovery relies on SSHing into the failed host to read logs, you already have an operational flaw worth fixing before adopting a cluster.

### 10.2. Multi-Node Does Not Create Observability Automatically

Orchestrators introduce new failure modes: scheduling failures, node-not-ready states, control plane issues, ingress/gateway errors, volume attach failures, certificates, cluster DNS, and resource quotas. You need:

- Correlated logs, metrics, and traces linked by request ID.
- Node/container/service/pod readiness, restarts, OOMs, and rollout metrics.
- Alerts tied to user-impacting SLOs instead of raw container counts.
- Dashboards, runbooks/on-call, and diagnostics across node loss.
- Auditing of changes vs. live runtime configurations.

If the team lacks capacity to operate this observability stack, a **managed** container service or a hardened single host may carry lower overall risk than self-hosting a cluster.

## 11. Safe Lab: Scaling 3 Workers Still Runs on One Docker Host

### 11.1. Lab Goals and Limits

The lab defines two services using `python:3.12-alpine`:

- `api`: HTTP endpoints `/ready` and `/info`, published at `127.0.0.1:18090` on the local Docker host.
- `worker`: Python process periodically printing its container hostname, publishing no host ports so it scales to multiple replicas.

The lab uses no database, bind mounts, named volumes, secrets, host networking, privileged containers, or daemon-killing commands. All containers live inside Compose project `compose-orchestration-decision-lab`.

**Use only a test Docker daemon.** This lab does **not** cut power, kill the daemon, or delete volumes to "prove" host failure. Those limits are analyzed in the section 4 diagram and the post-lab decision matrix.

### 11.2. Directory Structure

```text
compose-orchestration-decision-lab/
  compose.yaml
```

Create a dedicated directory and save `compose.yaml` below inside it. Do not add fixed `container_name` values or host ports on `worker`, as either breaks scaling.

### 11.3. Complete `compose.yaml` File

```yaml
name: compose-orchestration-decision-lab

services:
  api:
    image: python:3.12-alpine
    user: "65534:65534"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    mem_limit: 128m
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
    command:
      - python
      - -u
      - -c
      - |
        import json
        import socket
        import time
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        started = time.monotonic()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/ready":
                    payload = {"status": "ready"}
                elif self.path == "/info":
                    payload = {
                        "service": "api",
                        "container_host": socket.gethostname(),
                        "uptime_seconds": int(time.monotonic() - started),
                    }
                else:
                    self.send_error(404, "Not Found")
                    return
                data = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        print("API_STARTED", socket.gethostname(), flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready',timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
    ports:
      - "127.0.0.1:18090:8080"
    restart: unless-stopped

  worker:
    image: python:3.12-alpine
    user: "65534:65534"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    mem_limit: 96m
    command:
      - python
      - -u
      - -c
      - |
        import socket
        import time

        name = socket.gethostname()
        print("WORKER_STARTED", name, flush=True)
        while True:
            print("WORKER_ALIVE", name, flush=True)
            time.sleep(15)
    restart: unless-stopped
```

**Why is this file designed this way?**

| Detail | Reason |
|---|---|
| Same Python image | Avoids building custom app images, keeping focus on Compose runtime |
| `api` binds loopback `18090` | Prevents exposing demo HTTP on all interfaces |
| `worker` omits `ports` | Scales cleanly without host-port collisions |
| No `container_name` | Allows Compose to create multiple containers for one service |
| `restart: unless-stopped` | Illustrates restart policy **on the current host**, not multi-host failover |
| `mem_limit` | Prevents demo services from using unbounded memory per config |
| Non-root, read-only, `cap_drop` | Minimizes lab privileges; no mounts or secrets needed |
| API `/ready` | Illustrates simple HTTP process readiness; **no dependencies** to check |
| `WORKER_ALIVE` logs | Makes multiple distinct processes/replicas visible |

CPU/memory limits in YAML **do not guarantee resource reservations**, and Docker Desktop/Engine require matching cgroup support. The lab measures neither production throughput nor availability.

### 11.4. Validate the Model Before Starting

From the directory holding `compose.yaml`:

```bash
docker context show
docker compose config --quiet
docker compose config --services
```

Expect `api` and `worker`. Do not run if Docker context points to a production daemon or an unauthorized shared host.

### 11.5. Start One API and Three Workers

```bash
docker compose up -d --scale worker=3
docker compose ps -a
docker compose logs --no-color --tail=35 worker
```

Expected:

- One `api` container and three `worker` containers.
- Workers log three distinct container hostnames.
- Only one HTTP host port is published by `api`.

Test API from local host / Docker Desktop:

```bash
curl -fsS http://127.0.0.1:18090/ready
curl -fsS http://127.0.0.1:18090/info
```

Expected JSON equivalent to:

```json
{"status":"ready"}
```

and:

```json
{"service":"api","container_host":"<container-hostname>","uptime_seconds":12}
```

`uptime_seconds` varies with time; `<container-hostname>` is an illustrative placeholder, not an exact literal value. In Windows PowerShell, you may use `Invoke-RestMethod -Uri http://127.0.0.1:18090/info`.

If port `18090` is busy, change **only the host port** in `compose.yaml` to a free loopback port, run `config --quiet`, run `up` again, and update `curl` URLs to match. Never change to `0.0.0.0` just to resolve a port conflict.

### 11.6. Confirm All Three Replicas Share One Docker Daemon

```bash
docker context show
docker info --format 'engine_name={{.Name}}'
docker compose ps -q worker
docker stats --no-stream
```

`ps -q worker` prints three container IDs, yet **every command talks to the exact same single Docker Engine via the active context**. You cannot conclude from those IDs that workloads spread across three different hosts. Each replica gets its own container IP/hostname while still depending on that single host/daemon.

Observe the containers Compose manages:

```bash
docker compose ps -a
docker compose logs --no-color --tail=10 worker
```

In real stacks, verifying failure-domain dispersion requires evidence from scheduler/node placement, **not** merely counting container IDs.

### 11.7. Test a Controlled Interruption — Stop Only the Lab API Service

**Do not stop or kill the Docker daemon/host.** Stop only the lab project's `api` service:

```bash
docker compose stop api
docker compose ps -a
curl -i http://127.0.0.1:18090/ready
```

Expect `curl` to fail connecting while `api` is stopped. This is an **intentional failure**: the lone API stopped, even while all three workers keep running and logging `WORKER_ALIVE`.

**Note:** A manually stopped container is not immediately restarted by restart policies; Docker handles manual stops separately. Never assume `restart: unless-stopped` means "whenever stopped, immediately start again."

Restore:

```bash
docker compose start api
docker compose ps -a
curl -fsS http://127.0.0.1:18090/ready
```

Wait for the API listener/health to settle and retry if a request immediately after `start` fails. This test **does not simulate host loss**; it simply proves extra workers do not create extra API instances or load balancing for the API.

### 11.8. Clean Up the Lab Project

```bash
docker compose down
docker compose ps -a
```

The lab declares no named volumes or data bind mounts. Normal `down` removes project containers and networks; `python:3.12-alpine` may remain in the local image cache. Do not run `docker system prune` or delete Docker volumes belonging to other projects.

### 11.9. What the Lab Proved and Did Not Prove

| Observation | Conclusion |
|---|---|
| `--scale worker=3` created three replicas | Compose can scale a service within one daemon |
| Worker logs show three container hostnames | Separate containers/processes, **zero proof of multiple hosts** |
| One API publishes port 18090 | No multi-replica routing for the API |
| `docker compose stop api` breaks HTTP temporarily | API is a separate dependency point; extra workers don't cover it |
| `docker compose start api` restores HTTP | Manual service recovery works while the host stays alive |
| Host power loss not tested | RTO/RPO and multi-host failover remain unmeasured |

The next step is not "kill the host to prove it." Define **real requirements**, then execute a **controlled fault test in staging/test clusters** if evaluating multi-node options.

## 12. Decision Matrix: Stay on Compose or Evaluate Another Platform?

### 12.1. Apply Hard Requirements Before Scoring Trade-Offs

Some requirements are **mandatory gates** that cannot be "outweighed" by low cost:

| Hard Gate Question | If Answer Is **Yes** | Consequence |
|---|---|---|
| Must workloads continue serving automatically on complete host loss without manual recovery? | Single-host Compose alone cannot meet this | Need multi-failure-domain/failover architecture; evaluate orchestrators or managed platforms |
| Can one host no longer meet peak capacity and cannot be scaled up adequately? | Workloads must span multiple hosts | Need multi-host scheduler/orchestration or cross-host distribution |
| Must rollouts enforce ready-replica minimums and policy-driven traffic shifts beyond current tooling? | Need proven deployment orchestration | Evaluate fitting platform + gateway/controller |
| Does the organization require multi-team tenancy/RBAC/policies/central audit unmet by current setup? | Governance gap exists | Evaluate platform or managed service with verified controls |
| Can a single host and local volume no longer meet data RTO/RPO? | Storage/HA/backup architecture must change | **Solve the data plane**, potentially independently of the orchestrator |

**Critical point:** Not every "Yes" leads to **Kubernetes**. "Needing multiple hosts" is an architectural requirement; solutions can be managed containers, Swarm, Nomad, Kubernetes, or HA VM designs. Match the product to concrete requirements.

### 12.2. Operational Pain Scoring Rubric

For non-gate requirements, score using:

- **0 — Satisfied:** Current Compose + processes meet requirements, backed by tests/evidence.
- **1 — Minor friction:** Met with simple, low-risk automation.
- **2 — Significant gap:** Requires heavy manual toil or fragile custom controllers.
- **3 — Unmet:** Misses SLO/security/capacity targets or relies on unreliable workarounds.

| Criterion | Evidence to Collect | Score 0–3 |
|---|---|---|
| Recovery from node/host failure | Recovery duration on host loss, restore drills | __ |
| Zero-downtime deployment | Release logs, downtime, p95/p99 errors | __ |
| Scale and placement | Peak CPU/RAM, backlogs, capacity forecast | __ |
| Autoscaling | Hourly load variance, time-to-scale | __ |
| Routing/discovery/traffic control | Replica counts, gateway, canary needs | __ |
| Security/governance | RBAC, secrets, auditing, exception workflows | __ |
| Storage/data recovery | RTO/RPO, failover, backup/restore tests | __ |
| Operational toil | On-call hours, manual steps, incident frequency | __ |

**Do not sum scores into an arbitrary "vendor threshold."** Scoring structures qualitative discussion and highlights PoC focus areas. One unmet **hard gate** justifies an evaluation even if everything else scores 0. Conversely, a high container count with zero meaningful gaps is **not** a technical reason to migrate.

### 12.3. Weigh Switching Costs Against Expected Value

Consider all of:

1. **Current cost:** incident response time, downtime, on-call burden, maintaining custom automation, idle standby capacity.
2. **Migration cost:** code changes, CI/CD, networking, secrets, storage, testing, training, and rollback paths.
3. **Ongoing platform cost:** cluster/control-plane upkeep, upgrades, security patching, monitoring, scheduling incidents.
4. **Migration risk:** topology changes, runtime differences, data moves, routing bugs, temporary SLO dips.
5. **Expected value:** satisfying hard requirements, fewer human errors, faster releases, multi-host utilization.

A managed platform cuts cluster-operations toil at the cost of service fees, platform limits, and lock-in. A self-managed platform offers flexibility yet demands SRE/platform engineering; assess **actual team capability**, not just license cost.

## 13. Three Illustrative Decision Scenarios

### 13.1. Small Internal Tool: Stay on Compose

**Assumptions:** Internal dashboard for a few dozen users, API + PostgreSQL, 30-minute maintenance windows permitted; nightly backups exist, standby host can be rebuilt within agreed recovery windows. Owner approved the potential data loss window.

**Conditional recommendation:** Keep single-host Compose and invest in backup verification, alerts, image digests, host patching, and restore runbooks. Do not migrate merely out of a belief that "production shouldn't use Compose."

**Must verify:** When a VM dies, does restore **actually** hit RTO/RPO? A backup that merely "ran in cron" without restore testing is insufficient evidence.

### 13.2. Fast-Growing Batch Worker: Start with Capacity and Concurrency

**Assumptions:** Workers consume a queue concurrently; one host still has spare CPU/RAM yet backlogs grow hourly; jobs are idempotent and retry-safe. DB/broker are separately managed services.

**Reasonable first action:** Measure CPU/RAM/IO, scale several replicas in Compose, tune concurrency limits, and track queue age/processing time. If projected growth outstrips one host or requires queue-depth autoscaling, evaluate schedulers/managed workers.

**What not to do:** Blindly crank `--scale` high on one host without checking memory/OOM and DB/broker throughput. Also avoid migrating an unchanged local DB into a cluster prematurely without need.

### 13.3. Customer-Facing API Needing Host-Loss Tolerance: Evaluate Multi-Node

**Assumptions:** API has a high SLO and must keep serving when a host fails; waiting for machine reprovisioning is unacceptable. Data lives on an HA DB, sessions are stateless, and TLS load balancing exists.

**Action:** Evaluate platforms with multi-node placement and readiness-aware routing; test failure domains, rolling updates, autoscaling, observability, and rollbacks. Managed orchestration or a well-operated cluster may fit better than single-host Compose.

**Acceptance criterion:** During an **authorized staging node-loss test**, request success rate, recovery time, and data integrity must meet targets. "Built a 3-node cluster" without fault testing **is not** proof of HA.

## 14. Choose the Target Platform by Needs, Not Hype

The options below are **not equivalent in configuration, APIs, permissions, or operational models**. Verify current capabilities, pricing, and regional support before deciding.

| Deployment Option | When It Fits | What Must Be Evaluated Carefully |
|---|---|---|
| **Compose + host automation** (systemd, IaC, CI, backups) | One host, acceptable downtime, small team | Host-loss recovery, manual rollouts, shared data, daemon security |
| **Multiple hosts driven by external Compose automation** | Small host count, custom scope, full control plane unneeded | DIY scheduling, service discovery, health/failover, drift, operational toil |
| **Docker Swarm mode** | Want Docker's service/node model with moderate complexity | Specific features/limits, networking, rolling updates, storage, lifecycle; `docker stack deploy` differs from Compose |
| **Kubernetes / managed Kubernetes** | Large workloads/fleets needing scheduling, controllers, policies, ecosystem, deploy controls | Cluster ops, ingress, CNI, CSI storage, RBAC, observability, dev experience, cost |
| **Nomad or similar orchestrator** | Want multi-node scheduling aligned with existing team skillset | Networking/identity/secrets/service discovery integrations and operations |
| **Managed container services** (e.g., task/service runtimes) | Want provider-managed runtime/scheduler, minimal node ops | Cloud IAM, routing, resource pricing, networking/storage, portability |
| **Serverless container platforms** | Stateless HTTP/event workloads, spiky traffic, minimal host ops | Cold starts, execution limits, request timeouts, background work, stateful connections, cost |

**Distinctions to keep clear:**

- "Docker Swarm" is an **orchestration mode** distinct from running `docker compose up` on a single Docker Engine.
- Kubernetes does not parse Compose YAML identically to Docker Compose; migration requires mapping into Services, Deployments/Jobs, ConfigMaps/Secrets, storage, probes, and network policies.
- Managed container services may not accept Docker Compose files as direct deployment APIs, requiring translation into platform formats.
- Multiple hosts do not equal multiple **failure domains** if they share one physical hypervisor, switch, SAN, or availability zone.
- Never self-host a multi-node cluster merely to avoid typing `docker compose up`; prove the functional gap and total cost of ownership first.

## 15. What to Prepare **Before** Migrating

### 15.1. Artifacts: Build Once, Deploy the Same Verified Image

Never **rebuild** the same source separately for the Compose host and the cluster. A sound pipeline:

```text
Commit / dependency locks
          |
          v
    Build image once
          |
          v
Unit/integration/security checks
          |
          v
Registry + verified digest
          |
     +----+-------------------+
     |                        |
     v                        v
Compose staging        Platform staging
     |                        |
     +-- Compare behavior/metrics --+
                 |
                 v
          Promote exact digest
```

A mutable tag like `:latest` does not prove two environments ran the exact tested artifact. With multi-platform index digests, hosts on different architectures run different platform-specific image IDs; verify both manifest/index digests and per-platform architectures.

### 15.2. Application Readiness and Shutdown

Before migrating:

- Liveness reflects process aliveness without heavy network dependencies that cause cascading restarts.
- Readiness reflects ability to handle traffic/jobs cleanly without harmful side effects.
- Apps tolerate DNS/IP shifts, TCP resets, and DB/broker restarts.
- `SIGTERM` and graceful shutdown finish in-flight requests within allowed timeouts.
- Critical sessions/caches/data are never kept solely inside container writable layers.
- Background workers enforce ack/retry/idempotency to prevent duplicate side effects.
- Memory/CPU requests/limits come from real measurements, never random guesses.

If an app is not ready to run across multiple replicas, moving to an orchestrator exposes **concurrency and shared-state bugs** rather than curing them.

### 15.3. Networking and Secrets

Compose DNS names like `db` and `cache` apply inside Compose networks. New platforms have different service discovery/namespaces, DNS naming, and firewalls. Review:

1. Internal hostnames/ports and public ingress endpoints.
2. TLS, certificates, mTLS, and network egress.
3. Least-privilege secrets and identities; never commit passwords to Git.
4. RBAC and deployment agent/CI permissions.
5. Database/broker reachability, connection limits, and network policies.
6. Bind mounts: single-host paths **do not appear on other nodes**; move to images, configs, secrets, or proper volumes.

Local Compose `secrets` provide files; it is not an encrypted central secret manager with rotation. Verify the target platform's actual secret backend API and access controls.

### 15.4. Stateful Migration and Schema Compatibility

Inventory all named volumes, external volumes, bind mounts, databases, brokers, and object stores:

| Item | Question |
|---|---|
| Source of truth | Which store holds authoritative data? |
| Size/copy time | How long will cutover take; is incremental sync needed? |
| Consistency | Do backups ensure transactional consistency? |
| RPO | How much data could be lost during cutover/failback? |
| RTO | How do we restore if the target cluster fails? |
| Schema migration | Can old and new app versions run concurrently? |
| Ownership | Do UID/GID, ACLs, SELinux, or volume permissions change? |
| Rollback | Is there a path back without losing new writes? |

**Never migrate a DB by hot-copying an actively written data directory outside DB-supported backup/replication tools.** Also never assume editing `volumes:` in YAML moves data automatically.

## 16. Phased Migration Plan and Acceptance Criteria

### 16.1. Phase A — Gather Evidence and Lock Targets

Create a decision record:

```text
Service/system:       <identifier>
Business owner:       <owner>
Current topology:     Compose / Docker Engine / host / zones
SLO / RTO / RPO:      <approved targets>
Actual recovery:      <restore drill measurements>
Peak CPU/RAM/I/O:     <metrics>
Current data stores:  <DB/volumes/brokers>
Gap/hard requirement: <unmet criteria>
Candidate platforms:  <options>
Success criteria:     <specific metrics/thresholds>
Rollback owner:       <person and runbook>
```

This is a **template to populate**, not a deployment manifest. Numbers must come from monitoring, incident logs, backups/restores, and tests—not wishful thinking.

### 16.2. Phase B — Proof of Concept First, Without Production Data

Pick a representative stateless API/worker:

1. Pull the exact image digest from the approved registry.
2. Configure env/secrets/TLS/networking/service discovery on the target platform.
3. Run health/readiness probes and real-client smoke tests.
4. Scale replicas across multiple configured nodes/failure domains.
5. Run an **approved node-failure test in a test environment**, measuring recovery/SLO.
6. Test rolling updates, rollbacks, capacity exhaustion, and quotas.
7. Collect logs/metrics/operating costs and compare against the Compose baseline.

If the PoC fails criteria, stop and revisit architecture; never declare migration successful just because `kubectl get pods` or a dashboard turns green.

### 16.3. Phase C — Parallel Staging and Cutover Selection

- Use staging with **synthetic/anonymized** data per policy.
- Shift traffic carefully via reverse proxy/LB/DNS/gateway without exposing public DB ports.
- Verify request paths, p95/p99 latency, error rates, retries, and network timeouts.
- Compare app config/secret behavior between Compose and the new platform.
- Rehearse failback/rollback including state written while running in parallel.
- Cap canary traffic/concurrency and define abort triggers.

Depending on architecture, running two systems side-by-side risks **double writes, duplicate consumers, or queue contention**. Never mirror side-effecting traffic purely for benchmarking; account for idempotency and workload isolation.

### 16.4. Phase D — Production Migration and Rollback

Proceed only when:

1. Go/No-Go and rollback authority owners are designated.
2. Image digests, configs, and secret sources are reviewed.
3. Data consistency/backup/cutover plans are locked.
4. Monitoring, alerts, and on-call staff are ready.
5. Traffic ramp-up limits and halt thresholds are set.
6. Rollback path does not depend on **deleting data/volumes**.
7. Testing proved the new platform meets key SLO/RTO/RPO targets.

During rollout, retain the ability to revert to Compose while architecture and data stay compatible; some DB migrations cannot roll back immediately, requiring expand/contract and fail-forward plans.

### 16.5. Phase E — Post-Migration Operations

Decommission the old Compose host only after traffic and background jobs no longer rely on it, backups/restores are confirmed, old secrets are revoked per procedure, and logs/artifacts are archived per retention. Never run `docker compose down --volumes` on production as a final "clean up" step.

Review **on-call load, cost, complexity, new failure modes, and deploy velocity** over several cycles to validate whether the migration delivered real value.

## 17. Staying on Single-Host Compose: Checklist for Doing the Controllable Parts Well

When no hard requirement forces migration, harden single-host operations:

| Area | Recommended Practices |
|---|---|
| **Host** | Patch Docker Engine/OS, restrict Docker access, firewall, SSH, monitor disk/CPU/RAM |
| **Images** | Build once, test, scan, sign/verify provenance, deploy by digest where appropriate |
| **Secrets** | Inject at runtime, never commit passwords to YAML/public `.env`, rotate regularly |
| **Networking** | Publish only required ports, loopback-bind admin/dev, TLS gateway for public endpoints |
| **Resources** | Set CPU/memory/PIDs limits, watch OOM/IO, keep capacity headroom |
| **Dependencies** | Healthchecks, `depends_on` for startup, client-side retries/reconnects |
| **State** | Named volumes/managed data, periodic backup/restore, never wipe volumes lightly |
| **Lifecycle** | Graceful shutdown, right restart policies, safe `stop`/`up`/`down` practices |
| **Observability** | Off-host logs/metrics, SLO-based alerts, runbooks with clear on-call owners |
| **Recovery** | Images + configs/IaC, fresh host provisioning, restore drills, measured RTO/RPO |
| **Releases** | CI tests, approvals, smoke tests, image rollback, migration compatibility |

**A well-operated single host** often beats a multi-node cluster that no one has the capacity to run properly. The goal is meeting required reliability, security, and cost—not maximizing tech complexity.

## 18. Common Misconceptions That Lead to Bad Migration Decisions

### 18.1. "More Than N Containers Means You Must Move to Kubernetes"

**There is no universal threshold.** Container count is only one scale clue; SLOs, host failure domains, data, routing, team skills, and operating costs drive the decision.

### 18.2. "`docker compose up --scale worker=3` Means Three Hosts"

**False.** All three replicas launch on the single selected Docker Engine. Scaling never implies a multi-host scheduler.

### 18.3. "`restart: always` Keeps the Service Up When the Machine Dies"

**False.** Docker restart policies need an active daemon/host. Hardware death requires restoring or failing over elsewhere.

### 18.4. "Adding Three Kubernetes Nodes Gives a Local DB Automatic HA"

**False.** Storage, replication, consistency, and data failover require explicit design. Schedulers do not magically copy local PostgreSQL data directories across nodes.

### 18.5. "Docker Compose Cannot Be Used in Production"

**False as an absolute.** Compose fits single-host workloads with matching requirements and disciplined operations. It simply **is not** a built-in multi-node orchestrator.

### 18.6. "Switching Platforms Gives Zero-Downtime Out of the Box"

**Not automatically.** Readiness, capacity, traffic shifting, graceful termination, DB schema compatibility, and rollout strategy determine actual behavior.

### 18.7. "With a Load Balancer, Every Error Self-Heals"

**False.** If every backend sits on one host or a lone DB dies, an LB cannot conjure missing capacity. Failure domains and stateful dependencies dictate resilience.

### 18.8. "A Single-Node Kubernetes Cluster Eliminates Single Points of Failure"

**False.** Control-plane complexity increases while the physical failure domain remains one node.

### 18.9. "Just Convert the Compose File to Kubernetes and Done"

**False.** Networking, storage, probes, Deployments/Jobs, secret injection, policies, resource requests/limits, and operational commands all follow different semantics. Review and testing are essential.

### 18.10. "Migrate All Stateful Services into the Cluster on Day One"

**High risk.** DBs/brokers/uploads have delicate migration, replication, restore, and ack semantics. Migrate stateless tiers first where appropriate and build a dedicated data plan.

### 18.11. "Moving to a Managed Platform Is Always Cheaper"

**Uncertain.** Per-request/CPU/memory/network/egress/storage fees, operations, lock-in, and service limits vary by workload. Model costs from real usage and error budgets.

### 18.12. "We Can Pick the Right Platform by Gut Feel Without SLO/RTO/RPO"

**Unreliable.** Without measurable criteria, you can neither pinpoint what Compose lacks nor verify how much a new platform helps. Gather data and confirm requirements first.

## 19. Signal Diagnostic Table: Fix Compose or Evaluate Orchestration?

| Symptom | Do Not Jump to Conclusion | Reasonable Action |
|---|---|---|
| App container restarts repeatedly | "Need a cluster" | Check OOMs, exit codes, logs, health, memory leaks, configs |
| API slows when queue backs up | "Need an autoscaler" | Profile DB/broker, memory, backlogs, worker concurrency, capacity |
| Host port conflict when scaling API | "Compose is useless" | Design reverse proxy/ingress; separate host ports from internal service ports |
| Deploy drops traffic for a few seconds | "Must migrate immediately" | Check SLOs; see if single-host blue/green proxy meets needs |
| Host failure wipes out all APIs | "Just add replicas" | Define RTO; spread replicas across failure domains with failover |
| Database loses data on host error | "A scheduler will fix it" | Fix backups/replication/storage consistency and RPO |
| Need more hosts because RAM is full | "Raise `mem_limit`" | Capacity planning, multi-node placement, resource governance |
| Two teams share one Docker socket | "Separate Compose networks suffice" | Enforce Docker/runner isolation, RBAC, and policies |
| Every rollout requires SSHing across multiple hosts | "Write another Bash script" | Measure toil and evaluate desired-state deployment controllers |
| Pilot cluster fails more often than old setup | "More complex means better" | Review operational readiness, managed options, or defer migration |
| QA/dev stacks spin up/down frequently | "Need a multi-node platform" | Compose profiles/project isolation/CI cleanup may suffice |
| Must stay up when an availability zone drops | "Three nodes in one zone suffice" | Design multi-zone, HA data plane, DNS/LB, and test zone loss |

## 20. Decision Checklist and Self-Check

- [ ] I documented the service's SLO, RTO, RPO, and business impact.
- [ ] I distinguish **process failure, container failure, host failure, zone failure**, and data-store loss.
- [ ] I understand Docker restart policies **do not** reschedule workloads onto other hosts.
- [ ] I know `--scale` on single-host Compose does not create multiple failure domains.
- [ ] I measured CPU/RAM/IO/peaks, queue backlogs, networking, and capacity forecasts.
- [ ] I tested backup/restore and know actual recovery time and data loss, not just paper plans.
- [ ] I recognize uptime across host loss can be a **hard gate** requiring a different architecture.
- [ ] I separate rollout availability from host-level HA.
- [ ] I evaluated proxies, routing, readiness, TLS, and host ports before scaling APIs.
- [ ] I evaluate data persistence, DB/broker HA, migrations, and RPO independently of schedulers.
- [ ] I do not assume Kubernetes/Swarm/managed services automatically secure or stabilize everything.
- [ ] I evaluated RBAC, secrets, network policies, multi-team tenancy, and auditing against real needs.
- [ ] I understand operational overhead and costs for both current and target platforms.
- [ ] I have an evidence-backed decision record with owners and Go/No-Go criteria.
- [ ] I preserve **verified image digests**, avoiding arbitrary rebuilds during migration.
- [ ] I prepared readiness/liveness, graceful shutdown, resource limits, and retry/idempotency.
- [ ] I never bind single-host paths pretending they provide multi-node storage.
- [ ] I have a secrets/config/TLS/network plan for the target platform.
- [ ] I ran a PoC across **true multiple failure domains**, not just multiple container IDs.
- [ ] I run node-failure tests only inside approved test environments.
- [ ] I have an incremental rollout, metrics, traffic safeguards, and rollback/fail-forward plan.
- [ ] I never delete named volumes to roll back or cut over production.
- [ ] If staying on Compose, I have host hardening, backups, alerts, and runbooks sufficient for targets.

**Self-Check Questions**

1. When a Docker daemon dies, does `restart: unless-stopped` automatically start containers on another host?
2. What does `docker compose up --scale worker=3` change, and what does it **not** change?
3. Does a single-node Kubernetes cluster solve surviving host loss? Why or why not?
4. How do SLO, RTO, and RPO differ, and how do they drive platform migration decisions?
5. Why is container count not a universal threshold for adopting orchestration?
6. When an API uses a fixed host port, what must be redesigned before scaling multiple replicas?
7. Do healthchecks and `depends_on` alone guarantee the backend reconnects automatically if the DB drops?
8. Why can't a load balancer save all replicas if they live on the same host?
9. Does a scheduler automatically move PostgreSQL data in a local named volume to a new node?
10. Can a stateless API and stateful PostgreSQL use different migration strategies?
11. When might managed container services make more sense than self-hosting a cluster?
12. Why is `docker compose ps` showing `running` insufficient proof that SLOs are met?
13. What risk arises from "staging ran one image, production rebuilt fresh" during migration?
14. Why does zero-downtime rollout depend on app design, networking, readiness, and DB schemas together?
15. How should a hard gate on host-loss survivability be handled if Compose scores well elsewhere?
16. What evidence must be gathered before starting a PoC on a candidate platform?
17. Why should power-loss or daemon-kill tests never run on production hosts?
18. What can leave a three-node cluster still acting as a single failure domain?
19. If a PoC on a new platform fails RTO/SLO targets, what should the team decide?
20. Why can a well-operated single-host Compose deployment still be the right choice for some production systems?

## 21. Official References

- [Docker Compose — Overview](https://docs.docker.com/compose/)
- [Docker Compose — Use Compose in production](https://docs.docker.com/compose/how-tos/production/)
- [Docker Compose CLI — up and scale](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose — Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Compose Specification — depends_on, healthcheck, and restart](https://docs.docker.com/reference/compose-file/services/)
- [Docker Engine — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Engine — Storage volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Engine — Swarm mode overview](https://docs.docker.com/engine/swarm/)
- [Docker Engine — Docker stack deploy](https://docs.docker.com/engine/swarm/stack-deploy/)
- [Kubernetes — Workloads](https://kubernetes.io/docs/concepts/workloads/)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Services and networking](https://kubernetes.io/docs/concepts/services-networking/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Resource management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — Pod disruption budgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [HashiCorp Nomad — Documentation](https://developer.hashicorp.com/nomad/docs)
- [AWS ECS — Documentation](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/Welcome.html)
- [Google Cloud Run — Documentation](https://cloud.google.com/run/docs)

**Remember:** **Only migrate off Compose when a critical requirement or operational gap cannot reasonably be met by the current architecture**, never merely due to container counts or tech trends. Compose can scale and restart containers **within one Docker Engine**, yet cannot reschedule them when **an entire host** dies. Use SLOs, RTO/RPO, capacity, rollout needs, security/governance, and operational costs as criteria; evaluate both the data plane and failure domains. If migration is warranted, start with a PoC and verified image digests, test host failures and rollbacks in approved environments, migrate tier by tier, and maintain a clear data recovery plan.
