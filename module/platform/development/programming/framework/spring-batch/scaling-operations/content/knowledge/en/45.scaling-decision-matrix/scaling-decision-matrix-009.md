# Spring Batch Scaling Decision Matrix by Middleware Reliability

When processing 50 million records nightly, development teams often start with the question: "Should we use a multi-threaded step, partitioning, or remote chunking to go faster?" The answer depends on more than CPU and worker counts. If a distributed architecture relies on a message broker that can drop messages, delay replies, or fail to redeliver properly, adding workers can turn a slow job into a system with **stuck `JobExecution`s, duplicate processing, or missing records**.

This lesson belongs to the **Scaling Decision Matrix** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Its goal is building a Spring Batch architecture selection process grounded in **verified middleware reliability**, alongside thread safety, resource limits, transactions, retry/restart semantics, observability, and operational cost. Options include multi-threaded steps, parallel steps, local partitioning, remote partitioning, and remote chunking.

Keep this clear from the start: **reliable middleware does not mean every item is processed exactly once**. Message durability, acknowledgments, database transactions, and business side effects belong to separate layers; each layer must be designed and tested.

## 1. What Does Middleware Do in a Scaling Architecture?

Here, *middleware* primarily refers to the intermediary layer transporting work and replies between manager and workers: message brokers, queues, topics, Spring Integration adapters, and related transport mechanisms. The database hosting `JobRepository` is also a critical dependency, though its role differs from a broker: it stores Job/Step/`ExecutionContext` metadata to govern lifecycle and restarts.

| Architecture | Work crossing middleware | What drives progress | Risk if middleware fails |
|---|---|---|---|
| Single-threaded step | No broker needed to distribute Step | One Step inside JVM | No inter-worker messaging risk; DB/I/O risks remain |
| Multi-threaded step | Broker not required | In-JVM executor, multiple chunks | Thread safety, transactions, CPU/connection contention |
| Parallel steps | Broker not required | In-JVM Flow/Split | Steps compete for shared resources |
| Local partitioning | Broker not required | Manager and worker Steps in same JVM | Pool/heap/metadata load; one JVM crash hits multiple partitions |
| Remote partitioning | `StepExecution` requests and replies over middleware | Manager, workers, `JobRepository` | Lost requests/replies, overlapping partitions, committed work unknown to manager |
| Remote chunking | Chunk requests/replies over middleware | Manager reads/chunks; workers process and write | Lost/duplicated chunk messages, lost replies, checkpoint vs. external side-effect drift |

In remote partitioning, each worker typically runs an almost self-contained Step with its own transactions/checkpoints and accesses a shared `JobRepository` by design. In remote chunking, the manager normally owns the reader and coordinates chunks while workers process chunks delivered via messaging. Consequently, **remote chunking usually sends far more data across the broker**, whereas remote partitioning mainly sends partition execution commands and status replies. Verify this in your actual implementation: large payloads or serializers can make bandwidth a bottleneck in either model.

### Three Boundaries That Must Stay Separate

1. **Transport:** the broker receives, stores, delivers, acknowledges, and potentially redelivers messages.
2. **Processing:** the worker executes transactions, calls APIs, writes business tables, or emits other events.
3. **Coordination and state:** the manager and `JobRepository` record which `StepExecution`, chunk, or partition succeeded, failed, or is restartable.

Never treat an ACK in layer 1 as proof that layer 2 committed and layer 3 checkpointed. Conversely, a successful worker commit does not guarantee its reply reaches the manager. Every distributed design must state unambiguously when a unit of work is considered complete.

## 2. Which Evidence Measures "Middleware Reliability"?

Reliability is more than broker uptime. A high-availability broker cluster can still have non-durable queues, premature acknowledgments, or correlation headers stripped by an adapter/serializer.

| Criterion | Question to answer | How to verify |
|---|---|---|
| **Durability** | Do confirmed messages survive broker or pod restarts? | Test broker restarts, disk/node failures, publisher confirms, and persistence settings |
| **Delivery/ack** | When a worker dies before/after commit, how are messages redelivered? | Kill workers at multiple points; inspect ack/nack, offsets, redeliveries |
| **High availability** | Does losing one broker node break sending or receiving? | Failover tests, measure recovery time, inspect replicas/quorums |
| **Ordering** | What ordering guarantees exist, and per queue, partition, or key? | Send interleaved requests across multiple consumers and compare order |
| **Correlation** | Do replies return to the right chunk/partition across retries and worker switches? | Test `requestId`, `correlationId`, reply headers, and timeouts |
| **Backpressure** | When workers slow down, how do manager and queues react? | Measure queue depth, unacked counts, consumer lag, memory/disk |
| **DLQ and replay** | Are poison messages isolated, traced, and replayed under control? | Inject poison messages; test policies, replay, and deduplication |
| **Observability** | Are lag, backlog, throughput, retries, DLQs, and broker health measured? | Dashboards, alerts, traces keyed by `JobExecution`/partition |
| **Rollout safety** | Can old/new managers and workers read in-flight payloads and headers? | Cross-version contract tests using broker message fixtures |
| **Operability** | Do runbooks, on-call owners, backups, quotas, and capacity exist? | Run incident drills, node recovery, and data recovery exercises |

