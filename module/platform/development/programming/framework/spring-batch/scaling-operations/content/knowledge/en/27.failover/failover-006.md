# Duplicate Execution After Failover in Spring Batch

## 1. Problem: The System Recovers, Yet Work May Run Twice

A `settlePayments` job is processing 500,000 transactions across multiple workers. When the manager loses connectivity, scheduler B assumes manager A is dead and launches a new job. Meanwhile, A only suffered a brief network glitch, keeps writing to the old database, or still holds an already-read chunk. Once connectivity returns, **both sides may process overlapping work**.

Another scenario doesn't even require two managers: a worker already **committed** data changes yet crashed before sending `ChunkResponse` or acknowledging delivery to the broker. The broker redelivers `ChunkRequest` to another worker; the chunk runs a second time. Even when `JobRepository` shows no two concurrent jobs running, business side effects can still repeat.

That is **duplicate execution after failover**: a logical operation, chunk, partition, or job is **attempted multiple times** due to role handoff, timeouts, lost ACKs, rolled-back checkpoints, or restarts violating the contract.

This topic belongs to the **Failover** chapter of module `SPRING_BATCH_SCALING_OPERATIONS`. The module focuses on scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, ensuring thread safety, handling retry/restart, operating jobs, and choosing architectures within real resource budgets. In scale-out workloads, you must distinguish **valid replay for recovery** from **duplicate writes corrupting business state**.

After this lesson, you will be able to:

- Distinguish duplicate `JobExecution`, `StepExecution`, chunk delivery, and business side effects.
- Explain how scheduler failover, worker failover, broker redelivery, DB failover, and lost checkpoints cause repeated execution.
- Identify when Spring Batch `JobRepository` prevents duplicate launches and when it is **insufficient** to protect business outcomes.
- Design stable owners, leases, fencing tokens, input snapshots, and operation keys for restarts.
- Write idempotent writers using PostgreSQL unique constraints and Spring transactions.
- Test crashes before/after commit, split-brain, concurrent managers, and RPO mismatches; build a safe reconciliation runbook.

> **Example scope:** Spring Batch **5.2.x**, Spring Boot 3.x, Java 17+, PostgreSQL, and Spring Integration/JMS for remote workers. Exact APIs, SQL, and ACK mechanics may vary by version and transport.

## 2. Classify Duplicates Before Trying to Prevent Them

Not every repeated function call is a bug. Retries and restarts are necessary mechanisms for batch jobs to make forward progress after failures. What matters is **which unit repeats and which effect must stay unique**.

| Level | Repeat Example | Acceptable? | Safeguard |
| --- | --- | --- | --- |
| **Job launch** | Two schedulers both launch `settlePayments` | Two owners must never concurrently run the same scope | Shared `JobRepository`, identifying `JobParameters`, leader gate/fencing |
| **`JobExecution`** | A `JobInstance` has a `FAILED` execution followed by a `COMPLETED` one | **Normal** during a valid restart | Restart metadata, identical identity and snapshot |
| **Step/partition** | Old partition still runs while new manager re-dispatches same range | Dangerous if two workers write concurrently | Ownership, step metadata, lease/fencing, and idempotent writer |
| **Chunk attempt** | Chunk rolls back and items are re-read | **Normal** if side effects didn't commit or are idempotent | Transactions, checkpoints, retry policy |
| **Message delivery** | JMS redelivers the same `ChunkRequest` | Expected property of at-least-once | ACK/transactions and durable deduplication |
| **Business operation** | Debiting an account twice for the same payment | Usually **unacceptable** | Stable operation ID, unique constraint/ledger, downstream idempotency |
| **Reply/contribution** | A `ChunkResponse` is redelivered | Must be controlled to avoid double-counting metrics | Correlation, response handling/reconciliation |

Three goals are frequently confused:

1. **At-most-one active owner:** no two processes hold authority to create/dispatch new work for the same logical run.
2. **At-least-once processing attempt:** on crash, a work unit can be retried so nothing is dropped.
3. **Exactly-once business effect:** each logical operation produces **at most one committed business effect**, while every required operation completes or is explicitly reported missing.

Even when Goal 1 holds, duplicate chunk deliveries still occur on worker crashes. Even when business effects are idempotent, a job can drop work if checkpoints advance ahead of business data. Thus you need **overlap prevention, duplicate-effect suppression, and coverage reconciliation** as three independent layers.

## 3. Four Points Where Duplicate Execution Easily Arises

```mermaid
flowchart LR
    S["Scheduler / leader"] --> M["Manager Job/Step"]
    M --> RQ[("Request queue / partition dispatch")]
    RQ --> W1["Worker A"]
    RQ --> W2["Worker B"]
    W1 --> DB[("Business DB / ledger")]
    W2 --> DB
    W1 --> PQ[("Reply queue")]
    W2 --> PQ
    PQ --> M
    M --> META[("JobRepository metadata")]
    S2["Standby scheduler"] -. "failover / resume" .-> M2["New manager"]
    M2 -. "reassign same scope?" .-> RQ
    M2 --> META
```

### 3.1. Scheduler/Manager Overlap

```text
T0  Scheduler A is elected leader; Manager A starts JobInstance 501.
T1  Network A <-> control plane drops, while A can still write to DB.
T2  Scheduler B assumes A is lost and is elected new leader.
T3  Without fencing, B may re-dispatch the same partition.
T4  A and B both process operation O-71.
```

**An expired heartbeat does not prove the old process stopped.** An expired lease lets a new owner step up safely only if the system can **revoke the old owner's write authority**. In distributed platforms, this is typically implemented via a **monotonically increasing fencing token** validated at the protected resource.

With an intact **shared JDBC `JobRepository`**, Spring Batch generally blocks creating two concurrent executions for the same `JobInstance` using states, transactions, and repository constraints. However, that does not turn Spring Batch into a fence for every **external side effect**, nor does it protect against two nodes reading split repositories or custom dispatching outside the framework.

### 3.2. Worker Commits Then Loses ACK/Reply

```text
T0  Manager sends ChunkRequest(sequence=12, items=[A,B]).
T1  Broker delivers request to Worker 1.
T2  Worker 1 COMMITs data for A and B.
T3  Worker 1 crashes before ACKing request or publishing ChunkResponse.
T4  Broker redelivers the same request to Worker 2.
T5  Worker 2 executes A and B again if the writer isn't idempotent.
```

JMS `JMSRedelivered` is a delivery hint, **not proof of whether the business DB committed**. Nor is `JMSMessageID` a stable business identifier when the manager rebuilds requests after a restart.

### 3.3. Metadata Checkpoint Rolls Backward

```text
T0  Worker COMMITs 100 business operations.
T1  Manager/worker updates StepExecution + ExecutionContext.
T2  Metadata DB fails over to an async standby missing checkpoint T1.
T3  Restart resumes from old checkpoint, re-reading 100 already-committed operations.
```

If job input is stable and the writer is idempotent, this replay is safe. If the writer runs `UPDATE balance=balance+amount` without a deduplication key, balances get credited twice.

### 3.4. Checkpoint Advances Ahead of Data After DB Failover

```text
T0  Primary business DB confirms commit of 100 operations.
T1  Separate metadata DB writes checkpoint = 100.
T2  Business DB fails over asynchronously; standby lacks final 20 commits.
T3  Restart sees checkpoint = 100 and skips re-reading the 20 lost operations.
```

This is a **gap**, not a duplicate—yet a deduplication mechanism **neither detects nor repairs gaps**. You must reconcile the source manifest against the new primary's ledger and backfill missing work.

## 4. `JobInstance` and `JobExecution`: Duplicate or Valid Restart?

In Spring Batch:

- `Job` is the job definition.
- `JobInstance` is identified by **job name + identifying `JobParameters`**.
- `JobExecution` is a single execution attempt of a `JobInstance`.
- `StepExecution` is an execution of a step or partition inside a `JobExecution`.

Example for a business day:

```text
Job: settlePayments
  identifying parameters:
    businessDate=2026-11-26
    tenantId=7
    manifestId=payments-v5

  JobInstance 501
    JobExecution 901  -> FAILED
    JobExecution 902  -> COMPLETED  (restart after recovery)
```

**Two `JobExecution`s belonging to the same `JobInstance` are not inherently duplicates.** That is normal restart history when the previous execution terminated and the new one resumes from valid state.

A common mistake is having the scheduler inject `runTimestamp=now()` or a random UUID into **identifying parameters** on every failover. The launcher then creates a **brand-new `JobInstance`**, ignoring the prior instance's checkpoints and reprocessing previously committed records from scratch.

### 4.1. Suggested Identifying Parameters Contract

