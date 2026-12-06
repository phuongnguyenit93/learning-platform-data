# The Boundary Between Docker Commands and Availability Requiring an Orchestration Platform

## 1. A restarting container does not mean the service is highly available

A team deploys an API using the command:

```bash
docker run -d \
  --name orders-api \
  --restart unless-stopped \
  -p 18080:8080 \
  registry.example.invalid/orders/api:release
```

They check `docker ps` and see the container `Up`, test HTTP successfully, and conclude: "We have a Docker restart policy, so the system is self-healing and highly available." A few weeks later, the physical host loses power. Even though the image and volume still exist on disk, customers cannot reach the service until the node reboots or an engineer moves the service to another machine. On another occasion, the application hits a deadlock; the container stays `Up` while the HTTP endpoint stops responding. A restart policy cannot automatically detect or recover from all these situations.

The problem is not that `docker run` is useless. The problem is **using a container management command to imply an availability guarantee for the entire system**.

These questions must be separated:

- **Is the container running?** Docker Engine can answer via container state.
- **Is the application inside the container functioning properly?** This requires probes, logs, metrics, and business checks.
- **If the host dies, where will the workload be placed?** This requires multiple nodes, a scheduler, and sufficient capacity on remaining nodes.
- **When a task fails, who detects it and creates a replacement task?** This requires a control loop / desired state at the appropriate scope.
- **Which healthy replica is the client routed to?** This requires service discovery/load balancing, networking, and health-aware routing.
- **Are the database/queue/state still consistent?** This requires data architecture, replication, backups, idempotency, and dedicated recovery mechanisms.
- **Does changing versions drop connections?** This requires readiness, draining, rollout/rollback, compatibility, and SLOs.

This lesson belongs to the **Deployment and Recovery** chapter in the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module: learning Docker Engine, images/containers, networking, volumes, Dockerfile, BuildKit, Compose, resource control, and supply-chain security, while understanding the tool's limits when designing production systems.

**Core takeaway:** Docker CLI/Engine solves many operational tasks for **specific container objects**; an orchestration platform (*orchestrator*) solves **desired service state across a set of nodes, task placement and replacement, version updates, and traffic routing**. Yet even an orchestrator **does not automatically make a database HA, guarantee exactly-once transactions, or make an application meet its SLO**.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish point-in-time imperative commands from **desired state** and a **reconciliation loop**.
2. Know precisely what Docker Engine, restart policies, healthchecks, and Docker Compose can and cannot do.
3. Explain why a container being `Up` or having the right replica count **is not enough to prove availability**.
4. Distinguish **node failure**, **process failure**, **network partition**, **dependency failure**, and **business regression**.
5. Describe at minimum a multi-replica, multi-failure-domain architecture with a load balancer.
6. Understand scheduler, placement, service discovery, readiness, liveness, rollout, and rollback at the architectural level.
7. Compare the goals and limitations of Docker Compose, Docker Swarm, Kubernetes, and managed orchestration services.
8. Recognize limitations with stateful workloads, databases, queues, volumes, and backup/restore.
9. Design SLO, RTO/RPO, spare capacity, and observability criteria as the basis for choosing a platform.
10. Practice verifying restart policies and unhealthy status in a Compose lab, along with service reconciliation in an isolated Swarm lab.
11. Write layered runbooks and avoid destructive actions during an incident.
12. Make deployment decisions based on **failure characteristics and business requirements**, not merely familiarity with the CLI.

## 2. Four layers of responsibility: application, Docker Engine, orchestrator, and infrastructure

### 2.1 Responsibility map

```mermaid
flowchart TB
    CLIENT["Users / clients"] --> EDGE["DNS, external load balancer, TLS, WAF"]
    EDGE --> SVC["Service endpoint / routing to backend"]
    subgraph ORCH["Orchestration platform"]
        SPEC["Desired state / policy / rollout"]
        CTRL["Controller / reconciliation / scheduling"]
        SPEC --> CTRL
        CTRL --> SVC
    end
    subgraph NODES["Multiple hosts / failure domains"]
        E1["Host A: Docker Engine / runtime"]
        E2["Host B: Docker Engine / runtime"]
        E3["Host C: Docker Engine / runtime"]
        E1 --> A["Task API A"]
        E2 --> B["Task API B"]
        E3 --> C["Task API C"]
    end
    SVC --> A
    SVC --> B
    SVC --> C
    A --> DATA["Database / queue / state services"]
    B --> DATA
    C --> DATA
    DATA --> RECOVERY["Backups, replication, disaster recovery"]
```

This is a **logical diagram**, not a description of a specific production cluster. An orchestrator may use Docker Engine, containerd, or another container runtime depending on the product. Not every platform directly manages public DNS, TLS, databases, or backups.

| Layer | Primary responsibilities | Should not be expected to handle automatically |
| --- | --- | --- |
| **Application** | Handling HTTP/jobs, readiness, graceful shutdown, idempotency, transactions | Simply having a running process means business logic is correct |
| **Docker Engine / runtime** | Creating/running/stopping containers, daemon networking/mounts, images, basic restart policies | Automatically redistributing workloads to another host when a host dies |
| **Standalone Compose** | Declaring/creating groups of containers, dependencies, networks, volumes on an Engine | Multi-node scheduler, quorum, or cluster-wide rollout |
| **Orchestrator** | Desired state, scheduling tasks, rescheduling when feasible, service endpoints, rollouts | Fixing code bugs, automatically creating business-consistent DB backups |
| **Network/edge** | Load balancing, DNS, routing, TLS, health checks, connection draining | Automatically restoring a database after data loss |
| **Infrastructure** | Hosts, zones, disks, private links, firewalls, capacity | Making apps stateless or providing required data consistency |
| **Data services** | Replication, leader/quorum, recovery, durable state | Equating "three DB containers" with HA |
| **CI/CD and operations** | Building/pushing artifacts, testing, deploying, rollback, monitoring/incidents | A deploy command returning exit 0 means the SLO is met |

### 2.2 Understanding "boundaries" does not mean abandoning Docker

Docker is a well-suited tool for packaging and running containers. When moving from a single host to a multi-host environment, you can still use **Dockerfile, OCI images, registries, container networking, and security principles**. What changes is **who is responsible for deciding how many replicas run, where they run, when they are replaced, how dead nodes are handled, and where traffic goes**.

In many systems, **Compose on a single host with a tested manual recovery procedure** is sufficient because business requirements tolerate bounded downtime. For systems that must maintain service during a node loss, **merely adding a restart policy operates at the wrong layer**.

### 2.3 Do not use "Docker" as a generic name for the whole stack

Terms that are frequently confused:

- **Docker CLI:** the interface that sends requests to the Docker daemon.
- **Docker Engine:** manages containers/images/networks/volumes on a single daemon host.
- **Docker Compose:** a model and CLI for running multi-service applications on Docker Engine; it does not turn into a distributed scheduler.
- **Docker Swarm mode:** a system for orchestrating services across multiple Docker Engine nodes with managers/workers, scheduling, and a routing mesh.
- **Kubernetes:** an orchestration platform with API/controllers/scheduler and a networking/storage ecosystem; it does not necessarily use Docker Engine as its runtime.
- **External load balancer/gateway:** a layer that may be provided by a cloud/provider, reverse proxy, or dedicated software.
- **GitOps/CI/CD:** workflows that update desired state and artifacts; distinct from the runtime state reconciliation controller.

Using accurate terminology prevents assigning "change image" work to a feature responsible only for "restarting a process."

## 3. Docker commands are point-in-time actions; orchestration is a continuous reconciliation loop

### 3.1 Imperative: "Execute this command"

Example:

```bash
docker run -d --name demo-api nginx:stable-alpine
docker ps
docker stop demo-api
docker rm demo-api
```

These commands instruct the Engine to perform an action at a **point in time**. Once `docker run` completes, Docker Engine can continue managing the container and its restart policy, but that command **does not represent a cluster-level declaration**: "Always maintain three API replicas across at least two different nodes."

A script that re-runs `docker run` after a failure still needs **somewhere to run the script, desired state, locking, error handling, inventory, quotas, networking, and fault tolerance for the script itself**.

### 3.2 Declarative: "The system must continuously converge to this state"

Desired example:

```yaml
service: orders-api
desired_replicas: 3
failure_domains:
  spread_across_nodes: true
image_digest: "<approved-image-digest>"
max_unavailable_during_update: 1
health_policy: "<defined-checks>"
```

This is a **conceptual schema for explanation**, **not an executable manifest for Swarm or Kubernetes**. It describes what the operator wants, rather than a `docker run` command.

An orchestrator reads desired state and repeats logic such as:

```text
desired: 3 tasks
observed: 2 healthy tasks
difference: 1 task missing

scheduler:
  find a node with available resources matching constraints
  create new task
  attach appropriate network/volume/secrets
  update service endpoints once the backend can serve

continue observing...
```

Orchestration does not mean "run a startup script and forget it." The core difference is a **control loop continuously comparing observed state against desired state**, within the mechanisms supported by the platform.

### 3.3 Reconciliation diagram

```mermaid
flowchart TD
    D["Desired state: 3 replicas"] --> OBS["Observe runtime/task/node state"]
    OBS --> CMP{"Does observed match desired?"}
    CMP -->|"Yes"| MON["Continue observing and wait for changes"]
    MON --> OBS
    CMP -->|"No"| PLAN["Analyze failure, capacity, constraints"]
    PLAN --> POSSIBLE{"Feasible action available?"}
    POSSIBLE -->|"Yes"| ACT["Create/remove/place task or update endpoint"]
    ACT --> OBS
    POSSIBLE -->|"No"| DEG["Record degradation, pending tasks, events/alerts"]
    DEG --> OBS
```

A control loop **does not create additional hardware**. If there is only one host and that host dies, there is nowhere left to run tasks. If three hosts share one power source or network switch, the shared risk remains. If the DB is a single point of failure, three API replicas cannot save the DB state on their own.

### 3.4 Drift can occur at two levels

**Configuration drift:** running parameters differ from approved configuration (image digest, env, ports, resource limits).

**Runtime drift:** configuration is unchanged, but observed state differs from desired state (task crash, unavailable node, missing replica).

Orchestration tools can help recover runtime drift within what they manage; configuration drift can arise from manual edits, mutable image tags, or operators invoking CLI commands outside the source of truth. **GitOps/release audits and change controls** are needed if the goal is limiting long-term drift.

### 3.5 Declarative does not mean "everything fixes itself"

Suppose an application process always returns HTTP 200 but writes incorrect invoices. The orchestrator sees running tasks and passing healthchecks, so desired state remains three "healthy" tasks. No container control loop understands **billing business logic** without corresponding checks/quality gates and data mechanisms.

**Choosing signals to reconcile on** is a design decision. Recreating containers running buggy code simply produces **three identical broken instances**, and may even overload the database.

## 4. What do Docker Engine and restart policies actually guarantee?

### 4.1 Basic restart policies

When running a container, Docker Engine can be configured as follows:

```bash
# Syntax example only; do not run on unauthorized production hosts.
docker run -d --name demo-restart \
  --restart unless-stopped \
  nginx:stable-alpine
```

Typical values:

| Policy | Basic meaning | Things to note |
| --- | --- | --- |
| `no` | Do not auto-restart under a restart policy | Usually the default when unspecified |
| `on-failure[:N]` | Restart when container exits with a non-zero code, optionally bounded | Does not recover a live but deadlocked process |
| `always` | Automatically restart under restart policy, with exceptions for manual stops and daemon lifecycle | Does not survive host failure while host is down |
| `unless-stopped` | Automatically restart unless intentionally stopped per policy | Does not move container to another host |

Docker has conditions before a restart policy takes effect (for example, a container must run long enough to be considered successfully started) plus backoff and manual-stop semantics depending on Engine/version. **Do not assume a fixed restart schedule table without verifying the actual runtime**.

