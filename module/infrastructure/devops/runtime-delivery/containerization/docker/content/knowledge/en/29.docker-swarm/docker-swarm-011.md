# Maintaining Manager Quorum and Cluster Availability Limits

A team runs a Java app alongside Redis, PostgreSQL, and a reverse proxy on Docker Swarm. The cluster has three managers and several workers. When one manager shuts down for maintenance, services continue operating. Yet after a second manager loses connectivity, operators can no longer update services, create new secrets, or scale replicas—even though some containers still return HTTP 200. The team mistakenly assumes: “One manager is still up, so Swarm should keep working.”

The root cause is that **Docker Swarm managers use Raft consensus**. Administrative state changes in the cluster require agreement from a **strict majority of the configured manager membership**. Three managers require at least two participating; one remaining manager lacks quorum. Losing quorum does not immediately stop running containers, yet blocks orchestration and service recovery—a critical limit when assessing high availability.

This lesson sits in the **Docker Swarm** chapter of the Docker module, connecting Docker Engine, images/containers, networking, volumes, BuildKit, Compose, resource controls, and deployment security. The focus is **preserving manager quorum and understanding cluster availability boundaries** rather than merely counting running containers.

**After this lesson**, you will be able to explain manager/worker/Raft roles, calculate quorum and fault tolerance for 1–7 managers, plan manager placement across failure domains, distinguish control-plane availability from application availability, run read-only pre-maintenance checks, understand why `drain` does not help quorum, recognize network partition risks, plan safe quorum backups and recovery, and design incident runbooks when a cluster loses orchestration authority.

> **Principle:** Quorum enables Swarm's management plane to make consistent decisions; it **does not guarantee** that containers, networks, data, or application SLOs stay available. A cluster with quorum can still suffer app outages; a cluster lacking quorum may leave some running processes up while losing the ability to reconcile desired state.

## 1. Which components does Docker Swarm orchestrate?

### 1.1. Node, manager, worker, service, and task

Docker Swarm mode unifies multiple Docker Engines into a cluster with two core node roles:

- **Manager nodes:** maintain desired cluster state, serve management APIs, and orchestrate scheduling; managers replicate state via Raft consensus.
- **Worker nodes:** accept assignments from managers and execute assigned **tasks**. Workers do not vote in Raft.
- **Service:** declares desired state—image, 4 replicas, networks, resources, and update policies.
- **Task:** scheduled unit assigned to a node, usually backed by one container across the task's lifecycle.
- **Stack:** group of services/networks/secrets/configs deployed via `docker stack deploy`, distinct from local `docker compose up`.

Managers can also execute tasks if their availability allows. **Manager role** and **task scheduling availability** are two independent axes.

~~~mermaid
flowchart TB
    ADMIN["Docker CLI / CD pipeline"] -->|"Manager API"| LEADER["Manager A<br/>Leader"]
    LEADER <-->|"Raft state / votes"| M2["Manager B<br/>Reachable"]
    LEADER <-->|"Raft state / votes"| M3["Manager C<br/>Reachable"]
    M2 <-->|"Raft communication"| M3
    LEADER -->|"Desired state / task assignment"| W1["Worker 1"]
    LEADER -->|"Desired state / task assignment"| W2["Worker 2"]
    LEADER -->|"Desired state / task assignment"| W3["Worker 3"]
    W1 --> APP1["API task"]
    W2 --> APP2["API task"]
    W3 --> DB["Worker task"]
~~~

**Diagram note:** real management traffic uses multiple TLS/network flows and distributed state; not every API call or task update travels strictly through Manager A along one physical wire. What matters is that **only a Raft-elected leader backed by quorum** can commit consensus-requiring state changes.

### 1.2. What lives inside Swarm manager state?

Raft managers store administrative metadata such as:

- Node inventories, roles, and cluster membership.
- Service specs, task desired states, replicas, and orchestration objects.
- Network, config, and secret metadata needed for Swarm administration.
- Orchestration and cluster configuration state.

Never assume Raft replicates **all application data**. A PostgreSQL volume sitting on one host is not copied by Raft to other hosts. **Swarm Raft never replaces database replication, distributed storage, or backups.**

### 1.3. The role of the leader

Managers maintain consensus and elect a **leader** to coordinate cluster decisions. If the current leader fails while enough managers survive to keep quorum, survivors can **elect a new leader** and resume administration after a brief election pause.

Without a majority, the system **cannot validate an authoritative leader for new writes**. This intentionally prevents two partitioned halves of a network from both claiming control.

## 2. Quorum formula and fault tolerance

### 2.1. Quorum is an absolute majority of managers

Given `N` managers configured as members of the current Raft set:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Where:

- `N`: total **configured manager members** in Raft, not merely those currently online.
- `Q`: minimum managers able to communicate/agree to form a majority.
- `F = N - Q`: maximum manager failures tolerated before losing quorum, assuming survivors stay connected with no other faults.

~~~text
N = 3 managers
Q = floor(3 / 2) + 1 = 2
F = 3 - 2 = 1
~~~

**Never recount N as 2 simply because one manager in a 3-node cluster powered off.** An unreachable member remains part of the quorum denominator until explicitly removed via an authorized quorum-backed membership change or disaster recovery procedure.

### 2.2. Quorum table for 1 to 7 managers

| Configured managers (N) | Quorum required (Q) | Max failures tolerated (F) | Notes |
|---:|---:|---:|---|
| 1 | 1 | 0 | Fits labs; zero manager HA |
| 2 | 2 | 0 | Tolerates zero manager losses |
| 3 | 2 | 1 | Common for compact, resource-efficient HA |
| 4 | 3 | 1 | Tolerates no more failures than 3 managers |
| 5 | 3 | 2 | Survives losing two managers if remaining three stay connected |
| 6 | 4 | 2 | Tolerates no more failures than 5 managers |
| 7 | 4 | 3 | Higher tolerance at higher Raft overhead |

Docker recommends an **odd number of managers**, typically 3 or 5, and advises against excessive manager counts (official docs commonly recommend capping around 7 managers). Table values reflect **manager quorum fault tolerance**, not quantified uptime percentages or SLAs.

### 2.3. Why odd counts beat even counts

Moving from 3 to 4 managers:

~~~text
3 → quorum 2 → tolerates 1 failure
4 → quorum 3 → tolerates 1 failure
~~~

Adding a fourth manager **adds zero failure tolerance**. Moving from 4 to 5:

~~~text
4 → quorum 3 → tolerates 1 failure
5 → quorum 3 → tolerates 2 failures
~~~

Fault tolerance rises. Therefore, never add an even-numbered manager just to “have more managers.”

One manager works for learning labs, providing **zero control-plane HA**. Two managers require both online for quorum, offering worse availability than one manager if either drops!

### 2.4. Never confuse node crashes with network partitions

Formula `F` assumes surviving managers can reach each other. If 5 healthy managers partition into groups of 2 and 3:

- The **3/5** side holds quorum and keeps administering.
- The **2/5** side lacks quorum and cannot elect an authoritative leader for state writes.
- A **2–2–1** three-way split leaves **no group** reaching 3/5 even though zero managers crashed.

Quorum depends on **connectivity and consensus**, not whether VMs answer pings or `dockerd` stays up.

## 3. Manager failures: what keeps running and what gets blocked?

