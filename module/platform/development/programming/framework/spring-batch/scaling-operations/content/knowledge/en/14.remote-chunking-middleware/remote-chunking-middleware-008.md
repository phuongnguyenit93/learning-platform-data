# Middleware Backlog in Spring Batch Remote Chunking

## Learning Objectives

After this lesson, you will be able to:

- Explain what **backlog** means in remote chunking, where it forms, and why a deep queue does not imply high throughput.
- Distinguish request backlog, messages currently delivered to workers, retry/Dead Letter Queue (DLQ) backlog, and reply backlog returning to the manager.
- Use input rate (`λ`), useful completion rate (`μ`), message size, and wait time to compute backlog growth rate, queue drain time, and storage demand.
- Choose limits on in-flight chunks, consumer count, prefetch, batch/chunk size, timeouts, and backpressure based on real DB, CPU, and broker capacity.
- Design ack, retry, idempotency, and restart handling so redelivered messages do not cause duplicate side effects.
- Build dashboards, alerts, and load tests for Spring Batch Remote Chunking across one or multiple machines.

## 1. Context: The Manager Is Faster Than Workers

In the **SPRING_BATCH_SCALING_OPERATIONS** module, remote chunking scales a processing step by having the **manager** read data and send chunks over middleware while **remote workers** process and write them. The middleware can be a broker like RabbitMQ or Kafka, paired with communication channels configured via Spring Integration.

Suppose the manager reads from the DB at 18,000 items/s. With 100 items per chunk, the manager generates roughly **180 chunk requests/s**. On the worker side, steady combined capacity is only **120 chunks/s** because the writer is I/O-bound. The 60 chunks/s gap accumulates into backlog if the manager keeps emitting unboundedly.

~~~mermaid
flowchart LR
    S["Manager reader"] --> C["Build chunk request"]
    C --> Q["Middleware: request backlog"]
    Q --> W1["Worker 1: process + write"]
    Q --> W2["Worker 2: process + write"]
    Q --> WN["Worker N"]
    W1 --> R["Reply channel / result"]
    W2 --> R
    WN --> R
    R --> M["Manager: track completion"]
    Q -. "Redelivery / retry / DLQ" .-> E["Error handling"]
~~~

**One core distinction:** remote chunking **differs from remote partitioning**. In remote chunking, the manager owns the reader and sends **already-read chunks** to workers; in remote partitioning, the manager sends **data ranges** and workers typically own their own readers. Thus, remote chunking backlog consists primarily of chunk/result messages, not automatically pending partitions.

When a message counts as finished depends on transport configuration, worker transactions, acknowledgements, and replies. The manager **successfully publishing to the broker** does not mean the chunk is durably committed or the entire `StepExecution` is complete.

## 2. What Exactly Makes Up the Backlog?

There are at least four areas to observe:

| Area | Definition | Common misconception |
| --- | --- | --- |
| **Request ready backlog** | Chunk requests in the broker not yet claimed by a worker | Excludes chunks already delivered but not yet acked |
| **In-flight / unacked** | Requests delivered to workers but not yet confirmed per transport semantics | A queue with `ready = 0` can still have many stalled chunks |
| **Retry / delayed / DLQ** | Failed requests awaiting retry or quarantined for operations | DLQ does not mean "processed successfully" |
| **Reply/result backlog** | Results emitted by workers that the manager has not yet received/applied | Writers may have finished while the manager stays unaware, causing timeouts or hangs |

Distinguish **message count** from **business unit count**. One message may hold 100, 1,000, or fewer items in the trailing chunk. `queueDepth = 200` does not equate to exactly `20,000 items` when chunk sizes vary.

A useful high-level view:

~~~text
Outstanding requests ≈
    queued undelivered requests
  + requests in progress / awaiting ack
  + requests in retry / delay
  + requests without a manager-confirmed outcome

Note: groups can overlap in some middleware,
so never sum metrics from dashboards with different semantics
without defining a clear counting set.
~~~

To obtain a count of **distinct outstanding chunks**, the application can track state by `(jobExecutionId, stepExecutionId, chunkSequence)` or a stable correlation key, counting each awaiting chunk once. Never sum raw delivery counts (which include redeliveries) and treat them as new chunks.

### Queue Length Does Not Reflect Full Latency

- Requests may sit in the broker for a long time unclaimed due to missing consumers.
- Workers may fetch/prefetch messages and then block on JDBC connections; the broker ready queue drops while end-to-end latency stays high.
- Workers may commit data while replies are blocked; request backlog looks low while the manager still cannot finish the step.
- Tight retries drive high broker delivery rates while distinct completed business items crawl upward.

