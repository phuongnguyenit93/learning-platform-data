# Bounded Retries and Exponential Backoff

## 1. Retries Are a Budgeting Policy

A worker reads an email-sending request from Redis Streams and calls an external provider. The provider returns a transient error or the worker times out. Retrying immediately might succeed, yet can also hit an overloaded service with thousands of simultaneous requests.

**Bounded retries** establish the maximum execution attempts, wait intervals between attempts, overall job deadline, and action upon budget exhaustion. **Exponential backoff** grows the wait interval after consecutive failures. **Jitter** spreads retry timestamps so workers do not stampede back into a dependency together.

In Redis, consumer groups track unacknowledged messages, but do not on their own define a full business retry policy. The application must still manage budgets, retry schedules, safe repeatability, and unknown-outcome cases.

After this lesson, learners will be able to:

- Classify errors before deciding to retry.
- Define "maximum N attempts" precisely and preserve limits across restarts or worker transfers.
- Compute capped backoff, jitter, and deadlines.
- Combine Redis Streams with a Sorted Set to wait without sleeping a worker thread.
- Avoid losing work when transitioning from a failed message to a retry schedule.
- Handle budget exhaustion and observe whether retries are saving the system or overloading it.

## 2. Not Every Failure Should Be Retried

| Situation | Initial Handling | Reason |
| --- | --- | --- |
| Connection refused during a brief incident | Can retry within budget | Service may recover |
| Partner reports overload or rate limit | Wait per policy and partner signals | Immediate retry usually increases pressure |
| Payload missing required field | Move to terminal failure or error queue | Same data will keep failing |
| Access permission revoked | Check config/credentials, do not loop indefinitely | Waiting does not fix credentials |
| Business operation already completed | Return or reconcile existing outcome | Running again may create duplicate side effects |
| Timeout after sending request | Treat as unknown outcome | Downstream may already have succeeded |

Classification must rely on service contracts, error codes, and context. Never write a single `catch (Exception)` branch that retries everything. A data error can be permanent; a connection error can also outlast the business deadline.

In particular, a timeout does not prove the request was not executed. If sending an email succeeded while the response was lost, retrying can send the email again. A job-stable idempotency key or outcome-reconciliation API is required before retrying operations with side effects.

## 3. Define Attempts and Budgets Clearly

Two common conventions exist:

- `maxAttempts = 5`: up to 5 executions total, consisting of the initial attempt plus 4 retries.
- `maxRetries = 5`: after the initial attempt, up to 5 retries remain, totaling 6 executions.

This lesson uses **1-based attempts** and `maxAttempts = 5`.

```text
Attempt 1 fails → wait → Attempt 2
Attempt 2 fails → wait → Attempt 3
Attempt 3 fails → wait → Attempt 4
Attempt 4 fails → wait → Attempt 5
Attempt 5 fails → stop automatically, route to failure handling
```

Three independent budgets are needed:

| Budget | Example | What It Protects |
| --- | --- | --- |
| Total executions | Max 5 attempts per `jobId` | Prevents one job from occupying resources forever |
| Total job age | Expires after 60 seconds | Avoids executing tasks that have lost relevance |
| Rate and concurrency | Max R retries/sec, C in-flight requests | Prevents widespread outages from causing retry storms |

Backoff does not replace rate limiting. If one million jobs all need a retry, even one remaining retry each produces massive total load.

### 3.1. Counters Must Outlive the Process

Do not store the budget solely in a worker's local variable. When a worker dies or a message transfers to another consumer, the local counter vanishes and the job could get another full 5 attempts.

A job state record may contain:

```json
{
  "jobId": "mail-812",
  "status": "WAITING_RETRY",
  "attemptsUsed": 3,
  "maxAttempts": 5,
  "generation": "run-3",
  "nextAttemptAt": 1795968004000,
  "deadlineAt": 1795968060000,
  "lastErrorClass": "DEPENDENCY_TIMEOUT"
}
```

Timestamps above are example epoch milliseconds. `generation` distinguishes processing cycles of the same job; `jobId` stays stable throughout for business recognition and duplicate-side-effect prevention.

