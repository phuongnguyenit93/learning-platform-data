# Responding to Migration Failures and Incompatible Schema Changes

A database schema deployment that succeeds at the DB layer can still trigger an incident immediately afterward: old application instances read a newly renamed column, background workers keep writing in the old format, the migration holds locks causing API timeouts, or a backfill corrupts data even though every statement ran to completion. In such incidents, deciding to "roll back immediately" sounds sensible yet can be dangerous if the **new schema already accepted valid writes** that old app versions cannot interpret, or if data transformations **cannot be reversed by a down migration**.

This lesson belongs to the **Data Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, supporting skills in detection and impact classification, Incident Command organization, investigation, mitigation and recovery verification, emergency communication, blameless postmortems, runbook improvements, and drills.

> **Principle:** Responding to a migration failure must simultaneously protect three things: **availability of still-running application versions**, **correctness of committed data**, and **the path back to or forward to a verified compatible state**. "Migration tool reported success," "pods Ready," or "code rollback finished" do not independently prove those three conditions.

Status names, timestamps, SEV levels, and PostgreSQL examples below are **training illustrations**, not authorized production procedures. Any DDL/DML changes, job stops, rollbacks, restores, or data repairs must be approved by authorized roles per policy, with risk assessments and verification plans.

## 1. Properly Separating the Three Layers Often Lumped Under "Migration"

### 1.1. DDL, Data Conversion, and App Rollout Are Three Distinct Tasks

| Layer | Examples | How It Can Fail |
|---|---|---|
| **Schema / DDL** | Add/drop/rename columns, alter types, add constraints/indexes, update views, partition tables | Table locks, timeouts, incompatible schema, constraints rejecting writes, invalid indexes |
| **Data migration / backfill** | Copy values to new columns, convert units, merge entities, set foreign keys, rebuild projections | Bad writes, partial writes, lost legacy info, duplicate retries, heavy WAL volume |
| **Application / consumer rollout** | Change ORM models, SQL, serializers, prepared statements, CDC schemas, jobs/exports | Old apps hit missing columns, new apps assume populated data, workers/partners break on new events |

An incident may begin with DDL, yet the hardest part to fix is often **data already transformed or written after the DDL**. Pinpoint **which steps actually committed** and **which versions remain active**, rather than merely noting "migration #42 is running."

### 1.2. Terms to Distinguish During an Incident

- **Migration declared complete:** tooling marks a step finished per its own semantics.
- **Schema applied:** the database catalog reflects changes; partial changes may have committed.
- **Backfill complete:** data within conversion scope was populated; not automatically correct.
- **Compatibility verified:** supported app versions, workers, queries, reports, and CDC pipelines still read/write properly.
- **User recovery verified:** user journeys operate with accurate, complete, fresh, and stable data.
- **Rollback app:** revert code or feature flags to the previous version; **does not undo DDL/DML**.
- **Down migration:** attempts to reverse schema changes; **does not guarantee recovery of dropped or lossily converted data**.
- **Roll-forward:** modify schema, code, or data to advance to a new compatible state rather than trying to turn everything back.

One of the most common coordination mistakes is reporting "rolled back" without stating **what was rolled back**, who verified it, and what state the data is in.

## 2. Building a Version-Compatibility Matrix Before Choosing Containment

### 2.1. App–Schema Matrix

Suppose two application versions `App v1` and `App v2`, alongside two database states `Schema S1` and `Schema S2`.

| Combination | Must Verify | Example Risk |
|---|---|---|
| **App v1 + S1** | Does the old baseline work properly? | Likely fine unless v2 already modified data |
| **App v1 + S2** | Does S2 keep columns, defaults, constraints, and semantics v1 needs? | Dropped/renamed columns or new `NOT NULL` break v1 inserts |
| **App v2 + S1** | Can the new app boot before schema expansion? | SQL references non-existent new columns |
| **App v2 + S2** | Is old data sufficiently backfilled and are new semantics right? | App v2 reads `NULL` or unconverted values |
| **Old Worker/ETL/CDC + S2** | Have non-API consumers switched yet? | Weekly batches, ORM migration jobs, BI views, or connectors break |

During a rolling rollout, **App v1 + S2** and **App v2 + S2** coexist for minutes or longer. Even after the main app upgrades completely, weekly cron jobs, partner exports, read replicas, prepared-statement caches, or low-traffic workers may still expect the old schema.

Never assume "old versions are gone" just because one deployment shows 100% new pods; check **all read/write paths and secondary tasks**.

### 2.2. Read and Write Compatibility Must Be Evaluated Separately

A change can be readable yet fail writes:

- Adding a `NOT NULL` column without a default usable by old writers: **INSERTs rejected**.
- Old app reads a view with a new column, yet its serializer rejects a newly added enum value.
- New app uses the new column while backfill is only partial: **wrong or missing reads**.
- Old app keeps writing the old column while new app reads only the new column: **data divergence**.
- API response shape remains valid, yet tax/pricing semantics changed: **valid types, wrong business logic**.

Track **read-compatibility**, **write-compatibility**, and **data-semantic compatibility** separately instead of one `compatible: true` field.

### 2.3. Illustrative Deployment Flow

```mermaid
flowchart LR
    A["App v1 + Schema S1"] --> B["Expand schema S1.1 (backward-compatible)"]
    B --> C["App v1 and v2 coexist"]
    C --> D["Controlled backfill + reconciliation"]
    D --> E["New apps/workers/consumers read/write stably"]
    E --> F["Wait out rollback horizon + legacy dependencies"]
    F --> G["Contract schema S2"]
```

Key point: **Contract** (dropping old columns, tightening constraints, removing compatibility views) must wait until no consumers rely on the old interface and new data is verified. If forced to roll back mid-stream, know **which milestones remain backward-compatible**.

## 3. Schema Changes Likely to Cause Incidents

