# Reconciling Resources, Locks, and Residual Data After a Crash

## Learning Objectives

After this lesson, learners will be able to:

- Identify resources and states that may persist after a process, worker, or node crashes.
- Distinguish process-lifecycle resources from distributed resources with independent leases, TTLs, or ownership.
- Inspect orphan processes, sockets, file descriptors, temporary files, locks, leases, queue items, and indeterminate transactions.
- Design ownership, fencing, timeout, and cleanup mechanisms so new processes do not misuse resources owned by old processes.
- Reconcile pre- and post-crash data using transaction IDs, versions, checkpoints, offsets, and business invariants.
- Inject faults at different points in the processing lifecycle to test cleanup, retries, and recoverability.
- Collect evidence that resources are released, residual states are handled, and business work is neither lost nor duplicated.

## 1. Why Post-Crash Reconciliation Is Necessary

When a process terminates normally, the application can run shutdown hooks, close connections, flush data, stop workers, and delete temporary resources. When a process crashes, is forcibly killed, loses VM power, or loses node connectivity, those cleanup steps may not execute.

Operating systems typically reclaim resources directly bound to the process when it truly terminates, such as process memory address space and process file descriptors. However, resources created in external systems can continue existing: database locks, distributed leases, queue messages, cloud resources, temporary objects, pending transactions, registered jobs, or temporary credentials. A child process may keep running unless properly bound to the parent process lifecycle. A request may have committed in the database while its response was never sent before the crash.

Consequently, crash recovery testing must verify two facets:

1. **Residual resources and states:** what remains, who owns it, is it still valid, and how is it released or taken over?
2. **Data and business state:** which operations committed, which are unfinished, which have indeterminate outcomes, and do retries/reconciliation avoid losing or duplicating side effects?

Seeing a new process start does not prove the system is clean. A stale lease can block a new worker; an orphaned child process can keep writing; a queue message can be redelivered; a temporary file can be mistaken for a complete result. Verify these states with independent evidence.

## 2. Classifying Resources and States That May Remain

### 2.1 Process-Bound Local Resources

Resources typically reclaimed by the OS when a process truly exits:

- Process memory and thread stacks.
- File descriptors, socket descriptors, and handles owned by the process.
- Threads of the process.
- Some process-local in-memory locks.
- Timers and callbacks existing solely inside the process runtime.

Do not overgeneralize that every "local" resource vanishes automatically. A detached child process may keep running. Files on the filesystem, Unix socket paths, shared memory segments, named mutexes, or temporary directories can persist after the process stops. A peer-side socket may stay half-open or retain connection state until timeout.

### 2.2 External-to-Process Resources

These resources typically have independent lifecycles and require cleanup/expiry protocols:

| Resource | Potential Residual State | How to Reconcile |
| --- | --- | --- |
| Child process/worker | Child continues running after parent crash | PID, parent PID, process group, job ID, heartbeat, and owner token. |
| TCP/socket connection | Peer holds open connection or in-flight request | Connection state, idle timeout, pool metrics, request correlation ID. |
| Temporary file/object | Partial upload, unpublished artifact, or unreferenced object | Run ID, object metadata, checksum, manifest, and retention policy. |
| Database transaction | Open transaction, prepared transaction, or unknown commit outcome | Transaction/session ID, lock views, commit logs, and status queries. |
| Database/advisory lock | Lock held by live session or unexpired lease | Lock owner, session ID, timeout, and fencing generation. |
| Distributed lease | Unexpired old lease or owner missing heartbeats | Lease key, expiry, owner ID, fencing token. |
| Queue/message | Unacknowledged message or redelivery | Message ID, delivery count, ack state, visibility timeout, and consumer offset. |
| Scheduler/job | Registered job whose owning worker died | Job ID, lease, heartbeat, checkpoint, and execution history. |
| Cloud resource | Orphaned VM, volume, IP, snapshot, or task | Resource tags, creator/run ID, state, and inventory. |
| Cache/session | Remaining temporary keys, locks, or state | Namespace, TTL, version, owner, and authoritative source. |
| Temporary credential | Token/certificate still valid after worker stops | Issuer, scope, expiry, revocation state, and audit logs. |

### 2.3 Residual Data Does Not Equal Corrupt Data

A leftover temporary file may be a valid artifact awaiting publish; an unacknowledged message may be properly redelivered under at-least-once semantics; an unexpired lease may still be protected by TTL. Never delete everything simply because it remains after a crash.

