# Task Scheduling, Delayed Queues, and Timeliness Bounds with Redis

## 1. Real-World Scenarios and Lesson Objectives

An e-commerce application using Redis with Java/Spring needs to execute tasks that should not run immediately upon request arrival:

- After creating an unpaid order, **15 minutes later** it must check status and release the reservation if still unpaid.
- When calling an email service fails, the system must **retry after 30 seconds, 2 minutes, and 10 minutes** instead of hammering retries continuously.
- Every morning at **08:00 in the business time zone**, the application generates a batch of reminders.
- An OTP request expires **before 10:05**; delivering a code late past that point makes no sense.
- The system wants 99.9% of tasks to start **no later than 2 seconds** after their scheduled time, while detecting tasks that miss that mark.

These cases involve three distinct concepts:

1. **Scheduling:** determining which task is eligible to run and starting when.
2. **Delayed queue:** holding work until a target timestamp, then moving it into the active processing flow.
3. **Timeliness bounds (deadlines and timeliness SLOs):** defining how late constitutes a violation, or after what cutoff a task must be rejected/canceled.

Redis supports building these patterns via **Sorted Sets**, **Streams**, **Lua/Redis Functions**, Strings with TTL, and atomic updates. However, **Redis is not a real-time timer**: there is no guarantee every task triggers to the exact millisecond under server overload, network faults, or failover. To preserve business semantics, separate due timestamps, actual start times, execution limits, and recovery mechanisms.

After this lesson, learners will be able to:

- Represent schedules using Sorted Sets scored by Unix timestamps, rather than relying on key TTLs as exact schedulers.
- Move due items into a Redis Stream atomically within Redis's guarantees, then consume and acknowledge them.
- Design retries, exponential backoff, dead-letter handling, deduplication, and task cancellation.
- Analyze failure windows across the database, Redis, workers, and external services.
- Instrument **schedule lag**, deadline misses, pending entries, consumer lag, and run load/failover tests.

Scope falls under the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, using Redis Sorted Sets, Streams, TTL, transactions, replication, clustering, and Java clients. Examples run against test Redis `127.0.0.1:6380`; paths, queue names, and numbers are illustrative, not copy-paste production settings.

## 2. Time Semantics to Align On

A scheduled task typically tracks these timestamps:

| Name | Meaning | Example |
| --- | --- | --- |
| `createdAt` | When the task was created | Order created at 10:00 |
| `dueAt` / `notBefore` | **Earliest** instant the task is eligible to run | Cancel hold **from** 10:15 |
| `startedAt` | When a worker actually began processing | Worker picked up job at 10:15:01.2 |
| `finishedAt` | When a final outcome was reached | DB checked and updated at 10:15:02.6 |
| `latestStartAt` | Latest cutoff where **starting** is still useful | Must begin sending OTP before 10:05 |
| `latestFinishAt` | Latest cutoff to **complete** work | Must finish reconciliation before 11:00 |
| `attempt` | Attempt count toward success | Attempt 2 after timeout |
| `leaseUntil` | Expiration of the current worker's processing right | Disconnected worker loses lease after this limit |

Measure these separately:

\[
\begin{aligned}
\text{scheduleLagMs} &= \max(0,\;startedAtMs-dueAtMs),\\
\text{executionMs} &= finishedAtMs-startedAtMs,\\
\text{endToEndMs} &= finishedAtMs-createdAtMs.
\end{aligned}
\]

A task starting before `latestStartAt` can still miss `latestFinishAt`. Thus, "on-time execution" should not be measured merely by `ZPOPMIN` or `XREADGROUP` counts. Illustrative **example SLO**: "In any 30-day window, 99.9% of eligible jobs start within 2,000 ms of `dueAt`; never send notifications past `latestStartAt`; every violated job is logged and reconciled." Clearly specify eligible jobs, observation window, outage accounting, and approved incident exclusions.

### UTC, Business Time Zones, and DST

Store **one-off execution instants** as Unix epoch milliseconds (UTC), e.g., integers stored as Sorted Set scores. Unix timestamps measure an exact **instant**, avoiding time-zone ambiguity inside queues.

A recurring schedule like "08:00 daily in `Asia/Ho_Chi_Minh`" must be computed from **date, time of day, and business time zone**, then converted per occurrence into a UTC instant. In time zones observing daylight saving time (DST), a local hour can be skipped or occur twice. Application rules must decide how to handle skipped/duplicated hours. Never assume "run every 24 hours" always equals "08:00 local time every day."

`dueAt` is not TTL: an item sitting in a Sorted Set becomes due only when a scheduler observes its score and transitions state. Redis itself **never pops items out of a Sorted Set automatically at their score timestamp**.

## 3. Choosing Architecture by Durability and Latency Tolerance

| Approach | Suited For | Limitations to Understand |
| --- | --- | --- |
| Application job scheduler + database | Critical recurring schedules needing durability and auditability | Must coordinate multiple scheduler instances, locking, and dispatch |
| Redis Sorted Set as delayed queue | Many short jobs needing fast due-item lookup with tolerable lag | ZSET orders items; **lacks** ACKs/pending/retries |
| Redis Stream + consumer group | Processing ready jobs, load-balancing workers, pending tracking & ACKs | Streams do not trigger automatically at `dueAt` |
| **ZSET + Stream** | Delaying jobs before handing off to ACKed workers | Must move safely, deduplicate, and monitor backlog |
| Database job table + Redis ZSET/Stream | Critical tasks that must survive Redis restarts/failovers | Needs outbox/reconciliation and DB-backed state |
| Dedicated scheduler/queue platform | Complex schedules, strict SLAs, built-in retry/observability | Extra infrastructure; compare semantics per deployment |

For payments, inventory release, entitlement renewals, or unique events **that must not be lost**, Redis can accelerate scheduling and dispatch while **durable job records and final states** stay in a database or suitably durable queue platform.

