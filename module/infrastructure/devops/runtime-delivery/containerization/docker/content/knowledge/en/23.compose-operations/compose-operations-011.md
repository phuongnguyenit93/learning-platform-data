# Single-Host Limitations of Compose for High Availability and Multi-Host Orchestration

You run a web application with Docker Compose on a single server. When one container crashes, `restart: unless-stopped` lets Docker Engine restart that process. To improve fault tolerance, you run `docker compose up -d --scale api=3` and see three API containers running. Yet when the server's disk fails, power drops, or host networking is severed, **all three replicas go down together**. Increasing container count **on the same machine** does not turn a setup into a high-availability cluster.

Another common misconception: you run the Docker CLI from your laptop targeting server A to deploy Compose, then point to server B and deploy the same file. Both servers now run containers, yet they **do not form a cluster**, do not share service DNS, do not sync named volumes, and have no scheduler shifting workloads from A to B if one machine goes offline.

This lesson belongs to the **Compose Operations** chapter of the Docker module. It explains accurately what Docker Compose does well on a single Docker Engine, what Compose does not provide out of the box regarding **high availability (HA)** and **multi-host orchestration**, and which additional components are required before claiming a production service meets availability targets.

## Learning Objectives

After this lesson, you will be able to:

1. Define the management scope of a Compose project and distinguish **Docker CLI**, **Docker Engine**, **host**, **container**, **service**, and **cluster**.
2. Explain why multiple replicas on the same host do not eliminate **single points of failure** at the host, storage, or network tier.
3. Distinguish `restart` policies, `healthcheck`, `depends_on`, `up --wait`, `--scale`, and true multi-host orchestration.
4. Evaluate load balancing, service discovery, placement, rescheduling, rolling updates, and failover requirements across multiple machines.
5. Understand the boundaries of bridge networks, local/named volumes, bind mounts, and port publishing within one Docker daemon.
6. Compare single-host Compose against Docker Swarm, Kubernetes, and managed container platforms on availability and workload distribution.
7. Practice scaling two replicas on one host, observing DNS, container IDs, and the impact of stopping one replica **without disrupting the Docker daemon**.
8. Design an HA checklist organized by failure domain, availability target, RTO/RPO, persistent data, health/readiness, and recovery procedures.

## 1. Core Scope: Compose Describes an Application, Not a Cluster Scheduler

Docker Compose reads one or more configuration files, builds a **project model** of services, networks, volumes, configs, and related resources, and drives **one selected Docker Engine endpoint** per active context.

```mermaid
flowchart TD
    C["Docker CLI + Docker Compose"] --> E["One selected Docker Engine endpoint"]
    E --> S1["API Container 1"]
    E --> S2["API Container 2"]
    E --> DB["Database Container"]
    E --> N["Daemon Docker networks"]
    E --> V["Daemon volumes / storage"]
```

In standard `docker compose up` deployments:

- Compose **does not organize multiple Docker Engines into a cluster**.
- Compose lacks a default scheduler picking host A/B/C for individual replicas.
- Compose does not migrate running containers from host A to host B when A fails.
- A user-defined **bridge network** is normally scoped to its single Docker Engine host.
- Named volumes using the `local` driver store data on that host/backend rather than syncing across machines.
- `docker compose up -d` does not automatically configure an HA load balancer with health-aware failover.

**Key point:** Compose can manage a **remote Docker Engine** over a Docker context/SSH or CLI config. That does not turn the scope into a cluster: commands still target that single selected endpoint/daemon rather than scheduling containers across a fleet of hosts.

### Verify the Real Endpoint Before Acting

```bash
docker context show
docker context ls
docker info --format 'daemon={{.Name}} operating_system={{.OperatingSystem}}'
docker compose ls
docker compose ps --all
```

These commands prevent touching the wrong daemon or project. With a remote context, bind mount paths, published ports, and disk usage apply to **the machine running the daemon**, not necessarily the laptop running the Docker CLI.

### One Word "Host" Covers Different Topologies

In Docker Desktop, the daemon usually runs inside a Linux VM/backend; from Compose's perspective, containers run on that endpoint. In CI, a runner may talk to another daemon. On native Linux Docker Engine, CLI and daemon often share the same host, though that is merely a common layout, not a requirement.

Before designing HA, map out every **failure domain**: process, container, daemon, VM/physical server, disk, switch, availability zone, and the exact user-facing endpoint.

## 2. Concepts: Availability, Resilience, and Failover Are Not Identical

**Availability** asks: at a given instant or over a measurement window, does the service meet its defined contract? Usually measured by request success ratio, uptime percentage, or specific SLOs.

**Resilience** asks: when a component fails, how much capacity remains, how does the system recover, and how long does recovery take?

**Failover** is the mechanism shifting traffic or active roles to a healthy standby/node when a component fails.

Examples:

- Docker restarting a container after process exit is **same-host process recovery**.
- A reverse proxy dropping an unhealthy backend and routing to healthy replicas is **traffic-tier failover**.
- A scheduler launching a replacement replica on host B when host A dies is **multi-host rescheduling**.
- A standby database replica promoting to primary after primary loss is **data-plane failover**, requiring consistency guarantees and split-brain protection—never something inferred from `docker compose up`.

A system can possess one of these mechanisms while lacking the others.

### Metrics to Define Before Designing

| Concept | Question to Answer | Design Example |
| --- | --- | --- |
| **SLO** | What counts as "success" (HTTP 2xx/3xx, latency, completed transactions)? | 99.9% of valid requests served within latency budget |
| **RTO** | Maximum tolerable recovery time after an outage? | Set from business needs, not guessed from replica count |
| **RPO** | Maximum tolerable data loss window before failure? | Requires replication/backups, not container restarts |
| **Failure domain** | What happens when losing a container, host, rack, or zone? | Two replicas on one host share host-loss risk |
| **Capacity headroom** | If one node fails, do surviving nodes have enough CPU/RAM/I/O? | Insufficient headroom causes cascading failover crashes |
| **Recovery owner** | Who detects, coordinates, and verifies recovery? | Docker restart policy, external scheduler, on-call, or runbook |

Never define an "HA" target purely by container count without stating which failure types must be survived and within what recovery bounds.

## 3. One, Two, or Three Containers on One Host Still Share One Point of Failure

Suppose all service containers run on a single Docker Engine:

```mermaid
flowchart TB
    U["Users"] --> H["Host A / Docker Engine"]
    H --> A1["API replica 1"]
    H --> A2["API replica 2"]
    H --> A3["API replica 3"]
    H --> L["Local volume / host filesystem"]
    P["Power / disk / NIC / daemon loss"] -. "Shared blast radius" .-> H
```

