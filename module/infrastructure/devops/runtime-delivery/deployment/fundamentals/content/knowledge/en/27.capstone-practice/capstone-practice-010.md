# Planning Schema Changes Using Expand-Contract

## 1. Capstone Context and Objectives

In this lab, you act as a release engineer collaborating with the service owner, database owner, and operations team to change how `orders-api` stores delivery addresses. The goal is moving addresses out of the `orders` table into a dedicated `delivery_addresses` table while maintaining availability across multiple coexisting application versions.

The problem has three constraints:

1. Old versions must continue reading and writing data during the transition phase.
2. New versions transition gradually to the new structure without losing or corrupting data.
3. When errors occur, the team can revert to a compatible version within the rollback window without reversing destructive migrations.

You will create a change plan, design the schema, run additive migrations, update the application incrementally, backfill data, verify invariants, switch read paths, preserve rollback compatibility, and contract old structures only when conditions are met.

After this capstone, you will be able to analyze writers/consumers, design expand-contract workflows, maintain cross-version compatibility, build idempotent backfills, validate data invariants, configure rollout gates, choose between rollback and forward-fix, and prepare handover evidence.

## 2. Scenario and Initial State

`orders-api` currently stores delivery addresses in the `orders.delivery_address` text column. This column is used by the API, invoice-generation workers, export jobs, and reporting queries. The `orders` table is large and receives continuous writes.

Simplified current schema:

~~~sql
CREATE TABLE orders (
    id                  BIGINT PRIMARY KEY,
    customer_id         BIGINT NOT NULL,
    delivery_address    TEXT NOT NULL,
    status              VARCHAR(30) NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL,
    updated_at          TIMESTAMPTZ NOT NULL
);
~~~

The current version is 4.7.0. It reads and writes `delivery_address` directly. During rolling deployment, 4.7.0 and 4.8.0 may run concurrently; workers and scheduled jobs may outlive the rollout window.

The target schema adds a `delivery_addresses` table where each order has one current address record referenced from `orders`. The old column is kept during the compatibility window and dropped only after all legacy consumers migrate.

~~~sql
CREATE TABLE delivery_addresses (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id            BIGINT NOT NULL UNIQUE,
    address_text        TEXT NOT NULL,
    source_updated_at   TIMESTAMPTZ NOT NULL
);

ALTER TABLE orders
    ADD COLUMN delivery_address_id BIGINT NULL;
~~~

The lab assumes one current address per order. If the business requires address history or multiple addresses per order, redesign the data model and invariants before implementation.

SQL examples follow PostgreSQL syntax. Adapt syntax, locking behavior, and online DDL strategies to your actual database. Never run commands directly in production without review and testing.

## 3. Consumer and Writer Inventory

Do not search only where the main application reads the old column. Data may be touched by APIs, workers, cron jobs, reports, data pipelines, exports, support tools, or external consumers.

| Consumer/Writer | Current Usage | Risks to Check |
|---|---|---|
| orders-api 4.7 | Reads/writes `delivery_address` | Instances still active during rolling update |
| orders-api 4.8 | Compatibility code | Read/write behavior by version |
| Invoice worker | Reads address from `orders` | Workers can be long-lived |
| Export job | Reads legacy text column | Jobs run on schedules |
| Reporting queries | Selects or joins old column | May sit outside release pipelines |
| Data warehouse | Syncs old column | Pipeline has propagation lag |
| Support/admin tools | May query directly | Hard to spot without clear owners |

Inventory every writer: APIs, fulfillment workers, imports/bulk updates, admin tools, scheduled jobs, data-repair scripts, and integrations writing directly to the database.

For each consumer, record owner, frequency, version, maximum runtime, read/write pattern, and migration plan. A daily job may not appear during a 30-minute observation window. Never conclude "no consumers remain" solely because legacy-column metrics read zero over a short window.

If unmanageable writers persist, application-level dual-write may be insufficient. Drain writers, use database triggers/CDC, or schedule a controlled write freeze for final cutover. Unverified scope must be flagged `unknown` and elevates risk.

## 4. Defining Data Invariants

