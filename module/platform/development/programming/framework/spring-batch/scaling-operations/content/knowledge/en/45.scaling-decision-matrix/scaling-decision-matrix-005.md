# When to Use Remote Chunking in Spring Batch?

In large-scale Spring Batch systems, a common question arises when a job breaches its SLA: **should we push chunks out to workers on other machines to speed it up?** Remote chunking can help when reading data is relatively fast while processing or writing consumes significant CPU, I/O, or external service calls. However, adding workers and a message broker also introduces network latency, serialization load, retries, message redelivery, and operational overhead.

This lesson belongs to the **Scaling Decision Matrix** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module — covering how to scale Spring Batch using multi-threaded steps, parallel steps, partitioning, and distributed models while controlling thread safety, retry/restart, bottlenecks, and real resource limits. The goal is to make an **evidence-based decision** on when to use remote chunking, when to choose another technique, and the conditions required for safe deployment.

## 1. How Does Remote Chunking Work?

**Remote chunking** is a Spring Batch model in which the **manager** reads items and builds chunks; **workers** in separate processes or machines receive those chunks over messaging middleware, execute processing/writing, and send replies back to the manager. In the typical Spring Batch Integration setup:

- The **manager step** owns the `ItemReader`, groups items into chunks, dispatches processing requests over a request channel, and consumes outcomes from a reply channel.
- **Workers** receive the chunk payload, run the `ItemProcessor` (if configured) and `ItemWriter`, and then return results or errors according to the integration contract.
- A **message broker** or Spring Integration transport connects the manager to multiple workers; depending on the adapter, this brings queues, routing, acknowledgments, redelivery, timeouts, and error-message handling.
- `JobRepository` stores Spring Batch job/step state on the manager side; remote chunking workers do not automatically get a separate `StepExecution` per chunk as in partitioning.

```mermaid
flowchart LR
    S[(Data source)] --> R[Manager: ItemReader]
    R --> C[Manager: assemble chunks]
    C --> Q[(Request queue)]
    Q --> W1[Worker A: process + write]
    Q --> W2[Worker B: process + write]
    Q --> W3[Worker C: process + write]
    W1 --> O[(Target system)]
    W2 --> O
    W3 --> O
    W1 --> P[(Reply queue)]
    W2 --> P
    W3 --> P
    P --> M[Manager: receive replies and complete step]
    M --> J[(JobRepository)]
```

Example: a sequential reader scans transactions by stable ID and sends chunks of 100 transactions onto the request queue. Ten workers concurrently calculate fees, evaluate rules, and write records. The manager keeps dispatching chunks within coordination bounds; it must track which chunks succeeded or failed to manage progress. **The order in which workers finish chunks can differ from the order in which the manager read them.**

Steps inside a worker can execute in a transaction separate from the manager. Consequently, a commit at the target system and a reply recorded by the manager are **two distributed events**. The design must tolerate failures occurring between them.

## 2. Most Favorable Conditions: One Fast Reader Feeding Parallelizable Downstream Work

Remote chunking is worth considering when most of these conditions hold **simultaneously**:

1. **Sequential reading is not the primary bottleneck.** A single manager can feed items faster than the target pipeline rate or fast enough to keep workers busy; the reader does not need to scale out into multiple instances.
2. **Processing/writing dominates runtime.** Computations, data enrichment, or external service calls can be distributed independently per chunk.
3. **Items and chunks can travel over the network.** Data is serializable, payloads are reasonably sized, and schema/version contracts are clear.
4. **Chunks can execute independently.** Workers do not require global job state or strict cross-chunk commit ordering.
5. **Infrastructure headroom exists.** Workers, the broker, target systems, and resource quotas can absorb higher concurrency without turning downstream DBs/APIs into bottlenecks.
6. **A distributed failure plan is ready.** Retries/redeliveries, idempotency, timeouts, restarts, lost replies, and poison messages are handled cleanly.
7. **Throughput gains justify operational complexity.** The system genuinely needs multi-process/multi-host scaling and has the capability to monitor and operate brokers and workers.