### 3.1. When quorum survives

Suppose a 3-manager cluster loses one manager, leaving 2/3 reachable. If the leader died, survivors elect a new leader. Management calls pause briefly during detection/election, then resume once stable.

- Services can be managed, scaled, updated, and tasks scheduled once the control plane stabilizes.
- Workers continue running active tasks.
- If a worker fails, the scheduler can reconcile desired state onto remaining eligible nodes.
- The dead manager **does not replace itself physically**; operators must repair/replace the node to restore fault tolerance.

**Keeping quorum does not guarantee zero impact when a manager drops.** Election delays, network hiccups, and resource shifts still cause real effects.

### 3.2. When quorum is lost

Suppose a 3-manager cluster drops to one reachable manager:

- New administrative changes cannot be committed reliably via Raft.
- `docker service update`, `docker service scale`, secret/config edits, node joins, and spec updates fail or stall.
- Read commands like `docker node ls`/`docker service ls` may fail or report stale/untrusted results when control plane stalls.
- **Tasks already running on workers or surviving managers can keep running** and serving traffic if networks and storage hold.
- **Self-healing on task/node failures is not guaranteed**, since rescheduling requires control-plane consensus.
- Ingress routing, discovery, overlays, and storage may also suffer depending on the underlying outage—never assume 100% survivability.

**Never interpret “containers still return 200” as “Swarm can self-heal.”** Running apps can stay alive while replica replacement and config updates are completely frozen.

### 3.3. Control plane vs. data plane

~~~mermaid
flowchart LR
    subgraph CTRL["Control plane"]
      M1["Manager A"] --- M2["Manager B"]
      M2 --- M3["Manager C"]
      M3 --- M1
    end
    subgraph DATA["Data plane / application"]
      W1["Worker: api replica 1"] --- IN["Routing mesh / overlay"]
      W2["Worker: api replica 2"] --- IN
      DB["Stateful database / volume"] --- IN
    end
    CTRL -.->|"Syncs desired state and task assignments"| DATA
    CLIENT["Client"] --> IN
~~~

- **Control-plane availability:** Raft managers hold quorum, an active leader, and working management APIs.
- **Data-plane availability:** traffic reaches live containers over working network routes and healthy dependencies.
- **Business-service availability:** end-to-end transactions succeed within SLOs, including databases, secrets, auth, and persistence.

These three layers are **related yet independent**. Losing quorum might not drop HTTP requests instantly; having full quorum cannot rescue a single-disk database after disk corruption.

## 4. Availability limits frequently misjudged

### 4.1. Swarm never makes an app “highly available” by itself

A service declaring `replicas: 3` states desired count, not proven HA:

- The scheduler can place multiple tasks on one node without anti-co-location rules and capacity.
- All replicas might hit one single-point-of-failure database.
- All three might rely on one broken shared storage mount or misconfigured DNS/TLS.
- Shallow healthchecks probing localhost miss end-to-end breakage.
- Published ports/routing mesh might be blocked from clients by firewalls.
- Aggressive update policies can knock out all replicas simultaneously.

Thus both **manager quorum** and **application-level HA design** are mandatory.

### 4.2. Worker loss vs. manager loss

| Event | Primary impact | While manager quorum remains |
|---|---|---|
| One worker goes down | Tasks on that worker stop | Scheduler can replace tasks on other eligible nodes |
| Workload-free manager goes down | Reduces Raft/management redundancy | Quorum holds if survivors form a majority |
| Workload-running manager goes down | Loses both a Raft vote and app tasks | Replacement tasks schedule; leader failover runs if needed |
| Manager quorum lost | Consistent Swarm administration stops | Scheduler cannot reliably restore desired state |
| DB volume on one host corrupts | Business data impacted | Raft quorum cannot restore application records |
| Ingress/LB network breaks | Clients fail despite running tasks | Fix data-plane paths; quorum never ensures HTTP reachability |

### 4.3. SLAs cannot be derived from the quorum formula

Quorum `Q` is a consensus threshold, **not an uptime percentage**. Real SLA modeling requires evaluating:

- Component availability, fault domains, MTTR, and network quality.
- Failure detection, leader election, and task scheduling latency.
- Worker headroom and actual replica distribution.
- Readiness checks, graceful shutdown, and update policies.
- Persistence, DB replication, backups, and restore speeds.
- Ingress/VIP/load-balancer resilience.
- On-call runbooks, monitoring, and safe deployment practices.

Never claim “5 managers = 99.99% uptime” without failure models, incident data, and supporting app architecture.

## 5. Placing managers across failure domains

### 5.1. Eliminate shared single points of failure among managers

Failure domains include racks, power circuits, hypervisors, availability zones (AZs), switches, subnets, disk controllers, and storage backends. **Three managers hosted on one physical server/hypervisor** fail together when that hypervisor crashes.

Three managers across three AZs:

~~~text
Zone A       Zone B       Zone C
Manager 1    Manager 2    Manager 3
   1            1            1
~~~

Losing one AZ leaves **2/3 managers**, retaining quorum if links between the two surviving AZs stay up.

### 5.2. Five managers across three AZs

~~~text
Zone A       Zone B       Zone C
M1, M2       M3, M4       M5
  2             2          1
~~~

Losing Zone A or B leaves **3/5** (quorum holds). Losing Zone C leaves **4/5** (quorum holds). However, a **prolonged cross-zone outage or network partition** preventing three survivors from reaching each other still breaks quorum.

| Five-manager placement | Severe AZ outage | Post-outage quorum |
|---|---|---|
| 3 + 2 across two AZs | Lose AZ holding 3 managers | 2/5 → **quorum lost** |
| 2 + 2 + 1 across three AZs | Lose AZ holding 2 managers | 3/5 → **quorum holds** |
| 1 + 1 + 1 + 1 + 1 across five AZs | Lose one AZ | 4/5 → **quorum holds** |

Don't optimize solely for AZ counts: weigh inter-AZ latency, network reliability, cost, access/DR paths, and hidden shared infrastructure.

### 5.3. Manager latency and link stability matter

Raft needs steady inter-manager communication. Spreading managers across high-latency or lossy WAN regions causes **election churn, commit delays, and quorum drops**. Never stretch one Raft set across distant regions just to check an “HA” box over unreliable links.

For geographic DR, prefer **multiple independent clusters** paired with dedicated data/traffic failover strategies rather than stretching Raft over unstable links.

### 5.4. Manager anti-affinity is an infrastructure responsibility

Docker Swarm **cannot protect managers if all manager VMs share one failing hypervisor**. Separate VMs, disks, and networks at the cloud/virtualization/physical layer. Placement constraints/preferences guide service workloads, **never Raft quorum hosting**.

## 6. Recommended manager counts by risk profile

| Environment | Topology to consider | Trade-offs |
|---|---|---|
| Single-machine lab | 1 manager (can be sole node) | Zero manager fault tolerance |
| Small cluster needing control-plane HA | 3 managers across separate failure domains | Tolerates 1 failure; needs ≥2 online |
| Critical cluster across ≥3 failure domains | 5 managers if ops capacity supports | Tolerates 2 failures; higher resource/ops cost |
| Clusters requiring 3-manager loss tolerance | 7 managers in special cases | Higher consensus overhead and complexity |
| 2 or 4 managers just to “split evenly” | Reconsider topology | Wastes resources without improving fault tolerance |
| >7 managers in one Swarm | Generally avoid | Raft consensus overhead degrades stability |

