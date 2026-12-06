# Cluster Restart and Recovery Order to Verify in RabbitMQ

## 1. Lesson Objectives

This lesson belongs to the **Clustering and Availability** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Beyond building asynchronous messaging systems with exchanges, queues, bindings, routing, Java Client, or Spring AMQP, operators must know how to **restart a cluster without losing availability or corrupting data state**. Publisher confirms, consumer acknowledgements, retries, dead-letter queues, quorum queues, and load limits all participate in recovery.

Consider a three-node RabbitMQ cluster:

- `rabbit@node-a`, `rabbit@node-b`, `rabbit@node-c`;
- Vhost `/shop`, topic exchange `shop.events`, and bindings;
- Classic queue `emails.fast` holding data on one node;
- Quorum queue `orders.critical` with three members;
- Stream `audit.events` with three replicas;
- A Spring Boot application with publishers awaiting confirms, consumers handling unacked deliveries, and a transactional outbox in the database.

Maintaining a single node differs sharply from **the entire cluster losing power**. A node can open its TCP port before the cluster recovers metadata quorum; a queue can appear in metadata while its leader remains offline; an HTTP health check can turn green while publishers time out.

### 1.1. Learning Outcomes

Upon completing this lesson, you will:

1. Distinguish **rolling restart**, **planned full-cluster shutdown/restart**, **unexpected outage**, **node replacement**, and **version upgrade**.
2. Understand why RabbitMQ 4.3+ uses **Khepri/Raft**, requiring a **majority of cluster nodes** to complete metadata startup—and never blindly apply legacy Mnesia guides.
3. Compute quorum separately for metadata and for each quorum queue/stream to avoid maintenance stripping workload majorities.
4. Perform preflight and postflight checks with `rabbitmq-diagnostics`, `rabbitmqctl`, `rabbitmq-queues`, `rabbitmq-streams`, and metrics.
5. Build runbooks for single-node rolling restarts, controlled simultaneous full-cluster restarts, and post-outage recovery.
6. Recognize Kubernetes deadlocks from `OrderedReady` + readiness probes requiring cluster majority; apply `podManagementPolicy: Parallel` properly.
7. Verify publisher/consumer recovery, redelivery, outbox replay, idempotency, and DLQs after restart.
8. Distinguish self-recoverable restarts from cases of lost members/disks/cluster identity requiring dedicated disaster recovery.
9. Run lab drills measuring actual recovery rather than merely confirming broker processes started.

> **Version scope:** Primary runbooks target RabbitMQ **4.3+ with Khepri**. RabbitMQ 4.2 and earlier may use Mnesia or be mid-migration to Khepri; older/upgraded clusters have separate rules. When applying in production, match exact release, Erlang/OTP, deployment platform, and official documentation.

## 2. Before Restarting: What Are We Recovering?

### 2.1. Four Distinct State Layers

```mermaid
flowchart TD
    A["RabbitMQ process running"] --> B["Node reaches peers / Erlang distribution"]
    B --> C["Khepri metadata has majority and leader"]
    C --> D["Quorum queues/streams have their own majorities and leaders"]
    D --> E["Clients reconnect, publisher confirms work"]
    E --> F["Consumers process, ack; DB/outbox reconciled"]
    F --> G["End-to-end business readiness"]
```

This sequence is a **verification dependency chain**, not a guarantee every component always boots strictly step by step. A failure in one layer prevents upper layers from serving:

| Layer | Proven by | Not yet proven |
| --- | --- | --- |
| Process/Erlang VM | Service/process running; `rabbitmq-diagnostics ping` | RabbitMQ app finished booting |
| RabbitMQ application | `check_running`, listeners, logs | Cluster metadata majority or every queue having a leader |
| Cluster membership | `cluster_status`, expected/running nodes | Every queue has enough replicas |
| Khepri metadata | Cluster majority, metadata operations/health | Individual quorum queues/streams have majority |
| Queue/stream | `quorum_status`, `stream_status`, leader, members, online replicas | Clients can reconnect and authenticate |
| Messaging | Publish confirms, proper routing, consumer ack | DB side effects are exactly-once |
| End-to-end business | Event IDs, DB commits, outbox, downstream results | Zero future duplicate deliveries |

**Never treat a single signal like "pod Ready" or "port 5672 open" as proof the entire system has recovered.**

### 2.2. Metadata Differs from Message Data

- **Metadata:** vhosts, internal users/permissions, queue/exchange definitions, bindings, policies, etc., shared across nodes. RabbitMQ 4.3+ uses **Khepri** exclusively, built on Raft.
- **Classic queues:** in RabbitMQ 4.x, hold **one message data copy** on the owning node. Peers know metadata yet lack payloads to take over if the node/disk is lost.
- **Quorum queues:** each queue maintains a leader and follower members in its **own Raft group**; operates while a member majority remains.
- **Streams:** have dedicated leaders, replicas, and retention/offsets; stream coordinators also involve consensus.
- **Client state:** TCP connections, channels, pending publisher confirms, and delivery tags are session state; never replicated to other nodes like message logs.

Thus **healthy cluster metadata does not prove all queues can serve**, and restarting a node does not automatically restore Java/Spring connections tied to a dead node.

### 2.3. Two Majorities Must Be Computed Independently

General formula for a group of `N` members:

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

| Members | Minimum required | Member failures tolerated while keeping majority |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

Example: a **five-node cluster** A/B/C/D/E where quorum queue `payments.work` has members A/B/C only:

```text
Khepri metadata: A B C D E  -> majority = 3/5.
Quorum queue:    A B C      -> majority = 2/3.

A and B go offline together:
  Metadata: C D E = 3/5 -> metadata operations can proceed.
  Queue:    C     = 1/3 -> payments.work cannot commit queue operations.

A, B stay online; C,D,E offline:
  Queue:    A B   = 2/3 -> queue has membership majority.
  Metadata: A B   = 2/5 -> lacks Khepri majority.
  => Cannot declare the entire application healthy.
```

A node that is not `quorum-critical` under Khepri **can still be the sole node holding a classic queue**. Inspect both quorum health **and** classic queue leaders prior to maintenance.

## 3. Distinguishing Five Scenarios and Choosing the Right Runbook

| Scenario | Goal | Preferred safe approach |
| --- | --- | --- |
| **Rolling restart** one node at a time | Maintain availability during maintenance or minor config edits | Preflight majority → drain node → stop → start → verify catch-up → next node |
| **Planned full-cluster restart** | Shut down everything (infra/datacenter work) then restart | Quiesce apps → preserve node identities/data dirs → controlled stop → start **metadata majority** in parallel without waiting per-node Ready → verify queues |
| **Unexpected full outage** | Recover cluster after power/network failure | Preserve disks and identities; start original nodes to achieve majority; diagnose before destructive actions |
| **Node lost disk / permanently lost** | Replace node and rebuild replica groups | Quorum/metadata recovery per docs; may require member removal/replacement; **never treat as a normal restart** |
| **Version upgrade** | Change RabbitMQ/Erlang versions | Verify upgrade paths and stable feature flags; follow rolling/blue-green docs; never bypass compatibility checks |

**Rule:** Never run `reset`, `force_reset`, `forget_cluster_node`, or build a brand-new cluster just to clear a "node not Ready" symptom. Those commands affect membership, metadata, and message availability.

## 4. RabbitMQ 4.3+ Khepri: Why Startup Order Differs from Mnesia

### 4.1. Khepri Needs Cluster Majority to Finish Booting