### 4.2 Restart policies are local recovery

```mermaid
flowchart LR
    PROC["Container process fails and exits"] --> ENGINE["Host Docker Engine"]
    ENGINE --> RESTART["Restart container on the same Engine"]
    RESTART --> APP["Application runs again on that host"]
    HOSTFAIL["Host loses power / disk fails"] -.->|"Engine no longer operational"| ENGINE
    HOSTFAIL --> OUT["No other node is scheduled by standalone Docker Engine"]
```

While the host remains healthy, a restart policy can reduce manual intervention for **process crashes**. However, it does not:

- Provide redundancy for CPU/host/network/switch failure.
- Create/load-balance replicas on another host.
- Perform rolling image updates aligned with SLOs.
- Configure multi-region failover.
- Replace database replication/backups.
- Fix an application returning incorrect business responses.
- Know when traffic should avoid a starting backend.
- Guarantee sufficient capacity after a host fails.

### 4.3 Container `Up` and restart count do not prove a healthy API

On a verified daemon:

```bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'

docker inspect \
  --format '{{.State.Status}} {{.State.Health.Status}} {{.RestartCount}}' \
  <verified-container-id>
```

**Template warning:** `.State.Health` may **not exist** if the image/container does not define a healthcheck; the command above may fail to render as expected. When certainty is needed, inspect `.State.Status` and `.RestartCount` alone or check health JSON conditionally.

`docker ps` showing `Up` only means the main process is running according to the Engine. A container showing `Up` can still:

- Fail to accept TCP connections because a child process died.
- Return HTTP 500 or wrong data.
- Be unable to connect to the database.
- Have a blocked event loop or hung threads.
- Exhaust memory, connection pools, or disk.
- Pass a trivial healthcheck while lacking business-processing capability.

### 4.4 Docker healthchecks are not auto-remediation in standalone Engine

Dockerfile example:

```dockerfile
FROM nginx:stable-alpine
HEALTHCHECK --interval=10s --timeout=3s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1:80/ || exit 1
```

The Engine can classify a container as `starting`, `healthy`, or `unhealthy`. However, **a standalone Docker Engine does not automatically restart a container solely because its health status turns unhealthy**. Restart policies primarily evaluate process/exit state according to the configured policy.

If you want termination/restart upon readiness failure, you need a properly designed **application watchdog/supervisor or controller**. Killing every unhealthy container is not always safe, especially for databases or uncheckpointed jobs.

### 4.5 Docker daemon restart and host failure are different

A daemon restart does not mean the entire host rebooted. Docker has mechanisms like **live-restore** (where supported/configured) so containers can keep running across certain temporary daemon outages. However:

- It does not replace an HA cluster.
- It does not protect against host power loss.
- It has conditions/limitations regarding upgrades, networking, and daemon connectivity.
- It does not create replicas on other hosts.
- It does not resolve disk/data corruption.

Do not treat a "containers survive daemon restarts" feature as a fault-tolerance guarantee against losing an entire node.

### 4.6 Docker events are signals, not an availability policy

```bash
# Observe only on an authorized Engine; does not auto-fix state.
docker events --since 10m
```

Events like `die`, `restart`, `health_status: unhealthy`, or `start` aid investigation. However, events must be **collected, alerted on, and tied to actions with clear ownership**, rather than expecting stateful applications to self-heal correctly.

## 5. Docker Compose: declaring a service group, not a distributed orchestrator

### 5.1 What problem does Compose solve?

Compose is useful for defining multiple containers in one file: services, images/builds, networks, volumes, env, dependencies, ports, healthchecks, and restart policies.

Example:

```yaml
name: example-local-app

services:
  api:
    image: example/api:v1
    ports:
      - "127.0.0.1:18080:8080"
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD: "lab-only-change-me"
      POSTGRES_DB: appdb
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 5s
      retries: 5

volumes:
  db_data: {}
```

**This is a structural example for learning environments, not a production deployment**: a hardcoded lab password is unsuitable for secret management, image tags are not digest-pinned, the database lacks replication/backups, and the API image is a placeholder. Do not run directly as-is.

### 5.2 `depends_on: condition: service_healthy` does not monitor continuously

When Compose starts services according to dependencies, `condition: service_healthy` can delay creating/starting the dependent service until the dependency's healthcheck reports healthy under supported Compose behavior.

However, it **does not mean**:

- The DB will never die after the API is already running.
- Compose always restarts the API whenever the DB becomes unhealthy.
- API transactions are guaranteed not to fail during a network partition.
- Automatic failover occurs to another DB on a different host.
- A load balancer knows to route away from the API when the DB fails.
- All DB migrations have completed and business readiness is achieved.

The application still needs appropriate **retry/backoff, connection pool recovery, circuit breakers/idempotency, timeouts, and health/readiness**.

### 5.3 A Compose project still primarily targets one Engine

`docker compose up -d` uses the currently selected Docker context/daemon to create containers. It can be invoked from a laptop against a remote Engine, yet **a remote Engine does not turn into a multi-node scheduler**.

If the daemon host dies, all containers/services of the project on that daemon can become unavailable. Running three API containers on the same host only tolerates **individual process failures**, not loss of the **shared host**.

### 5.4 Compose scaling is constrained by published ports

```bash
# Illustrative syntax only for an eligible service; do not run on live systems.
docker compose up -d --scale api=3
```

Compose can create multiple replicas of a service on the same Engine. However, if the service publishes a **fixed host port**, multiple containers will conflict because they cannot bind the same host port on the same address/protocol.

To run multiple backends, you typically need to:

- Avoid publishing dedicated host ports on each backend.
- Place containers onto an appropriate network.
- Put a reverse proxy/load balancer in front as the entry point.
- Design health-aware backend discovery and capacity.
- Accept that the proxy and backends may still reside in **one failure domain**.

Scaling on one host **does not turn Compose into multi-host HA**.

### 5.5 Healthchecks in Compose do not fix all failures automatically

```yaml
services:
  api:
    image: example/api:v1
    healthcheck:
      test: ["CMD", "app-healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 3
    restart: unless-stopped
```

Even when a healthcheck becomes unhealthy, standalone Compose **does not automatically shift traffic away to other backends by default**, nor does it run a cluster controller ensuring healthy task counts per SLO. `restart: unless-stopped` is not "restart on unhealthy."

### 5.6 `docker compose restart` is not a rolling release

```bash
docker compose pull
docker compose up -d
docker compose ps
```

`docker compose up -d` can recreate containers when image/config changes, but **running this command is not a multi-node traffic-gated rolling upgrade with failover**.

`docker compose restart` restarts existing containers; **it does not deploy a new image**. If downtime or dropped connections are unacceptable, you need a strategy such as **blue-green behind a proxy**, or shifting part of runtime responsibility to an orchestrator.

### 5.7 When is Compose still the right decision?

Compose is appropriate when:

- The environment is lab/dev/staging or an internal service with modest uptime requirements.
- The workload has an acceptable RTO when a host fails and has an engineer/on-call available to recover it.
- The number of services, networks, and data lifecycle remain simple.
- Host monitoring, alerting, backup/restore, and clear runbooks are in place.
- Automatic scheduling across multiple nodes is unnecessary.
- The team has constrained operational skills and budget.

**Do not choose an orchestrator just because of hype.** Decisions must rest on SLOs, cost, and risk. Equally, do not label a single-node Docker Compose project as HA.

## 6. Availability is a property of the request path, not container count

### 6.1 A request traverses multiple dependencies

```mermaid
flowchart LR
    USER["Client"] --> DNS["DNS / public network"]
    DNS --> LB["External LB / edge"]
    LB --> API1["API replica 1"]
    LB --> API2["API replica 2"]
    LB --> API3["API replica 3"]
    API1 --> DB["Database primary/HA"]
    API2 --> DB
    API3 --> DB
    DB --> STORAGE["Durable storage"]
    API2 --> QUEUE["Message queue"]
```

If **DNS**, **LB**, **database**, **credentials**, **host network**, or **durable storage** stops working, all requests may fail even though all three API replicas are running.

Therefore, **service-level availability** should be defined by client/business request outcomes rather than container uptime alone.

### 6.2 Single points of failure (SPOF)

Common SPOFs include:

- All containers running on **one physical host or VM**.
- Two nodes sharing a storage volume that lacks HA.
- A single load balancer/reverse proxy with no failover mechanism.
- A single database primary with no replication/restore.
- A single DNS provider/configuration with no contingency plan.
- All nodes on the same power feed, rack, availability zone, or network switch.
- A single CI/CD pipeline/registry preventing hotfix rollouts when down.
- A single secret manager/key service outage causing all replicas to fail.

What matters is identifying **common-mode failures**: multiple replicas sharing a dependency can still fail simultaneously.

### 6.3 Redundancy layers must align

Two API replicas do no good if the LB still sends 100% of traffic to the dead replica. Three nodes do no good if the scheduler places every task on node A. An overlay network does no good if security groups block inter-node paths. Stateful database replicas do no good if election/consistency or backups are not designed.

These must match end-to-end:

1. **Multiple instances** of the appropriate components.
2. **Spread** across real failure domains.
3. **Detection** distinguishing unhealthy tasks from unhealthy nodes.
4. **Rescheduling** with adequate capacity and image/network/storage access.
5. **Traffic rerouting** to healthy destinations.
6. **State continuity** and business-safe reconnect/retry behavior.
7. **Monitoring/alerting** to surface when failover succeeded but headroom dropped.

### 6.4 Capacity after a node failure

Suppose a system requires four API tasks to handle normal peak load. If four tasks are split across two nodes (two tasks each), losing one node leaves two tasks, which can overload before the scheduler creates replacements. To tolerate a single node failure without breaching SLOs:

- Spare capacity is needed on remaining nodes or additional nodes.
- Parallel updates/surge must be bounded based on available resources.
- DB pools/network/queue capacity must handle re-concentrated traffic.
- Placement must avoid packing all tasks into one domain.
- Time to detect and actually bring up a new backend must be measured.

**Having a scheduler does not magically add CPU/RAM/disk.** If remaining nodes are full, reconciliation can only report pending/failed tasks.

### 6.5 Availability does not equal durability

**Availability:** clients can still perform the promised functionality.

**Durability:** committed data has the target probability of surviving failures.

**Consistency:** requests and replicas observe data according to chosen rules.

An API cache can easily add replicas to increase availability, whereas a database needs replication/backups and a dedicated consistency model. A system can preserve data safely while being temporarily unavailable; conversely, it can keep serving a UI while losing some recent writes.

Do not use replica count as a proxy metric for all three properties.

## 7. SLO, RTO, and RPO: set targets before choosing an orchestrator

### 7.1 SLA, SLO, and SLI

- **SLI (Service Level Indicator):** actual measurement, such as the ratio of successful business HTTP requests within a latency threshold.
- **SLO (Service Level Objective):** a quantitative target for an SLI over a time window.
- **SLA:** a commitment to customers/partners that may carry business/legal consequences.

Illustrative SLO example:

```yaml
service: checkout-api
sli: "valid checkout responses meeting latency and correctness policy"
slo_target: "defined by service owner"
observation_window: "rolling 30 days"
allowed_error_budget: "derived from SLO"
```

This syntax is a **goal-definition template**, not a Docker or orchestrator configuration. Concrete figures should be set only after understanding workload, traffic, error classes, and measurement capability.

### 7.2 RTO and RPO

**RTO (Recovery Time Objective):** the maximum downtime the business allows to restore service after an outage in a specific scenario.

**RPO (Recovery Point Objective):** the acceptable amount of historical data loss measured in time after a disaster, e.g., tied to backup/replication lag.

An orchestrator rescheduling a container from an image registry can help reduce some forms of RTO, but **does not automatically guarantee RPO**. If a database stores data on a lost host disk without replication or backups, a new task can start the app with empty or missing data.

### 7.3 Targets must be scoped per failure scenario