Architecture diagram:

```mermaid
flowchart LR
    A[API or business event] --> B[DB transaction and job record]
    B --> C[Outbox publisher]
    C --> D[Redis ZSET: dueAt]
    D --> E[Scheduler poll + Lua]
    E --> F[Redis Stream: ready]
    F --> G[Consumer group: workers]
    G --> H[DB CAS, deadline check, and execution]
    H --> I[ACK / retry / DLQ]
    I --> B
    J[Metrics and reconciliation] --> B
    J --> D
    J --> F
```

Pure Redis demos can omit the DB/outbox, yet jobs can then be lost under Redis persistence/failover risks; document that clearly as an **architectural limit**.

## 4. Sorted Set Pattern: Score as Earliest Eligible Time

A Sorted Set holds **unique members** paired with **floating-point scores**. We store:

```text
dq:{billing}:due    (Sorted Set)
  job-001  -> dueAtMs
  job-002  -> dueAtMs
  job-003  -> dueAtMs
```

Current Unix millisecond timestamps sit well inside the exact integer range of IEEE-754 doubles (under `2^53`), making them suitable scores. Members should be **the ID of a specific execution**, avoiding sensitive payloads. Metadata like `deadline`, version, and status belong in the database/job store or a separate structure with explicit durability rules.

### 4.1. Scheduling and Reading Due Items

Commands below use `1893456000000` (2030-01-01T00:00:00Z) to illustrate syntax:

```bash
# Dedicated test Redis; never touch production queues.
redis-cli -p 6380 ZADD 'dq:{billing}:due' NX 1893456000000 job-001
redis-cli -p 6380 ZSCORE 'dq:{billing}:due' job-001
redis-cli -p 6380 ZRANGE 'dq:{billing}:due' 0 -1 WITHSCORES

# Once nowMs >= dueAtMs, query due items by score.
# Fixed number is only for illustration, never hardcode instead of runtime clock.
redis-cli -p 6380 ZRANGE 'dq:{billing}:due' '-inf' 1893456000000 \
  BYSCORE LIMIT 0 10
```

Commands:

- `ZADD key NX score member`: adds only if member is absent; helps prevent scheduling the same `jobId` twice in the ZSET.
- `ZADD key XX score member`: updates score only for existing members; useful for rescheduling when source state permits.
- `ZSCORE`: inspect a job's scheduled timestamp.
- `ZRANGE key -inf nowMs BYSCORE LIMIT 0 N`: read up to N due jobs in ascending score order (Redis 6.2+). Older versions use `ZRANGEBYSCORE`.
- `ZCARD`/`ZCOUNT`: total queued jobs and currently due jobs.

**Never use `ZPOPMIN` alone to run due jobs.** It pops the lowest-scored member **even if its score is still in the future**. Popping first, checking `dueAt`, and crashing before re-inserting loses the job. Also never use separate `ZRANGE → ZREM → process` across concurrent schedulers: without coordination, multiple workers can pick up the same job or lose it after deletion.

### 4.2. Dispatch Timing Must Rely on Controlled Clocks

Application hosts can suffer clock drift. When polling the ZSET, reading Redis `TIME` provides a shared clock **within the Redis node**. `TIME` returns Unix seconds and microseconds; convert properly to milliseconds:

```lua
local t = redis.call("TIME")
local nowMs = tonumber(t[1]) * 1000
            + math.floor(tonumber(t[2]) / 1000)
return nowMs
```

Redis `TIME` still depends on the node's OS clock; failing over to a node with a skewed clock shifts when jobs appear due. Use NTP sync, clock-offset monitoring, and DB boundaries for strict business deadlines. When processes must never run early, workers should re-check `dueAt` against an **authoritative time source** before causing side effects.

## 5. Moving from Delayed Queue to Ready Queue

Goal: separate two responsibilities:

- **ZSET** holds IDs and due timestamps; a scheduler polls batches where `dueAt <= now`.
- **Stream** holds ready messages delivered via consumer groups with pending tracking and ACKs.

Redis Lua scripts run without other commands interleaving on **the same instance**. In Redis Cluster, keys touched by a script must share a hash slot. Example:

```text
dq:{billing}:due      # Redis Sorted Set
dq:{billing}:ready    # Redis Stream
```

### 5.1. Lua: Moving a Batch of Due Jobs

```lua
-- KEYS[1] = dq:{billing}:due      (Sorted Set)
-- KEYS[2] = dq:{billing}:ready    (Stream)
-- ARGV[1] = max jobs per batch, e.g., 100
local batch = tonumber(ARGV[1])
if not batch or batch < 1 or batch > 1000 then
    return redis.error_reply("invalid batch")
end

local clock = redis.call("TIME")
local nowMs = tonumber(clock[1]) * 1000
            + math.floor(tonumber(clock[2]) / 1000)

local dueIds = redis.call(
    "ZRANGE", KEYS[1], "-inf", nowMs, "BYSCORE", "LIMIT", 0, batch
)
local moved = 0
for _, jobId in ipairs(dueIds) do
    local score = redis.call("ZSCORE", KEYS[1], jobId)
    if score then
        -- Write to Stream BEFORE removing from ZSET.
        redis.call("XADD", KEYS[2], "*",
            "jobId", jobId, "dueAtMs", score)
        redis.call("ZREM", KEYS[1], jobId)
        moved = moved + 1
    end
end
return moved
```

Under normal conditions, one scheduler running the script cannot be interleaved by another; jobs enter the Stream before leaving the Sorted Set. **The `XADD → ZREM` order is intentional**: if `XADD` fails due to OOM, the job remains in the ZSET; if `XADD` succeeds yet `ZREM` fails on a rare runtime error, the job appears in both places and gets delivered twice. Workers need idempotency.

