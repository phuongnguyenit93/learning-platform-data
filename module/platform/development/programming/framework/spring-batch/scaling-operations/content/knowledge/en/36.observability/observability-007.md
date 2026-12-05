# Unresponsive Worker Alerts in Spring Batch: Accurate Detection, Avoiding False Positives, and Safe Recovery

A batch job is running 24 remote partitions across multiple JVMs. The dashboard shows the manager has received no result for `partition-17` for 8 minutes. The worker process is still alive and its pod is `Ready`, yet `StepExecution.LAST_UPDATED` is stale. Did the worker die, is it processing a long chunk, stuck in an HTTP call, waiting for a JDBC connection, or did it send a reply that the broker failed to deliver to the manager? Treating all of these as “unresponsive worker” and blindly re-dispatching the partition can cause **two workers to produce concurrent side effects on the same business key**.

**Unresponsive worker alerting** means designing the signals, thresholds, alerts, and runbook procedures for when a worker or assigned unit of work **shows no progress or response per contract within its allowed time window**. Signals must separate *process alive*, *worker ready to accept work*, *work actually progressing*, and *manager recording the result*. Only after classifying the failure properly can you choose alerting, backpressure, fencing, or restart.

This lesson belongs to the **Observability** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Its scope spans multi-threaded steps, parallel steps, local partitioning, remote partitioning, remote chunking, `JobRepository`, brokers, JDBC/HTTP pools, retry/restart, and distributed processing systems. The goal is to detect slow or lost workers early enough to protect **batch SLAs and committed throughput**, without sacrificing **thread safety, checkpoints, idempotency, or data correctness**.

**Core principle:** *Not receiving a reply does not mean the worker died; a missing heartbeat does not prove side effects never committed; stale metadata timestamps alone do not prove a step is hung.*

## 1. Defining “Unresponsive” at Each Layer

| Observation layer | Question | Signals to collect | What cannot be concluded yet |
| --- | --- | --- | --- |
| **Process liveness** | Is the JVM/worker process still running? | Runtime health, process heartbeat, pod status | That the job is making item progress |
| **Worker readiness** | Can the worker accept new work? | Consumer connected, executor slots, pool health, schema version | That the active request will finish on time |
| **Work progress** | Is the partition/chunk advancing toward a checkpoint? | Chunks committed, items committed, progress events | That the reply reached the manager |
| **Delivery/ACK** | Did the broker deliver/ACK the message? | Queue age, unacked count, delivery attempts, offsets | That the business writer committed |
| **Manager acknowledgment** | Did the manager receive and process the result? | Correlation ID, reply age, `StepExecution` aggregation | That the worker didn't write if the reply was lost |
| **Business outcome** | Is the output data durable? | Operation key/unique ledger, reconciliation | That `JobRepository` updated checkpoints synchronously |

Accurate alerts usually combine multiple signals. For instance, **a fresh heartbeat with stagnant progress** points to I/O blocking rather than node death. **Committed progress with an overdue reply** points toward the broker or reply channel.

## 2. Why a Single Timeout Threshold Is Dangerous

A worker may handle:

- A 50-item chunk calling a 100 ms P95 API sequentially per item.
- A 500-item chunk encountering retries and taking several minutes.
- A 30 GB file with a long but valid checksum step.
- A transaction waiting on a DB lock or JDBC pool acquisition.
- A partition estimated at 5 minutes that hits data skew up to 25 minutes.
- A finished chunk whose reply was lost due to broker/reply-consumer failure.

Setting `workerTimeout=60s` everywhere triggers false positives on most large jobs. Setting 60 minutes everywhere lets a worker that died at minute 2 blow past the batch window.

Separate at least:

\[
T_{\mathrm{heartbeat}}\quad
T_{\mathrm{progress}}\quad
T_{\mathrm{reply}}\quad
T_{\mathrm{jobDeadline}}
\]

Each has a distinct meaning. An independent process heartbeat may fire every 15 seconds; a valid chunk may take 5 minutes; replies must be evaluated against request/operation correlation and their own SLA. **Never multiply a heartbeat interval and use it as a chunk timeout**.

## 3. “Unresponsive Worker” Across Scaling Models

| Model | Actual worker | What is the “response” to observe? |
| --- | --- | --- |
| **Multi-threaded step** | Chunk threads inside one JVM/`StepExecution` | Chunk progress, executor queue, thread health; no reply message required |
| **Parallel steps** | Concurrent flows/steps | Step status, dependency joins, phase latency |
| **Local partitioning** | `TaskExecutor` running partition steps | Partition `StepExecution` outcome, futures/handler, executor queue |
| **Remote partitioning** | Worker JVM receiving partition requests | Partition `StepExecution` in shared `JobRepository`; reply/aggregation per partition handler |
| **Remote chunking** | Worker receiving `ChunkRequest`, processing/writing, sending `ChunkResponse` | Request–reply correlation, in-flight chunks, and manager checkpoint |
| **Custom broker workers** | Consumers/handlers per custom contract | ACK, reply, transaction, or status API per implementation |

**Remote partitioning does not require a `ChunkResponse` per chunk.** In the standard model, the partition's `StepExecution` is the primary unit of observation; the manager awaits replies or polls the repository depending on the handler/polling strategy.

**Remote chunking does not automatically create a worker `StepExecution` per message.** The manager normally owns the reader/logical step and waits for replies. Relying solely on `StepExecution.LAST_UPDATED` can miss workers that stopped processing requests.

## 4. Signal Architecture: Heartbeat, Progress, Reply, and Outcome

```mermaid
flowchart LR
    M["Manager / JobLauncher"] --> B["Broker request / reply"]
    B --> W1["Worker JVM A"]
    B --> W2["Worker JVM B"]
    W1 --> D["Business DB / API"]
    W2 --> D
    W1 --> JR["JobRepository (if topology uses it)"]
    W2 --> JR
    W1 -.->|Process heartbeat| H["Worker signal registry"]
    W2 -.->|Progress events| H
    B -.->|Queue age / unacked| O["Observability aggregator"]
    M -.->|Expected replies / pending partitions| O
    JR -.->|Execution status| O
    H --> O
    D -.->|Committed operations| O
    O --> A["Alert rules + on-call"]
```

Small systems do not necessarily need a separate heartbeat database table; a telemetry backend, Kubernetes events, or app-level progress gauges can work. However, **the signal source must remain independent of the conclusion**: if you rely solely on a metrics exporter embedded in a crashed process, the series vanishes and `value > threshold` alerts never fire.

Separate:

1. **Worker signal emitter**: emits heartbeats and progress events with proper correlation/ownership.
2. **Manager tracker**: records dispatch time, request ID, deadline, and reply state.
3. **Independent observer**: knows how many workers/operations are *expected* and when they were last seen.
4. **Business reconciliation**: verifies side effects whenever a timeout occurs.

## 5. Classifying Failure Modes Before Setting Alerts