| Parameter | Identifying? | Rationale |
| --- | --- | --- |
| `businessDate` | Yes | Distinguishes business dates |
| `tenantId` | Yes | Keeps tenants isolated |
| `manifestId`/`snapshotVersion` | Yes when defining logical input set | Keeps data source stable for restarts |
| `traceId` | No | Observability only |
| `requestedBy` | Usually no | Changing trigger/scheduler does not change the logical job |
| `failoverAttempt` | Usually no | Attempt count should not alter `JobInstance` identity |

No universal identifying rule fits every domain, yet you must **define and preserve stability** according to business meaning. A business rerun after `COMPLETED` is a fresh business decision requiring explicit versioning/operation policies—**not an excuse to dodge duplicate checks** by randomizing parameters.

### 4.2. What Can the Repository Prevent?

When multiple schedulers hit **the same JDBC `JobRepository`** with identical identifying parameters, Spring Batch enforces launch checks:

- `JobExecutionAlreadyRunningException` when metadata shows an execution still running.
- `JobInstanceAlreadyCompleteException` when the instance already completed and is non-restartable.
- Restartability and execution-state checks before creating a new attempt.
- Transactions/isolation on `create*` operations and database constraints limiting concurrent launcher races.

Never delete `BATCH_JOB_EXECUTION`, edit `JOB_KEY`, or flip `STARTED → FAILED` arbitrarily to "unlock" a job. If the old process is still writing, doing so turns a failover incident into two competing supposedly valid owners.

### 4.3. Where the Repository Is Insufficient

`JobRepository` **does not** verify whether a JMS request committed to the worker DB, force two processes to share one JDBC session, or track external REST/payment/email side effects. Therefore, **per-logical-operation idempotency** is mandatory even when the launcher runs strictly one `JobInstance` at a time.

## 5. Single Active Owner: Leader Election, Leases, and Fencing

At the coordination layer, the goal is preventing **two managers from dispatching** the same logical run on failover. Mechanisms offer varying levels of protection:

| Mechanism | What It Helps With | Where It Falls Short |
| --- | --- | --- |
| Run only one scheduler replica | Simplifies launching | Live replica loses control-plane connectivity; no HA |
| Kubernetes leader election/lease or equivalent coordinator | Elects leader via heartbeat/lease | Old leader may not stop business writes when lease expires |
| TTL-based distributed lock | Reduces odds two launchers claim the same run | Old owner keeps executing after lock expires |
| Shared `JobRepository` and create isolation | Blocks concurrent executions of same `JobInstance` in metadata | Does not directly fence external side effects outside repository |
| **Monotonic fencing token** checked by resource | Rejects writes from stale owners | Requires consistent token authority and write-site enforcement |
| **Unique operation ledger** | Blocks duplicate side effects per logical operation | Does not prevent redundant reads/compute or detect missing ops |

### 5.1. Why TTL Locks Alone Are Not Enough

```text
T0  Owner A acquires lease, token=41, expires at 10:00:30.
T1  A suffers GC pause or network partition and fails to renew lease.
T2  At 10:00:31, Owner B acquires new lease, token=42.
T3  A resumes; its heap still holds pre-read data and DB credentials.
T4  If DB never checks tokens, A keeps writing as if still leader.
T5  B concurrently writes the same logical operations.
```

**Lease expiry only authorizes electing a new owner; it does not revoke the old owner's ability to write.** Hence fencing: each ownership transfer issues a **monotonically increasing epoch/token**, and target resources accept writes only for the current valid epoch.

### 5.2. How Are Fencing Tokens Used?

```mermaid
sequenceDiagram
    participant A as Manager A - token 41
    participant C as Coordinator/Lease DB
    participant B as Manager B - token 42
    participant D as Business DB / service
    A->>C: Acquire lease -> epoch 41
    A->>D: Write(operation O-1, epoch=41)
    D-->>A: Commit
    Note over A: Pause / disconnect
    B->>C: Lease A expired, acquire -> epoch 42
    B->>D: Write(operation O-2, epoch=42)
    D-->>B: Commit
    A->>D: Write(operation O-2, epoch=41)
    D-->>A: Reject stale epoch 41
```

Manager A/B are illustrative coordination owners. With remote workers, propagate the **run epoch** inside request/partition contexts and verify the epoch in **every write transaction**. A worker merely logging a token without the DB checking it is **not fencing**.

Strong fencing requires:

1. **Consistent epoch issuer**: monotonically increasing, never reverting across authority restarts, restores, or failovers.
2. **Matching run key**: epoch scoped clearly to the logical run/range (e.g., `tenantId + businessDate + manifestId`).
3. **Resource enforcement**: business DB/API rejects stale epochs **inside the same transaction/critical section** holding the side effect.
4. **No stale token replay**: an old owner reconnecting cannot have old tokens accepted.
5. **Old owner halts dispatch**: stop sending new work once lease renewal fails; checking leases only in the manager isn't full fencing, though it cuts wasted work.

### 5.3. SQL Ownership Claim Example (PostgreSQL)

Example using **one strongly transactional PostgreSQL database** as the authority. Table:

```sql
CREATE TABLE batch_run_owner (
    run_key VARCHAR(180) PRIMARY KEY,
    owner_id VARCHAR(100) NOT NULL,
    epoch BIGINT NOT NULL CHECK (epoch > 0),
    lease_expires_at TIMESTAMPTZ NOT NULL
);
```

Claiming an unowned or genuinely expired run:

```sql
-- Illustrative atomic claim. If another owner still holds a valid
-- lease for this run, RETURNING produces zero rows.
INSERT INTO batch_run_owner
       (run_key, owner_id, epoch, lease_expires_at)
VALUES (:runKey, :ownerId, 1,
        clock_timestamp() + INTERVAL '30 seconds')
ON CONFLICT (run_key) DO UPDATE
SET owner_id = EXCLUDED.owner_id,
    epoch = batch_run_owner.epoch + 1,
    lease_expires_at = clock_timestamp() + INTERVAL '30 seconds'
WHERE batch_run_owner.lease_expires_at < clock_timestamp()
RETURNING epoch;
```

An active owner can **renew** via conditional update:

```sql
UPDATE batch_run_owner
SET lease_expires_at = clock_timestamp() + INTERVAL '30 seconds'
WHERE run_key = :runKey
  AND owner_id = :ownerId
  AND epoch = :epoch
  AND lease_expires_at > clock_timestamp()
RETURNING epoch;
```

If zero rows return, the process must treat itself as **no longer owner** and stop accepting or dispatching new work. Avoid reusing the same `ownerId` across processes: combine an instance UUID/container identity with the epoch.

**Critical warning:** these two SQL statements manage *leases* only—they **do not by themselves block an old worker from writing to the DB**. Writers must also check the token and acquire proper locks/isolation inside their transactions. If the business DB and lease DB are **two separate clusters**, a local business DB transaction cannot atomically lock the coordinator's lease row; you need fencing enforced by the business resource/downstream itself or another design. Furthermore, if the epoch-issuing DB undergoes **asynchronous failover and loses the row increment to epoch=42**, the new primary could see epoch=41—breaking monotonicity. Choose an authority with matching durability/failover guarantees or a non-regressing epoch source.

### 5.4. Checking Epoch Inside the Business Transaction

If `batch_run_owner` and business tables reside **in the same PostgreSQL database and `DataSource`**, you can validate the epoch while holding a row lock through commit:

```sql
BEGIN;

SELECT epoch
FROM batch_run_owner
WHERE run_key = :runKey
  AND owner_id = :ownerId
  AND epoch = :epoch
  AND lease_expires_at > clock_timestamp()
FOR UPDATE;

-- If zero rows: ROLLBACK, reject stale owner.
-- If present: run idempotent writer (Section 7), check
-- operation key, then perform business write in the SAME transaction.
-- Hold row lock until COMMIT; never run unconditional UPDATEs
-- when the operation marker already exists.

COMMIT;
```

Why the row lock matters: if you merely `SELECT epoch` and commit early, a new owner could acquire the lease right before the old owner writes. `FOR UPDATE` (or an equivalent lock/constraint) serializes **the old writer's commit** against **acquiring the new epoch** on that row. Trade-off: long transactions delay owner failover; keep chunk sizes and durations bounded.

This pattern does not protect emails/HTTP calls outside the DB transaction. When side effects hit an external service, **that target service** must enforce the token and idempotency key at its commit point. Sending an `epoch` HTTP header that the service never checks provides observability only, not fencing.

### 5.5. When Do You Not Need a Custom Lease Table?

Not every batch job needs a hand-rolled distributed coordinator. If the whole job runs through a scheduler with leader fencing, a shared durable `JobRepository`, and idempotent workers, that may satisfy your SLA. Prefer proven orchestration/lease tooling tested via runbooks instead of introducing another error-prone state store. **Explicit fencing** is especially critical when a deposed owner could keep causing non-idempotent side effects after ownership transfers.

## 6. Identifying Business Operations: Deduplication Keys Must Be Durable

