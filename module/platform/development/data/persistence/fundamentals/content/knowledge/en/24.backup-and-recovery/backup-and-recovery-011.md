# Designing Recovery, Reconciliation, and Traffic-Reopening Procedures

## Learning Objectives

After this lesson, learners can:

- Design a **recovery runbook** for Java applications backed by PostgreSQL, distinguishing data restoration, consistency verification, and restoring user service.
- Translate **RPO**, **RTO**, integrity requirements, and business priorities into acceptance criteria before reopening traffic.
- Select appropriate recovery points from backups, WAL/PITR, or a verified replica without mistaking "server starts" for "accurate data."
- Prevent **two independent writers**, handle connection pools/DNS, and enforce write permissions so cutover never causes data divergence.
- Plan reconciliation of business invariants, unknown-outcome transactions, outbox/inbox, caches, search indexes, and side effects in external systems.
- Orchestrate traffic reopening through gated **checkpoints** with owners, evidence, stop conditions, and remediation plans upon discrepancy.
- Rehearse and measure a recovery workflow with synthetic data, producing evidence of freshness, accuracy, and repeatability.

## 1. Recovering data does not equal recovering service

Suppose a PostgreSQL-backed Java ordering service suffers an operator mistake: a job deleted thousands of orders. Operations locates a backup and restarts the database. `/health` returns `200` and `SELECT 1` succeeds. Should order placement reopen immediately?

**Not yet.** The database may miss orders created after the backup point, payment tables may disagree with the payment gateway, workers may re-emit outbox events, caches may hold stale balances/inventory, and JVMs may still hold connections to the old database. Opening write traffic immediately can create harder-to-reconcile state or execute the same request twice.

A real recovery workflow must achieve **three independent outcomes**:

| Outcome | Question to answer | Evidence |
| --- | --- | --- |
| **Platform restored** | Are PostgreSQL and dependencies running in the right topology? | Processes/roles/connections, WAL/timeline, replicas, config, and permissions |
| **Data restored to committed level** | Is the dataset complete, consistent, within RPO, and aligned with external systems? | Recovery point, business reconciliation, constraint checks, ledger, in-flight tasks |
| **Safe service restoration** | Can it serve new reads/writes without divergent data, duplicate side effects, or overload? | Writer fencing, readiness, canary, SLOs, monitoring, rollback/stop plan |

This lesson belongs to the **Backup and Recovery** chapter of `DATA_PERSISTENCE_FUNDAMENTALS`: understanding WAL, transactions, isolation, schemas, connection pools, security, durability, and Java persistence boundaries must all come together here. **Backups** are raw ingredients; **runbooks, verification, and disciplined traffic reopening** turn those ingredients into dependable recoverability.

### Overall decision flow

```mermaid
flowchart TD
    A[Data incident detected] --> B[Contain impact and fence writers]
    B --> C[Identify error class, RPO/RTO, scope]
    C --> D[Select recovery source and point]
    D --> E[Restore in isolated environment]
    E --> F[Verify platform, schema, WAL, permissions]
    F --> G[Reconcile data and side effects]
    G --> H{Quality gates pass?}
    H -->|No| I[Investigate, repair, or choose another restore point]
    I --> E
    H -->|Yes| J[Open controlled reads]
    J --> K{Traffic gates pass?}
    K -->|No| L[Halt/drain traffic, preserve evidence]
    K -->|Yes| M[Write canary, then ramp traffic gradually]
    M --> N[Monitor and close incident]
```

**No single `pg_restore` or `pg_ctl` command executes this entire diagram.** Database startup and business sign-off belong to different owners, so runbooks require both technical steps and explicit approval gates.

## 2. RPO, RTO, and commitments to agree on before an incident

### 2.1. RPO: how much data loss is acceptable?

**Recovery Point Objective (RPO)** describes the maximum data loss window or rollback distance prior to the incident that the business accepts.

Hypothetical example: an incident hits at **14:00**, with a **5-minute** RPO. The target recovery point must be sufficiently recent per business definition—never automatically settle for a **13:30** backup merely because it restores fast. If WAL is complete up to 13:58 and PITR works, loss may be smaller, yet **commit points and recovery times must be proven**.

RPO measures data loss **against the true source**; it is not "backups run every 5 minutes" in every case. Frequent backups that haven't been restore-tested or lack required WAL **do not guarantee RPO**.

### 2.2. RTO: how long until service resumes?

**Recovery Time Objective (RTO)** is the target duration to return the specified service or capability to an acceptable state, measured from the contractual start point. With a 60-minute RTO, booting PostgreSQL at minute 40 without reconciliation, write API recovery, and order capability **does not automatically meet RTO**.

Define tiered milestones:

- **Read RTO:** when can users safely look up data?
- **Write RTO:** when can the system accept create/update transactions again?
- **Background-processing RTO:** when can outbox, queue consumers, reconciliation, and batch jobs start?
- **Full RTO:** when is degraded mode lifted and backlogged work within normal bounds?

These tiers can differ, provided they are published to the business. For example, opening **read-only** while checkout prerequisites are still resolving is valid, as long as you do not call it "fully recovered."

### 2.3. Priority tiers

| Data / workflow type | Risk if lost or wrong | Priority recovery gate |
| --- | --- | --- |
| Ledgers, payment orders, balances | Money drift, duplicate charges, legal liability | Strict reconciliation with payment sources and ledger |
| Access controls, API keys, auth info | Unauthorized access or locking out valid users | Verify latest revocations/grants; fail closed |
| Inventory and reservations | Overselling or lost reservations | Restore reservation state and atomic updates |
| Customer profiles | Changes after backup may vanish | Verify source of truth and evidenced updates |
| Search indexes, caches, dashboards | May be stale or miss records | Rebuild/invalidate after authoritative source is verified |
| Notification emails and analytics | Risk of duplicates or miscounts | Dedup/idempotency, replay/reconcile by event ID |

Engineering teams cannot unilaterally accept losing financial transactions merely because RTO pressure mounts. **RPO/RTO are agreed business constraints** requiring escalation when unachievable.

## 3. Build a dependency inventory before executing a runbook

Runbooks must specify **resource scope and startup ordering**. For a Java application:

```text
Clients / Gateway
  -> Java API instances
      -> HikariCP / DataSource
          -> DB endpoint / proxy
              -> PostgreSQL primary + replicas
      -> Redis / cache
      -> message broker / outbox worker
      -> search index / object storage
      -> payment / email / external services
```

Even a data-accurate PostgreSQL restore can be corrupted immediately by the app if:

- Legacy Java instances keep sending writes to the **old primary**;
- Batch jobs, CDC, queue consumers, and cron tasks rerun non-idempotent commands;
- Connection pools hold sockets to the old endpoint after DNS changed;
- Search indexes/caches hold stale contents and get treated as authoritative;
- Restored schema mismatches the currently deployed Java artifact version.

### 3.1. Mandatory profile for every recovery execution

| Runbook field | Example details to record |
| --- | --- |
| Incident and detection time | Incident ID, detection timestamp, estimated error start time |
| Decision owners | Incident commander, DBA, app owner, security, business |
| System scope | DB cluster/shard, tenants, tables, APIs, consumers, external side effects |
| RPO / RTO | Agreed targets, measurement boundaries, exception approver |
| Recovery source | Backup ID, snapshot manifest, WAL range, checksums, encryption keys |
| Recovery point | Meaningful timestamp or transaction/commit position and verification method |
| Target topology | Host/cluster/region, PostgreSQL version, extensions, locale, timezone |
| Traffic state | API read/write, CDC, queues, schedulers, jobs, fencing controls |
| Recovery approach | Restore, promote replica, PITR, logical reimport, or controlled repair |
| Reconciliation suite | Technical queries, business invariants, external systems, tolerances |
| Stop conditions | Criteria to halt canary, block writes, investigate, or re-restore |
| Evidence | Decision logs, timings, check outputs, sign-offs |

