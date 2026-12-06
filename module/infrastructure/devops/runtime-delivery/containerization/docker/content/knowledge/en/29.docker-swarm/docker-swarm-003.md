# Tasks, Replica Counts, and Desired State

When running a container with `docker run`, operators usually think in terms of “is this container running or stopped?”. In **Docker Swarm**, the more important operational question is: **how many replicas should the service have running, how many are currently running, and what is the Swarm manager doing to bring the system back to its declared state?**

For example, an HTTP service is configured with **3 replicas**. If one task fails, Swarm does not “resurrect” that exact task; the orchestrator creates a **new task** to maintain the desired replica count. During the transition, `docker service ls` may show `2/3`: the running count does not yet match the desired count. That is a signal to diagnose, not a reason to immediately delete containers or change the replica count to 2.

This lesson belongs to the **Docker Swarm** chapter of the Docker module (service code `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`), connecting Docker Engine architecture, container lifecycles, networking, volumes, resource limits, operations, and troubleshooting. It explains the **service → task → container** relationship, how Swarm maintains **desired state**, the **replicated/global** models, how to read `docker service ls` and `docker service ps`, behavior during scaling/updates/node failures, and how to practice safely on a dedicated cluster.

> **Scope and safety:** Commands that change cluster state (`swarm init`, `service create/scale/update/rm`, `node update`) are strictly for a **dedicated Docker Engine/VM authorized for lab use**. On a real Swarm or shared Docker context, use only read-only inspection commands when authorized; never initialize a new cluster, drain a node, force an update, or remove services arbitrarily. Examples use Linux containers, Docker Engine Swarm mode, and Bash; service administration must go through a **manager node**.

## 1. Four foundational concepts: swarm, service, task, and container

| Concept | Definition | Who manages it and what is preserved? |
| --- | --- | --- |
| **Swarm** | Cluster of one or more Docker Engines (nodes) running service workloads together | **Manager nodes** maintain cluster state; **worker nodes** execute tasks |
| **Service** | Declaration of the application to run: image, command, mode, replicas, networks, resources, restart/update policies | Service has a **ServiceSpec/desired state** stored and continuously reconciled by managers |
| **Task** | Smallest scheduling unit: a single attempt to execute one container on a node | Has a **unique task ID** and a **one-way** lifecycle; once terminal, it never returns to running |
| **Container** | Process and filesystem/network environment executing the task on a Docker Engine | In current Swarm, **each task creates one container**; created/removed along the task lifecycle |

A **replicated service** describes *wanting N running tasks*. It does not describe a fixed set of N specific containers that must exist forever. That is the difference between **declaring intent** and **imperatively controlling individual containers**.

```mermaid
flowchart TD
    M["Swarm manager<br/>ServiceSpec + desired state"] --> S["Service: web<br/>mode=replicated, replicas=3"]
    S --> T1["Task: web.1<br/>ID A"]
    S --> T2["Task: web.2<br/>ID B"]
    S --> T3["Task: web.3<br/>ID C"]
    T1 --> C1["Container A on node-1"]
    T2 --> C2["Container B on node-2"]
    T3 --> C3["Container C on node-2"]
    T2 -. "If failed" .-> OLD["Task B: FAILED/SHUTDOWN<br/>task history"]
    S -. "Manager creates new task for slot 2" .-> T2N["Task: web.2<br/>ID D"]
    T2N --> C2N["Container D on eligible node"]
```

### 1.1. Task ID vs. replica slot

In `docker service ps web`, names like `web.1` and `web.2` identify **replica slots** in the service. A single desired slot can go through **multiple distinct task IDs** over time:

```text
Service web, slot 2
  Task ID B → Container B → FAILED
  Task ID D → Container D → RUNNING
  [further replacements may occur]
```

Therefore, seeing multiple rows named `web.2` in `docker service ps` **does not necessarily mean Swarm is running multiple copies of slot 2**. Some rows are **historical tasks**. You must also read **DESIRED STATE**, **CURRENT STATE**, **ERROR**, **NODE**, and **task ID**.

### 1.2. Tasks are not containers that restart infinitely in place

A Swarm task is a **non-reversible execution attempt**. Once a task reaches `FAILED`, `COMPLETE`, or `SHUTDOWN`, the same task ID never transitions from `FAILED` back to `RUNNING`. Depending on service type, restart policy, and desired state, the manager **may create a new task** to replace it.

This differs from standalone `docker restart CONTAINER`, which restarts **the same container object**, whereas Swarm orchestrates **services and replacement tasks**.

## 2. Desired state and the reconciliation loop

**Desired state** is the specification accepted by the manager when a user creates or updates a service: replica count, image, runtime config, resources, placement, restart/update policies, etc. **Actual/current state** is what nodes and tasks actually report back.

The Swarm manager continuously **reconciles**: comparing actual state against declared desired state, scheduling new tasks or shutting down excess ones within cluster capacity.

```mermaid
flowchart TD
    DS["Service desired state<br/>3 replicas RUNNING"] --> COMP{"Compare with<br/>current state"}
    ACT["Workers report task state<br/>2 RUNNING, 1 FAILED"] --> COMP
    COMP -->|"Fewer than desired"| NEW["Create new task,<br/>pick eligible node"]
    COMP -->|"More than desired"| STOP["Set excess task<br/>desired=SHUTDOWN"]
    COMP -->|"Matches desired"| HOLD["Maintain state,<br/>keep observing"]
    NEW --> REPORT["Node creates container,<br/>reports state to manager"]
    STOP --> REPORT
    REPORT --> COMP
```

**Do not conflate:** `desired replicas = 3` is a stored requirement; it **does not guarantee** 3 `RUNNING` containers exist at every instant. The scheduler needs nodes with sufficient resources, successful image pulls, ready networks and runtimes, healthy processes/checks, and manager quorum to orchestrate changes.

### 2.1. Desired state can legitimately differ from actual state briefly

Examples:

- A service was just created; tasks are in `NEW/ASSIGNED/PREPARING`, so `REPLICAS` may show `0/3`.
- A worker is pulling a large image; the service may show `1/3` and then `3/3` moments later.
- A node lost connectivity; old tasks are not yet confirmed or replacement tasks are being scheduled.
- During a rolling update in batches, old and new version tasks temporarily coexist depending on update policy.
- Constraints are too strict or memory reservations too large; the service may stay **stuck pending** and never reach desired replicas.

When actual differs from desired, distinguish **normal convergence delay** from a **fault blocking convergence**. Reading one snapshot and calling it broken is insufficient.

### 2.2. Things Swarm does not solve automatically

Desired state and the scheduler **do not** replace:

1. Testing application quality/readiness; `RUNNING` does not mean HTTP requests or transactions succeed.
2. Data backups; newly created tasks do not inherit the old task's writable layer.
3. Cross-node data synchronization; a local named volume on node A is not automatically replicated to node B.
4. High availability for **a stateful app lacking replication design**; multiple tasks do not ensure consistent data.
5. Capacity planning: 3 replicas on 1 node still create a single point of failure.

## 3. What is a replica and what does `REPLICAS 2/3` tell you?

For a **replicated service**:

```text
desired replicas = 3
current running task replicas = 2
docker service ls: REPLICAS = 2/3
```

The `REPLICAS` column in `docker service ls` displays **currently RUNNING tasks / desired tasks** (for long-running replicated services). It is **not** request success rate, online node count, or total historical containers.

