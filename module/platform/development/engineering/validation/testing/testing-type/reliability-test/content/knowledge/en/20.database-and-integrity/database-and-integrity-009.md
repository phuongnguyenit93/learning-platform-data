# Testing Out-of-Space or Storage Errors During Writes

## Lesson Objectives

In reliability testing (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), a write operation is reliable only when the system behaves properly both under normal storage conditions and when space is exhausted, I/O fails, or storage devices lose write capability. These failures can strike mid-transaction while the database is writing data pages, transaction logs, WAL, indexes, or metadata. If the application confirms success prematurely, ignores write errors, or continues using an indeterminate state, data may be lost, partially written, diverged across tables, or unrecoverable after restart.

This lesson guides how to design and run tests for out-of-space and storage errors during writes. The focus is on identifying storage layers that can exhaust or fail, understanding transaction and durability impacts, creating controlled faults, verifying commit/rollback behavior, checking recoverability, and gathering data integrity evidence against RPO/RTO requirements.

After this lesson, you will be able to:

- Distinguish filesystem block exhaustion, inode exhaustion, quota exhaustion, and device or volume errors.
- Identify write failures across data files, transaction logs/WAL, indexes, temporary files, and metadata.
- Explain the effects of ENOSPC, I/O errors, read-only remounts, fsync failures, and storage timeouts.
- Design safe fault injection scenarios to induce out-of-space or write failures mid-transaction.
- Verify the application does not report success when data is not durably persisted.
- Test transaction atomicity, rollback, WAL recovery, idempotency, and post-restart consistency.
- Evaluate behavior under partial storage failures or high latency spikes.
- Collect evidence on lost data, duplicate data, orphan records, integrity check failures, and recovery times.

## 1. Why Test Storage Failures During Writes?

Databases and applications rely on storage for many artifacts: data pages, indexes, transaction logs, WAL, temporary files, journals, checkpoints, metadata, and configuration files. A single business operation may write to several components before being confirmed complete.

For example, when creating an order, the system may:

1. Write the order record.
2. Write the order line items.
3. Update inventory quantities.
4. Write the transaction log or WAL.
5. Update indexes.
6. Commit the transaction.
7. Emit events via an outbox or message broker.

If storage runs out of space after writing some data pages but before the transaction finishes, the database must ensure the transaction rolls back or recovers per engine semantics. If the transaction log cannot be written, the database may reject commits even if data files still have space. If the application writes a file before recording metadata, a failure in the latter step can leave orphan files. If metadata commits before the file flushes durably, records can point to non-existent content after an incident.

Storage errors can also produce subtle symptoms:

- API returns an error while the transaction actually committed, prompting client retries and duplicate data.
- API returns success while data sits only in buffers or page cache, not durable per durability configuration.
- Database switches to read-only mode or halts writes.
- Transactions hang due to slow I/O, causing connections and locks to pile up.
- One node writes data while replicas or standby nodes miss required logs.
- Backups or checkpoints fail to complete, degrading recoverability.

Testing must verify all three layers: application response, database transaction state, and actual data after system recovery.

## 2. Classifying Storage Limits and Errors

“Disk full” is an umbrella term for several distinct conditions. Each has its own cause and symptoms, so build targeted scenarios instead of randomly filling disk space.

### 2.1 Block Space Exhaustion

The filesystem has no free blocks left to allocate to files. A write operation may receive ENOSPC (No space left on device). This condition can affect data files, WAL, logs, temporary files, or uploads.

Check:

- used and available capacity;
- capacity growth rate over time;
- sizes of temporary files and logs;
- database data area and transaction log area;
- reserved blocks or space restricted to administrative accounts;
- actual volume capacity versus container or cloud-level quotas.

A filesystem still showing a little free space does not mean the database can write. A volume may enforce a quota lower than the filesystem size, or the database may need to allocate a new file larger than remaining free space.

### 2.2 Inode Exhaustion

A filesystem may have free blocks yet lack inodes to create new files or directories. Creating new log files, temporary files, segments, or data files can then fail.

That is why both byte capacity and inode counts must be monitored. A system creating numerous small files or frequent segments can run out of inodes before running out of blocks. Checking `df` or `df -h` alone is insufficient; monitor inode usage and test file creation in authorized environments.

