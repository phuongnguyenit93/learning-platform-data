# Spring Batch Post-Incident Postmortems: From Evidence to Operational Improvements

In large-scale data processing systems, a Spring Batch incident is not merely a job ending with `FAILED`. A job can miss its SLA, a partition can stall, retries can trigger load spikes, restarts can miss or double-process records, or a worker-count bump can exhaust database connections. Once service is restored, the operations team must answer **what happened, what the true impact was, why existing safeguards did not stop it, and which changes will lower the probability of recurrence**.

This lesson belongs to the **Operations** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, focusing on operating Spring Batch when scaled via multi-threaded steps, parallel steps, partitioning, or distributed workers. The postmortem approach below connects challenges specific to scaling—thread safety, queues, resource bottlenecks, retry/restart, and data correctness—to a repeatable investigation process.

## 1. What Is a Postmortem, and When Should You Write One?

A **postmortem** is an evidence-backed post-incident analysis designed to clarify what unfolded and drive systemic improvements. It differs from a real-time incident log: the incident log answers *what actions were taken*, while the postmortem explains *how the incident formed and what must change*.

Run a postmortem whenever any of the following occur:

- A job misses its data delivery deadline or impacts downstream systems.
- Data loss, duplicate writes, wrong calculations, shifted partition scopes, or irreconcilable outputs occur.
- Retries/restarts trigger error loops, duplicate launches, or leave workers unable to make progress.
- Queues back up, partitions stall for long periods, deadlocks occur, connection pools exhaust, CPU/memory thrash, or workers crash repeatedly.
- Operators had to intervene manually to a significant degree, even if the final output ended up correct.
- An incident recurs or is discovered by customers/downstream systems rather than internal alerts.

An effective postmortem includes **clear scope, a timestamped timeline, quantified impact, separation of facts from hypotheses, root causes and contributing factors, remediation steps, owned action items, and verification criteria**. Keep the tone neutral, focusing on design, signals, and decisions made in that context—avoid blaming individuals.

## 2. Define Scope and Impact Before Analyzing Root Cause

Every postmortem needs an incident identifier and its associated executions. For example, a transaction-processing job may undergo a failed attempt and one or more restarts, which will have distinct `JOB_EXECUTION_ID`s.

| Field | Question to answer | Illustrative example |
| --- | --- | --- |
| Incident ID | Which incident does this document cover? | `INC-BATCH-042` |
| Job / environment | Where was the workload impacted? | `settlementImport`, production |
| Job instance | Which logical run shares identifying parameters? | `JOB_INSTANCE_ID = 812` |
| Execution attempts | Which runs failed, restarted, and recovered? | `JOB_EXECUTION_ID = 1451, 1452` |
| Step scope | Which manager step, worker step, and partitions? | `importWorker:partition0..11` |
| Customers / dependents | Who waited or received bad data? | End-of-day reconciliation report |
| Quantified impact | How late, and how many records affected? | 12 minutes late; 2 million records delayed |
| Impact confidence | Reconciled or only estimated? | Business-key reconciliation complete |

**Classify impact** across at least three dimensions: **availability/timeliness** (unavailable or late data), **correctness** (missing, duplicate, or incorrect values), and **resource/cost** (CPU, DB, broker, retries, impact on sibling workloads). A job reporting `COMPLETED` only proves batch execution finished per framework rules; it is insufficient to certify business accuracy.

Avoid vague statements like "many partitions failed." Write instead: "4/12 partitions `FAILED` in execution 1451; 8 partitions `COMPLETED`; post-restart state verified in execution 1452." When missing or duplicate counts are not yet known, explicitly state **under verification**, the verification method, and the owner—never declare safety before having evidence.

## 3. Preserve Evidence Immediately Once the System Stabilizes

After mitigating immediate impact, gather evidence on a **unified timeline** (prefer UTC, noting timezones explicitly if displaying local time). Minimum evidence set:

1. **Spring Batch metadata:** `JOB_INSTANCE_ID`, all related `JOB_EXECUTION_ID`s, `STEP_EXECUTION_ID`, `STEP_NAME`, statuses, start/end times, `EXIT_CODE`, `EXIT_MESSAGE`, and read/write/skip/rollback/commit counters.
2. **Deployment details:** application version, configuration changes (`gridSize`, `TaskExecutor`, chunk size, connection pools, pod/consumer counts), rollout timestamps, or feature toggles.
3. **Logs and traces:** initial exceptions, partition dispatch logs, timeouts/retries, correlation IDs, failover events; preserve event ordering and worker identities.
4. **Timestamped metrics:** throughput, per-chunk/partition durations, active threads, queue depths, broker ready/unacked counts, consumer counts, DB active/pending connections, lock waits, CPU/memory, GC, and error rates.
5. **Business evidence:** source/target record counts, per-partition and business-key reconciliations, watermarks, checkpoints, duplicate checks, and downstream impact.
6. **Operational actions:** stop/restart commands, scaling actions, config edits, rollbacks, communications, and hypotheses tested.

Use an incident repository with appropriate access controls; minimize copying personal data, credentials, raw payloads, or sensitive job parameters into reports. Link to retained logs/traces/dashboards, and save key snapshots before metric retention expires.

### Querying metadata with SQL

With the default Spring Batch schema, retrieve the status of a **specific execution** as follows:

```sql
-- :jobExecutionId is a SQL client/JDBC bind parameter.
SELECT
    je.JOB_EXECUTION_ID,
    je.JOB_INSTANCE_ID,
    je.STATUS,
    je.EXIT_CODE,
    je.CREATE_TIME,
    je.START_TIME,
    je.END_TIME,
    je.LAST_UPDATED
FROM BATCH_JOB_EXECUTION je
WHERE je.JOB_EXECUTION_ID = :jobExecutionId;
```

Query step and partition details for that execution:

```sql
SELECT
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.EXIT_CODE,
    se.CREATE_TIME,
    se.START_TIME,
    se.END_TIME,
    se.LAST_UPDATED,
    se.COMMIT_COUNT,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.READ_SKIP_COUNT,
    se.PROCESS_SKIP_COUNT,
    se.WRITE_SKIP_COUNT,
    se.ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION se
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY se.STEP_NAME, se.STEP_EXECUTION_ID;
```

For a specific partition group, add a filter matching your application's naming convention, such as `AND se.STEP_NAME LIKE 'importWorker:%'`. Partition names depend on configuration, so **do not assume every partition follows this pattern**. Tables may use a prefix other than `BATCH_`; the SQL above uses named parameters and must be adapted to your client/DB.

To compare runs of the **same job instance**:

```sql
SELECT
    je.JOB_EXECUTION_ID,
    je.STATUS,
    je.START_TIME,
    je.END_TIME,
    je.EXIT_CODE
FROM BATCH_JOB_EXECUTION je
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
ORDER BY je.JOB_EXECUTION_ID;
```

Repository counters and statuses reflect framework-recorded progress at snapshot time. They do not replace direct proof of records in target systems, especially when writers call external APIs outside transactions or multiple workers write to shared resources.

## 4. Build a Verifiable Timeline

Format timelines as **timestamp → observable event → evidence source → consequence/decision**. Never collapse *when failure began*, *when monitoring detected it*, *when operators acknowledged it*, *when mitigation ran*, and *when data actually recovered* into a single "resolved" timestamp.

Hypothetical example (all times UTC):

| Time | Event | Evidence |
| --- | --- | --- |
| 01:00 | `settlementImport` launched, planning 12 partitions | `BATCH_JOB_EXECUTION`, manager logs |
| 01:03 | Active workers rose; DB pool pinned at maximum | Executor and HikariCP metrics |
| 01:05 | Connection acquisition timeouts began; several workers started failing | Stack traces, `BATCH_STEP_EXECUTION` |
| 01:08 | Slow-job alert fired; on-call acknowledged | Alert history, incident channel |
| 01:11 | Throttled automatic retries within controlled scope | Runtime change, logs |
| 01:24 | Applied concurrency config verified as safe | Deployment/config audit |
| 01:30 | Executed controlled restart and verified partitions to rerun | New `JOB_EXECUTION_ID`, metadata |
| 01:42 | Job finished; outputs verified by business key | Job status, reconciliation report |

