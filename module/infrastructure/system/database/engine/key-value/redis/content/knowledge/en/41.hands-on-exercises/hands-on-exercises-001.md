# Building a Daily Counter and Verifying TTL

This hands-on exercise builds an order counter by tenant and business day. Redis stores the numeric value as a String, increments it with an atomic command, and automatically cleans up the key when the retention period expires. The important part is defining "one day" and "expiration" accurately, and then verifying them through Redis state rather than merely seeing a value increment.

You will design keys, compute expiration timestamps by time zone, invoke Lua from Java, and test concurrency, missing TTL, invalid data, and retry scenarios. Redis 7.2, Java 17, and Jedis 5.1 are the API baselines for the examples. Perform this in a dedicated practice Redis instance or the namespace allocated for the exercise; do not use real production data to test TTL modifications.

## 1. Objectives and Required Deliverables

After this exercise, the program must:

1. Determine the date from the processing timestamp in `Asia/Ho_Chi_Minh`.
2. Create a distinct key for a tenant, a day, and a counter type.
3. Increment the count without lost updates when there are multiple callers.
4. Maintain a fixed daily expiration timestamp, without sliding renewal on each request.
5. Read back the count, TTL, and expiration timestamp for verification.
6. Distinguish invalid data, expired days, and indeterminate results caused by network errors.
7. Explain why the pattern does not automatically prevent duplicate counting when a producer retries.

Submissions may include Java code, Lua scripts, a verification result table, and an explanation of the limitations. Do not submit only a screenshot showing a count of 10.

## 2. Finalizing the Day and Retention Contract

Suppose the business chooses:

| Attribute | Contract |
|---|---|
| Counter type | Number of received requests to record an order |
| Scope | One tenant, one processing day |
| Time zone | Asia/Ho_Chi_Minh |
| Date range | From the start of the day, inclusive, to the start of the next day, exclusive |
| Extra retention time | Two calendar days after the counted day ends |
| Initial value | No key yet corresponds to a business count of 0 when read |
| Each successful call | Increment by 1 |

For day D:

```text
bucketStart = start of day D in the business time zone
bucketEnd   = start of day D+1
expiresAt   = start of day D+3
```

For example, a key for 2026-11-29 is retained until the start of 2026-12-02 in the chosen time zone. The dates in the example only illustrate the contract; the program must compute them from the actual time or a supplied `Clock`.

Keeping two extra days allows reading the recently ended day for reconciliation. If the business wants immediate deletion when a new day starts, set the extra retention days to 0. Whichever option is chosen, the boundary must be clearly defined.

This is a counter based on processing time. If it needs to be based on the event occurrence time, the contract must be extended for late-arriving events, days past the retention deadline, and a trusted timestamp source.

## 3. Why Does EXPIRE 86400 Not Express the Contract Correctly?

If the first request of the day arrives at 14:00 and the application sets a 24-hour TTL, the key expires around 14:00 the next day. That is not the specified start-of-day boundary.

If a 24-hour TTL is set again on every increment, a continuously updated key can be kept longer after each call. That is a sliding expiration, not a fixed expiration per daily bucket.

In addition, a calendar day in some time zones may not be exactly 24 hours long due to daylight saving time rules. Computing based on `LocalDate` and `ZoneId` expresses the business day more clearly than adding a hardcoded number of seconds out of habit.

This exercise uses an absolute expiration timestamp. Calling again with the same absolute timestamp does not extend that deadline.

## 4. Key Design

Convention:

```text
exercise:daily:{<tenant>|<yyyy-MM-dd>}:orders
```

Example:

```text
exercise:daily:{shop-42|2026-11-29}:orders
```

The components identify:

- `exercise` is the practice namespace.
- `daily` is the data family.
- Tenant and date are the scope of the bucket.
- `orders` is the specific metric.
- The hash tag keeps auxiliary keys of the same tenant/day in the same slot if expansion is needed later.