In RabbitMQ 4.3+, Khepri is the sole supported metadata store, using Raft for metadata consensus. When an **entire cluster has stopped**, each node can start its OS process yet cannot finish booting until enough peers connect to form **majority and elect a Khepri leader**.

Three-node cluster example:

```text
T0  A/B/C all stopped.
T1  Start A. A sees 1/3 -> waits for majority.
T2  Start B. A+B reach 2/3 -> Khepri leader can be elected.
T3  A/B finish startup once consensus and other checks pass.
T4  Start C; C catches up metadata and queue/stream replicas.
```

A **five-node** cluster needs at least **3/5** nodes for Khepri to complete startup. The first two nodes wait for the third; if the third fails to appear before the startup timeout, startup can **time out**. This matters critically for automation/orchestration.

### 4.2. "Last Down, First Up" Is Not a Mandatory Rule in Khepri

Legacy Mnesia guides emphasized starting the **last node to stop** first, or invoking `force_boot` in certain schema/data cases. **Never** apply those rules mechanically to RabbitMQ 4.3+:

- **Core requirement today:** start a **majority of existing cluster members** with original node identities and data intact.
- Early nodes **do not have to finish booting individually** before subsequent nodes start.
- **`force_boot` is unsupported with Khepri.** Never use `force_boot` trying to rescue a minority cluster.
- RabbitMQ 4.3+ removed Mnesia along with Mnesia-era `cluster_partition_handling=autoheal/pause_minority/pause_if_all_down`.
- Never use `mnesia_table_loading_retry_limit` or "force last down" tricks to bypass Khepri startup quorum.

| Advice found online | When was it valid? | In RabbitMQ 4.3+ |
| --- | --- | --- |
| "Last node to stop must start first" | Legacy Mnesia scenarios and older schema migrations | **Not a mandatory constraint in Khepri** |
| "If a node won't start, run force_boot" | Some legacy runbooks | **Unsupported**; follow Khepri recovery |
| "Stop node A and wait for A Ready before booting B" | Sensible for normal rolling restarts while cluster keeps majority | **Wrong for full-cluster restart** if A needs B/C for metadata majority |
| "Two of three nodes remaining means everything works fine" | Only if majority and queue members suffice with no lost classic leader | Check both Khepri and each queue/stream group |
| "Reset node and rejoin to recover data" | Only when intentionally replacing a blank node and data safety is already handled | Reset can wipe non-replicated data; never use for normal restarts |

**Note:** RabbitMQ **4.2 or earlier** may run Mnesia; consult docs matching your exact release and backend. This lesson does not replace legacy runbooks.

### 4.3. Single-Node Restart vs. Full-Cluster Restart

**Single-node restart with healthy peers:**

```text
Cluster A/B/C running normally.
Stop A -> B+C keep 2/3 metadata majority.
Start A -> A reconnects to peers and catches up.
=> Safe to wait for A Running/Ready because peers are already healthy.
```

**Full-cluster restart:**

```text
A/B/C all stopped.
Start A -> 1/3; A waits and stays Not Ready.
If automation requires A Ready before starting B:
    B never starts.
    A never gets quorum to become Ready.
=> Orchestration ordering deadlock, not lost queue data.
```

This is why "startup order" must be designed for **a cluster lacking majority**, not only "one node returning to a healthy cluster."

## 5. Preflight: Checks Before Stopping Any Node

### 5.1. Verify Infrastructure and Identity

Before stopping:

- Record RabbitMQ **version**, Erlang/OTP version, and upgrade compatibility if upgrading.
- Inventory exact node names: `rabbit@node-a`, `rabbit@node-b`, `rabbit@node-c`; hostnames must remain stable/resolvable.
- Verify identical **Erlang cookie** across members and CLIs; never log the secret.
- Verify inter-node ports such as EPMD `4369`, Erlang distribution (typically `25672`), and stream/replication ports per config.
- Document each node's data directory, persistent volume mapping, file permissions, and free disk space.
- Verify consistent TLS certificates, feature flags, and plugins.
- Confirm recent definitions/backups are safely stored, remembering **definitions do not contain messages**.
- Prepare a rollback plan and acceptable downtime window.

**Never change a node name/hostname or point to an empty data directory on restart**, or RabbitMQ may boot as a new blank identity and fail to rejoin the cluster as expected.

### 5.2. Read-Only Pre-Check Commands

Run on a RabbitMQ node or admin host with valid CLI, Erlang cookie, and target node name:

```bash
# Basic node/process check
rabbitmq-diagnostics status

# Cluster status and running nodes
rabbitmq-diagnostics cluster_status
rabbitmqctl cluster_status

# Verify the broker application is genuinely running
rabbitmq-diagnostics check_running

# Check whether stopping this candidate node breaks quorum
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Inspect queues for ready/unacked counts
rabbitmqctl list_queues -p /shop \
  name type durable messages_ready messages_unacknowledged
```

`rabbitmq-diagnostics check_if_node_is_quorum_critical` checks whether stopping the target node would strip online quorum from any component/quorum queue/stream. If it exits non-zero, **halt the rolling stop** until resolved. It does not replace checking **classic queue leaders**, disks, or clients.

Depending on your setup, pass `-n rabbit@node-a` to target a specific node and `--longnames` for FQDNs. In Kubernetes, invoke CLIs inside the appropriate pod/node via Operator/supported tooling instead of guessing node names from Service addresses.

### 5.3. Inspect Specific Quorum/Stream Memberships

```bash
# Leader, members, and online status of a quorum queue:
rabbitmq-queues quorum_status --vhost /shop orders.critical

# Status of a stream:
rabbitmq-streams stream_status -p /shop audit.events

# Check whether a node is safe to stop:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

For example, in a 3-node cluster, quorum queue `orders.critical` has only members A/B (2 members). Even with 3/3 cluster nodes up, stopping A leaves B at `1/2` → **no majority**. Even group sizes do not increase fault tolerance; inspect **actual membership**.

### 5.4. Data Baseline Before Stopping

| What to record | Why |
| --- | --- |
| Queue counts by type, name, and vhost | Detect missing or misdeclared queues after boot |
| Quorum/stream leaders and memberships | Know which queues lose majority if a node stops |
| Ready/Unacked and DLQ depth | Reconcile backlogs after restart |
| Publisher confirms/nacks/returns | Distinguish broker acceptance vs. unroutable |
| Outbox pending / oldest age | Anticipate UNKNOWN events needing retry |
| Consumer last committed event ID or offset | Verify recovery/idempotency |
| Connections/channels per app instance | Anticipate reconnect load after stop |
| Disk/memory alarms, flow control, CPU | Avoid restarting an already resource-starved node |
| Node versions, plugin states, cluster identity | Avoid mismatches on rejoin |
| Client error/timeout baseline | Compare pre- vs. post-maintenance |

Never force `messages_ready=0` for every maintenance window: some systems intentionally hold large backlogs. What matters is **measuring, knowing owners, and reconciling after recovery**. For critical workflows, pause ingress or drain within a communicated deadline.

## 6. Runbook A: Single-Node Rolling Restart

### 6.1. Controlled Sequence

```mermaid
flowchart TD
    S["Cluster/queue baseline and quorum check"] --> D{"Target node quorum-critical?"}
    D -- Yes --> STOP["Halt plan: restore replicas or adjust maintenance"]
    D -- No --> C["Throttle traffic; drain clients/leaders as needed"]
    C --> P["Stop one RabbitMQ node"]
    P --> R["Restart SAME node identity and data directory"]
    R --> H["Check running + cluster_status + metadata majority"]
    H --> Q["Check queue/stream leaders, members, and catch-up"]
    Q --> E["Test publish confirm + consume ack + outbox"]
    E --> N{"All health gates pass?"}
    N -- No --> T["Remediate, leave other nodes untouched"]
    N -- Yes --> NX["Proceed to next node"]
