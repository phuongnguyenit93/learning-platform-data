# Backing Up Definitions, Data, and Operational Responsibility Boundaries

A **RabbitMQ and Spring AMQP** system can run smoothly for months, yet an accidental queue deletion, lost volume, faulty policy change, or cluster failure raises a hard question: **"What did we actually back up, and who is responsible for restoring which part?"**

Many operations teams export `definitions.json` periodically and believe they have backed up all of RabbitMQ. In reality, **definitions contain logical configuration**—virtual hosts, exchanges, queues, bindings, and policies; they **do not contain messages waiting in queues**. Conversely, copying one node's disk files without cluster-wide consistency, node identity handling, and business transaction alignment is not a reliable restore either.

This lesson belongs to the **Deployment and Operations** chapter of the **SPRING_AMQP** module. We link `RabbitTemplate`/`@RabbitListener`/`RabbitAdmin` topology, exchange–queue–bindings, publisher confirms, consumer ACKs, retries, dead-lettering, transactional outboxes, and idempotency to build a **backup, recovery, and responsibility strategy** that can be rehearsed, measured for RPO/RTO, and verified against business outcomes.

> **Core principle:** **definitions backup ≠ message data backup ≠ business state backup**. High availability, queue durability, dead-lettering, and backups are also distinct mechanisms; combine them deliberately rather than letting one pretend to replace all others.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **definitions**, **RabbitMQ message/data stores**, and application **systems of record**.
2. Explain what is and is not included in a definitions export along with its security risks.
3. Define RPO, RTO, failure scopes, and recovery levels for each queue/business flow.
4. Choose among **topology rebuild**, **supported physical/data backup**, and **replay from a durable event source**.
5. Understand why durable queues, persistent messages, quorum replication, and publisher confirms **do not equal backups**.
6. Author recovery runbooks verifying vhosts, permissions, exchanges, bindings, consumers, messages, and business effects.
7. Separate responsibilities across the **application team**, **RabbitMQ/platform team**, **infrastructure**, and **business/on-call**.
8. Test disaster scenarios, unacked message loss, data rollbacks, and post-restore deduplication via outbox/inbox.

## 2. Three Data Layers You Must Never Conflate

When saying "back up RabbitMQ," first ask **which class of data is being protected**.

| Layer | Examples | Storage Responsibility | If You Only Have This Layer |
|---|---|---|---|
| **Definitions/topology** | Vhosts, users, permissions, exchanges, queues, bindings, policies, parameters | Broker config/management or GitOps/IaC | Recreates structure; **recovers zero old messages** |
| **Broker message data** | Persistent messages in queues, quorum logs, stream segments, partial delivery metadata | RabbitMQ storage/volumes per queue type | Can recover broker data up to the backup point **if the backup/restore method is supported** |
| **Business / system-of-record data** | Orders in PostgreSQL, event outboxes, payment ledgers, processed-event inboxes | Business databases and systems | Can reconstruct certain messages/projections via replay if **event sources and retention remain intact** |

Beyond these three layers sits **configuration/infra**: broker config files, enabled plugins, TLS certificates, secrets, DNS, network policies, Kubernetes manifests, Terraform, monitoring, and alert rules. These require separate retention/deployment pipelines; exporting definitions **does not** capture container, OS, and infrastructure configuration.

~~~mermaid
flowchart TB
  APP["Spring AMQP App"] -->|"RabbitTemplate"| EX["Exchanges / bindings"]
  EX --> Q["Queues & message data"]
  Q -->|"@RabbitListener"| CON["Consumer + business commit"]
  DB["Source DB + outbox"] --> APP
  CON --> DEST["Target DB + inbox"]

  DEF["Definitions backup"] -. "Recreate topology" .-> EX
  DEF -. "Recreate empty queues" .-> Q
  DISK["Valid physical/data backup"] -. "Restore data per runbook" .-> Q
  DBBK["DB backup / event log"] -. "Restore and reconcile replay" .-> DB
~~~

### 2.1. A Classic Failure Example

Suppose `billing.invoice.queue` holds 25,000 pending commands. Ops exports `definitions.json` at 10:00; at 10:05 someone accidentally deletes the queue, wiping all messages; at 10:10 they import definitions to recreate the queue.

Result: the exchange, queue, and binding reappear with matching names and policies, yet **the 25,000 commands do not return via definitions import**. Recovering them requires a valid message backup, a replayable outbox/event source, a reconciliation system, or another business data source.

### 2.2. Define Disaster Scopes Up Front

Incidents vary widely in severity:

- One consumer crashes; the queue and messages survive.
- One RabbitMQ node temporarily disconnects.
- One node's disk/volume is lost.
- A quorum queue loses too many replicas for a majority.
- An operator deletes a queue/vhost or applies a bad policy.
- An entire cluster is deleted or all storage corrupts.
- Application or DB rolls back out of sync with RabbitMQ.
- Lost secrets or TLS keys prevent cluster startup or client reconnects.

Never answer all of these with "RabbitMQ has 3 nodes, so we don't need backups."

## 3. RPO, RTO, and Reconstructible Data Sources

Two standard disaster recovery metrics:

- **RPO — Recovery Point Objective:** maximum acceptable data loss measured from the source timeline; e.g., at most a few minutes of messages, or **near-zero RPO** for DB-committed payment commands.
- **RTO — Recovery Time Objective:** maximum acceptable downtime to restore business service at a defined level; e.g., 15 minutes for order queues, 4 hours for analytics batches.

Attach both metrics to **business flows**, not just the broker:

| Flow | Sample RPO | Sample RTO | Recommended Mechanisms |
|---|---|---|---|
| Payment commands | Zero loss of durably recorded commands | Tens of minutes | Transactional outbox, publisher confirms, idempotent consumers, reconciliation |
| Marketing notifications | Acceptable reconstruction window | Several hours | Recreate topology and replay from campaign database |
| Mandatory audit events | Per compliance and contracts | Per business priority | Durable event source, DB/ledger backups, reconciliation |
| Reconstructible analytics | Can replay full processing period | Overnight | Reprocess from raw source data with progress metrics |
| Ephemeral test queues | Loss acceptable | Best effort | Re-provision from IaC |

