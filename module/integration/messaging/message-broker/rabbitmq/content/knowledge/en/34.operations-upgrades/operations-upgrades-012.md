# Recovery Plans When Upgrades Fail and Downgrade Limitations

> **Chapter:** Operations and Upgrades  
> **Scope:** RabbitMQ AMQP 0-9-1, classic/quorum queue and stream clusters, Java/Spring AMQP, Linux/systemd servers, and Kubernetes Cluster Operator. Content references how RabbitMQ **4.4** publishes upgrade paths at the time of writing; always consult the **exact documentation for the running release** before every change.  
> **Safety principle:** Commands affecting brokers, Pods, volumes, and traffic in this guide are **runbook templates for lab/approved environments**, not instructions to execute immediately in production. Never delete PVCs, reset nodes, downgrade binaries, or restore snapshots without first establishing the state of your data.

## 1. Scenario: one node fails to upgrade — can you reinstall the old version?

Suppose a three-node RabbitMQ cluster (`rabbit@rmq-a`, `rabbit@rmq-b`, and `rabbit@rmq-c`) runs release series `4.2.x`. An order-processing application sends persistent messages to a three-replica quorum queue with publisher confirms and consumer acknowledgements enabled. An upgrade plan to `4.4.x` was approved according to the version upgradability matrix.

After draining `rmq-b`, stopping the service, and installing the new binary, the node **fails to start** because an incompatible plugin configuration remains. Nodes A and C still serve most queues. An operator considers uninstalling package 4.4, reinstalling 4.2, and reusing the **same data directory already opened by the 4.4 binary**.

This is an extremely dangerous situation: **RabbitMQ does not officially support in-place downgrades**. Even rolling back a single patch version is unsupported; on-disk data formats, metadata, quorum logs, or feature flags may no longer match. If a node or cluster enabled a feature flag unknown to the older release, the downgraded node will fail to rejoin.

The **proper decision order** is not "reinstall the older binary and hope it boots," but rather:

1. **STOP THE LINE:** Pause upgrades on remaining nodes, preserving quorum and current cluster state.
2. **PRESERVE EVIDENCE:** Collect logs, versions, feature flags, topology, and queue status; never reset or delete data.
3. **CLASSIFY:** Is this a config/plugin/TLS/Erlang error, quorum loss, data corruption, unsupported upgrade path, or business SLO degradation?
4. **CHOOSE RECOVERY PATH:** Fix the root cause and continue on the target version; or execute a blue-green switch or pre-upgrade restore when appropriate.
5. **VALIDATE DATA AND BUSINESS:** Reconcile event IDs, publisher confirms, consumer ACKs, backlog, DLQ, and RPO/RTO.
6. **RESUME ONLY AFTER GATES:** Proceed with the remaining nodes only after cluster and application health are verified.

### Learning objectives

After this lesson, you will be able to:

- Explain why **traffic rollback** differs from **binary/data-directory downgrade**.
- Interpret version upgradability matrices, Erlang compatibility, release notes, and feature flags.
- Build a backup/restore plan separating **definitions** from **messages**.
- Write runbooks for a non-starting node, mixed-version cluster degradation, and quorum loss.
- Evaluate when to **fix-forward**, when to switch to **blue-green**, and when to execute a controlled restore.
- Design Spring AMQP applications with publisher confirms, bounded retries, transactional outboxes, and idempotent consumers so an upgrade fault does not cause business data corruption.
- Define GO/NO-GO/ABORT gates, observability panels, and repeatable recovery tests.

## 2. "Rollback", "restore", and "downgrade" are NOT synonyms

| Term | Practical meaning | Requires running an older binary on newer data? |
| --- | --- | --- |
| **Pause rollout** | Halt upgrades on remaining untouched nodes without altering data | No |
| **Fix-forward** | Fix config/plugins/Erlang/TLS so the upgraded node starts on the **target release** | No |
| **Revive maintenance** | Cancel `drain` while a node is still running prior to restart | No |
| **Application rollback** | Revert Java/consumer code to an earlier release when event schemas remain compatible | No |
| **Traffic rollback (blue-green)** | Shift producers/consumers back to an **independent healthy blue cluster** | No, provided blue stayed untouched |
| **Restore from pre-upgrade backup** | Rebuild from a valid **pre-upgrade** snapshot using matching release and node identity | Does not read newer data with an older binary; carries RPO/cutover risks |
| **In-place downgrade** | Install an older RabbitMQ version over a data directory/cluster touched by a newer version | **Yes — unsupported by RabbitMQ** |
| **Cluster re-creation** | Stand up a fresh cluster, import definitions, recover data via verified mechanisms | No, though stored messages do not transfer automatically |
| **Reset/force rejoin** | Wipe/rebuild node metadata to rejoin | Can destroy data/membership; **not** a safe rollback |

**Principle:** To preserve a way back to an older version, maintain an **independent, consistent older environment** for traffic cutover or restore an untouched older snapshot via a supported workflow. Never treat an upgraded data directory as a multi-version sandbox.

## 3. Why doesn't RabbitMQ support downgrades?

RabbitMQ explicitly states that **downgrades are untested and unsupported**. Certain patch pairs might start by coincidence, yet even adjacent patch releases **can refuse to downgrade to the immediate predecessor**. Therefore, never write a runbook saying "on failure, simply run `apt install rabbitmq-server=OLD`" as a standard rollback.

### 3.1. Changes that prevent an older binary from reading newer state

- **Feature flags:** Can trigger irreversible metadata/schema migrations; once enabled, flags **cannot be disabled**.
- **Metadata/schema format:** Internal stores, queue metadata, versioned records, and plugin structures may evolve.
- **Quorum/stream durable state:** Raft logs, stream segments, indexing/retention, and on-disk encodings change across releases.
- **Queue semantics:** Optional arguments, delivery limits, and dead-letter handling may change.
- **Plugin/runtime ABI:** Third-party plugins compiled for older releases may break; Erlang/OTP and TLS dependencies also shift.
- **Mixed-version cluster compatibility:** An older node cannot support feature flags already enabled across a newer cluster.

Not **every** upgrade changes every format, yet operators have zero guarantee that an older binary can safely read newer state.

### 3.2. Two rules to state explicitly in every change ticket

> **"Supported rollback" does NOT mean "supported binary downgrade."**

> **Pre-upgrade snapshots must be restored with matching releases and node identities, never stamped blindly onto a member still participating in a newer cluster.**

Routing traffic back to a blue cluster works because blue kept independent state; that is fundamentally different from asking 4.2 to read a volume already touched by 4.4.

## 4. Version upgradability: check the **exact path**, never guess from version numbers

Not every pair of release series permits direct rolling upgrades. RabbitMQ **4.4** documentation defines supported edges such as:

| From release series | Target | Interpretation |
| --- | --- | --- |
| `4.3.x` | `4.4.x` | Documented rolling path exists; still inspect release notes |
| `4.2.x` | `4.4.x` | **Direct** path exists per current matrix; stopping at 4.3 not required |
| `4.2.x` | `4.3.x` | Direct path exists |
| `4.1.x` | `4.4.x` | **Not** direct; upgrade to `4.2.x` first |
| `4.0.x` | `4.4.x` | **Not** direct; upgrade to `4.2.x` first |
| `3.13.x` | `4.4.x` | **Not** direct; upgrade to `4.2.x` first |
| `3.13.x` with experimental Khepri | `4.x` | Standard in-place path unsupported; consider **blue-green** |
| Patches within same series (e.g., `4.2.0 → 4.2.5`) | Same series | Intermediate patches can be skipped; still inspect release notes |

This table **reflects RabbitMQ 4.4 documentation at a point in time**, not a blanket rule that every minor step is required or any two releases interoperate. Before every release upgrade, inspect the **Version Upgradability table for that exact target release**, because compatibility entries get updated over time.

### 4.1. Preflight version, Erlang, and plugins

```bash
# READ ONLY — run with RabbitMQ CLI credentials against a LAB cluster.
rabbitmqctl -n rabbit@rmq-a version
rabbitmqctl -n rabbit@rmq-a cluster_status
rabbitmq-diagnostics -n rabbit@rmq-a status
rabbitmq-plugins -n rabbit@rmq-a list -e
rabbitmqctl -n rabbit@rmq-a list_feature_flags
```

`rabbitmqctl version` and `rabbitmq-diagnostics status` report the RabbitMQ and Erlang runtimes; inspect **every node** in a cluster to catch pre-existing version drift. Plugin listings confirm what is enabled, not target compatibility: review release notes, plugin vendors, and test on a clone/staging cluster.

Build a pre-change verification table:

| Item | Source of truth | Gate |
| --- | --- | --- |
| RabbitMQ source/target release | CLI, package/image digest, version matrix | Supported path |
| Erlang/OTP source/target | Node status, compatibility guide | Supported OTP pair for target |
| Enabled stable feature flags | `list_feature_flags` | Prerequisites satisfied for target |
| Bundled/third-party plugins | `rabbitmq-plugins list`, release notes | Compatible or replacement plan ready |
| Queue types, streams, quorum membership | Management API/CLI | Zero unavailable queues; healthy leaders |
| App client versions | Project Maven/Gradle BOM, runtime logs | No reliance on removed protocol behaviors |
| Disk/schema backups | Snapshot manifest + restore drill | Verified recovery checkpoint exists |
| N-1 traffic capacity | PerfTest/app load tests and SLOs | Publish/ACK/latency meets maintenance budget |

**Never upgrade Erlang and RabbitMQ by guesswork.** Always pair supported Erlang/OTP and RabbitMQ versions from the official matrix rather than picking whatever latest or oldest package a repository happens to install.

## 5. Feature flags: the cluster's point of no return

Feature flags allow mixed-version nodes along a **supported upgrade path** to coexist temporarily. They are not arbitrary application toggles.

### 5.1. Invariant rules

1. A feature flag can only be enabled when **every relevant cluster node supports** it.
2. An older node cannot join or rejoin a cluster if it does not recognize an already-enabled flag.
3. Once enabled, a feature flag **cannot be disabled**.
4. Flags can become `required` in later releases, blocking upgrades if prior stable flags remained off.
5. Feature flags are not rollback tools; enabling one can trigger metadata/schema migrations.

```text
Mixed-version cluster:
  Node A = 4.4.x
  Node B = 4.2.x
  Node C = 4.2.x

Do NOT enable new flags supported only by 4.4.x
while B/C still need to communicate or rejoin.

Once new flags are enabled after all nodes reach 4.4.x:
  4.2.x binaries may fail to read state or join that cluster.
  => No "going back to 4.2" by reinstalling the old package.
```

### 5.2. Read-only vs. mutating commands

```bash
# Read-only: inspect flags and status on a lab node.
rabbitmqctl -n rabbit@rmq-a list_feature_flags
rabbitmqctl -n rabbit@rmq-a list_feature_flags name state

# CLUSTER-MUTATING COMMAND: DO NOT RUN
# while mixed versions remain or before explicit sign-off.
# rabbitmqctl -n rabbit@rmq-a enable_feature_flag all
```

For RabbitMQ 4.4, best practice is to **verify required stable flags are enabled before starting the upgrade** and **enable newly introduced stable flags only after the entire cluster finishes upgrading**. The two steps are distinct and complementary: existing prerequisites first, new flags only once every node supports them and rollback via mixed-version fallback is no longer needed.

### 5.3. Why flag status matters for recovery

If only the first node upgraded and new flags have **not** been enabled yet, **do not assume** an in-place downgrade of that node is safe. Skipping flag activation removes only **one** obstacle; disk formats, dependencies, and plugins may still be incompatible.

Conversely, once new stable flags are enabled across the cluster, an older binary will likely **refuse to join**, even with an older package on hand. Therefore, treat post-upgrade flag activation as a separate gated step after stability soak testing.

## 6. RPO/RTO and recovery boundaries: define before an incident hits

"Recover fast" is vague; spell out **how far back you recover** and **how much data divergence is acceptable**.

| Metric | Illustrative target | How to measure |
| --- | --- | --- |
| `RPO` | Zero loss of **confirmed business events** | Stable event IDs, outbox, confirms, consumer receipts |
| `RTO` | Restore publish/consume pipeline within 15 minutes | Incident detection to business service meeting SLO |
| Publish confirm p99 | Under 300 ms during healthy operation | Producer-side timers |
| End-to-end processing p99 | Under 5 seconds | Event creation to DB commit |
| Backlog recovery | Clear backlog within 10 minutes post-incident | Ready/Unacked and publish/ACK rates |
| Degraded capacity | 80% peak critical workload with one node down | N-1 test under representative load |
| Duplicate handling | At-least-once with `eventId` dedup | Unique inbox/outbox counts and audits |
| Maximum outage | E.g., 20 minutes for non-critical flows | Business owner sign-off |

**All numbers above are examples, not RabbitMQ guarantees.** Set SLAs per business tier (payments vs. notifications vs. telemetry) and verify under realistic load.

### 6.1. Which events count as "safe"?

Distinguish every milestone:

- **Created in DB/outbox:** persisted in business storage, replayable if RabbitMQ fails.
- **`basic.publish` called:** producer sent bytes; does not prove broker acceptance.
- **Publisher confirm ACK:** broker accepted responsibility per queue type/durability; pair with `mandatory` returns for unroutable messages.
- **Consumer delivery:** broker sent bytes, DB commit still unverified.
- **Consumer ACK:** broker marked delivery acknowledged; premature ACK still risks losing business state.
- **Business commit + inbox:** business side effect committed idempotently.

Reconcile recovery across these tiers rather than assuming "`queue depth = 0` means zero lost events."

## 7. Pre-upgrade backups: definitions differ from messages

Per RabbitMQ documentation, a node data directory encompasses **definitions** (users, vhosts, queues, exchanges, bindings, policies, runtime parameters) and **message stores** (classic, quorum, and stream data), each with separate lifecycles and restore semantics.

| Artifact | Contains | Omits | Use case |
| --- | --- | --- | --- |
| **Definitions export JSON** | Topology, users, vhosts, permissions, policies per export format | **Messages**, quorum logs, stream data | Standing up new clusters, config audits, blue-green prep |
| **Node data-directory backup** | Local definitions and node-local message stores depending on scope | Distributed data residing exclusively on peer members | Recovering a node with identical identity via tested procedures |
| **Coordinated cluster-level backup/snapshot** | Nodes/volumes captured consistently via coordinated stop/backup | Automatic exactly-once recovery without event reconciliation | Restoring full pre-upgrade environment |
| **Application transactional outbox** | Business events pending or sent per application state | Broker topology and queue logs | Safe post-incident replay and reconciliation |
| **External DR/standby cluster** | Replicated data/metadata per DR design | Guaranteed RPO=0 under async lag or misconfiguration | Traffic failover when primary cluster fails |

### 7.1. Exporting definitions is only step one

```bash
# Operationally read-only, yet writes a backup file on the host;
# ILLUSTRATIVE example for an approved runbook.
rabbitmqctl -n rabbit@rmq-a export_definitions \
  /secure/backup/definitions-pre-upgrade.json

# Verify the file is stored with proper permissions, encryption, checksums,
# RBAC, and retention per backup policy.
```

**Caution:** Definitions exports can include user password hashes, policy URIs, and sensitive runtime parameters. Never commit raw JSON to public Git repos or chat. Review conflicts, plugin requirements, and secrets before importing into a green cluster.

**Exporting definitions does not back up messages.** After importing into a fresh cluster, queues and exchanges exist yet queues start **empty**.

### 7.2. Node data directories must be consistent and keep exact node identity

RabbitMQ 3.8+ binds stored data to node identities. On disk restore, RabbitMQ requires the **exact same node name** present during backup; quorum queues and streams do not support renaming nodes on restore.

Illustrative verification (not executable instructions):

```text
Source snapshot:
  RabbitMQ version = 4.2.x
  Erlang node name  = rabbit@rmq-b
  Data directory    = /var/lib/rabbitmq/mnesia/...
  Backup timestamp  = T0 pre-upgrade

Valid restore assessment:
  Target uses release/OTP compatible with snapshot T0.
  Node identity remains rabbit@rmq-b.
  Erlang cookie, DNS, peers, and cluster metadata align with plan.
  Snapshot verified consistent with complete message data.
  Never inject an old copy casually into a cluster handling newer live traffic.
```

**Never copy message store directories from a running node and call it consistent.** RabbitMQ warns that snapshots taken while running may be inconsistent; backing up messages requires **stopping the node**, and replicated clusters require coordinated cluster stops per tested procedures to prevent skew and duplicates across replicas.

**Never mix** a T0 volume snapshot of node B with nodes A and C that continued writing T1 data after upgrade as a "safe cluster rollback." Raft logs, metadata, and confirm histories diverge; restore at the **cluster level** via rehearsed procedures.

## 8. Pre-upgrade restore vs. forbidden in-place "downgrade"

Illustration:

```text
Pre-upgrade (T0):
  Blue cluster A/B/C all run RabbitMQ 4.2.x
  Valid snapshot of nodes and definitions captured at T0

During upgrade (T1):
  Node B booted 4.4.x and may have written new metadata/logs
  A/C still run 4.2.x
  Traffic continues arriving at the cluster

WRONG:
  Reinstall 4.2 binary over B's T1 data directory and start it.

CONDITIONALLY RIGHT:
  1. Prefer fix-forward on B at 4.4.x while keeping A/C serving.
  2. If reverting to T0 is unavoidable:
     use an isolated approved recovery environment,
     restore full T0 snapshot with matching node names,
     account for RPO/replay across T0-T1,
     reconcile data, and cut over traffic only afterward.
  3. Or use a pre-built independent blue-green setup to shift traffic
     back to Blue under fencing/outbox/cutover controls.
```