```

**Never stop the second node merely because the first node's process shows Running.** Wait for replicas to catch up; stopping the next node while a queue is still at `2/3` online can drop it to `1/3` and lose quorum.

### 6.2. Maintenance/Drain with the RabbitMQ CLI

RabbitMQ offers maintenance mode to reduce client and queue-leader impact:

```bash
# ONLY after preflight, on the maintained node within the change window:
rabbitmq-upgrade await_online_quorum_plus_one

# Enter maintenance mode: stop new clients,
# close existing client connections, and attempt transferring eligible quorum leaders.
rabbitmq-upgrade drain

# After drain, stop the RabbitMQ node via service manager (Linux example):
sudo systemctl stop rabbitmq-server

# Restart the same node (never delete data directory):
sudo systemctl start rabbitmq-server

# Post-restart status checks:
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_running
```

`rabbitmq-upgrade drain`/`await_online_quorum_plus_one` semantics depend on RabbitMQ release; use only when supported and monitored. `drain` **does not copy classic queues to another node**, does not replicate messages everywhere, and does not replace graceful client shutdown.

If you **drained a node and then canceled the restart**, run:

```bash
rabbitmq-upgrade revive
```

After a successful restart, the node exits maintenance mode automatically; **no need to call `revive` just to finish a restart**.

### 6.3. Application-Side Java/Spring AMQP Sequence

Coordinated maintenance normally includes:

1. Shed ingress/readiness load or pause producers generating new events if timeouts cannot be tolerated.
2. Stop/scale down listener concurrency on affected nodes if workload demands, or let Spring reconnect.
3. For publishes awaiting confirms, retain **pending outbox** entries if connections drop before confirm.
4. Unacked consumer messages may **redeliver** to another node/consumer; DB side effects must be idempotent.
5. After the RabbitMQ node restarts, applications reconnect and re-register consumers.
6. Watch confirm latency, returns/nacks, redeliveries, queue lag, and error budgets.

**Distinguish clearly:** "Spring listener recovered" does not prove classic queue data was replicated. Client recovery and queue data replication are two distinct conditions.

### 6.4. Minimum Postflight Before Stopping the Next Node

| Gate | Required condition |
| --- | --- |
| Node process | Matching node name/version, application running, no crash loop |
| Cluster | Expected members online, consistent cluster view |
| Khepri metadata | Majority intact and metadata edits succeed when needed |
| Quorum queues/streams | Leaders present, online majority, replicas caught up per policy |
| Classic queues | Data-owning leader nodes up; expected backlogs accessible |
| Application | Connections restored, publisher confirms flowing |
| Consumers | Deliveries/acks healthy, no hot requeue loops or poison spikes |
| Business | Outbox age dropping, zero lost event IDs, zero double-applied DB writes |
| Monitoring | Alarms/logs/disk/memory within acceptable bounds |

If any critical gate fails, **do not roll to the next node**.

## 7. Runbook B: Planned Full-Cluster Restart

### 7.1. Why Is a Full Restart Riskier?

When all nodes stop simultaneously:

- All AMQP connections sever.
- Classic queues have no live node to serve even with intact disks.
- Quorum queues/streams lack majority until enough members return.
- Khepri metadata lacks majority until enough cluster nodes run.
- Unconfirmed publishes enter **UNKNOWN** state and rely on outbox/idempotency to reconcile.
- Client/pod startup health checks easily deadlock if orchestration waits for each node to turn Ready before starting the next.

### 7.2. Pre-Shutdown Steps

1. Announce maintenance window, RTO/RPO, owner, and rollback plan.
2. Stop **sources of new work**, wait for HTTP/scheduler/outbox claims per contract or durably persist pending work.
3. Drain consumers within a bounded deadline; expect unacked deliveries to redeliver after restart.
4. Await publisher confirms up to deadline; leave unresolved events as `UNKNOWN/PENDING` in the outbox.
5. Capture baseline cluster, metadata, queue/stream memberships, ready/unacked, and disk/capacity.
6. Ensure proper backups: definitions for topology; node/data backups per separate runbook.
7. Ensure every node preserves **the exact same node name and data directory** across restart.
8. Confirm the orchestrator can start **a majority of nodes** without waiting for one node to pass readiness before booting the next.
9. Perform controlled node shutdowns via deployment tooling; never run `reset`/`forget_cluster_node`.

### 7.3. Khepri 4.3+ Restart Sequence

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant A as Node A
    participant B as Node B
    participant C as Node C
    participant CL as Clients
    O->>A: Start process A (existing disk)
    Note over A: 1/3 metadata; may wait for majority
    O->>B: Start process B (do not wait for A Ready)
    Note over A,B: 2/3; Khepri can elect leader
    B-->>O: A/B complete broker startup
    O->>C: Start process C (existing disk)
    Note over A,B,C: Metadata/queue replicas sync & catch up
    O->>O: Verify quorum queues, streams, classic queues
    O->>CL: Allow clients to reconnect/restore producers/consumers
    CL-->>O: Confirm/ack and business checks pass
```

**The "A then B then C" order in the diagram is illustrative only**, not a rule that A must finish booting before B. What matters is **starting enough nodes to reach Khepri majority before timeout**, preserving their disks/identities, and **waiting for queue/stream recovery** before declaring the system healthy.

### 7.4. Three-Node and Five-Node Cases

| Cluster | Khepri majority | Post-full-stop startup coordination | Notes |
| --- | ---: | --- | --- |
| 1 node | 1 | Start original node | No cluster HA |
| 2 nodes | 2 | Must start both for majority | Cannot tolerate losing one node |
| 3 nodes | 2 | Start at least two nodes; never wait for one to turn Ready before starting the next | Still depends on per-queue members |
| 5 nodes | 3 | Start at least three nodes; first two wait until the third starts | A 3-member queue may live on three other nodes |
| 7 nodes | 4 | Start at least four nodes | Tune quorum coordination and startup timeouts generously |

A five-node cluster reaches metadata majority with A/B/C online, yet a quorum queue on members C/D/E has only C (`1/3`) and **cannot serve yet**. You must start **that queue's specific members**, not merely hit total cluster node count.

## 8. Kubernetes: Avoiding StatefulSet and Readiness Deadlocks

### 8.1. Common Deadlock Scenario

In a three-pod RabbitMQ cluster, a StatefulSet uses `podManagementPolicy: OrderedReady`. After a full outage, Kubernetes creates the first pod and waits for it to pass `Ready` before creating the second.

However, RabbitMQ 4.3+ needs **2/3 nodes** for Khepri metadata majority to finish booting. The readiness probe runs `rabbitmq-diagnostics check_running`, which fails while the node waits for majority.

```mermaid
flowchart TD
    A["StatefulSet OrderedReady"] --> B["Start pod rabbitmq-0"]
    B --> C["rabbitmq-0 waits for 2/3 Khepri quorum"]
    C --> D["Readiness check_running fails"]
    D --> E["Kubernetes does not start rabbitmq-1"]
    E --> C
```

**This is an orchestration/readiness ordering deadlock, not evidence of lost messages or Khepri data.** Extending readiness timeouts while keeping "wait for Ready before starting the next pod" will not fix the root cause.

### 8.2. Recommended Configuration

