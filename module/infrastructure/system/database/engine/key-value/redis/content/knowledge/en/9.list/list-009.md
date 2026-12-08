# Disconnects, Job Recovery, and Bounding Queues Based on Redis List

## 1. The Problem: A Queue That Works Even When Things Go Wrong

A Redis List is an ordered sequence allowing additions and removals at both ends. Thanks to commands like `LPUSH`, `RPOP`, `BLPOP`, `BRPOP`, and `BLMOVE`, Lists are often used to build simple queues between producers and workers.

For example, a Java service receives requests to send order confirmation emails: the HTTP API pushes a job into Redis; one or more workers pull jobs and call the email service. When everything goes smoothly, this pattern is easy to implement. Hard questions arise when:

- A worker pops a job and then **loses connection or crashes**.
- A job finishes, but the **ACK or Redis reply is lost**.
- A worker runs too long, gets presumed dead, and the job is reassigned.
- Producers create jobs faster than consumers handle them, causing the List to **grow unbounded**.
- A Redis primary fails over before AOF/RDB flushes or replicas receive the write.
- Jobs fail repeatedly, requiring bounded retries and routing to a dead-letter queue.

This material belongs to the **List** chapter in module `DATABASE_ENGINE_KEY_VALUE_REDIS`, connecting to key design, TTL, persistence, replication, clustering, Java clients, and performance diagnostics. The goal is not merely knowing commands, but understanding a queue's **real guarantees under failure**.

### Learning Outcomes

After this lesson, you will be able to:

1. Analyze the reliability of an `LPUSH` + `BRPOP` queue under worker/network failures.
2. Use `BLMOVE` to move jobs from a waiting List to a processing List, ACK with `LREM`, and organize recovery.
3. Distinguish **at-most-once**, **at-least-once**, and **effectively-once** processing via idempotency.
4. Design leases/timeouts, retries, dead-letter queues (DLQ), and monitoring.
5. Enforce queue length caps atomically, implement backpressure, and account for memory limits.
6. Recognize List limitations with Redis Cluster, Redis persistence/replication, and Java.

## 2. Foundation: How Does List Implement a FIFO Queue?

A common FIFO pattern has **producers push on the left** and workers **pop from the right**:

```text
Producer:
  LPUSH queue:mail:ready job-A      # [A]
  LPUSH queue:mail:ready job-B      # [B, A]
  LPUSH queue:mail:ready job-C      # [C, B, A]

Worker:
  BRPOP queue:mail:ready 0         # retrieves A first
  BRPOP queue:mail:ready 0         # retrieves B next

Remaining List: [C]
                  LEFT             RIGHT
```

This pattern is FIFO with respect to the order Redis executes `LPUSH` commands; when multiple producers send concurrently, server processing order may differ from external event creation order. With multiple workers, **processing start** order may follow pop order, while **completion** order is not guaranteed.

| Command | Role | Notes |
|---|---|---|
| `LPUSH key value` | Push item to left head | Returns new List length |
| `RPOP key` | Pop and **remove** item from right tail | Returns null if key missing/empty |
| `BRPOP key timeout` | Wait to pop from right when List is empty | Once an item arrives, it is removed immediately on return |
| `LLEN key` | Count items in List | Returns `0` if List does not exist |
| `LRANGE key start stop` | View a range of items | Non-destructive; never read an entire huge List |
| `LREM key count element` | Remove items matching value | Requires unique job IDs when used for ACK |

`BRPOP` is a **blocking command**: Redis holds the request waiting without busy-looping `RPOP`. The timeout argument is in **seconds**; `0` means wait indefinitely, while a positive timeout limits wait duration. Depending on version/client, blocking timeouts may accept fractional floats; verify compatibility.

### 2.1. Testing a simple queue

In the producer terminal:

```bash
redis-cli DEL lab:mail:ready
redis-cli LPUSH lab:mail:ready job-A
redis-cli LPUSH lab:mail:ready job-B
redis-cli LLEN lab:mail:ready
```

In the worker terminal:

```bash
redis-cli BRPOP lab:mail:ready 5
redis-cli BRPOP lab:mail:ready 5
redis-cli BRPOP lab:mail:ready 5
```

The first two calls return `job-A` then `job-B`. The third waits up to about five seconds, then returns a **null reply** if no job arrives. A null from timeout is not proof Redis lost past data—it means "no item arrived before the deadline."

Redis does not preserve empty List keys under ordinary operations: once the last item is popped, the key disappears; `LLEN` on that key still returns `0`. Likewise, a blocking command timing out does not mean the List was deleted; it only reflects the wait outcome.

## 3. Why Can LPUSH + BRPOP Lose Jobs?

The issue lies in **when the job is removed**: `BRPOP` removes the job from the List **before** the application finishes processing outside Redis.

```mermaid
sequenceDiagram
    participant P as Producer
    participant R as Redis List ready
    participant W as Worker
    participant E as External system
    P->>R: LPUSH job-A
    W->>R: BRPOP ready
    R-->>W: job-A (removed from ready)
    Note over W: Worker crashes
    Note over R,W: No job record left in ready
    Note over E: Side effect has not occurred
```

**Observation:** Redis executed `BRPOP` strictly according to its command contract. It is the **application protocol** that lacks completion confirmation (*acknowledgement*) and *in-flight* state tracking, making automatic crash recovery impossible.

### 3.1. Failure timing table

| Failure timing | State in simple queue | Consequence |
|---|---|---|
| Producer has not sent `LPUSH` | Job is not in Redis | Producer must decide whether to retry or write to a durable store |
| Redis executed `LPUSH` but reply to producer was lost | Job **may** already be in ready | Blind retry can create **duplicate jobs** |
| Worker waiting on `BRPOP` disconnects before Redis pops | Job remains in ready unless claimed by another worker | Reconnect and continue waiting |
| Redis popped the item but reply to worker was lost | Job was removed from ready, yet worker may not see it | Job may be **lost to the application** |
| Worker receives job then crashes before processing | Job is no longer in ready | No automatic recovery |
| Worker finishes processing then crashes | Side effect may have occurred | No ACK state left to infer outcome |

An atomic Redis command **does not mean** related business actions (sending email, HTTP calls, DB commits) share the same transaction. Redis and external systems do not automatically participate in distributed transactions.

## 4. Reliable List Queue: ready → processing → ACK

