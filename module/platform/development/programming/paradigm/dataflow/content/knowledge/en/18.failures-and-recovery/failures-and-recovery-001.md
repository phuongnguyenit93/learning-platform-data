# Classifying Record Failures, Operator Failures, and Infrastructure Failures

A dataflow pipeline runs across multiple sources, operators, queues, state stores, and sinks. Failures can occur in any part of the graph, yet their blast radius and recovery strategies differ. A record with a malformed schema usually only needs to be isolated; a buggy operator can corrupt every record passing through it; and a failed broker or node can disrupt an entire partition or the whole job.

Classifying failures by **failing target and blast radius** helps select the right action: rejecting a record, retrying an operation, quarantining data, restarting an operator, restoring a checkpoint, or recovering infrastructure. If every exception is handled with the same retry policy, a pipeline can loop infinitely on bad data, amplify load on a degraded service, or mask logic bugs.

This lesson belongs to the **Failures and Recovery** chapter of the **DATAFLOW_PROGRAMMING** module. It focuses on the three primary failure classes—record failures, operator failures, and infrastructure failures—how to distinguish transient from permanent failures, and how to preserve data, state, and processing progress during recovery.

## 1. Three failure classes in a pipeline

Consider a pipeline that reads order events, validates data, updates state, and writes results:

```mermaid
flowchart LR
    S["Source / broker"] --> D["Decode + validate"]
    D --> O["Business operator"]
    O --> ST[("State backend")]
    O --> K["Sink / database"]
    S -. "Infrastructure failure" .-> S
    D -. "Record failure" .-> D
    O -. "Operator failure" .-> O
```

| Failure class | Failing target | Examples | Typical blast radius |
| --- | --- | --- | --- |
| **Record failure** | A single record or event | Malformed JSON, missing required field, value outside domain range | One event, or occasionally a small group of related events |
| **Operator failure** | Operator logic or instance | Null dereference, state transition bug, inconsistent state, batch processing error | A callback, task, partition, or entire job depending on failure propagation |
| **Infrastructure failure** | Underlying resource or service | Disconnected node, broker/storage outage, full disk, network partition | A worker, deployment zone, or the entire system |

This classification is based on origin and blast radius, not merely exception class name. For example, a database call timeout may be a transient dependency error inside an operator, whereas an unreachable database cluster is an infrastructure outage. Both situations can surface the same exception type while requiring different handling.

### Not every failure belongs cleanly to a single class

One incident can trigger a failure chain:

1. Slow storage causes write operations in an operator to time out.
2. Continuous operator retries grow queue depth.
3. Buffers fill up and backpressure reaches the source.
4. Workers run out of memory and restart.

The root cause is storage infrastructure, while the symptoms appear in operators and queues. Both **root cause** and **observed failure** must be recorded to avoid treating only the symptoms.

## 2. Record-level failure

A record failure occurs when a specific event cannot be decoded, validated, or processed according to the data contract. A record is usually the smallest unit that can be isolated without halting other records.

### Common record failure categories

| Category | Examples | Typical handling |
| --- | --- | --- |
| Encoding / parsing | Invalid byte sequence, malformed JSON/XML | Reject or quarantine with raw payload |
| Schema | Missing required field, incompatible data type | Reject, schema compatibility, or migration |
| Validation | Negative amount, invalid timestamp, blank ID | Reject according to rule and record reason |
| Business rule | Order status does not allow transition | Reject, await supplemental event, or apply domain handling |
| Reference data | Product code or account does not exist | Bounded retry if reference data may arrive later; otherwise quarantine |
| Payload limit | Record exceeds size limit | Reject or route to a large-payload processing path |

A syntactically invalid record usually does not become valid merely by retrying. Conversely, a record referencing a newly created account may succeed once reference data finishes syncing. Classification must consider whether the failure can resolve over time.

### Poison record

A **poison record** is a record that consistently causes the same processing step to fail. If the pipeline retries it indefinitely, it can occupy workers, block subsequent records in the same partition, stall checkpoint progress, and generate repeated logs/alerts. Restarting does not solve the problem because the record will simply be replayed.

Poison records should be identified by event ID, source partition/offset, or payload fingerprint. After a bounded number of attempts, the system should quarantine the record and allow the main stream to proceed if business semantics permit.

### Dead-letter queue and quarantine