| Failure mode | Heartbeat | Progress | Reply | Accompanying symptoms |
| --- | --- | --- | --- | --- |
| JVM crash/OOM | Lost | Stopped | Missing | Pod restarts, process exit |
| Network partition worker → manager | May still arrive via another path | May continue | Missing | Broker/reply connectivity errors |
| Worker stuck on API | Present | Frozen | Absent | HTTP P99, timeouts, rising in-flight count |
| JDBC pool exhausted | Present | Slow/stalled | Delayed | Rising Hikari pending/acquire wait |
| DB lock wait | Present | Slow/stalled | Delayed | SQL waits, long transactions |
| Input data skew | Present | Slow progress | Delayed | One partition has far more items |
| Broker backlog | Present on other workers | Not started | Missing | Queue age, consumer lag |
| Broken reply routing | Present | May be finished | Missing | DLQ, unroutable replies, manager lag |
| Manager crash | Workers may stay alive | May continue | Nobody consuming | Manager process/repository state |
| Metrics exporter failure | No heartbeat visible | May keep running | May be normal | Monitoring target down / telemetry errors |

**Never turn every failure into “auto-restart the worker.”** If the old worker can still write, restarting spawns concurrent processing. Verify ownership, fencing, and idempotency first.

## 6. `StepExecution` Status and `LAST_UPDATED` Are Not Heartbeats

With a JDBC `JobRepository`, `BATCH_STEP_EXECUTION` stores `START_TIME`, `END_TIME`, `LAST_UPDATED`, status, and counters. These serve batch lifecycle and checkpointing, not a fixed-interval heartbeat protocol.

- `LAST_UPDATED` updates when the repository persists metadata along lifecycle/chunk boundaries; **there is no promise it updates every 5 seconds**.
- A huge chunk, slow HTTP call, or long listener can hold a `StepExecution` open without checkpointing.
- A worker can die abruptly, leaving `StepExecution` in `STARTED` with `END_TIME IS NULL`.
- A worker can stay alive while network-partitioned from the metadata database.
- `JobRepository` and the business DB may commit in separate transactions; a stale `StepExecution` **does not prove no business side effect occurred**.

Consequently, alerting simply on `NOW() - LAST_UPDATED > 60 seconds` produces false positives on slow partitions and false negatives when another path touches metadata while the task is genuinely hung.

## 7. Distinguishing Heartbeats from Real Progress Signals

A **process heartbeat** answers “has the worker's signaling path been alive recently?” A scheduled thread can emit heartbeats even when worker processing threads are deadlocked.

A **progress event** answers “how much more work actually completed?” Prefer trustworthy milestones such as:

- `afterChunk` upon chunk completion per lifecycle, typically after the chunk transaction commits.
- Partition `StepExecution` completion with an appropriate status.
- Business writer operations committed with an operation key.
- Worker sending `ChunkResponse`, though that does not mean the manager received it yet.
- Manager updating checkpoints/correlation after receiving a reply.

Interpretation table:

| Heartbeat | Progress | Likely situation |
| --- | --- | --- |
| Fresh | Fresh | Worker appears healthy and advancing |
| Fresh | Stale | Slow chunk, blocked I/O, deadlock, starvation, or unassigned |
| Stale | Stale | Worker dead, network cut, telemetry down, or heartbeat scheduler stuck |
| Stale | Fresh | Heartbeat path broken or progress arriving on another channel |
| Fresh | No active work | Worker normally idle; **do not alert as stuck** |

**Never treat a heartbeat from a background thread as proof that transactions are committing.** When no work is in flight, zero progress is normal.

## 8. Modeling Expected, Assigned, and In-Flight State

A monitor claiming “worker made no progress” is meaningful only if it knows **what the worker is expected to be doing**.

Model these minimum fields:

| Field | Scope | Meaning |
| --- | --- | --- |
| `worker_instance_id` | Process/Pod | Locate specific logs/processes; may change on restart |
| `worker_generation/lease_epoch` | Ownership | Distinguish old vs. new owner of work |
| `business_run_key` | Logical run | Immutable business date/version across retries |
| `job_execution_id` | Spring Batch run | Join metadata with instance during incidents |
| `step_execution_id` / `partition_name` | Remote partitioning | Identify which worker holds which partition |
| `chunk_correlation_id` | Remote chunking | Match requests, deliveries, and replies |
| `assigned_at/received_at` | Manager/broker | Track queueing and admission |
| `last_heartbeat_at` | Monitor registry | Last time observer **received** a heartbeat |
| `last_progress_at` | Worker/monitor | Real checkpoint/progress timestamp |
| `deadline_at` | Manager/operation | Workload-appropriate threshold |
| `state` | Coordinator | `ASSIGNED`/`RUNNING`/`COMPLETED`/`UNKNOWN`/`RECOVERY` |

This structure is **custom monitoring state**, not built-in Spring Batch fields. Never stuff heartbeats or temporary in-flight maps into `ExecutionContext` and update `JobRepository` every few seconds: doing so bottlenecks the metadata DB and triggers optimistic locking races.

## 9. Workload-Based Timeout Analysis Instead of Guessing from CPU

Suppose a chunk has `C=200` items, and the processor makes a synchronous API call per item with a 120 ms P95. Using 120 ms for every item gives a naive estimate:

\[
T_{\mathrm{chunk,rough}}\approx C\times0.12
=24\text{ seconds}
\]

Yet this is **not the P95 of the whole chunk**: percentiles do not sum linearly, and reader/writer/commit/retry/queue times also add up. Real chunks can run several times longer during HTTP 429 backoffs or single outlier items.

To choose timeouts:

1. Measure **chunk wall-clock** histograms in a representative benchmark.
2. Separate *queue wait before processing* from *processing after start*.
3. Measure `P95/P99/P99.9` chunk durations per workload/partition class.
4. Add a bounded budget for retries/backoff/network jitter and degraded mode within the business SLA.
5. Distinguish a worker missing heartbeats from one running a legitimately slow chunk.
6. Set escalation points relative to the job deadline, not just chunk timeouts.

A default like `T_{\mathrm{progress}}=3\times P99(chunk)` can serve as an **experimental starting point** when enough samples exist, not a universal law; calibrate against false-alarm risk and real tail/outage behavior.

## 10. Formula for Alert Detection Latency

Suppose process heartbeats emit every `h` seconds, the observer evaluates every `e` seconds, and the alert rule requires `f` seconds (Prometheus `for`). With stale threshold `d` seconds, detection time is roughly:

\[
T_{\mathrm{detect}}\approx d+e+f+T_{\mathrm{notification}}
\]

Actual time also depends on when the worker died between heartbeats, scrape intervals, no-data semantics, and Alertmanager grouping. This is an **approximate budget**, not a hard upper bound.

For example, with a 15-second heartbeat, 60-second stale threshold, 15-second evaluation, and `for: 2m`:

- A genuinely dead worker may alert after **more than 3 minutes**, plus notification delivery lag.
- Effective detection time is no longer “60 seconds” even though the threshold is 60 seconds.
- Packet loss triggers false positives if the threshold is tighter than normal jitter/bursts.
- With a 5-minute RTO, you must also budget diagnosis, fencing, and restart after the alert fires.