Never store passwords, private keys, secret-bearing connection strings, or detailed personal data **directly in runbooks**. Reference secret vaults and temporary elevation workflows; incident logs still require strict access controls and retention.

### 3.2. Pre-stage privileges and recovery capacity

Before incidents hit, verify who can read backups and WAL, create isolated PostgreSQL clusters, shift traffic, stop workers, and approve reopening critical transactions. Recovery accounts must follow least privilege with audited emergency elevation.

Runbooks also need **disk, IOPS, network, and CPU** headroom to decrypt/decompress backups, replay WAL, run checks, and rebuild indexes. A 2 TB backup cannot uphold a 30-minute RTO if actual restore throughput is 100 MB/s—before even counting WAL replay and reconciliation. Time real recoveries from drills rather than relying on marketing labels like "automatic backup."

## 4. Phase 0 — Contain the incident and preserve recoverability

Priority one is **do not make things worse**. Never overwrite the production cluster with a restore command before scoping the failure and data state.

1. **Declare incident and commander:** establish one decision owner, timeline, communication channel, and notification scope.
2. **Pause harmful writes:** switch write APIs to maintenance/read-only per scope; stop schedulers, batch jobs, consumers, and migrations as needed.
3. **Fence old writers:** ensure only the designated topology accepts writes; do not rely solely on "telling workers to stop."
4. **Preserve evidence:** snapshot/log manifests, WAL archives, replication status, prepared transactions, outbox backlogs, in-flight transactions, and authorized system logs.
5. **Isolate the restore:** use a separate test cluster, separate credentials/network policies, and prevent it from sending emails, charging cards, or emitting live events.
6. **Assess whether the fault is spreading or stopped:** ransomware, app bugs, accidental DDL/DELETE, disk faults, corruption, compromised credentials, or regional outages demand different responses.

### 4.1. Fencing: preventing two simultaneous writers

Split-brain occurs when both the old primary and the new primary are treated by apps/workers as valid write targets. Both systems can accept divergent transactions and return `COMMIT` success.

Fencing measures include:

- Removing the old primary from write routing and **revoking write access** at network, credential, or database layers;
- Stopping/freezing queue consumers, schedulers, and CDC producers with side effects;
- Using **leader epochs/leases/fencing tokens** or HA controller controls to reject old writers;
- Verifying every app/proxy shares the updated topology so no stale JVM bypasses the gateway via a hardcoded address.

Merely editing DNS or one app's config **does not prove** the old primary is fenced, as DNS caches, connection pools, and unupdated clients keep existing connections open. Fencing must be **independently verified** by inspecting routes, grants, and active writers.

### 4.2. When must the old cluster be preserved for forensics?

If application bugs or rogue writes are suspected, the old cluster serves as forensic evidence for reconciliation. Keep the old copy/cluster **isolated and non-writable** under clear retention and access controls. Never keep two clusters simultaneously serving live production merely for comparison.

If intrusion is suspected, assume backups could contain altered data, secrets may be leaked, and persistence mechanisms may remain active. Restoring into a clean cluster while reusing stolen credentials can re-trigger the incident.

## 5. Phase 1 — Select the data source and recovery point

Choose the approach **by incident class**, not by whichever tool feels familiar:

| Scenario | Candidate approach | Pre-selection checks |
| --- | --- | --- |
| Primary hardware failure, replica healthy and current | Failover/promote replica per HA runbook | Has replica applied required commits? Is old primary fenced? Is un-replicated data lost? |
| Accidental delete/update job already committed | PITR to **before the harmful transaction** or controlled repair | Physical base backup + continuous WAL to target? Post-point side effects must reconcile |
| Logical table corruption or subset of rows lost | Isolated restore to extract data, then audited repair | Will repair break invariants/FKs or overwrite valid post-error updates? |
| Whole region unavailable | Restore into backup region or DR failover | RPO/RTO, cross-region replication/WAL, and secrets/extensions/network in DR |
| Bad schema migration | Designed roll-forward or rollback, possibly with data restore | Is app/code schema compatible with the chosen recovery point? |
| Ransomware/credential compromise | Restore from verified clean copy in isolated environment | Are backups immutable/untampered? Must rotate credentials and purge attacker persistence |
| Only caches/search indexes corrupted | Rebuild read models from authoritative source | No DB PITR needed if source of truth remains consistent |

### 5.1. Distinguish physical backups from logical backups in PostgreSQL

- **Physical backups** (via PostgreSQL-supported tools or properly coordinated snapshots) provide the base for **physical recovery**. With complete timeline-accurate WAL archives and config, they support **Point-in-Time Recovery (PITR)**.
- **Logical backups** (such as `pg_dump`) export schemas/data for logical restore, helpful for moving/restoring databases or objects. **A standalone `pg_dump` does not combine directly with WAL archives for physical PITR.**
- **Storage snapshots** can be fast candidates, yet must be checked for consistency across data, tablespaces, and WAL per PostgreSQL/storage rules; a single-volume snapshot is not automatically safe if files span volumes.
- **Read replicas** are live synchronized copies, not backups: accidental deletes, bad DDL, or malicious encryption replicate rapidly to replicas.

Never treat an **untested backup** as proof of achieving RTO. File existence, valid manifests, or green uploads are starting conditions, not verified recovery results.

### 5.2. Manifests and chains confirm restorability

Runbooks should track at least:

| Metadata | Purpose |
| --- | --- |
| Backup ID, start/end timestamps, backup type | Avoid picking wrong copy and scope data window |
| PostgreSQL major version, extensions, data directory context | Avoid incompatible tool/format mismatches |
| Cluster system identifier, timeline, WAL range | Confirm WAL belongs to the exact history chain |
| File manifest, checksums, sizes, encryption status | Detect missing/corrupt files and manage keys |
| Tablespaces and target paths | Ensure no data files are omitted on restore |
| Continuous WAL archive up to target | Necessary condition for physical PITR |
| Secrets, certificates, ownership, role dependencies | Ensure app connects post-restore without over-privileging |
| Latest restore drill result | Evidence of prior successful restore and actual duration |

In PostgreSQL, `pg_verifybackup` validates many manifest properties on supported versions. **It does not replace booting a restored cluster, replaying WAL, validating data, and running app workloads**; nor does it prove all hardware faults will recover cleanly.

### 5.3. Selecting the right PITR target for business semantics

Example:

```text
13:50:00  Base backup present and WAL continuous.
13:57:30  Order #A payment validly settles (commits).
13:58:40  Buggy job begins deleting multiple orders.
13:58:42  Harmful DELETE transaction COMMITs.
14:00:00  Incident detected.
14:01:00  Write API halted.
```

Choosing PITR **before the 13:58:42 commit** preserves valid commits prior to that boundary, yet **all valid transactions afterward** may vanish from the restore. This is an RPO-vs.-integrity trade-off, not a surgical "undo one DELETE" over live production.

Determine:

1. **Actual harmful commit timestamp**, prioritizing DB/WAL commit evidence over alert arrival time;
2. Timezone and clock alignment across DB, apps, log collectors, and external systems;
3. Complete, timeline-matched WAL to replay to the target;
4. Whether valid transactions ran concurrently with the bad transaction and will be excluded by PITR;
5. How to **replay/merge under control** valid post-target changes without overwriting or duplicating business effects.

An application log timestamp **does not automatically match DB commit timestamp**. When boundaries are tight, use PostgreSQL-appropriate target mechanisms and verify directly on the restored instance that harmful transactions are absent and good ones survive before declaring the target accurate. Multiple isolated restore attempts may be needed.

### 5.4. When must you admit RPO cannot be met?

If WAL archives are missing from 13:55 to 13:59, you cannot claim recovery to 13:58 from the base backup by skipping the gap. You must:

- Check for another valid WAL source rather than manually patching around missing segments;
- Assess alternate replicas/backups, lost data scope, and business impact;
- Document actual RPO and escalate for formal exception sign-off by authorized owners;
- Preserve evidence and list transactions requiring reconciliation when the planned point is unreachable.

**Never quietly relax RPO or fabricate recovery points** to make reports look cleaner. For money and access data, uncertainty must be stated explicitly even if it extends RTO.

## 6. Phase 2 — Restore inside an isolated environment

Before exposing restored data to real users, build an independent **recovery cluster**:

- Default network policy blocks production traffic and prevents arbitrary outbound calls to payments/email/brokers;
- Separate recovery users/roles and secrets rather than reusing production credentials unnecessarily;
- Compatible storage and PostgreSQL version, with matching tablespace paths;
- Separate cluster identifiers, DNS/endpoints, and HA orchestration so controllers do not confuse it with the live primary;
- Enable verification logging/metrics without spraying raw PII/SQL into broad channels.

### 6.1. Physical PostgreSQL PITR restoration flow

The steps below form a **conceptual runbook**, not a verbatim script for production. Command names, flags, WAL retrieval, and paths vary by PostgreSQL version, backup tool, OS, and managed service.

1. **Provision clean storage:** new data directory/tablespaces with adequate space, right owner and permissions; never overwrite a running cluster.
2. **Fetch the right physical base backup:** verify manifest, checksums, and encryption; extract/restore per backup tool rules.
3. **Attach valid WAL archive:** configure `restore_command` or tool mechanism to retrieve WAL segments matching cluster/timeline.
4. **Configure recovery target:** set timestamp/transaction target and inclusive/exclusive behavior relative to the harmful commit.
5. **Start in recovery mode:** PostgreSQL replays WAL per config, logging progress and stop point.
6. **Pause to verify target:** confirm valid transactions near the target exist and harmful data has not appeared.
7. **Only upon approval:** promote/open writes, creating a new timeline per DR procedure; never promote while the target remains in doubt.

**Illustrative settings**, not a complete configuration file:

```conf
# Recovery syntax/mechanics apply to compatible PostgreSQL versions
# and your backup tool; placeholders must be replaced accurately.
restore_command = '<FETCH_VERIFIED_WAL_SEGMENT_FOR_%f_TO_%p>'
recovery_target_time = '2026-11-22 13:58:41+07'
recovery_target_inclusive = 'false'
recovery_target_action = 'pause'
```

Modern PostgreSQL versions require a `recovery.signal` trigger file per documentation. This example illustrates **target semantics** only—never assume `13:58:41` precedes the bad commit without verifying on restored data. `recovery_target_inclusive` governs whether boundary transactions apply depending on target type; verify directly against restored records.

**Never apply sample settings onto a production data directory.** Follow exact vendor/DBA runbooks for your platform (self-hosted, managed PostgreSQL, Kubernetes operator, or cloud DB), some of which restrict direct `recovery.signal` or WAL access.

### 6.2. Logical backup restoration follows a different path

With only `pg_dump`, you typically provision a suitable database and restore schema/data using `pg_restore` or running plain SQL dumps per format. Verify:

- Roles, owners, grants, tablespaces, and **global objects** omitted by single-DB dumps;
- Extensions, collations, encodings, timezones, and PostgreSQL version;
- Constraints, triggers, sequences, indexes, and restore ordering;
- Logical snapshot consistency relative to live writers, and changes committed post-dump;
- Per-object errors and partial-restore state if running in continue-on-error mode.

Never splice physical WAL segments onto a `pg_dump` restore and call it PITR. On very large datasets, index/constraint rebuilds during logical restore can also breach RTO.

### 6.3. Platform verification post-restore before business reconciliation

| Check | Example / expected outcome |
| --- | --- |
| Database startup/recovery | PostgreSQL boots/replays cleanly with no missing-WAL errors at chosen target |
| Right cluster and timeline | Backup/WAL metadata match; no mixed WAL from another cluster |
| PostgreSQL version/extensions | Schema and app run cleanly on restored engine version |
| Roles and connectivity | App role holds least-privilege grants; TLS/certs/secrets work |
| Schema/migration version | Tables/columns/constraints match the Java artifact slated to deploy |
| Disk and I/O | No storage exhaustion; sufficient headroom for replay, rebuilds, and traffic |
| Replication/HA | Plan to rebuild replicas cleanly rather than joining wrong timelines |
| Secret hygiene | Credentials rotated if compromise was possible |

**`SELECT 1` passing only proves a trivial SQL statement ran.** It proves neither business table correctness, complete WAL replay, schema match, cache consistency, nor write-path safety.

## 7. Phase 3 — Multi-layer data reconciliation

**Reconciliation** answers: **does restored data match an acceptable business state, and which follow-up actions remain?**

A restore yields an **ACID-consistent PostgreSQL snapshot** at the target, yet may still diverge from:

- Transactions confirmed after the target that already sent emails, captured funds, or shipped goods;
- Message brokers that acknowledged events before the incident;
- Data warehouses, search indexes, caches, or object stores at different snapshot times;
- External services that executed side effects even though the app never got the response;
- Another system holding state newer than the backup.

Reconcile across **multiple layers**, with explicit owners, reference sources, and signed-off outcomes.

### 7.1. Reconciliation matrix

| Layer | What to verify | Evidence and action |
| --- | --- | --- |
| **Physical/availability** | Missing files/WAL, page read errors, missing extensions? | Restore logs, integrity checks, test queries on synthetic rows |
| **Schema** | Tables/columns/indexes/constraints/functions/sequences/migration version right? | Diff against approved version, verify app compatibility |
| **Data overview** | Row counts, buckets by day/tenant/status, min/max IDs/times? | Segmented summary stats compared against meaningful checkpoints |
| **Keys and relations** | Duplicates, orphan rows, FK/unique/check constraints? | Invariant queries, constraint validation; list discrepancies |
| **Business logic** | Paid orders match payments/ledgers? Negative inventory? | Reconcile against authoritative sources per decision domain |
| **Unknown-outcome transactions** | Client commit timeouts, payment API timeouts, `PENDING` transfers? | Idempotency keys, ledger/event IDs, external transaction histories |
| **Auxiliary data** | Outbox/inbox, caches, search, audits, files, object storage? | Watermarks, versioned rebuild/refresh/replay without duplicate side effects |
| **RPO scope** | Which valid commits were lost in the rollback window? | List by time/ID; decide repair vs. approved exception |

**Systems do not all need identical wall-clock timestamps** if business semantics permit eventual consistency, yet you must define **acceptable drift, duration bounds, and remediation mechanisms**. For monetary ledgers, acceptable drift before opening writes may be **zero**; for analytics, a temporary backlog may be tolerable if transparently surfaced.

### 7.2. Use one consistent read snapshot across multi-query checks

On a restored PostgreSQL cluster **held free of writers**, separate `SELECT`s suffice since data isn't changing. When an isolated snapshot is needed despite internal tasks, wrap checks in a `REPEATABLE READ READ ONLY` transaction:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT status, count(*) AS total_orders
FROM purchase_order
GROUP BY status
ORDER BY status;

SELECT count(*) AS negative_inventory_rows
FROM inventory
WHERE available < 0;

COMMIT;
```

This uses **hypothetical schemas** `purchase_order` and `inventory` to illustrate checking techniques; neither table is guaranteed to exist in every application. Long-running read transactions retain snapshots and hinder cleanup on clusters with writers. Never run heavy full-table checks on a loaded production primary without assessing cost and privileges.

### 7.3. Row counts are only step one, insufficient to prove accuracy

```sql
-- Example: reconcile volumes by tenant and status
SELECT tenant_id, status, count(*) AS order_count
FROM purchase_order
GROUP BY tenant_id, status
ORDER BY tenant_id, status;