### 2.3 Quota or Container Limit Exhaustion

Quotas can apply per user, project, directory, container, or volume. Write commands can fail even when `df` shows available filesystem space.

In container environments, distinguish:

- filesystem quotas;
- container or pod ephemeral storage limits;
- persistent volume capacity limits;
- storage class or storage service limits;
- cloud account or project quotas;
- log and temporary storage caps.

Tests must target the exact quota layer enforced. Looking only at host capacity can miss workload-level limits.

### 2.4 Device or Volume Failures

Storage can return I/O errors, timeouts, resets, or disconnects. These differ from out-of-space: space may remain available while reliable reading/writing fails.

Examples:

- device returns errors on block writes;
- volume detaches or loses connectivity;
- network path to the storage backend breaks;
- controller or filesystem reports metadata corruption;
- device remounts read-only;
- flush or sync operations fail;
- latency spikes sharply due to backend storage saturation.

I/O errors can impact multiple files and shared services on the same volume simultaneously. Constrain test scope to prevent unintended blast radius.

### 2.5 Storage Latency and Queue Saturation

Storage does not have to return errors immediately. Write latency can climb gradually, I/O queues can fill, or flushes can stall. The database continues accepting requests while commits slow down, locks remain held longer, and connection pools exhaust.

Monitor percentile latencies, queue depth, IOPS, throughput, await time, and pending operations. Monitoring only percentage disk used can completely miss storage performance incidents.

### 2.6 Classification Table

| Condition | Typical Symptoms | Verification Checks |
|---|---|---|
| Block exhaustion | ENOSPC, files fail to grow | Filesystem usage, file growth, write errors |
| Inode exhaustion | Cannot create new files despite free bytes | Inode usage, file/segment creation |
| Quota exhaustion | Writes rejected despite free filesystem space | User/project/container quotas |
| I/O error | EIO, read/write failures, device resets | Kernel/storage logs, operation errors, checksums |
| Read-only remount | Filesystem refuses writes | Mount state, database write failures |
| Storage timeout | Writes/flushes stall past limits | I/O latency, queue depth, timeouts |
| Volume unavailable | Device or mount disappears | Volume health, mount status, recovery behavior |
| Log/WAL full | Cannot continue writing transaction logs | Log usage, checkpoints, commit failures |

## 3. Database Write Layers

To test accurately, understand which components a write traverses. Names and implementation details vary by database engine, though core concepts are similar.

### 3.1 Data Files and Pages

Databases commonly manage data in pages or blocks. When a transaction modifies a record, the database may update pages in memory first and write them to data files via flush or checkpoint schedules.

If data files cannot extend or write pages, the database may fail the transaction, raise an I/O error, or enter a recovery-required state. Never assume all engines handle write failures identically.

### 3.2 Transaction Logs and WAL

Write-ahead logging requires log records to be written in order before corresponding data pages are considered durable. When starting after an incident, the database can use logs to redo or undo changes per engine rules.

If the WAL or transaction log fills up, the database may stop committing new transactions even while data files have ample free space. Some engines retain log segments because replication slots, archiving, or checkpoints have stalled. Therefore, test log area capacity and writability separately.

### 3.3 Journals and Temporary Files

Some engines or storage modes create journals, temporary files, or intermediate files during writes, sorts, index rebuilds, and transactions. If temporary storage fills up, read queries with large sorts or DDL operations can fail even with free space in the data directory.

Scenarios must identify which storage tier each operation uses: data directory, log directory, temporary directory, or a shared filesystem. Failures in temporary storage can break requests without losing committed data, yet can also leave multi-step workflows half-finished.

### 3.4 Indexes and Metadata

Indexes may update inline within transactions or rebuild asynchronously. If an index write fails, the engine must keep database state consistent or prevent committing in a way that corrupts index alignment.

Testing must cover:

- inserts/updates/deletes touching indexes;
- unique constraints;
- creating or rebuilding indexes;
- metadata and catalog updates;
- DDL operations needing temporary files or large space.

Do not inspect only data tables. Queries may read records while indexes or constraints are already corrupted.

## 4. Transaction Atomicity and Durability on Storage Failures

Two properties matter most: atomicity and durability.

- **Atomicity:** a transaction applies completely or does not apply as a committed transaction.
- **Durability:** once the database acknowledges commit per configured guarantee, changes survive incidents within that guarantee.

