# Production Checklist: Idempotency Verified in Spring Batch

## 1. Why Is This Mandatory Before Production?

In the **SPRING_BATCH_SCALING_OPERATIONS** module, Spring Batch is scaled to process large workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing. Every model can encounter retries, restarts, redeliveries, or two workers competing for the same unit of work. Before deploying, you must prove that these repeated executions do not cause unintended business side effects.

**Idempotency** is the property where applying **the same logical operation multiple times** yields the same business result as applying it once. In Spring Batch, this matters far beyond happy-path completion: a worker can write a chunk to an external system and crash before persisting its checkpoint. Upon restart, the same items may be passed to the writer again.

For example, consider a reconciliation job for 20 million transactions split across 16 partitions, committing every 500 records. A worker records results via an API; the API commits, but the response is lost. The worker retries the entire chunk. Without an idempotency or lookup mechanism on the API side, a transaction can be recorded twice even though `JobRepository` behaves normally.

The **PASS criteria** for this checklist require evidence that:

1. Re-sending the same logical operation multiple times—even concurrently—produces no incorrect side effects.
2. Same idempotency key with a different payload is detected as a conflict, unless the business has an explicit versioning/correction rule.
3. Restarting the same `JobInstance`, chunk rollbacks, broker redeliveries, and partition recovery do not cause missing or duplicate target data.
4. Target data and external effects are reconciled, rather than relying solely on `BatchStatus` or `readCount`/`writeCount`.
5. Monitoring, runbooks, and procedures exist for when a write outcome is ambiguous.

Spring Batch tracks execution state and checkpoints, but it does not automatically guarantee end-to-end exactly-once semantics across every database, API, broker, or email system. Idempotency must be defined and enforced at each **business effect** boundary.

## 2. Define the Unit of Idempotency and Business Key

One item can generate multiple side effects: writing a report, emitting an event, sending a notification. Therefore, explicitly define **what must be applied only once**.

| Key / Component | Example | Role |
| --- | --- | --- |
| `requestId` | `reconcile-20261126-s17` | Identifies a logical job; stable across retries |
| `businessId` | `transaction-10345` | Identifies the business transaction |
| `effectType` | `UPSERT_RESULT`, `SEND_NOTICE` | Distinguishes separate side effects |
| `effectVersion` | `1`, `correction-2` | Distinguishes a retry from an intentional data correction |
| `sourceSnapshot` | `snapshot-s17` | Locks the input dataset and calculation context |
| `payloadFingerprint` | Hash of canonicalized payload | Detects same key with differing data |
| `JobExecutionId`, `attemptId` | Per-run ID | Tracking and auditing; never use as the sole dedup key |

A common convention is:

```text
idempotencyKey = canonical(requestId, businessId, effectType, effectVersion)
payloadHash = sha256(canonicalBusinessPayload)
```

This is an application contract, not a structure generated automatically by Spring Batch. Normalize strings, timestamps, decimals, and field ordering before hashing; avoid embedding sensitive data directly into keys or logs.

**Do not use `JobExecutionId` as an idempotency key**, because restarts create a new `JobExecution` for the same `JobInstance`. Likewise, do not change identifying `run.id` on each attempt: that creates a new `JobInstance` and discards prior checkpoints. Identifying `JobParameters` should reflect the logical run; deployment parameters, worker IDs, and attempt counts belong in audit metadata.

You must be able to answer: whether dedup is scoped to one request or spans multiple requests; how long keys are retained; how conflicting payloads for the same key are handled; and how a legitimate repair run is versioned.

## 3. Execution Paths Leading to Repeated Processing

