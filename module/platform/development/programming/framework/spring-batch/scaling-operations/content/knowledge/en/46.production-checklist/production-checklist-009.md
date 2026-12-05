# Production Checklist: Have Network and Node Failures Been Tested in Spring Batch?

## 1. Testing Objective

A Spring Batch job processing millions of records can run smoothly under normal conditions yet fail when **networks jitter, workers lose connectivity, brokers fail over leaders, managers get killed, or databases become temporarily unreachable**. With large workloads, multiple threads, parallel steps, partitioning, or remote chunking, any of these failures can strike right when a transaction commits, a message is sent, or a checkpoint is about to be saved.

In the **`SPRING_BATCH_SCALING_OPERATIONS`** module, the **Production Checklist** chapter requires proving fault tolerance based on **evidence-backed test runs**. The item "**Network and node failures tested**" can be marked complete only once the system has been tested across critical failure windows, can determine final state, and can recover per runbook without losing data or creating unintended business side effects.

The ultimate goal is answering five questions:

1. When a connection or node drops abruptly, does **the job stop, retry, wait, or continue** per the defined contract?
2. If failure strikes after **writing results** but before **acknowledging the message / updating metadata**, are duplicates prevented?
3. If `JobRepository` still shows `STARTED` after a process dies, how does the operator recover it?
4. Do throughput degradation, recovery time, and pressure on shared resources stay within accepted thresholds?
5. Are logs, metrics, `JobExecutionId`, `StepExecutionId`, partition/chunk IDs, and reconciliation reports complete enough to prove the outcome?

Proving that Kubernetes spun up a new pod or that a message reappeared on a queue is not enough. **A restarted node does not equal a batch job with accurate business results.**

## 2. Failure Map by Spring Batch Architecture

Different architectures fail in different places. Before running chaos tests, diagram your actual job flow and pinpoint who owns transactions, checkpoints, and message acknowledgements.

```mermaid
flowchart LR
    J[Job launcher / scheduler] --> M[Manager / coordinator]
    M <--> R[(JobRepository DB)]
    M <-->|Request / reply| B[Message broker]
    B <-->|Request / reply| W1[Worker node A]
    B <-->|Request / reply| W2[Worker node B]
    W1 <--> S[(Source DB / storage)]
    W2 <--> S
    W1 --> O[(Output DB / API)]
    W2 --> O
    W1 <--> R
    W2 <--> R
```

This diagram illustrates **remote partitioning**; some deployments poll repository state instead of using a reply channel. In **remote chunking**, the manager typically reads items and ships chunk payloads to workers, placing the manager-to-broker link directly on the primary data path. With **multi-threaded steps** and **parallel steps**, threads inside the same JVM share single-node crash risk while DB/API links remain external failure points.

| Failing Component | Symptom to Test | Real Risk |
|---|---|---|
| Worker JVM/pod/node | Worker vanishes mid-chunk or mid-partition | Chunk reprocessed, stalled partition, results committed with no reply |
| Manager JVM/node | Job loses its coordinator while workers still run | Job status stays `STARTED`, multiple managers attempt to claim the job |
| Broker or request channel | Requests lost, ACKs dropped, replies missing | Message redelivery, false timeouts, delayed or duplicate execution directives |
| `JobRepository` DB | Checkpoint write fails, metadata transaction fails | Job cannot confirm new state even though target data may already be written |
| Source DB / object storage | Reader timeouts, lost session, mutating snapshot | Skipped items, retries reading wrong offset, unstable partitions |
| Output DB | Writer times out right at commit | Client does not know whether transaction succeeded; risk of double writes |
| Downstream API | DNS errors, connection resets, 429/503, timeouts | Retry storms, side effects from requests downstream already applied |
| Cross-zone network | Some workers reach the DB while others cannot | Partial failures and ambiguous states harder to distinguish than total outages |

**Asymmetric network loss**, extreme latency, and *network partitions* must also be tested: they can be worse than immediate connection-refused errors, because the manager assumes a worker is dead while the worker continues writing data.