A dead-letter queue (DLQ) stores records that cannot be processed in the main stream for later inspection, repair, and replay. A useful dead-letter envelope typically includes:

- Raw payload or a reference to durable payload storage;
- Event ID and source partition/offset;
- Source name, operator name, and schema version;
- Error code, exception class, and sanitized error message;
- Attempt count and processing timestamps;
- Correlation ID, trace ID, and related checkpoint/epoch.

A DLQ is not a dumping ground for every exception. It fits failures that can be isolated per record. If an operator has a bug or the state backend is unreachable, routing all traffic into the DLQ hides the incident and can prevent proper recovery.

### Do not acknowledge offsets before durable quarantine

If the source is an offset-based broker, commit/ack a record only after:

1. The record has been processed successfully; or
2. The failed record has been durably written to the DLQ/quarantine according to the contract.

If the offset is committed before the DLQ write succeeds, an immediate crash can lose the record. If the DLQ write succeeds before the offset is committed, replay may create a duplicate in the DLQ; in that case, the DLQ needs an idempotency key or deduplication mechanism.

## 3. Operator-level failure

An operator failure occurs while executing a node's logic: map, filter, join, aggregate, window, stateful processor, or sink adapter. It can stem from code, state, concurrency, or external dependencies.

### Common operator failure categories

| Category | Examples | Observable signals |
| --- | --- | --- |
| Logic / programming bug | Null dereference, off-by-one index, invariant violation | Repeats on the same input or code path |
| State inconsistency | Unexpected negative counter, version gap, state deserialization error | May affect multiple events sharing a key |
| Concurrency | Race condition, deadlock, lost update | Flaky under varying load or thread ordering |
| Serialization / schema evolution | Old state snapshot incompatible with new code | Typically surfaces during deploy/restore |
| External dependency | API timeout, database overload, connection reset | May recover after a cooldown period |
| Resource pressure | Growing queue, rising heap/native memory, exhausted thread pool | Often accompanied by latency spikes and backpressure |

### Transient vs. deterministic failures

Operators must distinguish:

- **Transient failure:** likely to succeed if retried later, such as a brief timeout, connection reset, or rate limit with retry-after.
- **Permanent/deterministic failure:** the same code and input will keep failing, such as a logic bug, unsupported schema, or invariant violation.
- **Unknown failure:** insufficient evidence to decide; bound retries and preserve enough context for investigation.

Retrying a deterministic failure repeatedly just reproduces the same outcome. Restarting a task does not fix a logic bug either; it merely relaunches the same code against the same data and state. If a failure always recurs at the exact same offset, it is likely either a poison record or a deterministic operator bug.

### Operator isolation scope

Depending on the runtime, an operator may run inside a single-event callback, a task handling one partition, a task handling multiple keys, a process hosting multiple operators, or a distributed job spanning many workers.

An error inside a callback can be caught and converted into a record failure if its cause is tied strictly to that event. An error that corrupts operator state or invariants generally requires failing the task to avoid emitting incorrect results. Catching all `Throwable` instances and ignoring them is dangerous, because severe errors can leave the runtime running with untrustworthy state.

## 4. Infrastructure failure

An infrastructure failure originates from underlying resources or services the pipeline depends on. It can cause multiple operators to fail simultaneously even though data-processing code has not changed.

### Common infrastructure incident categories

| Component | Incident | Potential impact |
| --- | --- | --- |
| Compute / worker | Process crash, power loss, killed container | Tasks are lost and must be rescheduled |
| Network | Partition, DNS failure, packet loss, connection reset | Source, state store, or sink becomes unreachable |
| Broker / source | Broker unavailable, leader change, temporary partition loss | Interrupted reads or retries |
| State backend | Storage unavailable, disk full, corrupted snapshot | Cannot checkpoint/restore or state reads/writes fail |
| Sink / database | Database failover, exhausted connection pool, write timeout | Slow output, uncertain whether commit occurred |
| Resource manager | Unable to allocate slots, exhausted quota, autoscaling failure | Tasks fail to start or lack capacity |
| Clock / coordination | Clock skew, coordinator unavailable | Anomalous timeouts, leases, or checkpoint progress |

### Distinguishing infrastructure failures from operator-induced overload

A worker running out of memory can be a node failure, or it can be caused by an operator holding unbounded state or creating an unbounded queue. Check pre-failure trends:

- Heap growing steadily with event count: suspect a state or queue leak;
- Memory spiking suddenly across all workers: likely a traffic burst or anomalous payload;
- One worker growing far higher than others: likely a hot key or partition skew;
- Disk filling up on the state backend: likely snapshot retention or failed cleanup;
- Multiple services timing out simultaneously: likely a shared network or infrastructure issue.

Restarting can free resources temporarily, but it does not fix root causes such as state leaks, unbounded queues, or workload exceeding capacity.

## 5. Decision matrix: reject, retry, restart, or recover

No single policy fits all failures. Use the following matrix as a starting point:

| Situation | First action | If failure persists |
| --- | --- | --- |
| Unparseable payload | Reject/quarantine record | DLQ and rate-based alert |
| Business rule violation | Reject or await business condition | Side output/reconciliation |
| Brief dependency timeout | Bounded retry with backoff | Circuit breaker, reduce demand, or fail task |
| Rate limit | Honor retry-after, throttle concurrency | Backpressure and alert |
| Repeating operator bug | Fail task/job, preserve recoverable offsets and state | Fix code and replay |
| Broken state invariant | Stop affected scope, preserve snapshots/logs | Restore checkpoint or rebuild state |
| Worker/node crash | Scheduler restarts task on a healthy worker | Restore state and replay uncommitted data |
| Broker/storage outage | Retry connection with backoff, preserve checkpoint | Wait for infrastructure recovery, avoid premature progress ack |
| Disk full / capacity exhausted | Reduce admission, reclaim safely per retention | Scale out or fix configuration/resources |

Decisions should weigh **recoverability**, **failure scope**, **state correctness**, and the **data contract**. When the failure class is uncertain, cap retries, preserve diagnostic context, and escalate handling once thresholds are exceeded.

## 6. Bounded retry and backoff

Retries fit transient failures. A common strategy is exponential backoff with jitter:

\[
delay_n = \min(cap,\ base \times 2^{n-1}) + jitter
\]

Where `base` is the initial wait, `n` is the attempt number, `cap` is the delay ceiling, and `jitter` is a random component preventing many workers from retrying in lockstep.

For example, with a 200 ms base and a 5 s cap, base wait intervals grow as 200 ms, 400 ms, 800 ms, 1.6 s, 3.2 s, and then cap at 5 s. Jitter spreads retry timestamps to mitigate retry storms.

### Required bounds

- Maximum attempts: cap on total attempts per operation or event;
- Maximum elapsed time: total retry duration must not exceed the deadline;
- Backoff cap: wait interval must not grow without bound;
- Concurrency limit: cap on simultaneous retries;
- Retry budget: allowed ratio/total count of retries within a time window;
- Cancellation: stop retrying when the job/task is cancelled or the deadline expires.

Do not retry validation errors, permanent permission errors, incompatible schemas, or deterministic bugs unless something changes that eliminates the cause. For HTTP 429 or errors carrying `Retry-After`, honor the requested wait time rather than hammering the endpoint.

### Avoid nested retries

If a database client retries 3 times, an operator retries 5 times, and an outer workflow retries 4 times, a single logical operation can trigger up to 60 calls. Define which layer owns retries, the overall deadline, and the total attempt budget. Lower layers should return classified errors so the coordinating layer can decide.

### Do not block the event loop during backoff

In reactive or event-loop pipelines, calling `Thread.sleep()` inside a callback ties up the processing thread and stalls other events. Use an asynchronous scheduler/timer to schedule retries, bound in-flight tasks, and propagate backpressure upstream.

## 7. Dead-letter queue, quarantine, and replay

A DLQ isolates failed records; quarantine holds data or state pending inspection; replay reintroduces stored data into the pipeline after the root cause is resolved.

### What should a dead-letter envelope contain?

| Field | Purpose |
| --- | --- |
| eventId | Identify the record and deduplicate |
| source, partition, offset | Locate the original data position |
| rawPayload or payloadRef | Preserve data for analysis/replay |
| schemaVersion | Determine how to decode |
| operator, operatorVersion | Identify where and which version failed |
| errorCode, errorClass | Classify root cause |
| attemptCount, firstFailedAt, lastFailedAt | Track retry history |
| correlationId, traceId | Link logs and distributed traces |

