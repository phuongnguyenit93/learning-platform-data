# Database migration safety

## 1. Objectives and scope

Database migration safety is changing database structures, data, and constraints while preserving business conditions that must always remain true. Within the Deployment Operations chapter of the Business Logic Security module, a migration is considered safe only when deployment creates no path to bypass approval, tamper with prices, access wrong objects, or execute the same effect multiple times.

For example, a system is migrating from an `approved` boolean flag to a multi-state approval workflow. If the migration defaults undetermined records to `APPROVED`, deployment turns unapproved requests into valid ones. DDL may succeed and the application may still return HTTP 200, yet the security rule has been broken.

After this lesson, learners should be able to:

- Identify business invariants to preserve before, during, and after migration.
- Design changes using expand–migrate–contract for mixed-version periods.
- Perform controlled data backfills against concurrent requests, retries, and permission changes.
- Distinguish application rollback, rolling forward, and data recovery.
- Define stop criteria, monitoring signals, and logic-attack test scenarios.

The SQL examples below use PostgreSQL and are illustrative. Before applying them, verify syntax, version, locking behavior, and actual table characteristics in your system. Examples are not complete migrations ready to run verbatim on every database.

## 2. Migrations also change the attack surface

A migration may add columns, convert data types, alter constraints, change tenant identification, replace permission tables, or relocate idempotency key storage. Every change can affect how the system decides whether an action is valid.

| Change | Related invariant | Abuse scenario to block |
|---|---|---|
| Changing price representation | Payment amount matches accepted quote | Exploiting rounding errors or unit mismatches to pay less |
| Adding `tenant_id` | Users act only on objects within granted scope | Exploiting rows lacking tenant to access across organizations |
| Changing approval states | Only approved requests execute | Using defaults or fallbacks to bypass approval |
| Moving idempotency tables | One operation causes at most one business effect | Resending requests right as keys are migrating |
| Adding inventory reservations | Total reserved never exceeds available | Sending concurrent requests in the window before constraints exist |
| Merging permission tables | Object-level permissions do not expand unintendedly | Exploiting role mappings missing object scope |

Dangerous requests frequently coincide with transition intervals: part of the data has migrated and part has not; old and new application versions write simultaneously; or constraints are not yet fully enforced. These states must be designed explicitly, not treated as temporary details.

## 3. Write invariants before writing DDL

### 3.1. Start from business conditions

Suppose a system processes refund requests. Its invariants might be:

1. A refund request and its original payment must belong to the same tenant.
2. Total refunded and reserved-for-refund amounts must not exceed the refundable amount.
3. Only requests in `APPROVED` state may transition to `EXECUTING`.
4. The approver must hold authorization at approval time; high-risk requests must not be self-approved.
5. The same idempotency key within the same scope must return the same result or reject if the payload differs.
6. An already-executed request must never return to a state allowing disbursement again.

For each invariant, specify which component enforces it. Constraints assist local data conditions; transactions or locks protect concurrent updates; authorization checks protect actions; audit trails provide evidence. Not every rule can be expressed via a `CHECK` constraint.

For example, `CHECK (amount_minor > 0)` can block negative or zero amounts when combined with `NOT NULL`. It cannot by itself prove that the sum of refunds across multiple rows stays within the limit, or that the approver had permission.

### 3.2. Turn invariants into deployment criteria

| Invariant | Evidence before switching reads | Condition to halt or block contract |
|---|---|---|
| No cross-tenant access | No active rows missing tenant; mappings have trusted provenance | Any cross-tenant access request is allowed |
| No approval bypass | Every new state has deterministic mapping and matching evidence | Row marked approved lacks valid evidence |
| No duplicate execution | No duplicate keys in normalized scope; retries share claim mechanism | One operation found producing two effects |
| Accurate amounts | Every transaction preserves unit, currency, and rounding rules | Unexplained discrepancy appears |
| No lost updates | Old and new write paths obey transition protocol | Backfill overwrites newer values or dual representations diverge |

Performance deviations may use agreed operational thresholds. Violations like cross-tenant data exposure or duplicate payouts must never be masked by a high overall success rate.

## 4. Safe pattern: expand–migrate–contract

### 4.1. Expand: add capability while maintaining compatibility

In the expand step, add new structures without removing structures still in use. New code must understand both old and new data, while old code continues operating within its committed scope.

Common changes include:

- Adding nullable columns when safe values cannot yet be determined for all historical rows.
- Adding mapping tables or transition-version tracking tables.
- Adding indexes and constraints using strategies suited to data volume, lock types, and DB version.
- Deploying write paths capable of maintaining both representations in the same transaction when in the same DB.

Nullable at the storage layer does not mean business execution is allowed when values are missing. For example, `tenant_id IS NULL` must reject access or quarantine the object per policy—never treat it as belonging to every tenant.

### 4.2. Migrate: transfer data and verify

Run batched backfills, track progress, verify each invariant group, and reconcile data. Meanwhile, every active write path must obey the transition protocol; otherwise data continues diverging after each backfill pass.

Once data meets criteria, switch read paths to the new representation within controlled scopes. Old and new decisions can be compared in shadow mode before letting the new decision drive real effects. Shadow mode may only read and record discrepancies; it must never issue payment commands or produce a second side effect.

### 4.3. Contract: remove old paths once dependencies are gone

Remove old columns, state values, or write paths only when:

- No application version, worker, consumer, or scheduled job depends on them.
- In-flight requests, pending tasks, and potentially redelivered old messages have been handled.
- New data and constraints are verified.
- The planned application rollback window has closed or another compatibility plan exists.
- Deduplication keys, approval history, and audit evidence remain retained per policy.

```mermaid
flowchart LR
    A[Initial schema] --> B[Expand new structures]
    B --> C[Deploy compatible write paths]
    C --> D[Controlled backfill]
    D --> E[Reconcile invariants and switch reads]
    E --> F[Remove all old-version dependencies]
    F --> G[Contract old structures]
```

Never merge adding columns, migrating all data, switching applications, and dropping old columns into one hard-to-stop change. Each step needs entry criteria, completion criteria, and handling for detected discrepancies.

## 5. Cross-version compatibility

### 5.1. Check both read and write paths

An old application may still read new columns yet corrupt business state on writes. For example, it updates `approved = false` without updating the new state column, leaving two representations expressing contradictory decisions.

| Component | Expanded schema | Backfilled data | Post-contract |
|---|---|---|---|
| Old application version | Must read/write safely via compatibility protocol | Must not skew the new representation | Must no longer run if depending on removed structures |
| Transitional application version | Understands unmigrated values; maintains needed representations | Can switch reads once criteria met | Continues running only if independent of old structures |
| Final application version | Deploy only once minimum schema is ready | Uses new representation | Operates on contracted schema |
| Old worker or consumer | Must be inventoried and controlled like APIs | Must not re-execute completed operations | Stop or upgrade prior to contract |

Compatibility is more than SQL statements still running. It encompasses interpretation of states, tenants, currency units, idempotency key scopes, and permissions required for state transitions.

### 5.2. Avoid permission-opening fallbacks

These fallbacks turn migrations into logic vulnerabilities:

```text
Missing tenant_id           -> drop tenant filter
Unknown new state           -> treat as approved
Missing new price           -> use client-sent price
Key missing in new store    -> execute transaction immediately
```

Unknown values must trigger predefined handling: reject sensitive effects, hold in a pending state, or quarantine for reconciliation. If some read operations must still be served, they must obey the same permission scopes and never broaden access from missing data.

Feature flags help choose read paths or phase deployments. They do not replace authorization checks, transactions, or constraints; turning off a flag cannot repair already-corrupted writes.

## 6. Example: migrating approval states without opening a bypass

### 6.1. Evidence-based mapping design

Suppose `refund_requests` has a boolean `approved`. The new design has states `PENDING`, `APPROVED`, `REJECTED`, `EXECUTING`, `EXECUTED`, and `REVIEW_REQUIRED`.

The full new state cannot be inferred from a boolean alone:

- `approved = false` could mean pending or rejected.
- `approved = true` does not tell whether the request already executed.
- `NULL` supplies no approval evidence.

If the history table confirms execution occurred, the state must reflect that outcome. If valid approval exists without execution, it may map to `APPROVED`. Records lacking evidence must enter `REVIEW_REQUIRED`, a state forbidden from disbursing funds. Never use the migration runner account as a synthetic approver.

### 6.2. Adding columns and restricting value domains