**Never make “every worker a manager.”** Scale workers freely with workload demand while keeping the manager set small and steady. Extra managers add zero usable app capacity while slowing Raft.

## 7. `drain`ing a manager vs. `demote`ing a manager

### 7.1. Manager role

A node is a **manager** whenever it participates in Raft consensus and orchestration. Simultaneously, its task-scheduling availability can be:

- `active`: scheduler can place tasks on it.
- `pause`: rejects new tasks while keeping running tasks per lifecycle rules.
- `drain`: evicts/stops relocatable tasks off the node per desired state.

None of these three **alter the manager role** or Raft vote count.

### 7.2. What does `drain` do?

~~~bash
# Illustrative syntax only; requires quorum and authorization on lab cluster.
docker node update --availability drain MANAGER_NODE
~~~

Instructs Swarm **not to schedule/keep service tasks** on that node while leaving it in Raft unless demoted/removed. Useful for dedicating managers to control-plane duties or evacuating workloads pre-maintenance, yet:

**`drain` never removes a manager from quorum, never lowers N, and never proves you can power off that manager safely.**

When workers lack spare capacity, draining managers drops replicas or stalls tasks `Pending`. Never drain on overloaded clusters without checking capacity first.

### 7.3. `demote` alters role and Raft membership

~~~bash
# EXAMPLE: perform only in a maintenance window after verifying quorum.
docker node demote MANAGER_NODE
~~~

Demoting a manager to worker modifies Raft membership—a **high-impact control-plane change** requiring quorum and careful post-change manager sizing.

Example in a 3-manager cluster:

- Demote one healthy manager → 2 manager members remain.
- With N=2, new quorum is **2**, leaving zero manager fault tolerance.
- Losing either remaining manager afterward **breaks quorum**.
- Therefore, never “demote to lower quorum” without replacing capacity cleanly.

### 7.4. `promote`ing a worker doesn't create instant HA

~~~bash
# EXAMPLE: run only while quorum holds and target node qualifies.
docker node promote WORKER_NODE
~~~

Promoting requires quorum, manager permissions, and healthy host/network/cert states. Check failure domains, disks, resources, networking, and target manager count beforehand. Promoting 3→4 **adds zero fault tolerance**; adding a fifth manager only makes sense if targeting two-failure tolerance.

**Manager role is not a “boost node health” switch.** Promote only trusted, hardened, monitored nodes.

## 8. Networking and security for Raft and overlays

### 8.1. Separating Swarm traffic flows

Docker Swarm mode typically relies on these ports/protocols:

| Port / protocol | Primary role | Security note |
|---|---|---|
| TCP 2377 | Cluster management/control traffic to managers | Permitted nodes only; never public |
| TCP/UDP 7946 | Node discovery and inter-node gossip | Bidirectional access per topology |
| UDP 4789 | VXLAN overlay data-plane traffic | Trusted node network only; never Internet |
| Published service ports | Client ingress to services | Governed by LB/firewall/port publishing |
| Admin SSH/TLS Engine API | Docker host/cluster administration | Strict identity, network, and audit controls |

Ports reflect common defaults and can change with custom flags/network configurations. **Never open Swarm ports to the public Internet** trying to “fix quorum.” VXLAN/overlay paths especially belong strictly inside segmented node management networks.

### 8.2. Raft and TLS

Swarm handles node certificates and encrypted management communications by default per Docker Engine design. Operators must still govern:

- Who can view join tokens and join new managers.
- Firewall rules restricting management/overlay access to valid hosts.
- Time synchronization and certificate rotation lifecycles.
- Scheduled rotation of credentials, CAs, and join tokens per runbook.
- Host hardening, SSH/MFA, and Docker socket permissions.

**Manager join tokens are high-privilege secrets**; never paste `docker swarm join-token manager` into public tickets. Never hand manager tokens to unvetted hosts just to “add another voter.”

### 8.3. Network faults can mimic dead managers

A manager whose `dockerd` process is healthy still drops out of consensus if:

- TCP 2377 is blocked between managers.
- NIC/network partitions drop Raft traffic.
- DNS/advertise addresses point wrongly.
- Clock skew or expired certificates break mutual TLS.
- CPU/disk saturation starves timely Raft responses.

To consensus, that manager **contributes zero votes**. Fix the broken network or resource fault—never initialize a competing cluster alongside the existing one.

## 9. Manager resources and Raft state durability

### 9.1. Managers need steady resources

An overloaded manager stalls even without powering off. Monitor:

- CPU/memory usage, scheduler latency, and `dockerd` responsiveness.
- Disk I/O latency, free disk space, and filesystem health backing Raft.
- Network RTT, packet loss, and port/route stability between managers.
- Docker Engine version compatibility during upgrades.
- System clocks, certificates, logs, and manager error alerts.
- Service/task/node scale and desired-state churn rate.

**Mathematical quorum means little if managers cannot flush Raft logs or talk reliably.**

### 9.2. Should managers run application workloads?

Swarm schedules tasks onto managers while `active`. Heavy CPU/RAM/disk workloads can starve Raft and the control plane.

When workers hold enough headroom, you can **evaluate and `drain` managers** to keep app tasks off them. That stabilizes control-plane resources, though it never fixes network/disk faults or adds quorum redundancy.

**Never drain all managers before checking whether a critical DB service is pinned to managers.** Audit constraints, capacity, and persistent volumes first.

### 9.3. Raft state is not an image or data backup

Swarm stores cluster data inside Docker's state directory on Linux (commonly `/var/lib/docker/swarm` or daemon-configured data root). It holds sensitive management metadata—**never edit/delete files manually** or copy them inconsistently mid-write.

Backing up Swarm manager state **never backs up worker image caches, named volumes, or database files**. Complete DR requires **cluster metadata** plus **application state** and registry artifacts.

## 10. Maintaining managers while quorum holds

### 10.1. Recalculate your “safety margin” before maintenance

Three-manager example:

~~~text
Before maintenance:  3/3 reachable, Q=2, F=1
Take one offline:    2/3 reachable, Q=2, remaining fault budget=0
Any second failure:  1/3 < Q → quorum lost
~~~

Therefore, **maintain managers sequentially** one at a time with health checks between steps rather than rebooting simultaneously. If one manager is already down, **never** take a second manager down for maintenance before restoring quorum and fault budget.

### 10.2. Sequential maintenance design workflow

1. Confirm Docker context and cluster identity.
2. Verify membership `N`, quorum `Q`, and `Reachable` manager count.
3. Identify leader and target manager for maintenance.
4. Check networking, disks, Raft/daemon logs, and backups/rollback.
5. Inspect tasks running on the manager and worker headroom; drain if authorized and appropriate.
6. Apply approved OS/Docker updates on **one manager at a time**.
7. Wait for the manager to return `Reachable` and election to stabilize.
8. Verify quorum, cluster control, and business endpoints.
9. Proceed to the next manager only once fault budget is restored.

Never include reboot or force-removal commands in shared lab checklists where learners might touch live clusters.

### 10.3. Special caution with the manager leader

