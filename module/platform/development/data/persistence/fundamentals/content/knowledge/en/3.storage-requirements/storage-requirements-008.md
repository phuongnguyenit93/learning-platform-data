# Durability and Recoverability Requirements

A Java application writes an order, returns `201 Created`, and logs "saved". An hour later a disk fails; the next day a staff member accidentally bulk-deletes orders; over the weekend an entire deployment zone goes down. These three incidents demand **different guarantees**. A database can survive a process crash yet lose data if the entire host dies. A replicated cluster can stay online when one node fails yet faithfully replicate an accidental delete.

This lesson belongs to the **Storage Requirements** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. The module builds foundations for durable persistence in applications: data modeling, schemas, queries, and indexes; transactions, isolation, and concurrency control; Java persistence boundaries; connection errors, schema evolution, security, backups, and performance tuning. Here we focus on how to **specify, design, and verify durability and recoverability requirements** before selecting technologies or configurations.

After this lesson, learners will be able to:

- Distinguish a completed write statement, a committed transaction, and data surviving specific failure types.
- Define failure scope to tolerate, unit of data to recover, and business integrity constraints.
- Express RPO, RTO, and recovery requirements as concrete, measurable, testable criteria.
- Explain the roles and limits of WAL, durable storage, replicas, backups, snapshots, and point-in-time recovery.
- Design recovery testing, integrity reconciliation, and operational workflows in Java applications.

## 1. Durability and Recoverability Are Different Questions

**Durability** in transactions means committed changes survive failures covered by the storage system's **contract and configuration**. It is the **D** in ACID. Saying "the transaction committed" is not enough to claim data cannot be lost in any disaster.

**Recoverability** is the ability to restore data and service to a usable state after an incident. Recovery can involve log replay, automatic failover, backup restoration, applying transaction logs, rebuilding indexes, rerouting applications, and reconciling external systems.

| Dimension | Question to answer | Example evidence |
| --- | --- | --- |
| **Write durability** | Once confirmed, does the record survive JVM, DB, or OS crashes? | Commit configuration, transaction logs, crash/restart tests |
| **Node or device loss resilience** | Does losing one host, disk, or availability zone lose confirmed records? | Failure-domain diagram, replication mode, failover drills |
| **Logical error recovery** | Can we revert before a wrong `DELETE`, bad migration, or mistaken update? | Independent backups, PITR logs, restore drills |
| **Post-recovery integrity** | Does restored data satisfy business constraints and relationships? | Constraint checks, counts, checksums, ledgers, reconciliation |
| **Time to restore service** | How soon can users access the healthy service again? | Detection, recovery execution, verification, and traffic shift times |
| **Protection of recovery copies** | Can backups be read or deleted alongside the primary system? | Encryption, access control, isolated failure domain, immutable copies |

Some failures recover without restoring backups. For example, if the DB process is killed after WAL was durably written, the DB runs crash recovery automatically on startup. Conversely, if the DB and all replicas apply an accidental delete, historical backups or business-level recovery must be used.

**High availability, durability, and recoverability are three related goals that do not substitute for one another.** Failover restores service faster; backups retain history; commit settings decide what counts as a durable write. A system needs all three matched to its risks.

## 2. Requirements Must Specify Which Failures the System Tolerates

Avoid vague statements like "data must never be lost". Build a **failure model**: assume where faults happen, how far blast radius spreads, and which data must be protected.

