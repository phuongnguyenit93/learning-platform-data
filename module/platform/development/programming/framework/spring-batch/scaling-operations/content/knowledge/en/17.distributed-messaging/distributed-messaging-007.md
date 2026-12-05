# Headers Carrying Job and Step Identity in Spring Batch Distributed Messaging

In a distributed Spring Batch system, a manager may send thousands of requests to multiple workers via Kafka, RabbitMQ, or another middleware. When an error occurs, operators need to know: **which `JobInstance`, which `JobExecution` run, which `StepExecution`, which partition or chunk does this message belong to, how many times has it been resent, and which results committed?**

Those details are commonly placed in **message headers**, or partly inside **protocol payloads** such as `ChunkRequest` and `StepExecutionRequest`. Yet sticking an arbitrary ID onto a message is not enough: Spring Batch has multiple identity levels with different lifecycles. `JobExecutionId` changes on restart; `StepExecutionId` can also change; conversely, **the business work key used to prevent duplicate processing must remain stable per contract**.

This lesson belongs to the **Distributed Messaging** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, covering scaling Spring Batch through multi-threaded steps, parallel steps, partitioning, and distributed models, while ensuring thread safety, retry/restart, bottleneck observability, and safe operations.

**After this lesson, you will be able to:**

- Distinguish `JobInstance`, `JobExecution`, `StepExecution`, Step names, and partition identities.
- Identify which fields belong in **application headers**, which belong to payloads/framework, and which are purely broker metadata.
- Design a header contract compatible with remote chunking and remote partitioning.
- Preserve identity across request/reply, retry, redelivery, consumer threads, and restarts.
- Separate **execution correlation** from **business idempotency** without duplicating data or counts.
- Verify headers, multi-tenant security, observability, and post-incident reconciliation.

## 1. Four Identity Layers That Must Not Be Equated

Spring Batch manages the following identity levels:

| Concept | Represents | Stable Across Restarts of Same `JobInstance`? | Purpose |
| --- | --- | --- | --- |
| **`JobInstanceId`** | A logical `JobInstance`, identified by job name and identifying `JobParameters` per repository rules | **Yes**, when genuinely restarting the same instance | Groups all runs of one logical job |
| **`JobExecutionId`** | A single attempt to execute a `JobInstance` | **No**: restarts create a new `JobExecution` | Tracing runs, logs, `JobRepository`, orchestration |
| **`StepExecutionId`** | A single execution of a Step inside a `JobExecution` | **Not by default**: reruns typically create a new `StepExecution` | Tracking Step status, checkpoints, counts, exceptions |
| **`StepName` / partition name** | Step name and logical slice, e.g. `workerStep:range-003` | **Must remain stable** if restart contracts rely on mapping | Routing, partition reconciliation, monitoring |

There are also **`JobParameters`** and `ExecutionContext`:

- `JobParameters` holds job inputs, where **identifying parameters** participate in identifying the `JobInstance`. Never assume every parameter plays the same identifying role.
- `ExecutionContext` stores working state or metadata persisted at `JobExecution`/`StepExecution` level, such as ID ranges, buckets, or reader checkpoints.
- A partition name `range-003` is not itself a `StepExecutionId`. It is a **logical slice** identifier appended by the framework to the worker `StepExecution` name according to the partitioning strategy.
- A thread name, consumer ID, or Kubernetes pod name is **not** Step identity either. Workers can change threads/hosts on retry.

### Example: One `JobInstance`, Two Runs

```text
JobName: importOrders
JobParameters (identifying): batchId=B2026-11

JobInstanceId = 41
  JobExecutionId = 1501  (first run; FAILED)
    managerStep, StepExecutionId = 7001
    workerStep:range-000, StepExecutionId = 7002, COMPLETED
    workerStep:range-001, StepExecutionId = 7003, FAILED

  JobExecutionId = 1510  (restart of same JobInstance)
    managerStep, StepExecutionId = 7050
    workerStep:range-001, StepExecutionId = 7051, COMPLETED
```

This is an illustrative example, not exact ID sequences assigned by the framework. The key point: **`JobInstanceId` stays constant, while `JobExecutionId`/`StepExecutionId` change on the new run**. The `range-001` slice must retain its corresponding data mapping despite new execution IDs.

Therefore, never use `JobExecutionId` or `StepExecutionId` alone as the **sole idempotency key** for a business operation that must deduplicate across restarts. Those IDs remain highly valuable for **tracing and diagnostics**.

## 2. What Purpose Do Headers Serve in Distributed Messaging?

A message typically has a **payload** and **headers**:

- **Payload**: actual work content, such as a `ChunkRequest` containing items or a `StepExecutionRequest` identifying the worker Step.
- **Headers**: metadata for correlation, routing, schema versioning, tracing, deadlines, security context, and retry handling.
- **Broker metadata**: offsets, delivery tags, partition numbers, transport-assigned message IDs; not necessarily preserved across all types of republishing.

```mermaid
flowchart LR
    M["Manager / Request producer"] --> E["Envelope"]
    subgraph E["Message"]
      H["Headers:\njobExecutionId\nstepExecutionId\ncorrelationId\noperationId"]
      P["Payload:\nChunkRequest or\nStepExecutionRequest"]
    end
    E --> B[("Broker")]
    B --> W["Worker consumer"]
    W --> DB[("Database / JobRepository")]
    W --> R["Reply with correlation"]
    R --> M
```

The diagram conveys the concept—it does not mandate duplicating every detail **in both headers and payload**. If a framework payload already carries an ID, copying it into a header is an **additional application/transport design choice**, and you must prevent conflicts between the two copies.

### Never Assume Spring Auto-Generates Every Header

Names like `x-batch-job-execution-id` or `x-batch-step-execution-id` below are **application-defined contract suggestions**, **not mandatory standard Spring Batch header names**.