To avoid deleting a job permanently as soon as a worker picks it up, use two Lists:

```text
queue:{mail}:ready                  # waiting jobs
queue:{mail}:processing             # claimed but unacknowledged jobs

  Producer                Worker claims           Worker finishes
  LPUSH ready jobId  ---> BLMOVE ready processing ---> LREM processing 1 jobId
                            RIGHT LEFT                (ACK)
```

Idea:

1. Producer generates a **unique job ID** and pushes it to `ready`.
2. Worker pops from `ready` and pushes to `processing` in **one atomic Redis command**.
3. Worker executes the task and persists the outcome at the destination.
4. **Only after succeeding**, worker ACKs by removing that exact job from `processing`.
5. A recovery process monitors overdue jobs in `processing` and returns them to `ready` or sends them to a DLQ.

This pattern closes the gap between popping from `ready` and pushing to `processing`. However, **Lists do not natively provide** a pending-entry list, leases, ACKs, retry counts, or auto-claim. The application must implement and monitor those pieces.

### 4.1. BLMOVE and LMOVE

Starting in Redis 6.2, the commands to move elements between two Lists are:

```text
LMOVE source destination LEFT|RIGHT LEFT|RIGHT
BLMOVE source destination LEFT|RIGHT LEFT|RIGHT timeout
```

For a FIFO queue populated with `LPUSH`, choosing `RIGHT LEFT` pops the oldest job from the right of `ready` and places it on the left of `processing`:

```bash
redis-cli DEL 'queue:{mail}:ready' 'queue:{mail}:processing'
redis-cli LPUSH 'queue:{mail}:ready' job-A
redis-cli LPUSH 'queue:{mail}:ready' job-B
redis-cli BLMOVE 'queue:{mail}:ready' 'queue:{mail}:processing' RIGHT LEFT 5
redis-cli LRANGE 'queue:{mail}:ready' 0 -1
redis-cli LRANGE 'queue:{mail}:processing' 0 -1
```

`BLMOVE` returns `job-A`; `processing` holds `job-A`, while `ready` holds `job-B`. `BLMOVE` waits if source is empty; `LMOVE` is the **non-blocking** variant, returning null immediately if source has no items.

`BRPOPLPUSH source destination timeout` was the older way to pop from right and push to left; since Redis 6.2 it is **deprecated**, so prefer `BLMOVE ... RIGHT LEFT timeout` when server/client support it. On older versions, verify supported commands and upgrade paths beforehand.

**Redis Cluster note:** both keys participating in an `LMOVE`/`BLMOVE` command must reside in the same hash slot. The `{mail}` hash tag in the example keeps `ready` and `processing` in the same slot. Do not use **one global hash tag** for every queue if independent queues should spread across multiple primaries.

### 4.2. ACKing with LREM

After the side effect succeeds:

```bash
redis-cli LREM 'queue:{mail}:processing' 1 job-A
redis-cli LRANGE 'queue:{mail}:processing' 0 -1
```

`LREM key 1 value` deletes **the first occurrence** of value scanning left to right. Returning `1` means one item was removed; `0` means not found. For queues with duplicate payloads (e.g., two emails both with body `"hello"`), `LREM 1 "hello"` can delete the wrong element. Always place **unique job IDs in the List**, storing payloads in a separate key/hash or wrapping in an envelope with a unique ID.

ACK only means the job was deleted from `processing` **in Redis**. It does not prove a database transaction committed if the worker ACKed prematurely. Fundamental rule: **confirm durable side effects first, ACK afterward**. The window between those two steps can still cause duplicate processing if the ACK fails; see section 5.

## 5. How Do At-Most-Once, At-Least-Once, and "Exactly Once" Differ?

| Desired guarantee | Typical pattern | Trade-off |
|---|---|---|
| **At-most-once** | `BRPOP` and process, no redelivery | Can **lose jobs** if worker fails after pop |
| **At-least-once** | Move to `processing`, ACK after work, retry overdue | Can **process duplicates** if reply/ACK is lost or lease expires |
| **Effectively-once** business impact | At-least-once **plus idempotency/deduplication at the target** | Requires durable state and transactional design at destination |
| **End-to-end exactly-once** | Not provided by Redis Lists alone | Requires specifying transaction boundaries and multi-component coordination |

These terms are only meaningful when stating the **assumed failure bounds**. Redis Lists do not guarantee zero data loss across failover if the primary or snapshot/AOF had not persisted writes yet. Worker-level at-least-once requires recovery logic, sufficiently durable job data, and managed retries.

### 5.1. When a worker crashes before the side effect finishes

```text
BLMOVE job-A: ready -> processing (Redis complete)
Worker begins sending email
Worker crashes before email service confirms
Reaper sees job-A expired and returns it to ready
New worker processes job-A
```

Recovery prevents **dropping the job**, yet the email service may have already received the request before the crash. Re-sending risks two emails. You cannot determine the exact outcome from Redis state alone unless the external system supports status lookup or deduplication.

### 5.2. When the side effect succeeded but ACK is lost

```text
Worker BLMOVE job-A
Worker commits database transaction successfully
Worker sends LREM processing 1 job-A
Network drops, worker never receives LREM reply
```

Both outcomes are possible: Redis **already removed** the job from processing, or the command never executed. The worker cannot blindly repeat the whole side effect just because ACK timed out. If the job stays in processing and recovery runs later, re-execution must be **idempotent**.

### 5.3. Idempotency pattern with a relational database

Each job carries an immutable `jobId`. For example, with `order-created`, the worker executes within a single database transaction:

```sql
-- Conceptual example; upsert/locking syntax varies by RDBMS.
BEGIN;
INSERT INTO processed_jobs(job_id) VALUES ('job-A');
-- On UNIQUE(job_id) violation, treat as already processed.
-- If insert succeeds, apply the required business update.
UPDATE orders SET notification_state = 'READY'
WHERE order_id = 42;
COMMIT;
```

Key requirement: recording `processed_jobs(job_id)` and applying the business update occur **inside the same database transaction**. If the transaction rolls back, both roll back; if it commits, later retries detect the already-processed ID and skip repeating the side effect.

For external services like email/payment APIs, prefer provider-supported **idempotency keys** or persist outbound request state and reconcile results. A unique ID in Redis alone cannot force an external system to execute only once.

