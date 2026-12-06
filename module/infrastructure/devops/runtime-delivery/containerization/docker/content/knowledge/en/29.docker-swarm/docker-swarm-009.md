# Placement Constraints and Node Maintenance

A Docker Swarm cluster has three machines: one manager and two workers. A team deploys an API with three replicas, assuming the scheduler will automatically put one replica on each machine. After maintenance, both remaining API replicas land on the same worker while the other machine sits idle. Another team adds label `disk=ssd` to a node holding data, attaches a constraint to the database, and runs `drain` to swap a drive. The service recreates on another node, yet the data files do not follow because the volume uses the `local` driver. In a third case, an operator shuts down a manager for maintenance without checking quorum, stripping the cluster of orchestration capability.

All three incidents stem from confusing **desired task placement**, **node eligibility to accept tasks**, **node maintenance lifecycles**, and **actual data location**. Docker Swarm provides a scheduler, placement constraints, placement preferences, and availability states to address part of this problem. However, the orchestrator **does not move all types of data automatically**, does not guarantee replacement capacity exists, and cannot solve quorum, backups, or traffic draining across the rest of your stack.

This lesson belongs to the **Docker Swarm** chapter of the Docker module. Its goal is understanding and operating Swarm service placement with evidence: setting hard constraints and soft preferences intentionally, proactively checking resources/data/failure domains, and maintaining nodes via controlled workflows that verify task relocation and restore operations without surprise outages.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **manager**, **worker**, **node**, **service**, **task**, **replica**, **slot**, and **container** in Swarm.
2. Read node state via `docker node ls`, `docker node inspect`, and `docker node ps`, separating **Status**, **Availability**, and **Manager Status**.
3. Apply node labels, distinguish `node.labels` from `engine.labels`, and use hard **placement constraints** on roles, labels, and platforms.
4. Use soft **placement preferences** like `spread`, understanding why they are neither strict anti-affinity nor a guarantee of one replica per zone.
5. Combine replica counts, resource reservations, and `max_replicas_per_node` to protect capacity and failure domains.
6. Contrast `active`, `pause`, and `drain`, explaining the difference between **draining Swarm tasks** and **halting hosts or draining external load-balancer traffic**.
7. Maintain workers and managers safely regarding **Raft quorum**, ingress, host-published ports, and local volume data.
8. Diagnose `Pending`, `Rejected`, `Failed`, or repeatedly replaced tasks after label/constraint changes or node drains.
9. Practice in a **Swarm sandbox**: label two workers, deploy a port-less replicated service, drain the node running the task, and verify task relocation to the remaining eligible node.
10. Build runbooks and checklists ready for production maintenance while preserving rollback paths, data integrity, and observability.

## 1. What does Swarm solve that single-host Compose cannot?

Docker Engine runs containers on one daemon. Docker Compose mainly describes and manages services on **a single Engine endpoint**; scaling replicas under Compose on one host never provides host-failure HA.

Docker Swarm mode adds a cluster of multiple Docker Engines, where **manager nodes** hold cluster state and orchestrate scheduling, while **worker nodes** receive and run assigned tasks.

```mermaid
flowchart TB
    U["Operator / CI"] --> M["Swarm managers: API + Raft state + scheduler"]
    M --> N1["Worker A: tasks"]
    M --> N2["Worker B: tasks"]
    M --> N3["Worker C: tasks"]
    S["Service spec: replicas + placement + resources"] --> M
    V["Volumes / external DB / secrets"] -. "Require separate data contracts" .-> N1
    V -. "Require separate data contracts" .-> N2
    V -. "Require separate data contracts" .-> N3
```

A **Swarm service** declares intent: how many tasks, which image, constraints, networks, secrets, and volumes. A **task** is the unit created and assigned by the scheduler; each task usually maps to one container on a node. Terminal tasks are replaced by **new tasks**, never live-migrated to another host.

### From service to actual task

| Concept | Meaning | Example |
| --- | --- | --- |
| Node | A Docker Engine joined to Swarm | `worker-a` |
| Manager | Node hosting the control plane/cluster state with Swarm admin privileges | Leader or reachable manager |
| Worker | Node executing tasks without voting in manager quorum | `worker-b` |
| Service | Desired workload declaration | `catalog-api`, 3 replicas |
| Task | Single scheduled attempt to run one service slot | Task running on worker A |
| Replica/slot | Logical position maintained inside a replicated service | `catalog-api.1` |
| Global service | Desires one task on **every eligible node** | Node monitoring agent |
| Constraint | **Mandatory** condition a node must satisfy | `node.labels.pool==app` |
| Preference | **Best-effort** distribution goal | `spread=node.labels.zone` |
| Node availability | Whether node accepts/retains Swarm tasks | `active`, `pause`, `drain` |

**Important:** Swarm maintains **desired state**, not business-tier application health or synchronized storage. Observability, tests, backups, and deployment policies remain essential.

## 2. Managers, workers, and manager quorum: task location is not control-plane role

Manager nodes hold cluster state and participate in Raft consensus. A manager **can also run service tasks** when availability is `active` and constraints permit. Workers do not participate in manager quorum.

### Manager states to understand

An odd number of managers best preserves majority quorum:

| Manager count | Minimum quorum | Managers allowed unreachable while keeping quorum |
| --- | ---: | ---: |
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

In a 3-manager cluster, if two go offline, quorum is lost for normal cluster state updates and scheduling. Existing containers **may continue running** under intact conditions, yet the cluster cannot be considered healthy.

### Why draining a manager is not demoting it

`docker node update --availability drain MANAGER` changes only **whether Swarm service tasks can run on that node**. It **does not turn the manager into a worker**, nor remove it from Raft quorum. By contrast, `docker node demote` alters management membership with direct quorum consequences.

During maintenance:

- Drain service tasks off a manager if it runs workloads and spare capacity exists elsewhere.
- **Never** assume draining proves the manager can safely reboot while preserving quorum.
- Check reachable manager count, leader/quorum state, and failure domains before stopping a manager.
- Never demote, remove, or run `--force-new-cluster` just to clear a `Pending` task.

## 3. Know which manager you are connected to

Cluster-mutating commands like `docker node update`, `docker service create/update`, and `docker stack deploy` require an authorized **manager endpoint**. Running the CLI on your laptop does not mean the target daemon runs locally.

Verify:

```bash
docker context show
docker version
docker info --format 'node={{.Name}} swarm={{.Swarm.LocalNodeState}} control={{.Swarm.ControlAvailable}}'
docker node ls
```

- `Swarm.LocalNodeState=active` shows the daemon belongs to a Swarm.
- `Swarm.ControlAvailable=true` shows the local daemon has control-plane capability normally; the cluster still needs quorum and stable networking.
- `docker node ls` normally requires a manager and fails from worker endpoints.
- Context or `DOCKER_HOST` can aim commands at the wrong cluster. Verify cluster identity and change windows before updating anything.

**Never run `docker swarm init` on a real or production Swarm host to “start a lab.”** `swarm init` creates/alters cluster state with real operational impact.

## 4. Reading node lists: Status, Availability, Manager Status

```bash
docker node ls
```

**Illustrative** example, not live cluster output:

```text
ID      HOSTNAME   STATUS  AVAILABILITY  MANAGER STATUS  ENGINE VERSION
...     mgr-a      Ready   Active        Leader          ...
...     worker-a   Ready   Active                        ...
...     worker-b   Ready   Active                        ...
...     worker-c   Ready   Drain                         ...
```

### Never conflate these three columns

| Column | Reflects | Examples | What you **cannot** infer |
| --- | --- | --- | --- |
| **STATUS** | Node connectivity/health seen by cluster | `Ready`, `Down` | `Ready` does not guarantee CPU/disk/network headroom |
| **AVAILABILITY** | Policy for accepting/retaining Swarm tasks | `Active`, `Pause`, `Drain` | `Drain` does not mean the host is off or removed from LBs |
| **MANAGER STATUS** | Control-plane standing | `Leader`, `Reachable`, or unreachable states | Does not reflect application health |
| **ENGINE VERSION** | Reported Engine version on node | Specific version string | Does not prove all CVEs are patched |

Inspect a specific node:

```bash
docker node inspect worker-a --pretty

docker node inspect worker-a \
  --format 'host={{.Description.Hostname}} role={{.Spec.Role}} availability={{.Spec.Availability}} state={{.Status.State}}'

docker node inspect worker-a \
  --format 'labels={{json .Spec.Labels}}'
```