Storage faults can occur at multiple stages in the transaction lifecycle. Verify outcomes at each stage rather than checking returned errors alone.

### 4.1 Interruption Points in a Transaction

| Fault Point | Expected Outcome to Verify |
|---|---|
| Before writing log | Transaction has not committed; leaves no partial business state |
| During log/WAL write | Commit is not acknowledged if required log cannot be written per policy |
| After log, before data page flush | Recovery replays logs to restore accurate state |
| During data page write | Engine recovers or rolls back without treating corrupt data as valid |
| During index update | Tables, indexes, and constraints are consistent post-recovery |
| While sending commit response | If commit occurred but response was lost, client creates no duplicate impact |
| After confirmed commit | Data persists across restarts per durability configuration |

### 4.2 Commit Response and Indeterminate Outcomes

If the database commits successfully while the connection between database and app drops before the response arrives, the app may not know whether the transaction committed. This parallels a dependency timeout.

Do not automatically retry as a fresh transaction. Use a transaction ID, idempotency key, or business key to look up committed outcomes.

Example:

1. Client sends a create-order request with idempotency key K.
2. Application writes the order and commits.
3. Connection resets before the response reaches the client.
4. Client resends the same key K.
5. Server looks up K's outcome and returns the same order ID without creating a second order.

Tests must simulate response loss post-commit, then verify record counts and side effects.

### 4.3 Configuration-Dependent Durability

Some databases allow configuring log sync or commit levels. Under asynchronous modes, commit responses may return before data flushes to durable media. Actual guarantees must be documented in requirements and tests.

Do not infer durability merely because SQL statements return success. Verify engine config, flush policies, replication acknowledgements, and environment storage guarantees.

## 5. Designing a Safe Test Environment

Storage errors can corrupt data or prevent databases from starting. Run scenarios in isolated, reproducible test environments with clear recovery paths.

Before testing, prepare:

- dedicated test database instance and dataset;
- dedicated test volume or filesystem;
- verified restorable snapshots/backups;
- data carrying IDs and checksums for reconciliation;
- bounded background load;
- metrics and logs stored outside the faulted volume;
- fault-stop and cleanup mechanisms;
- environment owner and stop conditions;
- storage limits and fault durations;
- post-test restart or restore plan.

Never use production volumes or unbacked-up unique data. Never intentionally fill a host's or cluster's shared filesystem. Use dedicated capacity limits or test volumes to isolate blast radius.

### 5.1 Establishing Pre-Fault Baseline

Record initial state:

- filesystem usage and inode usage;
- quotas and volume capacity;
- data/log/temp directory mappings;
- database health and replication status;
- transaction rate and commit latency;
- WAL/log generation rate;
- checkpoint or flush activity;
- record counts, checksums, and business invariants;
- connection pools, threads, and queues;
- latest backup and restore readiness.

Baselines distinguish fault-induced defects from pre-existing issues.

### 5.2 Defining Stop Conditions

Stop the experiment when:

- the database fails to recover per runbook;
- faults spill beyond the designated volume or instance;
- out-of-scope data faces risk;
- fault injectors lose state visibility;
- logs or independent observability channels fail;
- duration or resource thresholds reach limits;
- failures threaten irreproducible data loss.

Record final fault state and verify cleanup. If unsure whether devices or filesystems returned to normal, do not continue testing on the same environment.

## 6. Test Scenarios for Out-of-Space During Writes

Block exhaustion is a foundational scenario, but storage locations must be targeted accurately. Constrain a test volume or apply quotas dedicated to the database process to create controlled exhaustion.

### 6.1 Writing to Data Files

Hypothesis: when the data volume cannot extend or write pages, the database does not confirm unpersisted transactions and preserves integrity after recovery.

Steps:

1. Prepare an identifiable dataset and transactions.
2. Record capacity, transaction, and checksum baselines.
3. Apply stepped write load in the test environment.
4. Reduce available space on the test volume to the target threshold using safe constraints.
5. Run inserts/updates of controlled size and volume.
6. Capture errors across application, database, and OS.
7. Verify failing transactions rolled back completely.
8. Restore free space per runbook.
9. Restart or run recovery per database engine guidance if needed.
10. Reconcile records, indexes, constraints, and checksums post-recovery.

