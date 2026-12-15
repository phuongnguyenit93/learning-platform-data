# `Duration.MIN`, `Duration.MAX`, and Boundary Values

Java 26 adds two constants, `Duration.MIN` and `Duration.MAX`, to represent the exact two ends of the value range supported by `java.time.Duration`. They are useful when writing algorithms that need minimum/maximum initial values, testing overflow, and handling very large time intervals. However, `Duration` remains a finite time value; `MIN` and `MAX` do not mean negative infinity, positive infinity, or "unlimited time."

`Duration.MIN` and `Duration.MAX` are official APIs starting in JDK 26 (`Since: 26`), not preview or incubator features. JDK 25 and earlier only have `Duration.ZERO`; if source compatibility with older JDKs is needed, the two boundary values can be constructed using the `ofSeconds` factories that have existed since Java 8.

## Learning Objectives

After this lesson, you will be able to:

- Describe the seconds and nanoseconds structure of `Duration` and how negative values are normalized.
- Identify the exact values of `Duration.MIN` and `Duration.MAX`.
- Explain why the `Duration` range is asymmetric and why `abs()` of `MIN` can overflow.
- Predict which addition, subtraction, multiplication, unit conversion, and transformation operations can throw `ArithmeticException`.
- Write tests for near-boundary values and verify overflow cases.
- Distinguish the bounds of `Duration` from the bounds of `Instant`.
- Use `Instant.plusSaturating(Duration)` when business logic wants results clamped to `Instant.MIN` or `Instant.MAX`.
- Choose how to represent sentinels and timeouts without confusing a finite value with infinity.

## 1. How Does `Duration` Store Time?

`Duration` represents an amount of time in seconds and nanoseconds. It is a directed value: it can be positive, zero, or negative. The class is immutable and thread-safe; two objects with the same value are considered equivalent. Because it is a value-based class, do not use a `Duration` instance as a monitor for `synchronized`.

In terms of representation, a `Duration` consists of two parts:

- `seconds`: type `long`.
- `nanos`: type `int`, always in the range from `0` to `999_999_999`.

The total duration equals the seconds field plus the nanosecond adjustment. The nanosecond part is always non-negative, even when the total duration is negative. For example:

```java
Duration negativeOneNano = Duration.ofNanos(-1);

System.out.println(negativeOneNano.getSeconds()); // -1
System.out.println(negativeOneNano.getNano());    // 999999999
```

The value above is equivalent to `-1 second + 999_999_999 nanoseconds`, i.e., `-1 nanosecond`. Do not read `getNano()` and conclude that this duration is positive. The sign of the total value must be determined from the entire seconds/nanos pair; use `isNegative()`, `isZero()`, and `isPositive()` when classifying.

`Duration` is also not `Period`. `Duration.ofDays(1)` is always equivalent to exactly 24 hours (86,400 seconds), not "one calendar day" which could be 23 or 25 hours due to daylight saving time transitions. For months, years, and calendar units, use appropriate date-based types such as `Period` or operations on `ZonedDateTime`.

## 2. The Two Ends of the Value Range in Java 26

Java 26 adds:

```java
import java.time.Duration;

Duration min = Duration.MIN;
Duration max = Duration.MAX;
Duration zero = Duration.ZERO;
```

Exact values:

| Constant | `getSeconds()` | `getNano()` | Meaning |
|---|---:|---:|---|
| `Duration.MIN` | `Long.MIN_VALUE` | `0` | Smallest, most negative Duration |
| `Duration.ZERO` | `0` | `0` | Zero duration |
| `Duration.MAX` | `Long.MAX_VALUE` | `999_999_999` | Largest, most positive Duration |

This can be verified in code:

```java
System.out.println(Duration.MIN.getSeconds() == Long.MIN_VALUE); // true
System.out.println(Duration.MIN.getNano() == 0);                  // true

System.out.println(Duration.MAX.getSeconds() == Long.MAX_VALUE); // true
System.out.println(Duration.MAX.getNano() == 999_999_999);       // true
```

The range is not symmetric around zero. The smallest seconds part is `-2^63`, while the largest seconds part is `2^63 - 1` plus an additional `999_999_999` nanoseconds. Therefore, no positive value exists with the same magnitude as `Duration.MIN`.