Spring Messaging provides foundational headers such as `id` and `timestamp`; Spring Integration and broker adapters may attach correlation/reply/transport headers depending on message type. **Exact names and whether headers survive transit across the broker** depend on message converters, header mappers, and adapters. Never inspect a custom application header and assume the framework always supplies it.

## 3. Proposed Header Contract

A minimal contract should be enough to link logs and results to Spring Batch metadata without bloating messages or leaking sensitive details.

| Application Header (Example) | Standardized Wire Type | Required? | Meaning |
| --- | --- | --- | --- |
| `x-batch-schema-version` | Integer or version string | Yes | Schema version of envelope/headers |
| `x-batch-job-instance-id` | Long/numeric string | When manager metadata exists | Groups runs of the same `JobInstance` |
| `x-batch-job-execution-id` | Long/numeric string | When Step/JobExecution exists | Identifies the run |
| `x-batch-step-execution-id` | Long/numeric string | When corresponding StepExecution exists | Identifies the Step execution; **origin must be documented explicitly** |
| `x-batch-step-name` | String | Recommended | Request-emitting Step or worker Step name per contract |
| `x-batch-partition-key` | String | With partitioning | Logical partition name, e.g., `range-003` |
| `x-batch-operation-id` | String | When deduplication needed | **Business-stable** operation key |
| `x-batch-snapshot-id` | String | If input is versioned | Pinned data snapshot/batch |
| `x-batch-correlation-id` | String | With request/reply | Links request and reply |
| `x-batch-attempt` | Integer | Policy-dependent | **Application-level** send attempt, not necessarily equal to broker redelivery |
| `x-batch-sent-at` | ISO-8601 string | Optional | Publish timestamp for latency/TTL tracking |
| `traceparent` | W3C Trace Context string | If tracing enabled | Distributed trace/span, **distinct from transaction identity** |

**Maintain a consistent namespace** like `x-batch-*` for application fields and explicitly publish serialization rules, length limits, schema versions, and missing-header handling. Never use headers to hold login tokens, passwords, national ID numbers, or large business payloads.

### Origin of `stepExecutionId` Is Especially Critical

In **remote chunking**, the manager owns the `StepExecution` of the remote-chunk manager Step; workers process `ChunkRequest`s via a handler and do not have their own `StepExecution` by default. Hence, `x-batch-step-execution-id` sent by the manager in this model is usually the **manager `StepExecution` ID**, not a hypothetical worker `StepExecution`.

In **remote partitioning**, a `StepExecutionRequest` identifies the worker Step to run; the worker `StepExecution` ID is essential for the worker to load metadata/checkpoints and execute the right slice. If used, `x-batch-step-execution-id` may reflect the assigned **worker `StepExecution`**, yet it must be validated against the payload and `JobRepository`.

Using the same header name with two different meanings across both models causes routing and diagnostic mistakes. You can add `x-batch-execution-role=manager|partition-worker` or define strict schema rules if both flows share middleware.

## 4. Separating Identity, Correlation, Routing, and Idempotency

Never overload a single string with all responsibilities.

| Group | Examples | Question Answered | Necessarily Stable After Restart? |
| --- | --- | --- | --- |
| **Execution identity** | `JobExecutionId`, `StepExecutionId` | Which run failed? | No |
| **Logical work identity** | `batchId`, partition key, snapshot ID | Which slice of data must be processed? | **Yes**, to reproduce the same work |
| **Message correlation** | Correlation ID, request sequence | Which reply matches which request? | Only per protocol contract; may change on republish |
| **Delivery attempt** | Broker redelivered flag, attempt count | Is this a redelivery? | Not a business identity |
| **Business idempotency** | `batchId` + `orderId` + operation version | Has this exact business effect already committed? | **Must stay stable** across retries/restarts needing dedup |
| **Observability trace** | Trace ID, span ID | Which services did this flow traverse? | Per trace; not checkpoint data |

Example: a worker writes `order-101`, commits the DB, and the reply is lost. After restart, the manager may mint a new `JobExecutionId` and request correlation; if the writer deduplicates by `JobExecutionId`, `order-101` could be erroneously rewritten. Conversely, key `(batchId, orderId, ruleVersion)` still identifies the exact same business effect.

**Correlation ID is not an "exactly-once key."** It pairs requests with replies; one business operation can span multiple requests across different attempts.

## 5. Remote Chunking: Identifying Requests and Manager Steps

Remote chunking typically uses `RemoteChunkingManagerStepBuilder` on the manager and `RemoteChunkingWorkerBuilder` on the worker. The manager reads items and sends `ChunkRequest`, while the worker processes/writes and returns `ChunkResponse`.

```mermaid
sequenceDiagram
    participant M as Manager StepExecution
    participant Q as Request queue
    participant W as Remote chunk worker
    participant DB as Output DB
    participant R as Reply queue
    M->>Q: ChunkRequest + execution/correlation headers
    Q->>W: Deliver request
    W->>W: Validate headers/payload
    W->>DB: Process/write + commit per worker transaction
    W->>R: ChunkResponse + matching correlation
    R->>M: Receive reply
    M->>M: Merge result into StepExecution
```

The `ChunkRequest` and `ChunkResponse` APIs in Spring Batch Integration 5.x carry protocol fields such as `jobId`, `sequence`, and `StepContribution`. Keep this straight:

- `ChunkRequest.getJobId()` is a remote chunking protocol field. **Do not assume it equals an application-defined `x-batch-job-instance-id` or `x-batch-job-execution-id` header** without verifying your version's mapping and request builder.
- `sequence` pairs/tracks requests and responses within that orchestration pass; it **is not automatically a stable business key** across restarts.
- `ChunkResponse` must preserve correspondence with the request the manager awaits; a reply mixing Job/Step identities must never falsely increment `StepContribution`.
- Brokers may carry `correlationId`, `replyChannel`, `errorChannel`, or adapter-specific IDs. Verify mapping across every channel rather than assuming Java object headers cross the wire intact.