## 3. Define Pass Criteria Before Testing: Invariants to Preserve

No single retry configuration fits every job. Pre-define invariants and acceptance thresholds for your specific business domain.

### 3.1. Data Correctness

For a fixed input dataset, define:

- `N`: number of valid, **unique** records expected to be processed.
- `S`: number of business records successfully written/applied, counted by unique key.
- `Q`: number of records classified as errors and routed to quarantine/skip **under an approved policy**.
- `U`: number of records not yet processed or reconciled.

The completion gate for a successful campaign is typically:

\[
N = S + Q, \qquad U = 0, \qquad DuplicateSideEffects = 0
\]

Never simply sum `readCount` or `writeCount` across `JobExecution` attempts: retries, rollbacks, and restarts mean those counters **do not necessarily equal unique business entities**. Instead, reconcile by business key, watermark, or locked manifest. `Q` is acceptable only when business policy permits audited skips; for domains prohibiting any dropped transaction, `Q` must equal 0.

### 3.2. Recoverability and State Integrity

Recommended acceptance criteria:

| Criterion | PASS Condition Defined Before Testing |
|---|---|
| Zero data loss | 100% of manifest records have a final status or explicit pending reason |
| Zero duplicate side effects | Unique business keys, versioning/CAS, or idempotency tokens prove no double application |
| Valid restarts | After recovery/restart, failed partitions resume from stable checkpoints; completed partitions are not re-applied unexpectedly |
| No unintended concurrent runs | No two active coordinators execute the same `JobInstance` unless explicitly allowed |
| Bounded failures | Retries, backoff, circuit breakers/timeouts, and DLQs engage; zero infinite loops |
| Observability | Root cause, failing node, `JobExecutionId`, `StepExecutionId`, initial error, and recovery timestamp are traceable |
| RTO and backlog | Recovery completes within business-agreed RTO/SLO |
| Primary workload protected | Pools, CPU, broker lag, and downstream latency remain within operational bounds |

**RPO/RTO must be set by product/business requirements:** financial batches may allow zero loss of accepted results, whereas an analytics batch recomputable from a snapshot might accept rerunning the period. Never slap a generic threshold like "must recover in 30 seconds" onto every system.

## 4. Prepare the Fault-Testing Environment

Test in staging or an isolated test environment **architecturally matching production** in broker type, app version, transaction manager, replica count, connection pools, timeouts, and restart settings. Use synthetic or anonymized data with checksums and business keys for reconciliation.

Before injecting faults, record:

1. **Versions/runtime:** Spring Batch, Spring Framework/Boot, JDK, broker, DB driver, and manager/worker images; avoid testing one version and deploying another.
2. **Topology:** manager and worker counts, nodes/zones, queues/topics, metadata DB location, and source/target replication/failover setup.
3. **Immutable inputs:** snapshot or manifest, item count, partition ranges, sample payload hashes; separate test inputs from background load.
4. **Timing configuration:** connect timeouts, socket/read timeouts, broker heartbeats, transaction timeouts, retry counts, backoff, poll intervals, job timeouts, and shutdown grace periods.
5. **Load settings:** thread counts, partitions, chunk size, `gridSize`, broker prefetch, `DataSource` pools, and downstream limits.
6. **Fault detection:** alerts for long-running `STARTED` jobs, stale worker heartbeats, consumer lag, exhausted retries, and unreconciled records.
7. **Recovery mechanisms:** scripts/runbooks to restart workers, restore connectivity, inspect repository state, and restart the right `JobInstance`.

Run at least one clean baseline without faults, then repeat the exact same manifest under fault conditions. If the baseline itself is inaccurate, chaos test results prove nothing.

### Sample Test Record Template

```yaml
testId: NET-WORKER-03
scenario: worker_lost_after_business_commit_before_ack
environment: staging-isolated
jobName: dailySettlementJob
jobInstanceKey: "businessDate=2026-11-20"
inputManifest: manifest-sha256-illustrative
injectionPoint: after_commit_before_ack
expectedBehavior:
  - worker_or_manager_detects_failure
  - no_duplicate_business_effect
  - execution_can_be_recovered_or_restarted
  - all_input_ids_accounted_for
evidence:
  - job_execution_and_step_execution_ids
  - broker_delivery_history
  - output_unique_key_count
  - before_after_dashboards
result: PENDING
```

