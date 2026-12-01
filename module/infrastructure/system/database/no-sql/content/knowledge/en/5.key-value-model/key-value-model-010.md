# Evaluating Durability When Using a Key–Value Store as a Primary Data Source

## 1. Why Must a Key–Value System Be Evaluated Separately for Durability?

In the **key–value model**, applications look up data through an identifier key:

~~~text
user:U102:profile    -> {"name":"An","status":"ACTIVE"}
cart:U102            -> {"items":[{"sku":"P10","qty":2}]}
order:O9001          -> {"userId":"U102","status":"PAID"}
~~~

Key-based reads and writes are typically simple, fast, and scalable. Consequently, many engineering teams consider promoting a key–value store from a **cache** to a **primary data source (system of record / source of truth)**.

Yet "fast reads" and "data survives a restart" are not enough to conclude that a database provides business-grade durability. When acting as a system of record, the system must answer:

> Once the application receives a write acknowledgement, does that data survive process crashes, host hardware failure, network partitions, or an entire availability zone going down? If data loss or accidental deletion happens, to what point in time can the system recover, how quickly, and what evidence verifies the recovery?

There is no single answer across all NoSQL/key–value stores. An **in-memory cache without persistence**, **Redis with RDB/AOF**, an **embedded/disk-first key–value engine**, and a **managed key–value service with replicated storage** offer vastly different write-acknowledgement and recovery contracts.

### 1.1. How Does a Cache Differ from a System of Record?

Consider the same shopping cart:

- If a relational database holds the canonical cart and the key–value store holds only a cached copy, losing a cache key can be recovered from the source system. Users see brief latency while canonical data remains intact.
- If the key–value store is the **sole** place storing the cart, losing a key means losing business data unless recoverable backups exist.

For paid orders, ledgers, credit limits, or paid access entitlements, losing one record carries far steeper consequences than re-creating a login session. **The severity of data loss**—not the database product name—determines required durability.

## 2. Distinguishing Properties Often Conflated

| Property | Verification Question | Example |
|---|---|---|
| **Durability** | Do acknowledged writes survive the promised failure scenarios? | Server restarts yet committed orders remain |
| **Consistency** | Which version does a read observe, and are invariants preserved? | Two concurrent updates cannot overwrite a balance incorrectly |
| **Availability** | Does the service keep responding when components fail? | Losing one node does not halt request handling |
| **Recoverability** | Can data and service be restored after failures or human mistakes? | Restoring records to a point before accidental deletion |
| **Integrity** | Does data obey relationships and business rules? | No `PAID` status exists without a transaction reference |
| **Persistence** | Does a mechanism flush in-memory state onto storage media? | Append log synced to disk |

**Persistence is one mechanism contributing to durability, not the whole guarantee.** A file on disk sitting on a destroyed single server still loses everything. Multiple replicas receiving the same mistaken delete command still erase the data everywhere. Backups never tested via restore give zero certainty of recovery.

Similarly, strongly consistent reads do not guarantee writes survive disk failure; durable writes alone do not solve concurrent updates or multi-key transactions.

## 3. Defining the Write Durability Contract

Before evaluating products, clarify what **success** means. A write may traverse these layers:

~~~mermaid
flowchart TD
    A["App sends PUT(key, value)"] --> B["Receiving node"]
    B --> C["Update in-memory state"]
    C --> D["Write log / storage structure"]
    D --> E["Sync to storage device"]
    E --> F["Replicate to peer nodes"]
    F --> G["Acknowledge write to app"]
~~~

This diagram shows possible stages only; **the actual order and which stages must finish before returning an ACK depend on the DBMS, configuration, and operation**. Some products ACK right after memory updates. Some wait for a local log. Some wait for quorum/consensus across replicas. Never deduce this behavior merely from a database running three nodes.

### Example of a Data-Loss Window

Suppose a store writes to memory and flushes logs to disk periodically:

~~~text
10:00:00.000  Client writes order:O9001 = PAID
10:00:00.010  Server returns OK
10:00:00.350  Server loses power
10:00:01.000  Scheduled log sync had not happened yet
~~~