**A durable queue differs from a durable message.** For example, in RabbitMQ, queue durability and persistent delivery mode must be configured and evaluated together with replication policies and publisher confirms. In Kafka, durability depends on replication, producer acknowledgments, topic configuration, retention, and offset commit mechanics. In JMS, persistence, session acknowledgment, and transactions depend on the provider and adapter. Never copy one configuration command blindly across brokers.

Specifically, clarify the exact scope of "at-most-once," "at-least-once," and "exactly-once":

- **At-most-once delivery:** work can be lost on failure; curbs duplicates, yet unsuitable whenever data loss is unacceptable.
- **At-least-once delivery:** messages may be redelivered; workers must tolerate duplicates. This is the realistic baseline for most distributed batch systems.
- **Exactly-once within a broker/stream processor scope:** may apply to specific broker-supported workflows/transactions; **never infer end-to-end exactly-once from a broker to an external database or HTTP API**.

If a middleware provider claims "zero message loss," ask **after which acknowledgment point**, under which failures, with how many surviving nodes, and what the recovery time is. A 99.9% uptime SLA alone answers none of those questions.

## 3. Tiering Reliability to Drive Decisions

The tiers below form an **internal evaluation framework**, not an official certification from RabbitMQ, Kafka, JMS, or Spring Integration.

| Tier | Observed reality | Preferred architectural direction |
|---|---|---|
| **M0 — Unverified** | No node/message-loss tests; broker only seen working on happy path; lacks alerts and runbooks | Single-thread, multi-threaded step, parallel steps, or local partitioning if one node suffices |
| **M1 — Recoverable with gaps** | Basic persistence and retries exist; failover, correlation, deduplication, or accurate replay unproven | Keep work under durable checkpoints; run only bounded trials of distributed workers, never for unreconcilable tasks |
| **M2 — Durable and observable** | Proven durable publish/consume, redelivery, timeouts, DLQs, metrics, and recovery on worker/broker faults | Can evaluate remote partitioning; remote chunking needs extra request/reply and side-effect checks |
| **M3 — End-to-end verified** | Tested manager/worker restarts, lost replies, duplicate messages, exact `JobInstance` restarts, schema rollouts, DB/API idempotency; SLOs/runbooks exist | Sound basis to choose remote partitioning or remote chunking per data and resource profile |

Tier M3 **does not mean failures never happen**. It means the team has evidence the system withstands and recovers from defined failure modes within target RTO, RPO, and business correctness bounds. Real reliability always depends on runtime configuration and operational discipline.

### Mandatory Hard Gates Before Considering Distribution

Before scoring options, verify these *hard gates*:

1. A **durable `JobRepository`**, properly accessible from manager and workers with a schema matching the running version.
2. **Stable identities** for `JobInstance`, `StepExecution`, partitions, or chunks; never rotate `run.id` just to bypass running-job guards.
3. **Idempotency, deduplication, or reconciliation policies** for messages redelivered after commit.
4. Ability to verify request/reply and timeouts over **real middleware**; never test solely with an in-JVM `DirectChannel`.
5. A procedure to **stop admitting new work, drain, restart, and confirm stale owners are dead** before replaying work.
6. Load caps for the broker, database, and target services; worker counts must never grow unbounded.

If any critical gate is unmet, close that gap before moving vital workloads onto a remote model. Adding distributed complexity never substitutes for missing recovery mechanics.

## 4. Architecture Selection Matrix by Reliability Tier and Scaling Need

This preference matrix helps **filter candidates**, not certify that one architecture is universally faster than another.

| Context | Multi-threaded / parallel steps | Local partitioning | Remote partitioning | Remote chunking |
|---|---|---|---|---|
| Middleware M0, single JVM can meet SLA | **Preferred** if thread-safe with sufficient resources | **Preferred** if data splits cleanly by range | Unsuitable if relying on that broker | Unsuitable |
| Middleware M1, needs more CPU on one node | **Feasible** | **Preferred** when partitions are independent | Limited trials only; close reliability gaps first | Avoid for workloads unsafe to replay |
| Middleware M2, needs multiple nodes, partitionable data | Capped by single-JVM resources | Capped by single JVM | **Strong candidate** if repository and workers are safe | Choose only if chunk shipping helps and reply path is proven |
| Middleware M3, input on manager, writer on workers | Does not utilize multi-node workers | Does not utilize multi-node workers | Fits if workers can read assigned slices themselves | **Candidate** if broker chunk transport meets throughput/latency |
| Middleware M3, independent partitions with large payloads | May lack nodes | May lack nodes | **Usually preferred** since messages only coordinate scopes | Can introduce unnecessary bandwidth/serialization load |
| Broker suffers long outages while DB is reliable | Usually simpler to operate | Usually simpler to operate | Needs durable queues, long timeouts, tested recovery | Highly sensitive to backlog/chunk replies; reconsider |
| Strict data accuracy needed without idempotency/reconciliation | Unsafe if Step has non-transactional side effects | Unsafe on restart | **Does not meet prerequisites** | **Does not meet prerequisites** |