| Scenario | Source of Re-execution | What Must Be Verified |
| --- | --- | --- |
| Chunk rollback | Transaction fails after read/process | Processor creates no out-of-transaction side effects; writer tolerates retries |
| Step-level retry | Transient exception retried | Key stays unchanged, retry budget is bounded |
| Job restart | Process crashes after saved checkpoint | Reader restores state, source snapshot remains stable |
| Crash after external write | External API/DB committed before checkpoint | Idempotency at target, reconciliation on timeout |
| Remote chunking | Broker redelivery, lost ACK/reply | Message correlation, dedup, durable delivery |
| Remote partitioning | Worker loses heartbeat, partition reassigned | Fencing/ownership, no double writes |
| Multi-threaded step | Two threads process overlapping items, reader state race | Thread safety and unique constraints |
| Duplicate scheduler trigger | Client times out after launch succeeded | Request ledger, same `JobInstance` |
| Manual rerun | Operator re-executes logical work | Distinguish restart vs. repair with a new output version |

One critical scenario to test explicitly:

```mermaid
sequenceDiagram
    participant M as Manager
    participant W as Worker
    participant D as Target System
    participant R as JobRepository / Broker
    M->>W: Assign item K
    W->>D: Send effect with key K
    D-->>W: Committed
    Note over W,R: Crash before ACK or checkpoint
    M->>R: Outcome of first attempt unknown
    R-->>M: Retry or redelivery
    M->>W: Re-assign item K
    W->>D: Re-send same key K
    D-->>W: Recognize prior effect, return equivalent result
```

A timeout does not prove the first write never happened. Target-side verification and response handling must be safe whether the earlier attempt **committed** or **did not commit**.

## 4. Database Writers: Atomic Constraints Are the Primary Defense

For databases supporting transactions and unique constraints, design keys around the **logical effect** rather than step attempt IDs. PostgreSQL example:

```sql
CREATE TABLE reconciliation_result (
    request_id       VARCHAR(100) NOT NULL,
    business_id      BIGINT NOT NULL,
    output_version   INTEGER NOT NULL,
    source_hash      VARCHAR(64) NOT NULL,
    amount           NUMERIC(19, 4) NOT NULL,
    processed_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (request_id, business_id, output_version)
);

INSERT INTO reconciliation_result (
    request_id, business_id, output_version, source_hash, amount
) VALUES (
    :request_id, :business_id, :output_version, :source_hash, :amount
)
ON CONFLICT (request_id, business_id, output_version)
DO NOTHING;
```

This key fits when each logical request produces one result per business ID and output version. If business rules forbid duplicate effects **across multiple requests**, choose a broader key or ledger scope. `ON CONFLICT DO NOTHING` only prevents inserting a duplicate row—it does **not** prove the conflicting content is valid. When an insert conflicts, read back the existing row and compare `source_hash` and `amount` against expected values; mismatches must raise an error or quarantine the record instead of silently ignoring it.

Example logic for a writer running inside a chunk transaction:

```java
public void write(Chunk<? extends ResultRow> chunk) {
    for (ResultRow item : chunk.getItems()) {
        int inserted = jdbcTemplate.update("""
            INSERT INTO reconciliation_result
              (request_id, business_id, output_version, source_hash, amount)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (request_id, business_id, output_version) DO NOTHING
            """,
            requestId, item.businessId(), outputVersion,
            item.sourceHash(), item.amount());

        if (inserted == 0) {
            ResultRow saved = loadExistingResult(
                requestId, item.businessId(), outputVersion);
            if (!sameBusinessPayload(saved, item)) {
                throw new IllegalStateException("Conflicting idempotency key");
            }
        }
    }
}
```

This is **illustrative code**, where `ResultRow`, `loadExistingResult`, and `sameBusinessPayload` are application components. A complete implementation must configure `ItemWriter`, transaction manager, `DataSource`, and error policies for your Spring Batch version, and test concurrency under the real DB isolation level. If the business writer uses a different `DataSource` or transaction than `JobRepository`, do not assume both commits are atomic.

### Database Checklist

- [ ] Unique indexes or primary keys enforce idempotency directly in the production database.
- [ ] Same-key conflicts with differing payloads are detected rather than treated as successful retries.
- [ ] Write path, dedup record, and business output commit in the same transaction when architecture allows.
- [ ] Never rely solely on an unlocked `SELECT exists → INSERT`: two workers can race.
- [ ] Deadlocks, failovers, rollbacks, concurrent inserts, and retries are tested at the production isolation level.
- [ ] The database does not silently overwrite an older wrong result via an unconditional `ON CONFLICT DO UPDATE`.