## 6. Worker Connection Drops: What Should You Do?

### 6.1. Blocking timeout does not mean job loss

`BLMOVE ... 5` or `BRPOP ... 5` can return null when the wait interval expires. This is **normal**: no job was claimed during that interval. The worker can loop back to wait while checking shutdown flags and health.

By contrast, a **connection timeout or socket exception** is a transport error, not a Redis null reply. After an error, never assume the command definitely did not execute. Redis may have already moved the job to `processing` while the response failed to reach the client.

### 6.2. One disconnect can have three outcomes

| Execution state at disconnect | What worker observes | How to handle |
|---|---|---|
| `BLMOVE` never reached Redis | Socket error | Job remains in ready (unless claimed by another worker) |
| Redis moved job, reply lost | Socket error | Job is in processing; needs discovery/recovery |
| Worker received ID then disconnected during processing | Subsequent Redis commands may fail | Worker may finish side effect, though ACK may fail |

**Never automatically treat every socket error as "no job received"**. Some Java clients have reconnect and command-replay policies; check the contract of your Lettuce/Jedis version. Replaying a non-idempotent operation can move/delete another job or double-write.

### 6.3. Application reconnect procedure

1. Emit structured logs with `workerId`, `jobId` (if known), timestamp, command, and correlation ID; avoid logging sensitive payloads.
2. Update connection health status; **never mark unconfirmed jobs as ACKed**.
3. Reconnect using backoff with jitter; avoid thundering-herd reconnect storms across workers.
4. If the worker holds an in-flight job, follow an explicit policy: continue while lease is valid, or yield to recovery? Never run the same job concurrently in two threads without fencing/idempotency.
5. Rely on `processing` inventorying/reaper sweeps to resolve ambiguous claims rather than wiping `processing` on service restart.
6. After reconnection, monitor queue depth, job age, retries, and overdue tasks.

A **blocking connection** may be dedicated to waiting commands depending on client/pooling design. In Java, do not share a long-blocking connection with control and monitoring commands unless the API/client guarantees safe multiplexing; use separate connections for blocking workers and for ACK/metrics.

## 7. Recovering Jobs Stuck in Processing

With Lists, Redis does not attach **claim timestamps** or **visibility timeouts** to elements. `processing` is just an ordinary List; you must add metadata to tell which jobs are overdue.

### 7.1. Minimum metadata fields needed

A typical design includes:

```text
queue:{mail}:ready           List   [jobId, ...]
queue:{mail}:processing      List   [jobId, ...]
queue:{mail}:leaseTokens     Hash   jobId -> token for this claim
queue:{mail}:deadlines       ZSet   jobId -> lease expiration timestamp (ms)
queue:{mail}:attempts        Hash   jobId -> attempt count
queue:{mail}:dlq             List   [jobId, ...]
job:{mail}:job-A             String/Hash holding payload and schema
```

All `queue:{mail}:...` keys share a hash tag, allowing atomic scripts to manipulate metadata and Lists in one Redis Cluster slot. If payloads also need modification inside the same script, payload keys must satisfy the same-slot rule too. Payloads do not need to live inside the List: storing **unique job IDs** keeps ACKs and deduplication unambiguous.

A **lease** is a time-bounded processing grant. If a worker fails to finish before the deadline, the reaper can reassign the job. A slow but live worker can still continue executing past the deadline: therefore, leases alone **do not prevent duplicate side effects**.

### 7.2. Limitation of BLMOVE + separate lease write

An apparently sufficient sequence:

```text
BLMOVE ready processing RIGHT LEFT 0
HSET leaseTokens job-A worker-token-123
ZADD deadlines 1730000000000 job-A
```

`BLMOVE` only guarantees atomicity for **moving between the two Lists**. If the worker crashes after `BLMOVE` but before `HSET`/`ZADD`, the job sits in `processing` **with no lease metadata**. A reaper scanning only `deadlines` will **miss** that job.

Two options exist:

1. **Keep blocking `BLMOVE`**, but have the reaper sweep **all of `processing`** in batches and stamp a discovery timestamp on any job lacking a lease, recovering only after a grace period. Account for live workers, concurrency, and consistency.
2. **Combine claim + lease creation into an atomic Lua script / Redis Function**, typically using non-blocking `LMOVE` inside the script and writing metadata together. Workers poll with backoff/jitter when empty. This removes the gap between moving the job and writing metadata, trading blocking waits for controlled polling.

You cannot run a blocking `BLMOVE` inside a Lua script to both wait and write leases: blocking commands cannot block inside scripts. Each option trades off Redis capabilities against operational overhead.

### 7.3. Atomic claim + lease in one script

The example below targets **Redis 6.2+**, moving the oldest job from `ready` to `processing` via `LMOVE` and recording the claim token and deadline in the same script. Workers generate a unique random token for **every claim**, passing positive integer `leaseMs`:

```lua
-- KEYS[1] = ready List
-- KEYS[2] = processing List
-- KEYS[3] = leaseTokens Hash
-- KEYS[4] = deadlines ZSet
-- ARGV[1] = claim token (unique per claim)
-- ARGV[2] = lease duration in milliseconds

local token = ARGV[1]
local leaseMs = tonumber(ARGV[2])
if not token or token == '' or not leaseMs
   or leaseMs < 1 or leaseMs % 1 ~= 0 then
    return redis.error_reply('invalid claim arguments')
end

local jobId = redis.call('LMOVE', KEYS[1], KEYS[2], 'RIGHT', 'LEFT')
if not jobId then
    return false
end

local t = redis.call('TIME')
local nowMs = tonumber(t[1]) * 1000 + math.floor(tonumber(t[2]) / 1000)

redis.call('HSET', KEYS[3], jobId, token)
redis.call('ZADD', KEYS[4], nowMs + leaseMs, jobId)
return jobId
```

This is an **architectural pattern** that must be tested on your Redis version/deployment and hardened with full error handling before production. Every key in `KEYS` must share a slot on Cluster; numeric arguments must be bounded to prevent absurd deadlines. Because the script uses non-blocking `LMOVE`, workers should sleep with backoff/jitter when null is returned instead of tight-looping `EVAL` and burning CPU.

**Benefits:** when the script succeeds, List state and lease metadata are updated in one Redis execution. If the reply is lost, the job still resides in processing with metadata so recovery finds it. **Limits:** if Redis loses data on failover, scripts do not guarantee absolute persistence; scripts also cannot make external side effects outside Redis atomic.

