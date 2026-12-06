# Manager, Worker, Node, and Service Roles

## 1. What problem does Docker Swarm solve?

With a single Docker Engine, you can use `docker run` to create a container and `docker compose up` to manage multiple containers for an application on one host. When a system needs to **deploy services across multiple Docker Engines**, automatically decide which machine runs each container, maintain a desired replica count, and replace tasks when a node fails, an orchestration layer is needed. **Docker Swarm mode** is the built-in orchestration capability of Docker Engine for organizing multiple Docker hosts into a **swarm** and managing applications through **service** objects.

Example: A system has three Linux machines, all running Docker Engine. You want the `api` service to always have four replicas; when one machine goes offline, the scheduler should attempt to create replacement replicas on remaining eligible machines. Instead of SSHing into each machine and running `docker run` manually, you declare the service's **desired state** to a manager. Swarm distributes tasks across permitted nodes, while workers accept assignments and run containers.

```mermaid
flowchart TB
    Operator["Operator / CI\nDocker CLI/API"] --> Manager["Swarm manager\nControl plane"]
    Manager --> Raft["Raft desired state\nservice specs / membership"]
    Manager --> Scheduler["Orchestrator + scheduler"]
    Scheduler --> NodeA["Node A\nmanager can run tasks"]
    Scheduler --> NodeB["Node B\nworker"]
    Scheduler --> NodeC["Node C\nworker"]
    NodeA --> TaskA["api task 1"]
    NodeB --> TaskB["api task 2"]
    NodeB --> TaskC["api task 3"]
    NodeC --> TaskD["api task 4"]
```

Key point: **node does not mean worker**, **manager does not mean a management-only machine**, **service does not mean one container**, and **task does not mean a container that lives forever**. A node holds a role at a given time (`manager` or `worker`); a manager can usually execute workloads simultaneously if its availability allows. A service can spawn multiple tasks, each bound to a specific container at a point in time.

This topic belongs to the **Docker Swarm** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. It connects knowledge of Docker Engine, container lifecycles, images, networking, volumes, Compose, supply-chain security, and operations around the question: **Who makes decisions, who executes, and what is preserved when a node or container changes?**

### 1.1. Learning objectives

After this lesson, you will be able to:

1. Define swarm, node, manager, worker, service, task, and container, and diagram their relationships accurately.
2. Distinguish **node role**, **node availability**, **node status**, and **manager status**, avoiding false conclusions from `docker node ls`.
3. Understand how managers retain desired state and orchestrate using Raft quorum, while workers receive tasks and report status.
4. Explain replicated services and global services, desired replica counts, and the replacement task lifecycle.
5. Use `docker swarm init`, `docker node ls`, and `docker service create/ls/ps/inspect/scale` in an authorized single-node lab.
6. Understand how nodes join via join tokens and why manager join tokens require special protection.
7. Evaluate scheduling constraints, placement preferences, node labels, and `Active/Pause/Drain` operations.
8. Analyze the impact of manager quorum loss, worker disconnection, image pull failures, pending services, or failed rollouts.
9. Distinguish overlay/ingress/service discovery networking and persistent data considerations when tasks move across nodes.
10. Build a minimal administration checklist covering manager quorum, control-plane permissions, secret protection, worker capacity, updates/rollbacks, and verification evidence.

> **Scope:** Content applies to **Docker Engine Swarm mode** (`docker swarm`, `docker node`, `docker service`, `docker stack`). This is not the full Kubernetes product, nor does it equate `docker compose up` with Swarm deployment. The later lab is strictly for an authorized Docker Engine/lab environment and must not run on production. Illustrative outputs are not live execution results.

## 2. Seven concepts to distinguish before operating

### 2.1. Glossary table

| Concept | What is it? | Who creates/manages it? | Do not confuse with |
| --- | --- | --- | --- |
| **Swarm** | Cluster of Docker Engines sharing a control plane | Initialized/joined via Swarm mode | Just a Docker network or a Compose project |
| **Node** | A Docker Engine instance participating in the swarm, with a node ID | Manager tracks membership; Engine holds local state | A container, a service, or a worker-role-only machine |
| **Manager** | Node with management role: orchestration API, Raft state, scheduling | Manager quorum/election; operator administration | “A machine that never runs app containers” |
| **Worker** | Node responsible for executing manager-assigned tasks and reporting state | Managers assign; worker agent executes | A process inside a service or a task |
| **Service** | Declaration of **how an application should run**: image, mode, ports, replicas, mounts, networks, policies | Operator/CI creates via a manager | A single container or a Docker Compose project |
| **Task** | Unit of work assigned by the scheduler to a node; for container services, usually yields one container | Swarm orchestrator creates/replaces per service spec | An immutable container ID or a reusable job |
| **Container** | Process/runtime instance executing the work on a specific Docker Engine | Worker/manager Engine runs per task | Desired state of the service |

**Container** is separated from **task** to clarify the difference between the unit of work orchestrated by Swarm and the runtime object executed by Docker Engine. When a task is replaced, both task ID and container ID can change.

### 2.2. One-to-many relationships in a swarm

```mermaid
flowchart LR
    S["Swarm"] --> N1["Node M1\nmanager"]
    S --> N2["Node W1\nworker"]
    S --> N3["Node W2\nworker"]
    S --> Spec["Service api\nreplicas=3"]
    Spec --> T1["Task slot 1"]
    Spec --> T2["Task slot 2"]
    Spec --> T3["Task slot 3"]
    T1 --> C1["Container A\non M1"]
    T2 --> C2["Container B\non W1"]
    T3 --> C3["Container C\non W2"]
```

A task has a state history, and when a task fails Swarm can create a **replacement** task with a new task ID and container ID. Operationally, the service name is the logical identifier; task IDs and container IDs can change across restarts, updates, rescheduling, or node failures.

**Practical example:** `api` has `replicas=3`; one container on W1 crashes. The manager observes desired state is no longer satisfied and creates a new task per restart/update policies and scheduling conditions. Users continue calling the same logical service (via service discovery/published endpoint), though the executing instance may differ.

### 2.3. Control plane vs. data plane

- **Control plane:** Swarm administration API, membership, Raft desired state, manager leader, scheduler, service specs, placement decisions, and reconciliation.
- **Execution/data plane:** Running processes/containers, application requests, service traffic, overlay/ingress networks, runtime volumes, and host resources.

A manager belongs to the control plane yet also has a Docker Engine capable of running tasks **if the node permits it**. Workers primarily execute tasks. A worker cannot execute Swarm management APIs such as creating a cluster service; an operator must send those commands to an authorized manager.

### 2.4. Desired state vs. observed state

Suppose a service requests four replicas:

```text
Desired state:  4 running task slots
Observed state: 3 tasks running, 1 task pending (insufficient resources)
```

The service spec still states `replicas=4`, while only three containers are active. This **does not automatically mean the scheduler is broken**; a node may be `Drain`, a constraint may not match, an image may fail to pull, CPU/memory reservations may be insufficient, or network/storage may not be ready.

To inspect, review the service spec, task history, and node state together. Never conclude a service achieved its goal just because `docker service create` returned a service ID.

## 3. Manager: the orchestrator and cluster state store

### 3.1. What does a manager do?

A manager node performs these core functions:

1. **Accepts administrative commands:** `docker service create/update/rm`, `docker node update`, `docker stack deploy`, and cluster operations.
2. **Maintains desired state:** service specs, configs/secrets, node membership, and Swarm-managed metadata.
3. **Orchestration:** compares desired state against actual state and decides when to create/replace tasks.
4. **Scheduling:** selects appropriate nodes based on node availability, placement constraints, resources, and policies.
5. **Cluster membership management:** issues/controls join tokens, promotion/demotion, and manager administration.
6. **High availability coordination:** managers use Raft consensus to keep control-plane state consistent.

A manager is not a “controller that runs one batch of commands and exits”; desired-state reconciliation runs continuously whenever services, nodes, or tasks change. A manager node can still run application containers like a worker if its availability is `Active`.

### 3.2. Leader and follower managers

A multi-manager swarm uses Raft. Under normal operation there is **one leader manager** performing required leadership duties; other managers participate in consensus and can assume leadership if elected when quorum holds.

In `docker node ls`, manager status may show values like `Leader`, `Reachable`, or `Unavailable` depending on state and version. Do not confuse:

- **Node role = manager:** member of the control plane.
- **Manager status = Leader/Reachable/...:** standing/reachability within the manager set.
- **Node status = Ready/Down/...:** whether Docker Engine/node is healthy/visible.
- **Availability = Active/Pause/Drain:** whether the scheduler may place new **tasks** or keep running tasks on that node.

A follower manager showing `Reachable` is still a manager, not a worker. A leader manager set to `Drain` can still remain leader; it simply stops receiving new workload tasks, and existing tasks are handled per drain rules.

### 3.3. Can a manager run workloads?

**Yes, by default a manager node typically has `Active` availability and can be assigned tasks by the scheduler.** This is crucial in single-node labs: the sole node is both manager leader and executor of all tasks.

In production, operators sometimes choose **dedicated managers**: setting manager availability to `Drain` to reduce workload interference on the control plane and limit attack surface. However:

- `Drain` **does not demote** a manager to a worker.
- `Drain` does not delete the manager's membership or Raft state.
- With too few workers or insufficient resources, draining managers can leave replicas pending or reduce capacity.
- The manager role alone does not guarantee high availability; proper quorum, backups, networking, and resources are required.