**Atomicity boundary:** Lua prevents interleaving between Redis commands, yet **does not automatically roll back** earlier writes if a mid-script error occurs. Nor does it span atomic transactions across databases, SMTP, HTTP APIs, or external brokers. A Redis crash/failover can drop unpersisted or unreplicated writes. Therefore, this script reduces races and favors avoiding lost jobs within Redis, **without claiming system-wide exactly-once execution**.

If a job is canceled or rescheduled while the scheduler moves it:

- Removing/rescheduling in the ZSET must coordinate with status/version in the job store.
- Once added to the Stream, deleting from the ZSET cannot "recall" the message. Workers must re-verify `CANCELLED` status, `scheduledVersion`, and deadlines at the source before running.
- Never reuse one `jobId` across multiple scheduled runs; issue distinct `executionId`/`generation` values per run.

### 5.2. Why Not Use Key Expiry Notifications as a Scheduler?

An appealing but flawed pattern:

```text
SET scheduled:job-001 payload EX 900
SUBSCRIBE __keyevent@0__:expired
```

Keyspace notifications use Pub/Sub semantics, not a durable queue. Disconnected subscribers miss events; Redis restarts alter state; expiration events **do not fire at the exact instant TTL hits zero**, since Redis deletes keys when active/passive expiration runs. Never rely on this as the sole trigger for payments, inventory release, contract expiration, or strict-deadline jobs.

Use TTL to **clean up metadata/idempotency markers after retention expires**, while managing due timestamps, ready queues, and job states explicitly.

## 6. Streams and Consumer Groups: Dispatch, Pending, and ACK

Once the scheduler moves jobs into the Stream, create the consumer group ahead of messages or choose the proper initial read offset:

```bash
# Test Redis 6380; create group at ID 0 so existing history can be read.
redis-cli -p 6380 XGROUP CREATE 'dq:{billing}:ready' billing-workers 0 MKSTREAM

# Worker w1 reads messages not yet delivered to any consumer in the group.
redis-cli -p 6380 XREADGROUP GROUP billing-workers w1 \
  COUNT 10 BLOCK 2000 STREAMS 'dq:{billing}:ready' '>'
```

If the group already exists, `XGROUP CREATE` returns `BUSYGROUP`; startup handlers should treat that as already initialized rather than recreating continuously. Creating a group at `$` receives only messages added **after creation**, risking skipping prior backlog if misused.

Processing flow for one message:

```mermaid
sequenceDiagram
    autonumber
    participant S as Scheduler
    participant R as Redis ZSET + Stream
    participant W as Worker
    participant D as Job DB
    S->>R: Lua moves due jobs to Stream
    W->>R: XREADGROUP(... >)
    R-->>W: streamId, jobId, dueAtMs
    W->>D: Fetch job + check version/deadline
    W->>D: Claim by status/lease
    D-->>W: Permitted / already done / canceled
    W->>W: Execute idempotently
    W->>D: Persist outcome state
    W->>R: XACK streamId
```

Stream states to distinguish:

- **New** messages: read via `XREADGROUP ... STREAMS key >`.
- **Pending** messages: delivered to a consumer in the group but not yet `XACK`ed. If a worker dies, the message stays in the Pending Entries List (PEL) for recovery.
- `XACK stream group id`: marks processing complete in the group, removing it from pending; **does not delete the entry from the Stream**.
- `XPENDING`: inspects pending counts, consumers, and idle times.
- `XAUTOCLAIM` (Redis 6.2+): transfers ownership of sufficiently idle pending messages to another consumer for reprocessing.

Example:

```bash
redis-cli -p 6380 XPENDING 'dq:{billing}:ready' billing-workers

# In lab, recovery-1 reclaims entries pending idle >= 60 seconds.
redis-cli -p 6380 XAUTOCLAIM 'dq:{billing}:ready' \
  billing-workers recovery-1 60000 0-0 COUNT 10

# Only ACK after confirming work finished or was safely skipped.
# Replace 1890000000000-0 with the real stream ID from XREADGROUP.
redis-cli -p 6380 XACK 'dq:{billing}:ready' billing-workers \
  1890000000000-0
```

`min-idle-time` must exceed normal processing duration or tie to heartbeats/leases. If too short, worker B reclaims work while worker A is still running, causing duplicate processing. `XAUTOCLAIM` provides **at-least-once** recovery, not exclusive locks on external side effects.

### 6.1. Never Trim Away Unprocessed Pending Entries

`XADD ... MAXLEN`, `XTRIM`, or retention policies can remove entries from the Stream. Size retention larger than backlog, outage duration, retry span, and audit needs, while monitoring PEL size and reclaim health. Trimming an active pending entry destroys payload recovery from the Stream. For business-critical jobs, keep job IDs and payloads in a durable database/job store for reconstruction and reconciliation.

When spanning Redis nodes/Cluster slots, keep the ZSET and Stream used by Lua in **the same slot**. One high-volume queue can become a hot slot; shard across queues by tenant/bucket/hash tag with multiple scheduler workers, aggregating metrics across queues.

## 7. Task State Design and Source of Truth

A database row answers "did this job actually run?" far better than inspecting ZSET/Stream alone:

```sql
-- PostgreSQL example, illustrative schema for discussion.
CREATE TABLE scheduled_jobs (
    execution_id UUID PRIMARY KEY,
    job_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    due_at TIMESTAMPTZ NOT NULL,
    latest_start_at TIMESTAMPTZ,
    latest_finish_at TIMESTAMPTZ,
    status TEXT NOT NULL CHECK (
      status IN (
        'SCHEDULED', 'RUNNING', 'SUCCEEDED',
        'RETRY_WAIT', 'CANCELLED', 'EXPIRED', 'FAILED'
      )
    ),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    version BIGINT NOT NULL DEFAULT 0,
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX scheduled_jobs_due_idx
ON scheduled_jobs (due_at)
WHERE status IN ('SCHEDULED', 'RETRY_WAIT');
```

