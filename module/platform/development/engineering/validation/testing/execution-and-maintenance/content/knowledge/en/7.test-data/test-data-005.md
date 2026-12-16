# Resetting Data Without Breaking Other Runs' State

In a shared test environment, multiple test runs may concurrently create orders, accounts, transactions, messages, and files. When one run finishes, the team needs to restore that run's data to a clean state so tests can execute again. If a reset operation deletes with overly broad criteria, shares a single account, or purges an entire queue, it can corrupt data that another active test run is still using.

Safe data resets start with ownership. Every mutable piece of data and resource should be associated with the test run, worker, or test case that created it. The reset process affects only authorized scopes, verifies status before deleting, can resume if interrupted, and verifies completion afterward. This keeps test suites parallel-safe, reproducible, and traceable in CI/CD.

## 1. Objectives and Principles of Data Resets

A data reset restores test-created state to a defined condition. That target condition may be initial fixture data, a clean snapshot, a fresh schema, or the absence of data belonging to a completed test run.

A sound reset process satisfies these principles:

1. **Scoped:** processes only data belonging to the specified run/worker/test case.
2. **Owned:** every resource carries a verifiable run ID, worker ID, or lease identifier.
3. **Non-interfering with active runs:** never resets data while another test still holds usage rights.
4. **Repeatable:** if cleanup is interrupted, re-running does not corrupt or delete unintended data.
5. **Verifiable:** after resetting, checks confirm in-scope data is handled and out-of-scope data remains intact.
6. **Traceable:** logs who requested it, which resources were processed, timestamps, outcomes, and remaining errors.

Do not treat a reset as a single `DELETE` or `TRUNCATE` statement. A test run can create state across databases, caches, message brokers, object storage, search indexes, and external services. A reset is complete only when all state capable of affecting subsequent runs has been handled per policy.

## 2. Classifying Data by Ownership

Before designing cleanup, inventory the data and determine who owns it. Data can be grouped as follows:

| Data group | Characteristics | Reset management approach |
|---|---|---|
| Shared read-only baseline | Reference data or standard fixtures used across many runs. | Preserve intact; grant read access; create dedicated copies if a test needs mutations. |
| Test-run-owned data | Created or modified within a single run. | Tag with `test_run_id`; reset only after the run finishes and no active leases remain. |
| Worker-owned data | Isolates parallel tests within the same run. | Tag with both `test_run_id` and `worker_id`; clean up by worker or run as needed. |
| Test-case-owned data | Temporary data for a specific test. | Tag with `test_case_id` or fixture ID; clean up in teardown unless retained for investigation. |
| Leased resources | Accounts, devices, tenants, or pooled resources with temporary owners. | Revoke lease after confirming the worker has stopped, then reset resource state. |
| Execution evidence | Logs, traces, screenshots, reports, and defect evidence. | Apply separate retention; do not delete alongside business data if still needed for investigation. |

This classification prevents confusing shared data with temporary data. For instance, a standard product catalog may be a read-only baseline; orders created by `run-1842` belong to that run; trace files from test `PAY-021` are evidence retained for investigation windows.

### 2.1. Using Unique Identifiers per Run

Each test run requires a unique ID never reused across runs. Combine project, timestamp, or pipeline ID with a random/unique component. Workers and test cases receive child identifiers.

Example:

```text
test_run_id: run-1842
worker_id: worker-02
test_case_id: PAY-021
```

Test-created records, messages, cache keys, and files should store appropriate identifiers. Never use real emails, customer names, tokens, or sensitive data as run IDs or resource names.

### 2.2. Attaching Ownership at Creation Time

Ownership must be attached during seeding or fixture creation rather than guessed at cleanup time from names or timestamps. For example, records can store `test_run_id`, `worker_id`, `test_case_id`, and `created_by_test`.

If a system cannot store these fields directly, use an equivalent partitioning mechanism such as dedicated schemas, tenants, databases, bucket prefixes, or queues. If ownership cannot be determined reliably, do not automatically delete that data.

## 3. Choosing the Right Reset Strategy

No single reset approach suits every type of test. Choose based on data boundaries, rollback capability, concurrency level, and external impact.