**These numbers are design examples only.** Real RPO/RTO targets must be signed off by business owners alongside storage budgets, snapshot cadence, retention, replay duration, and duplicate tolerance.

### 3.1. "What Can Be Recovered?" Matrix

| Surviving Source | Topology | Pending Messages | Business State |
|---|---|---|---|
| Only `definitions.json` | Reconstructible if definitions are complete/compatible | **No** | No |
| Only app code + `RabbitAdmin` | Only topology the app declares and has rights to create | **No** | No |
| Valid physical broker backup | Within backed-up storage and metadata scope | Up to recovery point; depends on queue/cluster/procedure | Does not automatically include external DBs |
| Durable outbox / event log | Does not create topology automatically | Can **replay** partial/full retained events | Rebuilds projections depending on event completeness |
| Database backup + reconciliation | Does not create topology automatically | Can regenerate source-backed commands/events | Restores within DB snapshot/log scope |

**Replayability is an application-engineered guarantee**, not an automatic property of RabbitMQ queues.

## 4. What Does a Definitions Backup Actually Contain?

A typical RabbitMQ definitions export captures logical objects:

- Virtual hosts.
- Users and authentication metadata (potentially including password hashes/tags, depending on version/export method).
- Permissions and topic permissions.
- Exchanges.
- Queues and **declaration attributes** such as durable, auto-delete, arguments, and queue type.
- Bindings.
- Policies and operator policies.
- Parameters and global parameters.

Exact fields depend on RabbitMQ version, plugins, and export mechanism. Always **inspect the actual JSON** and test importing into staging rather than assuming every version exports identical objects.

### 4.1. What Definitions Do Not Protect

A definitions export **is not a runtime state snapshot**. It never restores:

- **Bodies/properties of queued messages**, including persistent messages.
- Unacked deliveries, delivery tags, or consumer ACK states.
- Database transaction results, outbox/inbox tables, or external API outcomes.
- TCP connections, channels, active consumers, or publisher confirm futures.
- Byte-level storage, quorum Raft logs, or stream segments.
- Binary plugins, Erlang/RabbitMQ versions, or OS packages.
- External TLS private keys, external secrets, volumes, or node-specific configs.
- Metrics history, dashboards/alerts, or external incident logs.

Importing a `durable=true` queue **only tells the new queue to persist future messages per broker semantics**; it does not bring back ready/unacked messages from before the outage.

### 4.2. Definitions Exports Also Carry Security Risks

Definitions can contain **sensitive data**, including password hashes, user identities, permission regexes, and plugin/integration connection parameters. Never paste raw definitions onto public wikis or commit them to unrestricted repos just because they look like "config JSON."

Enforce:

1. Encrypt backup files at rest.
2. Enforce least-privilege read/write access with retention and auditing.
3. Never dump raw exports into logs or public CI artifacts.
4. Audit sensitive plugin secrets/connection parameters.
5. Define credential revocation procedures if a backup leaks.
6. Keep decryption keys and backup access paths **isolated from** the backed-up cluster.

## 5. Exporting/Importing Definitions: Illustrative Commands

On RabbitMQ versions providing these commands, run from an authorized operations host:

~~~sh
# Export logical configuration to a JSON file protected with strict permissions.
rabbitmqctl export_definitions /secure-backups/rabbitmq-definitions.json

# After verifying the target and restore runbook:
rabbitmqctl import_definitions /secure-backups/rabbitmq-definitions.json
~~~

These commands **illustrate the workflow**. Exact syntax, admin tooling (CLI, Management API, `rabbitmqadmin`), required privileges, and import order must be verified against your RabbitMQ version. `/secure-backups/...` is an example path: real exports belong in a **separate, encrypted, checksummed backup store with scheduled restore tests**.

Definitions can also be managed via the Management UI/API where permitted. Regardless of tool, never import a production definitions export into a live production cluster without a plan for **resource and permission conflicts**.

### 5.1. Verifying a Definitions Backup

1. Confirm the source matches the intended broker/cluster and environment.
2. Record export timestamp, RabbitMQ version, enabled plugins, backup ID, and checksum.
3. Verify valid JSON, non-zero size, and presence of expected resource groups.
4. Count vhosts, exchanges, queues, bindings, and policies before/after; never check byte size alone.
5. Store backups isolated from live nodes/volumes.
6. Test **importing into an isolated environment** using realistic credentials and tools.
7. Verify queue names/types, exchange types, routing keys, and permissions.
8. Record test outcomes, restore duration, and any incompatibilities found.

### 5.2. Definitions Import Is Not a Magic Migration Tool

An existing object with incompatible arguments/types can fail declarations or require a migration plan. Examples:

- Same queue name, classic vs. quorum.
- Changing `x-dead-letter-exchange`, max-length, or TTL with inequivalent arguments.
- Same exchange name with a different type.
- Users/vhosts or policies managed by another system.
- Plugins required for an exchange type/parameter missing on the target.

Thus definitions imports need a **change plan, compatibility checks, permissions, and a rollback strategy**. On an empty cluster, also verify broker/plugins/vhosts/credentials are initialized sufficiently to accept the import.

## 6. Definitions as Code and `RabbitAdmin`: Two Declaration Layers

Topology ownership can be split into:

1. **Platform Infrastructure/IaC**: broker clusters, nodes, storage, vhosts, users/permissions, TLS, plugins, policies/operator policies, backup jobs.
2. **Application declarables**: app-owned exchanges, queues, and bindings declared via `RabbitAdmin` or approved manifests/pipelines.
3. **Definitions exports**: point-in-time state snapshots for recovery/drift checks; not necessarily the single source of truth.

Spring AMQP example:

~~~java
package com.example.rabbitmq.operations;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InvoiceTopology {

    public static final String EXCHANGE = "billing.commands";
    public static final String ROUTING_KEY = "invoice.generate";
    public static final String WORK_QUEUE = "billing.invoice.queue";

    @Bean
    DirectExchange billingExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue invoiceQueue() {
        return QueueBuilder.durable(WORK_QUEUE).build();
    }

    @Bean
    Binding invoiceBinding() {
        return BindingBuilder.bind(invoiceQueue())
                .to(billingExchange())
                .with(ROUTING_KEY);
    }
}
~~~