| Scenario | Target question | Components typically required |
| --- | --- | --- |
| App process crash | How quickly does the app return valid responses again? | Restart/supervisor, health checks, graceful recovery |
| Container unhealthy while still `Up` | Who detects it and what decides restart/routing? | Readiness/liveness, LB/controller |
| One node dies | Does traffic still reach other replicas? | Multi-node placement, LB, capacity |
| Manager/control plane fails | Does the data plane keep running? Can tasks be replaced? | Quorum, backed-up control-plane state, runbooks |
| Database primary fails | Who elects/promotes, and how do apps reconnect? | DB HA mechanism, fencing, driver retries |
| Zone outage | Are there enough workloads and state in another zone? | Multi-zone architecture, quorum, LB |
| Data deleted/corrupted | Are there immutable backups, and has restore been tested? | Backups, PITR, restore drills |
| Bad deployment | Can we revert to a known-good artifact/config? | Rolling/canary/blue-green and rollback |
| Expired secret/certificate | Can it renew/rotate without stopping service? | Secret lifecycle, alerts, rollout policy |

Targets must be **tested per scenario**, not merely documented.

### 7.4 Availability must be defined from the client and business perspective

For example, an HTTP `/health` endpoint returns 200 while every checkout transaction returns 500. "Container healthy" can remain true under a shallow probe while the **business SLI fails**.

A good SLI can combine:

- Success rate on meaningful endpoints.
- Latency p95/p99 within thresholds.
- Ratio of queue jobs completing before deadline.
- Rate of transactions without duplication or loss.
- Database read/write capability as required.
- Checkout/purchase success rate under approved synthetic sampling.

Never let "enough replicas" become the sole SLO.

## 8. What control loops and interfaces does an orchestrator need?

### 8.1 Desired state store and scheduler

An orchestrator needs a store for configuration state, a scheduler, and one or more controllers. Some systems rely on managers/leaders/quorum, while others are provider-managed. Those components decide:

- How many tasks/pods must exist?
- Which nodes are eligible by CPU/RAM/OS/architecture/labels/storage?
- When a task dies, where is a replacement created?
- When a node disappears, how long before its tasks are declared invalid?
- When updating an image, how many replicas may be unavailable simultaneously?
- When capacity is exhausted, mark pending or trigger node provisioning?

If the control plane becomes unavailable, many systems can **continue serving already-running data-plane workloads** under certain conditions, but controllers cannot immediately reconcile drift or schedule new tasks. Do not equate **control-plane quorum** with **in-flight request availability**.

### 8.2 Service discovery and ingress

An orchestrator typically provides or integrates:

- Internal service endpoints/VIP/DNS.
- Overlay/cluster networking depending on deployment.
- L4 routing to tasks/pods.
- Mechanisms connecting external LBs/Ingress/Gateways.
- Endpoint discovery updates as tasks are replaced.

This does not mean you automatically get **HTTP path/hostname routing, TLS certificates, WAF, sticky sessions, or authentication**. Those capabilities may require a separate ingress controller/gateway/edge proxy.

### 8.3 Update controller and rollback policy

An update controller needs to know:

- New artifact/image digest.
- Desired replica count.
- Parallelism / max unavailable or surge.
- Readiness/health gates and monitoring signals.
- Pause/rollback conditions.
- Drain/stop duration and connection handling.
- Compatibility with stateful dependencies.

A rolling update **can reduce downtime**, but does not automatically guarantee zero downtime or business correctness. If app `v2` returns wrong results without crashing, the controller may still consider the update successful.

### 8.4 Control loops are not magic

Things a controller **cannot do on its own**:

1. Create additional hardware when quota/capacity is 0.
2. Fix faulty SQL queries or business logic bugs.
3. Move durable volumes that do not support multi-node attachment.
4. Automatically back up/restore a database to meet RPO.
5. Fix revoked credentials or unpullable images from a registry.
6. Turn a stateful app into a stateless one.
7. Automatically guarantee zero packet loss, no duplicate requests, or exactly-once delivery.
8. Deploy TLS across every layer if unconfigured.
9. Update public DNS after a network partition across every architecture.
10. Protect the cluster if an admin or CI pipeline holds cluster-wide destructive privileges.

Therefore, a deployment **is not complete** merely because the scheduler reports desired replica count reached.

## 9. Failure-domain and placement thinking

### 9.1 Replica count alone is not enough

```text
3 replicas / 1 host:
  Host A: [API1, API2, API3]
  Host A dies -> 0 API

3 replicas / 3 hosts:
  Host A: [API1]
  Host B: [API2]
  Host C: [API3]
  Host A dies -> API2, API3 remain if network/DB/LB are healthy
```

The second example still does not prove end-to-end HA, but it eliminates an **obvious single point of failure at the compute layer**.

### 9.2 Soft spreading and hard anti-affinity differ

A scheduler may support **placement preferences** (trying to spread tasks) and **hard constraints/anti-affinity** (forbidding co-location in the same domain by rule). Exact policies depend on Swarm/Kubernetes/managed platform.

- **Preference:** may still co-locate tasks when nodes are scarce or distribution changes.
- **Constraint:** can leave tasks **Pending** when no qualifying node remains.
- **Topology spread:** can bound skew across zones/nodes by policy; check each platform's exact semantics.
- **Node drain/maintenance:** scheduler requires spare capacity on remaining nodes.
- **Stateful volume attachment:** may pin tasks to a single zone/node even when compute capacity exists elsewhere.

Do not assume `replicas: 3` means Swarm or Kubernetes guarantees one task per node. Verify actual placement and configured topology policies.

### 9.3 Using multiple availability zones

Multi-zone reduces reliance on a single zone, while adding:

- Cross-zone network latency and cost.
- Data replication consistency trade-offs.
- Quorum/leader placement rules.
- LB health checks and failover timing.
- Network ACL/routing shifts during a zone outage.
- Backup/cross-region recovery policies.

A cluster running on three VMs on the **same physical host** is not three independent failure domains. Design around the provider's actual failure model and infrastructure guarantees.

### 9.4 Do not confuse node autoscaling with app autoscaling

**App scaling:** increasing/decreasing replica count based on load or policy.

**Node scaling:** adding/removing machines so the scheduler has capacity.

If an app scales to 20 replicas while the cluster only has CPU for 8, 12 tasks may sit Pending or perform poorly. If node autoscaling adds machines but the DB connection pool cannot handle total concurrent clients, error rates still rise.

Layer and balance headroom across the entire stack.

## 10. Health, readiness, and traffic routing: the missing layer between task and user

### 10.1 Distinct states

| State | What it checks | Common mistake |
| --- | --- | --- |
| Container `running` | Main process is alive | Treating it as "API is responsive" |
| Healthcheck `healthy` | Container probe succeeded | Treating it as "all business logic works" |
| Application `ready` | Can accept new workload | Not configuring LB/Service to use readiness |
| Backend selected by LB | Routing/network has the endpoint | Skipping client path/firewall verification |
| Business request succeeds | Valid E2E logic and data | Checking only status 200 on `/health` |
| System SLO met | SLI over time and workload | Observing only one minute during deploy |

### 10.2 Liveness and readiness are not the same

**Liveness:** is the process still progressing reasonably or deadlocked; the controller may restart it if configured.

**Readiness:** has the backend loaded configuration, connected to dependencies, and become able to serve new requests? During draining or startup, readiness false does not mean the app should be killed.

**Startup:** whether the app has a long initialization phase (migrations/warmup); a startup probe can avoid treating slow boot as a liveness failure.

Docker Engine `HEALTHCHECK` produces a health state, yet **does not natively provide separate startup/readiness/liveness semantics like Kubernetes**. Applications should expose meaningful health endpoints, and the platform/edge must consume them properly.

### 10.3 A sensible HTTP probe model

```text
GET /live
  200 if process/event loop can respond

GET /ready
  200 if ready to accept new requests
  503 if starting/draining or missing an essential dependency

GET /health/checkout
  controlled check per business requirements
  DO NOT execute real paid transactions just for probing
```

Avoid putting unnecessary dependencies into every liveness probe: a brief DB blip could trigger continuous restarts across all API containers, worsening the incident. Readiness/business checks must measure enough for routing without overloading downstream systems.

### 10.4 Graceful stop and connection draining

When replacing a task:

1. Controller/proxy should stop sending new traffic to the old task.
2. Old task receives the proper stop signal (e.g., `SIGTERM`).
3. App stops accepting new work.
4. In-flight requests/jobs finish or are checkpointed/requeued.
5. App closes DB pools/telemetry within the timeout.
6. Task exits before the grace deadline; otherwise it may be force-killed.
7. Clients retry/resume per contract semantics.

Even with an orchestrator, apps still need **signal handling, stop grace tuning, idempotency, and a session strategy**. A good controller cannot keep WebSockets alive across process exit or deduplicate a committed POST request whose response was lost.

### 10.5 Routing and retries do not mean exactly-once

If a client sends `POST /orders`, the server commits and the node dies before returning HTTP 200, the LB may retry onto another replica. Without an **idempotency key/deduplication**, the order can execute twice.

Therefore:

- Write operations should use idempotency/correlation IDs and clear transaction boundaries.
- LBs should auto-retry only safe methods/requests per policy.
- Queue consumers need proper ACK/visibility timeout/requeue semantics.
- Clients must handle uncertain outcomes (unknown outcome) and perform reconciliation.
- Sessions should live in a durable/shared store if requests can shift across replicas.

Orchestration provides **multiple places to run code**, not an automatic business transaction protocol.

## 11. Networking and load balancing: why three replicas can still fail 100%

### 11.1 A node running a task is not necessarily the entry point

Standalone container Docker `-p` exposes a port on the daemon host depending on network mode and config. In Swarm ingress mode, a published port may accept traffic via the routing mesh on a node **not running that task**, forwarding to another service task. In host publish mode, only nodes running the task receive published port traffic.

This is why you cannot copy a network diagram from `docker run -p` and assume Swarm or Kubernetes behaves identically.

### 11.2 Failure points along the request path

```mermaid
flowchart TD
    REQ["Client request failed"] --> D{"Reach DNS / external IP?"}
    D -->|"No"| DNS["DNS, public network, LB, firewall"]
    D -->|"Yes"| LB{"LB/backend healthy?"}
    LB -->|"No"| POOL["Health checks, backend discovery, TLS"]
    LB -->|"Yes"| NODE{"Node ingress/network path clear?"}
    NODE -->|"No"| NET["Published port, overlay/CNI, MTU, ACL"]
    NODE -->|"Yes"| TASK{"Task ready and resources sufficient?"}
    TASK -->|"No"| APP["Container status, health/readiness, app logs"]
    TASK -->|"Yes"| DEP{"Dependencies/DB business path OK?"}
    DEP -->|"No"| DATA["DB, queue, secrets, schema, credentials"]
    DEP -->|"Yes"| TRACE["Client retry/timeouts, trace, business correctness"]
```

If `docker ps` or `docker service ls` reports running while clients still time out, investigate layer by layer rather than blindly restarting the entire Engine.

### 11.3 DNS and retry policies affect failover

DNS records and client caches are inconsistent. If a node fails while DNS still points to it, clients can keep failing even when replicas on other nodes are healthy. External LBs with health checks remove failed nodes from the pool per policy, yet probe intervals, connection draining, stale sessions, and TTLs still affect recovery time.

Do not promise "traffic shifts instantaneously when a node dies" without measuring **time-to-detect -> time-to-remove -> time-to-recover** in the real topology.

### 11.4 Private networking and security

A backend API may only need an internal overlay/service network. Never expose DB/Redis/admin endpoints publicly simply because containers span multiple nodes.

Protective layers:

- Private underlay/network ACLs/security groups for node-to-node traffic.
- TLS/mTLS for application paths needing encryption and authentication.
- Least-privileged service secrets and identities.
- Ingress/Gateway/edge proxy with WAF/rate limits where appropriate.
- Auditing/monitoring for configuration changes.
- Never grant the Docker Engine socket to untrusted CI/jobs.
- Never assume an overlay network automatically provides end-to-end TLS and auth.

An orchestration platform can **expand the blast radius of compromised credentials/permissions** if admin accounts are breached; control-plane and CI/CD identities must be protected.

## 12. Deployment and rollback: where orchestration goes beyond `docker restart`

### 12.1 Restarting a container differs from deploying a new image

```bash
# Restarts existing container only; does not pick a new image digest.
docker restart <verified-container-id>

# Compose applies new image/config per model, may recreate.
docker compose up -d

# Swarm declares service image update under rollout policy.
docker service update \
  --image <approved-image-reference> \
  <verified-lab-service-name>
```

Placeholders must not be run literally. Target the verified Engine/Swarm manager and release identity; never deploy over a raw production Docker socket from untrusted jobs.

### 12.2 Rolling updates require defining capacity, health, and budget

A healthy rollout needs to specify:

- Current and desired replica counts.
- How many tasks may be unavailable simultaneously.
- Whether new tasks start before old tasks stop.
- When new tasks achieve readiness.
- Whether headroom exists for temporary overlap.
- Whether graceful stop drains requests/queue jobs.
- Under what rules updates pause/rollback if new tasks fail within a window.
- Whether business SLOs are degrading even if tasks remain `healthy`.
- Whether the new image digest and schema are compatible with the previous version.

A `docker service update` command can trigger a rolling update per Swarm configuration, but it does not automatically perform canary traffic weighting or verify every checkout/transaction.

### 12.3 Start-first and stop-first are trade-offs

| Policy | Mechanism | Risks |
| --- | --- | --- |
| `stop-first` | Stops old task before creating new task in an update group | Temporary capacity shortfall; single-replica downtime |
| `start-first` | Creates new task first, then stops old task | Requires extra resources, mixed versions, host-port collisions |
| Blue-green | Two environments/service versions, edge traffic switch | Capacity cost, state compatibility, LB coordination |
| Canary | Routes a fraction of traffic to new version by policy | Requires proxy/mesh/analysis routing support |
| Single-container recreate | Stops/recreates from new image | Simple but prone to downtime |

No strategy guarantees zero downtime if the new process fails readiness, the database lacks capacity, or downstream schemas are incompatible.

### 12.4 Artifact rollback differs from data rollback

You might revert the `v1` image in minutes, while `v2` has already:

- Applied breaking database schema changes.
- Written events `v1` cannot parse.
- Rotated credentials/certificates.
- Altered volume data formats.
- Triggered external side effects in payment/email systems.

In such cases, rolling back the image does not roll back the system. Prepare **expand-contract migrations, backups/PITR, feature flags, idempotent consumers, and fix-forward options**.

### 12.5 BuildKit/registry is part of recoverability

When node A fails, the scheduler may pick node B, but node B **must be able to pull the exact image digest** and satisfy dependencies/secrets/platform requirements.

If an image was only built locally on node A without being pushed to a registry or recording provenance, the workload cannot easily be recreated when A is lost. Good CI/CD needs to:

1. Identify source commit + Dockerfile/lockfile.
2. Build OCI image for the target platform.
3. Test/scan/SBOM/attest per policy.
4. Push a registry artifact with an **immutable digest**.
5. Deploy the approved digest.
6. Retain rollback artifacts per retention window.
7. Test supply-chain and registry availability in disaster recovery drills.

**An orchestrator can only recover artifacts that the infrastructure can access and execute.**

## 13. Docker Swarm: a concrete example of stepping from container to service

### 13.1 Swarm brings desired state into a Docker Engine cluster

In Docker Swarm mode, nodes join a cluster consisting of **manager nodes** and **worker nodes**. Managers maintain cluster/service state and the scheduler places tasks onto eligible nodes; workers execute tasks.

Example on an **authorized lab Swarm manager**:

```bash
docker service create \
  --name boundary-example \
  --replicas 3 \
  --publish published=18099,target=80,protocol=tcp,mode=ingress \
  nginx:stable-alpine
```

This command declares a **service requiring three tasks**, rather than three manual `docker run` commands on three chosen hosts. Swarm attempts to create the tasks and maintain the desired count given node capabilities.

**Do not run verbatim in production:** names/ports may collide, the image tag is mutable, and ingress exposes the endpoint across Swarm nodes per network/firewall rules. Use an isolated lab cluster or an approved deployment plan.

### 13.2 Replicated and global services

- **Replicated:** runs a desired count of tasks, e.g., three API replicas.
- **Global:** one task per eligible node; often suitable for certain node-level collectors/edge agents.

Global mode **does not turn dead nodes healthy** and does not guarantee every node has enough resources. With node availability/drain, placement constraints, and failures, actual task count may drop below desired.

### 13.3 Routing mesh does not mean end-to-end availability

Swarm `mode=ingress` allows a published port to receive traffic on a node even when the task resides on another node. However, it still requires:

- Functional nodes and ingress overlay.
- Client-to-node and node-to-node firewalls permitting the required traffic.
- Running backend tasks for the service.
- Tasks/applications listening on the right target port.
- Appropriate health/readiness.
- External LB exclusion of failed nodes/network paths when needed.

A Swarm published port provides **one routing layer**, not TLS certificates, L7 session affinity, or database bug fixes.

### 13.4 Manager quorum and data plane

A Swarm can keep serving traffic through already-running tasks during certain manager/control-plane disruptions. However, when manager quorum is lost, **desired-state changes and new scheduling can be blocked**.

Thus, evaluate separately:

- Data plane: are real client requests still reaching the application?
- Control plane: can new tasks be placed, services updated, and the cluster managed?
- Node health: where are tasks currently running?
- Storage/network/registry: can replacement tasks actually start?

**Do not claim "three-node Swarm managers means losing any manager is always harmless."** Manager count, quorum, and failure-domain design must follow version documentation/capabilities and be tested.

### 13.5 Placement does not spread ideally by default

`docker service create --replicas 3` is not proof that three replicas sit on three separate nodes. Inspect `docker service ps` and placement preferences/constraints.

A service may need node labels, resource reservations, and spreading policies. If policies are too strict on a small cluster, tasks may remain pending. If policies are too loose, multiple tasks can land in a single failure domain.

### 13.6 Swarm healthchecks and automatic replacement

Swarm can react to task/container failures, task states, and healthchecks per its orchestration semantics. However:

- Too shallow a probe: business logic fails while scheduler deems tasks fine.
- Too sensitive a probe: brief API/DB slowness triggers restart loops.
- L7 HTTP readiness may not automatically be honored by an external LB.
- Replacement tasks still need image pulls, network/storage attach, and startup completion.
- If a host dies without spare capacity elsewhere, the service stays under-replicated.
- Health status/rollback policies do not undo earlier external side effects.

This is cluster-level **service reconciliation**, not proof that service SLOs are satisfied.

## 14. Kubernetes and other orchestrators: shared goals, different APIs

### 14.1 Core primitives

At the architectural level, Kubernetes commonly provides:

- **Deployment:** desired replicas and rolling updates for suitable workloads.
- **ReplicaSet:** maintains desired Pod count under Deployment management.
- **Pod:** scheduling unit running one or more containers sharing selected namespaces/resources.
- **Scheduler:** selects a Node for a Pod based on resources/constraints/policies.
- **Service:** relatively stable internal endpoint routing to selected endpoints by labels/readiness.
- **Ingress/Gateway:** HTTP/TCP routing models depending on installed API/controllers; **creating the object does not automatically enable every feature**.
- **ConfigMap/Secret:** configuration/credential data governed by API and security policies.
- **PersistentVolume/PersistentVolumeClaim:** storage claims/integration; does not automatically provide DB replication.
- **StatefulSet:** stable identity/storage/ordering semantics for certain stateful workloads; does not automatically handle database consistency.
- **HPA:** autoscaling pods when configured metrics/adapters support it; **not enabled by default for every Deployment**.

The overarching model is **desired state + controllers + scheduler**, though definitions, security, networking, rollouts, autoscaling, and runtimes differ from Swarm.

### 14.2 Illustrative Deployment reconciliation example

```yaml
# Architectural example only; DO NOT deploy without real digest and policies.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: example-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: example-api
  template:
    metadata:
      labels:
        app: example-api
    spec:
      containers:
        - name: api
          image: registry.example.invalid/team/api@sha256:<verified-digest>
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
            periodSeconds: 10
          resources:
            requests:
              cpu: "250m"
              memory: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
```

This is an **illustrative manifest**: the digest reference is a placeholder, the app image is undefined, Service/Ingress/namespace/security policies are omitted, and probes/startup/shutdown are unverified. Do not run a production Deployment from this snippet alone.

Meaning:

- `replicas: 3`: desired count.
- `maxSurge`/`maxUnavailable`: bounds overlap and unavailability during rollout per policy.
- `readinessProbe`: signals the Service/endpoint controller to withhold traffic to unready Pods per cluster mechanisms.
- `livenessProbe`: can trigger container restarts upon consecutive probe failures.
- `resources.requests`: lets the scheduler account for capacity when placing Pods.
- `resources.limits`: enforces resource caps where supported by runtime; does not make workloads faster.

**Difference from standalone Docker Engine:** Kubernetes runs controllers/schedulers maintaining cluster-level desired Pod/Deployment state. Yet if a database volume cannot attach on a new node, replacement Pods can still stick in Pending.

### 14.3 ReplicaSet does not understand per-business commands

With a three-Pod API, a Deployment can restore all three Pods after a crash. But if **every Pod runs the same startup email job**, scaling or replacement can send duplicate emails.

Applications need leader election, distributed leases, queue ACK/deduplication, or separate worker services. Orchestration does not alter code semantics automatically.

### 14.4 StatefulSet does not mean database HA

A StatefulSet can maintain stable Pod identities and storage claims, but:

- PostgreSQL/MySQL replication does not form automatically from having three Pods.
- Leader election/fencing/split-brain protection are needed via the database platform or operator.
- ReadWriteOnce volumes only carry the attachment capabilities of the underlying storage backend.
- A new Pod does not guarantee the database has finished WAL/replication recovery.
- Backups/PITR/restores still require management.
- Storage driver failures or zone outages may prevent volume attachment in another zone.

For critical databases, prefer **managed HA databases or proven database operators** aligned with operational skill, instead of cloning DB containers and calling it HA.

### 14.5 Kubernetes also has SPOFs if poorly configured

Examples:

- A cluster with only one Node.
- A self-managed control plane on a single non-redundant host.
- All Pods scheduled onto one node/zone.
- A single non-redundant Ingress controller instance.
- A storage class unable to recover across node failures.
- Secrets/certificates expiring across all Pods.
- Image registry outages blocking replacement pulls.
- HPA scaling up when the cluster lacks node capacity.

**A platform's name does not guarantee availability.** You still need topology, resource management, observability, and fault-scenario testing.

## 15. Decision table: Docker Engine, Compose, Swarm, and Kubernetes