| Failure | What can happen | Mechanisms typically examined |
| --- | --- | --- |
| Sudden JVM stop | Uncommitted in-memory app data vanishes | Out-of-process durable store, transactions, commit confirmation |
| DB process crash | Dirty pages not yet flushed to main datafiles; in-flight transactions | WAL/journal, crash recovery, verify committed transactions |
| OS/host power loss | Volatile write caches lose contents | Flush/fsync config, battery-backed hardware, controller cache settings |
| Single disk or node failure | Data in one failure domain becomes unreadable | Redundancy, replicas, restore from independent backups |
| Entire availability zone / data center loss | Multiple local copies fail together | Cross-zone fault isolation, cross-region replication if required |
| Network partition between nodes | Unclear which node may accept writes; risk of split cluster | Quorum/leader rules, fencing, explicit failover policy |
| Accidental delete, bad update, faulty migration | Erroneous transactions commit and replicate | Point-in-time recovery, historical snapshots, reversal workflows |
| Ransomware or compromised admin account | Both live data and online backups can be modified/deleted | Least privilege, isolated/immutable copies, key protection |
| Silent software data corruption | Newer backups also capture corrupted data before discovery | Multi-point retention, anomaly detection, restore from clean point |
| Disk exhaustion or broken backup chain | Writes/backups fail; cannot recover to needed point | Capacity headroom, alerts, backup/log chain monitoring |
| Both data store and dependencies fail | DB restored yet users still cannot use the service | App recovery plans, secrets, network, DNS, external dependencies |

A **failure domain** is a set of resources that can fail together. Two replicas on the same physical host or sharing one storage array do not protect against host/array failure. Two backups in one compromised account can be deleted together. Verify true independence of power, network, storage, admin credentials, and regions.

Not every dataset requires large-scale disaster protection. A user draft may tolerate losing the last unsaved edit, whereas financial transactions demand strict guarantees. Decide from business impact of loss and recovery cost, not from an unbounded "zero data loss" slogan.

## 3. What Does "Written Successfully" Mean at Each Layer?

Along the Java → DB write path, milestones carry different meanings:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant B as Database
    participant S as Storage
    C->>A: Order creation request
    A->>B: BEGIN / INSERT
    B-->>A: INSERT processed
    Note over A,B: Not committed while transaction remains open
    A->>B: COMMIT
    B->>S: Log/data per DB protocol and config
    S-->>B: Acknowledge per storage contract
    B-->>A: Commit outcome
    A-->>C: Return API response