```sql
-- PostgreSQL: expand-step example, not a full deployment procedure.
ALTER TABLE refund_requests
    ADD COLUMN approval_state text;

ALTER TABLE refund_requests
    ADD CONSTRAINT refund_approval_state_allowed
    CHECK (approval_state IN (
        'PENDING', 'APPROVED', 'REJECTED',
        'EXECUTING', 'EXECUTED', 'REVIEW_REQUIRED'
    )) NOT VALID;
```

In PostgreSQL, `NOT VALID` on eligible constraint types defers scanning all existing rows while enforcing the constraint on subsequent inserts or updates. Adding the constraint still acquires locks; this is not a guarantee against blocking.

The `CHECK` above does not forbid `NULL`: an expression evaluating to unknown is not treated as a violation. It also only restricts the value set—it does not enforce transition ordering or verify approvers.

Once data is migrated and all writers supply valid states:

```sql
ALTER TABLE refund_requests
    VALIDATE CONSTRAINT refund_approval_state_allowed;

ALTER TABLE refund_requests
    ADD CONSTRAINT refund_approval_state_present
    CHECK (approval_state IS NOT NULL) NOT VALID;

ALTER TABLE refund_requests
    VALIDATE CONSTRAINT refund_approval_state_present;
```

Add presence constraints only after old applications are upgraded, stopped, or wrapped with a compatibility layer populating valid values. If an old writer still writes `NULL`, tightening the constraint will fail those write paths. Transitioning to `NOT NULL`, if needed, must be evaluated separately for locking and optimizer behavior on your DB version.

### 6.3. Enforcing the state machine inside business transactions

A conditional update can support atomic state transitions:

```sql
UPDATE refund_requests
SET approval_state = 'EXECUTING',
    version = version + 1
WHERE id = :refund_id
  AND tenant_id = :tenant_id
  AND approval_state = 'APPROVED'
  AND version = :expected_version;
```

This SQL assumes `tenant_id` and `version` exist with consistent usage rules. Parameters must be bound; `tenant_id` must come from authenticated and authorized context, never trusted directly from client fields.

The application must verify that exactly one row was updated. Zero updated rows signals that the state or version is no longer valid, or the object is out of scope; never fall back to a less restrictive update to "retry".

In a complete transaction, the system must also check refund limits, claim the idempotency key, and persist intended-effect records. This single `UPDATE` alone does not prevent exceeding limits across separate concurrent requests.

Calls to payment providers require a retry-safe protocol, such as outbox paired with stable provider idempotency keys and outcome reconciliation. Keeping a DB transaction open during network calls does not create atomicity across two systems.

## 7. Backfilling safely against concurrent updates

### 7.1. Required properties

A backfill is a writer capable of touching millions of objects. It requires:

- Small, time-bounded batches that can be paused.
- Checkpoints or row-selection predicates allowing safe reruns.
- No overwriting newer application decisions.
- Routing conflicting rows to reconciliation.
- Tracking counts of migrated, skipped, failed, and quarantined rows.

Never paginate long jobs with `OFFSET` while data mutates. Use stable keyset pagination or work queues. Checkpoints only prove a key range was visited; they do not prove every row in that range migrated successfully. Re-scan unmigrated rows and reconcile discrepancies after the main pass.

### 7.2. Conditional updates

For example, a worker computes the new state from data read at `observed_version`:

```sql
UPDATE refund_requests
SET approval_state = :derived_state,
    migration_version = :migration_version,
    version = version + 1
WHERE id = :refund_id
  AND tenant_id = :tenant_id
  AND approval_state IS NULL
  AND version = :observed_version;
```

This assumes `migration_version` was added during expand, all relevant writers increment `version`, and mapping rules are defined. If the update affects 0 rows, the worker must re-read and re-evaluate or route to reconciliation—never force-write values derived from a stale snapshot.

If state derivation sources live in other tables, checking `refund_requests`'s version alone may be insufficient. The protocol must protect related evidence via transactions, appropriate locks, source versions, or controlled snapshots. If old code does not increment `version`, optimistic locking on this column cannot protect the migration.

### 7.3. Dual-write does not automatically equal consistency

When both representations reside in the same DB, update them in the same transaction and agree on one source of truth per phase. Check every writer: APIs, batch jobs, consumers, support tools, and admin flows.

If two representations live in different systems, "write A then write B" can fail mid-way. You need retryable replication, ordering controls, reconciliation, and gates blocking use of unsynchronized data. Never claim atomicity simply because two writes are invoked consecutively in one function.