Three replicas can help in specific scenarios:

- One process crashes while the other replicas stay up.
- One replica is restarting or warming up while others keep serving.
- Spreading CPU/connection load when host capacity suffices and proper traffic distribution exists.
- Testing versions or controlled rollouts **on the same host** with proper traffic routing.

Yet all three share dependencies on:

- Server power and host OS / VM.
- The Docker daemon, host kernel, cgroups, and host network stack.
- Host NIC, bridge/firewall, and upstream network paths to users.
- The same underlying filesystem/disk or storage backend if configured locally.
- Total host CPU/RAM/I/O capacity across all replicas combined.

### Failure Type and Recovery Matrix

| Failure Type | Can Same-Host Replicas Help? | What Is Still Missing? |
| --- | --- | --- |
| API replica 1 process crashes | **Potentially**, if traffic routes to healthy replicas | Health-aware load balancing and restart policy |
| One container stopped accidentally | **Potentially**, if other replicas and routing exist | Detection and restoration of missing replica |
| Bad config affects all API replicas | Usually **no** | Release validation/rollback and blast-radius limits |
| Docker daemon disrupted | No guarantee | Scheduler to move containers to another host |
| Host loses power | **No** | Every replica on that host goes down |
| Disk holding local volume fails | **No** for data on that disk | Backups, replication, or fault-tolerant storage |
| Host NIC or switch fails | **No** when clients lose host reachability | Multiple hosts, routing/load balancer/failover |
| Entire zone/datacenter outage | **No** | Distribution across corresponding failure domains |
| Shared dependency (database) fails | Potentially **no** | Dependency HA and graceful degradation policies |

**Conclusion:** replica count provides zero host-level HA if the scheduler, ingress, state, and replicas all share one failure domain.

## 4. What Does Compose Do Well to Improve Single-Host Operations?

Compose remains very useful for small-scale production or development when requirements are scoped honestly.

| Compose / Engine Capability | Practical Value | Boundary |
| --- | --- | --- |
| Compose YAML for services, networks, volumes | Reproducible versioned stacks and reviewable diffs | Not a cluster state store |
| `docker compose up -d` | Creates/recreates/starts services per model | Does not distribute across multiple Docker hosts |
| `--scale SERVICE=N` | Runs multiple containers on that daemon | Does not remove single-host failure |
| `restart: unless-stopped` / `always` | Docker Engine restarts exited containers on **the same host** per policy | Does not reschedule to another host |
| `healthcheck` | Exposes `healthy`/`unhealthy` status | Standalone Docker does not auto-restart solely on `unhealthy` |
| `depends_on: condition: service_healthy` | Coordinates initial startup order | Does not continuously police dependency health |
| `docker compose up --wait` | Waits for running/healthy per declared healthchecks where supported | Not a gateway removing failing backends |
| Networks, service DNS | Intra-project/daemon communication | Bridge is not a multi-host overlay |
| Volumes / bind mounts | Data persistence across container recreations on that backend | Does not replicate databases across nodes |
| Profiles / override files / `config` | Environment parameterization and change review | Not an automated deployment controller |

A Compose stack can serve **modest availability goals** reliably when hosts, data, monitoring, backups, and recovery runbooks are well-managed. The mistake is **labeling those features "multi-host HA."**

### Compose Files Express Intent; the Engine Manages Containers

After `docker compose up -d` exits, the Compose CLI does not stay resident as an active control plane. Docker Engine manages the created containers via settings such as restart policies.

Thus writing `restart: always` in Compose does not mean a continuous service controller watches desired replica counts to recreate lost instances on another node. The two orchestration models work fundamentally differently.

## 5. `--scale`: Multiple Replicas on One Docker Engine

A service can scale container counts:

```bash
docker compose up -d --scale api=3 api
```

In typical local Compose, this creates/maintains `api` containers on **the selected daemon**. You may see:

```text
compose-project-api-1
compose-project-api-2
compose-project-api-3
```

These are illustrative names; prefixes and naming vary by Compose configuration. All three can attach to one user-defined bridge network, yet that remains a network **scoped to that single daemon host**.

### Three Containers Do Not Automatically Mean Balanced Serving Paths

For HTTP requests to distribute reliably, the system also needs:

1. A stable endpoint address for clients.
2. Discovery of healthy serving replicas.
3. A load balancer / reverse proxy or client-side balancing.
4. Readiness/health policies excluding unready replicas.
5. Connection draining, bounded retries, and stateless/shared sessions.

Docker DNS on a user-defined network can return service endpoints matching current topology. Yet **DNS records or multiple IPs alone do not guarantee fair, health-aware, zero-disruption load balancing**. Long-lived HTTP connections, DNS caching, timeouts, and client selection rules all alter actual behavior.

### Fixed Host Ports Block Scaling

Example:

```yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:18080:8080"
```

Scaling multiple replicas all claiming **the exact same host port 18080** triggers conflicts because multiple containers cannot bind one host IP:port normally.

Alternative designs:

- Omit host `ports` on individual API replicas; share a network with an ingress/reverse proxy and publish **only the proxy's ports**.
- Use distinct host ports or dynamic port allocation if per-replica access is truly required.
- Adopt an orchestrator with multi-host ingress/service routing when spanning machines.

**Never publish arbitrary extra host ports and call it HA.** Clients still need to know which endpoints are healthy and fail over when one breaks.

## 6. Restart Policies Help Process Recovery, Not Host Loss

In Compose:

```yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
```

`restart: unless-stopped` is a Docker Engine container policy, not cross-node rescheduling. When a process exits or the daemon/host reboots per policy rules, the Engine restarts the container on **the same host**, provided storage and host resources remain intact.

### What Restart Policies Do Not Provide

- Never spin up an equivalent container on another server when a host loses power.
- Never replace or repair corrupted databases/volumes.
- Never verify whether an app is ready to handle HTTP traffic.
- Never "fix" a running container reporting `unhealthy` while its main process stays alive.
- Never ensure a broken dependency recovers just because the API restarts.
- Never substitute for load balancers or traffic routing.

### `docker compose restart` Is a Different Concept

The command:

```bash
docker compose restart api
```

manually stops and starts the existing service container. It neither recreates containers with new images/env nor provides multi-host failover. `restart:` in YAML is a **restart policy**; `docker compose restart` is a **manual CLI action**. Never confuse the two.

### When Do Restarts Help?