### 3.4. Is the manager the sole source of truth for runtime state?

Managers hold **desired state** and receive task/node status reports. However, detailed runtime data—application files, writable layers, local volumes, logs, and host metrics—resides on the executing nodes. Just because the manager knows a service has three replicas does not mean the manager stores copies of application data from all three workers.

To investigate a worker crash, you may need `docker service ps` on the manager, service logs (if supported by the logging driver), and logs/metrics on the **executing node**. With local-driver volumes, a task moving to another machine may see different data or miss initial data.

### 3.5. Managers carry a larger security surface than workers

Managers hold cluster state and can modify deployments, secrets/configs, and membership under Swarm mechanics. Therefore:

- Grant manager Docker API/SSH admin access only to authorized operators or CI.
- Protect join tokens, certificates/CA, and Raft state, with backup/unlock-key procedures when using autolock.
- Never mount the manager Docker socket casually into application containers.
- Monitor leader changes, manager availability, quorum, and audit update/demote/drain commands.
- Restrict untrusted workloads on managers using capacity planning/`Drain` per approved architecture.

**The manager role defines a privilege and control-plane availability boundary**, not just a host classification column in a table.

## 4. Worker: executes tasks and reports status, does not orchestrate the cluster

### 4.1. What does a worker do?

A worker node runs Docker Engine and the Swarm worker agent. It:

- Joins the swarm with a **worker join token** and is accepted by managers per Swarm security mechanisms.
- Receives task assignments/specs from managers.
- Pulls needed images from registries using available credentials/access, creates containers, and runs processes.
- Reports task/node status and responds to orchestration directives.
- Enforces networking, filesystem mounts, cgroups, and runtime constraints on the **worker machine**.

Workers do not participate in Raft consensus like managers and cannot perform manager-only Swarm control-plane operations. A worker still exposes a **local** Docker Engine API allowing authorized host users to inspect/manage containers per policy, yet local Docker socket access does not authorize altering cluster service specs.

### 4.2. Workers do not choose service desired state

If service `api` requires `replicas=4`, a worker does not decide to scale to 6 or down to 2. The manager/scheduler assigns tasks based on the service spec.

If an operator runs `docker stop` on a task container directly on a worker, Swarm generally detects that the task stopped and attempts to create another task to meet desired state per policy. Therefore **never use `docker stop`/`rm` on task containers as an official way to scale a service**. Use `docker service scale` or `docker service update` through a manager.

### 4.3. Worker loses connectivity to managers

A worker can become unreachable from managers due to network faults. When that happens:

- Containers/tasks already running on the worker can continue running while the local runtime remains healthy.
- Managers may mark the node `Down` and attempt to replace tasks elsewhere given available nodes and data.
- During a network partition, determining where tasks/traffic actually live can be tricky; **never immediately assume zero instances remain running on a disconnected node**.
- When connectivity returns, Swarm reconciles state, so task history and replaced instances may appear.
- Cross-check manager service/task state with host metrics/logs and network state during investigation.

Never claim a disconnected worker means all containers on it have stopped. Conversely, a worker running containers does not prove the service still has quorum to modify desired state.

### 4.4. Resource constraints still apply on workers

Each worker node has its own CPU, RAM, disk, OS, and architecture. The scheduler uses resource info, `reservations`, and placement settings to pick a node, while Docker Engine enforces limits and interacts with the real host filesystem, network, and storage. If an image only supports `linux/amd64` and a worker is `linux/arm64`, tasks can fail pull/exec even when the manager shows the worker `Ready`.

Distinguish clearly:

- **Node Ready:** node/agent is observed by Swarm as reachable/ready to communicate.
- **Node Active:** scheduler is allowed to place workload tasks.
- **Task Running:** specific process/container has entered `Running` state.
- **Application healthy:** healthchecks, metrics, and business tests meet targets.

These four are not equivalent; inspect each layer.

## 5. Node: role, status, availability, and manager status are four distinct axes

### 5.1. Reading `docker node ls` on a manager

On an authorized manager of an initialized swarm:

```bash
docker node ls
```

Hypothetical table to explain columns:

```text
ID                            HOSTNAME    STATUS  AVAILABILITY  MANAGER STATUS
m1... *                       manager-1   Ready   Active        Leader
m2...                         manager-2   Ready   Drain         Reachable
w1...                         worker-1    Ready   Active
w2...                         worker-2    Down    Active
```

This is **not real execution output** from a worker. Analysis:

- `manager-1`: leader manager and permitted to run tasks.
- `manager-2`: manager still reachable in Raft, but set to `Drain` so excluded from workload scheduling; it **has not turned into a worker**.
- `worker-1`: Ready/Active worker, eligible to run tasks when constraints match.
- `worker-2`: configured availability is `Active`, yet node status is `Down`; you **cannot** use `Availability=Active` to claim the node is healthy.
- The `*` typically marks the current node associated with the CLI/manager where the command runs; it is not a service replica count.

### 5.2. Node role: `manager` or `worker`

Role defines **cluster responsibility**:

| Role | Participates in Raft manager consensus? | Can run workload tasks? | Performs Swarm service/node administration? |
| --- | --- | --- | --- |
| Manager | Yes | Yes, if availability/resources allow | Yes, per Docker API authorization |
| Worker | No | Yes, if availability/resources allow | Cannot run manager-only Swarm commands |

Promotion/demotion requires manager privileges and must respect quorum strategy. Never demote the leader or a majority of managers casually in production; quorum can be lost and the control plane will stop accepting updates.

### 5.3. Node status: reachability of the node

Observed states include `Ready`, `Down`, or transitional/unknown states depending on Docker Engine and timing. `Ready` means the control plane considers the node reachable; it **does not guarantee**:

- The node has enough disk space to pull an image.
- Service healthchecks are healthy.
- Registry credentials/architecture match.
- Volume/network dependencies are ready.
- The node is `Active` rather than `Drain`.

### 5.4. Availability: `Active`, `Pause`, `Drain`

| Availability | Accepts new tasks? | How are running tasks handled? | When to use? |
| --- | --- | --- | --- |
| `Active` | Yes, if selected by scheduler | Continue per service policy | Normal operation |
| `Pause` | No new tasks placed on node | Running tasks usually continue without draining | Temporarily halt new placement to evaluate capacity |
| `Drain` | No | Swarm stops orchestrated tasks on that node and attempts replacements on other eligible nodes | Maintenance/evacuating workloads, keeping node clear of tasks |

Specifically:

- `Pause` is **not** the same as `docker pause container`; it is **Swarm node availability** affecting the scheduler, not freezing CPU/processes of running containers.
- `Drain` can stop/relocate tasks of **replicated and global services** on that node per service semantics. Without suitable target nodes, services will lack replicas or go pending.
- `Drain` on a manager **does not remove the manager from Raft quorum**.
- `Active` does not automatically restart failed containers if policies disallow it or images/resources are invalid.

### 5.5. Manager status: `Leader` vs. `Reachable`

On manager nodes, `MANAGER STATUS` shows consensus standing (for instance `Leader`, `Reachable`, `Unavailable`). Workers leave this column blank.

A node showing `Ready`, `Drain`, `Leader` is completely valid: the manager is alive and leading, yet **not running workload tasks per scheduling policy**. Concluding “the manager is broken” from `Drain` is wrong; concluding “the manager can accept new tasks” from `Leader` is also wrong.

### 5.6. Node ID vs. hostname; task ID vs. container ID

Hostnames can change or collide in management systems; containers can be recreated and task IDs change; service names persist. When logging an incident:

- Record **node ID**/hostname to identify the executing machine.
- Record **service name/ID** to identify desired state.
- Record **task ID**/slot/state, node, and error.
- Record **container ID** on the worker if process inspection is needed.
- Record timestamp and image digest/version.

Never treat a hostname or container ID as a single unique key spanning all object layers.

## 6. Service and task: how desired state becomes containers

### 6.1. A service is a logical declaration, not one container

A **Swarm service** holds properties such as:

- Image reference/digest to run.
- Mode: `replicated`, `global`, or job mode variants when supported by the Engine.
- Desired replica count if replicated.
- Command/entrypoint, environment, configs/secrets, mounts.
- Network attachments, published ports, and endpoint mode.
- Resource reservations/limits, placement constraints/preferences.
- Restart policy, update configuration, and rollback configuration.

CLI example for a 3-replica service:

```bash
docker service create \
  --name example-api \
  --replicas 3 \
  --replicas-max-per-node 2 \
  --restart-condition any \
  alpine:3.21 \
  sleep 86400
```

**Syntax illustration only; do not execute on a production swarm.** `alpine:3.21` is not an HTTP API; tasks just run `sleep` for easy observation. `--replicas-max-per-node` is supported only in specific Engine/CLI versions; check `docker service create --help`. With few nodes and a tight per-node limit, the desired task count may not fully schedule.

Inspect the service spec with:

```bash
docker service inspect --pretty example-api
docker service inspect --format '{{json .Spec.Mode}}' example-api
```

Do not assume a service name equals an immutable container ID. Even with `replicas=1`, when a task dies a replacement task gets a different ID.

### 6.2. Replicated service

In **replicated mode**, you ask for `N` instances, e.g.:

```text
Service api: replicas=4
  slot api.1 -> task A -> node worker-1
  slot api.2 -> task B -> node worker-2
  slot api.3 -> task C -> node manager-1 (Active)
  slot api.4 -> task D -> node worker-2
```

Swarm strives to reach `N` subject to constraints, resources, and update policies; it **does not guarantee even distribution** across nodes without appropriate placement policies. One node can host multiple replicas if eligible.

If task A fails:

```text
api.1 task A    Failed / Shutdown / ...
api.1 task A2   Running (replacement)
```

The logical task slot persists, while task ID and container ID are new. `docker service ps` can display both historical tasks and current tasks depending on history limits; do not add up every row as “number of running containers.”

### 6.3. Global service

In **global mode**, the goal is typically **one task on every eligible node** (per eligibility, constraints, and availability), rather than a fixed replica count:

```bash
# Inspect command structure only; do not deploy agents to real clusters unapproved.
docker service create \
  --name demo-node-agent \
  --mode global \
  --constraint 'node.role==worker' \
  alpine:3.21 sleep 86400
```

With three eligible Ready/Active workers, Swarm attempts to create one task per worker. When a new eligible worker joins, the global service can gain a task. When a node is drained or no longer matches, its task stops. **Global services do not run “one instance per CPU” or “one instance per manager” unless constraints dictate that.**

Common workloads include node monitoring agents, log collectors, or host-present components. Even so, agents must restrict access to the Docker socket, host files, and networking; `global` mode does not grant authorization or guarantee safety.

### 6.4. Tasks are not objects to mutate in place

A task is an execution unit orchestrated from the service spec. When a specific task fails, it is marked terminal and replaced with a new task; **do not think Swarm repairs an old task ID into a new one**.

```bash
docker service ls
docker service ps example-api
docker service ps --no-trunc example-api
docker service inspect --pretty example-api
```

`service ps` columns typically show task ID/name, image, node, desired state, current state, error, and ports depending on format/version. `--no-trunc` is useful when error text or image digests are truncated.

A service showing `REPLICAS 2/4` indicates only two of four desired replicas have reached the appropriate observed running state. Check `Current State`/`Error` in task history instead of “scaling up by two more” blindly without knowing why tasks are pending.

### 6.5. Scaling vs. updating images vs. restarting containers

To change replica count:

```bash
docker service scale example-api=5

# Equivalent in intent:
docker service update --replicas 5 example-api
```

These commands modify the **service desired state**. The manager creates or removes tasks to reach the new instance count.

To change the image:

```bash
# Placeholder; use only when a valid image exists in the registry.
docker service update \
  --image registry.example.com/team/api:2.0.0 \
  example-api
```

Swarm rolls out the change according to the update policy, creating replacement tasks with the new image. Image tags can be mutable; for releases, pin/record digests and configure pull/auth policies so nodes receive the **exact artifact**. Swarm does not build Dockerfiles from source on every worker when you update a service image.

Running `docker restart <container>` on a worker touches only a runtime instance; it is not the way to change the service spec and can cause Swarm to spawn a replacement task depending on policy.

### 6.6. Global jobs and replicated jobs are not long-running services

Some Docker Engine versions support **job modes** such as `replicated-job` or `global-job` for tasks that run to completion, unlike long-running replicated/global services. Do not assume every Engine has identical support or syntax. This lesson focuses on the two traditional long-running modes because they establish the foundation for manager/worker/node/service roles.

If job modes are used, check **completion semantics**, retries, concurrency, and cleanup per Engine version rather than assuming “every task runs continuously forever.”

## 7. Scheduler: how does the manager choose a node?

### 7.1. Decision steps

A simplified view:

```mermaid
flowchart TD
    Spec["Service desired state\nimage + mode + replicas"] --> Need["Are tasks missing?"]
    Need --> Eligible["Filter eligible nodes\nReady / Active"]
    Eligible --> Constraints["Placement constraints\nrole / labels / platform"]
    Constraints --> Resources["Resource reservations\nand fit"]
    Resources --> Pref["Placement preferences\ntopology spread"]
    Pref --> Assign["Assign task to node"]
    Assign --> Worker["Engine pulls image,\ncreates/starts container"]
    Worker --> Report["Task status -> manager"]
    Report --> Reconcile["Orchestrator compares desired vs observed"]
    Reconcile --> Need
```

The scheduler cannot provision “new VMs” if nodes are scarce, nor expand disks or fix image platforms. If constraints leave no eligible node, tasks stay `Pending`/unassigned rather than auto-fixing everything.

### 7.2. Node role can be used as a placement constraint

Suppose an app must run only on workers:

```bash
docker service create \
  --name worker-only-demo \
  --constraint 'node.role==worker' \
  --replicas 2 \
  alpine:3.21 sleep 86400
```

However, **the single-node manager lab in Section 10 has no workers**, so this command will have no node to run tasks on. This example **applies only to authorized clusters that actually have workers**.

Important: using `node.role==worker` **does not convert a manager into a worker**; it merely filters placement. For dedicated managers, combine node availability `Drain` on managers (per plan) with eligible `Active` workers.

### 7.3. Labels express intentional topology

On an authorized manager:

```bash
# Example only; do not apply blindly to real clusters.
docker node update --label-add zone=az1 worker-1
docker node update --label-add workload=web worker-1
```

A service can require:

```bash
docker service create \
  --name zone-demo \
  --constraint 'node.labels.workload==web' \
  --replicas 2 \
  alpine:3.21 sleep 86400
```

`node.labels.*` managed by managers/operators differs from engine labels or hostnames. If using labels for security-sensitive placement, **control who can edit labels**: anyone with manager access can alter workload distribution policies.

An unmet constraint leaves tasks pending even when workers are `Ready` with free CPU/RAM. Do not drop placement rules protecting data or residency just to hit replica counts; understand the policy rationale first.

### 7.4. Placement preferences guide distribution without replacing hard constraints

Swarm supports `spread` preferences on node labels, e.g.:

```bash
docker service create \
  --name spread-demo \
  --replicas 4 \
  --placement-pref 'spread=node.labels.zone' \
  alpine:3.21 sleep 86400
```

Intended meaning: try to spread replicas across zone groups if nodes carry the label and qualify. **A preference is a distribution hint**, not a guarantee of “exactly two replicas per zone” under all conditions. For strict residency or security boundaries, use hard constraints and verify scheduling capacity.

### 7.5. Resource reservations and limits serve different goals

A service can declare:

```bash
docker service create \
  --name resource-demo \
  --replicas 2 \
  --reserve-cpu 0.25 \
  --reserve-memory 64M \
  --limit-cpu 1 \
  --limit-memory 256M \
  alpine:3.21 sleep 86400
```

- **Reservation:** treated by the scheduler as resource capacity needed for placement; if advertised capacity is insufficient, tasks stay pending.
- **Limit:** cgroup/runtime cap enforced on the node while the task runs, depending on OS/kernel/Engine.
- A `Running` task does not prove the process won't hit the memory limit or OOM; inspect logs/metrics.
- A Swarm manager cannot conjure physical worker RAM; it chooses nodes based on reported capacity and policies.

### 7.6. Multiple replicas can land on a single node

Swarm does not imply host-level high availability by default. Setting `replicas=3` with only **one worker** can place all three tasks on that single worker (if settings allow). When that worker fails, all three go down together. True HA requires multiple failure domains, placement rules, adequate node counts, and proper health/load balancing.

**Replica count gives an app multiple instances, not an availability guarantee by itself.** Combine `--replicas-max-per-node`, placement preferences, and multiple nodes, then verify actual running task counts and locations.

## 8. Raft consensus and manager quorum: what happens when a manager fails?

### 8.1. Why do managers need consensus?

Multiple managers view service specs and membership. If two managers independently wrote conflicting desired-state versions, the cluster would deploy inconsistently. Swarm uses Raft consensus to elect a leader, agree on critical control-plane changes, and preserve consistent administrative state.

**Raft protects cluster state consistency**, not database files inside volumes or application HTTP sessions. It does not replace persistent data backups or application-level HA design.

### 8.2. Quorum is a majority of managers

With `N` manager nodes, quorum requires:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1.
\]

Examples:

| Number of managers | Quorum required | Max managers lost while keeping quorum |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

This models the count of **reachable/eligible managers** in quorum, not a zero-downtime guarantee when a node fails. Because quorum requires a strict majority, odd counts like 3 or 5 are usually more fault-tolerant per node than even counts. **More managers is not always better**: it increases consensus overhead, network requirements, and complexity.

### 8.3. What does losing quorum affect?

Consider a 3-manager cluster where two managers become unreachable or fail. The sole remaining manager lacks quorum. Effects include:

- The cluster cannot accept normal administrative changes like creating services, scaling, or updating specs or membership.
- Normal orchestration/reconciliation to replace tasks requiring manager consensus cannot proceed.
- **Task containers already running on nodes can continue operating** if workers/runtime/network stay healthy; applications do not automatically stop merely because the control plane lost quorum.
- If a node fails or a rollout is needed, the degraded control plane worsens service availability.
- Recovery requires restoring manager connectivity/quorum or executing a risky disaster recovery procedure; never run `--force-new-cluster` casually in production.

Quorum loss is a **control-plane incident**. The running data plane may keep working, while updates and full self-healing are blocked.

### 8.4. Leader failure vs. quorum loss

With three healthy managers, losing the leader does not automatically break quorum: the remaining two managers can elect a new leader. During election, some control-plane operations may briefly pause. If another manager also disconnects or the remaining count drops below quorum, a new leader cannot be elected normally.