Never treat **hostname** as an eternal unique key: nodes can leave/rejoin Swarm and hostnames can be reused. Record **node ID**, host asset ID, cluster identity, and change timestamps.

## 5. Node labels: metadata for the scheduler

Meaningful Swarm placement requires classifying nodes by **verified operational attributes**: workload pool, zone, architecture, specialized storage, compliance segment, etc.

Example in an **authorized Swarm sandbox**:

```bash
# Cluster-mutating commands: illustrative only; never run casually on production.
docker node update --label-add pool=app worker-a
docker node update --label-add pool=app worker-b
docker node update --label-add zone=az-a worker-a
docker node update --label-add zone=az-b worker-b
```

Verify:

```bash
docker node inspect worker-a --format '{{json .Spec.Labels}}'
docker node inspect worker-b --format '{{json .Spec.Labels}}'
```

Label `zone=az-a` carries operational meaning **only if** `worker-a` truly sits in that zone/failure domain. Docker never verifies physical racks, disks, compliance, or AZs behind labels. Labels drift from reality if VMs migrate or hardware changes.

### Label management hygiene

- Keep consistent keys/values: `pool=app`, `zone=az-a`, `hardware=ssd`, `compliance=...` per naming policy.
- Gate changes through manager approvals; node labels can strand tasks `Pending` or violate failure domains.
- Never store secrets, tokens, or user data in labels.
- Never fake `zone=az-b` on a host physically sitting in `az-a` just to trick the scheduler.
- Update labels and re-verify placement whenever hardware or topology changes.
- Never overwrite existing production labels just to run a lab.

### Removing labels also mutates the cluster

```bash
# Run only after confirming this label came from your experiment:
docker node update --label-rm pool worker-a
```

If a service requires `node.labels.pool==app` and you delete that label from a node, node eligibility changes. Never assume running tasks automatically relocate as expected; check scheduler/service update behavior and inspect `docker service ps` afterward.

## 6. How `node.labels` differs from `engine.labels`

Swarm placement can filter on **node labels** or **engine labels**, which come from different sources and lifecycles.

| Type | Where configured? | Constraint syntax example | Who manages it? |
| --- | --- | --- | --- |
| Node label | Swarm node metadata, managed from managers | `node.labels.pool==app` | Cluster operator |
| Engine label | Docker Engine/daemon host config | `engine.labels.disk==ssd` | Host/daemon operator |
| Node role | Cluster role attribute | `node.role==worker` | Swarm cluster |
| Node hostname | Hostname reported to scheduler | `node.hostname==worker-a` | Host/VM provisioning |
| Node platform | OS and CPU architecture | `node.platform.os==linux`, `node.platform.arch==amd64` | Host/Engine/runtime |

**Never swap** `node.labels.pool` and `engine.labels.pool` in service specs. Checking `docker info` engine labels to verify a `node.labels` rule leads to false conclusions.

Engine labels typically require daemon config edits and daemon restarts depending on version/install. Never edit `daemon.json` or restart Engines just for a placement lab; use **Swarm node labels** cleanly.

## 7. Placement constraints: mandatory conditions

Constraints answer: **which nodes may accept this task?** If zero nodes satisfy all constraints simultaneously, Swarm never relaxes one temporarily just to run the task.

Example:

```bash
docker service create \
  --name catalog-api \
  --replicas 3 \
  --constraint 'node.role==worker' \
  --constraint 'node.labels.pool==app' \
  --constraint 'node.platform.os==linux' \
  registry.example.org/team/catalog-api:1.0
```

**Syntax illustration only**, not a lab command: verify registry/image, capacity, and change plans first.

Here, a node must be a worker, carry `pool=app`, and run Linux simultaneously. Even a manager labeled `pool=app` fails `node.role==worker`.

### Hard constraints vs. soft preferences

- **Constraint:** unsatisfied → **task cannot place** on that node.
- **Preference:** scheduler **attempts** distribution, never acting as a hard safety boundary.
- **Node availability:** even constraint-matching nodes reject new tasks when `pause` or `drain`.
- **Resources:** matching labels still leave tasks `Pending` if capacity/reservations fall short.

Use constraints for non-negotiable rules: data residency, CPU architecture, certified node pools, and required hardware/drivers. Use preferences for soft balancing that isn't a compliance boundary.

### Use exact operators and keys

Examples:

```text
node.role==worker
node.hostname==worker-a
node.labels.pool==app
node.labels.zone!=az-b
node.platform.arch==amd64
engine.labels.disk==ssd
```

Common constraints use equality/inequality (`==`, `!=`) per Swarm syntax. **Never assume** arithmetic, range, or regex operators work without checking your Engine version's docs and testing. Never assume `!=` verifies a label exists and was validated; prefer explicit positive constraints for safety boundaries.

## 8. Inevitable result of overly tight constraints: `Pending` tasks

Common mistake:

```yaml
deploy:
  replicas: 3
  placement:
    constraints:
      - node.role == worker
      - node.labels.zone == az-c
      - node.labels.disk == nvme
```

If no worker simultaneously sits in `az-c` and carries `disk=nvme`, none of the three tasks can place.

Inspect from manager:

```bash
docker service ps --no-trunc catalog-api
docker service inspect catalog-api --pretty
docker node ls
```

Tasks typically sit `Pending` with messages like `"no suitable node"` or `"scheduling constraints not satisfied"` depending on Engine version. Read **CURRENT STATE** and **ERROR** with `--no-trunc`.

### Isolation sequence

1. Check the live deployed service spec, not merely your local YAML file.
2. Read constraints via `docker service inspect`.
3. Cross-check `docker node ls`, real labels, roles, platforms, and availability.
4. Check resource reservations, free capacity, and `max_replicas_per_node`.
5. Check node `Ready`/reachability.
6. If mounts/bind paths are required, verify eligible nodes actually provision that storage.
7. **Fix the true root cause with approval**—never delete security constraints rashly.

**Never remove a compliance constraint just to “get green quickly.”** Sometimes `Pending` is the **correct, protective** scheduler behavior preventing unsafe placement.

## 9. Placement preferences: `spread` is a soft distribution goal

Example spreading an API across zones:

```bash
docker service create \
  --name catalog-api \
  --replicas 4 \
  --constraint 'node.labels.pool==app' \
  --placement-pref 'spread=node.labels.zone' \
  registry.example.org/team/catalog-api:1.0
```

The scheduler tries to balance tasks evenly across `zone` label values **among already eligible nodes**. Preferences never override failing constraints.

### Key limitations of `spread`

- **Does not guarantee** one replica per zone if nodes or resources are uneven/missing.
- Missing zone labels skew distribution unexpectedly.
- Different zones may hold different node counts/capacities, yielding uneven spreads.
- Running tasks do not automatically rebalance immediately when nodes join or labels change.
- `spread` is not strict **cross-service anti-affinity**.
- Strict fault tolerance still demands **failure-domain capacity**, constraints, per-node limits, multiple zones, app replication, and routing.

### When to use preferences

Use `spread=node.labels.zone` for stateless services seeking **reduced single-zone concentration** across available nodes. Never substitute a preference for a rule like “never store data in zone X”—that requires hard constraints and infrastructure controls.

## 10. `max_replicas_per_node` and preventing co-location on one node

Multiple replicas do not guarantee distribution across multiple hosts. Swarm can co-locate multiple tasks of the same service on one node if constraints, resources, and availability permit.

In Swarm Compose files:

```yaml
services:
  api:
    image: registry.example.org/team/api:1.0
    deploy:
      mode: replicated
      replicas: 3
      placement:
        constraints:
          - node.role == worker
          - node.labels.pool == app
        preferences:
          - spread: node.labels.zone
        max_replicas_per_node: 1
```

`max_replicas_per_node: 1` caps tasks of **this service** per node where supported by Swarm, preventing two replicas from sharing one node.

**Trade-off:** with only two eligible nodes and 3 desired replicas capped at 1 per node, the third replica stays unscheduled (`Pending`). This intentionally **prioritizes placement invariants over forcing replica counts**.

### How to reliably run three replicas

Provision at least three nodes **matching all constraints with sufficient capacity**, ideally across separate failure domains. To survive draining one node for maintenance without losing capacity, maintain spare headroom (for instance, at least four eligible nodes for 3 replicas with max 1 per node).