These two constants are designed for use as boundary values or sentinels in algorithms and tests. The API notes caution when performing arithmetic with them due to the high risk of `ArithmeticException` or `DateTimeException`.

## 3. Recreating Boundary Values Using Factories

`Duration.ofSeconds(long)` and `Duration.ofSeconds(long, long)` have existed since Java 8. Thus, on JDK 25 and earlier, the two ends of the range can be represented as follows:

```java
static final Duration MIN_SUPPORTED_DURATION =
        Duration.ofSeconds(Long.MIN_VALUE);

static final Duration MAX_SUPPORTED_DURATION =
        Duration.ofSeconds(Long.MAX_VALUE, 999_999_999);
```

On JDK 26 and later, use `Duration.MIN` and `Duration.MAX` directly to express intent clearly. If a library must compile with `--release 25`, do not reference the two new fields because they do not yet exist in the Java 25 API.

The two-argument factory normalizes `nanoAdjustment` into `0..999_999_999`, adjusting the seconds part accordingly. For example:

```java
Duration a = Duration.ofSeconds(3, 1);
Duration b = Duration.ofSeconds(4, -999_999_999);
Duration c = Duration.ofSeconds(2, 1_000_000_001);

System.out.println(a.equals(b)); // true
System.out.println(a.equals(c)); // true
```

Normalization can push the seconds part outside `long`. If the adjustment causes the value to exceed the `Duration` range, the factory throws `ArithmeticException`. For example, creating one nanosecond less than `MIN` or greater than `MAX` will fail rather than wrap around.

## 4. Why Does `abs(Duration.MIN)` Overflow?

For 64-bit signed integers:

- `Long.MIN_VALUE = -9_223_372_036_854_775_808`.
- `Long.MAX_VALUE =  9_223_372_036_854_775_807`.

There is no positive `long` corresponding to the absolute value of `Long.MIN_VALUE`. `Duration` adds nanoseconds, but that part cannot compensate for a full second beyond the storage range. Thus:

```java
Duration.MIN.negated(); // ArithmeticException
Duration.MIN.abs();     // ArithmeticException
```

Meanwhile, many operations near the boundaries remain valid:

```java
Duration justAboveMin = Duration.MIN.plusNanos(1);
Duration justBelowMax = Duration.MAX.minusNanos(1);

System.out.println(justAboveMin.getSeconds() == Long.MIN_VALUE); // true
System.out.println(justAboveMin.getNano() == 1);                  // true

System.out.println(justBelowMax.getSeconds() == Long.MAX_VALUE); // true
System.out.println(justBelowMax.getNano() == 999_999_998);       // true
```

Another useful boundary relationship:

```java
Duration result = Duration.MIN.plus(Duration.MAX);
System.out.println(result.equals(Duration.ofNanos(-1))); // true
```

The sum of the two ends of the range is `-1 nanosecond`, because the seconds part `Long.MIN_VALUE + Long.MAX_VALUE` equals `-1`, plus `999_999_999` nanoseconds yields `-0.000000001` seconds. This addition is valid and shows how the two-part representation behaves in the boundary region.

## 5. Operations That Can Exceed the `Duration` Range

`Duration` is immutable; operations return a new instance. If the result cannot be represented by `long seconds` and `0..999_999_999 nanos`, arithmetic operations throw `ArithmeticException` instead of wrapping around like standard `long` addition.

| Expression | Result |
|---|---|
| `Duration.MIN.plusNanos(1)` | Succeeds; one nanosecond greater than MIN |
| `Duration.MIN.minusNanos(1)` | `ArithmeticException` |
| `Duration.MAX.minusNanos(1)` | Succeeds; one nanosecond less than MAX |
| `Duration.MAX.plusNanos(1)` | `ArithmeticException` |
| `Duration.MIN.negated()` | `ArithmeticException` |
| `Duration.MIN.abs()` | `ArithmeticException` |
| `Duration.MAX.plus(Duration.ofSeconds(1))` | `ArithmeticException` |
| `Duration.MIN.minus(Duration.ofSeconds(1))` | `ArithmeticException` |
| `Duration.MAX.multipliedBy(2)` | `ArithmeticException` |