### One Thing Never to Do

Never replace the `ChunkRequest` payload with an arbitrary DTO just to stuff identity fields in if you still rely on `RemoteChunkingWorkerBuilder`/framework handlers. To add headers, **enrich the message while keeping the original payload and contract**; if you alter payloads, write explicit converters/adapters and test builder compatibility.

### Request Identity Example

```text
payload:
  ChunkRequest: jobId=<per protocol>, sequence=42, items=100

application headers:
  x-batch-schema-version: 1
  x-batch-job-instance-id: 41
  x-batch-job-execution-id: 1501
  x-batch-step-execution-id: 7001
  x-batch-step-name: remoteChunkManagerStep
  x-batch-operation-id: B2026-11:orders:101-200:v1
  x-batch-correlation-id: 1501-7001-42
  x-batch-snapshot-id: B2026-11

worker:
  validate -> process/write -> reply with preserved correlation
```

`operationId` in that example is only valid if items 101–200 truly form a **stable slice of work** across retries/restarts. If chunks are sliced by a read order that can shift, deduplicating by an assumed range is unsafe. In that case, prefer **per-item/business-key** idempotency.

## 6. Remote Partitioning: Worker `StepExecution` Identity Lives in the Payload

In remote partitioning, the manager creates multiple `StepExecution` records for partitions. Workers receive requests to run the corresponding Step (e.g., `StepExecutionRequest`), load/restore metadata, and execute the Step with their reader/processor/writer.

```mermaid
flowchart TD
    M["Manager PartitionStep"] --> P["Splitter/Partitioner\ndedicated ExecutionContext"]
    P --> A["StepExecutionRequest P0\nworkerStep:range-000"]
    P --> B["StepExecutionRequest P1\nworkerStep:range-001"]
    A --> Q[("Request broker")]
    B --> Q
    Q --> WA["Worker JVM: load StepExecution\nexecute P0"]
    Q --> WB["Worker JVM: load StepExecution\nexecute P1"]
    WA --> JR["JobRepository / checkpoint"]
    WB --> JR
    WA --> RES["Reply StepExecution / status"]
    WB --> RES
    RES --> M
```

In standard usage, `StepExecutionRequest` carries Step, `JobExecution`, and `StepExecution` identifiers so the worker locates the right metadata. For every message:

- The **request payload** holds the execution identity the worker must process; that is the source of truth in the protocol.
- **Application headers** may mirror IDs for easier routing/logging, yet must **match the payload**.
- **Partition name/`ExecutionContext`** defines the logical input slice; keep it stable across restarts of the same `JobInstance`.
- Workers must never trust an external `x-batch-step-execution-id` header to run a `StepExecution` different from the ID validated in the request.

### Example: Two Runs

```text
First run:
  JobInstanceId=41, JobExecutionId=1501
  workerStep:range-001 -> StepExecutionId=7003 (FAILED)

Restart:
  JobInstanceId=41, JobExecutionId=1510
  workerStep:range-001 -> StepExecutionId=7051 (retry/restart)

Logical work:
  snapshot=B2026-11, partition=range-001
  Keep original input mapping despite new execution IDs
```

Hence, **`StepExecutionId` is execution identity**, while `snapshot + partition key` is part of **work identity**. A new worker on another host can resume that partition; never bind partition identity to an old worker's thread or IP address.

## 7. Designing an Identity Model and Header Enrichment in Java

The example below uses Spring Messaging on the producer side. The goal is to **preserve existing framework payloads and headers**, then attach an application header group with an explicit schema.

### 7.1. Immutable Model

```java
public record BatchExecutionIdentity(
        long jobInstanceId,
        long jobExecutionId,
        long stepExecutionId,
        String stepName,
        String snapshotId) {

    public BatchExecutionIdentity {
        if (jobInstanceId <= 0 || jobExecutionId <= 0
                || stepExecutionId <= 0) {
            throw new IllegalArgumentException("Execution IDs must be positive");
        }
        if (stepName == null || stepName.isBlank()
                || snapshotId == null || snapshotId.isBlank()) {
            throw new IllegalArgumentException("Missing step/snapshot identity");
        }
    }
}
```

`BatchExecutionIdentity` is an internal DTO for the **currently running execution**, not an idempotency key. It can be constructed once the manager `StepExecution` is persisted and IDs are assigned. `snapshotId` is a business value pinned by the application, not a built-in field on `StepExecution`.

### 7.2. Extracting IDs from a Real `StepExecution`

```java
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobInstance;
import org.springframework.batch.core.StepExecution;

public final class BatchExecutionIdentityFactory {
    private BatchExecutionIdentityFactory() {}

    public static BatchExecutionIdentity fromStep(
            StepExecution stepExecution,
            String snapshotId) {

        JobExecution jobExecution = stepExecution.getJobExecution();
        JobInstance jobInstance = jobExecution.getJobInstance();

        Long jobId = jobExecution.getId();
        Long stepId = stepExecution.getId();

        if (jobInstance == null || jobId == null || stepId == null) {
            throw new IllegalStateException(
                    "StepExecution/JobExecution has no persisted IDs yet");
        }

        return new BatchExecutionIdentity(
                jobInstance.getInstanceId(),
                jobId,
                stepId,
                stepExecution.getStepName(),
                snapshotId);
    }
}
```

This code reads from the **active `StepExecution` on the appropriate manager/worker side**, rather than pulling IDs from static globals or querying "latest Job" from the repository. In manager-side remote chunking, it reflects the **manager `StepExecution`**; inside a worker Step in remote partitioning, it reflects the **worker `StepExecution`** if called on the worker.