**Key distinction:** Remote partitioning still depends on middleware reliability. Giving each worker its own transaction shrinks broker payload size, yet **does not by itself prevent lost requests, lost replies, or duplicate assignments**. Likewise, local partitioning is not automatically safe if readers/writers lack thread safety or partition ranges overlap.

### Decision Flow

```mermaid
flowchart TD
    A[Bottleneck and SLA measured?] -->|No| B[Measure CPU, DB, I/O, memory, chunk latency]
    B --> A
    A -->|Yes| C{Single JVM/Pod meets SLA?}
    C -->|Yes| D[Choose multi-threaded, parallel steps, or local partitioning]
    C -->|No| E{Data splittable into independent partitions?}
    E -->|Yes| F{Broker and repository pass hard gates?}
    E -->|No| G{Need to ship chunks from manager to workers?}
    F -->|Yes| H[Trial remote partitioning]
    F -->|No| I[Improve broker/recovery or design alternative work leasing]
    G -->|Yes| J{Request/reply, dedup, throughput tested?}
    G -->|No| K[Revisit data model and bottlenecks]
    J -->|Yes| L[Trial remote chunking]
    J -->|No| I
    H --> M[Benchmark and fault injection]
    L --> M
    D --> M
    M --> N{Meets SLA and correctness?}
    N -->|Yes| O[Deploy with monitoring]
    N -->|No| P[Lower concurrency or switch model]
    P --> A
```

A "work leasing via database" pattern may be considered when avoiding broker dependencies, yet that is a **custom orchestration design**: it must manage atomic claims, lease expiration, fencing tokens, partitioning, prevention of two workers processing the same data, and recovery. Never treat it as out-of-the-box Spring Batch remote partitioning.

## 5. Why ACK and Commit Cannot Substitute for Each Other

A worker receives a message from the broker and executes a database transaction. The ordering of ACK vs. commit defines the failure window.

| Ordering | When a crash occurs | Risk |
|---|---|---|
| **ACK before commit** | Broker marks message done before DB commits | **Lost work** if no other replay source exists |
| **Commit then ACK** | DB commit succeeds, ACK never reaches broker | Broker may **redeliver**; worker needs idempotency |
| **Commit DB, send reply, then crash** | Broker/manager may miss or not persist status | Manager waits, retries, or undercounts results |
| **Send reply before commit** | Manager thinks work succeeded while DB rolls back | Corrupted state, possible silent skips |

No simple ordering yields an atomic commit across both broker and database in all systems. Under at-least-once designs, the common pattern is to **commit business data and durable progress markers before acknowledging completion**, then absorb redeliveries via idempotency and deduplication. If using broker transactions/XA or transactional stream processors, read the **exact guarantee scope** carefully and test against your real business database.

Example of a lost-reply window:

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant D as Database
    M->>Q: Send partition A
    Q->>W: Deliver request A
    W->>D: BEGIN / UPSERT A / COMMIT
    D-->>W: COMMIT succeeded
    W-xQ: Reply lost due to network error
    Note over M,Q: Manager never receives completion
    M->>Q: Retry A on timeout
    Q->>W: Redeliver request A
    W->>D: Check workId A already completed
    D-->>W: Return prior result, skip duplicate write
    W-->>Q: ACK / Reply A
    Q-->>M: Completion A