Data invariants are conditions that must hold before, during, and after migration. For this scenario:

1. Every order requiring an address has one valid address per business rules.
2. During compatibility, legacy values and new records match.
3. Each `delivery_addresses.order_id` links to only one order.
4. `orders.delivery_address_id`, when non-NULL, points to that exact order's address.
5. Backfill never overwrites newer data with an older snapshot.
6. Address updates commit atomically under the designed transaction.
7. No order loses its address when switching read sources.
8. Old consumers continue reading data cleanly during the rollback window.

### Defining "Match"

Do not assume two strings match byte-for-byte if the system normalizes whitespace, Unicode, or formatting. Agree on a canonicalization rule and share the exact logic across application and migration layers. If rules are complex, version them so both layers stay aligned.

### NULLs and Malformed Data

Before adding `NOT NULL` or constraints, inspect blank, whitespace-only, oversized, oddly encoded, anonymized values, and order states allowed to lack addresses. Never replace bad data with "Unknown" if it distorts business meaning. Log an exception set with an owner and resolution decision.

## 5. Compatibility Matrix and Versioning Principles

| Version | Reads | Writes | Purpose |
|---|---|---|---|
| 4.7.0 | Legacy column | Legacy column | Current version |
| 4.8.0 compatibility | Legacy column; code prepared for new schema | Legacy column | Deploy compatible code |
| 4.9.0 dual-write | New-first/fallback per policy | Both structures in one transaction | Migrate data, keep rollback |
| 4.10.0 new-read | New structure | New and legacy projection during rollback window | Switch read path |
| 4.11.0 contract-ready | New structure | New structure | No legacy dependencies left |
| 4.12.0 post-contract | New structure | New structure | Independent of old column |

Version numbers are illustrative. Releases may be combined or split, but compatibility states must never be skipped.

Principles:

- Expand schema before new code depends on it.
- Never drop columns while any version or consumer needs them.
- Never switch read paths before backfill and validation pass.
- Never stop dual-write before rollback targets stop depending on legacy data.
- Post-contract, only versions understanding the new schema qualify as rollback targets.

## 6. Phase 0 — Change Plan and Baseline

Create a change record detailing objectives, scope, owners, dependencies, risks, acceptance criteria, rollout plan, and rollback plan.

Baseline metrics to collect:

- Total orders and orders with valid addresses.
- Count of NULL, blank, or unnormalized addresses.
- Order creation and update throughput.
- Query rate/latency of address-using queries.
- Database CPU, memory, I/O, lock waits, and connection usage.
- Table/index sizes and growth rates.
- API/worker error rates.
- Consumer lag and export/report job durations.
- Backup freshness, restore readiness, and RPO/RTO.

This change is classified High risk here due to large table size, multiple consumers/writers, significant backfill load, business-critical fulfillment addresses, and compatibility-dependent rollbacks. Mitigations include additive migrations, batched backfill, transactional dual-write, invariant validation, canary rollout, and rollback rehearsals. Reduce residual risk only when evidence proves mitigations work.

## 7. Phase 1 — Expand Schema

Expand adds new structures that old versions can safely ignore. Example:

~~~sql
CREATE TABLE delivery_addresses (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id            BIGINT NOT NULL UNIQUE,
    address_text        TEXT NOT NULL,
    source_updated_at   TIMESTAMPTZ NOT NULL
);

ALTER TABLE orders
    ADD COLUMN delivery_address_id BIGINT NULL;
~~~

Then create indexes and foreign keys using the database's online DDL features. PostgreSQL example:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_delivery_address_id
    ON orders (delivery_address_id);

ALTER TABLE orders
    ADD CONSTRAINT fk_orders_delivery_address
    FOREIGN KEY (delivery_address_id)
    REFERENCES delivery_addresses(id)
    NOT VALID;

ALTER TABLE orders
    VALIDATE CONSTRAINT fk_orders_delivery_address;
~~~

`CONCURRENTLY` indexes carry specific transaction constraints. `NOT VALID`/`VALIDATE CONSTRAINT` is PostgreSQL syntax; other engines have different online constraint patterns. Review lock modes, lock durations, and replica behavior before executing.

