# Supported Rolling Upgrades and Deployment Stop Conditions

## 1. Scenario: all three nodes are online, yet upgrading in the wrong order can lose quorum

An e-commerce system uses RabbitMQ as the message broker for `OrderCreated`, `PaymentCaptured`, and `InventoryReserved`. Three nodes `mq-1`, `mq-2`, `mq-3` form a cluster; critical queues are **three-voting-member quorum queues**, and Java/Spring AMQP apps use publisher confirms, manual/automatic consumer acknowledgements, and retry/DLQ.

The ops team prepares a RabbitMQ upgrade. The naive plan is "swap the image and restart the three pods one by one; once each pod comes up, move on". However, after `mq-3` restarts, `payments.q`'s replica has not caught up, another node just hit a disk alarm, and publisher confirm p99 is spiking. If `mq-2` stops immediately, the queue can lose majority and stop accepting writes.

**A rolling upgrade** upgrades **one node at a time** when the upgrade path, cluster state, and queue types permit. It **does not mean absolute zero downtime**, does not guarantee every queue survives arbitrary failures, and is never an excuse to skip health checks between steps.

This lesson belongs to the **Operations and Upgrades** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module scope covers asynchronous messaging with exchanges, queues, bindings, routing, Java/Spring AMQP, plus publisher confirms, consumer ACKs, retries, DLQ, quorum queues, security, load limits, and cluster operations.

**After this lesson, you will be able to:**

1. Distinguish rolling in-place upgrades from blue-green migrations, full-stop maintenance, and node replacements.
2. Verify RabbitMQ/Erlang version pairs, feature flags, plugins, queue types, and mixed-version limits before upgrading.
3. Calculate majority/quorum conditions before and after taking one node offline temporarily.
4. Design a **one-node-at-a-time** runbook with drain/stop/restart/rejoin/catch-up/GO gates.
5. Define **HOLD** (pause), **STOP** (halt rollout), and **ROLL FORWARD/RECOVERY** conditions with measurable signals.
6. Handle client reconnects, unknown publisher confirms, redeliveries, retries, and idempotency across node restarts.
7. Verify RTO/RPO, business outcomes, security, monitoring, and compatibility before closing the change.

## 2. What does a rolling upgrade actually change?

```mermaid
flowchart LR
    P["Publishers / Consumers"] --> LB["AMQP TCP Service / LB"]
    LB --> A["mq-1 vOld"]
    LB --> B["mq-2 vOld"]
    LB --> C["mq-3 vOld"]
    A --- B
    B --- C
    C --- A
    A --> Q["orders.q — 3 voting members"]
    B --> Q
    C --> Q
```

A viable upgrade pass looks like:

```text
Before:        mq-1=old, mq-2=old, mq-3=old
Turn 1:        mq-1=new, mq-2=old, mq-3=old
  -> wait for rejoin, replica catch-up, healthy quorum/alerts/client SLO
Turn 2:        mq-1=new, mq-2=new, mq-3=old
  -> wait for rejoin, replica catch-up, healthy quorum/alerts/client SLO
Turn 3:        mq-1=new, mq-2=new, mq-3=new
  -> verify entire cluster and applications
Finally:       consider enabling new stable feature flags per version docs
```

The interval hosting both old and new nodes is the **mixed-version window**. It is safe only if RabbitMQ officially supports those versions coexisting in **the same cluster**; never infer coexistence merely because old and new images start cleanly on their own.

### 2.1. Operations commonly confused

| Strategy | Nature | Pros | Conditions/risks |
| --- | --- | --- | --- |
| **Rolling in-place** | Stop → upgrade → start **each node**, advancing after health gates pass. | Keeps existing cluster and core infra; can maintain service given enough redundancy. | Supported version path, majority, headroom, client recovery; mixed-version window. |
| **Blue-green** | Provision new cluster, migrate topology/messages, switch clients per plan. | Isolates old and new environments; cleaner traffic fallback path. | Extra infra cost, message/order transfer, consistency, duplicates/idempotency, cutover risk. |
| **Full-stop** | Stop service/cluster deliberately, then upgrade/recover. | Fits when downtime is acceptable or in single-node setups. | Does not make **incompatible in-place** versions compatible; downtime and data recovery need plans. |
| **Grow-then-shrink** | Add new nodes, move replicas/leaders, then remove old nodes. | Suits replacing **a single** node slated for decommission. | Cluster-wide upgrades risk heavy data movement and replica identity issues; not the default over rolling. |

**Principle:** no single CLI command turns every RabbitMQ upgrade into a safe rolling upgrade. **Select the strategy after checking the version support matrix, release notes, Erlang runtime, and live cluster state.**

### 2.2. What if there is only one node?

On a **single-node** RabbitMQ instance, no peer remains to serve traffic while the process stops. Upgrading "one node at a time" is actually a **maintenance window with downtime**. If zero downtime is required, redesign the architecture (replicas/cluster, blue-green, or load shedding) and verify data semantics. Never write "rolling" on the ticket and claim zero interruption.

## 3. Gate 0: the version pair must have a supported rolling upgrade path

Before deciding how many nodes can stop at once, build a **version compatibility sheet**:

| Item to verify | Record | GO condition |
| --- | --- | --- |
| Current RabbitMQ | Full version, release series, package/container digest. | Exact identification, not just "running 4.x". |
| Target RabbitMQ | Tested target version/digest, relevant release notes. | Present in RabbitMQ's **version upgradability matrix** for the source/target pair. |
| Erlang/OTP | Running version and version in the new image/package. | Supported across **all intermediate stages** and matching target RabbitMQ. |
| Plugins | Bundled and community/custom plugins. | All required plugins have compatible builds with tested startup and behavior. |
| Feature flags | Current stable flags, pre-upgrade required flags. | State satisfies pair requirements; do not enable new flags mid-mixed-version window. |
| Metadata store | Mnesia/Khepri per release and deployment. | Free of target incompatibility/migration blockers. |
| Queue types | Classic/quorum/streams, client/protocol versions. | No removed features or unexpected semantic shifts. |
| Operator/chart | RabbitMQ Cluster Operator/Helm chart/StatefulSet, hooks. | Supports target version with tested safe-stop/readiness logic. |

### 3.1. Never assume "incrementing by one minor is always valid"

Modern RabbitMQ lines publish **explicit upgrade path tables**. Patch upgrades typically step freely within the same release series, while **skipping a release series is permitted only if the upgradability matrix explicitly lists it**.

For example (**illustrative per RabbitMQ 4.3 docs**): `4.2.x` can upgrade directly to `4.3.x`, whereas older deployments may require intermediate releases. Never extrapolate an old example indefinitely: before a change, consult the current table at `https://www.rabbitmq.com/docs/upgrade` and the docs matching your target release.

Notably, **RabbitMQ 3.13 with experimental Khepri enabled** carried specific restrictions moving to 4.x. Always record **metadata store and feature flags**, not just version numbers.

### 3.2. Checking versions on a node

**Read-only** commands run from an authorized host/container:

```bash
rabbitmq-diagnostics status
rabbitmqctl cluster_status
rabbitmqctl list_feature_flags
```

Look for RabbitMQ version, Erlang/OTP, running nodes, cluster membership, resource alarms, and feature flags. On Kubernetes, verify actual image digests and running application versions inside pods, not just YAML desired state.

### 3.3. Feature flags: handle two distinct moments

1. **Pre-upgrade:** **stable flags required by the upgrade path** must be enabled and consistent across the cluster; verify via `rabbitmqctl list_feature_flags` and version docs.
2. **During mixed-version window:** **do not** enable new feature flags supported only by the new node, or old nodes may fail to join/rejoin.
3. **After all nodes run the new version cleanly:** consider enabling **new stable flags** per docs and change approval, e.g., `rabbitmqctl enable_feature_flag all` where supported. Enabling can be **irreversible** and does not preserve downgrade paths.

```bash
# Read-only preflight:
rabbitmqctl list_feature_flags

# POTENTIALLY IRREVERSIBLE MUTATING OPERATION:
# Run ONLY at the proper phase, after approval and version checks.
# rabbitmqctl enable_feature_flag all
```

**Never run feature flags "all" mid-upgrade** just to force a new node to join. Once a flag unsupported by old nodes is enabled, assume no command can turn it back off. That marks a **point of no return via package downgrade**.

### 3.4. Downgrade is not a default rollback

Per RabbitMQ guidance, **downgrades are not officially supported**; metadata formats, feature flags, and on-disk layouts may have changed. Rollback plans must never read simply "swap image back to old tag" against the existing data directory.

Instead, choose upfront: **pause rollout + remain in mixed-version if supported for that pair**, fix forward on the new release (**forward recovery**), or use **blue-green** keeping the old environment intact with a data sync/cutover plan. Every option must be tested, not extrapolated from stateless app rollbacks.