**Alerting SLO:** define *time to detect* and *time to safe recovery* separately; a fast alert that still requires lengthy manual reconciliation can miss the batch window.

## 11. Clock Skew and Where Heartbeat Timestamps Are Recorded

Comparing `workerClock.now()` against `managerClock.now()` breaks if two machines drift. Across multiple JVMs, prefer **server-side receipt timestamps** at the observer/registry:

- Worker includes `sent_at` for tracing.
- Observer receives it and records `last_seen_at` using the **observer/DB clock**.
- Delay = `observerNow - last_seen_at` on the same clock source.
- For intra-JVM elapsed time, use `System.nanoTime()`; never send it to another JVM for subtraction.
- Monitor NTP drift/clock sync, telemetry ingestion lag, and exporter freshness.

If a reporter pushes heartbeats through a broker and the observer lags by 2 minutes, a fresh `received_at` makes a worker look healthy even though the heartbeat sat queued for ages. Capture **event age, broker lag, and producer timestamps** (accounting for clock skew) or cap message age; never rely on a single field.

## 12. Designing a Heartbeat Channel Without Adding a Failure Point

A well-designed reporter should:

- Run periodically on a thread independent of chunk worker threads when possible, while never claiming a live thread proves job progress.
- Use short outbound timeouts, bounded buffers/queues, and never fail writers because the telemetry sink is unavailable.
- Emit worker identity, role, revision, active work count, optional lease epoch, and latest progress summary.
- Never include raw `ExecutionContext`, credentials, or item payloads.
- Send active `StepExecution`/chunk IDs only through access-controlled structured events/logs.
- Perform aggregation in the observer rather than creating a Prometheus time series per item/chunk.
- Emit a separate signal for **monitoring pipeline down**; never blame telemetry failures on dead workers.
- Clean up/TTL registry entries on graceful shutdown and distinguish `DRAINING` from lost connectivity.

Updating `JobRepository` metadata on every heartbeat easily causes lock contention across hundreds of workers; **heartbeat registries/telemetry need their own capacity plan**, off Spring Batch's transaction/checkpoint path.

## 13. Java: Independent Worker Process Heartbeat and Progress Counter

Spring Boot 3 / Java 17 example defining custom telemetry. It does not mutate `JobRepository` or invoke Spring Batch APIs outside lifecycle callbacks.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicLong;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

record WorkerHeartbeat(
        String instanceId,
        Instant emittedAt,
        long committedChunks,
        long lastChunkCommittedEpochMillis) {}

interface WorkerTelemetrySink {
    void publish(WorkerHeartbeat signal);
}

@Component
public final class WorkerSignalEmitter {

    private static final Logger log =
            LoggerFactory.getLogger(WorkerSignalEmitter.class);

    private final WorkerTelemetrySink sink;
    private final Clock clock;

    // ID changes on JVM restart: used for log lookup, not as a business key.
    private final String instanceId = UUID.randomUUID().toString();
    private final AtomicLong committedChunks = new AtomicLong();
    private final AtomicLong lastCommittedAtMillis = new AtomicLong();

    public WorkerSignalEmitter(WorkerTelemetrySink sink, Clock clock) {
        this.sink = sink;
        this.clock = clock;
    }

    public void recordCommittedChunk() {
        committedChunks.incrementAndGet();
        lastCommittedAtMillis.set(clock.millis());
    }

    @Scheduled(fixedDelay = 15_000)
    public void publishHeartbeat() {
        try {
            sink.publish(new WorkerHeartbeat(
                    instanceId,
                    clock.instant(),
                    committedChunks.get(),
                    lastCommittedAtMillis.get()));
        } catch (RuntimeException ex) {
            log.warn("Worker heartbeat publish failed", ex);
        }
    }
}
```

External configuration requirements: enable `@EnableScheduling`; provide a `Clock.systemUTC()` bean and a `WorkerTelemetrySink` implementation with **timeouts and bounded resources**. Process IDs belong only in logs/registries, never as unbounded tags across thousands of workers.

This is a **process heartbeat**, not proof that main processing threads are advancing. `lastChunkCommittedEpochMillis=0` simply means no chunk has been recorded since the reporter started; do not interpret it as stuck before work is assigned.

When the sink fails, the reporter logs a warning and the job keeps running; monitoring must alert separately on sink pipeline failures. Avoid flooding logs with full exception stack traces every 15 seconds during a prolonged telemetry outage (rate-limited logging is preferable in production).

## 14. Java: Emitting Progress After a Completed Chunk

For chunk-oriented steps, hook into `afterChunk`. In Spring Batch, this callback runs around chunk completion, typically after the chunk transaction commits; it does not guarantee side effects in **separate-transaction systems** committed atomically with metadata.

```java
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.scope.context.ChunkContext;
import org.springframework.stereotype.Component;

@Component
public final class CommittedChunkSignalListener implements ChunkListener {

    private final WorkerSignalEmitter signals;

    public CommittedChunkSignalListener(WorkerSignalEmitter signals) {
        this.signals = signals;
    }

    @Override
    public void afterChunk(ChunkContext context) {
        // Only update local/telemetry counters; never modify StepExecution
        // or ExecutionContext from a heartbeat thread.
        signals.recordCommittedChunk();
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        // Emit failure signal to telemetry if needed; never mark progress.
    }
}
```

Register the listener on the **actual worker step that executes**, e.g., `.listener(committedChunkSignalListener)` in `StepBuilder`. Test callbacks against rollbacks, retries, skips, multi-threaded chunks, and remote workers.

**Never use `ItemWriteListener.afterWrite` as a “committed” signal if the listener can run before commit**. With external HTTP/DB calls in separate transactions, even `afterChunk` must be paired with a business operation ledger/idempotency check for final data verification.

This reporter uses `AtomicLong` so multiple chunk threads can update it safely. To alert **per partition**, maintain a progress registry keyed by logical partition/correlation with TTL and batch windows; never rely solely on a JVM-wide counter, where active partitions can mask a stalled partition.

## 15. Monitoring Partition Workers in Remote Partitioning

The manager typically creates multiple `StepExecution`s, dispatches them via a partition handler, and awaits processing/aggregation. Measure:

1. Total partitions `CREATED/ASSIGNED/STARTED/COMPLETED/FAILED/UNKNOWN` from the **manager's observed state**.
2. `assignment age` from dispatch until worker pickup.
3. `execution elapsed/progress age` of running partitions.
4. Worker owner/epoch, application version, and independent heartbeat.
5. `JobRepository` update latency, shared metadata DB connections, and lock contention.
6. Time the manager spends waiting to aggregate/receive replies after workers finish.
7. Committed item throughput per partition and data skew.

If the manager polls `JobRepository` instead of receiving immediate replies, **never create a “missing reply” alert for a message the protocol does not send**. Monitor `StepExecution` in the repository alongside worker health and handler-specific completion status.

**Never blindly re-dispatch a partition just because `StepExecution.STARTED` exceeds 5 minutes.** The partition may be legitimately slow or the old worker may still be committing. When transferring ownership, enforce fencing on the write path or keep writers idempotent.

## 16. Monitoring `ChunkRequest`/`ChunkResponse` in Remote Chunking

Remote chunking typically follows this sequence:

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager / Reader
    participant Q as Broker
    participant W as Worker
    participant D as Business DB / API
    M->>Q: ChunkRequest (correlation ID)
    Note over Q: Request may wait in queue/prefetch
    Q-->>W: Deliver request
    W->>D: Process + write chunk
    D-->>W: Commit / outcome
    W->>Q: ChunkResponse (per integration)
    Q-->>M: Reply reaches manager
    M->>M: Match correlation, advance checkpoint
```

