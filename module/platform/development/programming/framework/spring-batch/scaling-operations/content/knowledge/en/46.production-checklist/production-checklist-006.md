# Production Checklist: Retry and Recovery Verified in Spring Batch

A Spring Batch job that runs fast in testing is not necessarily safe when production hits timeouts, deadlocks, worker crashes, broker redeliveries, or operator restarts. With large datasets and multiple threads or partitions, errors do not merely transition the job to `FAILED`: the system can **write duplicates, drop records, exceed retry limits, or recover from an invalid checkpoint**. Therefore, **"Retry and recovery verified"** can only be marked complete when the team holds **fault-test evidence, data-correctness criteria, and repeatable recovery procedures**.

This lesson belongs to the **Production Checklist** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Its scope covers multi-threaded steps, parallel steps, local/remote partitioning, and distributed models when scaling Spring Batch for large datasets. The goal is combining thread safety, retry/restart, resource management, operational observability, and output verification into an acceptable release gate.

## 1. What Does "Verified" Mean?

Three mechanisms are often lumped together as "recovery" yet must be distinguished:

| Mechanism | When Does It Happen? | Effects and Conditions |
| --- | --- | --- |
| **Retry** | Transient error occurs during processing; policy permits re-attempting | Bounded attempt count, backoff, and error classification; retrying can repeat business operations |
| **Skip** | Record/error matches an allowed skip list per policy | Job can finish despite skipped items; requires auditing, skip limits, and reconciliation |
| **Recovery / restart** | Execution stopped or failed; system re-launches via the appropriate mechanism | Relies on metadata, checkpoints, identifying `JobParameters`, replay safety, and idempotency |

**Rollback** is a transaction behavior, not synonymous with retry or restart. A rolled-back chunk may be retried, skipped per configuration, or fail the step; moreover, a database transaction rollback **does not guarantee** that HTTP requests or messages already sent to external systems are reversed.

The checklist must prove both questions:

1. **Liveness:** once transient failures clear, can the job make forward progress again within acceptable time and resource budgets?
2. **Correctness:** after failures, retries, and restarts, is the output set complete, free of duplicate side effects, and compliant with business rules?

A single `BatchStatus.COMPLETED` run answers only part of the job lifecycle; it does not prove correctness.

### Exit Criteria for This Checklist

To mark **PASS**, you must have: an error classification matrix and matching policies; tested configurations and versions; fault-injection results at critical boundaries; data reconciliation; observability evidence for retries, rollbacks, and restarts; and a rehearsed runbook. If a portion was not tested or does not apply, record the concrete reason and risk owner rather than blindly marking it verified.

## 2. Error Classification Matrix Before Setting Retry Policies

Do not configure `retry(Exception.class)` or a huge `retryLimit` for every error. Retries fit only when an error **can self-resolve** or can be safely re-attempted under explicit conditions. Classification should reflect real exceptions, business semantics, and target system responses.

| Error Category | Examples | Initial Handling | What Must Be Verified |
| --- | --- | --- | --- |
| **Transient** | Brief disconnect, deadlock victim, recoverable HTTP 503 | Bounded retry with appropriate backoff/jitter | Operation can re-run safely; retries do not worsen contention |
| **Rate limit / overload** | HTTP 429, exhausted connection pool | Backoff honoring `Retry-After` if provided; cap concurrency | Retries do not amplify load; quotas are respected |
| **Deterministic bad data** | Missing required field, malformed format, invalid business rule | Fail or controlled skip, route to quarantine | Skipped records leave an audit trail and downstream handling |
| **Code/config bug** | `NullPointerException`, missing secret, incompatible schema | Fail fast, fix, and redeploy | No pointless retries; metadata reports accurate cause |
| **Ambiguous external outcome** | Timeout after calling a mutating API | Query status or retry with idempotency key | No duplicate payments, emails, or events emitted |
| **Prolonged infrastructure outage** | Long broker disconnect, DB down | Circuit breaker/backpressure or controlled failure | Job can stop/restart cleanly once infrastructure recovers |

