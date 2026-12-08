# Monitoring Processing Latency and Recovering After Client Crashes

A Redis Streams pipeline can still accept reads and writes normally while business outcomes lag by tens of minutes. Conversely, a consumer may stop producing acknowledgements simply because no new messages arrived, not because it died. To tell these cases apart, connect Redis metrics with application timestamps and an unfinished-work recovery flow.

This lesson uses an invoice service reading order events from a Stream, processing them in Java, and writing results to a database. The goal is to know where messages wait, detect processes no longer making progress, transfer pending entries safely, and measure system catch-up time after an incident.

## 1. State Model to Observe

Suppose the partition under inspection has:

```text
Stream: msg:{prod|commerce|orders|p07}:stream
Group: invoice-v1
Consumer A: invoice-pod-a-worker-1
Consumer B: invoice-pod-b-worker-1
```

A message passes through these states:

```text
Producer creates event
    -> Redis accepts and stores record
    -> Group has not yet delivered record
    -> Redis delivers to consumer, adds to PEL
    -> Task waits or runs in application
    -> Business logic commits
    -> XACK processed by Redis
```

PEL is the Pending Entries List—records delivered to but not yet acknowledged by the group. A pending entry may be processing normally, waiting in a thread pool, abandoned after a process crash, or business-committed with a failed ack.

Therefore, pending does not equate to error. What matters is count, age, rate of change, and correlation with business results.

If a consumer dies after receiving records, Redis does not automatically hand all of its pending entries to another consumer's next `>` read. Consumer identity in a Stream is also not a connection session that vanishes when a socket closes. The system must actively recover pending entries.

## 2. Defining Latency by Timestamps

A generic metric named `message_latency` easily misleads. Define start point, end point, and unit before collecting.

| Duration | Start and End Milestones | Question Answered |
|---|---|---|
| Pre-Redis latency | Business event occurs until producer writes Redis | Are the outbox or producer slow? |
| Delivery wait | Written to Redis until consumer receives | Does the group have undelivered backlog? |
| In-app wait | Consumer receives until handler starts executing | Are thread pools and local queues overloaded? |
| Business processing | Handler starts until commit or terminal outcome | Are downstream services or logic slow? |
| Acknowledgement | Sending `XACK` starts until reply arrives | Are the Redis path and client slow? |
| End-to-end business latency | Event occurs until business outcome completes | How long must users wait? |

Never add or subtract p99 values to infer another interval's p99. For example, end-to-end p99 minus processing p99 does not equal wait-time p99. Measure every interval per observation and aggregate with proper histograms.

For redelivered messages, each attempt has its own attempt latency, while business age still counts from the original timestamp. A retry finishing in 20 ms may be processing an event that waited three hours.

### 2.1. Wall Clocks and Monotonic Clocks

Timestamps like `occurredAt` and `publishedAt` help correlate multiple services, yet suffer from clock skew. Synchronize clocks and track skew if using them to evaluate SLOs.

Auto-generated message IDs usually contain a time component tied to Stream insertion. However, they do not replace all business timestamps: IDs can be supplied manually, server clocks can shift, and events may sit long at producers before being written. Never treat the millisecond component of a message ID as an absolute measurement without stating assumptions.

Inside a Java process, use `System.nanoTime()` for local processing durations:

```java
long started = System.nanoTime();
try {
    processAndCommit(message);
    processingTimer.recordSuccess(System.nanoTime() - started);
} catch (RuntimeException ex) {
    processingTimer.recordFailure(System.nanoTime() - started);
    throw ex;
}
```

Metric APIs in the example are pseudocode. `nanoTime()` suits measuring elapsed differences within one process; never compare its raw value across machines or emit it as a business timestamp.

With async processing, stop the timer when the business transaction or future completes, not merely when submitting the task to an executor.

## 3. Metrics Required in the Application

Redis sees only commands and Stream state. It does not know whether an invoice committed or a transfer API actually succeeded.

An application metric set should include:

- Intake rate of new messages vs. recovered messages.
- Running tasks, in-memory queued tasks, and tasks rejected due to exhausted capacity.
- Processing durations for successes, failures, and downstream waits.
- Business outcomes committed or confirmed complete.
- Previously processed events caught by idempotency.
- Acknowledgement failures after commit.
- End-to-end latency and age of unfinished events.
- Claim, retry, and DLQ transfer rates.
- Timestamp of most recent useful progress per worker or partition.