## 4. Gate 1: sufficient quorum and redundancy for every critical queue

Quorum queues rely on replicated logs and majority. When a voting member stops, availability depends on **that queue's voting members**, not merely how many broker nodes accept TCP.

\[
\text{majority}(N)=\left\lfloor \frac{N}{2}\right\rfloor+1
\]

| Voting members | Majority | Max unavailable members tolerated while connected | Upgrade implication |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | Stopping the member stops queue availability. |
| 2 | 2 | 0 | Stopping one member breaks majority; unsuitable for zero-downtime maintenance. |
| 3 | 2 | 1 | Can stop **one** member if the other two are healthy and connected. |
| 4 | 3 | 1 | Cannot tolerate two simultaneous member failures. |
| 5 | 3 | 2 | Headroom for two member failures, subject to actual placement/health. |

**Common trap:** the cluster has 5 broker nodes, yet `payments.q` has only three voting members `mq-1`, `mq-2`, `mq-3`. Keeping `mq-4`/`mq-5` online **does not** give that queue 5 replicas.

### 4.1. "Having majority" does not mean "ready for the next step"

Suppose a queue has N=3:

```text
Initial:  A online, B online, C online      = 3/3, majority=2
Stop C:   A online, B online, C offline     = 2/3, majority still holds
Start C:  A online, B online, C catching up = not necessarily healthy 3/3 yet
Stop B immediately: A online, B offline, C lagging
  => risk of queue failing commits, bumpy failover, or backlog spike.
```

Thus after C returns, verify **C has caught up and is serving properly** before stopping B. `rabbitmq-diagnostics ping` succeeding on C does not prove C's queue member has caught up.

### 4.2. Per-queue checks

```bash
rabbitmqctl cluster_status
rabbitmqctl list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers

# Check CLI help for your exact version first:
rabbitmq-queues help quorum_status
# If the subcommand is supported:
rabbitmq-queues quorum_status -p orders payments.q
```

Never look only at `cluster_status` while ignoring leaders, online members, stream replicas, or replica sync. For streams, replica/leader and log storage have distinct semantics; check with version-appropriate tooling.

### 4.3. Safety check command before stopping a node

Some RabbitMQ versions and **RabbitMQ Cluster Operator** workflows use:

```bash
# Read help first:
rabbitmq-upgrade help await_online_quorum_plus_one

# PreStop gate in supported environments; does not replace full health checks:
# rabbitmq-upgrade await_online_quorum_plus_one
```

This checks the "online quorum plus one" condition across relevant queues before stopping the node; it does not verify business SLOs, storage, streams, external integrations, or upgrade success. If your version lacks this binary/subcommand, **do not guess alternate command names**; use tooling/operators supported by your version.

## 5. Gate 2: sufficient capacity while temporarily losing one node

When a node leaves the cluster, connections reconnect to peers, queue leaders shift, replication/consumer traffic concentrates, and backlogs build. Safe rolling upgrades must sustain load on **N-1 serving broker nodes**.

| Pressure source | Measure beforehand | Why it affects the next turn |
| --- | --- | --- |
| CPU/GC | P95 CPU, GC pauses, scheduler/load. | Remaining nodes absorb extra connections/leadership. |
| Memory / file descriptors | Headroom, memory alarms, FD/socket count. | Reconnect storms open fresh channels and connections. |
| Disk free / IOPS / latency | Disk alarm margin, oldest backlog, write/flush p99. | Replication and catch-up add I/O, impacting publisher confirms. |
| Inter-node network | RTT, packet loss, bandwidth, partitions. | Quorum consensus and replica catch-up depend on network. |
| Connections/channels | Per-node connection count, LB distribution. | Reconnect bursts spike load during stop/drain. |
| Quorum/stream members | Online members, lag/catch-up status. | Lagging members strip headroom for the next stop. |
| Application throughput | Published/confirmed/s, consumed/committed/s, error rate. | Business flow must keep progressing while one node is offline. |
| Backlog/freshness | Ready/unacked, oldest event age, DLQ trends. | Broker may be "up" while events breach freshness SLAs. |

Simple load illustration (assuming roughly even distribution): a 3-node cluster handles `9,000 publish/s`, averaging `3,000/s` per node. Losing one node forces the remaining two to carry `9,000/s`, or `4,500/s` each **if evenly balanced**. Actual queue leader placement and per-node I/O are often skewed, so this is only a **directional estimate**, not a substitute for N-1 load testing.

**HOLD condition:** if surviving nodes sit near disk alarms/CPU saturation, have partitions, or face slow replica catch-up, **do not start the next turn** even if the just-upgraded node responds to ping.

## 6. Preflight: GO / HOLD / STOP decision matrix before touching node 1

A practical change ticket requires **all three signal groups**: compatibility, live safety, and recovery planning. The goal is retaining **the authority to say "do not upgrade"** based on evidence, even when a maintenance window is booked.

| Condition | GO — cleared to start | HOLD — missing info or unready | STOP — do not continue rolling |
| --- | --- | --- | --- |
| Version path | Source → target in support matrix; release notes reviewed. | Uncertain version/Erlang/plugin compatibility. | Matrix forbids coexistence or unmet migration constraints. |
| Feature flags | Pre-upgrade stable flags enabled; cluster consistent. | Flags unreviewed or enabling still incomplete. | New node cannot join due to flag incompatibility; never force mid-rollout. |
| Cluster | Expected nodes running, zero partitions, zero alarms. | Unexplained warnings, node catching up. | Critical queue lost majority; severe partition active. |
| Replica placement | Critical queues/streams keep availability if one node stops. | Uninventoried membership or lagging replica. | Stopping target node breaks quorum in real topology. |
| N-1 capacity | Tests/math prove CPU/IO/network/FD/disk headroom. | N-1 untested, high load, tight storage margin. | Alarms, saturation, or confirm/consumer SLIs already breaching stop limits. |
| Client recovery | Java/Spring apps reconnect; idempotency/outbox tested. | Host lists, publisher confirm windows unverified. | Single-node restart loses messages/corrupts side effects in testing. |
| Recovery | Valid snapshot/backup, forward-recovery/blue-green runbook. | Restore or reconciliation unrehearsed. | No way to handle failed upgraded node or incompatible metadata. |
| Observability | Metrics, logs, queue status, synthetic tests ready. | Quiet dashboards/lagging metrics, missing baseline. | Blind to whether production still serves accurately. |

### 6.1. Illustrative measurable thresholds (examples only)

**Never** treat these numbers as RabbitMQ defaults. They are templates for SREs to replace with real SLOs, baselines, and capacities before a change:

| SLI | Example baseline | Lab GO/HOLD guide | Example STOP requiring triage |
| --- | --- | --- | --- |
| Valid publisher confirm success | `≥99.99%` in measurement window. | No meaningful drop vs. baseline. | Unknown/NACK/returned breaches error budget. |
| Confirm p99 | `45 ms` under standard offered load. | ≤ approved SLO threshold. | Exceeds `100 ms` continuously for `5 min` post-reconnect without recovery. |
| Oldest pending business event | `<30 s`. | Within freshness SLO. | Exceeds `120 s` while backlog keeps growing. |
| DLQ new messages/s | Near 0 for test event set. | No unexplained spike. | DLQ surges alongside rollout or schema mismatch. |
| Quorum queue replica health | Expected online members, zero pending catch-up. | Enough redundancy for next stop. | Member fails to catch up or majority lost. |
| Broker alarms/partitions | 0. | 0. | Any new disk/memory alarm or partition. |
| Client reconnection | Brief spike then settles. | Required apps recover within RTO. | Prolonged reconnect storm / clients stuck on dead backend. |

**Measurement windows** must be long enough to filter brief jitter yet short enough to stop before blowing storage/RTO limits. Decisions can be tiered: immediate STOP on lost quorum, vs. brief HOLD to observe a 10-second p99 blip. Document **who holds decision authority** before starting.

### 6.2. Do not look solely at `cluster_status`

A cluster showing three running nodes can still suffer:

- A quorum queue missing an online voting member or recovering its leader.
- Stream replica lag leaving insufficient headroom for the next upgrade turn.
- Healthy Management API while consumers stop ACKing due to a broken DB.
- Changed plugin behavior/config causing Spring AMQP publish confirms/returns to diverge.
- Apps reconnecting cleanly yet replaying events into duplicate side effects.

Therefore, **GO evidence** must span node, queue, application, and business SLIs.

## 7. Standard per-node sequence: drain → stop → upgrade → start → verify

An illustrative turn, **only when the version path is approved**:

```mermaid
flowchart TD
    A["Preflight version + cluster + queue + N-1"] --> B{"GO?"}
    B -->|No| X["HOLD / STOP: do not touch node"]
    B -->|Yes| C["Select 1 node, verify replica placement"]
    C --> D["Drain/maintenance per version/operator"]
    D --> E["Stop target node; keep volume/identity"]
    E --> F["Update compatible RabbitMQ/Erlang/plugins"]
    F --> G["Start and rejoin mixed-version cluster"]
    G --> H["Queue/stream replica catch-up and health tests"]
    H --> I{"GO gate for next node?"}
    I -->|No| J["HOLD, investigate, do not stop other nodes"]
    I -->|Yes| K["Next node turn or finalize cluster"]
```

### Step 1 — Pick a canary node deliberately, not randomly

Choose a node whose temporary stop **does not strip any critical queue of majority**. Inventory queue leaders, streams, online replicas, and client connection distributions. Picking a lower-traffic node helps, yet **never** rely solely on CPU: a low-connection node can still host a vital leader/member.

Record before acting:

```text
Change ID / operator / time window:
Source RabbitMQ/Erlang version:
Target RabbitMQ/Erlang version, image/package digest:
Selected node / nodename / host / persistent volume:
Critical queue/stream leader + voting members:
Cluster partitions/alarms:
Baseline publisher confirm / consumer throughput / DLQ / backlog:
Recovery option, incident lead, abort contact:
```

### Step 2 — Drain traffic using version-supported tools

RabbitMQ offers **maintenance mode** and upgrade commands like `rabbitmq-upgrade` on supporting releases. Drain stops accepting new connections, closes existing client connections, and transfers leadership where safe. **Exact behavior varies by version, queue type, and operator.**

```bash
# On the exact broker, before doing anything:
rabbitmq-upgrade --help
rabbitmq-upgrade help drain
rabbitmq-upgrade help revive
```

**Never run a sample maintenance command directly in production without reviewing your RabbitMQ/Operator version**; under the Kubernetes Operator, manual mutations may be reconciled back. With an LB, pulling a node from **new connections** does not terminate long-lived AMQP sockets. Choose the proper drain mechanism and verify clients actually reconnect.

### Step 3 — Stop exactly one node

Stop the node using the **official deployment mechanism**: systemd/service manager, container orchestration, or RabbitMQ Cluster Operator. Never use commands that wipe data or membership to simulate a stop.

- **Never** run `rabbitmqctl reset`, `force_reset`, or `forget_cluster_node` as standard upgrade steps.
- **Never** delete PVCs/data directories, rename `RABBITMQ_NODENAME`, or change the Erlang cookie mid-upgrade.
- **Never** stop a second node before the first rejoins and replicas catch up past the gate.

With an N=3 queue having one member on the stopped node, the remaining two need 2/3 majority; if one of those two also fails, availability drops. **Monitor actively while one node is offline** with explicit STOP triggers.

### Step 4 — Upgrade software without accidentally changing identity

- Install verified compatible target RabbitMQ and Erlang versions.
- For non-bundled plugins, install target-compatible builds; avoid copying old plugin binaries blindly.
- Preserve persistent data, volume permissions/ownership, nodename, Erlang cookie, and hostname resolution.
- Reconcile `rabbitmq.conf`, environment/secret mounts, TLS certificates, listeners, and feature-flag state against the plan.
- On Kubernetes, verify image digest/operator version, StatefulSet update strategy, PVC mounts, and hooks.

**Never equate "pod Running" with RabbitMQ recovered.** Pod liveness/readiness, RabbitMQ app, Erlang peer membership, queue/stream members, and business results are distinct layers.

### Step 5 — Start and wait for rejoin

Mostly **read-only** checks:

```bash
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics listeners
rabbitmq-diagnostics -q check_local_alarms
rabbitmqctl cluster_status
rabbitmqctl list_feature_flags
```

Confirm the target nodename lists as **running**, with zero partitions, resource alarms, plugin/metadata/flag errors, and restored TLS/listeners. If the node fails to rejoin, **HOLD immediately**; never "fix" via `reset` or hastily enabling new flags.

### Step 6 — Wait for queue/stream members to catch up

Once the node rejoins, syncing metadata and replicas still takes time. Verify:

- Queue/stream leaders and online voting members returned to required redundancy.
- No ongoing catch-up blocks safely stopping the next node.
- Replication/network/storage I/O stays within safe budgets.
- Publisher confirm latency and consumer throughput returned to baseline/SLO.
- Ready/unacked backlog is stable or draining, with oldest event age within SLO.

**Note:** seeing all node names in `cluster_status` is not proof that queues are safe before the next restart.

### Step 7 — Return the node to client connections

Once node and queues are healthy, execute **revive/return-to-LB** per runbook/version. Verify:

- New AMQP connections reach the endpoint with TLS/hostname verification and valid account/vhost.
- Java/Spring AMQP clients recover, listener consumers re-register, and publishers continue confirms.
- No reconnect storm or queue leader thrashing occurs.
- Apps avoid duplicate business side effects on post-restart redeliveries/retries.

Mark a turn **GO for next node** only after steps 5–7 pass and are logged in the change record.

## 8. Minimum technical evidence after each node

| Level | Check | Outcome to record |
| --- | --- | --- |
| Runtime | `rabbitmq-diagnostics ping` / `check_running` | Node responsive; app running. |
| Listeners | `rabbitmq-diagnostics listeners` | AMQP/AMQPS/Management endpoints right; no unintended open ports. |
| Cluster | `rabbitmqctl cluster_status` | Target node running; zero partitions; peers healthy. |
| Feature flags | `rabbitmqctl list_feature_flags` | Zero flag incompatibilities. |
| Queue/stream | Version-supported `rabbitmq-queues`/Management API/stream tools | Majority, leaders/replicas, and catch-up meet redundancy. |
| Resources | Alarm checks, disk/CPU/memory/network metrics | Zero alarms and sufficient N-1 headroom. |
| Publisher | Correlated confirms, returns, pending age, p99 | Valid ACK rate/SLO; no unknown/NACK spikes. |
| Consumer | Ready/unacked, committed/s, redelivery/DLQ | Business processing progressing; zero duplicate side effects. |
| Business | Synthetic event, outbox/processed-event ledger | Test event reached queue and committed downstream. |

### 8.1. Post-rejoin canary event verification pattern

Suppose a synthetic test event `eventId=upgrade-check-2026-001` publishes to a **safe synthetic vhost/queue** and waits for the consumer to record business completion. In Java/Spring AMQP:

```text
Publisher:
  eventId = "upgrade-check-2026-001"
  correlationId = "maintenance-window-42"
  publish attempt ID = distinct UUID
  mandatory = true, publisher confirms = correlated

Consumer:
  receives eventId, processes in transaction
  deduplicates by (consumer, eventId)
  ACKs after processing/commit per contract

Validation:
  confirm ACK + no returned
  processed-event ledger holds eventId exactly once
  end-to-end latency within SLO
  zero terminal DLQ growth
```

**Never use canary events that trigger real payments or cancel real orders.** Production needs synthetic topology or controlled sandboxes measuring end-to-end without real side effects.

## 9. Deployment stop conditions: distinguishing HOLD, STOP, and RECOVERY

During an incident, "stop the rollout" means strictly: **stop touching further nodes, enable no new features, delete no data**, while continuing safe operations to restore impacted services.

### 9.1. Three decision states

| Decision | Meaning | Next action |
| --- | --- | --- |
| **GO** | All hard gates pass, SLIs within thresholds, sufficient redundancy to stop next node. | Record evidence and approver; advance to **one** node. |
| **HOLD** | Metrics/conditions not yet met or root cause unclear, without severe incident. | Do not touch next node; intensify observation, wait for catch-up/fix, set review deadline. |
| **STOP / ABORT ROLLOUT** | Severe impact on availability, data safety, support compatibility, or SLOs. | Halt upgrade steps; invoke approved incident/rollback/forward-recovery plan. |

### 9.2. Hard STOPs never replaced by "wait and watch"

These signals normally trigger a **hard STOP** for rolling deployments:

1. **No supported rolling upgrade path:** discovered target version/Erlang/plugin/metadata store cannot coexist; mixed-version unauthorized.
2. **New node fails to rejoin cluster**, logging feature flag, metadata schema, nodename/cookie, or plugin incompatibilities.
3. **Lost majority** on a critical quorum queue, or stopping the next node will inevitably break majority.
4. **Network partition** or unstable inter-node connectivity; repeated leader elections.
5. **New disk/memory alarm**, free storage below safe margin, or unavailable queue/stream data.
6. **Severe publisher confirm degradation:** unknown/NACK rising, valid confirms breaching error budget.
7. **Unacceptable business event loss/duplicate side effects**, DLQ surging, or schema parse failures.
8. **Blind telemetry** during mixed-version maintenance leaving state unverifiable.
9. **Security regression:** TLS/listener/permissions/secrets changes exposing endpoints or breaking client auth broadly.
10. **Recovery time exceeding RTO or maintenance deadline**, backlog/freshness breaching SLO with no load-shedding path.