`RabbitAdmin` can use the app's connection factory to declare these beans under proper conditions. However, it **cannot** restore **messages lost before a queue was deleted**, and cannot connect if required vhosts/users/permissions were not provisioned by the platform.

### 6.1. Who Should Hold Queue Creation Rights?

Two reasonable policies exist:

- **App-declared topology:** fits dynamic setups where app teams own topology; requires scoped rights and migration governance.
- **Platform pre-provisioned topology:** fits tightly controlled production where apps only publish/consume; platform holds `configure`, apps hold `write`/`read` as needed.

Never let both IaC and `RabbitAdmin` continually declare the same queue with **conflicting arguments**. Establish a **single topology owner** or a clear change contract.

### 6.2. Drift Detection

Tiny discrepancies between desired and live config can break recovery:

| Drift | Consequence |
|---|---|
| Missing `invoice.generate` binding | Publishers may confirm yet commands never enter the queue |
| Altered queue TTL | Messages expire before processing |
| Missing DLX or wrong routing key | Poison messages miss the intended DLQ |
| Altered quorum/delivery-limit policy | Redelivery and durability semantics shift |
| New permission missing `write`/`read` | Login succeeds yet publish/consume fails |
| Durable queue swapped for auto-delete | Lifecycle and durability semantics break |

Compare **live definitions against expected GitOps/IaC state**, and run end-to-end publish/consume checks; comparing resource names alone is insufficient.

## 7. Durable Queues, Persistent Messages, and Publisher Confirms

Persisting messages in RabbitMQ AMQP 0-9-1 requires multiple coordinated pieces:

- **Durable queue:** queue survives broker restarts per its queue type and config.
- **Persistent message:** producer marks delivery mode persistent on publish.
- **Publisher confirms:** broker reports publish acceptance; apps must handle ACK/NACK and unknown outcomes.
- **Queue type, disk, and replica health:** governs hardware/node fault tolerance.
- **Consumer ACK:** informs broker the consumer settled delivery at the messaging layer.
- **Business commit:** target database or side effect completed.

None of these alone creates a backup capable of recovering from **queue deletion** or **cluster-wide storage loss**.

### 7.1. Reliability Windows Diagram

~~~mermaid
sequenceDiagram
    participant DB as Source DB
    participant P as Outbox relay / RabbitTemplate
    participant B as RabbitMQ
    participant C as @RabbitListener
    participant D as Target DB

    DB->>DB: COMMIT business + outbox(E42)
    P->>B: Publish E42 persistent
    B-->>P: Publisher confirm ACK
    B->>C: Deliver E42
    C->>D: COMMIT effect + inbox(E42)
    C-->>B: Consumer ACK
~~~

If a publisher misses its confirm, the broker may or may not have stored the event; retries must keep **`eventId` stable**. If a consumer commits and disconnects before ACK, the broker can redeliver; **idempotency** is mandatory. If the **entire broker restores to an older snapshot**, events confirmed **after that snapshot** vanish from the broker even though relays marked them published; you need **replay or reconciliation from the source**.

### 7.2. Why "Durable + Persistent" Is Still Not Exactly-Once

Durable/persistent protects against supported broker storage/restart events. It does not prevent:

- Message removal by operators, TTLs, max-length, policies, or auto-delete.
- Duplicate deliveries after connection failures.
- Non-atomic commits between source DB and RabbitMQ.
- Messages vanishing when restoring an older snapshot.
- Duplicate external HTTP/payment side effects.

**Exactly-once business effects** require business logic, idempotency keys, and reconciliation—not a durable queue flag.

## 8. Quorum Queues and Streams: Replication Does Not Replace Backups

In RabbitMQ, **quorum queues** use replication/consensus for configurable node-fault tolerance; streams use append-only logs/retention with dedicated storage. Still:

- Replicas **faithfully replicate a queue deletion**; replication never saves against valid logical deletes.
- TTLs, retention, max-length, or consumer ACKs remove data cleanly even on a healthy cluster.
- Replicas can fail together due to shared storage faults, misconfiguration, or cluster corruption.
- A snapshot taken from **an arbitrary single node** does not guarantee a consistent restore of the entire quorum/stream.
- Physical restores require matching cluster identity, metadata, node names, and versions; never drop a random data directory into a new cluster.

Quorum replication is **high availability** for specific failure modes; backups are **point-in-time recovery capabilities**. Design both independently.

### 8.1. DLQs and Retry Queues Are Data Too

Messages sitting in a **dead-letter queue** or **delay/retry queue** are business data if they are the only record for investigation/recovery. Definitions exports save DLX, DLQ, and binding names; they **do not save DLQ contents**.

If a DLQ has a short TTL or gets purged during restore, untriaged failed messages vanish. Define:

- An owner and retention policy for every DLQ.
- Export/quarantine/replay procedures **where RPO demands it**.
- Post-recovery broker routing checks.
- Retry bounds preventing DLX loops back into work queues.
- Deduplication keys preserving original `eventId` during replays.

## 9. Backing Up Message Data: Snapshots Must Be Consistent and Supported

Backing up RabbitMQ data files differs from exporting definitions. Brokers store metadata and message state in structures tied to **queue type, broker version, and cluster topology**: message stores, quorum logs, stream segments, and internal metadata.

**There is no universal safe rule like "copy a running node's data directory and restore it onto any broker."** Follow a runbook matched to your RabbitMQ version, queue types, storage backend, and cluster topology—and **rehearse that runbook successfully** before counting it as DR capability.

### 9.1. Prerequisites for Physical Backups

| Requirement | Operational Meaning |
|---|---|
| **Consistency** | Files and metadata capture one coherent recovery point |
| **Cluster scope** | For quorum/streams, understand cross-replica data; one volume is not the whole cluster |
| **Node identity** | Node names, Erlang cookies, cluster membership, and paths affect restore |
| **Version compatibility** | RabbitMQ/Erlang, plugins, feature flags, and schemas must match supported paths |
| **Storage integrity** | Checksums, file permissions, encryption, readability |
| **Downtime/coordination** | Offline backups may require stopping; online snapshots require proven quiesce/consistency |
| **Restore drill** | Able to stand up an isolated environment, open queues, and actually consume messages |
| **Security** | Backups hold sensitive payloads; protect like production data |