All state transitions should be conditional to avoid lost updates. For example, starting a run once due and uncanceled:

```sql
-- SQL transaction checking lease and deadline at the database.
UPDATE scheduled_jobs
SET status = 'RUNNING',
    attempt_count = attempt_count + 1,
    version = version + 1,
    lease_owner = :worker_id,
    lease_until = now() + interval '60 seconds',
    updated_at = now()
WHERE execution_id = :execution_id
  AND status IN ('SCHEDULED', 'RETRY_WAIT')
  AND due_at <= now()
  AND (latest_start_at IS NULL OR latest_start_at >= now())
RETURNING execution_id, version, attempt_count;
```

If zero rows return, the worker reads current status to tell whether the job succeeded, was canceled, is not yet due, or expired. Never perform side effects solely because a message arrived from the Stream.

**A SQL lease still cannot stop worker A from running past lease expiry** if A pauses long and resumes. Worker B can take a new lease. External calls need idempotency keys keyed by `execution_id`, or target-verified fencing tokens/versions. When external targets lack checks, design reconciliation/compensation and accept that "exactly once" is not guaranteed.

### 7.1. The DB Commit → Redis Boundary

If an API executes:

```text
INSERT scheduled_jobs
COMMIT DB
ZADD Redis
```

Crashing between `COMMIT` and `ZADD` leaves a job in the DB that is never scheduled. Reversing the order (`ZADD` before commit) risks workers seeing a missing job or SQL rolling back.

Solution for jobs that must not be lost:

1. In **one DB transaction**, write both the job and an event to a **transactional outbox**.
2. A publisher reads committed outbox rows and calls `ZADD NX` for that `executionId` into the ZSET. Duplicate publishing must be safe; mark outbox rows published in a crash-safe flow.
3. A **reconciliation worker** scans `SCHEDULED`/`RETRY_WAIT` jobs unaddressed past a threshold, rebuilding schedules from the DB if ZSET/Stream lost state.
4. Workers perform side effects only after a valid DB claim, checking deadlines/idempotency, then persist results.

```mermaid
flowchart TD
    A[BEGIN DB transaction] --> B[INSERT job + outbox event]
    B --> C[COMMIT]
    C --> D[Publisher ZADD NX]
    D --> E[Scheduler moves to Stream]
    E --> F[Worker claims in DB]
    F --> G{Valid and within deadline?}
    G -->|Yes| H[Idempotent execution]
    G -->|No| I[Skip or record EXPIRED/CANCELLED]
    H --> J[Persist outcome + ACK]
    I --> J
    K[Reconciliation] --> B
    K --> D
    K --> F
```

**Recovery caveat:** if the Stream already moved a job before the worker updated the DB, reconciliation might see `SCHEDULED` and re-add it to the ZSET, creating a duplicate delivery. Protocols must tolerate **at-least-once** delivery using versioned/idempotent claims rather than assuming a job lives in only one place at any moment.

## 8. Retries, Backoff, Dead-Letter Queues, and Attempt Limits

Never retry all errors identically. Transient network errors, timeouts, or HTTP 503s can retry; invalid input, revoked permissions, or missed deadlines normally should **not**.

Capped exponential backoff with jitter:

\[
\text{baseDelay}_n=\min(\text{maxDelay},\,\text{initialDelay}\times2^{n-1})
\]

Example with `initialDelay = 30 seconds`, `maxDelay = 10 minutes`:

| Retry Attempt | Base Delay | Actual Range with 0–100% Full Jitter |
| --- | ---: | --- |
| 1 | 30 seconds | 0–30 seconds |
| 2 | 60 seconds | 0–60 seconds |
| 3 | 120 seconds | 0–120 seconds |
| 4 | 240 seconds | 0–240 seconds |
| 5 onward | grows up to 600 seconds cap | never exceeds 600 seconds |

Full jitter avoids thundering-herd retries across workers. When deadlines are hard bounds, check `nextRetryAt <= latestStartAt` or verify expected completion fits inside `latestFinishAt`; never schedule retries for expired work.

Common retry mechanisms with Redis Streams:

- **Leave pending and reclaim:** worker skips `XACK`, allowing `XAUTOCLAIM` after idle timeout; easy to build, though exact per-attempt backoff is awkward unless `nextRetryAt` is stored and respected by consumers.
- **Return to delayed ZSET then ACK:** persist retry status and `nextRetryAt` in DB, re-add to ZSET, then ACK the old Stream message. On the same Redis node, one Lua script can run `ZADD` **before** `XACK`. If DB/Redis fails mid-way, duplicates can occur—handled by source claims and idempotency.
- **DLQ (dead-letter queue):** after max attempts or non-recoverable errors, store job and error details in an inspectable store; define who investigates, when to replay, and protect sensitive payloads.

Golden rule: **ACK only after persisting a final status or durable retry handoff**, never immediately when popping the message. ACKing upfront and crashing loses the pending entry for recovery.

## 9. Deduplication and Limits of "Exactly Once"

Suppose a worker calls an email API:

```text
1. Worker reads stream message.
2. Provider accepts email and returns 202 Accepted.
3. Worker crashes before writing SUCCEEDED and XACK.
4. Another consumer reclaims and sends the email again.
```

Redis has no idea the external provider already acted. Even with atomic `XADD`/`ZREM` and single-claim DB locks, an external system can execute a request right before the client disconnects.

For every job with side effects, apply:

- **Stable idempotency keys:** e.g., sending `executionId` to payment/mail providers that support it. Never generate fresh keys on retries.
- **CAS state transitions / unique constraints:** result tables with unique keys per job/business event, checking versions and states.
- **No blind replays:** when an outcome is unknown, query the provider or business ledger before retrying.
- **Fenced leases:** workers pass versions/tickets so target stores reject expired holders.
- **Never claim end-to-end exactly-once** unless the target supports it or a verified side-effect protocol exists.

