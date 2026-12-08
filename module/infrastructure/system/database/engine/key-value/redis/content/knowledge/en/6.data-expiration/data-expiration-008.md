# System Clock, Absolute Timestamps, and Time Testing

In Redis, key expiration (*expiration*) is used for caches, login sessions, temporary data, deduplication markers, and many structures such as String, Hash, Set, Sorted Set, or Streams. A key can be given an expiration using a relative duration, such as "after 15 minutes", or an **absolute timestamp**, such as "at 00:00 UTC on 2030-01-01". Regardless of how the application submits the request, key expiration is tied to the **Redis server's system clock**.

This has an important consequence: TTL is not a counter independent of the clock; changing system time, clock skew across nodes, migrating data between environments, or faking time incorrectly in tests can all make keys expire earlier or later than expected.

This lesson belongs to the **Data Expiration** chapter of the Redis module, focusing on using timestamps, choosing time sources, building stable tests, and diagnosing issues in Java applications.

## 1. Learning Objectives

After studying this lesson, you can:

- Explain how Redis uses system time to determine key expiration and why clock changes affect TTL.
- Distinguish `EXPIRE` / `PEXPIRE` from `EXPIREAT` / `PEXPIREAT` and the `EXAT` / `PXAT` options on `SET`.
- Accurately convert between Unix timestamps in seconds, milliseconds, UTC, and local time zones.
- Use `TIME`, `TTL`, and `PTTL` to observe the relationship between server time and key expiration.
- Design unit tests with `java.time.Clock` and integration tests against real Redis without relying on brittle sleeps.
- Identify the limits of TTL when used in caches, sessions, tokens, retries, and event handling.

## 2. Redis's Time Model

### 2.1. Expiration Is Stored as an Absolute Timestamp

Redis stores a key's expiration as a **Unix timestamp with millisecond resolution**. If we set:

```redis
SET session:42 "active" EX 300
```

Redis computes the expiration timestamp from the server's current time plus 300 seconds. Afterward, Redis compares current time against that expiration timestamp to decide whether the key is still valid. Even when the initial command specifies a relative duration, the expiration state is fundamentally anchored to an absolute timestamp.

Illustration:

```text
Time according to Redis:

12:00:00.000            12:03:00.000                12:05:00.000
     |------------------------|----------------------------|
     | SET key v EX 300       | ~120 seconds remaining     | expires
     | expiration = 12:05:00.000                           |
```

Under normal clock operation, remaining time is approximately:

\[
\operatorname{remainingMs} \approx
\operatorname{expireAtUnixMs} - \operatorname{redisNowUnixMs}
\]

This is a conceptual understanding, not a full replacement for `PTTL`: a non-existent key is represented by `-2`, and an existing key with no expiration returns `-1`.

### 2.2. Wall Clock vs. Monotonic Clock

Distinguish two concepts:

| Concept | Characteristics | Typical purpose |
| --- | --- | --- |
| *Wall clock* (calendar system time) | Has date, time, time zone; can be synchronized or stepped forward/backward | Determining absolute expiration timestamps |
| *Monotonic clock* | Measures elapsed intervals; not tied directly to UTC date/time | Measuring latency, process timeouts |

Redis decides expiration based on **real system wall-clock time**, so changes to the system clock can alter remaining time. A monotonic clock such as `System.nanoTime()` in Java is useful for measuring elapsed duration inside an application, but its values cannot be passed directly as Unix timestamps to `EXPIREAT`.

**Display time zone is not the Unix timestamp itself.** The Unix epoch counts elapsed time from 00:00:00 UTC on 1970-01-01; changing time zones alters how the same instant is formatted, while the underlying timestamp remains unchanged.

## 3. Relative vs. Absolute Commands