```

This diagram is a **conceptual model**: exact ordering and sync waits depend on engine and configuration. Asynchronous commit modes can reply before logs reach durable storage.

- Calling `entityManager.persist(entity)` or `repository.save(entity)` may only register changes in the persistence context.
- `flush()` translates pending changes into SQL statements, **not a commit**. The transaction can still roll back.
- `executeUpdate()` may run inside an uncommitted transaction. JDBC `autoCommit=true` commits per statement, unlike explicit transaction boundaries.
- `Connection.commit()` returning success carries the guarantees of the configured DB and sync mode. It does not replace backups, cross-region replication, or protection against accidental deletes.
- HTTP `200`/`201` merely says the app sent a response; the application must align response timing with the write contract.
- If the network drops during commit, Java gets a `SQLException` even though the DB may or may not have committed. An **unknown** result does not mean rollback.

### Which Failures Do WAL and Flush Protect Against?

Most relational DBMSs use a **write-ahead log (WAL)** or equivalent journal. Recovery records are written to the log before main data pages are written to disk. On restart, the DB uses the log to redo committed transactions and undo uncommitted ones per engine rules.

The crucial point is **ensuring logs reach durable storage**. If configuration acknowledges commits before log sync completes, a power failure can lose acknowledged transactions. Even after syncing, the OS, disk controller, and storage hardware must honor flush/barrier semantics. Never deduce from "uses WAL" that "data can never be lost".

Direct file writes face similar traps. `Files.writeString(...)` returning does not prove file contents and metadata are power-fail safe; specific durability needs require evaluating `FileChannel.force(...)`, atomic rename/metadata durability, filesystem behavior, and hardware. Files in ephemeral container volumes vanish when a container is replaced even after successful writes.

## 4. RPO and RTO: Two Metrics That Must Be Defined Precisely

**RPO (Recovery Point Objective)** is the **maximum acceptable data loss**, measured as the time span between when an incident occurs and the newest valid recoverable point in data. RPO answers: *if forced to recover, how much recent work might have to be redone?*

**RTO (Recovery Time Objective)** is the **maximum acceptable service interruption** until recovery completes at the agreed service level. RTO answers: *how long until the service is usable again?*

| Metric | Well-formed requirement | What to avoid |
| --- | --- | --- |
| **RPO** | "On single availability-zone loss, lose at most 5 minutes of acknowledged changes." | "Replication is enabled so RPO = 0." |
| **RTO** | "On primary DB loss, restore order creation and lookup within 30 minutes from incident start." | "We have backups so RTO is low." |
| **Logical error recovery** | "Recover to a clean point prior to an accidental delete discovered within 7 days." | "Yesterday's backup covers any delete mistake." |
| **Integrity** | "After restore, zero orders lack line items; ledgers and balances reconcile." | "If DB accepts connections, restore succeeded." |

If your organization measures RTO from **detection** rather than **incident start**, document the definition explicitly and also track detection lag. Teams using differing start times cannot compare metrics meaningfully.

### Scenario Calculation

Suppose an incident happens at **14:00**. Operations recovers committed data up to **13:54** and restores verified service at **14:23**.

- **Observed data loss from recovery point:** 6 minutes.
- **Observed recovery time:** 23 minutes when measured from 14:00.
- Against targets **RPO ≤ 5 minutes, RTO ≤ 30 minutes**, the drill **missed RPO** even though it **met RTO**.

This assumes an incident with a single clean recovery point. If partial records are missing or multiple stores diverge, inspect **which entities and transactions** recovered rather than trusting a backup file's timestamp alone.

RPO and RTO are **objectives**, not guaranteed achievements. You cannot infer RPO solely from backup schedules if backups fail, lack consistency, or lack continuous log chains. Nor can you infer RTO without measuring root-cause triage, infrastructure provisioning, backup download/decryption, log replay, integrity checks, and traffic cutover.

### Classifying Data by Business Impact

Example in a retail system:

| Data type | Impact if lost | Clarifications needed before setting targets |
| --- | --- | --- |
| Confirmed orders | Lost transactions and disputes | Acceptable order loss, payment reconciliation, customer support |
| Balances, payment ledgers | Accounting discrepancies | Financial consistency rules, recovery and external reconciliation |
| Unpaid shopping carts | User inconvenience, reconstructible | Tolerable loss window, user expectations |
| Product recommendation cache | Usually rebuildable | Rebuild duration and UX impact |
| Customer-uploaded receipts/images | May be irrecoverable | Object durability, versioning, metadata links, backups |
| Operational and audit logs | Needed for investigations or compliance | Retention, immutability, security, and recovery policy |

Never invent numerical targets in isolation: **business owners** approve acceptable impact, while **engineering teams** prove what the design can achieve.

## 5. Layers of Protection: Each Layer Solves One Class of Failure

| Mechanism | Protects best against | Does not replace |
| --- | --- | --- |
| **Transactions and durable commit** | Process/DB crashes and engine-level atomicity | Zone loss, accidental deletes, logical corruption |
| **RAID or storage-level redundancy** | Certain disk/hardware failures within one storage system | Historical backups, failure-domain isolation, delete recovery |
| **Asynchronous replication** | Keeping another copy for reads/failover | Guaranteeing zero loss of recent commits on primary failure |
| **Synchronous / quorum replication** | Strengthening commit survival across node loss per config | Protection against propagated logical mistakes or all cross-region events |
| **Scheduled snapshots/backups** | Returning to recorded copy timestamps | Minute-level recovery between backups without logs |
| **Backups + continuous logs (PITR)** | Recovering to a valid point between base backups | Fast automatic recovery; missing/corrupt logs remain risks |
| **Isolated, immutable backups** | Zone loss or attackers destroying live data | Proving backups restore cleanly without drills |
| **Reconciliation and recovery drills** | Catching drift and validating recovery plans | Creating lost data when recovery sources are absent |

### Replicas Differ from Backups

Replicas apply changes from the source, including mistaken updates, `DROP TABLE`, or accidental deletes whenever replication ships those changes. Hence **replicas improve availability or survive host failures**, yet do not inherently provide historical rollback before mistakes.

Under asynchronous replication, the primary may confirm commits before replicas receive them. Failing over to a lagging replica loses recent acknowledged primary commits. Under synchronous/quorum replication, fault tolerance depends on node count, quorum math, write acknowledgment rules, networking, and leader election; trade-offs include higher write latency or unavailable writes if quorum is lost.

Failover must also prevent **split-brain**: two nodes simultaneously acting as primary and accepting conflicting writes. Leader election, fencing, epochs/terms, and runbooks must match the store and consistency guarantees.

### Backups Differ from Snapshots Attached to the Primary Host

Volume snapshots are valuable, yet if snapshots share the same account, failure zone, or delete permissions as live data, both can be lost together. Snapshots must also be **consistent**: copying files of an actively writing database outside engine backup protocols can yield an unrecoverable image.

A backup has value only when it can **actually be restored** with every required artifact: data, logs, config, metadata, encryption keys, compatible engine versions, and procedures.

## 6. Designing Backup and Point-in-Time Recovery Requirements

A backup strategy should explicitly answer:

1. **Scope:** which tables, databases, schemas, objects, indexes, attachments, configs, and metadata are protected? Which derived views can be rebuilt?
2. **Unit of consistency:** restore one DB, a table group, an app, or multiple services? Do foreign keys and cross-table invariants hold?
3. **Backup method:** full, incremental, differential, consistent snapshots, and matching transaction logs.
4. **Frequency and retention:** meets RPO and covers delayed discovery of logical errors; accounts for failed backups and transfer lag.
5. **Failure domain and permissions:** isolated storage location, independent IAM/roles, encryption in transit/at rest, disaster decryption access, and immutability/WORM protection.
6. **Verification:** confirm backup completion, validate checksums/chains, restore into an isolated environment, verify business data, and time the whole process.
7. **Deletion lifecycle:** retention expiry, personal data erasure requests, and ensuring restored backups do not silently resurrect revoked data.

**PITR (point-in-time recovery)** restores data to a supported timestamp or log position, typically starting from a valid base backup and replaying archived logs to the target point. PITR is **not** automatic on every database or backup setup. Ensure continuous log chains, ordering, retention, decryption keys, and base-backup compatibility.

Example: an operator accidentally deletes orders at **16:20**, discovered at **17:05**. Restoring to **16:19** retrieves deleted orders yet discards valid orders placed after 16:19 if replacing the live DB wholesale. Usually you **restore to an isolated environment**, extract the missing records, and merge them back carefully while reconciling changes in between.

### Verifying Backup Integrity

A backup file existing, looking large, or passing a checksum does not prove the restored application works. Verification requires multiple layers:

- **Readability/decryption:** restore tools and keys work; backup/log chains are unbroken.
- **Storage consistency:** database starts cleanly with no engine recovery errors.
- **Business correctness:** transaction totals, balance checks, foreign keys, key records, and reference data validate.
- **Cross-system completeness:** orders, payments, uploaded objects, events/outbox, and read models align with the recovery point.
- **Serviceability:** connectivity, permissions, migrations, queue consumers, read/write paths, and critical functional checks pass.

If backups silently corrupt for weeks, keeping only the latest backup is fatal; maintain multi-point retention and early corruption detection.

## 7. Designing Recovery as an End-to-End Process

In a disaster, restoring data is only one step. A realistic recovery plan covers:

```mermaid
flowchart TD
    A["Detect incident and blast radius"] --> B["Stop harmful writes / isolate cause"]
    B --> C{"Can we fail over safely?"}
    C -->|Yes| D["Pick valid node, fence old primary, shift traffic"]
    C -->|No| E["Select clean point and backup/log source"]
    E --> F["Provision infra, restore, replay logs"]
    D --> G["Verify data and write access"]
    F --> G
    G --> H["Reconcile dependencies and external effects"]
    H --> I["Reopen traffic in controlled steps"]
    I --> J["Monitor, record actual RPO/RTO"]