### 9.2. Offline Copies, Volume Snapshots, and Live Snapshots

**Consistent offline backups** stop or isolate components per a supported runbook, copy a quiescent state, and restart the cluster. This may require a maintenance window.

**Storage snapshots** use VM, filesystem, cloud volume, or CSI snapshots. Snapshotting **one volume** does not ensure cross-node consistency across **multiple RabbitMQ nodes**, especially for quorum queues and streams. Online snapshots require proven coordination/quiesce workflows.

Copying live files with `rsync` while the broker actively writes **does not reliably yield a restorable backup**: files are read at staggered instants while cluster state shifts underneath.

### 9.3. Strictly Avoid "Cloning One Node Backs Up the Cluster"

- Never attach node A's data directory as node B without a supported procedure.
- Never stitch snapshots from different timestamps into one quorum queue.
- Never manually hack internal files to rename nodes or cluster identities.
- Never reset/wipe volumes just to make the cluster "green" before protecting data.
- Never blindly import definitions on top of a physical restore that already holds metadata.

If you have never restored a physical backup onto an equivalent environment, **you have zero RPO/RTO proof**.

## 10. Replaying from Business Sources: Application-Level Recovery

Many event-driven systems keep a **system of record** outside RabbitMQ: Orders tables in PostgreSQL, transactional outboxes, event stores, or business ledgers. When source records remain intact, regenerating messages avoids relying solely on byte-level message store restores.

Typical strategy:

1. Rebuild a clean cluster/vhost/topology using IaC + definitions.
2. Restore credentials, permissions, and service connectivity.
3. Identify the **broker recovery point** and missing event window.
4. Read events from the outbox/event archive/ledger using original `eventId`s.
5. Publish controllably to target exchanges, tracking confirms and returns.
6. Consumers enforce inbox/idempotency, version guards, and rate limits.
7. Reconcile target DB outcomes, DLQs, and external side effects.

### 10.1. Replay Limits Depend on the Source

| Source | What Is Possible | Conditions / Risks |
|---|---|---|
| Outbox retaining payloads | Replay committed events | Retention long enough; IDs unchanged |
| Append-only event store | Replay stream from checkpoint | Schema evolution, ordering, capacity |
| Current business tables | Recompute derivable projections/commands | Cannot always reconstruct historical events |
| Business ledger | Reconcile payments/invoices | Must prevent duplicate financial side effects |
| Broker definitions only | Recreate empty queues/exchanges | **Zero messages to replay** |

### 10.2. Dangerous Window: Already `SENT`, Yet Broker Restored Earlier

~~~text
09:00  Broker snapshot S0
09:05  DB commits OrderPaid E42 + outbox E42
09:06  Relay publishes E42, receives publisher confirm ACK
09:07  Relay updates outbox E42 = SENT
09:10  Broker loses data; restored to snapshot S0
09:11  Broker queue no longer contains E42
~~~

If relays only poll `state='NEW'`, **E42 is never re-sent**, even though the source DB reflects OrderPaid. **An outbox preserving pre-publish events does not automatically rescue `SENT` messages if the broker rolls back to an older snapshot.**

Mitigations:

- Retain event history long enough and **replay a window including `SENT` rows** aligned to the recovery point.
- Maintain downstream checkpoints/consumer ledgers to audit committed events.
- Run business reconciliation to identify genuinely missing commands/events.
- Use physical restore where appropriate, then reconcile deltas against the source.
- For payments and non-idempotent side effects, **never replay blindly**.

### 10.3. Retention Directly Governs Recovery

Retention for `SENT` outbox rows, event archives, and inboxes must cover:

- Snapshot cadence and oldest rollback horizon.
- Time to detect missing-message incidents.
- Time to rebuild clusters and drain backlogs.
- Reconciliation windows with downstream systems and partners.
- Idempotency key TTLs and audit/compliance retention rules.

If outbox rows are purged minutes after publish while DR may roll back to a day-old snapshot, **you lack data to replay** unless another archive exists.

## 11. Brokers and Databases Can Recover to Different Points in Time

RabbitMQ and business databases maintain separate backups and replication. One incident can easily leave them out of sync:

| Case | What Happens | Handling |
|---|---|---|
| Broker at 09:00, source DB at 09:15 | Events published post-snapshot vanish from broker | Replay/reconcile source → target |
| Broker at 09:00, target DB at 09:15 | Messages ACKed pre-crash reappear in broker | Inbox/idempotency blocks duplicate side effects |
| Target DB rolled back, broker current | Broker deleted messages on ACK; target DB lost outcomes | Business reconciliation and backfill |
| Source DB rolled back, broker current | Broker holds events lacking matching source state | Reconcile against system-of-record; do not process blindly |
| Multiple systems at differing timestamps | Missing events and duplicates coexist | Reconcile via IDs/versions/ledgers |

**Queue depth=0 does not prove DR finished.** The broker may lack lost source events, or messages may have been ACKed before a target DB rollback.

### 11.1. Inbox to Absorb Redeliveries and Replays

PostgreSQL example:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Consumers insert the unique marker and update business state in **the same DB transaction**. Replaying the same `eventId` trips the unique key, skips duplicate side effects, and lets the listener acknowledge cleanly.

When processing invokes external HTTP/payment APIs outside the DB, pass an **idempotency key to the target system**, persist job state, and reconcile uncertain outcomes. Marker retention must exceed the oldest possible replay horizon.

## 12. Two Recovery Runbooks You Must Not Mix

### 12.1. Runbook A — Empty Cluster Rebuild + Replay

Use when business sources can regenerate messages and physical restore is unneeded or impossible.

1. Provision broker cluster, storage, TLS, plugins, and network from IaC.
2. Create vhosts, users/permissions, and import definitions via compatible tooling.
3. Verify exchanges, queue types, durability, bindings, policies, and DLX/DLQ.
4. Pause or throttle live traffic if needed to avoid mixing with replays.
5. Verify publisher confirms/returns and consumer readiness.
6. Select the replay window from event archive/outbox/ledger by checkpoint.
7. Replay with **original `eventId`s**, preserving ordering/partitioning and rate limits.
8. Enable consumers controllably; watch ACKs, DLQs, duplicates, and lag.
9. Reconcile business outcomes, missing/duplicate events, and external side effects.
10. Reopen normal traffic once RTO/SLO criteria pass approval.