| Incident | Can Same-Host Restart Help? | Condition |
| --- | --- | --- |
| Process crashes from transient bug | Potentially | Not crash-looping endlessly; logs/monitoring active |
| Transient memory spike after root cause fixed | Potentially | Host has headroom, not hitting OOM repeatedly |
| Planned host reboot | Potentially | Engine/containers configured to start cleanly |
| Database unreachable due to firewall | Usually no | Must fix networking/auth first |
| Wrong volume permissions | No | Must fix UID/GID/ACLs/LSM |
| Extended host power loss | No | Requires another host/node or DR plan |
| Complete host network outage | No | Requires alternate network path/location |

If services must survive **losing the host**, workloads must span an independent failure domain or rely on an orchestrator shifting both compute and data/routes.

## 7. Healthchecks Are Signals, Not Automatic HA

Compose example:

```yaml
services:
  api:
    image: example/api:1.0
    healthcheck:
      test: ["CMD", "/app", "healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 30s
```

This is an illustrative template: the real image must contain `/app healthcheck` returning proper exit codes.

Healthchecks distinguish `starting`, `healthy`, and `unhealthy`. Yet **standalone Docker Engine does not automatically restart a container solely because health status turns `unhealthy`**. Nor does Docker automatically close published ports when healthchecks fail.

### `depends_on` Only Assists During Startup

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
```

Compose waits for `db` to report `healthy` before starting `api` when `db` defines a healthcheck and the Compose version supports it.

Yet if the DB fails after startup finishes:

- `api` is not automatically moved to another host.
- Compose does not block incoming requests to the API.
- `depends_on` does not act as a continuous controller replacing replicas.
- The app still needs timeouts, bounded retries, reconnect logic, and graceful degradation.

### `up --wait` Is Also Not an Availability Controller

```bash
docker compose up -d --wait
```

Where supported, Compose waits until services report **running/healthy** per config. That is not equivalent to a continuous supervisor rerouting traffic after the CLI exits.

Real HA requires defining **who reads readiness signals**, **who drains failing endpoints from serving pools**, **who replaces lost replicas**, and **who alerts on incidents**.

## 8. Networking: A User-Defined Bridge Does Not Span Machines

On Docker Engine, a bridge created with:

```bash
docker network create app_front
```

exists solely on **that daemon host**. Running the same command on host B creates a separate `app_front` on B—it **is not automatically the same Layer 2/L3 network** as host A's.

```mermaid
flowchart LR
    subgraph "Host A"
      A1["API A"] --- BA["bridge: app_front"]
    end
    subgraph "Host B"
      B1["API B"] --- BB["bridge: app_front"]
    end
    BA -. "Does not auto-connect despite matching name" .- BB
```

Implications:

- Docker embedded DNS on user-defined bridges is normally scoped per network/daemon.
- Containers on host A cannot automatically resolve and reach containers on host B by Compose service name.
- `ports` publishes on **the host running that container**, not a cluster-wide virtual IP.
- Each host's gateway/NAT/firewall must be configured around real network topology for cross-host links.
- Attaching multiple networks on host A does not create a multi-host overlay.

### Docker Overlay Differs from Bridge

Docker Engine supports **overlay networks** for multi-host clusters when backed by supporting infrastructure, notably Docker Swarm. Overlays require cluster nodes, discovery/control planes, required network ports, routing, and policies.

**You cannot turn two Compose projects on two Docker Engines into a cluster simply by changing `driver: bridge` to `driver: overlay`** without standing up the underlying multi-host orchestration infrastructure.

### Remote Docker Context Only Switches Where Commands Execute

Illustrative example:

```bash
docker context ls
docker --context server-a compose ps
docker --context server-b compose ps
```

These inspect **two separate endpoints**. Selecting a context creates no shared desired state across servers A and B. Running separate Compose stacks per server requires an **external management layer** to coordinate deployments, routing, data consistency, and failover.

## 9. Data: Local Named Volumes Are Not Automatically HA

Availability grows far harder when applications hold state.

Example:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

With the standard `local` volume driver, `pgdata` stores PostgreSQL data on the storage backend **of the daemon host**. Recreating the container on **the same host** with **the same volume** reattaches the data. Yet running the same Compose file on host B creates a blank `pgdata` on B—**not A's database**.

### Three Commonly Confused "Data Persistence" Tiers

| Tier | What It Achieves | What Is Not Guaranteed |
| --- | --- | --- |
| Container `down`/`up`, named volume intact | Data outlives container lifecycle on that backend | Protection against volume deletion or host loss |
| Host reboot, volume storage intact | Data remounts if storage recovers cleanly | Another host taking over if the machine won't boot |
| Host or disk failure | Requires backups, replication, or fault-tolerant storage | Plain local volumes cannot self-heal |
| Primary DB fails while replica survives | Failover possible if DB replication is properly configured | `--scale db=2` creates zero DB replication |

**Warning:** never scale two independent PostgreSQL containers pointing at the same local volume data directory to "build HA." Concurrent uncoordinated writes to one database data directory cause corruption.

### Options When Stateful HA Is Required

- Use a managed database service providing replication, backups, and SLA-backed failover.
- Deploy a proper clustered database architecture: verified replication mode, quorum, failover, and fencing.
- Choose fault-tolerant storage backends while still addressing **application/database consistency**.
- Define RPO/RTO and **test restores from backups** instead of merely checking that backup files exist.
- For uploads/objects, use object storage or replicated storage rather than manually copying between local named volumes.

**Storage HA and application HA are coupled problems—neither substitutes for the other.**

## 10. What Capabilities Does Multi-Host Orchestration Add?

A multi-host HA system typically coordinates multiple capabilities:

| Capability | Why Needed? | Provided Automatically by Single-Host Compose? |
| --- | --- | --- |
| **Cluster membership** | Track live vs. failed nodes | **No** |
| **Scheduler / placement** | Place replicas across nodes per resources and constraints | **No** |
| **Desired-state reconciliation** | Recreate lost replicas on healthy nodes | **No at cluster level** |
| **Multi-node service discovery** | Clients locate endpoints across nodes | **No by default** |
| **Ingress / load balancing** | Route traffic only to healthy instances | **No HA gateway created automatically** |
| **Health / readiness gates** | Keep traffic off unready instances | Requires explicit gateway/orchestrator integration |
| **Rolling updates / rollbacks** | Update with bounded disruption and safe revert | Compose `up` is not a full distributed rollout controller |
| **Multi-node secrets and policy** | Distribute and revoke credentials safely | Needs platform or external secret management |
| **Shared / replicated storage** | Keep data available when a node drops | Local volumes do not replicate automatically |
| **Observability and alerting** | Detect outages, track SLOs, page on-call | Requires extra metrics/logs/alerting |
| **Control-plane HA** | Keep orchestration alive if one control node fails | Compose CLI has no clustered control plane |

Some applications tolerate brief outages and **manual recovery**, making single-host Compose a practical choice. However, if **automated host-failure survival** is required, scheduling/failover, ingress, and stateful strategies must be explicitly architected.

## 11. Safe Lab: Two Replicas in One Compose Project

This lab demonstrates what Compose does well: scaling a service to two containers on one daemon and reaching it from a client on the same network. You will then **stop one lab container**, observe the surviving replica, and restore the count with Compose.

This lab **never asks you to stop the Docker daemon, shut down VMs, cut host networking, or delete volumes**. We **do not simulate whole-host loss** because that is needlessly disruptive for proving an architectural boundary.

Requirements: Docker Engine or Docker Desktop supporting Linux containers; Docker Compose V2; permission to pull `python:3.12-alpine`; Bash/WSL shell for selecting a container ID below. The lab opens no host ports and creates no named volumes.

### 11.1. Create a Dedicated `compose.yaml`

In an empty directory, create:

```yaml
name: compose-ha-boundary-lab

