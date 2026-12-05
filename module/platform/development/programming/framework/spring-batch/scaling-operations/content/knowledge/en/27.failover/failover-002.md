# Node Loses Middleware Connectivity

In a large-scale Spring Batch processing system, **a node losing middleware connectivity** occurs when a manager or worker application may still be running, yet cannot send, receive, or acknowledge messages through an intermediary layer such as RabbitMQ, a JMS broker, or an equivalent messaging platform. Connectivity may drop for a few seconds and self-recover, sever completely due to a network incident, or fail asymmetrically in one direction. This is a **failover** problem: the system must distinguish between unreceived work, in-progress work, and committed-but-unacknowledged work, and then safely recover without losing or duplicating data.

This lesson belongs to the **Failover** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed architectures while measuring bottlenecks, ensuring thread safety, handling retry/restart, and operating jobs within real resource limits. The current topic focuses on **middleware connectivity** in distributed architectures; in local chunking or local partitioning models without a broker, failure handling differs.

## 1. Learning Objectives and Context

After this lesson, you should be able to explain:

- What actually happens when **manager**, **worker**, or **broker** cannot communicate with one another.
- Why successfully sending or receiving a message **does not equate** to a committed business transaction—and why a successful commit does not guarantee the response reached the manager.
- How **remote chunking** and **remote partitioning** differ when a node loses connectivity.
- The roles of delivery acknowledgement (ACK), publisher confirms, redelivery, retries, timeouts, dead-letter queues (DLQ), idempotency, and `JobRepository`.
- A workflow to inspect, isolate the failure, restore connectivity, reconcile state, and only then restart the job.
- How to design fault injection tests and measure metrics to choose a failover policy matching real load.

**Running scenario:** a job processes 2 million orders, and the manager distributes work to four workers via a broker. Worker W2 writes a batch of orders to the database, but its connection to the broker drops before sending the ACK or response. The broker or manager may conclude that the work is unfinished even though the data already exists. If re-executed without proper controls, the system can double-write records, send duplicate notifications, or double-count revenue.

## 2. Placing Middleware Correctly in the Architecture

**Middleware** in this lesson refers to the inter-node messaging layer, not `JobRepository`. The broker transports requests and responses; `JobRepository` stores batch execution metadata such as `JobExecution`, `StepExecution`, and `ExecutionContext`. Many applications also use a separate business database to store processing outcomes.

~~~mermaid
flowchart LR
    M["Manager / Job coordinator"] <--> B["Messaging middleware"]
    B <--> W1["Worker A"]
    B <--> W2["Worker B"]
    B <--> W3["Worker C"]
    M <--> JR[("JobRepository")]
    W1 -. "Depends on model" .-> JR
    W2 -. "Depends on model" .-> JR
    W3 -. "Depends on model" .-> JR
    W1 --> D[("Business database")]
    W2 --> D
    W3 --> D
~~~

The dashed links to `JobRepository` are significant: **remote partitioning** typically shares `JobRepository` with workers to manage `StepExecution`; **remote chunking** follows its own request/response lifecycle and does not necessarily require workers to write `StepExecution` metadata the way remote partitioning does. A single recovery rule cannot be applied blindly across all architectures.

| Architecture | Unit Sent Over Middleware | When Worker Loses Connectivity | Primary Recovery Basis |
| --- | --- | --- | --- |
| **Remote chunking** | Item chunks from manager to worker; worker processes/writes and replies | Sent chunks may be pending, already written with lost responses, or redelivered | Manager state, correlation/request IDs, message durability, and target data reconciliation |
| **Remote partitioning** | Execution requests for a **StepExecution** per partition | Worker may be reading/writing many chunks inside the partition even if the manager has not received the final notice | `StepExecution` and `ExecutionContext` in `JobRepository`, plus evidence of whether the worker is still running or stopped |
| **Local partitioning** | No middleware required; workers run in the same JVM | No manager–broker network failure in a local design; process/JVM failures have a different scope | `JobRepository` and JVM/`StepExecution` lifecycle |

A node can suffer a broker failure while **still maintaining database connectivity**. Thus, "worker disconnected" alone is not enough to conclude that the business transaction rolled back.