The practical norm is **at-least-once delivery + idempotent processing**, backed by audit trails and reconciliation when external outcomes are uncertain.

## 10. Cancellation, Rescheduling, and Recurring Cron Schedules

### 10.1. Canceling Tasks

The API marks `CANCELLED` in the DB via transaction, then optionally calls `ZREM` on the ZSET to save scheduler work. If the job already entered the Stream, the message may still be delivered; workers must **check DB status before side effects** and ACK canceled jobs.

**Unavoidable race:** a worker may claim or call the provider right before cancellation commits. Cancellation cannot automatically undo committed external effects. Define cutoff points and `CANCELLATION_REQUESTED` states for long-running workflows.

### 10.2. Rescheduling

Never mutate Redis scores as the sole authority. Update `dueAt` and `version` in the DB; the outbox emits a reschedule event for the right generation. If an old event arrives late, publisher/worker version checks prevent overwriting the newer schedule.

For example, a job moved from 10:00 to 10:30 might still have a 10:00 event in the Stream: the worker refuses to run at 10:00 because the DB shows `dueAt=10:30` and a higher version. It becomes eligible only at 10:30. When updating Redis directly, use `ZADD XX`/`ZADD` aligned with state so stale events cannot push scores backward.

### 10.3. Recurring Schedules and Cron

A recurring schedule splits **schedule definition** (`scheduleId`, time zone, cron expression, misfire policy) from **occurrences** (`executionId`, concrete `dueAt`). Never reuse one job ID across occurrences:

```text
scheduleId = daily-summary
timezone = Asia/Ho_Chi_Minh
cron = 0 8 * * *              # example 5-field cron syntax
occurrence-2026-11-29-08-00 -> executionId=A, concrete UTC dueAt
occurrence-2026-11-30-08-00 -> executionId=B, concrete UTC dueAt
```

Cron libraries vary across 5, 6, or 7 fields; match your parser (Spring typically adds seconds). Compute next fire times with a time-zone-aware library, then insert a fresh `executionId` guarded by a **unique `(scheduleId, occurrenceInstant)` constraint** in the DB to stop multiple schedulers from spawning duplicate occurrences.

If the system is down for 3 hours, each schedule needs a *misfire* policy:

| Policy | Meaning | Suitable For |
| --- | --- | --- |
| `SKIP` | Drop missed runs, wait for next future run | Time-sensitive alerts that lost relevance |
| `RUN_ONCE_NOW` | Coalesce missed runs into one immediate run | Summary refreshes where running every missed slot is unnecessary |
| `CATCH_UP_ALL` | Run every missed occurrence | Period accounting, requiring rate limits and idempotency |
| `FAIL_AND_ALERT` | Do not run late; log violation and alert operators | Strict business deadlines |

Never label a catch-up run hours later as "processed on time."

## 11. Deadlines: When to Run vs. When to Reject

Imagine an OTP job created at 10:00 with `dueAt=10:00:30` and `latestStartAt=10:05`. If a worker receives it at 10:06, **do not send the OTP** just to drain the queue. Delivering an expired code confuses users about validity.

A simple state machine:

```mermaid
stateDiagram-v2
    [*] --> SCHEDULED
    SCHEDULED --> RUNNING: dueAt reached + valid claim
    SCHEDULED --> CANCELLED: cancel requested
    SCHEDULED --> EXPIRED: past latestStartAt
    RUNNING --> SUCCEEDED: completed
    RUNNING --> RETRY_WAIT: transient error + within deadline
    RUNNING --> FAILED: non-recoverable error / retries exhausted
    RUNNING --> EXPIRED: expired per policy
    RETRY_WAIT --> RUNNING: retry time reached + claimed
    RETRY_WAIT --> EXPIRED: past deadline
    SUCCEEDED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    FAILED --> [*]
```

Separate two checks:

- **Start deadline (`latestStartAt`):** verify **before** side effects; transition overdue jobs to `EXPIRED`/DLQ per policy.
- **Finish deadline (`latestFinishAt`):** may need timeouts, cooperative cancellation, and compensation. Client HTTP timeouts **do not prove the target service stopped**; reconcile outcomes.

Design choice required: once started on time but running past finish deadline, do you finish, abort, or flag a violation and compensate? Email, payments, booking releases, and reports have different answers.

### 11.1. Can Exact On-Time Execution Be Guaranteed?

No. Schedulers poll or wake; Redis can be busy, JVMs hit GC pauses, OS schedulers lag, networks add RTT, and processes crash. Observed lag combines:

\[
T_{\text{lag}}
\approx T_{\text{poll}}+
T_{\text{dispatch}}+
T_{\text{queue}}+
T_{\text{worker}}+
T_{\text{clockError}}.
\]

This is an analytical model, not a strict additive formula across every path. For instance, a 500 ms polling loop adds up to ~500 ms poll wait normally without backlog, yet **cannot promise a hard 500 ms bound** during process stalls or failovers.

For hard deadlines, define safe behavior when timeliness cannot be met: reject overdue actions, reconcile in the DB, use independent fallbacks, and alert—instead of treating `TTL` or cron as real-time promises.

## 12. Java/Spring: Application-Level Scheduler Implementation

The snippet below shows invoking a Redis Lua script via Spring Data Redis; dependencies are injected and the script resides in a `RedisScript<Long> dispatchDueScript` bean loaded from Java resources. This is a **core example**, not a full production service.