RabbitMQ docs recommend `podManagementPolicy: Parallel` for RabbitMQ StatefulSets so pods are created concurrently without waiting for the first pod's readiness:

```yaml
# Illustrative snippet of fields in an operator-managed StatefulSet.
# Never apply this snippet alone as a complete manifest.
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: rabbitmq
spec:
  serviceName: rabbitmq-headless
  replicas: 3
  podManagementPolicy: Parallel
  # selector, volumeClaimTemplates, and template defined
  # per your organization's existing manifest / Operator.
```

In Kubernetes:

- **Use the RabbitMQ Cluster Operator** whenever possible: it manages StatefulSet details, PVCs, discovery, and probes. Never manually edit Operator-managed objects creating drift against desired state.
- Bind **persistent volumes** permanently to exact pod identities/node names. Losing a PVC risks losing that node's message data.
- Preserve stable `StatefulSet` identities and `Headless Service/DNS` for peer discovery.
- With `Parallel`, readiness can probe the **AMQP TCP port** (`5672` or `5671` per TLS), since the AMQP listener opens near the end of startup.
- **Never** set overly aggressive liveness probes that continuously kill pods while Khepri waits for majority.
- `rabbitmq-diagnostics ping` only confirms the Erlang node is reachable, **not** that the broker is ready to serve messaging.
- `rabbitmq-diagnostics check_running` requires the RabbitMQ application to be booted; never use it to gate the first pod if startup is blocked by `OrderedReady`.

### 8.3. Probe Semantics: Choose the Right Tool for the Job

| Health check | What does it show? | Does it mean the whole cluster is ready? |
| --- | --- | --- |
| `rabbitmq-diagnostics ping` | The node's Erlang runtime responds | **No** |
| `rabbitmq-diagnostics check_running` | RabbitMQ application is running on that node | **No**; does not represent individual queues |
| TCP port `5672/5671` | Listener accepts TCP connections | **No**; does not prove business routing |
| `rabbitmq-diagnostics cluster_status` | Membership/running nodes from that node's view | **Insufficient** |
| `rabbitmq-queues quorum_status` | State of a specific queue's members/leader | Closer for a **specific queue**, still not an app test |
| Synthetic publish+consume test | Verifies business message path | Stronger, must avoid real side effects |

**Pod readiness differs from business-app readiness.** Never stuff DB/queue/cluster checks into a single liveness probe triggering restart storms; use dedicated monitoring/alerts and service-level readiness instead.

### 8.4. What If Cluster Pods Are All Crash-Looping?

Proceed in order:

1. Read `kubectl describe pod` and startup logs across **all** pods.
2. Inspect `podManagementPolicy` and readiness gates for `OrderedReady`.
3. Compare **created** pod count against **Khepri majority** requirements.
4. Verify PVCs are attached to the right nodes with proper permissions and disk capacity; **never delete PVCs** to "make pods run again."
5. Check DNS, Erlang cookie, and inter-node ports.
6. If no data corruption is evidenced, let enough pods **start their processes** per your deployment mechanism without waiting for the first pod to turn Ready before starting peers.
7. Once majority forms, verify the RabbitMQ app, membership, and each queue/stream.

`kubectl delete pvc`, renaming hostnames, deleting data directories, or running `rabbitmqctl reset` **are not fixes for a readiness deadlock**.

## 9. Unplanned Full Outage: Investigation and Recovery Order

### 9.1. Classify the Failure Cause First

There are at least four categories:

| Symptom | Likely cause | What to do first |
| --- | --- | --- |
| All RabbitMQ processes down, disks intact | Power/host outage; original nodes can restart | Keep node identities/data; start enough for Khepri majority |
| Some nodes run yet cannot see peers | DNS, network partition, firewall, Erlang cookie/inter-node TLS | Verify connectivity and membership consistency |
| Node boots as a blank broker | Wrong PVC/data dir, changed hostname/node name, or accidental reset | Halt destructive edits; preserve data and check paths |
| Not enough recoverable members | Permanent disk loss or inconsistent cluster membership | Assess metadata/queue quorums; invoke formal DR plan |

### 9.2. Step-by-Step Runbook

**Step 1 — Preserve evidence:** record outage time, node versions, hostnames, PVCs/data dirs, logs, metrics, and trigger. Never reset or force-rejoin to save a few minutes before understanding what broke.

**Step 2 — Restore foundations:** storage mounts, free disk, memory, DNS, clock sync, inter-node links, certificates, and Erlang cookies; verify node names.

**Step 3 — Start original nodes:** absent severe data corruption, start **the nodes previously belonging to the cluster** with their **original data directories**, enough to establish Khepri majority. Never wait for the first node to become Ready before starting required peers.

**Step 4 — Observe boot:** read startup logs to distinguish `waiting for quorum` from `node identity mismatch`, `Erlang cookie mismatch`, `disk full`, or feature-flag/plugin errors.

**Step 5 — Verify metadata majority:** only once enough nodes run will `cluster_status` and valid metadata operations succeed. Never declare test queues in production just to force election; use read-only health/management APIs.

**Step 6 — Verify data replicas:** each quorum queue/stream requires **its own** member majority; classic queues require their data-holding node and queue process up.

**Step 7 — Resume client traffic in a controlled way:** reconnect publishers/consumers, resume outbox dispatchers, and rate-limit large backlogs to prevent retry storms.

**Step 8 — Reconcile:** compare event IDs, confirms/returns, DB commits, unacked/redeliveries, DLQs, and pending jobs—never rely solely on queue depth shrinking.

**Step 9 — Confirm recovery:** RTO, error budgets, queue age, and business completion meet targets; document root cause and add regression/chaos tests.

### 9.3. Why Preserve Node Identity and Data Directory?

RabbitMQ node names normally derive from hostnames and govern cluster identity and data directory paths. Changing a hostname or `RABBITMQ_NODENAME`/`RABBITMQ_MNESIA_DIR` can boot the node against an **empty database**.

```text
Before outage:
  rabbit@node-a -> /var/lib/rabbitmq/mnesia/rabbit@node-a (has data)
After outage, hostname changed:
  rabbit@node-new -> /var/lib/rabbitmq/mnesia/rabbit@node-new (empty)

Node looks like a fresh broker with no old message stores.
```

Exact folder names vary by image/package/OS. **Never use this path example to locate and delete data.** Inspect `rabbitmq-diagnostics environment` or your runtime config and volume mappings, cross-checking backups/runbooks.

If one peer was `reset` into a new cluster identity, nodes holding old data may be rejected on rejoin because **both sides disagree on membership**. That requires data evaluation and formal recovery—**never reset another node holding critical data**.

### 9.4. Lacking Khepri Quorum Does Not Mean "Run force_boot"

In RabbitMQ 4.3+, `force_boot` is unsupported because Khepri requires majority. `forget_cluster_node` or replacing permanently lost nodes also requires proper cluster membership/quorum preconditions.

When only minority nodes remain:

- Never fake majority with blank nodes under new names.
- Never delete member entries just to make counts look smaller.
- Never force an out-of-date follower into acting as leader accepting writes.
- If original members can still recover, prioritize recovering **original members** and their data.
- If a majority is permanently destroyed, follow **Khepri failure recovery guidance**, backups/restores, and version-specific operator support; you may have to accept data loss or rebuild the cluster after confirming your DR plan.

**Safe recovery cannot be inferred solely from which nodes show Running.**

## 10. Verification Order After the Cluster "Is Up"

### 10.1. Seven-Gate Rule