The "restore T0" path **loses broker messages received after T0** unless replayed from an outbox or journal; never claim RPO=0 solely because a snapshot exists. Reconcile business records via event IDs, confirmed publishes, DB commits, and dedup rules.

**Decision reality check:** Without a tested backup or pre-built blue cluster, **fix-forward** on the target version is often your only safe option rather than risking an unsupported binary downgrade.

## 9. General runbook: "stop the line" before making further changes

Treat a failed upgrade as an **incident**, never blindly continuing a rollout script regardless of node health.

### 9.1. Decision flow

```mermaid
flowchart TD
    A["Rolling upgrade fails"] --> STOP["STOP: do not upgrade next node"]
    STOP --> E["Collect evidence; preserve logs/volumes/versions"]
    E --> Q{"Are quorum and business traffic still safe?"}
    Q -->|"No"| P0["P0: protect data, keep live nodes up, restore quorum first"]
    Q -->|"Yes"| P1["Keep mixed-version window brief; check N-1 capacity"]
    P0 --> CAUSE["Classify root cause"]
    P1 --> CAUSE
    CAUSE --> F{"Can we fix-forward on target release?"}
    F -->|"Yes"| FF["Fix config/plugin/OTP/TLS; restart target node"]
    F -->|"No"| DR{"Blue-green or verified pre-upgrade restore available?"}
    DR -->|"Blue-green"| BG["Fence writers & shift traffic to Blue"]
    DR -->|"Backup"| REST["Isolate, restore T0 state, replay & reconcile"]
    DR -->|"No"| ESC["Escalate to vendor/SRE; avoid downgrade or reset"]
    FF --> VERIFY["Verify quorum, confirms, ACKs, event IDs, RPO/RTO, SLO"]
    BG --> VERIFY
    REST --> VERIFY
    VERIFY --> G{"All recovery gates pass?"}
    G -->|"No"| STOP
    G -->|"Yes"| CLOSE["Decide to resume rollout or close incident"]
```

**Stopping the line** means:

1. **Do not upgrade the next node**; halt parallel restarts or rollouts.
2. Do not enable new feature flags or run additional schema changes.
3. Do not delete Pods, PVCs, data directories, queues, or cluster members just to "start clean."
4. Never install an older binary onto newly touched state.
5. Keep healthy nodes serving within capacity budgets, or apply controlled backpressure.
6. Touch load balancers, routing, or publisher retries only with owner approval and live telemetry.
7. Record exact package/image digests and timestamps of every version change per node.

### 9.2. Read-only runbook commands

```bash
# Run from an authorized CLI host against a LAB cluster.
rabbitmqctl -n rabbit@rmq-a cluster_status
rabbitmq-diagnostics -n rabbit@rmq-a status
rabbitmq-diagnostics -n rabbit@rmq-a check_running
rabbitmq-diagnostics -n rabbit@rmq-a check_local_alarms
rabbitmqctl -n rabbit@rmq-a list_feature_flags
rabbitmq-plugins -n rabbit@rmq-a list -e

# On target node B, if Erlang/RabbitMQ still responds:
rabbitmq-diagnostics -n rabbit@rmq-b status
rabbitmqctl -n rabbit@rmq-b cluster_status

# On a Linux systemd host:
sudo systemctl status rabbitmq-server
sudo journalctl -u rabbitmq-server --since "30 minutes ago"
```

**Note:** CLI tools fail when the Erlang VM or RabbitMQ app has not booted—that failure is itself **diagnostic evidence**, never permission to run `reset`. If B is down, inspect systemd/container logs, disk space, permissions, configs, OTP version, and environment variables first.

### 9.3. Minimum evidence to collect

| Evidence | Why |
| --- | --- |
| Source & target RabbitMQ/Erlang versions, plugin builds | Catches unsupported upgrade paths |
| `list_feature_flags` from running nodes | Reveals whether point-of-no-return flags were enabled |
| Cluster membership, partitions, per-queue quorum status | Prevents a single-node fault from cascading cluster-wide |
| Pending quorum/stream replica sync | Prevents stopping another node mid-sync |
| Memory/disk alarms and I/O latency | Distinguishes resource exhaustion from startup bugs |
| Node logs 10–30 minutes around failure | Pinpoints first startup/migration exception |
| Config, certificate, secret **metadata** | Detects unintended config/TLS/cookie drift |
| PVC/PV/disk identities and snapshot timestamps | Confirms data directory mounts match expected nodes |
| Client connection errors, confirm timeouts, redeliveries | Quantifies application impact |
| Outbox/inbox counts and event IDs | Enables RPO and duplicate reconciliation |
| Change diffs and exact action timeline | Establishes what actually ran |

Never paste passwords, Erlang cookies, OAuth tokens, private keys, or sensitive payloads into incident chat/logs; record fingerprints, hashes, or safe metadata instead.

## 10. Branch A: new node fails to start after upgrade

Suppose node B switched to 4.4.x while A and C remain healthy. **Prefer fix-forward** whenever the issue can be fixed without mutating durable state again.

### 10.1. Startup failure classification

| Symptom / log | Likely cause | Verify before changing |
| --- | --- | --- |
| `OTP version incompatible / unsupported` | Erlang outside target RabbitMQ support matrix | Compatibility guide and active OTP version |
| `Plugin failed to load / undefined function` | Third-party plugin ABI mismatch or removed plugin | Vendor release matrix, plugin list, dependencies |
| `Invalid rabbitmq.conf / unknown variable` | Deprecated/changed configuration key or syntax error | Config diff against release notes |
| `TLS cert expired / CA unknown` | Expired cert or SAN/CA mismatch | Certificate metadata, keystore paths, permissions |
| `Erlang cookie mismatch / node cannot join` | Cookie or nodename mismatch | Secret hashes/refs, DNS, longnames |
| `Data directory not writable` | Ownership/permissions/PVC mount/SELinux | Filesystem permissions and PV mount; never `chown` blindly |
| `Disk full / IO errors` | Out of disk or storage backend failure | `df`, IOPS, kernel logs, storage metrics |
| `Feature flag unsupported / required` | Flags enabled while old nodes present or missing prereqs | `list_feature_flags` and version matrix |
| `Cluster metadata / queue error` | Quorum mismatch, partition, stale snapshot | Per-queue quorum, node logs; escalate |
| `Memory allocation failure / OOMKilled` | Container/host RAM limit or watermark | cgroup limits, node memory, restart history |

**Never assume every startup failure means "the upgrade corrupted data."** Most stem from configuration changes, Erlang versions, plugins, certificates, permissions, or Kubernetes Secrets.

### 10.2. Safe fix-forward workflow

1. Keep A and C serving and check quorum across critical queues.
2. Confirm B is **not currently required** for majority before modifying it.
3. Read logs from the top and locate the **first root error** rather than secondary cascading exceptions.
4. Compare target RabbitMQ/OTP/third-party plugins/config against release notes and staging.
5. Change **one verified configuration item** while keeping data directory and node identity intact.
6. Restart B on the **same target release** via your service manager or Operator.
7. Verify B rejoins the cluster, queue replicas sync, and leaders/traffic stabilize.
8. Observe through a soak window; never touch C until B is completely healthy.
9. If failures persist, stop looping restarts and escalate to DR/blue-green.

**Never treat `rabbitmqctl reset` / `forget_cluster_node` / PVC deletion as generic join fixes.** Those destroy local durable state or alter cluster membership and belong exclusively to an approved member-recovery runbook.

### 10.3. Wrong vs. right response

```text
WRONG:
  B fails to start on 4.4
  -> apt remove rabbitmq-server
  -> apt install version 4.2
  -> boot against /var/lib/rabbitmq/mnesia already opened by 4.4

RIGHT:
  B fails to start on 4.4
  -> keep A/C up, halt rollout
  -> find log: "plugin X compiled for version 4.2"
  -> install 4.4-compatible plugin build (or disable plugin only
     if non-essential and formally approved)
  -> start B on 4.4
  -> verify quorum, message flow, and SLOs
```

Never disable authentication, TLS, or essential features just to force RabbitMQ to boot without checking application dependencies.

## 11. Branch B: mixed-version cluster runs yet SLOs degrade

Some nodes run the target version while others remain on the source version. **Mixed-version clusters are strictly temporary transitions along supported upgrade paths**, never a steady-state architecture.

### 11.1. Common causes of degradation

