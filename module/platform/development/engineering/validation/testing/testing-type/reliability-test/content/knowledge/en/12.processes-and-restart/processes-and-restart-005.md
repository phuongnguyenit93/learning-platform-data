# Recovering Incomplete Data After Startup

A process can stop while handling requests, writing files, updating databases, or passing messages through queues. After restarting, the application must determine which tasks have completed, which have not started, and which have indeterminate outcomes. Skipping this step can cause the system to lose confirmed data, duplicate a side effect, or read a half-written file as if it were complete.

Post-restart recovery is part of reliability, not merely the act of bringing the process back to a running state. Tests must prove that data and operation states return to valid states before accepting normal traffic. Recovery time must be measured, invariants verified, and evidence preserved to distinguish safe replay from duplicate processing or data loss.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, within the scope of processes and restarts. Content focuses on incomplete data after startup, checkpoints, journals, transaction boundaries, operation identity, replay, reconciliation, and evidence against SLIs/SLOs and RTO/RPO.

## 1. Why Restarts Create Incomplete State

An operation typically passes through multiple steps: receiving a request, validating input, writing state, calling dependencies, committing side effects, and returning a response. A process can stop between any two steps. A restart does not tell you whether the final step actually committed.

For example, a service receives an order creation request:

1. Receive request and generate `operation_id`.
2. Write `PENDING` state.
3. Call Inventory to reserve stock.
4. Record reservation ID and transition order to `CONFIRMED`.
5. Emit `OrderCreated` event.
6. Return success response.

If the process dies after step 3, Inventory may have created a reservation while the service has not saved the reservation ID. If the process dies after step 4 but before step 5, the order is confirmed yet the event has not been emitted. If the process dies after step 5 but before the response, the caller may retry even though the operation completed.

These are distinct states requiring corresponding recovery policies. You cannot resolve them all by rerunning every request or deleting every `PENDING` record.

## 2. Distinguishing Graceful Shutdown, Process Crash, and Host Crash

Different termination types create different failure windows:

| Stop Type | What May Happen | What to Verify |
|---|---|---|
| Graceful shutdown | Process receives signal, stops accepting new work, and has time to finish/flush | Shutdown hooks, drain timeout, commit, and ordered resource closure |
| Forced process termination | Process is killed before cleanup completes | Journal/checkpoint is sufficient for recovery without relying on cleanup hooks |
| Runtime/JVM crash | Process stops abruptly due to runtime/native error | Transaction rollback/replay and file/state integrity |
| Container restart | Container is replaced; volumes may persist or be recreated per config | Persistent volumes, ephemeral data, and startup ordering |
| Host/node restart | Process and OS stop together; cached/buffered data may be lost | Storage durability, filesystem recovery, and database recovery |
| Power/storage failure | Writes not reaching durability boundary may be lost or device errors occur | RPO, integrity checks, replica/backup recovery, and reconciliation |

A process crash is not equivalent to a power loss. OS page caches or storage controllers may keep working after a process dies. Conversely, host/power failures can lose data not flushed per the durability contract. Tests must state the exact failure mode instead of referring to everything generically as "restart."

Graceful shutdown is an optimization that reduces incomplete work. Correctness must never depend solely on shutdown hooks because forced termination, host failure, or timeouts can prevent hooks from finishing.

## 3. Identifying Authoritative Data Sources

Before designing recovery, determine which source is authoritative for each kind of state:

- Database transactions/rows are authoritative for business state.
- Write-ahead logs (WAL), redo logs, or transaction logs support engine-managed database recovery.
- Durable queues/outboxes are authoritative for undelivered work.
- Consumer offsets/checkpoints represent read progress per broker semantics.
- File manifests and checksums define complete usable files.
- Object store versions or metadata records identify published artifacts.
- Operation ledgers record intent, status, and idempotency keys.

Do not use caches or temporary files as authoritative sources if they can be regenerated. Never read/modify a database's internal WAL directly with application logic; the database engine must manage its own recovery logs. Applications must persist operation state and invoke database APIs/transactions per contract.

For each data item, document:

1. Who creates it and who owns it?
2. When is it considered durable?
3. Where is the commit boundary?
4. From where can it be replayed?
5. Is there an ID to detect duplicates?
6. Which source is used for post-restart reconciliation?

## 4. State Model for Multi-Step Long Operations

A multi-step operation should maintain durable state rather than relying solely on variables held in process memory.

Example state machine:

```text
PENDING
   |
   v
IN_PROGRESS -----> COMPLETED
   |
   +-------------> RETRYABLE
   |
   +-------------> FAILED_FINAL
   |
   +-------------> REQUIRES_RECONCILIATION
```

Meanings:

- `PENDING`: intent recorded, side effects not started.
- `IN_PROGRESS`: worker claimed processing rights; operation may be mid-way through steps.
- `COMPLETED`: side effects and completion state committed per contract.
- `RETRYABLE`: evidence shows operation is incomplete and can be retried.
- `FAILED_FINAL`: business/technical error that cannot be auto-retried.
- `REQUIRES_RECONCILIATION`: external outcome is unclear; lookup required before replay.

State transitions must be conditional and versioned to prevent two workers from updating concurrently. For example, using compare-and-set or optimistic concurrency:

```sql
UPDATE operations
SET state = 'IN_PROGRESS', version = version + 1,
    owner_id = :worker_id
WHERE operation_id = :operation_id
  AND state IN ('PENDING', 'RETRYABLE')
  AND version = :expected_version;
```

A worker proceeds only when exactly one record updates successfully. Leases/timeouts are needed to reclaim abandoned operations when a worker dies, but leases do not replace idempotency or fencing if an old worker can resume running.

## 5. Checkpoints and Journals

Checkpoints record completed progress at a recoverable point. Journals record intents/state-changing events in sequence so operations can be replayed or unfinished ones identified.

### 5.1. Checkpoints

Checkpoints are useful for long jobs, stream processors, or large batches. They may contain:

- Processed input offset/sequence.
- Partition/shard being processed.
- State snapshot version.
- Operations committed up to the checkpoint.
- Schema/version of the checkpoint data.
- Checksum and creation timestamp.

A checkpoint must be written after the side effects it represents have reached the durability boundary. If a checkpoint commits before side effects, restarts may skip unprocessed data. If side effects commit before the checkpoint, restarts may replay and require idempotency.

### 5.2. Journals/WAL

A journal can persist intents or events before applying state. On restart, recovery reads the journal, identifies complete records, replays valid records, and skips or handles uncommitted records separately per protocol.

A journal record typically needs:

- Monotonically increasing sequence within a defined scope.
- Unique operation/event ID.
- Record type and schema version.
- Payload or reference to a durable payload.
- Length/checksum to detect partially written records.
- Commit marker or transaction status per protocol.
- Timestamp/causation/correlation metadata.

Do not reinvent a WAL for a database that already has transaction logs. Application journals should manage only operation/application state not covered by the database engine.

## 6. Temporary Files, Atomic Publish, and Partial Files

Applications often write files via: create temporary file, write contents, flush/sync per durability requirements, verify checksum, then publish via rename or metadata update. Un-published temporary files must not be treated by consumers as complete artifacts.

A conceptual pattern:

```text
1. Create unique temporary file in target filesystem.
2. Write content and metadata.
3. Flush/force according to durability contract.
4. Verify length/checksum/schema.
5. Atomically publish the file or commit its manifest.
6. Persist directory/metadata changes as required by platform.
7. Mark operation COMPLETED in the authoritative store.
```

Atomic rename typically provides desired filename semantics only within the same filesystem and depends on the platform. It does not automatically guarantee data survives power loss. In Java, `FileChannel.force(...)` can request writing content/metadata to storage per provider semantics, though final behavior still depends on filesystem, OS, and storage backend. Rely on the actual environment's durability contract.

After restart, classify files:

- Published files with valid manifests/checksums.
- Incomplete temporary files.
- Files fully written but not yet published.
- Files published whose operation metadata has not updated.
- Missing files or files with invalid checksums.

