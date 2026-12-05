# Rolling Back Configurations and Recovering Incomplete Evaluations

## 1. Why Are Rollback and Recovery Plans Needed?

A Spring AI evaluation pipeline typically includes generation, retrieval, evaluators, a judge `ChatModel`, queues, a result store, and telemetry exporters. A configuration change can cause the judge model to return errors, a new rubric to mis-score, an OTLP endpoint to stop responding, or workers to fail persisting results. Without a rollback and recovery plan, in-flight evaluation jobs can be lost, duplicated, or completed under a different configuration than the one that created them.

For example: a batch of 5,000 answers is being scored under rubric v4. After rolling out rubric v5, the judge provider starts timing out. Operations rolls the active config back to v4. If workers resolve the latest active config on every retry, half the batch may end up scored under v4 and the other half under v5. Aggregate reports no longer reflect a single evaluation contract.

The lesson **“Rolling Back Configurations and Recovering Incomplete Evaluations”** belongs to the **Operations** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches evaluating Spring AI application quality with datasets, relevance criteria, fact checking, and RAG/tool-calling tests; while tracking metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

The goal is to roll back configurations cleanly, preserve job provenance, recover interrupted jobs, prevent duplicate results, and ensure reports reflect the exact executed versions.

## 2. Distinguishing Configuration Rollback from Data Recovery

These activities often happen together yet serve different goals:

| Activity | Question | Example |
| --- | --- | --- |
| Configuration rollback | Which active config should new jobs use? | Switch default rubric from v5 back to v4 |
| Deployment rollback | Which code build should run? | Roll back evaluation worker container image |
| Job recovery | Should interrupted jobs resume or restart? | Requeue jobs whose leases expired |
| Result recovery | Which results committed and which are missing? | Reconcile batch items against result rows |
| Data restore | How is deleted/corrupted data recovered? | Restore database backup or point-in-time recovery |

Never treat database restore as a routine configuration rollback mechanism. Restoring a backup can wipe valid result records committed after the backup timestamp. For rubric changes, normally you only flip the active version pointer or release configuration; result history stays intact.

Similarly, rolling back worker code does not automatically imply rolling back the database schema. Schemas need backward-compatible migrations so old and new workers can coexist during transition.

## 3. Recovery Principles to Uphold

A safe recovery workflow should adhere to these principles:

1. **Pin versions:** each job keeps the config and versions selected at creation time.
2. **Immutable results:** never overwrite completed results.
3. **Idempotent persistence:** retries never create duplicate results.
4. **Bounded retries:** retry count and retry duration are capped.
5. **Lease-based ownership:** a worker owns a job only for a heartbeated lease window.
6. **Explicit state:** jobs carry explicit state rather than inferring state from logs.
7. **Separate retry and rerun:** retrying a job preserves its versions; intentionally rerunning creates a new job.
8. **Audit trail:** every rollback, cancel, redrive, and manual override records actor, reason, and timestamp.
9. **No false passes:** errors or indeterminate outcomes never become `PASS`.
10. **Reconcile before replay:** check the result store before re-executing to avoid double-scoring.

## 4. Pinning Configuration to Jobs at Creation Time

Do not let workers resolve `latest` dynamically when starting or retrying a job. Each job must store an immutable config snapshot or reference an immutable artifact.

An `EvaluationConfigSnapshot` may include:

- generation model profile and model ID;
- generation prompt version;
- retrieval pipeline version;
- evaluator name and implementation version;
- rubric version and checksum;
- judge provider, model profile, model ID, and options;
- dataset version;
- normalization/scoring version;
- sampling policy version;
- timeout and retry policy version.

Snapshots can be stored as versioned JSON or stored in a config registry and referenced by immutable ID/checksum. Never store only an alias like `latest`, because aliases can change targets.

### Example Job Snapshot