## 3. Classifying Disconnection Scenarios

Losing middleware connectivity is not a single uniform state:

| Failure Point | Common Symptoms | What Cannot Be Inferred Yet |
| --- | --- | --- |
| Manager cannot publish requests | Timeouts, socket resets, missing publisher confirms | Whether the request never reached the broker or was lost |
| Worker cannot consume | Consumer count drops; backlog rises; reconnect logs | Whether the worker stopped working on previously received data |
| Worker loses ACK or response | Messages get redelivered; manager stays waiting for results | That the DB write failed |
| Broker unavailable | Multiple nodes fail to connect simultaneously, queues inaccessible | That all durable messages were lost |
| Network partition or DNS/TLS failure | One group of nodes fails while another connects normally | That it is safe to immediately spin up a new manager |
| Consumer processes very slowly | Ack timeouts, missed heartbeats, rising queue lag | That a true network outage occurred; it may simply be CPU/GC/DB contention |

Distinguish **connectivity failures** from **slow consumption**. For instance, a worker experiencing a long stop-the-world GC pause or waiting on a DB lock may stop sending heartbeats; the broker closes the connection and redelivers the request while the earlier DB operation has not actually finished.

Furthermore, a messaging client's *automatic connection recovery* only rebuilds sockets, channels, or consumers within the library's capabilities. It **does not automatically recover the full business transaction** or decide which chunks or partitions should be rerun.

## 4. Dangerous Sequence: Commit Succeeds, Confirmation Is Lost

~~~mermaid
sequenceDiagram
    autonumber
    participant M as Manager
    participant B as Broker
    participant W as Worker W2
    participant D as Database
    M->>B: Send work R-42
    B->>W: Deliver work R-42
    W->>D: BEGIN; process and write
    D-->>W: COMMIT succeeded
    Note over W,B: Connection lost before ACK/response
    W--xB: ACK/response never arrives
    B->>W: Redeliver R-42 after connection recovers
    W->>D: Write again with same operation ID
    D-->>W: Dedup/UPSERT, no duplicate effect
    W->>B: ACK once safely handled
    B-->>M: Return corresponding status
~~~

The diagram depicts a **plausible** scenario; it does not assume all systems redeliver or apply the exact same ACK ordering. ACK semantics depend on the protocol, broker configuration, and integration setup. Some framework layers manage acknowledgements on the application's behalf; never issue manual ACKs when the container owns the transaction/ACK lifecycle.

The core issue is the **window of uncertainty** between two actions:

1. **Database commit**: the business result is durably persisted.
2. **Middleware acknowledgement**: the broker or manager learns the work is done.

Because these two actions do not participate in the same distributed transaction, one can succeed without the other. When acknowledgement is lost, a request may be redelivered under *at-least-once* semantics. The system must expect re-execution and make **business side effects safe when repeated**, rather than assuming every request arrives strictly once.

### Three Distinct Failure Windows

- **Before the worker receives the request:** if the message was durably stored by the broker and not yet ACKed, it can be delivered to another consumer after the broker/client recovers. If the publisher never received a confirm, the manager cannot know whether the broker received it; resending must preserve the same business identifier.
- **After the worker receives it, before commit:** the data transaction can roll back and the request can be reprocessed. For side effects outside the transaction (external APIs, sending emails), a DB rollback does not guarantee the side effect was undone.
- **After commit, before ACK/response:** the outcome already exists, yet the request may be redelivered. This is where unique constraints, idempotency keys, and reconciliation become essential.

## 5. Delivery Guarantees Do Not Equal Business Guarantees

| Term | Layer Where Guarantee Applies | Limitation for Spring Batch |
| --- | --- | --- |
| **At-most-once** | Messages are never redelivered once considered received | Work can be dropped if a consumer dies before processing |
| **At-least-once** | System attempts redelivery of unacknowledged messages | The same unit of work can be processed multiple times |
| **Exactly-once** | A product/protocol may provide specific guarantees within a bounded scope | Does not automatically span broker, `JobRepository`, business DB, and external APIs |
| **Idempotent effect** | Re-executing the same operation ID does not duplicate business outcomes | Requires proper keys, transactions, versioning, and side-effect policies |

