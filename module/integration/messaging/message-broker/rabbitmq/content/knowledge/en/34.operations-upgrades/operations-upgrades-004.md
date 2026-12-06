# Planning Backups, Recovery, and Verifying RPO and RTO in RabbitMQ

Suppose the **orders** system uses RabbitMQ to send `order.created` events from Java/Spring Boot to the payment and inventory services. At 10:00, an operational mistake accidentally deletes a queue; the most recent backup was taken at 09:30, while consumers already processed thousands of messages after the backup timestamp. The queue can be re-imported from `definitions.json` in a few minutes, yet **the vanished messages do not return by themselves**. If you restore the entire RabbitMQ disk from 09:30, some messages already processed by downstream systems may reappear, causing **duplicate processing**.

This problem demands two **independent** answers: "How much data can we afford to lose?" (**RPO**) and "How long can the service take to recover?" (**RTO**). Neither can be deduced from a volume being marked persistent, a cluster having three nodes, or a backup file existing. You must define **data scope**, **protection mechanisms**, **recovery runbooks**, **recording timestamps**, **reconciliation by event ID**, and **actual drill evidence**.

This lesson belongs to the **Operations and Upgrades** chapter of the RabbitMQ module. Content uses RabbitMQ 4.x examples, quorum/classic queues, streams, AMQP 0-9-1 with Java Client or Spring AMQP, Docker/Kubernetes, and observability systems. Backup/restore commands carrying data-loss risk are **samples for isolated drill environments only**, not recommendations to run directly in production. Always verify documentation for the exact RabbitMQ version you operate.

## 1. Learning objectives

After this lesson, you can:

1. Explain RPO, RTO, MTD/MTPD, and distinguish **targets** from **measured values**.
2. Classify RabbitMQ backups into **definitions/topology**, **node message stores**, **application events/outbox**, and **infrastructure/secrets**.
3. Distinguish **quorum queue** fault tolerance from backups that roll data back to an earlier point in time.
4. Recognize differences among **classic queues**, **quorum queues**, **streams**, TTL/DLX, and data already ACKed by consumers.
5. Choose among definitions export, cold node/cluster backup, consistent snapshots, retained event journals, and standby clusters.
6. Write backup policies specifying frequency, retention, encryption, access control, integrity checks, and storage in an independent failure domain.
7. Design restore runbooks preserving exact **Erlang nodenames**, volumes, and compatible versions/metadata.
8. Classify an incident as a **restart**, **node failure**, **cluster failure**, **accidental topology deletion**, or **region loss** to avoid applying the wrong remedy.
9. Record incident, detection, decision, recovery, and **business readiness** timestamps to compute RTO.
10. Measure RPO using **logical event IDs and publisher confirm/business commit boundaries**, not just comparing queue depth.
11. Design drill exercises against message loss, duplication, and consumer/producer recovery with Java or Spring AMQP.
12. Design go/no-go checklists, owners, stop conditions, and post-drill reports.

## 2. RPO, RTO, and timestamp concepts

### 2.1. Recovery Point Objective (RPO)

**RPO** is the maximum data loss **acceptable per business requirements** when recovery is needed. Usually expressed in time, such as "RPO ≤ 5 minutes", in a messaging system you must also specify **which events fall within the protection scope**.

```text
Incident at 10:00:00
Proven recovery point: 09:57:00
Age of recovery point: 3 minutes

Required RPO: 5 minutes  -> passes recovery-point age in this case
Required RPO: 1 minute   -> fails in this case
```

**However, that is not enough:** If a message was publisher-confirmed at 09:56:00 yet missed the backup due to a misrouted path, calculating "3 minutes" does not prove the data contract was met. Establish **RPO by event consistency**: which messages count as **accepted by the system**, which can be replayed from an outbox/journal, and which already completed business processing.

### 2.2. Recovery Time Objective (RTO)

**RTO** is the maximum duration the system is permitted **not to provide functionality per SLO** after an incident. RTO starts at the contractually chosen mark (typically **when the service became disrupted**, not when on-call was paged) and ends when **actual business recovery criteria are met**.

```text
10:00:00  Application stops publishing/consuming successfully
10:02:00  Monitoring detects outage
10:06:00  On-call begins mitigation
10:12:00  Broker/PVC restored
10:17:00  RabbitMQ process Running, cluster_status OK
10:23:00  Producer confirms + consumer business commits stabilize

Measured RTO from outage -> business healthy = 23 minutes
Detection delay = 2 minutes
Human response = 4 minutes after detection
```

**Do not stop the RTO clock at Pod `Running` or port 5672 open** if queues lack quorum, producers are not receiving confirms, or consumers are not committing to the database. If the SLO requires clearing the backlog within RTO, add **backlog cleared** to the end condition; otherwise record **service restoration** and **catch-up completion** as two separate timestamps.

### 2.3. Metrics that must not be conflated

| Concept | Meaning | Example |
| --- | --- | --- |
| **RPO objective** | Maximum acceptable data loss | ≤ 5 minutes |
| **Measured recovery point** | Data mark reconciled as intact/recoverable | Up to event at 09:58:30 |
| **Actual data loss** | Accepted logical events with no recovery path | 12 IDs unrecovered |
| **RTO objective** | Maximum acceptable outage duration | ≤ 20 minutes |
| **Measured RTO** | From outage to business-ready per test | 18 minutes |
| **MTD/MTPD** | Maximum tolerable disruption before unacceptable damage | 2 hours before unacceptable impact |
| **Detection time** | From outage to alert/detection | 30 seconds |
| **Response time** | From detection to mitigation start | 4 minutes |
| **Catch-up time** | From business service return until backlog drains | Additional 15 minutes |

Numbers are **illustrative**. RTO/RPO contracts must specify UTC timezone, timestamping method, event source of truth, queue/vhost scope, and excluded scenarios.

### 2.4. Independent verification timeline

```mermaid
timeline
    title A hypothetical DR drill
    09:50 : Verified snapshot/backup
    09:57 : Last event in recovered data copy
    10:00 : Incident starts
    10:02 : Alert fires
    10:06 : On-call acknowledges
    10:12 : Data restore completes
    10:17 : Broker reports Running
    10:23 : Publish-confirm and business-consume OK
    10:38 : Backlog catch-up completes
```

Between `10:17` and `10:23`, the system **has not met RTO** if the condition requires new transactions to succeed. If all data can be fully replayed from an outbox, **logical event loss can be 0** even when the broker snapshot is three minutes older; however, you must **prove replay misses zero IDs**, rather than claiming RPO=0 automatically.

## 3. Identify what needs protection: broker data is not all business data

A RabbitMQ node has a data directory containing **definitions** and **message stores**. In a cluster, each node holds metadata definitions; message bytes of classic/quorum/streams live on respective members/leaders depending on queue type. Producers/consumers may also maintain correctness-critical data in **databases or event logs outside RabbitMQ**.

```mermaid
flowchart LR
    DB[("Orders database<br/>outbox table")] --> PUB["Publisher<br/>messageId=E1"]
    PUB -->|confirm| EX{{"orders.events"}}
    EX --> QQ[("RabbitMQ quorum queue<br/>replicated members")]
    QQ --> CON["Consumer<br/>manual ack"]
    CON --> BDB[("Billing DB<br/>inbox + business state")]
    DEF["Definitions backup<br/>vhosts, users, queue names"] -. "restores topology" .-> EX
    SNAP["Stopped-node/cluster backup<br/>node data directory"] -. "restores point-in-time" .-> QQ
    DB -. "replays event E1" .-> PUB
```

### 3.1. Four data groups

| Group | Contents | In definitions JSON export? | How can it be recovered? |
| --- | --- | :---: | --- |
| **Topology/definitions** | Users, vhosts, permissions, exchanges, queues, bindings, policies, runtime parameters | **Yes** | JSON import, IaC |
| **Message stores** | Unconsumed messages and queue/stream data on nodes | **No** | Offline node/cluster data backup or replay from external source |
| **Application** | Transactional outbox, business orders, inbox dedupe, consumer checkpoints | **No** | Database backup/PITR and separate application DR |
| **Environment** | Erlang cookie, TLS certs, secrets, PVC mappings, DNS, image/version/config | Not completely | GitOps/IaC + secret backups + inventories |

Not everything must be backed up **with the same tool**. For instance, definitions export suits topology; outbox/PITR suits replaying logical events; data directory backup suits preserving queued backlog on nodes. However, backups **must share a coordinated logical boundary** to restore the entire workflow consistently.

### 3.2. Data "gone from queue" is not necessarily business loss

When a consumer issues `basicAck`, the message may be removed from the queue. A broker snapshot before the ACK can **bring the message back**, while a snapshot after the ACK may **omit it**. Both cases must be evaluated alongside the **business commit** in the consumer database.

| Scenario | Likelihood after restore | What to protect |
| --- | --- | --- |
| Publisher confirmed, not yet consumer-ACKed | Message should remain in queue/replay path per RPO | Do not lose committed events |
| Consumer updated DB, RabbitMQ never received ACK | Redelivery/duplicate may occur | Inbox/unique eventId |
| Consumer ACKed before DB commit | Message can be lost with no business effect applied | Fix transaction/ack ordering |
| Broker restored from older point | Already-processed messages may reappear | Idempotent consumer + reconciliation |
| Broker has queue yet lost producer-side unconfirmed attempt | Publish status unknown | Outbox/attempt audit + retry |

**Rule:** the actual RPO of **a business flow** cannot be calculated accurately solely from queue counts or RabbitMQ snapshot age. You need an **authoritative source of logical event IDs**, publish/confirm/replay audits, and business commit records.

## 4. Triage incident tiers before choosing backup or restore

Not every incident requires **restoring a disk backup**. Many failures have faster recovery paths with lower risk of data loss or duplication.

| Incident type | Example | Priority response | Disk backup restore needed? |
| --- | --- | --- | --- |
| **Client failure** | Java publisher/consumer restart | Reconnect, retry/idempotency | Usually no |
| **Broker process restart** | Container/Pod killed, PV intact | Restart with same node name/PVC | Usually no |
| **One quorum node lost** | 3-member cluster has 2 left | Failover/quorum recovery, return old member | Usually no |
| **Quorum lost majority** | 2/3 members unreachable | Recover network/nodes holding data; do not reset blindly | Possibly, if majority cannot return |
| **Accidental queue/vhost deletion** | Faulty admin script | Stop writers, restore topology and replay/message backup | Possibly |
| **Permanent PV/disk deletion** | Cloud volume deleted | Restore backup or rebuild member from surviving quorum peers | Possibly |
| **Entire region/cluster loss** | Region outage | DR standby/restore/replay, switch traffic with fencing | **Yes** unless complete standby exists |
| **Corrupted or malicious message data** | Producer published bad schema | Quarantine/fix/replay; do not blindly restore whole broker | Usually no |