```json
{
  "snapshotId": "cfg-2026-11-27-0042",
  "snapshotChecksum": "sha256:example",
  "applicationVersion": "2.8.1",
  "generationPromptVersion": "answer-v12",
  "retrievalPipelineVersion": "retrieval-v7",
  "evaluatorVersion": "fact-check-v3",
  "rubricVersion": "rag-rubric-v4",
  "judgeProfile": "judge-small-stable",
  "judgeModelId": "provider-model-snapshot-a",
  "datasetVersion": "golden-2026-11",
  "scoringVersion": "weighted-mean-v1",
  "retryPolicyVersion": "judge-retry-v2"
}
```

Values are illustrative. Checksums must be computed from canonical published content. On retry, workers read the snapshot by `snapshotId` without re-resolving active configuration.

## 5. Active Configuration vs. Immutable Configuration Registry

Separate two concepts:

- **Active pointer:** indicates the version currently used to create new jobs.
- **Immutable artifact:** published rubric, prompt, sampling policy, or model profile content.

Example:

```yaml
evaluation:
  active:
    rubric: rag-rubric-v4
    judgeProfile: judge-small-stable
    prompt: fact-check-prompt-v3
    scoring: weighted-mean-v1
  artifacts:
    rag-rubric-v4:
      checksum: sha256:abc123
      location: config/rubrics/rag-rubric-v4.yml
    rag-rubric-v5:
      checksum: sha256:def456
      location: config/rubrics/rag-rubric-v5.yml
```

This is an illustrative application schema, not default Spring AI properties. Once published, never edit artifact v4 in place. To change a rubric, create v5 and update the active pointer after validation passes.

Rollback simply moves the active pointer back to v4 for new jobs. Jobs already created under v5 retain their v5 snapshot and follow an explicit operational decision.

## 6. Deciding How to Handle In-Flight Jobs During Rollback

Rollback alone does not dictate what `RUNNING` jobs should do. Define policies by failure type:

| Situation | Recommended Action |
| --- | --- |
| Telemetry exporter fails, evaluator remains sound | Continue job; record telemetry degradation separately |
| Judge provider experiences transient timeouts | Retry with the same snapshot within budget |
| Rubric v5 has a critical semantic bug | Pause/cancel v5 jobs; create new v4 jobs if results are needed |
| Judge model alias points to wrong deployment | Pause jobs, verify model identity; never silently swap models |
| Scoring implementation has a bug | Flag affected results; compute derived scores or rerun with new version |
| Database temporarily unavailable | Retry persistence idempotently; do not re-call judge if output was safely staged |
| Job exceeds deadline | Mark `EXPIRED` or `NEEDS_REVIEW` per policy |

Choose one of three strategies for in-flight jobs:

- **Continue pinned:** finish using the original snapshot.
- **Cancel and requeue:** cancel old jobs with an audit reason, create new jobs with the rolled-back snapshot.
- **Quarantine:** place jobs in `NEEDS_REVIEW` until the domain owner decides.

Never swap snapshots mid-flight. If re-evaluation under another version is required, create a new job linked to the original job.

## 7. State Machine for Evaluation Jobs

A state machine keeps recovery grounded and deterministic:

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: worker claims
    RUNNING --> COMPLETED: result committed
    RUNNING --> RETRY_WAIT: transient failure
    RETRY_WAIT --> QUEUED: retry time reached
    RUNNING --> FAILED: permanent error / retries exhausted
    RUNNING --> EXPIRED: deadline exceeded
    QUEUED --> CANCELLED: operator cancels
    RETRY_WAIT --> CANCELLED: operator cancels
    RUNNING --> NEEDS_REVIEW: unsafe or ambiguous outcome
    NEEDS_REVIEW --> QUEUED: approved redrive
    NEEDS_REVIEW --> CANCELLED: rejected