An exception name like `TransientDataAccessException` is only a technical signal. Drivers may wrap errors across multiple layers; your framework/retry classifier must match the actual thrown exception types. For HTTP APIs, classify by response body, idempotency support, and service SLA—not status code alone.

**Required output:** an application-specific matrix assigning **retry / skip / fail**, max attempts, backoff interval, total wait budget, exhaustion behavior, and an owner for every major error class.

## 3. Retry and Skip Configuration Checklist for Chunk-Oriented Steps

In Spring Batch, fault tolerance is commonly configured on a chunk step via `faultTolerant()`. The example below shows Spring Batch 5+ style APIs; `OrderRecord`, `OrderResult`, and `InvalidOrderRecordException` are application-defined types, while `ItemReader`, `ItemProcessor`, and `ItemWriter` are injected components:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

Step importOrdersStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderRecord> reader,
        ItemProcessor<OrderRecord, OrderResult> processor,
        ItemWriter<OrderResult> writer) {

    ExponentialBackOffPolicy backoff = new ExponentialBackOffPolicy();
    backoff.setInitialInterval(500L); // milliseconds
    backoff.setMultiplier(2.0);
    backoff.setMaxInterval(5_000L);

    return new StepBuilder("importOrdersStep", jobRepository)
            .<OrderRecord, OrderResult>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .retry(TransientDataAccessException.class)
            .retryLimit(3)
            .backOffPolicy(backoff)
            .skip(InvalidOrderRecordException.class)
            .skipLimit(10)
            .build();
}
```

Values like `200`, `3`, `500 ms`, and `10` are **examples only** and must be tuned against load tests and business policy. Ensure required dependencies (such as Spring Retry when using backoff policies) are present, and verify exact API/behavior for your deployed Spring Batch and Spring Retry versions. Never copy this snippet as a default production configuration.

Mandatory checklist:

- [ ] **Retry only classified exceptions.** Verify exceptions match even when wrapped; data, code, and permission errors never retry indefinitely.
- [ ] **Enforce maximum attempt limits.** Test exceeding the threshold and verify the step transitions per policy; understand exact attempt semantics of your library version.
- [ ] **Use appropriate backoff.** Verify wait intervals, total time budget, and jitter when multiple workers retry concurrently; prevent retry storms.
- [ ] **Bound and audit skips.** Distinguish `READ_SKIP_COUNT`, `PROCESS_SKIP_COUNT`, and `WRITE_SKIP_COUNT`; never silently discard critical records.
- [ ] **Verify transaction boundaries.** Errors in processors vs. writers exhibit different rollback/replay behavior depending on config, reader type, and transaction manager.
- [ ] **Avoid abusing `noRollback`.** Configure only after proving transaction state and side effects remain consistent after failure.
- [ ] **Provide a clear exit path on retry exhaustion.** Job fails with a clear reason, alerts operations, preserves records needing compensation, and links to a recovery runbook.

In a fault-tolerant step, exact processor/writer re-invocation counts, stateful vs. stateless retry behavior, and chunk reprocessing depend on transaction settings and implementations. **Never assume an item has `process()` or `write()` called only once**. Processors triggering external side effects should be redesigned; prefer pure transformations and place transactional/idempotent writes in the writer.

## 4. Verify Rollbacks, Checkpoints, and Transaction Boundaries

Chunk processing typically commits per chunk: read a batch of items, process, write outputs, and update metadata/checkpoints via the framework and transaction manager. When errors happen at different points, recovery actions **are not identical**.

| Fault Injection Point | What to Observe | Correctness Criterion |
| --- | --- | --- |
| Before first `read()` | Job/step fails and remains restartable | No unread item marked as processed |
| Mid-read of a chunk | Reader position, saved state, rollback | Restart neither drops nor duplicates items outside contract |
| After `process()`, before `write()` | Number of processor re-invocations | No out-of-transaction side effects, or idempotency holds |
| Inside writer before commit | DB rollback and rollback counters | Rolled-back data is never treated as committed |
| **After DB commit, before external ack** | Internal state and external results may diverge | Safe replay and reconciliation are possible |
| After `StepExecution` completes | Metadata, output, downstream | No unintended re-execution |

**Critical warning:** state in a resource outside the step transaction—HTTP APIs, emails, published messages—may already be committed even when the DB transaction rolls back. Never claim "rollback guarantees no duplicates" unless you prove all side effects share the transaction boundary or are built idempotently.

For file readers, cursor readers, paging readers, and custom readers, inspect how `ExecutionContext` is persisted, whether ordering is deterministic, and whether a restart can re-read previously emitted items. Disabling checkpoints with `saveState(false)` on readers that support it discards restart progress; never use it as a workaround for race conditions.

### Example Idempotency Principle

Suppose the writer persists transaction outcomes to a table with a stable business key. One design uses a unique constraint on `(business_date, transaction_id, operation_type)` with an explicit insert/upsert operation. If a worker or chunk replays, the operation converges to the **same valid result**. When the business key matches but the payload differs, detect the conflict rather than silently overwriting.

```text
Suitable idempotency key (example):
settlement:{businessDate}:{transactionId}:{operationType}