A key for a new day is a new bucket; there is no need to reset yesterday's key count to 0. TTL is the historical cleanup mechanism according to the contract, not the sole operation that makes a new day begin.

Do not put secret data into keys. Tenant IDs must be normalized under an allowlist rule; do not allow braces or delimiters from arbitrary input to alter the tag.

## 5. Trying a Naive Write to Recognize the Gap

A common pattern:

```text
INCR key
EXPIREAT key expiresAt
```

If two separate commands are sent and the process crashes after INCR, the key can exist without a TTL. If multiple callers run concurrently, INCR itself remains atomic, but attaching the expiration is a separate responsibility that has not yet been completed.

Another approach using GET, adding in Java, and then SET also risks lost updates:

```text
A reads 7
B reads 7
A writes 8
B writes 8
```

Two recordings only increase the count by one. This exercise needs to avoid both lost updates and the typical gap between incrementing and setting the expiration.

A transaction with a known absolute timestamp can be an option for an appropriate command set, but you still have to understand per-command errors and the lack of general rollback. Here, Lua is used to check the deadline, check any existing expiration, and increment in a single call.

## 6. Script to Increment and Keep a Fixed Expiration

Input contract:

```text
KEYS[1]: counter key
ARGV[1]: expiresAt in epoch seconds, written as a decimal integer
```

Result:

```text
{count as string, remaining TTL in milliseconds, expiresAt in epoch seconds}
```

The script uses Redis `TIME` to reject an already-expired bucket. It uses `EXPIRETIME`, available in Redis at the exercise's baseline version, to detect a key that currently has an expiration timestamp differing from the contract.

```lua
local rawExpiry = ARGV[1]
if rawExpiry == nil or string.match(rawExpiry, '^%d+$') == nil then
    return redis.error_reply('INVALID_EXPIRY')
end

local expiresAt = tonumber(rawExpiry)
if expiresAt == nil
    or expiresAt < 1
    or expiresAt > 4102444800
    or expiresAt ~= math.floor(expiresAt) then
    return redis.error_reply('INVALID_EXPIRY')
end

local nowParts = redis.call('TIME')
local nowSeconds = tonumber(nowParts[1])
if expiresAt <= nowSeconds then
    return redis.error_reply('BUCKET_EXPIRED')
end

local existingExpiry = redis.call('EXPIRETIME', KEYS[1])
if existingExpiry >= 0 and existingExpiry ~= expiresAt then
    return redis.error_reply('EXPIRY_MISMATCH')
end

redis.call('INCR', KEYS[1])
redis.call('EXPIREAT', KEYS[1], string.format('%.0f', expiresAt))

return {
    redis.call('GET', KEYS[1]),
    redis.call('PTTL', KEYS[1]),
    redis.call('EXPIRETIME', KEYS[1])
}
```

The epoch limit up to the year 2100 here is an illustrative input domain for the script, not a general Redis limit. The program must keep the same contract or adjust it with verification.

The count is read back with GET and returned as a string so as not to rely on Lua's numeric representation for the full 64-bit integer range. Redis INCR still has its supported integer range; when overflowing or when the data is not a suitable integer, the command returns an error.

## 7. Understanding the Choices in the Script

### Key does not exist yet

EXPIRETIME returns the non-existent status. INCR creates count 1, and then EXPIREAT attaches the calculated timestamp.

### Key has a number but lacks a TTL

The script increments and then repairs the TTL to the standard timestamp. This is the missing-expiration self-repair policy chosen for this exercise. It does not mean every key without a TTL in a real system is permitted to be repaired.

### Key has a different timestamp

The script returns EXPIRY_MISMATCH before incrementing. This helps detect callers using different retention or different day-calculation logic instead of silently overwriting each other's expiration.

### Key has the wrong type or does not contain a number

INCR reports an error before the subsequent EXPIREAT step runs. Tests must verify that data is not turned into another count by guesswork.

### Error occurs after incrementing

Lua does not have general rollback for writes made before a runtime error. Input validation reduces some errors, but does not create a transaction across all operational error types. For example, insufficient command permissions can prevent the workflow from meeting the contract. You need to grant proper permissions, test error paths, and support reconciliation.