Avoid bidirectional sync triggers combined with application code mutating values without precedence rules. They can cause update loops, mask source errors, or let an old state overwrite a new one.

## 8. Preserving object-level permissions and tenant boundaries

### 8.1. Tenants must have trusted provenance

When adding `tenant_id`, never pull the tenant from the latest request or assign every tenantless row to a default tenant just to finish backfill. Use verified ownership relationships, such as the original payment, contract account, or audited organization mapping.

If a row has conflicting sources, quarantine it and block sensitive effects until validly resolved. Migrations must never guess ownership to achieve 100% completion.

### 8.2. Tenant-scoped relational constraints

Suppose `payments` has a unique key `(tenant_id, id)`. Refund request linkage can be enforced with a composite foreign key:

```sql
ALTER TABLE refund_requests
    ADD CONSTRAINT refund_payment_same_tenant
    FOREIGN KEY (tenant_id, payment_id)
    REFERENCES payments (tenant_id, id)
    NOT VALID;
```

Before running this, the unique key on the referenced table must exist per DB requirements. With composite foreign keys using default NULL handling, a NULL component can bypass referential checks unexpectedly. Therefore, resolve NULLs and add presence requirements on mandatory columns at the proper phase.

A composite foreign key enforces tenant consistency between two tables. It does not prove the current user has permission to refund that object. The application layer must still check identity, object permissions, state, and limits; if using RLS, verify policies throughout transition phases.

Backfill accounts may hold broad privileges to move data. Those privileges must never impersonate user permissions or turn a data fix into a business approval.

## 9. Preserving idempotency during migrations

### 9.1. Preserve key semantics

A deduplication key typically needs an explicit scope such as `(tenant_id, operation_type, idempotency_key)`. The associated record may store payload fingerprint, processing state, business object ID, and returned result.

When migrating tables or fingerprint calculation, preserve:

- Key scope, normalization rules, and operation identifiers.
- Binding between key and original payload.
- Distinction among in-progress, succeeded, and reconciliation-needed outcomes.
- Replayable results for retries.
- Key retention aligned with real retry windows, replay needs, and business policy.

Keeping the same key string while changing scope from per-tenant to per-user can let the same operation execute again via another user. Changing payload canonicalization can also make an old request appear as a new task.

### 9.2. Avoid two independent claim mechanisms

Dangerous scenario:

1. Old version checks and claims in the old table.
2. New version checks and claims in the new table.
3. The same request hits both versions while data is out of sync.
4. Both see no existing key and both execute.

The solution requires a single atomic arbitration point throughout transition. Either keep the old table as the claim point for both versions until ready to switch, or upgrade all writers to a shared protocol before switching stores. If neither is achievable, apply a controlled pause on affected effects during the switch.

Merely "reading both tables" does not solve the race if two versions still claim independently. Unique constraints protect writers passing through that same constraint; they do not coordinate automatically across two tables or two DBs.

When building a unique index over existing data, resolve duplicates by business meaning. Never randomly delete duplicate key rows, as one may be evidence of a disbursement that already happened.

## 10. Preserving monetary amounts and aggregate limits

Currency migrations must define source and target units, currencies, precision, and rounding rules. Never assume every currency has two decimal places or every amount can be multiplied by 100 and cast.

When converting decimals to integer minor units:

- Derive decimal digits from the system's accepted currency configuration.
- Define handling for source values not exactly representable in the target unit.
- Check overflow, negative numbers, special values, and NULLs per source type.
- Reconcile per transaction, per currency, and across relevant totals; system-wide sums can hide offsetting errors.
- Preserve accepted quotes or terms when business rules require, rather than recomputing from current catalog prices.

For aggregate limits, adding a single-row `CHECK` does not stop two transactions from spending the remaining limit simultaneously. The system needs proper synchronization—such as locking a shared budget row or conditional updates on normalized balances—and must check affected row counts. If choosing isolation levels prone to serialization failures, retries must keep the same operation ID and emit no duplicate side effects.

Migrations must keep that mechanism working across versions. If new writers use reservations while old writers deduct directly, total limits can be consumed twice even though each individual write path appears valid.

## 11. Operational safety: locks, load, and execution privileges

### 11.1. Prevent migrations from triggering cascading business failures

Long-held DDL or backfill locks cause requests to queue, time out, and be retried by clients. When retry or idempotency handling is weak, an operational issue turns into duplicate transactions.