Pass criteria do not require the database to keep writing at all costs. When storage lacks space, cleanly rejecting transactions and preserving existing data is often the correct behavior.

### 6.2 Writing to WAL or Transaction Logs

Hypothesis: if the transaction log area cannot write, the database refuses commits whose logs are not durable; the system identifies the cause and recovers logs safely.

Steps:

1. Locate log/WAL paths and capacity limits.
2. Record log usage, generation rate, checkpoints, and replication/archive status.
3. Generate steady write transaction load.
4. Bring the test log area to its limit or enforce a controlled quota.
5. Keep submitting transactions and note when commits reject or stall.
6. Observe whether the database holds transactions open, halts writes, or reports proper errors.
7. Restore space and resolve the root cause retaining logs per runbook.
8. Verify checkpoints/archiving/replication resume.
9. Verify transactions acknowledged prior to the fault survive restart.
10. Reconcile indeterminate transactions using business IDs.

Pay special attention to logs retained by stalled replicas or archives. Simply adding disk space may only postpone the failure; understand why logs were not reclaimed.

### 6.3 Writing to Temporary Storage

Hypothesis: when temporary storage exhausts during queries or operations needing temp files, the database returns controlled errors without corrupting committed data.

Test cases include:

- large sort or hash join queries;
- index builds needing temporary space;
- data exports or imports;
- batch operations creating intermediate files.

Verify failed queries do not leave lingering locks or open transactions, unrelated tasks stay unaffected, and previously committed data remains intact.

## 7. Inode and Quota Exhaustion Scenarios

### 7.1 Inode Exhaustion

Hypothesis: when new files cannot be created due to inode exhaustion, the application detects failures and never reports success for operations requiring new files or segments.

Scenarios should include:

- creating numerous small files in the test volume;
- attempting to create new log segments or temporary files;
- verifying whether the DB and agents can write to existing files while failing to create new ones;
- verifying proper error classification;
- reclaiming inodes via cleanup procedures;
- verifying the service resumes creating files and committing transactions.

### 7.2 User or Project Quotas

A process can hit quotas even when filesystem space remains. Identify whether quotas apply to user, group, project, container, or volume.

Scenario:

1. Create a test user or workload with a dedicated quota.
2. Verify quota and current usage.
3. Write data close to the limit.
4. Execute writes exceeding the quota.
5. Verify errors and transaction states.
6. Verify other workloads on the same filesystem remain unaffected outside scope.
7. Raise the quota or free space per plan.
8. Verify writes resume and earlier data remains intact.

## 8. I/O Error, Read-Only, and Volume Interruption Scenarios

Device or filesystem failures can be more severe than out-of-space because they impair low-level read/write capabilities and integrity.

### 8.1 Controlled I/O Errors

Hypothesis: when a write encounters an I/O error, the database does not confirm unpersisted data; errors are logged and recovery follows engine mechanics.

Use storage simulators, test devices, or block/network-layer fault injection in an isolated environment. Avoid inducing faults directly on shared physical devices.

Verify:

- whether the database detects write errors;
- whether affected transactions roll back or enter error states;
- whether unrelated transactions can continue;
- whether the engine transitions to a restart/recovery-required state;
- whether kernel or storage logs record matching errors;
- whether post-recovery data holds valid checksums and constraints.

### 8.2 Filesystem Switching to Read-Only

Filesystems may remount read-only after metadata or device errors. Reads may still succeed while all new writes fail.

Verify:

- whether health checks distinguish read-only from healthy;
- whether the application stops accepting writes or returns clear errors;
- whether readiness/liveness reflects actual state;
- whether the system avoids endless retries against a read-only filesystem;
- whether recovery checks mount state and database recovery before reopening traffic.

### 8.3 Volume Detach or Disconnect

With persistent volumes or network storage, volumes can detach, lose routes, or time out. Verify the app and database do not keep writing into a mountpoint directory that no longer backs the intended volume.

One hazard is a missing mount causing writes to land on the underlying root filesystem beneath the mountpoint. Operational design must verify mount identity and readiness before accepting writes. Tests must verify the service detects mismatched or unready volumes.

## 9. Storage Latency and Backpressure

Slow storage can trigger cascading failures even when zero writes return errors. Rising commit latency keeps transactions open longer, holds locks longer, and exhausts connection pools.