Key unstable across restarts:
settlement:{jobExecutionId}:{transactionId}
```

`JobExecutionId` changes on restart within the same `JobInstance`, even though the logical business operation is unchanged. For external APIs, use target-supported idempotency keys or status-lookup/compensation protocols. If the target system provides no deduplication, build a dedicated safeguard **before** permitting automatic replays.

## 5. Restart Checklist by JobInstance and JobExecution

A Spring Batch **restart** normally creates a new `JobExecution` for the **same `JobInstance`** when the prior run's status and config permit it. Identifying `JobParameters` define the `JobInstance`; arbitrarily changing identifying parameters to bypass an error creates a brand-new job instance and breaks the recovery plan.

Conditions to verify:

- [ ] **Identify the exact job to restart.** Record `JOB_INSTANCE_ID`, associated `JOB_EXECUTION_ID` values, and identifying parameters.
- [ ] **Confirm valid status.** Distinguish `FAILED`, `STOPPED`, `ABANDONED`, and `UNKNOWN`; never assume every execution is restartable.
- [ ] **Verify checkpoints are actually saved and read back.** Reader/step `ExecutionContext` contains complete state and persists consistently at commit points.
- [ ] **Completed steps do not re-run unintentionally.** Inspect `COMPLETED` step logic, `allowStartIfComplete` settings, and business impact of re-execution.
- [ ] **Inputs remain stable across restarts.** Files, versions, query ordering, watermarks, and snapshots hold steady; avoid `OFFSET` over mutating datasets without stability guarantees.
- [ ] **Writers handle replays safely.** Check both missing/duplicate records and non-DB side effects.
- [ ] **Do not hand-edit metadata tables to force state.** Intervene directly only under an evaluated, backed-up, audited recovery procedure.

In production, stop is a request for controlled shutdown; actual stopping time depends on the active step and stop-signal checks. On power loss or `kill -9`, metadata may not flush the desired status. Runbooks must include a branch to detect stuck executions and recover them using your application version's official mechanism—**never treat manually updating `BATCH_JOB_EXECUTION` to `FAILED` as a routine default**.

## 6. Specifics of Multi-Threaded Steps, Parallel Steps, and Partitioning

Scaling multiplies where faults occur and who owns state.

| Model | Retry/Recovery Risks to Test | Acceptance Criteria |
| --- | --- | --- |
| **Multi-threaded step** | Shared stateful reader/cursor, out-of-order chunk commits, non-thread-safe processor/writer | Zero missing/duplicate records under concurrent runs and rollbacks; reader/processor/writer proven safe |
| **Parallel steps** | Steps sharing tables/connections/resources; dependent steps finishing in different orders | Each flow recovers accurately without overlapping writes or duplicate side effects |
| **Local partitioning** | Overlapping partition bounds; one worker fails while others succeed | Partition keys stable and disjoint; restart re-runs only failed partitions |
| **Remote partitioning** | Worker disconnects, lost dispatch/reply messages, broker redelivery | Workers hold isolated checkpoints and idempotency; no loss/double-write on reassignment |
| **Remote chunking** | Manager reads and dispatches chunks; worker commits but reply is lost | Replays/redeliveries handled safely; chunk correlation and reconciliation by business key |
| **Multiple concurrent jobs** | Pool exhaustion, lock contention, cross-job retry storms | Concurrency caps, resource headroom, and load-shedding policies in place |

**Partition** is not synonymous with **thread**. In partitioning, each partition typically owns its own `StepExecution` and `ExecutionContext`. On restart, keep the **mapping between partition name and data range** stable. In a multi-threaded step, `@StepScope` does not create separate reader instances per thread sharing one `StepExecution`.

Do not assume `STARTING` is a standard `PENDING` status in Spring Batch: `BatchStatus` defines no `PENDING` value. To tell whether a partition has not started due to worker shortage vs. a stuck dispatch, cross-check `StepExecution`, queue/executor state, and worker heartbeats/progress.

## 7. Mandatory Pre-Release Fault Injection Matrix

For meaningful tests, build an immutable input dataset with known record counts and business keys. For each scenario, record **build ID, configuration, `JobInstance`/execution, injection timestamp, retry outcomes, restart outcomes, and output reconciliation**.

| ID | Controlled Fault Injected | Expected Behavior | PASS Evidence |
| --- | --- | --- | --- |
| F01 | Transient DB deadlock/timeout in writer | Retry with backoff; completes once fault clears | Bounded retries, logged errors/rollbacks, data matches |
| F02 | DB unavailable longer than retry budget | Step stops/fails per policy; no infinite loop | Failure status, alerts, backoff/attempt counts |
| F03 | Invalid item / business rule violation | Fails or skips within bounded skip policy | Skipped item IDs audited; count within threshold |
| F04 | Exception before chunk commit | Clean rollback and retry/restart | Zero missing/duplicate keys, no partial commits |
| F05 | Worker killed mid-chunk | Safe redistribution/relaunch | Worker recovers; every business key has valid outcome |
| F06 | Worker commits then loses reply/ACK | Tolerates redelivery, blocks duplicates | Duplicate delivery logged, zero duplicate effects |
| F07 | Manager killed after dispatching chunks | Restart correlates in-flight chunks | Zero lost chunks; queue and repository business-consistent |
| F08 | Temporary broker or network outage | Timeout/backpressure with recovery path | Queue does not grow unbounded; zero data loss |
| F09 | Restart when some partitions `COMPLETED` and some `FAILED` | Re-runs only needed work per config semantics | Completed partitions not unexpectedly re-run; outputs accurate |
| F10 | Input mutates between initial run and restart | System blocks or honors snapshot/watermark | Items neither silently dropped nor added |
| F11 | 2–4 consecutive failures on same item/worker | Honors retry limit and escalation | No retry storm or endless `FAILED` loop |
| F12 | Worker/DB hits resource cap while scaling | Backoff or concurrency caps engage | No cascading crash; stays within safe resource thresholds |

Some scenarios may not apply to your architecture—for instance, skip broker portions of F06–F08 if no broker is used—but record **N/A + justification**. For critical DB or external side effects, simulate F04 and F06 right around transaction/ACK boundaries. Never throw a single dummy exception inside a processor and declare all recovery mechanisms safe.

### Failure Pattern: "Commit Succeeded But Reply Was Lost"

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as DB/API
    M->>B: Send work/chunk
    B->>W: Deliver work
    W->>D: Write by business key
    D-->>W: Commit succeeded
    Note over W,M: Connection drops before outcome is recorded
    B-->>W: May redeliver per policy
    W->>D: Retry same business key
    D-->>W: Idempotent result / duplicate detected
    W-->>M: Reply or recovery recorded
```