| Observation | Proper interpretation | Next action |
| --- | --- | --- |
| `3/3` | 3 tasks are currently RUNNING per scheduler | Still check health/app responses, traffic, and placement |
| `2/3` | 2 tasks RUNNING, 1 short of desired | `service ps --no-trunc` and `node ls` to locate the bottleneck |
| `0/3` right after create | Tasks haven't started or haven't scheduled yet | Watch progress/image errors, nodes/resources |
| Persistent `0/3` | Failed to converge | Check constraints, reservations, pull/registry, node availability |
| `0/0` | Replicated service intentionally set to desired replicas = 0 | Often an **intentional pause**, not an error |
| `3/3` yet clients still fail | Task count met, but readiness/DB/network/app failed | Diagnose app logs, service discovery, health, and dependencies |

### 3.1. One replica does not mean one node

If a cluster has 2 eligible nodes and desired replicas = 4, the scheduler **can** place multiple tasks on the same node. Never infer `4 replicas` means `4 hosts` or `4 fault domains`.

Actual spread depends on resources, constraints, placement preferences, node availability, and topology. On supported Engines, `--replicas-max-per-node` caps replicas per node, though if constraints leave too few nodes, fewer replicas will schedule.

### 3.2. Scaling up, scaling down, and scaling to 0

```text
docker service scale web=5
docker service scale web=1
docker service scale web=0
```

This is **illustrative syntax; DO NOT run on a shared cluster**. `docker service scale SERVICE=N` updates the desired replica count for **replicated services**. The command can return before orchestration fully converges; verify via `docker service ls/ps`.

When scaling:

- **3 → 5**: manager creates tasks for the added slots; each new task spawns a container once accepted by a node.
- **5 → 2**: manager sets excess tasks' desired state to `Shutdown`, then stops/removes containers per lifecycle.
- **2 → 0**: **keeps the service definition**, with zero long-running tasks desired RUNNING; useful for temporarily pausing a replicated service.
- **0 → 2**: creates new tasks; does not “resurrect” old task IDs or preserve old writable layers.

**Never scale a database to 0 expecting data to survive inside the container image.** Know which volume/storage holds the data, stateful node placement, and backup/restore procedures; scaling only adjusts task counts.

## 4. Reading `DESIRED STATE` and `CURRENT STATE` accurately

`docker service ps SERVICE` gives a more detailed task view than `docker service ls`. The two most important columns are:

- **DESIRED STATE**: state the manager wants **that specific task** to reach, such as `Running` or `Shutdown`.
- **CURRENT STATE**: **actual observed** task state, such as `Preparing`, `Running`, `Rejected`, `Failed`, or `Shutdown`, plus state age.

An **illustrative example, not output from a real cluster**:

```text
ID         NAME       NODE      DESIRED STATE  CURRENT STATE           ERROR
TASK_A     web.1      node-a    Running        Running 5 minutes ago
TASK_D     web.2      node-b    Running        Preparing 4 seconds ago
TASK_B      \_ web.2  node-b    Shutdown       Failed 8 seconds ago    "task exited"
TASK_C     web.3      node-a    Running        Running 3 minutes ago
```

Key things to read:

1. `web.2` has a **new task TASK_D** in `Preparing`, so it **does not count as Running yet**.
2. The indented row `\_ web.2` is **historical task TASK_B**; `Desired=Shutdown` with `Current=Failed` is valid history from the previous attempt.
3. Only once the new task enters `Running` will total replicas reach `3/3`; before then it may show `2/3`.
4. History can retain multiple tasks for the same slot after updates, restarts/replacements, or node drains. **Never sum all rows of `service ps` to count running replicas.**

### 4.1. Is `Desired Shutdown, Current Running` an error?

While a task is stopping, the manager sets `Desired=Shutdown`, yet the worker **has not finished stopping** it, so `Current` can briefly remain `Running` or transitional. This is normal transient behavior during scale-downs or rolling updates.

If it persists past the grace period or daemon/worker errors appear, inspect service events/tasks and node health. Do not jump to conclusions from a few-second snapshot.

### 4.2. What does `Desired Running, Current Rejected/Failed` mean?

A task rejected by a worker or exited with failure stays recorded in history; the manager can create a **replacement task** with desired `Running`. Specific failure details usually appear in the `ERROR` column—such as image pull failures, invalid mounts, or missing resources.

Do not mistake an old `Failed` task with `Desired Shutdown` for **a replica still needing recovery under that same task ID**. Find the **latest task for that slot** and check whether the manager is scheduling replacements.

### 4.3. Essential inspection commands

```bash
# Read-only commands; run only from an authorized manager/context.
docker service ls
docker service ps web
docker service ps --no-trunc web
docker service ps --filter desired-state=running web
docker service ps --format 'table {{.Name}}\t{{.Node}}\t{{.DesiredState}}\t{{.CurrentState}}\t{{.Error}}' web
```

`--no-trunc` is especially valuable for full task IDs, resolved image references/digests, and untruncated error messages. `--filter desired-state=running` filters by **desired state**, not strictly tasks **currently RUNNING**—still inspect `CurrentState` afterward.

## 5. Task lifecycle: one-way with terminal states

Docker Docs describe tasks progressing through states from manager creation through execution and termination:

| Task state | Interpretation | What to check if stuck |
| --- | --- | --- |
| `NEW` | Task just initialized | Manager/scheduler processing |
| `PENDING` | Waiting for resources or conditions | Node availability, reservations, placement constraints |
| `ASSIGNED` | Assigned to a node | Whether node daemon/agent accepts the task |
| `ACCEPTED` | Node accepted the task | Image pull, mount/network prep |
| `READY` | Worker ready to start | Pre-start preparation steps |
| `PREPARING` | Runtime preparing image/container/network | Registry, volumes, drivers, networking |
| `STARTING` | Container starting | Entrypoint, permissions, process startup |
| `RUNNING` | Task executing | Healthcheck, app readiness, network reachability |
| `COMPLETE` | Task exited cleanly | Normal for jobs; check policy for long-running services |
| `FAILED` | Task exited with error | Exit code, logs, OOM, signals, config |
| `REJECTED` | Worker rejected the task | Full `ERROR`, image/platform/mounts |
| `SHUTDOWN` | Task asked to stop | Scale down/update, node drain, service removal |
| `ORPHANED` | Node unreachable for too long | Node/network/manager connectivity |
| `REMOVE` | Task marked for removal from service delete/scale | Scope of admin operation |

Docker Engine API may also report `ALLOCATED` in some contexts. **Not every task traverses every state along the same path**: failures or cancellations can terminate the lifecycle early.

```mermaid
flowchart LR
    NEW["NEW"] --> PEN["PENDING"]
    PEN --> ASG["ASSIGNED"]
    ASG --> ACC["ACCEPTED"]
    ACC --> PREP["PREPARING / READY"]
    PREP --> START["STARTING"]
    START --> RUN["RUNNING"]
    RUN --> COMP["COMPLETE"]
    RUN --> FAIL["FAILED"]
    RUN --> SHUT["SHUTDOWN"]
    ASG -. "Possible" .-> REJ["REJECTED"]
    FAIL -. "Never returns to RUNNING" .-> NEWTASK["Manager creates ANOTHER task<br/>if desired/restart policy requires"]
    REJ -.-> NEWTASK
```

This diagram is a conceptual model. Exact preparation transitions depend on runtime and are not strictly linear; the essential rule is that **a terminal task never moves backward in its lifecycle**. Any replacement gets a **new task ID**.

### 5.1. Long-running services vs. jobs that complete cleanly