Even more nodes may be needed due to other services, reservations, node health, and zone balance. `max_replicas_per_node` also does not guarantee distinct AZs if two separate nodes share one zone.

## 11. Resource reservations: the scheduler tracks declared budgets

Swarm checks more than labels and roles—it accounts for **resource reservations** when placing tasks.

```yaml
services:
  api:
    image: registry.example.org/team/api:1.0
    deploy:
      replicas: 3
      resources:
        reservations:
          cpus: "0.25"
          memory: 128M
        limits:
          cpus: "1.00"
          memory: 512M
      placement:
        constraints:
          - node.labels.pool == app
```

- **Reservation:** CPU/memory reserved in scheduler accounting for task admission.
- **Limit:** runtime cgroup cap enforced on containers per backend support.
- Reservations **do not guarantee** low p99 latency, disk IOPS, or network bandwidth.
- Limits do not guarantee allocated physical RAM; exceeding limits causes CPU throttling or OOM kills.
- A node can pass CPU/RAM accounting yet lack required disk or DB access.

When tasks stay unscheduled, read `docker service ps --no-trunc` and resource/placement settings before bumping replicas or wiping labels.

## 12. Replicated vs. global services react differently to `drain`

| Property | Replicated service | Global service |
| --- | --- | --- |
| Desired count | `replicas: N` | One task per eligible node |
| Examples | API, worker pool, stateless web | Node metrics/log collection agent |
| Draining a node running a task | Swarm spawns replacement task on **another eligible node** with capacity | Task on drained node stops; **no “compensating extra task”** spawns elsewhere since global is 1/node |
| Returning node to `active` | Scheduler may place future tasks there | Global service can spawn a task back onto the eligible node |
| Hard constraints | Enforced | Enforced |
| Placement preferences | Shapes replica spread | Different semantics; never turns into multiple tasks/node |
| Data caveat | Stateful replicas need storage plans | Agent loses local host metrics/logs during drain unless external collection exists |

For global node monitoring agents, `drain` stops the agent on that node during maintenance, creating an **observability gap** unless host-level or out-of-band monitoring covers it.

## 13. Swarm selects task locations; it does not migrate stateful data

Suppose a database service declares:

```yaml
services:
  db:
    image: postgres:17
    volumes:
      - db_data:/var/lib/postgresql/data
    deploy:
      placement:
        constraints:
          - node.labels.storage == database
volumes:
  db_data:
```

This **illustration is incomplete for production**: it lacks secrets, initialization, backups, replication, migrations, and data HA. Most importantly, `db_data` **never implies automatic cross-node synchronization**.

### Truth about local volumes in Swarm

- With driver `local`, volumes belong to the **host/daemon** running the container.
- A replacement task scheduled on worker B mounts a **separate, possibly empty same-named volume** on worker B.
- Matching volume names across two hosts do not form a distributed filesystem.
- Bind mounts likewise read the path on **whichever host receives the task**, which may be absent or contain stale files.
- Shared volume plugins/backends still leave consistency, locking, and replication responsibilities to the backend and app.
- Stateful databases require leader election/replication, backups, data placement, restores, and partition handling—not merely constraints.

**Never drain a database node assuming Swarm will “carry the database” to another node.** Verify storage architecture first; without data HA, maintenance may require planned downtime per runbook.

### Mount failures when tasks relocate

Even stateless services fail to start on a new node if:

- Bind mount source paths are missing.
- UID/GID permissions mismatch.
- Secrets/configs or plugins aren't ready.
- Node CPU architecture mismatches the image manifest.
- Host published ports are already taken.
- Network/volume drivers aren't configured.
- Resource reservations or device access fall short.

Thus **Ready node ≠ ready workload**. Gather evidence from both scheduler and app health.

## 14. Availability: what do `active`, `pause`, and `drain` mean precisely?

Managers track a node's **task scheduling eligibility** via `Spec.Availability`. This is orchestration metadata—it **never stops the Docker daemon**, removes the node from the cluster, or updates external load balancers.

| Availability | Accepts **new** tasks? | Existing running tasks on node | When to use |
| --- | --- | --- | --- |
| **Active** | Yes, if constraints/resources fit | Continue normally | Healthy serving state |
| **Pause** | No new tasks assigned | **Existing running tasks stay**, barring other failures | Temporarily stop new placements without evicting current tasks |
| **Drain** | No | **Swarm service tasks stop, and replicated tasks reschedule to eligible nodes** | Preparing host maintenance; evacuating Swarm-managed workloads |

These behaviors apply strictly to **Swarm service tasks**. Standalone containers started via `docker run` or local Compose projects not deployed as Swarm services **are not relocated** when a node is drained.

### Examples of changing availability

```bash
# Run only during approved maintenance windows:
docker node update --availability pause worker-a

# Evacuate Swarm tasks before maintenance:
docker node update --availability drain worker-a

# Re-allow new tasks after post-maintenance checks:
docker node update --availability active worker-a
```

**Never run these commands on production just to inspect.** `drain` can disrupt services; replacements fail to start if spare capacity, labels, or volumes fall short.

### Things `drain` does NOT do

- Does not power off hosts, reboot kernels, or upgrade Docker Engine.
- Does not remove or demote the node from Swarm.
- Does not preserve manager quorum automatically.
- Does not move local volumes or old container writable layers.
- Does not evacuate standalone containers or local Compose deployments.
- Does not drain live user connections from external load balancers.
- Does not guarantee replacement tasks are **healthy and serving traffic**.
- Does not guarantee desired replica counts if nodes/capacity are insufficient.

## 15. Reading post-`drain` state: old task vs. replacement task

For replicated service `web` running on `worker-a`, after draining `worker-a`:

```text
Before drain:
  web.1  task-old  Running    worker-a

After drain:
  web.1  task-old  Shutdown   worker-a
  web.1  task-new  Running    worker-b
```

This is the **expected outcome when `worker-b` is eligible and has capacity**. Swarm creates a new task for desired state; it **does not** live-migrate processes, heaps, local disks, or open TCP sockets from `worker-a` to `worker-b`.

### When replacement stalls

```text
web.1  task-old  Shutdown  worker-a
web.1  task-new  Pending   <unassigned>
```

Possible causes:

- `worker-b` is `Pause`/`Drain` or `Down`.
- Constraints allow only `worker-a`.
- `worker-b` lacks CPU/memory reservations.
- `max_replicas_per_node: 1` and all remaining nodes already hold a replica.
- No image manifest matches `worker-b`'s architecture.
- Runtime container creation fails on mounts, networks, or plugins.
- App requires prior state missing on `worker-b`'s volume.

Distinguish **scheduler cannot pick a node (`Pending`)** from **scheduler picked a node, yet runtime failed (`Rejected`/`Failed`)**. Both reduce active replicas yet require different fixes.

### Inspection commands

```bash
docker service ls
docker service ps --no-trunc web
docker service inspect web --pretty
docker node ls
docker node ps worker-a
docker node ps worker-b
```

`docker node ps` and Swarm management commands must run from a manager. Save timestamps and container IDs in incident logs because old task entries prune quickly.

## 16. Returning to `active` does not auto-rebalance tasks back

After maintenance, switching a node from `Drain` back to `Active` **merely re-enables it for future scheduler assignments**. Swarm does not promise immediately shifting stable running tasks back onto the restored node.

For example, two replicas happily running on `worker-b` and `worker-c` stay there after `worker-a` returns to `Active` to avoid needless churn.

### If rebalancing is genuinely needed

- Verify whether SLOs, capacity, and failure-domain spread are already met first.
- Check whether `placement preferences`, constraints, and `max_replicas_per_node` match intent.
- If deliberate redistribution is warranted, run an approved **service update** with bounded parallelism and health checks.
- Never treat `docker service update --force SERVICE` as “free rebalancing”: it **recreates tasks** per update policy, risking downtime or transient state loss.
- Avoid toggling labels/availability repeatedly just to force “prettier” balance, which causes task churn and registry load.

**The operational goal is meeting desired state and SLOs**, not returning every task to its pre-maintenance host.

## 17. Distinguishing draining Swarm tasks from draining ingress traffic

Swarm uses the **routing mesh** for ingress-published service ports. A node can receive traffic on a published port and forward it to a task on **another node**, even without hosting a local task.