**Never run** `rabbitmqctl reset`, `force_reset`, `forget_cluster_node`, or delete PVCs before classifying the incident: these actions can wipe recoverable node state or destroy quorum. Good RTO means choosing the **least destructive action sufficient to restore the business SLO**, not applying "restore everything" upon seeing an alert.

## 5. BIA: turning business requirements into measurable RPO/RTO

Before choosing backup tooling, conduct a **Business Impact Analysis (BIA)** per flow, not just per cluster.

| Example flow | Data goal | Illustrative RPO | Illustrative RTO | Scenario to test |
| --- | --- | --- | --- | --- |
| `payment.authorized` | No lost committed events; duplicates deduplicated | 0 logical events after reconciliation | 10 minutes | Region loss and outbox replay |
| `orders.created` | Every committed order can be republished | ≤ 1 minute instant publish outage; zero loss after replay | 30 minutes | Cluster restore + catch-up |
| `email.notification` | Minor non-critical notifications may be skipped | ≤ 30 minutes | 4 hours | Topology restore, skip expired |
| `audit.events` | Retention and audit evidence | Per compliance policy | 1 hour to query again | Stream retention/backup and integrity check |
| `user.profile.sync` | Regenerable from primary DB | Low if full rebuild is feasible | 1 hour | Snapshot + full resync |

These are **illustrative values, not mandatory RabbitMQ requirements**. Accepting RPO=0 must tie to a verified design: source transaction/outbox, durable journal in an independent failure domain, and reconciliation. A three-member quorum queue **does not by itself guarantee RPO=0 against simultaneous loss of all three PVs**.

### 5.1. Sample DR contract for a flow

```yaml
flow: orders.created
source_of_truth: orders_database_outbox
acceptance_boundary: committed_outbox_event
event_id: globally_unique_stable_id
transport:
  broker: rabbitmq
  exchange: orders.events
  queue: orders.billing
  queue_type: quorum
  replicas: 3
objectives:
  logical_event_loss: 0
  rpo_time: PT1M
  rto_time: PT20M
  catch_up_time: PT30M
recovery:
  topology: versioned_definitions
  replay: outbox_based
  deduplication: billing_inbox
verification:
  compare: accepted_event_ids_vs_business_committed_ids
  timezone: UTC
```

This is a **runbook template**, not standard RabbitMQ configuration keys. Agree on the meaning of `logical_event_loss: 0`: **events committed at the source remain replayable**, not that every write attempt to a RabbitMQ socket will always confirm even during network loss.

### 5.2. RTO depends on components outside RabbitMQ

If the broker finishes restoring in 8 minutes yet applications spend another 15 minutes fixing TLS/credentials or the consumer database is locked, the business flow's measured RTO **cannot be 8 minutes**.

```text
RTO_business =
  detection_and_decision
  + infrastructure_recovery
  + broker_recovery
  + application_reconnect
  + verification_until_business_ready
```

When steps run in parallel, **do not mechanically sum durations**; use actual timestamps and the critical path. Outage/recovery markers must be measured on synchronized clocks, UTC logs, and tested from the client perspective.

## 6. Choosing a protection strategy: backup, replication, replay, standby

No single strategy solves every failure mode at lowest cost.

| Approach | Benefit | Limitations to disclose | Best fit |
| --- | --- | --- | --- |
| **Periodic definitions export** | Fast topology recovery, small, easy to version | **Contains no messages** | Config, restoring into a new broker |
| **Quorum queue/stream replication** | Survives minority member loss; avoids restore on single-node outage | Not a point-in-time backup; total cluster/data loss remains risky | Node/AZ high availability |
| **Cold node/cluster data backup** | Can preserve message stores at a consistent point | Requires stopping node/cluster; restore requires exact same nodename, downtime | Maintenance-window disaster restore |
| **Coordinated storage snapshot** | Faster than copying large files if supported | Not automatically consistent when live, especially across members at different times | Infrastructure with quiesce/consistency protocol |
| **Transactional outbox + durable DB PITR** | Replays business events from source of truth | Requires app implementation, CDC/replay, idempotency, and retention | Critical business flows |
| **RabbitMQ Streams retention / external event log** | Replay within retention window | Bounded retention; does not protect against full deletion/region loss | Bounded projection/audit rebuilds |
| **Async Federation/Shovel to another cluster** | Separates clusters by region, supports WAN and cutover | Has replication lag; routing/dedup/retention must be designed; **not a consistent backup by itself** | DR with standby and tolerable lag |
| **Managed/commercial warm standby** | Product-supported cluster failover via specialized mechanisms | Depends on edition, license, and version | Environments with strict SLO/RTO |

**Quorum replication ≠ backup; backup ≠ application replay; async replication ≠ RPO=0 by default.** Achieving low RPO and low RTO simultaneously typically combines **redundancy**, **replayable source-of-truth**, **a DR cluster**, and **periodic drills**.

## 7. Backing up and restoring definitions: the easiest step to automate

RabbitMQ **definitions** contain metadata/topology: users, vhosts, permissions, exchanges, queues, bindings, policies, parameters, etc. RabbitMQ stores definitions in an internal DB replicated across cluster nodes; thus you can **export definitions from one running node** to capture cluster-wide topology. **Definitions exports do not contain messages sitting in queues/streams**.

### 7.1. Exporting definitions on a running RabbitMQ node

```bash
# On an authorized lab RabbitMQ node:
mkdir -p /var/backups/rabbitmq

# JSON file contains sensitive metadata; protect directory and copies.
rabbitmqctl export_definitions \
  /var/backups/rabbitmq/definitions-2026-11-28T0700Z.json

# rabbitmqadmin v2 also supports exporting via HTTP API:
rabbitmqadmin definitions export \
  --file /var/backups/rabbitmq/definitions-lab.json
```

`rabbitmqctl export_definitions` **does not require the Management plugin**, whereas `rabbitmqadmin`/HTTP API requires the management endpoint. The `mkdir` command is solely a **sample for operators testing in a lab**, not an action performed on a repository.

With vhost `/` or multiple vhosts, check export scope: exporting a single vhost **does not** carry users/permissions for other vhosts. If a runbook calls for **cluster recovery**, you typically need a cluster-level export plus an inventory of external dependencies.

### 7.2. Definitions are sensitive data

The JSON file can contain:

- Usernames and **password hashes**; never treat hashes as harmless.
- Policies for message TTL, dead-lettering, quorum placement, limits.
- Runtime parameters containing **Federation/Shovel upstream URIs**, which may include credentials.
- Queue names, routing keys, and topology revealing business architecture.

Enforce **least-privilege access**, encryption at rest/in transit, auditing, checksums/signatures, retention, and secure deletion per policy. `rabbitmqadmin` v2 supports transformations to strip users/permissions or obfuscate, yet **a scrubbed copy for sharing must never be mistaken for a full backup needed for restore**.

### 7.3. Importing definitions into a prepared target broker

```bash
# On a started RESTORE LAB broker, with the file copied securely to the node:
rabbitmqctl import_definitions \
  /var/backups/rabbitmq/definitions-2026-11-28T0700Z.json

# Equivalent when Management API is configured:
rabbitmqadmin definitions import \
  /var/backups/rabbitmq/definitions-2026-11-28T0700Z.json
```

**Never run blind imports on a production cluster**: conflicts may arise with queue types/arguments, policies, users, plugins, missing secrets, or pre-existing target topology. Check version compatibility, test import in staging, and compare **effective topology** post-import.

Importing definitions recreates **schema/topology only**. If `orders.billing` is empty after import when the old snapshot held 100,000 messages, that is expected because JSON **carries no message payloads**. Recovering messages requires node data backup or source replay.

### 7.4. Syncing definitions into Infrastructure as Code

One way to reduce RTO is keeping **declarative topology** reviewed in GitOps/IaC while exporting definitions as a **safety net/audit record**:

```mermaid
flowchart LR
  G["GitOps: topology source"] --> V["Review + CI validation"]
  V --> C["RabbitMQ deployment / import"]
  C --> LIVE["Live definitions"]
  LIVE --> EXP["Periodic export JSON<br/>encrypt + version"]
  EXP --> AUD["Diff drift / audit"]
  AUD --> V
```

When drift reveals a binding/policy edited via the UI, follow a process deciding whether to revert or update the source of truth rather than blindly importing an old file over live traffic. For DR, **test user permissions, TLS/credentials, and exchanges/queues/policies**, not just queue counts.

## 8. Backing up **message stores**: do not copy live data arbitrarily

Per official RabbitMQ Backup and Restore documentation, **to back up messages on a node by copying its data directory, the node must be stopped**. For clusters using replicated queues, RabbitMQ **recommends stopping the entire cluster in a controlled manner** for a consistent backup; stopping nodes one at a time and snapshotting individually can create duplicates/inconsistency on restore.

Queue-type data paths (modern RabbitMQ) typically reside under the **node data directory**:

```text
<node-data-directory>/
  msg_stores/    classic queue stores
  quorum/        quorum queue data and Raft logs
  stream/        RabbitMQ stream segment data
```

This is a **conceptual layout**, not an instruction to split/copy arbitrary subdirectories to restore. The node data directory also holds metadata/definitions, and state ordering between metadata and queues is critical. Never edit, rename, or merge Mnesia, Raft, or stream segment folders directly.

### 8.1. Checking the node data directory properly

```bash
# Run while the broker is still active, before scheduling maintenance:
rabbitmq-diagnostics status
rabbitmqctl cluster_status
rabbitmq-diagnostics alarms

# Retrieve node name and "Node data directory" from status output.
# Do not guess the path if RABBITMQ_MNESIA_DIR was overridden.
```

On Linux package installations, the data root is commonly related to `/var/lib/rabbitmq/mnesia`. On the official Docker image, the persistent mount is typically `/var/lib/rabbitmq`; on Kubernetes, each Pod has its own PVC. **The node name such as `rabbit@rmq1` affects the data directory**. Record the **exact Erlang node name**, effective path, volume/PVC, version, queue types, and cluster membership before snapshotting.

### 8.2. Conceptual cluster-wide cold backup procedure