-- Paid record counts by business day in an agreed timezone
SELECT date_trunc('day', paid_at) AS paid_bucket,
       count(*) AS paid_orders
FROM purchase_order
WHERE status = 'PAID'
GROUP BY date_trunc('day', paid_at)
ORDER BY paid_bucket;
```

**Never send `tenant_id` values or personal metadata to unauthorized dashboards/tickets.** Reconcile using internal IDs or aggregate checksums within access-restricted channels.

Two databases with **matching row counts** can still hold **different records** or different amounts. Compare stable keys (order IDs, transfer IDs), versions, and critical fields. At large scale, bucket by key/time, compute canonical aggregate hashes, and drill down on mismatches.

Set checksums do not prove accuracy if **the reference source itself was corrupt** or canonicalization differed across sets. They spot differences between **two sets relative to a trusted reference**, rather than replacing business validation.

### 7.4. Data constraints: concrete examples

Suppose:

```sql
-- purchase_order(id, tenant_id, customer_id, status, total_amount, ...)
-- order_item(order_id, tenant_id, product_id, quantity, ...)
-- customer(id, tenant_id, ...)
-- inventory(tenant_id, product_id, available)

-- Non-negative inventory
SELECT tenant_id, product_id, available
FROM inventory
WHERE available < 0
LIMIT 100;

-- Line items lacking matching-tenant header
SELECT i.tenant_id, i.order_id
FROM order_item AS i
LEFT JOIN purchase_order AS o
  ON o.id = i.order_id AND o.tenant_id = i.tenant_id
WHERE o.id IS NULL
LIMIT 100;

-- Orders with negative totals (if prohibited by business rules)
SELECT id, tenant_id, total_amount
FROM purchase_order
WHERE total_amount < 0
LIMIT 100;
```

These queries return **samples of discrepant rows** for authorized investigation. Never expose real customer rows in public docs or tickets. Match rules to your actual domain: a negative value may be valid in a credit-adjustment table while illegal in non-backorder inventory.

Active `FOREIGN KEY` and `CHECK` constraints aid validation, yet do not prove **cross-system invariants**. When logical restores temporarily defer constraints/triggers, **re-enable and validate** them per tool and schema rules before opening writes.

### 7.5. Reconciling money and ledgers

In payment systems, distinguish:

- **Orders**: placed, paying, paid, cancelled;
- **Payment provider**: actual authorization/capture/refund with transaction ID;
- **Internal ledger**: debit/credit postings and idempotency keys;
- **Messages**: payment succeeded/failed events sent or consumed;
- **Compensations**: refunds, reservation releases, debt adjustments.

Example `ledger_entry(transfer_id, account_id, amount_minor_units, ...)` table with two balancing postings per transfer:

```sql
-- Assumes signed (+/-) amount_minor_units per accounting convention
-- and each transfer's ledger postings must sum to 0.
SELECT transfer_id,
       count(*) AS posting_count,
       sum(amount_minor_units) AS net_minor_units
FROM ledger_entry
GROUP BY transfer_id
HAVING sum(amount_minor_units) <> 0
    OR count(*) <> 2
ORDER BY transfer_id
LIMIT 100;
```

This is an **example rule**, not universal for every ledger: transfers with fees, multiple accounts, or multiple currencies can span more than two postings and must balance **by currency, transaction type, and ledger account set**. Always reference real accounting rules. Even `SUM=0` alone does not prove an external payment was captured exactly once.

**Never alter balances manually to "force zero sum"** without knowing which transactions occurred. For money, fixes should generally be **audited, approved adjustment entries**, never silent historical overwrites.

### 7.6. Reconciling at the PITR boundary

Compile commands **confirmed successful** to clients/external systems after the planned target:

| Business ID | Evidence outside database | Present in restore? | Decision |
| --- | --- | --- | --- |
| Order T1 | API returned success before target | Yes | Verify status/amount |
| Order T2 | Payment captured after target | No | Reconcile and restore state under control |
| Order T3 | Client timed out during commit | Unknown | Query payment/ledger source; never blindly replay |
| Message E1 | Broker ACKed publish | Outbox row missing in restore | Block double-send; deduplicate by event ID |
| File F1 | Object uploaded cleanly | DB metadata rolled back | Reconcile object; recreate metadata if valid |

IDs above are **illustrative**. Real lists must come from authoritative sources and access-controlled logs, tagged with confidence levels. If an external provider is online yet lacks idempotency-key lookups, enforce manual review rather than assuming a timeout meant failure.

## 8. Out-of-DB data and post-restore replay hazards

PostgreSQL backups **do not automatically synchronize** with message-broker consumer offsets, Redis contents, filesystem blobs, or payment-provider ledgers.

### 8.1. Outbox/inbox and message offsets

Consider the sequence:

```text
13:59  DB commits order #T4 + outbox event E4.
14:00  Event E4 publishes; consumer triggers email/payment side effects.
14:01  DB undergoes PITR back to 13:58.
14:02  Outbox E4 is gone in the restored DB; broker/payment still know E4.
```

Recreating order #T4 under a new ID or replaying events unaware that E4 already executed risks **duplicate emails, double charges, or corrupted states**.

Remediation steps:

1. **Pause producers/consumers** carrying side effects during reconciliation.
2. Record **offsets/watermarks**, event IDs, idempotency keys, and consumer state everywhere.
3. Reconcile restored DB against ledgers, inbox/dedup tables, and broker event history.
4. Enforce **durable idempotency** at consumers right where side effects occur; never rely solely on in-memory JVM flags.
5. Replay only proven gaps; hold unclear cases in `NEEDS_RECONCILIATION`.
6. Restart workers in controlled order to avoid thundering-herd spikes across all queues at once.

**Outbox guarantees atomic commit of business state and events within the DB transaction**, not end-to-end exactly-once delivery across payments, emails, or brokers. Post-PITR, outbox and inbox tables can sit at **different points in time** than external messaging systems, making deduplication and reconciliation vital.

### 8.2. Caches, search indexes, and materialized read models

Caches can hold data from **before or after** the restore point. Never assume caches are merely "older than the DB": when a DB restores backward via PITR, caches can hold **future versions** relative to the restored DB. That can cause the app to skip recovered updates or write stale values.

Strategy:

- Invalidate entire cache namespaces/epochs, or bump generations so stale entries are never served;
- Rebuild search indexes from the reconciled source of truth;
- For multi-tenant caches, preserve strict tenant isolation and authorization;
- Never rely on un-rebuilt read models for monetary, authorization, or inventory decisions;
- Verify invalidation/rebuild lag meets freshness contracts before opening broad read traffic.

If `cache.clear()` risks a cache stampede, plan gradual warm-up, request throttling, and refresh rate limits.

### 8.3. Object storage and external files

When PDFs/images sit in object storage while metadata sits in PostgreSQL, PITR can lose references to new files or restore metadata pointing to deleted external files. Reconcile:

- Object IDs and versions/ETags/hashes against metadata rows;
- `PENDING/READY` statuses, orphaned files, and dangling metadata references;
- Object permissions and retention/legal holds;
- Recovery paths from separate versioned/backed-up storage if objects were deleted.

Never bulk-delete "orphan files" right after restore: they may be valid files uploaded after the PITR point needing metadata re-linking.

### 8.4. Schema migrations and Java versions

If backups are at schema `V42` while live code expects `V47`, booting current apps against `V42` can:

- Crash due to missing columns/tables;
- Trigger unintended automatic migrations;
- Write legacy-compatible data that breaks upgrades;
- Skip legacy records due to incompatible mappers.

Thus, **version gates** must verify the **database schema ↔ Java artifact** pair. If migration is part of recovery, run it **on the isolated restore cluster** after taking a pre-migration snapshot and following its own verification plan. Never let old and new Java instances race running migrations concurrently during recovery.

## 9. Phase 4 — Defining gates before reopening traffic

Instead of a single "done" switch, divide cutover into **evidenced gates**. Every gate must specify: owner, PASS criteria, confirmation timestamp, allowed traffic scope, stop conditions, and fallback path.

| Gate | Must pass before advancing | Suggested owner | On FAIL |
| --- | --- | --- | --- |
| **G0 — Incident contained** | Old writers fenced, side-effect jobs/queues paused, evidence preserved | Incident commander + SRE | Hold isolation, do not reroute |
| **G1 — Restore valid** | Backup/WAL/target right, PostgreSQL up, isolated topology, no missing system data | DBA | Re-pick source/target or fix restore |
| **G2 — Data reconciled** | Core invariants, ledgers/payments/outbox/files, and affected RPO window checked | Data owner + business | Hold maintenance, repair, or seek exception sign-off |
| **G3 — Application ready** | Java/schema match, DataSource points to right DB, secrets/TLS/roles valid, cache/workers gated | App owner + SRE | Keep app out of target group |
| **G4 — Read traffic safe** | Read queries accurate, latency/errors stable, permissions intact, no wrong-epoch cache reads | App owner | Stop or throttle reads |
| **G5 — Canary write safe** | Idempotent write tests pass, read-back accurate, zero unintended side effects | App + DBA + business | Halt writes, investigate and reconcile canary |
| **G6 — Ramp-up accepted** | SLOs stable, zero new drift, controlled queue drain | Incident commander | Throttle traffic/hold gate; never blindly roll back data |

**Never mark G2 = PASS merely because a few queries didn't error.** Business gates require **predefined invariants** and representative evidence across critical data slices. If RPO wasn't met or unknown-outcome transactions remain, record **accepted exception, pending resolution, or BLOCKED**—never disguise it as "no errors."

### 9.1. Sample gate decision record

```text
Incident ID: INC-XXXX
Gate: G2 - Data reconciled
Recovery cluster: dr-orders-2026xxxx
Recovery target: timestamp / LSN / version (verified)
Actual RPO: ...
Check results:
  - Schema/version: PASS
  - Bucketed order counts: PASS/FAIL + report ID
  - Ledger/payment mismatch: 0 unresolved / N pending reconciliation
  - Outbox/inbox: watermarks and replay plan
  - Cache/files/search: status and owner
