# Production Checklist: Operational Runbooks Ready for Spring Batch Scaling

## 1. Why Are Runbooks a Prerequisite for Production?

The **SPRING_BATCH_SCALING_OPERATIONS** module focuses on scaling Spring Batch for large data workloads using **multi-threaded steps**, **parallel steps**, **partitioning**, and appropriate distributed topologies. In production, throughput is only half the problem: operations must know how to **detect, isolate, stop safely, recover, and reconcile data** when `JobRepository`, workers, message brokers, databases, or external APIs fail.

In the **Production Checklist** chapter, the item **"Operational runbooks ready"** is not merely checking off that a file named "Runbook" exists. The passing condition is:

> **An on-call responder can receive a real alert, locate the exact job/execution, and use an approved document to execute or coordinate safe actions within authorized permissions, then verify that system state and data have recovered accurately.**

A good runbook shrinks time-to-owner, prevents guesswork under pressure, and above all blocks destructive actions such as purging queued messages, arbitrarily changing `JobParameters`, or editing metadata tables to "force" a job to complete.

After this lesson, you will be able to:

- Define **production-ready runbook** standards and distinguish runbooks from design docs or FAQs.
- List the minimum scenarios requiring playbooks across Spring Batch scaling topologies.
- Standardize inspection queries, **stop/restart/replay** decisions, escalation paths, and reconciliation checks.
- Build alert-to-action tables, roles, operator permissions, and **GO/NO-GO** production gates.
- Rehearse recovery drills, store evidence, and establish a post-release/post-incident runbook improvement loop.

## 2. A Runbook Is Not a Design Document

A design document explains **why** remote partitioning or a given pool sizing was chosen. A runbook answers **what to do next when a specific symptom occurs**, specifying inputs, permissions, actions, safety criteria, and verification steps.

| Document Type | Primary Question | Example |
|---|---|---|
| **Architecture/design** | How is the system built? | Manager/worker, broker, `JobRepository`, transaction boundaries |
| **Operating guide** | How is day-to-day operation handled? | Job schedules, scaling workers up/down, maintenance |
| **Symptom-driven runbook** | When an alert fires, what steps run in order? | Stuck job, DB locks, broker lag, worker crash |
| **Disaster recovery plan** | On major infra or data loss, how far do we recover? | Restoring metadata DB, losing an availability zone |
| **Post-incident review** | What caused the incident and what must improve? | Timeline, root cause, action items |

A runbook may link to architecture docs and dashboards, yet **must never punt all operational decisions to a vague link**. An on-call responder must immediately see: current state, where to inspect, allowed actions, forbidden actions, when to escalate, and incident exit criteria.

## 3. Standard for "READY" — Evidence Instead of Promises

| Requirement | Acceptance Evidence | Fails When |
|---|---|---|
| **Discoverable** | Stable link inside alerts/dashboards or main ops portal; accessible even when the service is down | Document sits on someone's laptop or link is broken |
| **Clear owner** | On-call team name, backup, escalation channel, and approvers for risky actions | Says "contact dev" without naming who |
| **Release-accurate** | Service name, environment, version, topology, and last verified date | Commands/configs belong to an obsolete release |
| **Explicit preconditions** | Access rights, environment, `JobInstance`/`JobExecution`, blast radius, and rollback plan | Operator runs commands without knowing impact |
| **Detection steps** | Concrete alerts, thresholds, charts, logs, and fault isolation steps | Merely says "check logs" |
| **Standard actions** | Ordered steps and read/control commands via approved tools | Only describes causes without actionable steps |
| **Guardrails** | Explicit "do not do" list, approval gates, and safeguards against data loss/duplication | Advises killing processes or purging queues unconditionally |
| **Exit criteria** | Success conditions, failure conditions, and escalation time limits | Unclear when an incident can be closed |
| **Reconciliation** | How to verify items/partitions, business keys, side effects, and checkpoints | Looks only at `COMPLETED` status |
| **Rehearsed** | Drill report, participants, outcomes, discovered gaps, and runbook version | Written on paper and never tested |

A **GO** decision may be issued only once critical requirements pass verification aligned with workload risk. A well-written runbook whose operator permissions, dashboards, `JobRepository` access, or error recovery remain unverified is **NO-GO**—or requires formal risk acceptance under organizational policy.

## 4. Mandatory Header Metadata on Every Runbook

Example of **project-managed** metadata (not a file auto-loaded by Spring Batch):