services:
  api:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
      - --directory
      - /tmp
    expose:
      - "8000"
    restart: "no"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=1).read()"
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 10s

  probe:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
```

Explanation:

- `api` is a simple HTTP server listing `/tmp`; stores no business data.
- `api` **declares no `ports`**, avoiding host-port collisions across replicas; `expose` documents internal ports only and publishes nothing.
- `probe` provides a same-network service for launching one-off DNS/HTTP tests.
- `restart: "no"` keeps a stopped container stopped so its state is clearly visible in the lab; production services choose restart policies after evaluation.
- Healthcheck probes HTTP locally inside each container without providing multi-host rescheduling.

### 11.2. Confirm the Right Project and Docker Context

Before creating containers:

```bash
docker context show
docker compose config
docker compose config --services
docker compose ps --all
```

If `compose-ha-boundary-lab` already exists or holds containers from other work, **change top-level `name` and re-check**. Never delete/prune unfamiliar containers to free a name.

### 11.3. Scale the API Service to Two Replicas

```bash
docker compose up -d --scale api=2 api
docker compose ps --all
docker compose ps -q api
```

Expected: **two API service containers** with distinct container IDs, both under project `compose-ha-boundary-lab` on the active daemon/context.

Inspect networks:

```bash
docker compose ps
docker network ls
```

Compose creates a default project network whose actual name includes the project prefix; verify exact names before hardcoding anything.

Inspect exact network attachments:

```bash
# Substitute a real container ID from docker compose ps -q api.
docker inspect CONTAINER_ID \
  --format '{{json .NetworkSettings.Networks}}'
```

**No host-level HA exists here**: both containers sit on one Docker Engine endpoint.

### 11.4. Test DNS and HTTP from a One-Off Container

Compose lets `probe` join the project network without running permanently:

```bash
docker compose run --rm --no-deps probe python -c \
  'import socket; print(sorted({x[4][0] for x in socket.getaddrinfo("api", 8000, type=socket.SOCK_STREAM)}))'
```

On a working user-defined network with embedded DNS, `api` resolves to **multiple IP addresses** matching active endpoints. Exact counts/ordering are runtime details that shift across recreations and versions. **Do not infer that multi-IP DNS automatically provides health-aware load balancing.**

Test HTTP:

```bash
docker compose run --rm --no-deps probe python -c \
  'import urllib.request; print(urllib.request.urlopen("http://api:8000/", timeout=3).status)'
```

Expect HTTP status `200` when at least one endpoint serves and service name resolution/routing works.

If containers are still warming up and the first attempt fails, check:

```bash
docker compose ps --all
docker compose logs --tail 30 api
```

and retry once healthy; do not blame Compose networking prematurely on an initial TCP timeout.

### 11.5. Stop **One** Lab Replica Without Stopping the Docker Host

In Bash/WSL, after confirming exact project and container IDs:

```bash
ONE=$(docker compose ps -q api | head -n 1)

# Confirm ID is non-empty and belongs strictly to the lab before stopping.
printf 'Chosen API container: %s\n' "$ONE"

docker stop "$ONE"
docker compose ps --all
```

This **stops one lab service container**, leaving the Docker daemon and host untouched. With `restart: "no"`, Docker Engine leaves it stopped. The remaining replica can continue serving HTTP.

Test from a fresh one-off container:

```bash
docker compose run --rm --no-deps probe python -c \
  'import urllib.request; print(urllib.request.urlopen("http://api:8000/", timeout=3).status)'
```

You should see 200 from the surviving replica. If DNS/endpoints lag briefly, check active containers and retry. **This test passing does not prove host-failure failover**: both client and server still rely on the same single Docker daemon.

### 11.6. Restore Replica Count with Compose

```bash
docker compose up -d --scale api=2 api
docker compose ps --all
```

The operator manually runs this command to reconcile the project on **the same host**. Compose restarts or creates the missing container; do not mistake this for a distributed controller continuously monitoring hosts when no CLI is running.

A suitable restart policy can automatically recover process crashes on the same host; the lab chose `restart: "no"` to separate restart behavior from scaling.

### 11.7. Clean Up Only the Lab Project

```bash
docker compose down
```

This example uses no named volumes and deletes no shared Docker images. No `docker compose down -v`, `docker system prune`, or stopping the Docker service is needed.

**Lab takeaway:** Compose handles multi-replica creation, internal DNS, and reconciliation **when `up` is invoked**. It provides no cluster membership or automatic cross-host failover if the entire Docker host fails.

## 12. Why "Adding Replicas" Is Not Zero-Downtime Deployment

A team runs:

```bash
docker compose up -d --scale api=2 api
```

and assumes that updating images via:

```bash
docker compose up -d --build api
```

automatically swaps replicas one by one, keeps one ready to serve traffic, and rolls back on failure.

**That cannot be assumed.** Compose `up` creates/recreates containers when images or configs change, yet does not provide full distributed rolling-update controls such as:

- Multi-node `maxUnavailable`/`maxSurge` availability budgets.
- Automated rollout failure detection and full rollback.
- Load balancer endpoint draining before container termination.
- Anti-affinity placement across distinct failure domains.
- Desired-state maintenance across node failures.

### What Does a Reliable Deployment Workflow Require?

```text
Define release → validate Compose config
               → build/pull image by digest
               → prepare dependencies/migrations
               → start new instance
               → wait for real readiness
               → shift partial or full traffic
               → drain old instance
               → monitor SLOs / error rates
               → roll back if needed