STOP does not mean shutting down the whole cluster. Usually the right response is **keeping healthy nodes serving**, isolating the failing upgrade turn, and recovering per playbook. "STOP deployment" differs completely from "STOP RabbitMQ".

### 9.3. Timeboxed soft HOLD

For example, after upgrading `mq-3`:

- Node rejoined, yet stream replicas are catching up with shrinking lag.
- Publisher confirm p99 rose 20% for one minute then began recovering, staying inside SLO.
- Oldest event age rose slightly yet stays inside business budget.
- Some connection resets/consumer redeliveries occurred while idempotency handled them cleanly.

In that case, **HOLD** for a defined window; do not upgrade the next node until replica redundancy returns and SLIs stop degrading. If lag stalls or breaches the deadline, **escalate to STOP** and open an incident.

### 9.4. Decision record template

```text
Window: 2026-11-28T08:00Z... (example)
Change ID: RMQ-UPG-LAB-42
Just-upgraded node: mq-3
Old -> new RabbitMQ/Erlang: <record actual>
Rolling compatibility: VERIFIED / NOT_VERIFIED
Node rejoin: YES / NO
Queue majority (critical queues): HEALTHY / DEGRADED / LOST
Replica catch-up: DONE / IN_PROGRESS / STALLED
Disk/memory/partition alerts: NONE / PRESENT
Confirmed publish rate + p99: <measured values>
Oldest event age / DLQ change: <measured values>
Synthetic business flow: PASS / FAIL / NOT_RUN
Decision: GO / HOLD / STOP
Decider / timestamp / next checkpoint / reason:
```

Never write "node Up" in place of the full evidence set. The record must let the next shift see **why** advancing to the next node or halting was justified.

## 10. When a node upgrade fails: recover without destroying data

### 10.1. New node fails to start or rejoin

Investigation flow:

```mermaid
flowchart TD
    A["New node fails to rejoin"] --> B["STOP rollout; do not stop surviving nodes"]
    B --> C{"Critical queues keep majority?"}
    C -->|No| D["Incident: preserve replicas, recover network/node per playbook"]
    C -->|Yes| E["Keep cluster serving in current state"]
    E --> F["Collect logs, versions, Erlang, flags, nodename, cookie, plugins"]
    F --> G{"Supported compatible fix exists?"}
    G -->|Yes| H["Forward repair on failed node, restart, verify rejoin"]
    G -->|No| I["Execute approved recovery/migration plan"]
```

Non-destructive checks:

```bash
rabbitmq-diagnostics status
rabbitmqctl cluster_status
rabbitmqctl list_feature_flags

# Run on exact host/pod with matching tool version; inspect environment logs.
```

Check release notes, Erlang requirements, plugin startup logs, certificates, hostname resolution, `RABBITMQ_NODENAME`, and Erlang cookie. **Never run `rabbitmqctl reset` / `force_reset` or delete PVCs** just to make the process "clean", as that can destroy recoverable state/replicas.

### 10.2. Quorum queue loses majority

This is a **data/availability incident**, not merely readiness. Priorities:

1. Halt upgrading further nodes.
2. Preserve all voting members' data volumes, including offline members.
3. Identify which queues lack majority, which members remain online, and any partition/disk errors.
4. Recover **the original member or network path** safely to regain majority.
5. Never attempt to "force promote" a minority replica without consistency/data-loss assessment and an official playbook.
6. Once quorum returns, verify confirmed publishes, queue leaders, consumers, and reconciliation.

Adding a brand-new node to the cluster does not make it a voting member of a queue missing quorum. Never scale up broker pods expecting that to fix majority loss.

### 10.3. Can you downgrade simply by swapping the image?

**Not by default.** RabbitMQ does not commit to supporting downgrades of data/metadata state. Once the new package boots, feature flags or storage/metadata migrations can prevent older binaries from reading or joining safely.

Viable options must be **chosen and tested pre-change**, such as:

- Fixing config/plugin issues on the new release and continuing rolling (**forward recovery**).
- Pausing rollout and temporarily running a mixed-version cluster **strictly within that pair's supported window**.
- Blue-green: routing traffic back to the old cluster if data/traffic remained synced per contract without split-brain.
- Restoring from a **version-supported backup/snapshot** per RPO/RTO (data post-snapshot may need replay/outbox).

**Never use stateless Deployment image rollback as a rollback plan for stateful RabbitMQ.**

### 10.4. Blue-green is a migration, not a one-line DNS flip

When rolling is unsupported or too risky, blue-green uses two independent clusters:

```text
Old cluster A (source of truth pre-migration)
  | export definitions / build target topology
  | replication/forwarding via Shovel/Federation/app bridge
  v
New cluster B (target version)

Switch consumers/publishers under gated plan and reconciliation
Retain A during policy rollback window
```

You must design **event ordering, handling the exactly-once illusion, at-least-once duplicates, idempotency, routing cutover, backlog catch-up, topology/permissions, and end-to-end business state**. Definitions export **excludes message data**. Flipping DNS for all Java clients from A to B does not put A's queued messages onto B.

## 11. How do Spring AMQP/Java Clients survive node stops?

Rolling upgrades drop TCP connections attached to each restarting node, forcing clients to recover. That is normal in rolling upgrades yet still carries real impacts:

- Old connections/channels close; pending publisher confirm futures may become **unknown outcomes**.
- UnACKed consumer deliveries may be redelivered once connections close and queues resume serving.
- Client/connection-factory automatic topology recovery can recreate app-declared consumers/bindings, yet does not replace topology provisioning ownership.
- Long-running listeners with side effects outside DB transactions still require idempotency for redeliveries.
- In-flight RPC calls may time out; late responses need correlation ID/pending-map cleanup.

### 11.1. Spring Boot configuring a stable LB endpoint

```yaml
# Spring Boot 3.x/Spring AMQP example; requires real AMQPS listener + trusted CA.
spring:
  rabbitmq:
    host: orders-mq.internal.example
    port: 5671
    virtual-host: orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    connection-timeout: 10s
    requested-heartbeat: 30s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        prefetch: 50
        acknowledge-mode: auto
```

`orders-mq.internal.example` is an **AMQP client-facing endpoint**, not `rabbit@mq-1`. The LB needs proper health/drain policies; AMQPS needs a cert SAN matching the client hostname and trust chain. Secrets come only from secret managers/env injection.

If clients configure a list of node addresses, ensure all addresses belong to the **same cluster and vhost/topology**:

```yaml
spring:
  rabbitmq:
    addresses: "mq-1.internal.example:5671,mq-2.internal.example:5671,mq-3.internal.example:5671"
```

These two forms are **alternatives**; never configure conflicting `host/port` and `addresses` without verifying effective config. Never mix addresses from two separate RabbitMQ clusters as fake failover across one data store.

### 11.2. Publisher confirms and unknown-outcome windows

```mermaid
sequenceDiagram
    participant P as Java/Spring Publisher
    participant A as RabbitMQ node A
    participant Q as Quorum queue
    P->>A: basic.publish(eventId=evt-101)
    A->>Q: Route + commit per queue type
    Note over A: Node drained/restarted
    A-xP: Connection closes before confirm reaches client
    Note over P: Outcome UNKNOWN
    P->>Q: Retry evt-101 via another node
    Note over Q: Two deliveries of evt-101 may exist
```

**Never assume "no confirm received = broker didn't save it".** The first publish may have committed right before the ACK vanished. Therefore:

1. Persist events in a **transactional outbox** when zero event loss is required.
2. Only a valid publisher confirm ACK (with zero mandatory return per routing contract) confirms broker acceptance.
3. On timeout/disconnect, keep the logical `eventId` and generate a fresh `attemptId` for retries.
4. Consumers deduplicate via unique constraints/processed-event ledgers before applying business side effects.
5. Never spin tight infinite retries while nodes restart; use backoff/jitter and bounded outstanding confirms.

### 11.3. Consumer redelivery and ACK

```text
Listener receives eventId=evt-101
  -> write processed_event(consumer, eventId) in transaction
  -> execute business update within matching transaction
  -> transaction COMMIT
  -> listener completes; container ACKs per AcknowledgeMode

Node/client connection closes before broker records ACK:
  -> broker may redeliver evt-101
  -> unique constraint detects event already processed
  -> skip duplicate side effect; ACK per policy
```

In Spring listeners with `acknowledge-mode: auto`, the container generally ACKs after the handler completes cleanly per config; **do not confuse** this with a Java method auto-ACKing the business DB. With manual ACKs, call `basicAck` only after business conditions finish, using the delivery tag of the matching channel; `basicAck` receives no return confirmation like publisher confirms.

### 11.4. Signs an application cannot survive rolling upgrades