Typical case: input sits in a file snapshot or stable query readable at high speed; each record undergoes heavy CPU work or independent I/O calls; and many workers can run concurrently without stepping on shared state.

**Do not choose remote chunking merely because a job has high data volume.** A job with a very slow database reader will not speed up by moving processing to workers: the manager still has to read, package, and send *every single item*.

## 3. Selection Matrix: Remote Chunking or Another Scaling Technique?

| Criterion | Multi-threaded step | Parallel steps | Local partitioning | Remote partitioning | Remote chunking |
| --- | --- | --- | --- | --- | --- |
| Concurrent unit | Multiple chunks in one step | Multiple independent steps/flows | Partitions/worker steps in same process | Partitions/worker steps across separate processes | Chunks dispatched by manager to workers |
| Where data is read | Step reader; must address thread safety | Separate reader per step | Typically separate reader per partition | Separate reader on each partition worker | **Centralized reader on manager** |
| Where process/write runs | Same process | Same process | Same process | Remote workers | **Remote workers** |
| Broker required? | Not required | Not required | Not required | Usually needs distributed middleware/coordination, depending on implementation | **Usually needs request/reply messaging** |
| Data sent over network | None for internal scaling | None for internal scaling | None between local workers | Mainly partition/range metadata; workers read data themselves | **Item/chunk payloads** |
| Central reader bottleneck | Possible, depending on reader | No shared reader required | Can scale reads by partition | Can scale reads by worker | **Yes; manager reader can bottleneck** |
| Best suited when | Single-step concurrency helps and components are safe | Multiple independent business flows | Input splits into partitions on one host | Splittable input needing scaled read/process/write | Reading is fast; process/write are heavy and need distributed workers |
| Operational cost | Low to medium | Low to medium | Medium | High | High |

This table describes typical models. Thread safety, restart behavior, and messaging guarantees depend on implementation; **no technique automatically gives exactly-once effects** across external non-transactional resources.

### Quick Signals to Choose or Reject

| Measured observation | Preferred direction | Rationale |
| --- | --- | --- |
| Reader yields 8,000 items/s, total processing is only 900 items/s; worker CPU saturated | **Consider remote chunking** | Offloading process/write to multiple workers can raise throughput |
| Reader yields only 600 items/s, target is 2,000 items/s | **Do not default to remote chunking** | Manager reader will still cap overall throughput |
| Dataset splits into disjoint ID ranges/files, need multiple workers reading | **Remote partitioning** | Distributes reading as well, sending only partition descriptors |
| Multiple independent stages can run concurrently in one JVM | **Parallel steps** | Less infrastructure, no item shipping over network |
| Heavy processing, but one host has sufficient resources and verified safe reader/writer | **Evaluate local scaling first** | Avoids broker overhead and distributed worker maintenance |
| Items are huge or carry hard-to-ship data | **Consider source partitioning or smaller payloads** | Network, serialization, and broker storage costs may be prohibitive |
| Output requires strict global commit ordering | **Revisit design requirements** | Workers finish out of order; requires serialization or reorder stage |
| Sink is non-idempotent and retries cause irreversible transactions | **Not ready for deployment** | Redelivery/restart can duplicate side effects |

## 4. Gated Decision Process

```mermaid
flowchart TD
    A[Profile job on representative load] --> B{Reader supplies items fast enough for SLA?}
    B -- No --> P{Source splittable into independent slices?}
    P -- Yes --> RP[Consider partitioning, including remote partitioning]
    P -- No --> R[Reduce read bottleneck or change access pattern]
    B -- Yes --> C{Process/write is a parallelizable bottleneck?}
    C -- No --> O[Optimize real bottleneck: DB, I/O, schema, chunks]
    C -- Yes --> D{Satisfiable by local scaling?}
    D -- Yes --> L[Test multi-threaded/parallel/local partitioning, re-measure]
    D -- No --> E{Chunks independent and network-shippable?}
    E -- No --> F[Redesign contract or use remote partitioning]
    E -- Yes --> G{Broker, workers, sink have capacity and failure handling?}
    G -- No --> H[Add capacity, idempotency, metrics, restart tests]
    G -- Yes --> RC[Pilot remote chunking with reconciliation]
```

