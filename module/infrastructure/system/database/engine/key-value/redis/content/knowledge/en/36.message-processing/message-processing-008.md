# Backpressure, Backlog, and Memory Limits

## 1. Queues Absorb Bursts, Not Capacity Deficits

A service receives 2,000 jobs per second while workers complete only 1,500 jobs per second. Redis can keep accepting messages for a while, making ingestion appear fast. Yet every second adds roughly 500 unfinished jobs. Latency and memory will continue climbing unless something changes.

**Backlog** is the volume of accepted jobs that have not yet reached a terminal outcome per contract. **Backpressure** is the mechanism sending low-capacity signals from processing back to intake to slow down acceptance. **Memory limits** are resource boundaries that must be protected before servers or application processes enter unrecoverable states.

In Redis, this touches Streams, consumer groups, PEL, retry schedules, retention, memory configuration, and queues inside Java clients simultaneously. Setting a `MAXLEN` number or adding workers alone does not make a controlled system.

After this lesson, learners will be able to:

- Calculate backlog growth rate and time remaining before memory budgets run out.
- Distinguish Stream length, undelivered messages, and delivered-but-unacked messages.
- Bound new intake, concurrency, and waiting data at every layer.
- Choose retention aligned with consumer groups' processing responsibilities.
- Explain why eviction or trimming does not replace admission control for work that must be kept.
- Respond when load exceeds capacity without silently losing messages.

## 2. Modeling Ingress Rate and Completion Rate

Let:

| Symbol | Meaning |
| --- | --- |
| `λ` | New jobs accepted per second |
| `μ` | Jobs reaching terminal outcomes per second |
| `B(t)` | Remaining backlog jobs at time `t` |
| `b` | Average incremental memory per backlogged unit, measured under specific conditions |

Over a sufficiently short interval with relatively steady rates:

```text
B(t + Δt) ≈ max(0, B(t) + (λ - μ) × Δt)
```

If `λ > μ`, backlog grows. If `λ = μ`, the system has zero spare capacity to drain existing backlog. To shrink backlog, you need a period where `μ > λ`.

With `λ = 2,000`, `μ = 1,500` jobs/sec:

```text
backlog growth = 500 jobs/sec
               = 30,000 jobs/minute
```

Suppose empirical measurement shows each backlogged job adds roughly 2,048 bytes and 256 MiB of budget remains for this growth:

```text
memory growth ≈ 500 × 2,048 = 1,024,000 bytes/sec
time remaining ≈ 268,435,456 / 1,024,000
               ≈ 262 seconds, about 4.4 minutes
```

This is an operational estimate under assumed rates and sizes, not a guaranteed OOM timestamp. Varying payloads, PEL growth, buffers, or persistence can make reality worse.

If 300,000 jobs are backlogged and intake drops to 1,000/sec while completion stays 1,500/sec:

```text
drain time ≈ 300,000 / (1,500 - 1,000)
           = 600 seconds
```

Do not divide `B / μ` while new jobs keep arriving; the capacity actually draining backlog is `μ - λ`.

## 3. Measure Backlog in the Right States

A message-processing system can hold work in multiple places:

```text
Producer/outbox
      ↓
Undelivered in Stream
      ↓
Delivered, unacked in PEL
      ↓
Running or waiting in JVM worker
      ├── Completed
      ├── Waiting retry schedule
      └── Error/reconciliation queue
```

If a worker ACKs the source message after handing off to a retry schedule, the job leaves the PEL while business processing remains unfinished. Thus, business backlog cannot be inferred from a single Redis counter.

| Metric | What It Shows | What It Does Not Directly Show |
| --- | --- | --- |
| `XLEN` | Entries currently retained in Stream | Unfinished jobs count |
| Group `lag` | Estimated undelivered entries for group | Delivered entries processing slowly |
| Group `pending` or PEL | Entries delivered but not yet ACKed | Succeeded business side effects |
| Retry member count | Jobs waiting to rerun | New undelivered jobs |
| Executor queue | Work waiting inside worker process | All remaining work in Redis |
| Oldest job age | How long a job has waited | Exact root cause of delay |

Basic status inspection commands:

```redis
XLEN jobs:{invoice:p07}:ready
XINFO GROUPS jobs:{invoice:p07}:ready
XPENDING jobs:{invoice:p07}:ready invoice-workers
XPENDING jobs:{invoice:p07}:ready invoice-workers - + 10
XINFO CONSUMERS jobs:{invoice:p07}:ready invoice-workers
```

