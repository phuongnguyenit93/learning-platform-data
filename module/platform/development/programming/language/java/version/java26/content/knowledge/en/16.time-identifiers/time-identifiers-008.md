# Limits on Ordering Assumptions and Clock Accuracy

> **Updated as of: 2026-11-27.** Java SE 26 adds `UUID.ofEpochMillis(long)` to create UUIDv7. This is a stable API (Since 26), not Preview or Incubator. When using timestamps and UUIDv7, distinguish representation precision, actual resolution, accuracy relative to UTC, and clock monotonicity. A timestamp describes an approximate point in time; it does not by itself establish causal order or global order across threads and servers.

## 1. Objectives

Applications routinely record timestamps in logs, databases, events, and identifiers. A common pitfall is assuming that if event B has a greater timestamp than event A, B must have occurred after A, or that a timestamp with a nanosecond field means the clock actually measures time accurately to the nanosecond.

Neither assumption is guaranteed.

After this lesson, you will be able to:

- Distinguish wall clocks from monotonic clocks.
- Distinguish precision, resolution, accuracy, and monotonicity.
- Choose appropriately among `Instant`, `Clock`, `InstantSource`, `System.currentTimeMillis()`, and `System.nanoTime()`.
- Explain why two events can share the same timestamp or see timestamps step backward.
- Use the new UUIDv7 API in JDK 26 via `UUID.ofEpochMillis()`.
- Understand the ordering limits of UUIDv7 when generating multiple IDs in the same millisecond or across multiple machines.
- Design dedicated sequences/offsets when absolute order or causal order is needed.
- Test time-dependent logic using clock injection instead of relying on the real machine clock.

## 2. Four Commonly Confused Time Properties

| Property | Question Answered | Example |
|---|---|---|
| Precision | What is the smallest unit the value can represent? | `Instant` stores nano-of-second. |
| Resolution / granularity | How often can the clock return a distinct value? | `currentTimeMillis()` might only change every few milliseconds or longer. |
| Accuracy | How close is the value to UTC or a reference time source? | A VM clock may drift relative to NTP/PTP. |
| Monotonicity | Does the value always advance or never move backward? | A wall clock can step backward during sync or manual adjustment. |

### 2.1. Precision Is Not Resolution

A data type can store nanoseconds while the time source only updates every millisecond or every several milliseconds.

For example, `Instant` has a nano-of-second field from 0 to 999,999,999. That only speaks to the object's representational capacity. It does not guarantee `Instant.now()` reads real time at 1-nanosecond resolution.

Similarly, `System.nanoTime()` returns a value in nanoseconds and provides nanosecond precision, yet the Javadoc explicitly notes that this does not guarantee nanosecond resolution.

### 2.2. Accuracy Differs from Monotonicity

A clock can run monotonically yet sit several seconds off from UTC. Conversely, a clock synchronized closely to UTC can be stepped backward or forward to correct drift.

Example:

- Host A is 80 ms ahead of UTC.
- Host B is 40 ms behind UTC.
- An event actually occurs on B first, yet A's timestamp is still larger.

Time synchronization reduces drift; it does not turn independent clocks into a single perfect global clock.

## 3. Wall Clocks and Monotonic Clocks

### 3.1. Wall Clock: Calendar Time

A wall clock represents points in time relative to a shared time scale, typically the Unix Epoch:

- `1970-01-01T00:00:00Z` is the Epoch reference.
- `System.currentTimeMillis()` returns milliseconds since the Epoch.
- `Instant.now()` returns an instant from the system clock.
- `Clock.systemUTC()` provides UTC wall-clock time.

Wall clocks are appropriate for:

- Log and event timestamps.
- Record creation/update times.
- Business deadlines such as expiration dates.
- Displaying activity history.
- Generating UUIDv7 with a time component.

Wall clocks can jump forward or backward when the OS syncs NTP, an administrator adjusts the time, a VM is resumed/migrated, or the machine's time source changes. Therefore, do not use a wall clock to measure execution durations or determine causal order.