Define expected state per resource type:

- Still exists and remains valid.
- Still exists yet requires a new owner to take over.
- Needs to expire or be released.
- Needs retention for retry/replay.
- Needs quarantine for investigation due to indeterminate state.
- Needs deletion once confirmed unreferenced.

## 3. Ownership and Resource Identification

To spot orphaned resources, every temporary or execution-created resource should carry clear identification and ownership.

Useful attributes include:

- Service, process, worker, or job ID.
- Instance ID, host/pod ID, and process start time.
- Run ID or correlation ID of the creating operation.
- Resource type and resource key.
- Owner generation/epoch or fencing token.
- Creation time, last heartbeat, and expiry time.
- Status: allocated, active, completing, released, expired, or unknown.

Never use PID alone as a long-term owner identifier. PIDs can be recycled after a process exits. Combine PID with host/instance ID, process start time, and a unique generation. For distributed leases, use random owner tokens or monotonically increasing epochs issued by an authoritative store.

### 3.1 Resource Registry or Inventory

Systems with many temporary resource types can maintain a registry tracking allocations and releases. A registry may be a database table, resource management API, or platform inventory.

Example tracking record:

```json
{
  "resourceId": "worker-temp-8f31",
  "resourceType": "temporary-object-prefix",
  "ownerId": "worker-42",
  "instanceId": "pod-a17",
  "runId": "recovery-test-2026-12-10-03",
  "generation": 18,
  "createdAt": "2026-12-10T03:10:00Z",
  "expiresAt": "2026-12-10T03:40:00Z",
  "state": "active"
}
```

This is an illustrative structure. Registries need proper access control, atomic state updates at critical steps, and must not become a single blocking dependency that stalls all cleanup.

### 3.2 Ownership Must Be Checked at the Operation Target

An old worker may resume after a network partition unaware that its lease was reassigned to a new worker. Merely recording the new owner in a registry does not stop the old worker from writing data. The target system receiving operations must check fencing tokens or generations to reject stale owners.

Example:

1. Worker A holds lease generation 17.
2. A loses connectivity and its lease expires.
3. Worker B receives lease generation 18.
4. A recovers and sends a write with generation 17.
5. Database or resource server rejects A's write because generation 17 is stale.

Without fencing where writes execute, two workers can both believe they hold valid ownership.

## 4. Inspecting Child Processes and Orphaned Workers

### 4.1 Parent Crash Does Not Always Terminate Children

An application may spawn subprocesses, helper processes, or dedicated workers. If a child runs in an independent process group/session or lacks proper supervision, it may survive after the parent crashes.

Risks:

- Child keeps processing messages or jobs after a new worker picks up the same work.
- Two processes write concurrently to the same file or database record.
- Child holds sockets, ports, or file locks preventing replacement instances from starting.
- Child uses old credentials and continues hitting dependencies.
- Child becomes unsupervised, allowing memory/CPU usage to grow unchecked.

### 4.2 Evidence to Collect

Reconcile:

- Process tree, parent PID, process group, and session.
- Process start time to avoid misidentifying recycled PIDs.
- Command line/executable and working directory per security policy.
- Cgroup/container/job object membership.
- Process CPU, memory, open file descriptors, and sockets.
- Heartbeats, lease owner, job ID, and worker generation.
- Final logs before crash and any activity after the parent stopped.

On Linux, use authorized observation utilities:

```bash
ps -eo pid,ppid,pgid,sid,stat,etime,cmd
pstree -ap <PID>
pgrep -af '<worker-pattern>'
lsof -p <PID>
```

These commands are for inspection in authorized environments only. Avoid matching solely by process name if multiple test runs or services share an executable. Combine PID, start time, cgroup, and run ID.

### 4.3 Cleanup and Supervisors

Supervisors/orchestrators must know which processes belong to which workload and be able to terminate entire process groups when jobs cancel. Child processes need timeouts, signal handling, and status reporting. When a parent dies unexpectedly, the supervisor must define whether children continue or terminate.

If a child is allowed to survive independently, work ownership must transfer explicitly. Never allow a child to keep writing merely because it has not yet received a stop signal.

## 5. Reconciling Sockets, Connections, and File Descriptors

### 5.1 Distinguishing Reclaimed Handles From Peer-Side State