A frequent mistake is tying deduplication to **transport IDs** or **execution attempt IDs**:

```text
JobInstance ID       : 501 (same instance across restarts)
JobExecution ID      : 901 -> 902 (changes on restart)
StepExecution ID     : 2001 -> 2048 (may change)
Chunk sequence       : 12 (depends on request/counter)
JMSMessageID         : ID:A -> ID:B (changes on republish)
Business operation ID: payment:tenant-7:invoice-9001:charge-v1
```

If a writer uses `JMSMessageID` as its idempotency key, a republished request gets a fresh message ID and bypasses deduplication. If it uses `JobExecution ID`, every restart looks like brand-new work. **The key must encode invariant business meaning**, such as `(tenantId, invoiceId, operationType, businessVersion)` or a source event ID.

### 6.1. Three Questions Before Choosing an Operation Key

1. **When must repeats be suppressed?** Within a single delivery, within one `JobInstance`, or even if the job is re-executed another day?
2. **What if the same key arrives with a different payload?** Treat as a data/contract error and quarantine—never silently ignore discrepancies.
3. **How long must the key live?** Ledger TTL/retention must outlast stale requests, retries, reruns, and audit windows. Purging markers early can re-enable duplicate side effects.

Example: an invoice-billing job might rerun to fix reporting, yet **must never charge twice**. Here `(invoiceId, CHARGE)` may need to be independent of `businessDate` or `batchRunId`. Conversely, a versioned report builder might include `snapshotVersion` in the operation key to permit writing a valid new version.

### 6.2. Do Not Confuse Logical Exactly-Once with Physical Exactly-Once

Under at-least-once delivery, workers can receive and evaluate the same item multiple times. The practical target is **at most one committed effect per logical operation**, not guaranteeing the JVM invokes `ItemWriter.write(...)` strictly once across every failure.

```mermaid
flowchart TD
    A["Receive item / ChunkRequest"] --> B["BEGIN DB TX"]
    B --> C{"Operation key exists?"}
    C -->|"No"| D["Claim key + apply business effect"]
    C -->|"Yes, payload matches"| E["Skip reapplying side effect"]
    C -->|"Yes, payload differs"| F["Fail + audit conflict"]
    D --> G["COMMIT"]
    E --> G
    F --> H["ROLLBACK / quarantine"]
```

**A unique constraint + single DB transaction** strongly protects side effects within the same database. However, if an operation also sends emails or calls external APIs outside the DB, you need downstream idempotency or outbox/inbox patterns; a local transaction cannot roll back the outside world.

## 7. Hands-On: Idempotent Writer When Jobs or Workers Re-Execute

Suppose a batch applies `delta` adjustments to balances in **PostgreSQL**. The input set carries stable operation IDs from a fixed manifest. Workers may receive the same item again after manager failover or JMS redelivery, yet **balances change at most once** per operation.

### 7.1. Business Schema Design

```sql
CREATE TABLE account_balance (
    tenant_id BIGINT NOT NULL,
    account_id BIGINT NOT NULL,
    balance NUMERIC(20, 2) NOT NULL,
    PRIMARY KEY (tenant_id, account_id)
);

CREATE TABLE processed_operation (
    operation_id VARCHAR(160) PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    account_id BIGINT NOT NULL,
    delta NUMERIC(20, 2) NOT NULL,
    completed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

In this example, both tables reside in **the same PostgreSQL `DataSource`**, manipulated inside **the worker's same local DB transaction**.

`operation_id` must derive **from business identity** (e.g., `invoice:9001:adjustment:rev-1`) and stay identical across every `JobExecution`, retry, or redelivery for that operation. Even though `processed_operation` omits the word "batch," it is not a Spring Batch built-in table: it is an **application ledger** we design ourselves.

### 7.2. Logical Operation DTO

```java
// BusinessOperation.java (placed in a shared DTO module
// or versioned contract between manager and worker).
package example.batch;

import java.io.Serializable;
import java.math.BigDecimal;

public record BusinessOperation(
        String operationId,
        long tenantId,
        long accountId,
        BigDecimal delta
) implements Serializable {}
```

Never place JPA entities with lazy proxies, open connections, huge object graphs, or secrets inside chunks. For remote chunking, maintain a consistent serializer/codec and version contract between manager and workers.

### 7.3. Writer: Marker and Business Write Commit Together

```java
// IdempotentWorkerWriterConfig.java
package example.batch;

import java.math.BigDecimal;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Configuration
public class IdempotentWorkerWriterConfig {

    private record StoredOperation(
            long tenantId, long accountId, BigDecimal delta) {}

    @Bean
    public ItemWriter<BusinessOperation> idempotentWorkerWriter(
            @Qualifier("businessJdbcTemplate") JdbcTemplate jdbc,
            @Qualifier("businessTransactionManager")
                    PlatformTransactionManager businessTx) {

        TransactionTemplate transaction = new TransactionTemplate(businessTx);

        return chunk -> transaction.executeWithoutResult(txStatus -> {
            for (BusinessOperation operation : chunk.getItems()) {
                if (operation.operationId() == null
                        || operation.operationId().isBlank()
                        || operation.tenantId() <= 0
                        || operation.accountId() <= 0
                        || operation.delta() == null) {
                    throw new IllegalArgumentException(
                            "Invalid logical operation");
                }

                int inserted = jdbc.update("""
                        INSERT INTO processed_operation
                            (operation_id, tenant_id, account_id, delta)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT (operation_id) DO NOTHING
                        """,
                        operation.operationId(),
                        operation.tenantId(),
                        operation.accountId(),
                        operation.delta());

                if (inserted == 1) {
                    int updated = jdbc.update("""
                            UPDATE account_balance
                               SET balance = balance + ?
                             WHERE tenant_id = ? AND account_id = ?
                            """,
                            operation.delta(),
                            operation.tenantId(),
                            operation.accountId());
                    if (updated != 1) {
                        throw new IllegalStateException(
                                "Account missing or outside allowed scope");
                    }
                } else {
                    StoredOperation previous = jdbc.queryForObject("""
                            SELECT tenant_id, account_id, delta
                              FROM processed_operation
                             WHERE operation_id = ?
                            """,
                            (rs, rowNum) -> new StoredOperation(
                                    rs.getLong("tenant_id"),
                                    rs.getLong("account_id"),
                                    rs.getBigDecimal("delta")),
                            operation.operationId());

                    if (previous == null
                            || previous.tenantId() != operation.tenantId()
                            || previous.accountId() != operation.accountId()
                            || previous.delta().compareTo(operation.delta()) != 0) {
                        throw new IllegalStateException(
                                "Same operation ID with different payload");
                    }
                    // Valid duplicate: skip updating balance again.
                }
            }
        });
    }
}
```

**Key strengths of this design:**

- `INSERT ... ON CONFLICT DO NOTHING` and the unique key on `operation_id` allow concurrent workers to race; at most one transaction commits a marker for the logical operation.
- The marker and `UPDATE account_balance` share **the same DB transaction**, so if any item fails pre-commit, **all chunk changes in that attempt roll back**.
- When a marker already exists, the writer **verifies the payload** rather than blindly skipping. Same ID with a different account or amount is a contract error that fails for audit.
- After a database failover, new connections to the valid primary see whichever markers **survived on the new primary**. Replaying the same operation ID will not double-apply if the marker and side effect committed and stayed intact.
- Under **asynchronous replication loss** combined with **external non-DB service calls**, the marker may vanish while the external side effect remains: this local ledger alone cannot solve that; you need downstream idempotency and reconciliation.

If a chunk holds multiple operations for the same account, each operation ID remains independent. Requests can be resent after a manager restart; **never generate random operation IDs on the worker per received request**.

**Scope caveat:** this snippet focuses on transactional deduplication. In multi-tenant systems, also verify `tenantId` belongs to the assigned manifest/scope rather than checking positivity alone. Never let a worker query extra operations outside its chunk to "make up" for failover gaps.

### 7.4. Where Does the Transaction Sit in Spring Batch?

In **remote partitioning**, workers run a complete `Step`. Spring Batch 5.2 declares the transaction manager on the builder:

```java
// Example worker step config; @StepScope beans and
// ExecutionContext-filtered reader are defined separately.
@Bean
public Step partitionWorkerStep(
        JobRepository jobRepository,
        @Qualifier("businessTransactionManager")
        PlatformTransactionManager businessTx,
        @Qualifier("partitionReader") ItemReader<BusinessOperation> reader,
        @Qualifier("idempotentWorkerWriter")
        ItemWriter<BusinessOperation> writer) {

    return new StepBuilder("partitionWorkerStep", jobRepository)
            .<BusinessOperation, BusinessOperation>chunk(100, businessTx)
            .reader(reader)
            .writer(writer)
            .build();
}
```

Here `StepBuilder.chunk(100, businessTx)` wraps the chunk in a transaction. `TransactionTemplate` in the writer defaults to `PROPAGATION_REQUIRED` and **participates in the existing transaction** when sharing the same transaction manager/resource; avoid carelessly setting `REQUIRES_NEW` when all-or-nothing semantics are wanted.

In **remote chunking**, Spring Batch 5.2's `RemoteChunkingWorkerBuilder` constructs an `IntegrationFlow`/handler without **automatically providing a business transaction manager** for the writer. The writer in Section 7.3 creates a local transaction for the chunk's SQL; if the processor triggers side effects before the writer, adjust boundaries to cover process+write or move side effects into the transactional service.

### 7.5. Why `WRITE_COUNT` Alone Cannot Guard Against Duplicates

Suppose a request carries 100 items, of which 60 operations already committed in an earlier attempt. The worker receives all 100 items and deduplicates 60 markers; Spring Batch's `StepContribution`/`WRITE_COUNT` does not automatically equal **newly committed business operations**.

For observability, distinguish:

```text
Items received by worker  : 100
Unique business operations: 40 newly committed
Duplicates suppressed    : 60
Logical processing result : 100 items accounted for
```

These numbers are illustrative. Measure **unique ledger entries**, deduplication counts, transaction commits/rollbacks, and actual target data—not merely `ItemWriter` invocations or metadata `WRITE_COUNT`.

## 8. Side Effects Outside the Database: Outbox, Inbox, and Downstream Idempotency

If a worker sends emails, calls payment APIs, or publishes messages after updating the DB, a local transaction cannot roll back external systems. Duplicate execution after failover can unfold like this:

```text
Worker A:
  DB COMMIT operation O-100.
  HTTP charge(O-100) -> provider processes payment.
  Worker crashes before receiving HTTP response.