This is an illustrative schema for internal test reports, **not** a Spring Batch YAML configuration schema.

## 5. Minimum Fault Matrix to Execute

Each row needs a test ID, fault mechanism, injection window, expected behavior, and reconciliation result. These tests can be automated using a test harness, Toxiproxy, Chaos Mesh, network policies, or fault-injection hooks. Never run connection-breaking commands in production without an approved change procedure.

| ID | Fault Injection Scenario | PASS Proof |
|---|---|---|
| N01 | Block **worker → source DB** before initial read | Bounded timeout; retry/backoff or explicit fail; no lost cursor/partition |
| N02 | Reset source DB connection **after read** but before checkpoint | Restarted reader re-reads exact dataset with zero skipped items |
| N03 | Block **worker → output DB** before transaction commit | Rollback or indeterminate status handled cleanly; no half-committed chunks |
| N04 | Sever output DB link **right as commit/ack returns** | Ambiguous state reconciled via business key; zero double writes |
| N05 | Block **worker → JobRepository** after business side effect completes | Desynced metadata detected; recovery/restart creates no duplicates |
| N06 | Block **manager ↔ broker** while dispatching partitions/chunks | Unconfirmed requests never treated as complete; system recovers or fails cleanly |
| N07 | Drop **reply/ACK** after worker finishes | Manager does not misread outcome just from missing reply; redelivery causes no duplicate effects |
| N08 | Inject high latency/packet loss between manager and workers | Bounded timeouts, retry budgets, and backpressure; no thread/pool exhaustion |
| N09 | Broker restart/failover while requests remain unacked | Zero lost work after broker recovery; reprocessing is idempotent |
| N10 | Kill **worker** mid-read/process/write | Uncommitted chunk reprocessed; final state and data accurate |
| N11 | Kill **worker** post-commit but pre-ACK/reply | One or more physical deliveries still yield one logical business result |
| N12 | Kill **manager** while partitions remain `STARTED` | Runbook detects orphaned execution, recovers state, and restarts properly |
| N13 | Kill **manager** after all workers finish but before aggregation | No duplicate job/campaign or needless replay of all partitions |
| N14 | Worker node drained/redeployed with graceful shutdown | Stop/complete state settles cleanly within grace period; fallback plan if exceeded |
| N15 | Lose an availability zone or worker group | Survivors continue if designed for it; failed partitions reclaimed safely |
| N16 | `JobRepository` DB disconnects and recovers | No false "success" states; metadata reconciled before restart |
| N17 | Downstream API slows or returns 429/503 across workers | Retry storm prevented via jitter, quotas, circuit/backpressure; primary SLA holds |
| N18 | Network split leaves **worker running** while manager loses heartbeat | Prevents dual ownership/side effects; reconciliation workflow handles reconnect |

Mark **PASS** only after verifying both system behavior **and** final data reconciliation. Any test still `FAILED` or lacking evidence must remain failed—never waive it simply because a manual rerun succeeded later.

## 6. Precision Timing Exposes Real Safety Bugs

Randomly killing a pod is necessary but **insufficient**. In batch workloads, failure windows aligned with transactions and message acknowledgements are where missing or duplicate data hides.

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as Output DB
    participant R as JobRepository
    M->>B: Send partition/chunk request
    B->>W: Deliver request
    W->>D: Write business data
    Note over W,D: Point A: failure before commit
    D-->>W: Commit succeeded
    Note over W,D: Point B: failure after commit
    W->>R: Update metadata/checkpoint
    Note over W,R: Point C: metadata failure
    W-->>B: Send ACK/reply per config
    Note over W,B: Point D: lost ACK or reply
    B-->>M: Return status
    Note over M,B: Point E: manager dies before aggregation