| Change | Compatibility Risk | Data / Performance Risk |
|---|---|---|
| **Drop/rename column** | Legacy SQL, ORMs, views, jobs, prepared statements miss column | Old data may be lost; app rollback cannot bring column back |
| **Type conversion** | Decoders/drivers incompatible; cast failures | Overflow, precision loss, irreversible conversion, large table scan/rewrite |
| **Add `NOT NULL` / CHECK / FK** | Old writers omit valid data | Historical rows fail constraint; validation/locking can take long |
| **Add unique constraint/index** | Previously allowed duplicate writes rejected | Historical duplicates fail build; invalid index artifacts need cleanup |
| **Change default** | Old app relies on old default; new relies on new | New rows carry shifting semantics over time |
| **Add/change enum or status** | Old app fails on new value despite column existing | Consumers take wrong branches; irreversible workflow states |
| **Change primary/foreign keys** | Key-based APIs/ORMs/CDC fail | Broken 1:1 mappings, orphans, wrong tenant links |
| **Change partitioning / routing** | Queries hit only old partitions | Missing/duplicated data, wrong keys, retention hazards |
| **Migration triggers / dual-writes** | Two paths writing differently | Recursion, duplicates, races, wrong update order |
| **Change views / materialized views** | Consumers depend on column names and types | Stale results, missing groups, or wrong totals |
| **Change CDC/event schema** | Old consumers fail to decode/deserialize | DLQs, backlogs, skipped events, wrong downstream projections |

Not all changes above are equally risky across engines/versions. For instance, modern PostgreSQL optimizes adding a column with a constant default without rewriting the table, yet **DDL locks and compatibility requirements** still apply—never assume an optimization guarantees zero disruption.

## 4. Impact Paths to Map Before Intervening

### 4.1. Impact Map from Schema to Users

```mermaid
flowchart TD
    D["DDL / schema version / migration runner"] --> DB["Primary DB"]
    DB --> API["API/ORM - old and new versions"]
    DB --> W["Batches/workers/schedulers"]
    DB --> R["Read replicas/caches/views"]
    DB --> CDC["Outbox/CDC/connectors"]
    CDC --> Q["Queues / events"]
    Q --> PROJ["Search / Analytics / Partners"]
    API --> UX["User journeys"]
    W --> UX
    R --> UX
    PROJ --> UX
    DB --> AUD["Audits/WAL/backups"]
```

A successful change on the primary can break **a replica that hasn't applied WAL yet**, an un-restarted worker, or a connector failing on the new schema. Know which system is the **system of record**, which are projections/caches, and who owns each dependency.

### 4.2. Gathering Metadata Along the Right Dimensions

| Dimension | Data to Collect | Questions |
|---|---|---|
| **Change** | Migration ID, checksum, step order, SQL/logic, tool version | Which steps started/committed/failed? |
| **Application** | Versions, feature flags, pods/workers, canary/region | Which code still relies on the old contract? |
| **Database** | Schema catalog, constraint/index state, DB roles, transactions/locks | Is DDL holding locks, committed, or partially unapplied? |
| **Data** | Entity keys, before/after, backfill checkpoints, invariants, transaction IDs | Which subsets are valid/corrupted/unconverted? |
| **Replication/CDC** | WAL/LSN, standby apply, slots/queues, consumer schemas, DLQs | How far has the new state propagated? |
| **Business** | Journeys, deadlines, commit errors, billing, tenant permissions | Confirmed consequences and hard-to-reverse risks? |
| **Authority** | IC, DBA/data owner, rollback/DDL approvers, security | Who holds authority to stop, repair, or reopen? |

Record **unknowns** too: a migration runner reporting `failed` does not prove "no DDL committed," and a `success` log does not prove every record is right.

## 5. Triage: Pinpointing the Broken Layer Instead of Reading SQL Errors Alone

### 5.1. Symptom-to-Hypothesis Matrix

| Symptom | Possibilities to Check | Verification Evidence |
|---|---|---|
| `column does not exist` / `relation does not exist` | App booted ahead of DDL, wrong schema/`search_path`, rename/drop, lagging replica | App versions, DB node/role, catalog at each target |
| `null value violates not-null constraint` | Old writer omits field, backfill/default inadequate | Writer version, DDL constraints, data and INSERT shape |
| `duplicate key violates unique constraint` | Historical duplicates, non-idempotent retries, migration mis-generating keys | Duplicate key sets, transaction IDs, constraint activation time |
| `invalid input value for enum` / cast error | New value unknown to DB/app decoder | Enums/schemas, client versions, serialization path |
| API latency/timeouts spike right during DDL | DDL waiting on/holding locks, table scan/rewrite, WAL/I/O pressure | Wait events, blocking sessions, migration step, CPU/I/O |
| Backfill job "finished" yet outputs wrong | Faulty mapping, race with live writes, skips/duplicates, missing idempotency | Key/version reconciliation and checkpoints |
| API OK yet CDC/analytics missing | Connector/schema registry mismatch, WAL/queue lag, consumer crashes | DLQs, apply offsets, schema versions, system of record |
| App rollback increases errors | New schema or data incompatible with v1 | Compatibility matrix, v2-written rows, feature flags |
| Single tenant errors while others normal | Tenant-specific partitions/flags/row constraints | Tenant routing, schema versions, unconverted legacy rows |
| Green metrics yet wrong user data | Invariant violations without 5xx | Key/version checks, business logic, transaction reconciliation |

An error message is a **symptom at the detection point**, not always the **root cause**. For example, `column does not exist` on a read replica may reflect **apply lag**, not an unrun migration on the primary.

### 5.2. First Six Questions

1. **What can users no longer do?** Read, write, complete orders, pay, export reports, or compute right values?
2. **Which schema/data migration steps ran recently?** Running, committed, failed, or queued?
3. **Do App v1 and v2 coexist?** Including rare cron jobs/consumers and other regions?
4. **Is data at risk of ongoing bad writes/deletes?** If yes, identify authorized containment.
5. **What point is guaranteed safe to roll back to?** Schema compatibility, committed data, snapshots, and approvals.
6. **What evidence confirms recovery?** User journeys, data correctness, replication, and deadlines.

Never wait for full root-cause analysis before assigning owners, setting provisional severity, or halting an active destructive write flow within your authority.

## 6. Classifying Severity and Priority When Schema Migrations Fail

### 6.1. Severity Based on Impact, Not Migration Tool Error Codes

Factors to weigh:

- How many **users, tenants, regions, and journeys** fail, measured on eligible cohorts.
- Are critical journeys **unavailable**?
- Is there **data loss, wrong money, wrong permissions, wrong tenant**, or irreversible damage?
- Are some app versions still writing under the old schema, causing divergence?
- Is the incident **actively spreading** via rollouts, backfills, CDC, or schedulers?
- Are payment, accounting close, reporting/partner, or safety deadlines approaching?
- What is our confidence in scope and observability coverage?

A broken migration on a minor logging table differs completely from one altering keys on a payment system. Follow **official policy**, not a blanket "DDL error = SEV1" rule. Engage security/privacy immediately if sensitive data exposure is indicated.

### 6.2. Action Priority Can Be High Even If Current Impact Looks Small