### Post-Expand Acceptance

- New table/column exist with exact schema.
- New column is nullable so legacy apps are not forced to write it.
- Indexes and constraints created per plan.
- DDL did not hold locks past thresholds.
- Legacy queries still succeed.
- App 4.7.0 behavior is unchanged.
- Database latency, lock waits, and replication lag remain stable.

If expand causes prolonged locks or degrades request paths, halt and resolve before deploying new app versions.

## 8. Phase 2 — Deploy Compatibility Release and Drain Old Writers

Deploy 4.8.0, which runs alongside the new schema without requiring full new data yet. It reads legacy, preserves legacy writes, includes feature flags for subsequent phases, and emits metrics on fallbacks/missing references. During rolling updates, 4.7.0 and 4.8.0 coexist; writes still target the old column.

Before enabling dual-write, verify:

- Zero 4.7.0 instances receive traffic.
- Zero 4.7.0 workers process jobs.
- Scheduled jobs and long-lived consumers have migrated.
- No uninventoried integrations write directly to the old column.
- No long-running transactions/sessions hold legacy code paths.
- Deployment inventory and telemetry confirm actual versions.

If you cannot prove all writers are drained, stay in the compatibility phase or add database-level sync/CDC. Never enable new writes simply because the controller reports rollout completion.

## 9. Phase 3 — Controlled Dual-Write

Once old writers are drained, deploy version 4.9.0. It writes addresses to both the legacy column and new table within a single database transaction.

~~~sql
BEGIN;

UPDATE orders
SET delivery_address = :address_text,
    updated_at = :updated_at
WHERE id = :order_id;

INSERT INTO delivery_addresses (
    order_id,
    address_text,
    source_updated_at
)
VALUES (
    :order_id,
    :address_text,
    :updated_at
)
ON CONFLICT (order_id)
DO UPDATE SET
    address_text = EXCLUDED.address_text,
    source_updated_at = EXCLUDED.source_updated_at
WHERE delivery_addresses.source_updated_at
    <= EXCLUDED.source_updated_at;

UPDATE orders
SET delivery_address_id = (
    SELECT id
    FROM delivery_addresses
    WHERE order_id = :order_id
)
WHERE id = :order_id;

COMMIT;
~~~

This illustrates logic, not a production-ready script. Handle non-existent orders, transaction retries, timestamp ties, optimistic locking, and concurrent updates. Use row versions or monotonically increasing sequences if timestamps lack ordering precision.

If the app writes legacy successfully yet fails writing the new table, the two structures diverge. A transaction ensures both commit or roll back together within one database. Across separate databases, use outbox/CDC, idempotent retries, and reconciliation; two HTTP calls do not form an atomic transaction.

Monitor dual-write success/failure, transaction rollbacks, missing references, mismatches, conflicts/retries, write latency, lock waits, and requests still traversing legacy paths. Never log full addresses into metric labels or unnecessary logs, as they may be personal data.

## 10. Phase 4 — Batched Backfill

Backfill migrates historical data from the legacy column to the new table. For large tables, never run one giant transaction. Split into batches, checkpoint progress, and support resumption.

Rules:

- Key on a stable identifier such as `orders.id`.
- Size batches around lock, I/O, and replication lag limits.
- Commit each batch.
- Persist high-water mark/cursor.
- Use idempotent upserts.
- Never overwrite newer data with stale snapshots.
- Support throttling/pausing and retries.
- Track errors and exceptions per batch.
- Store migration run ID, tool version, and timestamp.

Example ID-range batch:

~~~sql
INSERT INTO delivery_addresses (
    order_id,
    address_text,
    source_updated_at
)
SELECT
    o.id,
    o.delivery_address,
    o.updated_at
FROM orders AS o
WHERE o.id > :last_id
  AND o.id <= :batch_end_id
  AND o.delivery_address IS NOT NULL
ON CONFLICT (order_id)
DO UPDATE SET
    address_text = EXCLUDED.address_text,
    source_updated_at = EXCLUDED.source_updated_at