```

**Point A:** transaction has not committed; data rolls back and is reprocessed per policy. If an external REST call fired before commit, that REST side effect may already exist and requires duplicate protection.

**Point B:** DB committed, yet ACK/reply has not occurred. After redelivery, a worker **may encounter the exact same record again**. To stay safe, writers need unique business keys, conditional upserts, state/version guards, or outboxes.

**Point C:** `JobRepository` falls out of sync with target progress. When the repository and business DB use separate transaction managers, there is no automatic atomicity between them unless explicitly engineered. Reconcile results and checkpoints before recovering.

**Point D:** the broker can redeliver a request because ACK never arrived, even though the worker succeeded. An ACK itself does not prove exactly-once side effects; deduplication belongs to business logic and/or protocol design.

**Point E:** workers finished, yet the manager never persisted full aggregation. When the manager recovers, it must not blindly re-dispatch every partition/chunk from scratch.

For repeatable timing injection, add *test-only fault hooks* at these points or use a proxy that drops connections on events. Enable hooks strictly in test profiles—never ship dangerous fault-control flags in production runtime.

## 7. Node Failure Scenario: Worker Disappears

In a multi-threaded step, one dead JVM kills every thread in that process. With remote partitioning, only specific `StepExecution`s may be affected while the manager and sibling workers keep running. Recovery depends on repository state and message transport.

Test procedure:

1. Build a manifest of 20,000 items with unique business keys across enough partitions that work stays active during fault injection.
2. Start the job and record `JobExecutionId`, `StepExecutionId`, and the partition name of the target worker.
3. Inject faults in three separate windows: **before chunk commit**, **after chunk commit**, and **after worker completion but before reply/ACK**.
4. Observe how the manager detects failure: timeout, reply channel, `JobRepository` polling, or broker redelivery.
5. Restore the worker; if the job stays non-restartable, run your version's orphaned-execution recovery runbook.
6. Reconcile the manifest against output unique keys, skip logs, outboxes, and audit trails—never inspect `COMPLETED` status alone.

For **remote partitioning**, each worker must receive the exact partition context, readers must scan deterministic ranges/files/tenants, and partition names must remain identical when restarting the same `JobInstance`. For **remote chunking**, ensure chunk requests carry correlation IDs and idempotent consumers; because the manager reads source items, a manager crash affects chunk splitting and reader checkpoints.

**Never treat "the broker delivers a message to one consumer at a time" as a guarantee of exactly-once business execution.** When a worker dies after committing, the broker can redeliver the same message and the writer must survive it cleanly.

### Example Staging Cluster Command

In Kubernetes, target only the test job's worker pod, logging the exact pod name and timestamp first:

```bash
# Only run against confirmed staging kube-context and namespace.
kubectl --context staging --namespace batch-test get pods -l app=batch-worker