```

Simple environments can automate parts of this with Compose, a reverse proxy, and scripts. When **automated, multi-host, verified zero-downtime** is required, adopt an orchestrator or deployment platform explicitly supporting those primitives.

### Healthchecks and DNS Do Not Replace a Gateway

`healthcheck` tracks container status; DNS resolves endpoints. Not every reverse proxy reads Docker health status automatically or excludes unhealthy containers from upstream pools. Verify the **actual gateway product, version, dynamic discovery, and policies** you deploy.

## 13. Comparing Compose, Swarm, Kubernetes, and Managed Platforms

| Option | Orchestration Scope | HA Capabilities | Operational Cost / Complexity |
| --- | --- | --- | --- |
| **Single-Engine Docker Compose** | Project services on one daemon | Same-host restarts, local scaling, health signals | Simple to run, yet bound to single-host failure domain |
| **Separate Compose per Engine** | Each invocation targets one endpoint; no shared cluster | Multi-instance possible **with external layers** | Must build external routing, synchronized deploys, state, failover |
| **Docker Swarm mode** | Cluster of manager/worker Docker nodes | Service desired state, scheduling, rescheduling, overlay/ingress per config | Requires manager quorum, security, storage, rolling updates, cluster ops |
| **Kubernetes** | Node cluster via control plane/scheduler/controllers | ReplicaSets/Deployments, readiness, Services, rescheduling, HA primitives | Higher complexity; must manage control plane, CNI, CSI, and policies |
| **Managed container platform** | Per provider capabilities and SLA | Scheduling, ingress, scaling, zone-level HA | Cost, platform limits, vendor semantics, shared responsibility |

This table compares **configurable capabilities**, not a claim that "turning on Swarm/Kubernetes makes every app HA." A single unreplicated database or single-point ingress remains a single point of failure even on a well-run cluster.

### What Does Docker Swarm Require?

Docker Swarm mode provides manager/worker clusters, desired-state services, scheduling, and overlay networks when configured. Exploratory commands (do not run in this lab):

```bash
docker node ls
docker service ls
docker service ps SERVICE
```

These require an active Swarm node and proper privileges; they do not turn a standalone Compose daemon into a cluster.

In Swarm, `docker stack deploy` is a different workflow from `docker compose up`. It interprets a **supported subset of Compose fields**, with no guarantee every Compose V2 key behaves identically. Verify key compatibility, image distribution, secrets, volumes, and networking before migrating.

### Kubernetes Does Not Consume Compose Files Verbatim for HA

Kubernetes defines separate objects: Deployment, Service, Ingress/Gateway, StatefulSet, ConfigMap/Secret, PersistentVolumeClaim, and probes. Translating Compose YAML to Kubernetes manifests or Helm charts is an **architectural design task**. Automated converters yield rough drafts, yet never solve storage replication, load balancing, policies, or availability targets automatically.

### When Is Single-Host Compose Still Reasonable?

- Development and integration testing environments.
- Internal tools, demos, labs, and workloads accepting downtime on host failure.
- Small services whose RTO permits **manual recovery** backed by clear backups.
- Components on one VM paired with an external managed database and a tested DR plan.

Not every app warrants a complex orchestrator; product requirements and business risk determine the right investment.

## 14. Multi-Host HA Architecture: Designing Both Traffic and Data Paths

A reference architecture with two hosts running stateless services, an ingress tier, and an independently HA data backend:

```mermaid
flowchart TB
    U["Clients / Users"] --> G["Load balancer / gateway with healthchecks"]
    G --> A["Host A: API replicas"]
    G --> B["Host B: API replicas"]
    A --> DB["Database cluster / managed HA DB"]
    B --> DB
    A --> OBJ["Object storage / suitable shared state"]
    B --> OBJ
    M["Scheduler / deployment controller"] -. "Placement / reconciliation" .-> A
    M -. "Placement / reconciliation" .-> B
```

This diagram is an **architectural target**, not something you automatically get by copying a Compose file onto hosts A and B.

Questions to answer:

1. **Is ingress HA?** A single load balancer VM is itself a single point of failure.
2. **Do replicas span distinct failure domains?** Two containers on the same hypervisor or shared SAN can fail together.
3. **Who detects that host A died?** Which heartbeat, cluster membership, or health monitor triggers action?
4. **Who launches replacement replicas and where?** Do remaining nodes have capacity, images, secrets, and networks?
5. **Which endpoint do clients use?** Are DNS, VIPs, gateways, retries, and timeouts configured properly?
6. **Where does session state live?** In-memory per-replica sessions drop during failover.
7. **Is the database truly HA?** How are replication, quorum, failover, fencing, and RPO guaranteed?
8. **Where are observability and runbooks?** Who confirms recovery and data consistency?
9. **Which zone-failure impact is acceptable?** One availability zone can hold many separate VMs.

**Note:** two hosts alone do not guarantee control-plane quorum or safe stateful failover. Node counts and quorum rules depend on the specific orchestrator/database—never pick node counts with one universal formula.

## 15. Stateless vs. Stateful High Availability

### Stateless Services

APIs that process requests while storing durable state externally scale and fail over much more cleanly. When one replica drops, a load balancer routes traffic to survivors provided:

- Surviving replicas pass readiness.
- They hold required permissions/secrets.
- External DBs/caches/state remain reachable.
- Retries avoid duplicate orders or transactions.
- In-flight requests have proper timeout/drain handling.

### Stateful Services

Databases, queues, local object stores, or durable-state services additionally require:

- Explicit consistency model (sync vs. async replication).
- Primary/leader promotion rules on failure.
- Quorum/fencing where needed to prevent **split-brain**.
- Tested snapshots/backups and verified restore workflows.
- Storage attachment safety if a partitioned node keeps writing.
- Measured RTO/RPO verified through failure drills.

### Anti-Pattern: Shared Volume Does Not Mean "Cluster"

```text
Host A: database process A ─┐
                            ├──> shared directory /data