## 5. Out-of-Transaction Side Effects: APIs, Email, and Payments

External HTTP APIs, object storage, and brokers do not automatically enlist in Spring Batch chunk transactions. A request can succeed on the receiving system while the caller only sees a timeout. If the API supports idempotency keys, always send **the exact same stable key** for the same effect on every retry:

```http
POST /v1/settlements HTTP/1.1
Idempotency-Key: reconcile-20261126-s17:tx-10345:settlement:v1
Content-Type: application/json

{"transactionId":"tx-10345","amount":"1200.00","currency":"VND"}
```

This is an illustrative protocol only. Header names, key retention windows, `PENDING`/`COMPLETED` handling, and payload comparison depend on the API's official contract. Never assume an arbitrary API supports idempotency or stores keys forever.

If a provider does not support idempotency keys:

- Use a durable business reference ID and a status-lookup API before retrying, accounting for eventual consistency.
- Use a transactional outbox to persist intent to emit events in the same transaction as internal data. The dispatcher may still re-send; consumers should maintain an inbox/dedup table.
- For side effects that cannot be deduplicated directly, build compensation and manual reconciliation workflows.
- Move records with indeterminate outcomes to a pending-reconciliation state; never generate a fresh idempotency key and immediately resend.

In particular, **HTTP 500 or a timeout does not mean the effect did not occur**. For payments, transfers, and emails, check the target-system outcome per explicit policy before auto-retrying.

## 6. Message Brokers and Remote Chunking

In remote chunking, separate four distinct states:

```text
Published message ≠ worker received
Worker received ≠ effect committed
Effect committed ≠ ACK/reply reached manager
Reply reached manager ≠ all business data reconciled
```

Verify thoroughly:

- [ ] Broker uses durable queues/topics, with verified ACK, redelivery, dead-letter, and retention policies.
- [ ] Correlation ID identifies the chunk/attempt; idempotency key identifies the business effect and stays unchanged across attempts.
- [ ] Workers do not ACK before reaching an appropriate durable persistence point.
- [ ] Late or duplicate replies cannot overwrite the state of a newer attempt.
- [ ] Old messages replayed across a rolling deployment remain compatible with worker/manager schemas and serializers.
- [ ] Retry caps, backoff, and halt/quarantine rules exist for invalid payloads.
- [ ] Tested scenario: worker commits successfully, reply is lost, and broker redelivers.

Do not assume that broker producer idempotence or broker transactions make downstream database or API effects exactly-once. An outbox protects **saving the intent to send** within an internal transaction, but consumers must still tolerate message redelivery.

## 7. Partitioning, Ownership, and Multi-Threaded Steps

With partitioning, the same source row can be processed by two workers if ranges overlap, the manifest changes, or the manager reassigns a partition while the old worker is still alive. Writer-side idempotency limits damage, but does not replace **execution ownership control**.

For each logical job, freeze a **partition manifest**: partition name, `[fromId, toIdExclusive)` range, source snapshot, and partitioning algorithm version. On restart, `Partitioner` must return definitions matching existing `StepExecution` records. Never re-partition against current `MAX(id)` or rename partitions when resuming unfinished work.

An expired lease does not prove the old worker stopped writing—for example, network connectivity to the manager may drop while the worker still reaches the database. Before granting ownership to worker B, require a **fencing token** or solid proof that owner A has stopped:

```mermaid
flowchart TD
    A["Worker A is writing partition P"] --> B["Lost heartbeat / manager timeout"]
    B --> C{"Can A still write to the target system?"}
    C -->|Yes or unknown| D["Block reassignment; verify or fence A"]
    D --> C
    C -->|No longer authorized| E["Issue new attempt/token to B"]
    E --> F["B reads checkpoint and replays P"]
    F --> G["Writer checks idempotency key"]
    G --> H["Verify output and metadata"]
```

A token is true fencing only when **the target checks the token inside the same atomic boundary as the write**. Checking a token at the start of a method and writing afterward still leaves a race window. If an external API lacks fencing, combine strong idempotency with an explicit termination procedure for the old owner before reassigning.