~~~yaml
runbook:
  id: "batch-import-worker-unavailable"
  title: "Worker not responding to partition"
  service: "SPRING_BATCH_SCALING_OPERATIONS"
  environment: "production"
  ownerTeam: "data-platform"
  primaryOnCall: "on-call rotation / service directory"
  escalation: "database-oncall, messaging-oncall, incident-commander"
  supportedTopology: "remote-partitioning"
  releaseRange: "per verified compatibility manifest"
  lastVerified: "record actual drill date"
  severity: "classified by SLO and data-loss risk"
  evidence:
    - "jobExecutionId, stepExecutionId, partitionName"
    - "worker instance/release, request/reply correlation"
    - "StepExecution status, commit/rollback, backlog"
  recoveryApproval: "only explicitly authorized actions"
~~~

Owner names and dates above are **placeholders only**: before production, replace them with real directories, on-call rotations, support teams, and drill evidence. Never place tokens, passwords, private keys, or customer data inside public runbooks.

Beyond metadata, every runbook should include at least: **Trigger → Impact → Preconditions → Triage → Mitigation → Recovery → Verification → Escalation → Rollback → Evidence**. For high-impact business incidents, add explicit sign-off from the business/data owner.

## 5. Mandatory Runbook Matrix by Scaling Model

| Scenario | Multi-Threaded Step | Parallel Steps | Local Partitioning | Remote Partitioning/Chunking |
|---|---|---|---|---|
| Job slow or stuck | Thread dumps, reader/writer, executor queue | Flow/step dependencies, executor | Partition skew and active `StepExecution` | Broker lag, worker liveness, network |
| Pool/CPU/heap exhaustion | Executor, heap/GC, JDBC pool | Combined resources across flows | Total tasks inside one JVM | Aggregate resources across replicas and broker |
| Surging retries/skips/rollbacks | Chunk boundaries, item/tx errors | Failing step, waiting flows | Per-partition retries | ACK/redelivery, idempotency, and message timeouts |
| `JobRepository` locks | Metadata table contention | Concurrent step updates | Concurrent partition updates | Manager/workers sharing metadata DB |
| Crash and restart | Checkpoints, `StepExecution`, reader state | Per-branch status | Incomplete partitions | Worker/manager crash, in-flight requests/replies |
| Deployment/rollback | Stop job and restart on same release | Step graph changes | `Partitioner`/`ExecutionContext` version | Manager-worker contract, queue versioning, drain |
| Security/permissions | Datasources/secrets | Step and dependency permissions | Per-partition file/DB access | Broker ACLs, TLS/mTLS, credentials, worker identity |

This matrix is a **minimum coverage set**, not a mandate to create a separate file per cell. One shared runbook with topology-specific branches works fine as long as the operator identifies **the exact running architecture** before acting.

Never copy a local-partitioning runbook blindly onto remote chunking: one uses per-partition `StepExecution`/`ExecutionContext`, while the other uses chunk payloads and reply correlation with distinct redelivery risks.

## 6. Identifying a Run: Never Confuse Job with Execution

Before taking any action, identify precisely:

- **Job name** and **identifying `JobParameters`**: usually define the **`JobInstance`**.
- **`JobInstance` ID**: the logical identity of one run under those identifying parameters.
- **`JobExecution` ID**: one execution attempt of a `JobInstance`; restarts create additional attempts.
- **`StepExecution` ID/name**: state of one step within an execution; partitioning creates multiple `StepExecution`s.
- **`BatchStatus`/`ExitStatus`**, timestamps, commit/rollback/read/write counts, and `ExecutionContext` checkpoints.
- **Worker process/container**, release version, partition name, and message ID/correlation where applicable.

**Example:** `JobInstance` "import transactions for day D" might have a first `JobExecution` that ended `FAILED`, then be restarted into a second `JobExecution`. Launching the job with **new identifying `JobParameters`** merely to bypass an "already running" error creates a different `JobInstance`, risking reprocessing all data from scratch.

When an operator only reports "the import job is failing" without IDs or parameters, the runbook must guide them to locate and **confirm exact scope** before stopping or restarting.

### 6.1. Spring Batch Statuses and Runbook Implications