```mermaid
flowchart TD
  A["Approve maintenance window<br/>RPO/RTO targets"] --> B["Fencing: block new writes<br/>and stop publishers/consumers"]
  B --> C["Record last accepted eventId<br/>+ outbox watermark"]
  C --> D["Wait for in-flight confirms/acks to finish<br/>or mark UNKNOWN to reconcile"]
  D --> E["Gracefully stop all RabbitMQ nodes<br/>per runbook"]
  E --> F["Copy/snapshot node data dirs<br/>of ALL nodes while stopped"]
  F --> G["Checksum + encrypt + store offsite<br/>with metadata/version/nodename"]
  G --> H["Restart cluster<br/>health + quorum check"]
  H --> I["Test publisher confirms<br/>consumer and business audit"]
```

**Mandatory stop gate:** If you cannot verify **writers are fenced**, nodes stopped cleanly, or all nodes' backups correspond to the same maintenance boundary, **do not claim the snapshot is point-in-time consistent**. If a production cluster allows zero downtime, direct cold backup may **violate availability/RTO SLOs**; choose another strategy (journal/replay, standby DR, replicated architecture) rather than copying a live data directory.

### 8.3. Inventorying snapshot metadata

A backup is **not just a big folder of files**. Attach to every set:

| Field to record | Example |
| --- | --- |
| `backup_id` | `rmq-dr-20261128-0700z` |
| UTC started/completed | `2026-11-28T07:00:00Z`, `07:05:30Z` |
| Backup boundary | Producers fenced, all nodes cleanly stopped |
| Cluster/node names | `rabbit@rmq1`, `rabbit@rmq2`, `rabbit@rmq3` |
| RabbitMQ/OTP version | From live output at backup time |
| Data paths | Absolute path/mount/PV name, one volume per node |
| Queue inventory | Classic/quorum/streams, members/leaders, vhosts |
| Definitions export ID | Matching separate file/version |
| Checksum/manifests | SHA-256 or process digest |
| Encryption/key reference | KMS key ID; never store raw key alongside backup |
| Retention/legal hold | Retention duration, immutable/offsite copy |
| Last accepted event watermark | Event IDs/producer confirm/outbox boundary |
| Restore test reference | Last drill ID, outcome, and approver |

Backup age is measured from **the provably captured data boundary**, not merely the archive's **mtime**. If copying a node takes 30 minutes after cluster stop, the backup point sits near cluster stop time, not upload finish time. Record all timestamps and watermarks explicitly.

### 8.4. Do NOT do the following

- **Do not** copy `/var/lib/rabbitmq` directly while the broker is still writing and call it a complete/consistent backup.
- **Do not** copy one quorum member while the cluster keeps writing and manually merge Raft files with two other members.
- **Do not** rename `rabbit@old-host` to `rabbit@new-host` inside the directory tree for restore.
- **Do not** delete old PVCs/volumes until a restore drill passes and backups are safely preserved.
- **Do not** treat **crash-consistent cloud storage snapshots per PV** as an **application-consistent snapshot of the entire RabbitMQ cluster** without quiesce/fencing procedures.
- **Do not** import definitions into a cluster whose message stores belong to another point in time without evaluating mismatched queues/vhosts.

Official documentation: <https://www.rabbitmq.com/docs/backup>.

## 9. Node names, cluster membership, and restore compatibility

From RabbitMQ 3.8+, disk data restore is supported only when restoring onto a node with the **exact same Erlang node name**; **node renaming is not supported with quorum queues or streams**. A node name is not merely a display label; it is bound into metadata/replicas.

```text
Backup set:
  rabbit@rmq1 -> node-data-dir-1 -> volume A
  rabbit@rmq2 -> node-data-dir-2 -> volume B
  rabbit@rmq3 -> node-data-dir-3 -> volume C

Correct restore:
  rabbit@rmq1 -> restored A
  rabbit@rmq2 -> restored B
  rabbit@rmq3 -> restored C

Must NOT do:
  rabbit@rmq1 data -> boot as rabbit@random-pod-123
  rabbit@rmq2 data -> attach to rabbit@rmq3
  A+B+C -> merge into a single data directory
```

### 9.1. Preconditions to verify before booting a restore

| Condition | If missing |
| --- | --- |
| Nodenames/DNS match original backup | Node may boot an empty DB or fail to rejoin |
| Separate volume/PVC for the right node | Metadata and queue member logs mismatch |
| Compatible RabbitMQ and Erlang/OTP version | On-disk format/feature flags may be unreadable |
| Correct Erlang cookie and node CLI permissions | Peer authentication/CLI fails |
| Matching node paths, owner/mode/SELinux | Data directory cannot be opened |
| Consistent definitions and message stores | Queue data may fail to load if resource/vhost is absent |
| Full required backup set present | Quorum queues/streams may lack majority |
| Not accidentally connected to another prod cluster | Risk of split-brain/metadata conflict |
| Network/Erlang distribution ports/DNS | Nodes cannot see peers |

**Do not "try downgrading the image"** to boot a backup on restore: disk readability depends on version and feature flags; follow the **supported upgrade/restore path** instead of expecting newer data to run on older RabbitMQ.

### 9.2. What about restoring a single node?

A **single node** with classic queues and a full offline backup can be simpler to recover. However, a **cluster node** also carries metadata membership and message replicas. If surviving peers are healthy, you normally **rejoin/replicate/re-add the member** rather than injecting a stale snapshot into a running cluster.

If the entire cluster was lost, the backup must represent **a consistent state sufficient to rebuild the cluster**. Never attach an old node's data directory to a different cluster and run `join_cluster` to "pull messages back": join/reset operations can wipe node state. If quorum is lost altogether, follow official recovery runbooks with a restorable backup; all destructive actions require approval.

### 9.3. A persistent volume is not an independent backup

Docker named volumes and Kubernetes PVCs preserve bytes across container/Pod recreation, yet **do not create an independent copy elsewhere**. If a cloud admin deletes the PV, the volume corrupts, or the entire AZ is lost, PV data may be gone. Backups must live in an independent failure domain protected against deletion/overwriting.

## 10. Backup retention, security, and artifact verification

Saying a backup "exists" does not prove it **can be restored**. Recommended policy elements:

| Axis | Decisions to establish |
| --- | --- |
| Frequency | Definitions export on change or schedule; data backup per maintenance window |
| Retention | Daily/weekly/monthly, legal hold, minimum business retention |
| Offsite | Copy in a different region/account/storage failure domain |
| Immutability | Object lock/WORM or write-protected snapshots where appropriate |
| Encryption | At-rest, in-transit; KMS keys and key recovery |
| Integrity | Checksums/manifests, verify file sizes, verify all nodes/artifacts |
| Access | Only DR operators/service accounts allowed to read/restore/delete |
| Rotation | Erlang cookie/TLS/AMQP secrets protected and recoverable |
| Testing | Scheduled restore drills measuring RPO/RTO by IDs |
| Monitoring | Last successful backup, artifact age, upload failures, restore-test age |
| Recovery manual | Runbook hosted independently of the broken RabbitMQ system |

### 10.1. The 3-2-1 rule is a baseline, not an RPO guarantee

You can apply **3 copies of data on 2 media types with 1 offsite** (or 3-2-1-1-0 variants per organization). Yet **three copies of a day-old backup** still have a one-day-old recovery point; copy count alone does not reduce RPO.

### 10.2. Verifying checksums and readability

```bash
# Example on a Linux backup host; lab-existing file only.
sha256sum definitions-2026-11-28T0700Z.json

# Verify valid JSON syntax if jq is installed:
jq empty definitions-2026-11-28T0700Z.json
```

A checksum proves the artifact has not changed relative to a trusted manifest; it **does not prove internal DB/queue data consistency**. That is why integrity checks must be paired with **restore drills and end-to-end business verification**.

### 10.3. Storage planning

```text
Backup storage ≈
  retained full backups
  + incremental/snapshot delta blocks
  + definitions exports
  + logs/manifests
  + offsite replicas
  + temporary restore workspace
```

When a three-member RabbitMQ quorum queue writes the same message across multiple PVs, a full-cluster backup encompasses multiple member data dirs; **do not** take `message count × average payload` as exact disk usage, because logs, metadata, indexes, compaction, DLQ, stream segments, and replication factors all add up. Measure actual bytes and backup/copy throughput at peak backlog.

## 11. Warm standby/cross-region DR and async replication risks

A standby cluster reduces time spent provisioning a new broker, yet RabbitMQ Federation, Shovel, and application bridges are **broker-to-broker message transfer** mechanisms—not replacements for consistent synchronization of all data, topology, secrets, and application state.

```mermaid
flowchart LR
  subgraph REG1["Region A"]
    SRC["Orders DB + outbox"] --> PA["Publisher A"]
    PA --> QA[("RabbitMQ A<br/>queues/streams")]
  end
  subgraph REG2["Region B"]
    QB[("Standby RabbitMQ B<br/>topology managed separately")]
    APP["Consumers B<br/>idempotent inbox"]
    QB --> APP
  end
  QA -. "Federation/Shovel/bridge<br/>asynchronous, lag possible" .-> QB
  SRC -. "journal/outbox replay<br/>after failover" .-> QB
```

### 11.1. Distinguish the mechanisms

- **Exchange Federation:** copies published message streams matching downstream bindings asynchronously over WAN. **Does not automatically copy historical messages** predating the link/binding.
- **Queue Federation:** moves messages based on **consumer demand** downstream; not a forced 1:1 mirror of the entire queue.
- **Shovel:** consumes from a source queue and republishes to a destination, typically with `ack-mode=on-confirm`. This **moves** messages across queues, not "copy all for backup" if local consumers share the queue.
- **Custom bridge/outbox:** can transfer schema, journals, audit, and replay via logical event IDs, while the app team manages idempotency and retries.
- **Commercial warm standby replication:** features/guarantees depend on edition and license; do not assume availability in RabbitMQ OSS.

### 11.2. Measuring replication lag and true RPO on standby

```text
producer-confirmed E100 @ 10:00:00
producer-confirmed E101 @ 10:00:01
producer-confirmed E102 @ 10:00:02

DR B verified/replayed through E100
region A lost @ 10:00:03

Replication lag (measured by IDs at outage time):
  E101, E102 not yet confirmed by B
```

Do not use **queue B length** as a lag metric since consumer B may have already read and ACKed messages. Verify **event IDs** in the standby's durable log/queue/inbox or audit trail. If the source outbox resides in a DB inside the lost region, it may also become unavailable; **protect the source of truth outside the blast radius** or accept the RPO.

### 11.3. Cutover/failback requires fencing

To prevent **business split-brain** (both regions accepting writes creating duplicate orders/charges), the runbook must:

1. Identify the **single writer/owner** of the flow, or a multi-writer conflict-resolution protocol.
2. Fence old-region writers before enabling new-region producers/consumers with side effects.
3. Manage DNS/LB/service discovery and secrets/ACLs/TLS in DR.
4. Reconcile last accepted event IDs, standby replicated IDs, and outbox IDs.
5. Replay missing events with the **same event ID**, using inbox dedupe.
6. Monitor catch-up backlog, DLQ, consumer errors, and publish confirms.
7. Fail back only after reconciling both domains and executing a safe traffic-routing decision.

**Never turn on Shovel B→A while Shovel A→B is still running:** this can loop, bounce messages back, or duplicate side effects. Do not switch source regions by editing DNS alone while producers in A continue writing.

## 12. Deriving RPO from backup frequency and execution duration

### 12.1. Backup cadence and worst-case window

Suppose a consistent backup point is taken every **15 minutes**, each backup takes **5 minutes**, and one run fails without its alert being resolved before the next scheduled run:

```text
Schedule: 09:00  09:15  09:30  09:45  10:00
09:30 backup succeeds, data boundary 09:30
09:45 backup fails
Incident at 09:59

Last provable recovery point = 09:30
Observed potential data age = 29 minutes
```

If the RPO objective is 15 minutes, it **fails**, even though the job is configured to "run every 15 minutes". Backup completion time is not automatically the data's time boundary. Without writers quiesced, even a "successful" backup may not be consistent.

### 12.2. Frequency alone cannot guarantee zero data loss

For a queue:

- A consumer can ACK a processed message **after** the snapshot, leaving the old message in the snapshot and causing duplicates on restore.
- A producer can publish/confirm **after** the snapshot, leaving the message absent from the old snapshot.
- A cold cluster backup requires pausing writes; maintenance windows affect availability.
- Asynchronous replication can lag when WAN links drop.
- External event sources may have committed and allow replay, lowering **business data loss** relative to "broker snapshot age".

Therefore, clearly separate **backup-point RPO**, **standby replication-lag RPO**, and **application logical-event RPO**. Never combine them arbitrarily into a "general RPO" without a clear contract.

### 12.3. Alerting on stale backups

Example hypothetical policy:

| Monitor | Illustrative trigger | Action |
| --- | --- | --- |
| `backup_last_success_age_seconds` | > 20 minutes on a 15-minute policy | Alert job/backup storage |
| `backup_artifact_integrity_failures_total` | > 0 | Quarantine corrupt artifact |
| `backup_nodes_covered` | < expected nodes | Backup set incomplete |
| `backup_offsite_copy_lag_seconds` | > 10 minutes | Investigate network/replication |
| `restore_drill_last_success_age_days` | > 30 days | Schedule/escalate drill |
| `outbox_oldest_unsent_age_seconds` | > business target | Event replay risk rising |

These are **suggested metric names instrumented by backup/app systems**, not default RabbitMQ metrics. Thresholds are illustrative; derive them from RPO/RTO with safety margins, detection time, consecutive failures, and retention.

## 13. Runbook A — Restoring topology from definitions JSON

**When to use:** A new broker lacks topology or config was accidentally deleted, while **message payloads will be recovered separately or loss is accepted within RPO**. This can be very fast, yet restores definitions only.

### 13.1. Before importing

1. Declare the incident; appoint an **Incident Commander** and go/no-go owner.
2. Identify scope: single queue, single vhost, or whole broker; are message stores/cluster peers still healthy?
3. Block any **automation that auto-declares wrong queue types** and writers that could alter topology.
4. Select the definitions artifact by timestamp; verify checksum, encryption/key access, and RabbitMQ compatibility.
5. Audit users, permissions, password hashes, TLS/secret rotation, and plugin-dependent resources.
6. Restore onto an **isolated staging or DR broker**; never import straight into live production with data before analyzing drift.

### 13.2. Executing in the DR lab

```bash
# Verify broker has started:
rabbitmq-diagnostics status

# File copied securely by operator to the DR node:
rabbitmqctl import_definitions \
  /srv/dr/definitions-tested.json

# Reconcile resources after import:
rabbitmqctl list_vhosts
rabbitmqctl list_exchanges -p dr_lab name type durable
rabbitmqctl list_queues -p dr_lab name type durable arguments
rabbitmqctl list_bindings -p dr_lab
rabbitmqctl list_policies -p dr_lab
```

For example, `dr_lab` is a test vhost, and the definitions artifact must **include or be carefully adapted for this vhost**. Never change vhost names in JSON using blind find-and-replace; that can corrupt bindings, permissions, and runtime parameters.

### 13.3. Verifying results

- Service accounts log in using **DR-environment credentials**, without reusing production secrets carelessly.
- Producer publishes `mandatory=true` to the exchange, verifying **publisher confirm ACK and zero `basic.return`**.
- Consumer reads from the queue with matching type/binding and ACKs after processing.
- TTL/DLX policies, queue lengths, user permissions, and quorum placement are correct.
- **Do not declare old messages recovered** without disk restore or per-ID replay.

**Stop condition:** If import causes queue-type mismatches or wrong bindings, halt before allowing real client traffic; never mutate queue types in place by editing JSON. Write a migration or create a separate namespace/queue per runbook.

## 14. Runbook B — Restoring a cluster-wide cold backup

**Scope:** Backup taken **when all relevant RabbitMQ nodes were stopped with zero writes**, containing each node's data directory at the same data boundary alongside metadata inventories. This is a **high-operational-risk** procedure executed only via a rehearsed runbook by operators.

### 14.1. Recommended recovery sequence

```mermaid
flowchart TD
    START["Incident declared, writers fenced"] --> SET["Select compatible backup set<br/>checksum + matching node names"]
    SET --> ISOLATE["Isolate DR environment<br/>never connect to old production"]
    ISOLATE --> PREP["Provision nodes/PVs<br/>same RabbitMQ/OTP versions"]
    PREP --> DATA["Restore per-node data dirs<br/>to corresponding nodenames"]
    DATA --> PERM["Check owner, permissions,<br/>cookie, DNS, config"]
    PERM --> BOOT["Boot RabbitMQ nodes<br/>per supported cluster runbook"]
    BOOT --> HEALTH{"All required quorum queues healthy?"}
    HEALTH -->|"No"| STOP["STOP / investigate<br/>do not reset or wipe PVCs"]
    HEALTH -->|"Yes"| TOPO["Check vhosts, users,<br/>bindings, policies, messages"]
    TOPO --> APP["Start client canary<br/>publisher confirms + consumer commits"]
    APP --> RECON["Reconcile accepted IDs / replay<br/>and deduplicate"]
    RECON --> ROUTE["Gradual client traffic cutover"]
    ROUTE --> DONE["Record actual RPO/RTO<br/>and backlog completion"]
```

**Technical warning:** There is no standard `rabbitmqctl restore_all` command capable of restoring an entire cluster/quorum queue from arbitrary snapshots. Recovery is an infrastructure procedure: restoring **exact bytes** onto **exact node identities**, ensuring metadata/queue membership, version, and cluster connectivity before accepting writes.

### 14.2. Actions strictly forbidden

- Never attach volume `rabbit@rmq1` to a node booted as `rabbit@rmq-new`.
- Never copy `quorum/` message stores from one node to multiple nodes to "manually replicate".
- Never restore one node from 09:00 and another from 10:00 without consistency analysis.
- Never run `join_cluster`/`reset` on an old node holding data before understanding its impact on the data directory.
- Never join a DR cluster holding an old backup into a **live production cluster** hoping metadata merges automatically.
- Never try `force_boot`, `force_reset`, `force_delete`, or forgetting a cluster member as a default step.
- Never delete old snapshots/PVCs until restore verification, event ID audits, RPO/RTO checks, and retention/disposal approvals finish.

### 14.3. Quorum queue membership after restore

A three-member quorum queue can operate with a **2/3 majority** healthy. However:

- Restore does not replace checking **leader election, queue availability, and committed logs**.
- If majority is lost and the surviving copy is stale, never "force a leader" to accept writes; that violates safety.
- Post-boot replication catch-up consumes CPU/network/disk.
- A cluster node may boot while a specific queue still lacks quorum; `cluster_status` alone is insufficient.

Check:

```bash
# Observation-only commands on DR test node:
rabbitmqctl cluster_status
rabbitmq-diagnostics alarms

# Quorum queue with real name in vhost dr_lab:
rabbitmq-queues quorum_status --vhost dr_lab orders.billing
```

Never substitute "container healthy" checks for queue majority checks. If the cluster holds classic queues, identify which node owns the messages since classic queues **do not automatically replicate across nodes** in RabbitMQ 4.x.

### 14.4. Restoring data and definitions consistently

When restoring a **full node data directory**, it already contains definitions and messages from the backup state; importing JSON beforehand is typically unnecessary. If restoring **only** message stores, RabbitMQ requires definitions/vhosts/queues to exist on the target before booting; data for unknown vhosts/queues **may fail to load or be dropped**.

Never mix **the latest definitions export** with **an old message snapshot** "for convenience" without reconciling queue IDs, bindings, and membership. RabbitMQ's backup guide states explicitly that message stores depend on matching definitions. <https://www.rabbitmq.com/docs/backup>

## 15. Runbook C — Recovering business flows via outbox and replay

In many microservices systems, the way to achieve low RPO for **business events** is storing the **origin event inside the same transaction as the business change**:

```text
Orders DB transaction:
  INSERT INTO orders(order_id, state) VALUES ('O-101', 'CREATED');
  INSERT INTO outbox(event_id, aggregate_id, payload, state)
  VALUES ('E-101', 'O-101', '{...}', 'PENDING');
  COMMIT;

Outbox relay:
  read E-101 -> RabbitMQ publish persistent
  await publisher confirm and verify routing
  mark E-101 as published (in DB)

Consumer Billing:
  begin DB transaction
  INSERT INTO inbox(consumer_name, event_id) ... unique constraint
  apply billing side effect if first time
  COMMIT DB
  basicAck RabbitMQ delivery
```

This is an **algorithmic diagram**, not an atomic SQL transaction spanning RabbitMQ and a database. No automatic distributed atomic transaction bridges RabbitMQ ACKs and DB commits. A message may be resent if the relay crashes after confirm yet before `mark published`, or if the consumer crashes after commit before ACK. **Inbox unique keys** guard against duplicate side effects.

### 15.1. Replay by watermark, not just date/time