In a multi-threaded step, `@StepScope` binds an instance to `StepExecution`; it **does not create a separate bean per thread** within the same step. Readers holding in-memory offsets, writers with mutable buffers, or shared caches must be verified for thread safety and restartability. Parallel steps can write concurrently to the same table or service, requiring dedup key scoping across steps.

**Distributed and multi-threaded checklist:**

- [ ] Partition manifest and source snapshot remain unchanged across restarts.
- [ ] Each logical partition has at most one authorized writer at a time; heartbeat loss, lease timeout, and returning old owners are tested.
- [ ] Target writer enforces idempotency atomically, even when two attempts race.
- [ ] Readers/processors/writers use isolated state strategies or proper synchronization in multi-threaded runs.
- [ ] Old and new workers during rolling deployments share compatible key contracts, schemas, and protocols.
- [ ] `JobExecutionId` or new partition attempt IDs are never used to alter the idempotency key for the same item.

## 8. Stable Inputs and Deterministic Processors

An idempotent writer cannot fix a **wrongly derived logical key**. Inspect inputs and computation logic:

| Component | Requirement | Example Bug |
| --- | --- | --- |
| Reader | Unique key, stable read order, proper checkpoint | Offset paging on a table receiving inserts/deletes causes skips or duplicates |
| Snapshot/watermark | Source dataset definition for a logical run is immutable | Restart reads a newer source version while keeping the old checkpoint |
| Processor | Reproducible calculation or explicit version/effective time | `LocalDateTime.now()` yields different amounts/expiries on retry |
| Step/ExecutionContext | Checkpoint keys and types remain compatible on restart | Context field renamed between two deployments |
| Writer | Compares actual payload against existing key | `DO NOTHING` hides same-key conflicts with differing data |

If the reader uses keyset pagination, use a deterministic sort key with a unique tie-breaker and explicit snapshot predicate. Do not trigger arbitrary side effects inside `ItemProcessor`: processors can be re-invoked on retry or rollback, and you must never assume `process()` runs only once per item.

A logical request should carry all parameters needed for determinism—such as `businessDate`, `sourceSnapshot`, and algorithm version—and keep them fixed across restarts. When source data or rules change intentionally, start an audited **new business run or repair run** per contract rather than disguising it as a rerun with altered technical parameters.

## 9. Mandatory Fault Injection Matrix

A happy-path test running the job once to completion **is not enough**. Before production, actively inject faults at replay-prone boundaries:

| Scenario | How to Inject Fault | PASS Criterion |
| --- | --- | --- |
| Duplicate same key, same payload | Invoke writer/API twice with identical operation key | Single logical effect; repeat call is no-op or returns prior result |
| Duplicate same key, different payload | Change amount/`sourceHash` on second call | Raises conflict/quarantine; never silently overwrites |
| Concurrent duplicate | Two processes write the same key simultaneously | Unique/atomic constraint blocks double effect |
| Crash before commit | Kill worker mid-chunk | Transaction rolls back; restart completes accurate data |
| Crash after effect, before checkpoint | Let external effect commit then kill process | Retry creates no second side effect |
| API timeout after server success | Server commits while client drops response | Retry with same key; lookup returns accurate outcome |
| Lost broker ACK/reply | Drop reply then redeliver chunk | Worker deduplicates; manager does not double-count |
| Worker heartbeat loss | Sever manager-worker link while worker still writes DB | Old owner fenced or reassignment blocked; no double write |
| Job restart after partition failure | One partition `COMPLETED`, another `FAILED` | Same `JobInstance`; completed partitions are not unexpectedly reprocessed |
| Manual repair | Correct a subset of completed output | Distinct repair ID/version, explicit scope, and audit trail |
| Source data mutation | Insert/update rows after checkpoint | Restart still processes the right snapshot or detects drift |
| Dedup TTL expiration | Replay late message near retention boundary | Keys are not purged before the committed replay window |
| High scale and retry storm | Increase concurrency, inject DB timeouts | Resource budget respected, final results remain accurate |
| Rolling deployment | Old and new workers/managers run concurrently | Key contracts compatible, output reconciled |