This diagram illustrates just one possibility when the broker/adapter supports redelivery. Exact redelivery, ACK, and timeout semantics depend on your middleware and configuration. Tests must mirror **real production behavior**, including the manager creating a new execution on restart.

## 8. Data Reconciliation: Required Independently of BatchStatus

**Reconciliation** should compare business keys, versions/timestamps, and values—not just `READ_COUNT` or `WRITE_COUNT` totals. Reading the same item twice can inflate counts while masking another missing item. Unique constraints on a target table can also mask repeated external calls or silent overwrites by upserts.

Recommended evidence matrix:

| Check | Purpose | PASS Criterion |
| --- | --- | --- |
| Valid input key set vs. output | Detect missing/extra records | Exact match after accounting for justified filters/skips |
| Duplicate keys and side effects | Detect repeated application | Zero business duplicates outside accepted policy |
| Values / business totals / checksums | Detect silent corruption | Matches verified baseline |
| Watermarks, snapshot timestamps | Verify input boundaries | Scope stays consistent across restarts |
| Skipped/quarantined items | Account for unhandled records | Has IDs, reasons, and post-check remediation plan |
| Out-of-DB APIs/messages | Independent sink evidence | Zero duplicate commands, notifications, or events |
| Post-worker-kill and restart output | Verify real recovery | Matches clean baseline with zero lingering side effects |