Because the ACK at **10:00:00.010** did not wait for durable storage, the record can vanish on reboot. The gap between returning an ACK and the write reaching committed durable media is a **data-loss window**.

Even when writes sync to disk, consider whole-disk failure, whole-host failure, datacenter outages, and leader failover. The promise "write succeeded" means something only when **covered failure modes** and **ACK preconditions** are explicitly stated.

## 4. Building a Failure Matrix Before Selecting a Product

Different failures carry starkly different impacts:

| Failure Mode | What to Verify | Risk If Unprotected |
|---|---|---|
| Application restart | Does the database live independently of app processes? | Loss of in-process memory state |
| Database process crash | Were logs/state flushed and does recovery work cleanly? | Loss of unpersisted writes; corrupted logs or slow restarts |
| Sudden node power loss | Does ACK wait for durable writes? | Loss of already-acknowledged writes |
| Disk / host failure | Are replicas placed in separate fault domains? | Total loss of data on that host |
| Leader fails, replica promoted | Does the promoted replica hold every ACKed write? | Acknowledged writes vanish after failover |
| Network partition | What are quorum and availability policies? | Split-brain conflicting writes, rejected writes, or stale reads |
| Entire availability-zone outage | Does cross-zone replication/recovery meet targets? | Service outage or zone-wide data loss |
| Accidental delete / overwrite bug | Are versioning, PITR, and isolated backups available? | Replicas dutifully replicate bad deletes/overwrites |
| Logical data corruption | Can a targeted subset of keys be detected and restored? | Bad values replicate cleanly everywhere |
| Operator error | Are restores rehearsed and access-controlled? | Backups exist yet cannot be restored properly |

Not every application needs identical protection against every failure mode. An engagement counter may tolerate losing a few seconds; a financial ledger cannot silently lose acknowledged entries.

## 5. RPO and RTO: Turning Vague Wishes into Targets

Two essential metrics when evaluating a system of record:

**RPO (Recovery Point Objective)** is the maximum acceptable data loss, usually expressed in time. An RPO of 5 minutes means that under in-scope failures, the business tolerates rolling back at most 5 minutes of data. **RPO = 0** targets zero loss of committed records under the defined failure scope.

**RTO (Recovery Time Objective)** is the target time to restore service to acceptable operational levels after an incident.

Illustrative targets across three datasets:

| Dataset | Characteristics | Hypothetical Target for Discussion |
|---|---|---|
| Product recommendation cache | Reconstructible from primary source | Can lose entire cache; RTO equals warm-up time |
| Unpaid shopping cart | User frustration if lost | Small RPO; short RTO for checkout UX |
| Paid orders | Financial and audit obligations | Strict write guarantees; RPO typically near or at 0 for defined failures |

These are **classification examples**, not default SLAs for every business. RPO/RTO must be approved by business owners and verified through drills.

Beyond RPO/RTO, specify:

- Failure scope: process, node, availability zone, or whole region?
- Does "zero data loss" cover ACKed writes, or also in-flight requests interrupted by network drops?
- Under what environment and dataset size are targets measured?
- Who owns detecting loss, executing restores, and reconciling state?

You cannot evaluate RPO merely by reading a backup frequency setting. Normal-operation write durability, failover write loss, and recovery from human mistakes are three separate dimensions.

## 6. How Key–Value Systems Store Data and Their Trade-Offs

### 6.1. In-Memory Only

A store keeping all data in RAM with persistence disabled offers low latency, yet data vanishes whenever processes or machines reset. This suits caches, short-lived sessions, or recomputable data.

If used on a primary path, durability must be enforced elsewhere—such as synchronously persisting to a durable store prior to ACK. Otherwise, it remains a **volatile store**.

### 6.2. Periodic Snapshots

Snapshots write point-in-time database state to disk. If the latest snapshot ran at **10:00** and power fails at **10:07**, mutations after 10:00 are lost without supplementary logging.

Snapshots help restarts, point-in-time backups, and bounding log replay. However, sparser snapshots widen the potential loss window. Snapshotting also consumes CPU, RAM, and I/O, and may not scale cleanly for every dataset size.

### 6.3. Append-Only Log / Write-Ahead Log