Here the SLA required delivery before **01:30 UTC**, resulting in a **12-minute** delay even though errors began earlier. If machine clocks drift across logs, use NTP/trace data and causal ordering to align them while noting uncertainty—do not claim millisecond precision when sources lack synchronized clocks.

The investigation flow can be represented as:

```mermaid
flowchart TD
    A[Detect and confirm impact] --> B[Mitigate impact and recover safely]
    B --> C[Lock execution, partition, and data scope]
    C --> D[Collect metadata, logs, metrics, config changes]
    D --> E[Build timeline; test hypotheses]
    E --> F[Document failure mechanism, root cause, contributing factors]
    F --> G[Define owned action items with acceptance evidence]
    G --> H[Verify via tests, drills, and production telemetry]
```

## 5. Identifying Causes: Trigger, Failure Mechanism, and Contributing Factors

A strong postmortem separates at least four layers:

| Analysis layer | Content | Illustration |
| --- | --- | --- |
| **Trigger** | What initiated the incident at that moment? | Rollout increasing concurrent worker count |
| **Failure mechanism** | Exact technical chain leading to impact | Concurrency exceeded DB capacity → connection acquire timeouts → retries → heavier load |
| **Contributing factors** | Why was the system vulnerable or slow to detect it? | Missing pool pending metric; no production-scale load test |
| **Detection / mitigation gaps** | What was missing to detect or bound damage? | Alerted only on job `FAILED`, missing backlog and deadline alerts |

Start from **facts**, form hypotheses, and test them against timelines and metrics. Avoid stopping at "DB slow was the root cause" without explaining why the DB slowed, why workers were uncapped, and why alerts failed to fire earlier.

Example causal chain analysis:

1. Worker concurrency parameters were raised to shorten completion time.
2. The database connection pool was not scaled proportionally while sibling workloads shared the DB.
3. Active workers held connections during chunk processing; remaining workers waited on the pool and timed out.
4. Retries of timed-out operations added further DB attempts, growing queues and latency.
5. Dashboards lacked a combined "connection pending + falling throughput" signal; alerts fired only after progress collapsed.

Remediation actions must match **each evidenced mechanism**: cap concurrency to the DB budget, load-test throughput and lock contention, enforce bounded timeouts/retries/backoff, add leading alerts, and verify impact via measurements. "Remind everyone to be careful when scaling" does not fix the technical conditions that caused the incident.

### Weighing evidence and uncertainty

Distinguish explicitly in the report:

- **Confirmed:** connection wait timeout logs appeared at 01:05 alongside rising pending metrics.
- **Highly likely:** increased concurrency worsened pool exhaustion; exact applied config version must still be cross-checked.
- **Unverified:** whether retries caused duplicate side effects in the external API; requires idempotency-key reconciliation.
- **Ruled out by evidence:** zero DB deadlocks recorded during the incident window (provided the right DB and window were queried).

Calibrate certainty accurately; an empty dashboard caused by dropped metrics never proves resources were healthy.

## 6. Scaling-Specific Root-Cause Checklist for Spring Batch

| Architecture / feature | Symptoms to investigate | Evidence or decisive questions |
| --- | --- | --- |
| **Multi-threaded step** | Duplicate outputs, unstable ordering, shared-state reader | Are reader/processor/writer thread-safe? Is state/connection/TX improperly shared? |
| **Parallel steps** | One step finishes early while job stays slow or fails | Step dependencies? DB/CPU/I/O contention across concurrent flows? |
| **Local partitioning** | Many `STARTING` partitions, queued tasks, executor rejections | `gridSize`, actual partitions, active/queued threads, queue capacity, rejection policy? |
| **Remote partitioning** | Growing message backlog, vanishing consumers, late results | Ready/unacked/redeliveries, worker heartbeats, broker acks, dispatch timeouts, worker logs? |
| **Partition skew** | A few partitions run vastly longer than siblings | Uneven data slices? Hot keys, range scans, lock contention? |
| **Retry / skip** | Retry storms, abnormal skips, climbing `ROLLBACK_COUNT` | Accurate retryable exceptions? Backoff, retry limit, skip limit, idempotency? |
| **Restart** | Reprocesses partial data, duplicates or drops records | `ExecutionContext`, checkpoints, identifying job params, writer idempotency, stable partition keys? |
| **Worker deployment** | Mixed worker versions, serialization/config errors | Image digests, config versions, rolling deploy state, payload/schema compatibility? |
| **Resource exhaustion** | Connection exhaustion, OOM, CPU throttling, long GC | Pool waits, container limits, DB locks, thread dumps, heap/GC metrics, connection caps? |