| Command | Meaning | Time parameter unit |
| --- | --- | --- |
| `EXPIRE key seconds` | Expires after a duration from when Redis processes it | Seconds |
| `PEXPIRE key milliseconds` | Expires after a duration from when Redis processes it | Milliseconds |
| `EXPIREAT key timestamp` | Expires at a specified Unix timestamp | Seconds since epoch |
| `PEXPIREAT key milliseconds-timestamp` | Expires at a specified Unix timestamp | Milliseconds since epoch |
| `SET key value EX seconds` | Create/write String and attach relative expiration in one command | Seconds |
| `SET key value PX milliseconds` | Create/write String with relative expiration | Milliseconds |
| `SET key value EXAT timestamp` | Create/write String with absolute expiration timestamp | Unix seconds |
| `SET key value PXAT milliseconds-timestamp` | Create/write String with absolute expiration timestamp | Unix milliseconds |
| `TTL key` / `PTTL key` | Read remaining time | Seconds / milliseconds |
| `TIME` | Read current time on the Redis server | Pair of Unix seconds and microseconds part |

The `EXAT` and `PXAT` options in `SET` require Redis versions that support them (Redis 6.2+). When using a Java client, verify your actual Redis version and client library API.

### 3.1. Example Using Relative Duration

```redis
SET demo:relative "data" EX 60
TTL demo:relative
PTTL demo:relative
```

Right after `SET`, `TTL` usually returns around 59–60 seconds and `PTTL` returns around 60,000 ms minus elapsed time. Because Redis computes the expiration timestamp when the **server processes the command**, the application does not have to compute timestamps manually for simple relative TTLs.

### 3.2. Example Using an Absolute Timestamp

Suppose the business requirement is that data expires **at 00:00:00 UTC on 2030-01-01**. Corresponding timestamps:

- Unix seconds: `1893456000`.
- Unix milliseconds: `1893456000000`.
- In Vietnam (UTC+07:00): 07:00:00 on 2030-01-01.

You can write:

```redis
SET demo:absolute "data" EXAT 1893456000
TTL demo:absolute
```

Or:

```redis
SET demo:absolute-ms "data" PXAT 1893456000000
PTTL demo:absolute-ms
```

Both keys share the same expiration point, provided they are created while that timestamp is still in the future on the Redis clock. If these commands run **after the specified time**, the keys are treated as expired immediately; this fixed example is solely for illustrating timestamp encoding.

If the key already exists and needs its deadline updated:

```redis
SET demo:expires "data"
EXPIREAT demo:expires 1893456000

SET demo:expires-ms "data"
PEXPIREAT demo:expires-ms 1893456000000
```

For caches/sessions, prefer `SET ... EX/EXAT/PX/PXAT` whenever possible, since it creates the value and sets expiration in one command. Sending `SET` and then a separate `EXPIREAT` leaves a window between commands where the key exists with no TTL.

### 3.3. What Happens When the Expiration Timestamp Is in the Past?

Redis does not wait for a countdown to reach 0 if the expiration timestamp is already in the past. Setting an absolute timestamp in the past or a non-positive relative duration deletes the key immediately if it exists.

```redis
SET demo:past "value"
EXPIREAT demo:past 1
TTL demo:past
```

On a modern clock, `EXPIREAT ... 1` refers to a moment far in the past, so `TTL demo:past` returns `-2`. This is not `0`: **`-2` means the key no longer exists, whereas `TTL = 0` can mean the key has less than one second left**.

When setting a past expiration, Redis can emit a key deletion event (`del`) rather than an `expired` event in keyspace notifications; never build business logic relying on millisecond-accurate expiration events.

## 4. Querying the Redis Clock with TIME

The command:

```redis
TIME
```

returns two elements:

1. Current **Unix seconds**.
2. **Microseconds** within that second, from 0 to 999,999.

An illustrative reply could be:

```text
1) "1795910400"
2) "250000"
```

Then Unix milliseconds is approximately:

\[
t_{\mathrm{ms}} =
1{,}000 \times t_{\mathrm{s}}
+ \left\lfloor \frac{t_{\mathrm{\mu s}}}{1{,}000} \right\rfloor
\]