For example, Kafka offers transactional/processing guarantees within defined boundaries; JMS and RabbitMQ have their own ACK, transaction, and redelivery semantics. Do not extrapolate a single layer's "exactly-once" feature into an **end-to-end** guarantee across PostgreSQL writes and payment API calls.

To avoid losing requests when the broker or network fails, systems generally combine **durable queues/topics**, persistent messages, publisher confirms, properly timed ACKs, and redelivery policies. Enabling only one of these options is insufficient. Exact configuration depends on the middleware and Spring Integration adapters in use.

## 6. Failover Differences Between Remote Chunking and Remote Partitioning

### 6.1. Remote Chunking: Manager Coordinates Chunks

In remote chunking, the manager typically owns the `ItemReader` and splits input into chunks. Workers receive requests, execute chunk processing/writing, and return responses. Consider these cases:

1. **No response received:** the manager cannot confirm the chunk finished, yet the worker may already have committed the data. Do not immediately transition the entire job to `FAILED` and launch a brand-new job with different parameters.
2. **Manager disconnects while publishing:** a publish can succeed even if the confirmation is lost. Republishing must preserve a **stable request/correlation ID** paired with duplicate-prevention controls.
3. **Reply delayed or lost:** track pending requests and reconcile data/responses by ID; a timeout only signals **missing timely confirmation**, not business failure.
4. **Manager restart:** verify how the integration persists read state, in-flight requests, and replies. Do not assume restarting the reader guarantees every previously sent chunk runs exactly once.

In production systems, how replies are sent/received and how durable requests are handled depend on Spring Batch Integration and the application's Spring Integration topology. Inspect **both the request and response paths**, not only the worker queue.

### 6.2. Remote Partitioning: Worker Executes a StepExecution

In remote partitioning, the manager dispatches requests tied to a partition's `StepExecution`. Workers access metadata and run the step, potentially spanning thousands of chunks. Execution usually relies on a shared `JobRepository` accessed consistently by both manager and workers.

If a response is lost but `JobRepository` shows the partition is **COMPLETED**, treat that as strong evidence during reconciliation. Conversely, if metadata remains **STARTED** while no node is running, it may be an abandoned execution; never blindly mark it `COMPLETED` or immediately start another execution before ruling out a still-active old worker.

When recovering:

- Look up **JobInstance/JobExecution ID, partition name, and StepExecution ID** to avoid confusing old runs with restarts.
- Verify whether the worker actually stopped or still owns the work; a worker cut off from middleware might still be writing to the DB.
- Reconcile chunk progress and target data before restarting incomplete partitions.
- Keep partition names, data ranges, and `JobParameters` stable across restarts; altering partitioning logic can misalign new data with old `ExecutionContext` state.

**Never directly edit Spring Batch metadata tables** to "force" `COMPLETED` without understanding the job lifecycle. Doing so can hide unwritten data or allow two workers to process the same range concurrently.

## 7. Requirements for Recovering After a Disconnection

A reliable failover design addresses all of these layers together.

| Layer | Design Requirement | Verification Target |
| --- | --- | --- |
| **Connectivity** | Reconnect with exponential backoff and jitter; proper timeouts; managed TLS/DNS | Nodes reconnect automatically without tight reconnect storms |
| **Broker** | Durable queues/streams, adequate retention, publisher confirms, consumer ACK/redelivery | UnACKed requests survive expected outages per the broker's contract |
| **Flow control** | Bounded in-flight requests, prefetch/concurrency, queue size limits | Millions of new work items are not flooded in while downstream is congested |
| **Data** | Transactions, unique keys, idempotency, versioning, or outbox | Replay does not multiply business effects |
| **Batch metadata** | Durable `JobRepository`; recoverable `StepExecution` and `ExecutionContext` state | Restart resumes the right range and parameters |
| **Coordination** | Prevent multiple managers from claiming control of one job; fencing/leader protocol if needed | No two concurrent owners for the same execution |
| **Observability** | End-to-end trace/correlation IDs and metrics | Distinguish lost messages, pending ACKs, active workers, and committed transactions |