| `BatchStatus` | Basic Operational Meaning | Handling Condition |
|---|---|---|
| `STARTING`/`STARTED` | Starting up or running per metadata | Inspect live process, `StepExecution`, transactions, and broker before intervening |
| `STOPPING` | Stop request is being processed | Do not assume it has stopped safely; verify workers/commits |
| `STOPPED` | Stopped cleanly via framework controls | Verify restartability, checkpoints, and dependent state |
| `FAILED` | An execution attempt failed | Diagnose root cause before restarting if job and data permit |
| `COMPLETED` | Execution marked complete | Still reconcile data if an earlier incident occurred |
| `ABANDONED` | Execution is not expected to restart in that state | Do not force restart; follow dedicated handling workflow |
| `UNKNOWN` | State consistency unclear | Halt automated actions, investigate commits/checkpoints, and escalate |

A long-lived **`STARTED` status** can mean either a healthy working job or stale metadata after a crash; you cannot tell from one status column alone. **Stop requests are cooperative** and may not finish immediately if a step is blocked on DB locks, network I/O, or custom code ignoring stop signals.

## 7. Alert-to-Runbook Action Table

Alerts must prescribe **next actions**, not just flash red charts. The table below is a design example; concrete thresholds must come from your system's baseline and SLOs.

| Alert | First Triage Check | Escalation Trigger |
|---|---|---|
| Job duration exceeds SLO | `JobExecution`, step durations, partition distribution, downstream | Risks missing cutoff or root cause unfound within triage window |
| Step makes no progress past limit | Compare last-updated time, active workers, SQL waits, broker in-flight | Cannot determine worker/commit state |
| JDBC pending/timeouts rising | Pool active/pending, DB connection quotas, lock waits | DB impacts multiple services or blocking transaction unclear |
| `JobRepository` lock/deadlock | Blocked/blocker DB sessions, isolation, duplicate launchers | Risk of metadata inconsistency or DBA intervention needed |
| Worker unavailable / restart loop | Pod/process events, image, secrets, connectivity, `StepExecution` | Requests are in-flight without proven idempotency |
| Broker request queue or reply lag | Consumer count, unacked, routing, DLQ, connections | Messages risk expiring or looping in redelivery |
| Spike in retries/rollbacks/skips | Root exception, chunk commits, retry policy, source data | Risk of corrupt or duplicate business outputs |
| Heap/GC, CPU saturation | Executor active/queued, memory profile, load | OOM or cross-service degradation |
| Reconciliation mismatch | Business IDs, source/target counts, side effects | Always escalate to data owner before broad replay |

**Best practice:** embed runbook links, dashboard links, environment, and relevant IDs in the alert payload; avoid embedding credentials or sensitive data payloads.

## 8. General Runbook Flow: From Alert to Recovery

~~~mermaid
flowchart TD
    A[Alert / user incident report] --> B[Confirm environment, job, and execution ID]
    B --> C{Data risk or wide blast radius?}
    C -->|Yes| D[Throttle new work, engage incident + owner]
    C -->|Unknown/No| E[Gather metrics/logs and classify]
    D --> E
    E --> F{Bottleneck or root fault confirmed?}
    F -->|No| G[Escalate, preserve evidence; no destructive actions]
    F -->|Yes| H[Mitigate within authorized bounds]
    H --> I[Verify DB, broker, workers, and metadata stabilize]
    I --> J{State trustworthy enough to restart/replay?}
    J -->|No| G
    J -->|Yes| K[Recover per rehearsed policy]
    K --> L[Reconcile outputs, side effects, and SLA]
    L --> M{PASS?}
    M -->|Yes| N[Ramp load gradually, close incident, update runbook]
    M -->|No| G
~~~

Recommended sequence:

1. **Acknowledge and log incident ID.** Record start time, severity, deadline impact, service owner, and responder.
2. **Confirm execution identity.** Snapshot metadata and release versions before changing anything.
3. **Contain blast radius.** Pause new job launches or lower concurrency if authorized; never abruptly kill steps actively committing side effects.
4. **Classify root cause.** Route to CPU/heap, DB locks, connection pools, broker/workers, data exceptions, credentials, or release mismatches.
5. **Mitigate with guardrails.** Use only rehearsed actions; shared infrastructure changes require DBA/messaging owner approval.
6. **Recover with exact semantics.** Verify whether the job is restartable, which partitions/chunks committed, which messages remain unacked, and whether old workers are still alive.
7. **Reconcile.** Verify both metadata and business data, including out-of-DB side effects.
8. **Ramp back up incrementally.** Watch queues, rollbacks, duplicates, JDBC pending counts, and completion times; record timeline and action items.

Every runbook must include an **"indeterminate state"** branch instructing on-call to **stop and escalate** rather than guessing and replaying.