To enforce execution counts across crashes, the worker should **atomically request an execution slot before calling business logic**. That operation checks status, deadline, and ownership, and increments `attemptsUsed`. If the worker dies right after receiving a slot before calling the service, that attempt may be consumed. This conservative choice avoids granting unlimited budget when how far the prior attempt progressed is unknown.

If you only increment the counter after catching an exception, a worker repeatedly crashing before the exception handler can loop forever without consuming budget. When recovering an attempt with an unknown outcome, reconcile or allocate a new budgeted attempt rather than resetting the count to 0.

### 3.2. Business Limit Differs from Network Transmissions

A single call in application code can hide multiple retries inside an HTTP client or SDK. If the worker allows 5 attempts and the SDK performs 3 transmissions per call, the external service can receive up to 15 transmissions.

Specify whether limits govern business attempts or actual outbound requests. To enforce a hard cap on outbound requests, all retry layers must share a budget or disable automatic retries in uncontrolled layers.

## 4. Capped Exponential Backoff

After the `a`-th failure, compute the wait window:

```text
window(a) = min(cap, base × 2^(a - 1))
```

Example with `base = 1 second`, `cap = 8 seconds`, `maxAttempts = 5`:

| Failed Attempt | Retries Remaining? | Wait Window Before Next Attempt |
| --- | --- | --- |
| 1 | Yes, run attempt 2 | 1 second |
| 2 | Yes, run attempt 3 | 2 seconds |
| 3 | Yes, run attempt 4 | 4 seconds |
| 4 | Yes, run attempt 5 | 8 seconds |
| 5 | No | Do not schedule another retry |

The cap prevents wait times from growing unbounded. However, reaching the cap does not mean retrying forever at that interval; the total attempt limit still applies.

In general implementations, avoid integer overflow when computing `base × 2^(a - 1)`. You can double with bounds checking until hitting the cap rather than bit-shifting directly with an unchecked attempt count.

## 5. Jitter Spreads Re-Execution Times

If 10,000 messages fail together at 10:00:00 and all wait exactly 1, 2, or 4 seconds, they still return in unison. The load spike is merely shifted in time rather than spread out.

With **full jitter**:

```text
delay(a) is chosen uniformly at random in [0, window(a)]
```

After the 3rd failure, the window is 4 seconds. Jobs may receive delays of 0.3, 1.8, 2.6, or 3.9 seconds instead of all waiting exactly 4 seconds.

Full jitter can pick values very close to 0. If the system needs a minimum pause, pick a variant such as uniform random in `[100 ms, window]`, provided the window is not below the floor. Document the exact variant used for time budgeting and testing.