```java
// Java 17+, Spring Data Redis; imports and bean configuration omitted.
@Service
class RedisDueJobDispatcher {
    private final StringRedisTemplate redis;
    private final RedisScript<Long> dispatchDueScript;

    RedisDueJobDispatcher(
            StringRedisTemplate redis,
            RedisScript<Long> dispatchDueScript) {
        this.redis = redis;
        this.dispatchDueScript = dispatchDueScript;
    }

    // Multiple dispatchers may run: script prevents interleaving on the same slot.
    @Scheduled(fixedDelayString = "${jobs.scheduler.poll-ms:500}")
    public void dispatchReadyJobs() {
        Long count = redis.execute(
            dispatchDueScript,
            List.of("dq:{billing}:due", "dq:{billing}:ready"),
            "100"
        );
        if (count == null) {
            throw new IllegalStateException("Redis script did not return count");
        }
        // Metrics: count, latency, backlog, and scheduler errors.
    }
}
```

`@EnableScheduling` must be enabled in Spring configuration. If multiple dispatcher instances run the script, Redis serializes access on that slot, reducing duplicate polling transfers—yet **does not** eliminate duplicates from Redis failover, retries, state bugs, or partial-write failures. For huge queues, tune batch sizes and poll intervals with measurements; avoid long-running scripts that block other Redis commands.

Stream workers can use Spring Data Redis Stream listener containers, Lettuce/Jedis, or an `XREADGROUP` loop. Processing pseudocode should follow this sequence:

```java
void handle(ReadyMessage message) {
    // Authoritative state source: DB, not just Stream payload.
    Job job = jobRepository.get(message.executionId());

    if (job.isTerminal() || job.isCancelled()) {
        stream.ack(message.streamId());  // Safe skip
        return;
    }

    if (job.isBeforeDueAt() || job.isPastLatestStart()) {
        // Not due yet: hand off back per current dueAt;
        // past due: mark EXPIRED via DB transaction.
        reconcileScheduleOrExpire(job);
        stream.ackAfterDurableHandoff(message.streamId());
        return;
    }

    Claim claim = jobRepository.claimIfEligible(message.executionId());
    if (!claim.granted()) {
        reconcileIfNeeded(job);
        stream.ackOnlyIfSafe(message.streamId());
        return;
    }

    // Target provider or DB must support deduplication on retries.
    ExternalResult result = executor.execute(
        claim.job(), claim.executionIdAsIdempotencyKey()
    );
    jobRepository.persistResultWithVersionCheck(claim, result);
    stream.ack(message.streamId());
}
```

Methods like `ackAfterDurableHandoff` are **pseudocode expressing business conditions**. Real code must handle DB/Redis update ordering, stuck `RUNNING` states, and recovery. Never treat `XACK` success as proof DB/provider side effects completed.

### 12.1. Timeouts and Cancellation Tokens

Suppose a worker has a 10:05 deadline and its HTTP client times out at 10:04:59: a timeout only says the client **missed the reply**, not that the provider skipped the work. Retries must preserve the same idempotency key or query status first. For long jobs, combine DB lease heartbeats with cooperative cancellation checks between steps; expired-lease workers must stop cooperatively. If operations cannot cancel, design compensation rather than promising "instant abort."

## 13. Redis Cluster, Replication, Persistence, and Failure Windows

### 13.1. Same-Slot Keys and Load Distribution

The Lua script in section 5 touches both ZSET and Stream, so both keys must share a hash tag:

```text
dq:{billing}:due
dq:{billing}:ready
```

One slot becomes a bottleneck if millions of jobs funnel through a single scheduler primary. Shard into numbered queues/groups:

```text
dq:{billing-00}:due / dq:{billing-00}:ready
dq:{billing-01}:due / dq:{billing-01}:ready
...
```

Pick shards by tenant or hash of `executionId`, ensuring reschedules, cancellations, and retries route to the exact same shard. Do not assume Sorted Sets across shards maintain **global order**; if global fairness is needed, add extra coordination. Adding primaries scales only across distributed queues, not one hot key.

### 13.2. Redis Failover Can Lose Latest Writes

Redis replication is normally asynchronous; a primary ACKing `ZADD` or `XADD` may crash before the promoted replica receives it. RDB/AOF settings vary in durability; `appendfsync everysec` limits loss in many scenarios without guaranteeing zero command loss across every crash. `WAIT` waits for replica receipts without turning DB + Redis into one atomic commit or guaranteeing fsync.

For critical jobs:

1. Persist jobs and outbox events in a durable source first.
2. Use Redis to accelerate due-time detection and worker dispatch.
3. Run independent **reconciliation** scanning for jobs missing outcomes past deadlines, even if Redis ZSET/Stream were wiped.
4. Reconcile external effects by `executionId` before retrying irreversible actions.

### 13.3. Failure and Recovery Matrix

| Failure Point | Possible Consequence | Safe Handling |
| --- | --- | --- |
| DB commits job, process dies before `ZADD` | Schedule missing from Redis | Outbox/reconciliation re-enqueues job |
| `ZADD` succeeds, reply times out | Publisher unsure if queued | Retry with same job ID and version; do not spawn new execution |
| Scheduler picks job, `XADD` errors | Job stays in ZSET if script writes Stream first | Retry move; alert on Redis OOM/ACL |
| `XADD` succeeds, error before `ZREM` | Job exists in both Stream and ZSET | Worker/idempotency handles duplicate; reconciliation |
| Worker crashes before `XACK` | Message remains pending | `XAUTOCLAIM` or recovery, idempotent processing |
| Provider acted, worker crashed before DB write | Risk of duplicate side effect | Query provider or retry with idempotency key |
| Worker outlasts lease | Two workers think they own job | Fencing/versioning; target checks authority before writing |
| Failover loses recent `ZADD`/`XADD` | Job delayed or dropped from Redis queue | Rebuild from DB, track deadline misses |
| Stream trimmed too aggressively | Pending entries lose payload | Keep retention generous; durable payload/state in DB |
| Redis clock skews after failover | Jobs trigger early or late | NTP, verify due/deadline at authoritative source |
| Job canceled, message still in Stream | Worker still sees event | Check DB status/version before side effects |