Therefore, measure **age of the oldest message**, latency from send to worker completion, and latency from send to manager **result confirmation**, in addition to queue depth.

## 3. Model of Arrival Rate, Service Rate, and Backlog Growth

Let:

- `λ`: rate at which the manager produces **new chunk requests**, in chunks/s.
- `μ`: rate at which workers durably complete **distinct useful chunks**, in chunks/s.
- `B(t)`: number of useful chunks backlogged at time `t` (under a consistent counting definition).
- `Δt`: measurement interval in seconds.

When rates are relatively steady and before factoring in retries:

~~~text
ΔB ≈ (λ − μ) × Δt                 when λ > μ

B(t + Δt) ≈ max(0, B(t) + (λ − μ) × Δt)
~~~

This is an **average** flow model. Real rates fluctuate with chunk size, skewed records, DB locks, and GC pauses. When `λ = μ`, existing backlog **does not drain on its own**; only when `λ < μ` does the system gain net draining capacity.

### Example: 180 chunks/s Arriving, Only 120 chunks/s Completing

Over 5 minutes (`300 s`):

~~~text
λ = 180 chunks/s
μ = 120 chunks/s
Δt = 300 s

Backlog growth = (180 − 120) × 300
               = 18,000 chunks

With an average of 100 items per chunk:
18,000 chunks ≈ 1,800,000 waiting items
~~~

If the manager **stops sending** and workers sustain 120 chunks/s:

~~~text
T_drain = B / μ = 18,000 / 120 = 150 s = 2.5 minutes
~~~

If the manager throttles down to 100 chunks/s:

~~~text
T_drain = B / (μ − λ)
        = 18,000 / (120 − 100)
        = 900 s = 15 minutes
~~~

Conditions for using this drain formula: `μ > λ`, relatively uniform records, and no retry/lock spirals cutting useful throughput. If you keep emitting `λ >= μ`, a finite drain time **does not exist** under this model.

### Using Little's Law in Steady State

In steady state, Little's Law states:

~~~text
L ≈ λ_completed × W

L             = average chunks in a stage
λ_completed   = useful chunk completion rate/s
W             = average time a chunk spends in that stage
~~~

For example, if workers durably complete 120 chunks/s and total queue + processing time in the observed stage averages 8 seconds, average chunks in that stage are about `120 × 8 = 960`. This is an **expected-value model**, not a hard cap or p99 measurement. To size queues and timeouts, observe bursts, latency percentiles, and specific consumer mechanics.

## 4. Backlog Also Consumes Bytes, Disk, and Network

A broker does not store an abstract "chunk count": it transports serialized messages carrying headers, metadata, item payloads, and correlation data.

Let `s` be the average request message size:

~~~text
Payload backlog bytes ≈ B_ready × s

Actual capacity to provision also depends on:
- Broker headers, indexes, metadata, storage/replication
- Retries/delays/DLQ and message copies when routing across queues
- Persistence, compression, page cache, checkpoints/offset logs
- Retention, compaction, disk caps, network quotas
~~~

Example backlog of 18,000 messages averaging **128 KiB** serialized:

~~~text
18,000 × 128 KiB = 2,304,000 KiB
                 = 2,250 MiB
                 ≈ 2.20 GiB payload
~~~

If the broker keeps multiple replicas or retention windows, actual storage cost can be higher; **never apply one fixed multiplier to every middleware**. In Kafka, records reside in partitioned retention logs and "lag" does not simply mean creating a new copy per consumer. In RabbitMQ, ready/unacked counts and persistence have different semantics.

### Chunk Size Is a Three-Way Trade-Off

| Increasing chunk size | What may improve | What may degrade |
| --- | --- | --- |
| Fewer messages for the same items | Fewer publish/ack cycles and header overhead | Larger messages, risking max-size breaches |
| More items per write | Better JDBC batch/commit amortization | Workers hold transactions/locks/memory longer |
| Fewer requests to track | Lower correlation and broker metadata overhead | Retrying a large chunk reprocesses more items |
| Larger batches per worker | Can lift throughput if workers had fixed per-message overhead | Higher skew if one batch holds heavy items; worse tail latency |

Size chunks using **actual p95/p99 payload bytes**, memory budgets, transaction boundaries, and writer performance—not item counts alone. If source rows span from hundreds of bytes to several MB, a 1,000-item chunk can trigger serialization/memory spikes even at low chunks/s.

## 5. Why Does Backlog Grow?

Structured root-cause analysis places blame at the right layer instead of assuming the broker is slow:

| Observation | Primary hypothesis | Data to inspect |
| --- | --- | --- |
| Ready requests climb steadily; worker CPU/DB already high | Manager produces faster than worker capacity | `λ`, `μ`, CPU, DB locks/I/O, writer throughput |
| Ready climbs while workers sit mostly idle | Missing consumers, misrouting, or subscription/partition mismatch | Consumer count, bindings/routing, receive logs |
| Ready low, unacked/in-flight high | Workers pulled messages but process slowly or ACKs fail | Prefetch, thread dumps, pending DB queries, transaction duration |
| Requests stable, reply queue grows | Manager isn't consuming replies or correlation fails | Reply consumer, error handler, unknown correlation keys |
| Retry/DLQ climbing | Poison messages, schema mismatch, downstream outage | Exception classes, retry counts, sanitized payload samples |
| High broker disk/network | Large payloads, retention, replication, or bursts | Message bytes/s, free disk, network, broker alarms |
| Lag growing on only one Kafka partition | Skewed key distribution, stuck consumer, or hot partition | Per-partition lag/throughput, rebalance logs |
| DB pool pending climbs as workers scale | Workers contend for one bounded pool or cursors hold connections | Active/idle/pending counts, connection wait times |
| Useful throughput drops while deliveries/s climb | Retry storm, repeated redeliveries | Unique chunks completed/s, retry rate, DLQ rate |

The cause can also lie in **version/schema configuration**: a new worker cannot deserialize messages sent by an older manager, or replies lose correlation. This shows up as queue growth even while most workers appear "running".

In every case, measure **business completion time from source to target** to avoid optimizing one queue merely by pushing backlog into another.

## 6. RabbitMQ vs. Kafka: Different Metrics

Spring Batch can talk through Spring Integration to different middleware. Measure backlog using each broker's contract rather than collapsing every technology into "queue size".

| Concept | RabbitMQ (queue model) | Kafka (partitioned log model) |
| --- | --- | --- |
| Unclaimed work | `ready` messages in queue | `consumer lag` = delta between log-end offset and committed offset per partition/group (metric-dependent) |
| Delivered but unacked/uncommitted | `unacked` per consumer/channel | Polled records not yet finished/offset-committed; often needs app-level in-flight metrics |
| Scaling consumers | Adding consumers shares load on the same queue | One partition within a consumer group goes to one consumer at a time; scaling parallelism may require more partitions |
| Retries | Nack/requeue, delayed retry via appropriate exchange/queue | Retry topics, backoff, or offset/reprocessing strategies per design |
| DLQ | Configured dead-letter exchange/queue | Application/framework-managed dead-letter topic |
| Storage | Queue/persistence, memory/disk alarms | Append log, retention, replicas, and disk quotas |
| Core alerts | Ready + unacked + oldest age + publish/ack rates | Per-partition lag + record age + consume/commit rates + rebalances |

**Never treat Kafka lag = 0 as proof that all business effects committed.** A misconfigured consumer can commit offsets before the writer commits; lag reads zero while data is lost. Conversely, a worker that commits to the DB before committing offsets can reprocess after a rebalance.

**Never treat RabbitMQ ready = 0 as zero backlog.** A consumer prefetching many messages into unacked and stalling on DB connections drains ready while leaving chunks unfinished.

### Measurement Caveats

- Kafka lag is typically an **offset** delta, not strictly remaining business chunks, and skipped/filtered records still advance offsets.
- Each broker handles retention, retries, and dead-lettering differently; align metrics/semantics with your client and broker version.
- Dashboards summing across all partitions can mask one hot partition; track both sum and max partition lag/age.
- When messages redeliver, separate **fresh requests/s** from **delivery attempts/s** for accurate capacity planning.

## 7. Backpressure: Stopping the Manager from Generating Unbounded Chunks

A fundamental safeguard is capping **outstanding incomplete chunks**, e.g., `maxOutstandingChunks=500`. Once 500 chunks await results, the manager must slow or pause reading and emitting in a way **safely supported** by Spring Batch Integration and the transport.

~~~mermaid
flowchart TD
    R["Manager reader prepares chunk"] --> L{"Outstanding < limit?"}
    L -->|"Yes"| P["Publish chunk request"]
    P --> I["Increment outstanding once per chunk id"]
    I --> W["Worker process + write"]
    W --> A["Result confirmed by manager"]
    A --> D["Decrement outstanding by chunk id, never twice"]
    D --> L
    L -->|"No"| Q["Pause/throttle new requests, monitor queue"]
    Q --> L
~~~

This is a **design diagram**, not an implication that every remote chunking builder exposes a property named `maxOutstandingChunks`. Check the API of your exact Spring Batch Integration version. If implementing custom admission control:

- Bind permits to **chunk identity** and hold them until true completion—never release as soon as the broker accepts the publish.
- Handle timeouts, retries, redeliveries, duplicate replies, and process crashes; avoid negative counts or permanent permit leaks.
- When enforcing quotas across multiple managers/replicas, a single-JVM semaphore **is insufficient**; use a shared coordinator or admission mechanism.
- Avoid holding a reader/manager JDBC transaction open while blocking long on a broker; prevent connection starvation.
- With broker memory/disk limits and publisher confirms, measure blocking/rejection behavior and failure resend policies.

### Distinguishing Control Knobs

| Control knob | What it bounds | What it does NOT solve alone |
| --- | --- | --- |
| Manager outstanding limit | New chunk emission rate and backlog depth | Does not raise writer throughput |
| Worker executor concurrency | Concurrent chunks processed per worker | Does not raise DB/API quotas; too high causes contention |
| RabbitMQ prefetch / in-flight limit | Unacked deliveries buffered per consumer | Does not cap total ready messages in the queue |
| Kafka poll/batch/in-flight controls | Records polled by client, internal queue, ordering | Does not add Kafka partitions or increase DB capacity |
| Broker queue/disk quotas | Middleware resource footprint | Hitting caps blocks/rejects publishes; add upstream backpressure first |
| Chunk size | Messages per item, payload bytes per message | Does not eliminate reprocessing or guarantee higher useful throughput |
| Retry backoff + jitter | Retry storms during downstream outages | Does not turn a poison message into valid data |

Design **admission control** so the manager pauses and resumes cleanly with checkpoints and restarts. Never call `reader.read()` ahead and buffer unbounded unread/untracked items in RAM "waiting for a permit," as a crash will desynchronize checkpoints. Ensure pausing does not corrupt step state.

## 8. Sizing Workers by Bottleneck, Not Queue Depth

Suppose one worker steadily handles `12 chunks/s` under a representative workload. Without contention, `10 workers` might reach roughly `120 chunks/s`. Yet this is an **additive upper bound**—you must check ceilings on the DB, APIs, CPU, memory, broker, and network.

~~~text
R_workers_raw ≈ worker_count × chunks/s/worker

R_sustainable_unique ≤ min(
    R_workers_raw after retry/rework,
    R_DB_writer,
    R_API,
    R_broker,
    R_CPU_memory
)
~~~

If the DB writer already saturates at 120 chunks/s, scaling to 20 workers increases lock waits, pending connections, and rollbacks, driving `R_sustainable_unique` **even lower**. In that case, optimize writer/SQL/indexes, JDBC batching, transactions, and data partitioning before adding consumers.

### Calculating Connection Cost

A worker may use connections for writer transactions, helper queries, JobRepository, or other pools. With remote chunking, the manager reader may hold its own connection while multi-process workers maintain separate pools. Peak business DB connections can be estimated by:

~~~text
C_total_peak ≈
    C_manager_readers
  + Σ(worker_replicas × pool_max_per_replica)
  + C_other_apps
~~~

This is an **upper pool-configuration bound**, not connections constantly open; some pools allocate on demand. Never divide DB max connections naively by worker count if a worker can hold multiple connections or access multiple datasources. Measure active/pending connections and actual DB `max_connections`.

For example, 3 worker pods each with `maximumPoolSize=20` can open up to 60 connections, excluding the manager. If the DB allocates only a 40-session budget to the job, adding pods destabilizes the job even if queue depth temporarily drops.

## 9. Transactions, ACKs, and Reprocessing: Backlog Must Protect Data

Middleware transports chunks; it does not automatically create a shared transaction across **manager reader**, **broker**, and **worker writer**. A failure sequence can look like:

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Middleware
    participant W as Worker
    participant D as Business DB
    M->>Q: Publish chunk K
    Q->>W: Deliver K
    W->>D: Commit result K
    Note over W,Q: Worker crashes / ACK lost after DB commit
    Q->>W: Redeliver K
    W->>D: Attempt to write K again
    D-->>W: UPSERT / deduplicate by business key
    W-->>M: Result with correlation key K
~~~

Exact behavior depends on ack mode, transaction manager, and framework wiring. Designs must tolerate **committed yet unacked/unreplied** states.

### Ack Ordering Is a Trade-Off

- Ack **before** durable business effect: if the worker crashes, the broker treats the chunk as done while the DB lacks the result.
- Ack **after** commit: if the worker crashes right after commit before ack, the chunk may be redelivered.
- Broker transactions or standalone exactly-once features rarely cover JDBC writers without an explicit end-to-end integration protocol.

Aim for **at-least-once delivery + idempotent business effects**, backed by verification/reconciliation. Never claim exactly-once solely because consumers use manual ack.

### Where Should Idempotency Keys Live?

Two layers are usually helpful:

1. **Chunk key**: (`jobExecutionId` or stable logical ID, `stepExecutionId`, `chunkSequence`) identifies duplicate replies, tracks outstanding work, and aids logging. Technical IDs can change on restart, so never use them as the sole business key for cross-attempt deduplication.
2. **Business key**: (`businessDate`, `orderId`, `sourceVersion`) prevents DB/APIs from applying the same effect twice when chunks redeliver, re-batch, or restart.

PostgreSQL example:

~~~sql
CREATE TABLE imported_order (
    business_date DATE NOT NULL,
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (business_date, order_id)
);
~~~

~~~sql
-- Write results by business key without inserting duplicate rows on replay.
-- Older versions must not overwrite newer versions.
INSERT INTO imported_order(
    business_date, order_id, source_version, payload
)
VALUES (:businessDate, :orderId, :sourceVersion, :payload)
ON CONFLICT (business_date, order_id) DO UPDATE
SET source_version = EXCLUDED.source_version,
    payload = EXCLUDED.payload
WHERE imported_order.source_version < EXCLUDED.source_version;
~~~

This SQL illustrates an idempotent **final state assignment** by version; it does not automatically protect triggers, audits, or external API calls fired per invocation. If an input performs additive aggregation (`UPDATE total = total + :delta`), redelivery double-counts; use an operation-keyed ledger or controlled partial-aggregate merging.

### Poison Messages and DLQs

If a message fails deserialization or consistently violates business rules, unbounded retries keep the backlog from ever draining. Configure:

- Separation of transient vs. permanent errors; bounded retries with backoff.
- DLQ/quarantine storing correlation, exception, schema version, and diagnostics sufficient for remediation.
- Alerts when DLQ grows; never silently treat DLQ items as completed chunks.
- A DLQ replay policy: fix data/application first, replay under **the same key**, and inspect prior side effects.
- Protection for sensitive data in DLQ logs/payloads, with bounded retention and strict access control.

A multi-item chunk can contain a single bad item. Skip/retry decisions belong in the **worker's fault-tolerance policy** matching business rules; never blindly drop a whole chunk or skip an item and report clean job success.

## 10. Reply Backlog and Correlation: The Hard-to-Spot Failure

Remote chunking is bidirectional: the manager sends requests and workers must return **results** for the manager to track chunks. Thus you can see:

1. Request queue is nearly empty.
2. Workers wrote data and sent replies.
3. The reply channel is congested or the manager hits deserialization/correlation errors.
4. The manager keeps waiting and eventually times out or marks failure.

Looking only at a request queue dashboard makes it appear "workers finished everything" while `JobExecution` stalls.

Attributes to track per chunk or message:

| Attribute | Role |
| --- | --- |
| `jobExecutionId` / `stepExecutionId` | Links chunk to its execution and step |
| `chunkSequence` or chunk correlation ID | Pairs requests and replies; spots duplicate/unknown replies |
| `createdAt` / `receivedAt` / `finishedAt` | Separates queueing wait, processing, and reply delay |
| `attempt` | Distinguishes initial send vs. redelivery (strictly per contract) |
| `schemaVersion` | Catches manager/worker message format drift |
| `resultStatus` | Success, retryable failure, terminal failure, or partial result per protocol |

Do not assume Spring Batch Integration uses these exact header names natively. These are **logical telemetry/correlation fields**; verify actual layout against your implementation and serializer. When adding custom headers, verify that the broker and Spring Integration preserve them across both request and reply paths.

**Timeout does not mean workers did no work.** Before resending or rerunning after a timeout, inspect target state by business key and follow protocol retry rules so two workers do not write concurrently.

## 11. Capacity Calculation in Java 17

The Java program below uses only the JDK for backlog sizing; it does **not** simulate Spring Batch internals. Rates `λ` and `μ` represent measured/assumed **new chunks and unique completed chunks**, excluding retries:

~~~java
import java.util.Locale;

public final class RemoteChunkBacklogEstimate {