To distinguish a **pending partition** from one that started and wedged, combine `StepExecution` metadata with executor/broker state and processing progress. Spring Batch has no official `BatchStatus.PENDING`; `STARTING` may indicate a **pending candidate** but cannot prove the cause alone. `STARTED` with zero progress also warrants investigation, yet is not automatically pending. In your postmortem, document the classification rule and data sources clearly.

## 7. Verifying Data Correctness and Restartability

Recovering a job via restart and seeing `COMPLETED` still leaves a crucial question open: **is the data complete and free of duplicates?** You need an independent reconciliation strategy aligned with business rules:

| Verification check | Purpose | Notes |
| --- | --- | --- |
| Source/target counts by time window and partition | Catch missing rows or unexpected spikes | May differ if processors filter records; track `FILTER_COUNT` separately |
| Business-key matching | Detect missing or duplicate items | Use stable identifying keys; avoid relying on row counts alone |
| Checksums or business totals | Catch silent value corruption | Choose appropriate aggregation/normalization functions |
| Watermark/checkpoint inspection | Verify resume started at the right point | Distinguish committed checkpoints from in-memory state |
| External event/API reconciliation | Verify non-DB side effects | External APIs do not auto-roll back with batch transactions |
| Downstream impact verification | Confirm residual impact cleared | Reports and caches may need refreshing |

Safe processing models normally enforce **idempotency** at write boundaries. For example, when writing to summary tables, place a unique constraint on `(business_date, business_key)` and use upserts governed by business rules; when calling external services, pass durable idempotency keys so retries never duplicate side effects. Keys must bind to the **logical business unit that must happen once**, not merely `STEP_EXECUTION_ID`, since execution IDs change across restarts.

```text
Idempotency key (illustrative):
settlement:{businessDate}:{transactionId}:{operationType}

Avoid using:
settlement:{jobExecutionId}:{transactionId}
# Because restarts typically create a new JobExecution for the same work.
```

Define transaction boundaries across reader/processor/writer, chunk size, skip/retry policies, `ExecutionContext` persistence, and partition key stability across restarts. With remote partitioning, messaging transports can trigger redeliveries; design duplicate handling to be safe rather than assuming every message is delivered strictly once.

If bad data is found, document the **compensation plan**, affected record set, reconciliation criteria, duplicate-prevention controls on rerun, and data-change approver. Never launch a new job with arbitrary identifying parameters merely to "dodge" a failed execution state: that creates a separate `JobInstance` and discards intended restart semantics.

## 8. Ready-to-Use Postmortem Template

Teams can adopt the template below and scale depth to incident severity. Mark unconfirmed items as "Unverified" with an assigned owner.