Reliability must be tested under **realistic background load**, including `BGSAVE`, AOF rewrites, replica full syncs, failovers, and resharding. Benchmarks on idle Redis without persistence do not represent production.

## 14. Capacity Planning and On-Time Throughput

Suppose peak due rate is `6,000` jobs/minute, averaging 80 ms per job at the worker (including provider I/O); queue length and worker counts cannot be sized from Redis ops/s alone.

By Little's Law in steady state:

\[
L=\lambda W.
\]

Arrival rate \(\lambda=6{,}000/60=100\) jobs/second; with average service time \(W=0.08\) seconds, average **concurrently active jobs** is ~`8`. That is a theoretical average lower bound—**not** enough workers for p99, bursts, retries, or downtime.

To handle a 3× peak (300 jobs/second) at ≤60% worker utilization with one job per worker:

\[
N\ge \left\lceil\frac{300\times0.08}{0.60}\right\rceil=40.
\]

This initial estimate assumes **mean processing time and independence**. Factor in p95/p99 tails, provider jitter, retry rates, memory, connection pools, API concurrency caps, and DB status-update throughput. If the provider caps concurrency at 20, spinning up 40 workers will not cure queue lag.

Key metrics to watch:

- **Scheduler backlog:** `ZCARD` per due queue.
- **Overdue backlog:** `ZCOUNT key -inf nowMs`, per queue/tenant.
- **Schedule lag:** p50/p95/p99 of `startedAt - dueAt`, using **actual job start time** (never `XADD` time).
- **Ready stream lag:** unread messages per group, PEL size, max pending age.
- **Retries/attempts:** transient failure rate, attempt counts, `nextRetryAt`, DLQ, exhausted retries.
- **Deadline misses:** count/rate exceeding `latestStartAt`/`latestFinishAt`, grouped by job type and priority.
- **Durability:** outbox lag, reconciliation fixes, failovers, Redis latency, CPU, RSS, persistence, network.

With tight deadlines, **latency percentiles and actual overdue counts** matter far more than average QPS. Thousands of jobs sharing one due timestamp create steep bursts even at modest daily totals.

### 14.1. Polling and Batching

With a 500 ms poll and batch 100, one good pass moves up to 100 jobs; at 6,000 jobs/minute (100/sec), nominal dispatch matches average load. Yet if thousands of jobs fall due simultaneously, one batch leaves backlog; dispatchers can loop immediately whenever a full batch is moved to cut lag, capped by CPU and script runtime limits.

Never pass batches of tens of thousands into one long Lua script because Redis blocks other commands during script execution. Benchmark `batch=50, 100, 200` across poll intervals, tracking both Redis command latency and late-job counts.

## 15. Controlled Test Scenarios

### 15.1. Time and Load Tests

| Scenario | How to Trigger | What to Prove |
| --- | --- | --- |
| Not yet due | `dueAt=now+30s`, poll continuously | Not moved to ready before due per agreed clock |
| Job becomes due | `dueAt<=now`, two parallel schedulers | Normally moved once; workers tolerate duplicates under faults |
| Concurrent burst | 10,000 jobs sharing `dueAt` | p99 lag, backlog, and deadline misses stay within SLO |
| Worker crash before ACK | Claim job, run to checkpoint, kill worker | Stays pending and gets reclaimed without duplicate effects |
| Transient SMTP/API error | Inject controlled 503/timeouts | Retries with backoff+jitter, stops past deadline |
| Expired job | `latestStartAt < now` | Provider never called; logged as EXPIRED/violation |
| Cancel after Stream entry | Set DB `CANCELLED` | Worker reads event but triggers no side effect |
| Reschedule near due | Update `dueAt` + version mid-poll | Old run skipped; new schedule fires only on right generation |
| Redis failover | Switch primary in lab | Missing jobs detected; reconciliation restores from DB |
| Clock skew | Configure mocked/offset test clocks | Time source and deadline checks preserve contract |
| Stream trimmed too small | Hold pending entries and trim in lab | Alerts fire and jobs recover from DB |
| Cron across DST | Time zone crossing DST across occurrences | Skip/duplicate policy executes accurately |

Never run `FLUSHALL`, `DEBUG`, kill production Redis, or run destructive load tests against live customer systems. Failover, clock-skew, and persistence-loss drills belong in isolated, recoverable environments.

### 15.2. Barrier Concurrency Tests

With two dispatchers and one due job, synchronize both with a `CountDownLatch` to call the Lua script nearly simultaneously, then inspect Stream and ZSET. Normally the job leaves ZSET and enters Stream once; fault-injection testing between `XADD` and `ZREM` must tolerate duplicates and verify worker idempotency.

For workers, pause right after the provider responds and before `XACK`, then recover via `XAUTOCLAIM`. Assert zero duplicate orders/payments for the same `executionId`; counting Stream messages alone proves nothing.

### 15.3. Deadline Tests

Define a concrete SLO (e.g., `99.9% lag <= 2s`) and test across sustained load, bursts, retries, periodic AOF rewrites, and Redis failovers. Record each run:

```yaml
test_id: delayed-queue-20261129-a
environment: staging
redis_version: "record-actual-INFO-server"
queue: "dq:{billing}:due"
worker_group: "billing-workers"
load:
  scheduled_jobs: 100000
  peak_due_jobs_per_second: 300
  dispatcher_poll_ms: 500
  max_batch: 100
  worker_concurrency: 40
slos:
  start_lag_p99_ms_max: 2000
  deadline_miss_rate_percent_max: 0.1
measurements:
  start_lag_p99_ms: null
  deadline_miss_rate_percent: null
  duplicate_delivery_total: null
  duplicate_business_effect_total: null
  max_pending_age_ms: null
  reconciled_jobs_total: null
  failover_test: "not-run"
decision: "pending"
```