```

Every step needs an **owner, execution permissions, and abort criteria**. For instance, opening a new primary before verifying the old primary is fenced risks split-brain writes. If backups may contain corrupted data, fast restore does not replace finding a clean point.

Real recovery duration combines many segments: detection, decision, host/network provisioning, backup download/decryption, log replay, integrity checks, dependency recovery, DNS/traffic switch, and functional verification. Growing DB sizes or extra services can break an old RTO estimate.

A **recovery runbook** should document:

- Incident triggers and who holds decision authority.
- Locations of backups, snapshots, logs, and keys; contingency if the KMS itself is unavailable.
- Restore order across systems, dependent apps, and related transaction boundaries.
- How to identify the authoritative copy, pick the recovery point, and fence old writers.
- Rehearsed restore commands/procedures, pass/fail verification checks, and rollback steps.
- Communication protocols for ops, product, and customers based on real impact.
- How to measure RPO/RTO, preserve evidence, and run post-incident root-cause remediation.

Store or mirror the runbook somewhere **not completely dependent** on the system being recovered.

## 8. Multiple Data Stores and External Side Effects

A commercial application may store:

- Orders and inventory in a transactional database.
- Payments in a separate service or external payment gateway.
- Invoice images in object storage.
- Events in a broker and product indexes in a search engine.

Restoring different stores to different timestamps creates contradictions. For instance, the orders DB rolls back to 10:00 while the payment gateway captured funds at 10:05. **Never automatically re-charge a customer merely because the restored DB lacks the record**.

For multi-store flows, design:

1. **Authoritative sources** per entity/attribute and reconciliation procedures against external partners.
2. **Idempotency keys** and stable business IDs so retries/replays never double-create orders, double-charge, or resend notifications.
3. **Outbox/inbox, checkpoints, and event logs** for async pipelines; define replay rules and duplicate suppression.
4. **Cross-store consistency points** when multi-part activities must restore together, or compensating workflows when cross-system atomicity is impossible.
5. **Derived data recovery policies:** caches and search indexes can usually rebuild from source, yet estimate rebuild time and avoid overwhelming the recovering source DB.

A DB backup lacking invoice objects and access keys does not satisfy invoice recovery. A fully synced replica does not undo an accidental delete applied across all copies.

## 9. Java Example: Modeling and Evaluating Recovery Objectives

RPO/RTO targets should be verifiable data inside ops tooling and drill reports. The Java snippet below illustrates **evaluating a recovery drill** under explicit definitions: RTO runs from incident start, and recovery point reflects the newest verified usable commit timestamp.

```java
import java.time.Duration;
import java.time.Instant;