## 9. Scenario Runbook 1: Stuck Job or Partition

### Trigger

Job exceeds runtime threshold or shows zero growth in `writeCount`/`commitCount`; some partitions stay `STARTED` or the manager receives no replies by deadline.

### Triage

1. Confirm execution ID, release, `StepExecution` name, last-updated timestamp, commits/rollbacks, partition count, and active workers.
2. Inspect CPU, GC, thread pool active/queue depth, JDBC pending waits, DB lock waits, and query latency.
3. For remote partitioning/chunking, check broker request/reply queues, unacked messages, consumer counts, DLQ, and correlation.
4. Distinguish **partition skew** (one huge partition still working) from **deadlock/DB waits**, **worker crash**, **broker misrouting**, or **message serializer mismatch**.

### Mitigation and Recovery

- If a valid partition is still making progress, watch the deadline and throttle new launches instead of killing the worker.
- If DB pools/CPU are saturated, shed load within resource budgets; never simply make queues unbounded or blindly add replicas.
- If a worker died, check persisted and in-flight state before scheduling retries or restarts.
- If the manager awaits a reply while the worker already committed, **do not blindly replay**, or you risk duplicating side effects.

### Verification

Job/`StepExecution` statuses are valid; all expected partitions have outputs; business key counts, checksums/totals, and side effects reconcile. Queues return to baseline with zero retry storms.

## 10. Scenario Runbook 2: `JobRepository` Locked or Database Overloaded

**Distinguish first:** row/table lock waits, deadlock victims, optimistic-locking version conflicts, and JDBC connection acquisition timeouts are **different root causes**. A log saying "metadata not updating" does not by itself prove a lock.

### Safe Action Sequence

1. Capture SQLSTATE/vendor code, job/step IDs, datasource, blocked query, and commit timeline.
2. Inspect waiting/blocking sessions, transaction ages, idle-in-transaction states, or active DDL using database tools.
3. Check **total** connections across manager/worker replicas and all other services sharing that database.
4. Throttle schedulers/concurrent launchers or worker pressure if authorized; avoid adding retry bursts.
5. If a blocking transaction must be terminated, **escalate to DBA and owner**; assess rollbacks and in-flight commits before intervening.
6. Restart only after resources stabilize and execution state/checkpoints are verified.

**Do not:** manually `UPDATE`/`DELETE` `BATCH_*` tables, alter `VERSION` columns, flip `STATUS` to `COMPLETED`/`FAILED`, or lower isolation just to "unblock" a run. Those shortcuts break consistency and cause duplicate processing on restart.

### Example Read-Only PostgreSQL Diagnostic Query

This example helps identify **waiting sessions and blocking PIDs**—not a lock-killing command; ensure proper monitoring privileges and redact sensitive SQL before sharing:

~~~sql
SELECT
    waiting.pid AS waiting_pid,
    waiting.application_name AS waiting_app,
    waiting.wait_event_type,
    waiting.wait_event,
    waiting.query_start,
    blocker.pid AS blocking_pid,
    blocker.application_name AS blocking_app,
    blocker.state AS blocking_state,
    blocker.xact_start AS blocking_xact_start,
    waiting.query AS waiting_sql
FROM pg_stat_activity AS waiting
CROSS JOIN LATERAL unnest(
    pg_blocking_pids(waiting.pid)
) AS blocking_pid(pid)
JOIN pg_stat_activity AS blocker
  ON blocker.pid = blocking_pid.pid
WHERE waiting.datname = current_database()
ORDER BY waiting.query_start NULLS LAST;
~~~

On MySQL, inspect appropriate Performance Schema views such as **`data_lock_waits`/`data_locks`** for row locks or **`metadata_locks`** for DDL/MDL contention. Never paste PostgreSQL queries onto another RDBMS vendor, and never infer DB locks solely from JDBC pending metrics.

## 11. Scenario Runbook 3: Worker/Broker Incidents in Distributed Processing

In **remote partitioning**, workers normally run `StepExecution`s created by the manager and access the shared `JobRepository`. In **remote chunking**, the manager sends items/chunks, and workers process and return responses. These two topologies have different failure boundaries.

