# Spikes in Pending Messages in Streams

The Pending Entries List, abbreviated as PEL, tracks records delivered to a consumer group that have not yet been acknowledged. Rising pending counts can signal dead workers, slow downstreams, or ACKs failing to reach Redis. It can also be the expected effect of a batch/prefetch change while the system continues completing work normally.

Do not handle this by bulk-acknowledging entries just to flatten graphs. Know which stage messages are in, why they remain unACKed, and what data remains for recovery. This lesson uses Redis Streams with a Java invoice-processing service, focusing on distinguishing causes and recovering verified progress.

Illustrative commands and behavior use Redis 7.2 as baseline. Java clients, consumer frameworks, and batching/ACK mechanisms must be inspected against actual deployed configuration.

## 1. What Does Pending Mean and Not Mean?

Suppose:

```text
Stream: msg:{prod|commerce|orders|p07}:stream
Group: invoice-v1
Consumer: invoice-pod-a-worker-1
```

Consumer reads new messages:

```redis
XREADGROUP GROUP invoice-v1 invoice-pod-a-worker-1 COUNT 20 BLOCK 2000 STREAMS msg:{prod|commerce|orders|p07}:stream >
```

When delivered under tracked mode, records enter the group's PEL belonging to the receiving consumer. After business obligations complete:

```redis
XACK msg:{prod|commerce|orders|p07}:stream invoice-v1 1795900000000-0
```

The ID above illustrates shape only; applications must use the real message ID received from the Stream, never substituting a business event ID.

A pending entry can be:

- Work currently processing normally.
- Work waiting inside an application memory queue.
- Work orphaned after a consumer crashed.
- Business logic committed yet ACK was never sent or failed.
- Failing messages retrying or awaiting Dead Letter Queue (DLQ) transfer.

The PEL is not the count of messages unread by the group. Nor does it guarantee original payloads remain forever inside the Stream.

## 2. Verify the Spike Is Real and Scoped Properly

First clarify:

| Question | Why it matters |
|---|---|
| Did one group or multiple groups spike? | Each group keeps its own PEL for the same Stream |
| One partition or the entire topic? | Could be one hot key/tenant or one failing worker |
| One consumer or all consumers? | Distinguishes a crashed process from widespread downstream slowness |
| Did real Redis numbers rise? | Dashboards can double-count exporters or shift labels after rollout |
| Did work age increase too? | High pending with fast turnover differs from long-abandoned entries |

Never sum pending counts across independent groups and interpret that as unique unprocessed events. One event may sit pending across multiple pipelines with separate responsibilities.

Also never treat `XLEN` as pending count. Stream length includes both already-processed records and undelivered records within retained history.

## 3. Inspect Group, Consumer, and Pending State

First commands:

```redis
XINFO GROUPS msg:{prod|commerce|orders|p07}:stream
XINFO CONSUMERS msg:{prod|commerce|orders|p07}:stream invoice-v1
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1
```

View a detailed sample:

```redis
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1 - + 20
```

View pending items exceeding an illustrative idle threshold:

```redis
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1 IDLE 60000 - + 20
```

Or narrow to one consumer:

```redis
XPENDING msg:{prod|commerce|orders|p07}:stream invoice-v1 - + 20 invoice-pod-a-worker-1
```

Fields to inspect include total pending, owner, idle time, delivery count, and group progress. Never dump millions of entries in an initial investigation; take scoped samples first and expand as needed.

Group lag, when computable, shows undelivered entries as tracked by Redis. An undefined value must not be treated as zero. Pending and undelivered lag must be observed together.

## 4. Interpret Idle Time and Delivery Count Accurately

Pending idle time relates to the corresponding delivery/claim event, not when the business event originally occurred and not pod heartbeats.

An old message freshly claimed can show low idle time. A pod heartbeating normally does not reset idle timers for individual entries it holds.

Pending entries ordered by message ID are not ordered by idle time. The smallest ID in summary output is not necessarily the longest-idle entry. To measure end-to-end work age, use business timestamps or appropriate processing metadata.

Delivery count also does not always equal how many times the application called downstream. Re-reads, claims, and internal retries affect it differently. If exact business attempt counts are needed, define and measure them in the application.

Never use `XAUTOCLAIM` as a read-only inspection command. Claiming mutates ownership and tracking state; use `XPENDING`/`XINFO` for initial diagnosis.

## 5. A Rate Model Separating Transient Spikes from Stalled Progress

An approximate model for a group's PEL:

```text
pending rate of change
    ≈ new entries delivered
       - entries successfully ACKed
       - entries removed by other mechanisms
```