```markdown
# Postmortem: [Incident ID] — [Short Title]

- Report status: Draft / Reviewed / Closed
- Date and timezone: [YYYY-MM-DD, UTC]
- Job / environment / version: [...]
- JOB_INSTANCE_ID: [...]
- Related JOB_EXECUTION_IDs: [...]
- Investigation lead / reviewers: [...]
- Severity / SLA impact: [...]

## Summary and Impact
- What happened (2–4 factual sentences, no speculation):
- Impact start / detection / mitigation / recovery timestamps:
- Affected partitions, records, systems, and users:
- Data reconciliation result (method + evidence):
- Open uncertainties:

## Timeline (UTC)
| Time | Observation / decision | Evidence source |
| --- | --- | --- |
| ... | ... | ... |

## Analysis
- Trigger:
- Failure mechanism (evidence-backed causal chain):
- Contributing factors:
- Why alerts/load limits failed to prevent the incident:
- Hypotheses tested and conclusions:
- Missing telemetry signals:

## Response and Recovery
- Mitigations applied:
- Concurrency, retry, timeout, or deployment changes:
- How safe restart was verified:
- Output reconciliation results and residual impact:

## What Worked Well / What Needs Improvement
- Mechanisms that helped detect or limit damage:
- Factors that slowed triage or widened impact:

## Preventive Actions
| Action ID | Specific deliverable | Owner | Due date | Verification method |
| --- | --- | --- | --- | --- |
| A1 | ... | ... | ... | ... |

## Post-Closure Verification
- Tests/load tests/chaos drills executed:
- Metrics confirming effectiveness:
- Residual risks and tracking plan:
- Links to dashboards, logs, incident ticket, PRs, reconciliation evidence:
```

A template never substitutes for real evidence. Link directly to `JOB_EXECUTION_ID`s, queries executed (scrubbed of secrets), timestamped metric charts, and verifiable reconciliation results.

## 9. Filled-In Postmortem Example: Scaling Workers Exhausted the DB Pool

**This is an illustrative scenario, not telemetry from a real production system.**

**Summary:** Job `settlementImport` splits 2 million records into 12 partitions. After a deployment, concurrency was raised from 4 to 12 while the shared connection pool stayed capped at 6. DB connection waits climbed, several chunks timed out, and the job failed. Delivery missed SLA by 12 minutes. Operations recovered by throttling concurrency back, executing a controlled restart, and reconciling outputs.

**Impact:** in `JOB_EXECUTION_ID=1451`, 8/12 partitions `COMPLETED` and 4/12 `FAILED`. Records from the four failed partitions arrived late. Final data was delivered at 01:42 UTC instead of 01:30 UTC; after restart and full business-key checks within scope, zero missing or duplicate records were found. This safety claim rests on reconciliation in the illustrative scenario and cannot be inferred solely from `COMPLETED`.

**Evidence:** the concurrency bump appeared in config history prior to 01:00; starting at 01:03, pool usage pinned at max while threads waiting on connections rose; timeouts began at 01:05; `ROLLBACK_COUNT` rose on failing partitions while throughput fell. DB metrics showed zero deadlocks during the incident window, focusing investigation on connection contention and retries.

**Failure mechanism:** concurrent active partitions exceeded the true connection budget. As workers waited to borrow connections, they tied up worker threads and stretched chunk durations; retries on timed-out operations kept load elevated. Lacking alerts on `connection pending` plus throughput meant the team engaged only after significant time was lost.

**Recovery:** lowered concurrency back to a level verified within DB capacity, inspected completed partitions and failure states, and triggered standard Spring Batch restart on the same job instance once preconditions held. The team reconciled outputs by business key, verified side effects, and confirmed downstream systems caught up before closing.

**Action items:**

| ID | Action | Owner (role) | Illustrative due date | Completion criteria |
| --- | --- | --- | --- | --- |
| A1 | Bind max concurrent workers to connection pool budget with headroom for sibling workloads | Platform | T+2 days | Load test passes with zero connection timeouts at target rate |
| A2 | Add composite alert combining queue backlog, throughput, and DB pool pending | SRE | T+5 days | Drill confirms alert fires before SLA breach |
| A3 | Standardize retry limits, backoff, and DB exception classification | Batch team | T+7 days | Fault injection produces zero retry storms; non-retryables fail fast |
| A4 | Add restart tests covering mid-chunk partition failures and idempotent writers | Batch team | T+10 days | Reconciliation finds zero missing/duplicate rows in fault scenario |
| A5 | Add capacity review and rollback steps to rollout checklist | Release owner | T+7 days | Concurrency changes require attached capacity-test evidence |

Note: `T+...` offsets are illustrative deadlines counted from postmortem sign-off; convert them into concrete dates and assign **a single accountable person** per action. "Lowering concurrency" was an immediate mitigation; long-term prevention requires capacity planning, retry governance, observability, and bad-data handling.

## 10. Verifiable Improvement Actions