Never equate “`MANAGER STATUS=Unavailable` on one manager” with total swarm quorum loss; check **how many managers remain reachable and whether a valid leader exists**.

### 8.5. Dedicated managers, failure-domain distribution, and recovery

Production reference design:

- Three or five managers based on HA requirements, spread across separate hosts/failure domains and trusted networks.
- Avoid deploying excessive managers or placing all managers on one physical host/disk/rack if single-point-of-failure protection is required.
- Manage certificates, join tokens, Raft encryption at rest/autolock, and backups per policy.
- Restrict workloads on managers when the control plane needs stable resources; `Drain` handles scheduling but does not replace isolation/security.
- Monitor leader changes, `Down` nodes, manager quorum risk, disk, and network latency.
- Maintain approved runbooks for manager promotion/demotion, replacing failed managers, and cluster recovery.

A single manager is **great for learning labs**, yet is a single point of failure for the control plane. Never cite a single-manager lab as proof of production HA.

## 9. Joining a swarm, changing roles, and maintaining node availability

### 9.1. Swarm initialization and join tokens

A Docker Engine initializes Swarm mode with `docker swarm init`, becoming the **first manager/leader** on success. New nodes join using the respective token:

- **Worker join token:** admits a node in the worker role.
- **Manager join token:** admits a node into the manager set; higher risk because the new node joins the control plane/Raft.

On an **authorized manager**, join instructions can be viewed (output includes tokens; keep secure):

```bash
# SENSITIVE: may print tokens; do not share in public logs or tickets.
docker swarm join-token worker
docker swarm join-token manager
```

Typical instructions include `docker swarm join --token <TOKEN> <MANAGER_ADDR>:2377`. Protect tokens like cluster enrollment credentials. Never commit tokens to Git repositories, Dockerfiles, public chats, or CI logs. In production, only authorized manager owners should issue manager tokens.

### 9.2. Promotion and demotion change role, not availability

Commands run on an authorized manager:

```bash
# Administrative syntax; do not run on production without a change plan.
docker node promote <EXISTING_WORKER_NODE>
docker node demote <EXISTING_MANAGER_NODE>

# Or update role as supported by Docker CLI:
docker node update --role manager <EXISTING_WORKER_NODE>
docker node update --role worker <EXISTING_MANAGER_NODE>
```

Promotion turns a worker into a manager, joining the control plane/Raft accordingly. Demotion reduces a manager to a worker and **can break quorum** if done at the wrong time. Do not confuse with `Drain`: demote alters consensus membership, whereas Drain alters where the scheduler places workloads.

When replacing a failed manager, preserve quorum before altering membership; do not act recklessly when only one reachable manager remains.

### 9.3. Changing availability for workload maintenance

```bash
# Manager example: stop accepting and relocate tasks off a real named node.
docker node update --availability drain <NODE_NAME_OR_ID>

# Block new placement while keeping running tasks:
docker node update --availability pause <NODE_NAME_OR_ID>

# Re-allow scheduler task placement:
docker node update --availability active <NODE_NAME_OR_ID>
```

All of these **mutate real cluster state**; they do not belong in read-only labs. Plan `Drain` carefully when services have only one replica or rely on node-local storage. After `Drain`, Swarm can create replacement tasks on other nodes, yet **does not automatically move database files in local volumes** and does not guarantee zero disruption.

### 9.4. Drain vs. leave/remove

- `docker node update --availability drain`: node **remains a swarm member**; role stays unchanged while orchestrated tasks stop/relocate.
- `docker swarm leave`: local Engine exits the swarm when allowed; impact on membership and services depends on role.
- `docker node rm`: administratively removes a node from the swarm list per conditions/policy.
- `docker node demote`: changes role manager→worker while remaining a member.
- `docker swarm leave --force`: can destroy manager state/quorum if misused; use only in completely fresh labs or approved recovery procedures.

Never use `leave --force` or `node rm --force` in production as a “quick fix for a Down node.” Verify role, quorum, task placement, data, and have rollback/backups ready.

### 9.5. Cluster network ports and security

A multi-host swarm requires proper connectivity between nodes, typically involving:

| Traffic | Common port | Purpose |
| --- | --- | --- |
| Manager control plane | TCP 2377 | Cluster management/join |
| Node communication | TCP/UDP 7946 | Node discovery/gossip |
| Overlay VXLAN data plane | UDP 4789 | Overlay network traffic |
| Published application ports | Per service spec | Ingress/host publication |
| Registry/proxy/DNS | Per infrastructure | Image pull, external dependencies |

These are standard Swarm mode ports, **not recommendations to expose to the public Internet**. Use private network firewalls, Swarm's TLS/mTLS, segmentation, and precise firewall rules for nodes. Note that port mappings, UDP encapsulation, and network modes can vary by platform and configuration.

**Do not treat join tokens as your sole security control.** Manager API access and host access require proper RBAC/authorization, scoped registry credentials, certificate rotation, and auditing.

## 10. Safe lab: one manager acting as worker, one service with multiple tasks

This lab intentionally uses **one fresh Docker Engine and a single swarm node**. You will verify directly that managers can run workload tasks, services represent desired state, increasing replicas spawns more tasks, and deleting the service removes its task containers. No published ports, secrets, or volume mounts are required.

### 10.1. Mandatory prerequisites

- Use a **dedicated lab VM/host not already in any swarm**; never use a Docker host running important workloads or a corporate cluster manager/worker.
- Have Docker Engine with Linux containers and a Docker CLI/Engine supporting Swarm mode, plus privileges to administer the lab Docker daemon.
- The machine can pull `alpine:3.21` from an approved registry (or a verified equivalent image); if offline, prepare the image via approved workflow rather than untrusted sources.
- Sufficient RAM/CPU/disk to run three small Alpine containers.
- If the Docker Engine has multiple interfaces, `docker swarm init` may require `--advertise-addr` pointing to **this lab machine's real private address**. Never copy an example IP that does not belong to the host.
- Do not change firewalls/ports on shared hosts. This single-node lab creates no published service ports.
- If `docker info` shows Swarm is already `active`, **stop the lab** and do not run `swarm init`/`leave` to start over.

**Important:** `docker swarm init` alters Docker Engine administrative state; it is not a read-only command. Labs must take place in an authorized disposable environment, not automated blindly when writing docs.

### 10.2. Check the Engine before creating a swarm

```bash
docker context show
docker version

docker info --format \
  'node={{.Name}} swarm_state={{.Swarm.LocalNodeState}}'
```

`swarm_state=inactive` (or equivalent Engine state) indicates the node is not in a swarm. If `active`, skip initialization and choose another lab Engine.

Capture extra Engine/root-filesystem info if needed for investigation:

```bash
docker info --format \
  'docker_root={{.DockerRootDir}} driver={{.Driver}}'
```

### 10.3. Initialize a single-node swarm

On the fresh lab host:

```bash
docker swarm init
```

If Docker reports it cannot automatically pick an advertise address due to multiple NICs, identify the real private IP of **this lab node**, then run:

```bash
# Replace <LAB_NODE_PRIVATE_IP> with the real address; never use the placeholder verbatim.
docker swarm init --advertise-addr <LAB_NODE_PRIVATE_IP>
```

Never choose localhost as an advertise address if other nodes will join over the network, as remote workers cannot reach the manager's loopback. In a single-node lab with no worker joins, a valid Engine-selected default interface suffices.

After init, Docker may print a join command and worker token. **Do not paste output containing tokens into public issues or tickets.** No join token is needed in this lab.

### 10.4. Inspect the manager node

```bash
docker node ls

docker node inspect self --pretty

docker info --format \
  'swarm_state={{.Swarm.LocalNodeState}} node_id={{.Swarm.NodeID}} control={{.Swarm.ControlAvailable}}'
```

Expected:

- `docker node ls` lists **one node**.
- Node role is `manager`, manager status is typically `Leader`.
- Default availability is typically `Active`.
- `ControlAvailable=true` confirms the Docker Engine has manager API capability in this lab.
- The node does not become a “worker role” merely because it is about to run workloads.

Note that output fields and formatting vary across Docker CLI versions. Some `docker info --format` fields depend on Engine support; if absent, inspect `docker info` and `docker node ls` directly.

### 10.5. Create a two-replica service

```bash
docker service create \
  --name swarm-role-lab \
  --replicas 2 \
  alpine:3.21 \
  sleep 86400
```

Explanation:

- `swarm-role-lab` is the **service name**, not a container name.
- `replicas 2` requests two task instances of the service.
- Image `alpine:3.21` and command `sleep 86400` create two lightweight containers accepting no HTTP requests and needing no host published ports.
- In a single-node swarm, the manager's availability is `Active`, so the scheduler places **both tasks on the manager node**.
- Running two containers on the same node does not make the lab high availability; losing the host loses both replicas.

Verify:

```bash
docker service ls

docker service inspect --pretty swarm-role-lab

docker service ps --no-trunc swarm-role-lab

docker node ls
```

Illustrative status table:

```text
NAME             MODE         REPLICAS  IMAGE
swarm-role-lab   replicated   2/2       alpine:3.21

SERVICE TASK       NODE        DESIRED STATE  CURRENT STATE
swarm-role-lab.1   lab-node    Running        Running
swarm-role-lab.2   lab-node    Running        Running
```