| Stage Where Fault Strikes | Where Might Data Already Exist? | Risk of Unconditional Replay |
|---|---|---|
| Request unconfirmed by broker | Only manager metadata or producer buffer | Emits duplicate requests for an existing execution |
| Broker holds request, worker not received | Broker backlog | Sends duplicate messages if producer retries |
| Worker reading/processing uncommitted | Transaction may roll back | Requires proper checkpoints and redelivery |
| Worker committed business DB, pre-ACK/reply | Business data saved, message may redeliver | Duplicate business side effects |
| Worker updated metadata, reply lost | `JobRepository` may reflect progress | Manager may think execution is still unfinished |
| Manager crashed while workers running | Workers may continue writing | New worker/manager may process overlapping work |

### Recovery Checklist

- Check worker liveness/deaths and logs by **`jobExecutionId`, `stepExecutionId`, partition name, and message correlation**.
- Check request/reply routing, queue depth, unacked messages, consumer count, DLQ, timeouts, retries, and retention.
- Determine which transactions already committed; reconcile business keys and side effects.
- Restore broker/worker connectivity with verified release, secrets, and ACLs; canary before scaling consumers up.
- Replay/restart strictly via rehearsed procedures backed by checkpoints and **idempotent writers**—never purge queues to "clean up".

**Note:** mTLS to a broker secures manager↔broker and worker↔broker hops; it does not automatically secure the `JobRepository` path or prevent duplicate deliveries.

## 12. Scenario Runbook 4: CPU/Heap/Queue/JDBC Overload

Scaling workers up can actually slow a system down when a database, broker, or API becomes the shared bottleneck. Runbooks should route by **measured root cause** rather than offering only a "scale up" button.

| Signal | Hypothesis | Actions to Evaluate |
|---|---|---|
| Worker CPU high, queue growing, DB idle | CPU-bound and short on compute capacity | Scale workers within budget; benchmark throughput |
| Heap/GC climbing alongside queue | Unbounded queue / retained tasks or memory leak | Bound inputs, enforce bounded queues, profile heap |
| JDBC pending rising, high DB lock waits | DB saturated or transactions holding locks | Reduce concurrency, shorten transactions, engage DBA |
| Broker lag rising, consumers low | Workers down, routing/ACL issue, or low capacity | Restore consumers and verify message compatibility |
| Retries and API 429s surging on scale | Downstream rate limit / timeouts | Apply rate limiting, backoff/jitter, reduce active workers |
| Several partitions running very long, skewed counts | Partition skew | Analyze data distribution, re-split in a future release |

Caps on **executor threads, queue capacity, partition concurrency, consumer prefetch, and JDBC pools** must be calculated **cluster-wide**, not per pod alone. Scaling workers from 8 to 20 with a 10-connection pool jumps potential connections from 80 to 200 before even counting the manager and other services.

Runbooks must define **scaling stop thresholds**—for instance, when DB lock waits or connection acquisition times breach SLO, broker lag fails to drop after scaling, or data reconciliation fails.

## 13. Scenario Runbook 5: Stop, Restart, and Reprocess

This is a high-risk branch because metadata and side effects must stay consistent.

### Preconditions Before Triggering Restart

- `JobExecution` is in a state **permitting restart** under Spring Batch semantics and job configuration; `COMPLETED` is not restartable by default.
- No stale manager/worker is still executing the same logical work, or **fencing/leases** and overlap controls are verified.
- The root fault behind `FAILED`/`STOPPED` is fixed; DB, broker, and credentials are healthy.
- Reader/processor/writer and `ExecutionContext` are trustworthy enough to resume from checkpoint.
- Out-of-transaction side effects (emails, APIs, files, broker events) are idempotent or backed by reconciliation/compensation.
- Operator holds proper authorization for that `JobInstance` and has a rollback plan if restart misbehaves.

### Distinguishing Operations

| Action | Meaning | Mistake to Avoid |
|---|---|---|
| **Stop** | Requests an active job to shut down gracefully | Assuming stop is complete the instant the API returns |
| **Restart** | Launches the next execution for the same restartable `JobInstance` | Changing identifying `JobParameters` manually |
| **Retry item/chunk** | Re-attempts work within fault-tolerance policy | Retrying unrecoverable errors infinitely |
| **Replay message** | Re-sends/re-consumes an existing request | Ignoring commits/ACKs and duplicating side effects |
| **Full reprocess** | Re-runs already-processed data under an explicit business mandate | Mislabeling it a restart without deduplication |

When a `JobExecution` stays **`STARTED`** after its process died, **do not immediately patch `STATUS` via SQL**. Follow your stale-execution recovery workflow, assessing active transactions, in-flight work, authorization, and how your Spring Batch version's `JobOperator`/`JobRepository` handles recovery. If state cannot be proven, stop and escalate.