Only construct this identity once real IDs exist. Never fabricate a fake `StepExecutionId` from a thread number or random counter and use it to update `JobRepository`.

### 7.3. Enriching a Spring Message Without Replacing Payload

```java
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;

public final class BatchHeaderEnricher {
    private BatchHeaderEnricher() {}

    public static <T> Message<T> enrich(
            Message<T> original,
            BatchExecutionIdentity execution,
            String operationId,
            String correlationId) {

        if (operationId == null || operationId.isBlank()
                || correlationId == null || correlationId.isBlank()) {
            throw new IllegalArgumentException("Missing message identity");
        }

        return MessageBuilder.fromMessage(original)
                .setHeader("x-batch-schema-version", 1)
                .setHeader("x-batch-job-instance-id",
                        execution.jobInstanceId())
                .setHeader("x-batch-job-execution-id",
                        execution.jobExecutionId())
                .setHeader("x-batch-step-execution-id",
                        execution.stepExecutionId())
                .setHeader("x-batch-step-name",
                        execution.stepName())
                .setHeader("x-batch-snapshot-id",
                        execution.snapshotId())
                .setHeader("x-batch-operation-id", operationId)
                .setHeader("x-batch-correlation-id", correlationId)
                .build();
    }
}
```

`MessageBuilder.fromMessage(original)` preserves the payload and copies headers not overridden in the builder. However, **whether sending through the broker preserves all of these headers** depends on Spring Integration adapters, converters, and header mappers. This is a business helper, **not a complete remote chunking flow**.

**Where to place the helper:** at a handoff point **after the framework creates the request message but before the outbound broker adapter**, or inside an adapter with access to the active `StepExecution` identity. Never swap the `ChunkRequest` payload for a custom envelope if still relying on standard handlers.

### 7.4. Never Mechanically Derive Operation IDs from `JobExecutionId`

A stable operation ID can be assigned from a work table:

```text
operationId = "B2026-11:normalize-order:101:rule-v3"
snapshotId  = "B2026-11"
businessKey = ("B2026-11", orderId=101, ruleVersion=3)
```

When the manager restarts under a new `JobExecutionId`, **order 101's `operationId` stays the same**, identifying the exact same business effect. Because one `ChunkRequest` can carry many items, **per-item idempotency** is generally safer than an ID tied to "chunk #N" if chunk grouping can shift.

## 8. Validating Headers Before Processing Work

On the worker, headers must be treated as **boundary input**: they can be missing, wrong type, oversized, or contradictory to the payload. Never use unvalidated headers to automatically load arbitrary `StepExecution`s from the repository or access another tenant's data.

A preliminary validator for a custom contract:

```java
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageHeaders;

public final class BatchHeaderValidator {
    private BatchHeaderValidator() {}

    public static void validate(Message<?> message) {
        MessageHeaders h = message.getHeaders();

        Integer schema = h.get(
                "x-batch-schema-version", Integer.class);
        Long jobId = h.get(
                "x-batch-job-execution-id", Long.class);
        Long stepId = h.get(
                "x-batch-step-execution-id", Long.class);
        String operationId = h.get(
                "x-batch-operation-id", String.class);

        if (!Integer.valueOf(1).equals(schema)
                || jobId == null || jobId <= 0
                || stepId == null || stepId <= 0
                || operationId == null || operationId.isBlank()
                || operationId.length() > 160) {
            throw new IllegalArgumentException(
                    "Invalid batch message headers");
        }
    }
}
```

This only works if the converter **preserves `Integer`/`Long` types** inside `MessageHeaders`. If the broker turns everything into strings or byte arrays, add a **schema parsing and validation step** before calling the helper rather than casting blindly. Some transports disallow complex header objects, so stick to primitives/strings and explicit contracts.

**Deeper validation during processing:**

1. Confirm the message arrived from an authorized producer/queue/topic.
2. Check schema version, required/optional headers, and size limits.
3. Cross-check `JobExecutionId`/`StepExecutionId` **against payload and `JobRepository` when required by the architecture and accessible to workers**.
4. Verify `snapshotId` and logical work key align with item/partition data.
5. Never let a `tenantId` header alone grant access; authenticate/authorize tenants on the backend.
6. Keep logs rich with correlation yet strip credentials or sensitive payloads.

Note: **remote chunking workers may have no access to the manager's `JobRepository`**. In that case, validate the contract and sender identity, relying on business identity in the payload/DB; never introduce a repository dependency just to log `StepExecutionId`.

## 9. How Must Request/Reply Preserve Correlation?

A reply must attach to the exact right request, especially when multiple `JobExecution`s, `StepExecution`s, or partitions run concurrently. Three dangerous failure modes exist:

- **Reply hits wrong Job:** a response for `JobExecution` 1501 is misapplied to `JobExecution` 1510.
- **Reply hits wrong Step:** one manager serves multiple Steps, and a reply from Step A adds to Step B.
- **Duplicate reply:** the same response is broker-redelivered or worker-re-emitted, counting its contribution twice.

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant DB as Target DB
    M->>Q: Request A (corr=abc, exec=1501/7001)
    Q->>W: Request A
    W->>DB: Commit output
    W->>Q: Response A (corr=abc)
    Q->>M: Response A
    Note over M: Verify matching request/Step
    Q->>M: Response A redelivered
    Note over M: Never add StepContribution twice