When a process dies, its file descriptors are usually closed by the OS. However, the server peer may not immediately notice client death; TCP keepalive, FIN/RST, retransmissions, and timeouts affect detection latency. Connection pools in replacement processes may also reuse stale connections if validation is misconfigured.

Inspect:

- Socket states on both client and server.
- Connection pool active/idle/pending counts and validation failures.
- File descriptor counts before/after crash and after recovery.
- `TIME_WAIT`, `CLOSE_WAIT`, or abnormal connection states in context.
- In-flight requests and server-side commit outcomes.
- Reconnect bursts when multiple instances start concurrently.

Never conclude a connection reset means the transaction rolled back. If the server committed before the response dropped, the client must query the outcome by transaction ID/idempotency key.

### 5.2 Lingering Ports and File Descriptors

A new process may fail to bind a port if an old process or child still holds the socket. `TIME_WAIT` is a normal TCP state and does not automatically prove an orphaned process exists. Identify which process holds the socket and the platform's reuse/timeout policies.

File descriptors climbing steadily across restarts can indicate leaks in long-lived processes or incomplete cleanup. Compare baselines, descriptor counts by type, and multi-cycle trends rather than a single snapshot.

## 6. Reconciling Locks, Leases, and Distributed Ownership

### 6.1 Database Locks and Residual Transactions

When a client disconnects or crashes, databases generally roll back uncommitted transactions once the session genuinely closes. However, detecting session loss can lag; prepared transactions or two-phase coordinated transactions can persist independently and require dedicated handling.

Checks:

- Session/transaction IDs and active/idle-in-transaction states.
- Lock owners, lock waits, and blocker chains.
- Transaction age and time since last activity.
- Incomplete prepared or distributed transactions.
- Commit records/LSNs and business state query outcomes.
- Whether connection pools retain or reuse invalid connections.

Never blindly terminate a session merely because it is long-running. A long transaction may be valid work. Reconcile owner, deadline, business operation, and cancellation policy.

### 6.2 Distributed Locks Do Not Vanish Automatically on Process Death

Locks in Redis, database advisory locks, coordination services, or lease tables can persist after a process dies unless bound to closed sessions or backed by TTLs. A lock without expiry can block work indefinitely.

Protections:

- Leases with TTL and heartbeats.
- Unique owner tokens so only the valid owner can release.
- Monotonically increasing fencing tokens/epochs to block stale owners.
- Processing deadlines and lease-expiry recovery policies.
- Monitoring lock age, owner heartbeats, and takeover counts.

Never release a lock by key alone if the key could already belong to a new owner. For example, owner A's lease expires and owner B acquires the key; if A wakes up and deletes the key, A accidentally deletes B's lock. Use compare-and-delete with owner token or an equivalent atomic operation.

### 6.3 Lease Expiry and Clocks

Leases require a consistent notion of time. If owners and coordinators suffer clock skew, an owner may believe its lease is still valid while the coordinator has already issued a new one. Server-side TTLs or monotonic time within an appropriate clock domain can lower risk, yet resource-side fencing remains an essential safeguard.

Never rely solely on client-declared timestamps as proof of lease ownership. Use system-managed expiries and verifiable generations/tokens.

## 7. Temporary Files, Objects, and Incomplete Data

### 7.1 Temporary Files and Atomic Publish

A process may write files across steps: create temp file, write content, flush/fsync per durability requirements, verify checksum, then rename/publish. Crashing mid-way leaves incomplete files.

A safe pattern generally includes:

1. Write to a temporary name tagged with run ID or transaction ID.
2. Complete contents and verify size/checksum.
3. Ensure durability per filesystem/storage semantics.
4. Publish via an appropriate atomic operation on the same filesystem or via manifest/version pointer.
5. Record completion state in registry/database.
6. Clean up temporary files once confirmed no owner or consumer still references them.

Atomic rename does not mean every operation is durable against power loss; semantics depend on filesystem and flush behavior. On object storage, copy/delete or manifest updates may not behave atomically like local renames.

### 7.2 Multipart Uploads and Temporary Objects

Aborted multipart uploads can tie up storage and metadata. Temporary objects may be uploaded without being referenced from the database. Reconcile upload IDs, object versions, manifests, checksums, and transaction IDs. Abort/delete only when certain no valid process continues uploading or workflow depends on the object.

### 7.3 Temporary Directories and Cleanup