| Strategy | When appropriate | Known limitations |
|---|---|---|
| Per-run database/schema | Integration tests, migrations, or write-heavy tests. | Resource-intensive; requires provisioning and dropping with proper ownership. |
| Per-run tenant or partition | Application enforces data separation by tenant/partition. | Every API and query must enforce tenant boundaries. |
| Delete by `test_run_id` | Shared database where records have clear ownership. | Must respect relationship order and include all related tables. |
| Transaction rollback | Synchronous tests operating within one database and transaction. | Cannot undo messages, async tasks, or external service side effects. |
| Snapshot/clone restoration | Need a large, stable initial state that clones quickly. | Snapshots must be consistent; restoring must not overwrite shared snapshots or other runs. |
| Teardown/compensation | Tests calling external services or producing non-rollbackable side effects. | Requires controlled compensating actions; some side effects cannot be fully reversed. |

Strategies can be combined. For example, use per-run schemas for databases, per-run prefixes for caches, per-worker leases for accounts, and per-run idempotency keys for external sandboxes.

### 3.1. Using Immutable Baselines and Mutable Copies

Baseline fixtures should be managed as immutable reference data. If a test needs to modify a sample product, customer, or configuration, clone the fixture into the run's dedicated area before mutating it.

This model gives multiple runs the same starting point without data contention. Do not reset a shared baseline back to initial state after every test; instead, discard or rebuild the run's private copy.

### 3.2. When to Use Transaction Rollback

Transaction rollback works well when tests perform synchronous operations in a single database within one transaction. It is insufficient when the application commits via a separate connection, publishes messages, runs background jobs, or calls sandbox payment gateways.

For tests verifying committed data, rollback can alter the exact behavior under test. In those scenarios, use dedicated schemas/tenants or run-ID-scoped cleanup after the test completes.

### 3.3. When Snapshot Restoration Is Needed

Snapshots must be created from a consistent state and versioned. Each run receives its own clone; never restore directly over a shared snapshot while other runs are reading. After resetting, verify snapshot version, schema, sequences/counters, and attached dependencies.

If snapshots are large or restoration takes long, maintain a pool of clean clones. Each clone must be allocated via an exclusive lease and returned to the pool only after verifying the data is clean.

## 4. Managing State and Locks Before Resetting

A dangerous failure mode is resetting data while another worker is still using it. Each test run therefore needs lifecycle states and a lease/lock mechanism coordinating executors and cleanup.

### 4.1. Test Run Lifecycle States

A reference state machine:

```text
CREATED -> PREPARING -> READY -> RUNNING -> FINISHED
                                      |          |
                                      v          v
                                  CANCELLED   RESETTING
                                      |          |
                                      +----------+
                                                 v
                                              CLEANED
```

In real implementations, `FAILED` may be its own terminal state; `FINISHED`, `FAILED`, and `CANCELLED` can all transition to `RESETTING` once no active workers remain. Never transition to `CLEANED` if unhandled resources remain or resources are retained for investigation.

### 4.2. Confirming No Active Leases Remain

Before resetting, verify:

- The run has finished or been cancelled per workflow.
- All workers have reported completion, or leases have expired and been safely revoked.
- No test cases or background jobs belonging to the run are still executing.
- No operator holds an investigation lock on resources slated for reset.
- The run is not marked `retained-for-investigation`.

Heartbeats and lease expiry help detect disconnected workers. However, lease expiration does not always prove a process has terminated; if a runner can still write data, enforce fencing tokens, revoke credentials, or verify the process is blocked before cleaning up.

### 4.3. Atomic State Transitions

When state resides in a database, lock the run record and transition status only if the run is in a terminal state. Illustrative SQL:

```sql
BEGIN;

SELECT status, owner_id
FROM test_runs
WHERE run_id = :run_id
FOR UPDATE;

-- Application verifies owner and terminal state before proceeding.
UPDATE test_runs
SET status = 'RESETTING'
WHERE run_id = :run_id
  AND status IN ('FINISHED', 'FAILED', 'CANCELLED');

-- Proceed only if exactly one run transitioned to RESETTING.
-- Otherwise, ROLLBACK and report active run or owner mismatch.

COMMIT;
```