### 3.2. High-Resolution Source: Measuring Duration

`System.nanoTime()` provides values from a high-resolution JVM time source. Values start from an arbitrary origin, not the Unix Epoch, and bear no relation to calendar time.

Use it to measure intervals:

~~~java
long start = System.nanoTime();

doWork();

long elapsedNanos = System.nanoTime() - start;
System.out.println("Elapsed: " + elapsedNanos + " ns");
~~~

To check timeouts, compare the difference between two readings:

~~~java
long start = System.nanoTime();
long timeoutNanos = 2_000_000_000L;

while (System.nanoTime() - start < timeoutNanos) {
    poll();
}
~~~

Computing `now - start` avoids overflow bugs that can occur if adding the timeout to the start value and comparing two absolute values.

Do not use absolute `nanoTime()` values to:

- Store timestamps in a database.
- Compare points in time across two JVMs.
- Send to another machine.
- Convert into an `Instant`.
- Generate IDs meant to be decoded as UTC time.

The origin of `nanoTime()` is meaningful only within the same JVM instance; another JVM's origin may differ.

### 3.3. Choosing an API by Purpose

| Need | API to Use | Avoid |
|---|---|---|
| Recording when an event occurred | `Instant.now(clock)` | `System.nanoTime()` |
| Measuring duration or latency | `System.nanoTime()` | `Instant.now().toEpochMilli()` |
| Generating UUIDv7 from current time | `UUID.ofEpochMillis(clock.millis())` | `nanoTime()` |
| Testing time logic | `Clock.fixed(...)` or `InstantSource.fixed(...)` | Waiting for the real clock to reach a target time |
| Regional calendar time | `ZonedDateTime` with explicit `ZoneId` | `LocalDateTime` as a global timestamp |
| Timeouts within one process | `nanoTime() - start` | Comparing absolute `currentTimeMillis()` |

## 4. System.currentTimeMillis() and System.nanoTime()

### 4.1. currentTimeMillis()

~~~java
long epochMillis = System.currentTimeMillis();
~~~

The value is the number of milliseconds since `1970-01-01T00:00:00Z`.

The Javadoc warns that although the return unit is milliseconds, the granularity depends on the underlying operating system and may be larger. Some operating systems measure time in units of tens of milliseconds.

Therefore, two consecutive calls may return the exact same number. The value can also move backward if the wall clock is adjusted.

### 4.2. nanoTime()

~~~java
long tick = System.nanoTime();
~~~

The value is for elapsed time and has an arbitrary origin. The Javadoc specifies:

- The return unit is nanoseconds.
- Provides nanosecond precision, but does not guarantee nanosecond resolution.
- Absolute values are not timestamps.
- Only differences between two values in the same JVM are meaningful.
- Differences between two readings more than roughly 292 years apart can overflow `long`.

### 4.3. Example Showing Two Non-Interchangeable APIs

~~~java
import java.time.Instant;

public class ClockDifference {
    public static void main(String[] args) {
        long wallMillis = System.currentTimeMillis();
        long nanoTimeReading = System.nanoTime();

        Instant eventTime = Instant.ofEpochMilli(wallMillis);

        System.out.println("Event time: " + eventTime);
        System.out.println("nanoTime reading: " + nanoTimeReading);
    }
}
~~~

`eventTime` can be stored or sent to another system because it is Epoch-based. `nanoTimeReading` only makes sense when subtracting another reading from the same JVM.

## 5. Instant Has Nanoseconds, but Clocks Do Not Promise Nanoseconds

`Instant` is a point on the timeline. Internally, it stores:

- `long` epoch-seconds.
- `int` nano-of-second in the range 0 to 999,999,999.

Example:

~~~java
Instant timestamp = Instant.parse("2026-11-27T10:15:30.123456789Z");

System.out.println(timestamp.getEpochSecond());
System.out.println(timestamp.getNano());
~~~