A **long-running** web/worker service expects tasks to stay `RUNNING`. If a process exits unexpectedly, the manager responds per desired state and restart policy. Conversely, in **job mode**, `COMPLETE` is the **expected outcome** for a finished run.

Therefore, never apply “every COMPLETE task must restart” uniformly across both replicated services and jobs.

## 6. How does the scheduler pick a node for each task?

The Swarm scheduler takes requirements from `ServiceSpec`, finds eligible nodes, and assigns tasks per cluster state. Three main constraint groups apply:

1. **Node availability/health:** node must be eligible to accept tasks, not `Drain`, disconnected, or down.
2. **Placement constraints/preferences:** requires matching node labels/attributes; preferences guide distribution without forming hard guarantees.
3. **Resource reservations and runtime support:** reserved CPU/memory, platform architecture, images, network/volume drivers, and actual host support.

```mermaid
flowchart TD
    SPEC["Desired: 3 replicas"] --> CHECK["Swarm scheduler"]
    CHECK --> A{"Node availability<br/>Active + Ready?"}
    A -->|"No"| WAIT["Do not assign task here"]
    A -->|"Yes"| B{"Constraints / labels<br/>satisfied?"}
    B -->|"No"| WAIT
    B -->|"Yes"| C{"Reservations<br/>available?"}
    C -->|"No"| PEND["Task PENDING<br/>service short on replicas"]
    C -->|"Yes"| ASSIGN["Assign task → worker"]
    ASSIGN --> EXEC["Worker creates container<br/>reports current state"]
```

### 6.1. Overly strict constraints can cause persistent `0/3`

CLI example **for analysis only**:

```text
docker service create --name example-app \
  --replicas 3 \
  --constraint 'node.labels.zone==blue' \
  --reserve-memory 2G \
  nginx:alpine
```

If no node carries label `zone=blue`, or no node has enough memory **reservation**, the manager **cannot schedule 3 tasks**. Waiting longer or running `docker service update --force` will not fix missing capacity or labels.

**Reservation vs. limit:** `--reserve-memory` governs scheduling admission; `--limit-memory` caps runtime usage on the node. A task can schedule cleanly and still get OOM-killed if usage exceeds its limit.

### 6.2. Node availability: `Active`, `Pause`, `Drain`

| Availability | How does the scheduler behave? | Impact on replicas |
| --- | --- | --- |
| **Active** | Node accepts new tasks if eligible | Allows service to converge to desired |
| **Pause** | Rejects new tasks; existing running tasks generally remain | Reduces options for scale-ups/replacements |
| **Drain** | Rejects new tasks; Swarm stops/reschedules Swarm service tasks off the node | Service count may temporarily dip if other nodes lack capacity |

`docker node update --availability drain NODE` is a **major cluster-mutating operation**, run only by authorized admins after checking capacity, storage, and maintenance plans. `Drain` **does not stop standalone containers** created with `docker run` or `docker compose up` on that node.

### 6.3. Do not expect Swarm to rebalance all tasks when a node returns

After switching a node from `Drain` back to `Active`, tasks previously replaced onto other nodes **do not automatically move back immediately**. The scheduler mainly places tasks when creating or replacing them per desired state; returning a node to Active does not mean services instantaneously “re-balance.”

Inspect placement with `docker service ps`, `docker node ls`, and service config; if redistribution is needed, use a controlled change plan/rolling update rather than arbitrary force updates in production.

## 7. Replicated, global, and job modes: replica counts don't always mean the same thing

Docker Swarm currently supports these **service modes**:

| Mode | What is the desired state? | How is task count calculated? | Best use case |
| --- | --- | --- | --- |
| **replicated** (default) | Maintain **N running tasks** | `--replicas N`; can scale to 0 | Web/API, long-running queue workers |
| **global** | Maintain **one task per eligible node** | Determined by eligible node count/constraints | Per-node monitoring/logging agents |
| **replicated-job** | Run **N task executions to COMPLETE** | N is total desired completions; concurrency capped via CLI | Batch/migration/scanning fan-out |
| **global-job** | Run **one completed task per eligible node** | Per node; newly joined nodes also get a run | Per-node maintenance/checks |

### 7.1. Replicated vs. global

```mermaid
flowchart LR
    subgraph REPL["replicated service — replicas=3"]
      R1["node-a: task 1"]
      R2["node-b: task 2 + task 3"]
      R3["node-c: no task"]
    end
    subgraph GLOB["global service — 3 eligible nodes"]
      G1["node-a: 1 task"]
      G2["node-b: 1 task"]
      G3["node-c: 1 task"]
    end
```

**Replicated** controls total task count. **Global** enforces one task per eligible node without a fixed replica number. When a new eligible node joins, the global service attempts to add a task on that node.

`docker service scale SERVICE=N` **does not apply to global services**. To change the node footprint of a global service, adjust placement constraints or node availability within approved scope—never try forcing `--replicas` onto global mode.

### 7.2. Job modes distinguish `RUNNING` from `COMPLETE`

In `replicated-job`, `--replicas 10` specifies **10 task executions to complete**, not 10 processes permanently `RUNNING`. `--max-concurrent 2` (where CLI supports it) caps concurrent job tasks at 2. With `global-job`, one task runs per eligible node; newly joined nodes receive a job run.

A job reaching `COMPLETE` is success; jobs do not restart after completing cleanly. **Do not read a job's `REPLICAS` column as the running/desired ratio of a long-running replicated service**: jobs report **completed/total** per job semantics and CLI version.

### 7.3. Mode selection examples

| Need | Choose mode | Why |
| --- | --- | --- |
| 4 API instances serving customers continuously | `replicated`, 4 | Explicit total instance count |
| Metrics exporter agent on all worker nodes | `global` with matching constraint | One agent per eligible node |
| Run 20 file-analysis batches and exit | `replicated-job` | Fixed number of completions, not permanent |
| Collect one status report from each node | `global-job` | One completion per node |

Job modes are extensions whose Engine/CLI/API support must be verified. The hands-on lab below uses a **long-running replicated service** to keep core reconciliation clear.

## 8. Reading `ServiceSpec`: where is desired state adjusted?

In Swarm, service definitions live in **Swarm manager state**, not merely inside a running container:

```bash
# Read-only; run on an authorized manager.
docker service ls
docker service inspect --pretty SERVICE
docker service inspect --format '{{json .Spec.Mode}}' SERVICE
docker service inspect --format '{{json .Spec.TaskTemplate.ContainerSpec}}' SERVICE
docker service inspect --format '{{json .Spec.TaskTemplate.RestartPolicy}}' SERVICE
docker service inspect --format '{{json .Spec.TaskTemplate.Placement}}' SERVICE
docker service inspect --format '{{json .Spec.UpdateConfig}}' SERVICE
```

Notable fields:

- `.Spec.Mode.Replicated.Replicas` for replicated services; `.Spec.Mode.Global` for global mode.
- `.Spec.TaskTemplate.ContainerSpec.Image`, command/args/environment/user, mounts, and healthcheck describe containers spawned by tasks.
- `.Spec.TaskTemplate.Resources` holds limits/reservations for scheduling and runtime caps.
- `.Spec.TaskTemplate.RestartPolicy` defines replacement triggers, delays, and retry caps.
- `.Spec.TaskTemplate.Placement` defines constraints and preferences.
- `.Spec.UpdateConfig` and `.Spec.RollbackConfig` define rolling update/rollback behavior.

**Inspecting a container with `docker inspect` on one node is insufficient** to understand cluster-wide service desired state. Read the service specification on a manager.

### 8.1. Which commands change desired state?