**This is illustrative, not live output.** `REPLICAS 2/2` is expected after image pull and startup complete. If tasks are pending/rejected, check `docker service ps --no-trunc swarm-role-lab` for causes rather than tweaking permissions or deleting images arbitrarily.

### 10.6. Compare task IDs with container IDs on the same node

In a single-node lab, the CLI also talks to the Docker Engine executing the tasks, so you can list containers:

```bash
docker ps \
  --filter 'label=com.docker.swarm.service.name=swarm-role-lab'
```

Grab a real container ID from the output and compare with `docker service ps`:

- `docker service ps` describes task identity, slot, desired/current state, and node.
- `docker ps` describes runtime container instances, process status, labels, and image.
- One service ID can correspond to many task IDs, each with its own container ID.
- Across scales, restarts, or rescheduling, task/container IDs can change while the service name stays constant.

Inspect lab container labels if desired:

```bash
# Replace TEN_LAB_CONTAINER_ID with an ID from docker ps.
docker inspect --format '{{json .Config.Labels}}' \
  TEN_LAB_CONTAINER_ID
```

Swarm-applied labels help correlate `com.docker.swarm.service.name`, task ID, and node metadata depending on Engine version. Never assume a container shown by `docker ps` on a manager represents tasks across **all workers** in a multi-node cluster; `docker ps` only displays containers on the queried Engine.

### 10.7. Scale the service and observe desired-state reconciliation

On the lab manager:

```bash
docker service scale swarm-role-lab=3

docker service ls
docker service ps --no-trunc swarm-role-lab
```

With sufficient resources, expect `REPLICAS 3/3` with three Running tasks on the manager node. A new container is created, while manager role and availability **remain unchanged**.

Scale down:

```bash
docker service scale swarm-role-lab=1

docker service ls
docker service ps swarm-role-lab
```

Expect `REPLICAS 1/1` after reconciliation finishes. `service ps` may still show shutdown task history, so never count total rows to determine Running replicas.

**Core observation:** No manual `docker run` was needed for the third copy, nor manual `docker rm` when scaling down. The manager reads the **new desired replicas** and dispatches task changes to the Engine.

### 10.8. Why not Drain the node in a single-node lab?

Setting the sole lab manager's availability to `Drain` leaves zero `Active` nodes to run workloads. The service drops to `0/1` or tasks stay pending. This behavior is worth understanding, yet it disrupts applications; in an introductory lab **it is unnecessary**, avoiding a habit of draining a sole node without assessing capacity.

Reason through it directly:

```text
Single node: manager + Ready + Active
Service desired: replicas=1
=> task has a node to run on

Single node: manager + Ready + Drain
Service desired: replicas=1
=> manager still administers, but no Active node exists for tasks
=> service cannot reach 1/1 until an eligible node exists or availability changes
```

If practicing `Drain` in a separate lab, ensure **at least one other eligible worker** exists or accept controlled downtime with a recovery command `docker node update --availability active ...`. Never put `Drain` into production pipelines without a change plan.

### 10.9. Scoped lab cleanup and exiting Swarm mode

Once results are recorded:

```bash
# Remove only the lab service you created; never delete other services.
docker service rm swarm-role-lab

docker service ls
docker node ls
```

If this truly is a **fresh disposable Engine** on which you just ran `docker swarm init`, verify no other services, stacks, or member nodes need preserving. Only then can you leave Swarm mode:

```bash
# Only on a single-node disposable lab you created;
# NEVER run on a production manager or existing cluster.
docker swarm leave --force
```

For a sole manager, Docker normally requires `--force` to leave the swarm; misusing it can destroy membership/control-plane state. Never “clean up” with `docker system prune`/`volume prune` or wipe all images on the daemon. The Alpine image may be shared by other workloads.

If you do not have permission to alter Engine state, skip the hands-on execution and study the illustrative outputs; never run labs on production just to learn node roles.

## 11. Real-world operations: node maintenance, service updates, and rollbacks

### 11.1. Distinct impacts of operational commands

| Action | What changes? | Impact to verify |
| --- | --- | --- |
| `docker service scale` | Replicas in desired state | Tasks added/removed, capacity and traffic |
| `docker service update --image` | Service image/spec | Rolling update/task replacement, health, rollback |
| `docker node update --availability drain` | Node eligibility for workloads | Tasks stopped/moved; data and downtime risk |
| `docker node promote/demote` | Raft manager/worker role | Control-plane membership, quorum, admin privileges |
| `docker swarm leave` | Engine membership | Cluster availability, node removal/data plane |
| `docker node update --label-add` | Node metadata used in scheduling | Affected service constraints/preferences |

Never substitute a generic `docker restart` for these commands. Each command targets a **different object layer**.

### 11.2. Maintaining a worker with running replicas

Outline runbook:

1. Capture `docker node ls` and `docker node ps <NODE>` to identify tasks currently running on the target node.
2. Check replica counts, placement constraints/resources, local volumes, and traffic: are eligible target nodes available with capacity?
3. Verify backups/replication for stateful services; `Drain` does not move local data.
4. Announce downtime/traffic impact per policy.
5. Only after approval, run `docker node update --availability drain <NODE>` on a manager.
6. Monitor `docker service ps`, service health, network/ingress, and application SLOs.
7. Perform controlled host/Engine maintenance.
8. Return the node to `Active` once ready; **do not assume displaced tasks automatically return** to the old node immediately.
9. Verify actual distribution, resources, volume access, and logs/metrics; close the change record.

The last point is crucial: **Swarm does not automatically rebalance all replicas back onto a newly Active node just to make distribution look tidy.** The scheduler primarily acts on desired state and placement events; rebalancing intentionally may require a controlled service update/rollout.

### 11.3. Manager maintenance and quorum

Before maintaining a manager:

- Count remaining managers and verify quorum after the node goes temporarily offline.
- Check `docker node ls`: which node is leader, reachable, and unavailable?
- Plan never to take multiple managers offline simultaneously beyond fault tolerance.
- Verify Raft state backup/recovery procedures and unlock keys if Swarm autolock is enabled.
- Consider draining manager workloads (if running apps) **separately** from stopping the manager daemon.
- Proceed only with rollback/recovery conditions met and approval granted.

Example: in a 3-manager swarm, stopping one manager for maintenance keeps 2/3 quorum; stopping two managers simultaneously breaks quorum. **Draining a manager is not the same as stopping it**, so counting “drained managers” does not directly reflect quorum.

### 11.4. Update policies and service rollback

Service image updates should specify concurrency, delay, order, and failure behavior. Illustrative **syntax for a managed service**:

```bash
docker service update \
  --image registry.example.com/team/api:2.0.0 \
  --update-parallelism 1 \
  --update-delay 10s \
  --update-failure-action rollback \
  example-api
```

Key takeaways:

- Service managers create replacement tasks per update policy; they do not patch bytes inside old containers in place.
- `--update-parallelism 1` limits simultaneous task updates to contain blast radius.
- `--update-delay` inserts a wait between batches.
- `--update-failure-action rollback` invokes the failure policy when configured monitor/failure conditions trigger; it does not catch every business bug.
- Healthchecks, error-rate monitoring, smoke tests, and alerts remain essential.
- Tags can be overwritten; record approved image digests for reliable rollback.

Depending on image/app, `start-first` vs. `stop-first` update orders affect resources and port binding. With host-mode published ports, running two overlapping tasks on one node can cause port conflicts. Never enable `start-first` unconditionally.

### 11.5. Inspect service and tasks before declaring an update successful

```bash
docker service ls

docker service inspect --pretty example-api

docker service ps --no-trunc example-api
```

Check:

- Desired replicas vs. actual Running count.
- Image reference/digest tasks are actually running.
- Whether new tasks report `Rejected`/`Failed` due to image pull, platform, permissions, or networking.
- Update state/message from service inspect.
- Application readiness/health, SLOs, and external dependency metrics.

CLI success from `docker service update` does not prove the entire rollout finished or all requests succeed; watch reconciliation and run smoke tests.

### 11.6. Docker Compose vs. Docker Stack deployment

In Swarm, a declarative service file can be deployed with:

```bash
# Illustrative; stack.yml and images must be prepared beforehand.
docker stack deploy -c stack.yml demoapp
```

`docker stack deploy` creates Swarm services, networks, configs, and volumes per stack deployment capabilities. It is **not equivalent** to `docker compose up` running containers on one Engine; many Compose spec fields have different support in stack deployments, and `build` is not executed by `stack deploy` as a CI build step.

In a multi-node swarm, workers must **pull built/pushed images from a managed registry**. An image stored only locally on a manager does not guarantee workers have it. In CI/CD, build/test/push images first, then deploy by version/digest per release policy.

### 11.7. Never use `stack rm` to clean up one stray service

`docker stack rm demoapp` deletes all Swarm services/networks belonging to the stack; `docker service rm example-api` targets only one service. Both destroy runtime resources and can cause outages. Persistent data/volumes also require separate ownership and backup review.

During an incident, **never delete an entire stack** to fix one pending replica before collecting logs/task history and identifying root cause.

## 12. Networking, service discovery, ingress, and data when tasks move nodes

### 12.1. A service is more than replicas: endpoints and networks matter

A Swarm service can attach to an **overlay network**, allowing tasks across different Docker Engines to communicate within a Swarm-managed network space. Docker provides service discovery so apps locate logical services rather than hardcoding ephemeral task IPs or container IDs.