Example SQL searching for duplicate business-key writes in a result table **storing raw event history** (adapt to your schema):

```sql
-- :businessDate is a bind parameter, not raw string concatenation.
SELECT transaction_id, COUNT(*) AS occurrences
FROM settlement_events
WHERE business_date = :businessDate
  AND event_type = 'SETTLEMENT_APPLIED'
GROUP BY transaction_id
HAVING COUNT(*) > 1;
```

This query checks duplicates only inside the queried table. If the writer performs an `UPSERT` without history, reconcile via audit logs, idempotency ledgers, or downstream systems to detect repeated invocations. Correctness still requires checking for missing keys and corrupted values.

## 9. Metadata Queries to Verify Retries and Recovery

With the standard Spring Batch schema, retrieve **all runs belonging to the same `JobInstance`**:

```sql
SELECT
    je.JOB_EXECUTION_ID,
    je.JOB_INSTANCE_ID,
    je.STATUS,
    je.EXIT_CODE,
    je.START_TIME,
    je.END_TIME,
    je.LAST_UPDATED
FROM BATCH_JOB_EXECUTION je
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
ORDER BY je.JOB_EXECUTION_ID;
```

Inspect steps/partitions inside a `JobExecution`:

```sql
SELECT
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.EXIT_CODE,
    se.START_TIME,
    se.END_TIME,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.FILTER_COUNT,
    se.READ_SKIP_COUNT,
    se.PROCESS_SKIP_COUNT,
    se.WRITE_SKIP_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT,
    se.LAST_UPDATED
FROM BATCH_STEP_EXECUTION se
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY se.STEP_NAME, se.STEP_EXECUTION_ID;
```

This is illustrative SQL using named parameters and the `BATCH_` prefix. Adjust syntax if your system uses another table prefix, schema name, or positional bind parameters.

**Read cautiously:**

- Elevated `ROLLBACK_COUNT` locates steps experiencing rollbacks; it **does not equal** the exact sum of item-level retries.
- `READ_SKIP_COUNT`, `PROCESS_SKIP_COUNT`, and `WRITE_SKIP_COUNT` track items skipped in each phase; business outcomes still need verification outside the DB.
- `EXIT_CODE`, `EXIT_MESSAGE`, and logs indicate root cause; messages can be truncated, so retain original stack traces and correlation IDs.
- SQL results are a **point-in-time snapshot** that changes as workers commit; never draw final conclusions from a single metadata read.
- For partitions, filter strictly by your application's step name/prefix and `JOB_EXECUTION_ID` so manager steps, regular steps, or separate restarts are not summed together by mistake.

On dashboards, also track retry attempts by error type, active worker count, queue ready/unacked depth, message age, chunk latency, pending DB pool connections, API 429/5xx rates, rollback rates, stalled partitions, and SLA headroom.

## 10. Operational Runbook When Retries Exhaust or Jobs Need Recovery

Runbooks should be concise and actionable on call. Reference workflow:

1. **Define scope:** job name, `JOB_INSTANCE_ID`, related `JOB_EXECUTION_ID`s, identifying parameters, app version, failed steps/partitions, and affected data.
2. **Protect data:** if non-idempotent side effects are at risk, pause auto-retries via approved controls; preserve state and evidence before altering anything.
3. **Classify failure:** transient, data, code/config, resource exhaustion, or ambiguous side effect; confirm whether the target system processed the request.
4. **Assess current state:** `BatchStatus`/exit message, worker/broker health, DB/API availability, backlog, rollbacks/retries, throughput, and input snapshot.
5. **Select recovery path:** runtime retry if policy remains valid; fix infrastructure then restart if the execution qualifies; or run compensation when partial commits or side effects need business remediation.
6. **Execute through official entrypoints:** `JobOperator`/`JobLauncher` or the application's supported orchestrator, with verified parameters and permissions; avoid launching duplicate copies of the same work.
7. **Monitor recovery progress:** compare old and new `StepExecution` records, completed partitions, wait times, throughput, and new errors; watch for stuck partitions or retry storms.
8. **Reconcile output:** business key sets, checksums/totals, out-of-transaction side effects, and skipped/quarantined items. Close the incident only after data criteria pass.
9. **Document and update runbook:** detection time, root cause, restart count, mitigation steps, and preventive actions.

On-call alerts worth watching: sustained retries with flat throughput, rising rollbacks alongside high pending DB pool waits, worker crashes followed by surging message redeliveries, or `COMPLETED` jobs failing data reconciliation.

## 11. Ready-to-Use Production Sign-Off Template

For each row, mark `PASS`, `FAIL`, `N/A`, or `PENDING`; `N/A` requires a technical justification and scope. **Never mark `PASS` without evidence**.

| Code | Mandatory Check | Evidence to Retain | Result |
| --- | --- | --- | --- |
| R01 | Exceptions classified into retry/skip/fail | Exception catalog + config version | `[ ]` |
| R02 | Retry limits and backoff bounded | Fault-injection logs/metrics past limit | `[ ]` |
| R03 | Permanent errors never retried | Invalid record and config error tests | `[ ]` |
| R04 | Skip policy business-valid and audited | Skipped item IDs, skip caps, reconciliation | `[ ]` |
| R05 | Rollbacks clean at read/process/write boundaries | F03–F04 results, DB state | `[ ]` |
| R06 | Reader checkpoints and restarts accurate | `ExecutionContext` + restart test | `[ ]` |
| R07 | End-to-end idempotency | Duplicate delivery / commit-before-reply test | `[ ]` |
| R08 | Worker kill / partition restart safe | F05/F09, per-partition results | `[ ]` |
| R09 | Broker outage/redelivery tested (if used) | F06–F08, queue/ACK/DLQ metrics | `[ ]` |
| R10 | Concurrent retries do not exhaust DB/API | Load test, pool waits, 429/5xx, backpressure | `[ ]` |
| R11 | Job restarts preserve instance/parameters | `JOB_INSTANCE_ID` and `JOB_EXECUTION_ID` history | `[ ]` |
| R12 | Post-restart outputs reconciled | Missing/duplicate/value checks | `[ ]` |
| R13 | Alerts, dashboards, and on-call owner defined | Dashboard links, alert routing, owner | `[ ]` |
| R14 | Stop/restart/compensation runbook rehearsed | Drill log and timestamps | `[ ]` |
| R15 | Deployment rollback and worker compatibility | Artifact/version matrix + recovery test | `[ ]` |

Detailed evidence record example for one case:

```yaml
caseId: F06
scenario: "Worker commits successfully but manager misses the reply"
build: "release-candidate-42"
configuration:
  chunkSize: 200
  workerConcurrency: 6
  retryPolicy: "bounded-with-backoff"
jobInstanceId: 812
jobExecutionIds: [1451, 1452]
evidence:
  - "link-to-fault-injection-log"
  - "link-to-reconciliation-report"
actual:
  redeliveryObserved: true
  missingBusinessKeys: 0
  duplicateBusinessEffects: 0
result: PASS
owner: "batch-platform"
```