```text
G1. Node identities + data dirs + RabbitMQ/Erlang versions
   ↓
G2. Node processes/apps, listeners, inter-node connectivity
   ↓
G3. Expected cluster membership and Khepri metadata majority
   ↓
G4. Quorum queues/streams have leaders, majority, catch-up; classic leaders ready
   ↓
G5. Exchanges, bindings, vhosts, users/permissions, policies match
   ↓
G6. Publisher confirms/returns, consumer ack/recovery, DLQs, backlogs
   ↓
G7. DB/outbox and end-to-end business flows meet SLOs
```

Repeat G3–G5 after remaining nodes rejoin. A node may open ports while queue followers are still catching up. Never declare "fully recovered" as soon as a node reappears in `Running Nodes`.

### 10.2. Post-Restart Verification Table

| Gate | Command / observable | Expectation |
| --- | --- | --- |
| Node app | `rabbitmq-diagnostics check_running` | RabbitMQ application running on required nodes |
| Inter-node | `rabbitmq-diagnostics cluster_status`, DNS/network diagnostics | Original nodes see expected peers |
| Khepri | Cluster majority, metadata operation health/logs | No timeouts from missing majority |
| Quorum queue | `rabbitmq-queues quorum_status --vhost /shop orders.critical` | Leader present, online majority, replicas caught up |
| Stream | `rabbitmq-streams stream_status -p /shop audit.events` | Stream leader/replicas per plan |
| Classic queue | `rabbitmqctl list_queues` and leader/node availability | Node holding classic message data recovered |
| Routing | Topology/binding/policy check or synthetic `mandatory` publish | Messages reach target queues without `NO_ROUTE` |
| Publisher | Confirm ack/nack/return rates, pending outbox | Sent events confirmed or held UNKNOWN for retry |
| Consumer | Active consumers, ack/redelivery/reject rates | Healthy processing, no hot requeue loops |
| Business | DB transactions, processed-event unique IDs, job states | Zero lost critical IDs, zero double-applied side effects |
| Capacity | Disk alarms, memory alarms, queue age, flow control | No stalls while draining backlogs |

### 10.3. Quorum Queue "Exists by Name" Yet Has No Leader

A queue can show up in `list_queues` because **metadata** recovered, while the queue itself still lacks online members or hasn't finished leader election.

Example on cluster A/B/C/D/E:

```text
Khepri metadata: A B C D E, 3/5 up -> READY.
Queue orders.critical: members B D E.
Currently only A B C are online.

Queue has only B = 1/3 -> lacks queue majority,
even though A B C satisfy Khepri majority.
```

The fix is normally restoring **D or E** to reach `2/3`—not deleting and redeclaring the queue. If D/E are permanently lost, move to member replacement/DR procedures with data-safety evaluation.

### 10.4. Classic Queues Differ from Quorum/Streams

For a classic queue on node C:

- If C restarts with disk intact, the queue can resume once C recovers.
- If C never returns and its disk is lost, other nodes have no copy to restore its backlog.
- Seeing the classic queue name in metadata does not prove message data exists.
- A **classic DLQ** carries the exact same risk; choose appropriate queue types/HA for critical DLQs too.

**Durable queue + persistent messages does not equal a replicated queue.**

## 11. Java Client and Spring AMQP After Restart

### 11.1. Broker HA Is Insufficient If Clients Know Only One Node

```text
Spring Boot -> rabbit@node-a (node A fails)
                     |
                     +-- quorum queue still has majority on B/C.

App only configured host node-a with no backup endpoint:
    -> Cannot automatically find B/C.
```

Provide a **multi-endpoint** or load-balancer/cluster-aware discovery strategy so clients **reconnect** once old sockets sever.

Spring Boot config example:

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a.internal:5671,rabbit-b.internal:5671,rabbit-c.internal:5671
    virtual-host: /shop
    ssl:
      enabled: true
    # username/password supplied via Secret Manager / secure environment.

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

Replace sample addresses with real endpoints; TLS certificates must carry matching SANs/hostnames. Spring AMQP reconnects and restarts listener containers, yet client recovery **does not guarantee all pre-disconnect publishes succeeded**.

### 11.2. Lost Publisher Confirm Means UNKNOWN State

```mermaid
sequenceDiagram
    participant API as Publisher + Outbox
    participant A as Node A
    participant Q as Quorum Queue B/C
    API->>A: Publish eventId=E-100
    A->>Q: Route + replicate
    Q-->>A: Commit majority
    Note over A: Node A fails before confirm reaches client
    A--xAPI: Connection lost
    Note over API: No confirm; outcome UNKNOWN
    API->>Q: Retry E-100 after recovery
    Note over Q: May receive duplicate if first attempt committed
```

The solution is **transactional outbox + idempotent consumer**, not "retrying guarantees zero duplicates":

- Every event carries a durable `eventId`.
- Persist events in the DB outbox prior to publishing where business rules require.
- Mark state complete per contract once broker confirm arrives with no return.
- Unclear confirm → keep `PENDING/UNKNOWN` for controlled retry.
- Consumers use unique constraints/processed-event tables to avoid duplicate side effects.

### 11.3. Consumer Acks Can Be Lost

```text
Consumer receives E-100 -> DB commit OK
           |
     basicAck(tag)
           |
   Connection drops before broker receives ack
           |
 RabbitMQ may requeue E-100
           |
 Another consumer receives again -> idempotency skips -> acks new tag
```

Notes:

- Delivery tags belong to **channels**, not message IDs; never reuse old tags after reconnect.
- Spring `AcknowledgeMode.AUTO` normally acks once the listener finishes; it is not broker autoAck.
- `MANUAL` must ack/nack **the right channel and exact delivery**.
- Redelivery after restart is **valid at-least-once behavior**, not the broker "wrongly duplicating data."
- For stream readers, manage dedicated offsets/checkpoints/replays rather than binding RabbitMQ Java Client `basicAck` to stream offsets.

### 11.4. When to Pause Publishers/Consumers Temporarily?

During full-cluster maintenance:

- Stop accepting new HTTP requests if contract allows, or persist them in DB/outbox for deferred dispatch.
- Do not let schedulers fire infinite publishes and hot-retry while the broker is completely down.
- Pause/resume outbox dispatchers via service-level gates.
- After recovery, ramp concurrency/rate gradually to avoid slamming DBs/queues.
- If strict business ordering is required, check each queue/stream partition and idempotent state transitions; never assume reconnects preserve all pre-outage request ordering.

**Application readiness** should reflect only true dependencies; services that merely write to an outbox can keep serving partial traffic during RabbitMQ downtime if DB/outbox stay durable and product behavior permits.

## 12. Safe vs. Restricted Commands During Restarts

### 12.1. Safer Read-Only Inspection Commands

```bash
# Read-only / diagnostics on a started cluster:
rabbitmq-diagnostics status
rabbitmq-diagnostics check_running
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_if_node_is_quorum_critical
rabbitmqctl list_queues -p /shop \
  name type durable messages_ready messages_unacknowledged

rabbitmq-queues quorum_status --vhost /shop orders.critical
rabbitmq-streams stream_status -p /shop audit.events
```

### 12.2. State-Changing Commands Require Planning