With the example above:

```text
1795910400 * 1000 + floor(250000 / 1000)
= 1795910400250 (Unix milliseconds)
```

Note that `TIME`'s **microseconds** differ from **milliseconds** in `PTTL`, `PEXPIRE`, and `PEXPIREAT`. Mixing up the conversion factor is a common cause of TTLs being off by a factor of a thousand.

### 4.1. Which Time Source Determines the Deadline?

For a simple requirement like "the key lives 30 minutes from when Redis processes it", send:

```redis
SET session:42 "active" EX 1800
```

Relative commands avoid having the application compute `now + 1800` from a clock that might be skewed relative to Redis. Conversely, if business logic requires "expire at a predetermined point in time" (such as token expiration or a promotional campaign end), use the absolute UTC timestamp derived from the source of truth:

```redis
SET campaign:2029 "enabled" EXAT 1893456000
```

Do not use `EX 1800` when the real requirement is expiring at a fixed point in time, because each recreation of the key pushes the deadline out by another 30 minutes.

### 4.2. Comparing Application Time and Redis Time

During diagnostics, you can read `TIME` from Redis and compare it against `Instant.now()` on the application host. However, observations include network latency: client time right before sending and right after receiving the reply are two distinct timestamps. The difference from a single sample includes **network latency**, not just clock skew.

A rough estimation method:

```text
client t0 -------- call TIME -------- client t1
                          Redis time = tr

Estimated offset ≈ tr - midpoint(t0, t1)
Uncertainty grows with network latency and asymmetry.
```

Comparison helps detect gross skew, but stable operations require host clock synchronization (e.g., NTP/chrony), offset monitoring, and inspecting VM/container infrastructure. Never make an application adjust machine clocks automatically based on a `TIME` comparison.

## 5. Effects of System Clock Changes

Because deadlines are stored as absolute timestamps, a server clock running fast or stepping backward can significantly change how Redis interprets expirations.

### 5.1. Clock Jumps Forward

Suppose a key has 10 minutes left. If the server clock is stepped **forward by 20 minutes**, the deadline suddenly falls in the past. Redis can treat the key as expired on the very next check.

```mermaid
flowchart LR
    A["Redis: 10:00, key expires at 10:10"] --> B["Server clock jumps to 10:20"]
    B --> C["Deadline 10:10 is now in the past"]
    C --> D["Redis treats key as expired when checked"]
```

Observable consequences:

- Login sessions drop prematurely; cache misses spike.
- Deduplication markers expire earlier than intended.
- Many keys expire together, causing a surge of origin queries or cache-rebuild traffic.

### 5.2. Clock Jumps Backward

If server time is stepped **backward**, the deadline moves farther away relative to the new clock. Keys can stay valid longer than the intended real duration, keeping sessions, tokens, or stale caches alive longer than expected.

Do not work around this by computing TTLs on the client and continuously resetting them from a different clock: that masks the root cause and introduces inconsistency. Fix the underlying infrastructure clock skew instead.

### 5.3. Restarts, RDB/AOF, Host Migration, and Failover

Expiration timestamps do not "pause" when Redis is stopped. If a key was written to expire at 12:00 and Redis restarts at 13:00, that key is already past due in real time; it is not re-granted the remaining minutes from before shutdown.

When moving RDB/AOF files to a machine with a wrong clock, expiration state can be interpreted unexpectedly. In replication/Redis Cluster setups, clock skew between nodes and role-switch durations are also operational risks to manage. Whether data was durably persisted or replicas received all updates is a **separate** concern from expiration timestamp calculation.

Keys with TTLs can also be lost **before** their deadline due to `DEL`, eviction, or business actions. TTL is an invalidation rule; it does not guarantee a key survives until the end of that duration.

## 6. Expiration Validity vs. Memory Release Timing

Redis combines two mechanisms:

- **Lazy/passive expiration:** when an overdue key is accessed, Redis treats the key as no longer existing.
- **Active expiration:** Redis actively scans and sweeps overdue keys according to server schedule and algorithms.

Therefore, "the key expires at 12:00 sharp" must be understood at the **access validity** level. Memory reclamation and `expired` event delivery can occur after the deadline, depending on load and inspection cycles.

```mermaid
sequenceDiagram
    participant App as Application
    participant Redis as Redis
    Note over Redis: Key deadline is 12:00:00
    Note over Redis: Memory need not be freed at 12:00:00 sharp
    App->>Redis: GET key at 12:00:01
    Redis-->>App: nil
    Note over Redis: Key is past due so no longer valid
```

Consequences:

1. Never use expiration notifications as a high-precision timer to trigger payments, legal state transitions, or actions that must never be dropped.
2. Never claim a key is still valid solely because memory usage measurements show the data hasn't been freed yet.
3. Never rely solely on checking `TTL` before another command to guarantee the key will still exist for the next command; time continues passing and other clients can still modify the key.

For tasks that must execute reliably at a scheduled time, use a scheduler or stateful queue with retry/reconciliation mechanisms, while TTL handles data cleanup or validity checks.

## 7. Common Time Conversion Mistakes

### 7.1. Mixing Up Seconds and Milliseconds

```text
Correct: 1893456000    = Unix seconds
Correct: 1893456000000 = Unix milliseconds
Wrong:   PEXPIREAT k 1893456000
         (Redis treats this as milliseconds, i.e., a date far in the past)
```

With `PEXPIREAT`, pass timestamps in **milliseconds**; with `EXPIREAT` or `SET ... EXAT`, pass **seconds**. On an existing key, the wrong unit can delete the key immediately. Inputs should use clearly named types/variables (`deadlineEpochSeconds`, `deadlineEpochMillis`) rather than a unitless `timestamp`.

### 7.2. Confusing Local Time Zones with UTC

Example instant:

```text
2030-01-01T07:00:00+07:00
               equals
2030-01-01T00:00:00Z
               equals
Unix seconds = 1893456000
```

If an application takes "07:00" and labels it UTC, the deadline will be off by 7 hours. When receiving timestamps from APIs, prefer ISO 8601 with explicit offset or time zone info; convert to `Instant` before extracting Unix timestamps.

In regions with daylight saving time (DST), certain local hours may not exist or may occur twice. If a requirement refers to a user's calendar time, define the policy for DST gaps/overlaps and use an appropriate `ZoneId` rather than adding a fixed offset year-round.

### 7.3. Rewriting Keys Changes the Deadline

```redis
SET demo:keep "a" EX 60
SET demo:keep "b"
TTL demo:keep
```

Plain `SET` clears the existing TTL, so the final command returns `-1`. To preserve the exact expiration timestamp:

```redis
SET demo:keep "a" EX 60
SET demo:keep "b" KEEPTTL
PTTL demo:keep
```

Calling `SET ... EX 60` a second time recomputes the deadline from the second write time. Hence, for "expire at absolute time X", never silently replace it with "60 seconds from every update".

## 8. Designing Time Tests

Proper testing separates two layers: **application deadline-calculation logic** and **actual Redis expiration behavior**. Shifting a clock in a Java unit test does not change Redis's clock.

### 8.1. Unit Tests: Injecting Clock to Control Time

In Java, avoid scattering `Instant.now()` calls across testable logic. Instead, pass in a `Clock` so time can be fixed:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class ExpirationPolicy {
    private final Clock clock;

    public ExpirationPolicy(Clock clock) {
        this.clock = clock;
    }

    public Instant expiresAfter(Duration lifetime) {
        if (lifetime == null || lifetime.isZero() || lifetime.isNegative()) {
            throw new IllegalArgumentException("lifetime must be positive");
        }
        return Instant.now(clock).plus(lifetime);
    }

    public long expiresAtEpochMillis(Duration lifetime) {
        return expiresAfter(lifetime).toEpochMilli();
    }
}
```

Example JUnit 5 test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpirationPolicyTest {
    @Test
    void deadlineIsComputedFromInjectedClock() {
        Instant now = Instant.parse("2026-11-29T01:00:00Z");
        Clock fixedClock = Clock.fixed(now, ZoneOffset.UTC);
        ExpirationPolicy policy = new ExpirationPolicy(fixedClock);

        assertEquals(
            now.plus(Duration.ofMinutes(15)).toEpochMilli(),
            policy.expiresAtEpochMillis(Duration.ofMinutes(15)));
    }
}
```