Claiming an existing pending entry does not create a new entry in the group-wide PEL; it transfers ownership. Yet excessive claiming can reduce useful completion throughput, thereby contributing to backlog growth.

Other removal mechanisms can shrink pending without business success, such as state cleanup or pruning entries whose payloads disappeared per version rules. Thus, shrinking pending must be tied to business outcomes rather than automatically celebrated as good news.

In steady state, a useful estimate is:

```text
average pending
    ≈ new delivery rate × average delivery-to-ACK duration
```

For example, 4,000 messages/second with a 0.2-second average delivery-to-ACK time yields roughly 800 average pending entries. A number like 800 is not automatically an incident. Compare against baseline, tail latency, and work age.

## 6. Root-Cause Isolation Matrix

| Observation | Hypothesis to check |
|---|---|
| Deliveries rise, commits drop, pending rises | Workers or downstream falling behind |
| Commits stay high, ACKs drop or errors rise | Confirmation path or ACK batching broken |
| One consumer holds most pending with no live process | Orphaned work lacking recovery |
| Pending spikes right after raising COUNT/prefetch | Local queue buffering too aggressively |
| Deliveries/claims rise while completions stay low | Claim/retry storm or poison messages |
| Undelivered lag rises while pending stays low | Missing readers or failing read path |
| Redis counts flat while dashboard spikes | Aggregation bug or exporter/label issue |
| Pending drops while missing-payload errors rise | Retention/cleanup breaking processing recoverability |

Rows are diagnostic directions, not conclusions from a single metric. Tie them to logs, traces, and actual worker states.

## 7. Cause One: Intake Exceeds Processing Capacity

`COUNT` limits read batch size, not concurrent task execution. If readers keep polling while executors are full, unstarted items already enter the PEL.

For example, eight readers each pulling up to 500 entries can bring thousands of items into application memory in one round. If the executor runs only 64 tasks and downstream slows, the rest wait in memory while their pending clocks keep ticking.

Measure:

- Running and queued task counts.
- Time from receipt to handler start.
- Processing and commit duration.
- Rejected tasks or enqueue errors.
- Batch/prefetch settings and active read loops.

Solutions may include capping in-flight work, pausing intake, shrinking batches, or aligning readers to capacity. Adding threads does not expand database connection pools, API quotas, or Redis capacity.

If pending rises after a change yet keeps turning over within SLO without unbounded memory growth, it may be a new prefetch steady state to evaluate. If pending and queue wait keep climbing, the system is accumulating work beyond sustainable capacity.

## 8. Cause Two: Slow or Failing Business Processing

Common culprits:

- Slow databases or exhausted database connection pools.
- External API timeouts/rate limits.
- Specific payload shapes causing heavy CPU work.
- Unbounded internal retries.
- Application locks or per-entity ordering serializing subsets of work.
- JVM pauses, thread exhaustion, or memory starvation.

Separate handler duration from pre-handler wait time. A worker using little CPU may be blocked waiting on downstream rather than lacking compute threads.

If certain data fails deterministically, immediate retries on the same payload make no progress. Apply error policies, backoff, and durable DLQ handoff under defined criteria before acknowledging the source.

Never ACK business errors just to shrink pending. Once acknowledged, the group may no longer have automatic redelivery for incomplete work.

## 9. Cause Three: Committed Yet ACK Failed to Complete

This scenario requires dedicated metrics. Business logic may succeed while the PEL keeps the entry because:

- An ACK future was created yet the caller never observed its outcome.
- A reactive publisher for ACK was never subscribed into the execution chain.
- Batch ACKs flush only on thresholds never reached or get dropped on shutdown.
- ACKs sit queued in a saturated executor.
- ACK connections are blocked or pool resources exhausted.
- Wrong key, group, or message ID was passed.
- Network, permission, or topology errors left ACKs without clear responses.

A conceptual Java chain:

```java
CompletionStage<Void> handle(StreamMessage message) {
    return business.processIdempotentlyAndCommit(message)
            .thenCompose(ignored -> redis.ack(
                    message.streamKey(),
                    "invoice-v1",
                    message.messageId()))
            .thenAccept(removed -> metrics.recordAckResult(removed));
}
```

These APIs represent application abstractions. Returned publishers/futures must be owned and observed by the orchestrator; never fire-and-forget them and assume the workflow finished.

If processing fails, the ACK step must not run automatically in a `finally` block. If commit succeeds while ACK fails, keep recovery intact and rely on idempotency upon redelivery.

