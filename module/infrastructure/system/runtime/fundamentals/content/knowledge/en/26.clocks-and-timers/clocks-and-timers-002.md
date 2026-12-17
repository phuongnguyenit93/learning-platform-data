# Timestamps, Durations, and Units of Measurement

Programs need to represent when something happened, measure how long an operation took, and calculate how much time remains before a deadline. These three quantities are related, but they cannot be used interchangeably:

- **Timestamp:** Represents a point in time within a defined clock domain and timescale.
- **Duration (interval):** Represents the length of time between two points in time or an amount of time to wait.
- **Time unit:** A convention used to express a quantity, such as seconds, milliseconds, microseconds, or nanoseconds.

A numeric timestamp does not by itself state how many seconds since which epoch it represents, whether it belongs to UTC or a monotonic clock, or how leap seconds are accounted for. A duration of 500 is meaningless without knowing whether the unit is milliseconds or seconds. Even two timestamps with the same numeric format cannot automatically be subtracted from each other if they belong to different clock domains.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding Language-Agnostic Runtime Concepts**. "Runtime" here means the runtime of programs and software in general, not specific to a particular language. The principles apply to operating systems, runtimes, databases, logs, network protocols, devices, and distributed systems; specific APIs and formats depend on the platform.

## 1. Three Time Quantities to Distinguish

A system typically handles at least three kinds of temporal data:

| Quantity | Meaning | Example |
| --- | --- | --- |
| Timestamp | A point in time on a timeline | 2026-12-03T10:30:00Z |
| Duration | Length of time | 250 ms |
| Time unit | Unit used to express duration or timestamp resolution | ns, µs, ms, s |

For example, a request is received at timestamp A and completes at timestamp B. Processing time is the duration `B - A`, provided A and B belong to the same appropriate clock domain. When logging, a system may record both a UTC timestamp for calendar correlation and a monotonic duration for latency measurement.

~~~mermaid
flowchart TD
    A["Start timestamp"]
    B["End timestamp"]
    A --> D["Difference between two instants"]
    B --> D
    D --> E["Duration"]
    E --> U["Expressed in ns / µs / ms / s"]
~~~

Do not store a duration as a timestamp, or use an absolute timestamp as a timeout without specifying its clock domain.

## 2. What Is a Timestamp?

A timestamp is a value representing a point in time according to a temporal convention. A timestamp usually needs at least the following information to be interpreted correctly:

- **Time scale:** UTC, Unix/POSIX time, monotonic time, or a custom scale.
- **Epoch/origin:** The reference point from which the value is counted.
- **Unit:** Seconds, milliseconds, microseconds, nanoseconds, or ticks.
- **Clock domain:** The clock source that produced the value.
- **Timezone/offset:** Required when presenting civil time; UTC timestamps commonly use the `Z` suffix.
- **Precision/uncertainty:** Level of granularity and error bounds if required by the domain.

Storing only a bare number like `1796293800` without a schema or contract invites confusion: that number could be Unix seconds, truncated milliseconds, a monotonic counter, or an ID.

## 3. Epoch and Unix Timestamps

An **epoch** is the origin point used to compute timestamps. A common convention is the Unix epoch: `1970-01-01T00:00:00Z`.

Unix timestamps are commonly expressed as the number of seconds since the epoch, optionally with a fractional part for sub-second precision. Many APIs also use milliseconds or nanoseconds instead of seconds.

Illustrative examples:

~~~text
Unix seconds:      1796293800
Unix milliseconds: 1796293800123
Unix microseconds: 1796293800123456
Unix nanoseconds:  1796293800123456789
~~~

The values above represent the same kind of quantity in different units, not directly interchangeable timestamps. Before parsing or transmitting data, you must know the exact unit.

An epoch does not have to be the Unix epoch. A device, media stream, or monotonic clock may use its own origin. Never apply Unix conversions to timestamps belonging to a different epoch.

## 4. Absolute Timestamps and Monotonic Timestamps

Absolute timestamps usually represent calendar points in time that can be converted to UTC or local time. They are suitable for audits, logs, schedules, and business event times.