In Redis 7.0 and later, `XINFO GROUPS` includes `entries-read` and `lag`. Lag can be `NULL` when Redis cannot determine it due to group creation/reset history or entry deletion. Never convert `NULL` to 0 on dashboards. See interpretation details in [XINFO GROUPS](https://redis.io/docs/latest/commands/xinfo-groups/).

A group with lag 0 and pending 100,000 can still be processing very slowly: workers pulled work out of "undelivered" without finishing it. Autoscaling solely on lag can miss this scenario.

Multiple groups on one Stream also complicate addition. One entry can represent unfinished work for two groups yet only one source event. Separate "per-group processing volume" from "unique business items" instead of summing everything under one metric.

## 4. Job Age Often Matters More Than Count

A backlog of 10,000 tasks taking 1 millisecond each differs vastly from 10,000 tasks calling a 2-second API. Similarly, a small queue count can still hide one job stuck for hours.

Store meaningful timestamps in the envelope or state:

```json
{
  "jobId": "invoice-902",
  "createdAt": 1795968000000,
  "acceptedAt": 1795968000100,
  "deadlineAt": 1795968060000,
  "payloadRef": "invoice-payload/902"
}
```

Age can be measured from creation or from system acceptance; state explicitly which anchor is used. Auto-generated Stream IDs reflect Redis insertion order/time, not when the business event originated at the source.

Additional metrics:

- Oldest undelivered entry age per group.
- Oldest pending age and time since last delivery.
- Percentile latencies from acceptance to terminal outcome.
- Retry schedule lag relative to `dueAt`.
- Rate of jobs exceeding deadlines.

Never use the oldest entry retained in the Stream as backlog age if every group already finished it and it remains solely for retention. Also do not equate PEL idle time with total business age.

In steady state under valid assumptions, Little's Law relates average items in system, completion rate, and average residence time: `L = λ × W`. That relationship sanity-checks metrics, yet does not turn a system with unbounded backlog growth into a steady-state system.

## 5. Backpressure Must Propagate to Intake

If consumers slow down reads while producers keep writing without bound, pressure simply shifts to Redis. If Redis rejects writes while producers buffer requests in an unbounded JVM queue, pressure shifts to producer memory.

A closed-loop feedback path can look like:

```text
Slow workers / growing backlog / falling memory
                 ↓
Admission controller lowers intake budget
                 ↓
Producer throttles, waits boundedly, or rejects
                 ↓
Client receives explicit status and retry policy
```

Options when no capacity remains to accept more:

| Option | Appropriate When | Condition to Clarify |
| --- | --- | --- |
| Reject early | Source can retry later | Overload response returned without claiming acceptance |
| Bounded wait | Request has time budget | Timeout and limit on waiting requests enforced |
| Write to outbox/other durable store | Accepted commitment must be kept | That store also has quotas, monitoring, and handoff rules |
| Coalesce updates | Only latest state matters | Must not drop events required to process individually |
| Sample or shed low-priority load | Contract allows partial loss | Explicit policy and metrics for dropped data |

A success response must match the responsibility assumed. Never return "queued" and silently drop the job when the executor or `XADD` fails. If a Redis write response is lost, the outcome may be unknown; stable job IDs and deduplication handle producer retries.

An outbox preserves responsibility at the source, without erasing capacity limits. When Redis is blocked, the outbox accumulates; forecast fill times for that store too.

## 6. Use Hysteresis Thresholds to Avoid Rapid Flapping

Waiting until Redis hits `maxmemory` to shed load is usually too late. Leave time for metrics to update, signals to reach producers, and in-flight requests to drain.

Example per-partition backlog thresholds:

| Illustrative Level | Behavior |
| --- | --- |
| Below 400,000 jobs | Accept under normal budget |
| From 600,000 jobs | Throttle intake, prioritize critical jobs |
| From 800,000 jobs | Halt new intake for partition or transition per contract |
| After draining below 400,000 | Gradually reopen intake budget |

The gap between closing and reopening thresholds is called hysteresis. It prevents admission from oscillating rapidly when metrics fluctuate near one boundary.

These numbers are illustrative. Real thresholds must depend on message size, processing capacity, deadlines, backlog growth rate, and memory budgets. Intake may need throttling because job age breaches SLOs even while plenty of RAM remains.

Sampling-based admission lags and can briefly overshoot thresholds. When a hard limit on a specific resource is required, enforce an atomic check at the point granting access to that resource rather than having each producer independently read a dashboard and decide.

## 7. Example Atomically Capping Entries Retained in a Stream

The example below checks entry count before `XADD`. At the limit, it rejects new entries rather than trimming old entries to make room.

```lua
-- KEYS[1]: jobs:{invoice:p07}:ready
-- ARGV[1]: backend-configured entry limit, e.g. 100000
-- ARGV[2]: envelope byte limit, e.g. 16384
-- ARGV[3]: encoded envelope

local maxEntries = tonumber(ARGV[1])
local maxPayloadBytes = tonumber(ARGV[2])
local envelope = ARGV[3]

if not maxEntries or maxEntries < 1
   or maxEntries ~= math.floor(maxEntries) then
    return redis.error_reply('INVALID_ENTRY_LIMIT')
end
if not maxPayloadBytes or maxPayloadBytes < 1
   or maxPayloadBytes ~= math.floor(maxPayloadBytes) then
    return redis.error_reply('INVALID_PAYLOAD_LIMIT')
end
if not envelope then
    return redis.error_reply('MISSING_ENVELOPE')
end
if #envelope > maxPayloadBytes then
    return {0, 'PAYLOAD_TOO_LARGE'}
end

local retained = redis.call('XLEN', KEYS[1])
if retained >= maxEntries then
    return {0, 'ENTRY_LIMIT_REACHED'}
end

local entryId = redis.call('XADD', KEYS[1], '*', 'envelope', envelope)
return {1, entryId}
```

Checking and adding reside in the same Lua script so two producers cannot both pass the check against a stale length. This protects the limit only when all write paths to the Stream follow the same intake gate; a direct `XADD` elsewhere breaks the contract.

Understand the snippet's limitations accurately:

- It limits **retained entries**, including ACKed entries not yet trimmed.
- It does not directly measure unfinished jobs or all associated memory.
- The byte cap applies only to the envelope string, excluding Redis, PEL, and buffer overhead.
- It does not deduplicate by `jobId` when a producer retries after a lost response.
- `XADD` can still fail from memory exhaustion or operational errors; applications must handle those errors.

To cap unfinished business jobs, maintain a quota ledger incremented on acceptance and decremented exactly once upon completion or terminal handoff per contract. That ledger must withstand duplicates, crashes, and multiple groups. Arbitrary increment/decrement counters easily drift and corrupt admission.

Per partition, quota keys and the Stream can share a hash tag to update in one slot. A global quota spanning multiple slots requires dedicated coordination or pre-allocating budgets across partitions; it does not magically become atomic from independent Lua scripts.

## 8. Consumer-Side Limits: Do Not Pull Everything into the JVM

A consumer calling `XREADGROUP COUNT 10000` continuously can dump every message into an executor and think Redis lag dropped. In reality, pending counts and JVM heap can spike while actual job completion stays flat.

Bound concurrently:

1. Currently executing tasks.
2. Tasks queued inside the process.
3. Entries fetched whose ACK responsibility is unresolved.
4. Retained data bytes, especially when payload sizes vary.

A Java executor with a bounded queue:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor workers = new ThreadPoolExecutor(
    16,
    16,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(48),
    new ThreadPoolExecutor.AbortPolicy()
);
```

The example permits up to 16 tasks in worker threads and 48 waiting in the executor queue. It does not by itself limit messages held by the reader, tasks claimed on other threads, or Redis client buffers.

The reader should reserve processing slots before reading and set `COUNT` no higher than reserved slots. If Redis returns fewer entries, release unused slots; if reading fails, release reserved slots not used. Each entry releases its slot only after task completion or safe protocol handoff.

```text
slots available → reserve small batch of slots → XREADGROUP COUNT up to reserved count
                → dispatch tasks → process/record outcome/handoff → release slot
no slots left   → pause new reads without busy-looping
```

If the executor rejects an entry already delivered to the PEL, never ACK it as completed. Keep the pending recovery path and avoid fetching more while the process lacks room. Test these edge cases even with semaphores present, as shutdown or scheduling errors can still happen.

Early ACKing upon enqueueing to a JVM queue destroys recovery if the JVM dies before processing. Late ACKing after completion/handoff preserves recovery responsibility, while still needing idempotency if side effects succeeded before a worker died prior to ACK.

`BLOCK` on read commands only reduces polling when no new work exists. It does not bound producers, executors, or total in-flight entries.

## 9. Retention and Backlog Are Two Different Policies

Retention dictates how long or how many entries are kept. Backlog dictates which jobs still carry processing responsibility. These two sets do not completely overlap.

Example length-capped write:

```redis
XADD events:{telemetry:p07}:raw MAXLEN ~ 100000 * device d-18 value 42
```

This suits streams allowed to keep only recent history. When adding new entries, Redis may drop old ones at the threshold. It does not mean "wait for consumers to finish before accepting new entries".

`~` specifies approximate trimming to lower overhead and may keep above the threshold. `=` trims more strictly by entry count, yet still deletes history rather than rejecting new work. Mechanics are described in [XTRIM](https://redis.io/docs/latest/commands/xtrim/).

Under common default behavior, trimming can erase payloads of entries still needed by groups. The PEL can still reference an entry whose content was deleted. Never treat a pending entry as proof its payload still exists.

In Redis 8.2 and later, reference-handling options like `KEEPREF`, `DELREF`, and `ACKED` give finer lifecycle control. `ACKED` deletes only entries read and acknowledged by all relevant groups; one slow group can keep data beyond target counts. Do not use these options on unsupported versions. See [Streams changes in Redis 8.2](https://redis.io/docs/latest/develop/whats-new/8-2/).

This leads to a fundamental constraint: when unbounded ingress outpaces processing, you cannot simultaneously accept everything, retain all unfinished work, and use finite memory forever. The system must throttle intake, offload storage responsibility, or drop data under an explicit contract.

With multiple groups, specify which groups are allowed to anchor retention. An abandoned test group should not unintentionally hold production history forever. Removing a group or shrinking retention changes replay responsibility, not just RAM cleanup.

## 10. `maxmemory` and Eviction Are Not Business Admission

An illustrative configuration for a queue-dedicated instance:

```text
maxmemory 2gb
maxmemory-policy noeviction
```

This snippet is for discussion, not a setting to copy blindly onto live systems. Size capacity from real resources and traffic.

Under `noeviction`, Redis does not free space by choosing keys to evict; commands needing more memory can be rejected when limits are exceeded, while read-only commands may still run. Under `allkeys-*` policies, whole Stream keys become eviction candidates, dropping large blocks of data. See [eviction policies](https://redis.io/docs/latest/develop/reference/eviction/).

`noeviction` does not mean producers can write endlessly or data is never lost. It turns out-of-space conditions into errors that must be handled. Nor does it replace replication, persistence, and incident recovery.

Never use a key-level TTL across an entire Stream to keep critical queues within capacity. When the key expires, the entire Stream and its attached state vanish, including unprocessed work. TTL suits data with an expiration contract, not an automatic safety mechanism for work.

Consider separating instances for cache and message processing when their loss tolerances differ. Logical databases via `SELECT` do not create separate RAM budgets or eviction policies inside the same process.

When memory fills, never assume only producers fail. Processing paths needing to write state, retry schedules, or dead letters can also fail. Reserve headroom for recovery transitions; never clear congestion by ACKing work neither processed nor safely handed off.

## 11. Account for Memory Across Layers

A preliminary capacity model:

```text
data memory ≈ payloads retained in Streams
            + internal structures and key names
            + consumer group and PEL metadata
            + retry, dead, idempotency, and quota data

extra memory headroom ≈ client and replication buffers
                      + allocator/fragmentation overhead
                      + persistence needs and related processes
```

Components are not necessarily disjoint fields you can simply add from `INFO`; avoid double counting. The model serves to enumerate consumers and structure measurements.

`MEMORY USAGE` estimates memory of a key including overhead, though it uses sampling for nested structures. Avoid running heavy full-scan measurements continuously on huge keys. See [MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/).

```redis
MEMORY USAGE jobs:{invoice:p07}:ready
INFO memory
INFO stats
INFO clients
```

Measure memory growth while adding a representative batch, then repeat with matching group counts, pending ratios, and payload distributions. Measuring when all entries are ACKed does not represent an incident where pending spikes.

Do not multiply average payload size by entry count and treat that as required RAM. Measure large percentiles, actual encoding/compression, metadata, and safety margins. Moving large payloads to a suitable store and keeping references saves RAM, provided the payload store retains data until every reader needing it finishes.

### 11.1. Distinguish Logical Memory from Process Resources

`used_memory` reflects memory allocated by Redis per its own accounting; `used_memory_rss` reflects resident process RAM. `mem_not_counted_for_evict` shows memory excluded from corresponding eviction comparisons. These and other memory fields are described in [INFO](https://redis.io/docs/latest/commands/info/).

Hence `maxmemory` is not a hard cap on RSS or total OS/container memory. Leave headroom for background work and check deployment limits, or the OS may kill the process before application controls trigger as intended.

## 12. Buffers and Connections Can Also Become Backlog

A producer using huge pipelines can shift backlog from job lists into command buffers. A client reading results slowly can force Redis to hold output buffers. Pub/Sub lacks Streams' pending history, yet slow subscribers still build buffer pressure and get disconnected when limits are exceeded.

Bound batch sizes, in-flight requests, response sizes, and client-side queues. Buffer limits, connections, and client management are detailed in [Redis client handling](https://redis.io/docs/latest/develop/reference/clients/).

A connection running `BLOCK` to read a Stream is also a managed resource. Never spawn unlimited readers simply because waiting commands do not burn continuous CPU. Connection counts, pools, app threads, and result-handling capacity remain bounded.

Lowering `COUNT` too much increases overhead and lowers throughput; raising it too high inflates responses and prefetching. Find the right balance via measurement instead of treating `COUNT` as worker count or a global limit.

## 13. Adding Workers Helps Only When Downstream Has Real Capacity

Suppose each worker spends most of its time waiting on a partner API. Adding workers can increase throughput if connection budgets and partner capacity allow. Yet once the partner rate-limits, adding workers only increases timeouts, retries, and pending counts.

A common negative feedback loop:

```text
Slow partner → workers finish slowly → backlog rises
     → aggressively scale workers → partner more overloaded
     → timeouts and retries rise → backlog grows faster
```

Autoscaling should inspect completion times, error rates, partner latency, concurrency, and resource budgets together. The goal is increasing useful `μ`, not merely attempts or reads.

Partitioning also does not fix every hot spot. One partition dominated by one large customer can fill up while other partitions sit idle. Monitor and enforce per-customer or per-job-type quotas; if ordering is required, adding partitions must preserve that ordering contract.

## 14. Incident Response Runbook for Rapid Backlog Growth

An orderly operational response:

1. **Confirm where backlog accumulates:** undelivered, pending, retry, JVM, or source store.
2. **Shed intake before space runs out:** apply quotas, pause low-priority load, or return overload per contract.
3. **Inspect completion capacity:** partner errors, dead workers, lock contention, GC, connections, or a slow payload type.
4. **Preserve recovery room:** ensure resources remain to write results, ACK/handoff, and observe the system.
5. **Scale capacity within limits:** ramp up gradually while watching completion rates and downstream load.
6. **Clean up per agreed retention:** never trim active work solely to make memory dashboards look better.
7. **Reopen intake in steps:** track drain speed and job age, using a lower reopen threshold than the closing threshold.

Never use `FLUSHDB`, full Stream deletion, or mass ACKing as default remediation. Those actions alter business responsibility and can turn overload into loss of committed data.

If expired jobs must be discarded, define expiration and required audit trails explicitly. Dropping a job due to deadline is a contract outcome; losing a job to eviction does not count as processed.

## 15. Practice: Create Controlled Overload

In a test environment, use payloads with a known size distribution, one Stream, one group, and rate-limited workers. Numbers below are exercise parameters, not production recommendations.

| Phase | Ingress Rate | Completion Capacity | What to Observe |
| --- | --- | --- | --- |
| Steady | 800/sec | 1,000/sec | Low backlog, stable latency |
| Overload | 1,300/sec | 1,000/sec | Growth ~300 jobs/sec |
| Throttled intake | 600/sec | 1,000/sec | Backlog drains ~400 jobs/sec |
| Slow partner | 600/sec | Drops to 300/sec | Policy must react to lower capacity |

Also run these scenarios:

- Keep payloads unchanged while adding a slow group to observe retention and metadata growth.
- Read fast into a slow executor to observe lag dropping while pending/heap rise.
- Enforce Stream-length admission and verify producers receive rejections at the cap.
- ACK without trimming to verify `XLEN` does not drop to 0 by itself.
- Test short retention on test data and verify pending entries can lose payloads.
- Lower test memory limits to exercise write-error handling, not only the happy path.
- Stop then restart consumers, measuring drain time while producers stay active.
- Have producers retry after unknown responses and verify duplicate detection.

Record acceptance rate, business completion rate, counts per state, job age, Redis memory, and JVM heap. A system that clears data after the test ends may still have breached SLOs or lost recovery responsibility during overload.

## 16. Self-Check Questions

1. Why can a queue not absorb ingress higher than completion capacity forever?
2. What does a group with lag 0 and a huge pending count indicate?
3. Why does ACKing not automatically reduce `XLEN`?
4. With a backlog of 300,000, intake 1,000/sec, and completion 1,500/sec, roughly how long does draining take if rates stay constant?
5. How does `MAXLEN ~ 100000` differ from an intake gate rejecting writes at 100,000 entries?
6. Why does choosing `noeviction` still require write-error handling and upfront admission control?
7. Why is a bounded JVM queue insufficient if the reader still reads Redis unboundedly?
8. Before shrinking retention or removing a slow group, what responsibility must be re-established?

A system with backpressure must know accepted work volume, remaining time, where responsibility resides, and how to reject when capacity is exhausted. Only when those limits link workers back to producers does Redis act as part of a controlled system rather than a buffer growing until RAM runs out.