Approved exceptions: ...
Approver sign-off: ...
Decision timestamp: ...
Next traffic stage: READ_ONLY
Stop condition: ...
```

Never include raw card numbers, tokens, PII, JDBC passwords, or literal-value SQL inside decision records. Link access-restricted reports via reference IDs.

## 10. Preparing the Java application for the restored database

### 10.1. Distinguish liveness, readiness, and data safety

- **Liveness**: Java process is alive; governs whether to restart the process.
- **Readiness**: instance is fit to receive the **permitted traffic tier** during recovery.
- **Data safety gate**: business/data/topology evidence approved by owners; an **operational decision**, never replaced by `SELECT 1`.

In Spring Boot/Kubernetes you can pair readiness probes/Actuator with a control plane, yet a `200` HTTP health endpoint alone never proves writes are safe. When reads are safe while writes are not, you can advertise readiness for **read-only routes** while blocking writes at gateway/application policies **and** DB enforcement.

### 10.2. Simple gate state model in Java

Pure Java illustration expressing **"block writes until gate passes"**:

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

enum RecoveryMode {
    BLOCKED, READ_ONLY, CANARY_WRITE, OPEN
}

final class RecoveryTrafficGate {
    private final AtomicReference<RecoveryMode> current =
            new AtomicReference<>(RecoveryMode.BLOCKED);

    public RecoveryMode mode() {
        return current.get();
    }

    // Invoked only by an authorized control plane after gate sign-off.
    public void setMode(RecoveryMode approvedMode) {
        current.set(Objects.requireNonNull(approvedMode));
    }

    public boolean allowRead() {
        return current.get() != RecoveryMode.BLOCKED;
    }

    public boolean allowWrite(boolean approvedSyntheticCanary) {
        return switch (current.get()) {
            case BLOCKED, READ_ONLY -> false;
            case CANARY_WRITE -> approvedSyntheticCanary;
            case OPEN -> true;
        };
    }
}
```

This snippet illustrates a state machine only, **not a production gating system**:

- `AtomicReference` holds **in-process JVM state**; it does not synchronize across instances, survive restarts, audit changes, or block an older instance from writing.
- A boolean parameter `approvedSyntheticCanary` is not authentication; clients must never set `true` themselves. Canaries must be identified via **server/gateway-authenticated identities/routes** and tamper-resistant policies.
- Gates must be driven by an authenticated, versioned/epoch-checked, audited config source or HA controller, defaulting to **BLOCKED** whenever state is uncertain.
- App-level traffic gating is only one layer. **DB/network writer fencing** is the critical barrier blocking workers or clients that bypass the gate.

In Java endpoints, enforce policies on **actual write paths**, not just HTTP methods: a `GET` endpoint can trigger accidental DB mutations, and consumers, schedulers, and admin jobs bypass HTTP gateways altogether. Inventory every write vector.

### 10.3. Verify exact PostgreSQL endpoint and role

Read-only diagnostic query checking where a connection actually landed:

```sql
SELECT
    current_database() AS db_name,
    current_user AS db_role,
    pg_is_in_recovery() AS in_recovery,
    current_setting('transaction_read_only') AS session_read_only,
    pg_postmaster_start_time() AS server_started;
```

`pg_is_in_recovery()` helps confirm whether the node is standby/in recovery at check time. It **does not** prove data meets RPO or that all old writers are fenced. Nor should one query on a single connection make you assume every connection in the pool targets the same host.

Verify configuration across:

- Drivers, secrets, TLS certificates, hostnames, and JDBC URLs across **every instance**;
- Active/idle pool connections; stale sockets closed or cycled after route switch;
- Connection proxies/DNS, session affinity, and load balancing never mixing writes/reads onto wrong nodes;
- Transaction managers, isolation levels, write grants, and schema migrations pointing to the exact target database;
- Database/cluster IDs observed securely without logging secret-bearing connection strings.

In HikariCP, already-open physical connections can linger even after DNS updates. Do not assume changing DNS instantly shifts every request to the new primary. You may need to **drain requests, refresh pools, or rolling-restart** per runbook, then re-verify connectivity and old-primary fencing. Never call `close()` on an entire DataSource mid-commit without a draining procedure.

### 10.4. Multi-layer gating

```mermaid
flowchart TD
    CTRL[Incident control plane / decision gate] --> GW[Gateway: block public writes]
    CTRL --> APP[Java API: guard command use cases]
    CTRL --> JOB[Scheduler / Consumer: pause, replay policy]
    CTRL --> DB[DB / Network: fence old writer]
    GW --> APP
    APP --> POOL[Connection pool and transaction manager]
    POOL --> NEW[(Recovered primary)]
    OLD[(Isolated old primary)] -. no write route .-> APP
```

If one layer misses something, remaining layers curb risky mutations. Yet every gate layer needs a **reliable state-propagation path**; an instance holding stale config remains hazardous unless the DB enforces fencing.

## 11. Phase 5 — Reopening read traffic, then staged write traffic

A **progressive traffic reintroduction** plan can follow these phases. Percentages are **illustrative controls**, not mandatory defaults:

**Phase A — Internal verification only (0% public traffic):**

1. Run smoke tests from a dedicated Java instance against the recovered cluster.
2. Read authorized test records; confirm tenant isolation and grants.
3. Verify the API emits zero unintended events, emails, charges, or state mutations.
4. Observe errors, connection pools, SQL latency, and PostgreSQL role/schema/timeline.

**Phase B — Controlled read-only traffic:**