Maintaining the leader triggers a leader election. With quorum intact, Raft recovers smoothly, though control-plane API calls briefly fail/pause during handoff. Configure CI/CD automation with bounded retries/backoff to handle transient errors without sending duplicate mutating requests mid-election.

Never try pinning leadership permanently to one host: leader election is normal Raft design. What matters is **quorum and a healthy manager set**.

## 11. Replacing a failed manager without accidentally shrinking HA

### 11.1. Planned replacement while quorum holds

In a 3-manager cluster needing to replace one manager, consider promoting/adding a healthy node first to preserve topology and fault domains, then demoting/removing the old manager per procedure—paying close attention to transitional quorum math (`N`):

~~~text
3 managers → add/promote new manager → 4 managers
4 managers → demote old manager      → 3 managers
~~~

During the 4-manager window, quorum rises to **3**, requiring **at least 3 connected managers**. If the old manager is already unreachable leaving only two voting managers, jumping 3→4 can stall or threaten quorum if the new manager hasn't fully synced/joined cleanly. Never execute membership swaps without assessing live state and following an exact runbook.

### 11.2. Never reflexively force-remove a disconnected manager

`docker node rm --force` and membership removals carry major consequences for cluster metadata. Never treat them as generic “fix down manager” buttons. Check first:

- Is the node merely unreachable over a transient network blip?
- Is the node permanently destroyed and isolated?
- Does the cluster hold enough quorum to commit membership edits?
- Could the old node return with stale state/certificates?
- Could an old recovered manager collide with its replacement if identity isn't isolated?

**Before changing manager membership**, check Raft health, logs, host privileges, backups, and isolation plans preventing split control authority.

### 11.3. Why never change all managers simultaneously?

Rotating certificates, Engines, or VMs across every manager at once drops the whole cluster out of quorum—even when every individual change works cleanly. A 3-manager cluster has a maintenance budget of one manager at a time. Always execute **rolling operations** checking leader/quorum and rollback between nodes.

## 12. Inspecting manager state via CLI (read-only)

### 12.1. Run from an authorized manager

~~~bash
docker context show
docker info --format 'localNode={{.Swarm.LocalNodeState}} control={{.Swarm.ControlAvailable}} managers={{.Swarm.Managers}} nodes={{.Swarm.Nodes}}'
docker node ls
~~~

`docker node ls` requires a **reachable manager capable of serving Engine/Swarm control APIs**. Targeting a worker fails even while the worker runs tasks fine. Never treat a worker refusal alone as proof Swarm lost quorum.

### 12.2. Reading sample output

~~~text
ID          HOSTNAME   STATUS  AVAILABILITY  MANAGER STATUS
...         manager-a  Ready   Active        Leader
...         manager-b  Ready   Active        Reachable
...         manager-c  Down    Active        Unavailable
...         worker-1   Ready   Active
~~~

**Illustrative example**, not live output. In this 3-manager cluster, `manager-c` is down yet `manager-a` and `manager-b` remain reachable → **2/3 holds quorum**. `manager-c` showing `AVAILABILITY=Active` merely reflects scheduling config—**never that `manager-c` is online or voting**.

### 12.3. Detailed node inspection

~~~bash
# Read-only EXAMPLE; substitute real node ID or hostname.
docker node inspect MANAGER_NODE --pretty
docker node ps MANAGER_NODE
~~~

`docker node ps` shows task assignments on that node; never use it to measure quorum. If control-plane quorum is lost, inspect/list commands can fail altogether, requiring host logs, monitoring, or out-of-band access per runbook.

### 12.4. Inspecting services and tasks

~~~bash
docker service ls
docker service ps SERVICE_NAME --no-trunc
docker info --format 'swarm={{.Swarm.LocalNodeState}}'
~~~

`SERVICE_NAME` is a placeholder. Check desired replicas vs. running tasks and error columns. Cached `3/3` observations never replace end-to-end health checks and quorum verification.

### 12.5. Alerting thresholds

| Metric / event | When to alert? | Why? |
|---|---|---|
| Reachable managers vs. quorum | Reachable ≤ Q or near Q | Imminent control-plane outage risk |
| Frequent leader changes | Abnormal election churn | Network/disk/CPU or manager instability |
| Prolonged manager offline | Fault budget unrecovered | Next failure breaks quorum |
| Full disk / high I/O | Raft log and daemon stall | State commits may fail |
| TCP 2377 loss/latency | Unstable manager links | `Reachable` status flaps |
| Expiring certs / clock drift | Broken node mTLS auth | Managers fail to participate reliably |
| Missing service replicas | Desired ≠ running persistently | App HA may be degraded |
| External endpoint errors | Business SLO failing | Quorum exists yet service is down |

**When reachable == quorum**, the cluster stays functional with **zero fault budget left for another manager failure**. Below quorum means quorum is lost. Track that margin more closely than merely checking whether nodes report `Ready`.

## 13. Lab A — Inspecting quorum on a lab Swarm without mutating the cluster

This lab uses strictly read-only commands. **Never initialize, leave, shut down hosts, demote/promote managers, or update services.** Without an authorized lab cluster, complete the calculations in Lab B and review sample outputs.

### 13.1. Confirm target Docker Engine first

~~~bash
docker context show
docker version
docker info --format 'swarm={{.Swarm.LocalNodeState}} control={{.Swarm.ControlAvailable}}'
~~~

If `swarm=inactive`, never run `docker swarm init` on shared Docker hosts. If `control=false`, you are on a worker or unprivileged Engine; switch to an **authorized manager context**.

### 13.2. Observe members and leader

~~~bash
docker node ls
docker info --format 'managers={{.Swarm.Managers}} nodes={{.Swarm.Nodes}}'
~~~

Record `N` and compute `Q=floor(N/2)+1`. Check `MANAGER STATUS` for leader and reachable managers. Be cautious if querying mid-election or mid-partition; cross-check monitoring and logs for stability.

### 13.3. Inspect services to separate control plane from app state

~~~bash
docker service ls
docker service ps SERVICE_NAME --no-trunc
~~~

Substitute an authorized existing service name. Never run `docker service scale` or `docker service update` just to “test if quorum still works”—those are **write operations** impacting live workloads.

### 13.4. Collection worksheet

~~~text
Cluster / Docker context: [fill in]
Measurement timestamp: [fill in]
Manager membership (N): [fill in]
Required quorum (Q): [fill in]
Reachable managers: [fill in]
Observed leader: [fill in]
Remaining fault budget: reachable - Q
Workers/tasks healthy?: [fill in]
Business endpoint test: [fill in]
Conclusion: control plane / data plane / service availability
~~~

**Remaining fault budget** at observation time is how many more reachable managers can fail before dropping below `Q` for fixed `N`—not the full healthy-cluster `F` if failures already exist.

## 14. Lab B — Computing quorum and tabletop failure drills

This lab **needs no Swarm cluster** and runs zero Engine-mutating commands. It drills the rule: “`N` is configured membership, not surviving machines.”

### 14.1. Calculate with POSIX shell in a learning terminal

In POSIX-compatible shells (Linux/macOS, or Bash/WSL on Windows):

~~~sh
for N in 1 2 3 4 5 6 7; do
  Q=$((N / 2 + 1))
  F=$((N - Q))
  printf 'managers=%s quorum=%s max_failures=%s\n' "$N" "$Q" "$F"
done
~~~

Expected:

~~~text
managers=1 quorum=1 max_failures=0
managers=2 quorum=2 max_failures=0
managers=3 quorum=2 max_failures=1
managers=4 quorum=3 max_failures=1
managers=5 quorum=3 max_failures=2
managers=6 quorum=4 max_failures=2
managers=7 quorum=4 max_failures=3
~~~

**Pure arithmetic**, touching zero clusters. In PowerShell, compute manually or write PowerShell syntax expressions.

### 14.2. Scenario A: three managers, one manager lost

~~~text
Initial membership: A, B, C   → N=3, Q=2
A=Leader, B=Reachable, C=Down
Reachable: A, B = 2           → quorum intact
Remaining fault budget: 2 - 2 = 0
~~~

Question: should you reboot A now to test a Docker Engine upgrade? **No.** With A offline, only B votes—dropping below quorum. Recover C first or follow an approved maintenance plan.

### 14.3. Scenario B: five managers, two managers lost

~~~text
Membership: A, B, C, D, E  → N=5, Q=3
Reachable: A, C, E         → 3/5, quorum intact
Remaining fault budget: 3 - 3 = 0
~~~

The cluster remains administrable yet sits **on the edge of quorum loss**. Freeze additional manager maintenance and prioritize restoring redundancy.

### 14.4. Scenario C: five managers split 2–2–1

~~~text
Partition 1: A, B  → 2/5
Partition 2: C, D  → 2/5
Partition 3: E     → 1/5
Required quorum: 3
~~~

Zero partitions reach quorum even though all five VMs are running. Repair networking first; never spin up new clusters inside isolated partitions.

### 14.5. Scenario D: losing one AZ while workers survive

~~~text
5 managers across 3 AZs: 2 / 2 / 1
Lose AZ holding 2 managers → 3/5 quorum remains
Worker apps still run in surviving AZs
~~~

The control plane keeps quorum, yet **business services aren't guaranteed HA** if the load balancer or primary database lived inside the failed AZ.

### 14.6. Summary results table

| Scenario | N | Q | Reachable in same partition | Quorum? | Scheduling possible? | App guaranteed serving? |
|---|---:|---:|---:|---|---|---|
| A: 3 managers, 1 lost | 3 | 2 | 2 | Yes | Possible once control stabilizes | Uncertain |
| B: 5 managers, 2 lost | 5 | 3 | 3 | Yes | Possible if capacity exists | Uncertain |
| C: 5 managers, 2–2–1 | 5 | 3 | Largest group 2 | No | Do not expect | Running tasks may continue |
| D: 5 managers lose 2-manager AZ | 5 | 3 | 3 | Yes | Possible | Depends on dependencies |
| E: 3 managers, 2 lost | 3 | 2 | 1 | No | No | Running tasks may continue |

**“Possible” does not mean guaranteed.** Applications also rely on workers, overlays, ingress, storage, and process health.

## 15. Lab C — Tabletop manager maintenance drill without touching real nodes

This drill models hypothetical cluster **A/B/C** across separate failure domains. Every step is a tabletop exercise—never run `docker node demote`, `docker swarm leave`, `docker node rm`, or stop services on shared clusters.

### 15.1. Initial state

~~~text
Manager A: Leader,     Ready, reachable
Manager B: Reachable,  Ready
Manager C: Reachable,  Ready
Workers W1/W2/W3: Ready
Quorum: 2/3
Maintenance target: B
~~~

Preparation ticket:

~~~text
Change ID: SWARM-MAINT-EXAMPLE
Cluster / owner: [fill in]
Target manager: B
Raft N/Q: 3 / 2
Reachable before: 3
Fault budget before: 3 - 2 = 1
Manager roles and scheduling availability: [fill in]
Services on B: [fill in]
Backup and rollback: [fill in]
Approval: [fill in]
~~~

This is a worksheet template, not proof of completed maintenance.

### 15.2. Evaluating B's reboot

| Stage | A | B | C | Quorum & action |
|---|---|---|---|---|
| Before maintenance | Reachable | Reachable | Reachable | 3/3, fault budget 1 |
| During B maintenance | Reachable | Offline | Reachable | 2/3, quorum intact, budget 0 |
| After B recovers | Reachable | Reachable | Reachable | 3/3, safe to evaluate next node |
| If A fails while B offline | Offline | Offline | Reachable | 1/3, quorum lost; halt changes |

If C already showed `Unavailable` pre-maintenance, **do not reboot B**; investigate C first.

### 15.3. What does `drain` help with?

If B runs API tasks, you can plan draining B before reboot **provided surviving nodes have capacity**. Yet drain alters only task scheduling—**it never removes B from Raft membership**. B still counts toward `N` in quorum math.

### 15.4. Post-recovery verification

In an authorized lab:

~~~bash
docker node ls
docker info --format 'managers={{.Swarm.Managers}} nodes={{.Swarm.Nodes}}'
docker service ls
~~~

Beyond read-only commands, verify application endpoints, task health, overlays, and logs. Close the change only after control plane, business services, and fault budgets recover.

### 15.5. Mandatory stop rules

Halt maintenance immediately if:

- Reachable managers equal `Q` and the next action drops another vote.
- Leader election stalls or manager status flaps.
- Certificate, disk I/O, or inter-manager network errors appear.
- App replicas drop or SLOs breach.
- Rollback paths or verified backups are missing.

**Maintenance schedules never override quorum safety.**

## 16. When quorum is lost: diagnose before recovering

### 16.1. Separating transient faults from true majority loss

If `docker node ls` errors, quorum isn't necessarily gone yet. Possible causes:

- CLI targets a worker or wrong context.
- Managers are mid-election temporarily.
- Daemon restarting, CPU/disk saturated, or host rebooting.
- TCP 2377, routes, or firewalls broken between managers.
- Expired certs, clock drift, or node identity mismatch.
- One manager VM crashed while others still run.
- All VMs remain up across a network partition.

Check **out-of-band** on authorized manager hosts first: daemon status, disk, CPU/RAM, Raft/network logs, TLS/certs, and infrastructure health.

### 16.2. Priority workflow

1. **Freeze cluster changes** and halt rolling maintenance.
2. Confirm cluster identity and configured manager membership from pre-outage records.
3. Compute quorum using **pre-outage membership**, not just reachable hosts.
4. Identify surviving managers and actual inter-manager connectivity.
5. Prioritize restoring networking/firewalls/routes or stopped managers.
6. Protect running tasks/data and monitor business health.
7. **Never randomly demote, remove, or promote** while Raft cannot commit.
8. If the old majority is permanently unrecoverable, initiate an approved DR plan.
9. Post-recovery, rebuild manager redundancy and verify apps, volumes, and ingress.

### 16.3. Partitions: risk of dual control authorities

During a partition, whichever side holds a **majority** (if any) keeps Raft authority. **Never initialize a new cluster from a minority side while the majority side may still be running.**

Forcing recovery from a minority without isolating the rest risks two control planes scheduling conflicting workloads/volumes simultaneously, corrupting state. Recovery demands **one single source of authority**.

## 17. `--force-new-cluster`: strictly a last-resort DR option

### 17.1. What does the command mean?

Docker supports recovering a Swarm from a **surviving manager** when lost quorum cannot be restored via recovering old managers. Documented syntax:

~~~bash
# ILLUSTRATES A DANGEROUS ADMIN COMMAND — NEVER RUN IN LABS.
docker swarm init --force-new-cluster
~~~

Depending on setup, an explicit advertise address may be needed. It resets manager membership/quorum around the survivor's stored state—**never restoring database volumes, fixing apps, or proving the new cluster matches every prior external change**.

### 17.2. Prerequisites before considering it

- Prior quorum is genuinely lost and **cannot recover in time** via network/manager repair.
- The survivor holds intact state with verified data preservation/backups.
- **No other manager group retains valid quorum/leadership.**
- Old managers are fenced/isolated so they cannot rejoin and split control.
- Complete inventory of services, secrets, configs, images, certs, and app data exists.
- Incident/change approval, decision owner, and step-by-step runbook are in place.
- Plan ready to **rebuild 3/5 managers** and verify business integrity post-DR.

### 17.3. Misconceptions to avoid

| Misconception | Reality |
|---|---|
| “Force-new-cluster just restarts Docker” | It is a DR command rewriting manager membership/quorum |
| “One surviving manager is enough long-term HA” | One manager has zero fault tolerance |
| “Force on any partition immediately” | Creates dual control authorities if majority still runs |
| “Workers already hold all data” | Volumes/databases require independent handling |
| “Raft replicates state, so skip backups” | Replication never replaces backups/DR |
| “Run it on any worker” | Requires a manager survivor with valid state |
| “Once recovered, all services work automatically” | Must verify tasks, ingress, secrets, DBs, and storage |

### 17.4. DR decision flow

~~~mermaid
flowchart TD
    NOQ["Quorum loss detected"] --> CHECK["Verify membership, network, and survivors"]
    CHECK --> RESTORE{"Can old majority restore safely?"}
    RESTORE -->|"Yes"| REPAIR["Fix network or managers; confirm quorum"]
    RESTORE -->|"No"| APPROVAL["Approve DR, preserve state, isolate old managers"]
    APPROVAL --> RECOVER["Recover on survivor<br/>per runbook"]
    RECOVER --> TEST["Audit services, tasks, secrets, network, and DBs"]
    TEST --> REDUNDANCY["Rebuild manager redundancy"]
    REDUNDANCY --> BUSINESS["Verify SLOs, ingress, backups, and alerts"]
~~~

This diagram is a **decision framework**, not a checklist to copy-paste straight into production.

## 18. Backups, autolock, and Raft state

### 18.1. Two data classes requiring separate protection

**Control-plane state:** Swarm/Raft manager data inside Docker's directory (on Linux commonly `/var/lib/docker/swarm`), holding management metadata and sensitive cryptographic material.

**Application data:** named volumes, bind mounts, PostgreSQL/Redis state, registry artifacts, app configs, and external secrets.

Backing up Raft without backing up PostgreSQL **cannot restore the application**.

### 18.2. Backups must be consistent

Docker's backup guidance for Swarm manager state typically requires taking a **consistent** copy by stopping Docker Engine on **one selected manager** per plan, depending on version and storage setup.

In a 3-manager cluster, stopping one manager for backup drops reachable managers to **2/3** with zero remaining fault budget—never run concurrent manager maintenance during that backup window.

**Never blindly copy live Raft directories while the daemon writes and call it a safe backup.** Verify consistency, encryption/key handling, and test restores on isolated clusters.

### 18.3. Autolock and unlock keys

Swarm **autolock** requires an unlock key after manager restarts, limiting automatic key access if offline host disks are stolen. Escrow unlock keys in secure secret management per policy with clear emergency access for on-call responders.

Commands like `docker swarm unlock-key` print **highly sensitive secrets**; never paste outputs into CI logs, public tickets, images, chat, or repos. Enabling autolock (`docker swarm update --autolock=true`) alters cluster policy and requires separate runbooks and approvals.

Losing the unlock key while autolock is enabled makes recovery hard even with intact disks.

### 18.4. Isolated restore drills

A backup matters only if you can restore it:

- Onto an isolated DR environment never colliding with production.
- Using compatible Engine/storage versions and keys.
- Verifying expected services, secrets, configs, and node membership.
- Pairing with retained image digests and separate volume restores.
- Including plans to re-issue node certs/identities and decommission stale nodes.
- Measuring actual RTO/RPO and archiving drill logs.

**Never restore an old Raft state directly over a live production manager** just to test a backup.

## 19. Manager quorum and service high availability

### 19.1. Replicas express desired state, not certified HA

~~~yaml
# Docker Swarm stack EXAMPLE; never deploy without approved images/topology.
version: "3.8"
services:
  api:
    image: registry.example.com/team/api:2.7.0
    deploy:
      replicas: 3
      restart_policy:
        condition: on-failure
      update_config:
        parallelism: 1
        delay: 10s
        failure_action: rollback
        order: start-first
      placement:
        preferences:
          - spread: node.labels.zone
    ports:
      - target: 8080
        published: 18088
        protocol: tcp
        mode: ingress
~~~

Explanation:

- `replicas: 3` asks the scheduler to maintain three tasks when quorum holds and nodes qualify.
- `spread: node.labels.zone` is a **placement preference** on assigned zone labels—**not a guarantee** every replica lands in a separate AZ.
- `parallelism: 1` caps concurrent task updates.
- `failure_action: rollback` triggers rollback on policy-detected failures, **never replacing end-to-end readiness tests**.
- `order: start-first` temporarily raises task count, requiring spare headroom and compatible ports/constraints.
- `mode: ingress` uses Swarm's ingress routing mesh per network/firewall config, **without guaranteeing client ingress or app health**.

The image reference is unverified example text; production needs pinned digests, scanning/signatures, user/secret/capability hardening, and real Engine testing.

### 19.2. `docker stack deploy` vs. `docker compose up`

~~~bash
# WRITE OPERATION EXAMPLE — DO NOT RUN IN QUORUM LABS.
docker stack deploy -c stack.yaml appstack
~~~

`docker stack deploy` declares Swarm services using Swarm's supported Compose subset; `docker compose up` manages containers on one Engine and is not a Swarm deployment. Stack deploy **never builds Dockerfiles**: build with CI/BuildKit, scan/sign/push to an approved registry, then deploy pinned digests.

### 19.3. Losing quorum mid-rolling-update

Updates apply sequential desired-state changes. Losing quorum mid-update leaves some tasks on the new version while unscheduled steps stall. **Never assume auto-rollback completes cleanly** when the control plane is broken.

Restore quorum first, then inspect **actual task versions, replicas, ingress, and app health** before reconciling under a runbook.

### 19.4. Placement across failure domains

Three API replicas all sitting on one worker, hypervisor, or storage box provide zero HA. Ensure:

- Worker labels and placement match real fault domains.
- Spare capacity/reservations exist for rescheduling.
- Ingress/load balancers and readiness probes work end-to-end.
- CPU/memory/PID limits are tuned (remembering limits don't reserve hardware).
- Graceful shutdown and connection draining run during updates.
- Secrets/configs and image/schema rollbacks are coordinated.
- Stateful storage uses dedicated replication.

**Quorum keeps orchestration alive; deployment topology and dependencies decide business availability.**

## 20. Stateful workloads: Raft does not make PostgreSQL or Redis HA

### 20.1. Swarm Raft metadata vs. database replication

A PostgreSQL container mounting a local named volume on worker W1 **has zero data copies** if Swarm reschedules the task onto worker W2. On relocation:

- A same-named volume on W2 is a **separate volume**.
- The app sees missing data or initializes an empty DB unless blocked by safety gates.
- PostgreSQL failover/promotion requires dedicated replication and storage architecture.
- Even 5/5 manager quorum **never guarantees RPO = 0**.

~~~mermaid
flowchart LR
    CLIENT["Client"] --> IN["Ingress / reverse proxy"]
    IN --> API1["API replica 1"]
    IN --> API2["API replica 2"]
    IN --> API3["API replica 3"]
    API1 --> DB["Primary database"]
    API2 --> DB
    API3 --> DB
    DB --> DISK["Single volume / storage domain"]
    M["Swarm manager Raft quorum"] -.->|"Schedules tasks"| API1
    M -.-> API2
    M -.-> API3
~~~

If that database or storage domain breaks, every API replica returns 500/timeouts. `docker service ls` showing `3/3` never proves business SLOs are met.

### 20.2. Essential complementary measures

- Native DB replication/failover aligned with consistency and RPO targets.
- Controlled volume placement, node identity, and supported storage drivers/plugins.
- Regular backups plus **tested restores**, not just green backup jobs.
- Network segmentation and role-scoped secrets.
- Graceful shutdown and rollback-compatible schema migrations.
- Live business transaction tests, not just task counts.

Never try fixing DB reliability by adding Swarm managers. **Manager HA and data HA are completely separate problems.**

## 21. Quorum, security, and resilience are distinct layers

| Layer | Purpose | What NOT to infer |
|---|---|---|
| Manager Raft quorum | Control-plane state consensus | Business SLA |
| Scheduler/replicas | Maintain desired task counts | Data replication |
| Overlay/routing mesh | Inter-task network routing | Cloud firewall/ingress correctness |
| Image provenance/signatures | Verified artifact origin | Bug-free code |
| UID/capabilities/seccomp | Confined process actions | Database HA |
| Secrets/certificates | Auth and credential protection | Manager survival |
| Cgroup CPU/memory/PIDs | Cap resource consumption | Spare cluster headroom |
| Backups/DR | Recover from major disasters | No need for normal quorum |

### 21.1. Strong quorum never justifies weak security

Managers hold broad Engine control. Never:

- Grant SSH or Docker sockets to arbitrary apps just because the cluster “has HA.”
- Bake manager join tokens or unlock keys into images or Compose env vars.
- Expose TCP 2377 or UDP VXLAN to the Internet.
- Run plaintext Docker Engine APIs or unrotated admin tokens.
- Co-locate all managers on one hypervisor or shared disk without fault isolation.
- Admit unhardened or unvetted hosts as managers.

Enforce IAM, network boundaries, cert/key lifecycles, auditing, separation of duties, and secure backups.

### 21.2. Multi-cluster DR beats stretching managers indefinitely

For mission-critical systems needing cross-region DR, consider **independent Swarm clusters** rather than stretching one Raft quorum over high-latency/partition-prone WAN links. Multi-cluster designs manage:

- Image digest, config, and secret promotion across clusters.
- Data replication and conflict handling across shared state.
- DNS/LB failover and health probing.
- Single-writer/fencing models preventing dual writes during partitions.
- Traffic cutover, RTO/RPO drills, and rollback runbooks.

This is full systems architecture—not simply bumping `N`.

## 22. Common incident table: symptoms and responses

| Symptom | Possible explanation | What to check | What NOT to do immediately |
|---|---|---|---|
| `docker node ls` fails | Targeting worker, manager unreachable, or quorum lost | Context, role, logs, membership | `--force-new-cluster` |
| Manager pings yet `Unavailable` | Raft/TLS/network/disk/daemon instability | TCP 2377, certs, clocks, CPU/disk | Open all firewalls |
| 3 managers, 1 `Down` | 2/3 keeps quorum; budget 0 | Leader and remaining reachables | Reboot another manager |
| 3 managers, 2 `Down` | Quorum lost | Restore network/hosts first | Random scale/promote |
| 5 managers split 2–2–1 | No group reaches 3/5 | Network partition | Init multiple new clusters |
| Quorum intact yet API fails | Worker/app/network/DB/ingress fault | Service tasks, logs, business probes | Add managers blindly |
| Service `3/3`, DB unavailable | Stateful dependency down | Volumes, DB health/replication | Assume Raft copied DB |
| Draining manager drops replicas | Tasks constrained or capacity short | Placement, reservations, worker health | Demote manager |
| `docker service update` hangs | Raft election or update constraints | Quorum, task states, rollout health | Reboot nodes en masse |
| Leader flaps constantly | Network/CPU/disk/cert instability | Raft/daemon logs and infrastructure | Try pinning leader manually |
| Raft disk full/slow | Managers fail committing cleanly | Disk space/latency, engine logs | Delete `/var/lib/docker/swarm` |
| Post-DR leaves 1 manager | Control restored without HA | Rebuild 3/5 managers | Leave single-node forever |
| Keys/backups missing | Autolock/state recovery broken | Key escrow/restore tests | Disable security casually |
| `stack deploy` skips `build` | `docker stack deploy` doesn't build | CI/registry and image refs | Expect `build:` to act like Compose |
| Quorum lost mid-update | Update stranded half-done | Quorum and live task versions | Assume rollback finishes alone |

## 23. Quorum operations and incident response runbook

### 23.1. Steady-state operations

1. Run 3 or 5 managers per fault-tolerance targets across independent failure domains.
2. Monitor leader elections, reachable managers, disks, certificates, and networking.
3. Protect manager join tokens, Swarm unlock keys, and backups.
4. Test app endpoints, data dependencies, and worker capacity.
5. Document `N`, `Q`, fault budget, and cluster owners.
6. Run periodic backup/restore and manager replacement drills.
7. Perform manager maintenance strictly sequentially within fault budgets.

### 23.2. Pre-maintenance checklist

~~~text
[ ] Verified Swarm, context, host, and change ID
[ ] Checked N, Q, reachable count, leader, and fault budget
[ ] Checked failure domains, manager networking, and Docker daemon
[ ] Reviewed services on manager, worker capacity, and drain need
[ ] Verified backups/restore and out-of-band host access
[ ] Defined stop conditions, rollback, and accountable owner
[ ] Obtained approval and enabled business SLO monitoring
~~~

When `reachable == Q`, **zero budget remains for maintaining another manager**—treat this as an active operational warning even while CLI calls succeed.

### 23.3. Manager lost while quorum holds

~~~text
1. Log incident and identify failed manager/failure domain
2. Confirm reachable >= Q and stable leader
3. Halt all other manager maintenance
4. Inspect host, network, disk, certificates, and daemon
5. Restore old manager or replace per runbook
6. Confirm membership count and failure-domain balance restored
7. Verify task replicas, ingress, volumes, and business requests
8. Close incident with before/after evidence
~~~

### 23.4. Quorum lost

~~~text
1. Freeze deployments and membership changes
2. Keep running workloads/data alive; never prune or wipe volumes
3. Verify membership, network partitions, and survivors
4. Prioritize safely restoring connectivity / old managers
5. If impossible, request DR approval on surviving manager
6. Isolate old managers per runbook to prevent dual authorities
7. Restore control plane from approved state/backups
8. Verify desired state vs. live tasks, secrets, ingress, DBs
9. Rebuild 3/5 managers across independent failure domains
10. Verify alerts, backups, SLOs, and conduct root-cause analysis
~~~

Never run DR commands in production by blindly pasting snippets from lessons without evidence and approvals.

## 24. Comprehensive scenario exercise

**Context:** A company runs Swarm with 5 managers and 10 workers. Managers span three AZs in a `2–2–1` layout. Workers run a 4-replica Spring Boot API, Redis, and PostgreSQL (using a worker-local named volume). Ingress terminates HTTPS via a reverse proxy. Two managers in one AZ are scheduled for a Docker Engine upgrade; meanwhile, a manager in another AZ has been unreachable for 20 minutes, yet the API still returns HTTP 200. A developer needs `docker service update` for a security patch; someone suggests shutting down the two scheduled managers anyway and running `--force-new-cluster` if the CLI errors.

### 24.1. Quorum analysis and decision

~~~text
Membership: 5 managers
Quorum Q: 3
Fault tolerance F: 2
One manager already down → reachable = 4
Remaining fault budget: 4 - 3 = 1
Taking two more managers down concurrently → reachable = 2 < 3 → quorum lost
~~~

**Decision:** block taking two managers down together while fault budget is 1. Recover the unreachable manager first, then upgrade one manager at a time with quorum/health verification between steps. Never cite HTTP 200 as proof the cluster can tolerate extra control-plane losses.

### 24.2. Learner tasks

| Step | Deliverable | Question |
|---|---|---|
| 1 | Manager/worker/AZ and Raft diagram | Which nodes vote? |
| 2 | Compute N/Q/F and current fault budget | How many more managers can fail? |
| 3 | Separate control vs. data planes | Why did the API stay up despite manager loss? |
| 4 | List read-only commands | Does `docker node ls` need manager access? |
| 5 | Sequential maintenance plan | What are stop conditions? |
| 6 | Partition analysis | Can all VMs be Up yet lack quorum? |
| 7 | Compare `drain`, `demote`, `promote` | How do scheduling vs. membership impacts differ? |
| 8 | Worker capacity analysis | When a worker dies, do tasks reschedule? |
| 9 | DB local volume analysis | Does Raft replicate PostgreSQL? |
| 10 | Port policy for `2377/7946/4789` | Should they open to the Internet? |
| 11 | Quorum-loss and DR runbook | When is `--force-new-cluster` valid? |
| 12 | Backup/restore drill plan | Which distinct data classes exist? |
| 13 | Propose alerts and business probes | Why is quorum ≠ uptime? |
| 14 | Safe patch release plan | How to pin image digests and plan rollback? |

### 24.3. Extended exercise: three managers across two AZs

~~~text
Zone A: 2 managers
Zone B: 1 manager
~~~

Losing Zone A drops to **1/3**, breaking quorum. Despite having three managers, a **2–1** split across two AZs cannot survive losing the 2-manager AZ. Compare `1–1–1` across three independent AZs where network latency and operations allow; if limited to two AZs, explicitly document that limitation rather than claiming AZ-failure tolerance.

### 24.4. Self-check quiz

- **Do workers vote in Raft?** No; managers only.
- **What is quorum for 3 / 5 / 7 managers?** 2 / 3 / 4.
- **How many manager losses do 3 / 5 / 7 managers tolerate?** 1 / 2 / 3 while survivors stay connected.
- **Can two managers tolerate losing one manager?** No.
- **Do four managers tolerate more losses than three?** No; both tolerate one manager failure.
- **Does losing one manager in a 3-node cluster immediately drop `N` to 2?** No; `N` stays 3 per configured membership.
- **Do all manager VMs being up guarantee quorum?** No; network partitions can prevent a connected majority.
- **If the leader dies while quorum remains, can a new leader be elected?** Yes.
- **Does API HTTP 200 prove the control plane is healthy?** No.
- **Does quorum loss immediately kill all running containers?** Not necessarily.
- **Can the scheduler reconcile normally without quorum?** Do not expect it.
- **Does `drain`ing a manager reduce Raft votes?** No.
- **Does `demote` alter manager membership?** Yes.
- **Does growing from 3 to 4 managers raise fault tolerance?** No.
- **Do three managers on one hypervisor survive hypervisor failure?** No.
- **Should TCP 2377 open to the Internet?** No.
- **Does Raft replicate a PostgreSQL named volume?** No.
- **Are `docker compose up` and `docker stack deploy` identical?** No; stack deploy targets Swarm services.
- **Does `docker stack deploy` build Dockerfiles?** No; images must be built and pushed beforehand.
- **Can losing quorum mid-update strand a rollout half-done?** Yes.
- **When is `--force-new-cluster` considered?** Only in approved DR when old quorum cannot recover, with survivor and old authorities strictly controlled.
- **Does backing up Swarm managers replace database backups?** No.
- **What requirement does autolock add?** Securely storing and protecting the unlock key for manager recovery.
- **What must you monitor to confirm true cluster readiness?** Quorum, tasks, workers/networking, ingress, data dependencies, and business requests.

**Conclusion:** **Maintaining manager quorum in Docker Swarm preserves the Raft majority required for consistent cluster administration.** Clusters of 3/5/7 managers tolerate 1/2/3 manager losses respectively while survivors remain connected; failure domains and sequential maintenance matter as much as node counts. `drain` does not reduce quorum, whereas `demote`/`promote` mutate membership and require careful planning. When quorum breaks, prioritize restoring networking and old managers, reserving `--force-new-cluster` strictly for approved DR with isolated old authorities and preserved state. Above all, **quorum does not equal application HA**: apps, ingress, workers, volumes/databases, backups, and business SLOs all require dedicated engineering.

## Official references

- [Docker Docs — Administer and maintain a swarm of Docker Engines](https://docs.docker.com/engine/swarm/admin_guide/): quorum, redundancy, maintenance, recovery, and backups/restore.
- [Docker Docs — Raft consensus in swarm mode](https://docs.docker.com/engine/swarm/raft/): Raft consensus and manager counts.
- [Docker Docs — How nodes work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/nodes/): manager, worker, availability, and scheduler.
- [Docker Docs — How services work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/services/): desired state, tasks, scheduling, and replicas.
- [Docker Docs — Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): rolling updates, task health, and placement.
- [Docker Docs — Manage nodes in a swarm](https://docs.docker.com/engine/swarm/manage-nodes/): manager role, drain/pause, and node management.
- [Docker Docs — Overlay network driver](https://docs.docker.com/engine/network/drivers/overlay/): inter-node networking, protocols, and security boundaries.
- [Docker Docs — Lock your swarm to protect encryption keys](https://docs.docker.com/engine/swarm/swarm_manager_locking/): autolock and unlock keys.
- [Docker Docs — Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/): Stack deploy vs. local Compose.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): Docker Engine management and host trust boundaries.

Leader election, CLI behavior, task restarts, routing mesh, firewalls, and recovery depend on Docker Engine version, cluster topology, networking, storage, and organizational policy. In real deployments, **consult documentation matching your running Engine version, verify live Raft membership, and rehearse DR in isolated infrastructure**—never treat quorum-mutating commands in this lesson as live production experiments.