Use this chart as a **verification checklist**, not an algorithm replacing benchmarks. Even when local scaling handles current load, remote chunking can still make sense if operational constraints require isolating workload/processes from the manager. Conversely, if remote workers exist yet the broker must push multi-gigabyte payloads, partitioning may be far more economical.

### Gate A — Measure the Real Bottleneck

Before choosing an architecture, measure on representative data:

- Read, process, and write time per item/chunk; p50/p95/p99 for slow operations.
- Input/output throughput, successfully read items, filters, skips, retries, and rollbacks.
- CPU, memory, GC, disk, and network on the manager; DB pool and lock waits on the sink.
- Queue depth, active workers/concurrency (if present), and external API wait times.
- Read time as a share of total job time; SLA targets and peak load variance.

If the bottleneck is database contention or a fixed external API rate limit, adding workers can worsen failure rates. True scalability is only achieved when measured throughput rises while data correctness remains intact.

### Gate B — Verify Chunk Independence

Workers routinely complete out of order. Design is straightforward when `process(item)` is deterministic or uses immutable inputs and `write` requires no global state—for example, computing per-file checksums or normalizing transactions by business key. If records must be processed sequentially per account or strict event order is required, design explicit affinity/ordering or pick another model.

Clarify **whether re-receiving an item after a retry can double-write**, and if two chunks touch the same key, how unique constraints, transaction isolation, and conflict resolution behave.

### Gate C — Prove Infrastructure Suitability

Budget broker throughput, message size, serialization cost, queue retention, timeouts, backpressure, worker count, connection pools, and API limits. Plan for **slow or dead workers** so queues never grow unbounded. A huge worker cluster brings zero benefit if a shared sink or broker cannot scale.

## 5. Sizing Calculation Example Before Deciding

Suppose a job has **2,000,000 items** that must complete within **25 minutes** (1,500 seconds). These are hypothetical numbers to illustrate the math, not a Spring Batch benchmark.

**Minimum throughput required by SLA:**

```text
required_rate = total_items / deadline_seconds
              = 2,000,000 / 1,500
              ≈ 1,333 items/s
```

Pilot measurements:

| Metric | Hypothetical measurement | Implication |
| --- | ---: | --- |
| Sustained manager reader | 5,000 items/s | Comfortably above target |
| Single worker process + write | 200 items/s | Need multiple concurrent workers |
| Target sink capacity in current config | 1,800 items/s | Some headroom above target, though modest |
| Average serialized item | 1 KiB | Every item crosses the broker |
| Trial chunk size | 100 items | Roughly 100 KiB payload/chunk excluding envelope |
| Retry rate | Near 0 in baseline | Failures will add extra traffic |

Theoretical minimum worker count assuming near-linear scaling:

```text
workers_min = ceil(required_rate / per_worker_rate)
            = ceil(1,333 / 200)
            = 7 workers
```

**Seven workers is a lower bound**, excluding overhead, load skew, retries, and resource contention. You might test **9–10 workers** and measure p95 throughput and DB pool health; never assert that 10 workers guarantees 2,000 items/s. If multiple workers write to one DB, the ~1,800 items/s sink ceiling caps the current workload.

At ~1,333 items/s with 100 items/chunk, the manager must dispatch about **13.3 chunks/second**. At 1 KiB/item, raw payload traffic is ~**1.3 MiB/second** on the request path, excluding metadata, encoding, replies, and redeliveries. Always test with realistic payloads, especially when items contain long strings or nested object graphs.

A quick estimation formula:

```text
rate_effective ≤ min(
    rate_reader_manager,
    rate_manager_serialization_and_dispatch,
    total_rate_workers,
    rate_broker,
    rate_downstream_sink
)

rate_workers_ideal ≈ worker_count × sustained_rate_per_worker
rate_messages ≈ rate_items / chunk_size
```

Convert every quantity to **the same unit (items/s)** before comparing; broker rates in messages/s must be scaled by message size and items per message. `rate_workers_ideal` holds only approximately when workers do not contend on shared resources. Validate every estimate with load tests; never promise SLAs from formulas alone.