```

This diagram shows the desired idempotent design, not automatic behavior of every adapter or Spring Batch worker. Workers must explicitly handle work IDs, commit state tracking, and proper reply re-emission.

## 6. Designing Durable Idempotency

To support retries, every unit of work needs a **stable identifier**. In remote partitioning, you might combine `JobInstance ID + step name + partition name` or an equivalent business key, while accounting for legitimate multiple executions of a partition if allowed. In remote chunking, derive chunk/request identity from the protocol and enforce idempotency on **each individual business effect** if a message carries multiple items.

Example applied-work table on a PostgreSQL worker:

```sql
CREATE TABLE processed_work (
    work_id         VARCHAR(160) PRIMARY KEY,
    business_key    VARCHAR(120) NOT NULL,
    processed_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Processing sketch inside **a single local transaction**:

```sql
BEGIN;

INSERT INTO processed_work (work_id, business_key)
VALUES (:work_id, :business_key)
ON CONFLICT (work_id) DO NOTHING;

-- ONLY execute the business UPDATE/INSERT when the INSERT above
-- actually created a new row. If work_id already exists,
-- read the committed state and skip or return the prior outcome.

COMMIT;
```

Here `:work_id` and `:business_key` are bind parameters. **The SQL above is intentionally transactional pseudocode**; blindly running the business update regardless of whether the insert created a row **does not prevent duplicates**. Real code must check affected row count or use `INSERT ... RETURNING`, with proper isolation/locking, and execute the business update within that exact transaction.

Additional requirements:

- The unique key must identify the exact **business effect** intended to occur once. Generating a fresh random ID per retry renders deduplication useless.
- For payments or external APIs, worker-DB idempotency alone is insufficient if the remote service executes before the worker crashes prior to recording its marker. Use a **remote idempotency key**, outbox, or status lookup/reconciliation.
- For non-idempotent operations, define compensation or manual review procedures before enabling automatic retries.
- Store results or checksums to catch cases where the same work ID arrives with a modified payload across runs.
- Retain deduplication rows at least as long as the **maximum possible replay window**; purging markers before a message redelivers creates late duplicates.

**Never hold DB transactions open across broker/network waits.** Persist outcomes in a short transaction, commit, and only then ACK/send replies per design. When emitting messages alongside DB mutations, evaluate a transactional outbox; outbox relays can also redeliver, so consumers must remain idempotent.

## 7. Failure Scenarios to Include in the Matrix

| Scenario | Observable symptom | Recovery / response to test |
|---|---|---|
| Publisher crashes **before** broker confirm | Unclear whether request was persisted | Retry with stable request ID; avoid duplicate partitions |
| Broker receives then crashes before durable flush | Messages vanish when durability is misconfigured | Test persistent publish, confirms, replicas/quorum |
| Worker crashes before DB commit | Request received yet data uncommitted | Clean rollback and redelivery; checkpoint does not advance |
| Worker crashes after commit, before ACK | DB mutated; message may redeliver | Idempotency/dedup or status lookup by work ID |
| Lost reply | Manager stays `STARTED`/`STOPPING` while worker may be done | Query `JobRepository`/work status; replay reply or timeout properly |
| Broker partition or network split | Manager/worker lose sight of each other; delayed retries | Deadlines, fencing/leases if available, verify owner before rerun |
| Poison message | One request fails forever, looping retries | Bounded retries, DLQ, error classification, controlled replay |
| Large queue backlog | Job duration climbs; broker disk/memory pressure | Backpressure, in-flight caps, add workers if downstream has headroom |
| Mixed old/new workers in rollout | Payload deserialization errors, lost correlation headers | Version contracts, drain/blue-green, test old payload fixtures |
| `JobRepository` brief outage | Worker may have committed while metadata missed update | Monitor repository, restart with reconciliation, never force status blindly |

### Be Careful with Liveness and `STARTED` Status

After an outage, `BATCH_JOB_EXECUTION.STATUS='STARTED'` may remain in metadata even though the old manager or worker is dead. Never flip status to `FAILED` and rerun without verifying old workers, active transactions, in-flight messages, and side effects. In remote partitioning, inspect **each `StepExecution`**. In remote chunking, check unacked messages and uncollected replies as well.

Stopping a Job via `JobOperator.stop(executionId)` is an **asynchronous request** and does not guarantee every worker halts immediately. During a broker outage, the manager may fail to deliver the stop signal at all. Restart procedures must prove no stale executor is still processing the same work ID.

## 8. Failure-Mode Matrix by Middleware Type

Product names do not automatically grant reliability; the matrix below flags **what to verify** when deploying:

| Middleware | Conditions for safe use | Commonly overlooked pitfalls |
|---|---|---|
| **RabbitMQ/AMQP** | Durable/quorum queues or suitable HA, persistent messages, publisher confirms, manual consumer ACKs, DLQ/retry policies | Durable queue with non-persistent messages; ACK before commit; infinite requeue; TTL/DLQ dropping requests silently from manager |
| **Kafka** | Replication/producer acks, checkpoint-aligned offset commits, ample retention, clear partition key/ordering, retries and DLQ | Committing offsets before DB commit; lag exceeding retention; Kafka transactions do not cover external DBs/APIs |
| **JMS provider** | Persistent delivery, proper transaction/ack sessions, proven failover/redelivery, consistent correlation headers | Adapter dropping JMS header mappings; rollback/redelivery differences across providers; bad selectors/reply destinations |
| **In-memory channel** | Strictly single-process use when losing in-flight messages on crash is acceptable | Zero durability across restarts; never substitutes for a distributed broker |
| **Custom HTTP request/reply** | Durable request IDs, timeouts, retries, idempotency, completion tracking, dedicated work store | HTTP 200/timeout does not equal business commit; no durable work dispatch out of the box |

With Spring Integration, verify **header mapping**: `correlationId`, `sequenceNumber`, `sequenceSize`, and protocol headers must survive both sides of the broker. Upgrading an adapter or JMS client can break reply aggregators even when workers finish cleanly. Thus, in-JVM channel tests never suffice to approve remote chunking or remote partitioning.

Base decisions on **verified reliability of your actual configuration**, never on "this broker is famous for durability." A broker without replicas or with a full disk can be less reliable than a simpler setup operated and drilled rigorously.

## 9. Weighted Scoring After Passing Mandatory Gates

Do not pick a distributed architecture from qualitative pros/cons lists alone. Once candidates pass the *hard gates* in Section 3, score them from **0 to 5** using benchmark and fault-injection results. A 5 means meeting a specific requirement better, not "perfection."

Example: an organization must process data across multiple nodes, has measured that one JVM misses SLA, and operates an M3 broker:

| Criterion | Weight | Local partitioning (score) | Remote partitioning (score) |
|---|---:|---:|---:|
| Throughput meets SLA | 25% | 2 | 5 |
| Recoverability and data accuracy | 30% | 4 | 5 |
| Ease of operations / runbooks | 15% | 5 | 3 |
| Infrastructure dependencies & stability | 20% | 5 | 3 |
| Flexibility to scale workers | 10% | 4 | 5 |
| **Weighted score** | **100%** | **3.85/5** | **4.30/5** |

Calculation:

```text
Score = Σ(weight_i × score_i)

Local  = 0.25×2 + 0.30×4 + 0.15×5 + 0.20×5 + 0.10×4
       = 3.85

Remote = 0.25×5 + 0.30×5 + 0.15×3 + 0.20×3 + 0.10×5
       = 4.30
```

**Correct interpretation:** In this hypothetical scenario, remote partitioning is selected for production trials because it passed all mandatory gates and scored higher. If the actual broker only reached M0, remote partitioning is **disqualified before scoring**, regardless of projected throughput. Weights must reflect business priorities; a payment system weights correctness/recoverability much higher than a re-runnable experimental pipeline.

Never self-score reliability as high merely because "retries are configured." Scores require evidence: chaos test logs, measured recovery times, duplicate rates, data reconciliations, and operational readiness.

### Always Factor In Operational Cost

Remote partitioning/chunking requires observing the broker, manager, workers, `JobRepository`, database, message schemas, and every deployment. For a small operations team, that complexity can outweigh throughput gains. Accepting a slightly longer runtime that stays simple, restartable, and within SLA is often the smarter call.

## 10. Sizing Example Showing Middleware Impact

A Job must process **24 million records within 4 hours**, and each remote partition worker achieves ~**250 items/second** on representative data. The database caps connections and the broker caps message throughput.

Minimum required rate:

```text
24,000,000 / (4 × 60 × 60) ≈ 1,667 items/second

Theoretical worker count = ceil(1,667 / 250) = 7 workers
Testing 9 workers → theoretical capacity = 9 × 250 = 2,250 items/second
```

This is **strictly a linear estimate**. If 9 workers trigger lock contention, CPU throttling, or higher API latency, real throughput can fall below 7 workers. If each worker configures a 10-connection pool, worker pool ceiling alone reaches **90 connections**, before counting the manager and other apps. Measure live active/pending connections.

Comparing data crossing middleware:

**Remote partitioning:** The manager typically sends partition coordination requests; workers read their own slices from the shared source. Sending only partition bounds keeps metadata tiny compared to shipping 24 million items. Partition count can exceed worker count—for example, 90 partitions across 9 workers to smooth skew—provided partition identities and checkpoints stay fixed across restarts.

**Remote chunking:** Suppose each chunk holds 500 items with an average serialized size of 2 KiB/item, excluding headers/overhead:

```text
24,000,000 / 500 = 48,000 chunk requests
500 × 2 KiB ≈ 1,000 KiB payload per request (~0.98 MiB)
48,000 × 1,000 KiB ≈ 45.8 GiB one-way request payload
To sustain 1,667 items/second:
1,667 × 2 KiB ≈ 3.26 MiB/second raw request data
```

Actual traffic also includes framing, metadata, requests/replies, replica traffic, retries, and serialization overhead. These numbers alone do not prove the broker can keep up: measure **max message limits, disk/network throughput, publish→consume→reply latency, batch sizes, and in-flight chunks**. When items contain large objects, remote chunking can move the same data needlessly compared to remote partitioning.

### An Intuitive Probability Check on Failures

Suppose *for illustration* each message has an independent `p = 0.00001` chance of being lost or hitting an unrecovered failure. Over 100,000 messages, the probability of seeing **at least one** such event is:

```text
P(at least 1 failure) = 1 - (1 - p)^N
                      = 1 - (1 - 0.00001)^100,000
                      ≈ 63.2%
```

This is **not** a reliability estimate for any specific broker. Real faults correlate, retries mask transient glitches, and requests carry unequal risk. The calculation simply shows why even tiny error rates produce frequent incidents at high message counts—making rigorous redelivery and deduplication checks essential for high-chunk remote chunking.

## 11. Designing Backpressure So the Broker Never Becomes a Bottleneck

Suppose the manager reads and emits 20,000 items/second while all workers combined write only 8,000 items/second steadily. Without dispatch limits, the queue grows by ~12,000 items/second, risking disk/buffer exhaustion and unrecoverable jobs.

Countermeasures:

- **Cap in-flight work:** never let the manager fire unbounded un-replied requests. Enforce concurrency/queue caps and track pending work state.
- **Throttle consumers:** size prefetch, consumer concurrency, and poll batches sensibly; never let one consumer hoard thousands of uncommitted messages.
- **Bound payload size:** prevent oversized chunks from hitting max message limits or making retries expensive.
- **Protect downstream:** `total workers × concurrent DB transactions or HTTP calls` must stay within measured thresholds.
- **Retry with backoff:** never immediately requeue a poison message in an infinite loop starving healthy traffic.
- **Watch queue age:** queue depth alone misleads; a 1,000-message backlog might be normal in one system and an SLA breach in another.
- **Persist metadata:** on stop/rollout, know exactly which requests were sent, completed, timed out, and eligible for replay.

In remote chunking, if workers finish fast while the manager's reply aggregator lags, requests can still pile up or stall even when the request queue looks empty. Always monitor **both request and reply paths**.

## 12. Middleware and Worker Upgrade Strategy

Manager/worker compatibility is part of reliability. Even an HA broker can lose replies if a Spring Integration library upgrade breaks correlation header mapping.

A practical release sequence:

1. Inventory exact versions of Spring Batch, Spring Integration, broker adapters, and serializers on the manager and **every worker image**.
2. List running `JobInstance`s, incomplete partitions, and queued messages before deploying.
3. Test old-version message fixtures against new workers and managers—verifying payloads, headers, correlation, ACKs, errors, and retries.
4. For breaking protocol/schema changes, **drain existing workflows** before upgrading together, or isolate via blue-green queues/consumer groups/metadata where supported.
5. If old and new versions must coexist during a rolling deploy, permit it only after bidirectional contract tests confirm both versions understand in-flight broker messages.
6. Run a canary with bounded partitions/chunks while monitoring backlog, unmatched replies, duplicates, throughput, DB locks, and `JobRepository`.
7. Maintain rollback readiness for **messages, serializers, and metadata**, not merely container images.

### Guarding Partition Identity When Changing Worker Counts

An active `JobInstance` halfway through 8 partitions must not be re-sliced into 32 overlapping ranges simply because a new deploy added Pods. Preserve stored partition names and ranges, or finish and reconcile before changing partitioning logic. Scaling **how many workers serve** existing partitions is safer than mutating partition identities.

### Never Equate Kubernetes Restarts with Spring Batch Restarts

Kubernetes may spin up a new Pod after a crash, yet the new Pod does not automatically resume the right `JobExecution`. Proper recovery requires identifying `JobParameters`, repository state, in-flight executions, and committed work. When `JobRepository` still shows `STARTED` after a crash, follow a runbook verifying old workers are dead, checking side effects, and inspecting metadata before restarting; changing `run.id` to mint a new `JobInstance` risks duplicating data.

## 13. Minimum Pre-Production Reliability Test Suite

**Never rely solely on in-memory channel integration tests.** Tests should exercise the exact broker, adapter, serializer, `JobRepository`, and database planned for production. Testcontainers or production-like staging helps, though a single-container broker never proves HA cluster failover.

| Fault injection scenario | How to trigger (staging) | PASS criteria |
|---|---|---|
| Manager dies after publishing | Kill manager between request and reply | Zero lost partitions/chunks; exact `JobInstance` restarts without duplicates |
| Worker dies before DB commit | Kill worker mid-transaction | Transaction rolls back cleanly with zero partial data; request reprocessed |
| Worker dies after commit, before ACK | Inject failure at the boundary | Redelivery produces zero duplicate side effects |
| Lost reply | Block reply channel or drop reply consumer | Manager never marks false completion; recovers cleanly when worker already committed |
| Broker loses one node | Controlled node failover | Confirmed requests stay within declared loss bounds; system recovers within RTO |
| Broker restart | Planned stop/start | Durable messages survive intact and process cleanly |
| Poison message | Malformed payload or deterministic business error | Bounded retry, DLQ/incident alert, healthy queue continues flowing |
| Add workers mid-run | Scale 2→4→8 workers | Zero duplicate assignments; throughput/lag match DB and broker limits |
| Old manager + new worker | Version-matrix contract tests | Requests/replies, headers, checkpoints, and error paths remain valid |
| DB or `JobRepository` outage | Briefly cut repository connectivity | No false success reported; consistent recovery once repository returns |
| External API times out after success | Server executes then drops response | Retry with same idempotency key produces business effect exactly once |

After every test, reconcile **input vs. output business keys** alongside `StepExecution`/`ExecutionContext`, rather than stopping at `Pod Running` or `Job COMPLETED`. When using APIs without idempotency support, ensure status lookup and reconciliation or manual handling exist before enabling replays.

### Sample Acceptance Criteria

```text
Valid data error budget: 0 missing or duplicate records by business key
Messages in indeterminate state after recovery: 0
RTO for worker crash: <= 10 minutes (example)
RTO for broker failover: <= 5 minutes (example)
Backlog drain: completes ahead of nightly SLA
Single-message wait time: bounded deadline with timeout handling
```

These RTO numbers are **illustrative placeholders for your team to fill from business requirements**. Never claim RPO=0 or exactly-once without end-to-end fault testing and reconciliation proof.

## 14. Four Decision Scenarios

### Scenario A: Broker Lacks HA, One Pod Meets SLA

A team processes 4 million records nightly. One Pod with 8 threads finishes in 70 minutes against a 120-minute SLA. The current broker runs single-instance with in-memory queues and zero restart testing.

**Decision:** Keep processing inside one JVM and optimize readers/writers, transactions, executors, or local partitioning if needed. Measure CPU, I/O, and connection pools to ensure stability. There is no strong case for moving to remote chunking and taking on messaging failure modes.

**Trigger to revisit:** SLA tightens or a single node runs out of capacity, alongside upgrading and proving broker durability and recovery.

### Scenario B: Independent Ranges, M2/M3 Broker

A job imports 24 million items splittable by `customer_id` or disjoint key ranges. Workers need substantial CPU/DB bandwidth, while the manager can dispatch lightweight range requests. The broker has proven redeliveries, failover, and durable execution state.

**Decision:** Pilot **remote partitioning** first so workers read their own ranges directly, avoiding shipping every item through middleware. Verify skew, range boundaries, writer idempotency, `JobRepository`, and rollback of a killed partition.

**Remaining risk:** If huge partitions are unbalanced, adding workers cannot speed up the straggler partition. Measure distribution and design balanced ranges upfront.

### Scenario C: Centralized Reader Required, Remote Processing Needed

A proprietary data source permits only one reader connection; the processor is CPU-heavy and writers live on workers. The broker has durability, request/reply correlation, consumer retries, and backpressure tested at realistic message sizes.

**Decision:** Evaluate **remote chunking**. The manager reads chunks while workers process and reply. Cap in-flight chunks, and test worker death after commit before ACK, reply timeouts, and redelivery handling.

**Remaining risk:** If serialized items are large, broker bandwidth/latency can bottleneck before CPU. Benchmark real payloads and reconsider data locality or partitioning if feasible.

### Scenario D: Highly Reliable Broker, Non-Idempotent Business API

A team wants 20 remote workers posting HTTP transactions. The broker has an HA cluster, confirms, manual ACKs, and DLQs. The external API offers neither idempotency keys nor a status lookup endpoint after timeouts.

**Decision:** Do not approve automatic retries/replays for transactions that cannot tolerate duplicates. Broker reliability covers message transport only—**it does not solve "remote executed, response lost."** Negotiate idempotency/lookup with the API, or build reconciliation and safe handling for uncertain outcomes before production.

## 15. Observability, Alerting, and Runbook for Middleware Degradation

A system is only operable if issues can be detected and resolved before breaching SLA. Dashboards should link **`JobExecution` ID, `StepExecution`/partition name, message correlation ID, and business key** (without exposing sensitive data) for end-to-end visibility.

| Layer | Priority metrics / alerts | Action on anomaly |
|---|---|---|
| Spring Batch | Job duration, read/write/commit, rollbacks, retries, `STARTED/STOPPING` stuck long | Compare per-partition progress; verify old workers |
| Request queue | Publish confirm failures, unacked, queue age, retries, DLQ | Pause producer ramp-up; inspect broker and consumers |
| Reply path | Reply latency, unmatched correlation, timeouts, orphan replies | Reconcile worker commits; check header mappings |
| Broker cluster | Node availability, replica/quorum health, disk/memory, network, rebalances | Execute failover runbook; shed load if needed |
| Worker | Active/idle threads, in-flight chunks, JVM heap/GC, CPU throttling | Tune concurrency based on true bottleneck |
| Database | Active connections, pool pending, lock waits, transaction duration | Throttle workers; inspect slow queries |
| Business | Output reconciliation, duplicate keys, missing keys, external side effects | Halt unsafe replays; resolve by operation ID |

A runbook for a job stalled by middleware should follow this sequence:

1. **Identify:** pinpoint the affected `JobInstance`, execution, and unresponsive partitions/chunks.
2. **Contain:** pause dispatching additional work in the same scope if needed; avoid retry storms during broker degradation.
3. **Capture evidence:** broker request/reply queues, DLQs, `StepExecution` metadata, worker logs, and CPU/DB metrics.
4. **Verify ownership:** are workers still alive/committing or dead? Are delivered messages sitting unacked?
5. **Restore transport:** execute broker HA/connection/consumer recovery runbooks without blindly replaying independently of metadata.
6. **Reconcile:** for every indeterminate work ID, verify DB/API outcomes and checkpoints.
7. **Resume/restart:** resume the exact `JobInstance`, preserving partition identities, idempotency, and sensible worker caps.
8. **Close incident:** confirm full duplicate-free output, document RTO, root-cause timeline, and missing alerts.

Specifically, never treat long-running `STARTED` metadata as grounds to mark `FAILED` automatically. The manager may simply have lost a reply after a worker already committed. Mishandling this risks duplicating transactions as soon as the broker recovers.

## 16. Practical Exercise: Choosing Architecture with Verified Facts

You have an ETL job processing 18 million items inside a 3-hour window. One Pod with 6 threads reaches 900 items/second; the DB has spare capacity, while CPU sits near 100%. Data splits into 36 independent partitions. The team has two infrastructure options:

- **Option X:** Single-node broker, queue persistence unverified; no DLQ/replay runbook; monitoring shows only CPU and queue depth.
- **Option Y:** Multi-node broker with tested failover, durable messages, ACK/redelivery, DLQs, correlation, and manager/worker tracing; idempotent writer, durable `JobRepository`, and tested restarts.

**Step 1 — Calculate the Target**

```text
18,000,000 / (3 × 60 × 60) ≈ 1,667 items/second
Current Pod: 900 items/second, misses SLA
If scaling linearly: 2 Pods × 900 = 1,800 items/second
Still must benchmark DB/broker and keep headroom for retries/failover.
```

**Step 2 — Choose the Architecture**

With X, there is insufficient foundation to move lossless workloads onto remote partitioning/chunking backed by that broker. You can test raising single-Pod CPU, splitting independent in-JVM Steps, or hardening the middleware first and re-measuring; a single JVM may still lack enough resources for the SLA.

With Y, **remote partitioning** is a sensible candidate since data splits into 36 independent partitions that workers can read themselves. Start with 2–3 workers and benchmark partition skew, throughput, DB pools, and queue age; test 4–6 workers if needed. Separate "adding workers" from altering the identities of those 36 partitions mid-job.

**Step 3 — Verification Questions**

1. If a worker dies right after writing the DB but before sending its reply, could any partition be written twice?
2. If the manager loses connectivity for 2 minutes, what do the broker and `JobRepository` preserve?
3. If one partition takes 20 minutes while the others take 2 minutes, will adding workers meet the SLA?
4. Across 18 million items, what are per-worker and cluster-total memory and connection budgets?
5. If a worker release must roll back, are existing serializers and checkpoints backward-compatible?

### Acceptance Criteria

| Item | PASS when |
|---|---|
| Evidence-based choice | Baseline, bottlenecks, and required worker count measured |
| Middleware | Publish/ACK/redelivery, failover, and correlation proven |
| Correctness | All 18 million business keys reconciled with zero duplicates |
| Restart | `JobParameters`, partition names/ranges, and checkpoints preserved |
| System load | Broker/DB/API retain headroom with no retry storms |
| Runbook | Can locate stuck executions, recover, and verify outputs |

## 17. Checklist Before Locking In a Scaling Architecture

1. Know whether CPU, I/O, DB, or broker is the true bottleneck; measure throughput on representative data.
2. Evaluate middleware via durability, ACK/redelivery, HA, ordering, DLQs, backpressure, observability, and fault injection.
3. Assign tier M0–M3 from evidence, never from broker brand names or a bare uptime number.
4. Choose local scaling when one JVM meets SLA; test distributed scaling when multiple nodes or data locality are genuinely required.
5. For remote partitioning, enforce independent partition identities, a shared `JobRepository`, and worker-safe transactions/checkpoints.
6. For remote chunking, measure request/reply bandwidth, correlation, in-flight caps, and chunk message durability.
7. Define ACK/commit/reply ordering, idempotency keys, and handling for lost replies.
8. Keep DB transactions short; avoid waiting on brokers or HTTP inside lock-holding transactions.
9. Sum cluster-wide resources across worker Pods, DB pools, broker quotas, and API rate limits as concurrency scales.
10. Verify restarts on the exact `JobInstance` after Pod/broker failures; never mint a new `JobInstance` to mask stuck metadata.
11. Test crashes before/after commits and ACKs, lost replies, broker restarts/failovers, poison messages, and rolling deploys.
12. Maintain dashboards/runbooks tracking RTO, backlog, Job duration, missing/duplicate data, and reconciliation procedures.

A scaling architecture is chosen well when **middleware preserves or recovers work under a proven protocol, Spring Batch knows accurately what to resume, and output remains exact across every injected failure**. Without that proof, optimizing within one JVM or hardening the middleware is usually a safer operational choice than adding remote workers.