A change causing minimal disruption now that is **about to execute a contract step dropping columns** may need high-priority action to halt the next step. Conversely, once a DDL lock clears yet wrong monetary records remain, priority shifts to **data reconciliation**. Never downgrade merely because query latency normalized if correctness is unmet.

### 6.3. Tracking Separate Status Dimensions

| Attribute | Example | Meaning |
|---|---|---|
| `severity_current` | Per policy, provisional | Assessed current impact level |
| `severity_peak` | Highest confirmed level | Historical record preserved even as impact drops |
| `incident_state` | `investigating / mitigating / monitoring / resolved` | Handling stage |
| `migration_state` | `planned / executing / partial / applied / blocked` | DB change progress |
| `data_state` | `confirmed_good / suspect / corrupted / unknown` | Scoped data correctness |
| `compatibility_state` | `v1+S2=FAIL; v2+S2=PASS` | Per-cohort compatibility |
| `confidence` | Low/medium/high | Evidence quality |

A single `migration_status=SUCCESS` field cannot replace this status table.

## 7. DDL Locks and "Hung Migrations": Evaluate Before Killing

### 7.1. Why Even Small DDLs Cause Outages

Some `ALTER TABLE` commands require strong locks in PostgreSQL. If active reads/writes hold conflicting locks, the DDL **waits**. Subsequent transactions can then queue behind that pending DDL lock request, causing **lock queue amplification** and API timeouts even before any schema change finishes.

Other hazards:

- Large table scans or rewrites spike I/O, CPU, and WAL volume.
- Constraint validation generates load, backlogs, and contention.
- Index builds compete for resources; failed builds can leave artifacts.
- Primary DDL replicates to standbys, slowing replay; long standby reads trigger recovery conflicts.
- Long DDL transactions hold locks excessively when bundling multiple steps.
- Migration runners may time out or lose leases while the DB transaction continues executing or rolling back.

**Never equate "simple DDL" with "lock-free"**—semantics depend on the statement, data, and DB version.

### 7.2. PostgreSQL: Observing Lock-Waiting Sessions

SQL examples are **read-only observations** under approved monitoring permissions. Do not run full-table scans, DML, session terminations, or config edits during drills. `application_name`, sessions, and queries may hold sensitive info—store under controlled access.

```sql
SELECT
    a.pid,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    now() - a.xact_start AS transaction_age,
    now() - a.query_start AS query_age,
    pg_blocking_pids(a.pid) AS blocking_pids
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND a.pid <> pg_backend_pid()
  AND (
      a.wait_event_type = 'Lock'
      OR cardinality(pg_blocking_pids(a.pid)) > 0
  )
ORDER BY transaction_age DESC NULLS LAST
LIMIT 50;
```

**Explanation:** `pg_blocking_pids` identifies PIDs blocking a session at snapshot time. `query_age` is meaningful only alongside session state; an `idle in transaction` session can hold locks even though its last SQL finished. Distinguish **blockers**, **waiters**, transaction owners, and rollback impacts.

### 7.3. PostgreSQL: Observing Ungranted Locks

```sql
SELECT
    l.pid,
    l.locktype,
    l.mode,
    l.granted,
    l.relation::regclass AS relation_name,
    a.application_name,
    a.state,
    a.wait_event_type
FROM pg_locks AS l
LEFT JOIN pg_stat_activity AS a ON a.pid = l.pid
WHERE NOT l.granted
ORDER BY l.pid
LIMIT 50;
```

`pg_locks` can show waits on non-relation objects, leaving `relation_name` NULL. It neither builds a complete dependency graph nor proves which session is "at fault." Never kill every PID with `granted=false` to shrink lock counts: waiting sessions are rarely the root blocker.

### 7.4. Caution Before Canceling DDL or Transactions

Before canceling/terminating (via authorized tools), ask:

- Is the DDL **still waiting for a lock**, actively running, or partially committed across steps?
- Does the DB support **transactional DDL** for this statement? Which commands cannot run inside a transaction block?
- How long will rollback take, and could it leave invalid indexes or half-done artifacts?
- Must business transactions finish first; are external side effects involved?
- If DDL is canceled, does App v2 require the new schema to function?
- Is there a safer option to **halt rollouts/traffic** instead?
- Who holds intervention authority and the post-action verification plan?

In PostgreSQL, `CREATE INDEX CONCURRENTLY` has special semantics: it **cannot run inside a transaction block** and failure can leave an **invalid index** requiring cleanup per runbook. Never assume runner `FAILED` means all artifacts vanished automatically.

## 8. Checking Schemas, Constraints, and Indexes with Read Queries

### 8.1. Actual Schema vs. Application Expectations

Assuming read catalog access and safely parameterized `:schema_name` / `:table_name`:

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = :schema_name
  AND table_name   = :table_name
ORDER BY ordinal_position;
```

This snapshots the catalog **on the current node/connection**. With replicas, read routing, or per-tenant schemas, verify the right node and `search_path`. Never use primary catalog output to prove replica consumers see the same schema.

### 8.2. Verifying Constraints and Validation State

```sql
SELECT
    conname AS constraint_name,
    contype AS constraint_type,
    convalidated AS is_validated
FROM pg_constraint
WHERE conrelid = to_regclass(:qualified_table)
ORDER BY conname;
```

`:qualified_table` is a system-owner-supplied table identifier. `convalidated=false` appears when constraints are added with `NOT VALID`. Never assume "not validated" means **new writes are unchecked**: for `CHECK` or `FK` constraints added `NOT VALID`, existing rows remain unvalidated while new writes are still enforced. Know constraint types and DB version behavior.

### 8.3. Verifying Index State Post-Migration

```sql
SELECT
    indexrelid::regclass AS index_name,
    indisvalid AS is_valid,
    indisready AS is_ready
FROM pg_index
WHERE indrelid = to_regclass(:qualified_table)
ORDER BY index_name;
```

An index with `indisvalid=false` may be an incomplete/failed build artifact; never assume the optimizer uses it or that dropping it immediately is safe. Have a DBA check exact state, dependencies, write overhead, and an approved rebuild/cleanup plan.

### 8.4. Observing Replication Pressure When Migrations Generate WAL

On the appropriate primary:

```sql
SELECT
    application_name,
    state,
    sync_state,
    sent_lsn,
    flush_lsn,
    replay_lsn,
    replay_lag