Process liveness and business progress are distinct signals. A worker still sending heartbeats while stuck on downstream calls may finish zero work. A worker producing zero `XACK`s while ingress is idle may be completely healthy.

Never put per-message event IDs or order IDs into metric labels; time-series cardinality will explode uncontrollably. Those IDs belong in logs or traces. Metrics should use bounded label sets like topic, group, partition, and outcome type; rapidly churning pod identities also need appropriate collection policies.

## 4. Reading Redis State by Specific Question

### 4.1. What Does the Stream Still Retain?

```redis
XINFO STREAM msg:{prod|commerce|orders|p07}:stream
```

This reveals length and retained history range. It does not tell how much unfinished work a specific group has. `XLEN` likewise counts all records currently in the Stream, including records already processed by every group.

### 4.2. Is the Group Keeping Up with Ingress?

```redis
XINFO GROUPS msg:{prod|commerce|orders|p07}:stream
```

Watch consumer count, pending count, and lag when lag is available and meaningful in the current state. Lag reflects undelivered items as Redis tracks them, excluding full wait times or external business progress.

In some cases—such as certain read-position settings or historical states—lag may be undetermined. Never interpret a missing value as zero.

### 4.3. Which Consumer Holds Work?

```redis
XINFO CONSUMERS msg:{prod|commerce|orders|p07}:stream invoice-v1
```

Consumer lists tie pending counts to instance names. Idle and inactive fields have semantics and support that vary by Redis version. Never assume an idle field equals time since the last successful business outcome.

Read commands can update interaction timestamps without producing business results. Combine Redis info with application heartbeats and last commit timestamps.

### 4.4. What Is the State of Pending Entries?

```redis
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1 - + 20
```

The summary form shows pending scale and breakdown by consumer. The detailed form gives ID, owner, idle time, and delivery count for returned items.

On versions supporting the `IDLE` option, search for entries past a threshold:

```redis
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1 IDLE 60000 - + 20
```

All threshold times in the examples above are in milliseconds. The command returns only a slice matching the limit and range; it does not prove no older items or more failures exist outside that sample.

Ordering by message ID is not strict ordering by idle time. A very old record recently claimed can have low idle time, while a newer record held long has high idle time. To track maximum business age, use timestamp data or supplementary indexes rather than inspecting just the first few message IDs.

## 5. Distinguish Lag, Pending, and Business Latency

Three scenarios have distinct signatures:

| Symptom | Undelivered Lag | Pending | Business Outcomes |
|---|---|---|---|
| Too few consumers reading | Rises | Can stay low | Completion rate below ingress |
| Reads too fast, downstream stalls | Can stay low | Rises | Latency and in-memory tasks rise |
| Commit succeeds, ack fails | Can stay low | Rises or stays high | Business outcomes keep rising, ack errors rise |

Alerting only on pending can miss the first case. Alerting only on lag can miss the second case. Counting only commits can miss the third case even as it prepares to cause widespread redeliveries.

Monitor partitions individually as well. Overall system capacity may look healthy while one hot routing key slows partition `p07`. Adding workers to other partitions will not clear that bottleneck, especially when `p07` must run sequentially to keep order.

## 6. Design Alerts Tied to Service Commitments

An illustrative SLO is that most events must produce an invoice within one minute, and no valid event may be left behind past the committed recovery window. Concrete numbers must come from business requirements and system capacity.

Alerts should combine time-based conditions:

```text
Ingress or backlog exists to process
AND zero useful progress over a sufficiently long window
```

Or:

```text
Unfinished job age exceeds threshold
AND does not decrease across multiple observations
```

Never conclude a process died from a single brief measurement. Conversely, a single very old item in a financial system may merit investigation even if total pending is small.

Signals to include:

- End-to-end latency breaching SLO over a sustained window.
- Pending idle time exceeding valid recovery threshold.
- Pending items exist while the claim loop is not running or making progress.
- Backlog exists with no active workers available for a partition.
- Surge in ack errors after commit.
- Spike in failure or DLQ transfer rates.
- Missing data when re-reading pending entries.
- Remaining retention window smaller than estimated catch-up duration.

A heartbeat only proves the process can still execute the heartbeat path. Never let it substitute for checking actual processing progress.