This step claims reset ownership, not the entire cleanup. All writers must respect run/lease state or fencing tokens; locking a run row alone will not stop a process that ignores that state.

## 5. Resetting Database Data by Run Scope

Shared databases require strict ownership rules. Every table storing test data should include `test_run_id` or link reliably to a parent table queryable by run.

### 5.1. Deleting by Ownership Key, Not Broad Conditions

A safer approach deletes strictly data owned by the run:

```sql
DELETE FROM order_items
WHERE test_run_id = :run_id;

DELETE FROM orders
WHERE test_run_id = :run_id;
```

Before running, verify schemas, permissions, and expected row counts. Never use `DELETE FROM orders` or `TRUNCATE orders` on shared tables to clean up a single test run.

If a child table lacks `test_run_id`, join through the parent table to constrain scope. Inspect relationships and query plans prior to deletion; never infer ownership from a business value that might collide.

### 5.2. Deleting in Relationship Order

Where foreign keys exist, delete child tables before parent tables or use cascades scoped specifically to the run's data region. Example:

```sql
BEGIN;

DELETE FROM payment_attempts
WHERE test_run_id = :run_id;

DELETE FROM order_items
WHERE test_run_id = :run_id;

DELETE FROM orders
WHERE test_run_id = :run_id;

DELETE FROM test_customers
WHERE test_run_id = :run_id;

COMMIT;
```

Table names and ordering must match the actual data model. If `payment_attempts` references `orders`, attempts must be deleted before orders. Transactions ensure operations within the same database succeed or roll back atomically on error.

### 5.3. Adding Pre-Deletion Safeguards

A cleanup job should:

- Receive an explicit run ID from the execution record rather than constructing delete criteria from environment names.
- Verify owner, run status, and lease state.
- Count records slated for deletion and compare against a safety threshold.
- Confirm all related tables include run-level filters.
- Use parameterized queries; never concatenate SQL from free-form input.
- Log deleted record counts and transaction status.
- Abort if counts exceed thresholds or ownership cannot be confirmed.

For high-risk operations, run a dry-run first to display expected record counts and scopes. Dry-runs do not replace permission checks, yet they catch overly broad selectors before execution.

### 5.4. Avoiding Sequence and Reference Data Conflicts

Never reset shared sequences/identities while other runs may be inserting records. Resetting a sequence to an earlier value can cause duplicate primary keys or break concurrent transactions. If readable IDs are needed, use run-scoped IDs or UUIDs instead of altering global sequences.

Never delete shared reference data such as currencies, baseline product catalogs, or standard roles. If a test modifies reference data, clone it into a dedicated schema/tenant or restore the run's private copy.

## 6. Resetting Queues, Caches, Files, and Auxiliary Services

Test data does not live solely in databases. Leaving behind messages, cache keys, or files can expose stale state to the next run even when the database is clean.

### 6.1. Message Brokers and Background Jobs

Each message or job should carry a correlation ID/run ID when possible. When resetting:

1. Stop or block producers belonging to the finished run.
2. Confirm consumers are no longer processing messages from the run.
3. Delete or compensate only messages/jobs belonging to the run.
4. Inspect retry queues, dead-letter queues, and delayed jobs.
5. Record processed message counts and consumer status.

Never purge an entire shared queue just to clean up one run. If the broker cannot delete messages by attribute, use per-run queues, dedicated routing keys, or controlled consumer filters. For messages already processed that produced side effects, clean up target data or execute appropriate compensation.

### 6.2. Caches and Session Stores

Design cache keys with run/tenant prefixes for test-lifecycle data, e.g.:

```text
test:qa:run-1842:worker-01:payment:order-123
```

Resets delete only keys matching verified prefixes. Never flush an entire shared database/cache instance. Use TTLs as a fallback safety net rather than a substitute for controlled cleanup.

Session stores must also follow account/session leases. When returning an account to the pool, revoke associated sessions/tokens so the next run does not inherit prior login state.

### 6.3. Object Storage and File Systems