Measure independent clocks:

| Timer | Start–end | Likely bottleneck |
| --- | --- | --- |
| `dispatch-to-deliver` | Manager send → worker receive | Broker lag, unavailable consumers |
| `deliver-to-worker-finish` | Worker receive → commit/response | API/JDBC/CPU/locks/GC |
| `worker-finish-to-reply` | Worker finished → manager receives | Reply channel, routing, manager consumer |
| `in-flight age` | Manager dispatch → correlated reply | Whole pipeline; does not isolate cause |
| `commit-to-checkpoint` | Business commit → durable manager state | Transaction/metadata outage, lost reply |

**Never assume ACK equals business commit; never assume receiving `ChunkResponse` guarantees end-to-end exactly-once.** Ordering of ACK, transaction, and reply depends on Spring Integration/middleware and custom code.

If a worker commits and its response is lost, the manager may replay the chunk from an earlier checkpoint during recovery. Writers must be idempotent by **business operation key**, not just broker delivery attempt ID.

## 17. Broker Metrics: Unreceived by Worker or Stuck Inside Worker?

| Broker signal | Possible explanation | What to cross-check |
| --- | --- | --- |
| Rising queue depth/oldest age | Consumers cannot keep up or dispatch is too fast | Worker count, consumer concurrency, downstream capacity |
| High unacked/prefetch | Workers received messages without ACKing yet | Actual processing progress, transactions, network |
| Rising redelivery count | Retries/rebalances/crashes causing redelivery | Idempotency, consumer errors, DLQ |
| Growing reply queue | Workers responded, manager is not consuming | Reply consumer, routing, manager health |
| Request queue empty, no reply | Request may be in-flight/ACKed/reply lost | Correlation registry, worker logs, business outcomes |
| Rising consumer lag | Worker capacity lags behind input | API quotas, CPU, Hikari pending, executor queues |
| Growing DLQ | Permanent failures or retries exhausted | Schema/version, poison items, reconciliation |

Never treat `queue depth = 0` as proof that all chunks finished. The broker may have delivered messages that remain unacked, or messages may have been ACKed before business effects were verified.

In Kafka, check consumer group lag, offset commits, and rebalances; in RabbitMQ, check ready, unacked, prefetch, and DLQ; in JMS, check session/ack mode and deliveries. Never apply one broker metric uniformly across middleware as if semantics were identical.

## 18. Worker Lifecycle: Normally Idle, Draining, or Signal Lost?

Alerts must understand the worker pool's current state:

- **IDLE:** No work assigned. Zero progress is normal; you may still want a health alert for a 24/7 worker pool.
- **STARTING:** Pod/process just booted, consumer not ready yet. Provide a startup grace period.
- **READY:** Able to take new work; heartbeat and connections healthy.
- **BUSY:** Processing a partition/chunk; requires progress tracking and a tailored deadline.
- **DRAINING:** Controlled shutdown; rejects new work while finishing in-flight tasks.
- **LOST/UNKNOWN:** Observer hears no signal; does not prove process or side effects stopped.
- **RECOVERING:** Reconciling ownership and outcomes before another worker takes over.

Define these states in orchestration/monitoring, **never invent new `BatchStatus` values in `JobRepository`**. In particular, during HPA scale-downs or rolling deploys, a legitimately `DRAINING` worker stops heartbeating after finishing in-flight work without needing a SEV-1 page.

During a network partition, a worker may fail to send heartbeats to the monitor while still reaching the business API; hence **a heartbeat timeout does not automatically revoke write access**.

## 19. Observation Registry and Leases: Never Confuse Tracking with Write Authority

An observer/manager registry might track records like:

```json
{
  "pool": "order-partition-workers",
  "workerInstance": "worker-b-7",
  "generation": 42,
  "state": "BUSY",
  "assignedWork": "partition-17",
  "lastHeartbeatReceivedAt": "2026-11-26T01:18:15Z",
  "lastProgressReceivedAt": "2026-11-26T01:16:45Z",
  "lastCommittedChunkSequence": 183,
  "workDeadlineAt": "2026-11-26T01:30:00Z"
}
```

This is a **custom** schema, not a built-in Spring Batch table. Keep concerns separated:

- **Heartbeat registry:** Answers when the monitor last heard from a worker.
- **Work assignment registry:** Answers which owner/epoch owns work; typically needs durability.
- **Progress registry:** Tracks real checkpoints/progress by partition/chunk correlation.
- **Business operation ledger:** Confirms committed side effects.

If the monitor holds heartbeats in memory and crashes, include a way to rebuild state or classify no-data properly. Never assume all workers died simply because a newly restarted observer hasn't seen a heartbeat yet.

**Fencing:** an expired lease lets the coordinator *elect a new owner*, yet you must still block the old owner from writing using a fencing token verified **on the write path** or via idempotent writers. A heartbeat timestamp will not stop an isolated old worker across a network split.

### When Do Heartbeats Need Durability?

For a local step, process health and `TaskExecutor` metrics usually suffice. For remote workers with shifting ownership, a durable registry aids investigation and handoffs. Still, never turn every 10-second heartbeat into an update on the same `BATCH_STEP_EXECUTION` row; size metadata load and choose appropriate telemetry storage.

## 20. Essential Metrics: Measuring Exactly Where Progress Stalled

An observability setup should distinguish **custom metrics** from library-provided ones.

| Custom metric or source | Meaning | Sensible tags |
| --- | --- | --- |
| `batch_worker_pool_expected_workers` | Expected workers in active pool | `pool` |
| `batch_worker_pool_healthy_workers` | Workers with fresh heartbeats per observer | `pool` |
| `batch_worker_pool_inflight_work` | Assigned operations awaiting completion | `pool`, `work_type` |
| `batch_worker_pool_oldest_progress_age_seconds` | Time without progress on oldest active work | `pool` |
| `batch_manager_pending_replies` | `ChunkRequest`s awaiting reply | `job_type` |
| `batch_manager_oldest_reply_age_seconds` | Age of oldest uncorrelated pending request | `job_type` |
| `batch_partition_active` | Count of active partitions | `job_type` |
| `batch_partition_stale_progress_count` | Active partitions exceeding expected threshold | `job_type` |
| HikariCP `active/pending/acquire/usage` | JDBC checkouts and connection hold times | `pool` |
| HTTP `leased/pending/requests/429/503` | Outbound pools, quotas, and degradation | `upstream` |
| Broker lag/unacked/DLQ/reply age | Where messages stall or redeliver | Bounded `queue/topic` |
| `batch_worker_signal_publish_failures` | Worker telemetry send failures | `worker_pool` |
| `batch_worker_signal_receiver_age_seconds` | Time since observer/telemetry last received signals | `worker_pool` |