Every test run or job should use an isolated directory carrying owner tags and expiration times. Cleanup may run at restart or via janitor jobs, provided it:

- Touches only resources with explicit namespaces/owners.
- Skips resources holding valid leases/heartbeats.
- Checks generation to avoid deleting resources claimed by new owners.
- Logs/records metrics for discovered, retained, deleted resources, and cleanup errors.
- Supports dry-run or review mechanisms for high-impact resources.

Never delete via broad wildcards in shared directories without checking ownership.

## 8. Unfinished Business Data After a Crash

### 8.1 Classifying Transaction Outcomes

After a crash, classify each operation:

- **Not started:** not yet received or started processing.
- **In progress:** processing without a durable result yet.
- **Committed:** outcome durably persisted.
- **Acknowledged:** outcome confirmed per caller/broker contract.
- **Unknown:** impossible to determine whether commit/ack occurred.
- **Compensated:** side effect reversed via business compensation.

Unknown is a critical state. If a process crashes after database commit before responding, the caller may retry. Never infer an uncommitted transaction solely from caller-side timeouts.

### 8.2 Transaction IDs and Idempotency

Every operation with side effects needs a stable ID across retries. When a new worker takes over:

1. Look up the transaction/idempotency record.
2. If committed, return the stored result or finish any missing ack step.
3. If not started, process as new.
4. If unknown, query authoritative sources or reconcile.
5. Retry side effects only after confirming semantics and deduplication capability.

For payments or external calls, query the provider reference before reissuing a side-effect command. An idempotency key helps only when the provider or consumer genuinely enforces those semantics.

### 8.3 Outbox/Inbox and Message Redelivery

If a worker commits data and crashes before acking the message, the broker may redeliver. Inbox/deduplication tables detect already-processed messages; outboxes ensure events emit after business transactions commit.

Reconcile:

- Message ID, delivery count, and acknowledgement state.
- Consumer offsets/checkpoints.
- Inbox records and transaction commits.
- Outbox events and publish status.
- Dead-letter queues and retry schedules.
- How many times business side effects actually executed.

Queues may deliver messages multiple times under at-least-once semantics. What must be guaranteed is that business side effects do not repeat outside contract.

## 9. Checking Resources After Restart

After a new process starts, reconcile before declaring the service stable:

1. Verify whether old processes and child processes are still running.
2. Reconcile owners/generations for workers, jobs, leases, and locks.
3. Check connection pools, sockets, file descriptors, and ports.
4. Inspect temporary files/objects and incomplete manifests.
5. Inspect transactions, prepared states, queue messages, and checkpoints.
6. Reconcile the transaction ledger against data and side effects.
7. Verify new workers assume ownership only after valid fencing/takeover.
8. Monitor queue age, lock age, resource counts, and SLIs through a stability window.
9. Run bounded cleanup/reconciliation and store outcomes.

Do not measure resource counts at a single instant only. Compare pre-crash, immediately post-restart, and post-cleanup/recovery states. An orphaned resource may disappear after TTL expires while still causing failures during the impact window.

## 10. Designing Fault Injection by Crash Point

### 10.1 Identifying Stop Points

For a workflow, map its steps and inject crashes at key boundaries:

```text
Receive request/message
       |
       v
Create resource / acquire lease
       |
       v
Read and process data
       |
       v
Write database / external side effect
       |
       v
Commit / publish
       |
       v
Ack / return response
       |
       v
Release resource / cleanup
```

Crashes can occur before or after each step. For each point, define which durable state changed, which resources remain held, which worker can take over, and which reconciliation proves the outcome.

### 10.2 Scenario Matrix

| Crash Point | Residual Risk | Expected Post-Restart Behavior |
| --- | --- | --- |
| After spawning child process | Orphaned child | Supervisor detects and stops or transfers ownership cleanly. |
| After opening socket | Peer/connection state persists | New pool drops stale connections and reconnects boundedly. |
| After acquiring distributed lock | Lock/lease still held | Lease expires or safe takeover; fencing blocks old owner. |
| Inside database transaction | Lock/session or unknown outcome | Transaction rollback/commit resolved; locks released per semantics. |
| After commit before response | Caller unaware of outcome | Query transaction ID; retries create no duplicates. |
| After message processing before ack | Message redelivery | Inbox/idempotency blocks repeated side effects. |
| During file/object upload | Incomplete artifact | Manifest/checksum determines state; resume or clean up per owner. |
| After checkpoint before batch completion | Checkpoint and data mismatch | Resumes without skipping data; repeated batches handled idempotently. |
| During cleanup | Partial resources deleted | Cleanup reruns safely without deleting new owner's resources. |
| Parent dies while child is writing | Two owners active concurrently | Fencing or supervisor stops stale child from unauthorized writes. |