Include run ID and worker ID in object prefixes or directory paths. Cleanup must verify exact prefixes, owner metadata, and run status before deleting. Never delete with broad wildcards like all of `qa/*` or root directories holding artifacts from multiple pipelines.

On local file systems, each worker should use its own workspace. Before deleting, verify paths reside inside the run-created workspace and are not symbolic links escaping scope. After uploading artifacts slated for retention, confirm upload success before deleting local copies.

### 6.4. Search Indexes and Derived Data

If tests update search indexes, analytics stores, or read models, tag documents with run IDs or use dedicated indexes/partitions. Deleting database rows does not automatically remove asynchronously synced records.

After cleanup, wait for consumers/indexers to process all run-related events and verify derived state. If the system is eventually consistent, use a bounded wait condition with timeout and report clearly if clean state is not reached; never use a fixed sleep as proof.

### 6.5. External Services and Non-Rollbackable Side Effects

A test may send emails, create sandbox transactions, emit webhooks, or call payment services. Not every side effect can be deleted completely. Use sandboxes, test accounts, correlation IDs, and per-run idempotency keys. If void/cancel APIs exist, execute compensation per provider guidelines.

Never send test data to production just to verify cleanup. For irreversible side effects, use mocks or approved sandboxes and document limitations in test results.

## 7. Designing Idempotent and Resumable Cleanup

Cleanup can be interrupted by timeouts, runner termination, or temporary unavailability of an auxiliary service. The workflow must allow safe resumption without deleting unintended data or duplicating side effects.

### 7.1. Idempotency by Run ID

Each cleanup step should target a defined end state. If data belonging to the run is already gone, the delete step can be considered complete. If a resource has already been released, repeating the lease release must return a safe status. Never reuse an old run ID for a new execution.

Pseudocode example:

```python
def cleanup_run(run_id):
    run = load_run(run_id)
    assert_owned_by_cleanup_service(run)
    assert_run_is_terminal(run)
    assert_no_active_worker_leases(run_id)

    mark_resetting_if_needed(run_id)

    run_cleanup_step(run_id, "database", cleanup_database)
    run_cleanup_step(run_id, "queue", cleanup_run_messages)
    run_cleanup_step(run_id, "cache", cleanup_cache_prefix)
    run_cleanup_step(run_id, "storage", cleanup_storage_prefix)
    run_cleanup_step(run_id, "accounts", release_account_leases)

    verify_run_is_clean(run_id)
    mark_cleaned(run_id)
```

`run_cleanup_step` should record status (`PENDING`, `RUNNING`, `DONE`, or `FAILED`), timestamps, and sanitized error details. On retry, it resumes from incomplete steps while still verifying `DONE` steps where needed.

### 7.2. Cleanup Ledger Across Multiple Systems

When cleanup spans databases, queues, caches, and storage, no single ACID transaction covers everything. Use a cleanup ledger or saga-style workflow to track each step.

| Step | State to persist | Completion condition |
|---|---|---|
| Database | `PENDING/RUNNING/DONE/FAILED` | No records belonging to the run remain in registered tables. |
| Queue/job | `PENDING/RUNNING/DONE/FAILED` | Messages/jobs belonging to the run are processed or revoked. |
| Cache/session | `PENDING/RUNNING/DONE/FAILED` | No keys/sessions belonging to the run remain. |
| Storage | `PENDING/RUNNING/DONE/FAILED` | Temporary prefixes deleted or retained artifacts moved to retention storage. |
| Account lease | `PENDING/RUNNING/DONE/FAILED` | Leases returned, sessions revoked, and accounts restored to clean state. |
| Verification | `PENDING/RUNNING/DONE/FAILED` | Post-reset checks all pass. |

If any step fails, keep the run in `RESETTING` or `CLEANUP_FAILED`, record remaining steps, and retry within bounded limits. Never mark `CLEANED` merely because the cleanup job exited.

### 7.3. Separating Data Cleanup from Evidence Retention

Temporary business data may require immediate deletion after a run, whereas logs, screenshots, traces, and reports must be kept for defect analysis. Both groups need separate policies and owners.