```

**Two layers of defense are needed:**

1. **Response correlation/dedup** in the manager/integration flow to avoid counting the same request's result twice.
2. **Business idempotency** in the worker/database to avoid repeating data effects when requests execute again.

Never treat a `correlationId` as an exactly-once guarantee. Never assume that because the broker sent a reply once, the manager will always receive it once.

### When Headers and Payload Disagree

For example, header `x-batch-job-execution-id=1510` arrives alongside a `ChunkRequest` payload belonging to `JobExecution` 1501. **Never silently pick whichever value looks convenient.** Reject the message or route it to error/DLQ per policy, log safely, and investigate at the producer/adapter.

Another hazard is a worker committing the DB only to discover later that the reply header lacks correlation. When the manager times out, retries can rerun the work. Hence, header/identity validation should run **before** writing any side effects.

## 10. Headers and Retry/Restart: Which Values May Change?

| Attribute | When Broker Redelivers **Same Message** | When Manager Republishes After Restart | Guidance |
| --- | --- | --- | --- |
| `JobInstanceId` | Usually unchanged | Unchanged if same `JobInstance` | Used to group run history |
| `JobExecutionId` | Usually unchanged for identical payload | **Changes** to new execution | Not a business dedup key |
| `StepExecutionId` | Usually unchanged for identical payload | **May change** | Distinguish manager vs. worker ID origin |
| Partition key | Unchanged | **Keep mapping intact** on restart | Never arbitrarily re-slice data |
| Chunk/request sequence | May stay unchanged on raw redelivery | **May differ** | Use only per correlation contract |
| Message ID / delivery tag | May change per broker/republish | Usually changes | Never use as business key |
| Attempt count | May increment per retry tier | Usually resets/follows new policy | Metric, not identity |
| Trace ID | May persist or start new trace | May differ | Not a business key |
| **Operation ID / business key** | **Keep stable** | **Keep stable** for same effect | Basis for idempotency |

Often overlooked: **an old request can redeliver after the manager has restarted**. The old request's `JobExecutionId` header still points to the old run. Workers need a policy for stale work:

- May it still write the same business output?
- Could it create duplicates while a new request with the same business key is running?
- Could a late reply from the old `JobExecution` enter the new manager's flow?
- Must the worker verify TTL/lease, batch status, or snapshot version?

Never use a simplistic rule like "old `JobExecutionId`, so drop it" if the old request **never committed** and no reliable rerun mechanism exists. Design around logical operations + idempotency + source-of-truth status.

## 11. Proper Deduplication: Execution IDs Do Not Replace Business Keys

Suppose workers write to table `normalized_orders`:

```sql
CREATE TABLE normalized_orders (
    batch_id varchar(80) NOT NULL,
    order_id bigint NOT NULL,
    normalized_amount numeric(18, 2) NOT NULL,
    rule_version integer NOT NULL,
    PRIMARY KEY (batch_id, order_id, rule_version)
);
```

Key `(batch_id, order_id, rule_version)` illustrates **per-item idempotency** when business rules define one output per tuple.

```sql
-- PostgreSQL example: reprocessing same data creates no duplicate key.
INSERT INTO normalized_orders
    (batch_id, order_id, normalized_amount, rule_version)
