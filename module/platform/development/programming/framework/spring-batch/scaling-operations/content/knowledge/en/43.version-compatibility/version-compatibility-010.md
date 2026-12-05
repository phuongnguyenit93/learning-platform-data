# Version Rollback Strategies in Spring Batch

> **Chapter:** Version Compatibility  
> **Module scope:** `SPRING_BATCH_SCALING_OPERATIONS` — scaling Spring Batch for large data workloads with multi-threaded steps, parallel steps, partitioning, and distributed processing; measuring bottlenecks, ensuring thread safety, retry/restart, and operating jobs within real resource limits.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **application version rollback**, **job restart**, **data recovery**, and **compensation** when a Spring Batch release fails.
2. Evaluate bidirectional compatibility of `JobRepository`, `ExecutionContext`, business schemas, message protocols, and out-of-transaction side effects.
3. Choose rollback strategies for scheduled jobs, long-running jobs, multi-threaded steps, parallel steps, remote chunking, and remote partitioning.
4. Design a **stop dispatch → drain → switch route/version → controlled restart → reconcile** workflow with go/no-go criteria and options when reverting to the old version is impossible.
5. Test rollback in a production-like environment, including worker crashes after commit, job restarts from old checkpoints, and data created by the new version.

## 1. What Problem Does Version Rollback Solve?

Suppose tonight the team deploys `settlement-batch:2.8.0` replacing `2.7.3`. The new release has a faster partitioning algorithm and a schema change. After 20 minutes, metrics show retries spiking; several partitions wrote data yet the manager has not received all replies. If you immediately swap the image back to `2.7.3`, the system may keep failing because:

- Running jobs hold state in `ExecutionContext` formatted by the new version.
- `JobRepository` was updated by the new version or just went through an incompatible migration.
- New workers already committed business results; swapping the image does not undo those rows.
- The broker holds requests/replies serialized under the new contract, which the old version could consume.
- Some workers still have active transactions; abrupt termination can trigger redelivery.

Therefore, **rollback in batch means restoring a verifiable safe processing state**, not merely putting the old container image back.

### 1.1. Four Operations Frequently Confused

| Operation | Purpose | What It Does Not Solve Automatically |
|---|---|---|
| **Application rollback** | Reverts code, image, config, or routing to the prior release | Does not undo committed business rows or emitted messages |
| **Spring Batch restart** | Resumes a failed/stopped `JobInstance` with a new `JobExecution` from a valid checkpoint | Does not guarantee old code can read new state |
| **Data restore / repair** | Restores, repairs, or replays business data based on evidence | Does not fix runtime/message compatibility by itself |
| **Compensation** | Issues a compensating business action for side effects that already occurred | Not equivalent to a technical transaction rollback |

For example: a worker calls a payment API, the receiver executes the command, yet the response is lost. Rolling back the image may reprocess the item on the old version; only an **idempotency key and receiver-side reconciliation** prevent creating a second transaction. If the transaction must be reversed, a business-approved compensation workflow is required.

### 1.2. Spring Batch Statuses Differ from Release Statuses

`BatchStatus.COMPLETED`, `FAILED`, `STOPPED`, and other execution statuses belong to a `JobExecution`/`StepExecution`. “Blue”, “green”, “canary”, and “rollback” are **deployment version** labels managed by operations. Blue may still hold a `STARTED` job while green already accepted new jobs.

A `JobInstance` is identified by job name and *identifying* `JobParameters`. On restart, Spring Batch can create a new `JobExecution` for the same `JobInstance`. Adding a parameter like `run.id` just to “run from scratch” can create a **different instance**, leading to duplicate data processing without an idempotency key.

## 2. Map of Everything That Must Be Compatible During Rollback

The decision to revert to a previous release hinges on **whether the old version can read/write the state left behind by the new version**.

| Boundary | Question Rollback Must Answer | Risk If Incompatible |
|---|---|---|
| **Binary / runtime** | Does the old image run with current Java, Spring Boot, drivers, and config? | Fails to boot or crashes at runtime |
| **JobRepository** | Is the current metadata schema supported and read/written cleanly by the old version? | Cannot query jobs, loses restart capability |
| **`ExecutionContext`** | Can old code read/understand the serializer and checkpoint fields? | Reader restarts at wrong offset, `ClassNotFoundException`/deserialization failures |
| **Job/step identity** | Are job, step, partition names, and identifying parameters still stable? | Step treated as new or fails to locate old state |
| **Business schema** | Can the old version read/write tables after migration? | Columns renamed/dropped, new data outside old version's comprehension |
| **Business semantics** | Are results written by the new version valid under old rules? | Overwrites, omissions, divergent calculations across two versions |
| **Message request/reply** | Can the old version deserialize, process, and correlate queued messages? | Poison messages, infinite retries, lost replies |
| **Broker topology** | Are queues, topics, consumer groups, and routing keys still compatible? | Misrouted work or broken reply paths |
| **External systems** | Are APIs, file formats, object stores, and downstream contracts still compatible? | Old version cannot complete the processing pipeline |
| **Idempotency** | Can the same business operation key work across releases? | Redelivery/restart produces duplicate side effects |