Monotonic timestamps represent positions on an axis that only moves forward under the clock's contract. They are suitable for computing elapsed time and deadlines within the same domain, but usually carry no civil date/time meaning.

| Criterion | Wall-clock timestamp | Monotonic timestamp |
| --- | --- | --- |
| Purpose | Calendar point in time | Measuring intervals, deadlines |
| Epoch | Usually a standardized epoch | Usually an internal/boot origin |
| Can the time be adjusted? | May step or slew | Typically does not go backward due to wall-clock steps |
| Used for displaying date/time? | Yes, after timezone formatting | No |
| Comparable across hosts? | Can be correlated, subject to clock offset | Not directly |
| Stored as business event time? | Usually suitable | Usually not |

An API named `timestamp` is not guaranteed to be a wall clock. Always read the documentation to identify the clock source and domain.

## 5. What Is a Duration?

A duration represents a length of time, not a calendar date/time. A duration may be a measured result or a configured value.

Examples:

- A request took 85 ms.
- Retry after 2 s.
- Cache has a 10-minute TTL.
- A job is allowed to run for at most 30 s.
- A periodic interval is 24 hours.

Durations can generally be added, subtracted, multiplied by a factor, or compared if they share the same unit and semantics. When adding a duration to a timestamp, establish the clock domain and the meaning of the result.

A duration does not have to be positive: subtracting two timestamps in reverse order can yield a negative value. Some timeout APIs only accept non-negative durations; check and handle cases where a deadline has already passed.

## 6. Duration and the Interval Between Two Timestamps

If A and B are obtained from the same monotonic clock domain, the duration can be computed as:

~~~text
elapsed = B - A
~~~

Example:

~~~text
start = 12.400 s
finish = 12.675 s
elapsed = 0.275 s = 275 ms
~~~

If A and B are wall-clock timestamps, subtraction can be affected if the system clock is adjusted during measurement. For latency measurements, capture both readings using a monotonic clock.

Do not subtract timestamps from two different machines just because both are recorded in UTC. Clock offset, drift, and network delay can make the result inaccurate or even negative.

## 7. Common Time Units

| Unit | Common Symbol | Relationship |
| --- | --- | --- |
| Second | s | Common base unit in APIs |
| Millisecond | ms | 1 ms = 10⁻³ s |
| Microsecond | µs or us | 1 µs = 10⁻⁶ s |
| Nanosecond | ns | 1 ns = 10⁻⁹ s |
| Minute | min | 60 s |
| Hour | h | 3,600 s |
| Day | d | 86,400 s in fixed-duration arithmetic |

Be careful with symbols: the letter `m` may be interpreted as meter or minute depending on context; `ms` is millisecond, not microsecond. Some systems use `us` because the `µ` character is inconvenient to type.

A calendar day is not always exactly 86,400 seconds in local time due to DST or calendar changes. The value 86,400 seconds is appropriate when referring to a fixed SI-like day duration by application convention, not "tomorrow at the same local time" across all timezones.

## 8. Unit Conversion

When converting units, use the exact conversion factor:

- Seconds to milliseconds: multiply by 1,000.
- Milliseconds to seconds: divide by 1,000.
- Seconds to microseconds: multiply by 1,000,000.
- Seconds to nanoseconds: multiply by 1,000,000,000.
- Nanoseconds to milliseconds: divide by 1,000,000.

~~~text
duration_ms = duration_s * 1000
duration_us = duration_s * 1000000
duration_ns = duration_s * 1000000000

duration_s = duration_ms / 1000
~~~

Unit conversion only changes the representation of the same amount of time. It does not make the clock more accurate, nor does it create additional real resolution.

Variable names should include unit suffixes, such as `timeout_ms`, `elapsed_ns`, or `retry_delay_s`, instead of ambiguous names like `timeout` or `value` when the unit is unclear.

## 9. Resolution, Accuracy, and Error

Properties that are frequently confused:

- **Resolution:** The smallest step a clock/API can represent or observe.
- **Precision:** Repeatability and dispersion of measurements.
- **Accuracy:** Closeness to the true reference value.
- **Uncertainty:** The error margin of a measurement.
- **Granularity:** The step size that a timer or scheduler actually processes.
- **Jitter:** Variation in measurement or callback timing.
- **Latency:** Delay from the target time until work actually executes.