# Replace <worker-pod> with the actual pod name belonging to the test workload.
kubectl --context staging --namespace batch-test delete pod <worker-pod> --grace-period=0 --force
```

This simulates abrupt node loss in an isolated environment. Always verify selectors/labels and namespaces; `delete pod` may prompt the controller to spawn a replacement pod. This command **does not verify data accuracy** and does not simulate all physical node failures. To test graceful rolling drains, run separate tests covering shutdown hooks, termination grace periods, and realistic chunk-commit times.

## 8. Node Failure Scenario: Manager Dies and `JobExecution` Hangs

Controlled job stops differ fundamentally from abrupt kills:

- With **graceful stop**, `JobOperator.stop(...)` sends a stop signal; the framework records stopped state once control returns to a safe stopping point. A stop signal does not instantly interrupt a hung JDBC or HTTP call.
- With **JVM crashes, OOMs, or forced kills**, the framework may **not have time** to update `JobExecution`/`StepExecution` status; executions can stay `STARTED` with no live process running.

Per Spring Batch 6 documentation, `JobOperator` provides **`recover(jobExecution)`** to recover executions after an abnormal process crash before calling **`restart(...)`** when appropriate. In Spring Batch 5.x or configurations lacking this API, follow your deployed version's official operational recovery procedure; never manually alter statuses via SQL just to unblock restart without confirming whether workers are still alive, checkpoints are valid, and how far data committed.

Manager-failure runbook steps:

1. Confirm **no old manager instance is still executing** the same job; prevent two coordinators from racing to restart one `JobInstance`.
2. Check whether brokers and workers are still active—especially if only the manager lost network while workers still write to the DB.
3. Gather `JobExecution` status, every `StepExecution`, last update timestamps, exit messages, and watermarks/manifests.
4. Reconcile business output against the last committed step; decide whether to recover, restart, or investigate first based on integrity.
5. Invoke `JobOperator.recover(...)`/`restart(...)` **when supported by version and state**; track progress through the new `JobExecution` under the target `JobInstance`.
6. Confirm no extra partitions outside the manifest were created and zero duplicate side effects occurred.

Never supply fresh job parameters just to route around a stuck `STARTED` execution: doing so can create a new `JobInstance` and reprocess everything while old workers are still active.

## 9. Network Failure Scenarios: Broker, Repository, Source, and Target

### 9.1. Broker Disconnect or Failover

Measure three boundaries: *request not yet published*, *request accepted by broker but unacked by worker*, and *worker finished but reply never reached manager*. With RabbitMQ, understand publisher confirms and consumer ACKs; with Kafka, understand producer ACKs, consumer offset commits, and transactions if used. Each acknowledgement guards only **one specific boundary**—never proving the output DB committed.

On request/RPC timeouts, enforce finite timeouts and check `StepExecution` state before re-dispatching. Never create infinite dead-letter/replay loops for failed partition/chunk requests. In remote chunking, messages carry chunk data; the broker must enforce design durability and backpressure, while consumers must handle redelivery safely.

### 9.2. `JobRepository` Unreachable

`JobRepository` is essential for coordination and restarts. When the repository DB disconnects, workers can fail creating/updating `StepExecution`, `ExecutionContext`, or terminal status. Never treat a finished business DB write as sufficient to mark a job complete.

Verify transaction boundaries, connection pools, timeouts, and metadata recovery once the DB returns. When manager and workers share a repository, ensure matching schemas and compatible configurations. Surface **stale metadata** explicitly rather than showing `COMPLETED` from unverified cached state.

### 9.3. Network to Source DB or Object Storage

A reader may fetch rows from the source before chunk commit, or advance an in-memory cursor before throwing an exception. When retrying `read()`, the reader can skip records if its contract does not guarantee safe replay. Inject faults between reads and right inside `read()` failures; verify every item by business key after restart.

For object storage, watch for expiring pre-signed URLs, objects mutated mid-run, pagination continuation tokens, and manifest stability. Never change partition ranges or file lists on a restarting `JobInstance`.

### 9.4. Network to Output DB or API

Handle **ambiguous timeouts** with idempotency rules. For instance, a payment API may accept a request and drop the connection before returning the response; retrying without an idempotency key risks double-charging. For DBs, use unique constraints on business keys, conditional `INSERT ... ON CONFLICT`/upserts, or version checks per business rules.

Never place a non-rollbackable HTTP call right before transaction commit assuming a Spring Batch rollback undoes external effects. If events must reach a broker after DB writes, consider a **transactional outbox** for safe publish retries; consumers still need deduplication.

## 10. Test Retries, Backoff, and Resource Protection

Fault tolerance does not mean **retrying forever**. In a partitioned system, 20 workers losing API connectivity together can unleash thousands of retry requests within seconds once downstream recovers.

| Configuration | What to Test | Anomaly Signals |
|---|---|---|
| Connect/read timeouts | How quickly does a thread exit a hung call? | Workers hold connections indefinitely |
| Retry counts and total budget | Max real attempts across step + client + broker? | Nested retries multiply request counts |
| Exponential backoff + jitter | Do workers stagger retry timestamps? | Workers retry in lockstep |
| Connection pools | When DB drops, do threads exhaust all pool slots? | Pool waits and saturation slow unrelated jobs |
| Broker prefetch / consumer concurrency | Does backlog grow within bounds? | Millions of requests fetched without capacity to process |
| Circuit breakers / fail-fast | Do prolonged outages halt cleanly in time? | Retry storms, unbounded disk/log/queue growth |
| DLQ / quarantine | Do exhausted items keep audit trails without looping? | Poison messages re-dispatched endlessly |

Hypothetical example: 12 concurrent partitions each have an HTTP client retrying up to 3 times per call, wrapped by a step retrying up to 4 times. When both layers trigger, **one failing item can generate up to 12 HTTP requests**. Dashboards must therefore track **actual downstream requests**, not just Spring Batch retry counters.

Bound retries by error class: timeouts/503s may retry with backoff; schema mismatches, validation failures, or deterministic auth errors should fail or skip per rules. Compute worst-case retry duration and compare against the batch SLA and remaining headroom before the next operational window.

## 11. Inspect State and Reconcile via SQL

For Spring Batch using **JDBC `JobRepository`** and standard metadata schemas, start with inspection queries like these. Table prefixes, schemas, and dialects vary—adapt to your real environment.

```sql
-- All executions of the job instance under investigation.
SELECT JOB_EXECUTION_ID, JOB_INSTANCE_ID, STATUS, EXIT_CODE,
       START_TIME, END_TIME, LAST_UPDATED