WHERE delivery_addresses.source_updated_at
    < EXCLUDED.source_updated_at;
~~~

Update references post-upsert:

~~~sql
UPDATE orders AS o
SET delivery_address_id = da.id
FROM delivery_addresses AS da
WHERE da.order_id = o.id
  AND o.id > :last_id
  AND o.id <= :batch_end_id
  AND o.delivery_address_id IS NULL;
~~~

SQL must undergo review for query plans, batch boundaries, concurrency, and reference-update guards. When apps are already dual-writing, backfill must not overwrite valid references or bind the wrong address.

Keyset pagination by primary key is usually more controllable than large `OFFSET` scans. Determine how orders created during backfill are handled; if all writers dual-write, concurrently created rows automatically receive new representations.

## 11. Catch-Up and Race Conditions

Backfill might read a row at T1, the app updates it at T2, and backfill writes the stale T1 snapshot at T3. Without version checks in the upsert, fresh data gets overwritten.

Strategy:

1. Switch all writers to dual-write.
2. Verify no legacy-only writers remain.
3. Backfill in batches guarded against overwriting newer source versions.
4. Run a catch-up pass locating orders missing references or showing mismatches.
5. Monitor dual-write errors/retries.
6. Switch read paths only after validation passes.

If legacy writers persist, choose one of three approaches: drain writers prior to dual-write; use database triggers/CDC to mirror all legacy changes; or enforce a brief controlled write freeze for final cutover. Document failure modes, monitoring, and kill switches.

Never rely solely on timestamps for ordering if resolution is coarse or clocks drift. Row versions, sequences, or locking strategies may be more reliable.

## 12. Phase 5 — Validate Data and Invariants

Validation must cover coverage, references, orphans, content, and business behavior.

### Coverage

~~~sql
SELECT COUNT(*) AS orders_with_address
FROM orders
WHERE delivery_address IS NOT NULL
  AND length(trim(delivery_address)) > 0;

SELECT COUNT(*) AS orders_with_reference
FROM orders
WHERE delivery_address_id IS NOT NULL;

SELECT COUNT(*) AS address_rows
FROM delivery_addresses;
~~~

Counts must share identical scope and point-in-time. Discrepancies are acceptable only if invariants explicitly define business exceptions.

### References and Orphans

~~~sql
SELECT COUNT(*) AS missing_address_reference
FROM orders
WHERE delivery_address IS NOT NULL
  AND delivery_address_id IS NULL;

SELECT COUNT(*) AS orphan_address_rows
FROM delivery_addresses AS da
LEFT JOIN orders AS o ON o.id = da.order_id
WHERE o.id IS NULL;

SELECT COUNT(*) AS mismatched_reference
FROM orders AS o
JOIN delivery_addresses AS da
  ON da.id = o.delivery_address_id
WHERE da.order_id <> o.id;
~~~

Expected result is 0 if invariants require every addressed order to hold a valid reference. Execute queries on a controlled snapshot or bounded data window.

### Content

~~~sql
SELECT COUNT(*) AS address_mismatch
FROM orders AS o
JOIN delivery_addresses AS da
  ON da.id = o.delivery_address_id
WHERE normalize_address(o.delivery_address)
   <> normalize_address(da.address_text);
~~~

`normalize_address` is illustrative, not a built-in SQL function. Define and test the exact canonicalization rule beforehand. If data contains PII, restrict access to detailed rows and store only mismatch counts where sufficient.

### Business Checks

- Create a new order and verify the address in both structures.
- Update an address and verify backfill does not overwrite the new value.
- Read orders via API, workers, invoices, and exports.
- Test old orders, new orders, and edge cases.
- Test retries, transaction rollbacks, and mid-step failures.
- Verify formats and semantics are unchanged.

Matching row counts do not prove data correctness if `order_id`s are mismatched.

## 13. Phase 6 — Switch Read Source

Once backfill and validation pass, enable the new read path by cohort/canary. Feature flags may define states:

- `address_read_source=legacy`: read old column only.
- `address_read_source=prefer_new`: read new, fall back to legacy, and count fallbacks.
- `address_read_source=new_only`: read new only; use only after contract readiness criteria pass.