- CPU/disk/memory differences between old and new releases.
- Queue leaders concentrated on the remaining two nodes after draining one node.
- Clients reconnecting onto fewer nodes, triggering memory or disk alarms.
- Plugin or HTTP API field changes breaking monitoring/automation scripts.
- Slower quorum elections or replica catch-up inflating publish confirm p99.
- Consumer redelivery spikes following connection resets.
- Third-party plugin compatibility gaps across mixed versions.
- Traffic surges colliding with maintenance and exceeding N-1 capacity.

### 11.2. SLO GO/NO-GO table

| Signal | Safe to proceed | Must halt rollout |
| --- | --- | --- |
| Quorum/stream majority | Sufficient online members, healthy status | Queue unavailable or partition |
| Publisher confirms/s | Meets critical load without runaway outbox backlog | Sustained confirm timeouts/pending queues |
| Consumer ACK / business rate | Tracking SLO normally | Business success drops or duplicates rise |
| Queue Ready / Unacked | Flat or draining per plan | Backlog grows beyond budget |
| Redelivery / DLQ | Brief explainable spike, no hot loop | Continuous redeliveries or rising DLQ |
| Memory / disk alarms | Zero active alarms | Publisher blocks or resource exhaustion |
| CPU / network / disk | Adequate headroom | Remaining nodes saturated (insufficient N-1) |
| App p95/p99 & error rate | Within business thresholds | Timeouts/errors exceed approved budget |

**If SLOs degrade while quorum remains healthy**, DR may not be necessary: tune load balancers, client connection spread, leader rebalancing, resource limits, or plugins on the new release—yet still **do not upgrade the next node** until GO gates pass.

### 11.3. How to fall back to un-upgraded nodes?

Halting a rolling upgrade to leave untouched nodes on the old version is a valid process pause—it **does not** permit reinstalling the old binary onto already-upgraded nodes.

Fix-forward the upgraded node whenever possible. If the entire cluster must return to the old release, use a **blue-green cluster** or a **full consistent pre-upgrade restore** rather than reverse-rolling live data directories.

**Never enable new feature flags** to troubleshoot a mixed-version glitch while older nodes exist; doing so can lock old nodes out of the cluster.

## 12. Branch C: quorum loss, partitions, or unavailable queues

Priority here is **protecting data and restoring majority**, not rolling back versions.

### 12.1. Read quorum accurately

A three-member quorum queue needs **2/3** online. If member A is down and member B stops for upgrade, leaving only C, the queue loses majority—even while `cluster_status` still shows C online.

```bash
# Read-only: run from a live node in a LAB cluster.
rabbitmqctl -n rabbit@rmq-c cluster_status
rabbitmq-diagnostics -n rabbit@rmq-c check_local_alarms
rabbitmq-queues -n rabbit@rmq-c quorum_status -p orders orders.work

# Before pausing a node for maintenance:
rabbitmq-diagnostics -n rabbit@rmq-c \
  check_if_node_is_quorum_critical
```

Adjust vhost/queue names to match your environment. For streams, inspect `rabbitmq-streams stream_status` and stream-specific checks.

### 12.2. Recovery sequence on majority loss

1. **Halt rollouts and evictions**; do not stop additional nodes.
2. Identify the exact missing members/leaders and underlying disk/VM/network failures.
3. Recover the **original node carrying durable data and exact identity** using supported steps without resetting.
4. Verify RabbitMQ/OTP/feature-flag compatibility so the returning node can rejoin.
5. Wait for quorum/stream replica sync, checking `Ready/Unacked` and confirms/ACKs.
6. Consider member replacement/reconfiguration only under an explicit RabbitMQ runbook when an old member is irrecoverable, with RPO assessed and approved.
7. If RTO expires without quorum recovery, trigger your DR/blue-green plan within RPO constraints.

**Never force-bootstrap quorum or delete replica members impulsively** during majority loss—those can cause severe data loss or inconsistency.

### 12.3. `quorum-critical` alone is not enough

`check_if_node_is_quorum_critical` warns whether stopping a node breaks consensus majority; it does **not** verify disk headroom, classic queue availability, leader balance, client reconnect behavior, bandwidth, or business success.

## 13. Branch D: broker healthy yet application fails post-upgrade

Sometimes brokers and queues look completely healthy while users report lost orders or high latency.

### 13.1. Common client/integration bugs

| Symptom | Hypothesis | Investigation |
| --- | --- | --- |
| App `ACCESS_REFUSED` | Vhost/user/permissions or auth mechanism changed | User grants, TLS config, app Secrets |
| `PRECONDITION_FAILED` on declare | Mismatched args/type; app redeclares legacy topology | Spring `RabbitAdmin`, broker definitions |
| Consumers stop recovering | Container config/restart or single-node endpoint list | App logs, address list, connection factory |
| Confirms succeed yet queue stays empty | Changed routing/bindings; ignored mandatory returns | Exchanges, bindings, returned messages |
| Duplicate deliveries on reconnect | Ambiguous confirm retries or unacked requeues | Stable event IDs, inbox/outbox |
| Low ACK, high Unacked | Slow DB/API, oversized prefetch, blocked thread pool | JDBC/Hikari pool, processing p99 |
| DLQ spikes post-upgrade | Changed retry/delivery-limit/DLX semantics | Effective policy, broker release, `x-death` |
| Classic queue down on node stop | No classic mirroring in 4.x | Queue type, owner node, migration plan |
| Blank monitoring panels | Changed metric names/labels or API fields | Exporter, Management API, dashboard queries |

**Never roll back RabbitMQ binaries because of an application misconfiguration.** Updating client BOM/Spring listener config, policies, or bindings fixes the issue cleanly without risking broker state.

### 13.2. Application rollbacks have constraints too

Older application code may not understand **newer event schemas** or executed DB migrations. Validate before rolling back an app:

- Message payload schema compatibility.
- Consumer idempotency and transaction/inbox compatibility.
- Publisher confirm and consumer ACK behavior.
- API contracts, secrets, and TLS trust.
- Exchange, queue type, mandatory routing, and requeue/DLQ rules.

Never assume "roll back the app" preserves zero loss if producer/event schemas changed incompatibly.

## 14. Branch E: Blue-green handles traffic rollback, not binary downgrade

**Blue-green** runs two **separate** clusters:

- **Blue:** existing cluster running the old release undisturbed.
- **Green:** fresh cluster running the target release with verified topology and tests.
- Applications connect to one active cluster per migration/failover phase.

RabbitMQ recommends blue-green for complex/unsupported upgrades or strict safety SLAs in exchange for **temporary duplicate infrastructure**.

### 14.1. Why is version rollback cleaner in blue-green?

```mermaid
flowchart LR
    SRC["Business DB / Outbox"] --> ROUTER["Publisher routing / traffic switch"]
    ROUTER -->|"Blue path, OLD version"| BLUE[("Blue RabbitMQ cluster")]
    ROUTER -->|"Green path, NEW version"| GREEN[("Green RabbitMQ cluster")]
    BLUE --> BC["Blue consumers"]
    GREEN --> GC["Green consumers"]
    BC --> DB["Idempotent business DB"]
    GC --> DB
    CTRL["Change controller"] -. "fence one active writer path" .-> ROUTER
```

If Green fails, applications switch back to **Blue running its original binary and original data format**—never asking an old binary to parse Green's durable state.

**However, traffic rollback does not roll back committed events:** events already published/consumed on Green do not exist on Blue. Simply flipping DNS back drops those events unless handled via fencing, message draining/transfer, outbox replay, and idempotency.

### 14.2. Blue → Green migration plan before incidents happen