An API returning nanosecond timestamps only indicates that the format can represent nanoseconds. The clock source may update less frequently; the scheduler may wake tasks late; the clock may be offset from UTC.

For example, a timer may have 1 ms granularity, yet the callback runs 4 ms late under heavy load. Logging to nanoseconds does not make the callback less late.

## 10. Integer Timestamps and Floating-Point Timestamps

Timestamps can be represented as integers or floating-point numbers.

**Integer representation** typically stores the number of ticks since an epoch or whole seconds plus a sub-second integer field. Its advantages are clear unit arithmetic and no binary floating-point representation error for decimal fractions. Range limits and overflow must be managed.

**Floating-point representation** is convenient for scientific calculations or APIs using fractional seconds. However, relative precision is limited; when timestamp values grow large, the gap between consecutive representable numbers increases. Microsecond or nanosecond precision can be lost during conversion.

For instance, a floating-point number can represent tiny durations well near 0, but cannot preserve every single nanosecond when added to a large timestamp measured from an epoch. Never assume a `double` preserves exact nanoseconds at arbitrary timestamps.

## 11. Overflow and Representation Range

Storing nanoseconds since the Unix epoch in a 32-bit integer overflows very quickly. Even 64-bit integers have limits; signedness and units must be verified.

Common bugs include:

- Multiplying seconds by 1,000,000,000 before widening the integer type, causing overflow in the narrower type.
- Adding a duration to a timestamp and exceeding the integer range.
- Subtracting two unsigned timestamps in reverse order and getting a huge number.
- Converting nanoseconds to milliseconds with incorrect rounding.
- Storing epoch milliseconds in a field interpreted as seconds.
- Using negative numbers for pre-epoch timestamps when the parser does not support them.

Check value ranges, use sufficiently wide numeric types, and perform conversions in a safe order. For external inputs, validate ranges before adding, multiplying, or allocating based on a duration.

## 12. Rounding, Truncation, and Quantization

Unit conversions can leave a remainder. For example, 1,234,567 microseconds converted to milliseconds is 1,234.567 ms. When storing integer milliseconds, the system must decide whether to round or truncate.

Common strategies:

- **Truncation:** Drops the fractional part toward zero or per data-type semantics.
- **Floor:** Rounds down.
- **Ceiling:** Rounds up.
- **Round to nearest:** Rounds to the closest value, with a tie-breaking rule for exact midpoints.
- **Quantization:** Maps continuous values onto discrete levels.

For timeouts, rounding down can shorten the wait below what was requested; rounding up can wait longer. For billing or SLAs, clear business rules are required. For timestamps, truncation can make distinct events appear to happen at the same instant.

Avoid converting back and forth across multiple units repeatedly, as rounding error can accumulate.

## 13. UTC, Timezone, and Offset

UTC is the standard timescale for representing absolute instants. A timezone is the rule set for converting between UTC and civil time at a location; an offset is merely the difference at a specific instant.

Examples:

- `2026-12-03T10:00:00Z` is a UTC timestamp.
- `2026-12-03T17:00:00+07:00` represents the same instant at offset `+07:00`.
- `Asia/Ho_Chi_Minh` is a timezone identifier containing historical and current rules.

A fixed offset cannot replace a timezone database in regions with DST or changing political rules. If business logic requires "09:00 local time every day," store the timezone identifier and calendar rules, not just the current offset.

## 14. Timestamp Formats for Data Exchange

When exchanging timestamps between services, use a format with an explicit contract:

- Text formats such as ISO 8601/RFC 3339 with explicit timezone/offset.
- Integer epoch seconds/milliseconds/microseconds/nanoseconds with field names indicating the unit.
- Structures containing separate whole seconds and fractional nanoseconds.
- Protocol timestamp types with defined epochs and ranges.

Text examples:

~~~text
2026-12-03T10:30:45.123Z
2026-12-03T17:30:45.123+07:00
~~~

Example structure separating whole and fractional parts:

~~~text
seconds = 1796293845
nanoseconds = 123000000
~~~

Do not send numeric timestamps without specifying the unit. Nor should you parse a date/time string lacking a timezone and silently assume UTC or local time unless the contract explicitly specifies it.

## 15. Pre-Epoch Timestamps and Negative Values

Some systems must represent instants prior to the Unix epoch. In such cases, timestamps may be negative, or represented by a seconds/nanoseconds structure with its own normalization rules.

Pay close attention to how the fractional part of a negative timestamp is represented. For example, -0.5 seconds may be represented as a floating-point number, or as integer seconds plus nanoseconds under a canonical convention. Two representations may look different while describing the same instant.

When parsing or serializing, follow the protocol's exact semantics and test boundary values. Do not split whole and fractional parts using integer division if the language or numeric type truncates toward zero instead of flooring.

## 16. Calendar Durations and Fixed Durations

A fixed duration measures an exact amount of time, such as 3,600 seconds. A calendar period describes a calendar unit such as one month or one year, whose length varies.

| Expression | Type | Interpretation |
| --- | --- | --- |
| 90 seconds | Fixed duration | 90 seconds |
| 24 hours | Fixed duration | 86,400 seconds by convention |
| 1 calendar day | Calendar period | Next day according to calendar/timezone |
| 1 month | Calendar period | Next month according to calendar rules |
| 1 year | Calendar period | Next year according to calendar rules |

If something must expire after exactly 30 × 24 hours of elapsed time, a fixed duration of 30 × 24 hours works. If it must expire at the same local time one month later, calendar arithmetic and the timezone must be used.

Do not add a fixed number of seconds as a substitute for month/year calculations.

## 17. Measuring Intervals with a Monotonic Clock

When measuring latency or processing time, take two readings from the same monotonic clock:

~~~text
start = monotonic_now()
perform_work()
finish = monotonic_now()

elapsed = finish - start
~~~

A monotonic clock avoids errors when the wall clock is stepped forward or backward during measurement. However, verify whether the clock counts suspend intervals and ensure both readings belong to the same domain.

For benchmarks, record durations rather than only recording two wall timestamps. Durations are easier to compare within the same environment, while UTC timestamps place measurements in operational context.

## 18. Deadlines and Timeouts Are Durations Bound to a Clock Domain

A 5-second timeout usually means "wait no longer than 5 seconds from the start." A stable way to manage this is to convert the duration into a deadline on a monotonic clock:

~~~text
deadline = monotonic_now() + 5 seconds

while not complete:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        timeout()
        break
    wait(remaining)
~~~

If every layer in a pipeline resets a fresh 5-second timeout, total time can exceed 5 seconds. Instead, propagate the deadline or remaining budget so DNS, connect, pool wait, request execution, and retries all obey the overall limit.

An absolute wall-clock deadline such as "expires at 17:00 UTC" has a different meaning. When enforcing it, convert to an appropriate wait mechanism and define what happens if the wall clock is adjusted.

## 19. Timers and Actual Callback Execution Time

A timer typically asks the runtime/OS to wake a task at or after a deadline. When the callback actually runs may be later due to the scheduler, event loop, CPU load, power management, or timer coalescing.

Distinguish among:

- **Requested deadline:** The time requested by the application.
- **Timer expiration:** The time the timer becomes due.
- **Wake-up time:** When the thread/task is awakened.
- **Callback start:** When the handler starts executing.
- **Completion time:** When the handler finishes.

Differences between these points create timer latency and scheduling jitter. High timer resolution does not guarantee on-time callback execution.

## 20. Fixed-Rate, Fixed-Delay, and Missed Ticks

Periodic timers can use two scheduling modes:

- **Fixed-rate:** Runs are anchored to a periodic timeline.
- **Fixed-delay:** The next run is scheduled after the previous execution completes plus a delay.

~~~mermaid
sequenceDiagram
    participant T as Timer
    participant W as Worker
    T->>W: Tick 1
    W->>W: Process for 700 ms
    T->>W: Tick 2 (fixed-rate)
    Note over T,W: May be late, overlap, or catch up
    W->>W: Complete
    W->>T: Fixed-delay: start delay after completion
    T->>W: Next tick after delay