Define safe defaults, propagation, caching, and fallback behavior if the flag service is unreachable.

Rollout:

1. Enable `prefer_new` for internal/synthetic cohorts.
2. Verify responses and business behavior.
3. Open to 1–5% traffic if cohort splitting is available.
4. Monitor mismatches, fallbacks, error rate, and latency.
5. Expand traffic per checkpoints.
6. Maintain dual-write throughout the rollback window.
7. Switch to `new_only` only after confirming all consumers.

Required metrics: new-read successes, legacy fallback rate, missing references, data mismatches, read latency by source, error rate by version/cohort, business success, and consumer errors. If fallbacks or mismatches rise, halt expansion.

## 14. Phase 7 — Rollback Window

During the rollback window, the old column stays intact and the new version maintains the legacy projection if rollback targets depend on it. Preserve compatible artifacts, old/new schemas, dual-write, restorable configs/flags, database permissions, dashboards, runbooks, backup evidence, and compatibility tests.

If 4.9.0 hits errors on the new read path:

1. Halt traffic expansion and record checkpoint.
2. Toggle the feature flag back to legacy reads if supported.
3. Verify dual-write continues maintaining the old column.
4. If needed, redeploy 4.8.0 or 4.7.0 while the old schema still exists.
5. Verify API, workers, and business flows.
6. Inspect data written during the canary window.
7. Record rollback result, residual risk, and follow-ups.

Never drop the legacy column during the rollback window. Never roll back to a legacy-read-only version if the new version already stopped writing legacy data.

Application rollback normally requires no reverse additive DDL. Keeping the expanded schema reduces risk. If data changed incompatibly, pick forward-fix or compensation rather than reverse DDL.

## 15. Phase 8 — Contract Old Schema

Contraction removes old columns, code paths, and compatibility logic. This is a destructive step and typically breaks compatibility with older application versions.

Start only when:

- All instances, workers, cron jobs, and consumers use the new schema.
- No queries/writers touch legacy `delivery_address`.
- External service consumers have migrated and owners signed off.
- Backfill/catch-up finished and invariants pass.
- New-read has stabilized across its observation window.
- Rollback window for legacy-dependent versions has closed.
- Current rollback targets understand the new schema.
- Recovery plans and backup/restore evidence are ready.
- Approval for destructive change is recorded.

Contract in stages:

1. Stop legacy fallbacks while keeping the column.
2. Stop legacy writes once rollback targets are updated.
3. Monitor to confirm zero legacy reads/writes.
4. Release contract-ready version.
5. Drop the legacy column in a dedicated migration.
6. Remove unused indexes/triggers/compatibility objects.
7. Verify query plans, schema, and consumers post-contract.

Once the column is dropped, 4.7.0/4.8.0 are no longer valid rollback targets. Only versions verified against the new schema may be redeployed. Update release policies and deployment metadata so old artifacts cannot be picked accidentally.

## 16. SQL and Migration Safety Review

Database owners must review:

- Lock modes and lock hold durations.
- Online/concurrent indexing strategy.
- Transaction sizes and WAL/redo volume.
- Replication lag and replica apply capacity.
- Query plans for backfill/validation.
- Batch sizes, pause/resume, and retries.
- Constraint validation.
- Deadlocks and lock timeouts.
- Disk headroom for table/index growth.
- Backup/PITR and restore procedures.
- How to resume or recover if a job halts mid-run.

Idempotent migrations can rerun after interruption via unique constraints, upserts, checkpoints, and version-guarded updates. Idempotent does not mean side-effect-free; understand precisely which data gets modified.

Overall sequence: expand schema; deploy compatibility code; drain legacy writers; enable dual-write; backfill/catch-up; validate; switch reads; observe rollback window; stop legacy compatibility; contract schema. Never drop columns before consumers migrate.

## 17. Capacity and Operational Monitoring

Backfill and dual-write generate load. Budget for batch rows/second, transaction duration, database CPU/I/O, lock waits, deadlocks, WAL/replication lag, table/index growth, application write latency, error rate, connection pool waits, and consumer lag.