**Key trait:** definitions rebuild topology, **messages return strictly via replay**.

### 12.2. Runbook B — Supported Physical/Data Restore

Use when a valid backup and restore workflow have been **verified for the exact version, queue type, and cluster**.

1. Verify backup ID, recovery point, checksum, version, and node scope.
2. Isolate the target environment; block live producers/consumers during restore.
3. Restore the matching storage, metadata, and node identities per supported runbook.
4. Boot the cluster; verify membership/quorum, feature flags, and readable data.
5. Never import definitions over restored metadata without checking conflicts first.
6. Inspect queue counts, ready/unacked, queue types, policies, DLX, and replica health.
7. Smoke-test isolated publish/consume with confirms and ACKs.
8. Compute deltas between the broker recovery point and current DB/event sources.
9. Replay/reconcile deltas using original IDs; absorb duplicates via inbox.
10. Approve business state, restore traffic, and monitor closely afterward.

**Never execute B if you only have "backup job succeeded" without a verified restore drill.**

### 12.3. Why You Cannot Randomly Mix A + B

A physical restore already carries metadata and message data; importing definitions from a different point in time risks mutating queue arguments, permissions, and policies. Conversely, importing definitions onto a fresh cluster builds empty topology **without old messages**.

Establish a **decision gate**: check RPO/RTO requirements, which backups are valid, how far source data can replay, and who authorizes the chosen path.

## 13. RabbitMQ on Kubernetes and Infrastructure Scope

Under Kubernetes/StatefulSets/operators, some state lives in **manifests** while actual data lives on **PVCs**:

| Component | Typical Management Source | Contains Messages? |
|---|---|---|
| Operator CRD, StatefulSet, Service, DNS | GitOps/IaC | No |
| RabbitMQ definitions | Exports/GitOps | No |
| Secrets, certificates, Erlang cookie | Secret Manager or protected Kubernetes Secrets | No messages, yet vital for connectivity/identity |
| PVC/PV, snapshots | Storage/CSI/cloud backups | May hold data stores, **usable only if consistency/restore is supported** |
| Broker config/plugins/feature flags | Config-as-code and images | Contains no messages itself |
| Business DB / PITR | Database backups/WAL | Holds system-of-record and outbox/inbox if stored there |
| Metrics / alert rules | Monitoring/IaC | No, yet required to validate DR |

**A CSI snapshot of one PVC does not equal a valid snapshot of a multi-node RabbitMQ cluster.** Track node names, membership, plugin/feature-flag versions, restore networks, and data consistency procedures. Never accidentally let a staging restore cluster join production.

### 13.1. Backups Must Reside Outside the Failure Domain

A volume snapshot stored in the same zone/storage array as the broker can perish in the same disaster. Enforce:

- Cross-fault-domain storage aligned with RPO/RTO.
- Encryption in transit/at rest with protected decryption keys.
- Retention/versioning, auditing, and restricted delete rights; consider immutable backups.
- Checksum and integrity validation.
- Tested ability to access and decrypt backups when the primary region/site is down.
- Actual download/restore times within RTO.

## 14. App – Platform – Business Responsibility Matrix

Never assume "RabbitMQ is platform-managed" means the platform team owns **every lost message** or **every double-charged payment**.

| Area | Application Team | RabbitMQ / Platform Team | Infra / Security / DB Team | Business / SRE |
|---|---|---|---|---|
| Event schemas, `eventId`, semantics | **Owner** | Collaborates | — | Approves invariants |
| App-owned exchanges/queues/bindings | Defines and tests | Provisions/reviews per policy | IAM/permissions | Approves critical changes |
| Nodes/cluster/queue-type/versions | Understands contract | **Owner** | Compute/storage | Change coordination |
| Definitions export & import tests | Validates own topology | **Owns runbook** | Offsite storage | DR drills |
| Supported physical backup/restore | Defines RPO target | **Consistency & procedure** | Snapshots, backup security | Approves RPO/RTO |
| Outbox, inbox, replay, idempotency | **Owner** | Capacity for replay | DB backup/PITR | Reconciliation |
| Consumer ACKs, retries, DLQs | **Owner** | Queue policies, DLX semantics | — | Replay authorization |
| TLS, secrets, vhost permissions | Valid client config | Broker auth & permissions | Identity/secrets lifecycle | Audit |
| Broker monitoring | Queue-level app signals | Node/resource alarms | Host/storage alarms | Incident coordination |
| Post-restore business validation | Compares source/target | Confirms broker healthy | DB integrity | **Signs off completion** |

This is a **reference RACI template**, not rigid law. Each organization must name accountable owners, executors, and approvers for delete, purge, restore, and replay actions.

### 14.1. Seven Mandatory Handover Questions

1. Who **owns** each queue, binding, DLQ, and retention policy?
2. Who holds **delete/purge** permissions? Are guardrails, audits, and approvals enforced?
3. Who ensures definitions are exported, stored, and **restore-tested**?
4. Who protects message data that cannot be replayed from a business DB?
5. Who protects events marked `SENT` after the broker snapshot and picks replay windows?
6. Who authorizes replaying commands that could re-send emails, re-issue invoices, or re-charge cards?
7. When the broker is "green" yet business data shows gaps/duplicates, who signs off DR completion?

### 14.2. Per-Queue Operational Contract

A minimal runbook should document:

- Broker, virtual host, exchange, routing key, queue, queue type, and owner.
- Durable, auto-delete, TTL, max-length, DLX/DLQ, and retry policies.
- PII/data classification, encryption, and retention.
- Business SLO, RPO/RTO, and acceptable data-loss criteria.
- Source of truth, `eventId`/aggregate key, and replay/compensation procedure.
- Backup location, integrity checks, last restore drill date, and runbook version.
- Dashboards, alert owner, escalation path, and completion criteria.

## 15. Database Backups and Replay Source Data

Example PostgreSQL tables:

~~~sql
CREATE TABLE outbox_events (
    event_id       UUID PRIMARY KEY,
    aggregate_id   VARCHAR(80) NOT NULL,
    event_type     VARCHAR(100) NOT NULL,
    payload        JSONB NOT NULL,
    status         VARCHAR(20) NOT NULL DEFAULT 'NEW',
    occurred_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    published_at   TIMESTAMPTZ
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

**Outbox** is the publishable event source; **inbox** prevents duplicate side effects at consumers. Both live in the **application database**, absent from broker definitions exports. Both must be covered by DB backup/PITR policies with retention exceeding the replay window.

### 15.1. Do Not Purge `SENT` Rows Too Soon

If rows are deleted right after confirm while the broker might restore to yesterday's snapshot, the app loses payloads needed for replay. Separate the hot operational outbox from an **event archive** with proper retention, or retain an authoritative business ledger.

### 15.2. Reconcile by ID, Not Just Counts

Reconciliation sources:

| Source | Data Inspected |
|---|---|
| Order DB | `OrderPaid` list with `eventId`s |
| Outbox / event store | Created events, payloads, timestamps, versions |
| RabbitMQ / consumer logs | Publish confirms, deliveries, retries, DLQ |
| Billing DB | Generated invoices keyed by `eventId`/`commandId` |
| Inbox | Events processed by consumers |
| External payment provider | Idempotency keys and actual settlement outcomes |

Matching total source events to total target invoices **does not prove individual parity**: one event could be missing while another executed twice. Reconcile **`eventId`, aggregate version, status, and target side effects**.

## 16. Spring AMQP Example: Verifying Publish and Consume Post-Restore

Restoring exchanges/queues/bindings is necessary but insufficient. A smoke test must prove **producers receive broker confirms**, **messages route to the intended queue**, **consumers process them**, and **the business database commits**.

### 16.1. Command with Stable ID

~~~java
package com.example.rabbitmq.operations;

import java.time.Instant;
import java.util.UUID;

public record GenerateInvoice(
        UUID commandId,
        String orderId,
        long orderVersion,
        Instant occurredAt
) {}
~~~

During disaster recovery replay, a command's `commandId` must **stay identical**. Generating a fresh UUID prevents downstream deduplication, especially for invoicing or payments.

### 16.2. Publisher Confirms and Returns

~~~yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    virtual-host: /orders

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 20
~~~

Example uses standard Spring Boot/Spring AMQP over AMQP 0-9-1. Store credentials/TLS in a secret manager. When sending JSON DTOs, configure an appropriate message converter.

~~~java
package com.example.rabbitmq.operations;

import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedInvoicePublisher {

    private final RabbitTemplate template;

    public ConfirmedInvoicePublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(GenerateInvoice command) throws Exception {
        String id = command.commandId().toString();
        var correlation = new CorrelationData(id);

        template.convertAndSend(
                InvoiceTopology.EXCHANGE,
                InvoiceTopology.ROUTING_KEY,
                command,
                message -> {
                    message.getMessageProperties().setMessageId(id);
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation);

        var confirm = correlation.getFuture()
                .get(5, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "RabbitMQ NACK: " + confirm.getReason());
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                    "Invoice command was unroutable");
        }
    }
}
~~~

This snippet illustrates confirmed publishing, **not a replacement for a transactional outbox relay**. If waiting for confirms times out, the outcome is uncertain: the broker may or may not have stored it. Never resend under a new command ID; preserve the source event for safe retries.

### 16.3. Idempotent Listener

~~~java
package com.example.rabbitmq.operations;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InvoiceConsumer {

    private final InvoiceApplicationService service;

    public InvoiceConsumer(InvoiceApplicationService service) {
        this.service = service;
    }

    @RabbitListener(queues = InvoiceTopology.WORK_QUEUE)
    public void receive(GenerateInvoice command) {
        service.applyOnce(command);
        // Return only after the business DB transaction commits.
    }
}
~~~

`InvoiceApplicationService` must execute a transaction with a unique key on `commandId`. Spring's `AcknowledgeMode.AUTO` ACKs after the listener completes cleanly; if the DB commits before ACK and the connection drops, the command can redeliver. Idempotency must block duplicate side effects.

A post-restore smoke test passes only when:

1. Producers use the right connection/vhost and the exchange exists.
2. Publisher confirms succeed with zero unexpected returned messages.
3. Bindings route commands to the target queue.
4. Listeners are active, process messages, and commit DB before ACK.
5. Replaying the same `commandId` does not generate a second invoice.
6. Monitoring captures outcomes and end-to-end latency.

## 17. Backup Cadence and Recovery Evidence

A backup job exiting 0 **does not prove** restorability. Track schedules and live drill results.

| Item | When to Run | Evidence |
|---|---|---|
| Definitions export | After topology changes and on schedule | Checksum, vhost/queue/binding counts, test import |
| GitOps/IaC snapshot | Every approved change | Able to spin up a clean cluster |
| DB backup/PITR | Aligned to business RPO | Successful restore and WAL/PITR test |
| Valid RabbitMQ data backup | Aligned to RPO if using physical backups | Consistent snapshot + restore drill |
| Outbox/event archive | Aligned to replay window and retention policy | Old payloads/IDs remain readable |
| DLQ/quarantine retention | Aligned to triage/replay window | Failed messages do not expire before triage |
| DR exercise | Periodically and after major platform changes | Measured RPO/RTO and verified business commits |

### 17.1. Metadata Accompanying Each Backup

~~~yaml
backup:
  id: rabbit-orders-2026-11-26-001
  environment: production
  source_cluster: orders-rabbitmq
  capture_time_utc: "2026-11-26T02:00:00Z"
  backup_kind: definitions
  rabbitmq_version: "example-version"
  checksum: "sha256:example-checksum"
  encrypted: true
  restore_test_status: pending
~~~

This is an **illustrative operational metadata schema**, not RabbitMQ configuration. For physical backups, also capture node/volume identities, queue types, consistency method, plugin versions, recovery point, and tested runbook version.

### 17.2. Backup Storage Must Survive the Disaster

Verify not only backup **writes**, but also:

- Backups are encrypted and readable/decryptable while the primary site is down.
- Checksums/integrity pass validation.
- Storage sits outside the primary failure domain, immune to losing production volumes.
- Versioning/retention keeps enough history to fall back if the newest backup is corrupt.
- Deletion/ransomware protections follow security policy.
- Retrieval and restore times stay within RTO.