1. Deploy Green independently with separate node identities, volumes, networking, and credentials.
2. Declare/import compatible topology and verify exchanges, bindings, queues, vhosts, users, DLX, and policies.
3. Validate publisher confirms, consumer ACKs, backlog handling, DLQs, quorum health, and SLOs on Green.
4. Pick a **backlog transfer strategy from Blue**: queue federation, Shovel, controlled drain/replay, or a brief application pause.
5. Sequence **consumers** and **publishers** explicitly (RabbitMQ's blue-green guide covers moving consumers → draining → switching publishers).
6. Reconcile `eventId` sets and DB commits across both clusters.
7. Finalize cutover only once Green sustains capacity, lineage, and steady confirms.
8. **Never decommission Blue early** while the rollback window remains open.

**Never run Shovel and Federation simultaneously on the same message path** without explicit duplicate/ordering controls; RabbitMQ warns concurrent bridges transfer messages out of order.

### 14.3. Green → Blue fallback when Green fails

```text
T0: Blue healthy, Green newly live; outbox/event IDs tracked.
T1: Subset of consumers/producers running on Green.
T2: Green fails: confirm p99 spikes, queues go unavailable.

Recovery:
  1. Freeze migration; block new publishes to Green.
  2. Enforce one authoritative publisher route; prevent dual-active writers
     unless full dedup/ordering support exists.
  3. Classify events on Green: completed, queued, and in-flight.
  4. Drain/transfer/replay remaining events back to Blue via outbox for
     ambiguous confirms.
  5. Switch consumers/publishers back to Blue per cutover gates.
  6. Reconcile event IDs, DB commits, duplicates, and DLQs.
  7. Keep Green isolated for forensics rather than deleting immediately.
```

**Fencing:** Allowing uncoordinated writes to both Blue and Green triggers **application-level split-brain** even when each broker is internally healthy. Traffic switches require explicit **writer epochs/owners** rather than hoping DNS TTL expirations immediately close existing TCP sockets.

### 14.4. Prerequisites for a viable Blue fallback

- Blue **still exists**, retains disk/CPU headroom, and keeps valid topology/credentials.
- Java/Spring clients have a verified path to reconnect to Blue.
- Unfinished Green messages or outbox events can replay to satisfy RPO.
- Consumers remain idempotent across both clusters (no double charges or duplicate emails).
- Per-key ordering plans exist if concurrent bridges reorder events.
- Reverse cutover was actually tested in staging ahead of time.

Never write "blue-green gives instant RPO=0 rollback" unless every prerequisite above holds.

## 15. Restoring from T0 snapshot when fix-forward is impossible

Restoring a pre-upgrade backup is a **disaster recovery operation** carrying potential downtime and post-snapshot data gaps—it is **not** "downgrading a running broker."

### 15.1. Prerequisites

- Definitions **and** message backups satisfying your RPO.
- Verified restore drill in isolation confirming checksums and clean boot.
- Exact T0 RabbitMQ/Erlang versions, plugins, feature flags, node names, Erlang cookie, hostnames/DNS, and volume layout.
- Consistent cluster-wide member snapshots; never mix node B's T0 snapshot with live T1 nodes A/C.
- **Writer fencing** shutting off traffic to the broken cluster during restore/cutover.
- Replay source covering T0–T1 events (or business sign-off on the RPO gap).
- Secret/vault security, network isolation, and owner recovery sign-off.

### 15.2. Controlled recovery runbook template

| Phase | Action | Gate to proceed |
| --- | --- | --- |
| 0 — Freeze | Halt rollout, fence publishes against restore target, preserve logs/PVCs | Zero uncontrolled writers remain |
| 1 — Inventory | Lock source snapshot ID, T0, versions, node names, queues, quorum/streams | Complete snapshot with valid checksums |
| 2 — Isolate | Prepare an **isolated** recovery cluster/network without conflicting hostnames | No split-brain across dual hostnames |
| 3 — Restore | Restore consistent **T0** data with matching node names and software | Nodes boot error-free |
| 4 — Reconcile | Inspect vhosts, queues, exchanges, policies, quorum/streams, plugins | Definitions and durable state healthy |
| 5 — Replay | Replay missing T0–T1 events from outbox/journal using stable IDs | Within RPO; duplicates suppressed idempotently |
| 6 — Smoke | Verify confirms, mandatory returns, consumer ACKs, DLQs, business commits | End-to-end and quorum PASS |
| 7 — Cutover | Point authoritative endpoints/clients to recovered cluster and monitor | Zero dual writers; RTO/SLO PASS |
| 8 — Audit | Document data gaps, outage duration, checksums, incident timeline | Owner and SRE sign-off |

**Do not copy ad-hoc snapshot commands into production from examples.** Message backup procedures depend on queue types, replica states, and storage backends; follow vendor docs and validated tooling.

### 15.3. Restore differs from replay

- **Restore:** reverts RabbitMQ state to **T0**, potentially resurrecting messages already ACKed after T0 and causing **duplicate delivery**.
- **Replay:** republishes missing or ambiguous post-T0 events from the outbox/journal, potentially duplicating restored copies.
- **Reconcile:** verifies against the business ledger/inbox so each business side effect executes once.

For payments, **never** judge whether to bill again from post-restore queue depth—rely on transaction ledgers and idempotency keys downstream.

### 15.4. Remember node identity constraints

Per RabbitMQ 4.4 guidance, on-disk restores require the **exact same node name**. Quorum queues and streams do not support renaming nodes on disk restore as a migration shortcut. Plan K8s Pod identities, PVCs, `RABBITMQ_NODENAME`, Erlang cookies, DNS, and peer discovery together rather than merely changing a container image tag.

To migrate onto **new node names or regions**, use blue-green definitions import plus messaging-layer migration/replay rather than copying raw disk data onto renamed identities.

## 16. RabbitMQ on Kubernetes: failed rolling images and `kubectl rollback` limits

On Kubernetes, the Cluster Operator reconciles `RabbitmqCluster`, StatefulSets, Pods, Services, and PVCs. Upgrading RabbitMQ typically updates `RabbitmqCluster` `spec.image`, letting the Operator update the StatefulSet for rolling Pod restarts.

**Lowering the image tag is NOT a safe rollback.** If a Pod already booted the new version against its PVC, reverting the image forces an old binary onto **newer durable state**, creating an **unsupported in-place downgrade**.

### 16.1. Read-only inspection commands during failed rollouts

```bash
# Inspect state without mutating cluster resources.
kubectl -n messaging-lab get rabbitmqcluster rabbit-prod -o yaml
kubectl -n messaging-lab get statefulset
kubectl -n messaging-lab get pods -o wide
kubectl -n messaging-lab get pvc
kubectl -n messaging-lab get poddisruptionbudgets

# Replace rabbit-prod-server-2 with the target Pod name.
kubectl -n messaging-lab describe pod rabbit-prod-server-2
kubectl -n messaging-lab logs rabbit-prod-server-2 \
  -c rabbitmq --previous --tail=200

# Inspect StatefulSet template/image:
kubectl -n messaging-lab get statefulset rabbit-prod-server -o yaml
```

Resource and container names are illustrative; inspect via `kubectl get` first. `--previous` works only if the container restarted with prior logs retained.

### 16.2. Symptoms and PVC-safe actions

| Symptom | What to inspect | What **NOT** to do immediately |
| --- | --- | --- |
| Pod `ImagePullBackOff` | Registry/tag/digest, `imagePullSecret`, proxy | Detach PVCs or swap versions blindly |
| Pod `CrashLoopBackOff` | RabbitMQ config, OTP, plugins, cookie, TLS, storage | Revert image tag over upgraded PVC data |
| Pod `Pending` | PVC binding, zone affinity, storage quota | Force-delete PV/PVC |
| Slow `Terminating` Pod | `preStop` waiting on quorum + grace period | `--force --grace-period=0` skipping safety gates |
| Stalled StatefulSet rollout | Pod readiness, quorum sync, Operator events | Manually patch StatefulSet bypassing CR ownership |
| Pods Running yet Queue unavailable | Queue-specific members/leaders/quorum | Declare cluster healthy solely from Pod status |
| Operator upgrade triggers restarts | Operator release notes and PodSpec diffs | Thrash CRD/Operator versions |
| Missing metrics post-upgrade | Exporter/plugin/ServiceMonitor changes | Downgrade broker binary when dashboards just need updates |

Upgrading the **Cluster Operator** differs from upgrading the **RabbitMQ broker image** and can trigger rolling restarts of managed Pods—read Operator release notes separately.

### 16.3. Freezing Operator reconciliation when required

RabbitMQ Cluster Operator supports `rabbitmq.com/pauseReconciliation=true` to pause reconciliation on a `RabbitmqCluster`. Use this strictly as a **conditional break-glass control**, never a data rollback.

```bash
# ILLUSTRATIVE CONTROL-PLANE MUTATION — REQUIRES LAB / CHANGE APPROVAL:
kubectl -n messaging-lab label rabbitmqclusters rabbit-prod \
  rabbitmq.com/pauseReconciliation=true

# Resume once root cause and plan are confirmed:
kubectl -n messaging-lab label rabbitmqclusters rabbit-prod \
  rabbitmq.com/pauseReconciliation-
```

**Warning:** While reconciliation is paused, the Operator ignores CR updates and stops recreating deleted child resources, increasing operational risk. Use only when you understand the Operator version and have an owner and resume plan.

**Never pause reconciliation to disguise StatefulSet thrashing while flipping image tags back and forth.** Preserve logs and investigate root cause first.

### 16.4. PreStop hooks, quorum gates, and graceful termination

RabbitMQ Cluster Operator `preStop` hooks can run `rabbitmq-upgrade await_online_quorum_plus_one` before shutting down a Pod. A Pod pausing during rollout often means the **quorum safety gate is protecting availability**, not that Kubernetes froze.

- Never force-kill a Pod waiting on a quorum gate.
- Never allow two Pods hosting a three-member quorum queue to stop simultaneously.
- Check `terminationGracePeriodSeconds` and PDBs so tight timeouts do not bypass safety guards.
- Never delete a PVC to "get a clean Pod" before analyzing logs and data state.

**Correct path:** recover the failed replica/member, fix-forward configuration on the target image, or trigger DR/blue-green—never downgrade an image over an already-upgraded PVC.

## 17. Java/Spring AMQP: preventing lost or duplicated events across upgrades

Rolling broker upgrades close TCP connections node by node. RabbitMQ Java clients and Spring AMQP recover connections automatically, yet **cannot automatically guarantee zero loss or zero duplication of in-flight unconfirmed publishes**.

### 17.1. Sample Spring Boot 3.5 baseline configuration

```yaml
spring:
  rabbitmq:
    addresses: "rmq-a.internal.example:5671,rmq-b.internal.example:5671,rmq-c.internal.example:5671"
    virtual-host: orders
    username: orders-app
    password: PLACEHOLDER_INJECT_FROM_VAULT
    ssl:
      enabled: true
    requested-heartbeat: 30s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 2
        default-requeue-rejected: false
```

**Baseline illustration only:** configure proper TLS CA/hostname validation and secret injection rather than committing passwords. `addresses` lists candidate nodes for **new connections**; it does not eliminate reconnect gaps or migrate open sockets transparently. Tune heartbeats, prefetch, and concurrency to match workload telemetry.

Setting `default-requeue-rejected=false` drops messages unless a DLX is wired cleanly. Confirm retry/DLQ policies before enabling it, and always ensure consumer ACKs follow business commits.

### 17.2. How a transactional outbox protects against broker failures

Never rely solely on fire-and-forget sends:

```java
// Unsafe during broker upgrades / connection drops.
rabbitTemplate.convertAndSend("orders.events",
    "orders.created", payload);
```

Returning from `convertAndSend` does not confirm broker receipt. If the connection breaks after broker persistence yet before the confirm returns, the producer faces an ambiguous outcome where blind retries create duplicates.

**Recommended pattern:**

1. Write business state and `outbox_event(event_id, payload, status=PENDING)` inside the **same DB transaction**.
2. Outbox worker polls pending events.
3. Publish persistent messages with a stable `messageId`/`eventId`.
4. Track `CorrelationData.getFuture()`, ACK/NACK/timeouts, and mandatory returns.
5. Mark outbox `CONFIRMED` only upon confirm ACK with zero mandatory return.
6. Keep unconfirmed/timed-out items eligible for bounded retry using the **same ID**.
7. Consumers use inbox deduplication/unique constraints inside their DB transaction so multiple AMQP deliveries trigger only one business effect.

### 17.3. Publisher tracking confirm outcomes

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OutboxPublisher {
    private final RabbitTemplate template;
    private final OutboxRepository outbox;

    public OutboxPublisher(
            RabbitTemplate template,
            OutboxRepository outbox) {
        this.template = template;
        this.outbox = outbox;
    }

    public void publish(OutboxEvent event) {
        CorrelationData cd = new CorrelationData(event.id());
        cd.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null || !confirm.isAck()) {
                outbox.markRetryableIfNotConfirmed(event.id());
                return;
            }

            if (cd.getReturned() != null) {
                outbox.markRetryableIfNotConfirmed(event.id());
                return;
            }

            outbox.markConfirmedIdempotently(event.id());
        });

        try {
            template.convertAndSend(
                "orders.events", "orders.created",
                event.payload(),
                message -> {
                    message.getMessageProperties().setMessageId(event.id());
                    return message;
                },
                cd);
        } catch (RuntimeException e) {
            outbox.markRetryableIfNotConfirmed(event.id());
        }
    }
}
```

`OutboxRepository` and `OutboxEvent` are **application-defined abstractions**, not built-in Spring types. Implement `markRetryableIfNotConfirmed` and `markConfirmedIdempotently` with transactional/CAS guards so late callbacks never overwrite confirmed status. This snippet omits polling, future timeouts, in-flight bounds, row locking, metrics, and dead-letter handling, so it is **not production-ready as written**.

In-memory callbacks also vanish if the JVM crashes; persistent outbox timestamps and timeout sweepers let workers recover unconfirmed rows after restarts.

### 17.4. Idempotent consumer ACKing after commit

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersConsumer {
    private final OrderService service;

    public OrdersConsumer(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void consume(String payload) {
        service.processAndCommitIdempotently(payload);
        // Spring AUTO mode: container ACKs after the listener returns cleanly.
    }
}
```