Pause/throttle backfill when database CPU exceeds thresholds, query latency impacts request paths, replication lag breaches limits, locks/deadlocks climb, disk headroom shrinks, or error budgets burn rapidly. The right speed keeps the service within SLO while finishing inside the change window.

Migration dashboard:

| Group | Panels |
|---|---|
| Progress | Last processed ID, rows processed, remaining estimate |
| Data quality | Missing references, mismatches, orphans, invalid addresses |
| Database | CPU, I/O, lock waits, deadlocks, replication lag |
| Application | Write latency, error rate, dual-write failures |
| Read path | New-read rate, legacy fallback, read latency |
| Consumers | Worker/export/report errors and lag |
| Rollout | Version distribution, traffic weights, feature flag state |

Metrics must include timestamps and run IDs. If metrics stop updating, state is `UNKNOWN`; never use stale data to conclude a migration is healthy.

## 18. Acceptance Criteria and Go/No-Go Gates

| Gate | Required Criteria | Evidence |
|---|---|---|
| G0 — Plan | Writer/consumer inventory, invariants, owners, risks, and rollback plan reviewed | Change record, dependency map |
| G1 — Expand | New schema exists; old app runs; DDL impact within limits | Migration report, compatibility tests |
| G2 — Compatibility | No unmanaged legacy writers remain; rollout stable | Deployment inventory, version metrics |
| G3 — Dual-write | Transactional dual-write works; mismatches within limits | Integration tests, dual-write metrics |
| G4 — Backfill | Batches complete or exceptions handled; catch-up passes | Backfill report, checkpoints |
| G5 — Validate | Coverage, reference, content, and business invariants pass | SQL validation report, sample review |
| G6 — Read switch | New-read passes; fallbacks/mismatches within limits | Canary report, dashboard snapshots |
| G7 — Contract approval | No old consumers remain; rollback window closed | Usage evidence, owner sign-off |
| G8 — Contract | Legacy column dropped; apps/consumers use new schema | DDL report, smoke/contract tests |

Gate states:

- `PASS`: all required criteria met.
- `PASS WITH CONDITIONS`: policy allows specific exceptions with scope, owner, mitigation, and expiry.
- `BLOCKED`: missing prerequisite or approval.
- `FAIL`: check ran and detected violations.
- `UNKNOWN`: insufficient telemetry or data to conclude.

Never advance past a `BLOCKED`, `FAIL`, or `UNKNOWN` gate if policy requires `PASS`. Never interpret missing data as success.

## 19. Stop Conditions and Rollback/Forward-Fix Decisions

Stop conditions must be set before migration:

- Error rate/business failures exceed thresholds.
- p95/p99 latency breaches SLO.
- Sustained database lock waits, deadlocks, or replication lag spikes.
- Dual-write failures or mismatches exceed thresholds.
- Backfill overloads the database.
- Missing references/orphans outside approved exceptions.
- Old consumers still writing after enabling read-new.
- Incompatible secrets, permissions, or configurations.
- Stale dashboards/telemetry preventing verification.
- Backup/restore or rollback prerequisites unmet.

| Finding | Action |
|---|---|
| Expand causes excessive locks | Stop DDL, evaluate online strategy |
| Dual-write fails | Keep legacy reads, stop expansion, fix transaction |
| Backfill causes high load | Pause/throttle, adjust batch size |
| Data mismatch | Halt read switch, run reconciliation |
| New-read fails, legacy intact | Toggle flag off or roll back application |
| Old consumers still use column | Defer contract |
| New schema written, old app cannot read | Forward-fix or adapter |
| Contract already dropped column | Roll back only to artifacts compatible with new schema |

Rollback suits cases where the prior version remains compatible with current schema and data. Forward-fix suits cases where the new schema is mandatory, data changed, or security/permissions forbid restoring old state. Never reverse backfill or drop new tables merely to restore the original schema shape.

## 20. Testing Migration and Rollback

Use datasets with representative scale and distribution. A tiny database with a few rows does not prove backfills on large tables will avoid locks or replication lag.