Host B: database process B ─┘
```

If a database isn't designed for multi-node concurrent writes to one data directory, this causes corruption. Mounting a network filesystem on both A and B **never replaces** database replication and leader election.

**Rule:** any data that must survive node loss needs **clear ownership, replication/backups, and tested recovery procedures**. Compose supplies none of those storage guarantees automatically.

## 16. User Availability Also Depends on Gateways and the End-to-End Path

A `healthy` container does not prove users receive valid responses across:

```text
Client → DNS → CDN/LB → Firewall → Ingress → API → DB/Queue/Cache
```

Every API container can report `healthy` while an expired ingress TLS certificate, bad DNS record, or down database breaks every user call.

### Distinguishing Health Check Layers

| Layer | What It Tests | Used For |
| --- | --- | --- |
| Process | Is the process alive? | Detecting crashes |
| Liveness | Does the app respond minimally? | Restarting stuck processes where appropriate |
| Readiness | Can this instance accept new requests? | Adding/removing endpoints from serving pools |
| Dependency | Are DB, cache, and queues usable? | Determining business processing capability |
| External synthetic test | Simulated client hitting the real gateway | Measuring user-facing availability |
| Data consistency check | Is data intact after failover? | Verifying RPO/RTO and integrity |

Compose `healthcheck` provides only a container-level health signal. Unless a gateway/orchestrator consumes it for routing, **traffic still hits unready containers** on published ports.

### Testing Controlled Failure Scenarios

In an authorized staging environment, test failures by tier:

- One container exits—do remaining replicas keep serving?
- An API instance loses readiness—does the gateway drop it from the pool?
- A host loses network connectivity—does traffic route to another host?
- A volume/storage backend fails—how do data and backups restore?
- DNS/gateway/certificates rotate—do clients retry properly?

**Never pull power, kill production daemons, wipe real volumes, or break shared networks just to "prove HA."** Use isolated staging/VMs and bounded failure drills.

## 17. Multi-Host Without an Orchestrator: Clarifying the "Self-Managed" Burden

Some teams run Compose **independently on separate VMs** behind an external reverse proxy/load balancer. That can be a valid architecture for simple needs, provided you acknowledge what you manage yourselves:

```text
VM A: docker compose up -d     VM B: docker compose up -d
                 \                 /
                  external gateway
```

To operate reliably, your team must build and run:

1. Automation deploying **identical image digests/configs** across hosts.
2. Per-VM/daemon inventory and health monitoring.
3. Ingress routing, active healthchecks, and automatic endpoint removal.
4. Spare capacity across VMs if one dies.
5. Host-level restart policies and **full-host replacement/recovery**.
6. Secrets distribution, firewalls, and inter-host network routes.
7. Shared state, session, and database HA strategies.
8. Centralized log aggregation, alerting, and rollback automation.
9. Periodic staging failover drills.

This is **HA built out of external components around Compose**, not native multi-host scheduling inside Compose.

### Configuration Drift Risk

Two VMs with identical YAML files can still diverge on:

- Docker Compose / Engine versions.
- Shell variables, `.env`, or `--env-file`.
- Cached local image tags/digests.
- Bind mount source paths and permissions.
- Kernel, network drivers, and firewalls.
- Disk space, volume plugins, and DNS.
- Provisioned configs and secrets.

Merely copying `compose.yaml` never guarantees two hosts behave identically. Govern with IaC, CI/CD, immutable artifacts, and release metadata verification.

## 18. `deploy:` in Compose Does Not Turn One Daemon into a Multi-Node Scheduler

The Compose Specification includes a `deploy` section covering replicas, placement, updates/rollbacks, and resources. Illustrative intent:

```yaml
services:
  api:
    image: example/api:1.0
    deploy:
      replicas: 3
      placement:
        constraints:
          - node.role == worker
```

**Never assume `docker compose up` on standalone Docker Engine discovers three worker nodes just because `deploy.placement` appears in YAML.** Support and interpretation of `deploy` fields depend on backend and execution mode; local Compose handles a subset while others apply only in supporting orchestrators.

For true multi-host orchestration:

- Pick the platform (Swarm, Kubernetes, managed orchestrator, etc.).
- Translate configs into **workflows and APIs supported by that platform**.
- Verify placement, replica spread, rolling updates, storage, and ingress at runtime.
- Never assume YAML parser acceptance means a scheduler is active.

### `--scale` and `deploy.replicas` Do Not Prove Cross-Host Placement

`docker compose up --scale api=3` creates three containers on the selected daemon. Declaring replica counts creates no cross-host scheduler in standalone local Compose.

To verify where replicas actually run, inspect the platform's node/placement view rather than `docker compose ps` on a single host.

## 19. Multi-Host Security and Supply-Chain Design

Spanning multiple machines expands security boundaries:

- **Image distribution:** every node must pull exact trusted image digests; mutable tags cause mixed builds across hosts.
- **Credentials:** registry tokens, DB credentials, and secrets must follow least privilege per node with rotation/revocation.
- **Control plane:** Docker sockets/APIs hold root-equivalent host control; never expose unauthenticated TCP Docker APIs just for "remote Compose."
- **Network segmentation:** expose only ports required for ingress, inter-node overlays, and storage; enforce TLS/mTLS where appropriate.
- **Node trust:** compromising one node threatens workloads/data on it; apply runtime hardening, host patching, and auditing.
- **Backups:** container image copies do not replace data backups; protect encryption keys, access controls, and restore drills.
- **Policy consistency:** identical containers behave differently across mismatched firewalls, SELinux, AppArmor, or user namespaces.
- **Logging:** ship logs/metrics centrally with retention limits so node failures do not destroy forensic evidence on dead disks.
- **Least privilege:** never use `--privileged`, Docker socket mounts, or host networking everywhere just to simplify multi-host wiring.
- **Supply-chain provenance:** build via BuildKit/CI with SBOMs/provenance where appropriate, signing and verifying artifacts per policy.

HA only succeeds if failover never punches holes through security boundaries or data integrity.

## 20. Evaluation Checklist: Compose vs. Orchestrator

Use this checklist to guide architectural choices:

| Question | If Answer Is "Yes" | Architectural Implication |
| --- | --- | --- |
| Can the service tolerate downtime on host failure? | Yes | Single-host Compose with a recovery plan may fit |
| Must serving continue when **a host disappears**? | Yes | Needs instances on another host plus routing/failover |
| Is automated replacement required on node loss? | Yes | Needs a scheduler/controller or equivalent automation |
| Are zero-downtime rolling updates/rollbacks required? | Yes | Needs coordinated readiness, ingress, and rollout control |
| Is there a persistent database or queue? | Yes | Needs dedicated stateful HA strategy |
| Must capacity scale across multiple machines/zones? | Yes | Needs multi-node networking/discovery/placement |
| Are strict RTO/RPO committed in SLAs? | Yes | Must measure via drills and design DR/replication |
| Does the team have capacity to run a cluster? | (If No) | Consider managed platforms or simpler scope |
| Is budget approved for redundant standby capacity? | (If No) | Cannot guarantee cross-domain HA without spare capacity |
| Are monitoring and recovery runbooks in place? | (If No) | Build baseline ops before claiming HA |

### A Pragmatic Evolution Path

1. **Solid local Compose:** reproducible images, healthchecks, proper volumes, and structured logs.
2. **Well-managed single host:** restart policies, backups, disk alerts, hardening, and runbooks.
3. **Decouple state from host/container:** managed DBs or HA storage/backups as needed.
4. **Add ingress and multiple instances:** validate request routing, session strategy, and readiness.
5. **Distribute failure domains:** multiple nodes/zones, placement, networking, and HA ingress.
6. **Adopt orchestration/automation:** scheduling, desired state, rollouts, secrets, and metrics.
7. **Run controlled failure drills:** measure real RTO/RPO and eliminate hidden single points of failure.

You do not have to walk every step rigidly; match investments to SLOs, budgets, and team maturity.

## 21. Troubleshooting When "We Thought We Had HA" Yet Still Suffered Downtime

### Triage Diagram

```mermaid
flowchart TD
    A["Service downtime despite multiple replicas"] --> B{"Where are replicas running?"}
    B -->|"Same host"| C["Check host/daemon/network/storage shared failure"]
    B -->|"Multiple hosts"| D["Check gateway, node health, and routing"]
    C --> E{"Is the host alive?"}
    E -->|"No"| F["Single-host Compose lacks node failover"]
    E -->|"Yes"| G["Health, restart policy, capacity, published ports"]
    D --> H{"Are backends healthy/ready?"}
    H -->|"No"| I["Scheduler/rescheduling and dependency/state"]
    H -->|"Yes"| J["Ingress/DNS/TLS/connection draining"]
    G --> K["Measure recovery time and fix policy"]
    I --> K
    J --> K