| Aspect | Single Docker Engine | Standalone Docker Compose | Docker Swarm | Kubernetes |
| --- | --- | --- | --- | --- |
| Management scope | One daemon host | One multi-container app on one Engine | Services/tasks across multi-node Swarm | Workloads/resources via Kubernetes cluster API |
| Container/image lifecycle | Yes | Yes, via Engine | Yes, via tasks/Engine | Yes, via node runtime/kubelet |
| Desired service replicas | No cluster policy | Supports `--scale` on one Engine | **Yes**, via replicated/global services | **Yes**, Deployment/StatefulSet/etc. |
| Cross-node scheduling | No | No | Yes, via scheduler/constraints | Yes, via scheduler/policies |
| Task replacement on node failure | Does not move to other hosts | Does not move to other hosts | Possible, if control plane/capacity/network allow | Possible, if controllers/scheduler/capacity/storage allow |
| Healthchecks | Docker HEALTHCHECK | Docker healthcheck, startup dependency support | Healthchecks/task reconciliation per Swarm | Startup/liveness/readiness probes and controllers |
| Restart solely on unhealthy? | **No by default** | **No by default** | Depends on task/service health policy/runtime | Can restart via livenessProbe per policy |
| Built-in load balancing | Host port publish, no cluster LB | Engine network/service DNS; external LB if needed | Routing mesh/VIP, service discovery | Service/network proxy or CNI, ingress/gateway per install |
| Rolling updates | External scripts/tools | Recreate/apply model, no cluster rolling | Built-in update_config/rollback policies | Deployment rolling/canary via controller/add-ons |
| Metric-based autoscaling | No by default | No by default | No built-in HPA; needs custom automation | Configurable HPA + metrics and node scaling integration |
| Failure-domain constraints | No | Not multi-node | Placement constraints/preferences | Affinity/anti-affinity/topology spread policies |
| Persistent data | Volumes/bind mounts | Volumes/bind mounts | Volumes/drivers with node locality/attach limits | PV/PVC/CSI with backend capabilities |
| DB consistency/backups | Not automatic | Not automatic | Not automatic | Not automatic |
| TLS/certs/signing | Must configure | Must configure | Must configure per layer | Must configure/controllers/policies per layer |
| Typical fit | Local/dev, single-host workloads | Dev/test and simple single-host apps | Cluster services using Docker-native workflows | Multi-workload/multi-team systems needing ecosystem/policies/controllers |
| Operational overhead | Lower with fewer parts | Typically relatively low | Cluster/quorum/networking require ops | Many components/policies; needs expertise or managed service |

This table compares **high-level architectural capabilities**, not benchmarks or claims that every version/plugin/distribution behaves identically. Choose platforms based on **threat model, budget, ops team, and SLOs**, not simply a "has scheduler" row.

### 15.1 Why not jump straight to the most complex platform?

Kubernetes/Swarm can reduce cluster-level manual operations, while introducing:

- Control-plane upgrades and backups.
- Networking/storage drivers and lifecycle policies.
- Registry authentication/digest management.
- Multi-layer monitoring.
- Secrets/RBAC/namespace policies.
- Failure modes of schedulers, overlays, and quorum.
- On-call runbooks and capacity planning.

For an internal app with acceptable downtime and solid backups/runbooks, Compose may offer better total cost and risk. Yet for a critical transactional service that cannot tolerate losing one host, Compose on a single VM **does not satisfy topology requirements**.

## 16. Stateful workloads: container orchestration does not replace database HA

### 16.1 "Stateless APIs" are not always truly stateless

An API is stateless only when **request processing does not depend on state stored solely on one instance**. Things that break this assumption:

- Uploaded files saved in the local writable layer instead of object store/shared storage.
- Sessions/counters kept in a replica's RAM.
- Queue job state stored only in process memory.
- File locks/leases stored non-durably or without fencing.
- Cron/scheduled jobs running on every replica.
- Credentials/configs present on only one node.
- Temporary files expected by subsequent requests without shared storage.

When the scheduler creates a replica on another node, this local state does not follow automatically.

### 16.2 Named volumes are not distributed storage by default

Docker named volumes with the local driver are managed per daemon host. Two hosts both having a volume named `db_data` does not mean they share **one volume containing the same data**.

When a DB task is scheduled onto another node:

- The old local volume may not exist on the new node.
- A new empty volume with the same name—or different stale data—may be created.
- Network/plugin storage may impose attachment restrictions.
- Unsupported multi-writer access on a filesystem can cause corruption.
- Data restoration requires coordinated storage and application operations.

**Never "migrate" a database simply by creating a same-named volume on another node.** Use properly designed storage backends/replication/backups.

### 16.3 RPO lives in the data protection layer

Suppose an API runs three replicas across three hosts, while the PostgreSQL primary sits on one unbacked disk. If that disk fails, the scheduler can recreate API tasks while order data is lost.

You need:

1. Business-defined RPO.
2. Appropriate backup strategy (logical/physical/PITR) for the database.
3. Monitoring of backup job success and backup age.
4. Restore testing in an isolated environment.
5. Replication/quorum configuration where reduced downtime/data loss is required.
6. Fencing/leader election to avoid split-brain.
7. Post-recovery state consistency verification.
8. Credential protection, encryption, and offsite/immutable backups.

Backups do not replace replication for uptime; replication does not replace backups against user deletion, corruption, or malware.

### 16.4 Queues and asynchronous jobs need crash-safe semantics

When an orchestrator reschedules a worker, the message broker may redeliver in-flight jobs. If side effects committed before ACK, the job can execute twice. If ACK happened before side effects, the job can be lost if the worker crashes.

Required safeguards:

- Transactions, idempotency keys, and deduplication.
- Proper NACK/requeue/visibility timeouts and dead-letter queues.
- Appropriate consumer group rebalancing.
- Graceful shutdown that stops fetching before exiting.
- Checkpointing for long-running jobs.
- Duplicate/lag/retry metrics.
- Never storing sole job state in a container writable layer.

More workers increase throughput/availability, but **do not automatically achieve exactly-once processing**.

### 16.5 Replicated databases still require capacity and failover testing

An HA DB setup may involve:

- Leader/primary and followers/replicas.
- Sync or async replication with explicit trade-offs.
- Quorum/election, fencing, and backups.
- Read/write endpoints or failover proxies.
- Client reconnect/transaction retry logic.
- RPO/RTO bounds per failure mode.

When a primary fails, promotion to a replica takes time or can drop recent writes under async replication. Do not assume an orchestrator prevents all transaction loss. Rehearse **network partitions, replica lag, failovers, and restores** specific to the database product.

## 17. Autoscaling and availability under traffic spikes

### 17.1 Auto-restart, self-healing, and autoscaling differ

- **Auto-restart:** restarts a process/container when exit/policy criteria match.
- **Service-level self-healing:** reconciles desired replicas, detects failed tasks, and replaces tasks when feasible.
- **Horizontal autoscaling:** changes desired replica count based on load/metrics/policy.
- **Node autoscaling:** adds/removes machines to satisfy pod/task scheduling.
- **Load shedding:** actively rejects/sheds excess traffic when capacity is exceeded.
- **Backpressure:** throttles producers so downstream systems are not overwhelmed.

A Swarm service maintaining a fixed replica count does not mean it **scales up replicas automatically at 90% CPU**. Kubernetes HPA also requires properly configured metrics/targets/resources and will not rescue an app bottlenecked by its DB.

### 17.2 Load-resilient architectures require multi-signal scaling

For instance, a queue worker might scale based on:

- Queue depth and message age.
- Average/p95 processing duration.
- Downstream DB/API latency.
- CPU/RAM and worker concurrency.
- Retry/dead-letter rates.
- Available nodes and container startup time.

Looking solely at CPU misses huge queue backlogs when workers block on network/DB I/O. Scaling blindly on queue depth can overwhelm the DB connection pool.

### 17.3 Hysteresis and cooldowns prevent scaling oscillation

If an autoscaler adds replicas the moment CPU crosses a threshold and removes them immediately below it, bursty traffic causes continuous replica flapping:

- Startup/warm-up adds extra load.
- Cold caches worsen latency.
- DB connection churn spikes and drops sharply.
- Concurrent rolling updates and autoscale become unpredictable.
- Image pulls and network saturate.

You need **cooldown/hysteresis, resource requests, max replicas, rate limits, and sound metrics**. Orchestrators merely execute configured policies; flawed policies create new instability.

### 17.4 When load exceeds infrastructure limits

Suppose every node is out of RAM. Setting `replicas: 20` creates Pending tasks without lowering error rates. Your plan needs:

1. Capacity headroom.
2. Quotas and autoscaler max bounds.
3. Node scaling/provisioning within expected lead times.
4. Queuing/backpressure and bulkhead limits.
5. Appropriate caching.
6. DB pooling and downstream limits.
7. Business-prioritized load shedding.
8. SLO alerts with time-to-exhaustion.

**Orchestrators do not conjure physical hardware from a scale command.**

## 18. Lab A — Compose demonstrates restart policies differ from health and host-level HA

**Objective:** create two BusyBox containers on a lab Docker Engine: a `crashloop` container that intentionally exits non-zero to observe restart policies, and an `unhealthy` container that stays alive while its healthcheck persistently fails, demonstrating that **health status does not force standalone Engine to restart a container**.

**Safety requirements:** Docker Engine/Compose on a **dedicated** personal host or VM, verified Docker context, ability to pull `busybox:1.36`, and a few tens of MB free disk. This lab **publishes no ports, mounts no Docker socket, uses no privileged mode, and creates no data volumes**. If the project name conflicts with existing resources, rename it in the file and commands rather than deleting someone else's work.

### 18.1 Minimal Compose file

Create a dedicated directory `boundary-compose-lab-009` and `compose.yaml`:

```yaml
name: boundary-compose-lab-009

services:
  crashloop:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        echo "crashloop started"
        sleep 12
        echo "crashloop exits with code 42"
        exit 42
    restart: "on-failure:3"

  unhealthy:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        echo "unhealthy demo is alive"
        sleep 3600
    healthcheck:
      test: ["CMD-SHELL", "test -f /tmp/ready.flag"]
      interval: 3s
      timeout: 1s
      retries: 2
      start_period: 1s
    restart: unless-stopped
```

Analysis:

- `crashloop` runs for more than 10 seconds and exits with code 42; Docker's restart policy applies under normal container lifecycle rules. `on-failure:3` caps retries under supported Docker behavior.
- `unhealthy` has PID 1 running `sleep` without `/tmp/ready.flag`, so the healthcheck fails and the container transitions to `unhealthy`.
- `restart: unless-stopped` **does not restart the container because health=unhealthy** in standalone Engine.
- There are no published ports or external LBs, as the objective is observing **Engine/health boundaries** rather than building a production service.

### 18.2 Preflight

```bash
docker context show
docker version
docker compose version
docker compose config --quiet
docker compose config --services
```

Proceed only if the daemon is the **intended lab host** and the project name belongs to you. Never target a remote production context simply because your laptop Docker CLI can reach it.

### 18.3 Start and observe

```bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=30
```

After waiting past the 12-second runtime of `crashloop`, observe again:

```bash
docker compose ps -a
docker compose logs --timestamps --tail=60 crashloop

docker inspect \
  --format '{{.RestartCount}} {{.State.Status}}' \
  "$(docker compose ps -a -q crashloop)"
```

Actual numbers depend on Docker Engine/Compose versions, observation timing, and backoff behavior. **Do not assume an exact restart count at a fixed timestamp**. After three retries, `crashloop` eventually stops restarting per the policy.

### 18.4 Verify unhealthy status while process stays running

```bash
docker compose ps -a

docker inspect \
  --format '{{.State.Status}} {{json .State.Health}}' \
  "$(docker compose ps -a -q unhealthy)"
```

Once enough healthchecks have run, you can observe `Status=running` alongside `Health.Status=unhealthy`. This demonstrates that a live process **does not mean ready to serve**, and standalone Engine **does not launch a replacement application on another host**.

**Do not run `docker kill` or attempt to crash the host to prove failure.** This lab does not need to simulate host power loss. Reasoning suffices: when the Docker daemon/host stops operating, a local restart policy cannot start containers on another node.

### 18.5 Why is this lab not an HA test?

- Only **one Docker Engine/host** exists.
- There is no external LB or multiple backend replicas.
- `crashloop` is hardcoded fault injection; it does not represent all application bugs.
- `unhealthy` proves health classification does not auto-heal the service.
- There is no stateful database or measured RPO/RTO.
- There is no recovery path after host failure.

The lesson is that **restart policies and healthchecks are useful primitives, not a service-level availability guarantee**.