1. Fence old-region writes or mark clear ownership so two active writers never coexist.
2. Recover the source outbox DB via backup/PITR meeting target RPO.
3. Extract committed `event_id` sets from the **source of truth** across the incident window, preserving causal/aggregate order if required.
4. Diff against IDs committed by consumer B (inbox) or durable DR journal.
5. Republish missing IDs via the producer **keeping the exact original eventId** and matching schema version.
6. Record counts of replayed, confirmed, returned, nacked, unknown, and downstream processed events.
7. Verify consumer DB unique constraints, DLQ/quarantine, and downstream dependencies did not duplicate side effects.

**Why not rely solely on a RabbitMQ-assigned `messageId`?** RabbitMQ does not automatically assign a global logical ID to every publish. Applications must set a **stable** `eventId`, typically in the payload and/or `BasicProperties.messageId`, distinct from AMQP delivery tags or confirm sequences (which are channel-scoped).

### 15.2. Identifying duplicates and gaps

Suppose the source outbox holds IDs `E101..E110`, while the consumer inbox committed `E101..E105, E108`:

```text
Source committed:
  E101 E102 E103 E104 E105 E106 E107 E108 E109 E110

Consumer committed in DR:
  E101 E102 E103 E104 E105 E108

Missing business IDs to replay:
  E106 E107 E109 E110
```

If the producer resends `E108` during retry, the consumer inbox recognizes the duplicate and **skips applying the side effect a second time**. For messages ordered by `aggregateId`, inspect `aggregateVersion` or partitioning strategies; **do not replay dependent updates out of order**.

### 15.3. Outbox RPO depends on its underlying storage

An outbox supports near-zero RPO only if its database is **replicated/backed up outside the failure domain** at a matching guarantee. If the orders DB and RabbitMQ live in a single AZ, losing that AZ can destroy both **the event source** and the broker, leaving nothing to replay. Never claim "we have an outbox so RPO=0 always" without drilling DB loss and verifying point-in-time recovery.

## 16. Measuring RPO by event IDs: empirical method

Choose **a single logical event acceptance boundary**. For example: **source DB committed the outbox event** is the acceptance point, not an in-process `convertAndSend` call. If a workflow lacks an outbox, you may use **publisher confirm ACK, non-returned, and matching the routing contract** as the broker-accepted mark, explicitly stating its scope.

### 16.1. Practical measurement formulas

```text
AcceptedSet = {eventIds that crossed the acceptance boundary before outage}
RecoveredSet = {eventIds present in restored/replayable store or business inbox}
LostSet = AcceptedSet - RecoveredSet - AllowedExpiredOrDiscardedSet

Measured logical loss count = size(LostSet)

Recovery point time =
  timestamp of the continuous guarantee point before outage
  such that every accepted event up to that point
  has a verified recovery path

Measured time-window loss =
  incident_start_time - recovery_point_time
```

**ID sets with gaps** invalidate "last ID/last timestamp" shortcuts: if E105 and E110 exist yet E107 is missing, citing E110 to claim RPO=0 is wrong. Detect **missing IDs** and account for events governed by business-approved TTL/policies.

### 16.2. Determining whether an event is recoverable

| Evidence state | Counts as recoverable? | Notes |
| --- | --- | --- |
| Message still in DR queue, ID readable | Yes, while queue stays healthy | May later expire by TTL or be ACKed |
| Message committed in consumer DB, ID in inbox | **Yes** | Business side effect already occurred |
| Durable source outbox can replay ID | **Yes** if source DB survived disaster and is replayable | RTO includes replay duration |
| Only producer log says "sent" | **Insufficient** | Does not prove broker accepted |
| Only queue counter increased | **Insufficient** | Does not verify logical IDs |
| Only definitions JSON exists | **No** for message payloads | Restores topology only |
| Publisher confirm ACK yet mandatory return | **No** under contract requiring destination queue delivery | Broker handled publish yet message was unroutable |

### 16.3. Measuring RTO from the same incident timeline

```text
Incident start      = 2026-11-28T10:00:00Z
Business recovered  = 2026-11-28T10:18:42Z

Measured RTO        = 18 minutes 42 seconds

Last provably recoverable point = 09:58:50Z
Measured time-window RPO         = 1 minute 10 seconds

Target RTO <= 20 minutes -> PASS
Target RPO <= 1 minute   -> FAIL
```

These are **hypothetical illustrative numbers**. Real drills require **log timestamps and event manifests** as evidence, never filling expected numbers into measured columns. For time-window RPO, synchronize UTC clocks and track unresolved events; if ID verification is incomplete, record **INCONCLUSIVE**, never default to PASS.

## 17. Java Client DR probe: generating ID-tagged data and verifying post-restore

A useful RPO/RTO exercise needs **countable, non-PII data**, publisher confirms, and a trail independent of the damaged RabbitMQ instance. Use a **dedicated lab queue** `dr.probe.queue` and event IDs formatted like `dr-run-01-000001`. The Java snippet below implements two commands:

- `publish 10 dr-run-01`: declares a durable queue, sends 10 persistent messages, and awaits publisher confirm per message.
- `verify 10 dr-run-01`: reads the lab queue using manual ack, verifies the **exact ID set**, and prints missing or duplicate IDs.

**Code scope:** Java 17+, `com.rabbitmq:amqp-client` dependency. Example uses a **single-node classic durable queue** to test offline restores on a separate volume. To test a three-node quorum queue, **declare the quorum queue with proper type and three members beforehand**, without changing an existing queue's type under the same name. In real tests, store the accepted-ID manifest on an **independent monitoring host/DB**, never only in stdout on the broker about to fail.

```java
package example.rabbitmq.dr;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DrProbe {
    private static final String QUEUE = "dr.probe.queue";

    private static String requireUri() {
        String uri = System.getenv("DR_LAB_AMQP_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Set DR_LAB_AMQP_URI");
        }
        return uri;
    }

    private static String id(String runId, int ordinal) {
        return "%s-%06d".formatted(runId, ordinal);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: publish|verify COUNT RUN_ID");
        }
        String operation = args[0];
        int count = Integer.parseInt(args[1]);
        String runId = args[2];
        if (count < 1 || count > 10000 || runId.isBlank()) {
            throw new IllegalArgumentException("Invalid lab parameters");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(requireUri());
        try (Connection connection =
                     factory.newConnection("dr-probe-" + operation);
             Channel channel = connection.createChannel()) {
            // Lab single-node classic durable queue; do not alter
            // existing queue types on production/quorum clusters.
            channel.queueDeclare(QUEUE, true, false, false, null);

            if ("publish".equals(operation)) {
                publish(channel, count, runId);
            } else if ("verify".equals(operation)) {
                verify(channel, count, runId);
            } else {
                throw new IllegalArgumentException("Unknown operation");
            }
        }
    }

    private static void publish(Channel ch, int count, String runId)
            throws Exception {
        ch.confirmSelect();
        AtomicBoolean returned = new AtomicBoolean();
        ch.addReturnListener((replyCode, replyText, exchange,
                routingKey, properties, body) -> returned.set(true));

        for (int i = 1; i <= count; i++) {
            String eventId = id(runId, i);
            byte[] payload =
                    ("{\"eventId\":\"" + eventId + "\"}")
                    .getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .contentType("application/json")
                            .deliveryMode(2)
                            .build();

            returned.set(false); // one outstanding publish at a time
            ch.basicPublish("", QUEUE, true, props, payload);
            ch.waitForConfirmsOrDie(5_000);
            if (returned.get()) {
                throw new IllegalStateException(
                        "Unroutable event: " + eventId);
            }
            // Outside the broker, persist this acceptance record in a durable manifest.
            System.out.printf(
                    "ACCEPTED eventId=%s confirmedAt=%s%n",
                    eventId, Instant.now().toString());
        }
    }

    private static void verify(Channel ch, int count, String runId)
            throws Exception {
        Set<String> expected = new HashSet<>();
        for (int i = 1; i <= count; i++) {
            expected.add(id(runId, i));
        }

        Set<String> observed = new HashSet<>();
        int duplicateCount = 0;
        while (true) {
            GetResponse delivery = ch.basicGet(QUEUE, false);
            if (delivery == null) {
                break;
            }
            long tag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProps().getMessageId();
            if (!expected.contains(eventId)) {
                // Preserve foreign messages; never delete non-lab data.
                ch.basicNack(tag, false, true);
                throw new IllegalStateException(
                        "Unexpected event: " + eventId);
            }
            if (!observed.add(eventId)) {
                duplicateCount++;
            }
            ch.basicAck(tag, false); // LAB: ID checked, allow draining.
        }

        expected.removeAll(observed);
        System.out.println("RECOVERED_UNIQUE=" + observed.size());
        System.out.println("DUPLICATES=" + duplicateCount);
        System.out.println("MISSING_IDS=" + expected);

        if (!expected.isEmpty() || duplicateCount != 0) {
            throw new IllegalStateException("DR probe mismatch");
        }
    }
}
```

### 17.1. Two technical notes on the code

1. The code **ACKs messages in the test queue during verification**, making it a **destructive check**, not a way to audit a production queue. Never run `verify` against a queue holding real data. In production, use a **separate consumer/audit sink** or copy/replay into an isolated recovery queue.
2. The code checks all IDs in **one sequential batch** and does not handle timeouts, publisher recovery, multi-producer ordering, connection churn, or business outbox logic. It is an **educational probe**, not a backup service. For RabbitMQ quorum queues, publisher confirm semantics depend on majority and tests must verify membership.

### 17.2. Drill sequence with the code

```bash
# On the Java client host connecting to RabbitMQ LAB:
export DR_LAB_AMQP_URI='amqp://lab_user:LAB_ONLY_SECRET@127.0.0.1:5672/dr_lab'

# Compile with a Java project having the matching amqp-client dependency:
java example.rabbitmq.dr.DrProbe publish 10 dr-run-01

# Save accepted eventIds/timestamps in an audit store OUTSIDE the broker.
# After backup/recreate/restore per lab runbook:
java example.rabbitmq.dr.DrProbe verify 10 dr-run-01
```

The two `java example.rabbitmq.dr.DrProbe ...` lines illustrate **invoking a pre-compiled class with a valid classpath**, not running raw `.java` source without dependencies. In practice, you can invoke via Maven/Gradle tasks or a pre-built JAR, without modifying repository build files here.

### 17.3. Variant for measuring nonzero RPO

To test **restoring a stale snapshot**:

1. Send batch `dr-run-01` and confirm all IDs.
2. Stop the broker to take a cold backup, then restart it.
3. Send batch `dr-run-02` and confirm all IDs.
4. Simulate **total loss of the test cluster** and restore **only** the step-2 cold backup into an independent DR lab (without deleting the original).
5. Verify `dr-run-01` survives; `dr-run-02` **is absent from the snapshot**, so without a protected outbox/journal those are **logical events unrecoverable by that backup alone**.
6. If an outbox exists and replays `dr-run-02`, verify all IDs post-replay and measure elapsed RTO **including replay duration**.