    public static void main(String[] args) {
        double producedChunksPerSecond = 180.0;
        double completedChunksPerSecond = 120.0;
        double burstSeconds = 300.0;
        double averagePayloadKiB = 128.0;
        int averageItemsPerChunk = 100;

        if (producedChunksPerSecond < 0
                || completedChunksPerSecond <= 0
                || burstSeconds < 0
                || averagePayloadKiB < 0
                || averageItemsPerChunk <= 0) {
            throw new IllegalArgumentException("Invalid inputs");
        }

        double backlogChunks = Math.max(0,
                (producedChunksPerSecond - completedChunksPerSecond)
                        * burstSeconds);
        double backlogItems = backlogChunks * averageItemsPerChunk;
        double payloadGiB = backlogChunks * averagePayloadKiB
                / (1024.0 * 1024.0);

        double drainAfterProducerStopsSeconds =
                backlogChunks / completedChunksPerSecond;

        double reducedProducerRate = 100.0;
        double netDrainRate = completedChunksPerSecond - reducedProducerRate;
        double drainWithProducerSeconds = netDrainRate > 0
                ? backlogChunks / netDrainRate
                : Double.POSITIVE_INFINITY;

        System.out.printf(Locale.US,
                "New backlog: %.0f chunks%n", backlogChunks);
        System.out.printf(Locale.US,
                "Queued items (estimated): %.0f%n", backlogItems);
        System.out.printf(Locale.US,
                "Serialized request payload: %.2f GiB%n", payloadGiB);
        System.out.printf(Locale.US,
                "Drain with producer stopped: %.0f seconds%n",
                drainAfterProducerStopsSeconds);
        System.out.printf(Locale.US,
                "Drain with producer at %.0f chunk/s: %.0f seconds%n",
                reducedProducerRate, drainWithProducerSeconds);
    }
}
~~~

Expected output:

~~~text
New backlog: 18000 chunks
Queued items (estimated): 1800000
Serialized request payload: 2.20 GiB
Drain with producer stopped: 150 seconds
Drain with producer at 100 chunk/s: 900 seconds
~~~

This program omits broker metadata/replication/retention, error handling, skew, partial trailing chunks, and worker speed variance. `payloadGiB` estimates **request payload** for backlogged chunks, not exact RabbitMQ or Kafka disk footprint. For production sizing, measure payload size distributions and model representative bursts rather than relying purely on averages.

## 12. Coordination Scenario with Rate Limits and Retries

A safe operational pipeline applies constraints across multiple layers:

~~~text
[Manager reader]
      |
      v
[Limit outstanding chunks and publish rate]
      |
      v
[Request broker: quotas, monitoring, retention]
      |
      v
[Workers: bounded concurrency, bounded prefetch]
      |
      v
[Writer DB/API: transactions + idempotency + rate limits]
      |
      v
[Reply broker and manager correlation]
      |
      v
[Reconciliation + StepExecution completion]
~~~

**There is no "optimal worker count" independent of the backend.** Practical baseline steps:

- Measure worker `chunks/s`, `items/s`, and payload bytes/s with a single worker active.
- Inspect DB connections/locks/CPU, API RPS, broker disk/network, and manager reader throughput.
- Scale workers incrementally while tracking **useful completed chunks** and committed business items, not merely messages received.
- Cap outstanding chunks so backlog never breaches planned SLAs, retention, or capacity.
- Stop scaling workers as soon as throughput plateaus or retries/latency worsen.

### Failure Sequences to Handle

| Event | Backlog impact | Expected behavior |
| --- | --- | --- |
| Workers temporarily slow due to DB locks | Ready/in-flight/age climb | Apply backpressure, inspect DB locks, throttle concurrency if needed |
| Broker disk alarm | Publishes block/reject per contract | Lose zero chunks; throttle, log, and perform controlled publish retries |
| Worker commits then ack fails | Message may redeliver | Idempotent writer, duplicate-safe reply/correlation |
| Manager restart | In-memory outstanding/correlation state may vanish | Recover from metadata/protocol, reconcile results |
| New worker version cannot read old schema | Retries/DLQ climb | Versioned message schemas, backward-compatible rolling upgrades |
| Reply queue backlog | Manager waits long even though writers finished | Inspect reply consumer/routing and timeouts; stop emitting unbounded chunks |
| Poison message | Retries/DLQ climb, workers tied up | Bounded retries, quarantine, fix and deliberately replay |

## 13. Monitoring and Backlog SLOs

A dashboard must combine **middleware metrics**, **worker metrics**, and **Spring Batch business metrics**:

| Metric (logical name) | Meaning / usage |
| --- | --- |
| `remote_chunk_requests_published_total` | Total newly published requests; separate retries |
| `remote_chunk_requests_completed_total` | **Distinct** chunks durably completed |
| `request_ready_messages` | Requests waiting to be delivered |
| `request_unacked_or_inflight` | Requests delivered but not yet completed/acked |
| `request_oldest_age_seconds` | Age of oldest unprocessed request |
| `reply_backlog_messages` | Replies awaiting manager consumption |
| `chunk_end_to_end_latency_seconds` (p50/p95/p99) | From publish to manager result confirmation |
| `worker_chunk_processing_seconds` | Processor/writer duration on workers |
| `redelivery_attempts_total` / `retry_attempts_total` | Retry amplification factor |
| `dlq_messages_total` | Terminal failed chunks requiring action |
| `worker_active_tasks` / `worker_queue_depth` | Whether workers are genuinely busy or blocked |
| `jdbc_connections_pending` / `db_lock_wait` | Isolates DB bottlenecks |
| `batch_job_duration_seconds` / `step_status` | Links queue backlog to job SLAs |