Worker B (replay):
  Sees HTTP outcome UNKNOWN.
  Calls charge(O-100) again without an idempotency key.
  -> Risks double-charging.
```

Mitigation strategies:

| Case | Protection Pattern |
| --- | --- |
| Side effects in the same database | Marker + business write in the same transaction |
| DB + emitted events | **Transactional outbox** recording publish intent in the same DB TX; publisher may resend |
| Broker → consumer → DB | **Transactional inbox/dedup** keyed by stable message/business operation ID |
| HTTP/payment API | Provider-supported **idempotency key**; query transaction status on timeout |
| Target lacks idempotency support | Reconciliation, quarantine/investigation, and compensation; never blindly retry unboundedly |
| Whole job output must appear atomically | Staging + validation + atomic/versioned publish |

Outbox flow diagram:

```mermaid
flowchart LR
    W["Worker transaction"] --> DB[("Business rows + operation marker + outbox row")]
    DB --> D["Outbox dispatcher"]
    D --> Q[("Event broker")]
    Q --> C["Downstream consumer"]
    C --> I[("Inbox/dedup by eventId")]
```

An outbox **does not promise single-delivery publishing**. The dispatcher can publish an event and crash before marking it sent, so downstream consumers still deduplicate by `eventId`. When an external API times out, **never mint a fresh idempotency key on retry**.

## 9. Safe Restart After Failover: Do Not "Swap `runId` to Make It Run"

When a manager dies abnormally, the repository may keep `JobExecution.STATUS=STARTED` and `END_TIME=NULL`. If automation detects a timeout and calls launch again:

1. **Using the same identifying parameters:** `JobRepository` may reject the launch because the prior execution is still `STARTED`—a protective signal requiring investigation.
2. **Changing identifying `runId`:** the system creates a **new `JobInstance`**, ignoring saved checkpoints and re-reading input from the beginning.
3. **Editing old metadata with unchecked SQL:** the old execution or old worker might still be alive; both can keep writing the same data.

**There is no safe universal "force restart" command for all `UNKNOWN`/`STARTED` states.** You need a procedure verifying owners, business effects, metadata, and messages before relaunching work.

### 9.1. Preconditions Before Launching a New Attempt

| Precondition | Evidence to Gather |
| --- | --- |
| Old owner stopped or fenced | Orchestrator/scheduler/DB fencing; not heartbeat timeout alone |
| A valid `JobRepository` is ready | Single agreed writable DB primary; valid schema/sequences/roles |
| Correct `JobInstance` known | Job name + fixed identifying parameters |
| Old execution eligible for recovery | `FAILED`/`STOPPED` status or approved runbook handling stale `STARTED` |
| Input compatible with checkpoints | Immutable manifest/snapshot/ordering; step context readable |
| Writers tolerate replay | Operation ledger, transactions, and downstream idempotency |
| In-flight messages assessed | Requests, replies, DLQs, redeliveries, and stale-run correlation |
| RPO caused no undetected gaps | Source manifest compared against business ledger on new primary |

If any precondition fails, **never invent a new parameter and rerun the entire job** just to avoid an exception.

### 9.2. What Does `JobOperator.restart(...)` Do?

In Spring Batch 5.x, `JobOperator.restart(jobExecutionId)` starts a **new `JobExecution` for a restartable `JobInstance`** per metadata. It is a **Spring Batch job-level operation**, not a retry of a broken JDBC transaction.

- It cannot resume an interrupted JDBC transaction across failover.
- It does not guarantee external side effects never ran in the previous attempt.
- It does not automatically filter late replies from an old worker.
- It does not replace checking stale `STARTED` states and restartability rules.

If a step reads 1,000 items, the checkpoint says "read 900," yet the business DB actually committed all 1,000, restarting may pass 100 items through the writer again. **Idempotency** turns that replay into a safe no-op rather than a duplicate business effect.

### 9.3. When Should a New `JobInstance` Be Created?

An **intentional business rerun** may legitimately require a new `JobInstance`—for instance, `manifestVersion=v2` containing corrected inputs that must publish a new versioned result. In that case:

- Distinguish which logical operations **are allowed to repeat** vs. those that are not.
- Never copy an old `StepExecutionContext` into the new instance manually.
- Use business versions / corrected operation IDs when genuinely performing a new business action.
- Reconcile old vs. new versions, particularly for payments or already-emitted events.

Choose between "restart vs. rerun" based on **source data semantics and side-effect rules**, not whichever command throws fewer errors.

## 10. Remote Partitioning: Duplicate Owners for the Same Range

In remote partitioning, the manager creates `StepExecution` and `ExecutionContext` per partition; workers read ranges such as `[startInclusive, endExclusive)`.

Example:

```text
partition0001 -> tenant=7, ID [1,2501)
partition0002 -> tenant=7, ID [2501,5001)
partition0003 -> tenant=7, ID [5001,7501)
partition0004 -> tenant=7, ID [7501,10001)
```

Duplicate scenario after failover:

```text
T0  Worker A is processing partition0002.
T1  Manager times out, assuming A is dead.
T2  New manager reassigns partition0002 to Worker B.
T3  A keeps running and commits record ID=3000.
T4  B also commits ID=3000 if fencing/dedup are absent.
```

A `StepExecution` represents an assigned range; **two processes receiving the same job do not turn `ExecutionContext` into a DB lock**. Both logging `partition0002` simply means both believe they own the same partition.

### 10.1. Worker Contract When Claiming a Partition

- Read `tenantId`, `startInclusive`, `endExclusive`, and `snapshotId` from `StepExecutionContext`; **fail fast** if missing or invalid.
- Readers and writers share **the exact scope predicate**. Never process out-of-partition items to "cover" for another failed worker.
- When using epochs/fencing, carry the epoch issued to the **current run/partition owner**; backends must reject stale epochs.
- Keep operation IDs stable across retries/restarts; records already committed by Worker A do not re-apply side effects when Worker B picks up the partition.
- Never alter `partitionName → assigned scope` mappings mid-`JobInstance` when grid size or worker count changes.

### 10.2. Disjoint Ranges Still Allow Duplicate Execution

Two distinct partitions may be completely disjoint, yet **a single partition** gets assigned to two workers after a timeout. Thus:

\[
\forall i \ne j:\ P_i \cap P_j = \varnothing
\]

is sound data partitioning, yet **insufficient** to guarantee only one worker processes `P_i` at a time. You still need *execution attempt* ownership and *item effect* idempotency.

### 10.3. Scaling Out Does Not Grant "Work Stealing" Rights

A fast worker may finish its partitions early and sit idle; it must never run `SELECT * FROM orders WHERE processed=FALSE` to grab another partition's rows unless backed by an **atomic** work-claiming mechanism and updated metadata contract.

If dynamic distribution is needed, choose a purpose-built strategy (such as remote chunking or a claim/lease-based task queue) without mixing two independent assignment sources.

## 11. Remote Chunking: Duplicate Delivery, Duplicate Reply

Spring Batch Integration uses `ChunkRequest<T>` and `ChunkResponse`. In the **Spring Batch 5.2** API, `ChunkRequest` carries `sequence`, `items`, `jobId` (`JobInstance` ID), and `StepContribution`.

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker request queue
    participant A as Worker A
    participant B as Worker B
    participant DB as Business DB
    participant R as Broker reply queue
    M->>Q: ChunkRequest(seq=17, jobId=501)
    Q->>A: Delivery attempt 1
    A->>DB: COMMIT operation markers + business rows
    Note over A: Crash before ACK/reply
    Q->>B: Redelivery attempt 2
    B->>DB: Reads ledger; skips duplicate effect
    B->>R: ChunkResponse(seq=17)
    R->>M: Reply correlated
```