| Command | Effect on service | Notes |
| --- | --- | --- |
| `docker service create` | Creates new service spec; scheduler creates tasks | Manager only; image must be reachable |
| `docker service scale NAME=N` | Changes replica count on replicated service | May still be converging when command returns |
| `docker service update --replicas N` | Also updates replica count | Can be combined with other update flags |
| `docker service update --image ...` | Updates image in spec and triggers rollout | New tasks, image digest, rollback policy |
| `docker service update --force` | Forces rollout/recreation even if other spec fields are unchanged | Use purposefully; does not fix data errors |
| `docker service rollback NAME` | Reverts spec to stored previous version | Does not undo data/migrations |
| `docker service rm NAME` | Deletes service from Swarm and stops/removes tasks | Never use for temporary pause; discards spec |

These are **write commands**; practice them in the dedicated lab in Section 11—never copy-paste production service names.

## 9. Task failures, restart policy, and “self-healing”

Swarm manages tasks using desired state **and restart policy**. Defaults handle restarts appropriately for long-running services, yet flags like `--restart-condition`, `--restart-delay`, `--restart-max-attempts`, and `--restart-window` alter when and how many times the manager spawns replacement tasks.

| Scenario | What does the manager usually do? | Caution |
| --- | --- | --- |
| Task container crashes | Marks task failed; creates new task per desired state/restart policy | Repeated app crashes accumulate task history |
| Docker healthcheck fails | Task can be marked failed and replaced | Misconfigured healthchecks cause endless churn even if app is fine |
| Worker node lost | Detects node loss; schedules replacement tasks on eligible nodes | Requires manager quorum and spare capacity/network |
| Node set to `Drain` | Shuts down tasks on node; schedules replacements on `Active` nodes | Does not touch standalone containers |
| Scale down | Excess tasks receive desired `Shutdown` | Expected behavior, not a crash |
| Rolling update | Old tasks shut down; new tasks created per `UpdateConfig` | Old and new versions may coexist briefly |
| Restart policy `none` or attempt cap | May stop retrying on certain failures per policy | Never assume `replicas=3` heals every error forever |

```mermaid
sequenceDiagram
    participant O as Operator
    participant M as Swarm manager
    participant W as Worker
    O->>M: Desired: 3 replicas
    M->>W: Assign task T2 (slot 2)
    W-->>M: T2 RUNNING
    W-->>M: T2 FAILED
    M->>M: Reconcile desired vs current
    M->>W: Assign task T4 (slot 2)
    W-->>M: T4 PREPARING → RUNNING
    Note over M,W: Task T2 remains history,<br/>never revives with same task ID
```

### 9.1. Healthchecks and `RUNNING` are not the same metric

`RUNNING` means the task/container process is running per runtime. Real readiness depends on the application: HTTP endpoints, DB dependencies, request success rate, latency, and healthcheck logic. An app can fail every request while its process remains alive.

Conversely, poorly tuned healthchecks (too short a timeout or tripping on an external dependency blip) can trigger continuous task replacement. Design startup periods, retries, and health endpoints carefully around app behavior.

### 9.2. Replicas do not carry state from old tasks

A new task is a new container. The old task's **writable layer** is not persistent storage; if an app writes uploads/sessions/DB data only into the container layer, the scheduler will not copy that content to replacement tasks. Named volumes using the **local driver** live per node; sharing a volume name across two nodes **does not mean sharing data**.

For stateful workloads, design storage, networking, backups, sensible placement, and tested restores. Swarm self-heals **task counts**, not **database replication** or **data consistency**.

## 10. Rolling updates: when desired image changes, which tasks are replaced?

Beyond scaling replica counts, services hold desired state for image, environment, mounts, and update policies. When operators update a service, the manager spawns tasks with the new spec and shuts down old-spec tasks per the **rolling update policy**.

```text
# SYNTAX ILLUSTRATION ONLY - DO NOT RUN ON A SHARED CLUSTER.
docker service update \
  --image example/web:2.0 \
  --update-parallelism 1 \
  --update-delay 10s \
  --update-order stop-first \
  --update-failure-action pause \
  web
```

| Parameter | Meaning | Operational trade-off |
| --- | --- | --- |
| `--update-parallelism 1` | Update at most 1 task per batch | Limits blast radius; slower rollout |
| `--update-delay 10s` | Wait interval between batches | Gives monitoring time to observe errors before next batch |
| `--update-order stop-first` | Stop old task before starting replacement in slot | Brief capacity dip; avoids parallel resource/port usage |
| `--update-order start-first` | Start new task before stopping old one | May require extra **capacity/ports**; does not guarantee zero downtime |
| `--update-monitor` | Window watching new task for rollout failure | Must match startup/health duration |
| `--update-failure-action pause` | Pause rollout when failure threshold is exceeded | Does not fix broken image or dependencies |
| `--update-failure-action rollback` | Auto-rollback per policy on failure | Spec rollback does not revert data migrations |
| `--update-max-failure-ratio` | Failure ratio tolerated during rollout | Align with SLA and availability targets |

Do not treat `REPLICAS=3/3` mid-rollout as proof **all 3 tasks run the new image**. Temporarily, old tasks may be running while new tasks are starting. Check **IMAGE**, **NODE**, **DESIRED/CURRENT**, task histories, and `.UpdateStatus`.

### 10.1. Forced updates also create new tasks

```text
docker service update --force web
```

`--force` redeploys service tasks per update policy even when no other spec fields changed. It is **not** `docker restart` on the old container; task IDs and container IDs change. Use intentionally when recreating tasks—for instance, observing task replacement in a lab. Never run forced updates to “fix” pending tasks caused by low node memory or unreachable registries.

### 10.2. Rollback reverts to the previous service spec, not data

```text
docker service rollback web
docker service inspect --pretty web
docker service ps --no-trunc web
```

Reference syntax only; **do not execute in production without approval**. `docker service rollback` restores the previous service specification retained by the manager. If the new release ran a database migration or wrote incompatible data, rolling back the container image **does not roll back the database or volumes**.

### 10.3. Task history does not mean two replicas are running for one slot

Example after updating 2-replica `web`:

```text
TASK P   web.1        image:v2   Desired Running   Current Running
TASK Q    \_ web.1    image:v1   Desired Shutdown  Current Shutdown
TASK R   web.2        image:v2   Desired Running   Current Running
TASK S    \_ web.2    image:v1   Desired Shutdown  Current Shutdown
```

Four rows represent **two active slots + two historical tasks**, not four replicas. History retention is bounded by Swarm's `--task-history-limit`; once older tasks are pruned, rely on centralized logging, metrics, and audits.

## 11. Safe lab: a single-node Swarm to observe scaling and replacement

**Prerequisites:** Run only on a **fresh, standalone Docker Engine/VM dedicated to learning**. Never use a laptop/daemon running valuable containers if switching to Swarm mode is unplanned. Never use a shared manager, join a production Swarm, or expose registry secrets or public service ports.

This lab uses Alpine and `sleep 3600` to create a process outliving the exercise, requiring no HTTP, database, bind mounts, named volumes, or ingress. If the image fails to pull from the registry, investigate rather than substituting an untrusted image.

### 11.1. Check the daemon before init

```bash
# READ-ONLY; confirm context points to the dedicated lab Docker VM.
docker context show
docker version
docker info --format 'SwarmLocalNodeState={{.Swarm.LocalNodeState}}'
docker service ls
```