The business service must **parse `eventId`** and insert the unique inbox record alongside the business mutation in **one DB transaction**, committing before returning. If the connection drops between commit and RabbitMQ ACK, RabbitMQ redelivers; the inbox catches the duplicate and still ACKs cleanly.

**Never assume** RabbitMQ 4.4 or Spring AMQP provides end-to-end exactly-once semantics natively. Quorum queues + confirms + consumer ACKs give solid at-least-once delivery; exactly-once *business outcomes* depend on outbox/inbox transactions.

## 18. Monitoring and recovery proof after a failed upgrade

Recovery ends only when **both broker health and business outcomes** return to target—a `Running` Pod or `messages_ready=0` alone is insufficient.

### 18.1. Minimum time-series recovery dashboard

| Panel | Measurement | Recovery meaning |
| --- | --- | --- |
| RabbitMQ/Erlang version per node | Package/image digest, `status` | Shows old vs. new vs. mixed nodes |
| Cluster members, partitions, alarms | Running nodes, memory/disk alarms | Confirms quorum and absence of flow blocks |
| Quorum queue/stream members/leaders | Per-queue member status | Catches unavailable queues even while nodes run |
| Publish confirmed/s, p99 | Correlated confirm ACK/NACK/timeout | Proves producers complete broker handoff |
| Mandatory returns/unroutable | Return/drop counters | Catches broken routes post-import/migration |
| Consumer ACK/s | Queue ack counters | Confirms consumers acknowledge deliveries |
| Business completed/s | App DB commit counters | Proves actual order pipeline recovery |
| Ready and Unacked | Queue depth gauges | Tracks backlog drain and in-flight load |
| Redeliver/s, retries, and dedup | Redelivery + duplicate skip counters | Measures reconnect/restore churn |
| DLQ length and ingress | Dead-letter rates, poison messages | Reveals logic errors or policy changes |
| Outbox pending age/count | DB outbox gauges | Detects stalled producers or buffered backlog |
| End-to-end p95/p99 & timeouts | App timers/traces | Confirms business SLO compliance |
| Disk/RAM/CPU/Network | Host/node/PVC/cgroup stats | Validates N-1 and mixed-version headroom |
| Pod restarts & Operator logs | Kubernetes control plane | Exposes image/volume/controller issues |

**Never equate** ACK rate with business success: premature ACKs or swallowed exceptions empty queues while dropping business state. Always reconcile event IDs and DB records.

### 18.2. RabbitMQ Management API and Prometheus

```bash
# Read-only Management API queries using a monitoring account in a lab cluster.
# Default vhost "/" must be URL-encoded as %2F.
curl --fail --silent --show-error -u monitor \
  https://rabbit-admin.internal.example:15671/api/overview

curl --fail --silent --show-error -u monitor \
  https://rabbit-admin.internal.example:15671/api/queues/%2F/orders.work
```

Useful HTTP API fields include `message_stats.publish`, `message_stats.ack`, `message_stats.redeliver`, `messages_ready`, `messages_unacknowledged`, and `consumers`. Zero-activity fields may be omitted depending on exporter behavior; handle absent keys safely.

