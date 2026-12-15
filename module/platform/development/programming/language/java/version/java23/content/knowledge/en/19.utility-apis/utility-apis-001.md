# `Instant.until(Instant)` Returns `Duration` Since Java 23

Java 23 adds the `Instant.until(Instant endExclusive)` overload to directly obtain the duration between two instants as a `Duration`. This method is exactly equivalent to `Duration.between(start, end)`, except the call places the interval calculation directly on the starting `Instant` and does not require specifying a `TemporalUnit`.

```java
Instant start = Instant.parse("2026-11-29T09:00:00Z");
Instant end = Instant.parse("2026-11-29T09:02:30.250Z");

Duration elapsed = start.until(end);
System.out.println(elapsed); // PT2M30.25S
```

`Duration` preserves nanosecond precision and can represent positive, negative, or zero intervals. The result is negative when `endExclusive` is before `start`; the result is zero when both `Instant` instances are equal.

## Status and Versions

This overload was added in Java 23 and continues to be available in current JDK releases:

| Version | Status |
|---|---|
| Java 8–22 | `Duration.between(...)` and `Instant.until(Temporal, TemporalUnit)` exist; no overload returning `Duration` directly |
| Java 23 | Added `Instant.until(Instant)` |
| Java 24–27 | API remains supported; not preview or incubator |

The Java SE 27 Javadoc lists `Since: 23`. `Instant` and `Duration` are in the `java.time` package, module `java.base`; neither `--enable-preview` nor additional modules are required to use them.

## Signature and Parameter Meaning

```java
public Duration until(Instant endExclusive)
```

- The target object (`this`) is the start instant.
- `endExclusive` is the end instant, and must not be `null`.
- The return value is the `Duration` from the start instant to the end instant.
- The original `Instant` is not modified; both `Instant` and `Duration` are immutable types.

The Javadoc confirms that the call:

```java
start.until(end)
```

is equivalent to:

```java
Duration.between(start, end)
```

The name `endExclusive` emphasizes that this is the exclusive end boundary of the interval. The method computes the length between two points on the timeline; it does not count calendar days inclusive of both the start and end dates.

## Distinguishing the Two `until()` Overloads

`Instant` has two overloads with the same name but different return types:

| Call | Return Type | Meaning |
|---|---|---|
| `start.until(end, ChronoUnit.SECONDS)` | `long` | Number of whole complete seconds between the two instants |
| `start.until(end)` | `Duration` | Full time interval, preserving the nanosecond part |

The overload accepting a `TemporalUnit` has existed since Java 8 via the `Temporal` interface. The overload accepting an `Instant` directly was added in Java 23 to return a `Duration` without choosing a unit.

Example:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant start = Instant.parse("2026-11-29T09:00:00Z");
Instant end = Instant.parse("2026-11-29T09:00:01.750Z");

Duration exact = start.until(end);
long wholeSeconds = start.until(end, ChronoUnit.SECONDS);

System.out.println(exact);       // PT1.75S
System.out.println(wholeSeconds); // 1
```

Choose the overload returning `Duration` when you need the exact time interval. Choose the overload with `TemporalUnit` when the business logic specifically needs a count of whole units, such as whole hours or whole days.

## Positive, Negative, and Zero Intervals

The sign of the `Duration` is determined by the order of the two instants:

| Relationship Between the Two Instants | Result | Check |
|---|---|---|
| `end` after `start` | Positive duration | `!duration.isNegative()` and `!duration.isZero()` |
| `end` equals `start` | `Duration.ZERO` | `duration.isZero()` |
| `end` before `start` | Negative duration | `duration.isNegative()` |

### Positive Duration

```java
Instant start = Instant.parse("2026-11-29T09:00:00Z");
Instant end = Instant.parse("2026-11-29T09:00:05.125Z");

Duration elapsed = start.until(end);

System.out.println(elapsed);              // PT5.125S
System.out.println(elapsed.isNegative()); // false
System.out.println(elapsed.isZero());     // false
```

### Zero Duration

```java
Instant point = Instant.parse("2026-11-29T09:00:00Z");

Duration elapsed = point.until(point);

System.out.println(elapsed);           // PT0S
System.out.println(elapsed.isZero());  // true
```

There is no need to manually check if two `Instant` values are equal before calling the method; the API returns `Duration.ZERO`.

### Negative Duration

```java
Instant later = Instant.parse("2026-11-29T09:00:05Z");
Instant earlier = Instant.parse("2026-11-29T09:00:02Z");

Duration elapsed = later.until(earlier);

