# Defining Acceptable Data Loss Objectives (RPO)

## Learning Objectives

After this lesson, learners can:

1. Accurately explain what **Recovery Point Objective (RPO)** is, why RPO measures acceptable data loss as a **time interval**, and distinguish it from RTO, retention, SLA, and replica lag.
2. Translate business requirements into concrete RPOs for each dataset and business flow, rather than assigning a single value to the entire system.
3. Determine the **safely recoverable data point** based on backups, WAL, snapshots, replication, and the consistency of dependent sources.
4. Analyze RPO across different failures: single-node crash, region loss, operator error, accidental deletion, logic corruption, ransomware, and failover to a lagging standby.
5. Select and evaluate backup/PITR/replication strategies in PostgreSQL, understanding the limits of each strategy.
6. Design measurements, alerts, restore drills, and evidence tables to verify the system **actually meets** its target.
7. Properly handle Java transactions with unknown commit outcomes, maintain idempotency, and reconcile when data is restored to an earlier point.

This lesson belongs to the **Backup and Recovery** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners design persistence for Java, from data modeling, schemas, queries, indexes, transactions, isolation, and concurrency to connections, errors, security, schema evolution, backups, and performance. **RPO is a data recovery contract** that must be coordinated among business owners, application teams, DBAs, and operations.

## 1. Which question does RPO answer?

**Recovery Point Objective (RPO)** is the target for the **maximum acceptable data loss**, usually expressed as the **time interval from the failure moment back to the most recent validly recoverable data point**.

For example: "RPO = 5 minutes for confirmed orders" means the system must be designed so that when an incident **within the defined scope** occurs, data loss from protected transactions does not exceed roughly five minutes. This is a **design and operational target**, not a claim that simply setting a `5m` configuration guarantees achieving it.

~~~text
Business changes over time
                |
  13:40         13:45         13:50         13:55         14:00
    |-------------|-------------|-------------|-------------|
                  ^                                         ^
          last verified                             incident occurs
          recovery point: 13:55                     at 14:00

          <---------------- 5 minutes ------------------>
          Window of changes at risk of loss when
          restoring to 13:55:00
~~~

Suppose the failure occurs at `T_failure` and the **verified** recoverable point is `T_recoverable`; the time gap to evaluate is:

`Loss window = T_failure − T_recoverable`.

For example: incident at 14:00:00, and the latest continuous backup/WAL set can restore to 13:58:30, so the **recovery window is 90 seconds**. But only if you have proven it actually restores to that point; a monitoring page saying "latest backup at 13:59" is insufficient evidence.

### 1.1. RPO is not a count of lost records

RPO is expressed in time, yet the business impact consists of the changes that occurred within that interval:

- One peak minute might have 30,000 transactions; one overnight minute might have only a few.
- A lost order might be a recreatable draft; or it might be a financial transaction already confirmed to a customer.
- A database record may correspond to documents in object storage, messages in a queue, or external payments.

Therefore, translate RPO into **transaction loss risk, recreatability, and reconciliation cost**, not merely a minutes/seconds figure in documentation.

### 1.2. Near-zero RPO and zero RPO

`RPO = 0` expresses a target of **losing no transaction acknowledged as complete** within the protected scenarios. This is a strong requirement that demands specifying:

- When is a transaction considered complete: when the server receives SQL, when the database commits, or when the client receives confirmation?
- Does it protect against a single-node crash, region loss, operator error, and logic corruption?
- Which replicas must persist durably before returning ACK?
- When connectivity/quorum is lost, is the system allowed to stop accepting writes to preserve the zero-loss guarantee?
- How are transactions handled when the database committed, but the client never received the ACK?

**Do not promise RPO = 0 for all disasters merely because synchronous replication is enabled.** This target must always be tied to a fault model, ACK boundary definition, fencing/failover mechanisms, verification, and residual risks.

## 2. Distinguishing RPO, RTO, retention, and data freshness

| Concept | Core question | Example |
| --- | --- | --- |
| **RPO** | How much **recent data may be lost** upon recovery? | Up to 5 minutes of committed transactions |
| **RTO** | How long **may service be disrupted** before recovery? | Restore service within 30 minutes |
| **Retention** | How long are backups/logs kept? | Retain PITR capability for 14 days |
| **Backup interval** | How often is a new backup created? | Full backup every 24 hours |
| **Replication lag** | How far behind the primary is a replica? | Lagging by a few seconds |
| **Data freshness** | How stale may API reads be during normal operations? | Cache displays prices delayed by 10 seconds |
| **SLA/SLO** | By which criteria are service commitments or targets measured? | 99.9% of requests meet defined service levels |

These concepts are related but do not replace one another:

- **Low RTO does not imply low RPO.** Failing over quickly to a replica that is 10 minutes behind can restore service rapidly while still losing ACKed data.
- **Low RPO does not imply low RTO.** Having enough WAL to recover near the failure time may still take hours to provision hardware, download backups, and replay.
- **14-day retention does not mean a 14-day RPO.** Retention is about historical depth; RPO is about the recency of the recovery point.
- **Small replica lag does not prove RPO is met.** Replication can fail, that replica may not be chosen during failover, or corrupted data may have replicated to all nodes.
- **Stale cache is not necessarily data loss.** If the underlying source of truth remains durable and re-readable, that is an API consistency/freshness issue, not evidence of lost backups.