### 10.3 Stop Conditions

Predefine bounds on scope, target/process counts, duration, and resource usage. Stop tests when:

- Evidence of duplicate or lost business data outside permitted bounds.
- Both old and new writers/workers can write simultaneously.
- Resource counts, queue age, or lock waits breach guardrails.
- Cleanup risks deleting data outside the test run.
- Out-of-scope dependencies or environments are impacted.
- Faults cannot be safely identified or removed.

Inject faults strictly inside authorized environments and scopes. Record trigger and removal steps, and verify state once faults are cleared.

## 11. Post-Crash Reconciliation Drill Procedure

### Before the Test

1. Pick a workflow with explicit transaction IDs or job IDs.
2. Record baseline processes, child processes, sockets, file descriptors, locks, leases, queues, and temporary resources.
3. Maintain a transaction ledger independent of the target under test.
4. Record owner IDs, generations, heartbeats, and expiries for relevant resources.
5. Define crash points and expected states for each point.
6. Set guardrails, duration, target counts, and stop conditions.

### During the Test

1. Start representative workload and log request/job/message IDs.
2. Trigger crash at a chosen stop point.
3. Record timestamps, process states, transaction states, and resource inventory.
4. Initiate recovery procedures per runbook.
5. Verify ownership, fencing, lease takeover, and cleanup.
6. Monitor retries, redeliveries, queues, connections, and temporary resources.
7. Collect logs/metrics/traces before retention or cleanup erases evidence.

### After the Test

1. Reconcile processes/child processes and residual resources.
2. Classify resources as valid, orphaned, expired, pending cleanup, or unknown.
3. Reconcile the transaction ledger against databases, brokers, objects, and external side effects.
4. Check for duplicate, missing, partial, and unknown operations.
5. Run bounded cleanup/reconciliation and verify idempotency.
6. Confirm old workers can no longer write and new workers hold valid generations.
7. Monitor until locks, queues, resource counts, and SLIs return to baseline/guardrails.
8. Save results, recovery times, and action items.

## 12. Metrics and Evidence to Track

| Group | Metrics/Evidence | Meaning |
| --- | --- | --- |
| Process | Process count, parent/child relation, start time, restart count | Are orphaned or stale processes still active? |
| Resource | Open FDs, socket states, ports, temp file/object counts | Are resources released or managed properly? |
| Lock/lease | Lock age, owner ID, heartbeat, expiry, generation | Are stale owners present or leases held too long? |
| Database | Active transactions, lock waits, prepared transactions, commit position | Which transactions committed or remain indeterminate? |
| Queue/worker | In-flight, redelivery, ack, offset, checkpoint, DLQ | Is work lost or duplicated? |
| Data correctness | Missing/duplicate/state mismatches, checksums, business invariants | Are post-restart business outcomes accurate? |
| Cleanup | Discovered/deleted/retained resources, cleanup failures, orphan age | Does cleanup respect owners and rerun safely? |
| Recovery | Time to worker takeover, queue drain, service recovery | How long until the system stabilizes? |
| Service level | Error rate, p95/p99, availability, business success | How are users impacted? |

Label metrics by service, instance, resource type, and test run where appropriate. Avoid putting raw user IDs, secrets, or high-cardinality keys into metric labels. Logs/traces can keep granular IDs per access and retention policies.

## 13. Example: Worker Crashing After Holding a Lease and Writing Data

Suppose a worker runs a job aggregating order statuses:

1. Worker A picks up job `J-901` and acquires lease generation 17.
2. A reads an order batch and updates several records.
3. A crashes before writing the batch-end checkpoint and before releasing its lease.
4. The lease remains valid for 30 more seconds.
5. Worker B picks up the job after lease expiry and receives generation 18.

Risks to verify:

- Are any child processes or external threads of A still running?
- Can A come back and write with generation 17?
- Are records committed before the crash updated a second time?
- Does the checkpoint accurately reflect committed batches?
- Can B resume from the checkpoint without skipping records?
- Does the job trigger external side effects such as publishing events or updating search indexes?