Therefore, draining tasks off `worker-a` **does not stop `worker-a` from acting as an external traffic entry point**. As long as the host stays up, networking/ingress runs, and an external LB sends packets to `worker-a`'s IP, traffic still enters the routing mesh.

### Two common publish modes

| Mode | General behavior | Maintenance impact |
| --- | --- | --- |
| `mode=ingress` (routing mesh) | Published port accepted across Swarm nodes and routed to tasks | Must **drain external LB traffic** and check node/network state, not just task placement |
| `mode=host` | Published port binds strictly on nodes hosting tasks | When tasks leave the node, the local listener disappears; update LB/discovery pools |

**Never conflate “evacuated app containers from node” with “nobody connects to that host anymore.”** Account for upstream LBs, proxies, DNS, WAFs, keep-alive, WebSockets, and client retries.

### Before rebooting a host

1. Check whether external LBs still route to the node as an ingress endpoint.
2. If so, drain the node out of LB pools per LB health/drain rules.
3. Wait for active connections to drain within grace timeouts.
4. Drain Swarm service tasks and verify replacement replicas are ready elsewhere.
5. Only then perform OS/Engine maintenance or host reboots per change plan.

Exact ordering between LB drain and Swarm drain varies by topology, yet **both layers must be addressed**. Single-task services still face gaps during task transition unless redundant capacity exists.

## 18. Worker maintenance: before, during, and after

An eight-stage worker maintenance plan:

```mermaid
flowchart TD
    A["Inventory node, roles, service tasks, data/ports"] --> B["Assess quorum, capacity, and traffic"]
    B --> C["Backups, rollback, maintenance window"]
    C --> D["Drain upstream LB traffic if needed"]
    D --> E["docker node update --availability drain NODE"]
    E --> F{"Tasks relocated and app healthy?"}
    F -->|"No"| G["Halt changes; resolve capacity/placement/storage"]
    G --> F
    F -->|"Yes"| H["OS/Engine maintenance / reboot per plan"]
    H --> I["Verify Node Ready + runtime/network/storage"]
    I --> J["Set availability active + monitor"]
    J --> K["Restore LB pool; verify SLOs and data"]
```

### Before draining

```bash
docker node ls
docker node inspect worker-a --pretty
docker node ps worker-a
docker service ls
```

Record:

- Node ID/hostname, role, availability, status, labels, platform, and Engine version.
- All services/tasks on the node, including **global services**.
- CPU/memory reservations and free headroom on target spare nodes.
- Volumes/bind mounts, GPUs/storage plugins, and local dependencies.
- Image registry access, secrets/configs, and overlay reachability.
- Published ports, ingress, and LB routing.
- Non-Swarm workloads: standalone Docker containers, cron/systemd jobs, agents/backups.
- Application RTO/RPO, readiness, and backup/restore status.

### After draining

Compare **desired vs. actual**:

```bash
docker node ls
docker node ps worker-a
docker service ls
docker service ps --no-trunc catalog-api
```

In `docker service ls`, `REPLICAS 2/3` means two tasks are reported running out of three desired by the Engine; it **does not** prove those two are business-ready.

Proceed to reboot/upgrade only once critical services have proper capacity/health or planned downtime was approved.

### After the node returns

1. Verify host OS/kernel/Engine/containerd/runc and local service logs on **that node**.
2. Confirm Swarm node `Ready`, and verify networking/storage/volume drivers.
3. Re-check labels post-maintenance; rebuilt VMs may not match previous hardware/zones.
4. Return availability to `Active` only once checks pass.
5. Remember tasks **may not rebalance automatically**; avoid forced updates unless needed.
6. Re-enable external LB/ingress per health policy and monitor errors/latency.
7. Close the change record with evidence of task placement, data accuracy, and SLOs.

## 19. Manager maintenance: quorum comes before replica placement

Managers can run workloads while holding Raft state. For managers, perform **two independent checks**:

1. **Data plane:** where can Swarm service tasks on this node relocate?
2. **Control plane:** if this manager goes offline, does the cluster keep **quorum**?

### Three-manager example

```text
mgr-a (leader)     Ready
mgr-b (reachable)  Ready
mgr-c (reachable)  Ready
```

If `mgr-c` needs a reboot while all three are healthy, two remain to preserve quorum over stable networking. If `mgr-b` is already unreachable, rebooting `mgr-c` breaks quorum.

### Manager-specific checklist

- Count healthy/reachable managers, locate leader, and check failure domains.
- Check for ongoing membership changes, network partitions, or Raft warnings.
- Never maintain **multiple managers concurrently** beyond quorum fault tolerance.
- If managers run workloads, drain tasks intentionally where capacity allows.
- Keep Raft backup/restore and cluster recovery plans ready per Swarm docs and org policy.
- Never use `docker swarm init --force-new-cluster` routinely; it is a high-impact disaster recovery operation.
- Never demote or remove managers impulsively to “solve placement.”
- After maintenance, verify control plane and workloads independently.

**Losing quorum does not immediately stop running containers, yet blocks orchestration, updates, and failure recovery.** Sequential maintenance without checking cluster health between nodes easily triggers this outage.

## 20. Managing service constraints via CLI

For existing services, Swarm lets you update placement in the service spec. This is a **live deployment change**, not read-only.

```bash
# Illustrative syntax; never run on production services unapproved:
docker service update \
  --constraint-add 'node.labels.pool==app' \
  catalog-api

docker service update \
  --constraint-rm 'node.labels.pool==app' \
  catalog-api
```

Inspect live settings:

```bash
docker service inspect catalog-api \
  --format '{{json .Spec.TaskTemplate.Placement}}'

docker service ps --no-trunc catalog-api
```

Changing service specs can recreate tasks per update policy. Evaluate rollout impact, replica counts, update configs, and node resources/labels before modifying.

### Never “solve” `Pending` by deleting every constraint

A service requiring `node.labels.compliance==pci` stays unscheduled when zero nodes match. That signals **missing inventory** or **lacking compliant infrastructure**, not a reason to erase compliance guardrails.

Prefer:

1. Verify whether labels accurately reflect node hardware/compliance.
2. Check node counts/capacity, cluster health, and image platforms.
3. Add matching nodes or adjust resources/replicas with approval.
4. If degraded mode is temporarily unavoidable, get risk-owner sign-off and record an exception.
5. Check `docker service ps --no-trunc` before and after to verify scheduling.

## 21. Stack YAML and `docker stack deploy` for declarative control

Services with strict placement rules can be declared in a Swarm Stack file:

```yaml
services:
  api:
    image: registry.example.org/team/api@sha256:<DIGEST_DA_KIEM_CHUNG>
    networks:
      - app_net
    deploy:
      mode: replicated
      replicas: 3
      placement:
        constraints:
          - node.role == worker
          - node.labels.pool == app
        preferences:
          - spread: node.labels.zone
        max_replicas_per_node: 1
      resources:
        reservations:
          cpus: "0.25"
          memory: 128M
        limits:
          cpus: "1.00"
          memory: 512M
      update_config:
        parallelism: 1
        delay: 10s
        order: start-first
        failure_action: pause
      rollback_config:
        parallelism: 1

networks:
  app_net:
    driver: overlay
```

This is an **architectural illustration**, not immediately deployable: registry, image digest, readiness, secrets, ports, external dependencies, and failure domains must all be configured. Placeholder `<DIGEST_DA_KIEM_CHUNG>` is not a real digest.

### Proper application workflow

```bash
# Inspect the model parsed by Stack CLI:
docker stack config -c stack.yml

# Deployment action — only when approved:
docker stack deploy -c stack.yml product

# Post-deploy checks:
docker stack services product
docker stack ps --no-trunc product
docker service inspect product_api --pretty
```

Stack service names take the form `<stack>_<service>`, e.g. `product_api`. Always check actual service listings instead of guessing names.

### Compose and Swarm are not identical

- `docker compose up` manages a project on **one Engine endpoint**, not Swarm service orchestration.
- `docker stack deploy` deploys a **Swarm stack** from Compose-format files within its supported feature subset.
- `build:` never causes `docker stack deploy` to build images for workers; build/push images to an accessible registry first.
- Not all Compose Specification fields behave identically between local Compose V2 and Swarm stacks; verify against your version.
- `docker compose config` validates the Compose CLI model, not Swarm scheduler behavior under `docker stack deploy`.
- Constraints live under `deploy.placement`, not Kubernetes `nodeSelector`/`affinity`.