Never write passwords, tokens, personal data, or secrets into DLQs or logs without proper protection policies. Payloads can be stored in access-controlled storage with only a reference placed in the envelope.

### Safe replay workflow

1. Identify the root cause and fix the data or code.
2. Select target events to replay by source offset, event ID, or time window.
3. Preserve original metadata for auditing and tracing.
4. Replay into a flow with explicit idempotency keys/versions.
5. Reconcile counts of received, succeeded, rejected, and still-failing records.
6. Close the incident only once data is processed or a business decision covers unrecoverable items.

Replay should not mix historical data into a real-time stream without markers. Use a dedicated replay topic/stream, attach a replay batch ID, and preserve per-key ordering when state depends on order.

## 8. Restart, checkpointing, and source replay

When an operator or worker cannot safely continue, the runtime can restart the task and restore state from a checkpoint. A consistent checkpoint typically coordinates operator state, source offsets/sequences, in-flight data between operators if required by the runtime, epoch/barrier progress, and sink commit or transaction status.

```mermaid
flowchart TD
    E["Failure detected"] --> S["Stop affected task/region"]
    S --> C["Load latest consistent checkpoint"]
    C --> R["Restore operator state"]
    R --> P["Recreate source positions"]
    P --> D["Replay uncommitted input"]
    D --> K["Resume processing"]
    K --> M["Commit/checkpoint new progress"]
```

If state is restored from a checkpoint at time T while source offsets start after T, data can be skipped. If the source replays from before T and the sink is not idempotent, output can be duplicated. Recovery must keep state, source progress, and external side effects consistent.

### Restart scope

| Scope | When appropriate | Trade-off |
| --- | --- | --- |
| Restart one task/operator | Isolated failure; task state and input can restore independently | Minimal disruption, but requires clear edge and state ownership |
| Restart a region/subgraph | Multiple dependent operators are affected together | Synchronized recovery of a subgraph; larger disruption |
| Restart the entire job | Shared checkpoints or global coordination are affected | Simplifies global graph consistency, but longer recovery time |

Exact terminology and restart capabilities depend on the runtime. What matters is identifying the state and dependency scope that must recover together.

### Retry vs. restart

- Retry re-attempts an operation or event within the same task.
- Restart recreates a task/process and may restore state from a checkpoint.
- Replay re-reads data from a source or DLQ.
- Rebuild recomputes state from logs/snapshots when checkpoints are unusable.

These actions can complement one another, but they are not interchangeable. Restarting an operator does not guarantee bad data is fixed; replaying does not guarantee side effects are deduplicated; retrying does not repair corrupted state.

## 9. Idempotency and exactly-once effects

In distributed systems, a timeout does not prove an operation failed. For example, a sink may commit a transaction whose response is lost; the worker sees a timeout and retries. If the sink is not idempotent, the same output may be written twice.

### Idempotent operation

An idempotent operation yields the same observable result when applied repeatedly with the same identity/version. Examples include upserting by event ID, writing results keyed by entity and version, passing an idempotency key to a payment API, or writing output and checkpoint state inside the same transaction when supported by the platform.

An increment like `balance = balance + delta` is not naturally idempotent. Retrying the same delta twice adds it twice. Storing applied event IDs in the same transaction or checking sequence/version prevents duplicate application.

### Exactly-once is an end-to-end contract

Engine checkpointing solves only part of the problem. Ensuring side effects are observed once requires coordinating a replayable source with offsets/sequences, a state backend with consistent snapshots, deterministic operators or controlled side effects, a sink supporting transactions/idempotency/commit protocols, and recovery logic that knows exactly what was committed.

If an external component outside the pipeline does not support transactions or idempotency, state clearly that effective semantics may be at-least-once and design deduplication/reconciliation accordingly.

## 10. Failure isolation, supervision, and backpressure

Failure isolation limits blast radius so a single event or operator does not halt the entire graph unnecessarily.

### Isolation boundaries

- **Record boundary:** catch decode/validation errors per event; route bad records to reject/DLQ.
- **Operator boundary:** catch transient dependency failures; protect invariants; fail the task when state becomes untrustworthy.
- **Task/region boundary:** restart operators sharing coupled state or dependencies.
- **Job boundary:** fail the whole graph when global consistency or coordination is lost.
- **Infrastructure boundary:** orchestrate failover, rescheduling, and service/resource recovery.