### 7.4. Conditional ACK checking claim token

If a slow old worker loses its lease and the reaper assigns the job to a new worker, a late ACK from the old worker **must not remove** the processing entry belonging to the new claim.

Token-checked ACK script:

```lua
-- KEYS[1] = processing
-- KEYS[2] = leaseTokens
-- KEYS[3] = deadlines
-- ARGV[1] = jobId
-- ARGV[2] = token from current claim

if redis.call('HGET', KEYS[2], ARGV[1]) ~= ARGV[2] then
    return 0  -- token changed / job no longer belongs to this claim
end

if redis.call('LREM', KEYS[1], 1, ARGV[1]) ~= 1 then
    return 0
end

redis.call('HDEL', KEYS[2], ARGV[1])
redis.call('ZREM', KEYS[3], ARGV[1])
return 1
```

Here `1` means the job matching the claim token was ACKed, and `0` means it could not be ACKed under current conditions. Job IDs must be **unique in the queue** so `LREM 1 jobId` never removes the wrong entry. If tracking attempt counts, deleting payloads, or logging audit events, define exact cleanup ownership and timing; do not delete payloads prematurely if investigation or retries are still possible.

Lua runs atomically across Redis commands, yet **does not automatically roll back** prior writes if a runtime error occurs mid-script. Test thoroughly and validate key types and inputs. The operations here are compact and avoid scanning huge Lists inside the script.

### 7.5. Reaper checking deadlines and reassigning

The reaper periodically queries expired jobs:

```text
ZRANGEBYSCORE deadlines -inf nowMillis LIMIT 0 100
```

For each candidate job, the reaper runs **a conditional script**: check current token, confirm deadline is still expired, remove the job from processing, push back to ready, and clear lease metadata. These steps must execute in **one atomic operation** to avoid races with worker ACK/lease renewal.

Illustrative recovery script logic (expected token comes from candidate metadata):

```lua
-- KEYS[1] = ready
-- KEYS[2] = processing
-- KEYS[3] = leaseTokens
-- KEYS[4] = deadlines
-- ARGV[1] = jobId
-- ARGV[2] = expectedToken
-- ARGV[3] = nowMillis (use one consistent clock source)

local currentToken = redis.call('HGET', KEYS[3], ARGV[1])
local deadline = redis.call('ZSCORE', KEYS[4], ARGV[1])

if currentToken ~= ARGV[2] or not deadline
   or tonumber(deadline) > tonumber(ARGV[3]) then
    return 0
end

if redis.call('LREM', KEYS[2], 1, ARGV[1]) ~= 1 then
    return 0
end

redis.call('LPUSH', KEYS[1], ARGV[1])
redis.call('HDEL', KEYS[3], ARGV[1])
redis.call('ZREM', KEYS[4], ARGV[1])
return 1
```

**Why re-verify token and deadline?** Between the reaper listing candidates and running the script, the worker might have renewed the lease or ACKed. If the state no longer matches, the script returns `0` and leaves the job untouched.

For jobs needing longer execution, add atomic token-checked heartbeat/lease renewal. For naturally long tasks, size timeouts for reasonable worst-case durations rather than letting the reaper constantly reclaim healthy work.

**Additional production requirements:**

- Reprocessed jobs need an **attempt count**, retry cap, and DLQ.
- Requeuing to the left head of `ready` places the job at the newest position for `LPUSH`/`RPOP` FIFO; ordering and fairness semantics after retries must be explicitly accepted.
- Items in `processing` missing leases due to legacy data, migrations, or non-script errors require a dedicated reconciliation sweep; scanning the ZSet alone misses them.
- The reaper itself can crash between batches; atomic recovery lets it **safely retry**, though monitoring is still needed.
- If an old worker still executes external side effects after lease expiry, target-side idempotency/fencing remains essential.

## 8. Retries, Backoff, DLQ, and Poisoned Jobs

Not every failure stems from a Redis disconnect. A job may have bad input, violate schemas, lack permissions, hit external rate limits, or suffer transient timeouts.

| Failure type | Example | Response |
|---|---|---|
| Transient failure | HTTP 503, brief DB outage | Retry with **backoff + jitter**, bounded attempt count |
| Unrecoverable under current input | Invalid email, missing required schema field | Move to DLQ, record reason, avoid infinite retries |
| Ambiguous outcome | Payment API timed out after request | Query status/idempotency key before retrying side effect |
| Worker crash mid-flight | Job left in processing | Reaper reassigns upon lease expiry |
| Redis unavailable | Cannot claim/ACK/requeue | Rely on durability, monitoring, and reconnect; do not treat as job failure |

**Immediate retries in a tight loop** can create a "poisoned message loop", keeping workers busy on failing jobs and starving healthy ones. When retries should be delayed, use a **Sorted Set scheduler** scored by earliest retry timestamp, with a scheduler moving due jobs back to `ready`.

Lists do not natively offer delayed delivery or failure classification. As states proliferate (ready, processing, delayed, retry, DLQ, pending), building race-free coordination and observability from scratch gets expensive fast. At that point, Redis Streams with consumer groups, `XACK`, pending entries, and `XAUTOCLAIM` are usually a better fit.

### 8.1. A dead-letter queue is not a dumping ground

`queue:{mail}:dlq` can hold IDs of jobs exceeding retry limits or hitting unrecoverable errors. Always capture:

- Job ID, last error, and DLQ transition reason.
- Attempt count, creation timestamp, failure timestamp, worker, and correlation ID.
- Payload or an accessible payload reference.
- Retention policy, access permissions, controlled replay procedures, and duplicate-send safeguards.

Moving from processing to DLQ and cleaning up metadata should be atomic or backed by reconciliation. Never delete a job from processing **before** confirming the DLQ record exists; and never blindly replay jobs with irreversible side effects without reconciling first.

## 9. Why Must Queues Be Bounded?

If producers generate 5,000 jobs/sec while workers complete 3,000 jobs/sec, the backlog grows by:

\[
\Delta Q \approx (\lambda - \mu)\times t
\]

where `\lambda` is arrival rate, `\mu` is completion rate, and `t` is the duration of the imbalance. In this example, **after 10 minutes** the queue grows by roughly **1,200,000 jobs** (absent drops or caps).