1. Route a small slice of **safe read requests** to the recovered cluster.
2. Verify cache epochs, search indexes, and version-matched responses without leaking data from the old primary.
3. Compare key row counts/fields and errors against expectations; watch p50/p95/p99, error rates, and DB CPU/IO.
4. Expand read traffic only with evidence. Read endpoints must not hide un-gated writes.

**Phase C — Write canary using dedicated test tenants/resources:**

1. Use an **isolated canary set** carrying zero real payment side effects.
2. Execute small transactions, commit, read back from the write leader, and verify idempotency.
3. Test rollbacks, unique constraints, and expected errors; watch WAL, locks, connections, and outbox.
4. Confirm workers/brokers do not leak canary records to real external services.

**Phase D — Live write ramp-up:**

1. Begin with a small approved write slice (e.g., 1% → 5% → 25% → 100% across observation windows).
2. Scale concurrency within measured capacity without unleashing all queued backlogs simultaneously.
3. Watch incoming/completed rates, errors/timeouts, transaction ages, deadlocks, replica lag, outbox backlog, and invariant reconciliation.
4. If any stop condition triggers, **halt ramp-up**, close the write gate or throttle traffic per plan, and preserve new records for reconciliation.

**Phase E — Reopen background tasks:**

1. Start scheduler/consumer groups in dependency and side-effect risk order.
2. Verify offsets, event IDs, dedup/inbox tables, and backlogs before replaying.
3. Bound concurrency/rate to avoid stampeding the newly recovered DB.
4. Keep reconciliation jobs running for `PENDING` transactions and unknown-outcome tasks.

**Adjust Phase D and E ordering to match business dependencies**: if new orders depend on an inventory-reservation worker or outbox relay, enable those safely **before** opening live writes. Never blindly start all workers after the API.

### 11.1. Immediate stop conditions

Example stop conditions:

- Signs of **split-brain** or an app still writing to the old primary;
- Duplicate payments/orders, ledger imbalances, negative inventory, or payment-provider mismatches;
- Write canaries returning success while read-backs diverge or commit outcomes turn unknown;
- Latency/timeouts, pool pending queues, lock waits, WAL/storage, or replica lag breaching approved thresholds;
- Unverified caches/search indexes influencing business decisions;
- Unresolved credential compromise, audit/permission mismatches, or cross-tenant leaks;
- Out-of-order event replays, failing deduplication, or runaway queue backlogs.

Never treat a fixed CPU percentage or fixed soak timer as sufficient proof for every workload. Use **real system baselines and SLOs**, observing over a representative traffic window and request volume large enough to surface defects.

### 11.2. Write canaries must test correctness, not just SQL syntax

A good canary goes beyond `INSERT` succeeding:

- Writes with a **stable operation ID** backed by unique/dedup constraints;
- Reads back committed rows from the authoritative source;
- Retries the same operation ID and confirms zero duplicate side effects;
- Exercises a validation/constraint failure handled cleanly;
- Verifies canary outbox/events never touch external production services;
- Confirms canary data stays isolated with an explicit cleanup workflow.

In PostgreSQL, use a pre-staged canary table or canary tenant. **Never create ad-hoc tables or run arbitrary `DELETE`s against recovering production data** merely to prove writes work. Canary writes can still leave audit logs or trigger side effects; pre-define permitted footprints.

## 12. Phase 6 — Ongoing observation, reconciliation, and incident closure

Once traffic shifts, recovery **is still underway**. Observe at least through a peak-traffic window and long-tail workflows (payment retries, nightly batches, inventory syncs, end-of-day reconciliation).

### 12.1. Risk-oriented dashboards, not just request counts

| Layer | Metrics / signals | Action on anomaly |
| --- | --- | --- |
| HTTP/API | Incoming/completed RPS, p50/p95/p99, timeouts, 4xx/5xx per use case | Throttle traffic, check error mappings/capacity |
| Java/HikariCP | Active/idle/pending, acquire/usage times, connection creation failures | Inspect endpoints, long transactions, stale connections |
| PostgreSQL | Role, CPU/IO, lock waits, deadlocks, commit rate, WAL write/flush, free disk | Assess headroom, locks, and durability |
| Replication | Replica apply lag, timeline/LSN, read-node routing | Avoid routing read-your-writes to lagging replicas |
| Business | Overdue `PENDING` orders, negative inventory, ledger drift, payment reconciliation | Close write gate if invariants break |
| Messaging | Outbox backlog, inbox dedup, event retries, consumer lag, dead-letter queues | Throttle replay, inspect side effects |
| Cache/search | Rebuild progress, cache miss/refresh surges, post-restore stale reads | Limit reads, budget warm-up |
| Security | Roles/secrets, failed authz, cross-tenant accesses, audit gaps | Never widen grants as a "quick fix"; investigate root cause |

Correlate metrics over **the exact same time window** to tell whether latency comes from pools, locks, I/O, or queues. Many counters reset across restores/restarts, so never plot negative counter deltas as "negative throughput." Annotate counter resets and instance/cluster transitions on dashboards.

### 12.2. Unfinished states must never vanish from reports

Even after the API serves traffic normally, there may still remain:

- Payment transactions with **UNKNOWN** outcomes awaiting provider lookup;
- Orders missing outbox events due to PITR rollback;
- Files newer than restored metadata;
- Workers draining overdue backlogs;
- Customers requiring outreach for unrecoverable transactions;
- One or more cross-system reconciliation reports with open drift governed by explicit remediation SLAs.

Close the technical incident only when all remaining items are **resolved or handed off as tracked tasks with owners, deadlines, monitoring, and explicit business sign-off**. Never clear discrepancy logs merely to turn dashboards green.

### 12.3. Periodic post-reopening reconciliation

Once write traffic resumes, run verification queries against a **read-only snapshot** or controlled read source. For instance, every 5 minutes reconcile overdue `PENDING` transfers, unpublished outbox rows, and captured payments lacking DB orders, adjusting cadence to business SLAs.

Comparisons must share **clear checkpoints/watermarks**: never compare PostgreSQL "all transfers up to right now" against a payment-provider export lagged by 5 minutes and raise false mismatch alarms. Align time/ID windows and account for late-arriving events.

## 13. Rollback or failback after opening writes: avoid compounding data loss

### 13.1. "Switching back to the old primary" is not an Undo button

Suppose cluster B recovered cleanly and accepted 10,000 new orders. Old cluster A still holds pre-cutover state. Simply flipping DNS back to A means:

- Those 10,000 new orders may be **absent** in A;
- Clients may resend the same idempotency keys to A and execute again;
- Outbox, inbox, and consumer offsets diverge;
- Replicas or HA controllers can attach to the wrong timeline and corrupt replication.

After promotion or PITR, PostgreSQL may advance to a **new timeline**. Never assume the old data directory can simply rejoin the new primary as an ordinary replica; follow a PostgreSQL/HA-supported and tested reinitialization or resynchronization workflow.

### 13.2. When canary or ramp-up fails

The safe procedure typically runs:

1. **Close the write gate and stop new write traffic**, letting in-flight transactions finish or abort cleanly per policy.
2. **Fence** every writer outside the approved topology.
3. **Mark incident state and cutover timestamp**: which requests arrived, which commit outcomes remain unclear.
4. **Preserve newly generated data**, outbox, ledgers, audits, and external events.
5. Analyze whether to **repair/roll forward in place** or build a fresh recovery candidate.
6. If switching clusters is truly necessary, perform a **fresh cutover** with a synchronization/replay/reconciliation plan from the cluster that took writes—never an unconditional "DNS rollback."

For pure performance issues, reducing concurrency or switching to read-only can stabilize the system. For **business-invariant failures**, prioritize correctness and halt uncontrolled writes even if RTO stretches.

### 13.3. Planned failback

When returning to the original region/cluster after the incident settles:

- Ensure the old cluster is **rebuilt and synchronized** from the currently authoritative primary via a supported procedure;
- Establish fresh replication, verifying timeline/LSN, lag, and grants;
- Run read canaries first, verifying data at matching watermarks;
- Briefly freeze/quiesce writes per cutover plan or use fenced leader transfer;
- Shift routes, refresh pools, and confirm only **one authoritative writer** exists;
- Continue canary, ramp-up, and reconciliation like a fresh production cutover.

**Never auto-failback merely because the old site turned "green"**: it may lack new commits already persisted on the recovered site.

## 14. Scheduling recovery drills and measuring real capability

Undrilled runbooks fail when emergencies strike: unreachable secrets, missing WAL, slow restores, missing permissions, cache stampedes, or teams unsure when writes may reopen.

### 14.1. Types of drills

| Type | Execution | Goal |
| --- | --- | --- |
| **Tabletop** | Walk through decisions on hypothetical scenarios without touching production | Clarify owners, gates, RPO/RTO, communications |
| **Backup verification** | Check manifests/checksums, backup/WAL availability | Catch missing or corrupt inputs |
| **Isolated restore drill** | Spin up separate PostgreSQL cluster from real protected backups | Measure restore time, WAL replay, verify schema |
| **PITR drill** | Recover to before a simulated bad transaction | Validate target selection and excluding harmful commits |
| **Application DR drill** | Java connects to restored DB, runs canary in safe environment | Verify DataSource, schema, roles, caches, readiness |
| **Replay/reconciliation drill** | Simulate duplicate events, lost ACKs, metadata drift | Prove idempotency and reconciliation |
| **Controlled failover exercise** | Test HA topology with explicit rollback/fencing in authorized environment | Validate leader switch, routing, split-brain prevention |

Never load sensitive production data into a test environment lacking equivalent safeguards. When real production backups must be used, enforce encryption, access controls, network isolation, retention, and post-drill destruction per policy.

### 14.2. Measuring RTO by phase

**Hypothetical** timeline for a 90-minute write RTO objective:

| Phase | Phase duration (min) | Cumulative minutes from detection |
| --- | ---: | ---: |
| Declare incident, fence writers | 8 | 8 |
| Identify recovery source / PITR point | 12 | 20 |
| Provision cluster and restore base | 28 | 48 |
| Replay WAL / verify target | 12 | 60 |
| Verify schema and core reconciliation | 15 | 75 |
| Read-only / write canary / target ramp-up | 12 | 87 |

This is purely an illustrative time budget; nothing guarantees a specific system completes phases within those minutes. Some phases overlap in parallel, yet **never skip gates because you are behind schedule**. If financial reconciliation needs 40 extra minutes, report that RTO will miss or adjust permitted service scope via business decision.

### 14.3. Post-drill report

Reports should capture:

- Backup tool/PostgreSQL/Java versions, topology details, and data size;
- Intended PITR point vs. **actually proven point**;
- Actual RPO and RTO, phase breakdown, and causes of delays;
- Checksum/manifest/schema results, restore errors, data mismatches;
- Checks on permissions, routing, connection pools, and split-brain prevention;
- Pass/fail rates for idempotency, event replay, and canary tests;
- Manual steps, hard-to-get permissions, and single-person dependencies;
- Action items with owners and due dates.

Regularly **practicing recovery** is the only way to know whether backups are usable. Daily backup successes without restore/reconciliation drills prove only that files or snapshots were written—not that the service can recover.

## 15. End-to-end scenario: job accidentally deletes paid orders

### 15.1. Context

A Java system includes:

- PostgreSQL primary and one read replica;
- Verified base backup from **12:00**, WAL archive through **14:05**;
- An external payment service keeping its own capture history;
- Outbox publisher and email-notification consumer;
- External catalog cache and search index;
- Hypothetical targets: **5-minute RPO**, **90-minute write RTO**.

Timeline:

```text
13:58:20  Order A settles payment and receives success confirmation.
13:59:10  Buggy job executes DELETE with wrong predicate.
13:59:12  DELETE commits; subset of order data lost.
13:59:20  Payment provider captures transaction B.
14:00:00  Alert detects sudden drop in order count.
14:02:00  Incident commander closes writes and pauses consumers.
14:05:00  WAL archive remains continuous up to this point.
```

**Common trap:** restore to 13:59:09, reopen write APIs immediately, and claim "restored before the delete." If transaction B or outbox events occurred after that point, they may **be absent in the DB** even though the payment provider or broker already recorded them.

### 15.2. Recommended response workflow

1. **Contain.** Block all old writers, the faulty cron job, email/payment workers, and CDC if emitting side effects; preserve logs/timelines and affected user lists.
2. **Pick target.** Pinpoint the harmful commit from DB/WAL evidence and run PITR to just before it on an isolated cluster. Never use the 14:00 alert time if DELETE committed at 13:59:12.
3. **Verify integrity at target.** Order A must exist and show paid per trustworthy data; deleted rows should reappear; schema matches the Java artifact.
4. **Reconcile post-target transactions.** Transaction B at the provider must be identified via payment ID/idempotency key. If the DB lacks B, create an audited repair task; never call capture again just to "recreate the order."
5. **Reconcile outbox/cache/search.** Identify events already published despite missing outbox rows at the target; block duplicate replays; retire old cache epochs and rebuild read models.
6. **Approve RPO.** List valid commits in the rolled-back window alongside repair results. If unverified transactions remain, the business decides whether to open **read-only** or stay in maintenance.
7. **Open canary.** Once old sources are fenced and Java points to the new cluster, test reads/writes with synthetic operation IDs while monitoring locks, pools, WAL, errors, and invariants.
8. **Gradual ramp-up.** Permit real writes at approved percentages/slices, then enable deduplicating rate-limited consumers; track open reconciliation items.

Note: in ordinary Markdown docs, steps above expand into checklists with owners and deadlines. In real incidents, **passing criteria** matter more than rushing through checkboxes.

### 15.3. Possible outcomes of the scenario

| Finding | Can traffic open? | Reason |
| --- | --- | --- |
| Restore succeeded yet payment B unreconciled | Read-only or restricted per policy | Opening writes risks duplicating/overwriting transactions |
| Payment B verified; repaired with original ID, ledger balanced | Can proceed to write canary | Cuts risk of duplicate side effects |
| WAL archive missing right before DELETE | Cannot assert PITR target | Must pick another source or report RPO miss |
| Cache epoch unchanged yet UI serves reads | Needs verification/gating | Cache may reflect state from a discarded timeline |
| Old cluster still receives writes from a scheduler | **Do not open** | Split-brain and divergent data risk |
| Write canary passes yet ledger mismatches rise | Halt writes, investigate | Business SLO fails despite healthy API latency |

## 16. One-page runbook template for operations teams

A full runbook can be lengthy, yet during an incident the front page needs **who is doing what and why**. Adaptable template:

```text
RUNBOOK: PostgreSQL recovery -> reconciliation -> traffic reintroduction

INCIDENT:
  ID: ...
  Severity / impact: ...
  Start / detected at / timezone: ...
  Incident commander: ...
  DBA owner: ...
  App owner: ...
  Business data approver: ...

SERVICE CONTRACT:
  RPO objective: ...
  RTO read/write objective: ...
  Critical invariants: ...
  Allowed degraded mode: ...

CONTAINMENT:
  [ ] Disable/block harmful writers (API, scheduler, consumer)
  [ ] Fence old primary, verify network/role and route
  [ ] Preserve evidence, backups, WAL, event offsets
  [ ] Protect secrets and lock down recovery environment

RESTORE CANDIDATE:
  Backup ID / manifest: ...
  WAL chain / timeline: ...
  Recovery target + rationale: ...
  Restored endpoint / version: ...
  Recovery / schema validation result: ...

RECONCILIATION:
  [ ] Counts and key-set/version checks
  [ ] Constraints and domain invariants
  [ ] Ledger / payment / inventory / auth
  [ ] Unknown commit outcomes and idempotency
  [ ] Outbox / inbox / broker offsets
  [ ] Cache / search / files / object storage
  RPO actual + exceptions: ...
  Open discrepancies + owner + deadline: ...

TRAFFIC GATES:
  G0 containment: PASS/FAIL - signed by ...
  G1 restored platform: PASS/FAIL - signed by ...
  G2 data reconciled: PASS/FAIL - signed by ...
  G3 app ready: PASS/FAIL - signed by ...
  G4 read-only traffic: PASS/FAIL - signed by ...
  G5 synthetic write canary: PASS/FAIL - signed by ...
  G6 controlled ramp-up: PASS/FAIL - signed by ...
  Active mode: BLOCKED / READ_ONLY / CANARY_WRITE / OPEN
  Stop conditions: ...
  Owner of traffic routing: ...

AFTERCARE:
  [ ] Replication and backup pipeline re-established
  [ ] Data reconciliation backlog tracked
  [ ] User/business communication completed
  [ ] New backup after recovery verified
  [ ] Action items, timeline, evidence and drill updates recorded
```