```

### Symptoms and Next Steps

| Symptom | Likely Cause | Next Step |
| --- | --- | --- |
| `--scale api=3` yet host loss kills entire app | All three replicas on one daemon | Multi-host placement and external ingress |
| Unhealthy container keeps receiving HTTP | Docker health doesn't close published ports | Gateway/readiness policy; test client path |
| Replica exited with no replacement | Unsuitable restart policy or no controller | `docker inspect .HostConfig.RestartPolicy`, logs, deploy policy |
| Host reboots yet service stays down | Engine startup, policy, deps, volumes, host service | Check Engine boot startup, container state, dependencies |
| Compose A/B on two hosts can't resolve each other by service name | Bridge/DNS scoped per daemon | External discovery, overlay, or platform ingress |
| Scaling to 2 fails with port already allocated | Replicas bind same fixed host port | Move host port to proxy or use dynamic ports |
| Scaling DB to 2 leaves divergent data | Two isolated local volumes or no replication | Proper DB HA; never bind one data dir across writers |
| Container shifts hosts and loses uploads | Files lived in old host's local volume/bind mount | Object/shared/replicated storage and restores |
| `up --wait` passed yet clients hit 503 | Probe missed real gateway/path/dependencies | End-to-end smoke tests and readiness policy |
| `deploy.placement` in YAML yet all replicas on one node | No cluster scheduler backing the invocation | Verify deployment tool and platform support |
| Load balancer sends traffic to dead node | Healthchecks/endpoint removal misconfigured | Active probes, timeouts, draining, DNS/routing |
| Two nodes share tag yet behave differently | Mutable tag, env, image digest/config drift | Check exact digests and resolved config |
| DB failover caused duplicate writes | Non-idempotent retries or split-brain | Idempotency keys, fencing, transaction design |
| Monitoring says Up while users fail | Process liveness only, no synthetic tests | Measure client → gateway → app SLOs |
| One zone outage drops the whole cluster | All nodes/storage/control plane in one zone | Spread failure domains per SLO |
| Post-failover cluster runs out of RAM/CPU | Zero headroom left for node loss | Capacity planning and load testing degraded state |

### Observation Commands on the Target Daemon

```bash
docker context show
docker info --format '{{.Name}}'
docker compose ls
docker compose ps --all
docker compose config
docker compose logs --tail 100 api
docker compose images
```

To inspect a specific container:

```bash
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} status={{.State.Status}} image={{.Image}} restart={{json .HostConfig.RestartPolicy}}'

docker inspect CONTAINER_ID \
  --format '{{json .NetworkSettings.Networks}}'