| Command | Meaning | When to use |
| --- | --- | --- |
| `rabbitmq-upgrade drain` | Put node in maintenance; curb client connections, attempt leader transfer | Controlled rolling maintenance |
| `rabbitmq-upgrade revive` | Exit maintenance mode if plans change before restart | Canceling a drain |
| `rabbitmqctl stop` | Stop node/broker process via CLI | Authorized node stop |
| `rabbitmqctl stop_app` | Stop RabbitMQ app while keeping Erlang VM up | Special admin tasks; not default replacement for OS restart |
| `rabbitmqctl start_app` | Restart RabbitMQ app after `stop_app` | When `stop_app` was intentional |
| `rabbitmqctl join_cluster` | Join/change cluster membership | **Unnecessary** for normal restart of an existing cluster member |
| `rabbitmqctl reset` / `force_reset` | Reset local node metadata/state | **Never** use for a "quick restart" |
| `rabbitmqctl forget_cluster_node` | Remove node from cluster membership | Only for evaluated decommission/recovery, never normal restarts |
| `rabbitmqctl force_boot` | Legacy forced startup | **Unsupported with Khepri** |
| Delete PVC / data directory | Wipe node state/data | Never use to fix startup or readiness failures |
| `rabbitmq-queues add_member` | Add queue replica member | Only for planned membership changes per runbook, not restarts |

### 12.3. "Waiting for Quorum" Is Usually No Reason to Reset

A node answering `rabbitmq-diagnostics ping` while failing `check_running` after a full stop may simply be waiting for Khepri majority. Check **how many nodes started and can reach one another**, never blindly run `reset`.

Conversely, if majority is online yet booting still fails, inspect logs for:

- Disk permissions/full disk or data corruption;
- Erlang cookie or inter-node TLS issues;
- Hostname/node name mismatches;
- Incompatible plugins/feature flags or versions;
- A node that was reset or holds a divergent cluster identity;
- Network partitions/firewalls/EPMD issues;
- Missing per-queue leaders/memberships.

## 13. Hands-On: Setting Up a Reproducible Lab

### 13.1. Environment

- Three RabbitMQ nodes **dedicated to experiments** (VMs, containers, or Operator test namespace).
- Matching RabbitMQ/Erlang versions, Erlang cookie, and internal network.
- Separate data directory per node; testing restarts requires **persistent disks/volumes**.
- Quorum queue `lab.orders.q` with three members, classic queue `lab.emails.q`, and stream `lab.audit.s` if the stream plugin is enabled.
- Exchange `lab.events` with pre-provisioned bindings.
- Java/Spring publisher with confirms, consumer with manual/Spring AUTO ack and DB idempotency.
- Test batch `E-001..E-050` with unique event IDs.
- Never use production queues, credentials, or DLQs.

### 13.2. Capturing the Baseline

1. Confirm the cluster has three running nodes.
2. Read `quorum_status`: queue has three members, majority `2/3`.
3. Identify leader nodes for the classic queue and stream.
4. Publish 50 events; record confirmed event IDs and return states.
5. Let the consumer process a subset, persisting business side effects in DB/inbox.
6. Record `Ready/Unacked`, DLQ, and pending outbox counts with timestamps.
7. Save sample logs/metrics for comparison without exporting secrets.

### 13.3. Lab A — Rolling Restart of a Follower

1. Pick a node that is not the classic queue leader if avoiding classic queue downtime.
2. Verify `check_if_node_is_quorum_critical` succeeds.
3. Run `rabbitmq-upgrade drain` per maintenance workflow if appropriate.
4. Stop **one node**; verify 2/3 quorum holds and publish/consume continue.
5. Restart the same node with its original data directory.
6. Wait for queue follower catch-up and cluster health.
7. Reconcile event IDs/DB; do not stop the next node before catch-up completes.

**Expected result:** quorum queue workload survives single-member stop with brief disruption depending on leader/client; classic queue experiences downtime if its leader lived on the stopped node.

### 13.4. Lab B — Restarting the Quorum Queue Leader Node

1. Run `quorum_status` to identify the current leader.
2. Confirm majority holds if the leader stops.
3. Intentionally stop the leader node in the lab.
4. Observe leader election among remaining members, confirm latency, and client reconnects.
5. Consume/ack several events after election.
6. Restart the former leader; follower catches up via Raft log.
7. Reconcile confirmed event IDs and DB state.

**Never** assert the new leader must be one specific node: Raft election can pick differently across runs.

### 13.5. Lab C — Full Restart With Majority

1. Pause ingress/publishers; verify outbox holds pending items durably.
2. Capture baseline; perform controlled stop of all test nodes without resetting data.
3. Start one node; observe it waiting for metadata quorum.
4. **Start the second node without waiting for the first to turn Ready.**
5. Wait for Khepri to reach 2/3 and RabbitMQ nodes to finish booting.
6. Start the third node and verify catch-up.
7. Verify metadata, classic queue/node, quorum/stream majorities, and publishers/consumers.
8. Resume traffic gradually and reconcile all 50 event IDs.

**Pass criterion:** no rigid "last stop first start," no `force_boot`, and no reset.

### 13.6. Lab D — Simulating Kubernetes `OrderedReady` Deadlock

Run only in a disposable test namespace:

1. Create a StatefulSet model using `OrderedReady` with readiness requiring `check_running`.
2. Simulate a full-cluster restart; watch the first pod wait for quorum while subsequent pods stay uncreated.
3. Capture logs proving the node lacks peers rather than losing queue data.
4. Update strategy to `podManagementPolicy: Parallel` via valid StatefulSet change steps.
5. Allow enough pods to start, wait for Khepri majority and queue replica recovery.
6. Use TCP readiness for node service if fitting; monitor per-queue health separately.

**Never** run this experiment in production; manage via Operator/Helm/charts rather than hand-editing Operator-owned StatefulSets.

### 13.7. Lab E — Losing Khepri Majority Without Running `force_boot`

1. In the three-node test cluster, stop two nodes.
2. Observe the lone `1/3` node cannot safely commit metadata updates; some operations time out.
3. Recover by **starting original peers** with their existing data directories.
4. Wait for 2/3 and verify metadata/queue majorities recover.
5. Never run `force_boot`, `reset`, or forget nodes to fake majority.

**Pass criterion:** recognize when to wait/recover original members vs. escalating to DR.

### 13.8. Lab F — Crash After DB Commit Before Ack

1. Producer publishes `E-900` and receives confirm.
2. Consumer receives it, commits DB transaction, and is killed/channel-closed **before ack**.
3. Restart consumer via another node.
4. Message may redeliver; consumer skips duplicate side effect via unique event ID.
5. Ack new delivery on the active channel and confirm DB applied it once.

**Pass criterion:** broker recovery does not provide exactly-once; applications need idempotency.

### 13.9. Lab G — UNKNOWN Broker Publish Outcome

1. Publish `E-901` via a node about to stop, severing the connection after send but before client receives confirm.
2. Producer marks `UNKNOWN` without **assuming the message failed**.
3. Recover the cluster and let the outbox dispatcher retry under control.
4. Consumer deduplicates `E-901` even if the broker accepted the first attempt.
5. Verify single final end-to-end result.

## 14. Test Matrix and Acceptance Criteria

