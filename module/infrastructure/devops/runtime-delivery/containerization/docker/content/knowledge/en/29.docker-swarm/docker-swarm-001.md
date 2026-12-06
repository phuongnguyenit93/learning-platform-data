# Swarm Mode and the Boundary with Running Containers on a Single Machine

When you run `docker run -d nginx` on a Docker Engine, you ask **one machine** to create **one container**. If that container exits, you can configure a restart policy for the daemon to restart it; if the entire machine fails, the Docker Engine on that machine cannot automatically move the workload to another machine. When you deploy `docker service create --replicas 3 ...` in **Docker Swarm mode**, you instead describe a **service with a desired state** consisting of three running instances, and one or more **managers** decide how to place **tasks** on available **nodes** and create replacement tasks when deviations are detected.

Both operations use images and Linux containers, but they differ in **managed object**, **machine scope**, **orchestration plane**, **recovery model**, and **network path**. A **single-node** Swarm can still teach the scheduler, services, and tasks, yet **it does not turn one host into a high-availability system**. Conversely, a group of machines merely running `docker run` individually **does not automatically become a Swarm**.

This lesson belongs to the **Docker Swarm** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module — covering Docker Engine, images, containers, networking, volumes, Dockerfile/BuildKit/Compose, resource controls, and deployment security. The direct topic is **Swarm mode and the boundary with running containers on a single machine**, so the focus is on foundational mental models and practical comparison rather than serving as a complete production cluster administration guide.

**After this lesson, you will be able to:**

- Explain `node`, `manager`, `worker`, `service`, `task`, `replica`, and `desired state`, and distinguish them from regular containers.
- Compare `docker run`, `docker compose up`, `docker service create`, and `docker stack deploy` by scope and management responsibility.
- Explain how Swarm managers use Raft/quorum to manage cluster state and how the scheduler uses resources/constraints to select nodes.
- Distinguish replicated/global services, task replacement, service updates/rollback, and resilience by node count.
- Correctly state the limits of multi-host overlays, the ingress routing mesh, DNS service discovery, secrets, volumes, and external load balancers.
- Practice on a **dedicated Docker Engine VM** when permitted, without confusing single-node Swarm with HA, and verify using `docker node/service/task` rather than only `docker ps`.

> **Safety note:** `docker swarm init`, `docker swarm leave`, join tokens, node drain, and service deployment **modify real Docker Engine/cluster state**. Do not run Swarm-mutating commands on production, shared runners, or machines whose owner is unknown. Labs that create/tear down a Swarm are strictly for **dedicated VMs with no critical workloads and proper administrative permissions**; learners can still complete the conceptual sections and read-only commands without creating a cluster.

## 1. What is Swarm mode?

**Docker Swarm mode** is a cluster orchestration capability **built into Docker Engine** that groups **one or more Docker daemons** into a Swarm and manages **services** via a desired state. Docker provides a CLI/API for cluster membership, scheduling, service replication, rolling updates, overlay networking, service discovery, and secure communication between nodes.

In current Docker Docs, Swarm mode is described as a feature for **production runtimes that intentionally use Swarm**. If you only want to run a multi-container application for development or deploy on **a single host** without needing Swarm, Docker recommends **Docker Compose**. Swarm mode is distinct from the legacy **Classic Swarm**, which is no longer actively developed.

### 1.1. Key terminology

| Term | Meaning | Example |
| --- | --- | --- |
| **Docker Engine** | Daemon/CLI/API managing containers, images, networks, and volumes on one machine | A `dockerd` running on a Linux VM |
| **Node** | Physical machine or VM running Docker Engine and participating in the Swarm | `manager1`, `worker2` |
| **Swarm** | Cluster of one or more nodes coordinated by managers | 3 managers + 4 workers |
| **Manager** | Node that manages cluster state, accepts service commands, and schedules tasks | `docker service create` on a manager |
| **Worker** | Node that receives and executes tasks assigned by managers | Worker hosting service containers |
| **Service** | Declaration of the desired workload: image, command, replicas, network, limits, update policy, etc. | `web` requires 3 running instances |
| **Task** | Scheduling unit of a service, assigned to a node and running a container | `web.1` on `worker2` |
| **Replica** | An instance slot in a replicated service | `web` with `replicas=3` |
| **Desired state** | State requested by the operator | “Always need 3 `RUNNING` tasks” |
| **Actual state** | State observed by the scheduler/workers | Only 2 tasks are currently running |
| **Reconciliation** | Manager attempts to drive actual state toward desired state by creating/replacing tasks | Creating a new task when an old task fails |
| **Stack** | Group of services/networks/volumes/configs/secrets deployed via `docker stack` | Stack `shop` containing API and cache |

**A task is not a “movable” container.** Once a task is assigned to a node, it runs on that node or terminates/fails; if replacement is needed, Swarm **creates a new task** that may run on another node. The old task's container **is not live-migrated** with its memory/process state to the new node.

### 1.2. Two-tier architecture

```mermaid
flowchart TB
    OP["Operator / CI<br/>docker service / docker stack"] --> M1
    subgraph SWARM["Docker Swarm cluster"]
      subgraph CONTROL["Manager nodes — control plane"]
        M1["Manager 1 / Leader"]
        M2["Manager 2 / Reachable"]
        M3["Manager 3 / Reachable"]
        M1 <-->|Raft| M2
        M2 <-->|Raft| M3
        M1 <-->|Raft| M3
      end
      M1 --> W1["Worker 1<br/>task web.1"]
      M1 --> W2["Worker 2<br/>task web.2"]
      M1 --> W3["Worker 3<br/>task web.3"]
    end
    CLIENT["External client"] --> LB["Ingress / load balancer"]
    LB --> W1
    LB --> W2
    LB --> W3
```

The diagram shows **3 managers/3 workers** for illustration; actual node counts, responsibilities, and network paths may differ. **By default, a manager can also execute tasks like a worker** if its availability is `Active`; a manager is not necessarily a management-only machine. In large clusters, you can `Drain` managers to prevent workloads from exhausting resources and impacting Raft, provided other workers have enough capacity to run the tasks.

## 2. The boundary with `docker run` on a single host

Single Docker Engine example:

```bash
docker run -d --name web1 \
  --restart unless-stopped \
  nginx:stable-alpine
```

This command creates **one specific container** on the current daemon. If you want three containers, you must create containers three times or use Compose service scaling on the host; a standalone Docker Engine does not turn them into a multi-host cluster.

Example in a Swarm already initialized on a manager:

```bash
docker service create \
  --name web \
  --replicas 3 \
  nginx:stable-alpine
```

This command creates a **service spec** in the cluster. The manager schedules tasks that run containers across available nodes. Swarm tries to maintain three running tasks, but **does not guarantee all three will run successfully** if the image cannot be pulled, placement constraints are unsatisfied, or resources are insufficient.

**The two examples above are illustrative syntax and should not be run verbatim on a Docker host with identically named containers/services.** `nginx:stable-alpine` is a mutable tag for demonstration; for release environments, choose images from trusted sources, pin digests, and control updates.

### 2.1. Core comparison table

| Perspective | `docker run` | `docker compose up` | Swarm `docker service` / `docker stack` |
| --- | --- | --- | --- |
| Scope | Container on one Docker Engine | Multi-container project on the selected Engine | Services/tasks across one or more Engines in a Swarm |
| Unit of declaration | Container | Compose service/project | Swarm service + task template |
| Who chooses the node? | User selects daemon/context | Docker Engine connected to Compose | Swarm manager scheduler |
| Replicas | Create multiple containers manually | `--scale` on the host; depends on Compose config | Replicated/global service desired state |
| When a container dies | Restart policy or external tooling | Engine restart policy/Compose management | Orchestrator creates a replacement task per service policy |
| When the entire host is lost | No other host in scope | Does not automatically orchestrate onto another host | Can schedule tasks on other nodes **if the cluster still has quorum/resources** |
| Internal networking | Local bridge/user-defined networks | Compose project networks | Multi-host overlay, service discovery, routing mesh |
| Application access | Host port mapping | Host `ports` | Ingress routing mesh or per-service `mode=host` |
| Changing image/config | Recreate/update container | `compose up`/recreate | Service rolling update/rollback |
| Data | Host volumes/bind mounts | Project/host volumes | Volumes require multi-node architecture; **data is not automatically replicated** |
| Cluster state | No Raft/quorum | No Raft/quorum | Manager Raft state and quorum |
| Goal | Run/test a single container | Single-host dev and deployment | Intentional workload orchestration in a cluster |

**Do not equate Docker Compose with Docker Swarm.** Compose may declare `deploy:`, yet `docker compose up` remains a Compose workflow on the selected Engine. `docker stack deploy` uses the Swarm orchestrator and **does not support every feature of the modern Compose Specification**; the stack section compares them separately.

### 2.2. A Swarm-enabled Docker Engine can still run standalone containers

`docker swarm init` joins the Engine to a Swarm, but does not force **every subsequent container** to become a Swarm task. On the same node:

```bash
# Standalone container, not a service task:
docker run --rm alpine:3.23 echo standalone

# Available only on a manager of an active Swarm:
docker service ls
```

Therefore, seeing `Swarm: active` in `docker info` **does not mean a container created by `docker run` is managed by Swarm's scheduler, replicas, or rolling updates**.

### 2.3. When is Swarm not needed?

If you have a single VM running an API + database + Redis for a small environment, Compose can suffice to describe configuration/volumes/networks, provided the risk of **single-host failure** is acceptable and backups/monitoring are in place. If you need to run replicas **across multiple hosts**, perform distributed updates, or manage placement, Swarm is a suitable option when approved by your organization and operated properly. If your deployment environment already uses Kubernetes, there is no need to add Swarm just to “have an orchestrator”; choose the system aligned with your existing platform.

## 3. Manager and worker: distinct roles

### 3.1. What does a manager do?

Manager nodes are responsible for:

1. **Cluster membership:** tracking which nodes have joined, their status, and their roles.
2. **Raft consensus:** maintaining consistent cluster state across managers.
3. **Scheduler:** deciding where to place tasks on nodes satisfying constraints/resources.
4. **Reconciliation:** creating/replacing tasks to converge toward services' desired state.
5. **Swarm management API:** accepting `docker node`, `docker service`, and `docker stack` commands.

Cluster management commands must be executed through a **manager node** or a Docker context pointing to a manager; workers do not handle those Swarm administrative operations.

### 3.2. What does a worker do?