Never isolate failures by swallowing exceptions and continuing to mutate state. If a delta partially updated state without emitting its corresponding output, continuing execution can cause state and output to diverge.

### Backpressure when downstream fails

When a sink slows down or fails, upstream queues fill up; bounded buffers reach thresholds; producers block, reduce demand, or reject according to policy. With unbounded queues, a pipeline keeps accepting data while downstream stalls, eventually causing memory exhaustion. Backpressure protects resources, though it does not fix the failing sink; pair it with bounded retries, circuit breakers, or failover.

### Circuit breaker

A circuit breaker temporarily halts calls to a dependency when its failure rate crosses a threshold:

- **Closed:** requests flow normally;
- **Open:** requests fail fast or are rejected during a cooldown window;
- **Half-open:** a limited number of probe requests test whether the dependency has recovered.

Circuit breakers prevent retry storms and give downstream systems room to recover. Combine them with timeouts, bulkheads/concurrency limits, and data buffering/throttling policies.

## 11. Java 17 example: classifying record processing outcomes

The following example separates outcomes into three states: accepted, rejected, and retryable. It illustrates the record boundary; actual retry scheduling is handled by a scheduler or worker.

```java
public final class RecordBoundary {
    record InputRecord(String eventId, long amount) {}

    sealed interface Outcome
        permits Accepted, Rejected, RetryableFailure {}

    record Accepted(String eventId) implements Outcome {}
    record Rejected(String eventId, String reason) implements Outcome {}
    record RetryableFailure(String eventId, String reason) implements Outcome {}

    interface Sink {
        void write(InputRecord record) throws TransientDependencyException;
    }

    static final class TransientDependencyException extends Exception {
        TransientDependencyException(String message) {
            super(message);
        }
    }

    static Outcome process(InputRecord record, Sink sink) {
        if (record.eventId() == null || record.eventId().isBlank()) {
            return new Rejected(null, "missing eventId");
        }
        if (record.amount() < 0) {
            return new Rejected(record.eventId(), "amount must be non-negative");
        }

        try {
            sink.write(record);
            return new Accepted(record.eventId());
        } catch (TransientDependencyException error) {
            return new RetryableFailure(
                record.eventId(), error.getMessage()
            );
        }
    }
}
```

The caller can handle each outcome explicitly:

```java
RecordBoundary.Outcome outcome = RecordBoundary.process(record, sink);
if (outcome instanceof RecordBoundary.Accepted accepted) {
    acknowledgeSource(accepted.eventId());
} else if (outcome instanceof RecordBoundary.Rejected rejected) {
    writeToDurableDeadLetterQueue(rejected);
} else if (outcome instanceof RecordBoundary.RetryableFailure retryable) {
    scheduleBoundedRetry(retryable);
}
```

The methods `acknowledgeSource`, `writeToDurableDeadLetterQueue`, and `scheduleBoundedRetry` represent runtime adapters, not JDK APIs. The example uses `sealed interface` and `record`, both available in Java 17.

The key point is that validation errors become a rejected outcome tied to the record, while transient dependency errors become a retryable outcome. Unexpected logic errors still need to be captured and may fail the task to avoid running with unsafe state.

## 12. Batch failures and partial side effects

Batch operators group multiple events into a single execution to reduce overhead. When a batch fails, determine the completion status of individual items:

- **Atomic batch:** the entire batch commits or rolls back together;
- **Partial success:** some items succeeded while the rest failed;
- **Unknown outcome:** the sink timed out, leaving the worker uncertain whether changes committed.

If a batch of 100 events writes 60 events before the connection drops, retrying the whole batch can duplicate the first 60 events. Dropping the whole batch loses the remaining 40. Clear contracts around transactions, per-item results, or idempotency keys are essential.

### Handling batch failures

1. If the sink supports atomic transactions, roll back or commit the whole batch per contract.
2. If the sink returns per-item results, retry only failed items and retain succeeded status.
3. If commit outcome is unknown, retry with idempotency keys or query state before rewriting.
4. If one event breaks the entire batch, split the batch to isolate the poison record—only if splitting does not duplicate non-idempotent side effects.
5. Record batch ID, event IDs, succeeded/failed counts, and sink transaction ID for reconciliation.

Never assume a batch exception means every event in the batch failed. Likewise, never blindly split and retry a batch carrying non-idempotent side effects.