Nor does the script itself protect a write acknowledged by the primary against all persistence or failover failures. Durability guarantees are a separate design layer.

## 8. Computing the Bucket in Java

Use `Clock` to decouple time-determination logic from the machine's direct clock. Use an explicit `ZoneId` instead of defaulting to the operating system time zone.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

public final class DailyBucketFactory {
    public record Bucket(String key, LocalDate day, Instant expiresAt) {
    }

    private final Clock clock;
    private final ZoneId zone;
    private final int extraRetentionDays;

    public DailyBucketFactory(
            Clock clock, ZoneId zone, int extraRetentionDays) {
        if (extraRetentionDays < 0 || extraRetentionDays > 30) {
            throw new IllegalArgumentException("Invalid retention days");
        }
        this.clock = clock;
        this.zone = zone;
        this.extraRetentionDays = extraRetentionDays;
    }

    public Bucket currentBucket(String tenant) {
        if (tenant == null || !tenant.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid tenant ID");
        }

        LocalDate day = clock.instant().atZone(zone).toLocalDate();
        Instant expiresAt = day.plusDays(1L + extraRetentionDays)
                .atStartOfDay(zone)
                .toInstant();
        String key = "exercise:daily:{" + tenant + "|" + day + "}:orders";
        return new Bucket(key, day, expiresAt);
    }
}
```

Configuration for the exercise:

```java
DailyBucketFactory buckets = new DailyBucketFactory(
        Clock.systemUTC(),
        ZoneId.of("Asia/Ho_Chi_Minh"),
        2);
```

Clock supplies the Instant; the business ZoneId determines the date. The Java machine does not need its default time zone to match the business time zone for this code to work correctly.

## 9. Calling the Script via Jedis

The pool has an application-level lifecycle. Each operation borrows a Jedis instance in a short scope and returns it using try-with-resources.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class DailyCounter {
    public record Reading(
            String key,
            LocalDate day,
            long count,
            long ttlMillis,
            Instant expiresAt) {
    }

    private final JedisPool pool;
    private final DailyBucketFactory buckets;
    private final String script;

    public DailyCounter(
            JedisPool pool,
            DailyBucketFactory buckets,
            String script) {
        this.pool = pool;
        this.buckets = buckets;
        this.script = script;
    }

    public Reading increment(String tenant) {
        DailyBucketFactory.Bucket bucket = buckets.currentBucket(tenant);
        long expirySeconds = bucket.expiresAt().getEpochSecond();

        try (Jedis jedis = pool.getResource()) {
            Object raw = jedis.eval(
                    script,
                    List.of(bucket.key()),
                    List.of(Long.toString(expirySeconds)));

            List<?> reply = (List<?>) raw;
            long count = Long.parseLong((String) reply.get(0));
            long ttlMillis = ((Number) reply.get(1)).longValue();
            long returnedExpiry = ((Number) reply.get(2)).longValue();

            return new Reading(
                    bucket.key(), bucket.day(), count, ttlMillis,
                    Instant.ofEpochSecond(returnedExpiry));
        }
    }
}
```

`script` is the full Lua content presented above. The decoding pattern is based on the script's reply contract and Jedis at the exercise baseline; production code should validate reply shapes and map errors more explicitly when the contract can change.

The key is passed in the KEYS list and the expiration timestamp in ARGV. Do not concatenate key names or data into the Lua source to create a new script per request.

Do not create a new pool for each increment, and do not close an injected pool at the end of the method. The pool owner closes it when the application shuts down.

## 10. Practice Step A: Verify Key, Count, and Expiration Timestamp

With a tenant dedicated to this test run:

1. Call increment once and record the returned key.
2. Verify count equals 1 if this is a new bucket.
3. Call twice more; expect count to be 2 and 3 respectively if there are no other callers.
4. Use the exact returned key to inspect Redis.