## 18. Post-Restore Monitoring: A Healthy Broker Does Not Guarantee Valid Business State

After restoring, inspect two dashboard layers.

**Broker health:**

- Node readiness, cluster membership, quorum/stream availability.
- Exchanges/queues/bindings/policies/DLXs in the right vhost.
- `messages_ready`, `messages_unacknowledged`, consumer count.
- Publish rate, publisher confirms/NACKs/returns, consumer ACKs/redeliveries.
- Memory/disk resource alarms, storage errors, connection failures.

**Business recovery:**

- Outbox pending/oldest age, total events in the recovery window.
- Emitted event IDs, target-committed IDs, missing IDs per reconciliation.
- Duplicate suppression counts, version conflicts, business error rates.
- Untriaged DLQ depth, retry attempts, external payment/invoice results.
- End-to-end latency from event creation to business commit.

### 18.1. Common False Conclusions

| Seen on Dashboard | Do Not Assume | Check Instead |
|---|---|---|
| Queue `ready=0` | Every event reached the queue | Outbox, publisher returns, source IDs |
| `Consumer count > 0` | Consumers are committing work | Handler duration, DB commits |
| High ACK rate | Many unique new events succeeded | Dedup count, business goodput |
| `DLQ=0` | Zero lost failed messages | DLX routing, error logs, drop policies |
| Broker nodes healthy | DR is complete | Cross-system reconciliation |
| Outbox `NEW=0` | Zero missing events | `SENT` rows post-snapshot, event archive |

**Never silence all alerts during DR.** You may temporarily mute expected backlog alerts, yet keep resource alarms, publisher timeouts, lost consumers, DLQs, and reconciliation mismatches active.

## 19. Coordinating a DR Incident Runbook

1. **Halt destructive actions:** forbid purges, node resets, or volume deletions without evidence and approval.
2. **Classify the failure:** node loss, lost quorum, deleted queue, storage corruption, cluster loss, or bad definitions?
3. **Determine recovery point and RPO/RTO:** which backups are valid, and where do event archives begin?
4. **Pick Runbook A or B:** clean topology + replay, or verified physical restore.
5. **Isolate the restore target:** keep live traffic out until restoration completes.
6. **Restore platform:** broker nodes, storage, TLS, plugins, vhosts, permissions, topology.
7. **Technical verification:** publish confirms/returns, listeners, queue routing, DLX, consumer ACKs.
8. **Compute business delta:** source and target may have distinct recovery points; locate gaps and duplicates.
9. **Rate-limited replay:** keep original `eventId`s, proper ordering/partitioning, and watch downstream capacity.
10. **Verify data:** business ledgers, invoice/payment outcomes, inbox/outbox/DLQ.
11. **Approve traffic resumption:** application/platform/business/SRE sign off per ownership.
12. **Postmortem:** record actual RPO/RTO, backup integrity, runbook/script gaps, alert rules, and controls.

If data loss exceeds RPO because backups or replay sources fell short, **transparently report loss scope and reconciliation plans** instead of declaring success just because RabbitMQ started.

## 20. Rehearsing Backup/Restore and Fault Injection

Run all destructive exercises strictly in **isolated staging** with synthetic data and test brokers/vhosts/databases. Never execute `reset`, `purge`, queue deletion, or production backup overwrites outside approved change windows.

### Scenario A — Export/Import Definitions on a Clean Cluster

1. Create vhost, exchange, queue, binding, and policy in test.
2. Export definitions; record checksum and metadata.
3. Spin up a separate clean cluster and import definitions.
4. Verify queue type, durable flag, arguments, bindings, and permissions.
5. Publish/consume a test event with a clear ID.

**Expected:** topology is recreated, while **old messages do not magically reappear**.

### Scenario B — Queue with 1,000 Messages, Definitions Backup Only

1. Publish 1,000 messages to a durable test queue.
2. Export definitions without backing up the message store.
3. Create an empty cluster and import definitions.
4. Observe the queue exists without the 1,000 prior messages.
5. Check whether the event archive/outbox holds payloads to replay.

**Expected:** demonstrates the exact boundary of definitions backups.

### Scenario C — Accidentally Deleted Binding

1. In staging, delete the binding between exchange and work queue.
2. Publish with `mandatory`/returns enabled.
3. Inspect returned messages or broker routing outcomes.
4. Restore the binding from approved configuration sources.
5. Check whether events published during the outage require replay.

**Expected:** fixing topology does not retroactively recover previously unroutable events.

### Scenario D — Real Physical Backup Restore

1. Use a snapshot mechanism verified for the target queue type/version.
2. Record recovery point, cluster identities, and checksum.
3. Restore into a fully isolated cluster.
4. Verify node membership/quorum, message counts, and readable payloads.
5. Publish/consume and verify publisher confirms and consumer ACKs.
6. Measure real RTO and data delta relative to the recovery point.

**Expected:** proves backups **actually restore**, rather than merely copying files.

### Scenario E — Broker Rolled Back While Outbox Marked `SENT`

1. Capture test snapshot at `t0`.
2. After `t0`, write `E42` to outbox, publish, and mark `SENT`.
3. Restore broker to `t0` while keeping the current source DB.
4. Observe `E42` is missing from the broker yet marked `SENT` in DB.
5. Reconciliation spots missing `E42` and replays with the **same `eventId`**.
6. Verify downstream commits once or skips duplicates safely.

**Expected:** replay windows cannot look solely at outbox `NEW` rows.

### Scenario F — Broker Restore Reintroduces Already-ACKed Messages

1. Snapshot broker while `E43` sits in the queue.
2. Consumer processes `E43`, commits DB, and ACKs.
3. Restore test broker to the snapshot containing `E43`.
4. Let `E43` redeliver.
5. Inbox unique constraint detects prior processing.

**Expected:** zero duplicate business effects after broker rollback.

### Scenario G — Target DB Restored Back While Broker Stays Current

1. Consumer processes and ACKs `E44`.
2. Restore only the target DB to before `E44` committed.
3. Confirm broker no longer holds `E44`.
4. Reconciliation catches missing business work and triggers replay/compensation.
5. Confirm source and target regain consistency.

**Expected:** a healthy broker does not imply complete business state.