### 2.1. Two illustrative scenarios

**Scenario A:** at 16:00 the primary becomes unusable, and the service switches to a standby in 20 seconds. The standby only has commits up to 15:55. The system has a **low recovery time** yet a data loss risk window of up to 5 minutes.

**Scenario B:** an incident occurs at 16:00, and physical backups plus WAL are sufficient to restore safely to 15:59:59. Restore/replay takes 90 minutes. The data loss window is about 1 second, while downtime is substantial.

RPO and RTO must be chosen **together**, because mechanisms that shrink RPO can increase commit latency or block failover.

## 3. Determine RPO from business value before picking technology

Do not start by asking "How often can PostgreSQL take a backup?". Start by asking "If recently confirmed changes are lost, what happens?".

Recommended process:

1. **List business flows:** account registration, order creation, payment capture, inventory updates, notifications, auditing, reporting, telemetry.
2. **Identify sources of truth:** database, object storage, ledger, event log, external payment service, or multiple sources.
3. **Define the success milestone:** HTTP 200/201 sent, transaction committed, event published, partner confirmed, or request enqueued?
4. **Classify recreatability:** can events be replayed safely, are there independent logs, is manual reconciliation required?
5. **Assess data loss impact:** financial, legal, user rights, reputation, repeatability, and peak request volume.
6. **Set targets per dataset and failure class:** for instance, paid orders differ from regenerable telemetry metrics.
7. **Align on assumptions and owners:** business owner, SRE/DBA, security, application, third parties.
8. **Define verification tests:** how will we measure and drill to know whether the target is met?

### 3.1. Example RPO matrix by business flow

The numbers below are **discussion examples only**, not default recommendations.

| Dataset | Impact of loss | Recreatability | Hypothetical RPO target | Mandatory questions |
| --- | --- | --- | --- | --- |
| Confirmed payment ledger | High; can impact funds and reconciliation | Must rely on independent ledgers or partners | Near 0 or 0 within stated fault model | Which ACKs are protected; who is authoritative? |
| Confirmed orders | Lost customer commitments | Partially reconcilable via request IDs | ≤ 1 minute | Is there independent request/commit evidence? |
| Customer profiles | Lost user changes | Hard to recreate accurately | ≤ 5 minutes | Are read-your-writes and audit logs present? |
| Unsubmitted drafts | May require re-entry | Partially re-enterable | ≤ 15 minutes | Have users been informed about autosave? |
| Aggregated reports from intact sources | Can be rerun | Easy to recompute | ≤ 24 hours | Is transformation code/version lost? |
| Non-critical telemetry logs | Impacts analytics | Gaps may be acceptable | Per data classification | Are any fields legally required for audit? |

**Do not lump security audits, ledgers, and technical metrics into one bucket just because they all live in PostgreSQL.** They carry different sensitivities and recovery capabilities. If one database holds multiple datasets, **the shared protection policy must satisfy the strictest group**, or the data must be separated for tailored strategies.

### 3.2. From time window to lost workload volume

You can estimate impact **for planning**, not as a substitute for actual measurement:

~~~text
Operations at risk of loss
  ≈ confirmed operations per second
    × data loss window (seconds)
~~~

For example, an order flow processes 100 orders/minute at peak. A 5-minute RPO suggests **up to roughly 500 orders during that window** could be affected under a simple model. That is not a strict upper bound on rows: traffic bursts, each order touches multiple tables, and transactions vary.

If the impact of losing 500 orders is unacceptable, you must **lower RPO, change the business confirmation flow, or build an independent recording mechanism**—not solve it by renaming metrics.

## 4. RPO must be tied to failure classes and loss scope

Saying a system has "RPO = 5 minutes" without stating conditions is insufficient to evaluate it.

| Incident | What may remain intact | Data loss risks to inspect |
| --- | --- | --- |
| Java process crash | PostgreSQL and WAL still running | Uncommitted requests or client unsure of outcome |
| PostgreSQL instance crash | Storage remains safe | Local WAL flushed per policy is recoverable; unflushed commits are at risk |
| Loss of primary host or disk | Standby/backup in another failure domain | Replica lag, backups/WAL not yet shipped off-host |
| Loss of entire availability zone/region | Cross-region copy or offsite backup | Commits ACKed before leaving the region |
| Accidental SQL deletion | Replication may propagate the delete | Requires PITR or logical recovery before the delete |
| Buggy migration or mass corruption | Historical backups may remain intact | Must locate **a point before the bug began**, potentially hours earlier |
| Ransomware or admin credential leak | Independent, immutable/offline backups may remain | Backups in the same account/credentials may be deleted or altered |
| Restoring to the wrong environment | Backup exists, wrong target | Risk of data loss, exposure, or overwriting |
| Object storage loss while DB survives | DB metadata may remain intact | Files/images/documents linked to DB rows may not restore to the same point |
| Failover to lagging standby | Service keeps running | Recent commits on old primary may be missing on new primary |