Monitor:

- write latency and fsync latency;
- IOPS, throughput, and queue depth;
- I/O await time;
- WAL flush or log sync latency;
- checkpoint duration;
- open transaction counts;
- lock waits and deadlocks;
- connection pool utilization;
- request queues and API p95/p99.

Test procedure:

1. Measure baseline under representative load.
2. Step up write latency across levels.
3. Maintain concurrent read and write load.
4. Confirm commit latency and request latency rise within expected bounds.
5. Verify pools/queues do not grow unbounded.
6. Confirm timeouts do not create duplicate transactions.
7. Lower latency and monitor backlog, checkpoints, and replication lag.
8. Reconcile data once stabilized.

Even if the database keeps returning success, breaching commit latency SLOs still constitutes a test failure under performance/reliability criteria.

## 10. Post-Failure Data Integrity Verification

After every fault, do not verify only that the database process restarted. Verify data and business relationships.

### 10.1 Verifying Transaction Atomicity

Create transactions spanning multiple linked operations. After faults, each transaction must sit in a deterministic state:

- all changes committed;
- all changes uncommitted and rolled back;
- commit outcome unknown and reconciled via transaction/business ID.

Partially persisted state treated as a completed transaction is unacceptable.

### 10.2 Verifying Constraints and Indexes

Post-recovery, run engine-appropriate checks:

- primary keys and unique constraints;
- foreign keys;
- check constraints;
- index consistency or index verification/rebuild per engine guidance;
- record counts and distributions;
- cross-checks between primary tables and secondary tables.

Never run destructive repair commands on test data before preserving evidence. Use restorable copies and engine-supported verification tools.

### 10.3 Verifying Checksums and Business Invariants

Prepare test datasets with IDs, versions, and checksums to compare pre- and post-fault. For business data, verify invariants:

- total monetary amounts of confirmed transactions;
- one outcome per business transaction ID;
- non-negative inventory where policy forbids it;
- line item totals match order headers;
- all references to objects or events are valid;
- pre-fault committed records still exist;
- uncommitted transactions left no external non-DB side effects.

Checksums detect content modifications but do not prove business logic accuracy. Combine structural and business checks.

### 10.4 Verifying Replicas and Log Shipping

If the database uses replicas, check:

- log positions sent and received;
- how far replicas replayed;
- replication lag before, during, and after the fault;
- whether commit acknowledgements require replica confirmation;
- whether failover selects a node holding sufficient confirmed logs;
- whether post-failover data misses any acknowledged transactions.

Actual RPO depends on commit and replication policy. Never conclude zero RPO simply because replicas exist; inspect exact log acknowledgement rules and failover behavior.

## 11. Recovering After a Storage Fault

Recovery procedures must start from the actual state of storage and database. Never reopen traffic merely because capacity increased or a volume reappeared.

Reference sequence:

1. Halt or throttle new writes per runbook.
2. Verify the fault is cleared: capacity, inodes, quotas, mount state, and device health.
3. Inspect kernel/storage errors and confirm exact volume identity.
4. Inspect database and log/WAL state.
5. Perform crash recovery or restart per engine guidance.
6. Verify database consistency and replication state.
7. Look up indeterminate transactions via business IDs or idempotency keys.
8. Verify constraints, indexes, checksums, and business invariants.
9. Verify backups and log archives remain viable.
10. Run lightweight read/write smoke tests in a controlled setting.
11. Gradually reopen traffic while watching commit latency, error rates, queues, and SLIs.
12. Record when the service reaches normal operating state.

If the database reports corruption or requires restore, follow engine-supported runbooks and tools. Never manually delete WAL files, transaction logs, or data files to free space; doing so can render the database unrecoverable.

### 11.1 Reconciling Indeterminate Transactions

A transaction may have committed while its response was lost. Compile a list of indeterminate operations and look them up by business keys.

For each operation:

- identify request ID and idempotency key;
- check whether the record exists;
- check related side effects;
- identify commit sequence or transaction reference if available;
- decide to finalize, safely retry, or route to manual review.

Do not blindly retry payments, transfers, inventory holds, or unique resource creations.

### 11.2 RPO and RTO

RPO defines maximum permissible data loss. RTO defines maximum time to restore service per agreed criteria.