| Test | Objective | Verification Outcome |
|---|---|---|
| Expand compatibility | Old app runs after DDL | Zero query/insert/update errors |
| Mixed-version rollout | 4.7 and 4.8 coexist | Requests and workers complete |
| Dual-write atomicity | One write branch fails | Transaction rolls back, zero data drift |
| Backfill restart | Job stops mid-batch and resumes | Zero duplicates/overwrites of fresh data |
| Concurrent updates | User edits address during backfill | Latest value preserved |
| Data validation | Coverage/reference/content | Invariants pass or exceptions managed |
| Read switch | Enable new-read by cohort | Zero rise in errors/mismatches |
| Rollback | Revert to compatible version | Old app reads legacy projection cleanly |
| Contract rehearsal | Simulate dropping old column | Zero remaining dependent consumers |
| Recovery | Restore or forward-fix | RPO/RTO and data correctness achieved |

Fault injection in test environments: database timeout mid-dual-write, worker restart mid-batch, high replication lag, batch containing corrupt rows, slow flag propagation, late-appearing legacy consumer, rollback with schema-new-only rows, and contract job halting mid-run. The goal is verifying recovery behavior.

## 21. Checkpoint-Based Runbook

### A — Before Expand

- Confirm Change ID, owner, and approval.
- Verify backups/PITR and restore evidence.
- Capture baseline metrics.
- Test DDL on a representative dataset.
- Verify consumer/writer inventory.
- Confirm rollback target and artifacts.

Go when all prerequisites pass.

### B — After Expand

- Verify tables, columns, indexes, and constraints.
- Run old-version smoke tests.
- Monitor lock waits, latency, and replication lag.
- Record schema revision.

Go when old app is unaffected and database is stable.

### C — After Compatibility Rollout

- Check version distribution.
- Drain old instances, workers, and jobs.
- Confirm zero unmanaged writers remain.
- Verify flags are in safe state.

Go when writer inventory is confirmed.

### D — Dual-Write and Backfill

- Enable dual-write for approved cohorts.
- Check transaction failures and mismatches.
- Run throttled batched backfill.
- Record checkpoints and handle exceptions.
- Run catch-up.

Go when invariants pass and database load stays within limits.

### E — Read Switch

- Enable new-read for synthetic/internal cohorts.
- Check fallbacks and mismatches.
- Increase traffic incrementally.
- Keep dual-write enabled during rollback window.
- Monitor business metrics.

Go when new-read stabilizes across observation window.

### F — Contract

- Confirm zero legacy consumers remain.
- Confirm rollback window has ended.
- Verify post-contract valid rollback versions.
- Review backup/recovery and destructive DDL.
- Obtain separate approval.
- Run drop-column migration per runbook.

Go when contract preconditions pass and recovery owner is on duty.

## 22. Evidence and Handoff

Recovery/evidence package must include:

- Change ID and risk assessment.
- Before/after schema diagrams.
- Consumer/writer inventory and owners.
- Compatibility matrix.
- Migration scripts and checksums/versions.
- Backfill run ID, batch size, cursors, and row counts.
- Exception set and remediation outcomes.
- Validation queries/versions and results.
- Dashboard links or metric snapshots.
- Deployment version distribution and feature flag states.
- Rollback/forward-fix decision tree.
- Approvals, go/no-go decisions, and owner acknowledgements.
- Contract date and artifacts no longer eligible for rollback.

Never include personal addresses, secrets, tokens, or sensitive production data in reports. Use aggregate numbers, masked IDs, and links to access-controlled systems.

## 23. Capstone Deliverables

Learners must submit a reviewable deliverable set:

1. Change plan: goals, scope, owners, risk classification, and timeline.
2. Dependency inventory: writers, readers, workers, jobs, reports, and external consumers.
3. Schema design: old/new schemas, constraints, indexes, and migration order.
4. Compatibility matrix: which version reads/writes which structures.
5. Data invariant document: data rules, NULL/exception handling, and canonicalization.
6. Migration scripts: expand DDL, batched backfill, catch-up, and contract DDL.
7. Application rollout plan: compatibility release, dual-write, read switch, and flags.
8. Validation plan: coverage, reference, mismatch, orphan, and business checks.
9. Operational dashboard: progress, database health, dual-write, read path, and consumer health.
10. Rollback/recovery plan: preconditions, stop conditions, rollback targets, and forward-fix.
11. Acceptance report: results per gate and evidence.
12. Handoff package: residual risks, owners, follow-ups, and contract eligibility.