record RecoveryObjective(Duration maxRpo, Duration maxRto) {
    RecoveryObjective {
        if (maxRpo.isNegative() || maxRto.isNegative()) {
            throw new IllegalArgumentException("Objectives must be nonnegative");
        }
    }
}

record RecoveryDrill(
        Instant incidentAt,
        Instant latestRecoveredCommitAt,
        Instant serviceRecoveredAt,
        boolean integrityVerified
) {
    Duration observedRpo() {
        return Duration.between(latestRecoveredCommitAt, incidentAt);
    }

    Duration observedRto() {
        return Duration.between(incidentAt, serviceRecoveredAt);
    }

    boolean meets(RecoveryObjective objective) {
        Duration rpo = observedRpo();
        Duration rto = observedRto();
        return integrityVerified
                && !rpo.isNegative()
                && !rto.isNegative()
                && rpo.compareTo(objective.maxRpo()) <= 0
                && rto.compareTo(objective.maxRto()) <= 0;
    }
}

class RecoveryExample {
    static void evaluate() {
        RecoveryObjective target = new RecoveryObjective(
                Duration.ofMinutes(5),
                Duration.ofMinutes(30)
        );
        RecoveryDrill result = new RecoveryDrill(
                Instant.parse("2026-11-21T14:00:00Z"),
                Instant.parse("2026-11-21T13:54:00Z"),
                Instant.parse("2026-11-21T14:23:00Z"),
                true
        );

        System.out.println(result.observedRpo()); // PT6M
        System.out.println(result.observedRto()); // PT23M
        System.out.println(result.meets(target));  // false: RPO exceeded target
    }
}
```

This only **evaluates collected drill evidence**; it does not take backups or prove the live database meets targets. Real drills need reliable ways to verify `latestRecoveredCommitAt` from committed records; finishing within time limits with corrupted data must still fail.

### Impact on Java Persistence Boundaries

Suppose an order-creation API runs a JDBC transaction:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        // INSERT order and record request_key to prevent duplicates.
        // Operations needing atomicity must share a supported transaction.
        connection.commit();
        // Return "saved" confirmation only after commit succeeds appropriately.
    } catch (SQLException error) {
        // If error occurs at commit, rollback cannot be assumed.
        // Classify error and reconcile request_key before deciding to retry.
        throw error;
    }
}
```