## 7. What Happens When a Client Crashes?

Suppose consumer A receives three messages:

```text
M1: not yet started processing
M2: transaction running, not committed
M3: committed but not yet XACKed
```

Process A stops abruptly. Redis may still list all three in A's PEL. Consumer B calls:

```redis
XREADGROUP GROUP invoice-v1 invoice-pod-b-worker-1 COUNT 20 BLOCK 2000 STREAMS msg:{prod|commerce|orders|p07}:stream >
```

That command fetches new records for the group without taking A's three pending entries. If the application has only this read loop, M1, M2, and M3 can stay stranded indefinitely while the new worker processes new messages.

An active recovery path is required:

```text
detect eligible pending entries
    -> transfer ownership to recovery worker
    -> run idempotent handler
    -> commit or confirm already completed
    -> XACK
```

Absolute proof that A died is not required before claiming. However, policy must tolerate A merely being slow, partitioned, or paused in JVM GC before resuming. Claiming changes ownership in Redis without canceling an executing task on A.

## 8. Recovering with XAUTOCLAIM

With Redis supporting `XAUTOCLAIM` since version 6.2:

```redis
XAUTOCLAIM msg:{prod|commerce|orders|p07}:stream invoice-v1 invoice-pod-b-worker-1 60000 0-0 COUNT 20
```

The command finds pending entries idle at least 60 seconds and transfers eligible items to consumer B. Sixty seconds is illustrative; choose the threshold from valid processing distributions, JVM pauses, downstream timeouts, and target recovery times.

Thresholds shorter than normal processing times trigger overlapping execution. Thresholds too long delay recovery after real worker crashes. Observed p99 or tail latency is only one input; unusually long tasks still need dedicated policies.

### 8.1. Cursors and Bounded Scan Loops

`XAUTOCLAIM` returns a cursor to resume scanning. The recovery loop should:

1. Start a scan pass at `0-0`.
2. Process returned records through the standard idempotent handler.
3. Pass the returned cursor into the next call.
4. End the pass when the cursor returns `0-0`; schedule the next pass periodically.
5. Cap record counts or recovery time per pass so recovery does not starve all capacity.

An empty returned batch does not always mean the scan finished. Always inspect the cursor. Also avoid resetting to `0-0` after every batch and ignoring the cursor, which re-scans the same range and recovers inefficiently.

Result formats and reporting of entries with deleted payloads differ across Redis versions. Clients must decode according to the supported version; missing payloads must be logged as data issues, never as processing successes.

### 8.2. Claim Is a State-Mutating Operation

Never run `XAUTOCLAIM` or `XCLAIM` solely to gather metrics. Claiming modifies owner, idle timestamp, and potentially delivery counters depending on options. Use `XPENDING` and `XINFO` for observation; use claiming only inside controlled recovery paths.

Application heartbeats do not automatically reset per-entry PEL idle time. If valid work legitimately runs long, pick an appropriate threshold or build explicit progress and execution-authority tracking. Never assume an active heartbeat prevents that job from being claimed.

## 9. Reclaiming a Consumer's Own Pending Entries

When a consumer keeps its exact previous identity, it can read pending entries already owned by itself using a historical ID instead of `>`:

```redis
XREADGROUP GROUP invoice-v1 invoice-pod-a-worker-1 COUNT 20 STREAMS msg:{prod|commerce|orders|p07}:stream 0
```

This read mode has different semantics from reading new messages. Paginate by returned IDs and enforce retry policies to avoid tight-looping on the same failing entry.

If restarts mint new consumer names, reading pending for the new name will not reclaim entries under old names. Claiming or explicit handoff mechanics are required then.

An easily missed scenario is a lost `XREADGROUP` response: Redis delivered the record and added it to the PEL, yet the client never received the payload. Reconnecting and reading only `>` leaves that record stranded. Periodic pending reads or claim loops catch jobs the worker never knew it received.

## 10. Reprocessing Must Be Safe Against Existing Side Effects

Upon recovery, M1 and M2 may require business execution while M3 already has results. The new worker cannot reliably tell them apart from the PEL alone.

A pattern for relational databases:

```text
BEGIN TRANSACTION
    insert (handlerName, eventId) into table with unique constraint if absent
    if newly inserted: apply business change in same transaction
    if already present: do not reapply side effect
COMMIT
XACK
```