**Protect registry credentials and provenance.** If using `--with-registry-auth`, understand how credentials distribute to Swarm agents and align with secret policies—never use it indiscriminately to mask image pull bugs.

## 22. Rolling updates, rollbacks, and placement interactions

Changing images, constraints, or resources triggers Swarm service updates to spawn replacement tasks per deploy policy.

Example:

```yaml
deploy:
  replicas: 3
  update_config:
    parallelism: 1
    delay: 10s
    order: stop-first
    failure_action: pause
  rollback_config:
    parallelism: 1
    order: stop-first
```

Meaning:

- `parallelism: 1`: updates one task per batch.
- `delay: 10s`: pauses between batches.
- `stop-first`: stops old task before starting replacement; briefly dips capacity.
- `start-first`: starts new task before stopping old one; needs **spare capacity** and hits conflicts on host-mode ports, resources, storage locks, or max-per-node caps.
- `failure_action: pause`: halts rollout on failure per policy—**never means rollback happened automatically**.
- `rollback_config`: governs how rollback runs when triggered manually or automatically.

### How placement stalls updates

With 3 replicas, `max_replicas_per_node: 1`, and only 3 eligible workers, `start-first` cannot schedule the overlapping new task because all 3 nodes already hold 1 replica. Add spare node headroom, adjust policy, or evaluate `stop-first` capacity impact beforehand rather than breaking zero-downtime promises unannounced.

### Rollback still depends on data

Image/service spec rollback does not revert **database schemas, shared volumes, or external state**. Stateful services require dedicated migration/backup/restore plans.

### A “successful” update does not prove app readiness

Swarm observes task lifecycles and configured healthchecks; apps can still fail real traffic. Verify readiness/smoke tests, logs, ingress health, and user SLOs beyond `3/3`.

## 23. When a node goes from `Down` back to `Ready`: verify before accepting tasks

A `Down` node may stem from network drops, stopped daemons, reboots, or token/certificate/hardware faults. When it recovers:

- Verify the expected kernel and Docker Engine versions booted.
- Check storage mounts, volume plugins, network overlays, firewalls/ports, and hostname/node identity.
- Inspect Docker daemon logs and containerd runtime health locally.
- Confirm node labels still match physical reality.
- Check whether availability is `Active`, `Pause`, or `Drain`; `Ready` does not equal `Active`.
- If security/compliance was impacted, keep workloads off until verified.

A clean practice is keeping the recovering node in `Drain` while running OS/Engine smoke tests, then switching to `Active` once validated. Never force an unhealthy node active just to boost node count.

## 24. Orchestration security: node labels are not hardware attestation

Node labels are operator-managed metadata. The scheduler relies on them, yet labels **never independently prove** a node possesses specific disks, TPMs, encryption, or compliance posture.

### Complementary controls

- Restrict **manager API** access and `docker node update` permissions, which govern workload placement.
- Allow only trusted admins/CI to modify labels and service placement.
- Verify asset/zone/OS/patch/hardware evidence before applying compliance labels.
- Enforce image digests, registry provenance, and vulnerability policies so untrusted images never land on sensitive nodes.
- Restrict host bind mounts, Docker sockets, `--privileged`, host networking, and volume/plugin permissions.
- Use encrypted overlay networks or TLS/secrets per threat model—never assume all traffic/data is encrypted by default.
- Audit node label edits and service updates tied to change IDs and operators.
- Back up and rotate secrets, configs, PKI, and manager state per policy.

**Constraints are not network firewalls.** `node.labels.pool==payments` restricts where tasks schedule; it never blocks other containers from touching networks or volumes. Apply isolation, auth, and encryption at proper layers.

## 25. Lab: creating a test service and draining a worker in a Swarm sandbox

This lab lets you **watch the scheduler replace an old task with a new task on another worker** and understand why spare capacity matters. It runs a sleeping Alpine service with **no published ports**, no mounted volumes, and no business data.

**Mandatory scope:** an **isolated, disposable Swarm sandbox** containing:

- One active manager `mgr-a` with Swarm command privileges.
- Two workers `worker-a` and `worker-b`, both `Ready` and `Active`.
- Both workers able to pull `alpine:3.23` from an accessible registry beforehand.
- Neither worker running **any other services, agents, or workloads needing uptime**. `drain` evicts **every Swarm service task** on the node, not just lab-labeled ones.
- Neither worker already carrying label `lab.pool`. If present, **never overwrite it**; pick a distinct key throughout the lab.
- No existing service named `placement009-demo` or colliding resources.
- No other users or workloads depending on these nodes.

**Never run the drain step on production or shared clusters**, even with a new lab service name. Without a dedicated two-worker sandbox and maintenance authority, run **only the read-only commands** in Section 25.1 and review illustrative outputs; never create a new Swarm on machines running live Docker workloads.

### 25.1. Read-only preflight on manager

```bash
docker context show
docker version
docker info --format 'swarm={{.Swarm.LocalNodeState}} manager={{.Swarm.ControlAvailable}}'

docker node ls
docker node ps worker-a
docker node ps worker-b

docker node inspect worker-a \
  --format 'role={{.Spec.Role}} availability={{.Spec.Availability}} state={{.Status.State}} labels={{json .Spec.Labels}}'

docker node inspect worker-b \
  --format 'role={{.Spec.Role}} availability={{.Spec.Availability}} state={{.Status.State}} labels={{json .Spec.Labels}}'

docker service ls --filter 'name=placement009-demo'
```

**Go/no-go criteria:** both workers are `Ready/Active`; role = `worker`; zero unrelated Swarm tasks need protection; label `lab.pool` is absent; service `placement009-demo` is absent. If any check fails, **stop before writing labels or draining**.

Record pre-lab node IDs, states, and labels so you can restore the initial state accurately.

### 25.2. Add labels in the sandbox only

```bash
docker node update --label-add lab.pool=placement009 worker-a
docker node update --label-add lab.pool=placement009 worker-b

docker node inspect worker-a --format '{{json .Spec.Labels}}'
docker node inspect worker-b --format '{{json .Spec.Labels}}'
```

We omitted this label on the manager, and the service below also requires `node.role==worker`, keeping the manager ineligible.

**Never treat labels as security proof:** here they are purely scheduler metadata for the lab.

### 25.3. Create a replicated service with hard constraints

```bash
docker service create \
  --name placement009-demo \
  --label training.scope=placement009 \
  --replicas 1 \
  --constraint 'node.role==worker' \
  --constraint 'node.labels.lab.pool==placement009' \
  alpine:3.23 \
  sh -c 'while :; do sleep 60; done'
```

This creates **one** replicated service eligible strictly on the two labeled workers—publishing no host ports, mounting no Docker socket, writing no database, and needing no ingress.

Inspect task placement:

```bash
docker service ls
docker service inspect placement009-demo --pretty
docker service ps --no-trunc placement009-demo
```

Wait until the task is `Running` (or read `ERROR` if unscheduled). **Record the actual `NODE`** from the output—Swarm may pick either `worker-a` **or** `worker-b`; never guess.

### 25.4. Target the node to drain from live output

In Bash/WSL, set the variable to **whichever node actually runs `placement009-demo.1`** per `docker service ps`:

```bash
# Example if task landed on worker-a. REPLACE with actual output.
DRAIN_NODE="worker-a"

docker node inspect "$DRAIN_NODE" \
  --format 'host={{.Description.Hostname}} availability={{.Spec.Availability}}'
docker node ps "$DRAIN_NODE"
```

Re-confirm the node is `Active` and holds no unrelated workloads. If non-lab tasks appear, **do not drain**—sandbox prerequisites no longer hold.

The next command **mutates node availability and stops Swarm tasks on that node**; run strictly inside the sandbox:

```bash
docker node update --availability drain "$DRAIN_NODE"
```

### 25.5. Observe task replacement

```bash
docker node ls
docker service ps --no-trunc placement009-demo
docker service ls
```

Illustrative output:

```text
NAME                   NODE       DESIRED STATE  CURRENT STATE
placement009-demo.1    worker-b   Running        Running ...
 \_ placement009-demo.1 worker-a   Shutdown       Shutdown ...
```

Exact output depends on Docker version and chosen node. If the initial task was on `worker-a`, `worker-b` is the remaining eligible worker; the replacement task starts there after the old task stops.

**What to verify:**