~~~

If a handler takes longer than the period, the system needs a missed-tick policy: skip ticks, catch up, coalesce ticks, or run once and resume schedule. Never assume the callback executes once for every elapsed period.

## 21. Clock Synchronization and Timestamps Across Machines

Each machine has its own oscillator and clock domain. NTP or PTP can reduce offset, but cannot make timestamps on every host identical.

When comparing timestamps across hosts, consider:

- Clock offset and frequency drift.
- Network delay and asymmetry.
- Time of last synchronization.
- Estimated error or uncertainty.
- VM pause/migration and host time synchronization.
- Clock source and timescale.

If causal ordering is required, use sequence numbers, versions, or logical clocks. Physical timestamps assist with observing time, but do not by themselves prove which event occurred before another in a distributed system.

## 22. Timestamps in Logs, Databases, and Telemetry

An operational record often needs multiple timestamp fields with distinct meanings:

- Event timestamp: Occurrence time on the wall clock.
- Ingest timestamp: Time the system received the record.
- Process start/end or duration: Processing time.
- Commit timestamp: Time the result was confirmed.
- Sequence/offset: Ordered position within a log or partition.

Do not overload a single timestamp field with every meaning. If an event arrives late, the ingest timestamp can be later than the event timestamp; that is not necessarily an error.

Databases may store timestamps at different precisions across engines, column types, and drivers. A system writing nanoseconds and reading back microseconds can lose fractional digits. Establish end-to-end precision and avoid comparing quantized data as if original precision remained intact.

## 23. Choosing Data Types and Schemas

When designing schemas, make units and value domains explicit:

~~~text
event_time_utc: timestamp with explicit timezone semantics
elapsed_ns: signed 64-bit integer, nanoseconds
timeout_ms: non-negative integer, milliseconds
deadline_monotonic: process/boot-local monotonic value
clock_domain: identifier for source/domain
uncertainty_ns: estimated uncertainty, if available
~~~

This is an illustrative schema description, not a mandatory standard. Choose types suited to your database, protocol, and runtime.

Recommended rules:

- Field names should reflect the unit.
- Timestamps should have an explicit epoch/timescale.
- Durations must not be mixed with absolute timestamps.
- Define rounding and precision during serialization.
- Check for overflow and range limits.
- Do not transmit monotonic timestamps across hosts/reboots as absolute instants.
- When cross-host comparison is needed, record the source and uncertainty.

## 24. Diagnosing Timestamp and Duration Bugs

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Timestamp off by orders of magnitude | Confusing seconds with milliseconds | API unit, field name, parser |
| Negative duration | Wall clock stepped or subtracted in wrong order | Clock source, domain, start/end |
| Abnormally large duration | Mixing timestamps from different domains/hosts | Epoch, monotonic domain, conversion |
| Loss of microsecond precision | Lower database/serialization precision | Column type, driver, rounding |
| Large value jumps | Integer overflow or signed/unsigned conversion | Numeric type, multiplication, range |
| Events shown on wrong date | Unclear timezone/offset | UTC, timezone identifier, parser |
| Schedules shift around DST | Confusing calendar period with duration | Timezone rules, scheduling semantics |
| Unstable benchmarks | Clock resolution/jitter or scheduler noise | Monotonic source, histogram, CPU load |
| Timeouts exceed total budget | Resetting timeout at each layer | Deadline propagation, retry budget |
| Hosts log timestamps out of order | Clock offset/drift | NTP/PTP state, sequence/logical clock |

When debugging, log the raw value, unit, clock domain, converted format, and API source. Logging only the final formatted date string is rarely enough to locate a conversion bug.

## 25. Common Design Mistakes

- Storing epoch milliseconds in a field consumers interpret as seconds.
- Using wall-clock timestamps to measure latency.
- Using monotonic timestamps as long-lived business data.
- Using floats for high-precision timestamps without assessing precision loss.
- Multiplying integers before widening to a larger type, causing overflow.
- Converting through multiple units and rounding multiple times.
- Adding 24 hours to compute the next calendar day in a timezone.
- Comparing timestamps from two hosts as if clocks were perfectly synchronized.
- Resetting timeouts at every layer instead of propagating a total deadline.
- Dropping timezone/offset when serializing civil time.
- Using ambiguous units in field names or APIs.
- Treating nanosecond resolution as nanosecond accuracy.