```mermaid
flowchart LR
    Client["Client request"] --> Ingress["Published port / ingress\non Swarm nodes"]
    Ingress --> VIP["Service endpoint\nVIP/routing"]
    VIP --> A["Task api.1\nworker-1"]
    VIP --> B["Task api.2\nworker-2"]
    VIP --> C["Task api.3\nmanager-1 Active"]
    DB["Service db\non overlay network"] <--> A
    DB <--> B
    DB <--> C
```

This diagram is **conceptual** and does not depict every packet or route. Overlay traffic, service VIPs, routing mesh, and IPVS/network implementation depend on mode, driver, and platform. Distinguish:

- **Service name:** logical identifier internal clients resolve/route to on the shared network.
- **Task IP:** address of a task/container; can change after rescheduling.
- **VIP (Virtual IP):** logical endpoint typically used in `vip` mode to balance requests across healthy tasks.
- **DNSRR:** `dnsrr` endpoint mode returning multiple task addresses for client/upstream load balancers to pick; not the same as VIP.
- **Published port:** how clients outside the overlay reach a service, distinct from the port the app listens on inside the container.

### 12.2. Publishing ports via the ingress routing mesh

**Illustrative example only**, do not run on production:

```bash
docker service create \
  --name web-demo \
  --replicas 3 \
  --publish published=18088,target=80,protocol=tcp,mode=ingress \
  nginx:alpine
```

With the ingress routing mesh, published ports can be accepted across eligible Swarm nodes, **including nodes not running a web task**, and forwarded to a task. That is why **a worker can accept connections on a published service port even without hosting the target task**.

Security notes:

- Unlike `docker run -p 127.0.0.1:...` on one host, published Swarm ingress ports are usually **cluster-wide**. Do not assume loopback-only binding.
- Enforce clear firewall/ingress policies allowing only legitimate sources; this example **is not part of the port-less lab in Section 10**.
- The routing mesh does not supply application authentication or TLS; reverse proxies/load balancers and certificates may be needed.
- Overlay networking does not imply replicated storage or remove sticky-session concerns.

### 12.3. Host publish mode vs. ingress mode

If a service publishes a port with `mode=host`, the port opens only on nodes **directly running a task** per host-mode semantics, bypassing the ingress routing mesh. This affects upstream load balancers and per-node replica limits.

Structure example:

```bash
docker service create \
  --name web-host-demo \
  --publish published=18089,target=80,mode=host \
  --replicas 2 \
  nginx:alpine
```

If replicas attempt to bind the same fixed host port on one node, placement cannot co-locate multiple tasks there due to port conflicts. To control external LBs and availability, design node capacity, publish modes, and health checks properly.

**Do not** assume a 3-replica service yields three different host addresses without inspecting actual task placement.

### 12.4. Internal service discovery does not replace readiness

A service name can resolve and a task can be `Running` while the app is not yet ready: database migrations, cache warmup, or TLS handshakes may still be running. Swarm task status and healthchecks cover only one layer. Test business logic, error rates, latency, and dependency readiness; account for failure windows and connection draining at ingress/LBs.

### 12.5. Named/local volumes when a task moves nodes

Suppose `db` runs one replica using local volume `db-data` on `worker-1`. `worker-1` is drained; the scheduler creates a new task on `worker-2`. **The local volume driver does not copy data from `worker-1` to `worker-2`.** On `worker-2`, a volume with the same name may be empty or contain completely different data; the app may boot a fresh database, causing an **apparent data-loss incident**.

```text
Before Drain:
  worker-1: db task + local volume db-data (real data)
  worker-2: no db task

After Drain:
  worker-1: task stopped; old volume may remain on disk
  worker-2: replacement db task + local volume db-data on worker-2
            (DOES NOT automatically receive bytes from worker-1)
```

This is one of the biggest pitfalls of confusing “Swarm self-heals” with “Swarm replicates stateful storage.” Architectural requirements include:

- Managed external/cluster storage matching latency, consistency, and backup needs.
- Database/application-layer replication, tested leader failover, and data migrations.
- Placement constraints pinning data-local nodes when needed, recognizing the availability trade-off.
- Verified backup/restore procedures prior to maintenance.
- Controlled host filesystem/volume-driver permissions on every worker.

Never drain a node hosting a critical stateful service just because manager quorum exists or replicas > 1. **Manager quorum** does not keep **database replica data** consistent.

### 12.6. Networks and volumes are task placement dependencies

A worker can be `Ready`/`Active` yet tasks still fail if:

- Registry images fail to pull due to token/CA/network or platform mismatch.
- Overlay VXLAN/gossip ports between nodes are blocked.
- The node lacks the required volume plugin/driver.
- Bind mount source paths are missing or have wrong ownership/SELinux labels.
- Services require secrets/configs that cannot be mounted per policy.
- App healthchecks or commands fail after container creation.

Therefore triage must follow service spec → task/node assignment → image/network/mount availability → process/health, never relying solely on a `Ready` column.

## 13. Security of managers, workers, services, and the entire control plane

### 13.1. The highest administrative boundary sits at managers

In Swarm mode, managers can alter cluster desired state, create/move workloads, and manage secrets/configs. Users or CI with manager Docker daemon permissions hold broad power over the cluster; mounting the Docker socket into a service container **is not mere log-reading access**.

Essential controls:

- Restrict Docker API, SSH, and host logins on managers.
- Use secure transport/mTLS, certificate lifecycle management, and strict network policies.
- Never expose an unauthenticated Docker daemon API to public networks.
- Never paste manager join tokens into public docs or images.
- Review update/service/stack/node commands with auditing and approvals.
- Protect Raft data, manage backup/unlock recovery, and verify host/volume permissions.

A `Drain`ed manager still retains control-plane privileges. Saying “the manager is Drained so it poses no security risk” is false.

### 13.2. Join tokens, certificates, and node identity

Swarm includes a CA and node TLS when deployed per Engine standards. **A join token is an enrollment credential**; especially the manager token lets a new node request admission into the control plane if network/CA trust allows.

Minimum safeguards:

- Deliver tokens only to systems that genuinely need to join, over secure channels.
- Rotate tokens if leakage is suspected or per lifecycle policy.
- Monitor node membership and manager counts after every join.
- Control certificate rotation and maintain a hostname/node identity inventory.
- Never treat TLS and tokens as substitutes for host hardening, firewalls, and operator authorization.

You can run `docker swarm join-token --rotate worker` (or `manager`) on supported systems **when approved**, but this **changes the cluster token** and can break automated joins. Never run it out of curiosity in production.

### 13.3. Secrets, configs, and Raft state

Swarm supports secret/config objects to deliver configuration data to authorized tasks per service spec:

- **Secrets:** for sensitive data, encrypted/managed in Swarm manager state, delivered only to needed nodes/tasks, and mounted securely per Docker support.
- **Configs:** for non-sensitive configuration, never to be used as a secret store.
- **Environment variables:** convenient but prone to leaking via metadata/logs if used for credentials; avoid putting tokens/passwords in service args or images.

Manager backups and Raft stores hold sensitive cluster data and need dedicated protection policies. Avoid dumping raw `docker service inspect` or config outputs to unauthorized channels; outputs may reveal image refs, commands, URLs, or env variables.

If enabling **Swarm autolock**, follow an approved runbook and store the unlock key safely before changing settings. Never enable autolock impulsively on a production manager and lose the key needed after reboot.

### 13.4. Workers can be an attack entry point

Workers execute untrusted images/containers. A compromised worker can endanger tasks, secrets, and reachable endpoints even without holding the manager role. Enforce:

- Image provenance, scanning, digest pinning, and controlled registry access.
- Non-root users, minimal capabilities, seccomp/LSM, and read-only filesystems where suitable.
- Secrets granted strictly to services needing them; no broad Docker socket mounts.
- Network segmentation and overlay encryption per threat model.
- CPU/RAM/PID limits, logging, and node patching.
- Never blindly trust a node just because it is `Ready` or joined with a token.

**Manager/worker are orchestration roles**, not security assurance badges for an application container. Every service still requires runtime permission, data-access, and network-flow reviews.

### 13.5. Node labels can govern data residency zones

Placement via `node.labels.zone`/`node.labels.sensitivity` can protect residency or tier workloads. Because managers can edit labels and service constraints, admission controls and change approvals matter far more than documenting labels on paper.

For regulated data, verify that tasks actually landed on compliant nodes—not just that YAML/CLI contains a placement constraint. Record node/task IDs, image digests, and runtime evidence at deploy time.

### 13.6. Service rollback must account for both image and state

Rolling back to an older image digest can fail if a database has already migrated to a new schema. Swarm service rollback reverts **deployment specs/tasks**, not DB volumes or external API side effects.

A controlled process requires:

1. Recording old/new image digests, service specs, and rollout metadata.
2. Using health/readiness/SLOs to judge success.
3. Backward-compatible migrations or tested backup/restore plans.
4. Confirming the registry still retains the rollback image digest and all workers can pull it.
5. Verifying data paths, secrets/config versions, and network policies after rollback.

## 14. Three-tier Swarm diagnostics: manager → node → task/service

### 14.1. Six-step runbook

**Step 1 — Verify Docker Engine and administrative privileges.**

```bash
docker context show
docker info --format \
  'swarm={{.Swarm.LocalNodeState}} manager={{.Swarm.ControlAvailable}}'
docker node ls
```