### 18.6 Clean up only the lab project

```bash
docker compose down
```

The project defines no volumes and holds no business state. Do not run `docker system prune` or `docker image prune -a` on shared hosts just to clean up a lab. If preserving logs for study, save them via internal study channels; there are no secrets in this dummy data.

## 19. Lab B — Swarm: observing desired replicas and rolling task replacement

**Objective:** on an authorized multi-node lab Swarm, create a three-replica service, inspect placement, perform one service spec update so Swarm replaces tasks per policy, and observe what happens when **one worker node is set to drain**.

**Safety requirements:** an isolated lab Swarm cluster with one manager and at least two workers on a private network; sufficient capacity to run at least three nginx tasks even with one worker drained; published TCP port `18099` free; Docker/Swarm network ports securely configured for the lab; ability to pull `nginx:stable-alpine` from all nodes. **Never init/force-leave/drain production nodes**, never use real cluster images as samples, and never expose management APIs publicly.

### 19.1 Verify context and topology

On the lab Swarm manager:

```bash
docker context show
docker info --format '{{.Swarm.LocalNodeState}}'
docker node ls
docker service ls
```

Proceed only if service name `boundary-swarm-lab-009` does not exist, port `18099/tcp` does not conflict, and all nodes belong to the lab. If no cluster is ready, provision **a separate cluster following admin procedures**; this exercise does not ask you to alter/firewall/re-init an existing cluster.

### 19.2 Declare a service with desired replicas

```bash
docker service create \
  --name boundary-swarm-lab-009 \
  --replicas 3 \
  --publish published=18099,target=80,protocol=tcp,mode=ingress \
  --update-parallelism 1 \
  --update-delay 5s \
  --update-order start-first \
  --update-failure-action rollback \
  nginx:stable-alpine
```

Reading the flags:

- `--replicas 3`: Swarm-level desired task count.
- `--publish ... mode=ingress`: published endpoint with inter-node routing mesh.
- `--update-parallelism 1`: coordinates updates in batches of one task where applicable.
- `--update-order start-first`: starts new task before stopping old task per strategy.
- `--update-failure-action rollback`: rolls back based on Swarm failure criteria, not all business errors.
- Nginx's default page returns identical content; **HTTP 200 alone cannot prove traffic is balanced 1/3 per replica**.

This image tag is for learning; real systems require tested, pinned image digests plus rollback and registry policies.

### 19.3 Read observed state

```bash
docker service ls
docker service ps --no-trunc boundary-swarm-lab-009

docker service inspect \
  --format '{{json .Spec.Mode}}' \
  boundary-swarm-lab-009

docker service inspect \
  --format '{{json .Endpoint.Ports}}' \
  boundary-swarm-lab-009
```

Cross-check:

- Desired 3 replicas.
- Actual running tasks and node placement.
- Published endpoint matches port/mode.
- Any task errors or pending status if resources/registry/network are lacking.
- Whether tasks actually span multiple nodes.

**Do not assume Swarm's scheduler spread tasks perfectly across every node.** Verify via `docker service ps` before claiming the service survives a given node failure.

### 19.4 Test external endpoint from a lab client

```bash
curl -i --connect-timeout 3 \
  http://<reachable-lab-node-ip>:18099/
```

`<reachable-lab-node-ip>` is a placeholder for a node reachable by the client. HTTP 200 proves one request path works, not that all nodes or availability domains are healthy. In a multi-node lab, test against multiple node IPs.

### 19.5 Update service to observe rolling replacement

There is no need to build a custom image to demonstrate the controller; update a dummy environment variable:

```bash
docker service update \
  --env-add LAB_REVISION=iteration2 \
  boundary-swarm-lab-009
```

Because the task template changed, Swarm performs a rolling update per policy. Observe:

```bash
docker service ps --no-trunc boundary-swarm-lab-009
docker service inspect --pretty boundary-swarm-lab-009
```

`LAB_REVISION` is **dummy data**. Default Nginx does not display it; this lab observes **task replacement**, **not v2 business behavior**. To test deploying a real version, build/push the new image to a registry by digest and update the image reference per release procedures.

### 19.6 Simulate worker maintenance with drain (isolated lab)

This step **affects scheduling**; perform it only in a **fully lab-owned cluster** after confirming the target worker **runs no non-lab workloads**.

Identify a **worker node running a task** from `docker service ps` and verify its ID/name. Then run:

```bash
docker node update \
  --availability drain \
  <verified-lab-worker-node>

docker service ps --no-trunc boundary-swarm-lab-009
docker service ls
```

Swarm will attempt to handle tasks per node drain state and desired replicas. If healthy nodes/capacity remain, tasks can be rescheduled. If resources or constraints fall short, the desired count may **not be achieved**.

**This step does not fully simulate host power failure**: the manager initiates an intentional drain, whereas real host failures involve different network detection and recovery timings. It simply provides controlled observation of the scheduler/reconciliation loop.

### 19.7 Restore node availability and clean up

When finished experimenting:

```bash
docker node update \
  --availability active \
  <verified-lab-worker-node>

docker service rm boundary-swarm-lab-009
docker service ls
```

Restore node availability per owner/lab policy. Never run `docker swarm leave --force` or `docker node rm` just to remove a service. Removing a service can take a moment before all tasks disappear cleanly.

### 19.8 Results to distinguish

| Observation | Compose Lab A | Swarm Lab B |
| --- | --- | --- |
| Multi-node desired replicas | No | Yes |
| Restarting a failed process | Engine restart policy | Swarm task/service lifecycle |
| Moving tasks off a drained node | No cluster scheduler | Possible if eligible nodes/capacity exist |
| Exposing port across multiple nodes | Not automatically | Ingress routing mesh |
| Healthcheck guarantees business logic | No | Also no |
| Data volumes automatically replicated | No | No |
| Zero downtime guaranteed | No | No |
| Separate monitoring/backups required | Yes | Yes |
| Protecting Docker API/control plane required | Yes | Yes |

## 20. Lab C — Tabletop: three scenarios to test availability boundaries

**Objective:** practice incident analysis on paper or in staging **without breaking production servers**. Discuss all three tiers: *detection -> recovery within platform scope -> user and data outcome*.

### 20.1 Scenario A: app deadlocks while process stays alive

```text
T = 00:00  API stopped answering checkout requests
T = 00:10  docker ps still reports Up
T = 00:20  /ready returns 503, /live may still return 200
T = 00:30  Load balancer removes backend if using readiness
T = 00:40  Controller may or may not replace task depending on probe policy
```

Questions:

- Does an exit-based Docker restart policy help?
- Is the healthcheck testing the process or business functionality?
- Can the backend be removed without killing the app so in-flight requests drain?
- Does restarting the task fix the underlying deadlock bug?
- Who decides root cause and ships the fix?

**Conclusion:** health, readiness, LB, and controller are **separate layers**. Never substitute a single process state for all of them.

### 20.2 Scenario B: node loses connectivity

```text
3 API replicas
Node A: API1
Node B: API2
Node C: API3

Node B loses connectivity from the cluster.
```

Questions to verify:

1. Are clients using node B's public IP or an external LB?
2. How fast do DNS/LBs remove backend B?
3. How long until the orchestrator marks node/task B unavailable?
4. Do nodes A/C have enough CPU/RAM for a replacement?
5. Are registry/secrets/network/storage available to launch the new task?
6. Is there an RTO for network partitions?
7. If B returns with stale state, is fencing/reconciliation needed?
8. Which node hosts the database/queue?

**Conclusion:** rescheduling is not successful failover if the client path or state does not recover.

### 20.3 Scenario C: DB storage is lost

```text
API: 3 healthy replicas across 3 nodes
Database: 1 primary, local volume, no backup/replication
DB host loses disk permanently
```

The orchestrator can keep three API replicas running, yet checkout depends on the DB and fails. Data cannot be recovered from the application image.

Must address:

- What RPO is acceptable and where can data be recovered from?
- Is there a tested backup/PITR restore?
- Is there a DB HA/failover mechanism?
- How is the DB endpoint switched?
- Are schema/app versions compatible after restore?
- Must pre-incident submitted transactions be reconciled?

**Conclusion:** a "green" API cluster does not prove the data system is safe or available.

### 20.4 Recording tabletop outcomes

```text
Scenario: <A/B/C>
Business impact: <which SLO violated>
Detection signal: <probe/metric/alert>
Expected action: <restart/reschedule/reroute/restore>
Actual evidence required: <logs, task states, client metrics>
Recovery dependency: <nodes, registry, network, DB, backups>
RTO/RPO target: <approved values>
Manual intervention: <owner/escalation>
Rollback/recovery: <tested steps>
Gap / next action: <ticket>
```

This is a recording template, not real data. A productive tabletop ends with **verifiable conditions and clear owners**, not "Swarm will handle it."

## 21. Common operational pitfalls and why restarting containers falls short

| Symptom | Common false conclusion | Evidence-based diagnosis | Remediation direction |
| --- | --- | --- | --- |
| Container `Up` but HTTP 500 | If Docker runs, app is healthy | Request tracing, readiness, DB errors | Fix business logic/dependency |
| Container healthy but checkout wrong | Probe passes so SLO is met | Business SLIs/synthetic tests | Quality gate, rollback/fix-forward |
| App process exits and auto-restarts | System already has HA | Host failure simulation/tabletop | Multi-node/topology per requirements |
| Container unhealthy still `Up` | Restart policy is broken | Health vs `State.RestartCount` | Use controller/readiness with proper policy |
| Compose `depends_on` healthy at startup | Dependency is always present | Post-startup DB/queue monitoring | Retry/backoff, HA dependencies |
| Compose scale 3, losing node loses whole API | Three containers equal three failure domains | Placement/host identity | Multi-node scheduler and LB |
| Compose scale hits "port already allocated" | Scaling is broken | Fixed host port mapping | Proxy network, multi-backend design |
| Service 3 replicas all on one node | Scheduler hard-spreads automatically | Service task placement | Hard/soft topology policies |
| Service replicas `3/3` yet client times out | Replica count alone suffices | LB/DNS/firewall/overlay/MTU | Inspect every network layer |
| Worker node dies, new task Pending | Orchestrator "fails to self-heal" | Resources/constraints/registry | Provision capacity or fix placement |
| Swarm manager quorum lost | All runtime immediately dies | Data-plane vs control-plane status | Quorum recovery per runbook |
| Swarm ingress port open, backend silent | Routing mesh guarantees app | `service ps`, app listen, underlay | Fix task/network/readiness |
| Kubernetes Pod `Running` but not Ready | Running Pod is serving traffic | Readiness probe/Service endpoints | Startup/dependency logic |
| Kubernetes HPA does not scale Pods | K8s always autoscales | HPA object, metrics, targets | Configure metrics/HPA if needed |
| Pods Pending during autoscale | HPA lacks features | Node capacity, requests, quotas | Capacity scaling/limits |
| LB still routes to failed node | Scheduler updates DNS | LB health/TTL/backend list | External LB failover policy |
| Rolling update causes 502s | Controller drains HTTP automatically | Client errors, readiness, stop timing | Pre-drain/grace/more capacity |
| Start-first fails to place new task | Swarm rollout has random bug | Host-published fixed port conflict | Stop-first/port architecture |
| Image rollback does not save DB | Orchestrator rolls back all data | DB migrations/events | Expand-contract, backups |
| Replicated DB loses data | Three containers mean three safe copies | DB replication/quorum/storage | Design DB HA/PITR |
| Same-named volume on 2 hosts does not share data | Volume name implies shared storage | Volume driver/mount source | Appropriate storage/DB replication |
| New node fails to pull image | Scheduler will rebuild it | Registry auth/digest/platform | Push immutable images, credentials |
| Repeated OOM kills | More restarts will cure it | `OOMKilled`, RAM metrics | Fix capacity/limits/app leaks |
| Uploaded files vanish when task moves nodes | Container volume moves automatically | App mount path/driver | Object store/shared durable storage |
| User sessions lost on scale | Load balancing is always sticky | Session locality/affinity | External shared session store |
| Queue jobs run twice after failover | Reconcile gives exactly-once | ACK/DB timeline | Deduplication/outbox/inbox |
| Cron runs three times across three replicas | Scheduler runs cron once | Logs/leader ownership | Leader/queue/dedicated scheduler |
| RTO after node loss misses target | Three nodes mean instant failover | Detection + reschedule + warmup timings | Optimize readiness/LB/capacity |
| Green deploy while registry unavailable | Running app unaffected | Can a replacement pull image? | Registry replication/retention/offline plan |
| DNS TTL causes errors after node shift | Docker LB alone suffices | Client cache/resolver/edge metrics | LB/DNS failover architecture |
| Docker API exposed on TCP 2375 | Internal-only is surely safe | Network reachability/audit | Never expose daemon API without TLS |
| CI mounts host `docker.sock` | Job only builds so zero risk | Raw Docker API permissions | Isolated/trusted builder |
| DR consists only of backup files | Having backups guarantees restore | Restore drill and data checksums | Test restores to RPO/RTO |
| Data corruption spreads to replicas | Replication prevents all data loss | Replica state/audit/backup history | Immutable/offsite backups, PITR |
| Orchestrator keeps restarting API during slow DB | Restarts will fix the DB | DB metrics and app health | Circuit breakers/backpressure |
| Canaries still fail because v2 writes new schema | Canary always rolls back cleanly | Schema compatibility | Expand-contract/change gating |
| Scaling up worsens latency | More replicas are always faster | DB pool/load, node CPU | Capacity/limits/concurrency tuning |