Growing Lists increase Redis RAM consumption, burden persistence/replication, raise wait latency, and can trigger eviction or `OOM command not allowed` depending on `maxmemory-policy`. Relying solely on `LPUSH` speed to allow unbounded queues is unsafe.

### 9.1. Bounding waiting items differs from bounding total active jobs

The two Lists serve distinct roles:

- `ready`: jobs not yet claimed by a worker.
- `processing`: jobs claimed but not yet ACKed, still consuming resources and eligible for retry.

If the requirement is "at most 1,000 accepted but unfinished jobs", checking only `LLEN ready` is **insufficient**: you must also count `processing`, and potentially retry/delayed/DLQ depending on how capacity is defined. Full capacity accounting must define **where slots are acquired and released**: on producer admission, on ACK, on DLQ move, on cancellation, or on expiration.

For instance, capping `ready + processing` at 1,000 only enforces the limit across **those two Lists** if every operation follows the same protocol. Moving a job into a delayed ZSet without counting it allows total unfinished jobs to exceed 1,000.

## 10. Ways to Bound a Queue: Choosing the Right Guarantee

### 10.1. Common mistake: separate LLEN then LPUSH

```text
Producer A: LLEN ready -> 999
Producer B: LLEN ready -> 999
Producer A: LPUSH ready job-A -> 1000
Producer B: LPUSH ready job-B -> 1001
```

As two separate commands, check-then-write is not atomic. Wrapping in `MULTI/EXEC` alone cannot conditionally abort the second write based on an `LLEN` read outside the transaction; use `WATCH` or a Lua script that checks and pushes in one execution.

### 10.2. Atomic admission control with Lua

Example **reject-when-full policy** for a simple two-List queue (`ready` and `processing`):

```lua
-- KEYS[1] = ready
-- KEYS[2] = processing
-- ARGV[1] = unique jobId
-- ARGV[2] = max capacity of ready + processing

local capacity = tonumber(ARGV[2])
if not capacity or capacity < 1 or capacity % 1 ~= 0 then
    return redis.error_reply('invalid capacity')
end

local occupied = redis.call('LLEN', KEYS[1])
               + redis.call('LLEN', KEYS[2])
if occupied >= capacity then
    return 0   -- reject, do not push new job
end

redis.call('LPUSH', KEYS[1], ARGV[1])
return 1       -- job admitted
```

On a single Redis primary, length checking and pushing happen in one script so concurrent producers cannot interleave and exceed capacity **provided every producer follows this protocol**. Redis Cluster requires `ready` and `processing` to share a slot, such as `{mail}` hash-tagged keys.

**Key limitation of this minimal pattern:** jobs moved to delayed retry, DLQ, or another state may leave these two Lists. If you must bound **all accepted but unfinished jobs**, maintain unified reservation/capacity accounting across every state under one atomic protocol; summing two `LLEN` calls alone is insufficient for broader scopes.

When jobs vary widely in payload size, bounding by **item count** is not equivalent to bounding **bytes/RAM**. Enforce payload quotas, memory headroom, and per-tenant policies too.

### 10.3. Do not use LPUSH + LTRIM for important jobs

A common history cache pattern:

```redis
LPUSH recent:events event-new
LTRIM recent:events 0 999
```

This retains only the **1,000 newest elements** at the left head, fitting *recent activity* views where dropping old history is fine. On a work queue, however, `LTRIM` **silently deletes unconsumed jobs** whenever the queue exceeds the limit.

Therefore:

| Need | Suitable strategy |
|---|---|
| Cache of 1,000 recent records where old items may drop | `LPUSH` + `LTRIM`, ideally atomic if needed |
| Important jobs that must not silently vanish | **Reject / backpressure** when full; never trim |
| Short traffic burst | Bounded queue, controlled worker scaling, `429`/`503` or retry-after signals |
| Producers can wait | Producer-side buffering or bounded waiting, avoiding busy polling |
| Sustained production exceeding capacity | Shed load at admission, optimize workers, or re-architect; adding RAM only delays failure |

### 10.4. TTL does not replace queue capacity limits

Redis List-key TTL applies to **the entire List**, not per item automatically. Setting `EXPIRE queue:ready 3600` can wipe out **every waiting job** when the key expires; it is not a safe per-job expiration mechanism.

If jobs need expiration deadlines, store deadlines in payloads/metadata, check them before executing, and prune expired jobs via a scheduler/reaper. Never confuse key lifetime with individual job validity windows.

## 11. Backpressure: How Should the System Respond When Full?

When the admission script returns `0`, producers respond according to workload type:

1. **Return a retryable error:** such as HTTP `429 Too Many Requests` or `503 Service Unavailable` per API semantics, with retry guidance when possible.
2. **Throttle producers:** token buckets, semaphores, per-tenant rate limits; prevent a few heavy tenants from starving shared capacity.
3. **Buffer in a durable store:** for events that cannot be lost, commit to a database/outbox transactionally first, letting a dispatcher enqueue to Redis when capacity opens.
4. **Never block requests indefinitely:** enforce deadlines; if a client aborts or times out, ensure you can determine whether the job was admitted.
5. **Scale workers conditionally:** account for downstream limits, connection pools, idempotency, and execution costs. Adding workers when the database is already saturated can worsen an outage.

**Return success to the producer only when admission is confirmed per contract.** If Redis succeeded but the reply was lost, the producer may retry: enforce unique IDs/idempotency on enqueue to avoid duplicates. The capacity script in section 10.2 **does not deduplicate** if a producer submits the same `jobId` twice. To prevent duplicate enqueues, add a registry/dedup key with clear retention checked and updated atomically alongside admission.

## 12. Durability and Failover: List Is Not a Durable Message Broker by Default

Separate **atomicity while Redis is running** from **data survival across failures**.

| Mechanism | Useful for | Does not guarantee alone |
|---|---|---|
| `LMOVE`/`BLMOVE` | Moving an item between two Lists without a pop-push gap | No ACK and no automatic crash recovery |
| Lua script / Redis Function | Combining checks + multi-key same-slot updates atomically | No distributed transaction with DB/email; no runtime-error rollback |
| AOF | Improves post-restart recovery per fsync policy | Not all configs flush every command to disk before replying |
| RDB | Point-in-time snapshots for backups/restarts | Can lose writes after the latest snapshot |
| Replica | Supports failover/reads where appropriate | Replication is normally asynchronous; replicas can lag |
| Sentinel/Cluster failover | Automates primary promotion per configuration | Does not inherently guarantee zero loss of client-acknowledged writes |
| `WAIT` (where appropriate) | Waits for a number of replicas to acknowledge writes | Does not turn Redis into a consensus system or guarantee absolute durability |