In storage fault tests, measure:

- when the fault starts;
- when the database stops accepting writes or detects errors;
- last acknowledged transaction;
- actual recovery point;
- time to detect and fix storage;
- time for database recovery or restore;
- when reconciliation finishes;
- when business journeys return to SLO.

RTO is not merely process startup time. Include data verification and safe traffic resumption. RPO is not merely backup timestamps; pinpoint the last fully recovered transaction.

## 12. Comprehensive Test Scenario Matrix

The matrix below helps select representative cases across storage tiers.

| Scenario | Fault | Expected Outcome to Verify |
|---|---|---|
| Data volume block exhaustion | Restrict data file write capacity | Transactions fail/roll back properly; committed data stays intact |
| WAL volume block exhaustion | Restrict log area capacity | Unprotected commits refused; recovery clean |
| Inode exhaustion | Prevent creating segment or temp files | Errors detected, never reported successful |
| Quota exhaustion | Workload hits dedicated quota | Caller gets clear error; out-of-scope workloads unaffected |
| Temp storage full | Sort/index queries need temp files | Queries fail safely; other transactions undamaged |
| I/O error | Block writes return errors | Engine detects and recovers per policy |
| Read-only remount | Filesystem switches read-only | Readiness/write paths reflect state accurately |
| Volume detach | Disconnect test volume | Service stops writes safely without writing to wrong filesystem |
| Storage latency | Increase fsync/write latency | Timeouts, pools, and backpressure controlled |
| Lost response post-commit | Drop response after commit | Retries create no duplicate transactions |
| Restart after fault | Restart database | WAL recovery, indexes, and constraints consistent |
| Replica failover | Storage failure on primary | Promoted node holds sufficient logs per RPO |

Every scenario must state target, scope, duration, background load, stop conditions, cleanup, and evidence. Do not combine multiple faults in one run before isolating individual causes.

## 13. Practical Example: Writing Orders When WAL Runs Out of Space

Suppose an Order service writes orders and line items in a single transaction. The database places data files and WAL on two separate volumes.

**Hypothesis:** when the WAL volume runs out of space, the database rejects commits it cannot guarantee; the application does not report orders successful; pre-fault committed transactions survive recovery.

**Preparation:**

- Provision a test database and dedicated dataset.
- Record transaction IDs, order counts, checksums, and baseline WAL usage.
- Verify backups/restores work.
- Enable metrics for commit latency, WAL usage, checkpoints, and replication lag.
- Generate rate-limited order load.
- Prepare runbook steps to reclaim space.

**Execution:**

1. Submit a batch of normal transactions and verify commits.
2. Drive the WAL volume to its limit in a controlled way.
3. Keep submitting transactions with unique business IDs.
4. Record when the database can no longer write logs.
5. Verify the API never returns success for uncommitted transactions.
6. Verify open transactions are handled and resources released.
7. Verify reads and unaffected components behave per design.
8. Restore free space and resolve why logs were retained.
9. Run recovery or restart per engine guidance.
10. Reconcile business IDs before, during, and after the fault.

**Pass Criteria:**

- All transactions confirmed committed before the fault still exist.
- Uncommitted transactions leave no partial changes treated as complete.
- Indeterminate outcomes are queried by business ID without creating duplicates.
- Database resumes writing after storage recovers.
- WAL/checkpoints/replication continue advancing.
- Indexes, constraints, and business invariants remain valid.
- Observed RPO/RTO stays within agreed limits.

If the database still errors after space is freed, do not immediately mark the test failed. Checkpoints, archiving, restarts, or storage state handling per runbook may be required. Record exact recovery steps and the duration of each step.

## 14. Observability and Evidence

A storage fault test report should let readers reconstruct states before, during, and after the incident.

### 14.1 Storage-Layer Evidence

- volume ID, filesystem, and mount point;
- block usage, inode usage, and quotas;
- timestamp when thresholds were hit;
- IOPS, throughput, latency, and queue depth;
- read-only status or volume health;
- OS or storage-backend I/O errors;
- fault start, end, and cleanup timestamps.

### 14.2 Database-Layer Evidence

- engine/version and relevant durability settings;
- data/log/temp directories;
- transaction log/WAL positions;
- commit successes/failures and error codes;
- checkpoint, flush, and recovery logs;
- connection, lock, and transaction states;
- replication positions and lag;
- post-recovery constraint/index checks.

