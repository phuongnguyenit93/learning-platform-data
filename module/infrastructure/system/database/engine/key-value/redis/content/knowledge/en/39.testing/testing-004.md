# Testing TTLs, Clocks, and Time-Based Conditions

## Objectives and Scope

In the **Testing** chapter, this lesson covers how to verify Redis data expiration without turning tests into unpredictable chains of sleeps. The focus is distinguishing which clock governs each behavior, choosing assertions tolerant of real-world latency, and testing the boundaries of time-based policies.

After this lesson, you can:

- Distinguish Java business clocks, Redis server time, and test wait-measurement clocks.
- Test setting TTLs, preserving TTLs, refreshing TTLs, and removing TTLs as distinct behaviors.
- Use a fixed clock for business logic and real Redis for expiration semantics.
- Poll conditions with a deadline without masking connection errors or accidentally refreshing keys.
- Design tests for exact-deadline boundaries, expiration, retries, and replica reads.
- Diagnose flaky time-dependent tests using evidence.

Java examples use Java 17 or later, JUnit Jupiter, and Lettuce. Parts using `PEXPIRETIME` or `EXPIRE NX/XX/GT/LT` options require Redis 7.0 or later; basic TTL commands have broader version support. Client dependencies and test infrastructure must be compatible with the chosen Redis version.

## 1. First, Define the Time Contract

"Key expires after 5 minutes" can mean several things:

| Contract | Start or End Reference |
|---|---|
| Fixed TTL after write | Five minutes from when the write was accepted |
| Sliding expiration | Each valid access extends the lifetime by an interval |
| Absolute deadline | No longer valid at a determined `Instant` |
| Idle timeout | Expires if there is no activity for an interval |
| Minimum/maximum retention | Bounds on lifetime per policy |
| Safety-net cleanup | Cleans unneeded data, not necessarily a business validity rule |

An OTP with an absolute deadline differs from a cache refreshed on access. A deduplication marker should not be silently extended or shortened outside contract simply because of a retry.

Before writing tests, decide the boundary:

```text
now < expiresAt  -> still valid
now >= expiresAt -> expired
```

This is an example design rule. If business requirements choose a different rule, document it explicitly and test that exact rule. Do not leave `<` versus `<=` up to chance on the first implementation.

## 2. Three Non-Interchangeable Clocks

```mermaid
flowchart TD
    A[Java business logic] --> B[Clock or Instant used by application]
    C[Redis TTL and expiration timestamps] --> D[Redis server time]
    E[Test deadlines and wait durations] --> F[In-process monotonic clock]
    B --> G[Unit tests with Clock.fixed or controlled clock]
    D --> H[Integration tests with real Redis]
    F --> I[Polling and wait budgets]
```

### 2.1. Business Clock

A service decides whether a token is still valid using `Instant.now(clock)`. Injecting `Clock` lets unit tests shift time without waiting in real time. Java provides `Clock.fixed`, `Clock.offset`, and other clock options; see [Java Clock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html).

Changing the service's clock does not alter the OS clock or the Redis container's clock. A key with a 10-second TTL still follows server time even if the test shifts the Java clock forward by an hour.

### 2.2. Redis Clock