`docker node ls` must run via a **manager**; if targeting a worker, manager-only commands will fail accordingly. Never assume a worker is broken just because the CLI on that worker refuses swarm administration.

**Step 2 — Classify control-plane vs. data-plane incidents.**

- No leader/quorum on managers → **control-plane** emergency; hold updates/scaling.
- Node `Down`/`Drain` or network partition → capacity/availability/communication issue.
- Service `2/4` with tasks `Rejected`/`Pending` → placement, registry, mounts, constraints, or process failure.
- Service `4/4` while users hit HTTP 500 → check app health/readiness/dependencies, ingress/logs/metrics.

**Step 3 — Read service spec and task history.**

```bash
docker service ls
docker service inspect --pretty TEN_SERVICE
docker service ps --no-trunc TEN_SERVICE
```

Do not look solely at replica counts; `Error`/`Current State` and node names are where investigation begins.

**Step 4 — Inspect nodes and placement.**

```bash
docker node ls
docker node inspect --pretty TEN_NODE
docker node ps TEN_NODE
```

Examine role/status/availability/manager status, node labels, resources, and service constraints. A `Drain` node can still be a reachable manager, and a `Ready` worker can lack resources.

**Step 5 — Collect evidence from the executing node and application.**

Depending on permissions and logging driver:

```bash
docker service logs --timestamps --tail 100 TEN_SERVICE
```

`docker service logs` depends on logging driver support (typically `json-file` or `journald` when compatible); for remote logging drivers or external collectors, check the corresponding backend. Stopped tasks or removed containers may no longer retain local logs.

To locate a container ID on the **executing node**, point Docker CLI at that authorized node/daemon and run `docker ps`/`docker inspect`/`docker logs` for the container ID. Never run `docker ps` on a manager assuming it shows containers across all workers.

**Step 6 — Fix the true root cause and verify end-to-end.**

Examples: insufficient resources → add capacity or adjust reservations reasonably; image pull errors → fix registry/auth/digest; unmet constraints → review labels/node pools; stateful volume issues → handle storage/backups instead of draining blindly; lost quorum → follow manager recovery runbooks instead of futile service updates.

After remediation, check manager quorum, task Running state, node placement, health/end-to-end requests, error rates, rollback artifacts, and data. Record timestamps, node/service/task IDs, and changes made.

### 14.2. Common symptom-to-cause table

| Symptom | Likely explanation | Proper verification step |
| --- | --- | --- |
| `docker node ls` throws manager-only error | CLI targeting worker or non-Swarm Engine | `docker context show`, `docker info`, manager access |
| Node shows `Role=manager` and `Availability=Drain` | Manager still administers; workloads evacuated | `MANAGER STATUS`, `docker service ps` |
| Node `Ready` yet service pending | Unmet constraints/resources/ports/image/storage | Service/task errors + node labels/resources |
| Service `0/3` on single manager | Manager is `Drain` or image/task fails | `docker node ls`, `service ps --no-trunc` |
| Worker `Down` while task containers still respond | Network partition/manager lost contact; app keeps running | Manager tasks + worker local Docker/logs/traffic |
| Manager leader lost while service stays up | Control-plane election/quorum; data plane still running | Manager count/leader/quorum, SLO |
| Two of three managers lost | Insufficient quorum for normal management | Restore connectivity/managers per runbook |
| Replicas `3/3` on one node | Replicated mode does not spread across hosts automatically | `docker service ps` + placement policies |
| Global service missing task on Drained manager | Node ineligible, constraints, or mode | `docker node ls`, service mode/constraints |
| `docker service scale` succeeds but replicas don't rise | Pending tasks cannot schedule/start | `service ps --no-trunc`, capacity/constraints |
| Task container stopped and new container appears | Manager reconciliation spawned replacement task | Service/task IDs, restart/update policy |
| Worker cannot pull private image | Registry auth/digest/platform/CA/network | Task error, registry/pull access, platform |
| Image exists locally on manager, worker says not found | Workers must pull from a reachable source | Registry artifacts and digest availability |
| App accesses DB volume on another worker and sees empty data | Local volume does not migrate with task | Volume driver/node placement, backup/replication |
| Published port reachable on node without task | Ingress routing mesh | `--publish` mode, task placement, firewall |
| `mode=host` port bind conflict | Multiple tasks needing same fixed host port on node | Task errors, service publish mode/placement |
| `service logs` shows no output | Unsupported logging driver/retention or no stdout | Logging driver/collector, worker logs |
| New rollout reports success yet HTTP 500 spikes | Running task does not guarantee healthy app | Health/readiness/SLO, traces, dependency logs |
| New manager join makes manager count even | Suboptimal quorum fault tolerance for node count | Manager inventory/quorum planning |
| Wrong manager demoted, breaking quorum | Membership drop exceeded fault tolerance | Manager quorum runbook, approvals |
| `node update --availability active` does not pull tasks back | Swarm does not automatically rebalance tasks to newly Active nodes | `service ps`, planned rollout if genuinely needed |
| Manager token shared in ticket | Enrollment credential leaked | Security incident/token rotation per policy |

### 14.3. Do not conflate task state with healthy service state

A `Running` container process returning 503 can still show full replicas in `docker service ls`. Conversely, a `Pending` task shows desired state is unmet, which might stem from a hard constraint protecting data—**never delete constraints** without owner approval.

Combine multiple signals:

- Manager desired state: `docker service inspect`.
- Task reality: `docker service ps` and container runtime state.
- Node eligibility: `docker node ls`/`node inspect`.
- Data path: volumes, mounts, registry images, overlay/ingress.
- Application quality: health endpoints, error rates, latency, queue depth, and user experience.

### 14.4. Sample incident report

```text
Environment: staging
Swarm managers: 3; reachable: 2; leader: yes
Affected node: worker-2 / node-ID <ID>
Node status/availability: Down / Active
Service: api; desired replicas: 4; observed: 3/4
Task error: image pull auth failed on replacement
Image: registry.example.com/team/api@sha256:<DIGEST>
Evidence: service ps --no-trunc, node inspect, registry auth logs
Suspected root cause: invalid worker registry credential/access
Remediation: updated registry auth distribution per policy
Verification: replicas 4/4, health OK, p95/errors back to baseline
Rollback: previous digest retained and pull-verified
```

This template **is not real data**. Never include join tokens, private keys, registry passwords, or full service environments in public reports. When evidence is insufficient to prove root cause, explicitly record “undetermined” and list hypotheses to test next.

## 15. Self-check scenarios, exercises, and Swarm operations checklist

### 15.1. Scenario A — Drained manager still serving as leader

A swarm has three managers. `manager-1` shows `Ready / Drain / Leader`, while the other two show `Ready / Active / Reachable`. An operator claims: “Draining removed `manager-1` from consensus, so only two managers remain.”

**Task:** Refute this by distinguishing role, availability, and manager status. What in `docker node ls` shows whether `manager-1` is still leader? What does `Drain` affect regarding task placement vs. Raft quorum? If the operator wants to demote `manager-1`, what must be checked first?

**Hint:** Drain only governs workload task scheduling; it does not demote a node from Raft.

### 15.2. Scenario B — Ready workers yet Pending service

Service `api` requests four replicas with constraint `node.labels.zone==az2`. The cluster has three Ready/Active workers, none labeled `zone=az2`.

**Task:** Why is `Ready/Active` insufficient? Where do you inspect `docker service ps --no-trunc`, service constraints, and node labels? Should you remove the constraint immediately to reach `4/4`? If the zone rule enforces data compliance, what is the proper fix?

**Hint:** Lacking eligible nodes does not mean the manager is broken; add properly zoned/labeled nodes with approval.

### 15.3. Scenario C — Two replicas, yet losing one host loses both

Service `web` has `replicas=2`, and both tasks land on `worker-1`. The cluster also has `worker-2`, but lacks a spread policy and has constraints/resources favoring `worker-1`.

**Task:** Do two replicas guarantee host-level HA here? Inspect `service ps` and node topology; evaluate `replicas-max-per-node`, placement preferences, reserved resources, multiple failure domains, and load balancing. If tasks fail on `worker-1`, what will the manager do and what must hold for replacements?

### 15.4. Scenario D — Quorum lost while HTTP still works

A 3-manager swarm loses connectivity to two managers. Web tasks continue returning HTTP 200 on surviving nodes. An operator runs `docker service scale` and hits a control-plane error.

**Task:** Distinguish the running data plane from a control plane lacking quorum. Why does HTTP 200 not mean the service can be updated? How should managers/connectivity be restored per runbook instead of running `--force-new-cluster` unprompted?

### 15.5. Scenario E — Image built on manager, workers fail to run

A new image was built only with `docker build -t local/api:2.0 .` on the manager. The service places three replicas on workers; tasks report `No such image` or pull failures.

**Task:** Explain why the service spec does not ship image bytes from manager to every worker. Design a build/test/push pipeline to a registry reachable by workers, recording image digests and verifying platform/tag/auth/CA/network on workers. Compare with local Compose.

### 15.6. Scenario F — Draining a database node causes “data loss”

A single-replica database service uses a local named volume on `worker-1`. `worker-1` is drained; the new `db` task schedules on `worker-2` and returns empty data.

**Task:** Explain the difference between task rescheduling and data replication. Were the files on `worker-1` actually deleted? What mechanisms are needed for real database HA (replication, external storage, migrations, backup/restore, placement)?