### 14.3 Application-Layer Evidence

- request IDs, business transaction IDs, and idempotency key references;
- response statuses and business statuses;
- submit, commit, timeout, and response timestamps;
- retry counts;
- UNKNOWN or reconciliation-pending operations;
- related side effects;
- SLIs/SLOs and recovery times.

Never store secrets or sensitive payloads in reports. Use references and redacted data.

### 14.4 Timeline Template

| Milestone | Event | Evidence |
|---|---|---|
| T0 | Baseline | Storage capacity, inodes, DB health, transaction counts |
| T1 | Fault begins | Fault ID, volume, quota, and scope |
| T2 | Storage hits limit | ENOSPC/quota/I/O metrics and system logs |
| T3 | Write transactions fail | DB errors, app responses, transaction IDs |
| T4 | Writes halted or throttled | Readiness, queues, and connection states |
| T5 | Storage cleanup | Verified capacity/mount/health |
| T6 | Database recovery | WAL replay, checkpoints, and recovery logs |
| T7 | Reconciliation | Record counts, checksums, constraints, and business invariants |
| T8 | Service resumed | Smoke tests, SLIs/SLOs, and RTO/RPO |

## 15. Common Pitfalls

- **Monitoring only byte capacity:** misses inodes, quotas, or ephemeral storage limits. Monitor the exact enforced layer.
- **Testing only the data volume:** WAL, temp, indexes, or logs may exhaust first. Map every write path.
- **Treating API errors as transaction rollbacks:** commits may have occurred before responses dropped. Look up by transaction ID.
- **Assuming HTTP 2xx proves durability:** check actual commit semantics and flush configs.
- **Freeing space by deleting WAL/logs:** can destroy recoverability. Follow database engine runbooks.
- **Continuing retries when storage fails:** grows queues and holds connections. Halt or apply backpressure per policy.
- **Checking only database process startup:** data, indexes, or replicas may still be inconsistent. Run integrity checks.
- **Ignoring temporary storage:** queries or index builds can fail even with free space in data directories. Monitor temp paths separately.
- **Not verifying mount identity:** applications may write to a different filesystem when volumes detach. Verify volumes before accepting writes.
- **Ignoring non-database side effects:** transactions may have emitted events or called external services before storage failed. Reconcile outboxes and external references.
- **Reopening traffic immediately after space is freed:** the database may still be recovering or draining log backlogs. Wait for consistency and readiness checks.
- **Measuring RTO only until process startup:** include reconciliation and business service resumption. Measure until SLIs recover.

## 16. Completion Checklist

Before concluding the system handles out-of-space or storage errors properly during writes, confirm:

- [ ] Data, WAL/transaction logs, indexes, temp, journals, and metadata are mapped.
- [ ] Block exhaustion, inode exhaustion, quotas, I/O errors, read-only, and storage latency are distinguished.
- [ ] Faults are induced only on isolated volumes or test environments.
- [ ] Baselines cover capacity, inodes, quotas, transactions, and checksums.
- [ ] Errors were tested at multiple points in the transaction lifecycle.
- [ ] Application never reports success when commits are unverified.
- [ ] Committed transactions persist across restarts per durability configuration.
- [ ] Uncommitted transactions roll back or enter clear reconciliation states.
- [ ] Retries create no duplicate data or side effects.
- [ ] Constraints, indexes, checksums, and business invariants hold post-recovery.
- [ ] Replicas, WAL/archives, and checkpoints continue advancing.
- [ ] Storage identity, mount state, and write permissions are verified before reopening traffic.
- [ ] SLIs/SLOs, RPO, and RTO are measured until journeys serve normally.
- [ ] Reports document fault IDs, timelines, errors, verification results, and residual limitations.

## Conclusion

Out-of-space or storage errors during writes affect data files, transaction logs, temporary files, and metadata in different ways. Testing must inject controlled faults at the right storage layer, verify transaction atomicity and durability, distinguish pre-commit errors from post-commit response loss, and inspect data post-recovery. Combining storage, database, and application observability with business reconciliation enables teams to prove the system rejects writes safely, preserves acknowledged data, and recovers within RPO/RTO bounds.