### Connection Retry vs. Business Retry

**Connection retry** is handled by the messaging client, listener container, or integration layer. It restores broker connectivity; do not embed connection reconnect loops directly inside an `ItemProcessor`.

**Spring Batch business retry** handles read/process/write failures such as a transient SQL exception:

~~~java
// Example inside a chunk-oriented worker Step in Spring Batch 5.x.
new StepBuilder("partitionWorkerStep", jobRepository)
        .<InputItem, OutputItem>chunk(200, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .faultTolerant()
        .retry(TransientDataAccessException.class)
        .retryLimit(3)
        .build();
~~~

The snippet above represents **business handling inside the worker Step**, not reconnect configuration for RabbitMQ/JMS/Kafka. Depending on remote chunking or partitioning, the worker attaches to the topology via the appropriate Spring Batch Integration components. Never put a full-chunk retry inside a reconnect callback without understanding prior commit and ACK state.

A connection policy might start with bounded exponential backoff and jitter—for example, delays increasing from 1 to 2, 4, 8 seconds up to a 30-second cap. These are **illustrative parameters**; tune them using SLAs, broker recovery speed, and load limits. Unbounded or jitter-free retries can overwhelm a recovering broker when every worker reconnects simultaneously.

### Readiness and Liveness

Separate two questions:

- **Liveness:** is the process still responsive and capable of recovering?
- **Readiness:** should the process currently accept **new work**?

If the broker drops briefly, a worker may remain live yet **unready** to take new requests. Do not configure liveness probes to kill containers on every brief glitch; continuous restart loops destroy diagnostic context and lengthen recovery. However, if a process enters an unrecoverable error state and cannot reconnect, a controlled node restart procedure is warranted.

## 8. Idempotency: The Most Important Safeguard Against Reprocessing

Suppose order `order-8742` belongs to a fixed job input snapshot. A worker may receive the chunk containing this order again after connectivity recovers. The objective is: **the order's write effect appears strictly once at the business level**.

### 8.1. Choosing an Idempotency Key

The key should represent the **logical unit of work** rather than a single message delivery attempt:

- For per-item result writes: `(business_job_key, item_id, input_version)`.
- For single non-repeatable actions: an `operation_id` generated before the first publish and preserved across all redeliveries.
- For remote partitioning: a partition ID helps identify the work range, yet **one partition usually spans multiple transactions/chunks**, so a single "partition started" flag cannot be used to skip the whole partition on restart.

Do not use delivery tags, consumer connection IDs, or retry attempt IDs as unique business keys: those values can change on redelivery. If two input versions genuinely represent two separate valid jobs, the key must distinguish the version.

### 8.2. Idempotent Writer Example in Spring Batch

Example using PostgreSQL and Spring Batch 5.x; the unique key combines logical job and order ID. Input data must remain stable across a run and its restarts.

~~~sql
CREATE TABLE processed_order (
    job_key      VARCHAR(100) NOT NULL,
    order_id     BIGINT NOT NULL,
    net_total    NUMERIC(18, 2) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (job_key, order_id)
);
~~~

~~~java
record ProcessedOrder(String jobKey, long orderId, BigDecimal netTotal) {}

@Bean
JdbcBatchItemWriter<ProcessedOrder> idempotentOrderWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<ProcessedOrder>()
            .dataSource(dataSource)
            .sql("""
                 INSERT INTO processed_order (job_key, order_id, net_total)
                 VALUES (:jobKey, :orderId, :netTotal)
                 ON CONFLICT (job_key, order_id)
                 DO UPDATE SET net_total = EXCLUDED.net_total
                 """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("jobKey", item.jobKey())
                            .addValue("orderId", item.orderId())
                            .addValue("netTotal", item.netTotal()))
            .build();
}
~~~

Writing the same `(job_key, order_id)` pair updates a single row. However, **UPSERT does not solve every business requirement**: if two executions with the same key compute different values, a row could be overwritten. Fix the input source or add versioning/checksums to detect conflicts. When debiting funds, deducting inventory, or calling external APIs, **those side effects themselves** require idempotency.