**RPO can vary across failure classes.** A system might lose zero transactions on a PostgreSQL restart (with durable local WAL), yet lose several minutes of commits if the entire primary region fails before cross-region replication/backup completes.

For critical data, specify clearly: **does RPO apply to ACKed transactions or all client-submitted operations?** In-flight operations when a failure hits do not share the same commitment state as confirmed ones.

### 4.1. Logic corruption changes the math

Example:

~~~text
10:00  A buggy job begins writing wrong prices
13:00  WAL backups remain complete and continuous
15:00  Corrupted data is discovered
15:01  Latest backup can replay up to 15:00:59
~~~

Having complete WAL right up to 15:01 **does not** fix the fact that data has been wrong since 10:00. If you can only restore the whole database to 09:59, the window of changes requiring reconciliation may span **over five hours**, even though near-real-time PITR capability is strong.

Thus, RPO for **late-detected logic corruption** requires separate evaluation: the ability to identify a clean data boundary, restore into an isolated environment, compare good/bad records, and replay valid subsequent transactions. Never promise a tiny RPO for all corruption types based solely on WAL shipping frequency.

## 5. Recoverability is determined by which copy is actually usable

To find a valid recovery point, checking a backup file's timestamp is not enough. You need a **restorable data chain**:

~~~text
        Consistent base backup
                 |
                 v
      Required continuous WAL/redo
                 |
                 v
       Valid recovery target
                 |
                 v
    Database starts and verifies cleanly
                 |
                 v
     True latest recoverable point
~~~

If the base backup is corrupt, decryption keys are missing, object store read permissions fail, a WAL segment in the middle of the chain is lost, or the restore fails to start, the "latest backup" timestamp does not reflect real RPO.

### 5.1. Example RPO calculation by recoverable copy

| Mechanism | Incident at | Last verified recoverable copy | Window of data at risk |
| --- | --- | --- | --- |
| Daily logical backup at 01:00 | 17:00 | 01:00 same day | 16 hours |
| Consistent snapshot every 30 minutes | 14:07 | 14:00 | 7 minutes |
| Base backup + complete WAL to 13:58:30 | 14:00 | 13:58:30 | 90 seconds |
| Async replica promoted, received commits to 13:59:45 | 14:00 | 13:59:45 | 15 seconds |
| Fresh base backup, missing WAL required to replay | 14:00 | Unverified | **Cannot declare RPO** |

The times and numbers in the table are illustrative. In practice, you must determine **the point in time to which data can be restored**, not just when an artifact was created or appeared in storage.

### 5.2. Design RPO vs. actual loss gap

Define:

- **Target RPO:** the level accepted by the organization, e.g., 5 minutes.
- **Observed recoverability gap:** the current lag between the source data position and the evidenced recoverable point.
- **Actual data loss:** the volume of transactions/changes remaining lost after **a real incident** and recovery/reconciliation.

A green backup job does not prove a low observed recoverability gap. Conversely, the gap may be low at one moment yet spike when the network drops, the archiver fails, or WAL backlog builds up.

**RPO targets must be monitored continuously and tested under failure conditions**, not judged by a flattering average on a normal day.

## 6. Choosing technology that matches the agreed RPO

No single technology covers every failure scope. Approaches are typically combined.

| Option | Primary protection | Key limitations |
| --- | --- | --- |
| Periodic export/`pg_dump` | Logical snapshot up to dump time | Does not inherently provide WAL replay for PITR |
| Consistent storage snapshot | Point-in-time state / consistency group | Must prove consistency across database and volumes |
| Physical base backup | Foundation for PostgreSQL recovery | PITR still requires continuous WAL and recovery configuration |
| WAL archiving + PITR | Replays changes from base backup to chosen target | Requires unbroken WAL chain, working archive, and restore drills |
| Async streaming standby | Failover/reads and keeping a near-primary copy | May lack ACKed commits if primary is lost |
| Sync streaming standby | Reduces loss of ACKed commits under matching fault model | Adds latency and may block COMMIT when standbys are insufficient |
| Offsite, immutable backup | Protects against region loss, accidental delete/ransomware | Requires permissions, decryption keys, retention, and restore verification |
| Independent event log/ledger | Reconciles or reconstructs some business flows | Event log also needs its own RPO, ordering, and duplicate handling |

**Replication is a state-copying mechanism, not a historical backup.** An accidental `DELETE` or buggy `UPDATE` can be replicated very quickly. Returning to before a logic error requires backup/PITR and the ability to pinpoint an appropriate recovery target.

### 6.1. What is the RPO of a 24-hour backup?

If you take only one consistent backup per day with no supplementary recovery logs or replicas, right before the next backup runs, the unbacked-up window of changes can approach **24 hours**. That is the **theoretical periodic window**, before accounting for failed jobs or corrupt backups.

If the requirement is a 5-minute RPO, a once-daily backup schedule cannot meet the objective when the primary is completely lost and only those backups remain. You can add WAL archiving/PITR or an equivalent protection strategy.

### 6.2. Continuous backup does not always mean backup after every transaction

PostgreSQL can archive completed WAL segments or when segments are switched. Even though it is commonly called "continuous archiving," **shipping/pushing WAL to the backup destination still has non-zero latency** and can grow with workload or incidents.