### Post-Check

Compare read/write counts against source inputs, skip/filter reasons, unique business keys, checksums/monetary totals, and emitted side effects. Data accuracy matters more than a dashboard turning green.

## 14. Scenario Runbook 6: Deployment, Compatibility, and Rollback

In remote partitioning/remote chunking, managers and workers may deploy independently, requiring runbooks for **mixed versions**, **in-flight messages**, and **`JobRepository` schema/`ExecutionContext`** compatibility.

1. Record manager and per-worker-group releases, Spring Batch/Integration versions, message converters, step names, `ExecutionContext` contracts, and repository schemas.
2. Verify whether old/new pairs were tested together. If not, enforce **quiesce/drain** instead of an unconstrained rolling upgrade.
3. Pause launching **new jobs** per approved process; wait for active partitions/chunks, unacked messages, and reply backlogs to drain safely.
4. Snapshot metadata and backlogs, noting any `FAILED`/`STOPPED` jobs requiring restart post-deploy.
5. Canary-deploy one worker/manager with proper certificates and permissions; verify request → worker → reply → metadata end-to-end.
6. Ramp load incrementally while watching deserialization errors, unknown steps, broker lag, `JobRepository` locks, and duplicate keys.
7. Before rolling back, confirm the older version **can read `ExecutionContext`, schemas, and messages created by the newer version**. Reverting an image to A is insufficient if B already persisted incompatible state.

Every deployment runbook must specify **abort/rollback** triggers, decision owners, and handling for messages already sitting in new queues.

## 15. Security, Operator Permissions, and Audit Evidence

A runbook helps only when responders have **necessary read access** without excessive destructive privileges.

| Role | Recommended Permissions | Actions Requiring Approval/Escalation |
|---|---|---|
| Viewer / On-call L1 | View dashboards, `JobExplorer`, redacted logs, worker health | Restart/replay/kill sessions |
| Batch operator L2 | Stop/restart approved job list, adjust defined admission controls | Broad reprocessing, manual metadata changes |
| DB on-call / DBA | Inspect locks, transactions, connections, and standard DB ops | Terminate blockers, migrations, restores |
| Messaging/platform on-call | Inspect queues/DLQs/consumers and authorized broker actions | Bulk purge/replay, retention/ACL edits |
| Data/business owner | Approve reconciliation and duplicate/corrupt data remediation | Delete/compensate business records |
| Incident commander | Coordinate broad-impact decisions and communications | Actions outside runbook or standard permissions |

**Never put secrets in runbooks**; link to approved secret-manager paths or access workflows. Audit logs should record **who** acted, **when**, **on which target**, **what command/change**, **approval ticket**, and outcome—never logging passwords or customer payloads.

For remote execution, verify TLS/mTLS policies per hop, broker queue ACLs, database privileges, and certificate rotation procedures. A service account allowed to publish requests must never be able to arbitrarily replay another tenant's requests.

## 16. Fill-In-the-Blank Operational Runbook Template

This is a **content template**, not an automated script. When applying it to a real system, replace every placeholder and execute commands solely through authorized tools.

~~~text
RUNBOOK ID       : RB-BATCH-<system>-<symptom>
SERVICE / TOPOLOGY: <service>, <multi-threaded|parallel|local-partition|remote>
VERSION VERIFIED : <release> ; <date of last staging drill>
OWNER / BACKUP   : <oncall group> / <escalation group>
TRIGGER          : <alert name + threshold + dashboard URL>
BUSINESS IMPACT  : <deadline, affected data, downstream consumers>

PRECONDITIONS
  [ ] Confirm environment and operator permissions.
  [ ] Identify job name, identifying parameters,
      JobInstance/JobExecution/StepExecution IDs.
  [ ] Capture evidence and review forbidden actions.

TRIAGE
  1. <JobRepository/JobExplorer status and counts>
  2. <thread/CPU/heap/JDBC pool metrics>
  3. <DB lock/query/transaction evidence>
  4. <broker queue/reply/in-flight/worker release if remote>

MITIGATION
  <least risky approved action>
  <approval required, abort condition, expected result>

RECOVERY
  <when to stop/restart/replay and which exact JobInstance>
  <checkpoint, ack, idempotency, recovery owner>