These values only illustrate how to record evidence. `PASS` must come from real test results, never inferred from the template.

### Release Decision Gate

| Outcome | Decision | Example |
| --- | --- | --- |
| **PASS** | Cleared to proceed with release | All applicable mandatory checks have passing evidence |
| **FAIL / BLOCK RELEASE** | Must fix and re-test before release | Restart can double-charge; data lost on worker kill; infinite retries |
| **PENDING** | Insufficient evidence for checklist approval | Post-commit fault not injected yet; key set not reconciled |
| **N/A with justification** | Does not apply to this architecture | No broker used, so broker redelivery test does not apply |

Never use `N/A` to skip testing side effects simply because "the job has never failed yet". High-impact data failure modes must be proven safe before scaling to production.

## 12. Real-World Scenario: Retry Storm After Increasing Partitions

**Hypothetical context:** a job aggregating 8 million transactions uses 16 partitions and 8 workers. After scaling to 16 workers, the DB connection pool remains unchanged and timeouts begin. The writer has a retry limit without proper backoff. Every worker keeps retrying while the DB pool is exhausted, dropping throughput and spiking `ROLLBACK_COUNT`.

Observed metrics (illustrative numbers):

| Metric | Before Scaling Concurrency | After Scaling Concurrency |
| --- | ---: | ---: |
| Active workers | 8 | 16 |
| Completion throughput | 2,000 items/s | 1,100 items/s |
| Pending DB connections | Low | Rising continuously |
| Writer timeouts | Rare | Spiking sharply |
| Rollbacks / 5 min | 6 | 270 |
| Queue wait time | Stable | Rising |

**Preliminary diagnosis:** higher concurrency increased resource contention, and concurrent retries amplified pressure. Verify using DB pool metrics, lock waits, config change timestamps, exceptions, and retry logs; do not diagnose solely from rising `ROLLBACK_COUNT`.

**Recovery:** lower concurrency back to the measured safe threshold, bound retries and add backoff, wait for DB recovery, then restart eligible executions per runbook. Afterward, reconcile outputs by business key against the source snapshot to confirm completed partitions were not double-processed during restart.

**Lesson:** retry is a fault-tolerance mechanism, yet without accounting for resource budgets it can **amplify an outage**. Production checklists must prove both correctness after retries and throughput/headroom under widespread failures.

## 13. Self-Assessment Exercise

Suppose the `dailySettlement` job uses remote partitioning with 12 partitions. At failure time, 7 partitions are `COMPLETED`, 3 are `FAILED`, and 2 are still `STARTED`. The broker logs several message redeliveries; the writer called a payment API and hit timeouts before receiving responses. Someone proposes simply raising the retry limit from 3 to 30 and restarting with a new `run.id`.

Answer these questions:

1. Why could raising the retry limit to 30 make things worse? Which metrics should you inspect?
2. Why might an API timeout represent an **indeterminate outcome** rather than "the API did not process the payment"?
3. If you change the identifying `run.id`, what happens to `JobInstance` and the restart plan?
4. Which partitions' statuses, checkpoints, and ownership must be verified before restarting?
5. How would you reconcile data and side effects to prove zero double charges occurred?
6. Which tests from F01–F12 must be treated as release blockers for this model, and why?

**Comparison hints:** check for retry storms, rate limits, pending pool waits, and throughput before altering retry policies; verify API outcomes using business idempotency keys or status-lookup endpoints; restart using the exact identifying parameters and official entrypoints instead of spawning a new job instance; inspect all 12 partitions along with dispatch/worker status and execution state; reconcile business data independently of `COMPLETED`; and specifically simulate worker kills, message redeliveries, and commit-but-no-reply failures.

---

**Core takeaway:** the **"Retry and recovery verified"** checklist item is truly satisfied only when **retries are bounded and properly classified, rollbacks/checkpoints stay consistent, restarts target the right job instance, redeliveries never duplicate side effects, recovery fits within resource budgets, and outputs are reconciled**. In Spring Batch scaled across multiple threads or workers, evidence from failure testing and data verification matters far more than a single happy-path completion.