If RPO must be bounded to minutes, check:

- How frequently WAL segments are archived or streamed to the destination.
- Upload latency, network reliability, durability, and accessibility of the archive store.
- Whether WAL remains continuous enough to replay from the base backup.
- Which commit point has genuinely been pushed to a safe failure domain.
- Alerting thresholds aligned with the committed RPO.

## 7. PostgreSQL: from base backup to Point-in-Time Recovery

In PostgreSQL, **PITR (Point-in-Time Recovery)** typically relies on a **consistent physical base backup** and a replayable WAL chain.

~~~text
Time →
       Base backup
            |
            +--- WAL A --- WAL B --- WAL C --- WAL D ...
                                      |
                                      v
                          Chosen recovery target
~~~

A structured workflow:

1. Create a valid base backup using tools and version support, such as `pg_basebackup` or a compatible physical backup mechanism.
2. Configure WAL archiving to an independent repository with sufficient access controls and retention.
3. Ensure archived WAL needed for backups stays **continuous** and is not pruned too early.
4. Monitor WAL archive errors, lag, and capacity; avoid stalled archiving filling up disks.
5. Regularly restore onto an isolated PostgreSQL instance and replay to a valid target.
6. Verify restored data, connection privileges, schemas, extensions, jobs, and external DB dependencies.
7. Record the **latest proven recoverable point**, not just the count of copied WAL segments.

`pg_dump` is a useful logical backup for many needs, yet **it is not a physical base backup that can arbitrarily combine with WAL for PostgreSQL PITR**. Distinguish logical backup tools from physical/WAL recovery mechanisms.

### 7.1. How does WAL help RPO?

WAL (*Write-Ahead Log*) records the information needed for the database to recover changes and preserve write ordering per configuration. Once you have a base backup, WAL lets you recover state forward beyond the backup creation time.

An example:

~~~text
01:00  Consistent base backup
       |
       +--> WAL continuously archived during the day
       |
13:58  Last WAL segment secured in out-of-region repository
14:00  Primary region is lost

If the WAL chain from the backup to 13:58 is valid:
you can aim for a recovery point around 13:58,
instead of being forced back to 01:00.
~~~

You must include the **WAL required to make the base backup itself consistent**. Never grab any backup file simply because its filename has the right date and apply an arbitrary non-contiguous set of WALs.

### 7.2. PostgreSQL parameters and terminology

Commonly involved settings/concepts:

- `wal_level`: level of WAL detail suitable for replication/logical decoding needs.
- `archive_mode` and `archive_command` or `archive_library`: mechanism to ship completed WAL to the configured archive store.
- `archive_timeout`: can force WAL segment switches at time intervals to reduce waiting for a segment to fill; in return, it can increase archived WAL volume/count and overhead.
- `pg_basebackup`: tool for taking physical base backups.
- `restore_command` and `recovery_target_time`: recovery configuration elements for fetching from the archive and stopping at a chosen time.
- `pg_stat_archiver`: PostgreSQL WAL archiving statistics view.

**Do not copy illustrative parameter values into production without testing.** `archive_timeout` is a lever affecting WAL segment switch cadence, **not an RPO guarantee**. Changing backup/archiving configuration also affects disk, object store, permissions, cost, and WAL lifecycle.

In an isolated restore lab, settings might take a conceptual form:

~~~text
restore_command = '<command to fetch stored WAL from secure archive>'
recovery_target_time = '2026-11-22 13:58:30+07'
recovery_target_action = 'pause'
~~~

This **is not a ready-to-run configuration**. Where recovery settings live, recovery signaling, and WAL fetching depend on the PostgreSQL version, backup tool, and recovery scenario. Actual restore commands must be verified so they never delete/overwrite production or expose data to a weaker-privilege environment.

### 7.3. Monitoring the archiver with SQL

Example query:

~~~sql
SELECT now() AS observed_at,
       archived_count,
       last_archived_wal,
       last_archived_time,
       failed_count,
       last_failed_wal,
       last_failed_time
FROM pg_stat_archiver;
~~~

These values help detect stalled or failing archiving. However:

- `last_archived_time` is when the archive operation completed in statistics, **not the commit timestamp of the last protected transaction**.
- When the database has few writes, WAL may not need to switch segments yet; you cannot conclude RPO is bad purely from the gap between two archive events.
- Do not infer a valid recovery point if WAL in the archive repository is unreadable, deleted, or missing segments.
- Viewing privileges, column names, and specific configuration should be verified against the version in use.

For strict RPOs, you need end-to-end measurement of **recoverable log progress**, backup accessibility, and restore drill results.

## 8. Replication and RPO when the primary fails

### 8.1. Asynchronous replication

A primary can acknowledge a commit as soon as local durability conditions are met, before the standby receives or flushes the corresponding WAL.

~~~text
Java app         PostgreSQL primary         Standby
   |                    |                      |
   |---- COMMIT ------->|                      |
   |                    | flush WAL locally    |
   |<--- COMMIT OK -----|                      |
   |                    |--- WAL in transit -->|
   |                    X primary/region lost  |
   |                                           |
   |                    Standby may lack the commit
~~~