| Symptom | Impact | Fix |
| --- | --- | --- |
| App knows only one static pod IP/nodename. | Reconnects to the stopped endpoint. | Use LB/Service or cluster node list; verify recovery. |
| App crash-loops when connection closes. | Extended SLO downtime despite healthy cluster. | Bounded reconnect/backoff/jitter and proper readiness. |
| Producer reports success as soon as `convertAndSend` returns. | Lost/unknown publishes go undetected. | Correlated confirms, returns, outbox/attempt ledger. |
| Non-idempotent consumer. | Redeliveries double-charge or double-deduct inventory. | Unique constraints/transactions and logical event IDs. |
| Listener retries immediate requeues forever. | Retry storm during broker failover. | Backoff, retry budget, terminal DLQ. |
| Unbounded prefetch. | Massive unacked in-flight counts and replay post-reconnect. | Bound prefetch/concurrency to processing capacity. |
| RPC pending map lacks timeout cleanup. | Memory leaks/late replies miscorrelated. | Correlation IDs, bounded timeouts, cleanup, and idempotency. |
| Spring `RabbitAdmin` has admin rights and redeclares wrong-version topology. | Declaration mismatch/`PRECONDITION_FAILED`. | Separate topology owner/provisioning; verify converters/arguments pre-rollout. |

## 12. Upgrading on Kubernetes/Operator vs. VM/systemd

### 12.1. RabbitMQ Cluster Operator on Kubernetes

When managed via the RabbitMQ Cluster Operator, updating desired state (such as RabbitMQ image) triggers a `StatefulSet` rolling update. Operator/StatefulSet hooks can perform pre-stop safety checks in supporting versions/workflows.

**Never assume** every Kubernetes deployment automatically invokes `rabbitmq-upgrade await_online_quorum_plus_one`. Inspect live manifests, Operator versions, release notes, and test `preStop` behavior. Treat the Operator as the **owner of desired state**, avoiding manual Pod edits that fight reconciliation.

**Observation-only** commands example:

```bash
# Replace namespace and resource names for your authorized environment.
kubectl -n messaging get rabbitmqclusters
kubectl -n messaging get statefulsets
kubectl -n messaging get pods -o wide
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp
```

Inspect readiness, `StatefulSet` update strategy, PodDisruptionBudgets, replica counts, PVCs, and resource limits. Never set arbitrary `maxUnavailable`/parallel restarts on a quorum-queue RabbitMQ cluster. **PDBs are only one defensive layer:** they do not verify per-queue/stream members or business SLOs, and never replace readiness/change gates.

### 12.2. VM/systemd or other container orchestration

On VMs/bare-metal hosts, stopping the RabbitMQ service, installing packages, upgrading Erlang, and restarting follow your service manager and OS packaging. Illustrative operational commands:

```bash
# Read-only: verify systemd unit or OS release (if using systemd).
systemctl status rabbitmq-server
rabbitmq-diagnostics status
rabbitmqctl cluster_status

# Stop/start/package updates are MUTATING operations:
# follow approved procedures for exact OS/version on one node at a time.
```

**Never copy-paste an "upgrade all nodes" `apt/yum/docker/kubectl` loop** without pre/post gates. Restart order, nodename/cookie/volume preservation, and dependency migrations differ by packaging.

### 12.3. Behind load balancers

- LB draining typically halts **new connections**; existing long-lived AMQP connections can persist.
- RabbitMQ maintenance/drain can actively close connections to force reconnects; check version compatibility.
- Do not dump all connections onto a freshly rejoined backend immediately; check alarms/leaders/catch-up first.
- During upgrade windows, configure clients with retry jitter to prevent thundering reconnect storms.
- TCP health does not guarantee data health: a node accepting TCP might still fail to serve a queue lacking majority.

## 13. Monitoring must span from RabbitMQ to business outcomes

### 13.1. Rollout gate metric set

| Group | Metric | Condition to watch |
| --- | --- | --- |
| Broker node | Running nodes, partitions, Erlang/RabbitMQ versions. | Mixed versions stay within supported range; upgraded node rejoins cleanly. |
| Alarms | Memory, free disk, file descriptor/socket pressure. | Zero new alarms; sufficient N-1 headroom remains. |
| Queue/stream | Online members, leaders, replica lag/catch-up. | Sufficient majority and redundancy for **next stop turn**. |
| Publishers | Attempts/s, valid confirms/s, returned/NACK/unknown. | Steady throughput; errors within budget. |
| Confirm tail latency | P50/p95/p99, oldest outstanding confirm. | No sustained spike post-reconnect/catch-up. |
| Consumers | Consume/commit/s, redelivery rate, unacked. | Business pipeline advancing without retry storms. |
| Backlog | Messages ready/unacked, oldest event age. | Maintenance backlog fits budget with adequate drain rate. |
| DLQ | New DLQ rate, poison/schema mismatches. | No new spikes from upgrade/plugin/converter changes. |
| Java client | Reconnect counts, open channels, registered listeners. | Connections recover within RTO without duplicate side effects. |
| E2E business | Order/payment states, idempotency ledger, synthetic transactions. | Business SLOs pass; zero unreconciled events. |

Never use per-message `eventId`, `traceId`, or `attemptId` as **Prometheus labels**: cardinality will explode unboundedly. Keep those IDs in logs/traces or durable ledgers; use low-cardinality labels like `service`, `vhost`, `queue`, and `outcome` on metrics.

### 13.2. Three independent measurement chains

```text
Broker health:
  mq-3 started -> cluster member running -> queue replica caught up

Producer reliability:
  outbox event -> publish attempt -> confirm ACK/no return
  or -> UNKNOWN/NACK/returned -> retry policy

Business progress:
  event routed -> delivery -> consumer commit -> ACK
```

If `cluster_status` looks healthy yet `business progress` stalls, **do not GO**. If publisher confirm ACKs look fine yet consumer commits/s halve, backlogs grow and end-to-end RTO can fail.

### 13.3. Change-correlated contextual logs

Record every check/change line with:

```json
{
  "changeId": "RMQ-UPGRADE-LAB-42",
  "phase": "post-node-rejoin",
  "node": "mq-3",
  "decision": "HOLD",
  "reason": "replica_catchup_in_progress",
  "queue": "payments.q",
  "rabbitmqRelease": "target-release-from-inventory",
  "observedAt": "2026-11-28T08:02:00Z"
}
```

This is an **illustrative log format**, not automatic RabbitMQ output. Avoid logging secrets, Erlang cookies, full configs, or sensitive payloads. Use `changeId` to join deployment events, broker logs, and application traces.

## 14. Forecasting capacity and backlog during upgrade windows

### 14.1. Use net rates, not just queue ready counts

Let:

- `λ`: producer arrival rate (events/s).
- `μ`: sustainable consumer commit rate during upgrade (events/s).
- `Q`: pending backlog.
- `D`: duration of degraded/paused component.

```text
If μ < λ:
  new backlog grows by roughly (λ - μ) × D.

If μ = 0:
  new backlog grows by roughly λ × D.

Upon recovery when μ > λ:
  net drain rate = μ - λ.
  approximate drain time = Q / (μ - λ).
```

**Trial calculation**: producers continue emitting `1,200 events/s`; consumer capacity drops from `1,500` to `700 events/s` for `20 minutes` during one node's maintenance:

```text
New backlog ≈ (1,200 - 700) × (20 × 60)
            = 500 × 1,200
            = 600,000 events

Post-recovery, if consumers process 1,500 events/s:
  drain rate = 1,500 - 1,200 = 300 events/s
  drain time ≈ 600,000 / 300 = 2,000 s ≈ 33 minutes 20 seconds
```

Even though maintenance lasted only `20 minutes`, event freshness lags for **over 30 extra minutes**. If the business SLO permits only 5 minutes of lag, the upgrade **fails GO readiness** unless you throttle intake, add consumer headroom, split traffic, or switch strategies.

### 14.2. Disk capacity during lost-replica windows

With `2 KiB` average payloads, 600,000 new backlog events carry roughly:

```text
600,000 × 2 KiB = 1,200,000 KiB ≈ 1.14 GiB
```

That is **raw payload only**; add storage overhead, message metadata, WAL/log segments, replication factor, retained stream history, DLQs, and headroom. Never take `1.14 GiB × N` as an exact universal formula without measuring. During replica catch-up, network/disk must handle additional read/write traffic for backlog sync.

**Capacity GO gates** should verify:

1. Does the broker have disk margin to absorb maintenance **and catch-up** backlogs?
2. When leaders move, do the remaining two nodes have CPU/IO/network for the load?
3. Once the node returns, does `μ` exceed `λ` enough for backlog to actually shrink?
4. Could queue TTL/retention expire messages before catch-up finishes?
5. Do DLQs and retry queues have capacity if error rates spike?
6. At what threshold must upstream ingest be throttled/backpressured?

**STOP** if projections show hitting disk alarms or retention deadlines before replicas recover, even if current `messages_ready` looks modest.

### 14.3. Uneven workload distribution