| Test | Fault injection / action | What must be observed |
| --- | --- | --- |
| T01 | Restart one follower at 3/3 cluster | 2/3 metadata majority remains; queue majority intact |
| T02 | Restart quorum leader | Election runs; clients recover; confirmed events reconcile |
| T03 | Stop node holding classic queue | Classic queue becomes unavailable; peers have no data copy |
| T04 | Stop second node before first follower returns | Preflight/quorum-critical gate blocks early |
| T05 | Full stop then start only one node of three | Waits for Khepri majority; does not turn Ready alone |
| T06 | Start second node of three | Khepri finishes booting at 2/3 |
| T07 | Five-node cluster starts only two | Two nodes wait for third / time out |
| T08 | Five-node cluster has 3/5 metadata, queue only 1/3 | Metadata works while queue lacks majority |
| T09 | Kubernetes OrderedReady + check_running | Deadlock observed and traced to deployment gates |
| T10 | Kubernetes Parallel | Pods start concurrently and reach majority |
| T11 | Changed node name or wrong PVC mount | Blank-node boot detected without deleting old data |
| T12 | Wrong Erlang cookie / blocked network port | Peer connectivity fails; not misdiagnosed as message loss |
| T13 | Publisher disconnects before confirm | Outcome UNKNOWN; outbox retains event |
| T14 | Consumer DB commit followed by lost ack | Redelivery occurs; DB stays idempotent |
| T15 | Quorum queue follower rejoins | Member catches up and health gate passes before next node stops |
| T16 | Stream leader fails with majority intact | Stream recovers; offsets/replay honor contract |
| T17 | Node runs out of disk immediately after restart | Alarms/blocked publishers; never marked healthy |
| T18 | Import definitions into new cluster | Topology recreated; **does not** restore message backlogs |
| T19 | Missing DLX/binding after restart/provisioning | Mandatory returns or DLQ test catches it |
| T20 | 100 publishers retry simultaneously after restart | Backpressure/rate limits prevent retry storms |
| T21 | Quorum metadata recovers while classic leader missing | Cluster partially operational; classic queue lacks live data |
| T22 | Outbox backlog drains post-recovery | Zero lost event IDs; retries never double-apply business state |

**Never assert solely process exit code 0 or pod Ready.** Accept tests only when **queue state, publisher confirms/returns, consumer acks, and DB/outbox** all satisfy business requirements.

## 15. Metrics, Alerts, and Post-Restart Observability

### 15.1. Key Signals

| Metric / log | Expected on recovery | Alert when |
| --- | --- | --- |
| Running/expected nodes | Original nodes rejoin the right cluster | Missing/unknown member or conflicting cluster views |
| Khepri leader/quorum health | Metadata majority stable | Metadata changes time out, cluster in minority |
| Quorum queue online members | Leader and majority present | Online members below majority |
| Stream leader/replicas | Leader and enough replicas, lag shrinking | Stream unavailable or catch-up stalled |
| Classic queue leader node | Message-holding node active | Leader missing or queue unavailable |
| Publisher confirm latency | Returns to SLO | Timeouts/nacks/unknowns climbing |
| Publisher returns | Near baseline | `NO_ROUTE` spikes after topology change |
| Consumer redeliveries | Brief bump then settles | Prolonged requeue loop |
| `messages_ready` and `messages_unacknowledged` | Backlog drains per capacity | Ready climbs continuously or Unacked stays stuck |
| Outbox pending age | Drops after resume | Old events stuck past SLA |
| Disk/memory alarms | No publish-blocking alarms | Low disk, memory alarm, flow control |
| Application connection recovery | Connections stabilize | Reconnect storms or auth/TLS errors |
| Business duplicate skipped count | May spike slightly from valid redeliveries | Duplicate side effects or lost data |

### 15.2. Suggested Structured Log

```text
2026-11-28T17:00:00+07:00 INFO restart.begin type=rolling target=node-a
2026-11-28T17:00:01+07:00 INFO quorum.precheck target=node-a result=PASS
2026-11-28T17:00:02+07:00 INFO maintenance.drain target=node-a
2026-11-28T17:00:08+07:00 INFO node.stopped target=node-a
2026-11-28T17:00:30+07:00 INFO node.started target=node-a
2026-11-28T17:00:35+07:00 INFO cluster.members expected=3 running=3
2026-11-28T17:00:38+07:00 INFO queue.replicas queue=orders.critical online=3 majority=2
2026-11-28T17:00:42+07:00 INFO test.publish eventId=E-900 result=ROUTED_CONFIRMED
2026-11-28T17:00:43+07:00 INFO test.consume eventId=E-900 committed=true ackSent=true
2026-11-28T17:00:45+07:00 INFO restart.postflight result=PASS
```

This log is **illustrative**, not native RabbitMQ log formatting. `ackSent=true` only confirms the app dispatched consumer ack (no broker ack-confirmation response exists); rely on idempotency and redelivery handling.

## 16. Common Post-Restart Troubleshooting

| Symptom | Possible cause | Proper remediation |
| --- | --- | --- |
| Node passes `ping` yet fails `check_running` | Waiting for Khepri majority | Start enough peers, inspect logs, never reset |
| 3-node cluster has only 1 pod, others don't appear | `OrderedReady` + readiness gate | Switch deployment strategy to Parallel/Operator |
| 5-node cluster has two pods failing to finish boot | Needs 3/5 Khepri majority | Start third node; verify peer connectivity |
| Node "boots brand new" after reboot | Hostname/node name or data path/PVC changed | Preserve disk, verify identity/mounts, never delete |
| `cluster_status` shows all nodes yet quorum queue down | Queue membership lacks online majority/leader | `quorum_status`, recover the right replica members |
| Classic queue has no consumers despite healthy cluster | Classic leader/data node unavailable | Recover exact node/data; evaluate RTO/RPO |
| Queue hits `PRECONDITION_FAILED` on Spring boot | App redeclares mismatched queue type/args | Align IaC/Spring topology; never delete populated queues |
| Publish timeouts post-restart | Quorum queue lacks majority, broker blocked, network/TLS | Check queue status, alarms, client logs |
| Confirm ack received yet event misses queue | Exchange unroutable, publisher return | Enable mandatory+returns; check bindings |
| Backlog surges | Slow consumer reconnect, overloaded DB | Ramp concurrency gradually, rate-limit, check capacity |
| Same message appears twice | Lost ack or UNKNOWN publish retry | Idempotency by event ID |
| `ACCESS_REFUSED` after restore | User/vhost/permission mismatch, expired token | Check authz/IdP; never grant admin casually |
| Khepri majority up yet metadata queries time out | Slow IO/replication, network, or store issue | Khepri/cluster logs, disk/network, escalate |
| Former leader node A rejoins with different identity | Wrong data path/cookie/cluster identity | Reconcile identity per recovery runbook |
| Liveness keeps killing pods waiting for majority | Overly sensitive/inappropriate probe | Fix liveness/startup probes; stop restart storms |
| DLQ messages vanish as source recovers | Classic un-replicated DLQ, TTL/retention, or bad routing | Investigate topology/data DR; don't infer from source queue |
| Operator attempts `force_boot` | Misapplying Mnesia guide | Unsupported on Khepri; follow majority/recovery docs |
| Second node stopped too soon after first | Replica hadn't rejoined/caught up | Wait for postflight gates before proceeding |
| Cluster restarted yet clients point at old node | Single-endpoint SPOF | Configure multi-addresses/LB and reconnect |
| Metadata import succeeds yet queues hold 0 messages | Definitions do not store payloads | Separate data backup/restore and outbox recovery |

## 17. Self-Check Questions