The `batch_worker_*` and `batch_manager_*` metrics here are Prometheus-style **custom metrics**, not default Spring Batch/Micrometer names.

**Note:** compute `oldest_progress_age_seconds` strictly from genuinely **in-flight** work based on assignments and latest progress; when the pool is idle, report `0` or mask with `inflight_work`. Never alert on “age since worker's last chunk” when a healthy worker sits idle overnight.

If metrics come solely from a **worker self-exporter**, a dead process causes the series to disappear rather than holding stale values. A **central observer** tracking expected workers and last-received times reliably emits `healthy_workers=0`; still add an alert for observer downtime.

## 21. Prometheus Alert Rules: Conditional and No-Data Safe

The example below assumes the application **emits these custom metrics** from a central observer. Metrics aggregate by pool/job type with bounded label sets. Thresholds of 3–15 minutes are illustrative and must be tuned to real chunk P99s, delivery times, and SLAs.

```yaml
groups:
  - name: spring-batch-remote-workers
    rules:
      - alert: BatchWorkerPoolReducedHealth
        expr: |
          (
            batch_worker_pool_expected_workers{pool="order-workers"}
            - on(pool)
            batch_worker_pool_healthy_workers{pool="order-workers"}
          ) > 0
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: "Fewer healthy workers than expected"
          description: "Check heartbeat registry and worker/pod states"

      - alert: BatchWorkerActiveWorkNoProgress
        expr: |
          (batch_worker_pool_inflight_work{pool="order-workers"} > 0)
          and on(pool)
          (batch_worker_pool_oldest_progress_age_seconds{
             pool="order-workers"} > 600)
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Active work has made no progress for too long"
          description: "Distinguish slow chunk, pool/DB wait, and worker crash"

      - alert: BatchRemoteChunkRepliesOverdue
        expr: |
          (batch_manager_pending_replies{job_type="order-import"} > 0)
          and on(job_type)
          (batch_manager_oldest_reply_age_seconds{
             job_type="order-import"} > 900)
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Chunk replies overdue in remote chunking"
          description: "Cross-check broker, worker, and business outcome"

      - alert: BatchWorkerObserverMetricsMissing
        expr: |
          absent(batch_worker_pool_expected_workers{
             pool="order-workers"})
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Missing expected-worker data from observer"
          description: "Check exporter, scrape, registry, and network"
```

**Reading and limitations:**

1. The health rule compares **expected vs. healthy**, which works when a central observer emits both metrics continuously, even when 0 workers are healthy.
2. No-progress only fires when `inflight_work > 0` and age measures active work.
3. Reply timeout applies to **remote chunking with correlated replies**; do not apply it to partition handlers lacking a reply protocol.
4. `for: 2m/3m` is how long the rule must stay true continuously, not a runtime worker timeout.
5. If one series disappears, vector math and `and` may fail to fire. A single `absent(...)` rule checks only one expected series; add exporter/registry availability checks across all pools and job types.
6. When the telemetry exporter goes offline, distinguish **blind monitoring** from **dead workers**.
7. Base `critical` severity on SLA/data impact; for legitimately long workloads, adjust thresholds or pair with job-deadline risk.

Never trigger `kubectl delete pod` or `JobInstance` restarts automatically from these rules alone.

## 22. Alert Routing: When to Warn vs. When to Page?

| Case | Suggested severity | Action |
| --- | --- | --- |
| Slow heartbeat while worker is idle | No alert or informational | Watch jitter |
| One worker misses heartbeat; pool has capacity; nothing in-flight | Warning | Check pod, rollout, autoscaler |
| Fresh heartbeat; slow chunk still under valid P99 | Dashboard | Do not restart |
| Active work overdue, queue growing, committed throughput dropping | Warning/critical per SLA | Triage pool/DB/API/broker |
| Manager missing many replies, job nearing deadline | Critical | Manager/broker/worker incident |
| Split-brain or two writers hitting same business range | Critical | Contain/fence before recovery |
| Observer/telemetry down | Separate monitoring incident | Restore visibility; do not assume workers died |
| Worker crash after business commit before reply | Critical if outcome unknown | Reconcile/verify idempotency before replay |

Alerts should state **what was directly observed**, not jump to “worker dead.” A title like **“Partition made no progress for 10 minutes”** is far more accurate than **“Worker DEAD”** when you are only seeing queue latency.

Configure Alertmanager grouping to avoid floods when 100 partitions all wait on the same database: group by job type/pool/root dependency and keep affected correlation IDs in dashboards/logs.

## 23. Avoiding High Cardinality and Sensitive Data

Clusters can process hundreds of thousands of chunks, `StepExecution`s, and business IDs. Making every ID a metric label forces Prometheus to store millions of series.

**Safe metric tags:** `job_type`, `step_type`, `worker_pool`, bounded `region`, fixed `phase/outcome/reason_code`, and `upstream_category`.

**Structured logs, traces, or TTL registries should carry:** `JobExecution` ID, `StepExecution` ID, partition ID, chunk correlation ID, delivery tag, worker UUID, business operation key, file name, and stack traces.

Never include raw `ExecutionContext`, API secrets, tokens, or PII payloads in heartbeats or metric labels. Apply dedicated access controls and retention policies to diagnostic storage.

## 24. Distributed Tracing Across Manager, Broker, Worker, and `JobRepository`

An ideal trace captures these spans:

```text
JobExecution / logical business run
  manager.dispatch ChunkRequest
    broker.enqueue/dequeue
      worker.receive
        worker.process
          remote HTTP / JDBC / writer
        worker.commit
      worker.publish ChunkResponse
    manager.consume reply
  manager.checkpoint / JobRepository update
```

Traces can break due to asynchronous messaging, process restarts, or sampling. Propagate **trace context/correlation IDs** in message headers per your active convention. A missing trace does not prove a message vanished; broker retention and the business ledger remain essential.

**Never send `System.nanoTime()` from a worker and subtract manager `nanoTime()`**: they lack a common origin. Use spans, observer receipt timestamps, and clock sync across nodes, reserving monotonic timing for intra-JVM intervals.

Even without full OpenTelemetry, structured event logs at `dispatched, received, committed, reply_sent, reply_received` support effective triage.

## 25. PostgreSQL SQL: Inspecting Stale `StepExecution`s in `JobRepository`