## 13. Failure observability and root cause analysis

Logging a bare exception message is insufficient to classify failures in a distributed pipeline. Attach failure context to location and processing progress:

| Diagnostic data | Question answered |
| --- | --- |
| Job, operator, task/worker ID | Where did the failure occur? |
| Source, partition, offset/sequence | Which record or data slice is affected? |
| Event ID, key, schema version | Is this a poison record or a specific key? |
| Attempt count and retry delay | How often has it repeated; is there a retry storm? |
| Checkpoint ID, epoch, watermark | How far has the pipeline recovered? |
| Exception class, error code, root cause | Is it a data, logic, or dependency issue? |
| Trace/correlation ID | Do errors across source, operator, and sink belong to one request? |
| State size, queue occupancy, memory, CPU | Are there signs of congestion or resource exhaustion? |

### Key metrics to monitor

- Records accepted, rejected, quarantined, and DLQ write failures;
- Operator failure count by operator/version and partition;
- Retry attempts, retries exhausted, retry delay, and circuit breaker state;
- Task/job restart count and recovery duration;
- Checkpoint success/failure, duration, size, and age of the latest checkpoint;
- Source lag, uncommitted offsets, and replayed event count;
- Queue occupancy, backpressure time, throughput, and p95/p99 latency;
- Sink timeouts, transaction conflicts, duplicate suppressions, and partial batch failures;
- DLQ depth, oldest message age, and replay success rate.

Alert on rates and trends rather than raw counts alone. A trickle of rejected validation records may be normal; a sudden spike in rejections right after a deploy signals schema incompatibility. A single task restart may self-heal; repeated restart loops indicate an unresolved fault.

### Correlate instead of just counting

When multiple operators time out together, correlate timestamps against broker, database, network, and resource manager health. If only one partition fails on the same event ID, lean toward a record- or key-specific issue. If multiple partitions and dependencies fail together, lean toward a shared infrastructure incident.

## 14. Incident response workflow

A sequential playbook can be applied during incidents:

1. **Scope:** one event, one key, one partition, one task, or the whole job?
2. **Protect data:** verify source offsets, checkpoints, and sink commits; never ack data that has not been processed or durably quarantined.
3. **Classify:** record failure, operator failure, or infrastructure failure; mark transient, deterministic, or unknown.
4. **Mitigate:** apply backpressure, cap retries, trip circuit breakers, or pause sources if needed.
5. **Recover:** reject/DLQ, retry, restart task/region/job, restore checkpoint, or rebuild state.
6. **Verify:** check source lag, state consistency, output counts, duplicates, and DLQ state.
7. **Reconcile:** compare input, output, and sink state; resolve uncertain items.
8. **Close:** document root cause, recovery time, affected data, and preventive measures.

### Situation-based decision examples

| Symptom | Initial assessment | Action |
| --- | --- | --- |
| One event always fails parsing at the same offset | Record failure / poison record | Durable quarantine, commit offset per contract, resume partition if safe |
| Every event in an operator fails after a deploy | Operator bug or schema/state incompatibility | Stop task/job, preserve checkpoint, rollback/fix code, then restore/replay |
| Multiple workers time out calling the same database | Dependency/infrastructure failure | Backoff, circuit breaker, shed demand, inspect database and connection pool |
| A task restarts repeatedly with the same state snapshot | Deterministic state/operator failure | Stop restart loop, preserve snapshot/logs, investigate invariants and schema |
| Sink times out but may have committed | Unknown outcome | Look up transaction/idempotency key before retrying |
| Queue depth and heap grow over time | Slow consumer or unbounded state/queue | Apply backpressure, find bottleneck, bound admission, fix state growth |

## 15. Testing fault tolerance

Do not test only the happy path. Dataflow pipelines need controlled fault injection to verify isolation boundaries and recovery semantics.

| Scenario | What to verify |
| --- | --- |
| Malformed schema payload | Only that event is rejected/quarantined; valid events continue |
| Poison record in a partition | Bounded retries; durable DLQ; offset not committed prematurely |
| Operator throws deterministic exception | Task/job fails per policy; error is not swallowed to emit bad output |
| Dependency times out then recovers | Bounded backoff, retry succeeds, no retry storm |
| HTTP 429 / rate limit | Honors retry-after and reduces concurrency |
| Worker killed mid-processing | Restores checkpoint and replays only uncommitted work |
| Sink commits but response is lost | Retry does not produce duplicate side effects |
| Batch partial success | Only necessary items are retried or reconcilable |
| State backend unavailable | Checkpoint/write failures detected; state not falsely marked successful |
| Disk full or queue full | Backpressure/overflow policy protects resources and fires alerts |
| Temporary network/partition loss | Tasks recover and no source progress is skipped |
| New schema deployment | Old snapshot restores/migrates or deploy is safely blocked |