These are **suggested instrumentation names**; Spring Batch, RabbitMQ/Kafka, and Micrometer do not automatically emit all of them verbatim. Use the native names/units of your deployed middleware, map them onto dashboards, and avoid unbounded-cardinality labels like `orderId` or `chunkId` per time series.

### Alerts Should Combine Rate and Age

Starter alert rules (calibrate via load testing):

1. `λ > μ` continuously for 3–5 minutes with positive backlog growth: instability risk.
2. Oldest request age > expected wait time or chunk SLA.
3. Reply backlog rises while request backlog falls: suspect return-path congestion.
4. Sudden spike in retry/redelivery rate or actionable items entering DLQ.
5. Broker disk/memory or pending DB pool approaching resource limits.
6. Projected **backlog drain time** exceeds remaining time before job deadline.

For instance, with 10 minutes left before SLA and 18,000 chunks queued at `μ_unique=120/s`, ideal drain with the manager paused is 150 seconds. If the manager continues emitting 100 chunks/s, drain stretches to 900 seconds—**missing the 10-minute deadline**. Drain-time alerts are usually far more actionable than static queue-depth thresholds.

## 14. Production Backlog Runbook

When a queue grows abnormally, resist the reflex to "immediately add consumers." Follow this sequence:

1. **Scope the problem:** is backlog in request ready, in-flight, retry/DLQ, or replies? Pin down the exact job/business window and middleware.
2. **Check rates:** measure `λ_new`, `μ_unique`, retry attempts, and oldest age; determine whether backlog is still growing.
3. **Check health:** are workers receiving messages? Inspect DB pools, locks, CPU, memory, API throttling, and broker disk/network.
4. **Throttle the source if needed:** engage backpressure or pause admission safely to stop further queue buildup.
5. **Scale workers cautiously only when backend has headroom:** watch useful throughput, pending connections, lock waits, and p95 latency after changes.
6. **Handle permanent errors:** classify poison messages, cap retries, isolate DLQ items, and establish a safe replay process.
7. **Inspect replies/correlation:** workers may have committed while the manager hasn't confirmed; reconcile outputs before rerunning.
8. **Recover the job via metadata:** confirm old workers have stopped writing, keep business keys/partition state stable, and restart the same `JobInstance` when appropriate.
9. **Reconcile outputs:** verify unique keys, counts/checksums, missing/duplicate side effects, and required events—never judge purely by queues hitting 0.
10. **Root-cause review:** adjust quotas, worker/chunk sizes, SQL/indexes, retry policies, retention, and alerts.

Never purge a queue or DLQ to "clear" backlog before knowing which messages committed and which did not; doing so can silently lose business work. Likewise, manually deleting `BATCH_*` metadata tables to unblock a job breaks restart integrity.

## 15. Pre-Production Backlog Tests

### Scenario A — Producer Outpaces Consumers

Have the manager emit `180 chunks/s` for 5 minutes while pinning worker capacity near `120 chunks/s`. Verify:

- Backlog grows near 18,000 chunks assuming zero message loss and steady rates.
- Queue age, disk/network, and manager memory stay within controlled limits.
- When the manager slows or stops, the backlog drains cleanly and all business results are complete.

### Scenario B — Workers Pull Messages Then Stall

Let workers prefetch/receive chunks, then inject DB lock or connection acquisition delays. Verify ready queue may appear low while unacked/in-flight/age spike. Does adding more consumers worsen DB contention?

### Scenario C — Commit Succeeds, Reply/ACK Lost

After workers commit to the DB, simulate a lost ACK or reply. Let transport redeliver naturally, verifying business keys suffer zero duplicate writes and the manager eventually receives valid state. If the framework does not handle this automatically, add an explicit recovery protocol.

### Scenario D — Poison Messages

Inject a chunk containing one schema-invalid or permanently failing item. Verify retries are bounded, the DLQ receives full metadata, and the job is never marked successful while mandatory items remain unprocessed.

### Scenario E — Manager Restart / Worker Scaling

Kill the manager with many outstanding chunks, then restart per Spring Batch policy. Simultaneously scale workers from 4 to 8 and measure DB pools/locks. Verify old/committed chunks produce zero duplicates and post-recovery correlation works.

### Scenario F — Broker Backpressure

Enforce disk/quota limits or simulate publish rejections. Verify the manager detects errors, never silently drops read items, avoids unbounded connection/heap retention, and resumes cleanly from valid state.