**Do not call this real message loss** if it is a simulated snapshot rollback: the goal is demonstrating the difference between **backup-point RPO** and **logical-event RPO** with replay.

## 18. Verifying end-to-end RTO with canaries and milestones

### 18.1. Record clock milestones consistently

At minimum, record:

| Milestone | Definition | Source of evidence |
| --- | --- | --- |
| `T0` | Protected functionality outage begins | Synthetic client/SLI, incident logs |
| `T_detect` | Alert actually fires | Alertmanager/on-call system |
| `T_ack` | Incident acknowledged by human responder | Paging log |
| `T_restore_begin` | Recovery starts | Runbook audit |
| `T_broker_up` | Broker process/node/cluster boots successfully | Diagnostics, kube events |
| `T_quorum_ready` | In-scope queues have majority/leaders | `quorum_status`, queue metrics |
| `T_publish_ok` | Canary publisher confirm + routing succeed | Publisher logs, event ID |
| `T_consume_ok` | Canary consumer processes and commits business DB | Inbox/business audit |
| `T_business_ready` | Live traffic SLI reaches minimum threshold over defined window | SLO dashboard |
| `T_backlog_caught_up` | Backlog/drain lag returns to target | Queue depth + event age |

```text
RTO_service = T_business_ready - T0
RTO_catch_up = T_backlog_caught_up - T0

Detection_delay = T_detect - T0
Human_response_delay = T_ack - T_detect
Validation_delay = T_business_ready - T_broker_up
```

### 18.2. Probes must test "the real path", not just ping

A canary publishing to a simple `healthcheck` queue may succeed even while `orders.billing` lacks quorum. For critical flows, build a canary **close to the real routing/business path** without real-world side effects:

- Matching exchange, routing key, queue type, and vhost.
- Publisher `mandatory=true`, correlated publisher confirms/returns.
- Consumer uses manual ACK and writes a **test receipt** in the DR database.
- Payload carries `isTest=true` or routes to a protected test tenant/sandbox.
- If the queue requires a 3-member quorum, verify each queue's membership; generic checks do not suffice.
- Never let a canary charge real money, send real emails, or mutate production inventory.

**Mark business-ready only** when the probe verifies **publish, route, consume, commit**, and real traffic metrics clear the agreed measurement window. If the broker is up yet consumers fail TLS or the DB is broken, the RTO clock is still ticking.

### 18.3. Separate service recovery time from backlog catch-up time

Suppose a 20-minute outage accumulates a 120,000-event backlog. Once the broker recovers:

```text
New arrival rate λ = 1000 events/s
Consumer service rate μ = 1400 events/s
Net drain rate      = 400 events/s

Estimated drain time = 120000 / 400 = 300 s = 5 minutes
```

This is an **ideal estimate** assuming no retries, DLQ, fan-out, competing backlogs, consumer contention, or rate shifts. If the business requires **no event older than 10 minutes**, measure **oldest event age** and backlog clearance as a separate SLO. Restoring RabbitMQ connectivity does not make a backlog vanish instantly.

### 18.4. Defining PASS/FAIL/INCONCLUSIVE

| Outcome | When to assign |
| --- | --- |
| **PASS** | Sufficient artifacts/evidence; logical loss and RTO within objectives; zero safety violations |
| **FAIL** | Accepted events missing beyond allowance, RTO exceeds objective, or business correctness violated |
| **INCONCLUSIVE** | Missing logs/clock sync, unknown acceptance boundary, probe bypassed real flow, missing membership data |
| **ABORTED_SAFETY** | Action risked corrupting data/exceeding fault budget; drill halted |

Never turn `INCONCLUSIVE` into `PASS` simply because the broker reported "Running". `INCONCLUSIVE` is a valuable outcome: it reveals **telemetry is insufficient to prove DR objectives**.

## 19. Special considerations by queue type and message lifecycle

### 19.1. Classic queues

- Classic queues can be durable with persistent messages and publisher confirms, yet RabbitMQ 4.x has no legacy **classic mirrored queues**.
- When a classic queue stores data on a single node, permanent loss of that volume/node can lose its backlog even if two peer nodes remain.
- Restoring from an old snapshot can make previously ACKed messages reappear, requiring downstream idempotency.

### 19.2. Quorum queues

- Quorum queues use Raft replication; publisher confirm indicates acceptance by a majority of members, offering higher data safety **as long as the majority is not permanently lost** compared to single-member classic queues.
- Quorum queues still become unavailable upon majority loss, and **replication does not replace point-in-time backups**.
- After restore/failover, verify each queue has a leader/majority rather than just checking three Pods Running.
- With dead-letter workers or delivery limits, reconcile messages moved to DLQ, expired/rejected, and business outcomes.

### 19.3. RabbitMQ Streams

- A stream is an **append-only log** with retention by `max-age`/`max-length-bytes`; old messages age out, so **never use stream retention as an infinite backup**.
- Offset tracking/consumer progress and replay must be coordinated with consumer group/application state. An old backup can desynchronize offsets and logs from the downstream DB.
- Stream replication protects against minority member failures, not cluster-wide deletion or misconfigured retention.
- Native stream protocols and AMQP 0-9-1 have different semantics; use the proper client when testing replay.

### 19.4. TTL, DLX, retries, and "allowed-to-expire" messages

If a business event is defined by the business as **expiring after 24 hours**, its removal by TTL after 48 hours should not count as contract-violating data loss. However, this **must be declared upfront in the RPO contract** with timestamp evidence.

```text
AcceptedSet
    - RecoveredSet
    - ExplicitlyAllowedExpiredSet
    = UnexpectedMissingSet
```

Do not lump DLQ messages into `LostSet` if they remain intact with a quarantine/replay procedure. Conversely, a dead-lettered message **dropped by DLQ overflow/TTL** can become unrecoverable. Inventory sources, main queues, retry queues, DLQs, streams, and business inboxes before concluding.

## 20. Observability for backup, restore, and DR processes

A good RabbitMQ dashboard tracks queue depth, confirms, consumer acknowledgements, and memory/disk alarms. Managing RPO/RTO additionally requires metrics from the **backup scheduler**, **offsite storage**, **application outbox**, **standby replication**, and **restore drills**.

### 20.1. Metric groups and data sources

| Logical metric | Source | Purpose |
| --- | --- | --- |
| `dr_backup_success_timestamp_seconds` | Backup controller, post artifact verification | Know most recent successful backup |
| `dr_backup_duration_seconds` | Backup job | Forecast duration within maintenance window |
| `dr_backup_verified_nodes` | Backup manifest validation | Verify all node data dirs were backed up |
| `dr_backup_integrity_errors_total` | Checksum/decryption validation | Detect corrupt artifacts |
| `dr_offsite_replication_lag_seconds` | Object replication/storage system | Detect delayed offsite copies |
| `dr_restore_last_success_timestamp_seconds` | DR drill runner/manual audit | Track time since last drill |
| `dr_restore_duration_seconds` | Incident record | Component RTOs |
| `dr_replay_pending_events` | Outbox controller | Number of logical events awaiting resend |
| `dr_oldest_unreplayed_event_age_seconds` | Outbox/events journal | Estimate replay lag |
| `dr_missing_event_ids` | Reconciliation job | Gap between accepted and recoverable |
| `dr_standby_last_verified_event_age_seconds` | Standby audit receiver | Logical ID lag |
| `dr_canary_business_commit_success_total` | Consumer DB/SLI | Proof business is restored |

These are **suggested meter names**, not built-in RabbitMQ series. When emitting via Micrometer/Prometheus, use low-cardinality labels like `environment`, `cluster`, `flow`, `outcome`. **Never put eventId** or rapidly changing checksums into Prometheus labels.

### 20.2. Minimum DR dashboard

1. **Last successful backup age + verification age**, separating definitions from message-store backups.
2. **Backup coverage:** reconciled node counts, queue types, vhosts, and offsite copies.
3. **Cluster/quorum health:** running members, partitions, queue leaders, replica placement.
4. **Replication lag and outbox backlog:** age of events not yet in standby, missing IDs.
5. **RTO drill timeline:** detect, response, infrastructure, broker, business ready, backlog caught up.
6. **RPO drill report:** accepted/recovered/duplicate/missing IDs per logical flow.
7. **Storage security/integrity:** backup encryption, checksums, immutable retention, KMS availability.
8. **Alert ownership:** who gets paged when RPO protection lapses.

"Backup job last run = succeeded" alone is insufficient: if all artifacts sit **on the same disk as RabbitMQ**, losing that disk loses both production and backups. You need **verifiable offsite availability**.

### 20.3. Monitoring from RabbitMQ/cluster

```bash
# RabbitMQ DR lab; observation commands, do not mutate cluster:
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmqctl cluster_status
rabbitmqctl list_queues -p dr_lab \
  name type messages_ready messages_unacknowledged consumers

# Quorum queue within drill scope:
rabbitmq-queues quorum_status --vhost dr_lab orders.billing
```

With Docker/Kubernetes, also collect **volume/PVC status, disk capacity, node/PV AZ, Pod restart counts, storage latency, and backup storage errors**. Never let a "green" broker mask backups that have been broken for a month.

### 20.4. Alert thresholds must derive from RPO/RTO

Suppose backup-point RPO ≤ 15 minutes and backups run every 5 minutes. You can alert when **last verified point** is older than 10 minutes to leave mitigation time before breaching 15 minutes; this is illustrative because you must also factor in job duration, upload lag, detection/response, and failure budgets.

**Sensible composite alert:** `backup_age > threshold` **or** `offsite_copy_missing` **or** `integrity verification failed`. When backups are untrustworthy, operations have **lost RPO protection** even while RabbitMQ publishers look healthy.

## 21. RPO/RTO drill plan: seven scenarios

**Practice conditions:** Use only an authorized RabbitMQ lab/DR staging environment—never real payment/notification systems. Before any potentially destructive drill, verify isolated networking, proper backups, recovery points, approvers, and abort criteria. Never run `reset`/delete PVC without clear purpose and data protection.

### Lab A — Export/import definitions **without messages**

1. Create vhost `dr_lab`, exchange `lab.events`, queue `lab.notifications`, binding `events.#`.
2. Publish a batch of persistent messages with publisher confirms; save accepted IDs outside the broker.
3. Export definitions via `rabbitmqctl export_definitions`; verify checksum and resource inventory contents.
4. Provision a **brand-new DR lab broker** and import the JSON definitions into it.
5. Verify vhost/exchange/queue/binding exist, yet **the queue holds zero old messages**.
6. Record result: topology recovery PASS, message RPO **unprovable** from definitions alone.