FROM pg_stat_replication
ORDER BY application_name;
```

Lag can climb when migrations/batches produce heavy WAL or standbys hit replay bottlenecks. `replay_lag` may be NULL; never treat NULL as 0. Compare LSNs only on valid timelines/lineages, and replication catch-up **does not prove business data is right**.

### 8.5. Limitations of Catalog Evidence

Catalogs reflect **current structure**, not full history: which DDL committed before/after a retry, which values were lossily converted, or which apps hold old prepared statements. Combine with:

- Migration runner/audit logs and transaction timelines;
- App/deployment histories;
- DB logs, lock, and wait metrics;
- Schema registry/connector states;
- Before/after data and backup/restore candidates;
- Business test outcomes and committed IDs.

Never paste queries containing sensitive details into public channels just to ask what went wrong.

## 9. Containment Actions: Where to Stop Without Creating More Data Errors

### 9.1. Containment Option Table

| Situation | Candidate Measures | Conditions / Risks |
|---|---|---|
| New app failing against unexpanded schema | Halt new rollout; route to known-compatible app where supported | Is the old version still compatible with newly written data? |
| Old app failing on renamed/dropped column | Drain traffic off old app; restore compatibility layer or roll-forward schema per approval | Is the old app actively writing and causing corruption? |
| Migration DDL waiting/holding locks | Defer subsequent steps; DBA manages transaction/DDL per authority | Canceling/rolling back can consume resources and leave partial states |
| Backfill writing bad data | Stop faulty writer/job and retries; preserve audits | Disabling scheduler leaves running tasks active; check in-flight work |
| New constraint breaking old INSERTs | Temporarily block incompatible writers or supply valid defaults per design | Never weaken data-integrity constraints blindly |
| CDC failing on new event/schema | Isolate bad events, retain queue/DLQ, fix mapping | Never skip offsets or purge DLQ just to shrink lag |
| Migration generating excessive WAL/load | Throttle batch/concurrency under authority; pause competing reports | Weigh deadlines, backlog/retention, and primary/replica capacity |
| Data already lost/corrupted | Protect good copies, snapshots, and logs; plan separate repair/restore | Never overwrite entire DB if valid post-snapshot writes exist |

Containment may run **before complete root-cause analysis** if needed to stop harm under delegated authority. However, **authority to pause a job never grants authority to perform bulk data edits or restores**.

### 9.2. Verifying Execution Truly Stopped

- Disabling the **scheduler** is insufficient; active runs or cloned workers may keep running.
- Rolling back a **deployment** is insufficient; old prepared statements/sessions or other consumers may still use old/new schemas.
- Disabling a **feature flag** is insufficient; propagation lag, in-flight requests, or cached configs may keep writing.
- **Control-plane ACK** differs from **zero new bad commits**.
- Dropping DB connections does not prove **data is right** or that migration steps did not commit.

Log **command sent, ACK, final transaction, last bad commit, containment verified**, and observation scope so the impact window is never truncated.

### 9.3. Protecting Unaffected Data

Never restore the entire database to pre-migration when one group of records converted badly while other tenants wrote valid transactions. Instead:

1. Identify writer/version, window, tenants, and at-risk entity sets.
2. Preserve snapshots, WAL/CDC, audits, and current schema.
3. Classify **confirmed corrupted / potentially affected / verified unaffected / unknown**.
4. Protect untouched records using an **ID, column, and version allowlist** in the repair plan.
5. Dry-run repair on an isolated copy; inspect diffs outside the allowlist.
6. Enforce optimistic concurrency/preconditions to avoid overwriting valid newer updates.
7. Reconcile downstreams, caches, indexes, and partner-sent transactions.

Never treat the complement of confirmed bad records as **verified unaffected** unless audit coverage is complete.

## 10. Compatible Rollout Strategy: Expand → Migrate → Contract

### 10.1. Simple Example: Migrating `orders.status_text` to `orders.status_code`

Suppose App v1 stores state in `status_text`, and the team wants `status_code` in v2. Directly renaming/dropping breaks v1 while both coexist.

Phased plan:

| Phase | Schema / Data | App / Consumers | Verification Gate |
|---|---|---|---|
| **E1 — Expand** | Add nullable/defaulted `status_code`; keep `status_text` | v1 runs normally; v2 not yet forced onto new field | App v1 reads/writes fine; DDL lock acceptable |
| **E2 — Compatible write** | Sync both representations or convert reliably inside transactions/events | v1 and v2 both conditionally supported | No value drift on new writes; no duplicates/races |
| **M1 — Backfill** | Convert historical records via versioned mapping | Checkpointed job, idempotent retries, resource throttles | Full coverage, invariants, and ID counts pass |
| **M2 — Read switch** | `status_code` populated for eligible set | v2 reads new code with designed fallback/observability | Matches source; no lost journeys or enum mismatches |
| **C1 — Drain old consumers** | Keep both fields temporarily | Upgrade/retire v1, batches, BI, legacy CDC/exports | Zero readers/writers left on `status_text` |
| **C2 — Contract** | Only when safe, drop legacy field and tighten constraints | v2 and all consumers compatible | Rollback horizon passed, recovery plan ready, validation passes |

**Dual-writes are not automatically safe.** Separate non-transactional writes can drift; triggers can loop; old writers ignore new fields. Depending on data, use **a single source of truth with derived projections**, atomic same-DB transactions, outboxes with idempotent consumers, or well-designed compatibility views—verifying ordering, retries, and partial failures.

### 10.2. Phase-by-Phase Verification Diagram

```mermaid
flowchart TD
    A["Baseline v1/S1 healthy"] --> B["Expand schema, preserve legacy interface"]
    B --> C{"Does v1 still read/write properly?"}
    C -->|"No"| X["Halt rollout, contain, inspect compatibility"]
    C -->|"Yes"| D["Switch writers with verified atomicity/idempotency"]
    D --> E["Throttled backfill, checkpoints, and reconciliation"]
    E --> F{"Coverage, correctness, freshness met?"}
    F -->|"No"| Y["Pause backfill, preserve data, fix mapping"]
    F -->|"Yes"| G["Switch readers, watch all consumers"]
    G --> H{"Any reader/writer still on legacy schema?"}
    H -->|"Yes"| I["Keep compatibility, update dependencies"]
    I --> H
    H -->|"No"| J["Approve contract after rollback horizon"]
    J --> K["Contract step by step, verify data & user journeys"]