If only the standby remains and it has not received enough WAL, promoting the standby can lose **commits already acknowledged to the client**. Replica lag is therefore an important signal for **failover** RPO, but it must be evaluated against WAL that physically exists on the node chosen for promotion.

A Java request receiving `COMMIT OK` does not prove that commit already exists on an asynchronous standby.

### 8.2. Synchronous replication

When PostgreSQL is properly configured with synchronous standbys, the primary can wait for confirmations from standbys before returning the commit result.

However, distinguish carefully:

- `synchronous_commit = on` typically requires the WAL commit record to be flushed locally; **if synchronous standbys are configured accordingly**, it also waits for WAL to be flushed on the required number of standbys.
- `remote_write` may only wait for the standby to write WAL to OS buffers, **which is not equivalent to a durable flush to storage**.
- `remote_apply` additionally waits for WAL application on the standby, relating to read visibility of the transaction right after the response.
- `synchronous_commit = off` may return ACK before commit WAL is durably flushed locally, creating a window for losing commits even on a single-machine crash.

Together with `synchronous_standby_names`, these parameters define **what ACK means**. Synchronous replication can increase latency and reduce write availability when too few eligible standbys can respond with ACK. That is a reasonable trade-off **if business RPO requirements justify the cost**.

**Do not assume synchronous standbys automatically perform safe leader election/fencing.** During failover, you must ensure the chosen replica has the required state, fence the old primary from accepting writes (split-brain), and avoid promoting a copy missing ACKed commits.

### 8.3. A replication monitoring query

On the PostgreSQL primary, you can inspect:

~~~sql
SELECT application_name,
       state,
       sync_state,
       sent_lsn,
       write_lsn,
       flush_lsn,
       replay_lsn,
       write_lag,
       flush_lag,
       replay_lag
FROM pg_stat_replication;
~~~

**Interpretation cautions:**

- `write_lag`, `flush_lag`, and `replay_lag` can be NULL and are not direct measurements of "how many seconds of data will be lost if we fail over right now."
- An LSN is a position in the WAL stream; byte differences in LSN **do not equate directly to time or transaction counts**.
- A live replica may have received logs without flushing or replaying them yet.
- During a real incident, you must know **which standby gets promoted**, the commit ACK level, and that standby's WAL set.

Replication metrics help spot risk, yet claiming RPO compliance requires coordinating promotion/fencing policies and fault-injection tests.

## 9. Do datasets outside the DB worsen effective RPO?

A business workflow often spans multiple states:

~~~text
Customer order placement
      |
      +-- orders / payments in PostgreSQL
      +-- PDF documents in object storage
      +-- OrderConfirmed event in outbox/queue
      +-- notification to payment gateway
      +-- projections for search and reporting
~~~

If the database recovers to 13:59 while object storage only recovers to 13:30, order states and documents **do not share the same consistency point**. Business RPO must be calculated across the data **actually required to restore the workflow**, not just the main DB.

### 9.1. Classifying components by recreatability

| Component | Recreatable? | RPO planning decision |
| --- | --- | --- |
| Confirmed orders and statuses | Usually should not guess/recreate from cache | Durable protection, reconcile via request ID |
| Original customer attachments | Cannot recreate without a copy | Separate RPO and retention, consistently linked to DB |
| Search index | Usually rebuildable from DB/source | Low RPO may be unnecessary, but rebuild RTO must be acceptable |
| Cache | Usually refreshable | Never treat cache as a backup |
| Event outbox | Can be critical for re-emitting events | Back up consistently within DB transaction |
| Business/audit logs | Certain types mandatory and hard to recreate | Define separate RPO/retention and immutable permissions |
| Dashboard aggregates | Recomputable from intact sources | RPO may be relaxed, accounting for rebuild RTO |

**If two data stores are both authoritative for a business process**, there must be a cross-recovery/reconciliation plan between them. You cannot pick independent RPOs for each store and assume the whole workflow stays consistent.

### 9.2. Outbox keeps event history transactional

Suppose creating an order and writing an event occur in **the same PostgreSQL transaction**:

~~~sql
BEGIN;

INSERT INTO orders (tenant_id, request_key, status)
VALUES (42, 'req-001', 'CONFIRMED');

INSERT INTO outbox_events (tenant_id, request_key, event_type)
VALUES (42, 'req-001', 'OrderConfirmed');

COMMIT;
~~~

This example assumes the tables and constraints exist in the real system. If the transaction commits, both the order and the outbox row are persisted in **one DB transaction**. When restored to the same recovery point, the two records travel together.

However, the event publisher worker may have already sent `OrderConfirmed` before the incident, while the DB restore rolls back to before that event. External systems may have already executed side effects. Therefore:

- Events must have sufficiently stable IDs/idempotency keys.
- Consumers must handle safe redelivery, typically under an **at-least-once** policy.
- The system needs post-restore reconciliation of external events/side effects.
- Do not assume "restore DB and replay the entire outbox" is completely safe if consumers lack deduplication.

Low database RPO is an important foundation, yet **correctness in distributed business workflows** still requires idempotency and reconciliation design.

## 10. Java/JDBC: ACKed, un-ACKed, and unknown-outcome transactions

Java applications should distinguish three cases:

1. **Received successful commit result:** assuming a valid primary, the DB confirmed the transaction per its configuration; still account for replication/failover protection.
2. **Received a definitive SQL error before commit and rolled back cleanly:** there is evidence the transaction did not complete; retries depend on the error and business contract.
3. **Connection dropped or timed out while waiting for COMMIT:** the client does not know for sure whether the database committed. This is an **unknown outcome**.

Transaction control example using JDBC:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderWriter {
    private final DataSource dataSource;

    public OrderWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void createOrder(
            long tenantId, String requestKey, long amount)
            throws SQLException {

        String sql = """
            INSERT INTO orders
                (tenant_id, request_key, amount)
            VALUES (?, ?, ?)
            """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement statement =
                             connection.prepareStatement(sql)) {
                    statement.setLong(1, tenantId);
                    statement.setString(2, requestKey);
                    statement.setLong(3, amount);
                    statement.executeUpdate();
                }
                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

This is a **transaction-control example** assuming the table and constraints exist in a real environment, including a unique key `(tenant_id, request_key)`. It **does not by itself resolve** unknown commits; even after the catch block calls rollback, the commit may already have completed on the server.

### 10.1. When failover loses an acknowledged transaction

Suppose the application received `COMMIT OK` from the primary, yet the backup/standby recovers to a point **before** that transaction. The client may retry because the order is missing, or an external system may still hold the old receipt.

Required safeguards:

- **Stable request key** across retries of the same request.
- Unique constraint in the DB scoped to the business key.
- Reconcilable external business evidence, such as partner transaction IDs or independent event logs.
- Recovery procedures that never conclude "it never happened" just because a record is absent in a rolled-back DB.
- On replay, verify already-executed side effects and avoid double charging, double shipping, or double debiting.

**Design RPO does not replace idempotency protocols.** Even near-zero RPO still encounters lost ACKs or dropped HTTP responses. Conversely, idempotency alone cannot restore lost original data if no independent evidence remains.

### 10.2. Define a clear "order succeeded" milestone

An ordering API should explicitly define states:

~~~text
RECEIVED   -> request received, persistence not guaranteed
PROCESSING -> transaction in progress
COMMITTED  -> database commit confirmed
CONFIRMED  -> business confirmation conditions satisfied
UNKNOWN    -> cannot conclude yet, lookup/reconciliation required
~~~

Do not use `HTTP 202 Accepted` to claim an order is durably stored; it may only mean the system accepted the request. If returning `HTTP 201 Created`, establish a contract specifying which conditions must be met before sending the response.

When recovering from a disaster, an external list of previously ACKed requests can serve as the basis for identifying data to replay or compensate. The organization must decide whether losing those ACKs counts as a business RPO violation.

## 11. Drills: proving the recoverable point rather than trusting a dashboard

RPO **cannot be verified merely by a backup job exiting with code 0**. You must test restoring, read the data, and compare checkpoints.

### 11.1. Safe restore drill procedure

In a lab or recovery environment **isolated from production**:

1. Select a failure scenario and RPO requirement, e.g., "total loss of primary region, restore from out-of-region backups/WAL."
2. Write a stream of test transactions carrying `request_key`, timestamp, and monotonically increasing sequence/ID; record the ACK points.
3. Verify backup/WAL artifacts at the **actual recovery destination**, not copies sitting on the primary assumed to be lost.
4. Isolate the source per the scenario (without breaking production); stop writes or capture the measurement timestamp/LSN.
5. Provision a new PostgreSQL instance in the authorized region with proper credentials and KMS access.
6. Restore the base backup and replay WAL to a valid target, or promote the tested standby.
7. Verify DB startup, schemas, transaction consistency, ID/record sequence, connection privileges, and dependent data presence.
8. Identify the **last ACKed transaction present in the restored system**, and any missing ACKed transactions.
9. Compute the lost data window against the incident timestamp; compare against the RPO target.
10. Test reconciliation against external systems, outbox, and object storage if the workflow depends on them.
11. Document metrics, causes of any gaps/differences, and needed improvements.
12. Tear down or secure the restore environment per policy since it may contain sensitive data.

Never consider a backup "restorable to DB startup" sufficient if business data is missing, tenant permissions are wrong, or attachments do not match.

### 11.2. Example measurement using a data checkpoint probe

In a test environment, use a probe table (not as a replacement for the primary backup mechanism):

~~~sql
CREATE TABLE recovery_probe (
    probe_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_key TEXT NOT NULL UNIQUE,
    written_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

A worker writes each probe and marks a probe as **confirmed** only when the transaction commit returns success; the monitor persists ACK evidence independently of the database under test.

After restore:

~~~sql
SELECT MAX(probe_id) AS latest_recovered_probe,
       MAX(written_at) AS latest_recovered_record_time,
       COUNT(*) AS recovered_count
FROM recovery_probe;
~~~

**Do not use `MAX(written_at)` alone as proof of RPO**: the INSERT timestamp is not necessarily the COMMIT timestamp; transactions can run long, clocks can drift, and ID order does not strictly reflect commit order. Reconcile probes against **reliable external ACK/commit-order logs outside the failure domain**, checking for gaps and incident timestamps.

If the source already has valid LSN/timeline markers or another durable business log, use them according to the designed consistency protocol. The goal is to **prove which commitments survived or are missing**, not simply find the row with the largest timestamp.

## 12. Continuous RPO monitoring

An RPO SLO needs early warning signals before disaster strikes.

| Signal group | What to observe | Why |
| --- | --- | --- |
| Backup | Latest **verified** base backup, checksums, readability | Avoid looking only at backup job "success" |
| WAL archive | Archive rate, missing segments, errors, backlog, age of unshipped artifacts | Detect widening recovery windows |
| Replica | Sent/write/flush/replay positions, synchronous standby state | Assess risk of losing ACKs on failover |
| Storage | Durability and availability of offsite repository, IAM/KMS permissions, object lock | Backups may be inaccessible when needed |
| Retention | Backups + WAL sufficient to restore points within history window | Avoid deleting WAL still needed by a base backup |
| Restore drill | Restore duration, achieved data point, checksum/business checks | Prove real recoverability |
| Business app | ACKed request IDs, unknown COMMITs, idempotency duplicates, reconciliation backlog | Understand impact at transaction granularity |
| Multi-system | DB/object storage/event log sync, drift, and reprocess status | Avoid missing out-of-DB data |

### 12.1. Alerts must not be misleading

Useful alerts typically distinguish:

- **Risk signal:** archive failed twice; lag rising; standby dropped.
- **Degraded protection:** cannot verify that recent WAL has left the failure domain within bounds.
- **Measured target breach:** restore test or fault-injection scenario proves data loss window exceeds RPO.

Do not rely on a single metric like `now() - last_archived_time` to declare RPO: on low-write systems, segments may not switch often when there are no transactions to protect; on heavy-write systems, an archived segment does not mean all dependencies are durable.

Define **progress calculation for sources and copies** per workload/engine, and ensure alerting covers cases where monitoring itself fails.

## 13. Example RPO designs for three flows

### 13.1. Product catalog: 15-minute RPO

Assume prices and descriptions have separate change history and are partially re-enterable. Illustrative target RPO ≤ 15 minutes upon losing the primary region.

An approach can include periodic physical backups, offsite WAL archiving with suitable cadence/latency, adequate backup retention, and a measurable restore procedure. Because prices locked into orders require higher precision than catalog display, **do not apply the catalog's relaxed RPO to confirmed orders**.

Verification: run workload probes, cut off the source in the lab, restore solely from offsite artifacts, and inspect price history and dependent data.

### 13.2. Confirmed orders: RPO ≤ 1 minute

Stricter demand: 30-minute snapshots alone are insufficient without supplementary logs. May require continuous WAL, an out-of-region standby, lag controls, reconciliation by request key, and a policy to stop confirming orders if protection degrades too far.

Define **when an order is considered confirmed**: local commit or only after sufficient evidence of persistence in the target failure domain? Technical mechanisms must match the promise made to customers.

### 13.3. Critical ledger: RPO = 0 for single-node loss

If the business cannot accept losing any ACKed transaction when one node fails, you may choose a commit mode that waits for another member in an appropriate failure domain, fenced failover, idempotency logs, and independent reconciliation.

However, if requirements expand to **simultaneous region loss** or **hours-long undetected logic corruption**, the design must be re-evaluated. A system with RPO = 0 for single-node loss does not automatically achieve 0 for every failure mode.

Never trade "claiming RPO = 0" for **always returning ACK even when required backup replicas are unavailable**. When guarantee conditions are missing, the right behavior may be to block, queue, or leave requests unconfirmed and expose that status transparently to clients.

## 14. Cost, performance, and trade-offs

The closer recovery data must stay to the failure moment, the more the system generally requires:

- More frequent copying/logging, durable storage, and independent failure domains.
- Adequate network bandwidth and latency, tighter replication/archiving monitoring.
- Additional standby resources and controlled failover procedures.
- Point-in-time restore capability and properly aligned WAL retention.
- Testing, on-call operations, alerting, and specialized incident response.
- Cross-service idempotency and reconciliation protocols.

Typical trade-offs:

| Decision | Benefit | Cost / trade-off |
| --- | --- | --- |
| Shorten copy/WAL shipping cadence | Shrinks un-replicated data window | Higher I/O, network, and storage operations |
| Use synchronous standby | Stronger protection for ACKed commits under matching fault model | Commit latency; waiting risk when standby drops |
| Keep longer WAL/PITR history | Can revert before late-detected errors | Storage cost, retention management, security |
| Multi-region | Protects against losing a single region | Cost, latency, complex failover and consistency |
| Tier data by criticality | Custom strategy per ledger, reports, telemetry | Operational overhead; cross-store transaction/dependency protection |
| Allow larger RPO for regenerable data | Lower replication cost | Longer reprocessing time; requires intact source to rebuild |

Do not set ultra-low RPO for every table "just to be safe" without weighing benefit against cost. Conversely, do not relax customer-data RPO simply for cheaper backups if business commitments prohibit losing ACKed transactions.

## 15. Common misconceptions

**"RPO is how long the system is allowed to be down."** That is RTO. RPO concerns the recoverable data point.

**"24-hour backups mean you always lose 24 hours of data."** Actual loss depends on when the incident hits and the latest usable backup; near the end of a cycle it can approach 24 hours.

**"A successful backup guarantees RPO."** Only restoring and verifying a valid data chain provides sufficient proof.

**"Having replicas removes the need for backups."** Replicas can propagate DELETEs/corruption; they do not provide arbitrary historical recovery.

**"A 1-second async replica lag guarantees losing only 1 second."** Lag is an indicator, not proof that ACKed points exist on the promoted standby.

**"Synchronous replication gives RPO = 0 for every disaster."** You must define ACKs, standbys, storage durability, failure domains, failover/fencing, and logic errors.

**"Enabling WAL archiving means PITR works."** You still need valid base backups, continuous WAL, retention, permissions/KMS, and restore drills.

**"5-minute RPO means keeping backups for 5 minutes."** Confuses RPO with retention.

**"A backup with a recent timestamp is enough."** The latest file could be corrupt, missing WAL, undecryptable, or located in the lost region.

**"The latest timestamp in the restored DB proves the last transaction was protected."** Record timestamps and commit order can differ; reconcile against ACK evidence.

**"Restoring PostgreSQL restores all orders."** Object storage, queues, payment gateways, and event consumers may be at different points.

**"Restoring before a bug occurred guarantees a 1-minute RPO."** If the bug was detected late, reverting to before it may discard hours of valid changes; reconciliation and selective recovery are needed.

**"Java received SQLException so the DB definitely didn't commit."** Dropped commit responses yield unknown states; retries must be idempotent.

**"RPO = 0 means no submitted request can ever be lost."** Distinguish incomplete requests from transactions confirmed per contract.

**"RPO is purely a DB operations metric."** It is a business decision tied to customer rights, money, compliance, risk, and experience.

## 16. Practice exercises

### Exercise 1 — calculating the recovery window

A system fails at 18:00. There is a base backup from 01:00 and a valid WAL archive chain up to 17:57:20.

1. If you can restore to 17:57:20, what is the data loss window in time?
2. Is a target RPO of 2 minutes met under the **assumed scenario**?
3. If the archive destination is missing one WAL segment prior to 17:57:20, does the conclusion change?

*Hint:* The difference from 17:57:20 to 18:00:00 is 2 minutes 40 seconds, exceeding the 2-minute target. When the WAL chain has a gap, you cannot claim this recovery point.

### Exercise 2 — distinguishing RPO and RTO

A standby promotes in 15 seconds yet lacks 4 minutes of ACKed transactions; a PITR approach recovers within 10 seconds of the incident yet takes 75 minutes to restore. Compare RPO/RTO of the two options and propose how to present the trade-off to the business.

### Exercise 3 — scoping RPO by dataset

A SaaS app stores orders, ledgers, attachments, search indexes, and dashboards. Identify the source of truth for each dataset, recreatability, loss impact, and target RPO. If the database can restore near the incident time while attachments only have yesterday's backup, is the ordering API fully ready to serve?

### Exercise 4 — analyzing replication

A PostgreSQL primary uses an async standby. A transaction is confirmed to the client, and the primary fails before WAL reaches the standby. Explain what may be lost and why replica lag is not an absolute RPO guarantee. Then compare with a synchronous standby when the standby stops responding.

### Exercise 5 — designing a recovery drill

Design a drill using only artifacts from an out-of-region repository. Specify how to generate probe data, log ACK points independently, restore, verify continuous WAL, quantify missing data, and record evidence. Why is checking `pg_stat_archiver` alone insufficient?

### Exercise 6 — late-detected accidental deletion

A buggy job starts deleting data at 09:00 and is detected at 15:00. WAL archiving is continuous and infrastructure RPO for disk loss is 1 minute. Explain why restoring the whole database to 08:59 impacts six hours of valid changes, and propose selective recovery/reconciliation.

### Exercise 7 — idempotency after restore

Client A received an order confirmation before an incident; the DB is restored to a point before that order existed. Meanwhile, the payment gateway captured funds and a consumer sent a notification. Design a reconciliation workflow using `request_key`, payment ID, and outbox so funds are not captured or goods shipped twice.

### Exercise 8 — cost decisions

A product has three data groups: critical ledger (target 0 within single-node loss), orders (target ≤ 1 minute), regenerable telemetry (target ≤ 1 day). Choose different backup, replication, retention, and test strategies; explain why you should not configure one backup policy for all three groups.

## Key Takeaways

**RPO is the acceptable data loss objective upon recovery, not service restart time or backup frequency.** To set RPO, start from acknowledged transactions, loss impact, recreatability, dependent data, and the fault model. Only then design base backups, WAL/PITR, replication, offsite copies, retention, and failover to fit.

In Java/PostgreSQL systems, measure the **actual recoverable data point**, drill using artifacts from the recovery destination, monitor lag/backups, and verify against commit/ACK evidence. **Only a transaction protected according to the contract can be considered safe against the defined failure class**; when commit responses are lost or data reverts to an earlier point, idempotency and cross-system reconciliation are essential. A reliable RPO is an agreed, clearly bounded, and verified target—not a number inferred from configuration.