Another approach logs every command or mutation. On restart, the system replays the log to rebuild state. Distinguish three steps:

1. Writing to the OS page buffer.
2. Asking the OS to flush data to the storage device (e.g., `fsync`).
3. Hardware/filesystem/storage-layer guarantees on synced writes.

Buffering without `fsync` still risks losing data on power loss. Syncing more frequently shrinks the loss window at the cost of higher write latency or I/O. You must also manage log corruption/truncation, replay speed, compaction/rewriting, and disk exhaustion.

### 6.4. Disk-Based Durable Engines

Some key–value engines are engineered as durable stores from the ground up using WALs, SSTables/B-trees/LSM-trees, or similar designs. They can place durable persistence directly in the write-ACK path and support crash recovery.

Even so, **a durable engine on one disk** does not protect against whole-host failure or zone outages. Evaluate replication, transactions, checksums, backups, recoverability, and full-system operations.

### 6.5. Managed Key–Value Services

Managed services often provide replicated storage, automated failover, backups, or point-in-time recovery. Yet "managed" does not automatically mean RPO = 0, immunity to operator errors, or zero configuration needed.

Read official documentation for your **exact product, deployment region, and configuration mode** covering:

- Write acknowledgement conditions.
- Consistency and replication models.
- Transaction and conditional-write limits.
- Backup, PITR, retention, and restore policies.
- Covered failure modes and SLA exclusions.
- Behavior when capacity runs out or quorum is lost.

## 7. Example: Evaluating Redis as a Primary Data Source

Redis clearly illustrates the gap between **a key–value store with persistence** and **business-required durability**. Common persistence modes:

| Mechanism | Meaning | Risks to Weigh |
|---|---|---|
| Persistence disabled | Data lives primarily in memory | Restarts/crashes can wipe all data |
| RDB snapshots | Scheduled/conditional point-in-time dumps | Writes since the latest snapshot can be lost |
| AOF, periodic sync | Logs mutations and syncs periodically | Window of ACKed writes not yet flushed to disk |
| AOF, sync on every write | Shrinks local-crash loss window | Higher I/O/latency cost; still must assess host failure, replication, storage stack |
| RDB + AOF combined | Complementary recovery mechanisms | Does not eliminate misconfiguration, disk loss, failover gaps, or accidental deletes |

Illustrative Redis configuration snippet:

~~~conf
# Illustrates option meaning only; not a complete production config.
appendonly yes
appendfsync everysec
~~~

This setting typically triggers periodic AOF syncing (e.g., every second), balancing throughput against local crash exposure. Never interpret it as "every OK write is immediately fsynced" or "at most one exact second can ever be lost under all circumstances."

With Redis replication, replicas often receive updates **asynchronously**. If the primary ACKs a write and crashes before the promoted replica receives it, failover loses that ACKed write. Waiting for replica acknowledgements reduces loss risk, yet **a replica receiving bytes in memory differs from durable disk persistence**; verify the exact contract of every command and mechanism.

Additionally:

- Redis supports **expire/TTL**. Accidentally attaching a TTL to primary records causes configured disappearance.
- Redis applies **eviction policies** at memory limits. Primary records must not be silently evicted like caches; choosing no-eviction means **writes fail** once RAM fills, requiring strict capacity planning.
- Single-key commands are atomic within Redis, yet multi-key business workflows require appropriate transactions or conditional mechanisms; single-command atomicity does not make multi-step workflows atomic.
- When recovering from AOF/RDB, verify startup duration, RAM headroom, and handling of corrupted or truncated files.

Thus Redis can power important stateful workloads when engineered properly, yet **never assume a cache-oriented configuration suits ledgers, paid orders, or irreplaceable unique records**.

## 8. Replication Does Not Automatically Mean Durable Writes

Suppose a cluster has primary P and two replicas R1, R2:

~~~mermaid
sequenceDiagram
    participant C as Application
    participant P as Primary P
    participant R1 as Replica R1
    participant R2 as Replica R2
    C->>P: PUT(K, V2)
    P-->>C: OK
    P-->>R1: Ship mutation V2
    Note over P,R2: Primary crashes before R2 receives V2
    Note over R1,R2: Failover outcome depends on promoted replica and ACK rules