**When to pivot:** if the manager reader benchmarks at only **800 items/s**, single-manager remote chunking cannot reach 1,333 items/s even with 20 workers. When input can be partitioned by key range or file, remote partitioning or query/read optimization is the sounder path.

## 6. Designing the Manager–Worker Boundary

Remote chunking is not just "put the processor behind a queue." Clearly define **ownership of data and state**:

| Component | Owns / responsible for | Risks to control |
| --- | --- | --- |
| Manager reader | Read ordering, reader state, chunk emission | Manager becomes bottleneck; hard reader restart or altered read order |
| Request channel + broker | Delivering chunks to workers per config | Lost messages, redeliveries, backlog, overload, version mismatch |
| Worker processor | Business transformation / enrichment | Thread safety, external data drift, timeouts, shared resources |
| Worker writer | Side effects writing to DB, object storage, or APIs | Duplicate writes, partial commits, cross-chunk conflicts |
| Reply channel | Notifying manager of chunk completion or failure | Slow replies, lost replies, manager restarts, correlation failures |
| JobRepository | `JobExecution`/`StepExecution` state | Metadata does not reflect external side effects |
| Observability & reconciliation | Proving progress and data correctness | Job can report `COMPLETED` with wrong data |

In the common pattern, the reader runs on the manager while processor/writer run on workers. If you want **workers to read directly** by partition ID/range, that is *remote partitioning*, not remote chunking. That distinction governs network traffic volume, load distribution, and restart semantics.

### Message Descriptors and Correlation Information

Spring Batch Integration defines its own internal request/reply message contract; **do not arbitrarily replace the framework's internal payload** with the JSON below. This is purely a *sample business telemetry event* you can emit at monitoring hooks:

```json
{
  "jobExecutionId": 15240,
  "stepName": "remoteProcessingStep",
  "chunkCorrelationId": "15240:remoteProcessingStep:chunk-307",
  "workerId": "worker-04",
  "eventType": "CHUNK_FINISHED",
  "itemCount": 100,
  "attempt": 2,
  "durationMs": 1780,
  "status": "SUCCESS"
}
```

The goal is tracing **which chunk was sent, which worker handled it, retry count, and when the reply arrived**. Correlation IDs must align with your Spring Integration adapter and version; because retries/restarts can change physical message IDs, also carry business keys to reconcile data independently of message IDs. Never log full sensitive payloads just for troubleshooting.

## 7. Failure Semantics: Redelivery, Restart, and Data Correctness

In a distributed system, the sequence of events generally cannot be wrapped into **a single ACID transaction** spanning manager, broker, DB writer, and external APIs. Typical scenario:

1. Manager reads 100 items and sends the chunk to the request channel.
2. Worker receives the chunk, runs processor/writer, and commits to the DB.
3. Before the manager receives or persists the reply, the connection drops or the worker/manager crashes.
4. Depending on recovery policy, the broker/adapter may redeliver the message or the manager may re-dispatch the work.
5. Without an idempotent writer, all 100 items can be written twice even though the first attempt committed.

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as Target DB/API
    M->>B: Chunk 307
    B->>W: Deliver chunk
    W->>D: Write results
    D-->>W: Committed
    Note over W,M: Connection lost before reply is recorded
    B-->>W: May redeliver per policy
    W->>D: Rewrites if lacking idempotency
    W-->>M: Reply / error per integration mechanism