Cleanup may delete temporary files only after confirming the owner/operation is no longer valid and the file is unreferenced. Never delete files solely by age if valid jobs can run longer than that threshold.

## 7. Transaction Boundaries and External Side Effects

Database transactions guarantee atomicity for changes within the same database. They do not automatically encompass HTTP calls, emails, payment gateways, brokers, or object storage.

Example operation:

1. Insert order into database.
2. Call payment provider.
3. Save payment reference in database.
4. Publish event.

If the process dies after step 2, payment may have succeeded while the database lacks the reference. Recovery must not blindly invoke payment again as a new request. Use a stable idempotency key, query the provider by key/reference, and transition the operation to `REQUIRES_RECONCILIATION` when outcomes are undetermined.

Common patterns:

- **Transactional outbox:** commit business state and event intent in the same transaction; relay publishes later.
- **Inbox/deduplication:** consumer records processed event IDs in the same transaction as internal side effects.
- **Idempotency key:** repeated calls with the same logical operation yield the same business result.
- **Saga/compensation:** handle sequences of external side effects outside transactions with compensating actions when needed.
- **Reconciliation job:** cross-check authoritative sources against providers/brokers to resolve unknown states.

Never claim exactly-once solely because a broker has transactions or an idempotent producer. Correctness boundaries must cover everywhere side effects commit.

## 8. Queue Offsets and Post-Restart Replay

For consumers, ordering between side effects and offsets/ACKs dictates risk:

- Commit offset before side effect: crash after commit can lose processing.
- Commit side effect before offset: crash before offset commit can cause redelivery.
- Transactional processing: can combine output and offset in a transaction if the broker supports it within that scope.
- External database side effects: require idempotency, inbox/outbox, or appropriate coordination.

Checkpoints/offsets should advance only once the operation reaches its defined commit boundary. On restart, consumers must know which offset is safe to resume from, which records can replay, and how to deduplicate redeliveries.

For partitioned queues, store offsets per partition. Never use a single global counter if ordering is guaranteed only within each partition. If rebalancing, leases, or ownership changes occur, old workers must be fenced so they cannot commit progress after losing rights.

## 9. Classifying Incomplete Work at Startup

Startup recovery should scan and classify states per protocol rather than automatically retrying every record not marked `COMPLETED`.

| Detected State | Question | Recovery Action |
|---|---|---|
| `PENDING` | Has the operation been claimed yet? | Claim via atomic transition then start |
| `IN_PROGRESS` with valid lease | Is the old worker still valid? | Wait/observe or verify owner; do not run concurrently |
| `IN_PROGRESS` with expired lease | Did the old worker die or just lose connectivity? | Reclaim with fencing, then verify side effects before replay |
| `RETRYABLE` | Is the previous error still transient? | Retry per budget/backoff using same operation ID |
| `REQUIRES_RECONCILIATION` | May external side effects have occurred? | Query external source via idempotency/reference before acting |
| `COMPLETED` | Are results and artifacts valid? | Preserve; run consistency checks if scenario requires |
| Corrupt/unknown schema | Can the record be read safely? | Quarantine, preserve evidence, and escalate per runbook |

Do not treat `IN_PROGRESS` as proof that the operation had no side effects. The process may have died after the provider committed but before updating local state.

## 10. Startup Recovery Gates Before Traffic Admission

If a service accepts normal requests before recovery finishes, new requests can race with replays and corrupt data. Define readiness gates based on genuinely required conditions.

A startup sequence might include:

1. Load config, schemas, and dependency identities.
2. Open authoritative data sources and verify version/compatibility.
3. Acquire recovery ownership/lease if only one instance may run recovery.
4. Read journals/checkpoints and verify checksums/sequences.
5. Classify incomplete operations.
6. Replay certainly safe parts; route unknown items to reconciliation.
7. Verify invariants and new checkpoints.
8. Restore consumers/workers per partition ownership.
9. Assess dependency capacity and backlogs.
10. Open readiness for traffic at the permitted serving level.

Not every service must block all traffic during recovery. Read-only endpoints or independent journeys may be allowed, provided readiness predicates and available data are stated clearly. Health liveness merely shows the process is running; readiness must indicate the service can handle advertised request classes.