**Rollback readiness** must be a tested property for a **specific release pair**. “The previous version used to run fine” does not prove it is compatible with schemas, messages, or data produced by the new version.

### 2.1. Decision Matrix

| Observed Condition | Preferred Action |
|---|---|
| Green has not taken production work; schema/config remain compatible | Switch routing/scheduler back to blue and verify |
| Green took work without committing side effects and can drain | Stop dispatch, drain, roll back app, and restart valid work |
| Green committed idempotent output and blue understands state/data | Route new work back to blue; for existing executions, choose the tested restart version |
| Green wrote data or metadata **incompatible** with blue | Halt cutover, isolate blast radius; prefer planned fix-forward/recovery |
| External systems executed non-auto-reversible side effects | Reconcile external receipts and run business-approved compensation |
| In-flight state or business outcomes cannot be determined | Mark `UNKNOWN/INCONCLUSIVE`, block further processing, and investigate before replay |

Never label a situation “rollback succeeded” merely because the old image booted while data remains unreconciled.

## 3. Designing Releases to Keep a Rollback Path Open

Rollback works best when **designed before the new release writes any data**.

### 3.1. Keep Artifacts and Configuration Reproducible

Record the exact image digest/build, dependency locks, config variables, queue topology, database migration version, and feature flags of the running version. If using mutable image tags, rolling back to a tag does not guarantee reverting to the exact old source code. Prefer **immutable image digests** alongside a tested config manifest.

Do not blindly carry over all current configs when reverting an image: for example, if the new release changed the default serializer or batch size, the old release may misbehave. A “release” should encompass **artifact + config + migration compatibility + messaging contract**, not just an image.

### 3.2. Database Migrations via Expand → Migrate → Contract

Suppose the new release needs a `risk_category` field in the results table. A rollback-friendly strategy:

1. **Expand:** add the new column as nullable or with a suitable default; keep old columns and types readable by both versions.
2. **Migrate:** backfill and/or dual-read/write as planned, ensuring both old and new versions operate cleanly throughout the rollback window.
3. **Switch:** roll out the new version via feature flag or tested cohort.
4. **Contract:** drop old columns, apply forced renames, or enforce incompatible constraints **only after rollback is no longer needed** and old executions no longer need restarts.

Example PostgreSQL expand migration:

~~~sql
ALTER TABLE settlement_result
    ADD COLUMN risk_category VARCHAR(32);

-- When historical rows need updates, backfill in small controlled batches.
-- Do not DROP or RENAME columns still used by the old release.
~~~

Adding a nullable column is usually easier to keep compatible than dropping or renaming columns, yet you must still verify SQL/ORM queries, constraints, triggers, and performance on the real schema. A migration “having a DOWN script” does not make rollback safe: running DOWN can **destroy data** written by the new version or break active executions.

### 3.3. JobRepository Is Not a Business Table for Manual Edits

Spring Batch metadata tables store job/step identities and statuses, execution parameters, and contexts for restarts. When upgrading Spring Batch, **schemas, serializers, or metadata conventions can change**. Check the migration guide and test on a valid copy of your system's metadata before deploying.

Never manually edit `BATCH_JOB_EXECUTION.STATUS` to `FAILED`/`COMPLETED` to “unblock” a rollback. That status ties to step executions, checkpoints, and transactions; editing one column can mask still-running workers and cause duplicate processing. Use valid APIs/operational procedures, reconcile real state, and resolve stuck executions per runbook.

If metadata migration is not backward-compatible, **never run two versions concurrently against the same JobRepository** without proven compatibility and support policy. You may need a one-way upgrade window with controlled downtime, planned backup/restore, or holding all old executions on the old version until completion.

### 3.4. Protecting `ExecutionContext` and Checkpoints

A new release might change a field stored in `ExecutionContext` from `lastProcessedId` to a new Java object. If the old release must restart from that checkpoint, it may fail to deserialize or resume from the wrong cursor.

Recommendations:

- Store checkpoints as **small, stable, schema-versioned values** such as cursors, sort keys, partition ranges, and source snapshot IDs.
- Avoid storing ORM entities, class-name-fragile objects, or raw personal data inside `ExecutionContext`.
- Preserve backward-read compatibility during the rollback window or **pin active executions** to their originating release.
- Use stable/unique sort keys for paging readers; ensure source data keeps the same snapshot across restarts.
- Test real cross-version restarts, not just standalone object deserialization.

Example self-designed logical context:

~~~json
{
  "checkpointSchema": 1,
  "sourceSnapshotId": "snapshot-2026-11-26-A",
  "partitionStartInclusive": 1000000,
  "partitionEndExclusive": 1250000,
  "lastCommittedBusinessKey": 1174231
}
~~~

This is an **illustrative checkpoint contract**, not Spring Batch's default format. For safe rollback, the old version must read/understand the keys used and how transaction boundaries relate to `lastCommittedBusinessKey`.

### 3.5. Message Contracts Must Be Versioned

In remote chunking, the manager may send a `ChunkRequest` containing item lists; workers process/write and reply. In remote partitioning, the manager dispatches partition work and workers update the corresponding `StepExecution`. Changing serializers, DTOs, step names, or reply routing can make queued broker requests incompatible with the old version.

Illustrative envelope defined by the **application**, not Spring Batch's mandatory wire format:

~~~json
{
  "protocolVersion": 2,
  "releaseRoute": "green",
  "jobExecutionId": 9132,
  "stepExecutionId": 29324,
  "partitionId": "range-017",
  "correlationId": "exec-9132-range-017-attempt-1",
  "operationKey": "settlement:2026-11-26:range-017"
}
~~~

During rollback, you must know which messages **were already dispatched to green**, which remain unreceived, prefetched, committed-but-unacked, or sitting in DLQ. `releaseRoute` aids operational routing, yet **does not prevent replay by itself**; idempotency keys must carry stable business meaning across versions.

## 4. Choosing Rollback Boundaries by Scaling Pattern

Strategy depends on where state resides and how work is distributed.

| Pattern | Preferred Version Switch Boundary | Pre-Rollback Checks |
|---|---|---|
| **Scheduled single-process job** | Between job launches | Scheduler ownership, new JobInstance, output of latest run |
| **Multi-threaded step** | When all threads finish chunks/step, or after valid stop | Thread safety, checkpoints, and out-of-transaction side effects |
| **Parallel steps** | When active branches reach terminal states | Branch dependencies, intermediate outputs, step statuses |
| **Local partitioning** | Between JobExecutions or after partition drain | Partition coverage/overlap, partition restarts |
| **Remote chunking** | After manager stops dispatch and pending requests/replies drain | Unacked queue, worker commits, reply correlation, serializers |
| **Remote partitioning** | By cohort/JobExecution with version affinity | Partition ownership, StepExecution metadata, worker protocol |

### 4.1. Lowest-Risk Boundary: One Release Per JobExecution

Whenever possible, keep all workers of a single `JobExecution` on the same locked logic/contract; only switch the **next JobExecution** to the new release. Mixing green and blue inside one execution should happen only when both versions are proven fully compatible in data, serializers, metadata, and outputs.

If a 6-hour execution remains on blue while green picks up independent executions, rolling back green can be as simple as **stopping new job admission on green** and letting blue finish its owned executions. Store `releaseAffinity` per execution in a durable application-managed control store.

### 4.2. Blue-Green and Dedicated Routes

~~~mermaid
flowchart LR
    SCH[Scheduler / launcher] --> M[Manager]
    M --> AFF[(Execution-to-release affinity)]
    AFF --> ROUTE{Route work}
    ROUTE -->|blue| QB[(work.blue)]
    ROUTE -->|green| QG[(work.green)]
    QB --> WB[Blue workers]
    QG --> WG[Green workers]
    WB --> DB[(Business database)]
    WG --> DB
    WB --> JR[(JobRepository)]
    WG --> JR
    WB -. reply .-> M
    WG -. reply .-> M
~~~

This diagram shows one feasible architecture; `work.blue` and `work.green` are not Spring Batch built-in queues. You must implement routing/affinity matching your broker and Spring Integration config. **Flipping a Kubernetes Service selector does not stop Kafka/RabbitMQ consumers** actively polling messages from a broker.

With a **shared queue**, both versions can pull messages if consumers run concurrently. When message contracts are incompatible, stop issuing new work to the retiring version, drain in-flight work, and hand over consumption deliberately. Never rely on scaling replicas to assume the broker stopped delivering messages.

### 4.3. Version Affinity for Remote Partitioning