Safe design practices include:

- Lease TTL and heartbeats to detect unresponsive owners.
- Fencing token generation 18 validated where writes happen.
- Transactional checkpoints or unique batch IDs.
- Idempotent updates keyed by job ID and entity version.
- Outbox for publishing events after commit.
- Reconciliation checking record counts, states, and events post-recovery.

During the drill, intentionally stop A after committing one batch but before checkpointing. Once B takes over, verify the batch reruns safely, events are not emitted twice, and A cannot write when restarted with its stale token. Conclude recovery passed only when these invariants hold.

## 14. Example: Interrupted Temporary File and Artifact Publishing

A service generates large reports by writing a temporary file and then publishing the complete file. If the process crashes mid-write, the filesystem may retain a partial file. A replacement process checking only file existence could mistakenly publish an incomplete artifact.

Design approach:

1. Create a temporary path containing a unique run ID.
2. Write data and compute a checksum.
3. Flush per durability requirements.
4. Verify size and checksum.
5. Publish a manifest/version pointer marking the artifact complete.
6. Consumers read only artifacts whose manifests indicate complete.
7. Janitor deletes temporary files only after lease expiry and zero remaining references.

Test crashes at steps 2, 3, 4, and 5. After restart, verify consumers never read partial files; the new process resumes or builds a fresh artifact; cleanup does not delete published artifacts; resource counts return to baseline after the retention window.

## 15. Common Mistakes When Reconciling After a Crash

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming OS reclaims everything | Misses child processes, files, distributed locks, and cloud resources. | Classify by ownership and failure domain. |
| Using PID as sole owner | PIDs can recycle; misidentifies processes. | Combine host, start time, instance ID, and generation. |
| Deleting locks by key without checking owner | Old owner can delete the new owner's lock. | Compare-and-delete with owner token or atomic operation. |
| Using TTL without fencing | Old workers still write after lease expiry. | Check fencing tokens at resource server/database. |
| Treating timeouts as failed transactions | Retries create duplicates after commit already happened. | Query transaction ID and classify unknown outcomes. |
| Acking before durable persistence | Crashes lose messages and business work. | Commit before ack per chosen semantics. |
| Cleanup via broad wildcards | Accidentally deletes resources used by another owner. | Namespaces, owner tags, generations, and dry-runs. |
| Checking only right after restart | Misses late TTL expiries or undrained backlogs. | Monitor across the full recovery/stability window. |
| Counting only files or rows | Misses partial content or wrong business states. | Checksums, versions, transaction ledgers, and invariants. |
| Skipping pre-crash baseline | Cannot tell which residual resources are new. | Snapshot inventory before, immediately after, and post-cleanup. |

## 16. Pre-Acceptance Checklist

- [ ] Local resources and external-to-process resources are classified separately.
- [ ] Processes/child processes track owners, start times, and run IDs.
- [ ] Sockets, connection pools, file descriptors, and ports are reconciled.
- [ ] Database transactions, locks, and prepared states have clear outcomes.
- [ ] Distributed leases enforce TTLs, owner tokens, and fencing generations.
- [ ] Temporary files/objects include manifests, checksums, owners, and expiries.
- [ ] Messages, acknowledgements, offsets, and checkpoints are reconciled.
- [ ] Transactions carry IDs/idempotency keys and clear confirmed/unknown states.
- [ ] Cleanup avoids deleting resources of new owners and reruns safely.
- [ ] Old workers cannot continue writing after takeover.
- [ ] Missing, duplicate, partial, and unknown operations are checked via ledger.
- [ ] Resource counts, queue age, lock age, and SLIs are tracked until stable.
- [ ] Evidence exists for pre-crash, immediately post-restart, and post-cleanup/reconciliation.
- [ ] Stop conditions, fault removal steps, and environment limits are documented.

## Conclusion

A crash can terminate a process without necessarily ending the lifecycles of child processes, distributed locks, leases, queue items, temporary objects, or transactions dispatched to external systems. Reconcile resources by owner/generation, enforce fencing to block stale workers from writing, classify committed versus indeterminate transactions, and ensure cleanup can rerun safely. A satisfactory reliability test must prove both that residual resources are handled properly and that business data is never lost, duplicated, or left in an unexplainable state after restart.