Worker nodes receive task assignments and run container tasks. Workers do not participate in Raft cluster state and do not independently decide desired service placement. A worker still runs Docker Engine and can run standalone containers **locally on that node** if the operator has permission, but those containers do not thereby become Swarm services.

### 3.3. A manager can also act as a worker

When creating a single-node Swarm, that node is a **manager** and defaults to `Active` availability, so the scheduler can place service tasks on it. In a production cluster, running heavy workloads on managers can starve CPU/RAM/IO, slowing down Raft or causing quorum loss. Docker supports `node availability=Drain` so new tasks are not placed on the node and existing tasks are migrated to eligible nodes.

**Single-node trap:** if you only have one manager and set it to `Drain`, a replicated service will have nowhere to run. Do not practice `docker node update --availability drain` in a single-node lab unless your specific goal is to observe `Pending` state and you have prepared recovery steps.

## 4. Raft quorum: the boundary of orchestration availability

Managers use **Raft consensus** to agree on cluster state. To commit writes and preserve administrative decisions when managers fail, a majority of manager nodes must remain able to communicate, called **quorum**.

\[
\operatorname{quorum}(N)=\left\lfloor \frac{N}{2}\right\rfloor+1
\]

| Number of manager nodes (N) | Quorum required | Max managers that can be lost while keeping quorum |
| --- | --- | --- |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Docker recommends an **odd number of managers** for fault-tolerance efficiency; for example, 3 managers is usually better than 2 or 4 when targeting tolerance for one manager failure. Do not increase managers indefinitely because consensus adds network/quorum overhead; Docker documentation recommends a maximum of around **7 managers**.

### 4.1. When quorum is lost

- **Already running tasks** on workers may continue serving if their processes, network, and dependencies remain intact.
- Swarm **cannot perform normal administration and scheduling**: adding nodes, scaling, updating, or replacing/scheduling tasks while quorum is lost.
- You cannot conclude the cluster is **highly available** just because existing containers are still running.
- Only after quorum is restored can the scheduler resume reconciliation as conditions permit.

A **single-manager Swarm** has a quorum of 1/1 while that manager is alive. If that node is lost, **there is no other manager to take over**; all workloads may also be lost if the host itself is lost. A single-node Swarm is an environment for learning the API/control plane, **not a host-fault-tolerant architecture**.

### 4.2. Distinguishing a manager failure from a worker failure

Suppose you have **3 managers + 3 workers**, and a web service wants 3 replicas:

- **One worker is lost**, manager quorum remains: the scheduler can create a replacement task on other workers with sufficient resources/constraints. If data was stored on the old node's local disk, the replacement **does not automatically inherit the old data**.
- **One manager is lost**, leaving 2/3 quorum: the remaining managers can elect a new leader and continue orchestrating; existing tasks may keep serving during this process.
- **Two managers are lost**, leaving 1/3: quorum is lost; existing tasks may still run, but full self-healing/scheduling is unavailable until quorum is restored.
- **The entire host running the database is lost** while data lives only in a local volume: even with manager quorum intact, a replacement container on another node will not automatically restore the database.

### 4.3. Quorum is not the same as service replica count

**3 manager nodes** is the number of Raft members; **3 web replicas** is the desired task count. These are **two independent counts**. A 3-manager cluster can run 1, 10, or 100 replicas (depending on resources); conversely, a single-node cluster can run 3 replicas **on the same host** with zero HA if the host fails.

## 5. Service, task, and container: a chain not to be confused

Suppose a manager receives:

```bash
# Example only; do not run on a production manager:
docker service create --name demo --replicas 3 nginx:stable-alpine
```

Swarm stores a **service spec** with desired replicas equal to 3. The manager scheduler creates tasks such as `demo.1`, `demo.2`, and `demo.3`, picks nodes, and each task runs one **container** when conditions are met.

```mermaid
flowchart TD
    S["Service: demo<br/>desired replicas=3"] --> T1["Task demo.1<br/>node A"]
    S --> T2["Task demo.2<br/>node B"]
    S --> T3["Task demo.3<br/>node C"]
    T1 --> C1["Container ID 1"]
    T2 --> C2["Container ID 2"]
    T3 --> C3["Container ID 3"]
    C2 --> X["Container/task fails"]
    X --> T2B["Manager creates replacement task<br/>with new task ID"]
    T2B --> C2B["New container ID<br/>possibly on another node"]
```

### 5.1. A task is a scheduling unit with a one-way lifecycle

According to Docker Docs, tasks have states such as `NEW`, `PENDING`, `ASSIGNED`, `PREPARING`, `STARTING`, `RUNNING`, `COMPLETE`, `FAILED`, `SHUTDOWN`, or `REJECTED`. A task is never “transitioned back from FAILED to RUNNING” to reuse the same instance; the orchestrator can create a **new task** per the service policy.

Inspection commands on a manager:

```bash
docker service ls
docker service ps demo
docker service ps --no-trunc demo
docker service inspect --pretty demo
```

`docker service ls` shows services and running/desired replica counts, while `docker service ps` shows **task** history, target nodes, desired/current states, and errors. `docker ps` on **one node** only shows containers currently on that node, not all containers/tasks across the cluster.

### 5.2. Reconciliation does not mean restarting the same old container

If a task dies, the manager can create another task according to the service's desired state and restart policy; this **differs** from `docker restart <container>` on a host. You should not manually modify or remove task containers with `docker rm -f` to “manage the service”; the scheduler may recreate tasks, and manual changes are not captured in the service spec.

**Proper practice:** change the **service desired state** via `docker service update`/`scale`, or define a stack and run `docker stack deploy`, then observe the effect on tasks.

### 5.3. When desired state and actual state differ

| Desired | Actual | Interpretation |
| --- | --- | --- |
| 3 replicas | 3 running | Desired running count reached; **does not prove the app is healthy** |
| 3 replicas | 2 running, 1 pending | Insufficient resources, unmet constraint, image/network issue, or no suitable node |
| 3 replicas | 0 running | Service could not deploy yet or cluster/app failure |
| 1 replica | 1 running on one node | No instance redundancy if that node fails |
| 3 replicas | 3 running on the same node | Process redundancy exists, **no host redundancy** |

**Do not equate `3/3` automatically with meeting your SLA:** requests, latency, data consistency, and downstream services can still fail. Service-level health checks and external monitoring are complementary.

## 6. Replicated and global services

Swarm has two common deployment modes:

| Mode | Desired state definition | Example | Key point to remember |
| --- | --- | --- | --- |
| **Replicated** | Fixed number of tasks requested by the operator | 3 web replicas | Scheduler selects suitable nodes; does not require 3 distinct nodes |
| **Global** | One task on **every node matching** constraints/availability | Monitoring/host log agent | Task count changes with the number of eligible nodes |

### 6.1. Replicated service

```bash
# Run only on a lab Swarm, not on a production manager:
docker service create \
  --name demo-api \
  --replicas 3 \
  nginx:stable-alpine
```

`--replicas 3` does not mean CPU-based autoscaling. If traffic rises while desired state remains 3, Swarm does not automatically scale to 4 just because CPU is high; an operator or automation must update the service.

### 6.2. Global service

```bash
# Illustrative pattern; do not run on a cluster with real workloads:
docker service create \
  --name demo-agent \
  --mode global \
  alpine:3.23 sh -c 'while :; do sleep 3600; done'
```

If the Swarm has three eligible `Active` nodes, a global service can have three tasks, one per node. If a manager is set to `Drain`, it does not receive a task. When a new node joins, the scheduler places a new task on it when permissions and resources allow.

**Do not expect a global service to have three replicas on a single-node Swarm.** It only has one eligible node, so it typically has one task.

### 6.3. Scheduling with constraints and resources

Example:

```bash
# Example only: requires a node with a pre-assigned label.
docker service create \
  --name reports \
  --constraint 'node.labels.role==reports' \
  --limit-memory 256m \
  --reserve-memory 128m \
  nginx:stable-alpine
```

A `constraint` is a **mandatory condition**; if no node has the label `role=reports`, the task can remain `Pending`. A `reservation` helps the scheduler account for resources during placement, while `limit` bounds runtime usage per system capabilities. Labels represent metadata set by a node administrator and **do not by themselves prove a node actually meets a security or geographic requirement**.

A **placement preference** such as `spread=node.labels.zone` helps distribute tasks relatively across labels, but does not guarantee every replica survives every failure mode. For critical services, verify **actual task placement** and fault domains.

## 7. Nodes: status and availability

`docker node ls` on a manager displays node states and manager status. Distinguish:

| Field | Example | Meaning |
| --- | --- | --- |
| `STATUS` | `Ready` / `Down` | Node health as observed by the Swarm |
| `AVAILABILITY` | `Active` | Scheduler may place new tasks |
| `AVAILABILITY` | `Pause` | Does not accept new tasks; running tasks may continue |
| `AVAILABILITY` | `Drain` | Prevents new tasks; Swarm stops/reschedules existing tasks as possible |
| `MANAGER STATUS` | `Leader` / `Reachable` | Node participates in Raft as leader or follower manager |

### 7.1. Drain does not migrate filesystems

Suppose a worker hosts a web task and a local named volume `app-data`. If the worker is drained:

- The scheduler can replace the task with a new task on another node.
- **A Docker local-driver named volume does not automatically follow the task to that node.**
- The new task may mount a same-named local volume **that is empty** on the new node.
- The application might start successfully yet **lack state** even though the service shows `1/1`.

**Do not use drain as a database backup/migration mechanism.** Stateful services require a storage driver supporting multi-host access, replicated databases, backup/restore, or an explicit stateful scheduling architecture.

### 7.2. Node unavailability and leader failover

A `Down` worker does not mean the entire cluster stops. If other eligible nodes remain and manager quorum is healthy, the scheduler can replace tasks elsewhere. A `Down` manager can break quorum if remaining managers fall below a majority; in that case running tasks may continue, but management and scheduling operations are restricted.

**A node is not a replica.** One node can run many task containers; a service replica is a task, not a node; a manager node is an orchestration role, not a container.

## 8. Swarm networking: overlay, service DNS, and routing mesh

A container on host A and a container on host B cannot rely on **each host's default bridge network** to share an L2 network or container DNS. Swarm supports **overlay networks** to connect tasks across Docker Engines participating in the cluster, and provides **service discovery** so tasks can call each other by service name.

### 8.1. Common networks