Suppose a `JobExecution` has 64 partitions, and green is processing 20 of them. If you blindly route everything back to blue, partitions already assigned to green might be restarted by blue in an incompatible environment. The safer path is usually:

1. Record which partitions started, completed, or failed, and which release owns them.
2. Stop dispatching new partitions to green.
3. Let already-committed partitions register accurately; wait for unfinished partitions to drain or mark them via valid error procedures.
4. Keep green alive long enough to finish/restart partitions needing identical semantics, or hand them to blue only after testing cross-version restarts.
5. Reconcile inputs/outputs per partition and across the whole job by business key.

The goal is ensuring no partition runs twice with conflicting outcomes or gets skipped due to mid-flight manager/worker switching.

## 5. Establishing Go/No-Go Criteria Before Release

Rollback needs measurable criteria verifiable during an incident. Design them before deploying:

| Group | Minimum Requirement | Evidence |
|---|---|---|
| Artifact | Image/config of previous stable release available and bootable | Immutable digest, smoke test |
| Metadata | Old version reads `JobRepository` post-migration or executions are isolated | Restart test on metadata copy |
| Data schema | Old version reads/writes data written by new version | Migration compatibility test |
| Messaging | Queued requests/replies have compatible routes or decoders | Contract + retry/DLQ tests |
| In-flight | Observability and controls to halt new work and drain | Dashboard for in-flight, unacked, reply lag |
| Idempotency | Redelivery/restart produces zero duplicate business side effects | Unique keys, replay tests |
| Data correctness | Manifest/snapshot and independent reconciliation exist | Counts, control totals, key diffs |
| Operations | Decision owner, triggers, timeouts, and Plan B are clear | Rehearsed runbook |

Without ways to measure in-flight work and target data, never promise “zero-data-loss” rollback in every scenario.

### 5.1. Rollback Triggers

Thresholds depend on each system's SLOs. **Illustrative** examples to calibrate from your baseline:

- `failed_partition_rate` or `chunk_retry_rate` spikes abnormally relative to the stable release on comparable workloads.
- `p95_chunk_latency` breaches thresholds over a defined observation window while queue lag climbs continuously.
- Duplicate records, missing keys, wrong monetary totals, or invalid external side effects are detected.
- Security/authorization violations appear, such as a new worker gaining overly broad access.
- `ExecutionContext` or message deserialization errors occur from the active release.

For data-correctness bugs, **halt dispatch immediately** and scope the blast radius rather than waiting for performance thresholds. For throughput-only regressions, consider lowering concurrency, throttling load, or rolling back per runbook.

## 6. Version Rollback Runbook

### Phase 0 — Capture Incident Scope

Before changing the system, lock down:

- Current release/build digest and intended target rollback release.
- Running `jobName`, `JobInstance`, `JobExecution`, `StepExecution`, and their assigned partitions/workers.
- `batchId`/snapshot/watermark, committed results, and approved exceptions.
- Broker state: queued, unacked, in-flight, pending replies, DLQ.
- Schema migration point, `ExecutionContext` format, and protocol version.

Preserve enough investigative data for reconciliation and audit; avoid putting raw PII into logs or tickets.

### Phase 1 — Fencing: Prevent New Work Generation

1. Disable/reclaim scheduler and JobLauncher control so duplicate jobs do not launch mid-rollback.
2. Stop the manager from dispatching new chunks/partitions to the faulty release. With multiple managers, enforce **single dispatch owner** or fencing to block stale instances from sending after losing leadership.
3. Prevent green consumers from taking new messages using broker-appropriate routing/queues or listener stop/pause; preserve queued messages and unacked states.
4. Clearly distinguish “stop accepting new work” from “abort already-committed or active work”.

When `JobOperator.stop(executionId)` is used in Spring Batch, the command may request an **asynchronous** stop; proceed only once execution/worker termination and checkpoints are verified. Some steps cannot stop immediately or are not restartable; check your specific implementation.

### Phase 2 — Drain and Confirm In-Flight State

Let in-progress transactions/chunks/partitions reach a deterministic state. Verify:

~~~text
new dispatches to green = 0
queued work assigned to green = clearly categorized
in-flight/unacked work = 0 or handed off under retry workflow
pending replies = 0 or correlated per execution
step executions = terminal or handled individually with specific causes
business commits = recorded with reconciliation keys
~~~

**Never rely on a single indicator** like queue depth = 0 or Kubernetes pod `Ready=false` to declare drain complete: workers may still hold prefetched messages, have committed without replying, or the broker may still hold pending acknowledgments.