The value above represents 9 fractional digits. However, when obtaining time via `Instant.now()`, resolution and accuracy depend on the system clock.

The `Instant` Javadoc also notes that JSR-310 implementations are not required to provide a clock with sub-second accuracy, or a clock that progresses monotonically/smoothly. This is why the number of decimal digits in a timestamp must never be used to infer clock quality.

### 5.1. Java Time-Scale and Leap Seconds

The Java Time-Scale divides each day into exactly 86,400 seconds. In the UTC-based era, the Java Time-Scale uses UTC-SLS: when a leap second occurs, the adjustment is spread across the last 1,000 seconds of the day so every day retains 86,400 seconds in the Java model.

Typical applications should use `Instant` and `ZoneId` according to the Java Time API contract, rather than manually adding/subtracting leap seconds. `Clock` implementations are not required to implement the exact UTC-SLS slew or be leap-second aware; their behavior must be documented by the implementation.

## 6. Clock and InstantSource: Injecting Time Sources into Applications

`Clock` and `InstantSource` are abstractions allowing applications to receive time sources externally. These are stable APIs from earlier Java versions that continue to apply in JDK 26/27.

- Use `InstantSource` when only instants are needed.
- Use `Clock` when both instants and time zones are needed.
- Use `Clock.systemUTC()` for timestamps independent of the default time zone.
- Use `Clock.fixed()` for testing.
- Use `Clock.offset()` to simulate past/future times.
- Use `Clock.tick()` when business rules intentionally truncate time to a tick.

### 6.1. Inject Clock Instead of Calling Instant.now() Everywhere

~~~java
import java.time.Clock;
import java.time.Instant;

final class AuditService {
    private final Clock clock;

    AuditService(Clock clock) {
        this.clock = clock;
    }

    Instant createdAt() {
        return Instant.now(clock);
    }
}
~~~

Production setup:

~~~java
AuditService service = new AuditService(Clock.systemUTC());
~~~

Testing with a fixed point in time:

~~~java
Clock fixedClock = Clock.fixed(
        Instant.parse("2026-11-27T08:00:00Z"),
        java.time.ZoneOffset.UTC
);

AuditService service = new AuditService(fixedClock);

if (!service.createdAt().equals(
        Instant.parse("2026-11-27T08:00:00Z"))) {
    throw new AssertionError("Unexpected event time");
}
~~~

Tests do not depend on real time, need no sleeps, and are never flaky when run near day/month boundaries.

### 6.2. InstantSource When No Time Zone Is Needed

~~~java
import java.time.Instant;
import java.time.InstantSource;

final class EventRecorder {
    private final InstantSource timeSource;

    EventRecorder(InstantSource timeSource) {
        this.timeSource = timeSource;
    }

    Instant recordTime() {
        return timeSource.instant();
    }
}
~~~

`InstantSource.system()` uses the best available system clock. The Javadoc notes the standard implementation relies on the same underlying system clock as `System.currentTimeMillis()`, which may have sub-millisecond precision if the platform supports it, but offers little guarantee on accuracy. If business logic requires a more accurate time source, the application must integrate an external source such as an NTP-backed time service.

### 6.3. Clock.tick() Does Not Improve Accuracy

~~~java
Clock secondClock = Clock.tickSeconds(ZoneOffset.UTC);
Clock millisecondClock = Clock.tickMillis(ZoneOffset.UTC);
~~~

`tickSeconds()` truncates nanoseconds and seconds to whole-second ticks. `tickMillis()` truncates to milliseconds. Implementations may cache ticks; the observed start of a tick can lag behind reading the underlying clock directly.

Use tick clocks to normalize timestamps per business rules or reduce displayed granularity. Do not use them to increase resolution or establish event ordering.

## 7. Why Do Timestamps Not Guarantee Event Order?

### 7.1. Multiple Events Can Share the Same Timestamp

If the clock updates only every millisecond, multiple events within the same millisecond receive the same timestamp:

~~~text
Event A: 2026-11-27T10:15:30.123Z
Event B: 2026-11-27T10:15:30.123Z
Event C: 2026-11-27T10:15:30.123Z
~~~

You cannot infer that A occurred before B from the timestamp alone. Calling `Instant.now()` multiple times does not issue a sequence number.

### 7.2. Timestamps Can Step Backward

For example, the clock is adjusted from 10:15:31 back to 10:15:29:

~~~text
Event A: 10:15:30.900Z
Event B: 10:15:29.200Z
~~~

Event B is processed after A, yet its timestamp is smaller. This can happen with wall clocks; code must not assume time only moves forward.

### 7.3. Multiple Machines Have Clock Skew

Two nodes have separate time sources:

~~~text
Node A clock: +80 ms
Node B clock: -40 ms
~~~

If event B occurs after event A in real time, yet node B runs slower, B's timestamp can be smaller than A's. NTP/PTP synchronization reduces clock skew, but does not establish an absolute total order.

### 7.4. Execution Order Differs from Observed Order

In concurrent systems, thread A may capture a timestamp first and then get paused; thread B captures a timestamp later but finishes writing to the database first. The timestamp recorded at the start of processing does not necessarily reflect commit order or the order in which consumers observe the data.

Define clearly which kind of time the application intends to store:

- Event time: when the event is considered to have occurred.
- Processing time: when the application processed it.
- Ingestion time: when the system received the data.
- Commit/order sequence: the order confirmed by the storage or distribution system.

Do not use a single `createdAt` field to represent all of those concepts.

## 8. UUIDv7 in Java 26

Java SE 26 adds the API:

~~~java
UUID id = UUID.ofEpochMillis(timestamp);
~~~

`UUID.ofEpochMillis(long)` generates a version 7 UUID per RFC 9562 from a Unix Epoch timestamp in milliseconds. This is a stable Java SE API available starting in JDK 26.

### 8.1. UUIDv7 Structure

UUIDv7 has 128 bits:

| Component | Bits | Meaning |
|---|---:|---|
| Unix timestamp | 48 | Milliseconds since `1970-01-01T00:00:00Z`, leap seconds excluded. |
| Version | 4 | Value 7. |
| Random A | 12 | Random data or supplemental bits for monotonicity per RFC. |
| Variant | 2 | RFC 9562 variant. |
| Random B | 62 | Random data or counter per generator algorithm. |

The timestamp occupies the first 48 bits, giving UUIDv7 time-ordered characteristics at millisecond resolution. This aids index locality and time-range queries when databases store UUIDs in an appropriate byte order.

### 8.2. Generating UUIDv7 with the JDK 26 API

~~~java
import java.time.Clock;
import java.util.UUID;

public final class UuidV7Example {
    private UuidV7Example() {}

    public static UUID newId(Clock clock) {
        long epochMillis = clock.millis();
        return UUID.ofEpochMillis(epochMillis);
    }

    public static void main(String[] args) {
        UUID id = newId(Clock.systemUTC());

        System.out.println(id);
        System.out.println("version = " + id.version());
        System.out.println("variant = " + id.variant());
    }
}
~~~

Characteristics of `UUID.ofEpochMillis()`:

- Accepts Unix Epoch milliseconds.
- Places the timestamp in the first 48 bits.
- Sets version/variant for UUIDv7.
- Uses random data from a cryptographically strong pseudo-random number generator for the remaining 74 bits.
- Rejects negative timestamps or values greater than `(1L << 48) - 1`.
- Available since Java 26 (`Since: 26`).

No `--enable-preview` is needed to call this API.

### 8.3. How Time-Ordered Is UUIDv7?

UUIDv7 ensures IDs created in different milliseconds have their timestamp portions sorted chronologically. However, `UUID.ofEpochMillis()` fills the remaining portion with random data.

If two IDs are generated in the same millisecond:

~~~text
ID A: timestamp = 1234567890000, random tail = ...
ID B: timestamp = 1234567890000, random tail = ...
~~~

The random tail does not encode creation order. Comparing two UUIDs from the same millisecond can yield either order.

If the system clock moves backward, a timestamp passed in later can be smaller than an earlier timestamp. The Javadoc requires the caller to ensure monotonic timestamps if later UUIDv7s must be greater than earlier ones.

Therefore:

- UUIDv7 is roughly time-ordered.
- UUIDv7 is not by default an incrementing sequence within the same millisecond.
- UUIDv7 does not guarantee causal order.
- UUIDv7 from multiple nodes does not guarantee total order under clock skew.
- UUIDv7 does not replace sequences/offsets issued by databases or message brokers.

### 8.4. Reading the Timestamp from UUIDv7

`UUID.timestamp()` in Java is defined for UUIDv1. Calling it on a UUIDv7 throws `UnsupportedOperationException`.

To read the 48-bit Unix millisecond timestamp from a UUIDv7, verify version and variant first:

~~~java
import java.util.UUID;

static long uuidV7EpochMillis(UUID id) {
    if (id.version() != 7 || id.variant() != 2) {
        throw new IllegalArgumentException("Expected RFC UUIDv7");
    }

    return id.getMostSignificantBits() >>> 16;
}
~~~

This decoding relies on RFC 9562's UUIDv7 bit layout. `UUID.timestamp()` is not an accessor for UUIDv7.

## 9. Monotonicity of UUIDv7 and Limits of the JDK Factory

RFC 9562 allows generators to use the remaining bits of UUIDv7 in several ways:

- Random bits to maximize uniqueness.
- A carefully seeded counter to increase order within the same timestamp tick.
- Sub-millisecond timestamp bits if the time source offers higher resolution.

However, JDK 26/27's `UUID.ofEpochMillis()` uses random data for the remaining 74 bits. The method accepts no counter and maintains no state across calls.

Thus, the following code generates valid UUIDv7s with no monotonicity guarantee:

~~~java
UUID first = UUID.ofEpochMillis(System.currentTimeMillis());
UUID second = UUID.ofEpochMillis(System.currentTimeMillis());
~~~

Both calls can share the same millisecond; the random suffix determines the rest. If the clock moves backward, the second ID's timestamp can also move backward.

### 9.1. When Order Within One Process Is Needed

If business logic needs absolute order within one process, store a separate sequence rather than inferring order from the UUID:

~~~java
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicLong;

record OrderedEvent(
        Instant occurredAt,
        long sequence,
        UUID id) {}

final class EventFactory {
    private final AtomicLong sequence = new AtomicLong();

    OrderedEvent create() {
        Instant now = Instant.now();
        long order = sequence.incrementAndGet();

        return new OrderedEvent(
                now,
                order,
                UUID.ofEpochMillis(now.toEpochMilli())
        );
    }
}
~~~

In this example, `sequence` is the allocation order scoped to one `EventFactory` instance. It is not global order and resets when the process creates a new instance, unless state is persisted/synchronized elsewhere.

### 9.2. When a Monotonic UUID Timestamp Is Needed in One Generator

A generator can track the last timestamp and never issue a timestamp smaller than one already issued:

~~~java
import java.time.Clock;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicLong;

final class LocalMonotonicUuidV7 {
    private final Clock clock;
    private final AtomicLong lastMillis = new AtomicLong(-1L);

    LocalMonotonicUuidV7(Clock clock) {
        this.clock = clock;
    }

    UUID next() {
        long wallMillis = clock.millis();

        long allocatedMillis = lastMillis.updateAndGet(previous ->
                Math.max(wallMillis, Math.addExact(previous, 1L))
        );

        return UUID.ofEpochMillis(allocatedMillis);
    }
}
~~~