`null` means **not yet measured**, not passed. Where tooling permits, store histograms and UTC timelines per job type, reporting lag from **actual job start time** rather than publisher Stream writes.

## 16. Operations, Security, and Incident Runbook

### 16.1. Access Control

- Use ACLs scoping key prefixes and commands separately for API publishers, schedulers, workers, and observability tools. Consumers never need `FLUSHALL` or `CONFIG SET`.
- Enforce TLS where needed, keep Redis off the public Internet, restrict firewalls, and manage credentials in a secret manager.
- ZSET members and Stream entries appear in logs/backups: use opaque `executionId` values, keep sensitive payloads in secure stores, and never store payment tokens or passwords in queues.
- In Lua scripts, pass keys explicitly via `KEYS` rather than scanning keyspaces or implicitly accessing keys outside ACL scopes.

### 16.2. Runbook When Backlog Grows

1. Pinpoint where lag sits: overdue ZSET, scheduler dispatch, Stream pending, worker throughput, or slow providers.
2. Check Redis CPU/memory/latency, `INFO persistence`, networking, failovers, and slow commands.
3. Read `ZCARD`, `ZCOUNT` (at real `now`), `XINFO GROUPS`, `XPENDING`, retry counts, outbox lag, and DB states at the same timestamp.
4. If dispatchers stalled, restart with bounded batches and rate limits; if workers hung, reclaim pending entries once lease timeouts safely pass so two workers never cause duplicate effects.
5. Prioritize jobs nearing or past `latestStartAt` per policy. **Never blindly flush overdue jobs** into providers just to clear backlog.
6. Reconcile DB against queues; restore missing jobs preserving original `executionId`, and verify provider status before retrying irreversible steps.
7. Record actual deadline-miss rates and root causes, then tune capacity/polling/retries after recovery.

Once past the cutoff for safe side effects, record `EXPIRED` or an intervention status in the DB and alert. Never run `DEL` on a ZSET to "clear" jobs with unknown outcomes—that erases crucial evidence.

## 17. Pre-Deployment Design Checklist

- [ ] Distinguished `dueAt`, `latestStartAt`, `latestFinishAt`, metadata TTL, and timeliness SLOs.
- [ ] Execution instants stored in UTC; recurring schedules preserve time zone and DST/misfire rules.
- [ ] Redis ZSET scored by `dueAtMs`; never relying on key-expiration Pub/Sub as a durable scheduler.
- [ ] Atomic, batch-bounded Redis dispatch writes to Stream **before** removing from ZSET; workers tolerate duplicates.
- [ ] Stream uses consumer groups, `XACK`, `XPENDING`/`XAUTOCLAIM`, retention sizing, and recovery.
- [ ] Critical jobs use DB source of truth, outbox, and reconciliation for Redis/process crashes.
- [ ] Workers check status, due time, version, and deadlines at the source before side effects; Stream events alone are never sufficient proof.
- [ ] Retries classify errors, apply backoff/jitter, cap attempts, route to DLQ, and handle deadline misses.
- [ ] Idempotency keys/fencing or side-effect reconciliation enforced; never claiming system-wide exactly-once.
- [ ] Cancellations/reschedules/cron occurrences carry versions and execution IDs; stale events cannot trigger canceled work.
- [ ] In Cluster, Lua keys share a slot; queues are sharded and hot shards monitored for scaling.
- [ ] Instrumented p95/p99 schedule lag, overdue backlog, stream pending, outbox age, deadline misses, retries, and failovers.
- [ ] Tested concurrent dispatch, worker crashes, provider timeouts, failovers, clock skew, and backlog bursts.

## 18. Practice Exercises

**Exercise 1 — Choosing structures:** A job has `dueAt=10:15` and `latestStartAt=10:20`. Describe the ZSET key, score, Stream event, and conditions workers must check. Explain why a 15-minute key TTL cannot build a reliable scheduler.

**Exercise 2 — Analyzing atomicity:** Trace the timeline if a scheduler executes `ZREM` before `XADD` and Redis crashes in between. Fix it with Lua `XADD` then `ZREM`, and explain why worker idempotency is still required on runtime errors.

**Exercise 3 — Retries:** An SMS API job fails at 10:00 with retries at 30 seconds then 60 seconds, and `latestStartAt=10:01`. Which retry is still eligible to start? On timeout where the provider may have acted, what should the worker do?

**Exercise 4 — Consumer crash:** Worker A succeeded in calling a payment provider but crashed before `XACK`; worker B reclaims via `XAUTOCLAIM`. State the idempotency and database safeguards needed to avoid charging twice.

**Exercise 5 — Recurring schedules:** Schedule a daily reminder at 08:00 `Asia/Ho_Chi_Minh`. Design `scheduleId`, `executionId`, unique constraints, and misfire policy if the system goes down for 3 days.

**Exercise 6 — Capacity:** Peak arrival is 300 jobs/sec; average execution is 80 ms, one job per worker, target utilization 60%. Compute initial theoretical worker count, then list factors that can still break p99/deadline SLOs.

**Exercise 7 — Measuring SLA:** Out of 10,000 jobs scheduled at `dueAt`, 1,000 start more than 2 seconds late. Compute the deadline-miss rate, compare against an SLO of `99.9% start lag <= 2s`, and identify pipeline stages to investigate.

## References

- [Redis — Sorted Sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/)
- [Redis — ZADD](https://redis.io/docs/latest/commands/zadd/)
- [Redis — ZRANGE and BYSCORE](https://redis.io/docs/latest/commands/zrange/)
- [Redis — Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/)
- [Redis — XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/)
- [Redis — XACK](https://redis.io/docs/latest/commands/xack/)
- [Redis — XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/)
- [Redis — XTRIM](https://redis.io/docs/latest/commands/xtrim/)
- [Redis — TIME](https://redis.io/docs/latest/commands/time/)
- [Redis — Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis — Keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/)
- [Redis — Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Spring Framework — Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