### Measuring recovery time

Measure:

- **Detection time:** from fault onset to system detection;
- **Mitigation time:** time to stop the failure from spreading;
- **Recovery time:** time until the pipeline processes stably again;
- **Data reconciliation time:** time to verify no data was lost or duplicated.

A successful task restart does not yet mean data is fully recovered. Confirm that source lag returns to normal, new checkpoints succeed, and outputs reconcile cleanly.

## 16. Common design pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Retrying every exception | Deterministic failures loop endlessly, retry storms | Classify errors and enforce a retry budget |
| Routing every error to DLQ | Masks operator bugs or infrastructure outages | Quarantine only per-record isolatable errors |
| Committing source offsets before durable processing/DLQ | Risk of data loss | Ack only after output or quarantine is confirmed |
| Restarting repeatedly on a deterministic error | Crash loops, stalled checkpoints | Stop restart loop, preserve diagnostics, fix root cause |
| Catching all `Throwable` and ignoring | Runtime continues with corrupted state | Catch only expected errors; let severe faults fail per supervision policy |
| Nested retries across layers | Call counts multiply exponentially | Assign one retry owner and share deadline/budget |
| Using `Thread.sleep` on event loops | Blocks workers and stalls the pipeline | Schedule retries asynchronously |
| Retrying batch after partial commit without idempotency | Duplicate side effects | Use transactions, per-item results, or idempotency keys |
| Treating restarts as a fix for memory leaks | Incident returns after some time | Fix state/queue growth and bound resources |
| Logging only the exception message | Cannot trace partition, offset, or root cause | Include event ID, operator, checkpoint, attempt, and trace context |
| Assuming checkpoints guarantee system-wide exactly-once | External sinks may still duplicate writes | Coordinate source, state backend, and sink commit protocol |

## 17. Self-check exercises

**Q1.** A malformed JSON payload consistently fails the same event at the same offset. What failure class is this typically, and how should it be handled?

*Answer:* Record failure/poison record. Do not retry indefinitely; write raw payload and metadata to a durable DLQ, then advance offsets per the source contract.

**Q2.** After a deploy, every event passing through an operator throws a `NullPointerException`. Should each event be sent to the DLQ?

*Answer:* No. The symptom points to an operator bug. Fail the task/job per policy, preserve checkpoints and source progress, fix the code, and then restore/replay.

**Q3.** A database times out, though it may have committed the transaction. Is retrying immediately safe?

*Answer:* Not if the operation is non-idempotent. Look up the transaction or retry using an idempotency key/version to prevent duplicate side effects.

**Q4.** A worker is killed while processing. Which states must be coordinated during recovery?

*Answer:* Operator state, source offsets/sequences, in-flight data if required by the runtime, epoch/checkpoint progress, and sink commit status.

**Q5.** A dependency returns a rate-limit error. Should the pipeline retry at maximum frequency or throttle?

*Answer:* Honor `retry-after`, apply backoff/jitter, cap concurrency, and propagate backpressure to avoid overloading the dependency further.

**Q6.** Why is a successful task restart insufficient proof that an incident is resolved?

*Answer:* You must confirm that state and source progress are consistent, replayed data suffered no loss or duplication, sink outputs are accurate, and the pipeline is producing new checkpoints.

## Key takeaways

**Record failures** typically belong to a single event and can be rejected or quarantined; **operator failures** stem from node logic or state and may require failing a task/job; **infrastructure failures** impact underlying resources or services and generally require failover, backoff retries, or restores. Always distinguish transient errors from deterministic ones before retrying.

A resilient pipeline requires clear isolation boundaries, a durable DLQ, bounded retries, backpressure, consistent checkpoints, and idempotent or transactional sinks. After a restart or replay, reconcile source progress, state, and output. Recovery is complete only when data is preserved and processing stabilizes—not merely when the process comes back up.