1. Drained node shows `Availability=Drain`.
2. Old task transitions to `Shutdown` or equivalent terminal historical state.
3. A **new** task is assigned to the remaining `Active` worker and reaches `Running`.
4. `docker service ls` converges to `1/1`.
5. No volume data needed migration in this lab.

If the task stalls `Pending`, do not drop constraints. Inspect `docker service ps --no-trunc`, labels/availability on the other worker, image pulls, resource capacity, and runtime errors.

### 25.6. Return the node to `Active` after the lab

```bash
docker node update --availability active "$DRAIN_NODE"
docker node ls
docker service ps --no-trunc placement009-demo
```

Setting `active` restores future scheduling eligibility. The relocated task **does not automatically jump back** to the old node, and that is expected.

Do not run `docker service update --force` just to observe rebalancing unless needed—it triggers unnecessary task replacement churn.

## 26. Lab cleanup and post-condition verification

**Delete only the lab service after verifying its scope label.**

```bash
docker service inspect placement009-demo \
  --format '{{index .Spec.Labels "training.scope"}}'
```

Expected:

```text
placement009
```

If it does not match, **do not delete**. Once verified as the lab service:

```bash
docker service rm placement009-demo
```

Confirm service/tasks are gone before removing node labels:

```bash
docker service ls --filter 'name=placement009-demo'
docker node ls
```

`docker service rm` may return before workers finish removing containers; wait for clean termination rather than running manual `docker rm` on nodes.

Once the service is removed, node availability matches preflight **`Active`**, and only lab-added `lab.pool` labels remain:

```bash
docker node update --label-rm lab.pool worker-a
docker node update --label-rm lab.pool worker-b

docker node inspect worker-a \
  --format 'availability={{.Spec.Availability}} labels={{json .Spec.Labels}}'

docker node inspect worker-b \
  --format 'availability={{.Spec.Availability}} labels={{json .Spec.Labels}}'
```

**Never run `docker node rm`, `docker swarm leave`, `docker system prune`, `docker volume prune`, or cluster-wide image cache purges.** None are part of this lab.

### If the lab is interrupted midway

- Track which nodes had availability or labels modified.
- Restore `Active` only on nodes **originally `Active` during preflight**; never activate a node pre-drained for other maintenance.
- Remove only labels created by the lab once zero services depend on them.
- Verify `training.scope=placement009` before removing the service.
- If cluster-wide quorum/network/daemon issues occur outside lab scope, **stop mutating and notify the admin**; never reset the Swarm.

### What this lab does NOT prove

Simple task relocation does not prove:

- Stateful volume migration or replication.
- Zero downtime for live client requests.
- External ingress traffic draining or TLS/client connections.
- HA across full zone outages.
- Availability during manager quorum loss.
- Security patching, OS upgrades, or data restores.

This is a **scheduler observation exercise**, not full production failover testing.

## 27. Extended exercise: inducing `Pending` with an unmatched constraint

This optional exercise is also strictly for a **disposable sandbox** with a free service name, zero dependent apps, and admin rights.

```bash
docker service create \
  --name placement009-pending \
  --label training.scope=placement009 \
  --replicas 1 \
  --constraint 'node.labels.lab.pool==never-selected' \
  alpine:3.23 \
  sh -c 'while :; do sleep 60; done'

docker service ps --no-trunc placement009-pending
```

Because no node carries `lab.pool=never-selected`, the scheduler never assigns the task. `ERROR`/`CURRENT STATE` explains why per Engine reporting.

**Learning takeaway:** one mismatched constraint stops a service from meeting desired replicas even while all Docker daemons are healthy. Fix by checking real requirements and correcting the right source—never by editing node labels arbitrarily.

Label-verified cleanup:

```bash
docker service inspect placement009-pending \
  --format '{{index .Spec.Labels "training.scope"}}'

# Run only if output equals placement009 and the service belongs to this lab:
docker service rm placement009-pending
```

This also proves `Pending` isn't always an application crash: the container may **never have been created on any worker**.

## 28. Diagnosing a service failing to reach desired replicas

Suppose `docker service ls` displays:

```text
NAME       MODE        REPLICAS
api        replicated  2/4
```

This shows two tasks running out of four desired per Swarm state, without yet explaining cause or user impact.

### Inspection sequence

```bash
docker service inspect api --pretty
docker service ps --no-trunc api
docker node ls
```

If tasks are `Pending`:

- Do constraints match labels/roles/platforms of currently `Active` nodes?
- Are nodes `Pause`/`Drain` or `Down`?
- Do resource reservations or max-per-node exceed capacity?
- Is the service global or replicated?
- Are enough nodes left after maintenance or zone outages?

If tasks are `Rejected`/`Failed`:

- Image pull, auth, manifest, or architecture errors?
- Mount, volume plugin, or bind-path issues?
- Container entrypoint, permissions, or LSM denials?
- Host-mode published port conflict?
- Missing service secrets/configs or broken overlay networks?
- Post-start app crashes, OOMs, or failing healthchecks?

### Read logs at the right layer

```bash
docker service ps --no-trunc api
docker service logs --tail 100 api
```

`docker service logs` depends on logging driver support and may omit logs if tasks never started or use unsupported backends. For runtime/daemon failures, read host journald/containerd logs **on the assigned node**, not just service logs.

### Evidence-based triage flow

```mermaid
flowchart TD
    A["Service replicas short"] --> B["docker service ps --no-trunc"]
    B --> C{"Task assigned to a node?"}
    C -->|"No / Pending"| D["Constraints, node labels/role, availability"]
    D --> E["Reservations, max per node, node Ready"]
    C -->|"Assigned yet failed"| F["Image/registry, runtime, mount/network"]
    F --> G["Host daemon logs + service logs"]
    E --> H["Apply controlled placement/capacity fix"]
    G --> H
    H --> I["Verify desired/actual, health, and SLOs"]
```

Saying “add replicas so Swarm fixes itself” makes capacity shortages worse. The scheduler cannot conjure physical nodes without separate infrastructure autoscaling.

## 29. Common pitfalls during label changes and maintenance

| Symptom | Likely cause | Verification / action |
| --- | --- | --- |
| Tasks `Pending` after adding constraint | No node carries matching label/role | `service inspect`, `node inspect`, distinguish missing label vs. topology |
| Task lands on manager despite expecting workers only | Missing `node.role==worker` constraint; manager `Active` | Inspect live placement and roles |
| Tasks bunch onto one node | No per-node limit; capacity and scheduler chose it | Check `max_replicas_per_node`, spread, node resources |
| `spread` preference isn't strictly even | Soft preference, missing labels, uneven node capacity | Compare zones/labels and actual placement |
| No replacement spawns after `drain` | Insufficient eligible nodes or resources | `service ps --no-trunc`, reservations/availability |
| Node back to `Active`, tasks stay elsewhere | Swarm does not force instant rebalance | Keep if SLOs hold; plan controlled update if needed |
| Global service loses agent on drained node | One task/node; no spare task added elsewhere | Host monitoring and gap runbooks |
| App has `Running` tasks yet returns 503 | Unready app, DB/auth failure, ingress fault | Readiness checks, external smoke tests, app logs |
| Manager disconnects after reboot | Quorum, Raft network/TLS, Engine startup | `node ls` from reachable manager; control-plane health |
| Host drained/rebooted yet clients still fail | LB still routes to ingress node or replicas short | Check external LB, ingress mode, networking |
| Task moves node and DB appears empty | Local volume stayed on old node | Inspect live mounts, data recovery, storage design |
| Bind mount fails on new worker | Source path/UID/permissions missing | Check host path, mount metadata, node provisioning |
| `amd64`-only image fails on `arm64` node | Platform/manifest mismatch | Check node platform, image manifest, pin digests |
| `start-first` update hangs waiting | No headroom/port/mount compatibility for overlap | Check `max_replicas_per_node`, update order, reservations |
| Node `Ready` yet receives zero tasks | Availability `Pause`/`Drain` or unmet constraints | `node ls` and `node inspect .Spec.Availability` |
| Nodes carry inaccurate compliance labels | Unverified inventory; host changed zone/disk | Asset audits and label change reviews |
| Compose-deployed service missing from `docker service ls` | Used `docker compose up` instead of Swarm | Separate Compose projects from Stacks/Services |
| Scheduling breaks after deleting labels | Constraints relied on removed labels | Audit labels/placement and change history |
| Manager maintenance blocks cluster updates | Lost Raft quorum | Quorum check; maintain one manager at a time |
| Drained node still receives ingress traffic | Routing mesh remains active on host | Drain LB and check node/ingress paths |
| Worker cannot pull private image | Registry auth/token/CA invalid | Image digest/registry reachability and credentials policy |