Do not inject faults only **before** external writes. The most critical window is **effect committed, checkpoint/ACK pending**: retrying is legitimate here because the caller cannot tell the prior attempt succeeded.

### Reproducible Integration Test Template

```text
Given:
  requestId = reconcile-20261126-s17
  sourceSnapshot = s17
  10_000 unique businessIds
  4 partitions with fixed manifest
  idempotencyKey = (requestId, businessId, effectType, effectVersion)

When:
  launch JobInstance for the first time
  worker p-02 commits several chunks
  inject crash after external effect commit but before checkpoint
  verify/fence old owner
  restart the exact same JobInstance
  redeliver several messages and retry the same API request

Then:
  JobInstanceId for the logical request stays unchanged
  JobExecutionId may change on restart
  only one valid owner processes p-02 at any point in time
  all 10_000 businessIds are processed per policy
  zero duplicate external effects exist
  conflicting differing payloads are detected
  Batch metadata matches target business results
```

This is a test contract/pseudocode, not a built-in Spring Batch script. The 10,000 count is an illustrative fixture; load tests should match production-like concurrency, pooling, transaction latency, and scale.

## 10. Verify Target Data, Not Just Metadata

After each fault test, reconcile **business invariants**:

1. **Coverage:** output business IDs match the expected snapshot set—none missing and none unexpectedly added outside policy.
2. **Uniqueness:** each logical effect has a single effective result; duplicate requests are tracked without re-applying the effect.
3. **Payload consistency:** the same operation key never carries two different payloads treated as success.
4. **Accounting:** monetary totals, checksums, or business aggregates match the source snapshot and rules.
5. **Ownership:** no two owners hold write authority over the same partition simultaneously.
6. **Recovery:** every accepted request either reaches terminal completion or enters a durable retry/quarantine state with a clear owner.

Example query to check duplicates by business key when inspecting an output table **lacking a unique constraint**, or auditing a staging copy:

```sql
SELECT request_id, business_id, output_version, COUNT(*) AS occurrences
FROM reconciliation_result
GROUP BY request_id, business_id, output_version
HAVING COUNT(*) > 1;
```

If the table already defines the corresponding primary key, that query will return zero duplicates in **that table**, yet you must still verify no duplicate effects exist in other tables, outbound events, or external APIs. Also check for **missing** records via an anti-join against the source snapshot—never conclude accuracy from `COUNT(*)` or `writeCount` alone.

When Spring Batch skips items under a skip policy or the processor filters items by returning `null`, reconcile against those policies rather than expecting every input row to produce an output row. Skipped/quarantined items require separate auditing and totals.

### Evidence Package to Retain

- Build/release version, Spring Batch and DB/broker versions, and tested retry/chunk/partition settings.
- Identifying `JobParameters`, `jobInstanceId`, execution/partition IDs, and fault-injection timestamps.
- Count of unique business effects, checksums/business totals, and blocked conflicts.
- API/broker correlation logs, external effect statuses, reconciliation outputs, and DLQ records.
- Resource metrics, recovery durations, retry counts, connection counts, deadlocks, and timeouts.

Do not store passwords, tokens, unnecessary PII, or sensitive payloads in test artifacts.

## 11. Production Observability and Conflict Runbook

| Metric / Signal | Purpose |
| --- | --- |
| `idempotency_duplicate_total` | Distinguish expected retries from abnormal duplicate spikes |
| `idempotency_payload_conflict_total` | Detect same-key requests carrying inconsistent data |
| `batch_job_execution` by `BatchStatus` | Identify failures, stuck jobs, and excessive restarts |
| `chunk_retry`, `rollback_count`, restart attempts | Pinpoint sources of replay |
| Queue redelivery, ACK timeout, reply lag, DLQ | Monitor retryable message flows |
| Partition owner, fencing rejections | Detect returning old workers or split-brain |
| Unique-key violations, DB locks/deadlocks, connection pool | Reveal contention and dedup overhead |
| Output unique counts, checksums, business totals | Measure correctness instead of completion status alone |