```redis
TYPE <returned-key>
GET <returned-key>
PTTL <returned-key>
EXPIRETIME <returned-key>
```

The `<...>` placeholders are to be replaced with actual exercise data, not typed literally as key names.

Expectations:

| Observation | Result |
|---|---|
| TYPE | String |
| GET | Actual count string |
| PTTL | Remaining time in milliseconds, unless already near/past expiration when observed |
| EXPIRETIME | Matches the epoch second computed for the bucket |
| Multiple increments on the same day | Same key and same expiresAt timestamp |

TTL decreases over time, so do not require it to equal an exact constant after each call. The EXPIRETIME timestamp is clearer evidence that the expiration is not being extended in a sliding fashion.

## 11. Practice Step B: Test Short TTL Without Waiting Multiple Days

Do not change the machine time or modify the environment's business date just to wait for keys to expire quickly. You can test the script directly with a dedicated TTL-exercise key and a near-term expiration timestamp.

Procedure:

1. Obtain TIME from Redis or a controlled time source.
2. Choose expiresAt about 15 seconds after that timestamp, leaving enough margin for test operations.
3. Call the script on a dedicated key such as `exercise:ttl:{run-<id>}:counter`.
4. Record EXPIRETIME and PTTL.
5. Call increment a few times before expiration, still passing the same expiresAt.
6. Verify EXPIRETIME does not change.
7. Poll with a deadline until GET has no value and PTTL returns `-2`.

Do not sleep for an exact 15 seconds and require an expiration event to be emitted at an absolute instant. What is being verified is that the key is no longer readable after expiration within an allowable window, not the time a listener receives a notification.

With the same expiresAt already passed, a new script call must fail with BUCKET_EXPIRED. It must not recreate the old bucket with count 1 and bypass the retention policy.

## 12. Practice Step C: Test Day Boundaries with Clock

Key determination can be tested in pure Java without waiting for Redis to cross midnight.

With a fixed Clock, create two timestamps located at:

```text
23:59:59 on day D in Asia/Ho_Chi_Minh
00:00:00 on day D+1 in Asia/Ho_Chi_Minh
```

Expectations:

- The first timestamp produces the key for day D.
- The second timestamp produces the key for day D+1.
- Each bucket's expiresAt matches the exact number of extra retention days.
- Changing the default time zone of the test machine does not change the result when the business ZoneId remains unchanged.

A fixed Clock on a historical date is only suitable for bucket logic or an intentionally expired test case. The script uses real Redis TIME; do not use an old Clock to compute an expiresAt in the past and expect an integration test increment to succeed.

Extension exercise: replace ZoneId with a time zone that observes daylight saving time and check boundaries using ZoneId's rules. The goal is to preserve the calendar-day definition rather than forcing every day to have 86,400 seconds.

## 13. Practice Step D: Test Multiple Concurrent Callers

Choose a new tenant/bucket and a finite number of increments, for example 1,000 calls from a bounded executor.

Each task:

```text
get the same current bucket under the test condition
borrow its own Jedis from the pool
call the script once
record success or error
return the resource
```

After all tasks complete with clear outcomes, if the key did not exist initially and there were no retries or out-of-contract errors, GET must equal 1,000. The EXPIRETIME timestamp remains unchanged.

Do not share a single Jedis instance directly across multiple threads. Do not use a barrier requiring more concurrent tasks than the executor can provide threads for.

If timeouts or connection drops occur, do not lump them into the group guaranteed not to have incremented. The final result must be reconciled against uncertain attempts rather than asserting a number based on an invalid assumption.

## 14. Practice Step E: Missing TTL and Invalid Data

Use only fixture keys you own, with an explicitly computed future expiration timestamp.

| Fixture | Action | What to verify |
|---|---|---|
| String `7`, no TTL | Call script | Count 8, expiration repaired to the standard timestamp |
| String `bad`, no TTL | Call script | INCR error, data does not automatically become a number |
| Hash | Call script | Data type error, Hash is not converted into a counter |
| String with expiration different from passed timestamp | Call script | EXPIRY_MISMATCH before increment, count unchanged |
| Expiration timestamp already passed | Call script | BUCKET_EXPIRED, bucket not created/incremented |
| Counter near INCR limit | Call increment out of range | Error observed, not treated as success |