Before init, `SwarmLocalNodeState` should be `inactive`; `docker service ls` will report that a manager is required. If output shows the daemon is **already in a Swarm**, **do not run init**, do not run `swarm leave`, and do not treat it as a fresh lab VM. Use read-only observation from Section 12 instead.

Only on an **uninitialized lab VM**:

```bash
docker swarm init
docker node ls
docker info --format 'Swarm={{.Swarm.LocalNodeState}} Manager={{.Swarm.ControlAvailable}}'
```

If the machine has multiple interfaces and Docker asks for `--advertise-addr`, select the **lab VM's approved interface IP**; never guess IPs or pick a production interface. On a single-node manager, Swarm both administers and runs tasks. This lab has **no high availability**: losing the manager/host loses everything.

### 11.2. Create a 2-replica service

Before creating, confirm `swarm-tasks-lab` does not collide with anyone else's service. On the manager of your **dedicated lab VM**:

```bash
docker service ls

docker service create \
  --name swarm-tasks-lab \
  --mode replicated \
  --replicas 2 \
  --restart-condition any \
  alpine:3.21 sleep 3600

docker service ls
docker service ps swarm-tasks-lab
docker service inspect --pretty swarm-tasks-lab
```

Expected after convergence:

```text
NAME              MODE         REPLICAS
swarm-tasks-lab   replicated   2/2
```

Both tasks land **on the same lab manager node**; that is expected on a single-node lab. The service creates containers via the scheduler rather than running `docker run` twice manually.

If `REPLICAS` shows `0/2` or `1/2` immediately after creation, check `docker service ps --no-trunc swarm-tasks-lab` instead of deleting/recreating right away; tasks may simply be `Preparing` while pulling the image.

### 11.3. Record task IDs and inspect actual containers

```bash
docker service ps --no-trunc swarm-tasks-lab
docker service inspect --format '{{json .Spec.Mode}}' swarm-tasks-lab

# On the node running the tasks (the lab VM is one node).
docker ps --filter label=com.docker.swarm.service.name=swarm-tasks-lab
```

Observe:

- ServiceSpec shows desired `Replicated.Replicas=2`.
- `docker service ps` shows **two new task IDs**, logically named `swarm-tasks-lab.1` and `.2`.
- `docker ps` on that node lists the **containers** backing those tasks. In a multi-node cluster, `docker ps` sees only **containers on the connected Docker daemon**, whereas `docker service ps` on a manager aggregates cluster tasks.

Write down the task IDs in your lab notes; the next step proves **old IDs are never reused** when tasks are replaced.

### 11.4. Scale 2 → 3 → 1 → 0 → 2

```bash
# Modify only the service created by this lab.
docker service scale swarm-tasks-lab=3
docker service ls
docker service ps swarm-tasks-lab

docker service scale swarm-tasks-lab=1
docker service ls
docker service ps swarm-tasks-lab

docker service scale swarm-tasks-lab=0
docker service ls
docker service ps swarm-tasks-lab

# The service spec remains; scaling back up creates fresh tasks.
docker service scale swarm-tasks-lab=2
docker service ls
docker service ps --no-trunc swarm-tasks-lab
```

**Observations per step:**

| Change | Desired replicas | Expected `REPLICAS` *after convergence* | History meaning |
| --- | --- | --- | --- |
| Initial create | 2 | `2/2` | First two tasks created |
| Scale up | 3 | `3/3` | New task created for the third slot |
| Scale down | 1 | `1/1` | Excess tasks transition to `Shutdown` |
| Scale to 0 | 0 | `0/0` | Service remains with zero desired running tasks |
| Scale back up | 2 | `2/2` | New task IDs created for previously stopped slots |

**Immediately after scaling**, output may not yet match the table; updating desired state is asynchronous. Never rely on a generic `sleep 2` to “prove convergence”; inspect `docker service ls/ps` until tasks converge or report an error.

### 11.5. Force a rollout to observe task replacement without crashing processes

Once `swarm-tasks-lab` is back at `2/2`, capture current task IDs:

```bash
docker service ps --no-trunc swarm-tasks-lab

# On an isolated lab VM only; never run on production.
docker service update \
  --force \
  --update-parallelism 1 \
  --update-delay 3s \
  swarm-tasks-lab

docker service ls
docker service ps --no-trunc swarm-tasks-lab
docker service inspect --format '{{json .UpdateStatus}}' swarm-tasks-lab
```

Expected after rollout finishes:

- `REPLICAS` returns to `2/2`.
- The **two replica slots** keep logical names `swarm-tasks-lab.1/.2`.
- **New task IDs** replace the pre-update task IDs; old tasks remain in history with `Desired=Shutdown` and `Current=Shutdown`.
- Because `update-parallelism=1`, the manager updates one task per batch, though running count can briefly dip or fluctuate depending on update order.

This demonstrates **reconciliation + task immutability** without intentionally triggering OOMs or killing host processes. If `Failed`/`Rejected` appears, inspect `ERROR` instead of repeatedly firing `--force`.

### 11.6. Clean up the lab service and handle swarm state safely

```bash
# Confirm this is the lab service and task history is no longer needed.
docker service inspect --pretty swarm-tasks-lab
docker service rm swarm-tasks-lab
docker service ls
```

**Only if you personally initialized this single-node Swarm on a disposable VM, verified no other services or nodes exist, and truly want to close the lab**, exit Swarm per your lab VM workflow:

```text
# DO NOT RUN ON A REAL SWARM.
docker swarm leave --force
```

`--force` on a manager can severely disrupt a cluster. On any pre-existing Swarm daemon or multi-node cluster, **never run this command**; remove only your own lab service and leave cluster management to its owner.

Never run `docker system prune`, `docker volume prune`, or touch images/containers outside the lab.

## 12. Observing a real Swarm without changing desired state

In an organization, you can **inventory with read-only commands** on an authorized manager. The goal is comparing desired vs. current state and diagnosing discrepancies **without mutating the cluster during observation**.

```bash
# Confirm Docker Engine/manager before inspecting services.
docker context show
docker info --format 'SwarmState={{.Swarm.LocalNodeState}} Manager={{.Swarm.ControlAvailable}}'
docker node ls
docker service ls

# Replace SERVICE with a verified service name/ID.
docker service inspect --pretty SERVICE
docker service ps --no-trunc SERVICE
docker service inspect --format '{{json .UpdateStatus}}' SERVICE
```

For a specific node you are authorized to inspect:

```bash
docker node inspect --pretty NODE_ID
docker node ps NODE_ID
```

**Important distinctions:**

- `docker service ps SERVICE`: tasks belonging to the **service**, potentially across multiple nodes, with history.
- `docker node ps NODE_ID`: tasks assigned by the scheduler to **that node**.
- `docker ps` on a Docker Engine: only containers on the connected Engine, **not all cluster tasks**.
- `docker service inspect`: desired spec and update status of the service, not per-container logs.

### 12.1. When manager quorum is insufficient

Manager nodes use Raft to keep cluster state consistent. A single-manager Swarm works for a lab, **tolerating zero manager losses**; production clusters need multiple managers sized for quorum to keep orchestrating through failures.

When quorum is lost, running tasks may continue executing on workers, yet **managers cannot be relied on to schedule or reconcile new changes**. Do not spam `docker service scale` or initialize a replacement cluster to “force replicas up” without a quorum recovery plan.

### 12.2. Task history is not kept forever

`docker service ps` displays historical tasks **within retention limits**. Swarm's `task-history-limit` governs retained history. When old tasks age out of output, **never assume zero prior failures occurred**; use centralized logging, metrics, and audits for long-term investigation.