Redis manages expiration based on server time, with expiration timestamps stored per system semantics. Time continues to elapse while Redis is offline; reloading old data does not restart TTLs from scratch by default. See [EXPIRE: time and persistence](https://redis.io/docs/latest/commands/expire/).

Do not alter the system clock of a shared machine to force key expiration in tests. Doing so affects TLS, logs, other services, and existing data. If you need to test infrastructure-level clock skew or clock jumps, use an isolated environment and a dedicated test plan.

### 2.3. Wait-Measurement Clock

Use `System.nanoTime()` to measure elapsed intervals or deadlines inside the JVM. It is not a Unix timestamp and must never be sent directly to `EXPIREAT`/`PEXPIREAT`. Use the difference between two readings to measure wait duration; never convert `nanoTime` into calendar dates.

`System.currentTimeMillis()` and `Instant` represent wall-clock/epoch time and are subject to clock adjustments. Method semantics are described in [Java System](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html).

## 3. Separate Policy Unit Tests from Redis Integration Tests

| Test Layer | Goal | What It Does Not Prove |
|---|---|---|
| Unit test with `Clock` | Before/at/after deadline rules, `Duration` math, rounding | Whether Redis receives the right TTL or deletes the key |
| Integration test with Redis | Commands, units, TTL retention, and read results upon expiry | That all app policies hold across varied clock states |
| System/topology test | Replicas, restarts, failover, multi-tier caching | Consistent latency or event timing across every run |

Do not force all unit tests to wait on real Redis just to test a time-comparison operator. Likewise, do not build a custom mock Redis returning `null` after a timer and conclude Redis expiration was verified.

A test can pass because the mock simulates the exact flawed assumption the implementation makes. Use each layer for the right question.

## 4. Boundary Unit Tests with Clock.fixed

### 4.1. Small Policy with an Explicit Clock

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class ExpiryPolicy {
    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }

    public Duration remaining(Instant expiresAt) {
        Duration value = Duration.between(clock.instant(), expiresAt);
        return value.isNegative() ? Duration.ZERO : value;
    }
}
```

This policy treats the exact deadline instant as expired. `remaining` does not unilaterally decide Redis operations: a zero `Duration` must be handled by the caller per contract rather than passed blindly to every TTL command with identical meaning.

### 4.2. Three Checkpoints Without Sleeping

```java
import org.junit.jupiter.api.Test;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

import static org.junit.jupiter.api.Assertions.*;

class ExpiryPolicyTest {
    private final Instant deadline = Instant.parse("2030-01-01T00:00:00Z");

    private ExpiryPolicy at(Instant now) {
        return new ExpiryPolicy(Clock.fixed(now, ZoneOffset.UTC));
    }

    @Test
    void beforeDeadlineIsValid() {
        ExpiryPolicy policy = at(deadline.minusNanos(1));
        assertFalse(policy.isExpired(deadline));
        assertEquals(Duration.ofNanos(1), policy.remaining(deadline));
    }

    @Test
    void atDeadlineIsExpired() {
        ExpiryPolicy policy = at(deadline);
        assertTrue(policy.isExpired(deadline));
        assertEquals(Duration.ZERO, policy.remaining(deadline));
    }

    @Test
    void afterDeadlineIsExpired() {
        ExpiryPolicy policy = at(deadline.plusNanos(1));
        assertTrue(policy.isExpired(deadline));
        assertEquals(Duration.ZERO, policy.remaining(deadline));
    }
}
```

The year 2030 timestamp is just fixed logical data, not a deadline to write to Redis in real-time tests. Testing nanosecond precision in Java does not imply Redis supports nanosecond TTL resolution.

### 4.3. Testing Unit Conversions

Edge cases to decide explicitly when converting `Duration` to TTL:

```text
Duration.ZERO
negative Duration
1 nanosecond or 500 microseconds
999 milliseconds
1 second
very large durations causing overflow in toMillis
```

`Duration.toSeconds()` truncates sub-second fractions to zero. Passing that value to `EXPIRE` can behave completely differently from keeping a key for nearly a second.

You may choose to reject sub-millisecond precision, round according to a published rule, or skip caching when remaining time is too short. Each choice has business consequences. For tokens that must never outlive their deadline, rounding up must be carefully evaluated rather than chosen just to make tests pass easily.

## 5. What Do TTL and PTTL Report?

| Result | Meaning in Modern Redis |
|---|---|
| `TTL >= 0` | Remaining time in the command's seconds unit |
| `PTTL >= 0` | Remaining time in milliseconds |
| `-1` | Key exists and has no expiration |
| `-2` | Key does not exist as observed by the command |

See [TTL](https://redis.io/docs/latest/commands/ttl/) and [PTTL](https://redis.io/docs/latest/commands/pttl/).

Do not lump all negative numbers together as "expired": `-1` can indicate a bug where TTL was forgotten. Nor should you use second-granularity `TTL` to assert a few milliseconds' span. Near-zero results must be interpreted in light of command resolution and sampling instant.

A `PTTL` measurement is an observation at the moment Redis processed that command. By the time the result arrives in Java, some response latency has elapsed. Do not treat it as the exact remaining milliseconds at the instant the assertion line executes.

## 6. Verify TTL Attachment Before Waiting for Expiration

### 6.1. Write Value and TTL in One Operation

```java
commands.set(key, "payload", SetArgs.Builder.px(30_000));
```

`commands` is a connected Lettuce `RedisCommands<String, String>`. `SET` includes expiration options to avoid a window where a key is written without its TTL from a separate command. See [SET](https://redis.io/docs/latest/commands/set/).

For other data types lacking a single combined command, design a script/transaction or recovery policy aligned with the invariant. Pipelining a write followed by `EXPIRE` only optimizes transport; it does not automatically protect against all failure windows of a business operation.

### 6.2. Range Assertions Accounting for Elapsed Time

An illustrative helper for a stable test Redis with no competing writers:

```java
long configuredMillis = 30_000;
long started = System.nanoTime();