If a queue carries unlosable work (payments, order creation, legal actions), you typically need a **transactional outbox** or durable datastore as the system of record. Redis List can serve as the fast dispatch/latency-reduction layer while the database holds durable event records and processing state to rebuild queues after failures.

### 12.1. Outbox to close the database + enqueue gap

Suppose an order service commits an order to the DB and then calls `LPUSH`: a crash between the two steps leaves no email job; if it calls `LPUSH` first and the DB transaction fails, a job points to a nonexistent order.

Outbox pattern:

```text
HTTP -> DB transaction:
    INSERT orders(...)
    INSERT outbox_events(event_id, type, payload, status='NEW')
    COMMIT

Dispatcher:
    read NEW outbox rows
    enqueue jobId to Redis within capacity
    mark dispatched / retry per policy

Worker:
    claim job
    execute side effect using eventId + idempotency
    ACK after success
```

The dispatcher can also fail after enqueueing and before updating the outbox, so **enqueues can still duplicate**. Outboxes require unique event IDs and queue/worker-side deduplication. The greatest strength of an outbox is preserving **committed events** even when Redis is temporarily unavailable.

## 13. Redis Cluster and Key Naming

In Redis Cluster, keys map to **16,384 hash slots**; multi-key operations in a script or `LMOVE` must satisfy the same-slot constraint. For one logical queue:

```text
queue:{mail}:ready
queue:{mail}:processing
queue:{mail}:leaseTokens
queue:{mail}:deadlines
queue:{mail}:attempts
queue:{mail}:dlq
```

All share the `{mail}` hash tag so scripts/LMOVE hit the same slot. However, this also funnels **the entire mail queue load** onto **one primary**. If throughput outgrows one shard, partition the queue:

```text
queue:{mail-00}:ready, queue:{mail-00}:processing, ...
queue:{mail-01}:ready, queue:{mail-01}:processing, ...
...
```

Route jobs via a stable hash over tenant/entity/job ID and assign workers across partitions. Each partition maintains independent state and DLQ, requiring separate capacity and latency monitoring.

Trade-off: one global FIFO queue becomes **multiple local FIFOs**, with no strict cross-partition ordering. Jobs requiring strict sequence for the same entity must map to the same partition and be processed sequentially in business order; multiple workers on a single List can still execute concurrently and finish out of pop order.

## 14. Java: Safer Producer and Worker Structure

The example below uses Lettuce for the producer and ACK; exact Redis APIs for `BLMOVE`/scripts vary across client versions, so the worker loop shows the **adapter logic** to implement for your dependency.

### 14.1. Producer generating immutable IDs and enforcing capacity

```java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.UUID;

class QueuePublisher {
    static final String READY = "queue:{mail}:ready";
    static final String PROCESSING = "queue:{mail}:processing";

    // LUA_ADMIT = script from section 10.2, loaded as an application resource.
    static boolean tryEnqueue(
            RedisCommands<String, String> redis,
            String luaAdmit,
            String jobId,
            int maxInflight) {
        Long result = redis.eval(
            luaAdmit,
            ScriptOutputType.INTEGER,
            new String[]{READY, PROCESSING},
            jobId,
            Integer.toString(maxInflight)
        );
        return result != null && result == 1L;
    }

    static String newJobId() {
        return UUID.randomUUID().toString();
    }
}
```

**Do not call `UUID.randomUUID()` on every retry of the same job**. Generate the ID once at ingress and keep it stable across retries, or ID-based deduplication fails. With a durable event source, reuse the outbox event ID as the job ID.

This snippet illustrates **item-count admission across two Lists**. When payloads live outside the queue, producers must store the payload for an ID without leaving dangling references to missing payloads; consider persisting payloads durably before enqueueing, or storing and enqueueing atomically in a same-slot script after validation.

### 14.2. Worker loop and ACK (intentional pseudocode)

```java
// PSEUDOCODE: QueueAdapter must be implemented using
// BLMOVE or claim+lease EVAL appropriate for your Lettuce/Jedis version.
while (running) {
    try {
        Claim claim = queueAdapter.claimWithLease();
        if (claim == null) {
            continue; // No job in wait/poll cycle
        }

        // Perform idempotency using claim.jobId().
        // For very long tasks, renew lease using claim.token().
        handler.processIdempotently(claim.jobId());

        boolean acked = queueAdapter.ackIfTokenMatches(
            claim.jobId(), claim.token());
        if (!acked) {
            log.warn("ACK failed or lease changed", claim.jobId());
            // Do not blindly repeat side effect: reconcile job state.
        }
    } catch (RedisConnectionException ex) {
        reconnectWithBackoff();
        // Reaper handles indeterminate claims; never wipe processing.
    } catch (BusinessException ex) {
        recordAttemptAndScheduleRetryOrDlq(ex);
    }
}
```

This is **architectural pseudocode**, not directly compilable Java: `Claim`, `QueueAdapter`, `RedisConnectionException`, `BusinessException`, `handler`, and `reconnectWithBackoff` are application-defined abstractions. The pattern stresses operation order: claim → idempotent execution → token-checked ACK. **Never** treat every exception as "no job available."

### 14.3. Why not simply use redis.brpop everywhere?

Redis clients make blocking list pops convenient. If business rules accept at-most-once delivery and occasional job loss, `BRPOP` can suffice. For critical work, the issue is not the Java API call—it is that **popping removes the item before processing finishes**. Recoverability requires processing/ACK/recovery tracking or choosing a better-suited tool.

## 15. Monitoring and Operating the Queue

### 15.1. Metrics to collect