| Network | Driver/layer | Role |
| --- | --- | --- |
| `bridge` / user-defined bridge | Host-local | Containers on a single Docker Engine |
| User-defined `overlay` | Multi-host Swarm | Services/tasks across nodes can communicate |
| `ingress` | Special overlay | Routing mesh for published service ports |
| `docker_gwbridge` | Local bridge | Gateway connecting overlay networks to each host's network stack |

Creating an overlay network requires an active Swarm and appropriate permissions:

```bash
# Only in a lab Swarm you own.
docker network create --driver overlay sw001-app-net
```

**Do not confuse:** an overlay provides **network connectivity**; it does not automatically **replicate volumes**, synchronize databases, guarantee application protocols, or provide TLS for every application.

### 8.2. Internal service discovery

Swarm provides internal DNS for service names; tasks of a service can resolve `api` or `db` over a shared network. By default, VIP load balancing causes DNS to return a **virtual IP**; DNS round-robin (`dnsrr`) is an alternative depending on service endpoint configuration and has restrictions when used with ingress publishing.

```text
Task web.1 on node A
       |
       +--> DNS "api" on overlay network
                     |
                     v
                Service VIP
                     |
            +--------+--------+
            |                 |
         api.1              api.2
         node B             node C
```

A service name resolves only within its appropriate network/scope; do not treat it as a public DNS domain or a full-featured service mesh.

### 8.3. Routing mesh: published ports appear across nodes

According to Docker Docs, when a Swarm service publishes a port in the default **ingress** mode, **any node** in the Swarm can accept connections on the published port and forward them to a running task, **even if the receiving node does not host that task**.

```mermaid
flowchart LR
    C["Client"] --> NA["Node A : 8080<br/>no web task"]
    NA --> IN["Ingress routing mesh"]
    IN --> NB["Node B<br/>web.1 : 80"]
    IN --> NC["Node C<br/>web.2 : 80"]
```

Service syntax example:

```bash
# ILLUSTRATIVE — may publish on all nodes, do not run on shared hosts:
docker service create \
  --name public-web \
  --replicas 2 \
  --publish published=8080,target=80,protocol=tcp \
  nginx:stable-alpine
```

**Exposure warning:** Swarm published ingress ports are typically accepted on **all applicable node IPs/interfaces**, unlike the familiar `127.0.0.1:8080:80` binding in `docker run`/Compose. Publish only when appropriate firewalls/access controls, node networks, and authorizations exist; **do not run port-publishing labs on public/shared machines**.

### 8.4. Publishing with `mode=host` vs. ingress

Swarm allows bypassing the routing mesh so tasks directly use the published port on the executing node:

```bash
# ILLUSTRATIVE ONLY; requires careful per-node port conflict management.
docker service create \
  --name node-web \
  --mode global \
  --publish published=18080,target=80,protocol=tcp,mode=host \
  nginx:stable-alpine
```

In `mode=host`, a node **without a task** **does not automatically forward** traffic to another node. Static host ports can conflict if multiple replicas of the same service are placed on one node; consider global mode, constraints, or dynamic published ports depending on architecture. External load balancers must know which nodes actually host tasks.

### 8.5. Swarm inter-node ports require network policy

Per the Docker Swarm tutorial:

| Port/protocol | Purpose | Recommended allowed scope |
| --- | --- | --- |
| TCP 2377 | Swarm management/cluster join | Authorized participating/managing nodes only, never public Internet |
| TCP/UDP 7946 | Node/container network discovery | Trusted network between Swarm nodes |
| UDP 4789 (default, configurable) | VXLAN overlay data path | Trusted Swarm nodes only |
| IP protocol 50 (ESP) when using encrypted overlay | IPsec data path communication | Per designed network/security policy |
| Published service ports | Client access | Authorized client networks only |

**Special note on UDP 4789:** VXLAN does not provide built-in authentication; Docker Docs require **not opening this data-path port at perimeter firewalls to untrusted sources**. Swarm **control-plane traffic** uses mutual TLS/encryption, whereas **application data-plane overlay traffic** is not always encrypted by default. If traversing untrusted paths, evaluate `--opt encrypted`, its performance/MTU cost, and the network policy of your deployed version.

## 9. Swarm security: identity, join tokens, secrets, and Raft

Swarm includes built-in cluster security mechanisms, but **does not guarantee all images, applications, Docker API clients, and volumes are secure**.

### 9.1. CA, node certificates, and mutual TLS

When initializing a Swarm, Docker creates a cluster **CA** by default and issues/rotates certificates so nodes authenticate each other. **Control/management plane** communication between Swarm nodes is authenticated and encrypted with mutual TLS. That helps prevent rogue nodes when managing services, but **does not automatically provide TLS between all internal application HTTP APIs**.

**Important distinction:** Docker API access on each node and host/daemon admin rights remain strong boundaries. Anyone with rootful Docker socket access on a manager can impact the cluster; a join token is only one part of node admission policy, not fine-grained RBAC for every service.

### 9.2. Join tokens are credentials

Swarm uses a **worker join token** and a **manager join token** so new nodes join in the proper role. The manager join token is more sensitive because a node joining as a manager can participate in cluster administration.

```bash
# View only when authorized to manage the Swarm; output contains a SECRET TOKEN:
docker swarm join-token worker
docker swarm join-token manager
```

**Do not run these commands just to take screenshots or upload public logs.** Never put join tokens into Git, public tickets, build args, shared scripts, or documentation screenshots. If a token is suspected leaked, administrators must **rotate the token** per procedure and audit joined nodes; rotating a token **does not automatically evict** nodes that previously joined validly.

### 9.3. Raft state and secrets

Swarm managers store cluster state using Raft; Docker protects Raft data with encryption at rest. Swarm **secrets** are stored in the Raft log with appropriate protection and distributed only to nodes running tasks granted access to the secret. For Linux tasks, secrets are typically mounted as **files in an in-memory filesystem** (for example `/run/secrets/db_password`).

```yaml
# Illustrates granting a secret to a service in a Swarm deployment:
services:
  api:
    image: example/api:1.0
    secrets:
      - db_password

secrets:
  db_password:
    external: true
```

This illustrative file does not create the secret itself, and `example/api:1.0` is not a verified lab image. In Swarm, you must **create/register the secret** via a manager or deploy a stack with a supported secret file/source, then grant access **per service**. A container/service not permitted to use that secret will not receive the file.

**Secrets do not automatically become environment variables.** The application must read the secret file or use a configuration variable pointing to the file path. Placing raw secrets into `environment:` can leak them via metadata/logs; do not treat it as equivalent to a Docker secret.

### 9.4. Docker configs are not secrets

Swarm `configs` pass non-sensitive configuration data to services. **Do not store private keys, passwords, or tokens in a Docker config object just because it mounts into a container**; choose `secrets` or an appropriate secret manager for sensitive data.

### 9.5. Auto-lock, Raft backup, and manager recovery

Swarm supports **manager auto-lock** to require an unlock key when a manager daemon restarts per policy, reducing certain risks of at-rest Raft keys being accessed while a host is powered off. **Auto-lock does not stop a privileged host admin or running manager access through authorized channels.**

Losing quorum or losing all managers cannot be fixed by “re-running `docker swarm init` to start fresh” on a production host. Raft state recovery requires **proper backups and the runbook from Docker Docs**, controlling the timing and identity of surviving managers; commands like `docker swarm init --force-new-cluster` **alter topology and cluster identity** and belong exclusively to authorized disaster recovery procedures, not introductory labs.

### 9.6. Remaining risks

- Poisoned registries/images, mutable tags, or running images with unnecessary privileges.
- Compromised manager/worker nodes, exposed Docker API/socket, or host kernel/runtime CVEs.
- Unencrypted overlay data plane over untrusted networks or overly broad published ports.
- Secrets granted to unneeded services/UIDs, or apps leaking secrets to logs/output.
- Node-local volumes holding critical state without backup/replication.
- Weak quorum, managers co-located in the same failure domain, or lack of monitoring/certificate lifecycle management.

**Security baseline:** restrict who administers the Swarm, control node joins, separate control/data networks, review images, run non-root processes where appropriate, drop capabilities, minimize networks/mounts, scope secrets, back up, and monitor.

## 10. `docker compose` and `docker stack` have different goals

A YAML file containing `services:` does not determine whether the runtime is Compose or Swarm. **The invoked CLI and the target Engine/Swarm backend** determine execution.

### 10.1. `docker compose up`

```bash
# Creates containers of a Compose project on the selected Docker Engine:
docker compose up -d
```

Compose reads the model, creates project networks/volumes/containers, and interacts with the Docker Engine. It does not automatically schedule across multiple Swarm nodes merely because the Engine shows `Swarm: active`. `docker compose up --scale web=3` can create three containers on **that Engine**, not across three cluster nodes.

### 10.2. `docker stack deploy`

```bash
# Illustrative only; requires a Swarm manager and a compatible stack file:
docker stack deploy -c stack.yml shop
```

The stack command instructs a Swarm manager to create/update a group of **services**. The manager schedules tasks onto nodes meeting constraints/resources; when needed, workers pull images from registries they can reach.

**Key compatibility point:** Docker Docs state that `docker stack deploy` uses the **legacy Compose file version 3** format as implemented by Swarm; the **modern Compose Specification is not fully compatible**. Therefore, a file that works well with `docker compose up` may have fields ignored or throw errors under `docker stack deploy`.

| Topic | Compose `up` | Swarm `stack deploy` |
| --- | --- | --- |
| Runtime object | Container/Compose project | Swarm service/tasks/stack |
| `build:` | Compose can build local images | **Does not build images for workers**; build/push separately |
| `deploy.replicas` | Behavior depends on Compose support/config | Swarm scheduler uses desired replicas |
| `restart:` | Container restart policy applied by Compose | Swarm uses `deploy.restart_policy` per stack model |
| `depends_on` | Compose supports startup ordering/conditions per spec | Do not rely on `depends_on` for ordering/health gates in a stack |
| `container_name` | Can be used in Compose when scaling doesn't conflict | Unsuitable for task replicas/stack deployment |
| `ports` | Published on the Engine/host | Published ports have ingress/host mode semantics |
| `secrets` | Compose local sources/semantics | Swarm secrets management/permissions |
| `networks` | Project bridge/Engine networks | Overlay networks for multi-node services |
| Updates | Recreate containers when Compose applies model | Swarm rolling update/rollback of service spec |