`docker service logs SERVICE` helps when supported by the log driver/config; not all backends support `service logs` identically. Worker/manager Engine logs and app logs remain valuable when accessed with proper authorization.

## 13. When tasks fail to reach `RUNNING`: playbook by state

Not every replica deficit is a crash loop. Check the **latest `CurrentState` of tasks desired to run** before making changes.

| Symptom | Causes to check | Read-only command / next step |
| --- | --- | --- |
| `0/3`, tasks `Pending` | Constraints match no node, CPU/memory reservations too high, node `Drain` | `service inspect`, `node ls/inspect` |
| Tasks stuck `Assigned` | Worker unreachable/unready, manager–worker agent/network issue | `node ls`, `node inspect`, daemon logs |
| Tasks stuck `Preparing` | Large image pull, registry auth, volume/network driver | `service ps --no-trunc`, node logs/image status |
| Tasks `Rejected` | Worker rejected due to image/mount/platform/driver/resources | Read full `ERROR`, compare node arch and image |
| Tasks `Failed` right after start | Bad entrypoint, permissions, env/config, port, OOM, app exit | Task `ERROR`/exit code, logs, spec, memory limits |
| Tasks `Running` then `Failed` repeatedly | App crash/healthcheck, unready dependency, resource leak | Service logs, events, healthcheck/restart policy |
| Old tasks `Shutdown` after update | Normal rollout, replacement tasks took over | Compare current tasks with update status; not a failure |
| `3/3` yet requests fail | Running tasks do not guarantee app readiness, ingress, DB, DNS | App health/metrics, overlay network/routing mesh |
| `1/3` after `Drain` | Task rescheduling, remaining nodes lack capacity | Node availability, resource reservations, placement |
| Global service missing task on a node | Node ineligible due to constraints, `Drain`, unavailable, resources | Inspect mode/constraints/node status |
| Job task `Complete` | Work finished cleanly by design | Check completed/total; do not force permanent running |
| Manager quorum error | Cluster changes/reconciliation blocked | Quorum/member health, admin recovery runbook |

### 13.1. Step-by-step investigation of a persistent `2/3` state

```mermaid
flowchart TD
    START["docker service ls: persistent 2/3"] --> PS["docker service ps --no-trunc"]
    PS --> Q{"What state is the desired-Running<br/>task in?"}
    Q -->|"Pending"| P["Check constraints, reservations,<br/>node Active/Ready"]
    Q -->|"Preparing/Assigned"| A["Check image pull, node agent,<br/>network & volume drivers"]
    Q -->|"Rejected/Failed"| F["Read ERROR + service logs,<br/>startup, permissions, OOM"]
    Q -->|"Running"| R["Check latest task,<br/>re-check service ls and health"]
    P --> FIX["Propose root-cause fix<br/>after approval"]
    A --> FIX
    F --> FIX
    R --> FIX
    FIX --> VERIFY["Verify convergence → 3/3,<br/>health and data consistency"]
```

### 13.2. Why increasing replicas doesn't fix failures

If `2/3` happens because no node satisfies a memory reservation, raising desired replicas from 3 to 5 simply spawns more **Pending** tasks rather than making existing ones run. If image pulls fail, adding replicas just multiplies failed tasks and log noise.

**Fix the root cause first**: capacity/constraints, registry, image digest/platform, storage, secrets/configs, or application code. Once the cluster converges, scale based on traffic and SLOs.

## 14. Swarm services/stacks vs. Docker Compose on a single host

Docker Compose and Swarm can both use similar YAML to describe applications, yet their **execution lifecycles differ**:

| Topic | `docker compose up -d` | `docker stack deploy` / Swarm |
| --- | --- | --- |
| Orchestration unit | Containers of a Compose project on the connected Docker Engine | **Swarm services/tasks** across a cluster |
| Who maintains desired replicas? | Compose CLI is not a continuous Swarm-style orchestrator | Swarm manager scheduler/orchestrator |
| Multi-node placement | Does not schedule across nodes | Scheduler places tasks across eligible nodes |
| Replica count | Compose `--scale` / deployment settings | `deploy.replicas` or `service scale` on replicated services |
| Rolling update/task history | Does not provide Swarm service/task semantics | `UpdateConfig`, `service ps` task history |
| Networking | Compose networks on that Docker Engine | Overlay networks/routing mesh/service discovery when configured |
| Inspection commands | `docker compose ps/logs` | `docker service ls/ps`, `docker stack ps`, `docker node ls` |
| Applying declaration changes | `compose up` reconciles local containers with model | `stack deploy` updates Swarm service specs |

**Never run `docker compose up` expecting `docker service ls` to manage those containers as Swarm tasks.** Standalone containers managed by Compose are not recreated by the Swarm scheduler if a worker node fails.

### 14.1. Sample stack with a replicated service

Illustrative `stack.yml` for a **separately administered Swarm cluster**:

```yaml
services:
  api:
    image: nginx:1.27-alpine
    deploy:
      mode: replicated
      replicas: 3
      restart_policy:
        condition: any
      placement:
        constraints:
          - node.platform.os == linux
      update_config:
        parallelism: 1
        delay: 5s
        failure_action: pause
    networks:
      - app-net

networks:
  app-net:
    driver: overlay
```

This model demonstrates `deploy.mode`, `deploy.replicas`, and `update_config`. The image tag is illustrative; real deployments should use approved image digests. Swarm stack support covers the **Compose/stack feature subset compatible with your CLI/Engine**, so not every modern local Compose option works in `docker stack deploy`.

```text
# DEPLOY ONLY if you administer a dedicated lab Swarm.
docker stack deploy -c stack.yml demo
docker stack services demo
docker stack ps demo
docker service inspect --pretty demo_api
docker stack rm demo
```

Swarm services are normally prefixed with the stack name, such as `demo_api`. When replica count changes, the scheduler creates/stops tasks per service spec; never run `docker compose up` on the stack file on another node expecting it to update the same service.

### 14.2. Drift between CLI updates and stack files

If an operator runs `docker service scale demo_api=5`, the current desired replica count becomes 5. Yet `stack.yml` still states `replicas: 3`. On the next `docker stack deploy -c stack.yml demo`, **desired state may revert to 3** depending on service spec changes/semantics.

Choose a **single source of truth**: IaC/stack manifest, emergency scaling procedures, or an automated controller. If scaling temporarily via CLI, log the change/audit and update the manifest so the next deploy doesn't revert it unintentionally.

## 15. Production reality: replicas, networking, and stateful storage

### 15.1. Three replicas do not equal three fault domains

A service with `replicas=3` can end up:

- All three tasks on **one node** if it is the only node with resources.
- Two tasks on node A and one on node B.
- One task per distinct node when topology, constraints, and capacity align.

To tolerate node failures, ensure **enough nodes**, proper task spread, no shared single point of failure, working ingress/network/storage, and spare capacity for replacements. Managers also need quorum to keep orchestrating during failures.

### 15.2. Routing mesh and DNS do not prove app readiness

Swarm provides service discovery and routing mesh for published ports per configuration. However:

- `RUNNING` is a task/container state, not a contract that the app's DB, cache, or API is ready.
- VIP/DNS service discovery distributes traffic across tasks, yet operators must still configure healthchecks, timeouts, retries, and graceful shutdown.
- During rollouts, stopping/starting tasks can interrupt active connections unless apps drain cleanly, sessions are externalized, and spare capacity exists.
- With `mode=host` published ports (unlike ingress routing mesh), host port bindings further constrain per-node task placement.