If the drain timeout expires, escalate to controlled investigation. You may need to keep green workers alive to finish partitions or let messages redeliver onto an appropriate route. Never declare drain successful simply because the timer elapsed.

### Phase 3 — Evaluate Recovery Point

Use the compatibility matrix in Section 2 to answer:

1. **Can blue code run on the current metadata/database?** If yes, proceed with application rollback.
2. **What did green already commit?** If anything, is data preserved by business key or does it require remediation?
3. **Can active executions restart on blue?** If untested, pin them to green to finish or fix-forward.
4. **Which protocol do remaining messages belong to?** Route to matching consumers or convert messages per tested plan.
5. **Did external side effects occur?** Verify receipts and idempotency keys before resending.

If any critical question lacks evidence, rollback readiness must remain **ineligible**. Never blindly replay entire datasets by creating a new `JobInstance`.

### Phase 4 — Switch Version

Once eligible, boot the blue release from its pinned artifact/config, run health checks, verify connectivity to JobRepository/broker/database, and admit **a small controlled scope of work**. Then switch schedulers/managers/routes for **new work** back to blue. For active executions, follow established `releaseAffinity` instead of swapping images across all workers at once.

Never automatically apply a `DOWN` migration to the business DB or metadata tables. Do so only if compatibility, data impact, and recovery plans have been verified.

### Phase 5 — State-Accurate Restart/Replay

If an incomplete `JobInstance` is assessed as restartable, restart via Spring Batch APIs/operations compatible with the version owning metadata, only after confirming no old processes are still writing.

**Operational pseudocode** example (not a complete shell/CLI command):

~~~java
// Run only after completing fencing, drain, and compatibility checks.
Long executionId = incident.getFailedOrStoppedExecutionId();

// Stop requests can be asynchronous; wait for real terminal/stopped state.
jobOperator.stop(executionId);
verifyStepAndWorkerTermination(executionId);
verifyCheckpointCompatibility(executionId, targetRelease);
verifyBusinessIdempotency(incident.getBatchId());

// Restart only when JobInstance status allows,
// no old writers remain active, and target release can read checkpoints.
jobOperator.restart(executionId);
~~~

This snippet illustrates sequence rather than code to copy unconditionally into production: an execution already in a terminal state may not need `stop`; restart depends on status constraints and can fail or be disallowed; `verify...` methods are application-built checks. During rollback, distinguish **metadata-backed restart** from **controlled data replay**; replays can create new job instances and require independent idempotency/reconciliation.

### Phase 6 — Reconcile Before Closing the Incident

Verify at minimum:

- Input snapshot by `batchId` and output business keys match the expected key set.
- Zero duplicates, missing items, extra items, wrong monetary values, or unapproved exceptions.
- Step/partition statuses in `JobRepository` accurately reflect processing runs.
- Broker holds zero uncategorized requests/replies or DLQ messages from the faulty release.
- External sinks have matching receipts/watermarks, or are flagged `INCONCLUSIVE` for investigation.
- Post-rollback throughput, latency, CPU/heap/DB pools, and retries meet safe operating thresholds.

Open subsequent batch schedules or publish downstream data only after mandatory checks pass. Record route-switch timestamps, rollback/fix-forward decisions, evidence, and accountable owners.

## 7. Illustrating Version-Based Routing

To avoid changing logic mid-flight for a running execution, the manager can lock routing when creating the logical job:

~~~java
// Pseudocode: ExecutionRouteStore and WorkPublisher are application-built.
void dispatch(PartitionWork work) {
    ReleaseRoute route = executionRouteStore.getRequired(
            work.jobExecutionId()
    );

    // One JobExecution keeps a stable route across retries.
    String destination = switch (route.release()) {
        case "blue" -> "settlement.work.blue";
        case "green" -> "settlement.work.green";
        default -> throw new IllegalStateException("Unknown release route");
    };

    workPublisher.publish(destination, work.withCorrelationId(
            correlationFor(work.jobExecutionId(), work.partitionName())
    ));
}
~~~

`ExecutionRouteStore` must be durable, concurrency-safe, and distinguish a **logical job key** from individual restart executions. When `JobExecution` changes on restart of the same `JobInstance`, either preserve the pinned version affinity or deliberately migrate with testing. This code does not automatically make route storage, message publishing, and Batch metadata updates atomic; real systems need outbox/inbox patterns or retry/reconciliation on disconnects.

### Deployment Configuration Example