~~~

If the client receives OK before updates replicate—or before the replica elected during failover holds the latest version—an acknowledged write can vanish after leader election.

Key factors to verify in DBMS documentation:

**Synchronous or asynchronous replication?** Do writes wait for replicas? Do they wait for in-memory receipt or durable disk flush?

**How many copies must acknowledge?** One node, a majority/quorum, or all? Quorum numbers are meaningful only when read quorums, write quorums, leader election, and recovery rules align consistently.

**What does failover protect?** Which nodes may become leader? During network partitions, are dual leaders prevented from accepting conflicting writes? Are committed records guaranteed never to roll back?

**Where are replicas placed?** Three replicas on one physical host offer little protection against host failure; three replicas in one zone do not automatically survive a zone outage.

**What is read lag?** Applications may need read-your-writes, whereas reading a lagging replica returns stale data. This is a distinct consistency requirement even when the primary write is durable.

Consensus- or durable-quorum-based systems can provide stronger durability within defined fault models when configured properly and quorum holds. When quorum is lost, a safety-first system **rejects writes**—trading some availability to avoid issuing unkeepable ACKs.

## 9. Non-Crash Ways Data Gets Lost

Infrastructure faults are only one risk category. When a key–value store acts as the system of record, these failures matter just as much:

### 9.1. Expiration or Automatic Eviction

A developer adds a 24-hour TTL to **order:O9001** to save memory; the next day the order disappears per policy. Healthy replicas faithfully replicate that deletion too. This is **logical data loss**, not a disk crash.

For primary data, TTLs must reflect deliberate business retention and auditing rules—never arbitrary cleanup.

### 9.2. Overwrites from Concurrent Operations

Two requests both read a counter of 5:

~~~text
Client A: GET counter -> 5
Client B: GET counter -> 5
Client A: PUT counter = 6
Client B: PUT counter = 6
~~~

The stored result is 6 instead of 7, even though both PUTs persisted durably to disk. Durability does not prevent **lost updates**.

Use atomic increments, compare-and-set (CAS), conditional writes, or optimistic versioning when supported and aligned with business rules. Across multiple keys, verify multi-item atomicity and transaction limits.

### 9.3. Accidental Deletion and Buggy Migrations

A bulk delete targeting the wrong prefix, a flawed migration script, or overwriting records with an incompatible schema version will all be replicated cleanly across every replica.

Replicas keep services available during node failures; **point-in-time backups** and recovery plans rescue application-level mistakes. Never confuse these two roles.

### 9.4. Ambiguous Key Lifecycles

If one record can be mutated live, expired by TTL, and recreated by a background replay job, deleted records can "resurrect" or old versions can overwrite newer ones.

A system of record requires explicit ownership, versioning, update ordering, idempotency, and lifecycle contracts.

## 10. Atomicity and Business Invariants Across Multiple Keys

A key–value store may guarantee an atomic single **PUT(key, value)** without guaranteeing:

~~~text
PUT(order:O9001, {status: "PAID"})
PUT(inventory:P10, {quantity: 8})
PUT(payment:TX100, {status: "CAPTURED"})
~~~

If all three belong to one order transaction, the system must handle the first write succeeding while subsequent writes fail. Making each individual PUT more durable merely makes **half-finished state** persist more reliably.

Three architectural options depending on the problem:

1. **Co-locate data sharing a transaction boundary into one value/aggregate** if size and access patterns permit, updating via version/CAS. This does not enforce invariants spanning outside the aggregate.
2. **Use multi-key transactions** if the product supports them with suitable scope, error handling, size limits, and durability.
3. **Design stateful multi-step workflows with idempotency and compensation** when spanning multiple databases or external services—for example, third-party payment gateways cannot join a key–value store's internal transaction.

### Conditional Update Example

Suppose each shopping cart carries a version:

~~~json
{
  "cartId": "CART-72",
  "version": 7,
  "items": [
    {"sku": "P10", "quantity": 2}
  ]
}
~~~

The application reads version 7 and wants to update items:

~~~text
CAS(
  key = "cart:CART-72",
  expectedVersion = 7,
  newValue = { version: 8, items: [...] }
)
~~~