This is a **conceptual illustration**, not a complete transaction handler: handle pre- vs. post-`commit()` errors, rollbacks where appropriate, connection cleanup, and ambiguous commit outcomes. Even flawless Java code cannot guarantee backups, failovers, or RTO by itself; those depend on the combined contract of application, database, storage, and operations.

Clear ownership splits responsibilities cleanly:

| Role | Responsibility |
| --- | --- |
| **Business owner** | Approves acceptable data loss and downtime impact |
| **Application team** | Defines commit boundaries, invariants, idempotency, external recovery, and business verification |
| **DB/platform team** | Configures durability, replication, backup/PITR, fault isolation, and infrastructure recovery |
| **Security team** | Access controls, encryption keys, backup protection, audits, retention |
| **SRE/operations** | Monitors backups and logs, runs failover/restore drills, maintains runbooks and RPO/RTO metrics |

Smaller teams may combine roles, yet none of these responsibilities should be left unowned.

## 10. Verify Recovery Instead of Only Checking "Backup Succeeded"

A useful verification test states **injected fault**, **pre-fault evidence**, **post-fault observations**, and **pass criteria**.

| Test | Execute in a safe environment | Conditions to verify |
| --- | --- | --- |
| **Post-commit crash** | Write record with ID, commit, abruptly stop DB/JVM | Confirmed record remains readable per system contract |
| **Rollback** | Perform writes then roll back or inject controlled failure | No partial transaction state violates invariants |
| **Single node loss** | Isolate/stop one node in a test cluster | Valid primary elected, no split-brain, measure data loss and recovery time |
| **Backup restore** | Restore backup onto independent infrastructure | Restore succeeds; business data checks and duration measured |
| **Recover before accidental delete** | Create data, delete intentionally, restore to point before delete | Needed records recovered without overwriting newer valid changes |
| **Broken log/backup chain** | Intentionally supply incomplete backup/log chain | System fails loudly rather than falsely claiming RPO compliance |
| **Missing key/permissions** | Run restore using defined recovery role | Authorized role can decrypt/read; unauthorized roles blocked |
| **Dependent systems** | Restart consumers, caches, search, run reconciliation | Zero duplicate side effects; projections rebuild consistently |
| **Data growth** | Test restore at near-production data volume | RTO still met as dataset and logs grow |

Never destroy production data to validate design without approved orchestration and blast-radius controls. Run fault injection in isolated environments or controlled drills.

**What counts as PASS?** "The process restarted" is insufficient. Verify committed records, relationships, and business invariants; measure **actual data loss, time until acceptable service resumes, and confidence of evidence**.

### Daily Monitoring and Alerting

Track at least:

- Timestamp and status of latest backup; age of newest verified valid backup.
- Archiving progress and retention of WAL/binlog or equivalents; gaps in log chains.
- Replication lag, quorum status, failover events, and sync errors.
- Backup/restore backlog age and size, free disk headroom, data growth rate.
- Latest successful restore drill date, restore duration, integrity test pass rate.
- Alerts whenever recovery sources fall short of RPO targets or projected restore time threatens RTO.

Backup success is a necessary signal, not sufficient. **Restore success and post-restore correctness** provide far stronger evidence of recoverability.