**JMS request ACK**, **business DB commit**, **publishing `ChunkResponse`**, **JMS reply ACK**, and **`JobRepository` checkpoint** are distinct steps. No default local transaction spans all of them.

### 11.1. Duplicate Requests Do Not Equal Duplicate `ChunkResponse`s

- Requests may redeliver due to worker crashes/rollbacks; the identical `ChunkRequest` payload reaches another worker.
- The manager may rebuild requests for the same logical work on restart with a **new `JMSMessageID`**.
- A worker may publish a reply while its request ACK fails; the broker redelivers the request, generating **multiple replies**.
- Replies themselves can redeliver to the manager if the inbound reply consumer rolls back or misses ACK.

Distinguish the signals:

| Symptom | What to Investigate |
| --- | --- |
| `JMSRedelivered=true` on request | Request was redelivered; whether DB effect committed remains unknown |
| `ChunkResponse.isRedelivered()` | Flag inside reply payload; not automatically identical to request redelivery |
| Two `ChunkResponse`s with same `jobId/sequence` | Possible duplicate reply; inspect manager writer version and correlation |
| Reply arrives at wrong `JobInstance` | Shared reply queue lacking proper routing, or stale run |
| Manager times out while request queue is empty | Message unacked, worker mid-write, misrouted reply, or reply ACKed into RAM and lost |

Never manually forge `ChunkResponse.isSuccessful` to "force the job done." Successful responses must reflect actual handler outcomes, and the manager must receive valid replies per protocol. Any custom reply replay/dedup layer must conform to your exact Spring Batch Integration version—**never discard `StepContribution` arbitrarily**.

### 11.2. Shared Reply Queue Across Two Managers

If Managers A and B subscribe to one **JMS reply queue** as competing consumers, the broker can hand Job A's reply to Consumer B. Having `jobId` inside the payload does not automatically route messages at the broker. B could ACK and drop A's reply, causing A to time out.

Design **per-manager/run reply destinations**, message selectors, or well-tested routers, plus policies for stale post-failover replies. Never assume a single shared queue named `batch.replies` works for all topologies.

### 11.3. Durable Reply Paths and Manager Crashes

An inbound JMS adapter may ACK a reply and hand it to an **in-RAM** `QueueChannel` on the manager; if the manager crashes before polling it, the ACKed response is lost. That creates an **unknown outcome** at the Batch layer despite a committed business DB.

For reliable recovery, evaluate:

- A `PollableChannel` backed by durable storage, or receiving replies directly from durable middleware per API capabilities.
- Inbound reply listener ACK/transaction boundaries so replies aren't ACKed prematurely.
- Preserving correlation and required headers across Spring Integration adapters.
- Reconciliation when workers committed yet the manager missed contributions.

Do not merely raise `maxWaitTimeouts` to fix replies already ACKed and lost in RAM; longer timeouts never resurrect lost memory.

## 12. Database Failover Alters Both Ledger and Checkpoints

Suppose metadata and business DBs run on **two independent clusters**:

| Post-Failover | Business Operation Ledger | `JobRepository` | Risk |
| --- | --- | --- | --- |
| Metadata checkpoint **rolls back**, business effect survives | Marker present | Context misses latest chunks | Replay; idempotent writer blocks duplicates |
| Business DB WAL **rolls back**, metadata checkpoint stays ahead | Marker **lost** | Step marked past those items | **Gap** that won't auto-replay; requires repair |
| Both intact, JMS reply lost | Marker present | Manager hasn't seen success | Timeout/restart; must reconcile |
| Old and new primaries both accept writes | Ledger/metadata can diverge | Two `JobInstance`/`StepExecution` histories | Split-brain; neither single source is trustworthy |
| Operation hits external API and ledger is lost | External effect may have occurred | Batch unaware | **UNKNOWN**; query downstream by stable key |

Never equate `JobRepository` with a "business ledger." It manages job/step metadata; no built-in table logs *every committed business operation*. `StepExecution.STATUS=COMPLETED` neither proves an account wasn't double-credited nor proves zero items were dropped after an RPO mismatch.

### 12.1. Recovery Rules When Commit Outcome Is Unclear

If a worker loses connectivity right at `COMMIT`, separate three states:

1. **CONFIRMED_COMMITTED:** marker/side effect durably verified on the active primary and related systems.
2. **CONFIRMED_NOT_APPLIED:** verified evidence shows the logical operation produced no effect; safe to execute initially.
3. **UNKNOWN:** missing or conflicting evidence due to async replication loss, external API timeout, split-brain, or missing audits.

For `UNKNOWN`, never blindly retry all side effects. **Quarantine or reconcile** with external systems first before deciding to replay or compensate. Disconnecting at the commit boundary **never proves rollback**.

### 12.2. Fencing Authority Must Survive Failover Too

An epoch token is worthless if its issuer can roll backward after an async restore or if two primaries issue tokens concurrently. When using a lease table as authority, enforce durability/consensus/fencing for **that database itself**. For sensitive workloads, tie write authorization to an authority with proven uniqueness rather than putting a lock table in an ordinary DB and assuming complete distributed fencing.

## 13. Diagnostic SQL for Duplicates and Stale Executions

The queries below are **read-only**, targeting Spring Batch 5.2's default `BATCH_` schema and PostgreSQL syntax. Adjust table prefixes or schemas if customized.

### 13.1. List `JobExecution`s for a `JobInstance`

```sql
SELECT ji.JOB_NAME,
       ji.JOB_INSTANCE_ID,
       je.JOB_EXECUTION_ID,
       je.STATUS,
       je.START_TIME,
       je.END_TIME,
       je.LAST_UPDATED,
       je.EXIT_CODE
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
WHERE ji.JOB_NAME = :jobName
ORDER BY ji.JOB_INSTANCE_ID,
         je.CREATE_TIME,
         je.JOB_EXECUTION_ID;
```

Seeing two `JobExecution`s for one `JobInstance` **does not prove a duplicate**: a `FAILED` run followed by a `COMPLETED` run is a normal restart. Check **overlapping execution times**, real owners, repository state, run scopes, and actual side effects.

### 13.2. Find `JobInstance`s with Multiple Attempts Marked Active

```sql
SELECT ji.JOB_NAME,
       je.JOB_INSTANCE_ID,
       COUNT(*) AS active_attempt_count,
       MIN(je.START_TIME) AS first_started_at,
       MAX(je.LAST_UPDATED) AS last_metadata_update
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_JOB_INSTANCE ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE je.STATUS IN ('STARTING', 'STARTED', 'STOPPING')
GROUP BY ji.JOB_NAME, je.JOB_INSTANCE_ID
HAVING COUNT(*) > 1
ORDER BY active_attempt_count DESC, ji.JOB_NAME;
```

With an intact shared `JobRepository` and no out-of-band SQL edits, this signals **an anomaly needing investigation**. Still, `STARTED` statuses may be *stale* post-crash; this query does not prove both processes remain alive. Conversely, two `JobInstance`s with different identifying parameters covering overlapping logical data **will not show up in this query**.

### 13.3. List Potentially Stale Executions

```sql
SELECT ji.JOB_NAME,
       je.JOB_INSTANCE_ID,
       je.JOB_EXECUTION_ID,
       je.STATUS,
       je.START_TIME,
       je.LAST_UPDATED,
       CURRENT_TIMESTAMP - je.LAST_UPDATED AS metadata_age
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_JOB_INSTANCE ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE je.STATUS IN ('STARTING', 'STARTED', 'STOPPING')
  AND je.LAST_UPDATED < CURRENT_TIMESTAMP - INTERVAL '30 minutes'
ORDER BY je.LAST_UPDATED;
```

The **30-minute threshold is purely illustrative**, not an auto-fail rule. A long tasklet or a step between metadata flushes may still be running. Verify processes/containers, lease epochs, connections, and broker state before flagging an execution for recovery.

### 13.4. Inspect Partitions Showing Signs of Rerun