Never put full `requestId`/`businessId` values into metric labels with unbounded cardinality. Use structured logs or audit tables indexed by ID, keeping sensitive fields within authorized boundaries.

**Runbook when the same key arrives with a different payload or an ambiguous side effect:**

1. Pause or throttle dispatching for the logical scope at risk of corrupt writes; keep requests/messages durable.
2. Look up the key, source snapshot, payload hash, effect version, and attempt history.
3. Cross-check `JobRepository` against the target DB/API/broker to determine what actually committed.
4. Confirm no stale worker is still writing to that partition; drain/fence before recovery if one is active.
5. If it is simply a same-payload replay, proceed per idempotency policy. If the payload differs, quarantine it and find the upstream defect; if it is an intentional repair, issue an approved repair request/version.
6. If the side effect outcome is unknown, run the target's lookup/compensation protocol instead of sending a new key to "retry".
7. Record the root cause and add regression tests before re-enabling auto-retry.

## 12. Performance and Retention of Idempotency Mechanisms

Idempotency carries overhead. Unique indexes, dedup tables, payload hashing, API lookups, and transaction contention increase latency—especially with dozens of concurrent writers.

- **Atomic write first, optimize second:** a `SELECT exists` before `INSERT` adds round trips and still fails to eliminate races without unique constraints or locks.
- **Measure hot-key contention:** an upstream source emitting the same business ID repeatedly causes lock waits; measure p95/p99 commit latency, deadlocks, and retries.
- **Retain dedup records long enough:** retention must span job lifetime, restart windows, broker/DLQ replays, and operational recovery windows. Purging too early turns old replays into new effects.
- **Tier storage if needed:** for long dedup retention, partition or archive by policy while still blocking replays past retention or looking up archived outcomes.
- **Calculate connection budgets:** rolling deployments can run old and new workers simultaneously, and retries create burst load.
- **Cap retries:** backoff, jitter, concurrency caps, and circuit breakers prevent retry storms; never retry indefinitely after a business payload conflict.

For example, 10 workers with a max pool of 16 connections each can request up to 160 connections simultaneously, excluding the manager and other services. If the database budget is lower, the job hits timeouts and retries amplify load—an idempotent writer cannot solve resource exhaustion. Measure real bottlenecks and size concurrency accordingly.

## 13. Production Sign-Off Checklist

Check off each item using test results, contract docs, or observed evidence—never check an item off merely because `retry` is configured.

### Identification and Data

- [ ] Every logical operation has a stable idempotency key unique within its business scope.
- [ ] Identifying `JobParameters` do not change unintentionally on restart.
- [ ] Inputs use a verified snapshot/watermark or controlled mutation policy.
- [ ] Same-key differing payloads trigger a conflict or follow an explicit versioned repair flow.
- [ ] Dedup/unique-key storage retention covers the committed replay/recovery window.

### Transactions and Side Effects

- [ ] Business DB uses proper unique/atomic writes, verified under concurrent duplicate tests.
- [ ] DB transaction boundaries for the writer and checkpoint are verified.
- [ ] External APIs have tested idempotency, status lookup, or compensation flows.
- [ ] Outbox/inbox or broker ACK/reply handling matches redelivery semantics.
- [ ] Irreversible side effects have procedures to detect and resolve ambiguous outcomes.

### Scaling and Restarts

- [ ] Multi-threaded steps use thread-safe readers/processors/writers and valid checkpoints.
- [ ] Partition manifests, execution contexts, and step names remain compatible across restarts.
- [ ] Remote workers enforce ownership/leases/fencing or deterministic termination of stale owners.
- [ ] Retries and restarts reuse the same logical run instead of creating new `run.id` values to mask failures.
- [ ] Concurrency limits, connection budgets, retry budgets, and overload alerts are configured.

### Testing and Monitoring

- [ ] Replays with identical payloads, differing payloads, and concurrent dual-process writes are tested.
- [ ] Faults are injected before/after commits, on lost ACKs/replies, ambiguous timeouts, and worker heartbeat loss.
- [ ] Unique outputs, coverage, amounts/checksums, and external effects are reconciled.
- [ ] Metrics cover duplicates/conflicts, retries, stale executions, broker redeliveries, and data mismatches.
- [ ] Runbooks, owners, test evidence, and accepted residual risks are documented.