**Do not force the entire modern Compose spec into a Stack.** Verify which fields are supported by your Docker version's `docker stack config`/`docker stack deploy`; watch for unsupported-option warnings. Because `build` is not executed across the cluster by stack, images must be built and pushed cleanly, ideally referenced by digest.

### 10.3. Why must images be accessible from every node?

On a single machine, `docker build -t myapp:local .` followed by `docker run myapp:local` works because the image resides in the local daemon. In a multi-node Swarm, a task may be placed on **worker B** while the local image exists only on **manager A**. Worker B cannot automatically access A's image store as a shared filesystem.

**Production practice:** build in a trusted pipeline, push images to a registry reachable by nodes, use immutable digests and scoped registry credentials, and verify platform architecture and worker network reachability. If the manager fails to resolve an image tag to a digest due to registry issues, service updates could deploy inconsistent versions across nodes if tags drift; monitor warnings/`service ps` and prefer digests.

### 10.4. A condensed stack example

```yaml
# stack.yml — example aligned with legacy Compose v3 style
version: "3.8"

services:
  web:
    image: nginx:stable-alpine
    deploy:
      replicas: 3
      update_config:
        parallelism: 1
        delay: 5s
        failure_action: rollback
      restart_policy:
        condition: on-failure
      resources:
        limits:
          memory: 128M
    networks:
      - front

networks:
  front:
    driver: overlay
```

This manifest illustrates only the key fields and **has no published ports**, so it does not expose the service externally. Using `nginx:stable-alpine` is for learning only; real releases need tag/digest management, healthchecks, secrets, and registry policy. `stack deploy` names services in the form `<stack>_<service>`, such as `shop_web`.

**Do not treat `failure_action: rollback` as a guarantee of safe business rollback:** a failed container update can automatically roll back the service spec, but database migrations, external side effects, and written data **do not automatically revert**.

## 11. Does Swarm automatically make an application highly available?

**No.** Swarm provides **mechanisms that help reduce disruption**: replicas, scheduling, service discovery, routing mesh, rolling updates, and manager quorum. True HA requires evaluating independently:

| Component | What does Swarm help with? | What else is needed? |
| --- | --- | --- |
| Web process crash | Creates replacement task | Proper health/readiness, retries, idempotent requests |
| One worker host down | Can schedule on another worker | Spare workers, resources, registry access |
| Manager lost | Raft leader failover if quorum remains | 3 or 5 managers across suitable failure domains |
| Entire cluster/region lost | No secondary cluster by default | Disaster recovery, multi-region/cluster strategy |
| Traffic ingress | Routing mesh and service discovery | External LB/health probes, TLS, client/network resilience |
| Database state | Runs database container | Replication, backup, restore, storage design |
| Local Docker volume | Mounts on current node | Shared/replicated storage or data rehydration |
| Bad image deployed | Rolling update/rollback of service spec | Gates, validation, migration/rollback strategy |
| Security incident | Some secret/identity controls | Isolation, patching, audit, incident response |

### 11.1. Example: 3 replicas on a single node

```text
Single-node Swarm:
 manager1 (also acts as worker)
    ├── web.1
    ├── web.2
    └── web.3

manager1 loses power
    --> No host left to run the 3 replicas
    --> No manager quorum (1/1 lost)
    --> No automatic recovery to another node
```

This is the clearest illustration of the lesson's question: **Swarm mode can be enabled on a single machine, but distributed mechanics and host fault tolerance only matter when there are multiple real failure domains and proper configuration**.

### 11.2. Statefulness is a critical boundary

Do not run `docker service scale db=3` and assume the database is replicated. That creates only **three containers**; if they write concurrently to a volume not designed for concurrent access, data corruption can occur. Database replication, clustering, leader election, consistency, and storage semantics belong to dedicated database/storage solutions.

Swarm orchestrates **where and when containers run**; it does not manage **transaction replication**, schema migrations, backups, or data recovery.

## 12. When to use Swarm, and when to stay on a single host?

### Consider Swarm when

- You have **multiple Docker Engine hosts** and need orchestration of service replicas/placement.
- You want a cluster API/CLI built directly into Docker Engine and accept investing in manager quorum, overlay networking, certificates, and monitoring.
- Workloads are primarily **stateless** or already have an appropriate storage/replication strategy.
- You have a build/publish pipeline pushing images to a registry reachable by workers.
- Your operations team has the authority and skills to back up Raft, protect join tokens, inspect logs/events, and perform rolling updates and recovery.

### Single-host Compose is usually more sensible when

- Running dev/test environments or a single VM whose availability level is acceptable.
- You need multiple services with simple environments, networks, and volumes **without needing a cluster scheduler**.
- You lack the operations staff or infrastructure to manage managers/quorum/overlay/security.
- Application data lives on the host and there is no multi-host migration/recovery solution.

**Do not turn this into “Swarm is always better than Compose” or “Swarm is obsolete and unusable.”** Choose based on real requirements, existing stack, maintenance burden, staffing/training capacity, ecosystem dependencies, and HA/security goals. Docker Docs clearly distinguish intentional Swarm production from Compose for cases that do not need Swarm.

## 13. Lab preparation: separating read-only commands from cluster mutations

There are two practice tracks:

1. **Read-only observation:** suitable on any Docker Engine where reading info is permitted; makes no cluster changes.
2. **Single-node Swarm lab:** only on a **dedicated, disposable Linux VM/Docker Engine host with no workloads to preserve**, where you have administrative authority and a cleanup plan. `swarm init`/`leave` alters cluster state, so never run them on shared/production managers or CI runners.

**Lab prerequisites:** Docker Engine with Linux containers and CLI, permission to pull `alpine:3.23`, resources for up to 3 small containers, and Internet/private registry access if pulling images is needed. Resource names `sw001-*` are example names only: check beforehand to avoid colliding with someone else's resources.

### 13.1. Inspect current Docker Engine state

```bash
docker context show
docker version
docker info --format 'SwarmNodeState={{.Swarm.LocalNodeState}}'
docker info --format 'ControlAvailable={{.Swarm.ControlAvailable}}'
```

On an Engine without Swarm enabled, `SwarmNodeState=inactive` is expected. If it is already `active`, **do not leave the cluster or force-new-cluster**; this may be an actively managed Swarm. If you only need read-only inspection on an existing manager, use `docker node ls` and `docker service ls` **when permitted**, without creating or deleting anything.

### 13.2. If the Engine is a Swarm manager, observe without changing

```bash
# Only on a manager and with permission to read cluster state:
docker node ls
docker service ls
docker info --format '{{json .Swarm}}'
```

Output from `docker info .Swarm` can reveal addresses, node IDs, cluster ID, and internal configuration; do not post full logs publicly. `docker node ls` only works when the Engine is in a Swarm and **is a manager**; a “not a swarm manager” error signals role/context, not that the Swarm disappeared.

### 13.3. Inventory lab names before creating resources

```bash
# Read-only; 'not found' is expected when resources do not yet exist.
docker network inspect sw001-lab-net
docker service inspect sw001-replicas
docker service inspect sw001-global
docker inspect sw001-standalone
```

When Swarm is not enabled, `docker service inspect` may fail because there is no manager context; that is not an error to fix by resetting the Docker daemon. **If a name is already used on someone else's VM or an old lab with data to keep, rename consistently across all commands**, rather than deleting existing resources to free the name.

## 14. Lab 1 — Controlled single-node Swarm initialization

**This step has real side effects on Docker Engine.** If you do not own a dedicated VM or the Engine is already part of an existing Swarm, **skip Labs 1–5** and move to the scenario exercises/self-check; root access is not required just to complete the lesson.

### 14.1. State before init

```bash
docker context show
docker info --format '{{.Swarm.LocalNodeState}}'
```

Only when the state is `inactive` **and you know for certain this VM/daemon is strictly for lab use**, run:

```bash
# ONLY ON A DEDICATED VM/ENGINE; creates cluster identity, CA, join tokens, networks.
docker swarm init
```

If the host has multiple network interfaces, Docker may require `--advertise-addr`. Only the admin/lab owner should choose a **stable private address reachable by other nodes**, for example:

```bash
# ILLUSTRATIVE SYNTAX, do not run with placeholder:
# docker swarm init --advertise-addr <PRIVATE_MANAGER_IP>
```

**Do not pick a public IP arbitrarily or disable the firewall just to make the command succeed.** For a single-node lab, use an isolated VM with firewall rules restricting management traffic. If `swarm init` prints worker/manager join tokens, **never paste tokens into chat, tickets, or Git**; treat them as cluster credentials.

### 14.2. Verify the newly created node

```bash
docker info --format 'SwarmNodeState={{.Swarm.LocalNodeState}}'
docker info --format 'ControlAvailable={{.Swarm.ControlAvailable}}'
docker node ls
docker service ls
docker network ls
```

Expected:

- `SwarmNodeState=active` and `ControlAvailable=true` on the manager node.
- `docker node ls` shows **one node**, manager status `Leader`, availability `Active` unless changed.
- `docker service ls` is initially empty (no lab-created services).
- `docker network ls` usually includes `ingress` and `docker_gwbridge` created by Swarm networking alongside previous networks.
- The cluster has one manager, so **quorum=1**; there is no manager or host fault tolerance.

### 14.3. Why does `docker run` still work?

```bash
docker run --rm alpine:3.23 sh -c 'echo hello-from-standalone; id'
docker service ls
```

The container created by `docker run --rm` **does not appear as a Swarm service**. `docker service ls` remains empty because no `docker service create` or `docker stack deploy` was run.

**Lab 1 takeaway:** enabling Swarm adds orchestration capability to the Engine, but does not turn standalone containers into tasks; multi-host resilience does not appear either.

## 15. Lab 2 — Creating a replicated service and identifying tasks

On the **single-node lab Swarm just created**, verify that `sw001-lab-net` and `sw001-replicas` are unused.

### 15.1. Create a dedicated lab overlay network

```bash
docker network create --driver overlay sw001-lab-net
docker network inspect sw001-lab-net
```

An `overlay` network serves Swarm service tasks. On a **single host**, this lab only shows how Swarm manages overlay objects; it **does not test VXLAN forwarding across multiple machines**. Do not attach `--attachable` unless standalone containers actually need to join, reducing unnecessary surface area.

### 15.2. Create a service with desired replicas=2

```bash
docker service create \
  --name sw001-replicas \
  --replicas 2 \
  --network sw001-lab-net \
  --limit-memory 64m \
  alpine:3.23 \
  sh -c 'while :; do sleep 3600; done'
```