These **read-only** queries target the JDBC Spring Batch metadata schema; adapt prefixes, schemas, and SQL dialect as needed. Bind named parameters safely via your query tool:

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    START_TIME,
    END_TIME,
    LAST_UPDATED,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    NOW() - LAST_UPDATED AS metadata_update_age
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
  AND STATUS IN ('STARTING', 'STARTED', 'STOPPING')
ORDER BY LAST_UPDATED NULLS FIRST;
```

`metadata_update_age` is only the elapsed time since the last metadata persist, not how long a worker missed heartbeats. Use this query to locate executions to investigate, **never as sufficient grounds to restart or edit status**.

If the DB clock and application clock differ, `NOW() - LAST_UPDATED` can mislead; cross-check timestamps and worker logs.

### PostgreSQL: Checking Blocking Transactions

```sql
SELECT
    a.pid, a.application_name, a.state,
    a.wait_event_type, a.wait_event, a.xact_start,
    NOW() - a.xact_start AS transaction_age,
    pg_blocking_pids(a.pid) AS blocking_pids
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND (
       cardinality(pg_blocking_pids(a.pid)) > 0
       OR a.state = 'idle in transaction'
  )
ORDER BY a.xact_start NULLS LAST;
```

A deadlock may already have rolled back and vanished before you run this query; check logs for SQLSTATE codes such as PostgreSQL `40P01` (deadlock) and `40001` (serialization failure).

**Never kill DB sessions, truncate business tables, or `UPDATE BATCH_*` to “unstick” a job without fully understanding active transactions and side effects.**

## 26. Decision Tree: Is the Worker Slow or Stuck?

```mermaid
flowchart TD
    A["Active work past threshold / missing reply"] --> B{"Are manager and observer still receiving signals?"}
    B -->|"Telemetry down"| C["Restore visibility; do not conclude worker dead"]
    B -->|"Yes"| D{"Is worker heartbeat fresh?"}
    D -->|"No"| E["Check process/pod, network, lease, fencing"]
    D -->|"Yes"| F{"Is per-work progress increasing?"}
    F -->|"Yes"| G["Measure skew, queue/reply latency, SLA"]
    F -->|"No"| H{"Are Hikari/HTTP/DB locks/API P99 rising?"}
    H -->|"Yes"| I["Reduce admission, fix bottleneck"]
    H -->|"No"| J["Thread dumps, deadlocks, GC, broker prefetch"]
    E --> K["Reconcile outcomes and ownership before replay"]
    G --> K
    I --> K
    J --> K
    C --> L["Re-verify using independent sources"]
    K --> L
```

**Quick diagnostic heuristics:**

- Heartbeat lost and process exited: proof that process stopped, though outstanding HTTP/broker/DB effects still need verification.
- Fresh heartbeat, thread dumps show JDBC checkout waits: likely resource exhaustion.
- Fresh heartbeat, chunk commits every 2 minutes: do not page on “no-progress 60s.”
- Worker committed, reply queue growing, manager not consuming: root cause is on the reply path.
- Manager waiting for partition aggregation while metadata DB is unreachable: symptom likely stems from the repository.
- Worker idle while broker unacked count is high: inspect consumer assignment, prefetch, and thread pools instead of assuming no work arrived.

## 27. Runbook for Handling an Unresponsive Worker Alert

**Phase 1 — Confirm scope and alert source**

1. Gather job type, run key, `JobExecution` ID, partition/chunk correlation, worker pool, and timestamp.
2. Identify whether the alert fired on heartbeat, progress, broker age, or reply timeout.
3. Verify observer, scrapes, and event pipelines are healthy and not suffering stale/no-data issues.
4. Assess committed throughput, in-flight work, backlog, and remaining SLA budget.

**Phase 2 — Isolate and preserve evidence**

5. Throttle dispatch/admission if backlogs/retries rise; never purge queues or edit metadata.
6. Capture request/reply logs, broker unacked/DLQ counts, worker logs, pod events, and DB lock snapshots.
7. Verify whether the old worker can still write, is `DRAINING`, or is network-partitioned.
8. Reconcile `JobRepository` against the business ledger; never infer outcomes from `StepExecution` alone.

**Phase 3 — Choose remediation**

9. If it is a legitimately slow chunk: adjust thresholds for that workload class; do not replay.
10. If DB/API/pool is saturated: reduce concurrency, fix downstream bottleneck, apply bounded backoff/retry.
11. If manager/reply routing is broken: fix routing/consumers, reconcile replies, avoid re-sending chunks.
12. If the worker truly died: confirm the old owner stopped or is fenced, then reassign/restart cleanly.
13. If business side-effect outcome is unknown: perform status lookup/idempotency/reconciliation before replaying.

**Phase 4 — Recovery and sign-off**

14. Resume with a canary of a few partitions/chunks to avoid a retry storm.
15. Watch heartbeats, progress, broker age, `JobRepository`, and committed operations.
16. Reconcile unique keys, duplicates/skips, and `StepExecution` states before closing the incident.
17. Document timeline, root cause, detection lag, time-to-recover, and threshold improvements.

**Never let an alert automatically invoke `JobOperator.restart(...)` or create a new `JobInstance` while ownership or side-effect outcomes remain uncertain**.

## 28. Fencing and Preventing Old Workers from Continuing to Write

A worker that lost heartbeats due to a network split may **still be alive and calling the business API**. If the manager hands the same partition to a new worker, both processes can write concurrently.

Three layers of defense:

| Layer | Mechanism | Limitation |
| --- | --- | --- |
| **Stop/drain** | Ask old worker to stop; confirm zero in-flight work | Cannot be verified across a network partition |
| **Lease/leader election** | Grant ownership via monotonically increasing generation/epoch | Lease expiration alone does not stop an old writer |
| **Write-path fencing** | Business DB/gateway rejects stale generations atomically | Requires the target resource to validate epochs |

Example:

```text
businessRun = invoice/2026-11-26
partition = partition-17
epoch 31 => worker-A (old owner)
epoch 32 => worker-B (new owner)