## 14. Evidence-Based GO / NO-GO Decision

| Condition | Recommended Assessment | Rationale |
| --- | --- | --- |
| Fault tests pass; outputs accurate; recovery and dedup observed | **GO** once other release gates pass | Evidence exists across replay-prone failure points |
| Only happy path tested; crash after external commit untested | **NO-GO** | Primary replay risk remains unverified |
| Unique constraint exists, but differing payload conflicts count as success | **NO-GO** | Can silently mask corrupt data |
| External API lacks idempotency and has no lookup/compensation | **NO-GO** if duplicate effects are unacceptable | No way to resolve ambiguous outcomes |
| Dedup TTL shorter than DLQ replay window | **NO-GO** | Old messages can trigger fresh effects |
| Partition reassigned while old owner can still write | **NO-GO** for workloads vulnerable to double writes | Missing fencing/ownership guarantees |
| Data accurate, but DB pool and broker exhaust resources during retries | **NO-GO** at current load settings | System cannot recover within resource budget |

These criteria serve as guidance for building a **production release gate**, not a built-in Spring Batch validator. Different business domains have varying tolerances for at-least-once delivery, compensation, and incidents; record the scope, conditions, and approver explicitly.

Example verification record:

```yaml
# Internal test artifact; not a Spring Batch configuration file.
checklist: production-idempotency
service: SPRING_BATCH_SCALING_OPERATIONS
release: reconciliation-1.8.0
logicalOperation: reconciliation-result
keyContract: requestId+businessId+effectType+effectVersion
sourceSnapshot: s17
dedupRetention: validated-against-replay-window
verifiedScenarios:
  - duplicate-same-payload
  - duplicate-different-payload
  - concurrent-duplicate
  - crash-after-external-commit
  - broker-redelivery
  - partition-fencing
businessReconciliation: PASSED
externalEffectsReconciliation: PASSED
loadAndRecovery: PASSED
decision: GO
evidenceReference: staging-run-id
```

## 15. Anti-Patterns to Eliminate

| Anti-Pattern | Consequence | Alternative |
| --- | --- | --- |
| "Job `COMPLETED` means no duplicates were written." | Metadata does not cover external side effects | Reconcile at the target |
| Adding a new `run.id` on every job failure | Creates a new `JobInstance`, discarding old checkpoints | Restart the same logical instance |
| Using `JobExecutionId` as the key | Key changes on every restart | Key by business operation |
| `SELECT` before `INSERT` without a unique constraint | Races between concurrent workers | Atomic insert / unique index |
| Ignoring all `ON CONFLICT` events | Hides inconsistent payloads | Compare payload/hash and alert |
| Treating broker ACK as proof the effect committed | Work can still be lost or duplicated | ACK/reply protocol + reconciliation |
| Reassigning a partition immediately on timeout | Old worker may still be writing | Fencing or confirmed shutdown |
| Believing `@StepScope` creates one instance per thread | Shared state can race within the same `StepExecution` | Test thread safety explicitly |
| Purging the dedup ledger too early | Late replays get re-applied | Align retention with replay/recovery windows |
| Testing duplicates only sequentially | Misses concurrent write races | Multi-worker fault injection |

## 16. Conclusion

**"Idempotency verified"** means the team has concrete evidence that retries, restarts, redeliveries, concurrency, and failure recovery do not cause duplicate or policy-violating business side effects. The keys are defining logical effects accurately, using stable keys, enforcing atomicity at the target system, checking payload consistency, and reconciling real data.

In Spring Batch scaled via multi-threaded steps, parallel steps, partitioning, and remote chunking, test the hardest failure windows: a worker that commits externally before ACKing/checkpointing, a stale owner still alive during partition reassignment, and restarts over partially processed datasets. Only when these scenarios are proven safe—backed by resource budgets and runbooks—should the production checklist item be marked complete.