```sql
SELECT je.JOB_INSTANCE_ID,
       se.STEP_NAME,
       COUNT(*) AS step_execution_attempts,
       MIN(se.START_TIME) AS first_attempt,
       MAX(se.END_TIME) AS latest_end
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
  AND se.STEP_NAME LIKE 'workerStep:%'
GROUP BY je.JOB_INSTANCE_ID, se.STEP_NAME
HAVING COUNT(*) > 1
ORDER BY se.STEP_NAME;
```

Seeing `workerStep:partition0002` twice may be a **valid retry/restart**, not necessarily a duplicate bug. Correlate timestamps, commit/rollback counts, owner IDs, operation audits, and whether two attempts ever overlapped in execution time.

### 13.5. Reconcile Source Manifest Against Ledger

Assume custom application tables **not built into Spring Batch**:

```sql
CREATE TABLE expected_operation (
    manifest_id VARCHAR(100) NOT NULL,
    operation_id VARCHAR(160) NOT NULL,
    PRIMARY KEY (manifest_id, operation_id)
);
```

Query detecting **missing operation markers**:

```sql
SELECT e.operation_id
FROM expected_operation e
LEFT JOIN processed_operation p
  ON p.operation_id = e.operation_id
WHERE e.manifest_id = :manifestId
  AND p.operation_id IS NULL
ORDER BY e.operation_id;
```

If `processed_operation` and `expected_operation` reside on two separate clusters, you cannot run this JOIN directly unless staged into a suitable reconciliation environment. For external non-DB side effects, **a missing marker does not prove the external API never received the call**.

Query detecting business operations outside the assigned manifest:

```sql
SELECT p.operation_id
FROM processed_operation p
LEFT JOIN expected_operation e
  ON e.operation_id = p.operation_id
 AND e.manifest_id = :manifestId
WHERE e.operation_id IS NULL;
```

**Caution:** `processed_operation` may hold operations from **many manifests**. Without a `manifest_id` column or complete ledger linkage, the second query will also return valid rows from other manifests. Use it only within a properly scoped ownership boundary; never delete "extra" rows via this SQL.

### 13.6. Duplicate Attempts Differ from Duplicate Commits

If an application audit table logs **each attempt** (e.g., `processing_attempts` with `operation_id`, `worker_id`, `started_at`, `outcome`):

```sql
SELECT operation_id,
       COUNT(*) AS attempt_count,
       COUNT(DISTINCT worker_id) AS distinct_workers
FROM processing_attempts
WHERE started_at >= :fromTime
GROUP BY operation_id
HAVING COUNT(*) > 1
ORDER BY attempt_count DESC;
```

This only proves **multiple attempts occurred**, not that side effects committed twice. Confirm duplicate *business effects* via target-system commit audits or unique constraints plus state verification. If the ledger enforces a unique PK, `COUNT(*) ... GROUP BY operation_id` naturally returns at most one row; it confirms the constraint exists, **not that every external side effect is intact**.

## 14. Monitoring: Catch Duplicates Early Without False Alarms

| Metric / Signal | Purpose | How to Avoid Misreading |
| --- | --- | --- |
| Multiple active `JobExecution`s per `JobInstance` | Alert on launch/owner overlap | `STARTED` may be stale; doesn't prove both processes live |
| Two scheduler leaders/epochs dispatching | Alert on broken fencing/leader election | Log epoch + run key + source together |
| Worker processing attempts per operation | Spot sudden spikes in retries/redeliveries | Attempts > 1 do not mean double commits |
| `duplicateSuppressedCount` | Measure ledger effectiveness and replay volume | High counts can reflect healthy failover recovery, not corruption |
| `payloadMismatchCount` | Same key with differing payloads | Severe contract breach; quarantine immediately |
| `JMSRedelivered` and unacked request counts | Show broker retries or worker crashes | Header never proves DB didn't commit |
| Reply correlation mismatch / stale replies | Detect cross-run or stale replies | Don't discard misrouted replies blindly after ACK |
| Missing manifest operations | Catch **gaps** from RPO or checkpoint skew | Requires fixed input snapshot and complete audit |
| Business DB commits/rollbacks/lock waits | Gauge worker contention | Rising lock waits may indicate duplicate owners or overscaling |
| `OptimisticLockingFailureException` | Suspect two writers updating same `StepExecution` | Never "fix" by removing `VERSION` |

A strong dashboard separates **transport deliveries**, **worker attempts**, **unique business commits**, and **manager-accounted outcomes**. These counts may **legitimately differ** even while the system works correctly.

### 14.1. Suggested Structured Log Fields

```text
jobName=settlePayments
jobInstanceId=501
jobExecutionId=902
manifestId=payments-v5
runKey=tenant-7:2026-11-26:payments-v5
leaderEpoch=42
partitionName=workerStep:partition0002
chunkSequence=17
operationId=payment:invoice-9001:charge-v1
workerId=worker-b
deliveryAttempt=2
dbOutcome=COMMITTED
duplicateSuppressed=true
replyPublished=true
```

These are **application-synthesized observability fields**; not all exist natively in `ChunkRequest` or `JobRepository`. Never log tokens, secrets, PII payloads, or sensitive financial details. Propagate trace IDs across broker/API boundaries and keep node clocks synchronized for timeline reconstruction.

## 15. Runbook to Prevent Duplicate Execution After a Failover

Recover in strict order: **eliminate dual owners → establish what committed → decide what needs replay → controlled restart**. Never start by re-invoking the entire job.

### Phase A — Stop New Duplicate Work from Being Issued

1. Gate schedulers/`JobLauncher` for **the impacted logical run** so multiple nodes do not trigger simultaneous restarts.
2. Identify the current owner and any stale owners with expired leases. Revoke/fence old owners' write authority before granting new dispatch rights.
3. Record `jobName`, identifying `JobParameters`, `JobInstance` ID, `JobExecution` ID, scheduler epoch, worker IDs, and in-flight partitions/chunks.
4. Confirm the DB has **strictly one valid write primary**. If the old primary isn't fenced yet, pause business writes that risk duplicates; never manually promote extra nodes.
5. If requests/replies remain on the broker, **never purge queues** "to clean up"; messages may be the sole record of work not yet acknowledged to the manager.

### Phase B — Gather Evidence of True State

1. Inspect `BATCH_JOB_INSTANCE`/`BATCH_JOB_EXECUTION`/`BATCH_STEP_EXECUTION` and `ExecutionContext`s; **do not edit statuses**.
2. Check whether old managers/workers remain alive or hold writable DB connections; if so, stop/fence them safely.
3. Retrieve the source manifest/snapshot and job **logical operation IDs**.
4. Reconcile the operation ledger/business DB on the new primary: committed, not applied, unknown.
5. Inspect broker ready/unacked/redelivery/DLQ counts, pending replies, and per-run routing.
6. Check RPO across metadata DB, business DB, and broker; note any possible WAL/replication loss.
7. For external APIs, query status endpoints using stable idempotency keys before concluding an operation never ran.

### Phase C — Choose Action Per Work Group

| Post-Failover Evidence | Recommended Decision | What Never to Do |
| --- | --- | --- |
| Marker & business effect durable; metadata missed it | Allow idempotent replay so Batch completes/reconciles | Reapply side effects without deduplication |
| In manifest, absent from ledger, confirmed unprocessed downstream | Run missing operations per contract | Wipe checkpoints blindly to rerun everything |
| Metadata says `COMPLETED`, ledger missing markers due to RPO | Run repair job from manifest, then reconcile | Treat `COMPLETED` as proof of data completeness |
| External API operation is `UNKNOWN` | Quarantine, query provider/audit, then decide | Resend charge with a new idempotency key |
| Old worker still holds write capability | Fence first before transferring ownership | Let two workers share scope hoping for "luck" |
| Reply belongs to wrong `JobInstance` or is stale | Route/isolate per contract, verify DB | ACK and silently drop unconditionally |
| Stale `STARTED` metadata | Follow Spring Batch recovery workflow after ownership check | Run ad-hoc `UPDATE BATCH_JOB_EXECUTION SET STATUS='FAILED'` |

### Phase D — Resume Under a Single Verified Owner

1. Confirm current owner/leader epoch, with zero old owners permitted to write.
2. Verify input snapshot and partition mappings match the failed run.
3. If state/restartability permits, **restart the exact `JobInstance`**; if dedicated repair is needed, launch a run with distinct business semantics.
4. Start workers at low concurrency first; monitor `duplicateSuppressedCount`, DB locks, connection pools, redeliveries, and throughput.
5. Increase throughput only once unique business operations and reconciliation progress cleanly.
6. Never enable unbounded retries on `COMMIT` outcome `UNKNOWN` or payload mismatches.

### Phase E — Close Out and Prevent Recurrence

1. Verify manifest coverage: **zero missing items** and zero unapproved extra side effects.
2. Cross-check `StepExecution`/`JobExecution` against the ledger and external system states.
3. Verify broker request/reply queues hold zero ownerless messages; resolve DLQs with audit trails.
4. Record safe RTO (including **reconciliation** duration) and blocked duplicate attempt counts.
5. Run a postmortem covering ownership/fencing, ledger retention, failover root cause, and monitoring quality.