This test needs no running Redis instance, needs no `Thread.sleep`, and runs fast and deterministically. You can add cases for invalid durations, timestamp overflow, and time-zone conversions. In production code, choose `Clock.systemUTC()` or an appropriately configured clock source.

Keep in mind: `expiresAtEpochMillis` here relies on the **application clock**. Passing that value via `PXAT` / `PEXPIREAT` means clock skew between the app and Redis can still affect when Redis removes the key. For pure relative TTLs, `PX` / `EX` are simpler and less sensitive to client clock skew.

### 8.2. Integration Tests: Past Expiration

You can quickly verify how Redis handles past timestamps without waiting:

```redis
SET test:expiry:past "v"
PEXPIREAT test:expiry:past 1
TTL test:expiry:past
PTTL test:expiry:past
GET test:expiry:past
```

Expected: `TTL` and `PTTL` are both `-2`, and `GET` returns `nil`. This assumes Redis runs with modern real time (so timestamp `1` is in the past) and no client rewrites the same key between steps.

This test verifies **immediate expiration**; it cannot be used to prove active expiration scanning cadence or exact notification timing.

### 8.3. Integration Tests: Expiring Key and Return States

```redis
SET test:expiry:future "v" PX 30000
PTTL test:expiry:future
TTL test:expiry:future
```

Reasonable checks right after writing:

- `PTTL` is non-negative and does not exceed `30000` while the key still exists.
- `TTL` is non-negative and does not exceed `30` while the key still exists.
- Values may decrease between calls; avoid asserting exact equality to `30000` or `30`.

In busy CI environments, delayed commands or temporary Redis unavailability can cause a key to expire before verification. Pick sufficiently wide TTL windows, manage environment resources, and assert clear time bounds instead of razor-thin assertions.

### 8.4. Testing Future Absolute Timestamps

**Compute deadlines dynamically** from a reference time rather than hard-coding fixed past or near-future dates. A manual procedure:

1. Call `TIME` on Redis and obtain current Unix seconds.
2. Compute `deadlineSeconds = redisSeconds + 120`.
3. Send `SET test:expiry:absolute "v" EXAT deadlineSeconds` with the actual integer argument.
4. Verify `TTL` lies within a reasonable range from 0 to 120 seconds and `PTTL` is positive if the key has not expired.
5. You can compare correspondingly against `SET ... EX 120`, allowing tolerance because commands execute at different instants.

In automated tests, steps 1–3 can be executed by test code or an appropriately designed transaction/handler. Note that multiple operations are involved, so if a long pause occurs between reading `TIME` and creating the key, initial TTL will be less than 120 seconds.

There is no need to force Redis's system clock to 2030 to test the `EXAT 1893456000` example; instead, test timestamp conversion with unit tests and verify absolute expiration behavior using dynamically generated deadlines.

### 8.5. Testing Sub-Second Boundaries

```redis
SET test:expiry:short "v" PX 750
TTL test:expiry:short
PTTL test:expiry:short
```

On a fast run, `TTL` can return `0` and `PTTL` a positive number under `750`. On a slow machine, however, the key may expire before inspection and both commands return `-2`. Therefore, never build pass/fail integration tests around strictly observing `TTL = 0`. To test **application logic handling `0`**, mock the client response or unit-test the TTL classification helper.

### 8.6. Testing Clock Jumps and Failover