commands.set(key, "payload", SetArgs.Builder.px(configuredMillis));
long observedMillis = commands.pttl(key);

long elapsedMillis = Duration.ofNanos(
    System.nanoTime() - started
).toMillis();
long lowerBound = Math.max(1, configuredMillis - elapsedMillis - 100);

assertTrue(observedMillis >= lowerBound,
    "TTL too short or key missing: " + observedMillis);
assertTrue(observedMillis <= configuredMillis,
    "TTL unexpectedly increased: " + observedMillis);
```

The measurement window starts before `SET` and ends after `PTTL`, providing a practical bound for client/network overhead in the example. The 100 ms slack is illustrative; tune it for the test goal, precision, and environment. A stable server clock is an assumption of this check.

If the JVM pauses long enough that the TTL expires, the test should fail because the environment violated the observation window. Log elapsed time, command latency, and `PTTL` to distinguish this from a seconds-vs-milliseconds conversion bug. Never silently turn such a result into a PASS.

### 6.3. Why Should Verifying TTL Attachment and Verifying Disappearance Be Separate?

A test that only waits for `GET == null` can pass if the code wrote nothing or wrote an overly short TTL. Therefore, verify setup and initial value, and have dedicated tests for TTL policy.

Conversely, a correct initial `PTTL` does not prove a subsequent update will not erase the TTL. The suite must cover important state transitions.

## 7. Poll Conditions Instead of Guessing a Single Sleep

### 7.1. The Brittle Approach

```java
commands.set(key, "payload", SetArgs.Builder.px(200));
Thread.sleep(200);
assertNull(commands.get(key));
```

Sampling right at the boundary is sensitive to when expiration tracking starts, OS scheduling, and transit time to the server. Increasing the sleep to several seconds slows the suite down without clarifying the contract being checked.

### 7.2. Bounded Polling with Awaitility

Assuming the test has its own namespace, a direct connection to real primary Redis, no refreshing writers, and a command timeout shorter than the wait budget:

```java
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.sync.RedisCommands;

import java.time.Duration;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

static void assertEventuallyExpires(
        RedisCommands<String, String> commands,
        String key) {
    commands.set(key, "payload", SetArgs.Builder.px(2_000));
    assertEquals("payload", commands.get(key));
    assertTrue(commands.pttl(key) > 0);

    await("Redis key becomes logically absent")
        .pollDelay(Duration.ZERO)
        .pollInterval(Duration.ofMillis(50))
        .atMost(Duration.ofSeconds(10))
        .until(() -> commands.get(key) == null);

    assertEquals(-2L, commands.pttl(key).longValue());
}
```

Awaitility is a separate test dependency; use a version compatible with your project's dependency set. Polling and deadline options are described in [Awaitility Usage](https://github.com/awaitility/awaitility/wiki/Usage).

What this test proves: the key existed, had an expiration, and became unreadable within the allowed observation window. It does not prove deletion happened at exactly 2,000 ms, nor does it automatically verify "not lost prematurely" at every prior instant.

### 7.3. Do Not Swallow Errors as the Desired Outcome

Do not write a predicate such as:

```java
try {
    return commands.get(key) == null;
} catch (Exception ignored) {
    return true;
}
```

A disconnected Redis is not proof that a key expired. Do not configure broad exception-ignoring rules that make an expiration test green when data could not actually be read.

A slow or blocked command inside a predicate also consumes budget. `atMost` is not a rollback right or a guarantee to abort underlying I/O; coordinate command timeouts with test lifecycles. On timeout, record the last observed state and failure reason rather than merely reporting "waited too long".

## 8. Probes Can Mutate the Very Condition Under Test

### 8.1. Reading Through a Time-to-Idle Service

If a service uses `GETEX` to read and extend TTL, repeatedly calling the service to "wait for expiration" keeps extending the lifetime:

```text
test polls readWithRefresh(key)
    -> each poll resets the expiration
    -> key never expires