**Rule:** "resumed" is complete only once **business correctness** is verified—not merely when `JobExecution` hits `COMPLETED` or the DB answers `SELECT 1`.

## 16. Empirical Testing: Must Hit Exact Failure Windows

Strong failover tests require two independent observations:

- **Infrastructure/metadata:** scheduler owner, `JobRepository`, JMS deliveries, worker attempts, and statuses.
- **Business:** operation keys and side effects **actually committed**.

Using a sample input of 1,000 logical operations in a fixed manifest, chunk size 100, two standby managers, and three workers, run the following cases in **isolated staging**.

### 16.1. Failure Injection Matrix

| Test | Simulated Scenario | Mandatory Proof |
| --- | --- | --- |
| **1. Two schedulers launch concurrently** | A and B both launch identical identifying parameters | One logical `JobInstance`; never two valid active owners writing concurrently |
| **2. Leader loses network while keeping DB access** | A loses lease yet retains connection; B receives new epoch | A is fenced when writing with stale epoch |
| **3. GC pause longer than TTL** | A pauses 60s on a 30s lease then wakes up | A cannot continue committing after new owner takes over |
| **4. Worker dies before DB commit** | Kill after item 70/100 pre-commit | DB rolls back entire chunk or per contract; replay is safe |
| **5. Worker dies after DB commit, before ACK** | Commit completes, then kill before JMS ACK/reply | Broker may redeliver, yet side effects do not repeat |
| **6. Worker commits then reply is lost** | Block reply queue or manager consumer | Zero duplicate business effects; planned recovery for reply/accounting |
| **7. Reply redelivery** | Roll back reply consumer post-receipt | Manager/reply layer deduplicates properly without inflating contributions |
| **8. Reply hits wrong manager** | Two `JobInstance`s share reply infrastructure concurrently | Correlation/routing prevents consuming/ACKing another run's reply |
| **9. Metadata checkpoint rolls back** | Fail over metadata DB while business DB keeps commits | Replay creates zero duplicates; markers and counters reconcile |
| **10. Business DB RPO rolls back** | Promote async standby missing recent commits | **Missing operations** detected even if metadata shows `COMPLETED` |
| **11. Commit outcome unknown** | Sever connection during `COMMIT` | Zero blind retries; classified and reconciled by operation ID |
| **12. Same operation ID, different payload** | Send duplicate key with altered account/amount | Fail fast; never treat mismatched payload as valid duplicate |
| **13. Two workers race same operation ID** | Two separate transactions write concurrently | Unique constraint blocks double effect without retry storms |
| **14. Step scope mutated** | Change partition range/manifest across restarts | Mismatch detected; read scope never silently expands |
| **15. Fencing authority fails over** | Restore coordinator from lagging replica/snapshot | Tokens never regress, or system rejects unsafe handoff |
| **16. External API timeout** | Provider already charged while worker missed response | Retry with identical idempotency key or reconcile; zero double charges |
| **17. Old owner reconnects post-resume** | Reconnect A after B processed partial work | A produces zero additional side effects |
| **18. Poison request + redelivery** | Missing-schema / undeserializable payload | Bounded retries, DLQ routing, zero fake success responses |

Never test live split-brain against production; use a staging HA cluster with working fencing and recoverable data.

### 16.2. Testing the Idempotent Writer with JUnit

The snippet below is an **integration test fragment** against PostgreSQL with a Spring context wired with `idempotentWorkerWriter` and `businessJdbcTemplate`, plus a seeded account holding balance `100.00`. Run with proper cleanup so tests don't depend on prior runs.

```java
import example.batch.BusinessOperation;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.junit.jupiter.api.Assertions.*;

class DuplicateExecutionIntegrationTest {
    @Autowired
    @Qualifier("idempotentWorkerWriter")
    ItemWriter<BusinessOperation> writer;

    @Autowired
    @Qualifier("businessJdbcTemplate")
    JdbcTemplate jdbc;

    @Test
    void duplicateDeliveryDoesNotApplyDeltaTwice() throws Exception {
        BusinessOperation op = new BusinessOperation(
                "test-invoice-9001-charge-v1",
                7L, 9001L, new BigDecimal("10.00"));

        writer.write(Chunk.of(op));
        writer.write(Chunk.of(op)); // simulate retry/redelivery

        BigDecimal balance = jdbc.queryForObject("""
                SELECT balance FROM account_balance
                WHERE tenant_id = ? AND account_id = ?
                """, BigDecimal.class, 7L, 9001L);

        Integer markerCount = jdbc.queryForObject("""
                SELECT COUNT(*) FROM processed_operation
                WHERE operation_id = ?
                """, Integer.class, op.operationId());

        assertNotNull(balance);
        assertEquals(0, new BigDecimal("110.00").compareTo(balance));
        assertEquals(1, markerCount);
    }
}
```

**Do not wrap the test method in an outer auto-rollback transaction** if verifying that the writer commits independently when Spring Batch/JMS drops connectivity. The test above **verifies sequential replay only**—not concurrency or real DB failover.

### 16.3. Testing Concurrency with Two Transactions

Have two worker JVMs (or two threads with separate transaction contexts/connections) receive the same `operationId` simultaneously. Use a barrier so both attempt marker insertion concurrently; then assert:

- At most one `processed_operation` marker commits for that logical operation.
- Account balance changes by `delta` strictly once.
- The losing worker recognizes the duplicate and validates payload **without looping on exceptions**.
- If the winning transaction rolls back, the peer worker can legitimately claim the key.
- After retries, zero stale locks or leaked connections remain.

**Note:** a JUnit test calling `writer.write(...)` twice sequentially does not test races; real DB unique constraints are what protect under concurrency.

### 16.4. Overall Validation After Failover Tests

For a manifest of 1,000 valid operations, minimum pass criteria:

1. **Coverage:** 1,000 logical operation IDs completed, or accounted for in an approved/reconciled skip/failure list.
2. **Uniqueness:** zero operations produced two committed business effects.
3. **Scope:** zero tenants/files/ranges processed outside the manifest.
4. **Identity:** strictly one active owner epoch wrote for the run per contract.
5. **Metadata:** restart history remains intact; old and new executions have explainable states.
6. **Messaging:** every remaining request/reply has clear ownership and handling status.
7. **Recovery:** zero `UNKNOWN` operations were recklessly auto-replayed.

**Checking `STATUS=COMPLETED` or an empty request queue alone never proves a test passed.**

## 17. Performance Impact of Duplicate Execution

Even when idempotency succeeds, **reprocessing** still consumes CPU, network, DB connections, and transactions. If failover causes 20% of chunks to redeliver, useful throughput drops noticeably.

Let:

- `N_unique`: count of **newly completed** logical operations;
- `N_attempt`: total worker attempts executed (including duplicates);
- `T`: elapsed processing time (seconds).

A simple observability ratio:

\[
\text{Replay amplification} =
\frac{N_{\mathrm{attempt}}}{N_{\mathrm{unique}}}
\]

Suppose 10,000 logical operations require 13,000 worker attempts post-failover:

\[
\text{Replay amplification} = \frac{13\,000}{10\,000} = 1.3
\]

A value of 1.3 means **an average of 1.3 attempts per unique operation**—not that 30% of data double-committed. If `N_unique=0` during an interval, the ratio is undefined; dashboards should display "no unique completions" rather than dividing by zero.

Useful throughput:

\[
R_{\mathrm{useful}} = \frac{N_{\mathrm{unique}}}{T}
\]

Adding workers while stale requests flood redeliveries can **raise the attempt rate** without raising `R_useful`. Track **new commits/s**, not only messages consumed/s.

### 17.1. Leases, Fencing, and Contention

Validating epochs with `SELECT ... FOR UPDATE` on **one row per run** can accidentally serialize all workers writing to that run on a single lock, eroding partitioning gains. That is the trade-off of the simple pattern in Section 5.4.

Designs for higher throughput:

- Fence at **the partition/worker-task claim boundary** rather than locking globally on every item, provided the resource still blocks stale writes at commit time.
- Use **per-partition ownership/fencing** to reduce contention while preserving fixed scope mappings.
- Route writes through a write-gateway service validating tokens and business operation IDs atomically.
- Keep transactions short; avoid holding ownership-row locks across multi-minute chunks.
- Measure p95/p99 lock waits and rejected stale writes before committing to a design.

Never drop token validation solely for prettier throughput numbers if the system genuinely needs to block deposed owners from causing side effects.

### 17.2. Designing Retention for the Operation Ledger