If another request already bumped the cart to version 8, the conditional update must fail so the second caller re-reads and recomputes. This is a **behavioral pattern**, not universal syntax across all key–value stores; conditional atomicity depends on the specific product.

Remember: version/CAS prevents concurrent overwrites within a record, while crash survival remains a separate durability requirement.

## 11. Write Protocols and Retries Must Fit a System of Record

When a client sends a write and loses the connection before receiving a reply, two outcomes are possible:

- The server never applied the write.
- The server applied and persisted the write, yet the ACK was lost in transit.

Applications **cannot equate timeouts with failures**. Retrying "deduct 100,000 VND" without idempotency risks deducting twice.

Example workflow using an **idempotency key**:

~~~text
Request: paymentId=TX100, idempotencyKey=PAY#TX100, amount=100000

1. Check recorded outcome for PAY#TX100.
2. If not yet processed, apply update via appropriate atomic condition/transaction.
3. Persist status and result bound to PAY#TX100.
4. On retries with the same key, return the stored result instead of executing twice.
~~~

The critical point is **coupling steps 2 and 3 within a strong enough consistency boundary**. Storing idempotency keys in one system while moving money in another without coordinated design still leaves a failure gap between steps.

For financial data, evaluate the full **transaction boundary and reconciliation system**, not just single PUT calls.

## 12. Backups, Point-in-Time Recovery, and Verified Restores

When a key–value store is the source of truth, you must recover from **logical corruption and accidental deletes**, not just single-node crashes.

### 12.1. Which Protections Are Needed?

| Safeguard | Best Protects Against | Limitations |
|---|---|---|
| Replicas | Node failure, read scaling, leader failover per design | Replicates bad writes and accidental deletes too |
| Snapshots / backups | Restoring a saved checkpoint | Loses mutations after the checkpoint |
| Point-in-time recovery (PITR) | Restoring close to right before a logical error | Requires log retention, complete logs, and tested restore procedures |
| Off-fault-domain backup storage | Infrastructure, account, or primary-region loss | Adds cost, encryption-key management, and restore time |
| Versioning / audit logs | Tracing changes and restoring individual records | Storage cost; logs must be protected from tampering/deletion |
| Periodic restore drills | Catching broken backups and unrunnable procedures | Requires isolated environments, time, and realistic datasets |

**Never equate "backups exist" with "recovery works."** Test restores into an isolated environment, checking key counts, checksums or business invariants, access permissions, configs, and startup times.

### 12.2. Questions Every Backup Strategy Must Answer

- Are backups taken as **consistent snapshots**, or can writes interleave mid-backup?
- Do backups include configs, index definitions, TTLs, metadata, and version histories—or values only?
- How are backups encrypted, and are decryption keys safely backed up and recoverable?
- How long are backups retained, are they isolated from production credentials, and protected against accidental deletion?
- Can you restore **one key**, **one tenant**, **a whole cluster**, or only the entire dataset?
- How close to an incident can PITR recover, with what lag and limits?
- After restoring, how do you stop old consumers or jobs from overwriting freshly restored data?

A solid restore runbook also specifies when to **freeze writes**, how to validate consistency, component startup order, and when to reopen user traffic.

### 12.3. Accidental Deletion Example

~~~text
09:00  Backup exists
10:10  System commits 2,000 valid new orders
10:15  Buggy script deletes "order:*" keys
10:20  Mistake discovered
~~~

Restoring only the 09:00 snapshot discards the 2,000 valid orders written afterward. With PITR up to right before **10:15**, data loss shrinks dramatically—though you still must reconcile valid writes occurring after the mistake.

In practice, you may restore to a staging environment, extract the deleted records, merge them carefully with post-incident writes, and reconcile. That is why **partial recovery and change logs** are so valuable for systems of record.

## 13. Capacity and Data Lifecycle Are Also Durability Concerns

A primarily in-memory key–value store can exhaust RAM as data grows. Configured as a cache, it evicts keys; configured with no eviction, writes fail. **Both failure modes must be forecasted**, monitored, and tested.

When sizing capacity, never sum JSON/value bytes alone:

~~~text
Total capacity ≈
  key data + value data
  + engine metadata/overhead
  + indexes, logs, snapshots
  + replicas
  + buffer and headroom for rewrites/compaction/restores
~~~

This is a qualitative checklist. Measure real footprints with representative data, since tiny keys incur steep relative overhead while snapshots and compaction cause transient storage spikes.

### TTL and Retention Must Be Business Decisions

| Data | Principle-Based TTL / Retention |
|---|---|
| Query result cache | Can expire and rebuild from source |
| Session tokens | Expire per security and login policy |
| Shopping carts | Clear expiration policy with recovery considerations |
| Orders, invoices | Follow legal retention, auditing, and compliance periods |
| Transaction logs | Retain long enough for reconciliation, audits, and recovery |

For authoritative data, keys must **never expire unintentionally**, and deletions must follow explicit procedures. Where privacy laws or retention caps mandate deletion, backups and replicas must comply too.

## 14. Architecture Illustrations: Key–Value as Cache vs. System of Record

### 14.1. Key–Value as Cache

~~~mermaid
flowchart LR
    A[API] --> K[(Key–value cache)]
    A --> DB[(Authoritative database)]
    K -. "cache miss" .-> A
    DB --> A
~~~

When cache data is lost, the application reloads from the primary DB. Design invalidation, TTLs, stampede protection, and slow-source handling, knowing **cache loss never destroys canonical business data**.

### 14.2. Key–Value as Primary Data Source

~~~mermaid
flowchart TD
    A["API"] --> B["Conditional write / suitable transaction"]
    B --> K[("Primary key–value store")]
    K --> R[("Replicas / fault-tolerant storage")]
    K --> L["Logs / backups / PITR"]
    L --> S[("Isolated backup store")]
    O["Monitoring and restore drills"] --> K
    O --> S
~~~

This diagram illustrates **capabilities to evaluate**, not an automatic durability guarantee. Replicated storage, logs, and backups help only if ACK contracts, configs, fault coverage, and restore procedures meet your requirements.

A managed durable key–value service may handle several boxes in this diagram so you need not build them from scratch. Still, defining RPO/RTO, access models, permissions, and testing restores remain the team's responsibility.

## 15. Three Practical Selection Scenarios

### Scenario A: Reconstructible Data

**Problem:** Storing recommendation scores, heavily read profile caches, and temporary counters.

**Assessment:** If lost, the application can rebuild from authoritative sources. An in-memory key–value store with TTL usually fits well. Prioritize availability, warm-up speed, and memory bounds over per-write disk durability.

**Decision:** Use key–value as a read tier or derived data. No need to promote a cache to source of truth.

### Scenario B: Key-Centric Business Data with Single-Item Writes Needing Durability

**Problem:** Storing user settings or device states mostly read/written by ID. Updates usually affect one item at a time. Losing ACKed records matters significantly, yet cross-item referential constraints are minimal.

**Assessment:** A key–value/document store built for durable persistence—supporting conditional writes, replicas with explicit contracts, backup/PITR, and operational observability—can be a **sound system of record**.

**Conditions:** Verify covered failure modes, retry/idempotency behavior, recovery from bad data, quotas, cost, and read consistency. If secondary indexes update asynchronously, the app must tolerate or handle lag.

### Scenario C: Orders, Inventory, and Ledgers

**Problem:** Multi-line orders requiring simultaneous inventory deduction and payment reconciliation. Cross-record transactional correctness is critical.

**Assessment:** Beyond durability, the problem demands **transactions, cross-record invariants, relational queries, and auditing**. Unless the key–value system provides these guarantees cleanly and operationally simply, forcing it as sole source of truth pushes heavy complexity into application code.

**Typical sound decision:** Favor a relational database as the system of record for orders, inventory, and financial ledgers, while using key–value for caches, sessions, secondary indexes, or reconstructible read views. This is a guideline, not a blanket ban on key–value systems participating in critical transactions.

## 16. Evaluation Checklist Before Promoting Key–Value to Source of Truth

### Step 1: Classify Data and Loss Impact

Document each key family:

~~~text
Data name: DeviceState
Origin: device events
Reconstructible: partially
Impact of losing 1 update: alert state may be inaccurate
Read-your-writes needed: yes
Multi-key updates needed: no
Retention period: per product policy
~~~