```

To observe a non-refreshing policy, use a side-effect-free probe such as direct `GET`/`PTTL` as appropriate. When testing renewal itself, make the refresh action explicit and check the updated deadline.

`GETEX` can alter expiration depending on its options; it does not have the same side-effect profile as plain `GET`. See [GETEX](https://redis.io/docs/latest/commands/getex/).

### 8.2. GET Can Trigger Passive Expiration

A `GET` on an already-expired key helps trigger passive expiration. That is appropriate when testing logical accessibility of the key.

However, if the goal is to measure active background expiration or events without reads, polling `GET`/`PTTL` on that key alters the experimental conditions. Design an alternative observation mechanism and accurately describe the behavior being measured.

Redis combines access-time expiration with background mechanisms. See the expiration notes in [EXPIRE](https://redis.io/docs/latest/commands/expire/).

## 9. Testing Preservation, Removal, and Modification of Expiration

### 9.1. Every Update Has Specific Semantics

A matrix to consider:

| Operation | What to Verify |
|---|---|
| Plain `SET` overwriting a key | Previous TTL may be cleared per `SET` semantics |
| `SET` with `KEEPTTL` | Preserves existing deadline instead of restarting TTL |
| `SET` with new `EX`/`PX` | Sets a new expiration along with the value |
| `HSET` updating a field or `INCR` | Does not automatically reset the whole-key TTL |
| `PERSIST` | Removes expiration |
| New `EXPIRE`/`PEXPIRE` | Updates expiration per policy |
| `RENAME` | Check expiration transfer/overwrite per key behavior |

Never assume "every write extends TTL" or "every write preserves TTL". See [SET](https://redis.io/docs/latest/commands/set/), [PERSIST](https://redis.io/docs/latest/commands/persist/), and [EXPIRE](https://redis.io/docs/latest/commands/expire/).

### 9.2. PEXPIRETIME Helps Verify Absolute Deadlines

On Redis 7.0 or later:

```text
SET demo:ttl:keep v1 PX 30000
PEXPIRETIME demo:ttl:keep
SET demo:ttl:keep v2 KEEPTTL
PEXPIRETIME demo:ttl:keep
```

Record the initial deadline and compare it with the later one. While the key has not expired and no other writer intervenes, `KEEPTTL` must retain the matching timestamp; there is no need to sleep just to prove "30 seconds remained intact".

`PEXPIRETIME` returns the expiration timestamp in milliseconds rather than remaining duration. See [PEXPIRETIME](https://redis.io/docs/latest/commands/pexpiretime/).

When calling plain `SET`, verify the non-expiring state with `PTTL == -1` or equivalent, and clean up the key immediately under ownership. Never let no-TTL tests leave unbounded garbage data behind on failure.

### 9.3. NX, XX, GT, and LT Options on EXPIRE

These options were introduced in Redis 7.0 for the corresponding command family:

- `NX`: sets expiry only when the key has no expiration.
- `XX`: sets expiry only when the key already has an expiration.
- `GT`/`LT`: compares the new deadline under greater-than/less-than rules; keys with no expiration are treated as having infinite lifetime per the documentation.

Tests should assert both the command return value and the resulting expiration afterward. A false/0 return alone does not distinguish all causes if the key vanished mid-test; initial data and concurrency scope must be clear. See [PEXPIRE options](https://redis.io/docs/latest/commands/pexpire/).

## 10. Zero, Negative Values, and Absolute Deadlines

### 10.1. Not Every Command Handles Zero the Same Way

`EXPIRE` or `PEXPIRE` with a non-positive lifetime deletes according to command semantics; `SET` with an invalid expiration value can return an error. Therefore, do not pass a zero `Duration` into every API assuming "zero means do not cache" is interpreted consistently.

Policy tests should verify the application chooses the intended path: skip writing, delete stale data, throw a configuration error, or apply another published behavior. Integration tests then verify the chosen command matches those semantics.

### 10.2. Relative TTL vs. Absolute Deadline

| Approach | Data Sent to Redis | Risks to Test |
|---|---|---|
| `EX`/`PX` | Duration from when the server executes the command | Retries can restart the expiration window |
| `EXAT`/`PXAT` or `EXPIREAT`/`PEXPIREAT` | Epoch timestamp | Clock skew, units, and already-elapsed deadlines |

A token meant to expire at `expiresAt` might not be allowed to live a full extra window on every retry. If a producer times out and retries `SET PX 5 minutes`, the second attempt can push the deadline further out than intended.

When using absolute deadlines, verify consistent timestamp units. Never pass epoch seconds into a millisecond parameter or treat a timezone-less `LocalDateTime` as an implicit `Instant`. Absolute command semantics are documented at [PEXPIREAT](https://redis.io/docs/latest/commands/pexpireat/).

### 10.3. Observing the Server Clock When Needed

`TIME` returns the server's clock. It can help inspect environment skew or construct server-relative test inputs, but a single network call is not an exact clock-skew measurement: the request and response also incur latency.

Do not compute `serverTime - Instant.now()` at one point and assume every key expires shifted by that exact offset. See [TIME](https://redis.io/docs/latest/commands/time/).

## 11. Time Conditions Beyond Basic TTL

### 11.1. Replicas and Failover

Replication is asynchronous by default. A test reading from a replica can observe data/TTL at a different instant than the primary, while expiration itself has specific coordination mechanics in replication.

Start basic TTL tests against a known primary path. If the objective involves replicas or failover, isolate that into a topology test specifying where writes happen, where reads happen, and what consistency level is acceptable. See [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

A `GET` on a replica returning missing immediately after `SET` does not prove the TTL was too short; the replica may simply not have received the key creation yet.

### 11.2. Redis Restart and Persistence

Expiration timestamps do not restart from zero when Redis boots. Recovery tests must distinguish keys that expired while the server was stopped from keys lost because persistence was not configured to retain them.

Do not use a single "key is gone" assertion to conclude persistence works: include both long-lived keys and non-expiring control keys as dictated by the test goal. Restart environments must be dedicated so they do not disrupt other suites.

### 11.3. Multi-Tier Caching

Even when a Redis TTL expires, a JVM-local or HTTP cache might still serve stale data. If the contract is user-visible freshness, test the full read path and each tier's policy.

If you are only testing Redis expiration, do not call a service that serves from an L1 cache without visibility into the source. A "still present" result in that case does not mean Redis failed to expire the key.

### 11.4. Leases and Locks with TTL

An expired lease lets another worker acquire the lock, but it does not stop the old worker automatically. Tests should simulate the old worker continuing past its deadline, not merely assert that the lock key disappeared.

When releasing a lease, check the owner token; if TTL expired and a new owner created the key, the old worker must never issue an unconditional `DEL`. Correctness of downstream side effects requires idempotency, versioning, or fencing at the target rather than relying on TTL alone.

## 12. Expired Events Are Not Exact Timers

There are three distinct milestones:

```text
key passes logical deadline
    -> Redis detects/processes expiration
    -> subscriber receives event