This service simply keeps an `sh` process running, **publishes no host ports**, and writes no real data. `--limit-memory 64m` is an example limit to highlight capacity; if daemon/cgroup limits interfere, inspect the error message rather than removing all limits on a shared host.

### 15.3. Inspect desired and actual state from the manager

```bash
docker service ls
docker service inspect --pretty sw001-replicas
docker service ps sw001-replicas
docker service ps --no-trunc sw001-replicas
```

Expect `REPLICAS 2/2` **after** both tasks start, with two task slots `sw001-replicas.1` and `sw001-replicas.2` on the **same lab node**. If it shows `0/2` or `1/2`, wait appropriately and inspect `CURRENT STATE` and `ERROR`; do not assume a manager reaches desired state instantaneously.

### 15.4. Compare with `docker ps` on the lab node

```bash
docker ps --filter label=com.docker.swarm.service.name=sw001-replicas
docker ps --format 'table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}'
```

`docker ps` lists **containers currently running on this daemon**. Because the lab has one node, it sees both task containers. In a **multi-node Swarm**, running `docker ps` on manager A shows only containers local to A; `docker service ps` on a manager provides the **tasks across nodes** view.

### 15.5. Read the task spec instead of modifying task containers directly

```bash
docker service inspect sw001-replicas \
  --format '{{json .Spec.Mode}}'

docker service inspect sw001-replicas \
  --format '{{json .Spec.TaskTemplate.ContainerSpec}}'
```

Expect the ServiceSpec to show `Replicated.Replicas=2` and the TaskTemplate to specify image/command/network/resources. **Do not run `docker update`/`docker rm -f` directly on task containers** to alter a service; use `docker service update/scale`.

**Lab 2 takeaway:** you declare the replica count on the **service**, the manager creates tasks, and the node runs containers; 2 replicas still share **a single host failure domain**.

## 16. Lab 3 — Scaling a service and observing task replacement

### 16.1. Change desired state from 2 to 3

```bash
docker service scale sw001-replicas=3
docker service ls
docker service ps sw001-replicas
```

With sufficient resources, Swarm creates a task for the third slot without needing manual `docker run` commands. If it stays at `2/3`, inspect `ERROR` and constraints/resources rather than tweaking Docker daemon settings rashly.

### 16.2. Intentionally request a rolling recreation of the service

This is an intentional **service** mutation; **run only on the lab service**:

```bash
docker service update \
  --force \
  --update-parallelism 1 \
  --update-delay 2s \
  sw001-replicas
```

`--force` forces redeployment/recreation of task containers even though the TaskTemplate has not changed, demonstrating the task lifecycle. **It does not preserve connections or app state**, and can cause request failures in production. In this lab, the process only sleeps and holds no business data.

### 16.3. Read task history after the update

```bash
docker service ps sw001-replicas
docker service ps --no-trunc sw001-replicas
docker service ls
```

Expect to see old tasks in `Shutdown` state and new tasks `Running` for the slots, with changed task IDs. Depending on history retention and inspection timing, older tasks may be pruned. **Do not treat old `Shutdown` tasks as errors** when they result from a valid rolling update.

### 16.4. Check-in question

Replica slot `sw001-replicas.1` shows both an old task and a new task in history. Does that mean the same task was “resurrected”? **No.** The slot/service has a logical identifier, while each incarnation is a **distinct task**. This is a major difference from managing a fixed container via `docker restart`.

## 17. Lab 4 — Global service on a single-node cluster

### 17.1. Create a global service

```bash
docker service create \
  --name sw001-global \
  --mode global \
  --network sw001-lab-net \
  alpine:3.23 \
  sh -c 'while :; do sleep 3600; done'
```

### 17.2. Compare against the replicated service

```bash
docker service ls
docker service ps sw001-global
docker service ps sw001-replicas
```

On one `Active` node, the global service normally has **1/1 task**. The replicated service has desired 3, so it can have `3/3` **on that same node**. If another eligible worker joins later, the global service can receive an additional task on that worker, whereas a replicated service **does not automatically increase its desired count** simply because a node joined.

**Do not add a worker just to test this question unless you have multiple isolated VMs, private addressing, firewalls, and a join-token policy.** Multi-node scenarios are analyzed conceptually later.

## 18. Lab 5 — Standalone container and Swarm services on the same Engine

### 18.1. Create a container outside any Swarm service

On the lab VM, confirm `sw001-standalone` is unused:

```bash
docker run -d \
  --name sw001-standalone \
  alpine:3.23 \
  sh -c 'while :; do sleep 3600; done'

docker inspect sw001-standalone \
  --format 'id={{.Id}} name={{.Name}}'

docker ps --filter name=sw001-standalone
```

This is a **standalone container** running on the manager daemon participating in Swarm; it **does not belong** to `sw001-replicas` or `sw001-global`.

### 18.2. Remove the two lab Swarm services

```bash
# ONLY delete the 2 services you created in the lab VM:
docker service rm sw001-replicas sw001-global

docker service ls
docker ps --filter name=sw001-standalone
```

Expect both services to disappear from `docker service ls` and their tasks to be shut down/removed, **while `sw001-standalone` keeps running** because the service scheduler does not own it.

**Lesson:** Swarm does not automatically absorb standalone containers into cluster desired state. Conversely, if you run `docker rm -f sw001-standalone`, Swarm **will not recreate it** because it is not a service task.

### 18.3. Matching commands to the right objects

| Target | Appropriate commands | Effect |
| --- | --- | --- |
| A standalone container | `docker stop/rm/inspect` | Acts on one container on the daemon |
| A Swarm service | `docker service update/rm/scale` | Changes desired state, triggering task changes |
| A Swarm task | `docker service ps` / `docker inspect` as appropriate | Observe task/container; **do not mutate directly** |
| A Stack | `docker stack deploy/rm/services/ps` | Manages the stack's group of services/resources |
| A Swarm node | `docker node inspect/update` | Affects scheduling, cluster role, and availability |
| Entire Swarm | `docker swarm init/join/leave` | Changes cluster membership and manager quorum |

### 18.4. Keep the standalone container briefly

Keep `sw001-standalone` until the end of the lab to verify that the upcoming `docker stack deploy/rm` does not manage it either. If stopping here, the **Lab cleanup** section below provides the exact removal command.

## 19. Lab 6 — Deploying a Stack service on the same single-node Swarm

This lab highlights the difference between Compose reading a YAML file and **Swarm managing service specs** after `docker stack deploy`. It publishes no host ports, needs no Dockerfile, and uses no real secrets.

### 19.1. Create `stack.yml` in a dedicated lab directory

```yaml
version: "3.8"

services:
  web:
    image: alpine:3.23
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    deploy:
      replicas: 2
      resources:
        limits:
          memory: 64M
      update_config:
        parallelism: 1
        delay: 2s
        failure_action: rollback
    networks:
      - internal

networks:
  internal:
    driver: overlay
```

`version: "3.8"` here targets **legacy version-3 stack deployment semantics**; modern Compose V2 does not require `version` for `docker compose up`. Stack may emit warnings depending on Docker version; read CLI output and do not ignore unsupported options.

### 19.2. Deploy the stack

```bash
# ONLY on the manager of a dedicated Swarm VM, with an unused name:
docker stack deploy -c stack.yml sw001demo

docker stack ls
docker stack services sw001demo
docker stack ps sw001demo
```

Expect stack `sw001demo` to create service `sw001demo_web` with desired replicas equal to 2, running tasks on the lab node. Stack network `sw001demo_internal` is normally created with Swarm scope.

### 19.3. Inspect objects created by the Stack

```bash
docker service inspect --pretty sw001demo_web
docker service ps sw001demo_web
docker service ls
docker ps --filter name=sw001-standalone
```

`docker service ps sw001demo_web` shows the service's tasks. `docker ps` still shows the lab's standalone container. **Stack does not convert standalone containers into services.**

### 19.4. Remove the stack without touching the standalone container

```bash
docker stack rm sw001demo
docker stack ls
docker service ls
docker ps --filter name=sw001-standalone
```

Stack removal **can be asynchronous**: tasks and networks take time to tear down. Do not immediately delete networks or force `docker swarm leave` while the stack is still tearing down; wait until stack resources finish cleaning up cleanly.

**Data note:** with real stacks, external volumes, bind-mount data, and backing storage must not be assumed deleted or backed up merely by `docker stack rm`. This lesson declares no data volumes.

## 20. Scoped lab cleanup — only for a single-node cluster you created

**Perform only when:**

1. The VM/daemon is strictly **lab-only**, and **you initialized the Swarm** in Lab 1.
2. No other teams, nodes, or services were added afterward.
3. Remaining resources match the lab names; no non-lab data/containers need to be kept.
4. All deployment/stack removal operations have completed.

### 20.1. Remove the lab's standalone container

```bash
docker inspect sw001-standalone --format '{{.Name}}'

# ONLY stop and remove the lab's sw001-standalone container:
docker rm -f sw001-standalone
```

Do not run `docker rm -f $(docker ps -aq)` on a VM containing non-lab resources; that deletes out-of-scope containers and can lose active data.

### 20.2. Check for remaining services/stacks

```bash
docker service ls
docker stack ls
docker network inspect sw001-lab-net
```

If `sw001-replicas`/`sw001-global` from the lab remain, use `docker service rm` with exact names after verifying ownership. If `sw001demo` remains, finish `docker stack rm sw001demo` and verify tasks have shut down. If you see **other services with unknown owners**, **stop cleanup** and do not leave the Swarm.

### 20.3. Remove the lab overlay network

```bash
# Only after lab services are no longer attached to the network:
docker network rm sw001-lab-net
```

If Docker reports the network is in use, wait for task cleanup or check active references—**never delete shared networks, `ingress`, or `docker_gwbridge`** to force success.

### 20.4. Leave the single-node Swarm (with topology-destruction warning)

```bash
# ONLY FOR A SINGLE-NODE SWARM you initialized and intend to destroy completely.
# DO NOT run on a production manager or multi-node cluster.
docker swarm leave --force
```

Per Docker Docs, `--force` on a manager **bypasses quorum warnings** and does not ensure cluster health. It is only appropriate when **intentionally destroying a single-node lab cluster** after removing services. On clusters with multiple managers/workers, leaving a Swarm requires a runbook to demote/remove managers and preserve quorum; never copy lab `--force` commands into production.

### 20.5. Verify clean state