### 8.3. Inbox/Dedup Marker in the Same Transaction

When a message represents a business action, a processed-marker table can be used:

~~~sql
CREATE TABLE processed_operation (
    consumer_name VARCHAR(100) NOT NULL,
    operation_id  VARCHAR(160) NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, operation_id)
);
~~~

Illustrative flow:

~~~text
BEGIN database transaction
  INSERT INTO processed_operation(consumer_name, operation_id)
  VALUES ('billing-worker', 'job-2026-11-26:order-8742')
  ON CONFLICT DO NOTHING

  IF insert added zero rows:
      => operation was already processed in a committed transaction
      => skip repeating business write
  ELSE:
      => perform business write and, if needed, write outbox event
COMMIT

After commit succeeds: let the messaging layer acknowledge the request via its own mechanism.
If transaction rolls back: the marker rolls back too, allowing subsequent redelivery to retry.
~~~

This is **transactional pseudocode**, not raw SQL to paste and run verbatim. Checking the affected row count of `INSERT` must occur in the same transaction and same database as the business change. The unique constraint arbitrates concurrent executions of the same operation ID consistently.

If downstream events must be emitted after writing data, a **transactional outbox** usually fits best: the same DB transaction saves both business data and an outbox record; a separate sender forwards outbox rows to the broker and marks them sent, with idempotent downstream consumers. This pattern avoids "DB commit succeeded, event publish failed" losing output events.

## 9. Operational State Machine When a Node Disconnects

The following state model can be used **for operational design and observability**; it is not a built-in enum or state machine provided by Spring Batch:

~~~mermaid
stateDiagram-v2
    [*] --> READY
    READY --> DEGRADED: Delayed heartbeat / rising publish latency
    DEGRADED --> DISCONNECTED: Connection lost / broker unreachable
    DISCONNECTED --> RECONNECTING: Backoff expired
    RECONNECTING --> DISCONNECTED: Reconnect failed
    RECONNECTING --> RECONCILING: Connected and authenticated
    RECONCILING --> READY: In-flight / state reconciliation complete
    RECONCILING --> NEEDS_OPERATOR: Metadata or data conflict
    NEEDS_OPERATOR --> RECONCILING: Root cause resolved
~~~

When transitioning from **RECONNECTING** to **RECONCILING**, do not unleash full concurrency immediately. First resolve which requests remain unACKed, which responses arrived late, which workers still own `StepExecution`s, and which work needs requeuing. Ramping concurrency gradually prevents overwhelming the broker and database right after downtime.

For manager failover specifically, if an old disconnected manager is still alive, a new manager risks dispatching overlapping work. Enforce **a single valid coordination owner**—such as leader election or a lease with a fencing token—and verify concurrency constraints in Spring Batch `JobRepository`. Never rely on an in-memory boolean flag.

## 10. Operational Incident Runbook

### Step 1 — Contain the Blast Radius and Preserve Evidence

Record the **start timestamp**, affected node list, environment/broker endpoints, protocol type, job name, and `JobExecution` ID. Extract logs containing request correlation IDs, partition names, `StepExecution` IDs, message IDs, and transaction IDs (if available). Use a consistent timezone when comparing events.

Prefer reversible actions: temporarily **pause publishing new work** or throttle concurrency if backlog is surging, preserve queued data per broker capacity, and avoid accidentally triggering a duplicate run. Never purge queues or DLQs just to "clear" an incident.

### Step 2 — Pinpoint the Truly Failing Component

Inspect from **both manager and worker sides**: DNS, routing, firewalls, TLS certificates, authentication, connection/channel quotas, broker health, queue depth, consumer count, ACK times, CPU/GC, and DB connection pools. A single node timing out while others operate normally points to a local issue or network partition; widespread simultaneous failures point to the broker or shared infrastructure.

For Kafka, inspect consumer group lag and rebalance counts; for RabbitMQ/JMS, inspect backlog, unacked/unconsumed counts, and consumer/session status using the appropriate tooling. Specific metrics differ across middleware and should not be conflated.

### Step 3 — Inspect In-Flight Work