```

Events can arrive after the logical deadline; subscriber connections can also drop. If tests require keys to be unreadable after expiration, assert the read path. If tests require listener reactions, check notification settings, connectivity, and listener behavior.

Do not use `EXPIRE 0` as a stand-in for every expired-event test: non-positive expirations can emit deletion events rather than expiration events per command semantics. See [EXPIRE](https://redis.io/docs/latest/commands/expire/).

Keyspace notifications rely on Pub/Sub and are not a durable log guaranteed to redeliver all events. Do not treat millisecond-accurate event arrival as a guarantee for business workflows. See [Redis keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/).

When testing events on Redis Cluster, know which node emits the event and which node the subscriber listens to. A single connection does not automatically monitor every node.

## 13. Reactive Virtual Time and Timeouts Do Not Shift Server Time

`StepVerifier.withVirtualTime` can test time-based Reactor operators configured with appropriate schedulers, such as properly wired delays or retry backoffs. It does not accelerate a real Redis server's clock.

```text
virtual time advances by 1 hour
    -> Java operators using the virtual scheduler advance
    -> Redis key with PX 60000 still follows real server time
```

If a reactive test mixes virtual delays with real Redis and expects a key's TTL to have expired, it is conflating two time domains. Separate operator/policy tests using virtual time from TTL integration tests against a real server. See [Reactor Testing](https://projectreactor.io/docs/core/release/reference/testing.html).

Similarly, a client command timeout or request timeout is not a key's TTL. When a `SET` times out, the write outcome may be unknown; do not infer from caller expiration that Redis has no key or no TTL.

## 14. Diagnosing Flaky Time Tests

| Symptom | What to Check First |
|---|---|
| `PTTL` equals `-1` | Was expiration omitted, overwritten by `SET`, or cleared by `PERSIST`? |
| `PTTL` equals `-2` right after setup | Did setup succeed, was TTL too short, wrong route/key, or competing cleanup? |
| TTL longer than expected | Wrong unit, retry/reset, or read path refreshing TTL? |
| Key never expires in test | Background writer, `GETEX`, session access, or scheduler refreshing it? |
| Fails only under high CI load | Command latency, JVM pauses, CPU starvation, poll deadline, and window size |
| Event arrives late while `GET` already misses | Confusing logical deadline with notification delivery time? |
| Virtual time advances while Redis key persists | Virtual clock only affects the JVM/operator layer |
| Fails only after restart | Persistence config, absolute timestamps, and environment clocks |

Diagnostics should capture the safe key namespace, configured TTL, exact command, route, elapsed monotonic time, last observed `PTTL` or deadline, connection errors, and Redis/client versions.

Do not fix flakiness merely by bumping sleeps repeatedly. Identify what the assertion demands, which clock governs it, and which delays were unaccounted for. Increasing deadlines can be appropriate when an environment needs wider bounds, while keeping the test objective meaningful.

## 15. Practice Exercises and Completion Criteria

Against a test Redis with a dedicated namespace:

1. Write unit tests for before/at/after deadline using `Clock.fixed` with no sleeps.
2. Test converting sub-second `Duration` values to seconds/milliseconds and document the rounding policy.
3. Write a key using `SET PX` and check `PTTL` with a range accounting for elapsed time.
4. Poll for expiration with a bounded deadline while keeping connection errors as failures.
5. Overwrite using plain `SET`, `SET KEEPTTL`, and `SET PX`; verify the differences.
6. Test `PERSIST` and a key without TTL, then clean up the key explicitly.
7. Use `GETEX` to observe how a probe can refresh TTL; switch to `GET` when observing without refresh.
8. On Redis 7+, use `PEXPIRETIME` to verify deadline preservation and `EXPIRE` conditional flags.
9. Outline a separate expired-event test and explain why it is not equivalent to testing post-expiry read behavior.
10. Draft a topology test plan for replicas/restarts if system contracts require it.

A time-test checklist should answer:

```text
What behavior and deadline boundary are being tested?
Where do the business clock, Redis clock, and wait-measurement clock live?
What are the units, resolution, and rounding policy?
Can the probe mutate TTL or trigger expiration?
How are -1 and -2 distinguished?
How are deadline, poll interval, and command timeout coordinated?
Are other writers, refreshes, replicas, or caches in the read path?
What cleanup and control data ensure the conclusion is meaningful?
```

A good test does not need to predict that Redis will respond at one chosen millisecond. It needs to prove the timing policy is right, commands are sent with the right semantics, and observed outcomes stay within the defined contract with clock domains kept clearly apart.