A ledger storing hundreds of millions of operation IDs needs dedicated partitioning, indexing, and retention. If markers are purged after 7 days while the broker allows retries or archive reprocessing after 30 days, **an old request can bypass deduplication and trigger side effects twice**.

Base retention on **maximum replay windows and business commitments**:

- Lifetime of requests, replies, DLQs, and manual replay windows.
- `JobInstance` restart windows and DB backup restore windows.
- Audit, chargeback, or post-publish adjustment requirements.
- Archival/tombstone strategies when compacting detailed ledgers.

Never purge the ledger merely because `JobRepository` pruned old `JobExecution` rows; the two datasets serve different purposes.

## 18. Anti-Patterns Leading to Post-Failover Duplicates

| Anti-Pattern | Why It Fails | Replace With |
| --- | --- | --- |
| **Heartbeat timeout = old owner dead** | Process may still write while cut off from control plane | Resource-enforced fencing tokens |
| **TTL lock without token** | Lease expires while old process retains credentials | Monotonic epochs and stale-write rejection |
| **Two schedulers both relaunch** | Launch race can double-execute workload | Leader gate + shared `JobRepository` + unique run identity |
| **Adding identifying `runId=UUID` on failed restart** | Creates different `JobInstance`, loses checkpoints | Restart exact `JobInstance` or follow rerun policy |
| **Manual `UPDATE ... SET STATUS='FAILED'`** | Can force restart while old execution stays alive | Ownership-verification runbook and metadata recovery |
| **Using `JMSMessageID` as dedup key** | Retries mint new messages with fresh IDs | Stable logical operation ID |
| **Using `JobExecution ID` as unique key** | Restarts change execution ID | Attempt-independent business key |
| **Checking duplicates in RAM** | Crash wipes state; peer workers don't see it | Durable unique constraint / ledger |
| **`SELECT` then `INSERT` without constraint** | Two transactions can both see no key | Unique constraint and atomic claim |
| **Writing marker in separate TX from business write** | Crash leaves "done" marker without effect or effect without marker | Marker + side effect in same DB TX |
| **Swallowing exceptions and returning success reply** | Broker may ACK despite DB rollback; manager misrecords | Contract-compliant error propagation / failure replies |
| **Merely raising retry counts** | Increases attempts without resolving unknown outcomes | Idempotency/reconciliation and bounded retries |
| **Monitoring queue depth only** | Unacked requests or pending replies still exist | Ready + unacked + replies + ledger |
| **Treating `WRITE_COUNT` = business commits** | Logical metadata counts diverge from DB effects | Ledger + business audits |
| **Trusting `COMPLETED` guarantees zero gaps** | Business DB can lose WAL after metadata commit | Manifest-to-ledger reconciliation |
| **Purging DLQ and stale replies immediately** | Destroys evidence and risks dropping real work | Quarantine + audit + owner/routing policy |
| **Ignoring same operation ID with different payload** | Masks mapping bugs or data tampering | Fail-fast / mismatch audit |
| **Storing fencing tokens in rollback-prone DB** | Async failover can reissue stale epochs | Durable/consistent authority with self-fencing |
| **Allowing two primaries during network split** | Split-brain, divergent commit histories | HA controller, quorum, and pre-promote fencing |
| **Scaling workers while DB is still recovering** | Retry storms, pool exhaustion, lock contention | Metric-driven concurrency ramp-up |

### 18.1. Rapid Triage Questions

When someone reports "the job ran twice after failover," do not jump to blaming Spring Batch. Ask in order:

1. **Are there two `JobExecution`s in one `JobInstance`, or two distinct `JobInstance`s?** If distinct, why did identifying parameters change?
2. **Did two managers/workers genuinely overlap in time?** Or was the first execution merely stale `STARTED`?
3. **Was the duplicate a request delivery, a writer call, or a business commit?** What does the ledger show?
4. **Was the old owner fenced?** Does the target resource actually validate the token on write?
5. **Is the last commit outcome known?** If not, were external APIs called?
6. **Do metadata and business DBs have different RPOs?** Are any operations missing despite `COMPLETED`?
7. **Do stale requests/replies remain on the broker?** Are shared reply queues misrouting?

Answering these seven questions pinpoints **the exact layer causing repetition**, preventing misguided fixes across the whole system.

## 19. Scale-Out Duplicate Execution Prevention Checklist

- [ ] Logical jobs/runs use **stable identifying `JobParameters`**; failover attempts never mint random `JobInstance`s.
- [ ] Manager and workers share one durable logical `JobRepository`; two metadata primaries cannot diverge.
- [ ] Schedulers enforce gating/leader election; deposed owners are **fenced** upon ownership transfer.
- [ ] Verified that lease TTLs **do not** stop side effects unless target resources check fencing tokens.
- [ ] Epochs/tokens increase monotonically and cannot regress on restore/DB failover; old-owner reconnect tested.
- [ ] Workers process only their assigned `ExecutionContext` scope or `ChunkRequest` items without expanding scope.
- [ ] Input manifests/snapshots and partition mappings stay fixed when restarting the same `JobInstance`.
- [ ] Logical operation IDs stay invariant across retries, restarts, and redeliveries, matching business semantics.
- [ ] Duplicate-blocking unique constraints live in the real database, not RAM or check-before-insert queries.
- [ ] Markers and DB business mutations share **the same transaction**, without accidental `REQUIRES_NEW`.
- [ ] Identical keys with differing payloads trigger errors/audits rather than silent suppression.
- [ ] Non-DB external side effects use appropriate idempotency keys, outboxes, inboxes, or reconciliation.
- [ ] Retries are bounded with backoff; `COMMIT` outcome `UNKNOWN` is never blindly retried.
- [ ] Remote chunking distinguishes request ACK, reply ACK, `ChunkResponse`, and business commit.
- [ ] Reply routing targets the right manager/run with policies for stale messages and durable replies.
- [ ] Stale `STARTED` states in `JobRepository` follow a runbook confirming old processes stopped or were fenced.
- [ ] Reconciliation detects **missing operations** even when metadata says `COMPLETED`.
- [ ] Monitoring separates attempts, suppressed duplicates, new unique commits, active owners, and broker redeliveries.
- [ ] Operation ledger retention exceeds all relevant replay, restart, DLQ, and audit windows.
- [ ] Tested concurrent schedulers, post-commit worker crashes, lost replies, metadata lag, and business DB RPO lag.
- [ ] Tested authority/epoch failover, expired-lease GC pauses, stale-owner reconnects, and split-brain prevention.
- [ ] Runbook covers stop issuance → fence → inspect → reconcile → resume → verify, never auto-relaunching on DB recovery alone.

## 20. Summary

**Duplicate execution after failover** surfaces in many ways: two schedulers launching one run, two workers taking one partition, a redelivered `ChunkRequest`, or a batch re-reading items after a rolled-back checkpoint. Not every retry is wrong; what must be prevented is **two owners concurrently applying unauthorized effects** and **one logical business operation committing multiple times**.

A trustworthy scale-out Spring Batch architecture combines:

1. **Dispatch ownership:** consistent `JobRepository`, stable identifying parameters, leader election, and fencing where needed.
2. **Fixed work scope:** immutable partition/chunk inputs without unauthorized work expansion.
3. **Transactions + idempotency:** durable operation keys, unique constraints, payload-mismatch checks, and downstream deduplication.
4. **Evidence-based recovery:** inspecting metadata, broker state, ledgers, external API states, and RPO mismatches before restarting.
5. **Realistic fault testing:** proving behavior before/after DB commit, JMS ACK, reply delivery, checkpointing, and old-owner resurrection.

**The goal is not "the writer never runs twice"**—that is impractical in systems subject to crashes and restarts. The goal is that every unit of work runs **completely**, business effects apply **strictly once per logical key**, and ambiguous outcomes are detected and reconciled prior to replay.

### Official References

- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html) — repository transactions, isolation, concurrency, and table prefixes.
- [Spring Batch 5.2 — Configuring a Job / Restartability](https://docs.spring.io/spring-batch/reference/5.2/job/configuring.html) — `JobInstance`, identifying parameters, and restarts.
- [Spring Batch 5.2 — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html) — `JobOperator`, recovery, and stale executions.
- [Spring Batch 5.2 — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html) — `JobExecution`/`StepExecution`/`ExecutionContext`, `VERSION`.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html) — multi-threading, parallel steps, and partitioning.
- [Spring Batch 5.2 — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/externalizing-execution.html) — remote chunking and remote partitioning.
- [Spring Integration — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html) — request/reply adapters, ACKs, transactions, and error handling.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html) — unique constraints and atomic claims for idempotency.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) — row locks and write ordering in fencing.
- [PostgreSQL — Failover](https://www.postgresql.org/docs/current/warm-standby-failover.html) — promote/fencing and split-brain risks.
- [Spring Framework — Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html) — `TransactionTemplate` and local transaction boundaries.