Host clock adjustments, cross-node skew, restarts, or failovers should be executed **in an isolated environment** with controlled clocks and test data. Never alter clocks on shared or production hosts just to reproduce a TTL scenario.

Plan scenarios in advance:

| Scenario | Behavior to verify |
| --- | --- |
| Redis clock jumps past deadline | Key becomes invalid on access/inspection |
| Redis clock steps backward | Deadline relative to system time stretches further |
| Restart after deadline elapsed | Overdue data is no longer read as valid |
| Restoring RDB on clock-skewed host | Detect discrepancies from absolute timestamps |
| Failover / replication | Cross-check validity with actually replicated data and node roles |
| App clock skewed vs. Redis | Compare `EX` behavior with client-calculated `EXAT` deadlines |

This type of testing is costly and infrastructure-sensitive; run it only in suitable environments. Never extrapolate persistence or "exact wall-clock timing" guarantees from a passing `Clock.fixed` unit test.

## 9. Example Deadline Design in Java Systems

### 9.1. Two Different Requirements, Two Different Choices

**Requirement A: Cache stays alive for 10 minutes after being stored.**

```redis
SET cache:product:42 "cached-json" EX 600
```

Redis takes the current timestamp when processing the command and adds 600 seconds. This fits caches with relative lifetimes.

**Requirement B: Promo code expires at an exact time defined by business rules.**

```java
import java.time.Instant;
import java.time.OffsetDateTime;

OffsetDateTime endAt =
    OffsetDateTime.parse("2030-01-01T07:00:00+07:00");

Instant deadline = endAt.toInstant();
long deadlineSeconds = deadline.getEpochSecond(); // 1893456000
long deadlineMillis = deadline.toEpochMilli();     // 1893456000000
```

Then send `SET key value EXAT deadlineSeconds` or `SET key value PXAT deadlineMillis` via your Redis client. **Do not convert a time-zone-less `LocalDateTime` into a Unix timestamp using an uncontrolled default system time zone.**

When the application rebuilds data before the deadline, keep the same absolute timestamp rather than granting a fresh full duration; this avoids accidentally extending the promotion.

### 9.2. Distinguishing Business Deadlines from Redis TTL

An access token with an `exp` claim or a contract with an expiration date must be validated against a **trusted business source of truth**. A Redis key's TTL can be aligned with that timestamp to assist cache cleanup, yet a Redis key vanishing early or lingering longer due to clock issues does not unilaterally determine token validity across the entire system.

For instance, if an auth service validates `exp` independently, Redis acts only as a cache, so a cache miss falls back to reading/validating the token from the primary source. For sessions managed directly in Redis, the architecture must account for clock, persistence, and failover limits or add an extra validation layer.

## 10. Diagnosing Abnormal Expiration Incidents

When many keys "vanish" too early or survive unusually long, investigate in order:

1. **Verify which Redis key is being served:** key name, database, Cluster node, and `EXISTS` / `TTL` / `PTTL` status. `-2` only states the key does not exist; it does not tell whether the cause was expiration, `DEL`, or eviction.
2. **Cross-check time sources:** `TIME` on Redis vs. application host time; inspect offsets, NTP/chrony sync, clock change history, and VM/container events.
3. **Verify timestamp units:** seconds for `EXPIREAT` / `EXAT`; milliseconds for `PEXPIREAT` / `PXAT`; microseconds in the second element of `TIME`.
4. **Verify time zones and conversions:** values from APIs, databases, schedulers, and Java `Instant` / `ZonedDateTime`.
5. **Find commands modifying lifetimes:** overwriting `SET`, extending `EXPIRE`, stripping `PERSIST`, message reprocessing, or retries recreating keys.
6. **Check operational events:** restarts, failovers, replication, persistence, eviction policy, and memory pressure.
7. **Audit assumptions about events:** active expiration and keyspace notifications make no guarantee of firing at exact absolute deadlines.