```

Terminal states are typically `COMPLETED`, `FAILED`, `EXPIRED`, and `CANCELLED`. `NEEDS_REVIEW` is a pending-decision state and must not automatically count as complete.

Every transition should record:

- prior and new state;
- actor (worker/system/operator);
- timestamp;
- reason/error code;
- attempt number;
- config snapshot ID;
- correlation/job ID.

Do not store only the final state. Transition history reveals why a job retried, cancelled, or required redrive.

## 8. Job and Result Data Model

A minimal relational schema can include job, attempt, and result tables. PostgreSQL example:

```sql
CREATE TABLE evaluation_job (
    job_id UUID PRIMARY KEY,
    logical_request_id VARCHAR(128) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL UNIQUE,
    status VARCHAR(32) NOT NULL,
    config_snapshot_id VARCHAR(128) NOT NULL,
    config_checksum VARCHAR(96) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL,
    next_attempt_at TIMESTAMPTZ,
    deadline_at TIMESTAMPTZ,
    lease_owner VARCHAR(128),
    lease_expires_at TIMESTAMPTZ,
    heartbeat_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE evaluation_attempt (
    attempt_id UUID PRIMARY KEY,
    job_id UUID NOT NULL REFERENCES evaluation_job(job_id),
    attempt_number INTEGER NOT NULL,
    worker_id VARCHAR(128) NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    outcome VARCHAR(32),
    error_code VARCHAR(96),
    provider_request_id VARCHAR(200),
    UNIQUE(job_id, attempt_number)
);

CREATE TABLE evaluation_result (
    result_id UUID PRIMARY KEY,
    job_id UUID NOT NULL UNIQUE REFERENCES evaluation_job(job_id),
    config_snapshot_id VARCHAR(128) NOT NULL,
    rubric_version VARCHAR(64) NOT NULL,
    judge_model_id VARCHAR(128),
    result_status VARCHAR(32) NOT NULL,
    aggregate_score NUMERIC(8, 5),
    passed BOOLEAN,
    result_payload JSONB,
    committed_at TIMESTAMPTZ NOT NULL
);
```

This is a reference schema. Add indexes on `status`/`next_attempt_at`/`lease_expires_at`, partitioning, and retention for your workload. If results live in object storage, maintain an equivalent manifest and checksum.

The unique `idempotency_key` and unique `job_id` on `evaluation_result` prevent multiple results for the same job. If multiple evaluators are allowed per job, the uniqueness key must include evaluator identity/version accordingly.

## 9. Claiming Jobs with Leases and Fencing Tokens

Workers must never claim jobs by reading a list and updating afterward without locking, since two workers could claim the same job.

A PostgreSQL pattern picks due jobs with `FOR UPDATE SKIP LOCKED`:

```sql
WITH candidate AS (
    SELECT job_id
    FROM evaluation_job
    WHERE status = 'QUEUED'
      AND (next_attempt_at IS NULL OR next_attempt_at <= now())
      AND (deadline_at IS NULL OR deadline_at > now())
    ORDER BY created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE evaluation_job j
SET status = 'RUNNING',
    lease_owner = :worker_id,
    lease_expires_at = now() + interval '30 seconds',
    heartbeat_at = now(),
    attempt_count = attempt_count + 1,
    updated_at = now()
FROM candidate c
WHERE j.job_id = c.job_id
RETURNING j.*;
```

Execute this statement inside a transaction. The worker checks the returned row; no row means no eligible job is currently available.

Leases let another worker recover jobs when a process crashes. However, leases alone are insufficient if a stalled worker pauses long past lease expiry and then resumes writing. Fencing tokens or monotonically increasing attempt numbers reject writes from stale workers.

For example, result commits succeed only if the job is still `RUNNING` and `lease_owner`/`attempt_number` match the current worker. Never allow a worker with an expired lease to overwrite a newer worker's result.

## 10. Heartbeats and Detecting Stalled Jobs

Workers update heartbeats at an interval shorter than lease duration—for instance, every 5–10 seconds for a 30-second lease.

A recovery monitor scans for `RUNNING` jobs with expired leases:

```sql
SELECT job_id, lease_owner, lease_expires_at, attempt_count, max_attempts
FROM evaluation_job
WHERE status = 'RUNNING'
  AND lease_expires_at < now()
ORDER BY lease_expires_at
FOR UPDATE SKIP LOCKED;
```

After locking rows, the monitor decides:

- attempts remain within budget and deadline has not passed: transition to `RETRY_WAIT` or `QUEUED`;
- attempt budget exhausted: transition to `FAILED` or `NEEDS_REVIEW`;
- deadline passed: transition to `EXPIRED`;
- uncertain whether a remote call completed: hold in `NEEDS_REVIEW` if duplicate/cost risk is high.

A missed heartbeat does not prove the judge call failed. The worker might have sent the request and the provider processed it before the worker crashed prior to saving the response. This is why idempotency and reconciliation matter.

Once an expired lease is confirmed, the recovery worker can move the job to `RETRY_WAIT` if retry budget remains. Re-check the lease inside the same transaction to avoid colliding with a worker that just renewed its lease:

```sql
UPDATE evaluation_job
SET status = CASE
        WHEN attempt_count < max_attempts
             AND (deadline_at IS NULL OR deadline_at > now())
        THEN 'RETRY_WAIT'
        WHEN deadline_at IS NOT NULL AND deadline_at <= now()
        THEN 'EXPIRED'
        ELSE 'NEEDS_REVIEW'
    END,
    next_attempt_at = CASE
        WHEN attempt_count < max_attempts
             AND (deadline_at IS NULL OR deadline_at > now())
        THEN now() + interval '10 seconds'
        ELSE NULL
    END,
    lease_owner = NULL,
    lease_expires_at = NULL,
    updated_at = now()
WHERE job_id = :job_id
  AND status = 'RUNNING'
  AND lease_expires_at < now();
```

This is a state-transition sketch; production should record job transition/audit events in the same transaction and compute delays from the job's retry policy rather than hardcoding 10 seconds.

## 11. Retrying the Same Job vs. Rerunning Under a New Config

These two operations require separate semantics:

| Attribute | Retry | Rerun |
| --- | --- | --- |
| Job ID | Preserved | Newly generated |
| Idempotency key | Preserved | Distinct |
| Config snapshot | Preserved | May pick a new version |
| Attempt count | Incremented | Starts fresh |
| Goal | Complete the scheduled run | Produce a new evaluation result |
| History linkage | Same job, multiple attempts | Parent/origin job ID |

If you retry a rubric v4 job after rolling the active pointer back to v3, that job must still run rubric v4 per its snapshot. To re-evaluate under v3, create a new rerun job recording the reason and parent job ID.

Never mutate a config snapshot just to reuse a job ID. Doing so breaks provenance and invalidates the idempotency key.

## 12. Idempotency When Calling the Judge Model and Persisting Results

An evaluation can execute more than once due to timeouts, retries, worker restarts, or message redeliveries. Not every provider supports idempotency keys for model inference.

Distinguish two boundaries:

1. **Remote model call:** may be re-sent and incur duplicate charges if a prior response was processed by the provider yet lost before reaching the client.
2. **Result persistence:** can be guaranteed idempotent via unique keys/transactions in the result store.

An idempotency key can be derived from:

```text
idempotency_key =
    hash(
        logical_request_id
        + evaluator_name
        + evaluator_version
        + config_snapshot_checksum
        + input_artifact_version
    )
```

Never include raw prompt text or personal data in the key. Hash over canonical serialization using a stable algorithm.

If a result already exists for the same job, the worker returns the existing result instead of inserting a duplicate row. If re-judging is intended, create a new job with a new run identity.

**Never promise exactly-once for remote inference.** Real systems combine at-least-once execution with idempotent result writes and reconciliation. Where a provider offers request IDs or idempotency support, follow the provider's official contract.

### Committing Result and Job State in the Same Transaction

Once the worker obtains a verdict, commit the result row and `COMPLETED` job status atomically in one database transaction. Verify the job still matches the active lease/attempt before writing:

```sql
BEGIN;

SELECT job_id
FROM evaluation_job
WHERE job_id = :job_id
  AND status = 'RUNNING'
  AND lease_owner = :worker_id
  AND attempt_count = :attempt_number
FOR UPDATE;
-- Application must rollback if this query returns no row.

INSERT INTO evaluation_result (
    result_id, job_id, config_snapshot_id, rubric_version,
    judge_model_id, result_status, aggregate_score,
    passed, result_payload, committed_at
)
VALUES (
    :result_id, :job_id, :snapshot_id, :rubric_version,
    :judge_model_id, :result_status, :score,
    :passed, :payload, now()
)
ON CONFLICT (job_id) DO NOTHING
RETURNING result_id;
-- If no row is returned, load the existing result and verify its
-- snapshot/checksum before allowing the job transition below.

UPDATE evaluation_job
SET status = 'COMPLETED',
    lease_owner = NULL,
    lease_expires_at = NULL,
    updated_at = now()
WHERE job_id = :job_id
  AND status = 'RUNNING'
  AND lease_owner = :worker_id
  AND attempt_count = :attempt_number;
-- Application must require exactly one updated row; otherwise rollback.

COMMIT;
```

This transaction sketch must be implemented via your application's transaction manager/DAO. If `SELECT` returns no row or `UPDATE` affects anything other than one row, roll back the transaction and handle it as a stale worker. If `INSERT` returns no row due to conflict, load the existing result and verify its snapshot/checksum before allowing the job transition; never assume every conflict represents an identical result. The comments describe verification checks performed by application logic inside the transaction.

## 13. Checkpoints to Avoid Unnecessary Model Re-Calls

In multi-step pipelines, save checkpoints after expensive stages:

- `INPUT_CAPTURED`: input/context snapshot saved;
- `GENERATION_COMPLETED`: answer saved;
- `RETRIEVAL_CAPTURED`: context used saved;
- `JUDGE_RESPONSE_RECEIVED`: raw judge output saved;
- `RESULT_NORMALIZED`: score/verdict normalized;
- `RESULT_COMMITTED`: result transaction committed.

A simple single-judge evaluator needs fewer checkpoints. Still, if the raw judge response was durably persisted before a worker crash, recovery can finish normalization/persistence without calling the model again.

Avoid storing sensitive raw responses needlessly. Store redacted outputs or structured verdicts with secure artifact references.

If a crash occurs after the provider finishes but before the response is recorded, no checkpoint exists to resume from; the job may have to re-call or move to `NEEDS_REVIEW` depending on cost and policy.

## 14. Transactional Outbox and Message Brokers

If an API creates an evaluation job and publishes directly to a message broker, DB commit can succeed while message publish fails, or publish can succeed while the DB transaction rolls back.

A transactional outbox solves this by writing both the job and an outbox event in the same database transaction:

```mermaid
flowchart TD
    A["Create evaluation request"] --> T["DB transaction"]
    T --> J["Insert evaluation_job"]
    T --> O["Insert outbox_event"]
    J --> C["Commit"]
    O --> C
    C --> P["Outbox publisher"]
    P --> B["Message broker"]
    B --> W["Evaluation worker"]
    W --> R["Persist result"]
    R --> ACK["Acknowledge message"]
```

The publisher may re-send an outbox event if publish acknowledgment is uncertain, so consumers still need idempotency. Workers must `ACK` messages only after state/results have committed per contract.

Never `ACK` before persisting results; if a worker dies after `ACK` and before DB commit, the message vanishes from the queue with no stored result.

## 15. Recovering from Message Redelivery and Dead-Letter Queues

Brokers generally provide at-least-once semantics. A message can be redelivered if a consumer dies before `ACK` or exceeds visibility timeout.

Consumers should:

- check job ID and status in the DB;
- ignore messages for jobs already `COMPLETED`/`CANCELLED`/`EXPIRED`;
- claim with lease/fencing;
- use the pinned snapshot;
- persist results idempotently;
- `ACK` after commit;
- route poison messages to a DLQ once retry budget expires.

DLQ entries should preserve enough metadata for investigation: original message ID, job ID, attempt count, first/last failure, error code, config snapshot ID, source topic/queue, and timestamp.

Never automatically redrive an entire DLQ without triaging. A schema error or invalid rubric will loop endlessly if replayed as-is.

## 16. Recovering Batches with Partial Results

A multi-case batch should not carry only one coarse overall status. Each item needs its own state to track which cases finished.

Example:

| Batch Item | State | Result |
| --- | --- | --- |
| `case-001` | `COMPLETED` | Score committed |
| `case-002` | `COMPLETED` | Score committed |
| `case-003` | `RETRY_WAIT` | Judge timeout |
| `case-004` | `FAILED` | Input schema invalid |
| `case-005` | `QUEUED` | Not yet claimed by worker |

During recovery:

1. Preserve results of `COMPLETED` items untouched.
2. Retry only eligible `RETRY_WAIT`/`QUEUED` items.
3. Never retry permanent `FAILED` items without fixing input.
4. Never duplicate already committed results.
5. Finalize batch aggregates only when all items reach terminal states or policy allows partial completion.
6. Record exact completed/failed/skipped/expired counts and denominators.

Never count incomplete items as fail or pass on quality dashboards. Display coverage/completion ratio separately.

## 17. Schema Changes During Rollback

Rolling back worker code can expose it to a newer database schema. Therefore, schema migrations should follow expand-and-contract:

1. Add new columns/tables backward-compatibly.
2. Deploy code able to read both old and new schemas.
3. Switch writers to the new schema.
4. Verify data and consumers.
5. Remove legacy fields only in a subsequent release once no old code remains active.

If you roll back binaries to an older version after running a destructive database migration, old workers may fail to start. Never bundle destructive migrations in the same rollout as rubric/instrumentation changes without a recovery plan.

Result history should remain immutable. To fix erroneous data, write correction or derived records with an audit trail rather than silently updating old verdicts.

## 18. Rolling Back Instrumentation and Sampling Policies

Rolling back instrumentation can affect metrics, traces, and dashboards:

- dashboards may already query new metric names or units;
- downstream consumers may expect new span attributes;
- new sampling policies may change trace volume;
- new exporter endpoints may be the only active path to the backend.

Before rolling back:

1. Identify which schema producers and consumers are currently running.
2. Check whether dashboards/alerts depend on new series.
3. If metrics were renamed, maintain dual-read or dual-write across transition.
4. Never change a metric's unit in place.
5. If reducing sampling, record the policy version and document the volume shift.
6. Verify old exporters still have valid endpoints and credentials.
7. Monitor dropped spans and freshness after rollback.

Do not interpret fewer traces after rollback as a drop in request traffic; it may simply reflect a sampling policy change.

## 19. Rolling Back Rubrics and Judge Models

When a new rubric or judge model misbehaves:

- point the active pointer back to the known-good artifact;
- pause new jobs if a valid version has not yet been confirmed;
- let existing jobs finish under their snapshot or cancel/requeue per policy;
- retain results scored under the new rubric/model for investigation;
- never relabel new results as old results;
- create rerun jobs if re-scoring under the prior version is needed;
- log model alias, model ID, provider, prompt/rubric checksum, and timestamp.

If a model alias shifted targets without an immutable snapshot, reruns after rollback may fail to reproduce prior outputs. Persist actual model identities and provider-returned request metadata when permitted.

## 20. Step-by-Step Safe Configuration Rollback

A general rollback playbook:

1. **Declare incident:** record start time, scope, symptoms, and incident coordinator.
2. **Freeze changes:** halt further rollouts or config updates.
3. **Identify last-known-good:** pinpoint the verified config artifact/version.
4. **Pin active pointer:** revert active configuration to the good version.
5. **Pause affected queues:** pause accepting new jobs if they might run under broken semantics.
6. **Classify in-flight jobs:** continue pinned, cancel/requeue, or quarantine.
7. **Check compatibility:** verify worker code and database schema remain compatible.
8. **Apply rollback:** roll out config/code in tested order.
9. **Verify canary:** run verification jobs and read results end-to-end.
10. **Resume queues:** re-enable consumers gradually, starting with low concurrency.
11. **Reconcile:** reconcile jobs, attempts, results, DLQs, and cost.
12. **Close incident:** record audit trail, root cause, and follow-ups.

Do not unleash full consumer concurrency the instant a backend recovers. Step concurrency up gradually to avoid triggering retry storms or blowing judge model quotas.

## 21. Post-Rollback Verification

Post-rollback checks should cover:

| Layer | Verification | Evidence |
| --- | --- | --- |
| Configuration | Active pointer references right version | Config snapshot/checksum |
| Worker | Binary and config compatible | Startup health, worker version |
| Queue | Consumer lag drains smoothly | Oldest message age, queue depth |
| Job state | No lingering expired `RUNNING` leases | State/lease query |
| Judge | Provider/model matches profile | Provider metadata and traces |
| Result store | Commit/readback succeeds | Canary result |
| Idempotency | No duplicate results | Unique constraints/reconciliation |
| Telemetry | Exporter/collector freshness restored | Canary spans/metrics |
| Cost | Retries and judge usage normal | Usage/cost report |
| Quality | Rubric/dataset versions match | Evaluation provenance |

Run a fixed canary suite covering pass, fail, insufficient evidence, and provider error cases to confirm statuses are assigned accurately.

## 22. Dashboards and Alerts for Recovery

Suggested metrics:

| Metric | Meaning |
| --- | --- |
| `app.evaluation.jobs.queued` | Jobs waiting |
| `app.evaluation.jobs.running` | Jobs in progress |
| `app.evaluation.jobs.completed` | Completed jobs |
| `app.evaluation.jobs.failed` | Failed jobs |
| `app.evaluation.jobs.expired` | Jobs past deadline |
| `app.evaluation.jobs.needs_review` | Jobs needing intervention |
| `app.evaluation.jobs.lease_expired` | Expired leases |
| `app.evaluation.jobs.retry` | Retry count |
| `app.evaluation.jobs.dlq` | Messages/jobs in DLQ |
| `app.evaluation.result.duplicate_prevented` | Duplicate writes blocked |
| `app.evaluation.result.commit_latency` | Result commit latency |
| `app.evaluation.recovery.oldest_age` | Age of oldest waiting job |

Metric names are application-defined conventions, not built-in Spring AI meters. Keep labels bounded to controlled `environment`, `evaluator`, `status`, and `model_profile` values; never attach job IDs or request IDs as metric labels.

Illustrative PromQL for oldest waiting job:

```promql
app_evaluation_recovery_oldest_age_seconds > 600
```

Retry ratio:

```promql
sum(rate(app_evaluation_jobs_retry_total[5m]))
/
clamp_min(sum(rate(app_evaluation_jobs_started_total[5m])), 1)
```

DLQ growth:

```promql
sum by (queue, evaluator) (
  increase(app_evaluation_jobs_dlq_total[15m])
)
```

Adapt metric names to your actual registry and define `for` durations, severities, owners, and runbooks.

## 23. Runbook for Recovering Incomplete Jobs

When receiving a job backlog or worker restart alert:

1. Check whether the serving API is healthy; avoid halting generation if the fault sits solely in evaluation.
2. Check queue depth, oldest job age, and consumer throughput.
3. Classify jobs by state: `QUEUED`, `RUNNING`, `RETRY_WAIT`, `FAILED`, or `NEEDS_REVIEW`.
4. Locate expired leases and lost worker owners.
5. Inspect attempt history and provider request IDs if present.
6. Check the result store to see if a result already committed for the job.
7. Verify config snapshots and checksums remain accessible.
8. Check judge provider quotas, endpoints, and timeouts.
9. Choose between retrying the same job or creating a new rerun job.
10. Route poison jobs to DLQ/`NEEDS_REVIEW` while preserving payloads safely.
11. Resume consumers with capped concurrency.
12. Reconcile completed counts, duplicates prevented, cost, and result freshness.
13. Log recovery events with operator and reason.

If a job is `RUNNING` yet a result already committed before the worker crashed, reconciliation must transition the job to `COMPLETED` instead of calling the judge again. This is why the result store needs unique job keys and explicit transactional state transitions.

## 24. Hands-On Exercises

1. **Config pinning:** a job was created while rubric v5 was active, then the active pointer rolled back to v4. Which rubric must retries use, and why?
2. **State machine:** design valid transitions among `QUEUED`, `RUNNING`, `RETRY_WAIT`, `FAILED`, `EXPIRED`, and `NEEDS_REVIEW`.
3. **Leases:** a worker dies after claiming a job. How does the recovery monitor detect and handle it?
4. **Fencing tokens:** why could a stalled worker write a result after its lease expires? Design a check rejecting stale writes.
5. **Idempotency:** the provider processed a request, yet the response timed out. Why can't exactly-once inference be guaranteed?
6. **Result uniqueness:** define an appropriate unique constraint when one job runs multiple evaluators.
7. **Checkpoints:** which checkpoint avoids re-calling the judge after the raw response has already been received?
8. **Outbox:** explain why creating a DB job and publishing directly to a broker can lose events.
9. **DLQ:** distinguish transient provider errors from poison schema errors. Which can be redriven safely?
10. **Partial batch:** a batch of 1,000 cases has 970 completed, 20 retryable, and 10 invalid. How do you resume?
11. **Rollback schema:** older worker binaries run against a newer database schema. Which migration strategy is required?
12. **Rubric rollback:** some jobs already ran v5 while others haven't started. Design a continue/cancel/requeue policy.
13. **Telemetry rollback:** a metric unit changed. How do you keep dashboards and alerts compatible?
14. **Recovery dashboard:** select metrics to detect expired leases, backlogs, duplicates, and DLQ growth.
15. **Cost reconciliation:** calculate potential extra cost when retrying model calls after ambiguous timeouts.
16. **Failure drill:** simulate a worker crash after receiving a judge response but before committing the result. What are the pass criteria?

## References

- [Spring AI 2.1.0 – Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `Evaluator`, `EvaluationRequest`, `EvaluationResponse`, `RelevancyEvaluator`, and `FactCheckingEvaluator`.
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): profile configuration and configuration sources.
- [Spring Boot – Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html): executors and task scheduling.
- [Spring Batch – Restarting a Job](https://docs.spring.io/spring-batch/reference/job/configuring-job.html): job execution, restartability, and metadata.
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundaries and commit/rollback.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): queues, retries, memory limiter, and handling backend unavailability.
- [PostgreSQL – SELECT](https://www.postgresql.org/docs/current/sql-select.html): row locking and `SKIP LOCKED`.
- [PostgreSQL – INSERT](https://www.postgresql.org/docs/current/sql-insert.html): unique constraints and `ON CONFLICT`.

> **Implementation Note:** Spring AI provides evaluator abstractions; the state machine, durable queues, job leases, config snapshots, outbox, DLQ, and recovery workflows in this lesson are illustrative application designs, not built-in Spring AI job orchestration features. Adapt SQL to your actual database, broker semantics, and transaction model. Test crash/retry/reconciliation flows in staging before production use. This article is an operations guide and does not represent recovery drill execution results on a live system.