**Never substitute `3/3` for smoke tests and application monitoring.**

### 15.3. Swarm does not replicate named volumes across nodes

Imagine a service writing `/data` to a local named volume `app-data` on worker A. When node A fails and Swarm creates a replacement task on worker B, **matching local volume names do not mean matching data**.

| State storage option | Behavior when task is replaced/moved | Operational requirement |
| --- | --- | --- |
| Container writable layer | Never transfers to replacement task | Never store persistent data in container layer |
| Local-driver named volume | Bound to the host holding the volume; not synced across nodes | Pin placement if appropriate, or use replicated storage |
| Host path bind mount | Reads path on whichever **node gets scheduled**; data differs per node | Inventory host paths/ownership; never assume same path = same data |
| External/distributed volume driver | Can provide shared/remote storage per driver characteristics | Verify attach modes, consistency, fencing, backups |
| External database outside cluster | New tasks reconnect if network/secrets/config match | Managed HA, migrations, and credentials |
| Swarm secrets/configs | Mounted into authorized tasks per service spec | Rotate/version, scope narrowly, never log values |

**Scaling a database to 3 replicas does not give it a replication protocol or leader election.** Stateful applications require dedicated data architecture; Swarm is only the container orchestrator.

### 15.4. Resource limits directly affect achievable task counts

Suppose a service requires a 1 GiB RAM reservation per replica. If the cluster has only 2 GiB schedulable RAM left, desired `replicas=3` converges to at most 2 tasks. **Do not fix this by blindly deleting memory reservations**: workloads may get OOM-killed once scheduled.

Inspect `.Spec.TaskTemplate.Resources.Reservations`, `docker node inspect`, real CPU/memory limits, and node health. Separate two questions: **can the scheduler place the task?** and **does the container run stably once placed?**

## 16. Common misconceptions

| Misconception | Accurate explanation | How to verify |
| --- | --- | --- |
| “`replicas 3` means 3 machines” | Scheduler can place multiple tasks on one node | `docker service ps` and `NODE` column |
| “`2/3` means 3 containers exist, 2 healthy” | Means **2 RUNNING tasks / 3 desired** for long-running replicated service | `docker service ls`, `service ps` |
| “Task Failed, so manager restarts that task ID” | Task lifecycle is one-way; replacement gets a new ID | `service ps --no-trunc` |
| “Old `Shutdown` row is a replica needing restart” | Indented row is task history; desired `Shutdown` is normal | Check newest task per slot and task ID |
| “`Desired Running` means process is currently Running” | `Desired` and `Current` are separate columns | `docker service ps` |
| “Scaling to 0 deletes the service definition” | On replicated services, scale 0 preserves service spec | `docker service inspect` |
| “Global services also scale with `replicas=3`” | Global tracks eligible nodes; never uses `service scale` | `docker service inspect .Spec.Mode` |
| “`COMPLETE` task is always an error” | In job modes, `COMPLETE` is the goal | Check service mode and job semantics |
| “At `3/3`, the app is definitely healthy” | Does not prove HTTP success, readiness, or data integrity | Health/metrics/smoke tests |
| “Node back to `Active` rebalances tasks immediately” | Scheduler does not promise moving running tasks back | Compare `NODE` before/after |
| “Draining a node stops all `docker run` containers” | Drain only affects Swarm services, not standalone containers | `docker ps` vs `node ps` |
| “Force update turns scarce nodes into enough nodes” | Adds no capacity and fixes no bad constraints | Nodes/resources/placement |
| “More replicas give databases HA” | Replicas do not replicate data automatically | Storage/database architecture |
| “`docker compose up` is a Swarm deployment” | Local Compose and Swarm services/stacks have distinct lifecycles | `docker service ls` vs `docker compose ps` |
| “Image rollback rolls back the database” | Only service spec reverts; data migrations do not undo | Restore/migration plan |
| “4 rows in `service ps` means 4 replicas” | Output includes historical tasks | Distinguish desired/current and slots |
| “`scale` returning means convergence completed” | Scaling is asynchronous | Watch `service ls/ps` and app health |
| “A `Ready` node can never lack tasks” | May be `Drain`, short on reservations, or fail constraints | Node availability/`ServiceSpec` |

## 17. Scenario analysis: service shows `2/3` after losing a node

**Assume** a cluster has three nodes A, B, and C, and service `api` desires 3 replicas—one running on each node. Then node B loses network connectivity. This is strictly a **tabletop exercise**, not a recommendation to kill nodes intentionally.

| Time | Desired replicas | Observable current state | Interpretation |
| --- | --- | --- | --- |
| T0 normal | 3 | `3/3`; tasks A, B, C `RUNNING` | Converged |
| T1 B disconnects | 3 | May show `2/3` once manager detects loss | Task on B no longer confirmed healthy |
| T2 manager reconciles | 3 | Old B task in history; new task `ASSIGNED/PREPARING` on eligible node | Reconciliation in progress |
| T3 spare capacity exists | 3 | Back to `3/3` | New task `RUNNING`, distinct ID from old task |
| T3 no spare capacity | 3 | Persistent `2/3`; task `Pending` | Desired preserved, scheduler cannot satisfy yet |

### 17.1. Three views, three distinct questions

```bash
docker service ls
docker service ps --no-trunc api
docker node ls
```

- `service ls`: **how many replicas are missing?**
- `service ps`: **which slot, task, node, `Current State`/`ERROR`?**
- `node ls`: **which nodes are `Ready`, `Down`, `Drain`, and which managers are reachable?**

If node B returns after the replacement task started on A or C, do not assume the scheduler moves the task back to B. If the task relied on a local volume on B, restoring replica count **does not mean** data on A/C matches the old data.

### 17.2. Reflex actions to avoid

Do not immediately:

- Run `docker service rm api` to recreate before reading task failures.
- Bump replicas from 3 to 10 while constraints/reservations are unsatisfied.
- Spam `docker service update --force api` on transaction-processing apps.
- Drain another manager when quorum is already fragile.
- Run `docker system prune -a --volumes` on nodes to “free space,” destroying unrelated caches/data.

Instead, follow **observe → diagnose node/capacity/network/storage → design controlled change → verify desired and app state**.

## 18. Desired-state service operations checklist

| Check area | Verification question |
| --- | --- |
| Docker context & manager | Right cluster? CLI targeting an authorized manager? |
| Mode | `replicated`, `global`, `replicated-job`, or `global-job`? |
| Service desired spec | Replicas/mode, image digest, command, mounts, networks match intent? |
| Actual vs. desired | What is `REPLICAS`, and how long has it stayed there? |
| Task lifecycle | New/old task IDs, Desired/Current, `ERROR`, task history coherent? |
| Node status | `Ready/Down`, `Active/Pause/Drain`, manager quorum, and worker connectivity? |
| Placement | Constraints/preferences and max-replicas-per-node appropriate? |
| Resources | Reservations enough to schedule? Limits causing OOM/restarts? |
| Image pull | Can nodes reach registry/digest/platform? |
| Configs & secrets | Mounted on right tasks; version/rotation affecting startup? |
| Data persistence | Local/distributed volumes, bind sources, backup/restore, state consistency? |
| Rolling update | Parallelism/delay/order/monitor/failure-action aligned with SLA? |
| Restart policy | Condition/max attempts/delay and healthchecks avoiding crash loops? |
| Application health | Endpoints, traffic, latency, error rates, active connections, dependencies? |
| Observability | Service logs, task history retention, metrics/audit complete? |
| IaC/stack sync | Temporary CLI changes reflected back into manifests? |
| Rollback | Previous image/config retained; database schema compatible? |
| Authorization | Read-only first; change approval before scaling/updating/draining/removing? |