~~~yaml
# Illustrative excerpt; must be integrated into a complete Kubernetes manifest.
metadata:
  labels:
    app: settlement-worker
    release: blue
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 600
      containers:
        - name: worker
          image: registry.example/settlement-worker@sha256:REPLACE_WITH_DIGEST
          env:
            - name: RELEASE_ID
              value: blue
            - name: SPRING_BATCH_JOB_ENABLED
              value: "false"
            - name: WORK_REQUEST_QUEUE
              value: settlement.work.blue
~~~

This is a **configuration template**, not a directly deployable `Deployment` manifest. `WORK_REQUEST_QUEUE` is an application-defined variable that must map to your broker listener; Spring Batch does not interpret it automatically. `terminationGracePeriodSeconds` is a container shutdown grace window and **does not guarantee** every partition completes in time. For message-pulling workers, stop listeners and handle acknowledgments cleanly rather than merely changing a Kubernetes `Service`.

## 8. Handling Already-Written Data and Side Effects

For large workloads, binary rollback usually happens **after part of the data has already committed**. Correctness depends on transaction design and idempotency.

### 8.1. Failure Matrix Around Commit

| Failure Point | What May Have Happened | Safe Action |
|---|---|---|
| Before business DB commit | No durable result from that transaction | Transaction rolls back, valid retry/restart |
| After DB commit, before broker ack/reply | Results exist yet message may redeliver | Idempotent writer, check output before replay |
| After reply, before JobRepository update | Worker finished yet metadata/manager uncertain | Correlate reply, reconcile metadata and output |
| After external API call, before response | Receiver may have executed side effect | Query receiver receipt/idempotency key; avoid blind resends |
| After incompatible schema migration | Blue cannot understand new data/metadata | Halt binary rollback, design fix-forward or controlled restore |

A broker-redelivered message **does not mean** the previous business transaction failed. Never rely on “exactly once” from queues, Spring Batch, or Kubernetes alone. Design idempotent writers keyed by stable business keys.

### 8.2. Idempotent Write Example

For business logic allowing at most one settlement result per transaction in a period:

~~~sql
CREATE TABLE settlement_result (
    settlement_date DATE NOT NULL,
    transaction_id UUID NOT NULL,
    amount NUMERIC(18,2) NOT NULL,
    calculation_version INTEGER NOT NULL,
    PRIMARY KEY (settlement_date, transaction_id)
);

-- PostgreSQL example: prevent duplicate rows when chunks are replayed.
INSERT INTO settlement_result (
    settlement_date, transaction_id, amount, calculation_version
) VALUES (
    :settlement_date, :transaction_id, :amount, :calculation_version
)
ON CONFLICT (settlement_date, transaction_id) DO NOTHING;
~~~

`DO NOTHING` only blocks duplicate rows; if the new release calculates a different `amount` than the old release, silently ignoring conflicts can **mask business discrepancies**. In real systems, inspect existing values, calculation versions, and rules; on mismatch, flag a conflict for investigation or apply an approved adjustment.

### 8.3. Full Database Restore Is Not the Default Choice

Restoring the entire database to an earlier point can wipe valid transactions committed after the backup, breaking consistency with acked messages and external systems. You must control write freezes, replication/PITR points, blast radius, downstream coordination, and reconciliation. Once payments/emails/APIs have fired, a DB backup does not reverse them.

When business data is wrong yet metadata remains intact, you typically need **targeted repair/compensation by business key**, executed through authorized procedures with audit trails. Perform a full system restore only when cross-component consistency is understood and controlled.

## 9. Real-World Example: Rolling Back a Remote Partitioning Scale-Out

A transaction reconciliation system processes **12 million records nightly**. Blue release `3.4` splits into 48 partitions; green `3.5` uses 96 partitions and adds a result field. The team deploys with **schema expansion without dropping old columns**, keeping two separate releases and queues.

### Before Cutover

1. Green is tested on a copy of JobRepository, input snapshot, and valid messages, including a restart scenario from a blue checkpoint.
2. Still-running blue executions are pinned to blue; green receives executions for a separate business date/period.
3. Writers use business key `(businessDate, transactionId)` to prevent duplicate processing; reconciliation reports check key sets and monetary totals.
4. The release store records image digests, configs, and schema versions; a routing table records `JobExecution → release`.

### Incident

After green processes 15 partitions, subsequent partitions hit connection pool timeouts. Adding replicas fails to help because the DB is already near its connection limit. The first partitions committed partial results; several responses have not yet been recorded by the manager.

### Rollback Decision