Each quorum queue has one leader; never assume every node handles exactly `1/N` of every queue. If a hot queue's leader sits on the node being stopped, failover can shift disproportionate write load onto one surviving node. Record **leader placement** and watch per-node metrics before/after each turn.

## 15. Concrete change runbook: three-node cluster with quorum queues

Lab assumptions:

```text
Cluster:     mq-1, mq-2, mq-3
Queues:      orders.created.q, payments.confirmed.q
Queue type:  quorum; each queue has 3 voting members
Vhost:       orders
Clients:     Spring Boot 3 / Java AMQP 0-9-1
Strategy:    rolling, solely because version pair was confirmed in support matrix
Plan order:  mq-3 -> mq-2 -> mq-1 (example, not a universal rule)
```

### 15.1. Preflight change record

| Check | Command/data source | PASS when |
| --- | --- | --- |
| Source/target support | Official RabbitMQ upgrade docs + release notes. | Version pair allows rolling. |
| Erlang/plugins | `rabbitmq-diagnostics status`, package inventory. | New version compatible; dependencies staged. |
| Feature flags | `rabbitmqctl list_feature_flags`. | Required stable flags already enabled. |
| Nodes/alarms | `rabbitmqctl cluster_status`, diagnostics. | 3/3 running, zero partitions/alarms. |
| Queue members | Version-matched `rabbitmq-queues`/Management API. | 3/3 online and able to lose one member. |
| Backlog/performance | p99 metrics, ready/unacked, DLQ, consumer committed/s. | Within SLO with headroom. |
| Recovery | Snapshot/backup + replay/outbox plan. | Rehearsed in staging; RPO/RTO acceptable. |
| Client | Canary restart/reconnect test. | Producers/consumers recover, zero duplicate effects. |

If any hard gate FAILS, never tick "acknowledged" and proceed. Any exception requires appropriate-level approval with controlled risk evidence; for unsupported version paths or lost majority, **change strategy**.

### 15.2. Turn `mq-3`

1. Capture 5–15 minutes of workload-representative baseline metrics/status.
2. Verify `mq-3` holds no unmovable critical data/leaders and stopping it keeps majority.
3. Drain/maintenance per supported RabbitMQ/Operator method; stop new connections/wait for clients to shift.
4. Stop `mq-3` via service manager/Operator; never reset or alter nodename/volume.
5. Install pinned RabbitMQ/Erlang/plugins; start `mq-3`.
6. Inspect logs, running cluster status, queue/stream members, and data catch-up.
7. Send a synthetic event verifying confirm ACK/no return + consumer commit/idempotency.
8. Issue **GO/HOLD/STOP** based on SLOs and queue redundancy. Log decision.

### 15.3. Turns `mq-2` and `mq-1`

**Begin only** after the previous turn recorded GO evidence and the cluster regained headroom for the next node. Repeat steps 1–8 identically. **Never script a cron restarting all nodes every 30 seconds** without health gates. On Kubernetes, verify rolling controllers and preStop/readiness hooks enforce single-node safety without breaking quorum.

### 15.4. Finalizing cluster and feature flags

Once all three nodes run target and stabilize:

1. Verify healthy cluster, plugin/feature-flag compatibility, and complete replica catch-up.
2. Compare baseline vs. post-upgrade confirm p99/throughput, consumer rates, DLQ/oldest lag, TLS/permissions.
3. Re-run end-to-end test events/endpoints per business contract.
4. Enable **new** stable feature flags if required by docs and change plan, **after** zero old nodes remain—knowing enabling may be irreversible.
5. Re-read feature flags, verify post-change behavior, and update runbooks/alert thresholds.
6. Close change only with RPO/RTO/SLO evidence, not just upgraded node counts.

### 15.5. Aborting mid-rollout

If consumer lag climbs past SLO after `mq-3`:

```text
HOLD:
  do not stop mq-2/mq-1
  inspect queue/stream catch-up, disk IO, and reconnects
  apply backpressure if backlog grows rapidly
  re-measure inside a timeboxed deadline

If escalated to hard STOP:
  keep surviving healthy nodes serving
  activate incident lead and recovery plan
  preserve data volumes, outbox, and logs
  do not enable new feature flags
  do not run force_reset/forget_cluster_node
  resume/change strategy only with approval & evidence
```

Key point: **stop the rollout to protect the system, rather than letting the rollout stop the system**.

## 16. Automating gates: observation scripts vs. upgrade scripts

Good automation **collects data, flags HOLD/STOP, and prompts an accountable human approver** before mutating steps. It must never run `stop_app`/`reset`/`forget_cluster_node` or delete data directories whenever a health check fails.

### 16.1. Read-only preflight on one broker

Bash example run on a host/container with RabbitMQ CLI and proper permissions:

```bash
#!/usr/bin/env bash
set -euo pipefail

NODE="rabbit@mq-3"
VHOST="orders"

echo "[READ-ONLY] node ping: $NODE"
rabbitmq-diagnostics -n "$NODE" -q ping

echo "[READ-ONLY] app running: $NODE"
rabbitmq-diagnostics -n "$NODE" -q check_running

echo "[READ-ONLY] local alarms: $NODE"
rabbitmq-diagnostics -n "$NODE" -q check_local_alarms

echo "[READ-ONLY] cluster status"
rabbitmqctl -n "$NODE" cluster_status

echo "[READ-ONLY] feature flags"
rabbitmqctl -n "$NODE" list_feature_flags

echo "[READ-ONLY] queue depth"
rabbitmqctl -n "$NODE" list_queues -p "$VHOST" \
  name type messages_ready messages_unacknowledged consumers

echo "[COLLECTED] Manual quorum/stream, version and business gates remain"
```

**Important limitations:** this script **does not** prove the support matrix, real queue voting members/stream lag, data catch-up, application SLOs, rollback feasibility, or safety of stopping `mq-3`. It collects **partial read-only evidence** and cannot emit GO alone.

If tool versions vary in syntax/field names, check `rabbitmqctl help`/`rabbitmq-diagnostics help` before putting scripts into pipelines. Listing huge queue/connection counts adds load; set sane frequencies and timeouts rather than polling every few seconds on big clusters.

### 16.2. Decision engine logic (pseudocode)

```text
function approveNextNode(state):
    if !supportedVersionPath || !erlangCompatible || !pluginsCompatible:
        return STOP("unsupported rolling path")

    if !requiredFeatureFlagsEnabled:
        return STOP("feature-flag prerequisites failed")

    if clusterPartition || brokerResourceAlarm:
        return STOP("cluster health unsafe")

    if anyCriticalQueueMissingMajority:
        return STOP("critical queue unavailable")

    if stoppingNextNodeWouldRemoveMajority:
        return STOP("insufficient quorum for planned stop")

    if currentNodeNotRejoined || replicasStillCatchingUp:
        return HOLD("waiting for recovery")

    if applicationSLIBreachesHardStop || businessReconciliationFailed:
        return STOP("application SLO or data integrity breach")

    if telemetryMissing || capacityHeadroomUnknown:
        return HOLD("insufficient evidence")

    if inFlightRecoveryNotComplete || reconnectRateStillHigh:
        return HOLD("client recovery pending")

    return GO("record approval and proceed with exactly one node")
```

Pseudocode is not a RabbitMQ command, does not calculate majority automatically, and must be backed by supported version-specific APIs/tooling. When metrics are unavailable, **fail closed**: return HOLD instead of treating `null` as 0/healthy.

### 16.3. Separation of duties

| Role | Required permissions | Scope |
| --- | --- | --- |
| Monitoring/collector | Read-only metrics/API/CLI within limits. | Collect data, archive artifacts, alert. |
| Change controller | Approve gates and state transitions. | Issue GO/HOLD/STOP per policy. |
| Broker operator | Authorized node drain/upgrade permissions. | Operate **one node**, report status. |
| Application owner | Observe confirms, consumer SLAs, and business state. | Accept/reject business impact. |
| Incident lead | Trigger recovery/rollback plans. | Halt rollout and coordinate incident response. |

Never hand out Erlang cookies, cluster admin, or Kubernetes PVC-delete rights to every pipeline just to run read checks.

## 17. Pre-production upgrade test matrix

Test in an **isolated lab/staging cluster**; never break networking or kill real voting members on a production broker to "test fault tolerance". Every test event needs a distinct logical `eventId`, bounded load/timeouts, and clean teardown.