```bash
docker info --format 'SwarmNodeState={{.Swarm.LocalNodeState}}'
docker ps -a --filter name=sw001-standalone
docker network ls
```

Expect Swarm state to return to `inactive` and the lab container to be gone. **Do not run `docker system prune` or `docker volume prune`** merely to clean lab image cache on a daemon that may host other resources; if removing downloaded images, verify exact image ID/tag and consumers first.

### Lab series summary

Lab 1 demonstrates enabling Swarm on one node; Labs 2–3 show desired state and task replacement; Lab 4 distinguishes global from replicated; Lab 5 contrasts standalone containers; Lab 6 proves Stack creates Swarm services. **None of those labs prove multi-node HA** because there is only **one real node**.

## 21. Multi-node scenario: what actually changes?

Imagine a system with 3 VMs running Docker Engine:

```text
    manager1                   worker1                  worker2
  10.0.1.10                 10.0.1.11               10.0.1.12
      |                          |                       |
      +----------- Swarm control plane ----------------+
      |                          |                       |
  service web:               task web.1             task web.2
  desired replicas=2         nginx container        nginx container

  Client -> external LB -> any healthy ingress node
                          -> web.1 or web.2
```

This is a **hypothetical diagram with illustrative private IPs**; no real VMs are created while reading. One manager + two workers allows **running workloads across multiple hosts**, but the **manager remains a single point of management** because quorum consists of only one manager. To tolerate manager failure, design 3 or more managers across appropriate failure domains; do not place all three managers on one physical host and call it host-fault-tolerant.

### 21.1. Worker1 dies while manager stays up

If service `web` needs 2 replicas, worker1 dies, and worker2 has sufficient CPU/RAM/network:

1. The manager detects the node/task is no longer healthy per cluster state.
2. The scheduler can create a **replacement task** on worker2 or another eligible node.
3. Worker2 pulls the required image from the registry if not cached locally; do not assume worker1's local image cache is shared.
4. The new task container starts and serves once image/app/network/config are sound.
5. Client traffic may experience disruption before the replacement is ready; **self-healing does not mean zero downtime**.

If the app used a local volume on worker1, **data is not transferred**. For stateful workloads, use a proper storage/replication/backup strategy.

### 21.2. Manager1 dies in a single-manager cluster

Workers may keep **existing tasks** running, but cluster management loses capability because there is no manager/quorum left. You cannot guarantee scaling, updates, replacements, or failovers will continue normally. Do not extrapolate from a 3-manager model and assume “workers still self-heal” when the entire control plane is dead.

### 21.3. Three managers across three failure domains

```text
manager1 [Leader]        manager2 [Reachable]        manager3 [Reachable]
   Region/AZ A              Region/AZ B                 Region/AZ C
         \                      |                         /
          \------------------ Raft ----------------------/
                       quorum = 2 of 3
```

If one manager fails and two remain connected, the cluster can continue managing state. If a **network partition** leaves one manager isolated, the single-manager side **lacks quorum** and cannot commit cluster state writes; running tasks may continue serving on some nodes, but full reconciliation cannot occur from that partition.

Quorum prevents conflicting orchestration state, but **does not automatically ensure application data consistency or prevent split-brain in self-hosted containerized databases**. Dedicated DB clustering mechanisms are required.

### 21.4. Joining a new node does not automatically rebalance all tasks

Docker Docs note that Swarm **does not migrate all running tasks to a newly joined node just to “even them out”**; doing so would cause unnecessary disruption. New tasks, replacements, or service updates can be placed on other nodes per constraints/resources; if you try to rebalance via `docker service update --force`, **tasks are redeployed**, which may cause downtime.

Do not assume unequal task counts across nodes are a bug by default; evaluate desired state, placement policy, resources, and latency.

## 22. Service update, rollback, and application state

Swarm supports **rolling updates** and rollbacks at the **service spec** level. This is a major difference from manually creating containers on a single host:

```mermaid
flowchart TD
    OLD["web service image A<br/>3 running tasks"] --> PLAN["Update service spec -> image B"]
    PLAN --> STEP1["Replace task 1"]
    STEP1 --> CHECK1{"Task start/monitor<br/>per update policy?"}
    CHECK1 -->|Pass| STEP2["Replace task 2, then task 3"]
    CHECK1 -->|Fail| POLICY["Pause / continue / rollback<br/>per failure_action"]
    STEP2 --> END["Desired image B<br/>3 tasks if successful"]
    POLICY --> RECOVERY["Inspect service ps/update status<br/>and app health"]
```

### 22.1. Illustrative CLI, do not run on a real service

```bash
# ILLUSTRATIVE: image B must exist in the registry and be verified.
docker service update \
  --image registry.example.invalid/team/web:VERSION_B \
  --update-parallelism 1 \
  --update-delay 10s \
  --update-failure-action rollback \
  web
```

The `example.invalid` domain is only a placeholder; **the command cannot run verbatim**. In real deployments, prefer verified digests, matching platforms, and a registry reachable from **every worker eligible to receive tasks**.

### 22.2. What gets rolled back?

Swarm can roll back to the previous service configuration when an update fails under supported policies. It **does not automatically undo**:

- Committed database schema/data migrations.
- Files written/deleted inside volumes.
- Messages sent to queues or email/payment APIs.
- Responses already served to clients by new tasks.
- Exposed secrets or externally rotated credentials.

Therefore, **backward-compatible migrations**, maintenance gates, deployment health criteria, and business-level rollback plans are essential—not just `--update-failure-action rollback`.

### 22.3. Why more than one replica does not guarantee zero downtime

Rolling updates can create gaps if old tasks stop before new tasks are ready, if app healthchecks are inaccurate, if ingress/networking has not converged, or if a DB dependency fails. Stateless APIs need multiple replicas across multiple hosts, proper health/readiness, start/stop grace periods, external LB probes, and suitable client retries. A `RUNNING` task does not automatically mean **the application is ready to serve requests**.

### 22.4. Inspecting real state

```bash
# On a manager, for an existing service with authorization:
docker service inspect --pretty web
docker service ps --no-trunc web
docker service ls
```

`docker service inspect` shows service spec/update status; `service ps` shows task history/errors. Use external monitoring to measure request SLOs and business metrics. Do not look at `docker service ls` showing `3/3` and assume the rolling update succeeded completely.

## 23. Network and data boundaries to design before production

### 23.1. Overlay does not replace a Layer-7 proxy

The ingress routing mesh forwards TCP/UDP to service tasks, but does not inherently satisfy requirements for **TLS termination, WAF, sticky sessions, request auth, rate limiting, header-based routing, or global multi-region failover**. Depending on architecture, these require reverse proxies, ingress gateways, external load balancers, or application logic.

### 23.2. Exposing ingress ports affects all nodes

If a service publishes `published=443,target=8443` via ingress, do not check firewalls only on the node running the container. **Any node participating in the routing mesh** can receive traffic. Network policy should explicitly define client ingress, inter-node control ports, and overlay data paths; never accidentally expose the Docker daemon API or ports 2377/4789 to the Internet.

### 23.3. Stateful workloads do not migrate automatically

With single-host `docker run` and Compose, `/var/lib/postgresql/data` may point to host A's named volume—already a single-host risk. In Swarm, if the scheduler places the DB task on host B, **the same volume name may be created on host B without host A's bytes**. Pinning to a storage node via placement constraints is **a limited-availability workaround**, not backup or replication.

### 23.4. Secret scope differs from environment variables

Swarm secrets are granted to **specific services**, not injected as env vars by default. Do not put tokens into Stack files or logs; use secret files/managers, rotation, and proper RBAC/permissions. If a task already received a secret and its node temporarily disconnects from managers, the task may retain access to the granted secret until its lifecycle ends; **do not treat disconnection as emergency secret revocation**.

### 23.5. Logging and debugging in Swarm

`docker service logs` helps with supported logging drivers, though availability, ordering, and retention depend on cluster configuration. Do not assume every app automatically has centralized logging. Aggregate logs/metrics/traces across all nodes with synchronized clocks, service/task/node labels, and appropriate retention.

## 24. Diagnostic table: Swarm issue or single-host container issue?

| Symptom | Hypothesis | Check / resolution |
| --- | --- | --- |
| `docker service ls` says not a manager | Targeting a worker or Engine not in Swarm | `docker info .Swarm`, context, role |
| `docker node ls` shows only one node | Single-node cluster, no workers joined yet | Do not expect host HA; build multi-node if needed |
| Service `0/3` | Image pull failure, scheduling constraints, insufficient resources | `docker service ps --no-trunc SERVICE` |
| Task in `Pending` | No suitable node, placement constraint unsatisfied | Node labels/availability, reservations |
| `3/3` tasks on the same node | Scheduler allowed co-location on one host | Check distribution/constraints/host fault domains |
| Worker dies and service does not recover | Quorum lost or no eligible nodes left | Manager quorum, node status, resources |
| Manager dies, workers still serve | Existing tasks continue, control plane impaired | Restore quorum per runbook |
| `docker ps` shows no service task on manager | Task placed on another worker | `docker service ps` on manager |
| `docker run` container missing from service list | It is a standalone container | Manage via `docker container`, not `service` |
| `docker compose up` on Swarm node does not spread across nodes | Compose is not the Swarm scheduler | Use `docker stack deploy` if choosing Swarm |
| `docker stack deploy` ignores `build:` | Legacy Stack deployment does not build images | Build/push images separately and use digest/registry |
| Worker reports “No such image” | Cannot pull from registry or image only on manager | Registry reachability/auth/platform, pin digest |
| Published port works on node without task | Ingress routing mesh | Expected behavior; verify exposure/firewall |
| Published port fails on other nodes | `mode=host`, firewall, overlay/network issue | Inspect service EndpointSpec/port mode |
| Containers cannot reach each other by service name | Not on shared overlay network, different DNS endpoint | Inspect networks/task network attachments |
| Overlay cross-host timeout | UDP 4789/7946 blocked, MTU/VXLAN/ESP issues | Network security/firewall/MTU admin checks |
| Container runs but DB is empty after reschedule | Local volume on another node or broken migration | Volume driver/host path, restore/replication |
| Cannot scale/update service | Manager quorum broken, manager API unavailable | `docker node ls`/Raft health, recovery |
| `Shutdown` task appears in history | Task replaced by update/scale | Compare current/desired; not always an error |
| `docker service update --force` causes outage | Tasks recreated | Update policy, replicas, readiness, LB |
| Stack removed but local volumes remain | Volume data lifecycle persists past tasks | Inventory backing volumes/retention; don't blind-prune |
| Secret missing as env var | Swarm secrets mount as files | Read `/run/secrets/...` in application |
| Node label matches but task still doesn't run | Resource limits/other constraints/network/image issues | `service ps --no-trunc`, node inspect |
| Swarm enabled on Engine but single-host app fails | Ordinary container bug | Debug Dockerfile, logs, env, volumes as standalone |