1. Stop dispatching new partitions to green; do not create a new `JobInstance` with `run.id` to rerun all 12 million rows.
2. Inspect the 15 committed partitions and pending messages/replies; keep green workers running for partitions needing to drain.
3. If blue is compatible with this execution's checkpoints and data, consider a planned restart; without proof, keep this execution on green to finish or fix green's pool config (**fix-forward**).
4. Route **new executions** back to blue, keeping the expanded schema compatible, and pause green rollout.
5. Reconcile snapshot against business sink by `transactionId`, sums, missing/extra keys, and partition ranges. Only declare the batch period complete once data matches.

**Lesson:** rolling back a version does not require forcing every worker immediately onto the old release. Preserving version affinity for active executions while routing new work to the stable release protects checkpoints and data far better.

### If the Failure Came from a New Schema

Suppose green wrote a `risk_category` value blue does not understand, or dropped/altered the old schema. You must halt automated rollback, isolate the affected data cohort, and choose:

- **Fix-forward:** patch green to continue processing on the current schema, then schedule a return to compatibility strategies later.
- **Backward-compatible migration:** if data can be safely transformed, restore a contract blue can read.
- **Controlled restore:** once cross-system scope and side effects are mapped, with valid backups and a resynchronization plan.

Never force a blue image onto an incompatible schema just for the sake of a quick recovery.

## 10. Pre-Production Rollback Testing

Rollback is trustworthy only when **rehearsed from state actually produced by the new version**, not just “deploying blue onto a clean environment”.

| Test | How to Set Up Scenario | Expectation |
|---|---|---|
| **Binary + config** | Deploy green, then reload blue image/config | Blue boots and connects cleanly to current dependencies |
| **Metadata migration** | Run green on a copy of real JobRepository, test blue reading metadata | No schema/serializer errors in rollback-supported cases |
| **Checkpoint restart** | Stop mid-chunk/partition, test restart on target release | No missed reads, wrong cursors, or duplicate side effects |
| **Message compatibility** | Leave green requests/replies in broker when switching routes | No poison messages, intact correlation, DLQ categorized |
| **Crash after commit** | Worker commits DB then dies before ack/reply | Redelivery produces zero duplicate outputs |
| **Concurrent scheduler** | Allow both blue/green potential job-launch capability | Ownership/fencing prevents duplicate logical launches |
| **Schema dual compatibility** | Green writes new data then blue reads/writes afterward | Data preserves meaning and constraints |
| **External side effect** | External API succeeds yet returns timeout | Retry with operation key creates no second transaction |
| **Partition coverage** | Intentionally induce gap/overlap when changing grid size | Reconciliation catches missing/extra keys |
| **Drain timeout** | Hang one worker past grace period | Outcome classified cleanly; drain never falsely declared complete |
| **Load rollback** | Switch back to blue under realistic backlog | Pools/throughput/latency stay within operating limits |
| **Data reconciliation** | Inject offsetting missing keys, extra keys, and wrong amounts | Reports still catch errors even when aggregate counts/sums look right |

For Spring Batch major upgrades, never guess downgrade/restart capability from version names; read the **exact version's migration guide** and test on anonymized/authorized copies of real metadata, payloads, and data. Never run destructive tests directly on the production JobRepository.

## 11. Metrics and Alerts for Rollback

| Group | Suggested Metrics | Used To |
|---|---|---|
| Batch metadata | Job/step executions by status, duration, read/write/filter/skip/retry | Isolate executions and errors |
| Dispatch & messaging | Queue depth, unacked, pending replies, redelivery, DLQ | Measure drain and replay risk |
| Worker runtime | Active threads, chunk p95, partition p95, GC, heap, CPU | Spot resource bottlenecks |
| Pool & external | JDBC active/wait, broker connections, API timeouts, error rates | Separate release bugs from infra saturation |
| Data correctness | Missing, extra, duplicates, value mismatches, control totals | Prove output accuracy |
| Rollback progress | Fence timestamp, route switches, active release, remaining old executions | Prove rollback finished within scope |

Tag metrics with `release`, `jobName`, `stepName`, and error type at reasonable cardinality. Include `jobExecutionId` and `correlationId` in access-controlled logs/tracing when needed, and **never** use business IDs/PII or high-cardinality IDs as metric labels.

### Rollback Closure Conditions

A workflow can define:

~~~text
ROLLBACK_REQUESTED
    -> DISPATCH_FENCED
    -> INFLIGHT_DRAINED (or PENDING_RECOVERY recorded)
    -> OLD_RELEASE_ACTIVE_FOR_NEW_WORK
    -> DATA_RECONCILED
    -> INCIDENT_CLOSED
~~~

These are **application-defined runbook states**, not built-in `BatchStatus` values. Until `DATA_RECONCILED` is reached, operational status must remain **PENDING/INCONCLUSIVE**; never close an incident solely because “blue pods are Ready”.