When a run fails, mark strictly the resources needed for investigation as `retained-for-investigation` along with an owner and expiration date. Never hold an entire environment indefinitely; equally, never delete evidence before upload and storage confirmation succeed.

## 8. Example: Resetting run-1842 Without Affecting run-1843

Suppose two pipelines test payments concurrently on one QA database. Run `run-1842` uses schema `test_run_1842`; run `run-1843` uses schema `test_run_1843`. Both have isolated account leases, cache prefixes, and storage prefixes.

Ownership details:

| Resource | Run 1842 | Run 1843 |
|---|---|---|
| Database schema | `test_run_1842` | `test_run_1843` |
| Account lease | `lease-run1842` | `lease-run1843` |
| Cache prefix | `test:run-1842:*` | `test:run-1843:*` |
| Storage prefix | `qa/payments/run-1842/` | `qa/payments/run-1843/` |
| Message correlation | `run-1842` | `run-1843` |

When `run-1842` ends, cleanup confirms the run is terminal, worker leases have expired, and no active jobs remain. Cleanup then drops only schema `test_run_1842`, revokes `lease-run1842`, handles messages correlated with `run-1842`, and deletes that run's cache and storage prefixes.

`run-1843` is still active, so cleanup never touches its schema, accounts, cache keys, messages, or storage prefix. Post-reset checks verify zero leftover records in schema 1842, confirm schema 1843 remains intact, and confirm a read probe against `run-1843` data still succeeds. Cleanup evidence is attached to `run-1842`.

If both runs share a single database schema and are separated only by `test_run_id`, cleanup must filter by run ID across every related table. Never substitute shared table truncation or global sequence resets.

## 9. Detecting and Handling Reset Failures

| Symptom | Possible cause | Remediation |
|---|---|---|
| Another run's data disappears | Cleanup selector missing run ID or owner check. | Stop cleanup, assess impact, restore per procedure, and fix ownership guards. |
| Reset fails mid-way | Auxiliary system timed out or permissions revoked. | Keep cleanup status incomplete, log failing step, and run idempotent retry. |
| Worker writes after cleanup starts | Lease not expired, process still alive, or writer ignores run state. | Block writers with leases/fencing tokens; confirm worker termination before proceeding. |
| Queue retains stale messages | Messages lack run ID or cleanup targeted only main queue. | Add correlation; process retry/dead-letter/delayed queues and verify consumers. |
| Next test sees stale cache/session | Prefix or session store was not cleaned. | Inspect key namespaces, TTLs, and revoke sessions per account lease. |
| Artifacts deleted by mistake | Cleanup used wildcards or unchecked prefixes. | Restrict delete permissions, verify owner/run ID, and separate evidence retention. |
| Derived data persists | Search index/read model has not processed delete events. | Wait on sync condition with timeout and verify index/partition. |
| Account pool reissues dirty account | Account reset incomplete or lease released prematurely. | Quarantine account, reset/verify, then return to pool. |

When overly broad cleanup is detected, prioritize halting the job and preserving evidence. Do not re-run even broader delete commands "just to be sure it's clean."

## 10. Integrating Data Resets into CI/CD

Pipelines should manage seed, execution, collection, and cleanup as distinct stateful stages:

```text
Create unique test run and ownership record
                  |
                  v
Provision isolated data scope and seed fixtures
                  |
                  v
Verify baseline and ownership boundaries
                  |
                  v
Acquire worker leases and execute tests
                  |
                  v
Stop writers and confirm all leases are released
                  |
                  v
Collect and retain required evidence
                  |
                  v
Run scoped, idempotent cleanup steps
                  |
                  v
Verify data and resources are reset
                  |
                  v
Mark run CLEANED or CLEANUP_FAILED
```

### 10.1. Distinguishing Test Teardown from Run Cleanup

Test-case teardown handles short-lived fixtures right after a test, such as deleting a newly created record or closing a browser context. Run-level cleanup handles longer-lived resources such as schemas, tenants, account leases, and storage prefixes. Environment-level cleanup handles expired TTLs or orphaned resources.