Before using, replace all `...` and placeholders with **non-sensitive** references pointing to secure vaults. Version-control runbooks, restrict edit access, and drill regularly. Never embed destructive commands into a "one-click runbook" without gates and target path/cluster verification.

## 17. Self-check questions and exercises

**Q1.** A PostgreSQL backup from 13:00 restores cleanly. Incident hit at 14:00, RPO is 5 minutes. Is restoring the 13:00 copy sufficient grounds to declare RPO met?

**Q2.** A replica has under 50 ms lag yet replayed the mistaken `DELETE`. Will promoting this replica resolve the logical data loss?

**Q3.** Why is `SELECT 1` succeeding on the recovered cluster insufficient to reopen the order-creation API?

**Q4.** Can you obtain a consistent SQL transaction snapshot at a PITR point that is still inconsistent with a payment provider? Give an example.

**Q5.** After PITR, `purchase_order` row count equals the original backup. Does that prove zero valid orders were lost? What else should be checked?

**Q6.** The old primary was removed from DNS, yet a batch job still holds an old JDBC connection. Is fencing complete?

**Q7.** An outbox event already sent an email before the incident, yet the outbox row vanished after PITR. Should a new event with a new ID be created and resent immediately?

**Q8.** The DB restored at schema `V42`, while running Java code requires `V47`. What must the gates check?

**Q9.** The gateway allows only GET requests, yet one GET endpoint updates `last_viewed_at` in the database. Is the system truly read-only?

**Q10.** A canary write into a temporary table succeeds. Is that enough to prove payments, outbox, transaction idempotency, and tenant permissions are all healthy?

**Q11.** Cluster B took 1,000 new orders post-failover. Old cluster A has been repaired. Can DNS simply flip back to A immediately?

**Q12.** Why must **actual RTO be measured up to safe traffic reopening**, rather than timing only PostgreSQL file restoration?

**Q13.** A user timed out while the order-creation API called `commit()`; the DB restored to before the request, yet the payment provider captured funds. How should retries behave?

**Q14.** A WAL archive is missing a span between the base backup and recovery target. Can you "skip" that gap and pick an arbitrary later PITR point?

**Q15.** Why verify backup/WAL manifests, RPO, and business recovery **before** starting backlog-processing workers?

### Answer hints

1. **No.** The 13:00 copy leaves up to a 60-minute gap. A 5-minute RPO demands a sufficiently fresh recovery source (typically verified WAL/replica) and matching commit evidence.
2. **No.** Replicas replicate mistaken deletes too. You need PITR prior to the harmful commit or controlled repair.
3. It only proves a trivial connection/query works—not schema, business data, transactions, endpoints, write privileges, caches/outbox, or fencing.
4. **Yes.** DB reverts to 13:58 while the provider captured payment at 13:59. Ledgers/orders may miss externally settled transactions.
5. **No.** Equal counts can differ in IDs, versions, or amounts. Reconcile IDs, buckets, hashes, invariants, and external sources.
6. **Not yet.** DNS does not sever open sockets; fence old writers at DB/network/HA layers and verify batch jobs drained or blocked.
7. **No.** Risks duplicate sends. Reconcile event IDs, broker offsets, inbox/dedup tables, and external side-effect states before replaying.
8. Confirm artifact/schema compatibility; execute controlled migrations during recovery with valid extensions/roles/constraints, preventing concurrent instance migration races.
9. **No.** "Read-only" must reflect **actual side effects**, not HTTP methods. That endpoint must be blocked/fixed or routed through write gates.
10. **No.** Canaries must exercise core use cases and verify commit read-backs, idempotency, side effects, and permissions without risky live transactions.
11. **No.** A lacks 1,000 commits; rebuild/catch up A, verify data, fence, and run a fresh cutover on the right timeline.
12. Service RTO includes containment, target selection, restore, WAL replay, reconciliation, app readiness, canary, and gated traffic reopening.
13. Never retry with a new operation ID. Look up via idempotency/payment ID; mark `NEEDS_RECONCILIATION`, repair, or refund per approved business rules.
14. **No.** Physical PITR requires a continuous valid timeline-matched WAL chain; missing WAL demands another valid source, an alternate plan, or reporting an RPO miss.
15. Workers can send duplicate emails/charges, reprocess old events, or widen drift while the DB is incomplete. Verify backups/WAL and reconcile authoritative state before starting controlled replay.

## 18. Pre-reopening acceptance checklist

- [ ] Incident classified; blast radius/RPO/RTO and decision owners recorded.
- [ ] Old writers, cron jobs, consumers, and non-HTTP write paths properly **fenced or paused**.
- [ ] Backups/manifests/WAL chain, versions, timelines, targets, and restore sources verified.
- [ ] Restore executed in an isolated environment without triggering real side effects.
- [ ] PostgreSQL boots cleanly at recovery target; roles, tablespaces, extensions, TLS, and schemas valid.
- [ ] `pg_dump` logical restores never confused with physical WAL PITR; missing WAL never hidden.
- [ ] Row counts, keys/versions, constraints, tenant scopes, and **business invariants** reconciled across critical slices.
- [ ] Ledgers, payments, inventory, access controls, and unknown commit outcomes checked against authoritative sources.
- [ ] Outbox/inbox, broker offsets, CDC, files/object storage, caches/search have reconciliation or rebuild plans.
- [ ] Unresolved `PENDING` records or mismatches have explicit owners and decisions before opening writes.
- [ ] Database schema and Java release paired compatibly, with no unplanned auto-migrations.
- [ ] All Java instances connected to the right recovered primary/replicas; stale pools and old routes cleared.
- [ ] Gates G0–G6 defined with PASS/FAIL criteria, signed approvals, and stop conditions.
- [ ] Read-only enforced as **zero side effects**, not merely HTTP GET or feature flags.
- [ ] Write canaries executed on safe resources with committed read-backs, verifying retries and idempotency.
- [ ] Traffic ramped gradually under SLOs and real load; consumers/backlogs reopened with rate limits.
- [ ] Write-halt plan and preservation of new commits ready; no blind failback to old primary.
- [ ] Dashboards track latency, errors, pools, WAL, replica lag, outbox, ledgers, and reconciliation backlogs.
- [ ] Secrets/backups/logs access-controlled; incident evidence scrubbed of unnecessary sensitive data.
- [ ] Actual RPO/RTO reports, drill lessons, fresh post-recovery backups, and follow-up actions tracked.

**Key takeaway:** Recovery does not end when the database comes online. A persistence system only reopens safely when **the authoritative data is restored to the right point, invariants and external side effects are reconciled, only one authoritative writer exists, and the Java application resumes service through verified gates**. Measure RPO/RTO by real business outcomes; for unknown-outcome transactions, duplicate events, or PITR-rolled-back data, always prioritize idempotency, reconciliation, and risk transparency over rushing traffic open.