## 12. Common Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Rolling back image while keeping new config/serializer | Runtime failures or misparsed messages | Roll back via tested release manifest and contract |
| Running `DOWN` migrations automatically | Destroys new data, breaks rollback window | Expand/contract; assess impact before contracting |
| Manually editing `BATCH_JOB_EXECUTION` status | Metadata and business state diverge | Use valid Batch procedures and verify workers |
| Restarting with a new `run.id` for speed | Creates a new `JobInstance`, duplicates processing | Restart the right instance or replay with idempotency |
| Scaling green workers to 0 immediately | Aborts active transactions and unacked requests | Fence, drain, then scale down |
| Trusting Kubernetes Service to switch broker consumers | Consumers still pull directly from broker | Coordinate listeners, routes, and consumer groups |
| Reverting to blue to reprocess all green-committed partitions | Duplicates / divergent semantics | Version affinity, checkpoint tests, and business keys |
| Relying solely on `writeCount` | Misses offsetting omissions/extras and bad values | Reconcile snapshots, key sets, values, and totals |
| Forgetting reply/error/DLQ channels | Old messages become poison or replay post-rollback | Inventory and handle every messaging path |
| Declaring rollback done when pods are healthy | External side effects and outputs remain wrong | Reconcile before closing the incident |

## 13. Checklist for Release Managers and Batch Operators

### Before Upgrading Versions

- [ ] Captured image digest, config, dependency/runtime versions, and schema info of the stable release.
- [ ] Tested `JobRepository` and `ExecutionContext` compatibility in **both required directions** within the rollback window.
- [ ] Business migrations follow expand/migrate/contract without dropping old contracts prematurely.
- [ ] Documented all changes to job/step names, identifying parameters, serialization, and message topology.
- [ ] Single scheduler/manager dispatch ownership and per-execution version affinity mechanisms are in place.
- [ ] Writers/downstream handle redelivery via business idempotency keys.
- [ ] Input snapshots/manifests and independent business-sink reconciliation are ready.
- [ ] Rehearsed post-commit crashes, rollbacks with queued requests, and restarts from old checkpoints.

### During an Incident

- [ ] Locked down release, batch, job/step/partition scope, and committed data.
- [ ] Fenced schedulers/managers; faulty-release workers receive zero new work.
- [ ] In-flight, unacked, pending replies, and DLQ drained or categorized.
- [ ] Evaluated metadata, DB, message, and external side-effect compatibility before swapping images.
- [ ] Every execution has a concrete resume/restart/repair plan and an accountable owner.
- [ ] Never replay the full dataset by creating a new instance without checking data first.
- [ ] Post-recovery input/output reconciliation verified; mismatches keep the incident open.
- [ ] Recorded timeline, config versions, evidence, and go/no-go decisions.

## 14. Self-Check Questions

**Q1.** Blue starts cleanly on the old image after rollback. Does that prove rollback succeeded?

*Hint:* Not yet. You must check metadata, lingering messages, business outputs, and out-of-transaction side effects; a healthy pod does not guarantee accurate data.

**Q2.** Green adds a field to `ExecutionContext`, then you roll back to blue and restart the job. What is the risk?

*Hint:* The old version may fail to deserialize or misread the checkpoint; you need compatibility testing or to keep that execution on green.

**Q3.** A worker commits data then crashes before sending its reply; after rollback the broker redelivers the work item. What is required?

*Hint:* A stable business idempotency key, a writer recognizing already-committed results, and reconciliation by business key.

**Q4.** The new release dropped a column the old release needs. Should you run the `DOWN` migration immediately?

*Hint:* Never treat it as the default fix. Evaluate already-written data, compatibility, side effects, and restore capability; a fix-forward may be necessary.

**Q5.** Why should you avoid splitting a single running `JobExecution` across both blue and green based on available worker capacity?

*Hint:* The two versions may differ in checkpoints, business rules, message contracts, and serializers. Prove compatibility first or bind version affinity.

## Conclusion

**Version rollback strategies** in Spring Batch are about safely managing **state that persists across multiple execution steps**, especially when workloads spread across threads, partitions, processes, or brokers. To preserve a path back to a stable release, design compatibility into `JobRepository`, `ExecutionContext`, business schemas, messages, and idempotency from the start. When an incident hits, follow the sequence: **fence new work, drain old work, evaluate compatibility, switch releases per execution, recover under control, and reconcile data**. If old code cannot understand new state, a planned fix-forward or remediation is safer than forcing a binary rollback.