## 10. Verify ACK Targets and Read Return Values

`XACK` uses the Redis Stream message ID, not an `eventId` inside the payload. It must target the exact Stream and group that delivered the record.

Questions to verify:

1. Does the key serializer emit the exact key bytes?
2. Did the group name accidentally vary per pod or version?
3. Was the message ID altered, truncated, or confused with a business ID?
4. Do batch ACKs include only committed items or the whole read batch?
5. Does the client read results and surface errors?

The return value is the count of pending entries removed. `0` can mean already ACKed earlier or mismatched ID/group/key; it does not prove business success. Cross-check processing state and other attempts.

ACK does not require the caller to still hold original ownership under an application-level exclusive lease. A stale worker may still run after a claim. Do not treat Redis ownership changes as canceling old tasks or preventing side-effect races.

## 11. Blocking Commands Can Starve ACK Paths

A reader may repeatedly issue `XREADGROUP BLOCK` on a connection while another task tries sending XACK on that same path. Without proper isolation, ACKs can stall behind a fresh blocking command.

Likewise, a shared pool whose leases are all held by blocking readers can leave no connections for ACKs. Redis stays healthy yet pending fails to drop at commit pace.

Measure intervals:

```text
commit finishes
    -> ACK scheduled
    -> connection borrowed / command sent
    -> ACK response received
```

Measuring only from command dispatch misses a huge ACK queue sitting ahead of it.

You can dedicate connections/pools to blocking readers versus short commands, cap reader counts, and keep ACK resources alive until eligible tasks drain during shutdown.

If workers execute read–process–ACK sequentially before reading again, resource models differ. Not every worker needs identical connection counts; evaluate concurrency and when blocking commands begin.

## 12. Cause Four: Dead Consumers Lacking Recovery

Consumer names do not automatically lose pending state when sockets close. New pods with different names reading only `>` will not automatically reclaim old pods' pending work.

Signs:

- An old consumer holds many entries with high idle times.
- No matching instance remains running on the platform.
- New consumers keep processing fresh messages normally.
- Zero claim rate or missing recovery handlers.

Correlate consumer names with instances/workers and rollout timestamps. Names should distinguish running processes; multiple processes sharing one name obscure ownership and metrics.

Never delete a consumer holding pending entries just to tidy dashboards. Deleting state can break normal recovery paths for those entries. Process or transfer pending ownership first, then prune obsolete consumers.

## 13. Recover Pending Entries with Bounded XAUTOCLAIM

Example command:

```redis
XAUTOCLAIM msg:{prod|commerce|orders|p07}:stream invoice-v1 invoice-pod-b-worker-1 60000 0-0 COUNT 20
```

It finds entries idle past the threshold and transfers ownership to the recovering consumer. The 60-second mark is illustrative; pick thresholds based on valid processing time, tail latency, JVM pauses, downstream timeouts, and desired recovery time.

A recovery loop must:

1. Use the returned cursor to continue scanning.
2. Not treat an empty batch as finished while the cursor points onward.
3. Cap claim batch sizes, concurrency, and per-pass duration.
4. Run the same idempotent handler used on the fresh-message path.
5. ACK only after commit or verified completion.
6. Record missing-payload entries and uncompletable failures.

In Redis 7.2, auto-claim can identify and purge PEL entries whose source payloads disappeared, returning corresponding info in the reply. Handle the reply structure matched to your version and client, never turning orphan cleanup into false business success.

Claiming does not halt the old worker. If the worker was merely slow or briefly partitioned, both may execute concurrently. Idempotency, unique constraints, or version checks at target systems remain mandatory.

## 14. Claiming Too Early Triggers Retry Storms

An idle threshold shorter than normal processing time creates a chain:

```text
A receives message and takes long to process
B claims it as idle threshold trips
A is still running
C claims again shortly after
multiple competing attempts load downstream further
```

Group-wide PEL size does not necessarily rise solely from ownership transfers, yet effective throughput drops and fresh messages keep piling up.

Track claim rates, delivery counts, duplicate detections, and true commits. Never count every handler invocation as a completed unit of work.

Retry backoff and claim thresholds are distinct policies. Streams do not automatically schedule hidden delays until future timestamps like every other broker type. If scheduled retries are needed, design durable storage, handoff, and recovery for them.

## 15. Idempotency Distinguishes Unprocessed Work from Lost ACKs

A redelivered message may be unprocessed or already committed before a crash. Redis does not know how external database transactions ended.

A common pattern:

```text
BEGIN DATABASE TRANSACTION
    insert (handlerName, eventId) into unique-constrained table if absent
    if newly inserted: apply business changes
COMMIT
XACK exact Stream, group, and message ID
```

Processing markers and business mutations must share the appropriate transaction. Setting a Redis "done" key before database commit can skip work; setting it after commit leaves a duplicate window.

If side effects hit external APIs, use idempotency keys or reconcile uncertain outcomes per API contract. Timeouts never prove side effects did not run.

Once durable evidence confirms a set of events completed, you can run a matching ACK reconciliation path. Never infer every pending item on a consumer committed merely from checking a few samples.

## 16. Retention Can Strip Payloads Needed for Recovery

Stream trimming, XDEL, TTLs, or eviction can remove payloads before pending items finish processing. The PEL does not retain an independent copy of payloads forever.

Inspect a specific ID:

```redis
XRANGE msg:{prod|commerce|orders|p07}:stream 1795900000000-0 1795900000000-0 COUNT 1
```

If the record is gone, locate recovery sources such as outboxes, event stores, or business tables per procedure. Never ACK and report false success for work lacking payload to execute.

Retention must cover downtime, backlog age, catch-up duration, and committed replay windows. Aggressive trimming to shrink Stream length makes pending incidents harder to recover.

Simultaneously protect other groups. One group finishing and ACKing does not permit deleting records while another group still needs them. History pruning must account for both undelivered tails and active pending windows.

## 17. Shed Load and Recover Without Starving New Work

After fixing the root cause, spare capacity is required to burn down the backlog. An estimate for genuinely remaining work:

```text
catch-up time
    ≈ remaining work / (completion capacity - intake rate)
```

For example, 120,000 items at 600/second intake and 900/second sustained completion yield 300/second surplus, roughly 400 seconds if assumptions hold.

Do not plug raw pending counts into the formula when many entries already committed and only await ACKs. Measure confirmation/reconciliation throughput instead of re-running side effects like brand-new work.

You can budget capacity split between recovery and fresh messages. If per-partition/entity ordering is required, prioritize older entries or enforce version checks; multiple consumers in one group do not preserve completion order automatically.

While throttling intake, undelivered lag may rise. Stay within retention windows and never trade an uncontrolled memory queue for silent trim data loss.

## 18. Shutdown and Rollout Must Preserve the Confirmation Path

An appropriate sequence:

1. Stop taking new work.
2. Stop or wake blocking readers via client mechanisms.
3. Wait for in-flight tasks within the shutdown deadline.
4. Send/flush ACKs for eligible completed tasks.
5. Leave incomplete items for recovery per policy.
6. Close ACK resources and clients last per ownership.

Closing the connection factory before tasks finish committing drops final ACK batches. Acknowledging everything blindly on exit drops incomplete business work.

A rollout showing a brief pending bump that drains smoothly can be expected. Pending items piling up across generations of dead consumers after every rollout signal incomplete draining/recovery logic.

## 19. Ways to Make Graphs Pretty While Breaking Data Guarantees

| Action | Risk |
|---|---|
| XACK all unreconciled IDs | Drops redelivery path for incomplete work |
| Use NOACK to clear pending | Discards tracking and recovery guarantees |
| Delete and recreate the group | Loses current progress and pending state |
| Recreate group at `$` after errors | Can skip backlog history needing processing |
| Delete consumers holding pending items | Breaks normal claim/processing paths |
| Trim aggressively or set short Stream TTL | Destroys payloads and state needed for recovery |
| Arbitrarily slash min-idle | Triggers overlapping attempts and duplicate load |

Every state-changing action must stem from verified business outcomes or defined handoff policies, never merely wanting pending counts to hit zero.

## 20. Evidence Confirming the Incident Is Resolved

You must observe:

- Commit and ACK rates delivering steady progress.
- Pending counts and work age shrinking or returning to valid baselines.
- Undelivered lag not exceeding committed capacity/retention.
- Dead workers' pending work recovered prior to cleanup.
- Duplicates handled safely without hot claim loops.
- ACK errors, missing payloads, and DLQs monitored separately.
- Application memory and executor queues no longer climbing.
- Controlled rollout or worker-kill tests in isolated environments no longer causing runaway backlogs.

Logs/traces should link event ID, Stream, message ID, group, consumer, and commit/ACK results. Metrics use bounded labels like topic, group, and partition, avoiding a time series per message.

A pending spike is a prompt to trace responsibility from delivery through confirmation. Separating prefetch, processing, ACK, and recovery lets operations teams drain backlogs through real business completion rather than erasing signs of waiting work.