This approach ensures issued timestamps strictly increase within the same generator instance, even if the wall clock stalls or steps backward. However, every UUID generated within the same real millisecond pushes the issued timestamp forward by one millisecond. At high ID generation rates, the synthetic timestamp drifts far ahead of real time. This only illustrates a trade-off, not a general-purpose UUIDv7 generator suited for all production workloads.

For high-throughput systems requiring RFC-compliant monotonic UUIDv7s, use a generator with a dedicated, tested counter/monotonic-random mechanism. If only processing order is needed, a sequence or offset is clearer.

### 9.3. Ordering Across Multiple Nodes

An `AtomicLong` inside a JVM does not coordinate with other processes. Two nodes can:

- Issue the same millisecond timestamp.
- Have different clock skews.
- Restart and lose sequence state.
- Generate IDs in an order different from commit or publish order.

When total order for shared data is required, use an authoritative ordering mechanism such as:

- A database sequence or commit log.
- A message broker partition offset.
- A sequencer service.
- Logical clocks or Hybrid Logical Clocks (HLC) when distributed problems require combining physical time with logical counters.

Logical clocks/HLCs require dedicated implementations and protocols; the JDK does not automatically turn `Instant` or UUIDv7 into a distributed clock.

## 10. Choosing an ID Type by Purpose

| ID Type | Characteristics | Use Case |
|---|---|---|
| UUIDv4 | 128-bit random per JDK mechanism. | IDs that do not need chronological sorting; avoiding exposure of creation time. |
| UUIDv7 | Millisecond timestamp at front, remainder random in `UUID.ofEpochMillis()`. | Roughly time-sortable IDs, convenient for indexing and historical queries. |
| Database sequence | Allocation order scoped to a database/sequence. | When database-managed order is needed. |
| Message broker offset | Record order within a partition. | When partition consumption order is needed. |
| Logical sequence / HLC | Combines logical counter with time information. | Comparing happens-before relationships in distributed systems per a specific protocol. |

UUIDv1 and UUIDv6 are mainly useful for legacy compatibility. For new systems without UUIDv1 compatibility requirements, RFC 9562 recommends considering UUIDv7.

### 10.1. Does UUIDv7 Expose Time?

Yes. The timestamp sits in the first 48 bits, so anyone receiving a UUIDv7 can deduce the approximate millisecond of ID creation.

Do not use UUIDv7 as:

- An access token.
- A password reset token.
- A secret key.
- Proof of access authorization.
- A standalone anti-replay mechanism.

The random tail aids uniqueness, but the ID still exposes the time part publicly. When unguessable secrets are needed for authorization, use dedicated random tokens and enforce authorization on the server.

## 11. Time Zones Are Not Clock Accuracy

Different time types serve different purposes:

| Type | Meaning |
|---|---|
| `Instant` | A point on the timeline, carrying no time zone. |
| `LocalDateTime` | Local date/time, does not identify an instant without a zone/offset. |
| `OffsetDateTime` | Date/time with a UTC offset. |
| `ZonedDateTime` | Date/time following `ZoneId` rules, including DST transitions. |
| `Duration` | Time span in seconds/nanoseconds. |
| `Period` | Calendar span in days/months/years. |

For example, `2026-11-27T09:00` without a zone is insufficient to pinpoint a unique instant. If it is an appointment time at a location, store a `ZoneId` such as `Asia/Ho_Chi_Minh` or an appropriate offset alongside it.

Changing time zones or daylight saving time alters how a local date-time is displayed; it does not make the physical clock more accurate or make events happen earlier/later.

## 12. Avoiding Overflow in Time Calculations

Time calculations must consider both integer limits and `Instant` limits.

For elapsed timeouts, use `nanoTime()` subtraction:

~~~java
long start = System.nanoTime();
long timeout = 5_000_000_000L;

if (System.nanoTime() - start >= timeout) {
    throw new IllegalStateException("Timed out");
}
~~~

Do not write:

~~~java
if (System.nanoTime() >= start + timeout) {
    // Can fail when the addition overflows.
}
~~~