**Ultimate rule:** Evaluate **(1) service desired spec**, **(2) task/worker current state**, and **(3) application-level outcome** together. Any one alone is insufficient to declare a service healthy or self-healed.

## 19. Exercises and self-assessment questions

### 19.1. Controlled lab exercises

1. On a dedicated lab VM, record `docker context show` and `docker info`; initialize Swarm only if the daemon is completely fresh and authorized.
2. Create `swarm-tasks-lab` in `replicated` mode with `--replicas 2`. Use `docker service ls` and `docker service ps` to observe `2/2`.
3. Record **task IDs**, replica slots, and node names; explain why 2 tasks can share one node.
4. Scale `2 → 3`, then `3 → 1`. Describe changes to desired state and task history rows.
5. Scale `1 → 0`. Verify the service specification persists even with zero desired RUNNING tasks.
6. Scale `0 → 2`. Compare task IDs against pre-scale-0 IDs to prove they are new tasks.
7. Run `docker service update --force` **only on the lab service** and compare task IDs, DESIRED/CURRENT, and update status.
8. Locate a `Desired=Shutdown` row in task history; contrast it with a `Current=Failed` task awaiting replacement.
9. On paper, design a global logging agent service across all nodes and explain why `replicas: 3` is not set in global mode.
10. On paper, compare `replicated-job` with a `replicated` service when the process exits with code 0.
11. Simulate nodes with available RAM (2 GiB, 1 GiB, 0.5 GiB) and task reservation 1 GiB. Predict how many tasks schedule for desired 4 without extra placement limits. State assumptions about already-reserved resources.
12. Review the Stack YAML in Section 14 and describe what happens if CLI scaling sets 5 while the IaC file still sets `replicas: 3`.
13. Analyzing node B's failure in Section 17, design a verification checklist for service/health/storage before and after B returns.
14. Only on an authorized fresh lab VM, remove the service by exact name; never run `swarm leave --force` unless you own the disposable single-node Swarm and verified scope.

### 19.2. Reasoning questions

1. In Docker Swarm, what is the fundamental difference between a service, a task, and a container?
2. Why do task IDs change while slot name `web.2` persists after crashes or updates?
3. Why can't a `FAILED` task transition back to `RUNNING` under the same task ID?
4. Which numbers does `REPLICAS=2/3` represent, and what can it not tell you about application health?
5. Does a task showing `Desired=Running`, `Current=Preparing` necessarily indicate an error?
6. Why can `Desired=Shutdown`, `Current=Failed` be a completely normal historical row?
7. Does `docker service ps --filter desired-state=running` guarantee returning only `Current=Running` tasks?
8. Why does scaling to 0 **not** delete the service specification?
9. Why can't global mode be scaled via `docker service scale SERVICE=3`?
10. Why is `COMPLETE` success for `replicated-job`, unlike a long-running web service?
11. What factors does the scheduler check before assigning a task to a node?
12. How does draining a node affect standalone `docker run` containers on that same node?
13. Why does returning a node to `Active` not automatically move all tasks back to it?
14. When nodes lack RAM reservations, will increasing desired replicas help the service converge?
15. Does `docker service update --force` preserve old task IDs?
16. Why is `3/3` insufficient to conclude an image rollout finished and users see no errors?
17. Why do 3 replicas not mean an app can survive losing 2 nodes?
18. Does Swarm synchronize local named volumes to another node when a task reschedules?
19. Does `docker compose up` directly create Swarm services and task history?
20. When manager quorum is lost, can you assume the cluster continues applying all desired-state changes?

## 20. Summary and references

### 20.1. Core distinctions recap

| Concept | How to remember and verify |
| --- | --- |
| **Service** | Desired-state declaration stored by managers; inspect with `docker service inspect` |
| **Replica count** | Desired long-running tasks; `service ls` shows `running/desired` |
| **Task** | Single execution attempt, immutable ID, one-way lifecycle; inspect via `service ps` |
| **Replica slot** | Logical position reusable by replacement tasks after failures/updates |
| **Container** | Runtime process of one task; never carries local writable layer to replacement tasks |
| **Desired vs. current** | Manager target vs. worker-reported status; legitimately differ during convergence |
| **Replicated vs. global** | Total N tasks vs. 1 task per eligible node |
| **Jobs vs. services** | Jobs expect completion; long-running services expect sustained `RUNNING` |
| **Reconciliation** | Spawns new tasks or shuts down excess tasks to match desired spec |
| **Placement/capacity** | Can keep tasks `Pending` even when desired replicas are valid |
| **Rolling update** | Old tasks → shutdown, new tasks → running per update policy; needs health/rollback |
| **Availability** | Replica count never replaces networking, storage replication, manager quorum, or app SLOs |

**Conclusion:** In Swarm, **do not operate individual containers as long-lived units**. Declare **service desired state**, treat **each task as a single execution replaced by a new task when needed**, read **`RUNNING/desired` alongside task history** accurately, and verify whether both cluster and application truly converged. The goal is never just seeing `3/3`, but delivering a service with the capacity, health, data safety, and resilience your requirements demand.

### 20.2. Official Docker documentation

- [Docker Docs — Swarm mode key concepts](https://docs.docker.com/engine/swarm/key-concepts/): manager/worker, service/task, desired state, and orchestration.
- [Docker Docs — How services work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/services/): service spec, task/slot, replicated vs. global, pending services.
- [Docker Docs — Swarm task states](https://docs.docker.com/engine/swarm/how-swarm-mode-works/swarm-task-states/): task lifecycle, state transitions, and `service ps`.
- [Docker Docs — Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): scaling, scheduling, placement, updates/rollbacks, resources, and networking.
- [Docker Docs — Swarm mode overview](https://docs.docker.com/engine/swarm/): orchestration, network/service discovery, and node failure.
- [Docker CLI — docker service ls](https://docs.docker.com/reference/cli/docker/service/ls/): `REPLICAS` running/desired and mode.
- [Docker CLI — docker service ps](https://docs.docker.com/reference/cli/docker/service/ps/): desired/current, task history, filters, and `--no-trunc`.
- [Docker CLI — docker service scale](https://docs.docker.com/reference/cli/docker/service/scale/): scaling replicated services, scale 0, and global limits.
- [Docker CLI — docker service create](https://docs.docker.com/reference/cli/docker/service/create/): `--replicas`, modes, restart policies, and job options.
- [Docker CLI — docker service inspect](https://docs.docker.com/reference/cli/docker/service/inspect/): viewing ServiceSpec and resource/placement/update configs.
- [Docker CLI — docker service update](https://docs.docker.com/reference/cli/docker/service/update/): updates/`--force`, rollout parallelism, order, and rollback options.
- [Docker CLI — docker service rollback](https://docs.docker.com/reference/cli/docker/service/rollback/): reverting to the previous service spec.
- [Docker Docs — How nodes work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/nodes/): managers, workers, quorum, and availability.
- [Docker Docs — Drain a swarm node](https://docs.docker.com/engine/swarm/swarm-tutorial/drain-node/): effects on service tasks and standalone containers.
- [Docker Compose — Deploy specification](https://docs.docker.com/reference/compose-file/deploy/): `mode`, `replicas`, job modes, `placement`, and update config.
- [Docker CLI — docker stack deploy](https://docs.docker.com/reference/cli/docker/stack/deploy/): deploying stacks as Swarm services with compatible Compose files.