Action items must describe **observable system changes** rather than vague intentions. Writing "Add an alert firing when queue depth rises for three consecutive intervals with zero throughput while job is `STARTED`, tested via chaos drill" is far better than "Improve monitoring." Tune thresholds to partition size, chunk duration, cold-start latency, and SLAs.

Prioritize action categories:

1. **Prevent recurrence:** thread safety guards, business keys, idempotency, concurrency caps, connection budgets, retries/backoff, explicit timeouts.
2. **Limit blast radius:** circuit breakers or backpressure where applicable, safe stop/restart controls, workload isolation, verified config rollbacks.
3. **Detect earlier:** throughput, partition progress, retries/rollbacks, queue backlogs, worker health, DB pool pending, SLA burn rates.
4. **Shorten recovery:** runbooks keyed by `JOB_EXECUTION_ID`, per-partition dashboards, automated reconciliation scripts, practiced recovery drills.
5. **Verify improvements:** concurrency tests, fault injection, load tests with downstream traffic, worker-kill drills, and resource-constrained restarts.

Every action needs an **owner, due date, acceptance criteria, and proof**: pull request, live config, test report, or post-rollout metric graphs. If an action is deferred, record the accepted risk and decision maker.

## 11. Measuring Response Quality and Learning Across Incidents

To compare multiple postmortems over time, teams can track:

| Metric | Definition / measurement |
| --- | --- |
| **Time to detect** | From impact start until system detection; mark any estimated timestamps |
| **Time to mitigate** | From detection until effective impact-reducing mitigation takes effect |
| **Time to restore** | From impact start until data/service meets recovery criteria |
| **SLA breach duration** | Duration past the agreed delivery deadline |
| **Max queue backlog** | Peak queue depth at matching timestamp, separating ready vs. in-flight |
| **Partition skew** | Duration/volume spread across partitions; use percentiles rather than averages alone |
| **Retry/rollback pressure** | Ratio of retries, rollbacks, and timeouts per unit of work |
| **Data reconciliation result** | Residual missing/duplicate/corrupt records post-recovery |
| **Action completion** | Actions accepted on time with proven effectiveness |

Never use MTTR alone to evaluate individuals; recovery duration depends heavily on incident complexity and blast radius. What matters is **improving detection speed, data reliability, and verifiable recoverability**.

A postmortem is **eligible to close** once impact is quantified and reconciled, the timeline is backed by evidence, the failure mechanism is explained at an actionable level, open uncertainties are documented, and preventive actions have owners and acceptance criteria. Implementation of actions can proceed after report sign-off; continue tracking until verified in the appropriate environment.

## 12. Practice Exercise

A batch job has 16 partitions running across 4 remote workers. After a deployment, the broker reports 12 ready messages and 4 in-flight. The repository shows 4 partitions `STARTED` and 12 `STARTING`; 10 minutes later, 2 partitions become `FAILED`, and downstream systems report missing data. Logs show `connection timeout` and redeliveries. The team restarted the job, which eventually reached `COMPLETED`.

Draft a postmortem outline covering: (a) which `JOB_EXECUTION_ID`s must be collected; (b) at least three failure-mechanism hypotheses along with distinguishing evidence; (c) how to tell whether the 12 partitions are genuinely queued or already picked up; (d) how to verify post-restart data; and (e) three action items with acceptance criteria.

**Hints:** inspect old and new executions under the same `JOB_INSTANCE_ID`; correlate `StepExecution` with ready/in-flight counts, consumer health, and dispatch traces; inspect DB connections, worker counts, timeouts/retries, and commit intervals; reconcile business keys and side effects rather than trusting `COMPLETED`; write action items for capacity testing, progress-based alerts, and restart/idempotency testing. The facts provided **are insufficient** to confirm a single root cause, and redelivery alone does not prove duplicate writes occurred.

---

**Operational takeaway:** a strong postmortem connects **specific executions → evidence-backed timeline → business impact → technical mechanism → verified actions**. For scaled Spring Batch, inspect step/partition states, dispatch pipelines, system resources, and post-retry/restart data correctness together. Doing so turns every incident firefight into measurable improvements for future runs.