### Scenario G — Comparing Chunk Sizes

Run the same snapshot with chunk sizes 50, 100, and 500; measure:

| Factor | What to observe |
| --- | --- |
| Messages/s | Drops with larger chunks at constant item throughput |
| Payload p95/p99 | Approaches or exceeds broker max message size / heap? |
| Transaction/commit latency | Do large chunks hold locks too long? |
| Retry amplification | How many items reprocess on one failed chunk? |
| End-to-end duration | Does useful item throughput rise, or only publish speed? |
| Worker skew | Does one worker stall on a heavy chunk while others sit idle? |

Always reconcile **exact output business key sets** across configurations before concluding which is faster.

## 16. Choosing a Scaling Model When Backlog Is Large

| Signal | Reasonable approach | Conditions |
| --- | --- | --- |
| Manager reader is bottleneck, workers idle | Optimize reader/SQL; consider remote partitioning if data splits cleanly | Clean, non-overlapping partitions; workers read their own slice |
| Worker CPU is bottleneck, DB has headroom | Add bounded worker pods/concurrency | Stateless/thread-safe processor; verify total CPU and memory |
| Worker DB writer hit its ceiling | Optimize batch writes/indexes/transactions, reduce locks | More workers will not increase DB throughput |
| Broker disk/network strained | Shrink payloads, tune chunk size, apply backpressure, expand broker capacity | Honor retention/replication and SLAs |
| Manager reply path congested | Tune reply channel, correlation/handlers, and outstanding limits | Ensure committed results are never lost |
| Backlog mostly retry/DLQ | Fix root error causes, backoff, targeted replay | Idempotent side effects and reconciliation |
| Multiple jobs sharing middleware/DB | Admission control, fair quotas, avoid unnecessary job overlaps | Prevent one job from starving shared capacity |

If business throughput has hit the **DB writer ceiling**, remote chunking only relocates compute—it does not fix the DB. If the manager reader is saturated, remote partitioning can distribute reads **when the source and partitioning scheme allow**. Decisions must rest on the critical path, transactions/restarts, and real capacity—not queued message count alone.

## 17. Self-Assessment Exercise

A remote chunking pipeline has:

- Chunk size = 200 items, average request payload 64 KiB.
- Manager emits 75 chunks/s for 10 minutes.
- Workers collectively commit 50 chunks/s successfully.
- Afterward, the manager slows to 40 chunks/s while worker capacity remains unchanged.
- The broker enforces a 1 GiB limit for queued payloads, **excluding metadata/replication**.

**Questions:**

1. After 10 minutes, by how many chunks and roughly how many items has the backlog grown?
2. Roughly how many MiB is the backlog payload?
3. When the manager slows to 40 chunks/s, how long does ideal backlog draining take?
4. If 5% of chunks are reprocessed, how must throughput measurement change?
5. If the request queue hits 0 while the reply queue is still growing, can you declare the job complete?

**Solution hints:**

~~~text
ΔB = (75 − 50) × (10 × 60)
   = 15,000 chunks

Items in backlog ≈ 15,000 × 200 = 3,000,000 items

Payload ≈ 15,000 × 64 KiB
        = 960,000 KiB
        = 937.5 MiB

Net drain = 50 − 40 = 10 chunks/s
T_drain = 15,000 / 10 = 1,500 s = 25 minutes
~~~

A 937.5 MiB payload before disk overhead, retention, and replication sits **dangerously close to the 1 GiB budget** and carries high risk. Question 4: measure `μ_unique` separately from delivery attempts—never use raw receive rate as unique success. Question 5: no; verify the manager consumed valid replies, the step/job reached the proper status, and business outputs reconcile.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): scaling concepts and remote chunking/partitioning.
- [Spring Batch Reference – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): connecting manager/worker over middleware; verify APIs for your version.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): message channels, handlers, and middleware adapters.
- [RabbitMQ – Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): bounding unacked delivered messages.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue semantics, limits, and operations.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/): consumer groups, offsets, partitions, and delivery semantics.

## Key Takeaways

**Middleware backlog in remote chunking is the gap between manager-generated work and worker completion capacity, appearing across multiple states—not just ready queue depth.** Measure requests, in-flight, retry/DLQ, replies, message age, and throughput of **distinct committed business chunks**. Use `λ − μ` to estimate backlog growth; when `μ > λ`, ideal drain time is `B/(μ − λ)`. Account for bytes and DB/API/broker ceilings, then apply backpressure before queues overflow. Protect every retry, redelivery, and restart with idempotent business keys, reliable correlation, and output reconciliation; only then does adding workers scale Spring Batch safely.