These three layers complement one another. Do not rely solely on per-test teardown because processes can be killed before teardown runs. Equally, do not wait for full-environment cleanup to delete test-case data, as that raises cross-interference risk.

### 10.2. Using TTLs and Ownership-Guarded Sweepers

Periodic sweepers can locate expired runs or abandoned cleanups. Before resetting, verify run status, heartbeat/lease, owner, expiration time, and investigation retention state. Provide a dry-run mode listing runs and resources slated for processing.

Never delete from a shared database using a rule like "all data older than 24 hours" without checking ownership. Creation age does not prove data has no active consumer.

### 10.3. Reporting Cleanup Status

Pipeline results should distinguish:

- `CLEANED`: all cleanup and verification steps completed.
- `CLEANUP_FAILED`: incomplete steps or errors requiring attention remain.
- `RETAINED`: some resources intentionally retained for investigation, with owner and expiry.
- `NOT_REQUIRED`: the run created no resources needing reset, and this condition was verified.

Do not fold `CLEANUP_FAILED` into a passing test status. Reports should display test results and cleanup results separately so the team knows whether the environment is ready for the next run.

## 11. Evidence and Tracking Metrics

To trace a reset operation, record:

- Run ID, worker ID, test case ID, and owner.
- Pre-reset run status and lease check results.
- List of in-scope databases/schemas/tables, queues, cache prefixes, storage prefixes, and account leases.
- Expected vs. actual count of records/messages/keys/files processed.
- Cleanup step ID, status, start/end timestamps, and redacted errors.
- Post-reset verification results and retained resources.
- Links to the test run, defects, and preserved evidence.

Useful metrics:

- First-attempt cleanup success rate.
- Cleanup retry count and completion duration.
- Count of resources surviving past TTL.
- Count of cleanups blocked because runs/workers were still active.
- Count of mis-targeted deletions or cross-run data leaks detected.
- Fixture preparation duration and reset duration by strategy.
- Flaky test rate attributable to leftover data or contention.

Never write secrets or personal data into cleanup logs. Use approved IDs and counts to prove processing scope.

## 12. Pre-Flight Checklist Before Enabling Automated Resets

- [ ] Every test run has a unique ID and ownership record.
- [ ] Mutable data is tagged with run ID/worker ID or resides in an isolated partition.
- [ ] Shared baselines are protected against unintended writes or deletions.
- [ ] Runs must reach a terminal state with no active worker leases before resetting.
- [ ] Writers respect run state or fencing tokens to prevent writes during cleanup.
- [ ] Reset strategy covers databases, queues, caches, storage, and external services.
- [ ] SQL cleanup uses scoped filters, parameter binding, and row-count checks.
- [ ] Data relationships are processed in dependency order; shared tables are never truncated.
- [ ] Queues, retry/dead-letter queues, caches, sessions, and derived data are handled.
- [ ] External side effects use sandboxes, idempotency, or appropriate compensation.
- [ ] Cleanup is idempotent, backed by a multi-system ledger, and resumable after errors.
- [ ] Evidence needed for investigation follows a separate retention policy.
- [ ] Dry-run, owner guards, TTLs, and sweepers are verified.
- [ ] Post-reset verification and separate cleanup status reporting are in place.

If a critical condition is unmet, do not enable automated cleanup in shared environments. Start with an isolated run, verify scope in dry-run mode, and confirm other runs' data remains untouched before expanding.

## 13. Maintaining Safety as the Test Suite Grows

When adding tests, authors should declare the data and resources the test creates, updates, or deletes; ownership scope; postconditions; and cleanup behavior. When modifying schemas, queues, caches, or integration flows, update the cleanup ledger and verification steps accordingly.

If test flakiness appears only during parallel execution, inspect leftover data, account leases, delayed messages, cache keys, and storage prefixes before increasing retries. If a reset causes another run to fail, inspect filter conditions, ownership metadata, and cleanup timing relative to active run leases.

Safe data resets do more than give the next run a clean slate. They protect results of active runs, preserve evidence needed for investigation, and tell the team precisely what data was created, processed, or retained. This forms the foundation for running parallel test suites while maintaining reliable, traceable results.