## 30. Capacity planning before draining: essential math

Suppose an API runs three replicas, each reserving 0.5 CPU and 256 MiB RAM. Three workers each have exactly 0.5 CPU and 256 MiB free for the API.

```text
Before drain:
worker-a: api.1  (0.5 CPU, 256 MiB)
worker-b: api.2  (0.5 CPU, 256 MiB)
worker-c: api.3  (0.5 CPU, 256 MiB)

Drain worker-a:
worker-b: zero free CPU/memory reservation left
worker-c: zero free CPU/memory reservation left
api.1 replacement: Pending
```

Even **without** `max_replicas_per_node: 1`, reservation capacity blocks the replacement task. With `max_replicas_per_node: 1`, adding RAM to `worker-b` still wouldn't permit a second replica without changing placement rules.

### Preparing capacity properly

- Keep at least one **eligible spare node** matching labels/role/platform, or an approved plan to scale/reduce replicas temporarily.
- Reserve overhead for OS, daemon, logging, networking, page cache, and co-located services.
- Measure real resource pressure, not only declared reservations.
- Check image/volume disk capacity and pull times on spare nodes.
- Check fault domains: a spare worker in the same rack/zone may not meet HA targets.
- For `start-first` updates, size extra capacity **above** steady-state replicas.

Never scale replicas up before maintenance on an already capacity-starved cluster—it spawns more Pending tasks and increases registry/network load.

## 31. Common misconceptions

| Statement | True or false? | Explanation |
| --- | --- | --- |
| “Swarm placement constraints are just hints.” | **False** | Constraints are mandatory conditions |
| “`spread` guarantees one replica per AZ.” | **False** | Soft preference; never replaces capacity/topology |
| “`node.labels.zone` and `engine.labels.zone` are identical.” | **False** | Distinct sources and lifecycles |
| “A 3-replica service always spans three hosts.” | **False** | Scheduler can co-locate replicas on one node |
| “`max_replicas_per_node: 1` creates spare nodes automatically.” | **False** | Leaves tasks `Pending` when nodes are scarce |
| “A `Ready` node always accepts tasks.” | **False** | Availability, constraints, resources, and runtime still govern |
| “`pause` stops all running tasks immediately.” | **False** | `pause` blocks new tasks while keeping existing ones |
| “`drain` affects only the one service I'm inspecting.” | **False** | `drain` evicts all Swarm service tasks on that node |
| “`drain` shuts down the Docker daemon and reboots the host.” | **False** | Alters availability only; never shuts down hosts |
| “`drain` migrates standalone containers and local Compose.” | **False** | Applies solely to Swarm-orchestrated tasks |
| “`drain` live-migrates running processes/containers.” | **False** | Spawns fresh replacement tasks on other nodes |
| “Draining a node stops external LBs from hitting it.” | **False** | Routing mesh/ingress and LBs act independently |
| “Draining a manager removes it from Raft.” | **False** | Manager role/quorum is independent of availability |
| “Losing quorum instantly stops all running containers.” | **False** | Data plane may continue while control/scheduling breaks |
| “Setting `Active` post-maintenance auto-rebalances tasks.” | **Not guaranteed** | Stable tasks usually stay put |
| “`docker service update --force` is completely harmless.” | **False** | Recreates tasks per update policy |
| “Local named volumes sync across workers automatically.” | **False** | Local volumes stay per node; need storage design |
| “Identical bind-mount paths mean identical data.” | **False** | Each host holds its own filesystem |
| “`Running` task means healthy app and accurate data.” | **False** | Verify health/readiness and business checks |
| “Placement constraints act as network firewalls.” | **False** | Constrain task placement only |
| “`docker compose up` deploys multi-node Swarm services.” | **False** | Local Compose differs from `docker stack deploy` |
| “Editing a constraint in YAML updates runtime immediately.” | **False** | Must deploy/update the service spec and verify |
| “If no node matches, Swarm skips the constraint.” | **False** | Tasks remain `Pending` to honor constraints |
| “One manager plus two workers equals control-plane HA.” | **False** | Single manager breaks quorum if lost |
| “Extra managers mean zero quorum checks needed before reboot.” | **False** | Verify quorum before every change |
| “`3/3` replicas means zero-downtime guaranteed.” | **False** | Ingress, readiness, DBs, zones, and SLOs can still fail |

## 32. Sample runbook: maintaining a worker in production Swarm

Tailor runbooks to your organization's topology, infrastructure, OS, data, security, and HA needs. **Never run this template blindly as an automated script on unverified clusters.**

```text
CHANGE_ID: SWARM_NODE_MAINTENANCE_<ID>

A. DEFINE SCOPE
   - Swarm cluster and manager endpoint: ...
   - Node ID/hostname/asset/failure domain: ...
   - Role, Status, Availability, Manager Reachability: ...
   - Swarm tasks (replicated/global) and standalone workloads: ...
   - Owner/approver/on-call contacts: ...

B. ASSESS WORKLOAD MIGRATION READINESS
   - If node goes offline: does manager quorum hold?
   - Which nodes match constraints, labels, platforms?
   - Spare CPU/memory reservations; max replicas per node?
   - Can volumes/bind mounts/DB state move safely?
   - Images/registry, secrets/configs, storage/network plugins?
   - External LB, ingress/host publish mode, active connections?
   - SLO/RTO/RPO, backups/restores, and rollback?

C. GO / NO-GO
   - Staging/canary results: ...
   - Replica counts and spare capacity: ...
   - Maintenance window and comms: ...
   - Stop/rollback criteria: ...
   - Approver: ...

D. EXECUTE
   - Drain upstream LB traffic if topology requires.
   - Set Availability=Drain on exact node ID.
   - Watch service ps/replicas and app readiness.
   - If replacement stalls Pending/Failed: STOP and investigate.
   - Perform OS/Engine/host maintenance only once conditions clear.

E. RECOVER
   - Verify host/Engine/manager state, storage, and networking.
   - Confirm Node Ready, labels, platform, and resources.
   - Set Availability=Active upon sign-off.
   - Re-enable LB per health policy.
   - Avoid forced rebalancing unless genuinely required.

F. CLOSE CHANGE
   - Verify desired/actual replicas and global agents.
   - Verify business health, error rates, p95/p99, SLOs.
   - Verify volumes/data integrity, logs, secrets, and networks.
   - Confirm manager quorum, node health, and stable task history.
   - Archive evidence, incident review, owner, and follow-ups.
```

### Mandatory stop conditions before rebooting

- Manager quorum would break because the target node is a critical manager.
- Required replica counts fail to recover after drain when downtime isn't approved.
- Stateful volumes lack backups, replication, or valid restore paths.
- Insufficient eligible nodes or spare capacity exist.
- External LBs still route to the host with no traffic-drain path.
- Replacement nodes lack working images/registry/network/secret/volume plugins.
- Node ID/context is unverified or rollback steps are missing.

In any of those cases, call **NO-GO** and escalate to authorized owners. Never delete hard constraints just to force replica counts up.

## 33. Self-check questions and exercises

**Exercise 1 — Roles.** A Swarm has one manager and two workers. If the manager loses connectivity completely, what happens to the control plane vs. running containers? Why don't the two workers promote themselves into managers?

**Exercise 2 — Three states.** `docker node ls` reports `worker-a` as `Ready / Drain`. Can it accept new service tasks? Which container types can still exist on that host?

**Exercise 3 — Label sources.** A service constraint checks `node.labels.disk==ssd`, yet the operator configured only `engine.labels.disk=ssd`. Why does the task stay `Pending`?

**Exercise 4 — Hard vs. soft.** Contrast `node.labels.zone==az-a` with `spread=node.labels.zone`. Which guarantees tasks run solely in `az-a`?

**Exercise 5 — Max per node.** A service needs three replicas with `max_replicas_per_node: 1`, yet only two eligible workers exist. Should you place two replicas on `worker-a` to reach `3/3`?

**Exercise 6 — Pause and drain.** A worker runs two tasks. To halt new assignments while keeping the two running tasks intact, which availability state do you choose? When choose the other?