```

The contract phase needs its own runbook. **Never bundle expand, multi-million-row backfill, and dropping the old column into one ungated migration**, especially if zero/low downtime is required.

### 10.3. Safe Backfills Must Account for Concurrent Updates

A record backfilled at 10:00 can be validly edited by a user at 10:01. A job retry at 10:02 reading stale snapshot values can **overwrite the newer version**. Require:

- Version/commit-marker preconditions, idempotency keys, and conflict handling.
- Bounded batching with durable checkpoints.
- Progress tracked by **key coverage**, not just successful statements.
- Review of mappings and values lacking 1-to-1 reversibility.
- Monitoring WAL, locks, CPU/I/O, replica lag, and OLTP impact.
- Reconciling new values against business invariants—not just `IS NOT NULL`.
- Preserving before/after values and obtaining approval for financial/sensitive data.

"Backfill complete" must have an explicit meaning: **scanned**, **written**, **verified**, or **visible across all consumers**? These milestones differ.

## 11. Deciding Between Rollback, Roll-Forward, or Holding Steady to Contain

### 11.1. Decision Matrix

| State | Consider | Avoid Assuming |
|---|---|---|
| Migration uncommitted, waiting on locks | DBA evaluates cancel vs. wait, halt new releases, cut lock pressure | "Failed" means DB definitely unchanged |
| Compatible expand committed, App v2 buggy | Roll back app/flag to v1 **if v1+S2 is verified** | App rollback undoes DDL |
| Drop/rename broke v1, DDL committed | Compatibility roll-forward or migrate remaining consumers per plan | Restarting v1 will work |
| Backfill partially completed | Pause job, preserve checkpoints, fix mapping / conditional retry | Blind full rerun is safe without idempotency |
| Type change lost precision/information | Recover from good source/audits, approved selective repair | Downcast restores original values |
| New constraint broke old writers | Fix writer or apply controlled constraint plan | Dropping constraints is always data-safe |
| Concurrent index build failed | DBA inspects artifacts, query plans, and index state | Runner failed means no invalid index exists |
| CDC/consumers broke on schema version | Compatibility adapter, fix decoder, controlled reprocess | Empty queue proves downstream is right |
| Failover occurred mid-migration | Preserve timelines, inspect DDL/commits/replay/roles | Replicas automatically received every change |

**Data rollback** carries far higher cost than code rollback. Restoring a pre-incident snapshot risks erasing valid transactions committed afterward; PITR should usually be **tested in isolation** to build a candidate/reconciliation copy before deciding to merge or restore.

### 11.2. Down Migrations Are Not Reliable "Undos"

Hazardous cases:

- `DROP COLUMN` may have discarded legacy data.
- Type conversions with rounding/truncation lose precision.
- Merging two entities or tables lacks a unique inverse mapping.
- Migrations updated monetary/order values already sent to partners.
- Enum and business-logic changes give new values no legacy equivalent.
- Rolling back schema while App v2 still writes triggers a second incident.

Returning to an old state requires proving **schema reversibility**, **data reversibility**, and **writer/consumer compatibility**. One rollback button cannot substitute for those three checks.

### 11.3. Approval Authority and Action Preconditions

The IC coordinates:

- **Technical Lead / on-call** proposes options and technical risks.
- **DBA / Data Owner** verifies DDL state, data, backups, and RPO.
- **Business Owner** confirms acceptable disruption or data-repair terms.
- **Security/Privacy** joins if wrong permissions, cross-tenant writes, or sensitive data apply.
- **Policy Approver** signs off on privileged actions, especially destructive DDL or cluster-wide restores.

Pre-authorized emergency controls may be used to **contain active harm**, subject to audit and post-review. Never treat shell access as a substitute for approval authority.

## 12. Preserving Data and Evidence Before Fixing

### 12.1. What to Retain

- **Migration manifest:** ID, checksum, steps, runner state, script version.
- **Catalog snapshot:** schema, constraint/index states, defaults, views/functions, DB roles.
- **Transactions/WAL/CDC:** commit markers, event IDs, offsets, replication LSNs/timelines if relevant.
- **App/deploy:** versions, feature flags, per-pool/worker states, request/trace IDs, errors.
- **Before/after data:** entity keys, tenants, windows, candidate good copies, invariant checks.
- **Backups/PITR:** recovery points and restore-test results; **having a backup does not guarantee restorability**.
- **Side effects:** payments, emails, exports, partners, and ACKed-but-timed-out client transactions.
- **Decision log:** who authorized pauses, rollbacks, or data fixes, why, and scope.
- **Data sets:** confirmed bad, potential, unknown, and verified unaffected with measurement conditions.
- **Telemetry coverage:** live sources, sampling, log freshness, and unobserved areas.

Never paste sensitive dumps into unauthorized incident chats. Evidence requires access controls, timestamps, checksums/IDs, and retention per organizational policy.

### 12.2. Separating Investigative Snapshots from Approved Recovery Sources

A snapshot taken **after a faulty migration** may hold corrupted data; it remains useful for rolling back a repair script or tracing timelines. Pre-migration snapshots **miss subsequent valid transactions**. Therefore:

1. Never treat the newest snapshot as automatically right.
2. Never treat the oldest snapshot as safe to overwrite production.
3. Test restores in an isolated environment verifying consistency points.
4. Build a **selective merge / correction / backfill** plan anchored on the system of record and business invariants.
5. Enforce entity version checks so valid updates are not overwritten.
6. Verify downstreams and partners post-fix.

A successful data repair must prove **bad records are fixed** *and* **clean records were not accidentally modified**.

## 13. Incident Command: Coordinating Workstreams

### 13.1. Role Assignment

| Role | Responsibilities |
|---|---|
| **Incident Commander (IC)** | Assess impact and severity, coordinate priorities, decision-making, update cadence, recovery criteria |
| **Release/Application Lead** | Build version matrix, locate active writers/readers, execute safe code/flag rollbacks, verify clients |
| **DBA/Schema Lead** | Inspect locks, DDL commit state, catalogs/indexes/constraints, WAL/replay, propose schema actions |
| **Data/Backfill Lead** | Measure converted scope, mappings, checkpoints, correctness, and repair plans |
| **Impact/Observability Lead** | Measure user journeys, tenants/regions, distinguish confirmed/potential/unknown and telemetry coverage |
| **Business Owner** | Confirm invariants, deadlines, obligations, and authority to adjust business outcomes |
| **Security/Privacy Lead** | Lead permission/tenant/sensitive-data tracks per policy |
| **Communications Lead / Scribe** | Log timeline, decisions, target audiences, and next updates |

Small teams can combine roles; complex incidents should separate **containment**, **schema compatibility**, **data reconciliation**, **downstream**, and **communications**. Avoid multiple DBAs/engineers running competing migrations without Technical Lead coordination.

### 13.2. Coordination Workflow

```mermaid
flowchart TD
    A["Errors reported post-deploy/migration"] --> B["IC verifies impact, versions, and schema state"]
    B --> C{"Bad writes/deletes or rapid spread?"}
    C -->|"Yes"| D["Contain within authority; preserve WAL/audits/snapshots"]
    C -->|"Unclear"| E["Investigate DDL/locks/app/consumers in parallel"]
    D --> E
    E --> F["Build matrix of app versions + schema + data state"]
    F --> G{"Is rollback compatible and data-preserving?"}
    G -->|"Yes, approved"| H["Roll back appropriate layer with verification gates"]
    G -->|"No / unknown"| I["Controlled roll-forward / compatibility layer"]
    H --> J["Reconcile data, CDC, transactions, and user journeys"]
    I --> J
    J --> K{"Correctness + availability + stability met?"}
    K -->|"No"| E
    K -->|"Yes"| L["Monitoring/handoff, comms, and postmortem"]