### Scenario H — Conflicting Definitions on Import

1. Create a test queue with current queue type/TTL/DLX.
2. Attempt importing definitions with differing arguments or missing plugins.
3. Record errors and admin tool behavior.
4. Apply a valid migration plan without deleting populated queues.
5. Re-verify topology and smoke-test.

**Expected:** definitions import does not auto-migrate incompatible queues/policies.

### Scenario I — DLQ Lost During Topology Rebuild

1. Route a failed message to a terminal test DLQ.
2. Export definitions and stand up a new cluster.
3. Observe the DLQ exists without old failed messages.
4. Recover from protected storage or the event archive.
5. Selectively replay once the root bug is fixed.

**Expected:** DLQs also need data retention and backup policies.

### Scenario J — Cluster Boots Yet App Cannot Connect

1. Rebuild broker from IaC/definitions.
2. Deliberately omit vhost permissions or truststore on the test app.
3. Observe auth/TLS/authorization errors.
4. Restore credentials/permissions per procedure.
5. Verify publisher, listener, and `RabbitAdmin` hold only needed rights.

**Expected:** cluster startup is not the DR finish line.

### Scenario K — Overly Fast Replay Triggers Resource Alarms

1. Build a large test event archive.
2. Replay faster than consumers can drain.
3. Watch queue bytes, disk/memory watermarks, and publisher confirms.
4. Apply rate limits/bulkheads and lower concurrency if downstream saturates.
5. Verify backlog drains without lost or duplicate business effects.

**Expected:** DR needs backpressure, not blind max-speed replay.

### Scenario L — Corrupted or Undecryptable Backup

1. During a drill, simulate a missing backup or inaccessible decryption key.
2. Confirm preflight checks catch integrity/access failures early.
3. Switch to the predefined fallback plan without destructive guesswork.
4. Record real RPO/RTO after switching paths.
5. Update backup alerts, access controls, and restore drills.

**Expected:** DR workflows include fallback paths and early failure detection.

## 21. Common Operational Mistakes

| Mistake | Consequence | Correct Action |
|---|---|---|
| Calling definitions export a full backup | Loses all queued messages | Separate config, broker data, and business sources |
| Treating quorum replication as a backup | Logical deletes or cluster loss still destroys data | Combine HA with tested backups/replay |
| Copying a live node's data dir as a snapshot | Risk of inconsistent files/metadata | Use supported snapshot procedures and DR drills |
| Restoring a whole quorum from one replica snapshot | Invalid cluster state | Follow cluster-aware procedures |
| Blindly importing definitions over physical restore | Conflicting queue arguments/policies | Choose one explicit restore path |
| Replaying only `NEW` outbox rows | `SENT` events post-snapshot are lost | Keep archives and replay/reconcile by recovery point |
| Comparing only total message/event counts | Missing and duplicate events cancel out in totals | Reconcile by `eventId`/version |
| Restoring broker while ignoring DB recovery point | Missing or duplicate side effects | Cross-system reconciliation |
| Replaying messages with fresh IDs | Deduplication fails | Keep stable IDs, inbox, and idempotency |
| Leaving DLQs unprotected | Untriaged failed messages vanish | Enforce DLQ retention/quarantine |
| Storing backups on the same broker volume | Losing primary storage loses backups | Use offsite / cross-fault-domain storage |
| Skipping restore drills | Backups fail on wrong version or missing keys | Run regular restore drills |
| Disabling all monitoring during DR | Misses resource alarms and replay errors | Keep critical alerts active |
| Declaring done on "broker green" | Business may still miss invoices | Require reconciliation sign-off |

## 22. Pre-Production Checklist

- [ ] Inventory exists for clusters/vhosts/exchanges/queues/bindings/DLQs/policies and owners.
- [ ] RPO/RTO defined per business flow with matching backup/replay plans.
- [ ] Definitions exported, encrypted, stored cross-fault-domain, checksummed, and import-tested.
- [ ] IaC/GitOps tracks broker configs, plugins, TLS, policies, and permissions.
- [ ] Any physical data backup has verified consistency and restore on matching versions/queue types.
- [ ] Team recognizes quorum/stream replication as HA, not backup.
- [ ] Team does not treat durable queues/persistent messages as protection against logical deletes.
- [ ] Business DBs have backups/PITR with clear recovery points.
- [ ] Outbox/event archives retain payloads and `SENT` events across the replay window.
- [ ] Consumers enforce stable event IDs, inbox tables, transactions, and post-commit ACKs.
- [ ] Non-DB side effects enforce idempotency keys and reconciliation.
- [ ] Critical DLQs and retry queues have retention/quarantine policies.
- [ ] Logical rebuild and physical restore runbooks are separate with an explicit decision gate.
- [ ] Backups are encrypted, integrity-tested, and decryptable during DR.
- [ ] Dashboards cover both broker health and business reconciliation (confirms/returns/ACKs/DLQ).
- [ ] Tested queue deletion, missing bindings, broker rollback, DB rollback, and replay duplicates.
- [ ] RTO measured up to **business commit**, not just broker boot.
- [ ] Owners/approvers defined for purge/delete/replay plus postmortem procedures.

## 23. References and Summary

When writing runbooks, verify official documentation for your exact **RabbitMQ version, queue types, and tooling**:

- [RabbitMQ — Definitions](https://www.rabbitmq.com/docs/definitions)
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)

**Definitions backups** rebuild configuration yet **contain zero historical messages**. **Broker data backups** require verified consistency and cluster-aware restores. **Replaying from an outbox/event store** can reconstruct missing events when sources survive, provided you account for `SENT` events and differing DB recovery points. **Quorum replication, durable queues, publisher confirms, consumer ACKs, and DLQs** each protect narrow scopes and never replace backups.

In **SPRING_AMQP**, the application team owns message identity, transactions, inbox/outbox, replay, and business reconciliation; the platform team owns RabbitMQ infrastructure, topology/definitions, and broker restore runbooks; infra/security protects storage and secrets; business owners approve RPO/RTO and final business outcomes.

After a disaster, the question is not just **"Is RabbitMQ back up?"**—it is **"Is topology valid, which messages exist or are missing relative to sources, which business effects committed, which events need replay, and who signed off that data is consistent again?"**