```

**Never assume remote chunking provides exactly-once effects for every writer.** Brokers offer various message-delivery guarantees, yet processing each business item logically once across DBs/APIs is an end-to-end problem. Design and test against your real middleware version and transaction boundaries.

### Idempotency Tied to Business Keys

For DB writes, one option is a unique constraint on the business key paired with deterministic insert/upsert **within the same write transaction**. For external APIs, pass an idempotency key supported by the target system or use an outbox/compensation pattern where appropriate.

Example of a stable key:

```text
settlement:{businessDate}:{transactionId}:{operationType}
```

Avoid using `jobExecutionId` or run-generated message IDs as the sole deduplication key: restarts create a new `JobExecution` and redeliveries can carry new message IDs even though the business operation is identical.

Idempotent *does not mean* silently ignoring every duplicate error. When encountering the same business key with a different payload, enforce conflict/versioning rules and raise alerts instead of silently overwriting valid data.

### Restart and Checkpointing

The manager's `ItemReader` must read deterministically so missing items can be replayed after a failure. Verify that the reader checkpoints cleanly into `ExecutionContext`, read order is deterministic, and source data does not mutate mid-job. When a worker commits before the manager records the reply, the restart path must tolerate chunk replay. When calling non-transactional external APIs, reconcile actual external side effects instead of trusting `BATCH_STEP_EXECUTION` alone.

Never manually edit `ExecutionContext` or `JobRepository` status rows to "skip a stuck chunk"; doing so can turn a recoverable failure into silent data loss.

## 8. Backpressure and Concurrency Limits

If the manager emits 5,000 items/s while workers and the target sink only drain 1,500 items/s, the queue grows by roughly **3,500 items/s equivalent**, before retries. At a chunk size of 100, that accumulates ~35 chunk messages/s. In 10 minutes, backlog hits **~21,000 chunk messages**, or 2.1 million queued items; broker storage and recovery time quickly become operational hazards.

Therefore, enforce in-flight and dispatch limits aligned with infrastructure capacity:

- Cap unacknowledged in-flight chunk requests, with timeouts distinguishing slow tasks from dead workers.
- Tune worker count, prefetch, consumer concurrency, and queue bounds to match real broker/adapter behavior.
- Apply rate limiting/flow control at the manager or workers if the sink enforces a fixed quota.
- Monitor ready messages separately from in-flight/unacked messages; do not treat every unacked message as "unprocessed."
- Configure bounded retries with backoff; route permanent failures to appropriate error handling such as a dead-letter queue.
- Budget DB/API connections; workers must not starve other workloads sharing the pool.

Exact mechanics vary across middleware and Spring Integration wiring. Never infer Spring Batch health from queue depth alone; correlate it with `StepExecution`, request/reply rates, per-chunk duration, and output records.

## 9. Chunk Size, Payloads, and Serialization

In remote chunking, `chunkSize` acts both as the **unit of work distribution** and a primary driver of request size. Too small increases messages/s, ack overhead, and serialization cost. Too large increases per-chunk processing time, failure detection latency, message size, and replay cost.

| Setting | Benefit | Risk |
| --- | --- | --- |
| Small chunk | Fine-grained load distribution, fast failure detection | High message rate, large overhead |
| Large chunk | Fewer messages, amortized overhead | Heavy payloads, higher worker memory, costly redelivery |
| High worker concurrency | Higher throughput if tasks are independent | Exceeds DB/API quotas, contention, retry storms |
| Low worker concurrency | Easier to preserve resource headroom | May miss SLA |
| Schema/version-rich serialization | Easier compatible rolling upgrades | Must verify compatibility and encode/decode overhead |

Measure **actual serialized bytes at p95/p99 chunk sizes**, not just average item size. Test broker max message limits, compression policies, deep object graphs, schema compatibility across rolling deployments, and redaction of sensitive fields in logs.

For huge items (images, documents, binaries, or heavy graphs), you can ship **references to immutable data** instead of full payloads if the application contract allows; note this shifts read cost onto workers and requires managing referenced data lifecycles. When each worker must read its own full data slice, remote partitioning is usually the cleaner model.

## 10. Observability and Production Acceptance Criteria

A single `COMPLETED` run does not prove the architecture is sound. Dashboards should answer three questions: *where is it slow, is the data right, and can it recover?*

| Group | Metrics | Used for |
| --- | --- | --- |
| Manager | `read_rate`, read duration, CPU, memory | Spotting manager reader/serialization bottlenecks |
| Dispatch | Chunks sent/s, bytes/s, pending un-replied chunks | Detecting mismatch between dispatch and completion rates |
| Broker | Ready, in-flight/unacked, redeliveries, DLQ, message age | Distinguishing queue backlog from active worker load |
| Worker | Active workers, duration/chunk, errors/retries, CPU/GC | Measuring scaling efficiency and skew |
| Sink | DB pool pending/active, lock waits, API p95, rate-limits | Identifying target-side throughput caps |
| Spring Batch | `JobExecution`/`StepExecution`, read/write/skip/rollback | Tracking batch lifecycle and error handling |
| Data | Missing/duplicate business keys, checksums/business totals | Proving correctness after runs and restarts |

Set composite alerts—for example, steadily rising backlog with active workers near zero while the job stays `STARTED`, or a sustained drop in reply rate while requests keep flowing. Thresholds should reflect normal chunk duration, cold starts, and actual SLAs.

**Suggested pre-production acceptance suite:**

1. Run single-node baseline and remote chunking on the same input snapshot; reconcile business keys and output values.
2. Measure throughput across 1, 2, 4, 8, and 12 workers and pinpoint where saturation hits (manager, broker, or sink).
3. Kill a worker mid-chunk; verify redelivery/restart causes zero missing or duplicate records.
4. Drop replies after writer commit in a test environment; verify idempotency and recovery handling.
5. Run workers with mixed old/new payload versions simulating a rolling deploy; verify compatibility or clean rejection.
6. Slow down the DB/API or induce brief broker outages; observe backpressure, timeouts, DLQ routing, and recovery.
7. Scale workers down/off to build backlog, then measure broker memory and drain time upon scaling back up.
8. Verify dashboards and runbooks can trace any chunk by correlation ID back to its business records.

Test over **sustained runs** long enough to expose GC pauses, pool exhaustion, database locks, and overlapping retries; short runs on a few hundred clean items rarely represent production.

## 11. Practical Scenario: Evaluating Remote Chunking for Data Enrichment

**Hypothetical context:** job `customerEnrichment` reads 6 million customers from a stable snapshot, enriches records via calculations and an internal API, and writes results to a DB. A single manager reads ~4,000 items/s, whereas processing/writing reaches only 650 items/s on one machine. SLA requires finishing 6 million items in 2 hours (average **834 items/s**).

Preliminary analysis:

- The reader exceeds the SLA target comfortably; **no immediate need to scale reading**.
- Processing and API calls dominate runtime; items are independent per customer ID.
- The API enforces a total quota of 1,500 requests/s and the DB sustains ~1,200 writes/s under test load; the downstream ceiling sits below the reader.
- Items are serializable with small payloads; an HA broker is available with backlog and dead-letter monitoring.
- A unique key on customer ID + enrichment version already exists, and the writer enforces idempotent updates.

**Sound decision:** run a remote chunking proof of concept with a few workers, apply a global API rate limit below quota, measure throughput toward the 834 items/s target, and verify headroom. Add workers only while the bottleneck has not shifted to the API or DB. If the same workload reliably meets SLA in a local step at lower cost, the local choice remains completely valid.

**When facts change:** if the snapshot reader only sustains 450 items/s, or the 6 million customers must be sliced regionally with workers querying local sources, remote partitioning fits better. If enrichment must preserve per-customer change order, enforce ordering/affinity constraints or an alternative aggregation design before enabling concurrent workers.

## 12. Anti-Patterns That Lead to Bad Decisions

**1. "Big data means remote chunking."** Input volume alone does not prove process/write is the bottleneck. Profile the whole pipeline and measure the manager rate.

**2. "More workers is always faster."** Extra workers can overload the sink, raise lock contention, or hit API rate limits. Watch effective throughput and error rates, not just total CPU.

**3. "We have a broker, so no data can be lost or duplicated."** Message delivery and business writes have separate transaction boundaries. Test failures between commit and reply and verify idempotency.

**4. "Manager just needs to read fast; reader state doesn't matter."** Reader checkpoints, ordering, and replayability govern restarts; pin an immutable input snapshot and clear job-identifying rules.

**5. "Send full JPA entities or huge graphs over the queue."** Lazy proxies, sensitive fields, version skew, and large object graphs break serialization and ops. Use small, explicit, versioned DTOs.

**6. "Every worker gets its own StepExecution."** Remote chunking distributes manager-emitted chunks; **remote partitioning** is what distributes worker step executions/partitions. Using the wrong mental model leads to queries missing metadata.

**7. "Just raise the timeout when workers slow down."** Longer timeouts hold requests open longer and inflate backlogs. Investigate CPU, DB, API, redeliveries, concurrency, and message age first.

**8. "Larger chunks amortize overhead, so bigger is always better."** Brokers cap payload sizes; on failure, huge chunks cause slow replays and high memory draw. Choose chunk size using p95/p99 benchmarks and failure policies.

## 13. Architecture Decision Record Template

When your team adopts or rejects remote chunking, capture a brief, verifiable **decision record**:

```markdown
# ADR: Remote chunking for [job-name]