| Case | Objective | Lab trigger | PASS criteria |
| --- | --- | --- | --- |
| **T01 — Supported version pair** | Version gate | Check support matrix/release notes for source→target pair. | Supported rolling path, compatible Erlang/plugins/flags. |
| **T02 — Unsupported version pair** | Hard STOP | Supply a source/target explicitly documented as incompatible to coexist. | Change controller rejects rolling before stopping any node. |
| **T03 — Missing stable feature flag** | Preflight gate | Leave a required stable prerequisite disabled in lab. | HOLD/STOP per runbook; do not upgrade node until fixed per docs. |
| **T04 — Old node lacks new flag support** | Mixed-version safety | Attempt/request enabling new flag while old node remains. | New flags stay off; old nodes never blocked from rejoining. |
| **T05 — Erlang incompatible** | Runtime compatibility | Supply test package/image mismatched with requirements. | Pipeline blocks before installing/starting in production. |
| **T06 — Plugin incompatible** | Startup/dependency | Mock a third-party plugin incompatible with target version. | Canary fails and STOPs; no further rolling. |
| **T07 — Healthy baseline** | Read-only evidence | Run diagnostics/ctl, quorum queue health, synthetic app event. | 0 alarms/partitions, healthy queue members, SLO passes. |
| **T08 — N=3 queue stops one member** | Majority gate | Stop one member in a healthy 3/3 lab cluster. | Queue keeps 2/3 majority; publisher/consumer meet SLO. |
| **T09 — Stopping second node too early** | Hard STOP | While one member stays down/catching up, plan stopping another. | Gate blocks due to lost redundancy/majority risk. |
| **T10 — Quorum N=2** | Understand member counts | Create N=2 lab queue then evaluate stopping one member. | Gate denies HA claim; 2/2 majority tolerates zero member loss. |
| **T11 — Leader failover** | Confirm/consumer continuity | Stop test queue leader while keeping majority. | Clients recover, unknown outcomes logged, data/side effects reconciled. |
| **T12 — Slow replica catch-up** | Timeboxed HOLD | Throttle network/IO of one lab member safely. | HOLD while syncing; GO only after healthy/caught up. |
| **T13 — Disk alarm** | Hard STOP | Safely induce storage pressure with budget, or inject gate state. | STOP further rollout; never purge data to silence alarm. |
| **T14 — Partition** | Hard STOP | Network partition fault injection **in staging only**. | Gate halts; preserve volumes/restore connectivity per playbook. |
| **T15 — Unknown publisher confirm** | Retry/correctness | Drop connection after broker accepts publish yet before client sees confirm. | Retry same event ID; consumer avoids double DB commits. |
| **T16 — Consumer redelivery** | Idempotency | Stop node/consumer while delivery unacked. | Redelivered message processed cleanly; unique constraint blocks duplicate side effects. |
| **T17 — Returned message** | Routing proof | Mandatory publish to exchange with missing binding. | Confirm ACK and returned separated; never marked delivered to queue. |
| **T18 — DLQ growth** | Business stop gate | Inject schema/processing errors in lab. | Record rejects/retries/DLQ; STOP if exceeding budget. |
| **T19 — Client reconnect storm** | N-1 capacity | Restart one node hosting many test clients. | Backoff/jitter applied, connections stabilize, FD/memory stay in budget. |
| **T20 — N-1 capacity** | Performance gate | Drive standard offered load across two remaining nodes. | Confirm p99, consumer throughput, disk/CPU/network stay within SLO. |
| **T21 — Backlog catch-up** | Recovery duration | Simulate 20-min node maintenance then recover. | Backlog shrinks, oldest age meets deadline, μ exceeds λ. |
| **T22 — TLS/permissions** | Security gate | Update relevant images/plugins; test AMQPS/auth. | Cert SAN, CA, vhost/least privilege unchanged. |
| **T23 — Operator rolling behavior** | StatefulSet safety | Test image upgrade on real RabbitMQ Cluster Operator version. | Strictly one pod per turn per runbook; proper preStop/readiness/gates. |
| **T24 — Node fails rejoin** | STOP & recover | Intentionally put bad config/plugin on lab canary. | Surviving nodes stay untouched; diagnose error, safe forward repair. |
| **T25 — Changed CLI/Management API** | Versioned observability | Upgrade Management plugin/CLI in lab. | Metrics/automation keep working; syntax/output fields updated. |
| **T26 — Post-upgrade feature flags** | Finalization gate | Consider new flags only after all nodes run target cleanly. | Feature flags healthy; documented as non-downgradeable checkpoint. |
| **T27 — Blue-green alternative** | Unsupported rolling path | Build two test clusters; migrate events/consumers/publishers. | Message ledger, route/cutover/idempotency, and rollback window verified. |
| **T28 — Business SLO under mixed versions** | End-to-end gate | Synthetic event across publish, queue, consumer DB with 1/3 nodes upgraded. | Valid confirm, zero return, consumer commit, within SLO, zero duplicates. |

### 17.1. Never use `sleep` as evidence

In integration tests, when waiting for node/consumer readiness, **poll explicit conditions** with deadlines and clear failure reports instead of `Thread.sleep(30000)` followed by passing blindly. Pseudocode:

```text
deadline = now + recoveryBudget
while now < deadline:
    clusterState = readClusterStatus()
    queueState = readCriticalQueueStatus()
    metrics = readPublisherAndConsumerSLIs()

    if hardStopCondition(clusterState, queueState, metrics):
        abortRollout("hard STOP")

    if allPostNodeGatesPass(...):
        recordGO()
        break

    wait bounded polling interval

if deadline exceeded:
    HOLD or STOP according to explicit runbook
```

These `read...()` calls are **pseudocode**, not built-in RabbitMQ APIs. Adapt to real queue types, APIs, and tool versions. Bound polling frequency so recovery windows are not overloaded by Management API/CLI polls.

### 17.2. Test reports must record quantitative metrics

```text
Test ID:
Source / target RabbitMQ and Erlang:
Cluster nodes, queue type, actual voting members:
Feature flag state before / after:
N-1 offered load, confirmed/s, confirm p99:
Pending confirms, NACK, returns, unknown:
Consumer commit/s, redelivery, duplicate side effects:
Backlog, oldest age, DLQ new rate:
Replica catch-up time / leader election effect:
Resource alarms/partitions/CPU/disk:
Recovery time and business state:
Decision: PASS / HOLD / STOP
Evidence links in approved incident storage:
```

**Never** place passwords, Erlang cookies, private keys, or sensitive raw payloads into test reports.

## 18. Practice exercises

### Exercise A — Version path decision

Operations runs RabbitMQ `4.1.x` and wants to upgrade to a newer release series. Do the following:

1. Record **exact** source/target versions and inspect `https://www.rabbitmq.com/docs/upgrade` for the target documentation.
2. Mark whether rolling is supported **directly** or requires an intermediate release.
3. Verify Erlang/OTP requirements, plugins, release notes, and stable feature flags.
4. Describe scenarios where you must **avoid** rolling and choose blue-green instead.
5. Write a GO/STOP decision statement backed by the support matrix, never merely "same major version".

**Pass criteria:** never assume a new Docker image that boots alone will join an older mixed-version cluster.

### Exercise B — Majority and node stop order

A cluster has five broker nodes `A,B,C,D,E`, while:

- `payments.q` has voting members `A,B,C`.
- `shipping.q` has voting members `B,D,E`.
- `orders.q` has voting members `A,C,E`.

For each queue, identify majority, online member state, and which node may safely stop **assuming all are currently healthy**. Next, simulate one member catching up/unhealthy. Explain why the set of stoppable nodes changes, and why two nodes must never stop concurrently just because the cluster has over three nodes.

**Variant:** if an inventory suddenly lists `orders.q` with voting member `F` while the cluster only has A–E, investigate the inconsistent data and **HOLD** rather than computing majority from unverified tables.

### Exercise C — N-1 load budget

A three-node cluster handles `9,000 publish/s` at a `40 ms` p99 confirm baseline. Load tests show two remaining nodes sustain only `7,500 publish/s` within SLO. If upgrading while producers continue at `9,000/s`:

1. How fast can the backlog grow under the simple model when consumers fall behind?
2. After 20 minutes, how large is the new backlog?
3. If post-maintenance capacity reaches `11,000/s`, how long does net drain take while producers continue at `9,000/s`?
4. Propose GO/HOLD/STOP and load-shedding measures that lose zero mandatory events.

**Directional answer:** a `1,500/s` deficit builds `1,800,000` events over 1,200 seconds; a `2,000/s` net drain afterwards clears it theoretically in `900 seconds = 15 minutes`, before factoring retries/overhead. Even if drainable, verify disk/retention/freshness SLOs.

### Exercise D — Writing a runbook with hard STOP

Given `mq-3` finished upgrading yet:

- `rabbitmq-diagnostics ping` PASSES.
- `cluster_status` shows three nodes running.
- `payments.q` replica on `mq-3` is still catching up.
- Publisher confirm p99 is rising; oldest pending event age nears SLO.

Write a decision record per Section 9 stating the reason for **HOLD**, criteria to advance to GO, and exact thresholds escalating to **STOP**. Never write "wait 10 minutes then automatically upgrade `mq-2`" without evidence of healthy replicas/queues.

### Exercise E — Testing ambiguous confirm windows

In a RabbitMQ lab cluster with Java/Spring AMQP publishers:

1. Publish a message with `eventId=evt-upgrade-test-101` to a durable/quorum test queue using correlated confirms.
2. In a safely designed test, drop the publisher connection while the confirm stays pending.
3. Mark the outcome `UNKNOWN` instead of "failed to send".
4. Retry with the **same `eventId`**, generating a new `attemptId`.
5. On the consumer, use unique constraint `(consumer, eventId)` and a transaction to prove the side effect applies once despite redelivery/duplicates.
6. Record queue state, confirms, redeliveries, database outcomes, and recovery duration.

**Never** inject faults by killing production brokers or severing networking between real voting members.

### Exercise F — Designing a blue-green alternative

Suppose the support matrix confirms your version pair **cannot rolling-upgrade directly**, yet the system cannot accept long downtime:

- Build a new cluster with contract-compliant queues/exchanges/bindings/policies and credentials.
- Set up supported Shovel/Federation/bridge message sync; clarify at-least-once/duplicates/ordering.
- Define the verified switch order for consumers and publishers.
- Design missing/duplicate reconciliation and cutover checkpoints.
- Write STOP criteria if backlog sync stalls, RPO grows, or consumer DB errors appear.
- Define the old-cluster retention window and safe failback conditions.

Key point: **definitions exports omit queue messages**; DNS cutover does not synchronize data.

## 19. Production checklist: 1-page GO approval

### Versions and dependencies

- [ ] **Exact** source/target RabbitMQ versions recorded; pair has a supported rolling path.
- [ ] Erlang/OTP requirements and OS/image/packaging verified.
- [ ] All relevant release notes, removed/deprecated features, and migration caveats reviewed.
- [ ] Required **pre-upgrade** stable feature flags enabled and consistent.
- [ ] Zero new feature flags enabled during mixed-version window.
- [ ] Third-party plugins, metadata store, queue types, and Management API/metrics compatible.
- [ ] Pinned image/package digests and staging/canary verified on exact version pair.

### Cluster/queues

- [ ] Expected nodes running; zero network partitions, resource alarms, or cluster inconsistencies.
- [ ] Leaders/voting members and replica placement inventoried **per critical queue/stream**.
- [ ] Planned node stop leaves every mandatory queue with majority.
- [ ] Previously upgraded node rejoined and replica/stream catch-up finished.
- [ ] N-1 CPU/disk/network/memory/FD headroom and retry capacity verified.
- [ ] Backlog, retention/TTL, and oldest event age remain within business budget.
- [ ] No unresolved existing storage/replica sync errors.

### Clients/applications

- [ ] Java/Spring AMQP configures reachable LB/Service endpoints or cluster node lists with valid TLS.
- [ ] Reconnect/backoff/jitter and listener recovery tested across single-node restarts.
- [ ] Publisher confirms/returns monitored; unknown outcomes never treated as guaranteed failures.
- [ ] Outbox/retries keep logical event IDs; consumers enforce durable idempotency.
- [ ] Consumer ACK/DB transactions/retry/DLQ work post-redelivery.
- [ ] Synthetic tests emit side-effect-free events and verify business commits.
- [ ] End-to-end SLAs measured separately from broker health.

### Change and stop controls

- [ ] Incident lead, decision owner, maintenance window, change ID, and rollback/forward-recovery criteria assigned.
- [ ] Pre-flight read-only snapshots, tested backup/restore, and agreed RPO/RTO ready.
- [ ] Drain/maintenance/stop/start use exact service/Operator mechanisms on **one node** at a time.
- [ ] Zero ad-hoc node resets, PVC deletions, Erlang cookie/nodename edits, or member forgets.
- [ ] Hard STOP defined for lost quorum, unsupported paths, alarms, client SLO breaches, or corrupted data.
- [ ] Timeboxed HOLD defined for replica catch-up, missing metrics, or settling reconnects.
- [ ] GO decision logged **after every single node**, not just at end of rollout.
- [ ] New feature flags considered only once all target nodes are healthy; irreversibility understood.
- [ ] Old nodes/LB backends retired only after verifying queue membership, client connections, and monitoring.

### Change closure

- [ ] Baseline and post-upgrade performance comparable under equivalent workloads.
- [ ] Quorum/stream replicas and leader distribution meet SLO.
- [ ] Publisher valid confirms/s, timeouts/NACK/returned, p95/p99 back within bounds.
- [ ] Ready/unacked backlog shrinking, zero DLQ spikes, healthy business freshness.
- [ ] Outbox/event ledger reconciled with zero unexpected data loss or duplicate side effects.
- [ ] TLS/users/vhosts/permissions/feature flags/monitoring regression-free.
- [ ] Change record documents all HOLD/STOPs, workarounds, and residual risks.

## 20. Self-check questions

1. How does a RabbitMQ rolling upgrade differ from restarting the entire cluster at once?
2. Why can't you assume "minor version bumps always support rolling", instead of checking the support matrix?
3. Can a single-node RabbitMQ achieve zero-downtime upgrades purely by calling it a "rolling strategy"?
4. Why must Erlang/OTP versions and third-party plugins be verified before upgrading RabbitMQ?
5. In what ways do feature flags assist mixed-version clusters?
6. Why avoid enabling new feature flags while older nodes remain running?
7. Why might a package/image downgrade fail to recover a cluster whose metadata/feature flags changed?
8. What majority does an N=3 quorum queue require; if one voting member is offline, can you stop another?
9. Why does having five RabbitMQ nodes in a cluster not prove a quorum queue has five voting members?
10. A node passes `ping` and shows running in `cluster_status`, yet stream replicas are still catching up: GO or HOLD?
11. What does `rabbitmq-upgrade await_online_quorum_plus_one` help with; does it replace business health checks?
12. During a rolling upgrade, are stopping a node and `rabbitmqctl forget_cluster_node` equivalent?
13. Does load balancer draining automatically close long-lived AMQP connections?
14. When N-1 capacity is below offered load, by what formula does the backlog grow?
15. Why can publisher confirm p99 look artificially good while several publishes hang pending indefinitely?
16. If a publisher loses its connection while confirms are pending, is the publish definitely failed or unknown?
17. Why do consumers require durable idempotency across broker/node upgrades?
18. Does confirm ACK prove the message routed to a queue or committed at the consumer?
19. Why can a post-upgrade DLQ spike trigger a STOP condition rather than just a routine warning?
20. How do GO/HOLD/STOP differ, and who must own the decision?
21. During majority loss, why must you never run `force_reset` arbitrarily?
22. What belongs in the decision record after each node?
23. Can you trust `kubectl get pods` showing all Running to authorize upgrading the next node?
24. Even when RabbitMQ Cluster Operator configures `preStop` hooks, what must still be verified at the business layer?
25. Do definitions backups contain message data? What must accompany them for data recovery?
26. When should blue-green be preferred over rolling in-place?
27. Why is grow-then-shrink not the default choice for cluster-wide upgrades?
28. What risks arise when enabling new feature flags after the full cluster upgrades?
29. A change upgraded packages on all nodes, yet backlog is growing and oldest age breaches SLO: may you close the change?
30. Which pieces of evidence verify **data safety and business continuity** beyond a successful package upgrade?

## 21. Official references and applicability conditions

RabbitMQ upgrades and compatibility are **version-dependent**. Before every deployment, consult official documentation for **your exact target release** rather than copying commands or policies blindly from lessons:

- **Upgrading RabbitMQ — strategies and version upgradability:** https://www.rabbitmq.com/docs/upgrade
- **Rolling (in-place) Upgrade — preflight/stop-start/rejoin:** https://www.rabbitmq.com/docs/rolling-upgrade
- **Feature Flags — prerequisites and irreversibility:** https://www.rabbitmq.com/docs/feature-flags
- **Erlang Version Requirements:** https://www.rabbitmq.com/docs/which-erlang
- **Quorum Queues — leaders/members/majority:** https://www.rabbitmq.com/docs/quorum-queues
- **Monitoring:** https://www.rabbitmq.com/docs/monitoring
- **RabbitMQ Cluster Operator:** https://www.rabbitmq.com/kubernetes/operator/operator-overview

These URLs are where to **verify current specifications**; if the site redirects or shows a version selector, pick your exact release. CLI examples or diagrams in this lesson are not universal SOPs across all RabbitMQ/Operator releases.

**Completion criteria:** the learner demonstrates **a rolling-supported version pair**, verifies Erlang/plugins/feature flags pre-upgrade, inventories quorum queue/stream replicas per queue, measures N-1 capacity, and executes turn-by-turn drain → stop → upgrade → start → rejoin → catch-up → application verification. The learner makes **GO / HOLD / STOP** calls backed by metrics with forward-recovery/blue-green fallbacks when unsafe; handles unknown publisher confirms and consumer redeliveries via outbox/idempotency; and closes changes only once **publishers, consumers, queues, and business outcomes** meet SLO—never merely when "all pods are Running".