| Metric | Meaning | Alert signal |
|---|---|---|
| `LLEN ready` | Waiting jobs | Climbing steadily, approaching admission capacity |
| `LLEN processing` | Claimed, unACKed jobs | Growing without draining, worker crashes or slow side effects |
| **Oldest job age** | Actual queue wait time | Exceeds SLO even when LLEN looks low |
| **Job throughput** | Jobs claimed/ACKed per second | Producer outpacing consumers long-term |
| **Retry and DLQ counts** | Processing failure level | Retry loops, poison messages, broken dependencies |
| **Lease expired / reclaim rate** | Frequency of reassignments | Dead workers, overly short timeouts, slow downstream |
| **ACK mismatch / token mismatch** | Late or stale-claim ACKs | Spikes indicate lease/reaper/race issues |
| **Redis latency/memory/replication** | Infrastructure health | Latency spikes, OOM, eviction, replica lag, AOF issues |
| **Rejected by capacity** | Backpressure level | API overloaded; tune admission or workers |

Never rely on `LLEN` alone: a queue can appear nearly empty while individual jobs stall for minutes, or `processing` can remain stuck while `ready = 0`.

### 15.2. Lab inspection commands

```bash
redis-cli LLEN 'queue:{mail}:ready'
redis-cli LLEN 'queue:{mail}:processing'
redis-cli LRANGE 'queue:{mail}:ready' -10 -1
redis-cli LRANGE 'queue:{mail}:processing' 0 9
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO persistence
redis-cli INFO replication
redis-cli INFO clients
redis-cli SLOWLOG GET 10
```

Keep `LRANGE` **tightly bounded** to avoid dumping huge Lists or exposing sensitive payloads. `INFO clients` and client metrics show blocking/connection states by version; `SLOWLOG` measures server-side command execution only, excluding time spent waiting in blocking commands or network latency.

On Redis Cluster, inspect the primaries actually owning each queue partition. Running `INFO` on a single node does not represent the entire cluster.

### 15.3. Periodic inventory and reconciliation

Reaper state and job metadata can drift due to bugs, migrations, or version mismatches. Run controlled reconciliation jobs to check:

- Jobs in `processing` without lease/deadline metadata.
- Expired deadlines where the job is no longer in `processing`.
- Duplicate job IDs across `ready`/`processing`.
- Jobs marked complete in the database yet still present in queues.
- Missing payloads while job IDs remain in Lists.
- DLQ entries lacking sufficient replay metadata.

Avoid running `LRANGE processing 0 -1` on large Lists during peak traffic; paginate in bounded chunks or structure metadata for efficient sweeps. When fixing state, make requeue/ACK actions conditional and atomic so active jobs are never deleted mid-flight.

## 16. When Should You Migrate from List to Redis Streams?

Redis Streams fit better when you need:

- Consumer groups and **pending** state managed natively by Redis.
- Consumption acknowledgement with `XACK` and reclaiming pending entries via `XAUTOCLAIM` or `XCLAIM`.
- Multiple independent consumer groups reading the same stream.
- ID-based message tracing, replay, and managed retention.

| Criterion | Redis List | Redis Streams |
|---|---|---|
| Basic FIFO, simple producer–worker | Very suitable | Usable, more machinery |
| Blocking receive | `BRPOP`/`BLMOVE` | `XREAD`/`XREADGROUP BLOCK` |
| Consumer ACK | Must build manually, e.g., `LREM` | `XACK` |
| Pending/claim timeout | Must build metadata/reaper | Consumer groups + pending entries/claim primitives |
| Retries, DLQ, delayed jobs | Must build manually | Still needs business policy; pending/claim helps partially |
| Multiple independent consumer groups | Duplicate queues or build fan-out | Native consumer groups |
| Retention and sizing | `LTRIM` can drop unprocessed jobs | `XTRIM`/MAXLEN still requires careful pending/retention management |
| Idempotent external side effects | Must build manually | **Still must build manually** |

Streams **do not natively provide end-to-end exactly-once**, do not replace database transactions, and do not reduce Redis replication/failover loss to zero. However, once pending/ACK/claim semantics become central, Streams avoid much custom boilerplate compared to Lists.

## 17. Applied Scenario: Email Service in Java

Suppose an e-commerce application produces confirmation emails when orders commit.

**Requirements:** never lose committed order events; minimize duplicate emails; cap at 10,000 unfinished jobs; handle 100 emails/sec; retry transient email errors up to 5 times.

**Reference design:**

1. The order-creation DB transaction atomically writes an outbox row with a unique `eventId`.
2. A dispatcher reads unsent events, persists ID-referenced payloads, and calls the Lua admission script to cap active jobs.
3. When the queue is full, the dispatcher drops nothing: it keeps events in the outbox and retries with backoff.
4. Workers claim jobs via ready → processing with leases; simpler setups use `BLMOVE` + reconciliation, or atomic claim+lease scripts.
5. Workers send emails using an idempotency key if supported by the provider, record state in the database, and then ACK.
6. If a worker dies, the reaper reclaims expired-lease jobs; after more than 5 failures, jobs move to DLQ and trigger alerts.
7. Monitor `LLEN`, job age, completion rate, retries, DLQ, reconnects, and replica lag; run controlled failure drills.

**Clarification needed in implementation:** "at most 10,000 unfinished jobs" must include retry/delayed states, not just `ready + processing` if jobs live elsewhere. Likewise, 100 emails/sec is a capacity-planning assumption to validate against actual email provider rate limits.

## 18. Practice Exercises

### Exercise 1 — Reproducing job loss with BRPOP

On a test Redis instance:

```bash
redis-cli DEL lab:list:ready
redis-cli LPUSH lab:list:ready job-001
redis-cli BRPOP lab:list:ready 1
redis-cli LLEN lab:list:ready
```

Suppose the worker crashes right after `BRPOP`, before performing work. Explain why the job cannot be recovered from `ready`. If the producer received "write succeeded", does that guarantee the worker completed the job?

**Guidance:** The List was popped with no `processing` list or ACK; producer success only confirms enqueueing up to Redis's configured durability.

### Exercise 2 — Moving a job into processing

```bash
redis-cli DEL 'lab:{queue1}:ready' 'lab:{queue1}:processing'
redis-cli LPUSH 'lab:{queue1}:ready' job-001
redis-cli LPUSH 'lab:{queue1}:ready' job-002
redis-cli BLMOVE 'lab:{queue1}:ready' 'lab:{queue1}:processing' RIGHT LEFT 1
redis-cli LLEN 'lab:{queue1}:ready'
redis-cli LLEN 'lab:{queue1}:processing'
redis-cli LREM 'lab:{queue1}:processing' 1 job-001
```