### 15.7. Scenario G — Global service does not run on a manager

A `global`-mode log collector service has constraint `node.role==worker`. The cluster has two workers and two managers; the collector runs only two tasks.

**Task:** Is this a bug or per spec? Why does global mode + role constraint run one task per **eligible worker** rather than every node? If the collector needs to monitor managers, should you casually bind-mount the manager Docker socket into the service?

### 15.8. Scenario H — Manager token leaked

An engineer pastes the full output of `docker swarm join-token manager` into a public issue. There are no signs of an unauthorized node joining yet.

**Task:** Why is this still a security incident? How should you restrict issuance permissions, rotate tokens per policy, audit membership/certificates/logs, and fix secret-handling processes? Never rely on network token encryption alone to defend the manager API.

### 15.9. Scenario I — Service 3/3 yet API returns 30% HTTP 500s

`docker service ls` displays `web 3/3`; an operator closes the incident as resolved. App metrics show one task failing auth dependency calls and returning 500s.

**Task:** Distinguish Task Running, healthchecks, and request-level SLOs. How do you use `docker service ps`, task/node logs, HTTP smoke tests, error-rate metrics, and dependency audits? Why is counting replicas insufficient for production release sign-off?

### 15.10. Scenario J — Node returns to Active, workloads don't come back

After maintenance, `worker-3` switches from `Drain` to `Active`. Tasks moved to `worker-1/2` do not automatically move back to `worker-3`.

**Task:** Is this a scheduler bug? Why doesn't Swarm force automatic rebalancing to the old node once desired replicas are already met? If redistribution is desired, how should rollout/placement policies, app availability, and data risks be evaluated?

### 15.11. Scenario K — Host publishing causes port conflicts

Service `web` publishes fixed host-mode port 18089, requests three replicas, yet only two eligible workers exist. The scheduler reports one task cannot start because the port is already in use.

**Task:** Explain `mode=host` vs. the ingress routing mesh. How must node counts, port publishing mode, replicas-per-node, or external LBs be adjusted? Why can increasing replicas without considering port occupancy create Pending tasks?

### 15.12. Scenario L — Image rollback succeeds, data rollback fails

Swarm automatically rolls back a service image from `api:2.0` to `api:1.9` after health failures, but `api:2.0`'s migration already altered the database schema. `api:1.9` cannot read the new data.

**Task:** Why does service rollback not equal data rollback? Design backward-compatible migrations, backup/restore plans, release coordination, canary/rollout health gates, and image digest records.

### 15.13. Review questions

1. How does Swarm mode differ from `docker compose up` on one Engine regarding orchestration?
2. Why are “node” and “worker” not synonymous?
3. Can a manager run workload tasks by default?
4. Does a `Drain`ed leader manager remain in the control plane?
5. How does node role differ from node availability?
6. Does node status `Ready` guarantee apps are healthy?
7. How do `Pause` and `Drain` treat running tasks differently?
8. Does `docker node ls` normally execute via a manager or a worker?
9. Does `MANAGER STATUS=Reachable` mean the node is a worker?
10. How does a service differ from a task and a container?
11. Can `replicas=3` place three tasks on the same node?
12. When a task fails, are its task ID/container ID reused?
13. How does `docker service scale` change desired state?
14. When a task container receives `docker stop`, how may the manager react?
15. How does a global service choose task counts compared to a replicated service?
16. What do the scheduler's constraints, preferences, and reservations control?
17. Who must manage `node.labels.zone` for it to be trustworthy?
18. Why might a `Ready/Active` worker still be ineligible?
19. With three managers, what is the quorum and how many manager failures are tolerated?
20. Why do four managers not tolerate more failures than three managers under majority quorum?
21. When quorum is lost, do running containers necessarily stop immediately?
22. Does leader failure always mean cluster quorum is lost?
23. How does `docker node demote` differ from `docker node update --availability drain`?
24. Why should you not `Drain` the sole node in a single-node cluster serving production?
25. Do manager join tokens and worker join tokens carry the same privilege scope?
26. Does every worker automatically receive Dockerfile sources/local images from a manager?
27. Can the ingress routing mesh serve clients connecting to a node without a local target task?
28. How does published port `mode=host` differ from `mode=ingress`?
29. Why do DNS/VIP not prove database state is shared?
30. Do local-driver named volumes transfer automatically when a task reschedules to another node?
31. Does `docker service logs` depend on the logging driver?
32. Does a service showing `3/3` prove every request succeeds?
33. Does `docker stack deploy` build images from Dockerfiles like CI?
34. When a worker loses manager connectivity, can local task containers keep running?
35. Beyond a `service update` zero exit code, what evidence proves a rollout succeeded?

### 15.14. Swarm pre-deployment design checklist

**Control plane and membership**

- [ ] Identify Docker Engine/Swarm versions, node identities, and each node's role.
- [ ] Size managers/quorum for failure domains; never co-locate all managers on shared risks.
- [ ] Identify leader, reachable/unavailable managers, and quorum-loss recovery plans.
- [ ] Protect manager access, join tokens, certificates/CA, firewalls, and Raft state backups.
- [ ] Define manager replacement/promotion/demotion procedures without exceeding quorum tolerance.
- [ ] Review manager workload scheduling/`Drain` per resource isolation and policy.

**Scheduling and workloads**

- [ ] Define explicit replicated/global mode, desired replicas, and capacity limits per service.
- [ ] Confirm `Active/Pause/Drain` node availability per maintenance schedule.
- [ ] Align placement constraints/labels/preferences with region/zone/data-security requirements.
- [ ] Verify reservations/limits, image OS/architecture, and registry pull capability.
- [ ] Never rely solely on replica count to claim host-level HA or healthy apps.
- [ ] Establish health/readiness/smoke tests, update policies, and rollback plans.
- [ ] Collect task history/logs and node placement for diagnostics.

**Networking and storage**

- [ ] Align overlay/ingress ports, TLS, and private network firewalls with policy.
- [ ] Distinguish service VIP/DNSRR, task IPs, and published service ports.
- [ ] Choose ingress vs. host publish mode based on load balancers and port occupancy.
- [ ] Ensure persistent volumes have proper replication/backup/data locality; never rely on Swarm rescheduling to move data.
- [ ] Grant secrets/configs only to needed services; never bake credentials into images.
- [ ] Monitor network loss/partitions, disk pressure, image pull latency, and volume driver availability.

### 15.15. Operations and incident response checklist

- [ ] Confirm the right Docker context and run manager-only commands on an authorized manager.
- [ ] Record service name/ID, desired/observed replicas, task IDs, container IDs, node IDs, and timestamps.
- [ ] When pending/rejected, inspect `docker service ps --no-trunc` before altering replicas.
- [ ] On Node Down, inspect connectivity, host/agent/daemon, and task placement on both manager and node.
- [ ] When a manager is unavailable, assess quorum before altering membership.
- [ ] Before Drain, verify destination capacity and data durability on the source node.
- [ ] Never assume returning to `Active` after Drain will automatically rebalance all services.
- [ ] On updates, verify image digests, rollout policy, health, and rollback readiness.
- [ ] With stacks, never use `stack rm` to fix an unexplained failing task.
- [ ] For logs, understand logging-driver/retention limits and per-worker log locations.
- [ ] Track app SLOs/metrics; never treat `service ls REPLICAS 3/3` as end-to-end verification.
- [ ] Never expose join tokens, private keys, Docker sockets, or environment secrets.
- [ ] Record remediation results and verify service, data, and security posture.

### 15.16. First-command decision table

| Question | Starting command/source | What to read next? |
| --- | --- | --- |
| Is this Engine in a swarm? | `docker info` | `Swarm.LocalNodeState`, `ControlAvailable` |
| Who is manager/worker/leader? | `docker node ls` | `docker node inspect`, quorum |
| Does a node accept workloads? | `docker node ls` availability | `docker node ps` and constraints |
| How many replicas does a service want? | `docker service ls` / `inspect` | Mode, replicas, update policy |
| Where are tasks running? | `docker service ps --no-trunc` | Node, current/desired state, error |
| Which service containers are on a worker? | `docker ps` on **that worker** | `docker inspect`, logs, process metrics |
| Why are tasks Pending? | `service ps --no-trunc` | Constraints, node status, resources, image/registry |
| Why won't the control plane update? | `docker node ls`/quorum telemetry | Manager connectivity and leader state |
| Safe to Drain a node for maintenance? | `docker node ps <NODE>` | Stateful data, capacity, quorum, change plan |
| Which tasks receive published-port traffic? | Service publish mode and `service ps` | Ingress/host routing, logs, proxy |
| Did the image really update? | `docker service inspect` + `service ps` | Image digest, rollout, smoke tests |
| Is the app meeting its SLO? | Health/metrics/traces | Dependency availability and user transactions |

**Remember:** In Docker Swarm, **managers decide and maintain desired state**, **workers execute tasks**, **nodes are Docker Engines with distinct roles and availability**, and a **service is a logical declaration spawning replaceable tasks/containers**. An Active manager can still run workloads; `Drain` does not demote a manager; replica counts do not guarantee HA; and Raft quorum protects the control plane rather than replicating local volume data. When evaluating a system, trace **manager quorum → node eligibility → service spec → task placement → container/runtime → application and data**, and modify configuration only with evidence and a rollback plan.