Example of intentional overflow handling:

```java
static Duration addOrReject(Duration current, Duration increment) {
    try {
        return current.plus(increment);
    } catch (ArithmeticException overflow) {
        throw new IllegalArgumentException(
                "Total duration exceeds Duration range", overflow);
    }
}
```

Only catch `ArithmeticException` when there is a specific business policy. Do not automatically replace overflow with `Duration.MAX` or `Duration.MIN` if the business domain does not define such saturation; silently clamping can make deadlines, retention periods, or billing durations incorrect.

Factories can also overflow before a duration is created. For example, `Duration.ofDays(long)` multiplies the number of days by 86,400 seconds; an overly large input throws `ArithmeticException`. Do not assume a `long` parameter can always be converted to every time unit.

## 6. Converting to Milliseconds and Nanoseconds

`Duration` can store a time span much larger than the representable range of a `long` in nanoseconds. Therefore, a valid `Duration` cannot necessarily be converted into a total number of nanoseconds or milliseconds of type `long`.

```java
Duration small = Duration.ofSeconds(2);

long millis = small.toMillis(); // 2000
long nanos = small.toNanos();   // 2_000_000_000
```

However, for boundary values:

```java
Duration.MAX.toNanos(); // ArithmeticException
Duration.MIN.toNanos(); // ArithmeticException
Duration.MAX.toMillis(); // ArithmeticException
Duration.MIN.toMillis(); // ArithmeticException
```

The reason is that the total nanoseconds or milliseconds exceed `Long.MAX_VALUE` or fall below `Long.MIN_VALUE`. `toMillis()` also drops sub-millisecond precision if the value still fits in the representable range; it does not round up. `toNanos()` and `toMillis()` throw `ArithmeticException` if the total does not fit in a `long`.

If you need to display or compute with extremely large values, keep them as `Duration`, or use the `getSeconds()`/`getNano()` pair or `BigInteger` for aggregate calculations. Do not force them into `long nanos` expecting lossless results.

Conversions to larger units such as `toDays()`, `toHours()`, `toMinutes()`, and `toSeconds()` divide the seconds part by the corresponding unit, making them more suitable when reading whole units near boundary values. They return the integer number of units, dropping smaller fractional parts.

## 7. A Valid `Duration` Does Not Mean It Can Be Added to Every `Instant`

The range of `Instant` differs from the range of `Duration`. An extremely large `Duration` can be completely valid, yet adding it to a point in time can exceed `Instant.MIN` or `Instant.MAX`.

Normally:

```java
Instant deadline = Instant.now().plus(timeout);
```

`Instant.plus(Duration)` throws `DateTimeException` if the result exceeds the `Instant` range; the calculation can also throw `ArithmeticException` on arithmetic overflow.

Java 26 adds `Instant.plusSaturating(Duration)`. This method uses saturated arithmetic:

- If the result is earlier than `Instant.MIN`, return `Instant.MIN`.
- If the result is later than `Instant.MAX`, return `Instant.MAX`.
- If the result is within range, return the normal addition result.

```java
import java.time.Duration;
import java.time.Instant;

Instant fromEpochWithHugePositive =
        Instant.EPOCH.plusSaturating(Duration.MAX);

Instant fromEpochWithHugeNegative =
        Instant.EPOCH.plusSaturating(Duration.MIN);

System.out.println(fromEpochWithHugePositive.equals(Instant.MAX)); // true
System.out.println(fromEpochWithHugeNegative.equals(Instant.MIN)); // true
```

`plusSaturating` is useful when computing deadlines or time limits where policy requires clamping the result to the `Instant` range. It does not alter `Duration`, does not make `Duration.MAX` infinite, and does not replace `Duration.plus()` when overflow of the duration itself must be detected. If going out of range is a business data error, continue using standard addition and handle the exception.

When computing a timeout, check for negative values if the business domain only allows non-negative timeouts:

```java
static Instant deadlineFrom(Instant start, Duration timeout) {
    if (timeout.isNegative()) {
        throw new IllegalArgumentException("Timeout must not be negative");
    }
    return start.plusSaturating(timeout);
}
```

Do not use saturating addition to hide a negative timeout or invalid input data. Saturation only addresses cases where the result exceeds the `Instant` range.

## 8. Using MIN/MAX as Sentinels and Timeout Limits

An algorithm finding the minimum value can initialize its temporary best value with `Duration.MAX`; an algorithm finding the maximum value can initialize with `Duration.MIN`:

```java
static Duration shortest(List<Duration> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("List must contain elements");
    }

    Duration best = Duration.MAX;
    for (Duration value : values) {
        if (value.compareTo(best) < 0) {
            best = value;
        }
    }
    return best;
}
```

Empty collections must be handled. If there are no elements, the sentinel remains untouched and could be mistaken for a real result. For problems where every value is meaningful, consider returning `Optional<Duration>` or using a `found` flag instead of relying on a sentinel.

Do not automatically use `Duration.MAX` as "no timeout" when passing it to another API. An API might:

- Convert the duration into `long` nanoseconds or milliseconds and hit overflow.
- Accept only non-negative durations.
- Interpret `Duration.ZERO` as no wait or no timeout.
- Have its own operating system, protocol, or library timeout limits.

Read the contract of the API receiving the timeout. `Duration.MAX` is the largest value representable by the `Duration` class, not a universal convention for indefinite time. Similarly, `Duration.MIN` is not a safe "unset" value if negative data is also valid in the business domain.

## 9. Testing Boundary Values with JUnit

Boundary testing should verify both the largest/smallest valid values and operations immediately outside the range. The example below uses JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.time.Instant;

import org.junit.jupiter.api.Test;

class DurationBoundaryTest {
    @Test
    void exposesExactMinimumAndMaximum() {
        assertEquals(Long.MIN_VALUE, Duration.MIN.getSeconds());
        assertEquals(0, Duration.MIN.getNano());

        assertEquals(Long.MAX_VALUE, Duration.MAX.getSeconds());
        assertEquals(999_999_999, Duration.MAX.getNano());
    }

    @Test
    void permitsValuesOneNanosecondInsideTheBounds() {
        assertEquals(
                Duration.ofSeconds(Long.MIN_VALUE, 1),
                Duration.MIN.plusNanos(1));

        assertEquals(
                Duration.ofSeconds(Long.MAX_VALUE, 999_999_998),
                Duration.MAX.minusNanos(1));
    }

    @Test
    void detectsArithmeticOverflow() {
        assertThrows(ArithmeticException.class, () -> Duration.MIN.negated());
        assertThrows(ArithmeticException.class, () -> Duration.MIN.abs());
        assertThrows(ArithmeticException.class, () -> Duration.MIN.minusNanos(1));
        assertThrows(ArithmeticException.class, () -> Duration.MAX.plusNanos(1));
        assertThrows(ArithmeticException.class, () -> Duration.MAX.toNanos());
    }

    @Test
    void addingTheTwoBoundsProducesNegativeOneNanosecond() {
        assertEquals(Duration.ofNanos(-1), Duration.MIN.plus(Duration.MAX));
    }

    @Test
    void instantSaturatesAtItsOwnBounds() {
        assertEquals(Instant.MAX,
                Instant.EPOCH.plusSaturating(Duration.MAX));
        assertEquals(Instant.MIN,
                Instant.EPOCH.plusSaturating(Duration.MIN));
    }