```

If DDL locks block thousands of requests, containment may precede full root-cause analysis, though **canceling transactions or DDLs** still requires weighing risks and authority.

### 13.3. Illustrative Timeline

| Time (ICT) | Detection / Decision | What Must Be Proven |
|---|---|---|
| **09:00** | Started expand schema for orders | Old schema still serves App v1 |
| **09:04** | DDL waits on lock; checkout API starts timing out | Is there a blocker chain or another query? |
| **09:07** | IC opens incident, halts App v2 rollout | Are any pods/workers already running v2? |
| **09:12** | DBA evaluates DDL handling per authority | Did DDL commit or is it rolling back? |
| **09:18** | Schema reaches target state; App v1 still fails INSERTs | Did a constraint/default break v1 compatibility? |
| **09:24** | Chose compatibility fix over blind schema rollback | Can v2-written data be preserved? |
| **09:40** | Both app versions pass end-to-end checkout | Were timed-out transactions committed or duplicated? |
| **10:15** | Stable; transitioned to monitoring with handoff | Do backfill, CDC, replicas, and residual items have owners? |

Timestamps are illustrative, not SLAs. Real incidents with business cutoffs or distinct policies follow approved cadences.

## 14. Eight Diagnostic Response Scenarios

### Scenario A — Column Renamed While Old App Still Live

**Observation:** Migration renamed `customers.email` to `customers.email_address`; 30% of App v1 pods still reference `email` and APIs error.

**Classification:** **App version and schema incompatibility** causing availability impact; no evidence of data loss.

**Response:** Halt rollout/route away from incompatible versions; DBA/data owner verify committed DDL, compatibility adapter/roll-forward, and data. Never restore the DB merely because a column was renamed.

**Recovery:** Verify email reads/writes across all active versions, workers/BI/CDC, confirming data completeness and correctness with zero overlooked consumers.

### Scenario B — Added `NOT NULL` While Legacy Writer Omits Field

**Observation:** New `region_code` column disallows NULLs; a legacy batch omits it and INSERTs fail. App v2 works fine.

**Classification:** **Write compatibility failure** localized to the batch, not necessarily a broken schema.

**Response:** Pause the failing batch, verify contract and valid values to supply, inspect constraint/default states, and avoid dropping constraints blindly if they guard integrity.

**Recovery:** Batch inserts valid records, failed records process idempotently without missing/duplicate rows, and no other writers remain blocked.

### Scenario C — DDL Lock Wait Triggers Long Timeout Queue

**Observation:** A theoretically brief `ALTER TABLE` queues behind a long reporting transaction, piling up subsequent requests.

**Classification:** **Availability/performance incident from lock contention**, not automatic corruption.

**Response:** DBA identifies blockers/waiters, transaction owners, and cancel/wait trade-offs; IC decides per policy, avoiding blind session kills.

**Recovery:** Lock queue clears, API/DB latency and user journeys recover, schema step state is clear, and no pending monetary transactions remain unreconciled.

### Scenario D — Backfill Converts Currency Units Wrongly

**Observation:** Migration converts `amount_cents` to `amount_units` with bad division or rounding; rows match column types yet amounts are wrong.

**Classification:** **Data corruption**, not merely a migration exception; carries financial obligations.

**Response:** Halt bad-write jobs and publishing paths per authority, preserve good copies/audits, and map committed IDs, right formulas, and consuming systems.

**Recovery:** Approved selective repair with version preconditions, financial/partner reconciliation, and verification that clean records stayed untouched. Never run automatic down migrations if precision was lost.

### Scenario E — Concurrent Index Build Fails Leaving Artifact

**Observation:** Migration runner reports failure during `CREATE INDEX CONCURRENTLY`; queries stay slow and catalog shows `indisvalid=false`.

**Classification:** **Incomplete index migration** impacting performance and artifact hygiene—not table loss.

**Response:** DBA checks index state, locks/resources, and cleanup/rebuild procedures. Never manually mark migration complete or drop blindly without checking dependencies.

**Recovery:** Final index is valid, query/insert workloads remain healthy, and rebuild runs under tested, approved conditions.

### Scenario F — New Enum Value Stalls Legacy Consumer

**Observation:** App v2 writes `order_state=REVIEW_REQUIRED`; consumer v1 lacks that branch and DLQ grows.

**Classification:** **Downstream semantic incompatibility** even while DB and API return 200.

**Response:** Quarantine affected events, preserve DLQ/offsets, update decoders/logic or compatibility mappings per policy—never skip unprocessed events.

**Recovery:** Event IDs apply accurately without duplicates, ordering and invariants hold, and dashboards/partners show fresh, accurate states.

### Scenario G — App Rolled Back After Schema and Data Already Changed

**Observation:** App v2 deployed and wrote records using new fields; team immediately rolled back to v1, which misreads or omits new fields.

**Classification:** **Unsafe rollback due to data/compatibility state**, risking new data corruption.

**Response:** Stop further harmful rollbacks, evaluate the v1+S2 matrix, and select compatibility roll-forward or a version capable of reading both formats.

**Recovery:** Records created by v2 are handled properly by v1/v2 per plan, zero ACKed writes lost, and contract step gated behind approvals.

### Scenario H — Migration Complete on Primary, Read Replicas/CDC Lagging

**Observation:** Primary has the new column, yet standbys or logical consumers have not applied it; regional read APIs error or show stale views.

**Classification:** Likely **replication/apply lag or consumer incompatibility**, not an unrun DDL to re-execute blindly.

**Response:** Check read routing, timelines/LSNs, receiver/CDC states, schema registries, and routing correctness; pick mitigations that avoid overloading the primary.

**Recovery:** All regions read/write accurately, replicas/consumers catch up to target, and keys/versions match the data contract—beyond WAL lag dropping.

## 15. Communicating During Migration Incidents

### 15.1. Updates Must Separate Verified Facts from Hypotheses

| Unsubstantiated Statement | Better Phrasing |
|---|---|
| "DB broke due to migration" when API reports missing column | "Some app versions are incompatible with the current schema; inspecting data impact" |
| "Rollback complete so data is safe" | "Application version reverted; verifying committed records and read/write compatibility" |
| "No data lost because backups exist" | "Recovery candidate available; testing restore and reconciling incident-window transactions" |
| "Migration succeeded so it's an app bug" | "Runner reported schema applied; inspecting constraints, client versions, and business data" |
| "CDC caught up so zero missing records" | "Consumer progress metrics caught up; reconciling keys/versions and rejected events" |
| "Dropping the constraint fixes it" | "Altering the constraint may restore availability, pending correctness review and approval" |

### 15.2. Internal Update Template

> **09:26 ICT — INC-SCHEMA-EXAMPLE — Mitigating**
>
> **Confirmed:** East checkout failure rate rose since 09:04. Some App v1 pods generate INSERTs incompatible with the new constraint on `orders`. Migration DDL completed schema updates, though batch and CDC states remain under check.
>
> **Unknowns:** How many client-timed-out transactions actually committed; whether low-traffic workers still use the old schema; whether any bad data was written.
>
> **Mitigation:** Halted further rollout, isolated incompatible write paths, and deploying approved compatibility fix. No database restore initiated.
>
> **Workstreams:** App owner auditing all versions/flags; DBA checking constraints and locks; data owner reconciling transaction IDs; impact lead measuring user journeys; IC updating severity and cadence.
>
> **Next update:** Following end-to-end write checks and data reconciliation for 09:04–09:26.

For customers, prioritize **affected features, handling status, whether to avoid retries if confirmed by business owners, and next update time**. Never disclose raw SQL, PII, or unconfirmed "lost funds/data" hypotheses.

### 15.3. Keeping a Single Source of Truth

When multiple teams engage, a **communications lead** synthesizes status from IC, app, DBA, data, and downstream owners. Avoid fragmented team updates claiming "done" on narrow metrics:

- App team says code rollback finished.
- DBA says DDL committed.
- Data team says backfill is partial.
- CDC team says consumers cannot decode new events.

Overall updates declare **recovery** only after meaningful business gates pass or residual items are transparently handed off per policy.

## 16. Runbook Record: Mapping Authority, Compatibility, Data, and Decisions

### 16.1. Sample YAML Used in Drills

This is a **learning record**, not an active schema or operational command:

```yaml
incident_id: INC-SCHEMA-COMPAT-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: mitigating