**Exercise 7 — Removing node labels.** An engineer removes `pool=app` from a worker running an API constrained by `node.labels.pool==app`. Why plan carefully and inspect task history?

**Exercise 8 — Local volumes.** A database uses the `local` driver; its task recreates on another worker with an empty DB. Can you conclude Docker deleted data on the old worker?

**Exercise 9 — Manager quorum.** In a 3-manager cluster, one manager is already `Down`. Can you reboot a second manager while keeping quorum?

**Exercise 10 — Drain and ingress.** A worker is `Drain`ed with zero local API tasks left, yet external LBs still send requests to its IP. Under which publish mode does this happen?

**Exercise 11 — Host publishing.** A service publishes with `mode=host`. Why does moving a task across nodes change where the published port listens?

**Exercise 12 — Pending.** `docker service ps --no-trunc` reports no suitable node even though `docker node ls` shows two `Ready` workers. List at least five reasons scheduling can still fail.

**Exercise 13 — Global services.** A monitoring agent runs in `global` mode. Does draining `worker-a` spawn a compensating second agent on `worker-b` to keep total count constant?

**Exercise 14 — Active.** After maintenance, an operator returns `worker-a` to `Active`, yet the API stays on `worker-b/worker-c`. Is this a bug? If relocation is desired, what must be evaluated?

**Exercise 15 — Compose and Stack.** A dev team writes `deploy.placement.constraints` and runs `docker compose up` on a laptop. Which command deploys Swarm services across multiple nodes?

**Exercise 16 — Reservations.** A replica stays `Pending` after a drain despite matching node labels. Distinguish reservations from limits, and list metrics/configs to check next.

**Exercise 17 — Compliance.** An operator suggests adding `compliance=pci` to every node just to make a service start. Why is that dangerous?

**Exercise 18 — Update order.** A service has three replicas across exactly three eligible nodes with `max_replicas_per_node: 1`. What goes wrong when updating the image with `start-first`?

**Exercise 19 — Lab.** `placement009-demo` runs one replica with two eligible workers. After draining the task-hosting worker, what evidence proves task replacement succeeded? What remains unproven about HA?

**Exercise 20 — Runbook.** A Swarm worker runs a stateless API alongside a standalone `docker run` container and local bind mounts. What does Swarm `drain` leave untouched?

**Exercise 21 — Failure domains.** Four workers sit in one rack, each running one replica. Does this tolerate losing the rack?

**Exercise 22 — Controlled changes.** Tasks cluster on an unintended node. A team proposes changing labels, constraints, preferences, resource reservations, and CPU limits all at once. Why does that make verification hard?

### Guided answers

1. A single manager is a control-plane single point of failure; losing it halts orchestration even though running containers can persist temporarily. Workers never self-promote.
2. `Ready` reflects connectivity; `Drain` stops accepting/retaining Swarm service tasks. Standalone containers and local Compose workloads can remain on the host.
3. `node.labels` differs from `engine.labels`. The constraint looks for an unset Swarm node label.
4. `node.labels.zone==az-a` is a hard constraint; `spread` is a soft preference.
5. No. With two nodes capped at 1 task/node, the service holds `2/3` with the third `Pending`.
6. Choose `Pause` to retain tasks while blocking new ones; choose `Drain` to actively stop/relocate Swarm tasks.
7. Labels alter node eligibility and scheduling. Require a change window, before/after captures, `service inspect`, and `service ps`; never expect instant auto-rebalancing.
8. No. The old local volume likely remains on the original worker while the new worker spun up a blank volume. Inspect mounts, backends, data paths, and backups.
9. No. Three managers require quorum of two; rebooting a second leaves one reachable and breaks quorum.
10. `mode=ingress` uses the routing mesh to accept traffic on taskless nodes while host/network stay up; drain external LBs independently.
11. Host mode binds published ports only on task-hosting nodes; LBs/discovery must update backend endpoints whenever tasks move.
12. Workers might be `Pause`/`Drain`, fail constraints/labels/roles/platforms, lack reservation capacity, hit max-per-node caps, miss images/runtime dependencies, or actually be `Down`.
13. No. Global services place one task per eligible node; they never double up on surviving nodes.
14. No. `Active` merely allows future scheduling; evaluate update policies, downtime, data, and capacity before forcing task replacements.
15. `docker stack deploy -c stack.yml NAME` from a manager using built/pushed images. `docker compose up` targets a single Engine endpoint.
16. Reservations govern scheduler admission; limits cap runtime usage. Check `service ps` ERROR, resource capacity, per-node caps, and live pressure.
17. Compliance labels require verified asset evidence and approvals; mislabeling runs sensitive workloads on non-compliant hosts.
18. No spare eligible node exists for the new task before stopping the old one. Add spare nodes or use `stop-first` with planned disruption.
19. Old task `Shutdown`, new task `Running` on the other eligible worker, service `1/1`, node `Drain`. Does not prove external LB failover, data HA, multi-zone survival, or zero downtime.
20. Swarm `drain` ignores standalone containers, local data, LB connections, and host reboots—address each explicitly in runbooks.
21. No. Losing the rack loses all four workers. True HA requires separate failure domains, accurate zone labels, spare capacity, and data/ingress HA.
22. Changing many variables simultaneously causes task churn and masks which fix worked. Collect baselines, isolate cause, limit changes, canary, and verify/roll back against SLOs.

## Official references

- [Docker Docs – Swarm mode overview](https://docs.docker.com/engine/swarm/): manager/worker architecture, services/tasks, and orchestration.
- [Docker Docs – Manage nodes in a swarm](https://docs.docker.com/engine/swarm/manage-nodes/): inspecting nodes, labels, and node availability.
- [Docker Docs – Drain a node on the swarm](https://docs.docker.com/engine/swarm/swarm-tutorial/drain-node/): draining, replacing tasks, and restoring active state.
- [Docker Docs – Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): replicated/global modes, constraints, preferences, and update policies.
- [Docker Docs – Raft consensus in Swarm](https://docs.docker.com/engine/swarm/raft/): manager quorum and fault tolerance.
- [Docker Docs – Swarm administration guide](https://docs.docker.com/engine/swarm/admin_guide/): administering and recovering managers.
- [Docker CLI – docker node update](https://docs.docker.com/reference/cli/docker/node/update/): `--availability` and label management.
- [Docker CLI – docker node inspect](https://docs.docker.com/reference/cli/docker/node/inspect/): metadata, labels, and availability.
- [Docker CLI – docker service create](https://docs.docker.com/reference/cli/docker/service/create/): constraints and preferences.
- [Docker CLI – docker service update](https://docs.docker.com/reference/cli/docker/service/update/): modifying service specs.
- [Docker CLI – docker service ps](https://docs.docker.com/reference/cli/docker/service/ps/): service task history and placement.
- [Docker Docs – Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/): stacks vs. local Compose.
- [Docker Compose – Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/): placement and update policies.
- [Docker Docs – Swarm ingress routing mesh](https://docs.docker.com/engine/swarm/ingress/): ingress vs. host publishing and external load balancing.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): volume lifecycles and storage drivers.
- [Docker Docs – Overlay networks](https://docs.docker.com/engine/network/drivers/overlay/): connecting nodes and services.

## Conclusion

**Placement control in Docker Swarm is a matter of policy and infrastructure capacity, not merely picking node names.** Placement constraints restrict eligible nodes strictly; placement preferences guide distribution softly; and resource reservations, node availability, and `max_replicas_per_node` ultimately govern whether replicas schedule. When the cluster lacks eligible nodes, leaving tasks `Pending` is **safer** than silently violating constraints.

During maintenance, keep `Active`, `Pause`, and `Drain` distinct. `Drain` stops and replaces **Swarm service tasks**, yet never live-migrates processes, transfers local volumes, touches standalone containers, removes hosts from external LBs, or changes manager quorum. Returning a node to `Active` never forces automatic task rebalancing. On managers, verify quorum **before rebooting**; on stateful services, verify backups, replication, and storage placement **before relocating tasks**.

A solid runbook always opens with inventory and go/no-go checks, sizes **eligible spare node** capacity, protects data, preserves rollback paths, drains traffic at the right layers, monitors both scheduler and app health, and only then maintains the host. Measuring outcomes via task placement, replica counts, readiness, errors/latency, and data consistency makes Swarm operations predictable, prevents mislabeling/unplanned-drain outages, and preserves service quality across node changes.