### Triage by “what unit failed?”

```text
Failure in a single container?      -> inspect container/app/network/volume.
Failure in one task of a service?   -> docker service ps, task status/error.
Failure creating/reconciling tasks? -> manager quorum, scheduler/resources.
Cross-node failure?                 -> overlay ports, MTU, DNS, TLS/CA.
App failure after reschedule?       -> storage consistency, secrets, image.
External-client-only failure?       -> ingress/host publish, LB, firewall.
```

**Do not use `docker system prune` or `docker swarm leave --force` as generic troubleshooting commands.** They can destroy cluster/volumes/images and erase root-cause evidence.

## 25. Decision tree: `docker run`, Compose, or Swarm?

```mermaid
flowchart TD
    START["Need to run container workload?"] --> MULTI{"One or multiple services?"}
    MULTI -->|One simple container| RUN["docker run<br/>container on one Engine"]
    MULTI -->|Multiple services/config| HOSTS{"Need multi-host orchestration?"}
    HOSTS -->|No| COMPOSE["docker compose up<br/>project on one Engine"]
    HOSTS -->|Yes| EXIST{"Which orchestrator does org use?"}
    EXIST -->|Already on Kubernetes/managed platform| PLAT["Follow existing platform<br/>don't add Swarm arbitrarily"]
    EXIST -->|Intentionally choosing Docker Swarm| READY{"Have quorum/network/storage/CI/ops?"}
    READY -->|Not yet| PLAN["Design operations, HA, security<br/>before deploying"]
    READY -->|Yes| SWARM["docker service / stack<br/>multi-node Swarm"]
```

### 25.1. Four examples for choosing correctly

**Example A — A lab exercise just testing a Linux image:** `docker run --rm alpine:3.23 ...` is sufficient. No need to initialize a cluster, create CA/join tokens, or open overlay network ports.

**Example B — One VPS running API + Redis + PostgreSQL:** Compose cleanly manages networks/volumes/environment. If the VPS fails, Compose **does not automatically relocate** containers; improving HA requires database backup/replication, multiple hosts/managed services, and a different deployment model.

**Example C — Multiple VMs running a stateless web service needing rolling updates:** Swarm provides service replicas, a scheduler, ingress, and rolling updates. However, it requires manager quorum, workers, a registry, firewalls, health checks, and CI/security policies.

**Example D — An organization already running a managed Kubernetes platform:** do not spin up a second Swarm cluster just to deploy a few containers. Evaluate against existing deployment standards, operational cost, staffing, and technical requirements.

### 25.2. Mistaking command count for operational simplicity

Swarm CLI commands may look shorter than manually managing three VMs, yet **cluster complexity does not disappear**: quorum, certificates, network partitions, overlay MTU, storage mobility, image provenance, and business-state failover still require handling. Conversely, single-host Compose being simpler does not make it inferior when the goal is dev or low-availability workloads.

## 26. Checklist before moving a service to real Swarm

### 26.1. Topology and control plane

- [ ] Is there a concrete reason to use Swarm instead of single-host Compose?
- [ ] Is there a diagram of Docker Engine hosts, networks/availability zones, and fault domains?
- [ ] Are manager count/quorum and failure-domain distribution designed (not a single manager claiming HA)?
- [ ] Do managers have stable advertise addresses and reliable network paths?
- [ ] Are Raft state backup, disaster recovery, certificate/CA, and manager quorum plans in place?
- [ ] Are node roles/availability/labels controlled, preventing manager resource starvation?
- [ ] Are `Ready/Down` nodes, Raft/quorum, and service/task reconciliation monitored?

### 26.2. Workloads and desired state

- [ ] Is the service spec (image/command/env/resources/replicas/constraints) reviewed?
- [ ] Are tasks actually distributed across multiple real hosts/failure domains, not 3 replicas on one node?
- [ ] Do spare capacity and registry access exist to launch replacement tasks when a worker fails?
- [ ] Is replicated or global mode selected intentionally?
- [ ] Are health/readiness, graceful shutdown, timeouts, and retries/idempotency implemented?
- [ ] Are rolling update/rollback policies tested on staging, including database migration handling?
- [ ] Does the team know how to inspect `docker service ps --no-trunc`, `service inspect`, and troubleshoot?

### 26.3. Networking and security

- [ ] Are TCP 2377, TCP/UDP 7946, UDP 4789, and ESP (if needed) restricted by policy between nodes?
- [ ] Are published ports, ingress vs. host mode, and firewalls across **all relevant nodes** clearly defined?
- [ ] Is an appropriate TLS/ingress/L7 load balancer in place outside the routing mesh?
- [ ] Are private/public network segmentation and overlay encryption controlled when required?
- [ ] Are join tokens, manager access, and daemon API/sockets protected with rotation/response plans?
- [ ] Are registry images verified, worker pull privileges minimized, and digests pinned/updated by policy?
- [ ] Are secrets scoped per service without leaking via env/logs, and configs free of credentials?
- [ ] Are privileged containers and broad host/volume mounts avoided by default?

### 26.4. Data and observability

- [ ] Do stateful workloads have replication, storage driver/mount design, and tested restores?
- [ ] Are local volumes never assumed to move automatically between nodes with service tasks?
- [ ] Are logs/metrics/traces centralized across all workers with synchronized clocks and retention?
- [ ] Are service availability and SLOs probed from outside the cluster?
- [ ] Have manager failure, worker failure, and deployment rollback been rehearsed without real data?
- [ ] Are RPO/RTO targets and cluster/region outage recovery plans defined?

### 26.5. When learning on a single VM

- [ ] Understand that single-node Swarm has **no host-level HA**?
- [ ] Never initialize a Swarm on production or shared CI runners?
- [ ] Verify Swarm state is `inactive` before running `docker swarm init`?
- [ ] Never expose worker/manager join tokens or alter firewalls recklessly?
- [ ] Use distinct names for lab services/networks/standalone containers for clean removal?
- [ ] Run `docker swarm leave --force` only when tearing down a single-node lab you created yourself?

## 27. Self-check questions and exercises

**Q1.** What is Docker Swarm mode? How does it differ from a group of Docker Engines running `docker run` without joining a Swarm?

**Q2.** Why does running `docker service create --replicas 3` not mean creating three Docker hosts?

**Q3.** Distinguish Docker Engine, Swarm node, manager, worker, service, task, and container.

**Q4.** A task of `web.1` has failed. Does Swarm “move” that container to another node, or what does it do?

**Q5.** Does `docker ps` run on a manager show containers across all workers?

**Q6.** When should you use `docker service ps` instead of `docker ps`?

**Q7.** Does an `active` Swarm automatically manage containers created by `docker run` as services?

**Q8.** Can you run `docker compose up` on a Swarm-enabled node? Does it automatically schedule across multiple hosts?

**Q9.** How do `docker stack deploy` and `docker compose up` differ in runtime objects and YAML support?

**Q10.** Why does `build:` in a Stack file not replace building/pushing images separately for workers?

**Q11.** A service has 3/3 running tasks: does that prove the API has 100% availability?

**Q12.** What is the manager quorum of a single-node Swarm, and how many manager failures can it tolerate?

**Q13.** Why is 3 managers generally better than 2 managers for fault tolerance?

**Q14.** With 5 managers, how many must remain active to maintain quorum? At most how many can fail?

**Q15.** If a cluster loses quorum while workers are still running containers, what happens to scaling, updates, and task replacement?

**Q16.** In a multi-node Swarm, can managers receive service tasks by default? When should managers be `Drain`ed?

**Q17.** Does `Drain`ing a node automatically copy local named volumes to another node?

**Q18.** Distinguish replicated services from global services. With 4 eligible nodes, how many tasks does a global service typically have?

**Q19.** Why is a 4-task replicated service not forced to run on 4 separate nodes?

**Q20.** Are placement constraints and placement preferences different?

**Q21.** Does `docker service scale web=5` mean Swarm will autoscale by CPU in the future?

**Q22.** In task history, slot `web.1` has multiple task IDs; is the old task restarted in place?

**Q23.** What does an overlay network solve between Docker hosts? Does it provide data backup or replication?

**Q24.** Does Swarm routing mesh allow connecting to a published port on a node not running the target task?

**Q25.** How does `mode=host` publishing differ from the ingress routing mesh?

**Q26.** List the core Swarm inter-node ports/protocols and why UDP 4789 must not be exposed to the Internet.

**Q27.** Does Swarm control-plane mTLS prove all HTTP traffic between applications is encrypted?

**Q28.** Are manager and worker join tokens public metadata?

**Q29.** Does a Swarm secret automatically create an environment variable for the app?

**Q30.** Why are three PostgreSQL service replicas writing to one local/shared volume not necessarily database HA?

**Q31.** Does a service rolling rollback automatically roll back database migrations and external side effects?

**Q32.** What does `docker service update --force` do, and why shouldn't it be used casually to “rebalance” production?

**Q33.** When a worker is lost while manager quorum remains, what conditions are required for a replacement task to schedule successfully?

**Q34.** Why does losing one manager in a single-manager cluster differ from losing one worker in a 3-manager cluster?

**Q35.** In a single-node lab, should you run `docker node update --availability drain` expecting the scheduler to move tasks elsewhere?

**Q36.** When is `docker swarm leave --force` acceptable? Why should it not be run on a production manager?

**Q37.** Why does a locally built image on a manager not guarantee another worker can run the task?

**Q38.** Why does adding a new worker node to Swarm not automatically rebalance all running tasks?

**Q39.** A service publishes an ingress port without specifying host IP `127.0.0.1`. Can you conclude the port is open only on loopback of nodes running tasks?

**Q40.** Choose `docker run`, Compose, or Swarm for three workloads: testing a single image; API+DB on a dev VM; stateless multi-host web needing rolling updates. State your conditions.

### Suggested answers