## 11. Preventing Concurrent Replay Across Multiple Instances

In multi-replica environments, multiple instances may start simultaneously and observe the same unfinished operations. If both replay, side effects may duplicate.

Controls:

- Atomic claim/compare-and-set on operation records.
- Bounded leases with owner identity.
- Monotonically increasing fencing tokens/generations to block old workers.
- Partition ownership or consumer group coordination.
- Unique constraints/idempotency records where side effects commit.
- Recovery coordinator with explicit quorum/leader semantics if needed.

Leases only reclaim ownership when workers go silent. If an old worker resumes after lease expiration, fencing or resource-side validation must prevent further writes. Never rely on local clocks or an in-memory flag to decide ownership in distributed systems.

## 12. Safe Replay and Idempotency

Replay means re-executing a portion of work from a journal, queue, or checkpoint. Replay is safe when repeating the same logical operation creates no new side effects outside the contract.

A replayable operation needs:

- Stable operation/event ID.
- Idempotency key preserved across restarts and retries.
- Side effects backed by durable deduplication or transaction boundaries.
- Replay ordering defined per partition/aggregate/version if needed.
- Retry budgets and backoff.
- Handling for poison records or incompatible schemas.
- Evidence showing how many times the operation replayed and the final outcome.

Conceptual pseudo-code:

```text
recover(operation):
    state = load_authoritative_state(operation.id)

    if state == COMPLETED:
        return state.result

    if state == REQUIRES_RECONCILIATION:
        result = query_external_system(operation.idempotency_key)
        if result.is_committed:
            persist_completed(result.reference)
            return result
        if result.is_unknown:
            keep_for_manual_or_delayed_reconciliation()
            return UNKNOWN

    claim = acquire_with_fencing(operation.id)
    if not claim.acquired:
        return OWNED_BY_ANOTHER_WORKER

    result = execute_idempotently(operation)
    persist_result_and_completed_state(result)
    return result
```

This is a conceptual model. Claiming, side effects, and persisting `COMPLETED` require appropriate transactions/atomicity for participating systems; you cannot assume multiple external systems share one transaction.

## 13. Incomplete Records, Corruption, and Poison Data

Not every incomplete record can be replayed. Some records may be truncated, fail checksums, have incompatible schemas, or hold corrupted payloads.

Recovery must distinguish:

- **Incomplete tail:** trailing journal entry partially written in a format supporting detection; can be ignored/truncated per recovery protocol.
- **Corrupt committed record:** record marked committed yet failing checksum/format; must halt or quarantine due to potential data loss.
- **Unknown schema version:** valid record that the current application does not understand; needs migration/compatibility handlers.
- **Poison operation:** the same operation consistently fails due to data or logic; infinite retries will not help.
- **Missing referenced artifact:** metadata points to a file/object that no longer exists.

Never silently delete broken records just to make startup succeed. Preserve evidence, quarantine records per policy, raise alerts, and determine whether the operation can be recovered manually.

## 14. Ordering and Dependencies During Recovery

An operation may depend on data or events created earlier. Replaying out of order can create invalid state.

Principles:

- Preserve ordering within partitions/aggregates if required by contract.
- Do not replay consumer events before compatible schemas/migrations.
- Recover authoritative data sources before dependent projections/caches.
- Never emit `COMPLETED` events before side effects commit.
- Rebuild read models from explicit sequences/checkpoints.
- Write new versions/checkpoints after replay completes.
- For external dependencies, verify endpoints and idempotency semantics before replaying.

If parallel processing is possible, shard by independent keys/partitions and measure contention. Never arbitrarily parallelize operations with ordering relationships.

## 15. Fault Injection Matrix for Process Restarts

Tests must induce stops at different points in the operation lifecycle. Use dedicated test processes/containers, reproducible data, and verified fault injectors.