### 21.1 Distinguishing self-recoverable failures from human-required ones

**Recoverable within policy scope:** single process crash, one dead task, node drain/failure with spare nodes, removing one unhealthy replica per mechanism, an observable rollout failure.

**Requiring human intervention/redesign:** repeatable code bugs across all replicas, DB corruption, lost backups, insufficient total capacity, zero-day compromises, quorum-breaking partitions, incompatible migrations, business SLO regressions missed by healthchecks.

Restarting buggy code thousands of times can worsen incidents and destroy forensic evidence.

### 21.2 Do not confuse symptoms with root causes

For example, `CrashLoopBackOff` in Kubernetes or repeated Swarm task restarts may merely be symptoms of:

- Wrong image architecture.
- Revoked DB credentials.
- Failed startup migration.
- Insufficient memory/OOM.
- Unreachable dependency DNS.
- Application exception.
- Overly sensitive health probes.

Do not paper over everything with `restart: always` or deleting Pods/tasks. Investigate **exit reason, dependencies, image digest, resource limits, health probes, and logs** at the proper layer.

## 22. Investigation runbook when SLO fails despite running containers

### 22.1 Phase 0 — From the user's perspective

Record first:

```text
Incident ID:
Start time:
Affected SLI/SLO:
Customer/business impact:
Environment:
Deployment/image digest:
Current working path (client -> edge -> backend -> DB):
Incident owner:
Last known good version:
```

**Do not begin by running `docker restart` on every container.** That can wipe evidence, add disruption, shift task locations, or trigger needless DB failover.

### 22.2 Phase 1 — Verify runtime and configuration

On the authorized Engine:

```bash
docker context show
docker version
docker info --format '{{.Name}} | {{.DockerRootDir}}'

docker ps -a
docker system df -v
```

Depending on environment, add:

**Standalone Compose**:

```bash
docker compose ps -a
docker compose config --services
docker compose logs --tail=100 <verified-service-name>
```

**Swarm manager**:

```bash
docker node ls
docker service ls
docker service ps --no-trunc <verified-service-name>
docker service inspect --pretty <verified-service-name>
```

**Kubernetes** (only when the cluster actually uses Kubernetes and you are authorized):

```bash
kubectl get deployments,pods -n <approved-namespace>
kubectl describe deployment <verified-deployment-name> -n <approved-namespace>
kubectl get events -n <approved-namespace>
```

Read only the **required scope/namespace/host**. Inspect/describe outputs can reveal environment variables, labels, or sensitive configs; do not publish raw output.

### 22.3 Phase 2 — Separate control plane, data plane, and app/data

```mermaid
flowchart TD
    FAIL["SLI/SLO failure"] --> EDGE{"Does client reach edge/LB?"}
    EDGE -->|"No"| PUBLIC["DNS/LB/public route/firewall"]
    EDGE -->|"Yes"| ROUTE{"Healthy backend endpoint available?"}
    ROUTE -->|"No"| ORCH["Desired/observed replicas, scheduler, capacity"]
    ROUTE -->|"Yes"| HEALTH{"Is application truly ready?"}
    HEALTH -->|"No"| APP["Process, startup, CPU, memory, dependency"]
    HEALTH -->|"Yes"| DATA{"Business request and data path OK?"}
    DATA -->|"No"| DEP["DB/queue/secrets/schema/transactions"]
    DATA -->|"Yes"| CLIENT["Client behavior, retries, cache, semantics"]
    ORCH --> ACTION["Remediate the right layer by owner"]
    PUBLIC --> ACTION
    APP --> ACTION
    DEP --> ACTION
    CLIENT --> ACTION
    ACTION --> VERIFY["E2E tests + metrics + business state"]
```

Do not confuse:

- **Desired count** and **running count**.
- **Running count** and **ready endpoints**.
- **Ready endpoints** and **correct business responses**.
- **Control-plane reachability** and **data-plane request availability**.
- **Traffic rerouting** and **database state restoration**.

### 22.4 Phase 3 — Check whether automated recovery still functions

Questions:

1. Does the control plane/manager have quorum or a working API?
2. Does the scheduler have available resources/headroom?
3. Are nodes in active/ready state?
4. Do placement constraints accidentally exclude all nodes?
5. Can images be pulled and do they match the platform?
6. Are secrets/credentials valid and delivered to tasks?
7. Are overlay/CNI/storage attachments functioning?
8. Are health/readiness probes reasonable?
9. Has the external LB backend pool been updated?
10. Are DB/state still consistent and restorable?

If the answer is "no" for capacity or state, **increasing restart counts will not produce better outcomes**.

### 22.5 Phase 4 — Minimal change intervention

General priority order:

1. Protect data and preserve incident evidence.
2. Block/throttle error sources or overload traffic if authorized.
3. Reroute traffic away from genuinely broken backends once verified.
4. Restore dependencies (DB/registry/network/secrets) via the right owner.
5. Add capacity or adjust placement through change procedures.
6. Rollback/fix-forward artifacts when code/config is the cause.
7. Adjust healthchecks/timeouts when evidence shows misconfiguration.
8. Restore data from backup/PITR if needed, per RPO/RTO and approval.
9. Test client/business invariants after intervention.
10. Complete root-cause investigation and long-term remediation.

Do not force a platform to continuously restart a database while it is recovering WAL or catching up on replication lag; follow a database-aware runbook.

### 22.6 Phase 5 — Verify outcome against SLO

- External clients hit the API cleanly through the edge.
- Ready endpoint count is accurate and spans multiple failure domains.
- Error rates/latency/backlogs return within normal bounds.
- Business transactions yield consistent outcomes.
- No unreconciled duplicate requests/jobs remain.
- Task image digests match release records.
- DB replication/backup/restore monitoring is healthy.
- Cluster control plane holds enough quorum/capacity for the next incident.
- Alerts stay clear over an appropriate observation window.
- Incident record captures owner, root cause, and changes applied.

**Never declare recovery solely because `docker ps` shows three `Up` lines.**

## 23. Upgrade roadmap from single-host Docker to multi-node availability

### 23.1 Step 1 — Build the foundation right first

Before choosing an orchestrator:

- Write Dockerfiles with minimal runtimes and proper signal handling.
- Use an approved image registry and digests.
- Move state out to durable services/storage.
- Provide health/readiness endpoints and application metrics.
- Implement DB connection retries and idempotency.
- Rehearse backups and restores.
- Keep secrets out of Dockerfiles and env logs.
- Maintain CI tests and smoke/integration suites.
- Establish ownership and incident runbooks.

Without these, moving Compose to Kubernetes may simply shift the same failures onto a more complex system.

### 23.2 Step 2 — Define objectives and acceptable failure budgets

Build an inventory:

| Information | Decision question |
| --- | --- |
| Business criticality | What is the impact of a one-hour outage? |
| SLO/SLI | Measured on which requests? Over what window? |
| RTO/RPO | How much recovery time and data loss are tolerable? |
| Traffic pattern | Bursty, streaming, queued, or batch? |
| Stateful services | Where do DBs, object storage, uploads, and sessions live? |
| Failure domains | Host, rack, zone, region, provider? |
| Team skills | Who runs 24/7 ops, and do they know runbooks/quorum? |
| Budget | Infrastructure, licensing, support, and engineering time? |
| Security | Multi-tenant isolation, compliance, and blast radius? |
| CI/CD | How are digest builds/pushes, approvals, rollbacks, and audits handled? |

Only after setting targets should you select **Compose + manual failover**, **Swarm**, **managed/self-managed Kubernetes**, or another platform.

### 23.3 Step 3 — Remove single-host assumptions

A migration typically requires:

1. A registry from which **every node** can pull immutable images.
2. Separation of application code, configuration, secrets, and persistent data.
3. Networking, service discovery, and internal DNS design.
4. External LB/Ingress/Gateway and TLS.
5. Health/readiness and graceful shutdown.
6. Replica counts, resource requests, and limits.
7. Placement across multiple failure domains.
8. Persistent storage, DB HA, and backups.
9. Centralized logging, metrics, and tracing.
10. Release/rollback policies and disaster recovery drills.

**Do not merely copy a Compose file into Stack/Kubernetes and expect identical semantics.** Build, restart, ports, healthcheck, volumes, deploy, host binding, and secret mount fields can behave differently across platforms.

### 23.4 Step 4 — Fault-test each layer

Tests should be ordered and **authorized in staging/lab**:

- Abnormal single process exit.
- Unhealthy task while process remains alive.
- Worker node drain, followed by lab node failure simulation.
- Loss of connectivity to a non-critical dependency.
- Network latency/MTU issues and external LB failover.
- Image pull/registry unavailability during rollout.
- Resource constraints leaving tasks Pending.
- Rolling update where the new version fails readiness.
- Database failover/restore drill.
- Request idempotency and queue redelivery.
- Zone failure tabletop or controlled exercise.
- Credential rotation and certificate expiry scenarios.

After each test, measure **time to detect/route/recover**, client SLIs, and data integrity—not just whether a new task spun up.

### 23.5 Step 5 — Operate under controlled desired state

Once running an orchestrator:

- Configurations live in Git/source of truth.
- Deployments have clear approvals, identity, and audit trails.
- Never patch live service specs manually while leaving YAML stale.
- Verify image digests and provenance.
- Review resource quotas, placement, and security policies.
- Test rollbacks for controller/cluster upgrades.
- Govern backups, control-plane state, and certificates.
- Monitor capacity and failure domains.
- Equip on-call with runbooks splitting control plane, data plane, and app.
- Let every incident produce a measurable SLO or recovery improvement.

Only then does orchestration **genuinely increase availability**, instead of merely adding dashboards without changing operational discipline.

## 24. Security and supply-chain boundaries in orchestration platforms

### 24.1 Orchestrators amplify control-plane power, requiring stronger protection

Admin access to one Engine is already powerful; cluster-admin access affects multiple nodes and workloads. You need:

- Least-privilege identity and authorization.
- Never grant a rootful Docker socket to untrusted CI.
- Secret management and credential rotation.
- Network segmentation across control plane, data plane, and the Internet.
- Admission/policy gates where platform-supported.
- Image provenance, SBOM, and vulnerability scanning.
- Least-privileged runtime users/capabilities and read-only filesystems where appropriate.
- RBAC and tenant boundaries.
- Audit logs for workload, image, secret, and network changes.
- Governance over certificates, cluster join tokens, and backup keys.