Set lock timeouts, statement timeouts, and batch sizes aligned with operational budgets. Monitor connection pools, transaction durations, deadlocks, queues, WAL/transaction logs, and replication lag. Never hardcode one batch size for every environment; tune for data volume, update patterns, and live load.

PostgreSQL example for concurrent index creation:

```sql
-- Example run outside any transaction block pre-opened by migration tooling.
SET lock_timeout = '3s';
SET statement_timeout = '15min';

CREATE UNIQUE INDEX CONCURRENTLY idempotency_scope_unique_idx
    ON idempotency_records
       (tenant_id, operation_type, idempotency_key);
```

These timeouts are illustrative. `CREATE INDEX CONCURRENTLY` cannot run inside a transaction block and can still wait or fail. On failure, inspect index state and follow the runbook before retrying; never treat an index name existing as proof the index is valid.

This unique index is only as sound as NULL control on required scope columns. If duplicates exist or writers still emit invalid rows, index creation can fail. Switch business paths to rely on the index only after verifying it is ready and all writers share the same scope.

### 11.2. Managing migration runs and privileges

- Use a deployment identity scoped to the migration, separate from normal request-serving accounts.
- Record migration version, content checksum, executing actor/process, and start/end timestamps.
- Coordinate execution so two processes cannot run the same migration concurrently.
- Never silently edit applied migration history; write a new forward migration when needed.
- Design inspection and resumption after mid-run interruption.

Migration coordination locks only prevent duplicate migration runners. They do not lock business requests or replace concurrent-write protection protocols.

Never run long or compatibility-breaking migrations automatically whenever an application replica boots. If frameworks support startup migrations, explicitly govern who executes them, locking, and impact on replica readiness.

### 11.3. Reading from replicas right after migrating data

Replication lag can show old state on a replica after the primary migrated. Never treat "not yet visible" on a replica as sufficient permission to execute payments, refunds, or claim idempotency keys.

Sensitive decisions must rely on designed consistency mechanisms, typically transactions on the authoritative write source. A dashboard showing backfill completion on primary also does not prove every replica or cache is ready for new read paths.

## 12. Observing correctness, not just service health

Track two signal groups in parallel:

| Group | Typical signals | Meaning |
|---|---|---|
| Operational health | Lock wait time, latency, DB errors, replication lag | Is the migration slowing or breaking availability? |
| Data progress | Unmigrated rows, failed batches, backfill throughput | Is work advancing and able to finish? |
| Consistency | Divergent dual representations, missing tenants, duplicate keys | Is the transition protocol preserving meaning? |
| Business invariants | Over-limit refunds, invalid state transitions, duplicate effects | Have logic security violations occurred? |
| Authorization decisions | Allow/deny deltas between old and new logic | Did permissions expand or narrow unexpectedly? |

Migration audits should record migration ID, object ID, mapping reason, source version, and processing result. For sensitive data, log identifiers or minimal policy-compliant info rather than full payloads.

Backfills must not fire approval emails, payout webhooks, or "approved" events merely because a column changed. If the system uses CDC or triggers, distinguish technical updates from business state transitions while ensuring normal requests cannot abuse that distinction to bypass controls.

## 13. Stop and recovery planning

### 13.1. Distinguishing three decisions

| Decision | When appropriate | Limitations to understand |
|---|---|---|
| Application rollback | Schema remains compatible; new data is still understood accurately by old build | Does not reverse data or revoke external effects |
| Roll-forward | Need to fix mappings, add constraints, or resolve compatibility | Must know affected rows and preserve invariants during fixes |
| Data recovery | Data lost or corrupted beyond in-place repair | Must reconcile valid transactions and side effects after recovery point |

Down migrations that drop new columns are not complete recovery plans. Post-contract, old application builds may fail to start. Once money is disbursed, restoring a DB backup does not make the provider claw back those funds.

### 13.2. Minimal runbook when an invariant is violated

1. Stop the offending backfill or DDL via prepared controls; check which transactions committed.
2. Target-block affected sensitive effects, such as refund execution, while keeping safe functionality if possible.
3. Preserve audits, idempotency records, and provider evidence to avoid losing reconciliation capability.
4. Identify affected objects, tenants, app versions, and risk window.
5. Choose application rollback, roll-forward, or data recovery based on actual compatibility state.
6. Reconcile with external systems and fix data via audited operations.
7. Reopen effects only after invariants and deduplication controls are verified.