VERIFY
  [ ] <Job/Step status>
  [ ] <source/target counts, business keys, side effects>
  [ ] <queue/DB metrics below agreed threshold>
  [ ] <deadline/recovery objective>

ESCALATE / ROLLBACK
  <owner, timing, exact NO-GO conditions>

EVIDENCE / AUDIT
  <incident ticket, timestamped metrics, actions and approvals>
~~~

**Runbook quality is measured by usability during an incident.** If `<...>` placeholders remain in production or operators lack permission to open dashboards, the checklist item "Operational runbooks ready" is **still incomplete**.

## 17. Illustrative Example: Interrupted Remote-Partitioning Import Job

Suppose an import job for **8 million records** uses 32 partitions with up to 8 concurrent workers. The manager dispatches requests via a broker; both workers and manager share `JobRepository`. One worker restarts mid-DB-write; the manager awaits a reply while the request queue sees a message redelivery.

### Correct Operational Sequence

1. Operator receives the **stalled partition** alert, logging incident ID, `JobExecution` and `StepExecution` IDs, timestamp, and worker release.
2. Dashboards show one worker restarted, the broker has an unacked/redelivered request, and `JobRepository` still holds the `StepExecution`. Do not assume "unprocessed" merely because the reply is missing.
3. Operator pauses new import job launches per authorized procedure to avoid flooding the broker and metadata DB.
4. The team checks the old worker's transaction: did it commit business rows or external side effects? Reconcile keys inside that partition.
5. If the writer enforces deduplication/idempotency and `StepExecution` state is confirmed, run the rehearsed recovery path. If commit evidence is missing, **escalate to the data owner** before replaying.
6. Post-recovery, verify total output, unique business keys, `JobExecution` status, completion time, backlog, and retry counts.
7. Re-enable the scheduler gradually, file an RCA on the worker restart, and review CPU/RAM, DB pool, and queue capacity limits.

### Wrong Action

Purging the entire request queue to "clear backlog" and launching the job again with a new date/time parameter. That can **drop unstarted work** and create a **new `JobInstance` that double-processes** already committed records.

### PASS Evidence

All 8 million records accounted for per business rules (minus valid filtered/skipped items), zero unexpected duplicate business keys, all partitions consistent, broker backlog back to baseline, and an audit timeline showing who approved recovery.

## 18. Game-Day Drills to Prove the Runbook Works

Never sign off on production readiness from a Markdown review alone. Run a **game day** in staging using representative data, quotas, and topology. Some steps may require DBA/platform coordination to protect shared environments.

| Drill Scenario | Test Injection | PASS Criterion |
|---|---|---|
| Worker crash mid-chunk/partition | Kill a test worker while work is in-flight | Detected, state recovered cleanly, zero duplicate/missing output |
| Manager crash while workers run | Kill the test manager | Distinguishes live workers, zero overlapping runs |
| Broker reply lost or delayed | Simulate route/reply fault in test | No blind replay; alert and recovery execute properly |
| `JobRepository` lock/timeout | Inject bounded lock on test DB | Blocker identified, load shed, zero manual `BATCH_*` edits |
| JDBC pool exhaustion | Constrain pool or apply guarded test load | Pool timeouts distinguished from row locks |
| Downstream API returns 429/5xx | Fault injection on mock dependency | Bounded retry/backoff, zero retry storms |
| Queue growth / heap pressure | Controlled burst within safe bounds | Backpressure engages, queue drains, zero OOM |
| Manager-worker version mismatch | Deploy incompatible pair in test | Deployment gate or clear error; zero corrupt writes |
| Bad cert/ACL | Rotate test credential or block queue ACL | Security holds; error diagnosed cleanly |
| Rolling deploy/rollback | Active in-flight and committed data | Drain/restart/rollback follows contract; output accurate |

For every drill, log **participating operators, runbook version, inputs/steps, time to detect, time to recover, escalations, reconciliation outcome, and doc gaps**. If responders deviate from the doc or have to ask the author how to run a critical step, fix the runbook and drill again.

## 19. GO / NO-GO Criteria and Production Sign-Off

Checklist items can be scored in three ways:

- **PASS:** backed by real config evidence, verified permissions, drill logs, and reconciliation results.
- **FAIL:** steps are wrong, missing, or unexecutable; risks data loss, loss of control, or unrecoverable state.
- **NOT APPLICABLE:** the topology does not use that component, **with written explanation and sign-off**—never left blank.

### Final Checklist