classification:
  severity_current: "Per policy"
  severity_peak: "Retained per policy"
  confidence: medium
  affected_journey: checkout

change:
  migration_id: add-orders-region-code
  migration_runner_state: applied
  db_catalog_verified: true
  schema_version: S2
  data_backfill_state: incomplete
  last_known_good_app: v1

compatibility:
  app_v1_schema_s2:
    read: pass_in_sample
    write: fail_for_missing_region_code
  app_v2_schema_s2:
    read: pass_in_sample
    write: pass_in_sample
  legacy_batch_schema_s2: unknown
  cdc_subscribers: under_review

impact:
  affected_tenants: "Classifying"
  acknowledged_transactions_reconciled: false
  potential_data_corruption: unknown
  replica_apply_state: under_review

containment:
  risky_rollout_paused: true
  incompatible_writer_fenced: pending
  schema_change_history_preserved: true
  evidence_and_backup_protected: true

decision:
  owner: incident-commander
  technical_lead: app-oncall
  data_owner: data-oncall
  database_owner: database-oncall
  selected_path: "Compatibility roll-forward"
  reason: "App rollback to v1 not yet proven write-safe"
  database_restore_authorized: false
  next_review: "After inspecting v1/v2 and batches"

recovery_gates:
  no_new_incompatible_writes: pending
  affected_journeys_pass: pending
  data_invariants_pass: pending
  backfill_scope_reconciled: pending
  cdc_replica_consistency_pass: pending
  residual_work_has_owner: pending
```

Real records require timezone-aware absolute timestamps, evidence IDs, access controls, and approval codes. `unknown` and `pending` **never equal** `false` or `PASS`. Never put secrets or customer data in widely shared status files.

### 16.2. Decision-Control Pseudocode

```text
impact = assess_user_journeys_and_data_harm()
changes = collect_migration_steps_and_actual_catalog()
versions = inventory_all_app_workers_consumers_and_routes()

if credible_ongoing_bad_writes_or_destructive_migration:
    request_authorized_containment()
    preserve_audit_wal_snapshots_and_inflight_ids()

matrix = evaluate_read_write_semantic_compatibility(
    versions, changes, real_data_state
)

if database_ddl_is_blocked_or_in_progress:
    ask_database_owner_for_safe_lock_and_commit_review()

if old_app_is_safe_with_current_schema_and_data:
    consider_scoped_app_rollback_with_approval()
else:
    consider_compatibility_roll_forward_with_approval()

if data_conversion_has_run:
    classify_confirmed_potential_unknown_and_verified_unaffected()
    dry_run_scoped_repair_on_isolated_candidate()
    do_not_restore_or_mass_update_without_separate_approval()

verify_current_and_legacy_user_journeys()
reconcile_acknowledged_transactions_and_downstream_cdc()
verify_no_new_bad_writes_and_stability()