## Goals
- Input volume / deadline:
- Required throughput (items/s), SLA, and correctness criteria:

## Current Evidence
- Reader rate / process rate / write rate:
- CPU, memory, DB pool, API limits, chunk size:
- Can data be partitioned by file/range/key?
- Item independence, ordering, schema, and payload size:

## Options Considered
- Sequential / multi-threaded step:
- Parallel steps:
- Local / remote partitioning:
- Remote chunking:
- Infrastructure cost, complexity, restartability, and risks:

## Decision and Guardrails
- Chosen approach:
- Caps on workers, in-flight chunks, broker, and API/DB quotas:
- Idempotency, retry, DLQ, and restart guarantees:
- Monitoring + runbook + ownership:

## Testing / Acceptance Criteria
- Baseline:
- Load test + fault injection:
- Reconciliation:
- Rollback criteria and triggers to revisit decision:
```

This record reminds operations **why** remote chunking was chosen and **when** to re-evaluate it—such as when input doubles, the reader becomes the bottleneck, or the DB hits limits sooner than projected.

## 14. Practice Exercise: Choosing the Right Strategy

Consider three hypothetical workloads:

| Workload | Reader rate | Current process/write | Target | Input characteristics |
| --- | ---: | ---: | ---: | --- |
| A — Transaction normalization | 4,500 items/s | 700 items/s | 1,200 items/s | Independent items, small DTOs, idempotent sink |
| B — Historical data scan | 500 items/s | 2,500 items/s | 2,000 items/s | Splittable by `businessDate` and ID range |
| C — Payment instruction dispatch | 2,500 items/s | 900 items/s | 1,100 items/s | Target API lacks idempotency and forbids duplicate writes |

Answer:

1. Which workload is a **strong candidate** for remote chunking? Which downstream resources must be measured before piloting?
2. For B, why won't adding remote chunking workers achieve the target throughput? Which architecture is worth testing?
3. For C, despite a fast reader and slow processor, why should retries/redelivery in remote chunking not be enabled before changing the contract?
4. For A, how should you choose initial chunk size and worker count to locate saturation without assuming linear scaling?
5. If a worker finishes writing and the reply is lost, how will you prove there are no duplicate side effects?

**Reference answers:** A is a strong candidate given reader headroom and independent payloads; inspect broker capacity, worker CPU, DB/API quotas, retries, and test stepped worker counts. B is capped by its 500 items/s reader; optimize the query or evaluate partitioning so workers read separate ranges. C needs idempotency keys/constraints or business deduplication plus reconciliation before permitting redelivery. For A, start with a moderate chunk size and a few workers, tracking p95 chunk duration, serialized bytes, backpressure, and throughput at each step. Lost replies must be verified via fault injection, reconciling business keys and target side effects; `BatchStatus.COMPLETED` is not a substitute for that proof.

---

**Decision principle:** use remote chunking when **the manager reads fast enough, process/write work distributes independently across workers, chunk payloads ship cleanly over the network, target resources have spare capacity, and retry/restart safety is proven**. If reading itself needs distribution, prioritize evaluating partitioning; if local scaling already meets the SLA, weigh the extra broker and operational overhead carefully. Every choice in `SPRING_BATCH_SCALING_OPERATIONS` must be backed by measured throughput, failure testing, and data reconciliation.