Backup plans must be tested via real restores in an appropriate environment. Having backup files or success notifications does not prove data and transaction history can be restored within operational targets.

## 14. Testing transition intervals and abuse behaviors

These scenarios are test designs for migrations—not just checking final schema state. Use realistic test data containing anomalous legacy rows and concurrent load representative of production.

| Scenario | Simulated action | Required outcome |
|---|---|---|
| Data missing tenant | Access via another tenant's account | Cannot read data and cannot execute operation |
| Boolean approval lacking evidence | Run mapping then submit execution request | Must not auto-promote to a payout-eligible state |
| Two app versions coexisting | Retry same key against both versions | At most one effect; retries return consistent outcome |
| Backfill uses stale snapshot | Application modifies row before worker writes | Worker does not overwrite newer change; conflict handled |
| Mid-flight permission change | Revoke permission before a new approval step | New step obeys current permissions and defined policy |
| Mid-batch failure | Halt process after some transactions commit | Rerun produces no wrong mappings or duplicate side effects |
| Tricky monetary values | Boundary amounts, multiple currencies, odd fractions | No overflow or rounding outside accepted rules |
| Old message replayed | Consumer receives event after key store switch | Does not re-execute already-completed transaction |
| Primary wrote, replica lagging | Retry while replica lags behind | Missing row on replica never grants new execution permission |
| Rollback before contract | Run chosen recovery application build | Understands migrated data and opens no unintended permissions |
| Old writer after tightening constraints | Attempt write path depending on old structure | Blocked from deployment or handled compatibly by design |
| Unique index creation fails | Duplicate rows or interrupted run | Never proceed assuming uniqueness is enforced |

Distinguish preserving validity of an existing approval from permission to create a new approval. Whether revoking permissions invalidates prior approvals is a business policy that must be defined; migrations must not invent new policy by deleting or rewriting history.

For limit-protecting transactions, tests must run concurrent requests against the same constrained object. Sequential tests do not reveal races letting both requests spend the same budget slice.

## 15. Example rollout sequence for an approval change

A concrete plan for a refund system might include:

1. **Prepare:** agree on invariants, mapping rules, quarantine state, tenant provenance, dedup key scope, and stop criteria.
2. **Expand:** add new structures; assess locks and load; keep schema serving current application.
3. **Upgrade writers:** deploy transitional version to APIs, workers, jobs, and consumers; verify all write paths maintain required data.
4. **Backfill:** run in batches, handle conflicts, record mapping provenance; emit zero fake payments or approvals.
5. **Reconcile:** check missing tenants, un-evidenced states, amounts, and duplicate keys; run shadow for safely comparable read decisions.
6. **Switch reads:** roll out per scope, monitor operational errors and invariant violations; preserve rollback capability while data remains compatible.
7. **Tighten constraints:** validate constraints, forbid missing values, and verify uniqueness is active; do this only when writers comply.
8. **Retire old dependencies:** resolve pending tasks, replays, and rollback window; confirm no component relies on old structures.
9. **Contract:** drop old parts in a separate change with explicit criteria; retain history and dedup keys per policy.

If no safe compatibility phase can be built, a controlled write pause may be appropriate. That requires blocking all related APIs, workers, jobs, and consumers, draining in-flight transactions, and verifying before reopening. Simply hiding a UI button does not create a reliable write pause.

## 16. Mistakes to watch for

- **Defaulting to authorized:** filling missing rows with `APPROVED`, a shared tenant, or an admin role.
- **Treating NULL as an allowed exception:** skipping permission or state checks before backfill finishes.
- **Inventorying only APIs:** missing cron jobs, consumers, and ops tools still writing to the old schema.
- **Trusting a single-pass backfill:** failing to catch data skewed afterward by old writers.
- **Splitting dedup stores prematurely:** each version claims in a different place and both cause effects.
- **Rewriting history to look clean:** fabricating approval evidence or deleting key trails of transactions.
- **Using green dashboards as proof:** watching only HTTP success while missing duplicate payouts, cross-tenant leaks, or price drift.
- **Equating rollback with dropping columns:** ignoring new data, queued messages, and external system effects.

Database migration safety in business logic security requires proving that every deployment stage preserves authorization, valid states, resource limits, and deduplication. A correct final schema is only half the requirement; the path from old data to new data must also enforce those rules.