1. **Core requirement when restarting an entire RabbitMQ 4.3+ cluster?** — Sufficient **majority of Khepri cluster nodes** to elect a metadata leader and finish startup.
2. **Three-node cluster boots only node A; why might `check_running` fail?** — A is `1/3`, lacking Khepri majority.
3. **Is "last node stopped must start first" mandatory on Khepri 4.3+?** — No, unlike certain legacy Mnesia guides.
4. **Should `force_boot` be used when Khepri lacks quorum?** — No, unsupported on Khepri.
5. **Why can `OrderedReady` deadlock a full-cluster restart?** — First pod waits for quorum to turn Ready, so Kubernetes never starts the next pod.
6. **What replaces `OrderedReady` in a RabbitMQ StatefulSet?** — Typically `podManagementPolicy: Parallel` per docs/Operator.
7. **Does `rabbitmq-diagnostics ping` prove the cluster is healthy?** — No, only that the Erlang runtime responds.
8. **Before a rolling stop, which command flags a quorum-critical node?** — `rabbitmq-diagnostics check_if_node_is_quorum_critical`.
9. **Before stopping the second node, what must you wait for?** — Previous node rejoined, quorum queues/streams hold majority/caught up, and postflight gates passed.
10. **Does Khepri majority guarantee every queue has majority?** — No; each quorum queue/stream has its own membership.
11. **Does a durable classic queue replicate data to peers when its leader fails?** — No in RabbitMQ 4.x.
12. **What symptoms can changing a hostname produce?** — Changed node data dir/identity, booting blank or failing to rejoin.
13. **What must be checked when changing passwords or TLS certs across a restart?** — Client/server auth, inter-node connectivity, secrets, and cert validity.
14. **Why never delete a PVC to fix a NotReady pod?** — Risks losing node data and never fixes Khepri majority.
15. **If a publisher loses confirm during node crash, what is the publish status?** — UNKNOWN; proves neither definite success nor failure.
16. **What happens if a consumer commits DB and its ack is lost?** — Message may redeliver; idempotency is required.
17. **Is waiting for Spring `RabbitListener` reconnect enough to declare recovery done?** — No; verify publish/consume/DB checks and queue health.
18. **Node process runs while a disk alarm is active—is it healthy?** — No; the broker may block publishers via flow control.
19. **Does definitions export restore quorum logs or stream segments?** — No.
20. **Five-node cluster has 3/5 metadata up while a queue is only 1/3 online—what happens?** — Metadata works, queue lacks quorum.
21. **Why not run `join_cluster` on every node restart?** — The node is already a member; normal restarts preserve original membership/data identity.
22. **Does `rabbitmq-upgrade drain` protect all message data if a node's disk fails?** — No; it assists maintenance and bounded leader/client handoff.
23. **How do you know a full restart truly finished?** — Node identity, cluster majority, queues/streams, routing, confirms/acks, and business state all pass.
24. **Can two nodes tolerate one node failure in a Raft majority group?** — No; majority of two is two.
25. **When must you escalate to disaster recovery?** — When lost members/data/cluster identity prevent safe recovery via normal restart.

## 18. Operational Pre- and Post-Restart Checklist

### 18.1. Before Restart

- [ ] Identify exact incident/task type: rolling, full shutdown, crash, upgrade, or replacement.
- [ ] Verify RabbitMQ version/metadata backend (4.3+ Khepri).
- [ ] Record cluster node list, node names, DNS, cookie, plugins/feature flags.
- [ ] Verify data dirs/PVCs, disk health, backups, and failure domains.
- [ ] Confirm Khepri metadata majority and individual quorum/stream memberships.
- [ ] Run `check_if_node_is_quorum_critical` prior to rolling stop.
- [ ] Inventory classic queue leaders and per-queue SLAs.
- [ ] Record Ready/Unacked, confirms, DLQ, outbox, and consumer baseline positions.
- [ ] Prepare ingress pause, graceful client stop, and idempotent restart steps.
- [ ] Confirm Kubernetes starts enough pods without `OrderedReady` deadlock.
- [ ] Avoid running destructive reset/force/forget just to experiment.
- [ ] Confirm rollback owner, time budget, and RTO/RPO targets.

### 18.2. After Restart

- [ ] Original nodes up with original data directories, versions, and cluster identity.
- [ ] RabbitMQ app running, listeners and inter-node links healthy.
- [ ] Khepri cluster metadata holds majority with no abnormal timeout logs.
- [ ] Quorum queues/streams have leaders, online majorities, and proper catch-up.
- [ ] Classic queue leaders returned; backlogs accessible if disks intact.
- [ ] Exchanges/bindings/vhosts/users/policies/permissions match expectations.
- [ ] Publisher confirms/returns pass for synthetic probes.
- [ ] Consumers receive, commit, and ack; redelivery rate controlled.
- [ ] Outbox PENDING/UNKNOWN resumes without losing event IDs.
- [ ] Database shows zero duplicate business effects; job states reconciled.
- [ ] Zero disk/memory alarms or retry/requeue storms.
- [ ] Monitoring/alerts restored; RTO and impact documented.
- [ ] For rolling restarts: **only after all these checks pass, stop the next node**.

## 19. Summary

When restarting a RabbitMQ cluster, distinguish **process startup order** from **actual functional recovery order**:

1. **Foundation and identity:** DNS, Erlang cookie, networking, persistent storage, node names.
2. **Metadata majority:** RabbitMQ 4.3+ uses Khepri; a restarting cluster needs a majority of nodes to elect a leader and finish booting. Never default to legacy Mnesia `last-down-first-up`/`force_boot` recipes.
3. **Data majority:** each quorum queue/stream has its own replica group; classic queues depend on the single node holding their data.
4. **Client recovery:** Java/Spring connections must reconnect, publishers handle UNKNOWN confirms, consumers handle redelivery.
5. **Business readiness:** confirms/returns, acks, DB/outbox/idempotency, DLQs/backlogs, and SLOs must all be verified.

**Rolling restart:** check quorum-critical → drain/stop/start **one node** → wait for rejoin and replica catch-up → verify end-to-end → only then proceed to the next node.

**Full-cluster restart:** stop ingress cleanly, preserve disks and identities, **start a majority of nodes without waiting for each pod to turn Ready before starting the next**, then verify metadata, individual queues/streams, and business flows. On Kubernetes, avoid deadlocks with `podManagementPolicy: Parallel` or RabbitMQ Operator-supported equivalents.

Recovery success is determined not by a "start succeeded" log line, but by **event ID integrity and genuine post-recovery message processing**.

## References

- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): node restarts, cluster startup, Kubernetes readiness deadlocks, node identity, and recovery.
- [RabbitMQ — Clustering and Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering): majority requirements, 5-node cluster startup, membership changes.
- [RabbitMQ — Metadata Store](https://www.rabbitmq.com/docs/metadata-store): Khepri metadata and differences from message data.
- [RabbitMQ — Everyday Operations with Khepri](https://www.rabbitmq.com/docs/metadata-store/everyday-operations): metadata operations when cluster majority is lost.
- [RabbitMQ — How Khepri Approaches Failure Recovery](https://www.rabbitmq.com/docs/metadata-store/failure-recovery): Raft, minority, leader election, and schema catch-up.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): Mnesia removal and Raft partition semantics from 4.3.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): quorum-critical checks, `rabbitmq-upgrade drain`, rolling recovery, and version constraints.
- [RabbitMQ — Deploying to Kubernetes](https://www.rabbitmq.com/docs/install-kubernetes-diy): StatefulSet `podManagementPolicy: Parallel`, persistent storage, and probes.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): operational health checks, readiness/liveness, and alerting.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): majority membership, leader failover, and replicated queue state.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): stream leaders, replicas, retention, and offset recovery.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): classic queue data locality and durability limits.
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): cluster/node backups, schema vs. message data, disaster recovery.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): listener container recovery, acknowledgements, `RabbitTemplate` publisher confirms and returns.
- [Spring Boot — RabbitMQ Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): addresses, TLS, connection/recovery config.