System.out.println(elapsed);              // PT-3S
System.out.println(elapsed.isNegative()); // true
```

The method does not automatically swap the two instants to produce a positive result. If the business logic needs an unsigned magnitude, call `abs()` intentionally:

```java
Duration magnitude = later.until(earlier).abs();
```

For any two valid `Instant` instances, the distance always fits within the representable range of `Duration`, so calling `abs()` on the result of `until()` also avoids the `Duration.MIN` boundary case.

## Nanosecond Precision

`Instant` stores epoch seconds and nanoseconds-of-second. `Duration` also stores two parts: seconds as a `long` and nanoseconds as an `int` in the range `0` to `999_999_999`. `Instant.until(Instant)` preserves the nanosecond part and does not truncate or round to milliseconds or seconds.

```java
Instant start = Instant.parse("2026-11-29T09:00:00.100000000Z");
Instant end = Instant.parse("2026-11-29T09:00:01.123456789Z");

Duration elapsed = start.until(end);

System.out.println(elapsed);          // PT1.023456789S
System.out.println(elapsed.getSeconds()); // 1
System.out.println(elapsed.getNano());    // 23456789
```

`getSeconds()` and `getNano()` are two normalized storage components, not two independent conversions into different units. For a negative `Duration`, the nanosecond component is always non-negative. For example, an interval of `-1` nanosecond is stored with `seconds = -1` and `nanos = 999_999_999`:

```java
Instant start = Instant.parse("2026-11-29T09:00:00Z");
Duration negativeNano = start.until(start.minusNanos(1));

System.out.println(negativeNano.isNegative()); // true
System.out.println(negativeNano.getSeconds()); // -1
System.out.println(negativeNano.getNano());    // 999999999
```

When checking the sign, use `isNegative()` or `isZero()` instead of inspecting only `getSeconds()`. A negative `Duration` smaller than one second can have `getSeconds()` equal to `-1` and `getNano()` close to one billion.

## Comparison with `Duration.between()`

`Duration.between(start, end)` has existed since Java 8 and accepts two `Temporal` objects. Java 23 adds a specialized call on `Instant`:

```java
Duration a = start.until(end);
Duration b = Duration.between(start, end);

System.out.println(a.equals(b)); // true
```

| Criterion | `Instant.until(Instant)` | `Duration.between(Temporal, Temporal)` |
|---|---|---|
| Available since | Java 23 | Java 8 |
| Parameters | Two `Instant` values as receiver and argument | Two `Temporal` instances |
| Result | `Duration` | `Duration` |
| Semantics for `Instant` | Interval from `this` to `endExclusive` | Interval from `startInclusive` to `endExclusive` |
| Precision | Preserves nanoseconds | Preserves precision supported by the two temporals |
| Scope of use | When the start variable is already an `Instant` | When needing a general API for multiple temporal types |

Prefer `start.until(end)` when both values are `Instant` and you want to express "from this instant to that instant" directly. Use `Duration.between(start, end)` when writing a general-purpose utility or when inputs are other `Temporal` types such as `LocalTime`, `LocalDateTime`, or `ZonedDateTime`.

With `Duration.between()`, the type of the first argument determines how the calculation is performed; the second argument may be converted to the type of the first. If the two temporals do not support seconds or cannot provide nanosecond precision, the general method may throw an exception. `Instant.until(Instant)` constrains the input type directly in its signature, preventing accidental passing of another temporal type.

## Representation Limits and Overflow

### The Interval Between Any Two Valid Instants Fits in `Duration`

`Instant` supports a timeline from:

- `Instant.MIN`: `-1000000000-01-01T00:00:00Z`.
- `Instant.MAX`: `+1000000000-12-31T23:59:59.999999999Z`.

The maximum span between two instants is therefore approximately two billion years. `Duration` stores seconds as a `long`, which has a much larger range (approximately 292 billion years), plus the nanosecond component. Consequently, the difference between any two valid `Instant` values fits within the representable range of `Duration`.

Therefore, no overflow occurs simply from calling `Instant.MIN.until(Instant.MAX)` or the reverse. This is an important distinction from converting a `Duration` into a single integer representing total nanoseconds or milliseconds.

### Converting `Duration` to Milliseconds or Nanoseconds Can Overflow

`Duration.toMillis()` and `Duration.toNanos()` return a `long`. The range of `long` in milliseconds/nanoseconds is much smaller than the range of `Duration` stored in seconds:

| Conversion | Limit | Exception |
|---|---|---|
| `duration.getSeconds()` | Seconds as `long` | Does not overflow for valid `Duration` |
| `duration.toSeconds()` | Whole seconds as `long` | Does not overflow for valid `Duration` |
| `duration.toMillis()` | Total milliseconds as `long` | `ArithmeticException` if too large |
| `duration.toNanos()` | Total nanoseconds as `long` | `ArithmeticException` if too large |

For example, the distance between two instants can be valid as a `Duration` yet impossible to convert to a `long` nanosecond count:

```java
Duration veryLong = Instant.MIN.until(Instant.MAX);