Illustrative Prometheus detailed queries (select appropriate families and avoid double-counting cluster-wide series):

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total[5m])
)
```

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])
)
```

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_ready
)
```

`messages_ready` is a **gauge**, never apply `rate()` to it. Verify labels and node-local vs. cluster-wide semantics across multi-node clusters before aggregating.

### 18.3. Incident recovery timeline to record

```text
T0   Capture pre-upgrade snapshots/definitions and baseline.
T1   Drain node B; clients shift connections to A/C.
T2   B boots target release and hits startup failure.
T3   Halt rollout, declare incident, protect A/C quorum.
T4   Fix root cause / initiate blue-green switch / isolate T0 restore.
T5   Queue/stream quorums healthy, publisher confirms recover.
T6   Consumer ACKs and business completions meet SLO.
T7   Backlog/outbox drained, event IDs reconciled.
T8   Incident closed with stored evidence and follow-up actions.
```

Measure distinctly:

- **Time to detect (TTD):** T2 → T3.
- **Time to broker recovery:** T2 → T5.
- **Time to business recovery:** T2 → T6.
- **Backlog recovery time:** T2/T6 → T7 by definition.
- **RPO gap:** count of permanently missing business events after replay/restore, if any.

Never report "5-second Pod restart" as RTO when consumers need 20 minutes to drain the outbox and backlog.

## 19. Decision matrix: continue, fix-forward, fail over, or restore?

| Observed state | Recommended decision | Safety conditions |
| --- | --- | --- |
| One 4.4 node hits plugin error; two 4.2 nodes healthy with quorum | **Pause + fix-forward** on new node | Compatible plugin; durable state untouched |
| One node fails boot due to full disk | Pause, fix storage/resources | Preserve volume; keep remaining quorum healthy |
| Unsupported upgrade path chosen from the start | Stop, consult matrix; consider **blue-green** | Never force unsupported mixed versions |
| New feature flags enabled with old nodes still present | Stop; never attempt to unset flags | Escalate/DR; old nodes may fail to rejoin |
| Quorum lost majority | P0 data-safety; recover original members or DR | Never reset or force membership |
| Broker healthy; app listener config broken | Fix or roll back at app layer | Verify event schema & DB compatibility |
| Green cluster fails p99; Blue intact with replay plan | **Traffic rollback** to Blue | Enforce writer fencing + message transfer/replay |
| Consistent T0 snapshot exists, cluster lost, RPO acceptable | **Isolated T0 restore** | Exact identity/version; replay missing events |
| No blue-green, no valid backup, target node broken | Fix-forward / vendor escalation | Never risk unsupported in-place downgrade |
| All nodes healthy on new version; new stable flags enabled | Complete upgrade; future rollback via DR/blue-green only | Never introduce old binaries back into cluster |
| Confirm ACKs succeeded yet business outcomes stalled | Inspect consumers/outbox/inbox | Never purge or replay blindly |
| Backlog grows while nodes remain healthy | Inspect consumers/DB/ingress rates | Never blindly scale broker nodes |

### 19.1. Five hard STOP conditions in a runbook

1. **Majority lost** on any critical queue or stream.
2. **Uncertain data safety:** inability to reconcile publish/restore states where business loss is unacceptable.
3. **Unsupported version path or downgrade:** incompatible versions or feature flags across nodes.
4. **Lost rollback/fix-forward viability:** unreadable backup or prematurely decommissioned Blue cluster.
5. **Insufficient SLO/capacity:** N-1 cluster triggers memory/disk alarms or clients fail to recover.

When triggered, on-call engineers must **abort the automated script**, switch to incident/DR response, and never force remaining steps green.

### 19.2. When is it safe to enable new feature flags?

Treat flag enablement as a **separate post-upgrade gate**, never an automatic pre-reboot default:

- All nodes run the exact target release.
- Cluster, queues, and streams are healthy with zero partitions or alarms.
- Clients and business pipelines met SLOs throughout an agreed soak period.
- DR, backup, and blue-green plans account for new flag requirements.
- Owners approve crossing the point of no return regarding old binaries.
- Stable flags are enabled per target release docs and verified afterward.

Leaving new flags disabled during a mixed-version window does **not** make downgrade supported—yet enabling them prematurely **blocks** older nodes from rejoining.

## 20. Eight repeatable recovery drills (lab environments only)

Run these strictly in **isolated lab clusters or Docker/Kubernetes sandboxes** using disposable volumes, test backups, and test credentials. **Never** induce quorum loss, corrupt data directories, flip feature flags, or sever networks on production or shared clusters.

### Drill A — Build a version matrix before upgrading

1. Gather RabbitMQ/Erlang versions across three lab nodes.
2. Document target RabbitMQ and supported Erlang releases.
3. Read the **target release's** version upgradability matrix.
4. List required intermediate hops, plugin constraints, and prerequisite stable flags.
5. Mark NO-GO whenever any entry is missing.

**Pass:** never assume direct `4.1 → 4.4` when the matrix requires `4.2`; clearly separate source, target, and patch rules.

### Drill B — Inspect feature flags and mark the point of no return

1. Run `rabbitmqctl list_feature_flags` pre-upgrade.
2. Map supported/enabled/required flags against target docs.
3. Walk through a mixed-version cluster scenario (A new, B/C old) on paper.
4. Explain why enabling a flag unknown to older nodes blocks rejoin.
5. **Never** toggle production flags merely to test downgrades.

**Pass:** articulate why enabled flags cannot be turned off and why downgrades are not rollbacks.

### Drill C — Definitions backup vs. restore limits

1. Build lab topology with an exchange, quorum queue, binding, user, and permissions.
2. Export definitions JSON with checksum and restricted access.
3. Inspect contents to verify metadata present and message payloads **absent**.
4. Stand up a **completely separate** lab cluster and import definitions cleanly.
5. Verify queues exist yet contain none of the original messages without separate data transfer.
6. Never label definitions export/import as full recovery.

**Pass:** clearly separate schema recovery from message recovery and identify sensitive secrets inside exports.

### Drill D — Lose one node while preserving quorum; practice fix-forward

1. Run a three-node lab cluster with a three-member quorum queue and verified sync.
2. Introduce a **harmless configuration fault** on one upgrading node (e.g., mismatched test plugin in disposable lab).
3. Drain/stop/restart that node per runbook and capture the startup error.
4. Halt rollout on remaining nodes and collect logs, versions, and feature flags.
5. Fix the configuration on the **target release** instead of reverting binaries over touched data.
6. Start the node and verify cluster membership, quorum, confirms, and ACKs.
7. Record TTD, TTR, backlog impact, and p99 latency.

**Pass:** documented fix-forward evidence with intact quorum and untouched data directory.

### Drill E — Mixed-version operation and capacity budget

1. On a **supported rolling path**, upgrade one lab node to the target release.
2. Hold the two remaining nodes on the source version within a bounded window.
3. Drive representative traffic while tracking leaders, CPU/disk, confirms, ACKs, p99, and queue lag.
4. Throttle test consumer capacity (without harming broker files) to simulate SLO breach.
5. Halt rollout, restore capacity, and resume only when GO gates pass.
6. Keep new flags off while mixed versions remain.

**Pass:** recognize that "cluster up" differs from "business SLO healthy."

### Drill F — Restoring a pre-upgrade snapshot in isolation

1. In a disposable lab, capture a consistent T0 backup per official stop/backup steps.
2. Record exact RabbitMQ/Erlang versions, node names, cookie refs, and volume IDs at T0.
3. Publish additional post-T0 events with traceable IDs.
4. Restore T0 into an **isolated environment** matching exact identities and versions.
5. Compare T0 restored messages against post-T0 events.
6. Replay missing events from the outbox and test duplicate handling.
7. Measure real RPO; **never** claim RPO=0 just because RabbitMQ started.

**Pass:** clear T0/T1 reconciliation report showing post-snapshot replay.

### Drill G — Blue-green rollback drill

1. Run two **independent** lab clusters with separate endpoints and volumes.
2. Synchronize topology and deploy idempotent test consumers.
3. Publish to Blue, migrate consumers → Green using a tested transfer plan.
4. Switch publishers to Green and send events with stable IDs.
5. Simulate Green **SLO failure** by pausing test consumers (leaving broker data intact).
6. Fence new publishes to Green and move/replay incomplete events back to Blue.
7. Switch traffic back to Blue and verify every `eventId` committed exactly once downstream.
8. Reconcile backlog, returns, duplicates, and RTO.

**Pass:** distinguish traffic rollback from binary downgrade and demonstrate dual-writer fencing.

### Drill H — Kubernetes failed rolling image without wiping PVCs

1. In a RabbitMQ Cluster Operator lab, pin image digests and record Pod/PVC names.
2. Observe normal rolling updates and `preStop`/quorum checks.
3. Inject a **reversible config error** preventing the upgraded Pod from becoming Ready.
4. Collect logs, StatefulSet/PVC/CR status, and halt rollout cleanly.
5. Fix config on the target image so the Pod recovers—never run `kubectl delete pvc` or downgrade image tags on new data.
6. Confirm replica catch-up, consumer recovery, publisher confirms, and event IDs.
7. Write an incident report listing owner, root cause, and rollback/DR assessment.

**Pass:** separate Kubernetes/Operator reconciliation rollbacks from broker durable-state compatibility.

## 21. Checklists and self-check questions

### 21.1. Pre-GO upgrade sign-off checklist

- [ ] Exact source/target RabbitMQ releases and **supported upgrade path** verified against target release docs.
- [ ] Erlang/OTP compatibility, plugin versions, release notes, and deprecations checked.
- [ ] Prerequisite stable feature flags enabled beforehand; new flags **held off** until mixed versions finish.
- [ ] Zero network partitions, memory/disk alarms, or unavailable queues/streams.
- [ ] `check_if_node_is_quorum_critical` and replica sync checks passed.
- [ ] Queue types, replica members, and N-1 capacity validated for critical workloads.
- [ ] Consistent snapshot/data directory backup captured with **tested restore drill**.
- [ ] Definitions exported, secrets/hashes protected, and import compatibility checked.
- [ ] Event IDs, outbox, and inbox ready to handle ambiguous confirms and duplicates.
- [ ] Team understands differences between **app** rollback, **traffic** rollback, **T0** restore, and unsupported **downgrade**.
- [ ] Blue cluster or DR target preserved throughout rollback window.
- [ ] Writer fencing rules ready to prevent dual-active Blue/Green writes.
- [ ] Per-node checkpoints defined: node health, quorum, reconnects, confirms/ACKs, business SLO.
- [ ] Explicit abort criteria, escalation paths, change owner, and contacts documented.
- [ ] Zero automation scripts configured to "reinstall old binary over existing PVC on failure."
- [ ] Post-upgrade feature flag activation gated behind separate approval.

### 21.2. Incident recovery checklist

- [ ] **Stop rollout:** halt upgrades/restarts on remaining nodes.
- [ ] Capture logs, versions, timestamps, active queues, event IDs, and snapshots without overwriting evidence.
- [ ] Avoid impulsive `reset`, `forget_cluster_node`, queue deletion, data directory wipes, or PVC deletion.
- [ ] Assess per-queue/per-stream majority independently.
- [ ] Measure publisher confirm timeouts/returns, consumer redeliveries, and business throughput.
- [ ] Classify root cause: config, OTP/plugin, volume, network, feature flag, quorum, or client.
- [ ] Evaluate **fix-forward** feasibility on the target release.
- [ ] If triggering DR, confirm T0 backup or Blue viability **before fencing and switching traffic**.
- [ ] Never allow Blue and Green to receive authoritative writes simultaneously without dedup/fencing contracts.
- [ ] Reconcile event IDs, outbox/inbox, DB commits, and RPO after restore/replay.
- [ ] Track RTO until **business completion** recovers, not merely Pod Ready.
- [ ] Close incident only after sign-off and sustained SLO stability across multiple windows.

### 21.3. Common mistakes

| Mistake | Why it is dangerous | Safer alternative |
| --- | --- | --- |
| "Just downgrade 4.4.1 to 4.4.0" | RabbitMQ does not support downgrades even between patches | Fix-forward or blue-green/T0 restore |
| Revert Docker image tag on upgraded PVC | Old binary may fail reading newer durable state | Keep target image, fix config, or isolate backup restore |
| Delete Pod/PVC to recreate clean | Destroys quorum logs, metadata, and messages | Diagnose startup/quorum errors and follow recovery plan |
| Copy message stores while broker runs | Snapshot can be inconsistent | Coordinated node/cluster stop per backup docs |
| Export definitions only and claim full backup | Definitions contain no message bodies | Maintain message/data backups and outbox separately |
| Restore node B T0 onto live A/C T1 | Raft/cluster metadata mismatch | Consistent rehearsed cluster-level restore |
| Enable new flags while old nodes exist | Old nodes fail to rejoin; flags irreversible | Enable only after full cluster upgrade succeeds |
| Upgrade next node despite one failing because A/C are up | Risks quorum loss or N-1 overload | Stop, verify quorum, check SLO gates |
| Ignore confirm timeouts during drain | Ambiguous publishes risk lost/duplicated events | Outbox retries with same `eventId` and dedup |
| Assume Blue holds Green's new events | Traffic switch does not copy broker data | Fencing + bridge/drain/replay/reconcile |
| Check only Pod/cluster Running status | Queues or business pipelines can still stall | Verify queue members, confirms, ACKs, DB commits |
| Run `rabbitmqctl reset` to "fix join" | Wipes local state/membership | Root-cause analysis + member recovery runbook |
| Skip release notes and plugin checks | Runtime/config/OTP failures | Compatibility matrix + staging rehearsal |
| Downgrade without checking feature flags | Irreversible schema/cluster incompatibilities | Verify flags and DR design |
| Omit incident timeline logging | Cannot pinpoint which phase dropped events | Record T0–T8, event IDs, logs, raw telemetry |

### 21.4. Self-check questions

1. Why are traffic rollback and binary downgrade fundamentally different operations?
2. Does RabbitMQ officially support downgrades, even between patch releases?
3. Why must you never install an older RabbitMQ release over a data directory opened by a newer version?
4. When a freshly upgraded RabbitMQ node fails to start, what is step one regarding the other nodes?
5. What does "fix-forward" mean, and which fault classes suit it?
6. How do paths `4.2.x → 4.4.x` vs. `4.1.x → 4.4.x` differ per RabbitMQ 4.4 docs?
7. Why inspect the version upgradability matrix for the exact target release?
8. How do Erlang/OTP and third-party plugins shape recovery planning?
9. Why aren't feature flags arbitrary configuration switches?
10. When can newly introduced stable feature flags safely be enabled?
11. Can an enabled feature flag be turned off so an older node rejoins?
12. Does leaving new feature flags disabled make an in-place downgrade supported?
13. Why isn't `rabbitmqctl export_definitions` a full broker backup?
14. What sensitive data can definitions backups contain?
15. What node-naming constraint applies to raw disk restores?
16. Why are message-store snapshots taken on a running node risky?
17. Why can restoring only node B's T0 snapshot into live T1 nodes A/C fail?
18. How do RPO and RTO differ during upgrade incidents?
19. Does receiving a publisher confirm ACK prove the consumer committed to the DB?
20. Why do dropped connections before confirm ACKs create ambiguous outcomes?
21. How do outboxes and inbox unique constraints mitigate post-restore replay risks?
22. If a consumer commits to the DB yet loses its connection before sending ACK, what can RabbitMQ do?
23. On a three-replica quorum queue with two members online, can you safely stop another node?
24. Why is healthy `cluster_status` insufficient proof that every queue serves traffic?
25. Which logs distinguish OTP, plugin, TLS, and disk failures?
26. Why shouldn't `rabbitmqctl reset` be used as routine startup troubleshooting?
27. When must you inspect Pod `CrashLoopBackOff`, PVCs, and StatefulSets beyond RabbitMQ logs alone?
28. Why can `kubectl rollout undo` or reverting image tags trigger a forbidden downgrade?
29. What does pausing reconciliation in the Cluster Operator do, and what risks does it introduce?
30. What happens if you force-delete a Pod whose `preStop` hook is waiting on quorum?
31. What makes blue-green advantageous over rolling upgrades when fast rollback is mandatory?
32. Why must Blue remain intact throughout the rollback window?
33. What does writer fencing prevent during blue-green failback?
34. Why must Green → Blue failback account for events already processed or queued on Green?
35. How can running queue federation and Shovel concurrently affect message ordering?
36. Where can duplicates arise when restoring T0 and replaying T0–T1 events?
37. How do you measure RPO gaps using business event IDs?
38. Why can p99 latency computed solely on successful events look deceptively healthy during timeouts?
39. When must you STOP THE LINE even with two broker nodes still running?
40. Which metrics prove consumers have genuinely recovered?
41. Why can Spring raise `PRECONDITION_FAILED` after an upgrade?
42. If publisher confirms work yet customers miss orders, which layer requires inspection?
43. Why verify config changes and plugin incompatibilities before declaring stored data corrupt?
44. Which gates justify marking GO to upgrade the next node?
45. Which prerequisites must hold before enabling new feature flags and closing the change ticket?

## 22. Official references

- [RabbitMQ 4.4 — Upgrading RabbitMQ; supported paths, downgrades, maintenance](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ 4.4 — Rolling (in-place) Upgrade](https://www.rabbitmq.com/docs/rolling-upgrade)
- [RabbitMQ 4.4 — Feature Flags](https://www.rabbitmq.com/docs/feature-flags)
- [RabbitMQ 4.4 — Blue-Green Deployment](https://www.rabbitmq.com/docs/blue-green-upgrade)
- [RabbitMQ 4.4 — Backup and Restore](https://www.rabbitmq.com/docs/backup)
- [RabbitMQ 4.4 — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions)
- [RabbitMQ 4.4 — Erlang Version Requirements](https://www.rabbitmq.com/docs/which-erlang)
- [RabbitMQ — RabbitMQ and Erlang Compatibility Matrix](https://www.rabbitmq.com/docs/which-erlang)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — rabbitmqctl CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — rabbitmq-diagnostics CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8)
- [RabbitMQ — Upgrading Kubernetes Operators](https://www.rabbitmq.com/kubernetes/operator/upgrade-operator)
- [RabbitMQ — Using RabbitMQ Cluster Kubernetes Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Kubernetes Operator Overview](https://www.rabbitmq.com/kubernetes/operator/operator-overview)
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Connection Recovery](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Kubernetes — StatefulSet Rolling Updates](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — Pod Lifecycle and Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