**Question:** If RTO only requires the broker to accept new messages, might importing definitions suffice? If RPO requires recovering all unprocessed events, what else is needed?

### Lab B — Cold backup one node and restore with same nodename

1. Create a single-node RabbitMQ container with a named volume, fixed nodename, and vhost `dr_lab`.
2. Run `DrProbe publish 10 dr-run-01`, saving the manifest outside the broker.
3. Stop writes/consumers and gracefully stop the RabbitMQ node.
4. Use a **stopped-node snapshot/copy mechanism** to create an independent backup of the data directory. Record mount source, nodename, checksum, and version.
5. Restart the old node if needed; run the **restore drill in a separate lab clone** without overwriting the original volume.
6. Create a DR container with the **exact same nodename**, restored data dir/volume, and compatible version.
7. Run `DrProbe verify 10 dr-run-01`, compare against the manifest, and measure elapsed time from start to business-ready.

**Pass criteria:** Do not stop at seeing the container Running—verify **10 unique eventIds** were read post-restore with zero unexpected missing or duplicate IDs.

### Lab C — Stale snapshot and outbox replay

1. Use batch `dr-run-01` and take a cold backup.
2. Start the broker again, publish batch `dr-run-02`, and record accepted IDs in an **outbox test database** outside the broker.
3. Restore the old backup into the DR lab: only `dr-run-01` appears.
4. Run an external replay tool for `dr-run-02` against the DR broker keeping original logical IDs.
5. Have the consumer use an inbox unique constraint and verify each ID commits **exactly once** despite duplicate publishes.
6. Measure both **snapshot-point RPO** (older than failure time) and **logical-event loss** post-replay (potentially 0), plus added replay RTO.

**Pass criteria:** Never assume an old snapshot carries batch two; explain how an outbox changes the business RPO outcome.

### Lab D — Stop one quorum node **without** restoring backup

1. Create a three-node RabbitMQ cluster on three separate volumes; verify quorum queue `lab.orders.qq` has 3 members.
2. Send persistent messages with confirms and save accepted IDs.
3. Stop one follower in the lab; verify the queue keeps 2/3 and publishers/consumers recover upon reconnect.
4. Bring the node back, wait for catch-up, and verify all members healthy.
5. Repeat in a controlled leader failover, measuring publisher confirm p99, UNKNOWN/timeouts, and service RTO.
6. **Do not restore a snapshot** when quorum holds and the cluster can self-heal.

**Pass criteria:** Distinguish HA recovery without backup from full DR on majority loss.

### Lab E — Simulated region loss and failover to standby

1. Start two **independent** RabbitMQ clusters A/B, each with its own users/definitions.
2. Configure exchange federation or a properly designed bridge/outbox replay; avoid running unplanned duplicate routes simultaneously.
3. Send event IDs from A; measure arrival time at B and replication lag.
4. Simulate A becoming unreachable in the lab; **fence producer A**.
5. Switch test publisher/consumer traffic to B and replay missing IDs from a safe source where available.
6. Measure event gap, business RTO, lag, and backlog drain.
7. Perform a **controlled failback** after reconciliation, never running two active writers concurrently.

**Pass criteria:** Prove the standby actually carries needed messages/routing; never claim RPO=0 simply because the federation link showed "running".

### Lab F — Mismatched/wrong-version definitions restore and handling INCONCLUSIVE

1. Prepare a definitions JSON in staging and a DR broker with differing topology.
2. Run validation/diff before importing; detect a queue type mismatch or missing plugin for a policy.
3. **Halt the risky import** per stop condition; never reset queues just to force the test to PASS.
4. Provision a **new** DR broker with matching version/plugins and import verified definitions.
5. Record the GO/NO-GO decision, remediation duration, and RTO impact.

**Pass criteria:** Know when to assign **ABORTED_SAFETY** or **INCONCLUSIVE** if evidence/compatibility is lacking, instead of mutating live data to make KPIs look good.

### Lab G — Tabletop rescue exercise and incident clock

1. Assign teams for monitoring, on-call, backup/storage, and application ownership.
2. Simulate an outage at `T0=10:00:00Z`; preserve T0 even if the alert was delayed.
3. Issue the scenario: "definitions file intact, message-store backup missing one node, source outbox replayable".
4. Have teams choose **replay/outbox vs. restore** by risk, with approvals and stop conditions.
5. Record `T_detect`, `T_ack`, `T_broker_up`, `T_business_ready`, and `T_backlog_caught_up`.
6. Compute measured RPO/RTO from evidence; if the manifest lacks IDs, mark **INCONCLUSIVE**.
7. Finalize postmortem action items with owners and deadlines.

**Pass criteria:** Evidence-backed DR report that never uses Pod Running as the final RTO mark while business flows remain broken.

## 22. Post-recovery acceptance matrix

A "PASS" restore must prove **the exact committed scope**. Use this table during drills:

| Area | Acceptance condition | Evidence source |
| --- | --- | --- |
| Artifact | Backup matches ID, checksum, version, all nodes | Backup manifest/storage logs |
| Secrets | Cookie/AMQP credentials/TLS/certs match DR environment | Secret store audit |
| Node identity | Nodenames preserved, no unintended blank DB initialization | `rabbitmq-diagnostics status` |
| Cluster membership | Required nodes online, no unexpected partitions | `cluster_status` |
| Queue availability | All critical queues have quorum/leaders | `quorum_status` |
| Topology | Vhosts, exchanges, bindings, queue types, policies match | Definitions diff |
| Publisher | Confirm ACK and zero returns per routing contract | Java/Spring metrics |
| Consumer | Manual ACK after business DB commit | Consumer/inbox audit |
| Logical data | Missing IDs within allowance, duplicates deduplicated | Reconciliation manifest |
| RPO | Measured <= objective per accepted boundary | ID/time report |
| RTO | Business-ready time - outage time <= objective | Incident timeline |
| Backlog | Drain time and oldest message age within SLO | Queue/app metrics |
| Security | DR endpoint isolation, least privilege, full audit | Network/RBAC review |
| Failback | Fencing/traffic ownership enforced, no loops | Cutover checklist |

**Go/no-go:** If a critical queue lacks quorum, user permissions are wrong, or canary returns rise, do not route production traffic to DR even if definitions import reported success. For payment flows, **unknown outcomes** and **duplicate effects** must be resolved via business reconciliation, never masked by clearing queues.

### 22.1. DR rehearsal report template

```text
Exercise ID: DR-2026-11-28-LAB
Scope: orders.created / orders.billing quorum queue
Scenario: full primary RabbitMQ loss + outbox replay

RPO objective: <= 5 minutes, zero unrecoverable accepted events
RTO objective: <= 30 minutes to business-ready
Catch-up SLO: <= 45 minutes

Outage start (UTC): ...
Detect/ack/restore start: ...
Cluster healthy: ...
Critical queue quorum ready: ...
Publish + business consume healthy: ...
Backlog caught up: ...

Accepted IDs count: ...
Restored durable IDs count: ...
Replayable IDs count: ...
Recovered unique IDs count: ...
Unexpected missing IDs: ...
Duplicate physical deliveries: ...
Duplicate business side effects: ...

Backup/definitions IDs: ...
RabbitMQ/OTP versions: ...
Node names and PVC/volume mapping: ...
Checksum and KMS key reference: ...

Measured RPO: ...
Measured RTO: ...
Measured catch-up time: ...
Result: PASS | FAIL | INCONCLUSIVE | ABORTED_SAFETY
Evidence links: ...
Incident Commander and approvers: ...
Lessons learned and owner actions: ...
```

Never report objectives as observed data. Every `...` must be filled from logs/metrics/runbook audits; if critical data could not be collected, record **UNKNOWN/INCONCLUSIVE** instead of guessing.

## 23. Accountable roles, response flow, and stop conditions

A DR plan without clear owners stalls RTO within the first minute: operators do not know who may fence producers, who holds backup keys, who controls DNS, or who verifies processed business events.

### 23.1. Minimum responsibility table

| Role | Decision/task | Evidence |
| --- | --- | --- |
| **Incident Commander** | Defines scope, priorities, approves cutover/abort | Incident log, timestamps |
| **RabbitMQ operator** | Node/cluster health, quorum, configuration/restore | CLI output, versions, queue inventory |
| **Storage/backup owner** | Selects backup set, checksum, KMS, mount/PVC restore | Backup manifest and integrity report |
| **App producer owner** | Writer fencing, outbox watermark, safe replay | Accepted event IDs, confirms/returns |
| **App consumer owner** | Idempotent processing, inbox/reconciliation | Business commit IDs |
| **Security/identity** | Secrets/TLS/permissions, DR network isolation | RBAC/secret audit |
| **SRE/observability** | RPO/RTO clock, SLI, alerting, evidence capture | Monitoring snapshots |
| **Business owner** | Approves SLO/data loss allowance and go-live | Approval, post-incident review |

In small organizations one person may wear multiple hats, yet **authority to approve changes carrying data-loss risk must be explicitly assigned**. Never let the operator running the restore script redefine RPO after seeing a missed target.

### 23.2. Stop conditions

**Halt the drill/cutover** immediately if any of these occur:

1. Cannot confirm **volumes/PVCs and Erlang nodenames** of the backup.
2. Backup set lacks a needed node/artifact, checksum mismatches, or decryption keys are inaccessible.
3. Suspected accidental connection of the DR cluster to a **production cluster**.
4. Restored snapshot has an incompatible version/disk format.
5. Evidence that message stores from two timestamps were mixed or operators plan to edit Raft/Mnesia files directly.
6. A critical quorum queue lacks majority and the runbook demands unapproved force recovery.
7. Primary and standby producers are **simultaneously active** outside the design.
8. Canary publish returns/NACKs spike or consumers produce business duplicates.
9. The drill risks impacting production or breaching resource budgets.
10. No event ID audit source exists to verify data loss yet the team plans to declare PASS.

**Stopping safely** is not wasted failure: it prevents a botched restore from escalating into a severe data-loss incident. Report `ABORTED_SAFETY` with evidence and remediation actions.

### 23.3. Where do real RTO improvements come from?