FROM BATCH_JOB_EXECUTION
WHERE JOB_INSTANCE_ID = :job_instance_id
ORDER BY JOB_EXECUTION_ID DESC;

-- Steps/partitions in a single execution.
SELECT STEP_EXECUTION_ID, JOB_EXECUTION_ID, STEP_NAME, STATUS,
       READ_COUNT, WRITE_COUNT, COMMIT_COUNT, ROLLBACK_COUNT,
       START_TIME, END_TIME, LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :job_execution_id
ORDER BY STEP_NAME, STEP_EXECUTION_ID;
```

Do not rely on `STATUS` alone: `STARTED` after a crash can be the last persisted state rather than proof a process is alive. Check worker processes, broker deliveries, and business outputs before choosing recover/restart.

Output reconciliation should query business tables or outboxes keyed by **unique identifiers**. Illustrative PostgreSQL example:

```sql
-- How many times was a logical item written in this period's output?
SELECT period_id, business_id, COUNT(*) AS versions
FROM settlement_result
WHERE period_id = :period_id
GROUP BY period_id, business_id
HAVING COUNT(*) > 1;

-- Total unique entities written successfully.
SELECT COUNT(DISTINCT business_id) AS unique_success
FROM settlement_result
WHERE period_id = :period_id AND status = 'SUCCESS';
```

`COUNT(*) > 1` signals a duplicate only if your data model expects one row per `(period_id, business_id)`; if valid multi-version rows exist, adjust the query to your business key. An additional left-join reconciliation against the manifest reveals **missing items** even when duplicates are zero.

Some lightweight jobs use a **resourceless repository**. That mechanism is unsuitable for proving durable restarts after node loss because metadata is not persisted. For deployments requiring restarts or remote partitioning, confirm the repository is genuinely persistent and reachable by all relevant workers.

## 12. Standard Runbook for Each Fault Test

### Before Injecting the Fault

1. Select the exact test cluster/namespace/tenant; confirm service and data restoration works.
2. Lock the input manifest, `JobInstance`-identifying parameters, expected counts, checksums, and business keys.
3. Capture baseline pod states, queue/topic lag, connection pools, `JobRepository`, and baseline metrics.
4. Choose the fault window: pre-read, pre-commit, post-commit, pre-reply/ACK, or mid-restart.
5. Assign an **observer**, network rollback steps, and a time limit to abort if unrelated systems are impacted.

### During Fault Injection

1. Log exact start/end timestamps, impacted node/service/link, fault type, and duration.
2. Collect `JobExecutionId`, `StepExecutionId`, partition/chunk IDs, correlation IDs, exceptions, and retry counts.
3. Watch job status, queue backlog, redeliveries, throughput, and resources; flag retry loops or dual coordinators.
4. End fault injection on schedule—never extend it blindly just because an expected symptom has not appeared yet.

### After Restoring Connectivity or Nodes

1. Confirm all needed dependencies are healthy and stale workers are no longer running before restarting the same work.
2. Inspect repository state and business output before deciding to restart.
3. Recover/restart the execution using your version's official API/runbook; never spawn a new `JobInstance` or hand-edit DB metadata to bypass failures.
4. Monitor through terminal completion and reconcile against the manifest, unique keys, allowed error counts, checksums, and audit trails.
5. Archive evidence and compare RTO, throughput, rollbacks, retry storms, and impact on primary workloads against PASS criteria.

### Sample Test Results Table

| Test ID | Fault Window | Job Outcome | Data Drift | Recovery | Conclusion |
|---|---|---|---|---|---|
| N10 | Worker killed pre-commit | `FAILED` then restarted cleanly | 0 lost items, 0 duplicate effects | Within RTO | PASS with evidence |
| N11 | Worker killed post-commit | Request redelivered | 0 duplicate effects via idempotency | Within RTO | PASS with evidence |
| N12 | Manager killed mid-job | `STARTED` needs investigation | Not yet reconciled | Not yet recovered | **PENDING**, incomplete |

These rows **illustrate record-keeping**, not actual test output from your system. Keep status as `PENDING` until logs and final reconciliation exist.

## 13. Metrics, Logs, and Alerts Sufficient for Distributed Triage

| Group | Collect | Used to Decide |
|---|---|---|
| Job | `jobExecutionId`, status, elapsed time, last update, exit message | Is the job running or is metadata stale? |
| Step/partition | `stepExecutionId`, partition name, read/write/skip/rollback counts | Which part failed; is there skew or skipped work? |
| Broker | Publish confirms, consumer ACKs, redelivery count, queue/topic lag, DLQ | Did dispatch, ACK, or processing fail? |
| Worker | Worker ID, pod UID, node, restart count, thread pool, CPU, memory | Did worker crash, OOM, get evicted, or only lose network? |
| DB/source/output | Pool saturation, p95/p99 latency, transaction rollbacks, lock waits | Are retries saturating shared resources? |
| Downstream | HTTP status, latency, timeouts, idempotency keys, rate limits | Did side effects occur and are they retried safely? |
| Reconciliation | Expected unique IDs, success, quarantine, missing, duplicates | Are closure gates for the job/campaign satisfied? |

Provide a dashboard keyed by `jobName` and `jobExecutionId` supporting drill-downs to partitions/workers and correlation IDs. Avoid placing sensitive business IDs or millions of partition IDs into high-cardinality Prometheus labels; store granular IDs in structured logs/traces under proper security and retention controls.

Suggested alerts: `JobExecution` stuck in `STARTED` with no progress/heartbeat past threshold; a partition running several multiples slower than median; surging exhausted retries; rising broker DLQ; near-saturated pools; output reconciliation finding missing or duplicate records. Derive concrete thresholds from SLAs and baseline behavior rather than copying numbers across jobs blindly.

## 14. Anti-Patterns That Look Like PASS in Test Yet Break in Production

**Testing only pod auto-restart:** Kubernetes pod replacement does not guarantee safe checkpoints. Reconcile final output after the entire job finishes.

**Disconnecting only before writes start:** misses the *committed-but-lost-ACK* window—the exact window deciding whether side effects duplicate.

**Infinite retries on all errors:** hides `FAILED` jobs while triggering retry storms, hung batches, and DB/API overload. Enforce timeouts, retry budgets, and fail/quarantine cutoffs.

**Concluding zero data loss from `readCount == writeCount`:** with skips, filters, restarts, rollbacks, multiple partitions, or upserts, raw counters do not equal unique business IDs.

**Creating fresh job parameters to bypass a hung execution:** spawns a parallel `JobInstance` over the same data so both streams write concurrently.

**Updating `BATCH_JOB_EXECUTION.STATUS` via SQL while workers are still alive:** a new manager treats the job as failed while old workers continue writing. Verify ownership and live state before recovering.

**Failing to lock the partition manifest:** recomputing ranges from `MAX(id)` after node-failure restarts can duplicate or miss rows.

**Triggering un-idempotent side effects inside `ItemProcessor`:** chunk rollbacks do not undo external APIs, and worker redelivery will invoke them again.

**Testing only one failure mode:** network splits, slow networks, abrupt crashes, and graceful shutdowns must all be tested separately because they produce distinct failure states.

## 15. Practice Scenario: 8-Worker Order Reconciliation

A nightly remote-partitioning system processes 2 million orders: the manager dispatches 32 partitions over RabbitMQ, and 8 workers read from PostgreSQL and write results to a separate target database. Each partition's `ExecutionContext` carries `fromId`, `toIdExclusive`, settlement period, and a stable partition name.

Test three scenarios sequentially:

1. **Worker A killed at 70% through a partition:** check the last checkpoint and which partition needs reprocessing. Confirm zero unique orders are lost.
2. **Worker B commits 100 orders then loses reply:** the broker may redeliver the request; the writer uses unique key `(settlement_date, order_id)` so no duplicate business rows are created. Verify duplicate/dedup counters too.
3. **Manager loses `JobRepository` connectivity while workers still run:** do not launch another manager immediately. Inspect what workers already committed, restore connectivity, read `StepExecution`, and only then decide to recover/restart.

Assuming all 2 million orders are valid, reconciliation targets are:

```text
Input unique orders:          2,000,000
Output unique results:        2,000,000
Missing business IDs:                 0
Unapproved duplicate effects:        0
Unresolved partition states:         0
Recovery duration:           <= agreed RTO
```

These are **illustrative expectations**, not real run metrics. If the output has all 2 million IDs yet 50 payment API calls fired twice, the campaign still **FAILS** due to duplicate out-of-DB business side effects.

## 16. Pre-Go-Live Sign-Off Checklist

Check `[x]` only when `testId`, build version, timestamp, logs/metrics, tester, and reconciliation results are attached. If any row remains untested, mark `PENDING` and note its release impact.

- [ ] Baseline and manifest/expected output captured for the tested workload.
- [ ] Disconnects tested for source DB, output DB, `JobRepository`, broker, and downstream across execution phases.
- [ ] Worker crashes tested **before** and **after** transaction commit, including lost replies/ACKs.
- [ ] Manager crashes and repository outages tested, including executions left in `STARTED`.
- [ ] High network latency, packet loss, and splits tested where one side thinks the peer died.
- [ ] Broker failover/redelivery, duplicate requests, and controlled re-claiming tested.
- [ ] Retry/backoff, timeouts, pools, concurrency, and DLQ verified not to cause retry storms.
- [ ] Partition contexts, checkpoints, and datasets verified invariant when restarting the same `JobInstance`.
- [ ] Idempotency verified for both DB outputs **and** out-of-DB side effects.
- [ ] Recover/restart runbook executed for your exact Spring Batch version, confirming no stale coordinator/worker overlap.
- [ ] All business IDs, quarantine/skip states, duplicates, and unresolved items reconciled.
- [ ] RTO, resource load, and impact on primary workloads proven within approved limits.
- [ ] Evidence archived so others can reproduce, audit, and sign off on results.

**Sign-off rule:** "Network and node failures tested" passes only when **controlled faults are injected, state recovers cleanly, business data reconciles, and recovery time fits commitments**. Retries, restarts, and HA infrastructure improve resilience, while side-effect correctness still depends on idempotent design and test proof.

## References

- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): choosing multi-threaded steps, remote chunking, and partitioning.
- [Spring Batch — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/job/advanced-meta-data.html): graceful stops, crash recovery, and `JobOperator` usage (verify by version).
- [Spring Batch — Configuring a Job](https://docs.spring.io/spring-batch/reference/job/configuring-job.html): `JobInstance`, restartability, and `JobRepository`.
- [Spring Batch — Configuring a Step](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunk transactions and item-oriented processing.