Never lump every key in one database under one criticality tier. **Session caches**, **configuration**, **processed-command markers**, and **transaction ledgers** require different guarantees.

### Step 2: Define Explicit RPO/RTO and Fault Domains

For example: "Upon sudden loss of one node, zero ACKed writes are lost; service recovers within the approved operational window." If survival across an entire availability zone is required, design and test at zone scope.

### Step 3: Trace the ACK Path

Verify technical documentation and actual deployment config:

- Does ACK occur before or after durable persistence?
- Do replicas acknowledge writes, and at what level (memory vs. disk)?
- Can ACKed writes be lost on failover in any documented scenario?
- On quorum loss or full storage, does the system return errors or still ACK OK?

If clear answers are unavailable, **there is insufficient basis** to declare the store durable enough for that business criticality.

### Step 4: Verify Atomicity and Concurrency

List business invariants, e.g.:

~~~text
- Never process the same paymentId more than once.
- Document version must advance monotonically on successful updates.
- Deleting a parent must never leave dangling references.
- CONFIRMED status must correspond to verified confirmation data.
~~~

Determine which invariants can be protected by single-item atomic ops, CAS/conditional writes, or transactions, and which require distributed workflows and reconciliation. Evaluate timeout and retry semantics as well.

### Step 5: Design Backups, Restores, and Mistake Protection

Define retention, backup schedules, PITR, storage locations, permissions, encryption keys, and restore acceptance criteria. Rehearse on representative datasets to measure actual recovery times and verify restored state.

### Step 6: Evaluate Capacity Limits and Load Behavior

Measure full dataset footprint, write amplification, persistence CPU/I/O, p95/p99 latency, snapshot/compaction frequency, replica lag, failover behavior, and log-replay startup times. Test with realistic **hot-key skew**.

### Step 7: Define Operational Ownership and Alert Signals

Key signals to watch:

| Category | Suggested Signals |
|---|---|
| Writes | Error/timeout rates, latency, retries, conditional-write conflicts |
| Persistence | Log flush/fsync lag, disk write errors, snapshot backlog or duration |
| Replication | Replica lag, healthy replica count, leader/quorum health |
| Capacity | Used memory, free disk, evictions, dataset growth rate |
| Recovery | Latest valid backup age, restore-drill outcomes, recovery duration |
| Integrity | Anomalous record counts, reconciliation diffs, duplicate/stale versions |

Not every product exposes these exact metric names. Choose available telemetry reflecting real operational risks.

## 17. Sample Decision Matrix

| Criterion | Key–Value as Cache | Key–Value as System of Record | Relational DB as System of Record |
|---|---|---|---|
| Reconstructible if all data is lost? | Usually yes | Usually no | Usually no |
| Requires ACK-aligned durability policy? | Can be relaxed | **Mandatory evaluation** | **Mandatory evaluation** |
| Fast single-key updates | Typically strong | Typically strong | Yes, depending on schema/indexes |
| Multi-entity transactions | Rarely needed | Must verify supported scope | Typically a core strength |
| Foreign keys / JOINs / ad-hoc reporting | Not a goal | Product-dependent, often limited | Typically a core strength |
| Human-error & point-in-time recovery | Rebuild from source | Needs verified backup/PITR | Needs verified backup/PITR |
| Failover & ACKed-write loss | Often tolerable if cache rebuilds | Must follow explicit contract | Must follow explicit contract |
| Automatic TTL / eviction | Usually appropriate | Only if business rules permit | Governed by data policy |

This matrix does not imply all products in a column share identical features. Always compare your **exact deployment configuration** against business requirements.

## 18. Durability and Recovery Test Scenarios

When qualifying a candidate system of record, use an isolated test environment and synthetic datasets. A verification suite may include:

1. Write keys with **unique IDs, versions, and checksums**; include only writes receiving OK ACKs in the expected committed set.
2. Drive concurrent read/write traffic including conditional version updates and post-timeout retries.
3. Abruptly kill database processes in the testbed; after restart, verify every ACKed record covered by the product's crash guarantee.
4. Repeat with node/leader termination, simulated network partitions, or forced leader failover using product tooling.
5. Test full-disk/RAM exhaustion and degraded replication: verify the app receives explicit failure statuses rather than confusing timeouts with unapplied writes.
6. Intentionally delete or overwrite a test key group, restore into an isolated environment, and measure **recovery point, recovery duration, and completeness**.
7. Record limits, configurations, fault types, ACKed write counts, missing records, and any violated invariants.

Example results table to capture:

| Scenario | All ACKed Records Intact? | Recovery Time | Analysis Notes |
|---|---|---|---|
| Process crash | Measure empirically | Measure empirically | Flush/log timing, recovery errors |
| Primary node loss | Measure empirically | Measure empirically | Selected replica, lost ACKs, lag |
| Network partition | Measure empirically | Measure empirically | Writes accepted or rejected; conflicts |
| Accidental delete | Reconcile post-restore | Measure empirically | PITR precision, valid post-delete writes |
| Disk / RAM full | Observe failed commands | Measure empirically | Eviction, write errors, backlog |

These tests validate your specific deployment under measurement; they **do not prove absolute impossibility of data loss** under every conceivable failure. Cross-check results against official product guarantees and agreed RPO/RTO targets.

## 19. Reasoning Exercises

### Exercise 1: Snapshots Present, Yet Transactions Lost?

A key–value store takes a snapshot every 15 minutes. An application saves a new order at 10:12 and receives OK. The host suffers permanent hardware failure at 10:13; the latest snapshot is from 10:00 with no WAL or replicas.

**Question:** Are ACKed records guaranteed to survive? Does this fit a business requirement of zero lost confirmed orders?

**Hint:** There is no guarantee preserving writes between 10:00 and the crash under snapshot-only persistence. This fails zero-loss requirements without another durable persistence layer.

### Exercise 2: Do Three Replicas Replace Backups?

An engineer argues that a three-replica cluster needs no backups. Later, an admin script deletes the wrong key prefix, and the delete replicates to all three replicas.

**Question:** Which protections are missing?

**Hint:** Isolated backups, version history / PITR, tested restore procedures, and tight access/guardrails on destructive commands. Replicas mainly preserve availability during node failures; they faithfully replicate mistaken mutations too.

### Exercise 3: Durable Data, Wrong Balance?

Two requests concurrently read balance 500, each computes 400 after subtracting 100, and both PUT 400. Both PUTs persist durably.

**Question:** What went wrong?

**Hint:** A lost update from non-atomic read–modify–write; after two 100 deductions, the balance should be 300. Per-PUT durability never fixes concurrent update races.

### Exercise 4: Does Timeout Mean Safe to Re-Create?

A client sends an order-creation command; the server commits it but drops the response. The client times out and submits a fresh order with a new ID.

**Question:** How do you prevent creating duplicate orders?

**Hint:** Use a stable request identifier / idempotency key persisted atomically alongside the business state so retries return the original outcome or fail cleanly. Scope transaction boundaries carefully.

### Exercise 5: Choosing the System of Record

A platform stores three datasets: (a) login sessions expiring in 30 minutes, (b) device configurations retained for years and accessed mainly by ID, and (c) payment ledgers with linked multi-entry postings.

**Analysis hint:** (a) suits short-lived key–value storage; (b) can use a durable key–value store if ACKs, backups/restores, versioning, and access controls meet requirements; (c) involves multi-record transactions, strict invariants, auditing, and reconciliation—typically favoring relational or specialized transactional systems.

## 20. Conclusion

A key–value store can serve as a **primary data source** when the data model, access patterns, and **actual durability guarantees of the chosen product and configuration** align with the cost of data loss. Clearly define what counts as a successful write, which failures are tolerated, what loss is acceptable, how far back recovery reaches, how fast recovery runs, and how those guarantees are verified.

When evaluating, treat **ACKs and persistence**, **replication/failover**, **TTL/eviction**, **transactions and idempotency**, **backups/PITR**, **RPO/RTO**, and **real restore drills** as one unified checklist. A store is durable enough only when those guarantees match the business data entrusted to it—not merely because it reads fast or runs multiple replicas.