### 24.2 "Running multiple replicas" does not shrink a vulnerability

Deploying an image with an RCE flaw across three replicas multiplies exposed targets. If all replicas share an over-privileged DB credential, an attacker can compromise the entire database.

Replication/HA never replaces:

- Patching and image trust.
- Input validation and application authorization.
- Least-privilege secrets.
- Egress controls.
- Runtime isolation.
- Dependency/SBOM scanning.
- Incident containment and rebuilding from clean images.

### 24.3 CI/CD is the gateway to availability

When a new image is broken, a release pipeline can move the entire cluster from a healthy version to a broken one. Therefore:

1. Build/test artifacts independently; never build ad hoc on production nodes.
2. Never share raw production Docker sockets with PR jobs.
3. Verify image digests and policies prior to deploy.
4. Enforce rollout controls, incremental updates, and pause criteria.
5. Gate on business metrics where needed.
6. Retain known-good digests for rollback.
7. Execute backward-compatible schema migrations.
8. Monitor and safeguard backups/restores.
9. Never prune host-wide images/volumes mid-incident during deployment trouble.
10. Maintain an audit trail from commit to runtime.

Orchestrators are built to **converge on whatever state you declare**. If you declare a broken image and omit health/business gates, the orchestrator can efficiently roll out that failure cluster-wide.

### 24.4 Multi-node architectures expand the network attack surface

A multi-node cluster typically requires:

- Private control-plane and node-to-node communication.
- Container overlay/networking ports.
- Registry image pulls and secret distribution.
- Metrics/logs control paths.
- Public ingress traffic.
- Backup/restore/cross-zone networking.

Never open Swarm infrastructure ports like TCP 2377, TCP/UDP 7946, or UDP 4789 to the public Internet. For Kubernetes or other platforms, apply ports/policies specific to that deployment rather than copying Swarm port lists everywhere.

## 25. Availability design and operations checklist

### Architecture

- [ ] Distinguished container uptime from business service availability.
- [ ] Defined explicit SLIs/SLOs and RTO/RPO for critical failure scenarios.
- [ ] Inventoried failure domains and existing SPOFs.
- [ ] Clarified which layer Docker Engine/Compose/Swarm/Kubernetes is responsible for.
- [ ] Do not treat `restart: always` or `unless-stopped` as multi-host failover.
- [ ] Do not assume Docker `HEALTHCHECK` auto-restarts unhealthy containers in standalone Engine.
- [ ] Do not assume Compose `depends_on: service_healthy` continuously monitors dependencies.
- [ ] Configured sufficient replicas and placement across failure domains per verified policy.
- [ ] Provisioned headroom for single-node loss and start-first overlap.
- [ ] Distinguished control-plane quorum from client data-plane availability.
- [ ] Accounted for registry/secret/network/storage dependencies during rescheduling.

### Application and data

- [ ] Exposed `/ready`, `/live`, or meaningful architecture-aligned checks.
- [ ] External LB/Service honors readiness/health signals properly.
- [ ] Implemented graceful stop, connection draining, and suitable request timeouts.
- [ ] API retries use idempotency keys for sensitive write actions.
- [ ] Queue workers implement ACK/requeue/deduplication and retry bounds.
- [ ] Sessions/uploads do not rely solely on one replica's writable layer or RAM.
- [ ] Databases have replication/backups/PITR/restore drills matching RPO/RTO.
- [ ] Do not label multiple DB containers as HA without replication/election/fencing.
- [ ] Schema migrations preserve rollback/fix-forward or compatibility windows.
- [ ] Volume attachment and data mobility match the backend/driver design.
- [ ] Rehearsed node failure, DB failure, and corruption under change policy.

### Deployment and security

- [ ] Images are built/pushed by immutable digest and signed/scanned per policy.
- [ ] Nodes can pull the exact artifact and platform.
- [ ] Rollouts enforce parallelism/unavailability budgets and health/business gates.
- [ ] Do not use `docker compose restart` to deploy a new image.
- [ ] External LB/certificates/host routing do not depend on a single node.
- [ ] Docker Engine/socket/cluster admin APIs are restricted to authorized principals.
- [ ] Never run untrusted CI against the production Docker socket.
- [ ] Secrets and configurations are provisioned and rotated under control.
- [ ] Logging/metrics/traces are centralized without leaking credentials.
- [ ] Rollback/fix-forward/recovery approvals and owners are designated.
- [ ] Do not use `docker system prune -a --volumes` as a default recovery step.

### Verification

- [ ] Tested process crashes with restart policies to verify local self-restart limits.
- [ ] Observed an unhealthy container while its process remained running.
- [ ] Verified actual replica counts and node placement.
- [ ] Tested draining a worker in a lab to observe scheduler behavior.
- [ ] Tested external client requests via LB/ingress, not just localhost.
- [ ] Measured time-to-detect, time-to-reroute, and time-to-recover.
- [ ] Verified SLOs/error rates during rolling updates.
- [ ] Proved backups restore cleanly into an isolated environment.
- [ ] Tested registry/network/capacity shortages during replacement.
- [ ] Every incident record distinguishes process, scheduler, data, and client-routing failures.

## 26. Self-check questions

1. **Why does `docker ps` reporting `Up` not prove a service is available?** A living process does not mean readiness or correct business logic.
2. **How do Docker CLI and Docker Engine differ?** The CLI sends requests; the Engine manages containers/images/networks/volumes on a daemon.
3. **What kinds of failures can a restart policy recover?** Certain process/container exits on the same daemon host.
4. **Does a restart policy move a container to another host on power loss?** No.
5. **Does `unless-stopped` equal HA?** No; it is solely a local lifecycle restart policy.
6. **Does an unhealthy Docker HEALTHCHECK auto-restart a standalone container?** Not by default.
7. **Does `depends_on: service_healthy` monitor a dependency forever?** No; it primarily coordinates startup per Compose semantics.
8. **Can Compose running three replicas on one host survive host failure?** No.
9. **Why can Compose scaling hit host-port collisions?** Multiple containers bind the same fixed host port.
10. **What is desired state?** Target configuration of task counts, images, and policies a controller aims to maintain.
11. **What does a reconciliation loop do?** Compares observed state with desired state and takes feasible corrective action.
12. **Why can reconciliation fail to reach desired state?** Missing nodes/capacity/credentials/network/storage or control-plane outage.
13. **Are three replicas guaranteed to spread across three nodes?** No; placement policies and actual checks are required.
14. **How do preferences differ from hard anti-affinity?** Preferences try to spread but can fall back; hard constraints can leave tasks pending if no eligible node exists.
15. **What is a failure domain?** A scope within which one shared fault can take down multiple components together.
16. **Why are three VMs on the same physical host not three independent failure domains?** They share single points of failure in hardware, power, and networking.
17. **Are availability and durability synonymous?** No; staying reachable and keeping data intact are separate properties.
18. **What does an SLI measure?** Actual behavior such as request success/latency or job completion.
19. **What is an SLO for?** Setting measurable service-quality targets over a time window.
20. **What is RTO?** The target time to restore service after an outage.
21. **What is RPO?** The target acceptable data-loss window measured in time.
22. **Does orchestrator task rescheduling guarantee RPO?** No; data replication and backups are needed.
23. **How does a Swarm service differ from `docker run`?** A service has desired replicas and cluster-wide scheduling/task management.
24. **Can Swarm ingress let a node without a task accept published traffic?** Yes, when the routing mesh and network are healthy.
25. **Does losing Swarm manager quorum immediately halt the data plane?** Not necessarily; separate control and data planes.
26. **What does a Kubernetes Deployment manage?** Desired Pods/replicas and rollout policies for suitable workloads.
27. **How does readiness differ from liveness?** Readiness gates new work; liveness indicates whether a process needs restarting.
28. **Does a Kubernetes Service automatically provide public TLS, WAF, and DNS?** Not by default; edge/gateway/controller configs are required.
29. **Does StatefulSet automatically configure PostgreSQL replication?** No.
30. **Do same-named named volumes on two hosts sync automatically?** No.
31. **Why is a database a common-mode failure point across API replicas?** All replicas depend on the DB; DB failure disables the service.
32. **How does app autoscaling differ from node scaling?** One changes task count; the other adds machines for the scheduler.
33. **Does Docker Swarm provide CPU HPA like Kubernetes out of the box?** No; metric-based autoscaling requires separate tooling.
34. **Does Kubernetes HPA run by default for every Deployment?** No; HPA and metrics must be configured.
35. **Why can scaling out API replicas slow down a database?** More connections/requests push heavier load onto the DB bottleneck.
36. **What should you do when an app reports healthy while checkout fails?** Check business SLIs and DB/queue/dependencies rather than just restarting.
37. **Does rolling back an image always roll back data?** No.
38. **What strategy enables safe rollbacks across schema changes?** Expand-contract/compatibility windows, backups, and migration plans.
39. **Why does replica replacement require an image registry?** A new node must pull the exact image digest/platform to start the task.
40. **What did Compose Lab A prove?** Engine restarts crashed processes locally, but does not auto-restart merely unhealthy containers or move them across hosts.
41. **What did Swarm Lab B prove?** Desired replicas, task placement/rolling replacement, and conditional rescheduling on node drain.
42. **Does node drain fully simulate host power loss?** No; it is an intentional administrative transition.
43. **What does a Pending task after node failure mean?** The scheduler cannot place it due to capacity/constraints/network/storage/registry or policy.
44. **Why does an LB need health checks beyond the scheduler?** So clients avoid paths, nodes, or backends not serving properly.
45. **What can retrying a POST without idempotency cause?** Duplicate transactions or unintended side effects.
46. **Why is graceful shutdown still essential with an orchestrator?** To stop accepting work and drain/recover in-flight requests/jobs during rollouts.
47. **Should a database automatically restart on a single healthcheck failure?** Not reflexively; DBs need recovery and quorum semantics.
48. **What risk comes with giving CI access to the Docker socket?** It grants near-root control over the host Engine, dangerous with untrusted code.
49. **When is single-host Compose still appropriate?** When downtime/RTO and scope are acceptable, backups/monitoring/runbooks exist, and multi-node HA is unnecessary.
50. **When should you consider an orchestrator?** When requirements call for desired replicas, multi-node rescheduling, rollout policies, placement controls, and less manual toil per SLO.
51. **What matters most when choosing between Swarm and Kubernetes?** Failure profiles, SLO/RTO/RPO, stateful dependencies, team skill, and total cost/risk.
52. **Can a controller fix buggy SQL or business logic?** No; application fixes, QA, and appropriate rollbacks are required.
53. **How does "three running replicas" differ from "service meets SLO"?** One is a runtime count; the other is client outcomes across the full dependency path.
54. **Why rehearse node/network/storage failures?** To observe real recovery timings and uncover unexpected SPOFs.
55. **What is the design takeaway of this lesson?** **Use Docker to manage containers, use orchestration when desired service state must span failure domains, and validate availability via client SLOs and data safety.**

**Remember:** **A Docker command controls a container on one daemon; an orchestration platform continuously tries to maintain a service's desired state across multiple nodes.** `docker run --restart` helps with certain process exits but cannot move workloads on host failure; `docker compose up` declares multi-service stacks on an Engine without adding multi-node HA; Swarm/Kubernetes bring scheduling, reconciliation, service endpoints, and rollout policies yet **do not fix business logic, supply infinite resources, or protect data automatically**. Real availability depends on **failure domains, spare capacity, health/readiness, load balancers, image registries, storage/DB HA, backups/restores, and testing against SLO/RTO/RPO**. Always ask **"If a node, DB, or edge fails, what can clients still do, does data stay accurate, and who recovers the rest?"** before declaring a system highly available.