Log deadlines in ISO 8601 UTC **and** epoch milliseconds, along with business ID, operation name, and TTL type (relative/absolute). Avoid logging sensitive data or creating high-cardinality metric labels from individual keys. Useful metrics include cache misses, policy-violating keys without TTL, estimated clock offset, evictions, reconnects, and Redis errors.

## 11. Applied Exercises

**Exercise 1 — Unit Conversion.** A system has a deadline of `1893456000000`. What goes wrong if this number is passed to `EXPIREAT`?  
**Hint:** `EXPIREAT` expects seconds, whereas this value is in milliseconds; the timestamp will be off by a factor of 1,000. Use `PEXPIREAT` or convert to the right unit before sending.

**Exercise 2 — Clock Skew.** A client wants to create a key expiring after 60 seconds, and the client host clock is 5 minutes ahead of Redis. Compare `SET k v EX 60` against computing `Instant.now().plusSeconds(60)` on the client and calling `SET ... EXAT`.  
**Hint:** `EX` derives the deadline from Redis's clock; `EXAT` uses the client-computed timestamp, causing the key to live longer than intended according to Redis.

**Exercise 3 — Short TTL Tests.** Why is the following test prone to flaky failures?

```text
SET k v PX 100
assert(PTTL(k) == 100)
sleep(100 ms)
assert(TTL(k) == -2)
```

**Hint:** Network and scheduling latency exist; the first read does not happen at the exact moment `SET` was processed, and sleeping does not ensure the second command runs precisely at the deadline. Widen test tolerances or move time-calculation logic to unit tests using a fake clock.

**Exercise 4 — Absolute Expiration Date.** A campaign ends at 07:00 on 2030-01-01 Vietnam time. Determine the UTC instant and Unix seconds, then choose the appropriate expiration command.  
**Reference answer:** 00:00 UTC on 2030-01-01, epoch `1893456000`; use `SET ... EXAT 1893456000` if the value is a String.

**Exercise 5 — Restart.** Redis stops 10 minutes before a key's deadline and restarts 2 hours after the deadline. Is the key granted 10 minutes again, or has it expired?  
**Answer:** Expiration does not pause; the key is already past its absolute timestamp and will no longer be read as valid data.

**Exercise 6 — Notifications.** A job must disburse payment at 00:00 sharp. Should `expired` events alone be used to trigger it?  
**Answer:** No. Expiration events are neither a durable scheduler nor exact in timing; use a scheduler and job state with retry/reconciliation mechanisms.

## 12. Application Checklist

- [ ] Determined whether the requirement is "live N more seconds" or "expire at timestamp T".
- [ ] For relative TTLs, preferred `EX` / `PX` when deadlines need not be independent of write time.
- [ ] For fixed deadlines, used `EXAT` / `PXAT` or `EXPIREAT` / `PEXPIREAT` with matching units.
- [ ] Normalized timestamps to UTC, with explicit offsets/time zones when converting from local calendars.
- [ ] Distinguished `TIME` (seconds + microseconds) from `PTTL` (milliseconds).
- [ ] Synchronized host clocks, monitored offset, and planned for clock-skew scenarios.
- [ ] Accounted for TTL behavior across key overwrites, restarts, failovers, and snapshot transfers across environments.
- [ ] Used `Clock` or controllable time sources for deadline unit tests; used reasonable range assertions for real-Redis tests.
- [ ] Avoided relying on `Thread.sleep` near deadlines or keyspace notifications to prove exact expiration schedules.
- [ ] Used TTL for validity/cleanup; critical business actions have dedicated reconciliation mechanisms.

Core takeaway: **Redis stores expirations as absolute timestamps on the server's timeline**. Relative commands let Redis compute the deadline itself, whereas absolute commands require the application to supply the right epoch and unit. Understanding system clocks, time synchronization, and the boundary between unit tests and real-Redis tests is essential for using TTL safely, especially for sessions, caches, and data with fixed lifetimes.