```

**Never substitute a service name for `CONTAINER_ID` without checking replica counts.** A service can have multiple containers, and `docker inspect` targets specific container IDs/names.

These commands can display sensitive metadata about images, networks, volumes, or config credentials; restrict sharing logs/configs under security policies.

## 22. Common Misconceptions

| Claim | True or False? | Explanation |
| --- | --- | --- |
| "Running `docker compose up --scale api=3` gives host-level HA." | **False** | Replicas still share one host/failure domain |
| "Compose auto-picks another host if current host runs out of RAM." | **False** | No built-in cluster scheduler exists |
| "Contexts `server-a` and `server-b` with the same project name form a cluster." | **False** | Contexts target separate management endpoints |
| "Same-named Docker bridges on two machines are one network." | **False** | Bridges do not span multiple daemons automatically |
| "Same-named local volumes on two hosts share data." | **False** | Local volumes are isolated without storage replication |
| "`restart: always` revives a container on another node." | **False** | Engine restart policies operate solely on the current host |
| "Unhealthy Docker healthcheck closes published ports." | **False** | Requires a gateway/orchestrator enforcing readiness |
| "`depends_on` keeps dependencies healthy for life." | **False** | Primarily governs startup conditions |
| "`up --wait` equals an HA load balancer." | **False** | Waits only during deployment invocation |
| "`expose: 8000` publishes port on the host." | **False** | Only documents container port; publishes nothing |
| "Multi-A-record DNS guarantees fair, healthy HTTP load balancing." | **False** | Requires discovery, health, and connection/timeout policies |
| "Scaling two PostgreSQL containers on one local volume gives DB HA." | **False and dangerous** | Risks corruption without replication/leader control |
| "Using Kubernetes makes every app automatically HA." | **False** | App, data, ingress, and zone design are still required |
| "`docker stack deploy` and `docker compose up` support identical keys." | **False** | Differ in workflow, backend, and compatibility |
| "Multi-host HA needs no spare headroom." | **False** | Surviving nodes must absorb failed nodes' load |
| "Backups and replicas are interchangeable." | **False** | Replicas serve continuity; backups serve RPO recovery |
| "Zero downtime when stopping one container proves host failover works." | **False** | Proves only a narrow container-level fault |
| "Single-host Compose is useless in production." | **False** | Viable when risk/RTO allow and ops hygiene is strong |

## 23. Exercises and Self-Check Questions

**Exercise 1 – Three replicas, one host.** An API is scaled to three containers with `docker compose up -d --scale api=3`, all on VM A. When VM A loses power, can the service keep answering requests? Which components must change to survive host-level failure?

**Exercise 2 – Health.** An API container becomes `unhealthy`, yet its process keeps running and its port stays published. Why doesn't Compose automatically pull the port? How should a gateway be configured?

**Exercise 3 – Two-host bridges.** Hosts A and B both define a network `back_net` and a service `api`. Why can't containers resolve each other across hosts via service DNS? What solutions connect them?

**Exercise 4 – Restarts.** How does `restart: unless-stopped` help when an API process crashes? What happens if the host disk dies and won't boot? Contrast local recovery with cross-host failover.

**Exercise 5 – Data.** PostgreSQL uses local named volume `dbdata` on host A. You copy the same Compose file to host B. Does host B automatically hold host A's DB data? What is required if near-zero RPO is mandatory?

**Exercise 6 – Port scaling.** A service declares `ports: ["18080:8080"]`. Why does scaling to two replicas on one host fail? Propose an appropriate proxy/ingress design.

**Exercise 7 – Deploy fields.** A Compose file contains `deploy.replicas: 3` and `deploy.placement.constraints`. Why doesn't that prove workloads run across three nodes? Where do you verify?

**Exercise 8 – App vs. DB failover.** APIs run on two hosts while both connect to one unreplicated PostgreSQL instance. What remains the single point of failure? Why isn't API HA equal to service HA?

**Exercise 9 – RTO/RPO.** A service allows at most 5 minutes of downtime and 1 minute of data loss. Beyond `docker compose ps`, what processes must you measure and test?

**Exercise 10 – Compose across VMs.** A team runs `docker --context a compose up -d` and `docker --context b compose up -d`. Why must they still manage release consistency, ingress, secrets, monitoring, and storage externally?

**Exercise 11 – Rollouts.** A team updates images via `docker compose up -d --build` with two replicas on one host. Is zero downtime guaranteed? List at least four factors to verify.

**Exercise 12 – Lab.** In the lab, stopping one API replica still allowed `probe` to get HTTP 200. What was proven, and what was **not** proven about HA?

**Exercise 13 – Choosing a platform.** An internal tool tolerates hours of downtime on host failure with daily backups. A payment service must survive losing an availability zone. Does single-host Compose fit both? Why?

**Exercise 14 – Security.** An organization opens unauthenticated Docker TCP sockets on every host so automation can reschedule containers. What risks arise, and what safer controls exist?

### Suggested Answers

1. No. Losing VM A loses all three. Requires replicas on other hosts, health-aware gateway/routing, scheduler or failover automation, external state/backups, and spare capacity.
2. Docker health status does not close published ports. Gateways/orchestrators must read readiness/active checks and remove failing backends from pools.
3. Bridge/DNS are daemon-local. Use overlay/multi-host platforms or explicit external service discovery and routing/ingress.
4. Restart policies can revive processes/containers on the same host per conditions, never shifting them to host B; dead hosts require other nodes or DR plans.
5. No. Identically named volumes on B never auto-receive A's data. Needs technology-appropriate DB replication/HA, tested failover within RPO, and independent backups.
6. Two containers contend on the same host IP:port. Put a reverse proxy publishing one port in front of replicas or use platform ingress.
7. Local Compose lacks cluster placement. Inspect the actual orchestrator backend, node placements, runtime replicas, and `deploy` field support.
8. The standalone PostgreSQL instance is the shared point of failure. Design dedicated DB HA, storage, backups, and recovery.
9. Measure fault detection, promotion/route switchover, actual recovery duration, recent commit durability, restore/replication lag, and data integrity.
10. Each context targets an independent daemon; they do not form a cluster. Orchestration, routing, storage, security, and observability layers outside Compose are required.
11. Not guaranteed. Must check readiness, gateway endpoint removal, connection draining, rollout concurrency, replica headroom, and rollback/testing.
12. Proved one replica serves when another stops on the same daemon; did not prove host/network/storage failover or DB/ingress HA.
13. Fits the tool accepting manual recovery; unsuitable for zone-fault tolerance without multi-zone design and orchestration.
14. Docker socket/API carries root-equivalent privileges; enforce TLS/SSH/identity auth, network/RBAC restrictions, auditing, and properly secured orchestrators.

## References

- [Docker Docs – Compose overview](https://docs.docker.com/compose/): purpose and scope of Docker Compose.
- [Docker Docs – Compose in production](https://docs.docker.com/compose/how-tos/production/): Compose operations, configs, and deployment considerations.
- [Docker CLI – docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): create/recreate/scale/wait and related flags.
- [Docker Docs – Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): Docker Engine restart policies.
- [Docker Docs – Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): scope of user-defined bridges.
- [Docker Docs – Overlay network driver](https://docs.docker.com/engine/network/drivers/overlay/): multi-host networking when backed by cluster infrastructure.
- [Docker Docs – Swarm mode services](https://docs.docker.com/engine/swarm/how-swarm-mode-works/services/): service desired state and scheduling.
- [Docker Docs – Deploy a stack to a Swarm](https://docs.docker.com/engine/swarm/stack-deploy/): stack deploy workflow and compatibility notes.
- [Docker Compose Specification – Deploy](https://docs.docker.com/reference/compose-file/deploy/): `deploy` and implementation-dependent support.

## Conclusion

**Docker Compose excels at defining and operating multi-container apps on a single Docker Engine, yet it is not a multi-host cluster orchestrator.** `--scale` runs multiple replicas on the same host; `restart` policies recover exited processes locally; `healthcheck` and `up --wait` expose health signals and startup waits. **None of those automatically survive whole-host outages, replicate local volumes, or schedule containers across nodes.**

Meaningful HA starts by defining SLO/RTO/RPO and failure domains, then designing **multi-domain compute, ingress/load balancing, readiness gates, desired-state reconciliation, data replication/backups, spare capacity, and tested recovery drills**. Docker Swarm, Kubernetes, or managed platforms supply pieces of that foundation, yet applications and data still require intentional architecture.

For simpler needs, single-host Compose paired with backups, monitoring, and solid runbooks is economical and maintainable. Whenever surviving **host or zone loss** is mandatory, build multi-domain redundancy and test real failover instead of merely counting running containers.