Jitter does not guarantee a minimum spacing between any two requests system-wide. Random draws can still cluster; rate and concurrency limits remain necessary. The rationale for timeouts, backoff, and jitter is presented in the [Amazon Builders’ Library](https://d1.awsstatic.com/builderslibrary/pdfs/timeouts-retries-and-backoff-with-jitter.pdf).

### 5.1. Policy Example in Java

The snippet below only calculates delays; it does not sleep on the consumer thread and executes no Redis commands:

```java
import java.util.OptionalLong;
import java.util.concurrent.ThreadLocalRandom;

final class RetryPolicy {
    private static final int MAX_ATTEMPTS = 5;
    private static final long BASE_MS = 1_000;
    private static final long CAP_MS = 8_000;

    OptionalLong delayAfterFailure(int failedAttempt) {
        if (failedAttempt < 1) {
            throw new IllegalArgumentException("attempt starts at 1");
        }
        if (failedAttempt >= MAX_ATTEMPTS) {
            return OptionalLong.empty();
        }

        long window = BASE_MS;
        for (int a = 1; a < failedAttempt; a++) {
            // Small constants here ensure multiplication does not overflow.
            window = Math.min(CAP_MS, window * 2);
        }

        long delayMs = ThreadLocalRandom.current().nextLong(window + 1);
        return OptionalLong.of(delayMs);
    }
}
```

`OptionalLong.empty()` means no automatic attempts remain; it differs from `OptionalLong.of(0)`, which is a valid retry chosen with zero extra delay.

In production code, allow injecting the random source and clock so edge cases can be tested without real-time waiting. Policy parameters should be configurable by error type and dependency, rather than copying identical constants across every task.

## 6. Deadlines Cover Waiting, Processing, and Scheduling

Capping attempts does not cap total duration if individual requests lack timeouts. Conversely, per-request timeouts do not bound total job age if retried indefinitely.

Define:

```text
total time ≈ total execution time
           + total retry wait time
           + queuing and scheduling time
```

With 5 executions of up to 5 seconds each, wait windows of 1, 2, 4, and 8 seconds sum to at most 15 seconds. Execution and backoff alone can consume roughly 40 seconds, excluding queue delays, poll cadence, and infrastructure incidents. Full jitter lowers expected total wait time below the window sum, yet expectations should not serve as hard deadline bounds.

Before scheduling the next attempt:

1. Check whether execution budget remains.
2. Compute `dueAt = now + delay`.
3. Check whether `dueAt` is still before the business deadline.
4. When the message is actually dequeued to run, check the deadline again.
5. Cap the outbound call timeout to an appropriate remaining budget.

A schedule with `dueAt` before the deadline can still run late if the scheduler stalls or workers saturate. Therefore, do not check the deadline only at scheduling time.

If a dependency returns a wait directive, follow the agreed contract. Never shorten a partner-mandated wait just because application backoff has a smaller cap. If required wait time exceeds the deadline, transition to an expired outcome or dedicated handling flow.

For deadlines stored in Redis, use the same server time source when writing and reading scores. For I/O timeout measurement in the JVM, use an appropriate monotonic clock/timeout mechanism; do not confuse elapsed duration measurements with epoch timestamps used for persisted schedules.

## 7. PEL Helps Delivery Recovery, Not Per-Attempt Exponential Backoff

Consumer groups record delivered, unacknowledged messages in the Pending Entries List, commonly called the PEL. `XREADGROUP` with `>` reads previously undelivered messages; it does not automatically replay all pending entries. Upon completion, `XACK` removes the message from the group's PEL. See [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/) and [XACK](https://redis.io/docs/latest/commands/xack/).

Basic read flow example:

```redis
XGROUP CREATE jobs:{mail:p03}:ready mail-workers 0 MKSTREAM
XREADGROUP GROUP mail-workers worker-7 COUNT 10 BLOCK 2000 STREAMS jobs:{mail:p03}:ready >
```

Group creation is for initialization; once the group exists, do not recreate it on every poll cycle.

When a consumer dies, another consumer can use `XAUTOCLAIM` to take over pending entries idle long enough. However:

- `min-idle-time` is a redelivery condition, not a per-failure exponential backoff schedule.
- Claiming changes entry ownership without proving the old worker stopped executing.
- Idle time advances while a slow request is still running.
- The PEL delivery count does not equate to the number of business attempts actually started.

Normally claiming increments the delivery count; `JUSTID` behaves differently and does not increment this counter. That information is useful for spotting anomalous messages, but should not replace the business budget ledger. See [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/).

In a design keeping failures solely in the PEL, extra metadata is needed to know which entries are due for retry, how many attempts were used, and whether the deadline passed. Blindly claiming every pending entry after a fixed threshold does not create a 1, 2, 4, 8 second schedule.

## 8. Separating Ready Messages from the Retry Schedule

A clean approach uses Streams for ready work and a Sorted Set for scheduled due times.

| Per-Partition Key | Type | Contents |
| --- | --- | --- |
| `jobs:{mail:p03}:ready` | Stream | Envelopes ready for consumers |
| `jobs:{mail:p03}:retry` | Sorted Set | Member is `retryId`, score is `dueAt` |
| `jobs:{mail:p03}:retry-data` | Hash | Field `retryId` holds waiting envelope |
| `jobs:{mail:p03}:state` | Hash or equivalent state | Per-`jobId` budget and lifecycle |
| `jobs:{mail:p03}:settled` | Hash or processed marker store | Handoff decision of source entry |
| `jobs:{mail:p03}:dead` | Stream | Jobs needing reconciliation/terminal error handling |

All keys share tag `{mail:p03}` so multi-key state transitions in the partition execute in the same Redis Cluster slot. Different partitions use different tags to spread load. A single tag for all emails would limit load distribution.

A retry envelope may contain:

```json
{
  "jobId": "mail-812",
  "retryId": "mail-812:after-run-3",
  "afterAttempt": 3,
  "deadlineAt": 1795968060000,
  "payloadRef": "mail-payload/812"
}
```

`afterAttempt` describes after which run the schedule was created; it does not grant permission to run the new attempt. The worker still requests an attempt from authoritative state. A `retryId` stable for a given retry decision enables reconciliation and prevents duplicate schedule writes.

```text
Ready Stream → Consumer → Execute
                         ├── Success → record outcome → ACK
                         ├── Terminal error / budget exhausted → Dead → ACK
                         └── Transient error → Retry Sorted Set → ACK source
                                                ↓ when due
                                           New Ready Stream entry
```

Do not use TTL or keyspace notifications as a precise per-job timer. Deadline scores let the scheduler actively find due jobs and re-read them after restarts.

## 9. Safe Retry Handoff Before ACK

A common mistake:

```text
XACK source entry
process dies
retry schedule not yet written
```

As a result, the group dropped recovery responsibility for the entry while the next job does not yet exist.

Reordering to "write retry then ACK" reduces loss risk yet leaves a duplicate-write window: if the process dies after writing the schedule and before ACK, the source entry is reclaimed and scheduled again.

A handoff operation should enforce a contract like:

```text
In one atomic transition within the same partition:
  1. Check settled marker for source entry; if present, return previous decision.
  2. Check jobId, generation/owner, budget, and deadline.
  3. Record status WAITING_RETRY and nextAttemptAt.
  4. Write envelope to retry-data and dueAt to retry Sorted Set.
  5. Record settled marker tied to group + source entry.
  6. XACK source entry.
```

This is pseudocode specifying requirements, not a complete ready-to-run script. Lua or Redis Functions can combine these steps; all keys must be explicitly passed and satisfy slot constraints.

The settled marker matters more than merely using `ZADD NX`. Once the scheduler moves a retry into a new entry and removes the member from the Sorted Set, a replayed handoff request could recreate that schedule. The settled marker preserves memory that the source entry was already handled, even after the schedule ran.

This marker must be retained long enough relative to replay, recovery, and source-entry retention windows. Deleting markers and budget state too early while old messages can still be re-read can unintentionally grant a job fresh budget.

Script atomicity means no other client commands interleave, not a transaction with rollback for every runtime error. Validate inputs and key types before writing, handle operational errors, and provide reconciliation for partial states. These principles are explained in [Redis Lua execution guide](https://redis.io/docs/latest/develop/programmability/eval-intro/).

## 10. Scheduler Moves Due Jobs Back to the Stream

The scheduler polls on a short period, fetches a bounded batch of jobs with `dueAt <= now`, and moves them into the Stream. Selection and movement must be atomic so two schedulers do not move the same member simultaneously.

The example below illustrates **one step moving one envelope** assuming valid schema. It does not include full job state and the earlier handoff contract.

```lua
-- KEYS[1]: jobs:{mail:p03}:retry
-- KEYS[2]: jobs:{mail:p03}:retry-data
-- KEYS[3]: jobs:{mail:p03}:ready

local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000
          + math.floor(tonumber(clock[2]) / 1000)

local ids = redis.call(
    'ZRANGEBYSCORE', KEYS[1], '-inf', now, 'LIMIT', 0, 1
)
if #ids == 0 then
    return {0, now}
end

local retryId = ids[1]
local envelope = redis.call('HGET', KEYS[2], retryId)
if not envelope then
    -- Do not silently delete a schedule missing its data.
    return redis.error_reply('MISSING_RETRY_ENVELOPE')
end

local readyType = redis.call('TYPE', KEYS[3]).ok
if readyType ~= 'none' and readyType ~= 'stream' then
    return redis.error_reply('INVALID_READY_TYPE')
end

local entryId = redis.call(
    'XADD', KEYS[3], '*', 'retryId', retryId, 'envelope', envelope
)
redis.call('ZREM', KEYS[1], retryId)
redis.call('HDEL', KEYS[2], retryId)
return {1, entryId}
```

Never perform three separate steps—"pop from ZSET, return to app, then `XADD`"—without recovery. The scheduler can die in the gap and vanish the job. In the example, data is removed from the schedule only after adding the new entry in the same script.

If the scheduler dies after the script succeeds but before receiving the response, the member is already removed and the next call will not move it again. However, the design must still tolerate failover data loss per persistence/replication settings, partial errors on script failure, and messages generated on other paths. Consumers must never drop idempotency.

When the script reports a missing envelope, alert and route the corrupt record to a dedicated tracked handling flow. Retrying the exact same call forever lets a corrupt leading member block other due jobs from being processed.

### 10.1. Due Does Not Mean Executed at the Exact Moment

With poll period `P`, a job typically transfers between 0 and nearly `P` after its scheduled deadline, plus processing and queuing latency. If the scheduler stops, delay can be much larger.

```text
retry_lag = actual time moved into ready - dueAt
```

This is a metric to monitor. Backoff specifies the earliest allowed retry time, not a hard real-time execution guarantee.

Schedulers should process in small batches or short steps. A script scanning and moving hundreds of thousands of jobs can block Redis and cause the retry system itself to degrade latency.

## 11. When a Worker Crashes, Recover Both Execution Rights and Budget

Consider different crash points:

| Crash Point | State to Recover |
| --- | --- |
| Before slot allocation | Entry can be redelivered; business attempt not yet consumed |
| After slot allocation, before request | Attempt may be consumed despite no side effect |
| After sending request, before outcome | Outcome unknown; reconcile or retry idempotently |
| After success, before ACK | Entry may be redelivered, yet side effect must not run again |
| After writing retry schedule, before response | Settled marker needed to detect handoff already completed |

A claim mechanism only changes entry ownership in Redis. An old worker may stall and resume after a new worker starts. Therefore, state should carry a lease/generation per attempt and check generation before recording success, retry, or dead outcomes.

That check stops an old worker from mutating Redis state after losing ownership, yet does not stop an external request already in flight. The target still needs idempotency or appropriate fencing. You cannot turn an arbitrary API side effect plus a Redis update into "exactly once" with Lua alone.

The reclaim threshold must align with expected processing time and lease-extension mechanics. Too low a threshold causes concurrent workers; too high prolongs dead-worker detection. When scheduled retries exist, pending recovery paths must also read job state so they do not bypass `nextAttemptAt`.

## 12. Budget Exhaustion Is a Managed Outcome

On permanent errors, exhausted attempts, or exceeded deadlines, jobs need an explicit terminal state. Write to a Dead Letter Stream with:

- `jobId`, payload version, or payload reference.
- Total attempts granted and elapsed time since creation.
- Final error classification, service code, and reconciliation details.
- Termination reason: `PERMANENT_ERROR`, `ATTEMPTS_EXHAUSTED`, `DEADLINE_EXCEEDED`, or unknown outcome needing reconciliation.
- Correlation ID linking logs, traces, and external requests.

Never log passwords, access tokens, or full sensitive data into error messages just for debugging convenience. Enforce appropriate retention and read permissions.

Moving to dead and ACKing the source also need a deduplicated handoff. ACKing before writing dead can lose the job. Writing dead twice on timeout requires the error-handling system to recognize records sharing the same decision.

If the final attempt times out, do not assert the business action definitely failed. The terminal state may be "automatic budget exhausted, reconciliation required" because the external call may have succeeded.

Replaying from dead is a new operational decision: confirm root cause is fixed, verify existing side effects, choose whether to keep or re-grant budget with audit trails, and rate-limit replay. Never automatically vacuum all dead entries back into ready in an infinite loop.

## 13. Preventing Retries from Amplifying Incidents

A three-tier system where each tier retries up to 3 times can generate up to 27 calls at the bottom tier for a single initial request if layers multiply. Centralizing policy at a clear coordination point usually provides better control.

Additional safeguards:

- **Global or per-partner retry budget:** dedicate only a fraction of load to retries.
- **Concurrency limits:** keep retries from exhausting all connections to a service.
- **Circuit breaker:** when a service fails heavily, halt rapid calls and reopen only under bounded probing.
- **Fair sharing:** prevent one tenant or failing task type from monopolizing workers.
- **Priority separation:** balance new messages and retries so neither starves the other indefinitely.
- **Memory monitoring:** a rapidly growing wait schedule still consumes Redis memory, even though workers are not sleeping.

If failure inflow into retries exceeds useful completion rate, queues grow. Backoff only spreads time; it creates no extra dependency capacity. In that case, shed load, scale real capacity, or adjust the processing contract.

Redis replication and persistence are also part of reliability. A command accepted by the primary does not prove every replica or disk holds that data. Select configuration, confirmation, and reconciliation per the job's loss tolerance; see [Redis replication](https://redis.io/docs/latest/manual/replication/). Atomic scripts do not replace persistence policy.

## 14. Metrics and Verification Practice

Metrics should be broken down by job type and dependency:

| Metric | Operational Question |
| --- | --- |
| Success rate by attempt | Do retries 4–5 still yield useful value? |
| Retries created per second | Is the system amplifying failures? |
| `retry_lag` and oldest job age | Are schedulers or workers falling behind? |
| Ready, pending, retry, dead counts | Which stage is accumulating work? |
| Attempts used, claims, rejected generations | Is there a crash loop or ownership contention? |
| Timeouts and errors by category | Is policy retrying permanent failures? |
| Deduplicated side effects | Are response-loss windows or concurrent workers occurring? |
| Jobs exceeding deadline | Does retry still fit product SLAs? |

Practice exercises should use a mock service and verify these scenarios:

1. **Two transient errors then success:** total attempts = 3; first two schedules fall within the right backoff windows.
2. **Always fails:** with `maxAttempts = 5`, no 6th attempt is created and a verifiable terminal state exists.
3. **Data error on first run:** no retry created if classified permanent.
4. **Timeout yet side effect succeeded:** next attempt uses the same idempotency key and creates no second side effect.
5. **Worker dies after slot allocation:** budget does not reset when another consumer reclaims the entry.
6. **Lost handoff response:** re-invoking the decision does not create an extra schedule after the old retry was already dispatched.
7. **Two schedulers polling concurrently:** each due member moves once during normal script operation.
8. **Scheduler paused past deadline:** upon restart, workers do not execute expired tasks simply because they appear in ready.
9. **Many concurrent failing messages:** jitter spreads timestamps while rate limits keep traffic within budget.
10. **Corrupt envelope:** scheduler alerts and routes the corrupt record rather than silently losing work or blocking the entire schedule.

To test algorithms, use a controllable clock and random source. To test crash windows, deliberately stop processes at handoff points. Checking only the final outcome "was the email sent" misses most bugs around execution counts, lost work, and duplicate side effects.

## 15. Self-Check Questions

1. How does `maxAttempts = 5` differ from `maxRetries = 5`?
2. Why is incrementing `attemptsUsed` only inside the exception catch block insufficient to bound a crash loop?
3. With `base = 1 second` and `cap = 8 seconds`, after the 4th failure what range does full jitter select delays from?
4. Why does `XAUTOCLAIM` after 30 seconds not automatically create per-job exponential backoff?
5. What happens if you ACK the source before writing the retry schedule?
6. Why is `ZADD NX` alone insufficient to block replaying a retry decision after the scheduler has already removed the member?
7. Does atomic Redis Lua turn an email API call and ACK into an exactly-once transaction?
8. If attempts exhaust after a timeout, why record "reconciliation needed" instead of always recording "not sent"?

A complete retry policy must answer: which jobs are retried, who grants attempts, until when to wait, where to wait, how recovery responsibility is retained, and when to stop automatically. Backoff and jitter only pay off when those answers hold consistently across both success and crash paths.