The deduplication marker must share the transaction with the business update to close the gap between states. A Redis key written before or after database commit does not create cross-system atomicity.

For external APIs, use an idempotency key supported by the target or query/reconcile ambiguous outcomes. Timing out after a transfer call does not prove the transfer never ran.

If the old worker wakes up after being claimed, two workers can execute concurrently. Unique constraints, version checks, or target-side idempotency must protect side effects. Where strict exclusivity per authority generation is needed, use fencing tokens verified by the destination; lease duration alone cannot stop an old worker.

Never acknowledge in `finally`. Acknowledge only after business logic commits, prior processing is confirmed, or responsibility has been durably handed off to a DLQ or designated downstream system.

## 11. Integrating Read and Recovery Loops in Java

An application architecture can consist of:

```text
new-message reader
    -> fetches new records within capacity limits

recovery scanner
    -> claims eligible pending entries within recovery budget

bounded processing executor
    -> executes the same idempotent handler
    -> commits successfully then acknowledges

metrics and health reporting
    -> records latency, outcomes, progress, and errors
```

Pseudocode:

```java
void processOne(StreamMessage message) {
    long startNanos = System.nanoTime();
    try {
        businessHandler.processIdempotentlyAndCommit(message);
        metrics.businessCompleted(message.origin(),
                System.nanoTime() - startNanos);
    } catch (RuntimeException processingFailure) {
        metrics.businessFailed(message.origin(),
                System.nanoTime() - startNanos);
        retryPolicy.recordFailure(message, processingFailure);
        return; // Never acknowledge an unfinished job.
    }

    long ackStartNanos = System.nanoTime();
    try {
        redis.ack(message.streamKey(), "invoice-v1", message.id());
        metrics.ackCompleted(System.nanoTime() - ackStartNanos);
    } catch (RuntimeException ackFailure) {
        metrics.ackFailedAfterCommit();
        ackRetry.record(message, ackFailure);
    }
}
```

This snippet illustrates responsibility boundaries. Retry recording, ack retries, DLQ transfers, and metric collection must have appropriate durability; never assume an in-memory list survives process death.

Both new and claimed records should pass through the same business rules. Having a separate recovery path that skips schema validation or idempotency causes bugs that surface only during recovery.

Blocking read loops require suitable connections and timeouts in the Redis client. Do not expect a connection occupied by `XREADGROUP BLOCK` to concurrently handle all acks. Client command timeouts must exceed the BLOCK window plus network margin; repeated timeouts caused by misconfiguration create unwanted reconnects and pending entries.

Redis Cluster also requires keys in multi-Stream commands to share a slot. With partitions residing across different slots, separate read loops routed properly by the Cluster client are usually needed. Track blocking connection counts as partition and group counts grow.

## 12. Pacing Recovery to Catch Up

Recovery balances two goals: clearing old work while continuing to serve new ingress. Fetching too aggressively while downstream remains slow grows pending counts and application memory faster than completion rate.

A simple estimate:

```text
catch-up time ≈ backlog / (completion capacity - ingress rate)
```

This formula only makes sense when completion capacity exceeds ingress and all terms use the same work units.

For example, with 900,000 remaining records, ingress at 1,000 records/sec, and sustainable completion at 1,500 records/sec, spare capacity is 500 records/sec, yielding roughly 1,800 seconds—30 minutes—to catch up. Retries, partition hot spots, and downstream variance can lengthen this.

Counting reads or handler invocations does not reflect useful completion capacity. A retry storm can drive many execution attempts while barely reducing remaining work.

Budget recovery explicitly: claims per second, concurrent tasks, in-memory pending entries, and capacity share reserved for new work. If the domain requires strict per-partition ordering, recover older items first and coordinate a single sequential owner; consumer groups do not preserve completion order across parallel workers.

## 13. Runbook for Latency Alerts

An investigation sequence:

1. **Determine scope.** Is one partition, one group, one tenant, or the entire system affected? Is new ingress arriving?
2. **Check business outcomes.** Did commit rates and end-to-end latency actually degrade, or did metrics merely drop out?
3. **Compare lag vs. pending.** Is reading falling behind, or are reads happening without completing?
4. **Correlate consumers with processes.** Are pods running, heartbeats fresh, and progress advancing? Are there JVM pauses, exhausted threads, or depleted connection pools?
5. **Inspect downstream.** Did database or API errors, latency, quotas, or timeouts spike?
6. **Inspect Redis and network.** Are resources, persistence, replication, slot migrations, or reconnects abnormal?
7. **Recover within bounds.** Claim eligible entries, run the idempotent handler, and watch completion rate.
8. **Evaluate the data window.** Is retention sufficient to catch up? Have payloads been trimmed or lost?

Additional Redis diagnostic commands:

```redis
INFO commandstats
INFO memory
INFO persistence
INFO replication
SLOWLOG GET 10
LATENCY LATEST
```

`LATENCY` data depends on latency monitoring being configured. The slow log primarily reflects execution time inside Redis, not total duration including network, client queues, business waits, and downstream calls. Redis showing zero slow commands can still accompany a slow processing pipeline.

Avoid scanning all detailed data or logging bulk payloads just to refresh dashboards frequently. Use bounded queries and drill down only when investigating a specific scope.

## 14. Actions That Easily Make Things Worse

| Action | Risk | Better Approach |
|---|---|---|
| Acknowledge all pending entries to clear charts | Erases redelivery path for unfinished work | Investigate, recover, or transfer durably to DLQ |
| Delete a consumer still holding pending entries | Can break normal claiming paths for those entries | Transfer ownership or drain pending entries before cleanup |
| Delete and recreate a group | Loses progress state; risks skipping or mass re-reading | Keep group, fix read paths and recover |
| Auto-create group at `$` on any NOGROUP error | Can skip existing history | Investigate cause and pick start position deliberately |
| Set min-idle very low | Multiple workers apply the same side effect concurrently | Base on processing time distributions and idempotency |
| Increase COUNT and threads without limit | Shifts bottleneck to memory, connection pools, and downstream | Bound in-flight work and pace intake |
| Use short TTL to shrink Stream memory | Drops both data and group state | Set retention and capacity based on recovery needs |

When a group truly does not exist, treat that as a critical state change rather than a transient connection glitch to ignore. Initialization must distinguish "group already exists", wrong key type, permission errors, and accidental deletion.

## 15. Data Conditions for Successful Recovery

The PEL does not retain payloads independently forever. Trimming can remove records still pending or unread by slow groups. TTL or eviction can erase the entire Stream key. Therefore, the retention window must cover downtime, detection time, catch-up time, and the committed replay horizon.

For example, an incident detected after 20 minutes, fixed in 40 minutes, and needing 30 minutes to catch up may outlast one hour of history, especially if traffic surges during recovery. Size for peak traffic with adequate margin.

Persistence and replication also affect recovery. An `XADD` acknowledged by the primary may not yet sit safely across all desired persistence and replication tiers. Conversely, losing recent `XACK` state during failover can cause redeliveries. Designs should maintain a replay source for missing data and idempotency for duplicates.

If an entry needing processing lacks its payload, never acknowledge it as business success. Record lost recovery capability from the Stream, locate data in an outbox or source of truth, and reconcile per defined procedures.

## 16. Verifying with Deliberate Stop Points

These scenarios test both monitoring and recovery:

1. Stop a worker right after reading: pending entry is detected and claimed after the expected threshold.
2. Stop after commit but before `XACK`: new worker reclaims without repeating the side effect.
3. Drop a read response: message already placed in the PEL is still found.
4. Let a task run longer than the idle threshold: overlapping execution does not violate business constraints.
5. Let backlog build solely in the undelivered portion: alerts do not rely exclusively on pending counts.
6. Slow down downstream while Redis stays fast: dashboards show rising processing times and application queues.
7. Trigger ack failures after commit: metrics separate them from business failures, and idempotency protects redeliveries.
8. Make one partition hot: per-partition metrics expose skew hidden by system-wide averages.
9. Recover a large backlog: recovery budgets keep live traffic within accepted SLOs.
10. Expire retention before catch-up completes: system flags missing data and triggers reconciliation instead of reporting false success.

A reliable recovery flow must be measurable from the moment progress stalls until business outcomes are fully confirmed. Redis supplies Stream progress, the PEL, and claim commands; the application supplies timestamps, idempotency, load bounds, and completion evidence. When those halves connect, client crashes become detectable, recoverable, and verifiable events.