| Stop Point | Possible Remaining State | Expected Behavior After Restart |
|---|---|---|
| After receiving request, before writing intent | No durable operation yet | Caller can retry; no side effects |
| After writing `PENDING` | Intent exists, no side effects | Recovery claims and starts exactly once |
| After claiming `IN_PROGRESS` | Ownership may still hold lease | Lease/fencing allows safe reclamation |
| After calling dependency, before saving response | External outcome unknown | Query via idempotency key before replay |
| After database commit, before publishing event | Business state committed, event intent may be unpublished | Outbox relay continues publishing |
| After publish, before marking outbox sent | Event may have been received by broker | Retry with stable event ID; consumer deduplicates |
| After file write, before flush/force | File may not be durable | File not considered complete; recover per manifest/checksum |
| After flush, before atomic publish | File complete but not visible per protocol | Recovery can verify and safely republish |
| After publish, before updating metadata | File exists while metadata is un-updated | Reconcile file/manifest and operation record |
| After side effect, before consumer ACK/offset | Message may redeliver | Idempotent side effects or deduplication |
| After ACK/offset, before side effect | Processing may be lost | Test must catch ordering contract violation |
| During replay | Partial operations completed | Replay continues without repeating side effects |

Faults must be confirmed via process exit/container events, injector logs, and timestamps. If a signal is sent but the process does not stop, the test does not prove crash recovery.

## 16. Measuring Recovery Time and Backlogs

Recovery time should be broken into milestones:

- `time_to_process_started`: new process begins.
- `time_to_data_source_ready`: authoritative data source is reachable.
- `time_to_recovery_scan_complete`: journal/operation state scan completes.
- `time_to_replay_complete`: safe replay completes.
- `time_to_reconciliation_complete`: unknown states resolved per policy.
- `time_to_service_ready`: readiness predicate satisfied.
- `time_to_sli_restore`: user journeys return to stable SLOs.

Do not use process start time as RTO if the service is not yet ready. RTO needs start and end predicates aligned with the business contract. RPO is assessed from acknowledged operations/writes and the recoverable data point, not merely by counting records read after restart.

With backlog ($B$), recovery processing rate $\mu$, and new work arrival rate $\lambda$, if $\mu > \lambda$, approximate drain time is:

\[
T_{drain} \approx \frac{B}{\mu - \lambda}
\]

This is a simple approximation; partition skew, payload sizes, retries, dependency capacity, and contention can alter actual times substantially. If recovery throughput does not exceed arrival rate, the backlog will not shrink sustainably.

## 17. Metrics and Evidence to Collect

### 17.1. Operation/Recovery Metrics

- Counts by state: pending, in-progress, retryable, completed, reconciliation, failed.
- Operations claimed, replayed, retried, deduplicated, and dead-lettered.
- Recovery scan duration and replay throughput.
- Lease expirations, fencing rejections, and ownership conflicts.
- Checkpoints/offsets before and after restart.
- Journal sequences, incomplete tails, and checksum failures.
- Backlog depth, oldest age, and drain rate.

### 17.2. Service/Dependency SLIs

- Request success/error/timeout and p95/p99.
- Time to readiness and time to SLO restoration.
- Dependency reconnect/connection pool wait.
- Consumer lag, event delivery, and side-effect completion.
- Missing/duplicate operations and invariant violations.
- RTO/RPO against defined predicates.

### 17.3. Artifacts

Each run should carry `test_run_id`, `fault_id`, `operation_id`, `event_id`, `checkpoint_id`, and `instance_id` to correlate:

- Application startup/recovery logs.
- Process/container termination events.
- Journal/checkpoint manifests and checksums.
- Database transaction/commit evidence.
- Queue publish/consumer offset evidence.
- Operation ledger before/after recovery.
- Metrics, traces, and timelines.
- Reconciliation report and final status.

Do not log secrets or full sensitive payloads into artifacts. Use IDs, checksums, redacted metadata, and properly scoped references. Store artifacts in storage independent of the volume under test.

## 18. SLIs/SLOs and Correctness Criteria

Relevant SLIs:

| SLI | How Measured | What It Proves |
|---|---|---|
| Recovery readiness time | From restart to readiness predicate | Service ready to receive advertised traffic |
| Business SLI restoration | From fault until success/latency meets SLO | User journey recovered |
| Replay throughput | Valid operations completed per second | Recovery path capacity |
| Backlog oldest age | Age of oldest pending operation/message | Accumulated work handled in time |
| Incomplete operation resolution | Fraction of unfinished operations classified and resolved | Recovery scan covers incomplete data |
| Duplicate side-effect rate | Logical operations producing multiple side effects | Effectiveness of idempotency/deduplication |
| Acknowledged data survival | Acknowledged operations surviving restart | Durability per contract |
| Reconciliation mismatch | Missing, duplicate, corrupt, or conflicting states | Final data correctness |

SLOs must specify denominators, time windows, operation classes, and exclusions. Illustrative example: 100% of acknowledged operations preserved per durability contract; zero duplicate side effects; 99% of safe backlog drained within approved deadline; business SLIs return to target within RTO. Actual values must derive from service requirements.

Do not collapse correctness into an average success rate. Losing even one operation may be rare yet violate mandatory invariants.

## 19. Practical Example: Handling Interrupted File Uploads

A service accepts large file uploads, writes to staging object storage, and updates metadata in the database. The process may be killed mid-upload or after writing the object but before metadata transitions to `COMPLETED`.

**Operation design:** create a stable `upload_id`; persist `PENDING` state; write object to a dedicated staging key; store checksum, size, and schema; verify object; publish object/manifest per protocol; finally update metadata to `COMPLETED`.

**Hypothesis:** after restart, incomplete uploads must not appear as complete files; committed uploads remain preserved; staging objects can be resumed or cleaned up per ownership; retries with the same `upload_id` create no duplicate business files.

**Fault scenarios:**

1. Kill process after creating the operation record but before writing the object.
2. Restart and verify the operation resumes or is marked retryable.
3. Rerun and kill after writing part of the object.
4. Restart, verify checksum/size fail so the object is not published.
5. Rerun and kill after complete object write but before updating metadata.
6. Restart, reconcile object/manifest, then complete metadata without re-uploading.
7. Kill after metadata completes but before client response.
8. Retry with the same upload ID and verify the response returns the same completed object.

**Evidence:** operation ledger, object versions, checksums, metadata state, process events, requests/responses, and reconciliation report. PASS when ACK/COMPLETED files exist intact, incomplete files are unpublished, no duplicates exist, and SLIs/RTO meet targets.

## 20. Restart Recovery Test Plan Template

```yaml
restart_recovery_experiment:
  experiment_id: upload-restart-recovery-01
  scope:
    environment: isolated_test
    service: approved_test_service
    operation_type: file_upload
  contract:
    durable_ack_point: approved_commit_boundary
    rto_target: approved_duration
    rpo_target: approved_loss_window
    invariants:
      - completed_upload_has_valid_object_and_metadata
      - incomplete_upload_is_not_published
      - no_duplicate_logical_upload
  state_model:
    states:
      - PENDING
      - IN_PROGRESS
      - RETRYABLE
      - REQUIRES_RECONCILIATION
      - COMPLETED
      - FAILED_FINAL
    operation_identity: stable_upload_id
  recovery:
    startup_gate: validate_journal_and_reconcile_before_full_readiness
    ownership: lease_with_fencing_or_atomic_claim
    replay: idempotent_by_operation_id
    corrupt_record_policy: quarantine_and_preserve_evidence
  workload:
    model: open_loop
    offered_rate: approved_rate
    continue_during_recovery: approved_setting
  faults:
    - after_intent_commit
    - during_partial_write
    - after_data_flush_before_publish
    - after_publish_before_metadata_commit
    - after_completion_before_client_response
  measurements:
    - recovery_scan_duration
    - replay_throughput
    - time_to_service_ready
    - time_to_sli_restore
    - backlog_oldest_age_and_drain
    - acknowledged_operation_survival
    - missing_duplicate_corrupt_record_count
  acceptance:
    all_acknowledged_operations_preserved: true
    incomplete_data_not_published: true
    no_duplicate_side_effect: true
    rto_rpo_within_target: true
  stop_conditions:
    - out_of_scope_data_impact
    - integrity_violation
    - multiple_unfenced_recovery_owners
    - evidence_collection_failure
```