| Bottleneck | Verified mitigation |
| --- | --- |
| Slow incident detection | Synthetic canaries + flow-level alerts, not just node up |
| Unclear authority to act | On-call roster, pre-provisioned access, break-glass audit |
| Slow backup restore | Pre-provisioned DR capacity, pre-tested snapshot copy/IO |
| Restoring wrong node name | Versioned hostname/nodename/PV mapping inventory |
| Slow queue quorum recovery | Correct placement, member health, leader-failure dry runs |
| Forgotten DR secrets/TLS | Credential/cert recovery runbooks and rotation drills |
| Slow app reconnect | Multi-host endpoints, connection recovery, outbox |
| Long backlog drain | Measured consumer capacity, pre-warmed dependencies |
| Post-restore duplicates/gaps | Inbox/outbox/idempotency and automated ID reconciliation |
| Delayed DNS failover | Traffic-routing procedures, low-risk rehearsals, fencing |

Never blindly trade **RPO/safety** for RTO. Skipping checksums or force-resetting quorum just to boot the broker faster can produce far worse damage despite a shorter service-up clock.

## 24. Common misconceptions

### 24.1. "Three-node quorum means we don't need backups"

Quorum queues tolerate minority member loss, not queue deletion, cluster/PV deletion, bad policies, ransomware, or logical data deletion. You need **source replay or independent backups** for committed failure modes.

### 24.2. "Exporting definitions every 5 minutes gives a 5-minute RPO"

Definitions hold topology only, no message payloads. For flows needing old messages recovered, data RPO **is not protected** by definitions files regardless of export frequency.

### 24.3. "Having a volume snapshot means we can restore the RabbitMQ cluster"

Snapshotting each PV while the cluster keeps writing can cause inconsistencies across nodes, definitions, and message stores. RabbitMQ recommends stopping a node before copying messages and stopping the whole cluster when backing up replicated queues. Rehearse restores with **exact nodenames and synchronized data boundaries**.

### 24.4. "We just need to restore the latest queue depth"

Queue count is an instantaneous number, carrying no logical event identity. A queue can be empty because consumers succeeded—or because data vanished. Use **accepted IDs/outbox/inbox audits**.

### 24.5. "Broker Running = RTO achieved"

Publishers might still be blocked by disk alarms, quorum queues lacking majority, invalid TLS credentials, or unreachable consumer DBs. RTO ends at **defined business readiness**.

### 24.6. "An old backup won't cause duplicates"

Restoring a snapshot taken before consumer ACKs can replay messages that already produced business side effects after the snapshot. Consumers must be idempotent; a restore can **simultaneously lose newer events and replay older ones**.

### 24.7. "Federation running = standby RPO 0"

Federation is asynchronous and copies only events matching routing/downstream bindings. Standby can lag during network breaks and lacks history predating the link. Measure **IDs lag** and replay paths.

### 24.8. "Publisher confirm ACK = consumer processed it"

Broker confirms tell the publisher the broker accepted the publish, **not that the consumer committed its database**. Consumer ACK, inbox/DB commit, and business state are separate measurement layers.

### 24.9. "Just change the hostname and remount the volume"

RabbitMQ node data is keyed by Erlang nodename; particularly with quorum queues/streams, node renaming during disk restore **is unsupported**. Keep original names and exact node-to-volume mappings.

### 24.10. "If restore fails, try resetting a few times"

`reset`/`force_reset`/`forget_cluster_node` affect local data and quorum membership. Before running them, classify the failed node, backups, surviving quorum, and recovery plan. Blind resets often destroy initially viable recovery paths.

## 25. Checklist for implementing a viable DR policy

| Item | Pass condition |
| --- | --- |
| BIA | Each critical flow has its own RPO/RTO/catch-up SLO |
| Scope | Vhosts, exchanges, queue types, DLQ, streams, DB/outbox, and secrets inventoried |
| Acceptance boundary | Defined whether events count as accepted at DB commit or broker confirm |
| Logical IDs | Stable eventIds, UTC timestamps, and audit source in an appropriate failure domain |
| Topology protection | Versioned, checksummed definitions exports with secret protection |
| Message protection | Proven consistent cold backup or replay/standby path |
| Node identity | Nodenames, mounts/PVCs, RabbitMQ/OTP versions stored outside the cluster |
| HA | Quorum members/placement and failed-node budget verified |
| Backup frequency | Sufficient margin inside RPO, with alerts on job failures and backup age |
| Offsite/immutability | Artifacts in an independent failure domain with clear encryption and retention |
| Security | Cookie/TLS/AMQP/KMS key recovery plan and least privilege |
| Restore procedure | Runbook, owners, approvals, go/no-go, and stop conditions |
| Client behavior | Publisher confirms, mandatory returns, consumer ACK, idempotency |
| Business replay | Outbox/CDC/stream journal survives the disaster |
| RPO verification | Compare accepted/recovered/missing IDs; detect gaps/duplicates |
| RTO verification | Measure outage-to-business-ready on synchronized clocks, not stopping at broker up |
| Monitoring | Last verified backup, replication lag, pending event age, restore drills |
| Rehearsal | Minimum lab drills for definitions restore, node backup restore, quorum failover, region DR |
| Evidence | Manifest, checksums, logs/metrics, business receipts, signed drill report |
| Continuous improvement | Postmortem, action owners, deadlines, re-drill after version/topology changes |

**A good DR policy lets operations answer three questions with data:** (1) *Which events were accepted before the incident?* (2) *Which events remain recoverable or already processed by the business?* (3) *How long did it take from disruption until business resumed?*

## 26. Self-check questions

1. How do RPO and RTO differ? Why does "backing up every 15 minutes" not automatically prove RPO ≤ 15 minutes?
2. A system has a 5-minute RPO, latest backup has recovery boundary 09:30, and outage hits at 09:59: what is the measured backup-point RPO?
3. Why does RTO typically start when service is lost rather than when on-call receives the alert?
4. What is the difference among `T_broker_up`, `T_business_ready`, and `T_backlog_caught_up`?
5. What objects does definitions JSON export contain and what does it **exclude**?
6. Why must password hashes and federation/shovel runtime parameters in definitions be protected?
7. Which CLI command exports/imports definitions without needing the Management plugin?
8. Why does a PASS definitions import not prove message RPO PASS?
9. What node state does RabbitMQ recommend when copying message stores as a backup?
10. With replicated queues, why stop the entire cluster for a consistent cold backup?
11. Why can snapshotting individual PVs at different times while the cluster writes cause inconsistency?
12. When restoring disk data, why is the exact same Erlang nodename required?
13. With quorum queues or streams, is renaming a node prior to restore supported?
14. What message-store directory types exist in RabbitMQ's data directory?
15. Is a PersistentVolume/PVC equivalent to an off-cluster backup? Why or why not?
16. How many member failures can a three-member quorum queue tolerate while keeping majority?
17. Does quorum replication protect against accidental admin queue deletion or total region loss?
18. When a message was consumer-ACKed after a snapshot and restored from that older snapshot, what risk arises?
19. Why does a consumer need an inbox/unique event ID to prevent duplicate business processing?
20. Do publisher confirms prove the consumer committed the database?
21. Can `basic.return` occur alongside publisher confirm ACK, and how does it affect the acceptance boundary?
22. Under what DB protection and replay conditions can an outbox support near-zero RPO?
23. How do Exchange Federation and Shovel differ in DR copy/move semantics?
24. Why does a standby cluster with async links not default to RPO=0?
25. Why is fencing primary writers critical before switching traffic to the DR region?
26. How should a message published without a confirm at network-loss time be classified?
27. If a restored queue has IDs E100, E105, and E110 yet E107 is missing, can you rely on highest ID E110 to conclude zero data loss?
28. Why inspect TTL, DLQ, and stream retention when computing LostSet?
29. Name at least five fields in a backup manifest needed to restore the right node and version.
30. Does a valid checksum alone prove a RabbitMQ snapshot is consistent?
31. Why can RTO measured to Pod Running be lower than true business RTO?
32. When DR producers/consumers work yet backlog remains large, which milestones should be reported?
33. If 1,000 new events arrive per minute, initial backlog is 60,000, and consumers process 1,500 events/minute, what is the theoretical drain time?
34. Why might a queue lack quorum even though `cluster_status` shows three nodes?
35. Which conditions mandate halting restore/cutover to avoid data loss?
36. When a backup job status is success yet offsite upload hasn't finished, does it protect out-of-region RPO?
37. Why shouldn't you restore an old node snapshot into a new cluster via `join_cluster` without analysis?
38. What failure types must be drilled to prove DR handles both node failure and region loss?
39. Which drill report result is **INCONCLUSIVE** even if the broker boots cleanly?
40. What signals must be retained to distinguish PASS from FAIL for RPO and RTO?

## References

- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): definitions vs. message stores, stopped-node backup, whole-cluster backup, and exact node name requirement on restore.
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions): `rabbitmqctl export_definitions`/`import_definitions`, Management API, securing definitions, and boot-time imports.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm ACK/NACK, mandatory returns, consumer ACK, and UNKNOWN outcome limits.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): member majority, data safety guarantees, publisher confirms, and queue failure behavior.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): retention, segment logs, offsets, and replay semantics.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): node identity, membership, join/forget semantics, and node recovery.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): majority, leader failover, availability, and pending confirms.
- [RabbitMQ — Federated Exchanges](https://www.rabbitmq.com/docs/federated-exchanges): asynchronous cross-region event copying and routing limitations.
- [RabbitMQ — Federation Plugin](https://www.rabbitmq.com/docs/federation): upstream/downstream, links, failover, and configuration.
- [RabbitMQ — Shovel](https://www.rabbitmq.com/docs/shovel): republish/move semantics, reconnect, and `on-confirm`.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher/consumer failure cases, retries, and operational resiliency.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): disk/memory headroom, topology, monitoring, and production operational assumptions.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): pre-upgrade backups, supported version paths, and quorum-critical prechecks.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): operational health and queue/node metrics.
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): metrics endpoints and visualization.
- [Spring AMQP — Connections](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): connection recovery, correlated publisher confirms/returns, and listener recovery.
- [Spring AMQP — Template](https://docs.spring.io/spring-amqp/reference/amqp/template.html): RabbitTemplate publisher confirms and CorrelationData.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC/PV lifecycle, StorageClass, and reclaim policy.
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/): lifecycle and durability of data volumes.

**Takeaway:** **RPO** must be verified by which **accepted logical events remain recoverable or unrecoverable**; **RTO** must be measured until **the business flow actually operates**, not just until the broker boots. RabbitMQ definitions JSON **contains no messages**; message-store backups require consistency and exact node names; quorum replication protects against certain node failures yet **does not replace backups/replay**. A trustworthy DR plan combines **data protection**, **coordinated recovery**, **idempotent replay**, **real fault drills**, and **evidence-backed reporting**.