System.out.println(veryLong.getSeconds());

try {
    long nanos = veryLong.toNanos();
    System.out.println(nanos);
} catch (ArithmeticException ex) {
    System.out.println("Duration is too large to represent as long nanoseconds");
}
```

Similarly, `toMillis()` can also throw `ArithmeticException` if total milliseconds exceed the `long` range. Do not manually multiply `getSeconds()` by `1_000_000_000L` or `1_000L` without overflow checks; use the conversion API and handle the exception appropriately.

### Null and Exceptions

`endExclusive` must not be `null`. Passing `null` throws `NullPointerException`. For two valid instants, this overload has no `TemporalUnit` constraints to check, and the Javadoc does not declare `DateTimeException` or `ArithmeticException` for computing the interval between them.

Exceptions usually occur in a later step when converting the `Duration` to a unit with a smaller range, or when using `Duration.between()` with a general `Temporal` that does not support the required fields.

## Practical Example: Measuring Request Processing Time

`Instant` is suitable for recording event timestamps on the timeline. You can use `until()` to compute the time from receiving a request to completing it:

```java
import java.time.Duration;
import java.time.Instant;

public class RequestTiming {
    public static void main(String[] args) {
        Instant receivedAt = Instant.now();

        handleRequest();

        Instant completedAt = Instant.now();
        Duration elapsed = receivedAt.until(completedAt);

        System.out.println("Request duration: " + elapsed);
        System.out.println("Milliseconds: " + elapsed.toMillis());
    }

    private static void handleRequest() {
        // Handle request
    }
}
```

For typical requests, `toMillis()` fits within the `long` range. However, if using `Duration` for arbitrarily long time spans, remember that unit conversions can overflow.

For execution timing that requires a *monotonic clock*, such as benchmarks or internal timeouts, use `System.nanoTime()` to measure the difference between two readings. `Instant.now()` uses a *wall clock* that can be adjusted; `Instant.until()` computes the interval between two timestamps, but it does not turn a wall clock into a monotonic clock.

## Distinguishing `Duration` from Calendar-Based Intervals

`Duration` measures time intervals based on seconds and nanoseconds. One day in `Duration` is always exactly 24 hours. It has no concept of a "calendar day" that is 23 or 25 hours long during daylight saving time transitions.

If you need to compute the actual elapsed time between two zoned date-times, convert them to `Instant` and call `until()`:

```java
Duration elapsed = startZonedDateTime.toInstant()
        .until(endZonedDateTime.toInstant());
```

If business requirements call for calendar days/months between two dates, use `LocalDate`, `Period`, or operations on `ZonedDateTime` as required. Do not substitute `Duration.ofDays(1)` for calendar calculations when a local day may not be exactly 24 hours long.

## Choosing the Right API

| Need | Suitable API |
|---|---|
| Compute `Duration` between two `Instant` values on Java 23+ | `start.until(end)` |
| Need a general API for two `Temporal` objects | `Duration.between(start, end)` |
| Need whole complete seconds | `start.until(end, ChronoUnit.SECONDS)` or `ChronoUnit.SECONDS.between(start, end)` |
| Need `long` milliseconds/nanoseconds | `toMillis()` / `toNanos()` and handle `ArithmeticException` |
| Need monotonic execution timing | `System.nanoTime()` |
| Need calendar day/month calculations | `Period`, `LocalDate`, `ZonedDateTime` |

## Compiling and Running

`Instant.until(Instant)` is a standard API since Java 23, not a preview feature. Compile with JDK 23 or later:

```bash
javac --release 23 InstantUntilDemo.java
java InstantUntilDemo
```

No `--enable-preview` flag or extra modules are needed. If a project must run on JDK 22 or earlier, use `Duration.between(start, end)` to achieve the same result.

## References

- [Instant — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Instant.html) — `until(Instant)` overload, negative result when end is before start, and `Since: 23`.
- [Duration — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Duration.html) — seconds/nanos range, negative values, `between()`, `toMillis()`, and `toNanos()`.
- [JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — notes the addition of `Instant.until(Instant)` in Java 23 and why it improves API discoverability.