Build a small, accurate reconciliation table:

| Identifier | Messaging State | Batch Metadata | Business Data | Decision |
| --- | --- | --- | --- | --- |
| R-41 | ACK/response received | Completed | Written | Do not rerun |
| R-42 | ACK/response lost | Possibly unconfirmed | Written | Replay only if idempotent; match request ID |
| R-43 | Not delivered | Not started | Not written | Wait for broker redelivery / re-dispatch |
| partition-7 | Worker sent no result | `StepExecution` still `STARTED` | Uncertain | Verify worker liveness before restarting |

These rows are **illustrative examples**. In real incidents, base decisions on logs, `JobRepository`, worker liveness signals, and database queries—never on timeouts alone.

### Step 4 — Restore Connectivity and Drain Queues

Once the broker or network recovers, verify authenticated connections, producer publish/confirm flow, and consumer ACK/response paths. Let workers reconnect with backoff; verify backlog decreases, retries stabilize, and DB pools retain headroom.

For DLQs, classify root causes: transient failures can be replayed after fixing the issue, while schema errors or poison messages must be isolated for investigation. When replaying DLQ items, **keep idempotency keys intact**, log replay counts, and rate-limit traffic. Never mass-republish messages without knowing whether they already committed.

### Step 5 — Reconcile JobRepository Before Restarting

**Remote partitioning:** confirm the old worker is no longer executing the same `StepExecution`; inspect `StepExecution` and `ExecutionContext` states, especially `STARTED`/`FAILED`/`UNKNOWN` partitions. Where appropriate, use stop/restart mechanisms permitted by Spring Batch and operational policy, keeping **the exact same identifying `JobParameters` for the `JobInstance`** when restarting. Do not create a new `JobInstance` merely to bypass an unfinished execution's metadata.

**Remote chunking:** reconcile unacknowledged chunks/requests against broker traces and DB results; verify manager/reader restart strategy and reply correlation per your implementation. If safety cannot be proven, route affected items through reconciliation instead of re-sending the entire dataset.

### Step 6 — Close the Incident with Evidence

Confirm all required partitions/chunks are recorded complete, output counts match expected items, no duplicate side effects occurred, DLQ/queue lag is within bounds, and nodes have returned to `READY`. Document the incident timeline and update thresholds, alerts, and runbooks.

## 11. Focused Monitoring and Alerting

An effective dashboard correlates the **messaging layer**, **Spring Batch layer**, and **business layer**:

| Group | Metric or Signal | Question Answered |
| --- | --- | --- |
| Connectivity | Reconnect count, connection errors, time from disconnect to ready | How quickly do nodes recover? |
| Producer | Publish latency, confirm timeouts, in-flight request count | Is the manager sending smoothly or backed up? |
| Consumer | Consumer count, backlog/lag, redelivery rate, age of oldest message | Are workers keeping pace with dispatch rate? |
| Batch | `Job`/`StepExecution` status, read/write/skip/rollback counts per partition | Which work is unfinished or showing signs of rerun? |
| Database | Commit latency, lock waits, connection pool usage, conflict/dedup counts | Is the DB delaying worker ACKs? |
| Business | Source/target key counts, deduplicated operation counts, external side effects | Is business correctness intact? |

**Tie alerts to impact**, such as "consumer count = 0 while oldest-message age keeps rising" or "partition `STARTED` too long while owner worker has no heartbeat." A single "connection reset" log followed by immediate recovery is rarely a severe incident.

Thresholds like a 30-second disconnect or 5-minute backlog are only examples. Calibrate thresholds against high-percentile chunk/partition durations, SLAs, and broker capacity rather than reusing a single timeout across every job.

## 12. Controlled Failover Testing

Only treat recovery as verified after **actively injecting faults** in a suitable test environment. Minimum test suite:

| Fault Injected | Expected Behavior | Verification Method |
| --- | --- | --- |
| Sever worker network before receiving request | Request survives per durability/redelivery contract | Message not lost; recovered or alternate worker receives it |
| Sever after worker receives, before DB commit | Transaction rolls back or resolves consistently | No partial data; replay succeeds |
| Sever after DB commit, before ACK | Request may be redelivered | No duplicate business effect; dedup/unique key works |
| Drop response back to manager | Manager does not misclassify chunk success/failure | Reconciliation recognizes DB write without duplicating |
| Stop broker briefly | Nodes reconnect with backoff; DB not overloaded on recovery | Backlog drains, system returns to `READY`, zero data errors |
| Kill worker mid-partition | Metadata reflects incomplete execution | Correct partition restarts with right cutoff/source snapshot |
| Old manager stays alive when new manager starts | Only one manager holds authority over the execution | No duplicate valid executions or dispatches |

A PostgreSQL reconciliation query, assuming each input order must yield exactly one outcome for a given `job_key`:

~~~sql
-- Input records missing an outcome
SELECT i.id
FROM inbound_order AS i
LEFT JOIN processed_order AS o
  ON o.order_id = i.id
 AND o.job_key = :job_key
WHERE i.batch_key = :source_batch_key
  AND o.order_id IS NULL;

-- Verify total outcome count for a logical job
SELECT COUNT(*)
FROM processed_order
WHERE job_key = :job_key;
~~~

These two queries only illustrate reconciliation logic; adapt table/column names, filter/skip rules, and business value checks to your domain. A primary key on `(job_key, order_id)` blocks duplicate-key rows, yet does not prove external non-DB side effects were not repeated. When items are legitimately filtered out, **the outcome count may be lower than the input count** and still be valid.

### Test Pass Criteria

1. No processable item is lost when the broker recovers, within the committed durability guarantees.
2. Replay/redelivery never duplicates business effects; external calls carry idempotency keys or explicit compensation.
3. Workers and managers recover coordination state from durable metadata/logs rather than an in-memory variable.
4. Only the necessary work restarts, without corrupting partition boundaries or `JobParameters`.
5. Queue lag, retry volume, and recovery duration stay within measured SLA bounds without triggering a secondary DB or broker overload.

## 13. Choosing a Strategy Based on Resources and Requirements

For workloads fitting on a single host, **local partitioning** eliminates broker failure modes because no messaging link sits between manager and worker. However, local execution is bounded by single-JVM CPU/RAM/DB connections and does not provide availability if the host dies.

**Remote partitioning** suits workloads needing independent input slices, `StepExecution` tracking, and per-partition restarts. It requires consistent `JobRepository` access, worker lifecycle management, and safeguards against two nodes running the same partition.

**Remote chunking** fits when the manager controls input reading while workers execute chunk processing/writing across multiple hosts. This model demands careful investment in request/reply correlation, ACKs, in-flight tracking, and idempotent writers.

If middleware is the primary bottleneck, adding workers will not speed up the job; it may inflate queue/connection overhead and slow recovery. Measure throughput, broker capacity, DB pools, and actual processing latency before scaling out nodes or changing architectures.

## 14. Implementation Checklist

- [ ] Stable identifiers exist for every request/partition, with correlation across request, response, and `JobExecution`.
- [ ] Durability, ACK, and redelivery contracts are explicitly defined for the middleware in use.
- [ ] Every re-executable operation is idempotent or backed by a clear compensation mechanism.
- [ ] `JobRepository` is durable; restarts preserve exact `JobParameters`, partition names, and source snapshots.
- [ ] Workers enforce reconnect backoff and bounded concurrency/in-flight limits.
- [ ] Procedures distinguish a broker-disconnected worker from a dead worker or one stalled in DB/GC.
- [ ] Dashboards cover queue lag, retries, in-flight counts, step statuses, and signs of duplicate or missing data.
- [ ] Tested both "commit succeeded but ACK/response lost" and "old manager replaced while still alive."
- [ ] A reconciliation runbook exists prior to replaying DLQs or restarting jobs.

**Key takeaway:** When a node loses middleware connectivity, the crucial question is not merely *"has it reconnected?"* but **"how far did each unit of work actually get, what evidence proves it, and is replay safe?"** Sound Spring Batch failover combines reliable transport, a consistent `JobRepository`, data-layer idempotency, coordination ownership control, and deep enough observability to guide recovery decisions.