## 11. Turning Requirements into an Acceptable Contract

Example **reference contract** (numbers are illustrative for discussion, not defaults):

```yaml
workload: order-service
authoritative_store: transactional-database
protected_data:
  - confirmed_orders
  - order_lines
  - idempotency_keys

failure_scenarios:
  - database_process_crash
  - primary_node_failure
  - single_availability_zone_failure
  - accidental_delete_detected_within_7_days

commit_acknowledgement:
  rule: "Only acknowledge a created order after its transaction commits"
  scope: "Verify against the deployed DB and storage configuration"

recovery_objectives:
  single_zone_rpo: "PT5M"
  single_zone_rto: "PT30M"
  logical_error_restore_window: "P7D"
  integrity_checks: "Orders, order lines and payment reconciliation"

evidence:
  - failover_drill
  - isolated_backup_restore
  - point_in_time_recovery_drill
  - application_integrity_verification
  - measured_recovery_duration
```

This document is an input to solution design. To make it an acceptance test, specify:

1. **Acknowledged write scope:** when and at which layer is a request deemed successful? Which transactions must survive crashes?
2. **Protected dataset:** do confirmed orders, order lines, idempotency keys, and payment links recover to a consistent point?
3. **Faults and targets:** when does RTO clock start? Does it apply to whole-zone or single-host loss? How far back must accidental-delete recovery reach?
4. **Acceptance criteria:** trial count, dataset scale, integrity check outcomes, error budgets, target durations, and signoff owners?
5. **Operations:** on-call ownership, escalation authority, backup retention, access controls, alerting, drill cadence, and review triggers as data grows.

For instance, requiring 5-minute max RPO while taking hourly backups without continuous transaction logs leaves a gap. Having valid backups that require downloading multiple terabytes over slow links and restoring many dependent services may miss a 30-minute RTO. Validate through drills matching real incident conditions.

## 12. Applied Exercises

**Exercise 1 — Distinguish guarantees.** A database has three replicas that automatically apply every `DELETE` from primary. An operator accidentally deletes orders at 10:00. Can replicas restore data as of 09:59?

*Hint:* You cannot assume so. Once replicas apply the delete, those rows vanish there too. You need a historical point such as PITR, backups, or dedicated versioning, verified via drills.

**Exercise 2 — Compute RPO/RTO.** An incident happens at 08:00; newest recoverable data is 07:52; verified service resumes at 08:19. Evaluate against RPO ≤ 5 minutes and RTO ≤ 30 minutes.

*Hint:* Data loss relative to recovery point is 8 minutes; recovery duration is 19 minutes. RPO fails; RTO passes if measured from 08:00 and post-restore data is valid.

**Exercise 3 — Error after commit confirmation.** Java sends `COMMIT` but the network drops before receiving the response. Should the API return "definitely did not create order" and automatically rerun the operation?

*Hint:* No. Transaction outcome is unknown; reconcile by request key/business identifier and ensure retries do not create duplicate side effects.

**Exercise 4 — Cross-system recovery.** The orders DB rolls back before 10:00 while the payment gateway captured payment at 10:05. Outline reconciliation before reopening traffic.

*Hint:* Pull authoritative records from each store, match by payment/order ID, identify completed payments, reconstruct state, and prevent re-charging via idempotency. Never treat DB restore as automatically undoing external effects.

**Controlled practice:** In a test environment, insert records with fixed IDs, note commit timestamps, take backups and valid logs, simulate a crash or accidental delete, and restore to a separate environment. Record **newest recovered data timestamp**, **recovery duration**, **integrity verification results**, and **reconciliation actions**. Compare every metric against published requirements.

## Key Takeaway

**Durability answers which failures committed data survives; recoverability answers to what point and how fast valid state can be restored.** WAL, commit settings, replication, backups, PITR, and failover solve distinct parts of the problem. Turning "safe data" into Java engineering requirements demands explicit failure models, prioritized datasets, RPO/RTO, transaction boundaries, external dependency handling, and evidence from verified restore and failure drills.