For calendar timestamps, use `Instant` and `Duration` rather than unchecked manual millisecond addition:

~~~java
Instant deadline = Instant.now(clock).plus(Duration.ofMinutes(15));
~~~

Java 26 adds `Instant.plusSaturating(Duration)`, returning `Instant.MIN` or `Instant.MAX` when addition exceeds the representable range rather than throwing an out-of-bounds error. This is arithmetic overflow handling; it does not make the clock more accurate and does not guarantee monotonic timestamps.

## 13. Testing Abnormal Clock Scenarios

Do not test only with a normally advancing system clock. Test:

- Stalled clock: multiple reads yielding the same timestamp.
- Backward-stepping clock: a new timestamp smaller than the previous timestamp.
- Forward-jumping clock: a deadline appearing to expire sooner than expected.
- Multiple events in the same millisecond.
- Two nodes with different clock offsets.
- Crossing day, month, year, and daylight saving time boundaries.
- Negative UUIDv7 timestamps or timestamps exceeding the 48-bit range.
- Multiple UUIDv7s with the same timestamp.
- Sequence resets after process restart.

Example testing a backward clock with a custom `Clock`:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

final class ScriptedClock extends Clock {
    private final List<Instant> instants;
    private final ZoneId zone;
    private final AtomicInteger index = new AtomicInteger();

    ScriptedClock(List<Instant> instants) {
        this(instants, ZoneId.of("UTC"));
    }

    private ScriptedClock(List<Instant> instants, ZoneId zone) {
        if (instants.isEmpty()) {
            throw new IllegalArgumentException("At least one instant is required");
        }
        this.instants = List.copyOf(instants);
        this.zone = zone;
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return new ScriptedClock(instants, zone);
    }

    @Override
    public Instant instant() {
        int current = Math.min(index.getAndIncrement(), instants.size() - 1);
        return instants.get(current);
    }
}
~~~

Use this clock to verify code does not assume timestamps always increase:

~~~java
Clock scripted = new ScriptedClock(List.of(
        Instant.parse("2026-11-27T10:00:01Z"),
        Instant.parse("2026-11-27T10:00:00Z")
));

Instant first = Instant.now(scripted);
Instant second = Instant.now(scripted);

if (!second.isBefore(first)) {
    throw new AssertionError("Test clock did not move backward");
}
~~~

In unit tests, `Clock.fixed()` is usually sufficient. Custom clocks are useful when simulating multiple reads with advancing, stalled, or backward-stepping time.

## 14. Assumptions to Avoid

| False Assumption | Reality |
|---|---|
| `Instant` has nanoseconds, so `Instant.now()` is nanosecond-accurate. | The object stores nanoseconds; the system clock may have coarser resolution and accuracy is not guaranteed. |
| `currentTimeMillis()` always increases. | A wall clock can stall or step backward. |
| `nanoTime()` is a Unix timestamp. | Arbitrary origin within the JVM; only differences measure elapsed time. |
| `nanoTime()` having nanosecond precision means 1 ns resolution. | The Javadoc explicitly distinguishes precision from resolution. |
| A larger timestamp always means the event happened later. | Clock skew, adjustments, and concurrency can invert observed order. |
| UUIDv7 always increases on every `UUID.ofEpochMillis()` call. | Timestamp comes from the caller; the random tail creates no sequence within the same millisecond. |
| UUIDv7 from multiple machines creates a total order. | Node clocks can be skewed relative to each other. |
| UUIDv7 is a secret token. | Timestamp is public; an ID does not replace authorization mechanisms. |
| `UUID.timestamp()` reads a UUIDv7's timestamp. | That method is only for UUIDv1. |
| `Clock.tickMillis()` creates a more accurate clock. | It truncates values to milliseconds and may cache them. |
| NTP synchronization creates an absolute global clock. | Synchronization reduces skew, but error and latency remain. |

## 15. Practice Exercises