Worker-A still sends a write with epoch 31 after 32 is active.
Business writer must reject epoch 31 if fencing is used.
```

Never generate fencing tokens from each worker's `System.currentTimeMillis()`. Tokens require a monotonically ordered issuer, and the real write path—not just manager memory—must enforce them.

If an external API lacks fencing, combine stable idempotency keys, stop/drain, an operation ledger, and reconciliation. **Never claim exactly-once merely because the manager holds a lease table.**

## 29. Safe Restart, Replay, and Redelivery When Responses Are Missing

A “no reply” alert is an **investigation trigger**, not sufficient justification to re-dispatch work.

| Situation | Preferred handling |
| --- | --- |
| Stable heartbeat, rising progress | Continue if SLA holds; inspect reply path if still missing |
| Worker died, business commit uncertain | Reconcile operation IDs before reassigning/restarting |
| Worker alive but blocked on JDBC/HTTP | Reduce concurrency and resolve upstream/DB |
| Broker delivered request, reply lost | Query business outputs and correlation; never replay blindly |
| Partition `StepExecution` `FAILED`, old owner stopped | Restart same `JobInstance` per lifecycle and checkpoint |
| Stale `STARTED` `StepExecution`, owner unclear | Fence/drain/diagnose; never patch `STATUS` via SQL |
| `JobRepository` unavailable | Restore DB before deciding whether to launch anew |
| Permanent payload error | Route to DLQ/quarantine per business rules; no infinite retries |

`JobOperator.restart` operates on `JobInstance`, `BatchStatus`, and restartability; it cannot arbitrate HTTP/API/broker side effects by itself. `JobExecutionAlreadyRunningException` may be protecting a logical run; never bypass it with a random identifying parameter.

When remote chunking replays a chunk whose business effects already committed while the manager missed the reply, the writer must be idempotent by **business operation key**, not just broker delivery attempt.

## 30. Idempotent Writers When Replies Vanish After Commit

A simple guard inside the **same database transaction**:

```sql
CREATE TABLE business_operation_guard (
    operation_key VARCHAR(180) PRIMARY KEY,
    payload_digest CHAR(64) NOT NULL,
    committed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

When the writer processes an operation:

```sql
INSERT INTO business_operation_guard (
    operation_key, payload_digest
) VALUES (:operationKey, :payloadDigest)
ON CONFLICT (operation_key) DO NOTHING
RETURNING operation_key;
```

- Row returned ⇒ operation had no guard yet; proceed with business writes **in the same transaction** and commit.
- No row returned ⇒ inspect existing status/digest; never assume a duplicate is benign if the payload differs.
- Crash before commit ⇒ guard and business write roll back together.
- Crash after business commit, before reply ⇒ replay sees the operation key already recorded and safely skips re-applying the side effect after verifying consistency.

**Never use `JobExecution` ID as the operation key** when restarts allocate new execution IDs for the same business run. Use a logical operation key tied to the business version.

If the writer calls an external non-DB API, a local guard does not span HTTP atomically. Use upstream-enforced idempotency keys, status lookups, outbox/inbox, or reconciliation. Heartbeats and ACKs do not close that failure window.

## 31. Tuning Thresholds to Capacity and the Batch Window

Suppose a job has 1,800,000 items, 20 minutes left before deadline, and 600,000 items committed. Remaining work is 1,200,000 items:

\[
R_{\mathrm{required}}=
\frac{1{,}200{,}000}{20\times60}
=1{,}000\text{ items/s}
\]

If recent committed throughput is 1,300 items/s, ideal remaining payload time is:

\[
T_{\mathrm{payload}}\approx
\frac{1{,}200{,}000}{1{,}300}
\approx923\text{ s}\approx15.4\text{ min}
\]

That leaves 4.6 minutes for retries, stragglers, checkpoints, and validation. If a partition stays silent for 8 minutes, SLO alerts must flag **critical-path risk**, not just check heartbeats.

If throughput drops to 800 items/s:

\[
T_{\mathrm{payload}}\approx
\frac{1{,}200{,}000}{800}
=1{,}500\text{ s}=25\text{ min}
\]

**20 minutes is no longer enough**, even if every worker keeps heartbeating. Therefore, include a **deadline risk/SLA burn** alert driven by committed throughput and remaining work, separate from liveness. Never add workers when HTTP 429s or DB lock waits are already elevated; doing so can slow every request down.

## 32. Fault-Injection Testing: Verifying Accurate Alerts and Safe Replays

| Scenario | How to simulate in test | Expected result |
| --- | --- | --- |
| Idle worker | Zero assignments for 10 min | No stuck/no-progress alert |
| Valid long chunk | One chunk takes 6 min | Steady heartbeats; progress alert obeys workload threshold |
| Worker OOM/crash | Kill process mid-processing | Heartbeat stops, observer reports `UNKNOWN`, no blind auto-replay |
| Heartbeat sink outage | Sever telemetry while worker runs | Monitoring-blind alert; never labels worker `DEAD` |
| JDBC pool exhaustion | Hold pool/transactions in test | Hikari pending rises; resource-wait alert fires |
| HTTP timeout/429 | Stub slow/throttled remote API | Slow progress, 429 metrics clear, bounded backoff |
| Broker backlog | Stop consumers while manager dispatches | Queue age climbs; not confused with worker processing |
| Reply channel down | Worker commits while reply drops | No-reply alert; ledger shows commit |
| Isolated old worker | Cut manager ↔ worker while keeping DB/API | Fencing or idempotency blocks double side effects |
| Duplicate/redelivery | Resend `ChunkRequest` with same operation keys | Zero duplicate business effects |
| Manager crash | Kill manager after dispatch before reply | Outcomes reconciled; no baseless reassignment |
| `JobRepository` DB failover | Block metadata update mid-chunk | No manual status edits; valid recovery |
| Rollout/HPA | Scale pods up and down continuously | Expected count tracks grace/draining cleanly |
| Clock skew | Skew worker/manager clocks in test | Observer receipt timestamps preserve logic |
| Partition data skew | One partition receives 10x input | Straggler/SLA alert fires; never flags dead process |

Do not just test that a “PromQL expression evaluates to true.” Test **event → exporter → scrape → alert → triage → outcome reconciliation**. For crashes after commit and before reply, use latches or fault-injection hooks to reproduce the failure window deterministically.

Never intentionally inject deadlocks or delete messages on a partner's production system.

## 33. Case Study: Missing Reply Does Not Mean Dead Worker

A job enriches **2,400,000 items** via remote chunking across 12 worker JVMs; each chunk has 100 items, with the manager exchanging requests/replies over a broker. Normally:

- Worker heartbeats fire every 15 seconds; observer records `last_seen_at`.
- Median worker chunk duration is 18 seconds, P99 is 85 seconds.
- Broker request queue age stays under 10 seconds.
- Manager tracks correlation IDs for every in-flight `ChunkRequest`.
- Writer uses stable operation keys and a unique guard.

**Hypothetical timeline:**

| Timestamp | Observation |
| --- | --- |
| 01:40 | Manager dispatches chunk-1287 |
| 01:40:02 | Worker-05 receives request |
| 01:40:23 | Worker-05 commits business operations |
| 01:40:24 | Worker-05 sends `ChunkResponse` |
| 01:42 | Worker heartbeats and progress continue steadily |
| 01:48 | Manager still hasn't matched reply; pending age 8 min |
| 01:49 | Reply queue backlogs and manager reply consumer shows disconnected |

### Question 1 — Should we restart worker-05?

**No.** The worker has fresh heartbeats, committed its outputs, and continues advancing other chunks. Strong evidence points to the **reply path / manager consumer**.

### Question 2 — What must be verified before replaying chunk-1287?

Inspect request/reply correlation, broker routing, manager `StepExecution`/checkpoints, and operation keys in the business ledger. If side effects already committed, a blind replay could resubmit them.

### Question 3 — What should the alert say?

**“Remote chunk reply overdue: manager pending replies above threshold, reply consumer unhealthy.”** Link to a correlation log query rather than putting chunk IDs in metric labels.

### Question 4 — What if worker-05 later loses its heartbeat?

That is a **new** signal. Check the pod/process, old owner, and in-flight API calls; enforce fencing or idempotent replay before reassigning.

### Question 5 — What if 20 minutes remain on the SLA and 1,200,000 items are committed?

1,200,000 items remain. At a safe throughput of 1,200 items/s, ideal payload time is 1,000 seconds (16.7 minutes), leaving roughly 3.3 minutes of slack. A prolonged reply outage threatens the SLA even though workers are healthy. Escalate urgently for **critical-path latency**, not under a false “worker dead” diagnosis.

**Lesson:** good alerts tell you **which stage of the pipeline stalled**. Fixing the reply path and reconciling beats mass-restarting workers.

## 34. Common Observability Pitfalls

1. **Treating `StepExecution.LAST_UPDATED` as a fixed heartbeat** and alerting every 15 seconds.
2. **Assuming pod `Ready` means chunks are committing**, missing deadlocked threads.
3. **Assuming missing `ChunkResponse` means a dead worker** when the reply channel is broken.
4. **Assuming an unacked message means business writes never committed**.
5. **Assuming `queue depth == 0` means all chunks finished**.
6. **Assuming fresh heartbeats mean partition progress**, even when progress stalled.
7. **Alerting no-progress on idle workers** without an active-work mask.
8. **Applying one 60-second timeout to every chunk** without measuring workload P99.
9. **Subtracting timestamps from unsynchronized clocks**, yielding negative queue ages.
10. **Lacking no-data alerts**, letting a dead process erase its metric series silently.
11. **Attaching `StepExecution`/chunk IDs to every histogram**, causing high cardinality.
12. **Seeing a missing reply and immediately republishing**, causing duplicate writes.
13. **Letting alerts auto-kill pods or restart `JobInstance`s** without fencing or reconciliation.
14. **Changing `run.id` to bypass `JobExecutionAlreadyRunningException`**, spawning logical duplicates.
15. **Increasing `gridSize` when the DB/API is saturated**, triggering retry storms.
16. **Mutating `ExecutionContext` from a heartbeat scheduler thread**, causing races/corruption.
17. **Seeing low CPU and adding threads**, ignoring Hikari pending waits and lock waits.
18. **Looking only at mean latency**, missing P99 chunks and stragglers.
19. **Writing heartbeats too frequently to `JobRepository`**, causing metadata contention.
20. **Relying on one telemetry channel**, mistaking an exporter outage for dead workers.
21. **Ignoring `DRAINING`/HPA rollouts**, paging when workers exit the pool cleanly.
22. **Omitting correlation IDs at dispatch**, making lost replies hard to verify.
23. **Skipping business ledger reconciliation**, trusting `COMPLETED` blindly.
24. **Never testing crashes after commit and before reply**, testing only pre-writer errors.
25. **Tuning alerts to keep dashboards green**, sacrificing SLA and correctness.

## 35. Unresponsive Worker Alerting Checklist

- [ ] Separate process liveness, readiness, work progress, manager replies, and business outcomes.
- [ ] Identify exact model: multi-threaded, local/remote partitioning, or remote chunking.
- [ ] Never assume remote partitioning always uses per-chunk replies.
- [ ] Never assume remote chunking creates a `StepExecution` per `ChunkRequest`.
- [ ] Track expected active workers/work and clear `IDLE`/`DRAINING` states.
- [ ] Size heartbeat period/timeout/grace properly without blocking business transactions.
- [ ] Emit progress signals after committed chunks/operations, not just process heartbeats.
- [ ] Correlate signals via execution, partition/chunk, and operation IDs in logs/registries.
- [ ] Mask alerts when no work is in flight; base thresholds on benchmarks and SLAs.
- [ ] Track healthy-vs-expected workers, oldest progress age, reply age, and broker backlog.
- [ ] Add dedicated no-data/telemetry-outage alerts for the observer.
- [ ] Dashboard includes Hikari/HTTP pools, DB locks, 429/503s, executor queues, and broker lag.
- [ ] Keep metric tags low-cardinality; never emit raw IDs on every series.
- [ ] Use server receipt time or cross-node clock sync; never subtract `nanoTime` across JVMs.
- [ ] Include deadline/committed-throughput alerts alongside liveness.
- [ ] Route warning vs. critical by SLA and business risk.
- [ ] Never auto-restart solely on stale heartbeats or `LAST_UPDATED`.
- [ ] Enforce drain/fencing and confirm ownership before reassigning partitions.
- [ ] Keep writers idempotent/reconcilable when replies vanish after commit.
- [ ] Never patch `BATCH_*` `STATUS`/`VERSION` to fix stale state.
- [ ] Runbook covers manager, worker, `JobRepository`, broker, and business DB.
- [ ] Test idle, slow chunks, worker crashes, network splits, lost replies, and rollouts/rollbacks.
- [ ] Test telemetry exporter outages/no-data and rollout/HPA grace periods.
- [ ] Benchmark false positives, detection lag, and time-to-safe-recovery.
- [ ] Close incidents only once lifecycle states are valid and business outputs are complete without duplicates.

## 36. References

- [Spring Batch Reference — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): Job/Step/chunk observations.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): remote partitioning, remote chunking, multi-threaded, and parallel steps.
- [Spring Batch Reference — Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobExecution`, `StepExecution`, lifecycle.
- [Spring Batch Reference — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `BATCH_STEP_EXECUTION` and `LAST_UPDATED`.
- [Spring Batch Reference — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata transactions and restarts.
- [Spring Batch Reference — Transactions and Retry](https://docs.spring.io/spring-batch/reference/transaction-appendix.html): rollbacks, retries, and commit boundaries.
- [Spring Batch 5.2 API — ChunkListener](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/ChunkListener.html): before/after chunk callbacks.
- [Spring Batch 5.2 API — JobExplorer](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/explore/JobExplorer.html): status queries.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): progress and counts.
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): active work/worker counts.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): rules and `for` durations.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `absent`, rates.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): vector matching and `on`.
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): grouping and routing.
- [Spring Kafka Reference](https://docs.spring.io/spring-kafka/reference/): consumer offsets/lag.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): ACK/prefetch/DLQ.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): sessions, locks.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): distributed traces/correlation.

> **Key takeaway:** **Unresponsive worker alerts are only meaningful when you know exactly which signal is missing: heartbeat, progress, partition completion, or `ChunkResponse`.** Ground rules in expected active work, P99 chunk/partition thresholds, and SLAs, combining `JobRepository`, brokers, pools, worker telemetry, and the business ledger. Never treat `LAST_UPDATED` as a heartbeat, never confuse a missing reply with a dead worker, and never reassign work while the old owner might still write. Good alerts drive **targeted bottleneck triage, safe fencing/idempotent replays, and committed throughput meeting the batch window**, rather than merely keeping dashboards green.