    @Test
    void minimumIsNegativeAndMaximumIsPositive() {
        assertTrue(Duration.MIN.isNegative());
        assertTrue(Duration.MAX.isPositive());
    }
}
```

Tests should be compiled and run with JDK 26 or later because `Duration.MIN`, `Duration.MAX`, and `Instant.plusSaturating` were added in this release. `--enable-preview` is not needed because these are final APIs.

## 10. Common Mistakes When Working with Boundary Values

| Mistake | Why It Happens | How to Handle |
|---|---|---|
| Calling `Duration.MIN.abs()` to get positive magnitude | No corresponding positive value exists in the `Duration` range | Handle the MIN case separately or use a wider numeric type such as `BigInteger` if exact absolute value is needed |
| Calling `toNanos()` on an extremely large duration | Total nanoseconds exceed the `long` range | Keep `Duration`, use seconds/nanos, or `BigInteger` |
| Using `Duration.MAX` as an infinite timeout | The receiving API might convert to narrower units or have its own limits | Check the timeout contract; represent "no timeout" with a separate state if needed by the API |
| Assuming adding `Duration.MAX` to `Instant` always succeeds | The `Instant` range is narrower than the `Duration` range | Use `plusSaturating` if clamping is desired, or handle `plus` exceptions |
| Assuming the nano component of a negative duration is also negative | `nanos` is always within `0..999_999_999` | Inspect the seconds/nanos pair together or use `isNegative()` |
| Using `Duration.ofDays(1)` as one calendar day | `Duration` defines a day as exactly 24 hours | Use `Period` or `ZonedDateTime` when calendar arithmetic is needed |
| Using `Duration.MIN/MAX` with `--release 25` | The two fields do not exist in the Java 25 API | Construct equivalent values via `Duration.ofSeconds(...)` or raise the target to JDK 26 |

## 11. API Status and JDK Compatibility

| JDK | `Duration.MIN` / `Duration.MAX` | `Instant.plusSaturating(Duration)` | Preview flag |
|---|---|---|---|
| JDK 25 and earlier | No fields yet; can construct via `ofSeconds` | Not available | Not applicable |
| JDK 26 | Final API, `Since: 26` | Final API, `Since: 26` | Not needed |
| JDK 27 | Continues as official API | Continues as official API | Not needed |

When a library must support multiple releases, an internal utility class can provide the two bounds via factories on JDK 25 and use the new fields on the JDK 26+ source set. If only JDK 26 and later are supported, use the API constants directly for code readability.

No extra module is needed because `java.time` belongs to module `java.base`. These are official Java SE APIs, not preview, incubator, or HotSpot internal APIs.

## 12. Practice Exercise

Write a small module that calculates execution durations and deadlines for jobs. The module must process timeout data from configuration, validate negative values, compute deadlines, and record overflow.

**Requirements:**

1. Print `getSeconds()` and `getNano()` of `Duration.MIN`, `Duration.ZERO`, and `Duration.MAX`.
2. Explain why `Duration.MIN` has no representable positive absolute value.
3. Write tests for `MIN.plusNanos(1)`, `MAX.minusNanos(1)`, `MIN.minusNanos(1)`, and `MAX.plusNanos(1)`.
4. Prove that `Duration.MIN.plus(Duration.MAX)` equals `Duration.ofNanos(-1)`.
5. Check `toNanos()` and `toMillis()` on both bounds; classify the exceptions.
6. Create deadlines from `Instant.now()` with `Duration.MAX` using both `plus()` and `plusSaturating()`; explain the difference.
7. Write a timeout function that rejects negative durations and uses `plusSaturating` if policy wants to clamp the deadline to the `Instant` range.
8. Write a function finding the shortest duration using `Duration.MAX` as a sentinel; explicitly handle an empty list.
9. Explain how to construct equivalent bounds if source must compile with JDK 25.

**Expected Outcomes:**

- The learner accurately identifies the seconds/nanos pairs of both bounds.
- Does not confuse `Duration` with a `long` number of nanoseconds.
- Recognizes overflowing operations and does not rely on wrap-around.
- Distinguishes `Instant` saturation from `Duration` overflow.
- Does not use `Duration.MAX` as an infinity convention unless the target API defines it that way.
- Distinguishes final APIs in Java 26 from other preview/incubator features in the module.

## References

- [Duration — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html): value range, `MIN`, `MAX`, seconds/nanos representation, arithmetic, and overflow.
- [Instant — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html): `plusSaturating(Duration)` and `Instant.MIN`/`Instant.MAX` limits.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): addition of `Duration.MIN`, `Duration.MAX`, and `Instant.plusSaturating`.
- [Duration — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Duration.html): pre-Java 26 API, prior to the two MIN/MAX constants.
- [java.time — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/package-summary.html): distinguishing duration-based time types from calendar-based time types.