1. Record 10,000 consecutive `System.currentTimeMillis()` values; count duplicate values.
2. Record 10,000 `System.nanoTime()` values; observe step deltas without assuming each step is 1 ns.
3. Measure the duration of a code block with `nanoTime()` and compare with subtracting two `Instant`s.
4. Inject `Clock.systemUTC()` into a service and swap in `Clock.fixed()` in tests.
5. Use a custom clock returning backward-stepping times to test expiration and ordering logic.
6. Generate UUIDv7s via `UUID.ofEpochMillis(Instant.now().toEpochMilli())`; verify `version()` and `variant()`.
7. Generate multiple UUIDv7s within the same millisecond; confirm timestamps match while random-tail order does not represent creation order.
8. Read the UUIDv7 timestamp from the first 48 bits and compare against the input value.
9. Call `UUID.timestamp()` on a UUIDv7; observe `UnsupportedOperationException`.
10. Test negative timestamps and timestamps greater than `(1L << 48) - 1`; verify `IllegalArgumentException`.
11. Create two clocks simulating two nodes with different offsets; simulate an event occurring earlier yet receiving a larger timestamp.
12. Design an event record with `occurredAt`, `sequence`, and `id`; explain what kind of ordering each field addresses.
13. Compare UUIDv4 and UUIDv7 regarding sortability, time exposure, and intended use.
14. Measure an elapsed timeout with `nanoTime()` while shifting a test wall clock; verify the timeout does not depend on the wall clock.
15. Write selection rules for `Instant`, `ZonedDateTime`, `Clock`, `nanoTime`, and UUIDv7 for a real service.

Result recording table:

| Experiment | What to Observe | Conclusion |
|---|---|---|
| Rapid `currentTimeMillis()` loop | Duplicate timestamps | Milliseconds do not guarantee uniqueness. |
| Rapid `nanoTime()` loop | Actual step deltas | Precision differs from resolution. |
| Backward-stepping clock | `Instant` decreases | Wall clocks are not monotonic. |
| Two nodes with skewed clocks | Inverted timestamp order | No global total order exists. |
| UUIDv7 in same millisecond | Different random tails | Order within a tick is not guaranteed. |
| UUIDv7 with monotonic timestamps | Timestamp field increases | Caller is responsible for monotonicity. |
| Incrementing sequence | Allocation order within sequence scope | Use sequences when deterministic order is required. |

## 16. Pre-Design Checklist

- [ ] Identified whether event time, processing time, ingestion time, or elapsed duration is needed.
- [ ] Used `Instant` for timeline timestamps.
- [ ] Used `Clock`/`InstantSource` to inject time sources and enable testing.
- [ ] Used `System.nanoTime()` to measure elapsed time within the same JVM.
- [ ] Avoided comparing absolute `nanoTime()` across different JVMs or machines.
- [ ] Avoided inferring accuracy/resolution from the number of nanosecond digits in `Instant`.
- [ ] Accounted for wall clocks stalling or stepping backward.
- [ ] Avoided inferring causal order solely from timestamps.
- [ ] Used sequences, broker offsets, or logical clocks when deterministic order is required.
- [ ] Used JDK 26+ UUIDv7 when millisecond-resolution time-sortable IDs are needed.
- [ ] Avoided assuming `UUID.ofEpochMillis()` generates a monotonic sequence on its own.
- [ ] Evaluated clock skew and timestamp leakage when using UUIDv7.
- [ ] Avoided using UUIDs as secrets or access tokens.
- [ ] Tested backward clocks, stalled clocks, duplicate timestamps, and multiple nodes.

## Official References

- [JDK 26 Release Notes — UUIDv7 support](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [UUID API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/UUID.html)
- [UUID API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/UUID.html)
- [System API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html)
- [Instant API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Instant.html)
- [Clock API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html)
- [InstantSource API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/InstantSource.html)
- [RFC 9562: Universally Unique IDentifiers (UUIDs), Sections 5.7 and 6](https://www.rfc-editor.org/rfc/rfc9562.html)