`approved_*` values are placeholders that must be replaced with actual contracts and limits. The template is not a default production configuration.

## 21. PASS, FAIL, and INCONCLUSIVE

**PASS** when:

- Failure mode and process stop points are verified.
- Recovery accurately identifies operation state and authoritative data sources.
- ACK/COMPLETED operations are preserved per contract.
- Incomplete operations replay or enter reconciliation safely.
- No duplicate side effects, data loss, or partial files published as complete.
- Recovery ownership does not permit dual writers; old workers are fenced upon losing rights.
- Readiness opens strictly per defined predicates.
- SLIs/SLOs, RTO/RPO, backlogs, and final invariants pass.
- Artifacts suffice to trace faults, state transitions, and reconciliation.

**FAIL** when:

- Acknowledged operations are lost after restart beyond the durability contract.
- Replay creates duplicate side effects or skips incomplete operations.
- Checkpoints/offsets advance past commit boundaries and lose work.
- Partial files/records are marked completed.
- Two instances recover the same operation without idempotency/fencing.
- Startup admits traffic before required data is ready.
- Recovery exceeds RTO or data loss exceeds RPO.
- Final invariants fail.

**INCONCLUSIVE** when:

- Fault injector fails to stop the right process/failure window.
- No operation ledger or authoritative source exists to verify outcomes.
- Journal/checkpoint artifacts are missing due to collector failure.
- Workload fails to meet targets or the environment drifts out of control.
- Uncommitted operations cannot be distinguished from committed external side effects.

Never conclude PASS solely because the process starts successfully or health checks are green. Prove that unfinished data is classified, replayed/reconciled properly, and the service returns to SLOs.

## 22. Stop Conditions and Safety

Restart recovery tests must run in environments with isolated or reproducible data. Stop conditions should include:

- Fault impacts the wrong process, volume, tenant, or environment.
- Signs of data loss outside fixtures or irreversible side effects.
- Two recovery owners active concurrently without fencing.
- Journal/checkpoint corruption beyond test handling capabilities.
- Dependencies or backlogs exceed safety thresholds.
- Infinite recovery loops or startup unable to reach readiness.
- Inability to retain independent evidence.
- Lack of a confirmed rollback/recovery runbook.

When stopping, halt faults, preserve operation ledgers and artifacts, protect authoritative data sources, and execute reconciliation per runbook. Never delete journals, checkpoints, queues, or temporary files merely to force startup to succeed before determining their meaning.

## 23. Common Mistakes

- **Relying on shutdown hooks.** Hooks do not run or finish during process kills/host crashes.
- **Retrying all `IN_PROGRESS` states.** External side effects may have already committed.
- **Checkpointing before side effects.** Restarts may skip unfinished work.
- **Applying side effects before checkpoints without idempotency.** Replays may create duplicates.
- **Treating producer/consumer ACK as the same boundary.** Message accepted does not equal business completion.
- **Opening readiness right after process start.** Recovery scans or replays may still be running.
- **Using leases without fencing.** Old workers can resume and write after losing rights.
- **Deleting temporary files by age.** Valid long jobs may still use them.
- **Reading/modifying database WAL from application code.** Can break the engine's recovery protocol.
- **Comparing only row counts.** Misses one lost record paired with one duplicate record.
- **Not storing operation IDs.** Cannot classify timeout/unknown states or reconcile retries.
- **Equating process ready with RTO met.** Business SLIs, backlogs, and data convergence may remain unrecovered.
- **Ignoring checkpoint/journal schema versions.** New binaries may misread old state.

Recovering incomplete data after startup requires a durable state source, stable operation identities, and explicit rules for commits, replay, and reconciliation. Checkpoints/journals establish progress; idempotency and fencing prevent duplicate side effects; startup recovery gates ensure traffic opens only when required data is ready. Reliability tests must stop processes across multiple failure windows, sustain controlled workloads, reconcile every acknowledged operation, and measure time until SLIs/SLOs stabilize. Only when final data satisfies invariants and contract RTO/RPO is a restart deemed successfully recovered.