Do not just check that an exception is thrown. Read back the value and appropriate expiration to confirm the final state matches the contract.

For command permission errors inside the script, also inspect effects before the error because Lua does not perform general rollback. The application account must have the exact permissions for the workflow, including the commands the script actually needs, within the chosen key scope.

## 15. Practice Step F: Demonstrate the Duplicate-Counting Limitation

Try calling the script twice for the same business action without changing anything in the key or arguments.

Expected in the current version: count increments twice. This is the correct behavior under the contract "each successful call increments by 1", but does not satisfy the contract "each order is counted only once".

A failure window to explain:

```text
Redis incremented the count
Response was lost
Java timed out
Producer retried the same action
Redis incremented again
```

If the business requires each order to be counted once, the extension exercise is to add a stable operation ID/order ID and a mechanism to check prior recording within the appropriate atomic scope.

Deduplication keys can be designed with the same hash tag as the counter, for example:

```text
exercise:daily:{shop-42|2026-11-29}:orders
exercise:daily:{shop-42|2026-11-29}:seen:<operationId>
```

The retention of the deduplication marker must cover the allowed retry/replay window. Do not generate a new operation ID on every retry and accidentally bypass the check.

This extension requires additional tests for contention, mid-step failures, and a memory budget for many IDs. Do not claim exactly-once merely because a TTL was set or Lua was used.

## 16. Observations to Record While Running the Exercise

Record:

- Number of successful calls, explicit errors, and indeterminate outcomes.
- Count read back from Redis.
- Key and computed business date.
- Expected expiresAt, observed EXPIRETIME, and PTTL.
- Script latency, pool wait time, and number of concurrent tasks.
- Number of remaining keys after the fixture cleanup window.

Do not use each tenant or operation ID as an unbounded metric label if turning this exercise into a real service. Practice logs may keep non-sensitive identifiers for reconciliation, while metrics should have a bounded label set.

Do not clean up using FLUSHALL or delete a pattern that does not belong to the exercise. Fixture keys must be tracked for properly scoped cleanup or have an appropriate TTL.

## 17. Acceptance Checklist

| Criterion | Required Evidence |
|---|---|
| Correct date | Clock tests before/after boundary in business ZoneId |
| Correct key | Clear namespace, tenant, date, and metric |
| No lost updates in non-error case | Total count equals the number of completed increments |
| No sliding renewal | EXPIRETIME unchanged across multiple increments on the same bucket |
| Expiration cleanup | Short-TTL case ends with key not existing |
| No revival of expired days | BUCKET_EXPIRED and no out-of-contract increment |
| Missing TTL repaired per policy | Numeric fixture without TTL gets standard expiration restored |
| Errors have clear final state | Wrong type, invalid value, and mismatch verified via readback |
| Retries properly understood | Explanation and test of duplicate-counting possibility |
| Proper resource lifecycle | Application-level pool, short leases, and properly scoped cleanup |

A good explanation should also answer: why not use GET then SET, why not set EXPIRE 24 hours after every request, why the count returned from Lua is kept as a string, and why a timeout does not prove the increment did not happen.

## 18. Extension Questions

1. If counting by event time is needed, how should late events arriving after expiresAt be handled?
2. If one year of history must be retained, is Redis still suitable as the sole storage?
3. If one tenant creates a hot key, how can the counter be sharded while preserving which accuracy requirements?
4. If failover loses a recent write, what source is used to reconstruct the count?
5. If a hard quota limit is needed instead of statistics, how must the check-and-increment logic change?

A daily counter is a small problem that connects many data decisions: atomic increment commands, business dates, absolute expirations, mid-step errors, and retries. When you verify both count and TTL and clearly state delivery limitations, you have a more reliable foundation for building analytics or quotas with Redis.