1. Swarm is a cluster orchestrating multiple Docker Engines via services/tasks/desired state; multiple hosts running `docker run` independently **have no shared Swarm scheduler/quorum**.
2. Replicas denote desired task count; the scheduler can place multiple tasks on one node and never provisions new VMs/hosts.
3. Engine is the daemon; node is a host/VM in Swarm; manager orchestrates and runs Raft; worker runs tasks; service is the spec; task is the scheduled execution unit; container is the process/runtime instance.
4. The old task ends per its lifecycle; the manager can **create a new task** on another node if eligible, without live-migrating PIDs/memory.
5. No. `docker ps` only lists containers on the local daemon; run `docker service ps` on a manager to see tasks across nodes.
6. When investigating desired/actual state, node placement, task history, and service scheduling/replacement errors.
7. No. Standalone containers remain standalone even when the Engine participates in Swarm.
8. Yes, it can run; it manages the Compose project on the current Engine and does not distribute services across Swarm nodes.
9. `compose up` creates project containers; `stack deploy` creates Swarm services/tasks and supports a **legacy Compose v3 subset** rather than the full Compose Specification.
10. Workers pull images from a reachable registry or store; Stack deployment does not build Dockerfiles on every node.
11. No. `3/3` reports running task count, not application or dependency SLO/health.
12. Quorum is 1/1; 0 manager failures tolerated. Losing the single node loses both management and potentially all workloads.
13. Two managers require 2/2; three managers require 2/3, tolerating one manager loss.
14. Requires 3/5, tolerating up to 2 failures.
15. Existing tasks may keep running, but the scheduler/control plane cannot scale/update/reconcile normally until quorum returns.
16. Yes, an Active manager also acts as a worker; Drain managers when protecting Raft resources and sufficient workers exist.
17. No. The scheduler moves/recreates tasks, **not local volume data**.
18. Replicated has a desired count; global places one task per eligible node; four eligible nodes usually yield four tasks.
19. The scheduler can place multiple replicas on one node based on resources/constraints rather than spreading one-to-one by default.
20. A constraint is mandatory; a preference guides relative distribution when constraints are met.
21. No. It sets desired replicas at that moment, not automatic CPU autoscaling.
22. No. Each incarnation has a distinct task ID; the service slot retains its logical name.
23. Overlay provides multi-host connectivity/service networking; it does not back up or replicate volumes, databases, or files.
24. Yes, via the ingress routing mesh and network policy, a receiving node need not run a local task of that service.
25. Host mode publishes directly only on nodes hosting tasks, without forwarding via ingress to other nodes.
26. TCP 2377 management; TCP/UDP 7946 discovery; UDP 4789 VXLAN data path; ESP protocol 50 for encrypted overlay. VXLAN does not authenticate packets, so block untrusted sources.
27. No. mTLS protects Swarm control traffic; application data planes need separate policy/encryption.
28. No. Join tokens are credentials that must be kept confidential and rotated by policy.
29. No. Secrets are mounted for authorized services; apps read the secret file or a configured path variable.
30. Multiple containers do not provide database replication, leader election, or transaction consistency; concurrent shared writes can corrupt data.
31. No. Swarm rolls back the service spec, not data, migrations, or external side effects.
32. Forces task redeployment, potentially causing disruption; use only in planned rolling updates/rebalances.
33. Managers retain quorum, an eligible worker has sufficient resources/constraints, the registry is reachable, and network/volumes/secrets/configs align.
34. Losing the sole manager breaks 1/1 quorum; a 3-manager cluster retains 2/3 and can keep orchestrating.
35. No. Draining the sole node leaves no eligible host; tasks have nowhere to move.
36. Only when intentionally tearing down a single-manager lab you created after cleanup; in production it can break quorum/cluster availability.
37. A manager's local image store is not shared with workers; use a registry, pin digests, and grant pull access.
38. Swarm avoids restarting/disrupting tasks just to rebalance; new/replacement tasks follow the scheduler, or use a planned force update.
39. No. Ingress can accept published ports across eligible nodes; control cluster firewall/exposure carefully.
40. Single image test: `docker run`. Dev VM multi-service: Compose. Stateless multi-host web needing rolling updates with manager quorum/network/storage/CI/monitoring: consider Swarm.

## 28. Integrated scenario exercises

### Scenario A — “We have Swarm, so the server cannot go down”

A startup runs `docker swarm init` on **one VPS**, creates 5 web replicas, and has no other VMs or backups. The VPS loses power. How many instances continue serving on that system?

**Analysis:** when the **sole host dies**, all 5 replicas are lost simultaneously, and the 1/1 manager quorum is gone too. Swarm APIs and desired state cannot resurrect physical hardware. Host redundancy/HA, ingress failover, and proper data architecture are required.

### Scenario B — “Service is 3/3, yet the database is blank”

A database service is scaled to 3 tasks running across different nodes. Each task mounts a named volume with the same logical name using the local driver. The app sees three brand-new empty databases.

**Analysis:** local volumes on different nodes **do not share bytes**; scaling a DB in Swarm does not form a database cluster. Proper replication, storage topology, backup/restore, and data consistency design are mandatory.

### Scenario C — “Managers lost quorum, yet web still returns HTTP 200”

A 3-manager cluster loses two managers while workers continue running web tasks. Operators assume Swarm is healthy because the load balancer still works.

**Analysis:** current service availability may persist, but control-plane quorum is lost: replacements and updates cannot be scheduled reliably; recover managers per runbook rather than resetting the cluster recklessly.

### Scenario D — “Containers run on nodes without the published port”

A service publishes ingress port 8080; node A has no web task, yet clients can still connect to port 8080 on node A.

**Analysis:** that is the routing mesh working as designed. If only nodes running tasks should accept the published port directly, evaluate `mode=host` and design external LBs/constraints; do not treat ingress as a bug, but enforce firewall controls across all nodes.

### Scenario E — “Dockerfile builds cleanly, Stack fails to deploy”

`docker compose up --build` succeeds on the manager, but `docker stack deploy` leaves the service pending because workers cannot pull the local image.

**Analysis:** Compose built the image into the **local Engine**, whereas Stack requires images accessible to workers. Build/push to a registry, pin digests, configure pull permissions, and check platforms/networking. Never confuse Compose build with Swarm image distribution.

### Scenario F — “New node joined, service did not spread evenly”

A Swarm runs 8 tasks across two nodes; a third node joins but receives zero tasks. The team wants to run `docker service update --force` directly on the production app.

**Analysis:** Swarm does not move existing tasks just to balance load; force update **recreates tasks**, risking disruption. Evaluate placement, capacity, traffic/SLO, update policy, and execute an approved maintenance change only if genuinely needed.

### Scenario G — “Is a manager a worker or a separate machine?”

A single-node Swarm has an `Active` manager node, and a 2-replica service runs directly on the manager. A learner thinks the scheduler is broken because managers shouldn't run applications.

**Analysis:** managers can accept tasks by default. Only `Drain` managers when pursuing a manager-only strategy with sufficient workers. On a single-node lab, draining leaves tasks nowhere to run.

## Official references

The following resources are Docker's official sources for concepts and commands in this lesson. Verify your Docker Engine/CLI version and check for updates if features, endpoints, or syntax change:

- [Docker Docs — Swarm mode overview](https://docs.docker.com/engine/swarm/): goals, capabilities, and boundaries of Swarm mode.
- [Docker Docs — Run Docker Engine in swarm mode](https://docs.docker.com/engine/swarm/swarm-mode/): `swarm init`, leader node, CA, and advertise address.
- [Docker Docs — Swarm mode key concepts](https://docs.docker.com/engine/swarm/key-concepts/): service/task/node, service discovery, routing mesh.
- [Docker Docs — How nodes work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/nodes/): manager, worker, Raft, and availability.
- [Docker Docs — How services work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/services/): desired state, replicated and global services.
- [Docker Docs — Swarm task states](https://docs.docker.com/engine/swarm/how-swarm-mode-works/swarm-task-states/): task lifecycle and replacement.
- [Docker Docs — Raft consensus in swarm mode](https://docs.docker.com/engine/swarm/raft/): quorum and cluster state consistency.
- [Docker Docs — Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): placement, resources, update policies, rollbacks.
- [Docker Docs — Use Swarm routing mesh](https://docs.docker.com/engine/swarm/ingress/): ingress vs. host publishing, external load balancers.
- [Docker Docs — Manage swarm service networks](https://docs.docker.com/engine/swarm/networking/): overlay/ingress/docker_gwbridge and data plane.
- [Docker Docs — Manage sensitive data with secrets](https://docs.docker.com/engine/swarm/secrets/): service secrets, Raft, and file mounts.
- [Docker Docs — Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/): `docker stack deploy` and legacy Compose v3 limits.
- [Docker Docs — Administer a swarm](https://docs.docker.com/engine/swarm/admin_guide/): manager quorum, maintenance/recovery, and manager availability.
- [Docker Docs — Manage nodes in a swarm](https://docs.docker.com/engine/swarm/manage-nodes/): node status/availability, Drain, and labels.
- [Docker Docs — Swarm tutorial](https://docs.docker.com/engine/swarm/swarm-tutorial/): multi-node prerequisites, ports/TLS/network setup.
- [Docker Docs — `docker swarm leave`](https://docs.docker.com/reference/cli/docker/swarm/leave/): `--force` warning and quorum impact.
- [Docker Docs — `docker service create`](https://docs.docker.com/reference/cli/docker/service/create/): replicated/global flags, publish, resources, constraints.
- [Docker Docs — `docker service update`](https://docs.docker.com/reference/cli/docker/service/update/): rolling updates, `--force`, and rollback.
- [Docker Docs — `docker service ps`](https://docs.docker.com/reference/cli/docker/service/ps/): tasks, nodes, current state, and errors.
- [Docker Docs — Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/): deploy-related model and Compose/Swarm implementation boundary.

**Conclusion:** **Docker Swarm mode is not just “running multiple containers on one machine.”** It introduces **Swarm cluster membership, manager/worker roles, Raft quorum, desired service state, task scheduling/replacement, overlay networks, service discovery, and deployment policies**. However, **a single-node Swarm still has a single-host failure domain**; replicas on the same node do not protect against host outages, and local volumes do not replicate automatically with tasks. `docker run` manages a specific container; `docker compose up` manages a project on the selected Docker Engine; `docker service`/`docker stack` manage services/tasks via the Swarm orchestrator. Choose Swarm only when you genuinely need that orchestration scope and are prepared to operate quorum, networking, image registries, storage, secrets, monitoring, and recovery. For single-host environments not requiring multi-machine orchestration, Compose is usually the better starting point.