record_current_severity_peak_severity_owner_and_next_update()
```

This is pseudocode and neither authorizes nor runs any DDL/DML. Choose rollback vs. roll-forward based on **current compatibility and data evidence**, not speed alone.

## 17. Recovery Verification Gates Before Lowering SEV or Closing Incident

### 17.1. Seven Required Gates

| Gate | Minimum Evidence | Insufficient to Conclude |
|---|---|---|
| **G1 — Schema state** | Catalog, constraints, indexes, and migration steps match chosen state | A single `migration success` line |
| **G2 — Compatibility** | Active apps, workers, and consumers read/write cleanly against current schema | One new pod `Ready` |
| **G3 — User journeys** | Affected users/tenants/regions complete journeys within SLO | One HTTP 200 |
| **G4 — Data correctness** | Invariants, keys/versions, transaction IDs, and post-backfill mappings reconciled | Row counts or `NOT NULL` alone |
| **G5 — Durability** | Window-ACKed writes verified; zero unapproved loss or duplication | Untested backups or WAL |
| **G6 — Downstream/freshness** | CDC, replicas, indexes, reports/partners receive right formats on time | Queue lag=0 or zero main-app errors |
| **G7 — Stability/handoff** | Faulty paths stopped, risk window cleared, residual tasks owned with re-escalation triggers | DDL/rollback ended a few minutes ago |

Incidents may transition to `monitoring` per policy once technical paths stabilize while managed follow-up continues. Never mark **resolved** while wrong financial records or missing ACKed writes lack an owner and decision.

### 17.2. Conditions to Re-Evaluate Severity

- **Escalate** if scope widens, bad writes/exposure emerge, migration breaks more readers/writers, or fixes cause hard-to-reverse harm.
- **Hold** once rollout stops if bad data, pending transactions, incompatible CDC, or unverified constraints remain.
- **Lower current impact** after verifying journeys, correctness, and stability; if policy preserves peak severity, update state/current impact without rewriting history.
- **Re-escalate** if the next batch fails, legacy workers return, lock queues reappear, replication lags, or invariant failures return.

Whenever severity shifts, the IC must review **staffing, update cadence, approval authorities, and escalation paths**.

## 18. Response Drills and Blameless Postmortems

### 18.1. Five Tabletop Exercises

**Exercise A — Column Rename Mid-Rolling Deploy.** App v1 still holds 30% traffic while schema dropped the old column; some new writes already committed. Build the v1/v2 × S2 matrix, choose rollback vs. compatibility roll-forward, and plan data checks.

**Exercise B — DDL Lock Chain.** `ALTER TABLE` blocks behind an `idle in transaction` session while checkout timeouts spike. Identify blockers, intervention authority, cancel risks, and clearance criteria.

**Exercise C — Backfill Corrupts Monetary Units.** Currency-conversion script ran 40%, leaving 2,000 suspect orders and 100,000 clean ones. Classify candidate/confirmed/unknown/verified unaffected and design selective repair without touching clean data.

**Exercise D — Premature `NOT NULL` Constraint.** `NOT NULL` breaks a nightly batch while online App v2 passes. Spot the low-frequency dependency, protect retries/idempotency, and restore write compatibility.

**Exercise E — CDC Schema Mismatch.** Primary and app look healthy while old consumers choke on a new enum and queues back up. Verify schema contracts, avoid skipping offsets, pick adapters/upgrades, and reconcile downstream.

Grade on **evidence accuracy, scoping, clean-data protection, action authority, handoff quality, and user recovery**, not memorizing SQL syntax.

### 18.2. Postmortem Questions

- Why wasn't the migration split into **expand/migrate/contract** with compatibility gates?
- Were **App v1 + S2** and **App v2 + S1/S2** tested for both reads and writes?
- Was the inventory of workers, crons, CDC, BI, and partners complete before contracting?
- Were lock/DDL timeouts enforced and migrations tested on representative data?
- Were **constraint/index states, long transactions, and WAL/replication lag** detected early?
- Did backfills include idempotency, version preconditions, dry-runs, and invariant checks?
- Did responders conflate **code rollback**, **schema down-migration**, and **data recovery** into one action?
- Were backup/PITR paths tested in an isolated environment?
- Did emergency pauses/kills follow delegated authority and audit logging?
- Why did users or downstream consumers detect corruption before business monitors?
- Did comms separate confirmed/potential/unknown and state next review times?
- What tooling is needed to catch **schema drift, version skew, and infrequent consumers**?

Outputs need **owners, due dates, and acceptance criteria**: compatibility tests, schema contract registries, migration linters, rollout gates, lock-timeout policies, backup/restore rehearsals, dry-run selective repairs, validation SLIs, on-call drills, and rehearsed emergency controls. Postmortems examine systemic conditions making decisions hard, **never blaming individuals** for undocumented design assumptions.

## 19. Checklist for Migration Failure and Schema Incompatibility Response

- [ ] Identified **user journeys, tenant/region scope, timestamps, and business risks**.
- [ ] Separated **DDL/schema migration, backfill/data migration, and app/consumer rollout**.
- [ ] Collected **migration step/ID, commit state, current catalog, app versions, and workers**.
- [ ] Built a **read/write/semantic compatibility matrix** across all living versions.
- [ ] Checked **DDL locks/blockers, transaction ages, and constraint/index states** via proper sources.
- [ ] Verified **schemas on the exact DB/node/replica** rather than checking primary alone.
- [ ] Distinguished **unavailability, bad writes, data loss, and stale data**.
- [ ] Classified severity by **consequences**, not migration tool error codes.
- [ ] Identified **harmful writers/jobs/CDC** and how to contain them within authority.
- [ ] Preserved **audits, WAL/CDC, snapshots, backups, transaction IDs, and decision timelines**.
- [ ] Evaluated **app rollback, down migration, roll-forward, and compatibility shims** against real data.
- [ ] Did not claim code rollback automatically reverses schemas or data.
- [ ] Avoided full DB restores or bulk DML without protecting post-snapshot valid writes.
- [ ] Backfills/repairs enforce **allowlists, idempotency, version guards, checkpoints, and dry-run diffs**.
- [ ] Checked **constraints/defaults/enums/types**, legacy writers, and low-frequency consumers.
- [ ] Verified **CDC/replicas, DLQs, schema registries, views, BI, and partners** where relevant.
- [ ] Reconciled **ACKed-but-timed-out client transactions** for loss or duplication on sensitive flows.
- [ ] Assigned **IC, DBA/data owner, application owner, impact lead, and comms owner**.
- [ ] Communications separate **confirmed / potential / unknown**, stating actions and next updates.
- [ ] Post-mitigation verified **user journeys, compatibility, correctness, durability, freshness, and stability**.
- [ ] Residual items have **owners, deadlines, and re-escalation triggers**—never closed merely on runner success.
- [ ] Recorded owned improvements from blameless postmortems and practical drills.

**Remember:** When a migration triggers an incident, the question is never simply **"how do we undo the script?"**—it is **"which versions are reading/writing which schema, what data actually changed, which recovery point preserves valid writes, and who holds decision authority?"** Separate schema, data, and code; contain ongoing harm; rely on compatibility matrices and transaction evidence; choose controlled rollback or roll-forward; and declare recovery only when **users succeed with accurate data and critical consumers are verified**.