**Guidance:** after `BLMOVE`, ready has one job left and processing has one job. `LREM` ACKs `job-001` and processing empties; claim/ACK sequence does not imply side-effect success unless the application strictly processes first and ACKs afterward.

### Exercise 3 — Analyzing a disconnect

A worker calls `BLMOVE`; Redis moves the job to `processing` but the TCP reply is lost. The worker reconnects and calls `BLMOVE` again.

Answer: Where is the first job? Which job can the second command receive? Why is "on reconnect, run `DEL processing` to clean up" the wrong fix? What component is needed to find and reassign the first job?

**Guidance:** The first job sits in `processing` per the scenario; the new command may pick up another job. A reaper/reconciliation process must recover orphaned jobs. Deleting `processing` drops every unACKed job.

### Exercise 4 — Building a 3-job capacity limit

Implement the Lua admission script from section 10.2 with `capacity=3`. Run concurrent producers and verify `LLEN ready + LLEN processing` never exceeds 3 **when no caller bypasses the script**. Explain why separate `LLEN` followed by `LPUSH` can exceed the cap.

Next, add a `delayed` state and propose how to update accounting to truly cap at 3 **unfinished** jobs. Specify when a job acquires a slot and when the slot is released.

### Exercise 5 — Retries, deduplication, and lease expiration

A job `charge-42` is claimed by worker A. A calls the payment API successfully, then disconnects before ACK. The lease expires and the reaper gives the job to worker B.

Design how:

- Worker B detects payment already succeeded using an idempotency key / transaction state.
- Worker A cannot mistakenly ACK B's newer claim.
- The job is ACKed once business state is clear.
- Bounded retries and DLQ never charge the customer twice.

**Guidance:** combine unique job ID + claim token, conditional ACK, and idempotency at the payment provider/database; leases alone cannot protect external side effects.

### Exercise 6 — Comparing List and Streams

With 10 workers, 3 independent consumer groups, timed retries, and per-consumer pending inspection, choose List or Streams? Contrast custom code needed for List against built-in Streams primitives and the business-layer limits that remain.

## 19. Self-Check Questions

1. With producer `LPUSH` and worker `BRPOP`, at which two ends does FIFO form?
2. What happens if a worker crashes right after `BRPOP` before sending an email?
3. Why is `BLMOVE ready processing RIGHT LEFT` safer than separate `RPOP ready` then `LPUSH processing`?
4. Does `BLMOVE` automatically create a lease or ACK?
5. What does `LREM processing 1 jobId` mean? Why must `jobId` be unique?
6. When a `BLMOVE` reply is lost, can the worker be sure the command never ran?
7. What is the weakness of running `BLMOVE` followed by `HSET lease` as two separate commands?
8. Why must an atomic claim script using `LMOVE` and lease creation poll instead of blocking inside the script?
9. Why must the claim token be verified during ACK or reclaim?
10. Why can lease expiration and retries still execute an email or payment twice?
11. Can separate `LLEN` then `LPUSH` enforce a queue limit with multiple producers?
12. Why is `LPUSH` + `LTRIM` unsuitable for jobs that must not be lost?
13. Is capping `ready + processing` sufficient when delayed retries hold many jobs?
14. Is a List key's TTL a per-job TTL?
15. Why might an acknowledged Redis write still be lost after a primary failover?
16. What gap between a database transaction and enqueueing does an outbox solve?
17. How must Redis Cluster hash tags be structured for `LMOVE` and multi-key scripts?
18. When does Redis Streams hold an advantage over custom List recovery?

## 20. Summary and Production Readiness Checklist

| Mandatory question | Required safeguard |
|---|---|
| **Does claiming a job risk losing it immediately?** | Know `BRPOP` is destructive; if recovery is needed, use ready → processing |
| **If a worker dies, who reassigns?** | Leases/timeouts, reaper, reconciliation, and stuck-job monitoring |
| **When do you ACK?** | Only after side effects are confirmed; ACK by job ID and claim token when using leases |
| **Are duplicate executions harmful?** | Idempotency/deduplication at the destination system, not just in Redis |
| **What if the queue fills up?** | Atomic admission, backpressure, rejection policy, or durable outbox |
| **Can retries loop forever?** | Backoff, attempt caps, DLQ, alerts, and controlled replay |
| **What if Redis loses data?** | AOF/RDB, replication/failover, RPO/RTO, and durable source of truth when needed |
| **Running on Cluster?** | Keys in atomic moves/scripts must share a slot; partition queues for throughput |
| **Enough observability?** | Ready, processing, oldest age, claim/ACK, timeouts, retries, DLQ, CPU/memory, and rejections |
| **Should Streams replace List?** | Evaluate when pending/ACK/claim/multi-consumer tracking becomes central |

**Most important takeaway:** Redis List is a simple, fast queue primitive, **not a complete task-completion guarantee behind a single blocking pop**. Preventing job loss requires tracking processing state; recovery requires leases/reapers; avoiding duplicate impact requires idempotency; preventing overload requires atomic admission/backpressure. All of these must be evaluated alongside Redis persistence, replication, Cluster constraints, and Java client limits.

### Official Redis Documentation

- [LPUSH](https://redis.io/docs/latest/commands/lpush/), [RPOP](https://redis.io/docs/latest/commands/rpop/), and [BRPOP](https://redis.io/docs/latest/commands/brpop/) — List queue foundations.
- [LMOVE](https://redis.io/docs/latest/commands/lmove/) and [BLMOVE](https://redis.io/docs/latest/commands/blmove/) — atomic item transfer and blocking move.
- [BRPOPLPUSH](https://redis.io/docs/latest/commands/brpoplpush/) — legacy command and replacement guidance.
- [LREM](https://redis.io/docs/latest/commands/lrem/), [LLEN](https://redis.io/docs/latest/commands/llen/), and [LTRIM](https://redis.io/docs/latest/commands/ltrim/) — manual ACK, inspection, and bounding.
- [Redis Lists](https://redis.io/docs/latest/develop/data-types/lists/) — data characteristics and List usage.
- [Redis transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) and [Redis programmability](https://redis.io/docs/latest/develop/programmability/) — atomicity and scripting.
- [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/), [XACK](https://redis.io/docs/latest/commands/xack/), and [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/) — alternatives to evaluate when pending/ACK/claim are needed.