## 26. Process for Designing Time Representation

1. Identify whether the value is a timestamp, duration, calendar period, or CPU time.
2. Choose the appropriate clock domain and timescale.
3. Choose an explicit epoch and representation unit.
4. Choose integer or floating-point based on required precision and range.
5. Define rounding, overflow, and negative-value handling.
6. For civil time, store the timezone identifier and calendar rules.
7. For durations/deadlines, use a monotonic clock within the same domain.
8. Establish end-to-end precision across APIs, serialization, and databases.
9. Across multiple hosts, track clock synchronization and uncertainty.
10. If ordering is required, add sequence/version/logical metadata.
11. Test boundary values, DST, leap-second policy, and pre-epoch timestamps.
12. Observe raw timestamps, converted values, and durations in production.

### 26.1. Sample Time Contract Record

~~~text
Field:
Meaning: timestamp | duration | calendar period
Clock domain:
Time scale / epoch:
Unit:
Signed or unsigned:
Range:
Precision:
Rounding policy:
Timezone semantics:
Overflow behavior:
Serialization format:
Comparison rules:
~~~

This contract aligns producers and consumers on the exact meaning of a value, preventing errors caused by sharing a numeric type with different units or epochs.

## 27. Misconceptions to Avoid

**"Timestamps and durations are both just time numbers."** No. A timestamp identifies a point in time; a duration is the length between two instants or a waiting interval.

**"Numeric timestamps are always Unix seconds."** No. They may be milliseconds, microseconds, nanoseconds, or from another clock domain.

**"Converting to nanoseconds makes measurements more accurate."** No. It only changes the unit of representation; the underlying clock may lack matching resolution or accuracy.

**"Two UTC timestamps can always be subtracted accurately."** No. They must share the same timescale and account for error/synchronization; offsets can exist between two hosts.

**"Monotonic timestamps can be stored as calendar times."** No. Monotonic epochs usually lack civil meaning and can change after a reboot.

**"1 day always equals the next calendar day."** No. A 24-hour duration differs from a calendar day in timezones with DST or calendar changes.

**"Floats always preserve nanoseconds."** No. Floating-point relative precision degrades as timestamp values become large.

**"Timer expiration means the callback runs immediately."** No. The scheduler and system load introduce callback latency.

**"NTP/PTP establishes a total order of events."** No. Clock synchronization reduces physical time error; sequence/logical clocks represent ordering by contract.

**"Equal timeouts at each layer preserve the total deadline."** No. Each layer can consume extra time; propagate the deadline or remaining budget.

## 28. Key Takeaways

**Timestamp** answers "at what point in time?". **Duration** answers "how long?". **Unit** answers "in what unit is the value measured?". To interpret a time value properly, you must know its clock domain, epoch/timescale, unit, precision, and conversion rules.

Remember:

1. **Separate timestamps from durations:** Do not use a generic numeric type without a contract.
2. **Make units explicit:** Seconds, milliseconds, microseconds, and nanoseconds differ by large factors.
3. **Know the epoch and clock domain:** Unix wall time, monotonic time, and CPU time are not interchangeable.
4. **Measure durations with a monotonic clock:** Avoid errors from wall-clock adjustments.
5. **Distinguish precision from accuracy:** More digits do not prove the clock is accurate.
6. **Control conversions:** Rounding, truncation, overflow, and floating-point precision can alter results.
7. **Separate calendar time from elapsed time:** Timezones, DST, and months/years require calendar arithmetic.
8. **Specify clear schemas:** UTC timestamps, durations with units, domain-bound deadlines, and sequences when ordering is needed.

A system with reliable time representation makes clear whether a value describes an instant or an interval, which clock it belongs to, and which unit it uses. When that contract is consistent from the runtime through logs, databases, and network protocols, programs can measure, compare, store, and schedule without confusing temporal quantities, independent of programming language.