- [ ] A **runbook index** exists with stable links from alerts/dashboards and verified operator access.
- [ ] Every runbook lists service, topology, release, owner, backup, on-call rotation, environment, and last verification date.
- [ ] Playbooks cover stuck jobs, rollbacks/retries, `JobRepository` locks, worker/broker outages, overload, and deployment failures.
- [ ] Queries/commands exist to retrieve **`JobInstance`, `JobExecution`, `StepExecution`, identifying `JobParameters`**, `JobRepository` statuses, and counters.
- [ ] Dashboards/queries cover executor queues, CPU/heap/GC, JDBC pools, database locks, broker requests/replies/unacked, and partition skew.
- [ ] Instructions verify **commit status** before stop/restart/replay, enforcing idempotency and checkpoint rules.
- [ ] Stop triggers, escalation paths, operator permissions, approvals, and **forbidden actions** are explicit.
- [ ] Reconciliation covers source/target counts, business keys, value totals, and side effects—not just `COMPLETED`.
- [ ] Plans exist for mixed versions, draining, rolling deploys, rollbacks, and schema/`ExecutionContext` compatibility.
- [ ] TLS/mTLS, broker ACLs, DB privileges, and secret management policies are verified for remote workers.
- [ ] At least the critical failure modes for the active topology were rehearsed, with evidence saved and reviewed.
- [ ] A maintenance trigger updates runbooks whenever releases alter Step names, schemas, parameters, queues, metrics, or permissions.

### Decision Rules

**GO:** Mandatory items are PASS or justified N/A; an operator other than the author can execute steps safely; recovery and reconciliation were rehearsed.

**NO-GO:** Missing owner, unclear how to restart the right `JobInstance`, unable to confirm committed data, missing permissions/access paths, or missing reconciliation and rollback plans for high-risk scenarios.

**Approved Exception:** If the business accepts a coverage gap for exceptional reasons, document **risk owner, scope, compensating controls, remediation deadline, and approver signature**. Logging an exception does not turn an unrehearsed runbook into PASS.

## 20. Maintaining Runbooks in Production

Runbooks are **living operational assets**. Any of these changes must trigger a review—and potentially a fresh game day:

- Upgrading Spring Batch/Spring Boot, altering `JobRepository` schemas, or changing `ExecutionContext` serializers.
- Changing partitioners, readers/writers, chunk sizes, retry/skip policies, or transaction managers.
- Changing brokers, message converters, request/reply routing, consumer concurrency, or TLS/mTLS.
- Updating worker images, service accounts, network policies, or certificate/secret rotation.
- Tuning core/max pools, queue capacities, JDBC pools, DB quotas, autoscaling, or schedulers.
- Adding identifying `JobParameters`, new step graphs, business side effects, or SLAs.
- Any post-incident finding where a step confused responders, an alert false-fired, or recovery behaved unexpectedly.

Tie runbook versions to **release manifests**, require PR reviews from both service owners and operators, automate link checks where possible, and review drill/incident outcomes periodically. For month-end or quarter-end jobs, validate runbooks ahead of the scheduled window rather than waiting for a real incident.

## 21. Self-Check Questions

1. Why is simply having a `runbook.md` file insufficient to mark "Operational runbooks ready"?
2. If `JobExecution` remains `STARTED` while the worker crashed, what evidence do you need before restarting?
3. What is the operational difference between **retrying an item/chunk**, **restarting a `JobInstance`**, and **full reprocessing**?
4. When a broker reply is lost after the worker committed to the business DB, what prevents duplicate side effects?
5. Why can't a single runbook treat multi-threaded steps and remote chunking identically without topology-specific branches?
6. Under what conditions can scaling workers from 8 to 16 hurt the JDBC pool and metadata DB?
7. If an operator can view logs only and lacks `JobExplorer` access or a DBA escalation path, what status should the checklist hold?
8. What evidence proves a runbook was genuinely rehearsed by real on-call responders?

## 22. Conclusion

**"Operational runbooks ready" is a recoverability production gate, not a documentation checkbox.** For Spring Batch scaling, runbooks must enable exact identification of `JobInstance`/`JobExecution`/`StepExecution`, isolation of thread/queue/CPU/JDBC/DB/broker bottlenecks, coordination of stop/restart/replay around committed state, and **post-incident data reconciliation**. They require owners, permissions, dashboards, guardrails, escalation paths, rollout/rollback plans, and **drill evidence**. Only when an operator can follow the runbook to recover safely under realistic failure conditions should this production criterion be marked **PASS**.