Each deliverable has a version/revision, owner, and linked Change ID. SQL is ready only after engine-specific review and representative environment testing.

## 24. Evaluation Rubric

| Criterion | Weight | Passing Standard |
|---|---:|---|
| Impact/dependency inventory | 15% | Identifies writers, readers, jobs, and consumers with owners |
| Expand-contract design | 15% | Migration order preserves cross-version compatibility |
| Data invariants/backfill | 20% | Idempotent, batchable, concurrency-safe, with validation |
| Rollout/read switch | 15% | Includes cohorts, flags, observation windows, and stop conditions |
| Rollback/recovery | 15% | Defines preconditions, compatibility, and forward-fix |
| Operational evidence | 10% | Dashboards, reports, gates, and handoff are verifiable |
| Security/data handling | 10% | Proper data protection, permissions, and auditing |

The practice fails if legacy columns are dropped before migrating consumers; read paths switch before backfill/invariants pass; dual-write lacks transactions or consistency mechanisms; backfill can overwrite fresher data; external writers are uninventoried; rollback/forward-fix plans are missing; mismatches/stale telemetry go undetected; or recovery-critical data is deleted without verification. Total points cannot compensate for data integrity flaws or severe destructive sequencing errors.

## 25. Self-Assessment Questions

1. Why not drop `delivery_address` right after creating `delivery_addresses`?
2. If 4.7.0 still writes legacy, what happens when 4.9.0 reads exclusively from the new table?
3. Why should dual-write share a transaction when both structures live in the same database?
4. What properties must a rerunnable backfill have to avoid duplicates and overwriting newer data?
5. How can you detect out-of-service writers still updating the old column?
6. Why monitor consumers running on daily schedules prior to contraction?
7. If new-read is wrong while the legacy projection is right, what is the first action?
8. When is application rollback unsafe and forward-fix needed?
9. What evidence is required before dropping the old column?
10. Post-contract, which versions remain valid rollback targets?

### Suggested Answers

1. Because old versions, workers, reports, or integrations may still read/write that column.
2. New writes from 4.7.0 fail to appear in the new table, causing missing or stale data.
3. So both representations commit or roll back atomically, preventing data drift.
4. Idempotent upserts, unique keys, checkpoints, and version conditions.
5. Query/writer inventory, database audits, query telemetry, CDC, or triggers.
6. Short windows fail to cover infrequently running consumers.
7. Hold rollout, disable the new-read flag or fall back to legacy per plan, then investigate mismatches.
8. When new schema/data is incompatible with old versions or old credentials/permissions were revoked.
9. Zero remaining legacy consumers, passing invariants, closed rollback window, approved recovery plan, and evidence-backed contract approval.
10. Only versions verified compatible with the new schema.

## 26. Principles to Remember

Expand-contract is an ordered sequence of changes. Expand adds new structures that old versions ignore. Compatibility releases prepare the code. Dual-write and backfill move data to the new structure while preserving reversibility. Validation proves invariants. Read switching shifts traffic by checkpoints. Contraction happens only after old consumers and rollback dependencies are verifiably eliminated.

The decisive criterion is not merely writing `ALTER TABLE` or finishing one batch. You must prove all writers/readers are managed, latest data is preserved, coexisting versions do not conflict, migration load stays bounded, and every gate holds evidence.

Retaining the old schema during the rollback window lets applications recover without reversing migrations. Once contracted and the old column dropped, rollback targets must shift too: only artifacts compatible with the new schema may be used; old versions require forward-fix or separate recovery.

A safe migration concludes when the new structure is verified, legacy consumers have migrated, data and operations are stable, evidence is handed over, and the release owner accepts the final state.