VALUES (:batchId, :orderId, :amount, :ruleVersion)
ON CONFLICT (batch_id, order_id, rule_version)
DO UPDATE SET normalized_amount = EXCLUDED.normalized_amount;
```

**Do not equate upsert with business correctness in all cases:**

- If two messages share a key yet carry different `amount`s because input mutated, last-writer-wins corrupts state.
- For append-only ledgers or `balance = balance + delta`, use an explicit operation ID and unique constraint rather than upserting a "current value."
- If a worker calls a payment API, a unique constraint on a result table does not guarantee the API runs only once.
- If processing versions differ, enforce ordering and versioned/snapshot publishing.

### Request-Level Deduplication When Needed

A durable table can store:

```sql
CREATE TABLE processed_batch_operations (
    operation_id varchar(160) PRIMARY KEY,
    payload_hash varchar(64) NOT NULL,
    committed_at timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Workers consider an operation `DONE` only when both marker and business output **committed in the same transaction**. When two workers process a duplicate concurrently, rely on unique constraints, locking, or controlled UPSERT. Patterns like "`SELECT exists` then `INSERT`" without atomic locks are unsafe.

**Dedup markers do not need to equal `JobExecutionId` or `StepExecutionId`.** They identify **the same business work**, even across different executions. If building an operation ID from a chunk, ensure identical item sets always yield the same ID; otherwise, per-item deduplication is usually simpler.

## 12. Headers Do Not Span Transactions Across a Broker

Even when messages carry complete job/step identities, the manager's JDBC transaction **never spans into the worker JVM**.

```mermaid
flowchart TD
    M["Manager: JobExecutionId, StepExecutionId"] --> Q["Send message + headers"]
    Q --> W["Worker receives message"]
    W --> T["Worker TransactionManager\nBegin/commit/rollback local DB"]
    T --> DB["Output DB"]
    W --> A["Independent broker ack/reply"]
    A --> R["Manager aggregates status"]
```

Identity headers only support **routing, correlation, logging, and policies**. Workers must still open their own transactions for atomic writes. DB commits, broker ACKs, replies, and `JobRepository` do not form one global transaction automatically.

### Classic Failure Window

1. Worker receives request with `JobExecutionId=1501`, `operationId=B2026-11:order-101:v3`.
2. Worker writes output and commits DB.
3. Worker crashes before sending reply or ACKing request.
4. Broker redelivers request; manager may already have restarted as `JobExecutionId` 1510.
5. New worker sees **the same `operationId`**, avoiding duplicate DB effects.
6. Manager must correlate replies into **the right active execution/request**, without misattributing an old response to `JobExecution` 1510.

If a system republishes the same work under a new execution, the protocol needs clear rules for stale/late replies and marking completed outputs. You cannot solve this merely by "copying every header from request to reply."

### Ack Before vs. After DB Commit

ACKing a request before DB commit risks losing work if the worker crashes. ACKing after commit allows redelivery and requires deduplication. A transactional outbox ensures business events persist alongside the DB, yet does not provide exactly-once delivery on its own. Identity headers help locate entities during incidents; **idempotency protects the actual outcome**.

## 13. Header Mapping Through Spring Integration and Brokers

Inside a JVM, `Message<?>` has `MessageHeaders` holding typed Java values. Crossing Kafka/RabbitMQ or other transports, adapters may:

- Convert `Long` headers into byte arrays/strings.
- Map only an allowlisted subset of headers.
- Attach transport-specific IDs, offsets, routing keys, partitions, or delivery tags.
- Drop unsupported or non-serializable headers.
- Generate fresh `MessageHeaders.ID`/timestamps when reconstructing messages.
- Attach separate correlation/reply headers.

**Hence you must test the real path**, not just assert a `Message` built in a unit test. A contract might standardize all numeric identities as **UTF-8 decimal strings** on the wire, parsed back to `long` at the receiver; or use native long headers if every adapter version supports them. What matters is **agreeing on and validating types**.

### Mapping Verification Steps

1. Producer builds a request with all required headers and protocol-compliant payload.
2. Send through the exact outbound adapter, broker, and inbound adapter used in production.
3. Worker logs (without secrets) parsed keys, types, and values.
4. Reply returns; manager verifies correlation and execution identity.
5. Test missing headers, altered casing, null/oversized values, out-of-range numbers, and unsupported versions.
6. Test broker redelivery and republish: which headers persist, and which get regenerated?
7. Test mixed producer/consumer versions during rolling deployments.

Never rely on the `replyChannel` header as a Java object across separate processes if adapters cannot serialize it; normally you need transport-level reply destinations/routing plus a protocol-stable correlation ID.

## 14. Security: Identity Headers Are Not Authentication

A message from an untrusted source can forge:

```text
x-batch-job-execution-id: 9999
x-batch-step-execution-id: 8888
x-batch-partition-key: tenant-admin
```

If a worker trusts these headers to load a `StepExecution` or access another tenant, data can be read/written out of scope.

Defense layers:

- Broker enforces authentication and authorization for producers/consumers; queues/topics have strict ACLs.
- Worker checks payload and headers agree, rejecting out-of-context identities.
- If workers access `JobRepository`, load only valid `StepExecution`s for authenticated, authorized messages.
- Tenant identity must be verified against tenant/data ownership policies, never solely from a self-declared header.
- Keep credentials, access tokens, PII, and account details out of headers and logs.
- If end-to-end integrity across untrusted hops is needed, use message signing/verification per threat model rather than relying on correlation IDs.
- Headers can carry log-injection/control characters; validate format, size, and log via structured fields.

**Never treat `JobExecutionId` like a bearer token.** It is an internal identifier, not proof the sender is authorized to operate that Job.

## 15. Observability: Use IDs for Investigation Without Metric Cardinality Explosion

With thousands of `JobExecution`s and hundreds of thousands of requests, separate **log fields** from **metric labels**.

| Field | Detailed Logs / Tracing | Metric Dimension? |
| --- | --- | --- |
| `jobExecutionId` | Very helpful investigating a specific run | Avoid attaching to every timer/counter due to high cardinality |
| `stepExecutionId` | Useful tracing a worker execution | Usually avoid in continuous metrics |
| `stepName` | Useful | Usable if the name set is stable/bounded |
| `partitionKey` | Useful analyzing skew/timeouts | Watch cardinality; use per-batch reports |
| `correlationId` | Useful pairing request/reply | Do not attach as metric label |
| `operationId` | Useful checking dedup | Do not attach to every metric |
| `resultClass` | Success/retry/failed/timeout/rejected | Good low-cardinality label |
| `workerPool` | Consumer capacity | Good when pool count is bounded |

A log entry might look like:

```text
event=remote_chunk_processed
jobExecutionId=1501 stepExecutionId=7001
stepName=remoteChunkManagerStep
correlationId=1501-7001-42
operationId=B2026-11:order-101:v3
worker=worker-pool-2 status=COMMITTED
items=100 dbCommitMs=180 requestAgeMs=650
```

For tracing, use W3C `traceparent` to link spans manager → broker → worker, setting job/step identities as span attributes. **Trace context is not transaction context**: it never propagates a JDBC transaction from manager to worker and never replaces `JobRepository`.

### Recommended Metric Suite

- Requests sent/received, completed replies, timeouts, duplicate responses.
- Broker backlog, in-flight/unacked counts, redeliveries, DLQs.
- Active worker consumers, queue wait, process/write duration, DB commit latency.
- Step `readCount`, `writeCount`, `commitCount`, `rollbackCount`, `skipCount`.
- CPU, memory, GC, DB connection pool, lock waits.
- Business reconciliation: missing/extra key counts, checksums, and final totals.

**Never count received messages as committed items.** Retries/redeliveries can make callback counts exceed valid committed outcomes.

## 16. Reconciling IDs Against `JobRepository`

If `JobRepository` uses a standard relational schema, query it to inspect execution identities:

```sql
SELECT
    je.JOB_EXECUTION_ID,
    je.JOB_INSTANCE_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.EXIT_CODE,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.ROLLBACK_COUNT
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE je.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY se.STEP_EXECUTION_ID;
```

This is a **read-only** query for the typical JDBC `JobRepository` schema; table/column names and prefixes vary by config/version. In remote chunking, you normally see the **manager `StepExecution`** in the manager repository; worker handlers do not necessarily have separate `StepExecution`s. In remote partitioning, worker `StepExecution`s appear in the repository per architecture.

A case to investigate: header says `stepExecutionId=7001`, yet `JobRepository` shows no such ID under `jobExecutionId=1501`. Possible causes include stale headers, converter bugs, messages replayed from another execution, or an untrusted producer. **Never reassign IDs manually** just to let a request "keep going"; verify origin and work state first.

### Reconciling Business Output

```sql
-- Use only when every input in the snapshot must yield exactly one output.
SELECT s.order_id
FROM staging_orders s
LEFT JOIN normalized_orders o
  ON o.batch_id = s.batch_id
 AND o.order_id = s.order_id
WHERE s.batch_id = :batchId
  AND o.order_id IS NULL;

SELECT COUNT(*) AS output_count,
       SUM(normalized_amount) AS output_sum
FROM normalized_orders
WHERE batch_id = :batchId;
```

If the pipeline filters, skips, or aggregates, adjust checks to match business contracts. A `COMPLETED` Job with intact headers **does not prove** output is complete, accurate, and free of duplicate side effects.

## 17. Fault Injection: Proving Headers Survive and Mean Something

Your test suite should span contract unit tests through integration tests with **real broker adapters** and production-like `JobRepository`/output data.

| Scenario | How to Inject Fault | Expectation |
| --- | --- | --- |
| Missing schema header | Strip `x-batch-schema-version` | Fails validation; writes zero business output |
| Wrong header type | Pass ID as byte array when validator expects `Long` | Controlled parse/validation, no silent `ClassCastException` |
| Header and payload conflict | Different `JobExecutionId` in request | Rejects/DLQs; never runs wrong Step |
| Reply missing correlation | Drop header or unmapped | Manager never mis-adds `StepContribution` |
| Redelivered reply | Send identical reply twice | No double-counting on manager |
| Redelivered request | Deliver same message to another worker | Business output remains idempotent |
| Restart same `JobInstance` | `JobExecutionId` and `StepExecutionId` change | Work key/snapshot/partition mapping stays stable |
| Old request arrives post-restart | Delay a request from prior execution | Never writes stale data or attaches old reply to new execution |
| Partition name remaps | Alter hash function/bucket count on restart | Detects plan violation rather than silently processing |
| Worker loses DB connection post-commit | Drop connection at commit boundary | Never blindly assume rollback; reconcile DB |
| Broker strips custom header | Use converter/header mapper lacking allowlist | Test fails clearly; fix mapping |
| Producer spoofs execution ID | Send message from unauthorized source | Blocked by authz/validation |
| Mixed v1 producer / v2 worker | Rolling deployment | Schema version handled or cleanly rejected |
| Double load | Many concurrent requests on same Job/Step | Correlation logs stay isolated; DB/CPU/pools within bounds |

### Simple Unit Test for Header Helpers

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;

class BatchHeaderEnricherTest {

    @Test
    void enrichesWithoutReplacingPayload() {
        Message<String> original = MessageBuilder
                .withPayload("work")
                .setHeader("existing", "keep-me")
                .build();

        var identity = new BatchExecutionIdentity(
                41L, 1501L, 7001L,
                "remoteChunkManagerStep", "B2026-11");

        Message<String> enriched = BatchHeaderEnricher.enrich(
                original,
                identity,
                "B2026-11:order-101:v3",
                "correlation-42");

        assertEquals("work", enriched.getPayload());
        assertEquals("keep-me",
                enriched.getHeaders().get("existing"));
        assertEquals(1501L,
                enriched.getHeaders().get(
                        "x-batch-job-execution-id"));
        assertEquals("correlation-42",
                enriched.getHeaders().get(
                        "x-batch-correlation-id"));

        BatchHeaderValidator.validate(enriched);
    }

    @Test
    void rejectsMissingBusinessOperationId() {
        Message<String> original =
                MessageBuilder.withPayload("work").build();
        var identity = new BatchExecutionIdentity(
                41L, 1501L, 7001L, "manager", "snapshot-1");

        assertThrows(IllegalArgumentException.class,
                () -> BatchHeaderEnricher.enrich(
                        original, identity, "", "correlation-42"));
    }
}
```

This unit test verifies the in-memory helper. **It does not prove** messages retain headers across Kafka/RabbitMQ, that middleware returns replies properly, or that worker DB writes are atomic. Write integration tests for your exact adapters/versions and perform fault injection.

## 18. Runbook When a Message's Job/Step Cannot Be Found

1. **Safely capture raw metadata:** broker destination, timestamp, correlation ID, message ID, and parsed `x-batch-*` fields (without exposing sensitive payloads).
2. **Inspect schema version** and check types/formats after the header mapper; if incompatible, route to error/DLQ per policy.
3. **Compare payload against headers:** request `jobId`/`sequence` or `StepExecutionRequest` IDs; never alter identities just to pass validation.
4. **Query `JobRepository`** by `JobExecutionId`/`StepExecutionId` to locate `JobInstance`, Step name, and actual status.
5. **Check restart chain:** is there a newer `JobExecution` for the same `JobInstance`? Did an old request arrive late?
6. **Check business key/snapshot** in output DB and dedup markers; determine whether committed, uncommitted, or uncertain.
7. **Inspect broker:** unacked counts, redeliveries, reply queue, DLQ, consumer lag, and adapter errors.
8. **Classify root cause:** missing header, bad mapping, stale producer, deployment schema mismatch, invalid request, or broken correlation logic.
9. **Fix producer/mapper/policy** and replay only after verifying business idempotency and data state.
10. **Reconcile the full batch** before letting downstream publishing steps proceed.

Never use an old message's `JobExecutionId` to manually insert a fake `StepExecution` or patch `BATCH_STEP_EXECUTION` via SQL just to make statuses look clean. Direct tampering breaks Spring Batch restart logic.

## 19. Common Anti-Patterns

| Mistake | Consequence | Better Approach |
| --- | --- | --- |
| Using `JobExecutionId` as dedup key across restarts | `JobExecutionId` changes; business ops rerun | Logical work key / business idempotency |
| Treating `StepExecutionId` as partition name | Restarts lose mapping or pick wrong worker | Separate execution ID from partition name |
| Treating `ChunkRequest.sequence` as business identity | Republishing/chunk boundary shifts break dedup | Stable business ID |
| Using broker message ID to dedup output | Republishing mints a new ID | Business key / operation ID |
| Assuming `x-batch-*` headers are Spring defaults | Workers never see expected headers | Publish explicit contract and configure mappers |
| Replacing framework payloads with arbitrary envelopes | Handlers fail to recognize requests | Preserve payloads or build explicit adapters |
| Trusting headers without checking payload/origin | Wrong tenant/StepExecution processed | Validate/authenticate/authorize |
| Blindly copying all headers onto replies | Stale/non-serializable/sensitive headers leak | Explicit reply contract and mapper |
| Allowing DB writes when headers are missing | Commits output without correlation | Validate before side effects |
| Using remote partitioning `@StepScope` in remote chunk handlers | No valid Step context exists | Pass metadata via payload/headers |
| Using trace ID as transaction identity | Traces flow yet never rolls back across JVMs | Dedicated worker transactions |
| Putting item/correlation IDs on all metric labels | Metric cardinality and costs explode | Structured logs, low-cardinality metric labels |
| Assuming reply arrival proves DB correctness | Commit, dedup, or side-effect bugs go unnoticed | Verify commits and run reconciliation |
| Testing `MessageBuilder` only inside JVM | Broker adapters alter/drop headers | End-to-end integration tests |
| Replaying old requests without checking restarts | Mixes outcomes across two `JobExecution`s | Execution-aware correlation + idempotency |

## 20. Production Checklist: Job and Step Identity in Message Headers

- [ ] `JobInstanceId`, `JobExecutionId`, `StepExecutionId`, `StepName`, and partition key are clearly distinguished.
- [ ] Contract documents **ID origin**: manager `StepExecution` vs. remote worker `StepExecution`.
- [ ] Remote chunking and remote partitioning are clearly separated in payloads and reader/worker responsibilities.
- [ ] Custom header names are explicitly published and not confused with Spring Batch built-in headers.
- [ ] Framework payloads like `ChunkRequest`/`StepExecutionRequest` follow protocol contracts intact.
- [ ] Schema versioning, wire data types, mapper allowlists, and missing-header handling are defined.
- [ ] Requests/replies carry protocol-stable correlation IDs without mis-matching executions.
- [ ] `StepContribution` is never double-counted when replies redeliver.
- [ ] Logical work keys/batch snapshots/partition plans remain stable across restarts.
- [ ] Business idempotency never relies solely on `JobExecutionId`, `StepExecutionId`, sequence, or message IDs.
- [ ] Workers validate headers, payloads, and message origin before producing side effects.
- [ ] Broker authN/authZ never treats `JobExecutionId` as a secret/token.
- [ ] Tenant/routing info is authorization-checked rather than blindly trusted from headers.
- [ ] Large payloads, credentials, and sensitive data are kept out of headers/logs.
- [ ] Tracing IDs remain distinct from transaction contexts and idempotency keys.
- [ ] Header mappers tested across real brokers in both request and reply directions.
- [ ] Tested against duplicates, out-of-order replies, post-restart late replies, and stale execution messages.
- [ ] Structured job/step/correlation logging and cardinality-bounded metrics are in place.
- [ ] Queries exist to trace `JobRepository` `StepExecution`s and reconcile business DBs.
- [ ] Runbooks exist for unknown `JobExecutionId`, header mismatches, DLQs, and safe replays.

## 21. Questions and Hands-On Exercises

1. Explain the difference between `JobInstanceId` and `JobExecutionId` when restarting the same `JobInstance`.
2. Why can `StepExecutionId` change when a failed partition reruns, while `partitionKey` must stay mapped to the exact same data slice?
3. Does a remote chunking worker have its own `StepExecution` by default to compare against `x-batch-step-execution-id`? How does that differ from remote partitioning?
4. When the manager uses `ChunkRequest.getSequence()` to match replies, should that sequence serve as the business idempotency key across restarts?
5. If header `jobExecutionId` disagrees with the identity inside the payload, what should the worker do?
6. Why is Spring's `MessageHeaders.ID` not a reliable business deduplication key across republishes?
7. A request committed on the worker yet its reply was lost; after restart, a new `JobExecutionId` exists. Explain how to distinguish the stale reply while keeping the already-written operation deduped.
8. When sending `Message<ChunkRequest<T>>` over Kafka, how do you verify `Long`/`Integer` headers arrive with the right types?
9. If `x-batch-tenant-id` is supplied by a producer, what security checks must run before accessing the DB?
10. Diagram the flow request → worker DB commit → reply → manager and mark where correlation, execution identity, and business keys each play distinct roles.
11. At 100,000 correlation IDs per minute, why shouldn't you attach them as labels on a Prometheus timer?
12. Design an integration test with two `JobExecution`s of the same `JobInstance`, a late reply from the old run, and duplicate deliveries proving no corrupted writes or double-counted contributions occur.

## Conclusion

**Headers carrying job and step identity enable routing, tracing, and correlation in distributed messaging, yet never replace transactions, checkpoints, or idempotency.** `JobInstanceId` identifies logical work; `JobExecutionId` and `StepExecutionId` identify a specific execution attempt; partition keys and business operation IDs identify work slices to reprocess safely. In remote chunking, `StepExecutionId` typically belongs to the manager; in remote partitioning, the worker `StepExecution` is identified explicitly. When designing headers, document the contract clearly, preserve framework payloads, validate across real brokers, never confuse correlation with deduplication, and test redelivery/restart with final data reconciliation.
