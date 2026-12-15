# TimeUnit.convert(Duration) and Time Unit Conversion (Java 11)

When a Java program needs to convert a time span from seconds to milliseconds, microseconds, or nanoseconds, using the standard API helps avoid factor mistakes and integer overflow bugs. **Since Java 11**, `java.util.concurrent.TimeUnit` provides the **`convert(Duration)`** method, which takes a `java.time.Duration` directly and returns the amount of time in the target unit as a `long`.

Example:

```java
Duration timeout = Duration.ofMillis(1500);
long seconds = TimeUnit.SECONDS.convert(timeout);       // 1
long micros = TimeUnit.MICROSECONDS.convert(timeout);  // 1500000
```

This is an **illustrative code snippet inside a method**, with `import java.time.Duration;` and `import java.util.concurrent.TimeUnit;`; section 4 provides a complete program. Key points to remember: **converting to a coarser unit can discard fractional parts**, while **converting to a finer unit can overflow the `long` range**.

This lesson belongs to Java 11's **Data Utilities** topic and uses only APIs that remain valuable today. You can practice on a **vendor-supported LTS JDK** (such as 21 or 25) and use `javac --release 11` to verify Java 11 compatibility, provided the compiler still supports that source level.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish `Duration`, `TimeUnit`, and the time unit associated with a `long` parameter.
2. Call `TimeUnit.MILLISECONDS.convert(Duration)` and compare it with `convert(long, TimeUnit)`.
3. Convert among nanoseconds, microseconds, milliseconds, seconds, minutes, hours, and days using exact factors.
4. Explain **truncation toward zero** when converting to a larger unit, including for negative durations.
5. Recognize **saturation**: conversions overflowing `long` return `Long.MAX_VALUE` or `Long.MIN_VALUE` instead of throwing an overflow exception.
6. Choose an appropriate conversion strategy for timeouts, validate inputs, and avoid confusing fixed durations with calendar time.

## 2. Two Ways to Represent Time Spans

### `Duration` — A Time-Span Value

`java.time.Duration` is an **immutable** class representing a duration based on seconds and nanoseconds. It can be created with `Duration.ofSeconds(2)`, `Duration.ofMillis(1500)`, `Duration.ofNanos(250)`, `Duration.ofMinutes(3)`, or parsed from an ISO-8601 string like `Duration.parse("PT2.5S")`. A `Duration` object carries the meaning "how long" without forcing callers to remember what unit an integer represents.

For example, `Duration.ofMillis(1500)` represents 1.5 seconds. `Duration` does not represent a specific point in time such as "08:30 tomorrow"; timestamps belong to types like `Instant`, `LocalDateTime`, or `ZonedDateTime` depending on business needs.

### `TimeUnit` — Units and Conversion Utility

`java.util.concurrent.TimeUnit` is an `enum` defining seven units, from finest to coarsest:

| `TimeUnit` Constant | Meaning | Conversion |
| --- | --- | --- |
| `NANOSECONDS` | Nanoseconds | 1 second = 1,000,000,000 ns |
| `MICROSECONDS` | Microseconds | 1 second = 1,000,000 µs |
| `MILLISECONDS` | Milliseconds | 1 second = 1,000 ms |
| `SECONDS` | Seconds | 1 minute = 60 seconds |
| `MINUTES` | Minutes | 1 hour = 60 minutes |
| `HOURS` | Hours | 1 fixed day = 24 hours |
| `DAYS` | Fixed days | 1 day = 86,400 seconds |

`TimeUnit` frequently appears in concurrency and timeout APIs, such as `BlockingQueue.poll(long timeout, TimeUnit unit)`, `Lock.tryLock(long time, TimeUnit unit)`, or `CompletableFuture.orTimeout(long timeout, TimeUnit unit)`. The `(long, TimeUnit)` parameter pair means "this `long` value is measured in this unit", preventing bugs where milliseconds are passed to a parameter expecting seconds.

**Important:** `TimeUnit.DAYS` is always a **fixed 24 hours**. A **calendar day** in a time zone with Daylight Saving Time (DST) may not equal 24 hours; months and years also have variable lengths. Do not use `TimeUnit` as a calendar date calculation tool. When you need elapsed timeline duration, use `Duration`; when adding calendar days, months, or years, use appropriate calendar types such as `LocalDate`/`ZonedDateTime` with `Period` or calendar operations.

## 3. Core API: `TimeUnit.convert(Duration)`

Signature:

```java
public long convert(Duration duration)
```

This method is called on the **target unit**. Reading:

```java
long milliseconds = TimeUnit.MILLISECONDS.convert(duration);
```

means "convert `duration` to **milliseconds**". `duration` is the source `Duration`; `TimeUnit.MILLISECONDS` specifies the unit of the result; the return type is `long`.

**Key Java 11 contract:**

- Introduced in **Java 11** and still present in modern JDKs.
- `TimeUnit.SECONDS.convert(Duration.ofMillis(1500))` returns `1`, not `1.5`, because the return type is `long` and the sub-second fraction is discarded.
- If the result cannot be represented as a `long`, it **saturates at the bounds**: positive overflow becomes `Long.MAX_VALUE`, and negative overflow becomes `Long.MIN_VALUE`.
- If `duration` is `null`, the method throws `NullPointerException`.
- Negative arguments are permitted for conversion. **Timeout callers** must decide for themselves whether negative or zero durations are acceptable.

For any unit `unit`, the API contract also states:

```java
unit.convert(Duration.ofNanos(n))
```

is equivalent (in result) to:

```java
unit.convert(n, TimeUnit.NANOSECONDS)
```

and:

```java
unit.convert(Duration.of(n, unit.toChronoUnit()))
```

is equivalent to `n` when no overflow occurs. Both rules let you verify conversion logic without manually multiplying conversion factors.

### Overload Accepting an Integer and Source Unit

`TimeUnit` also has the method:

```java
public long convert(long sourceDuration, TimeUnit sourceUnit)
```

Example:

```java
long millis = TimeUnit.MILLISECONDS.convert(2L, TimeUnit.SECONDS);
// millis = 2000
```

Both overloads remain useful today:

| Data on Hand | How to Write It | Why |
| --- | --- | --- |
| `Duration.ofSeconds(2)` | `TimeUnit.MILLISECONDS.convert(duration)` | Already have a duration object, no need to split seconds/nanos |
| Value `2L` with unit `SECONDS` | `TimeUnit.MILLISECONDS.convert(2L, TimeUnit.SECONDS)` | API or configuration already provides a value-and-unit pair |
| `1500L` milliseconds | `TimeUnit.SECONDS.convert(1500L, TimeUnit.MILLISECONDS)` | Convert a unit whose source is already known |
| A `Duration` needing fractional precision | Keep `Duration` or choose a finer unit | A `long` result cannot retain fractions of the target unit |

Avoid manual multiplication like `seconds * 1000` when values can exceed the `long` range; the standard API clarifies units and enforces well-defined overflow rules.

## 4. Complete Example: Converting One `Duration` to Multiple Units

Create the file **`TimeUnitDemo.java`**:

```java
import java.time.Duration;
import java.time.temporal.ChronoUnit;
import java.util.concurrent.TimeUnit;

public class TimeUnitDemo {
    public static void main(String[] args) {
        Duration duration = Duration.ofSeconds(2).plusMillis(750);

        System.out.println("Duration: " + duration);
        System.out.println("Seconds: " +
                TimeUnit.SECONDS.convert(duration));
        System.out.println("Milliseconds: " +
                TimeUnit.MILLISECONDS.convert(duration));
        System.out.println("Microseconds: " +
                TimeUnit.MICROSECONDS.convert(duration));
        System.out.println("Nanoseconds: " +
                TimeUnit.NANOSECONDS.convert(duration));
        System.out.println("Minutes: " +
                TimeUnit.MINUTES.convert(duration));

        System.out.println("From 2 seconds to millis: " +
                TimeUnit.MILLISECONDS.convert(2, TimeUnit.SECONDS));
        System.out.println("ChronoUnit seconds maps to: " +
                TimeUnit.of(ChronoUnit.SECONDS));
    }
}
```

In a terminal in the file's directory, using a supported JDK whose compiler supports release 11:

```sh
javac --release 11 -encoding UTF-8 TimeUnitDemo.java
java TimeUnitDemo
```

**Exact stdout:**

```text
Duration: PT2.75S
Seconds: 2
Milliseconds: 2750
Microseconds: 2750000
Nanoseconds: 2750000000
Minutes: 0
From 2 seconds to millis: 2000
ChronoUnit seconds maps to: SECONDS
```

**Reading the results by factor:**

1. `Duration.ofSeconds(2).plusMillis(750)` represents exactly **2.75 seconds**; `Duration.toString()` formats it as `PT2.75S`.
2. Converted to seconds: `2`, because the `0.75` second fraction is discarded after truncation.
3. Converted to milliseconds: `2 × 1000 + 750 = 2750`.
4. Converted to microseconds: `2,750,000`; to nanoseconds: `2,750,000,000`. Both fit within `long`.
5. Converted to minutes: `0`, because the duration is under one minute.
6. `TimeUnit.of(ChronoUnit.SECONDS)` maps a `java.time.temporal.ChronoUnit` to its corresponding `TimeUnit`, here `SECONDS`. If `ChronoUnit` has no counterpart among the seven `TimeUnit` constants, it throws `IllegalArgumentException`; do not call it for `MONTHS` or `YEARS`.

This output also illustrates that **the same duration has multiple integer representations**, making the unit label on a result critical. If a UI or API needs to preserve `2.75` seconds exactly, return `Duration` or a sufficiently fine unit—do not cast the result of `TimeUnit.SECONDS.convert` to a floating-point number and expect the fraction to come back.

## 5. Truncating Fractions: Rules for Both Positive and Negative Numbers

Converting from a finer unit to a coarser one (e.g., nanoseconds → microseconds, milliseconds → seconds) discards anything smaller than one target unit. `TimeUnit.convert(Duration)` **truncates toward zero**; it does not round to the nearest integer, round up, or always floor toward negative infinity.

Create the file **`TruncationDemo.java`**:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public class TruncationDemo {
    public static void main(String[] args) {
        System.out.println("1500 ms -> s: " +
                TimeUnit.SECONDS.convert(Duration.ofMillis(1500)));
        System.out.println("999 ms -> s: " +
                TimeUnit.SECONDS.convert(Duration.ofMillis(999)));
        System.out.println("-1500 ms -> s: " +
                TimeUnit.SECONDS.convert(Duration.ofMillis(-1500)));
        System.out.println("-999 ms -> s: " +
                TimeUnit.SECONDS.convert(Duration.ofMillis(-999)));
        System.out.println("1234 ns -> us: " +
                TimeUnit.MICROSECONDS.convert(Duration.ofNanos(1234)));

        Duration negativeHalf = Duration.ofMillis(-500);
        System.out.println("-500 ms getSeconds: " +
                negativeHalf.getSeconds());
        System.out.println("-500 ms convert to seconds: " +
                TimeUnit.SECONDS.convert(negativeHalf));
    }
}
```

Run:

```sh
javac --release 11 -encoding UTF-8 TruncationDemo.java
java TruncationDemo
```

**Exact stdout:**

```text
1500 ms -> s: 1
999 ms -> s: 0
-1500 ms -> s: -1
-999 ms -> s: 0
1234 ns -> us: 1
-500 ms getSeconds: -1
-500 ms convert to seconds: 0
```

**Why does `-999 ms` convert to `0` seconds?** The mathematical value is `-0.999` seconds; taking the integer part **toward zero** yields `0`. Attempting integer division on `Duration`'s normalized fields without understanding this rule easily causes bugs on negative durations.

**Why is `getSeconds()` `-1` while `convert` is `0` for `-500 ms`?** `Duration` stores a duration as a (`seconds`, `nanos`) pair where the nanosecond field is a non-negative offset. `-500 ms` is stored as **`-1` second plus `500,000,000` nanoseconds**. `getSeconds()` returns the stored `-1` field; whereas `TimeUnit.SECONDS.convert(duration)` converts the **entire -0.5 second duration** to whole seconds and truncates toward `0`. Never use `getSeconds()` alone to deduce unit conversions for negative durations with nanosecond parts.

**Precision loss is real:** once `999 ms` is converted to `0` seconds, converting `0` seconds back to milliseconds still yields `0`. The `999 ms` fraction cannot be recovered automatically. Keep the original `Duration` whenever exact arithmetic is required.

## 6. Overflow: `convert(Duration)` Saturates Instead of Throwing `ArithmeticException`

`long` holds integers only between `Long.MIN_VALUE` and `Long.MAX_VALUE`. When a very long duration is converted to nanoseconds, the target unit count can exceed this limit. `TimeUnit.convert(Duration)` returns the **boundary value** according to sign:

- Positive beyond `long` range → `Long.MAX_VALUE`.
- Negative beyond `long` range → `Long.MIN_VALUE`.

This is **saturation**, unlike `Duration.toNanos()` (which throws `ArithmeticException` on overflow). Saturation should not be mistaken for an exact result; it is a rule for handling unrepresentable magnitudes.

Create the file **`SaturationDemo.java`**:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public class SaturationDemo {
    public static void main(String[] args) {
        Duration huge = Duration.ofDays(1_000_000_000_000L);

        System.out.println("Nanos positive saturated: " +
                (TimeUnit.NANOSECONDS.convert(huge) == Long.MAX_VALUE));
        System.out.println("Millis positive saturated: " +
                (TimeUnit.MILLISECONDS.convert(huge) == Long.MAX_VALUE));
        System.out.println("Nanos negative saturated: " +
                (TimeUnit.NANOSECONDS.convert(huge.negated())
                        == Long.MIN_VALUE));

        try {
            huge.toNanos();
            System.out.println("Unexpected conversion success");
        } catch (ArithmeticException expected) {
            System.out.println("Duration.toNanos() overflow");
        }
    }
}
```

Run:

```sh
javac --release 11 -encoding UTF-8 SaturationDemo.java
java SaturationDemo
```

**Exact stdout:**

```text
Nanos positive saturated: true
Millis positive saturated: true
Nanos negative saturated: true
Duration.toNanos() overflow
```

Key point: **`Duration` can still represent the large time span in this example**, yet **the number of nanoseconds or milliseconds** no longer fits in a `long`. The conversion API keeps its promise not to throw `ArithmeticException` for overly large conversions, at the cost of losing exact magnitude. `Long.MAX_VALUE` can be either a genuine valid value **or** a sign of saturation, so applications requiring strict accuracy must validate input bounds **before converting** rather than relying solely on checking whether the result equals a boundary value.

Also distinguish **overflow when constructing a `Duration`** from **overflow when converting a `Duration`**: creating/adding/subtracting durations can themselves throw an exception if exceeding the range representable by `Duration`. The guarantee of `TimeUnit.convert(Duration)` applies only to converting an already-valid `Duration`.

### Distinguishing from `convert(long, TimeUnit)`

The `convert(long, TimeUnit)` overload also uses **truncation** and **saturation** rules. The two APIs serve different input types; neither implies using raw integer multiplication in application code or calling `Duration.toNanos()` everywhere.

## 7. Applying to Timeouts: Decide on a Rounding Policy

Waiting APIs in Java often take a `(long timeout, TimeUnit unit)` pair. For example:

```java
String value = queue.poll(timeoutMillis, TimeUnit.MILLISECONDS);
```

This is an **illustrative snippet inside a method** where `queue` is already a `BlockingQueue<String>` and the caller handles `InterruptedException`; it is not a standalone program. Many waiting APIs do not wait if the timeout is **less than or equal to 0**. Thus, **`TimeUnit.MILLISECONDS.convert(Duration.ofNanos(1))` yields `0`** and can alter the intent of "wait for a very small positive duration".

If you need to guarantee that **a positive timeout is never truncated down to 0** or rounded down, the application must define a policy: **round up** to the target unit, enforce a maximum bound, and test boundary values. Not every problem wants rounding up: elapsed-time reporting sometimes wants the truncated integer.

Create **`TimeoutConfigDemo.java`** illustrating converting a positive timeout of up to 30 seconds to milliseconds and **rounding up** when a fractional part exists:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public class TimeoutConfigDemo {
    private static long ceilMillis(Duration timeout) {
        Duration max = Duration.ofSeconds(30);
        if (timeout == null || timeout.isZero() || timeout.isNegative()
                || timeout.compareTo(max) > 0) {
            throw new IllegalArgumentException(
                    "timeout must be within (0, 30s]");
        }

        long millis = TimeUnit.MILLISECONDS.convert(timeout);
        if (Duration.ofMillis(millis).compareTo(timeout) < 0) {
            millis++;
        }
        return millis;
    }

    public static void main(String[] args) {
        System.out.println("1 ns -> " +
                ceilMillis(Duration.ofNanos(1)) + " ms");
        System.out.println("1,500,001 ns -> " +
                ceilMillis(Duration.ofNanos(1_500_001)) + " ms");
        System.out.println("1250 ms -> " +
                ceilMillis(Duration.ofMillis(1250)) + " ms");
        System.out.println("PT0.25S -> " +
                ceilMillis(Duration.parse("PT0.25S")) + " ms");

        try {
            ceilMillis(Duration.ZERO);
        } catch (IllegalArgumentException expected) {
            System.out.println("Zero rejected");
        }
    }
}
```

Run:

```sh
javac --release 11 -encoding UTF-8 TimeoutConfigDemo.java
java TimeoutConfigDemo
```

**Exact stdout:**

```text
1 ns -> 1 ms
1,500,001 ns -> 2 ms
1250 ms -> 1250 ms
PT0.25S -> 250 ms
Zero rejected
```

**Explanation:**

1. Checking `null`, `zero`, negative values, and the 30-second cap is an **application contract**, not a requirement of `TimeUnit.convert`.
2. Within the 30-second maximum, `long millis` is safe and cannot overflow `long`.
3. `TimeUnit.MILLISECONDS.convert(timeout)` computes the **whole** milliseconds using truncation.
4. `Duration.ofMillis(millis).compareTo(timeout) < 0` means the truncated millisecond count is **shorter than the requested duration**; increment `millis` by 1 to round up.
5. `Duration.parse("PT0.25S")` creates a 0.25-second duration, equal to 250 milliseconds.

This helper fits when a system has standardized on **milliseconds** as its timeout unit and requires "wait **at least** the configured duration at the unit's resolution". A converted value still **does not guarantee** millisecond-exact actual wait times because the OS scheduler, resource contention, clock resolution, and individual waiting APIs behave differently.

For very large or unbounded timeouts, do not implicitly treat `Long.MAX_VALUE` as "infinite" unless the API specifies it. Design an explicit policy—such as rejecting overly large configurations, capping at a business limit, or using an API that accepts `Duration` directly when available on your target Java version.

## 8. Choosing the Right API for the Context

| Scenario | Intentional Approach | Limitation to Remember |
| --- | --- | --- |
| Convert `Duration` to a whole unit | `TimeUnit.MILLISECONDS.convert(duration)` | Truncates fractions and saturates on overflow |
| Convert a `long` with a known source unit | `TimeUnit.SECONDS.convert(value, TimeUnit.MILLISECONDS)` | Must pass the **correct source unit** |
| Preserve nanosecond precision in calculations | Keep `Duration` through intermediate steps | Do not convert prematurely to `long` seconds |
| Need nanoseconds as `long` and want overflow errors | `duration.toNanos()` with `ArithmeticException` handling | Differs from `TimeUnit.convert` saturation |
| Need the equivalent `ChronoUnit` | `unit.toChronoUnit()` / `TimeUnit.of(chronoUnit)` | Supports only units with an exact mapping |
| System timeout takes `long` and `TimeUnit` | Validate duration and pick a sufficiently fine unit | Beware positive values truncating to 0 |
| Add 1 day on a local calendar | `LocalDate`, `ZonedDateTime`, or calendar arithmetic | `TimeUnit.DAYS` = 24 hours, not every calendar day |
| Present "2.75 seconds" to users | Keep `Duration` or format fractional parts explicitly | `SECONDS.convert` returns `2`, not a float |

### Are `TimeUnit` and `ChronoUnit` the Same?

Not entirely. `TimeUnit` focuses on units from nanoseconds to 24-hour days, especially suited for concurrency and timeouts. `ChronoUnit` is an `enum` of the broader date-time API, including calendar units such as `MONTHS` and `YEARS`. For mapping, `TimeUnit.of(ChronoUnit.SECONDS)` is valid, while `TimeUnit.of(ChronoUnit.MONTHS)` has no equivalent and throws `IllegalArgumentException`.

`Duration` is a duration value object; `TimeUnit` and `ChronoUnit` are **units**. Never swap the three mechanically, as they serve distinct roles.

## 9. Common Mistakes

**Mistake 1 — Swapping source and target units.** `TimeUnit.SECONDS.convert(2, TimeUnit.MILLISECONDS)` produces `0`, not `2000`. To convert **2 seconds into 2000 milliseconds**, use `TimeUnit.MILLISECONDS.convert(2, TimeUnit.SECONDS)`.

**Mistake 2 — Assuming conversion performs arithmetic rounding.** `SECONDS.convert(Duration.ofMillis(1500))` returns `1`, not `2`. The rule is **truncation toward 0**.

**Mistake 3 — Forgetting negative durations.** `SECONDS.convert(Duration.ofMillis(-999))` returns `0`, not `-1`. Do not assume `Math.floor` behavior everywhere.

**Mistake 4 — Taking `Duration.getSeconds()` alone as the full duration.** For `Duration.ofMillis(-500)`, `getSeconds()` is `-1` due to internal normalization, yet the actual duration is `-0.5` seconds and `SECONDS.convert` returns `0`.

**Mistake 5 — Believing `convert(Duration)` always returns an exact value.** It can saturate to `Long.MAX_VALUE`/`Long.MIN_VALUE` when the unit count is too large. For financial, calendar, time-analysis, or high-precision measurements, validate bounds and choose an appropriate representation.

**Mistake 6 — Thinking `convert` throws `ArithmeticException` like `Duration.toNanos()`.** The two APIs have different contracts: `TimeUnit.convert(Duration)` uses **saturation** on overflow.

**Mistake 7 — Using `TimeUnit.DAYS` to represent calendar days.** A `TimeUnit` "day" is a **fixed 86,400 seconds**. Actual local calendar day lengths can differ due to DST; months and years have no fixed second count at all.

**Mistake 8 — Passing 0 milliseconds for a tiny positive timeout.** For example, `1` nanosecond converts to `0` milliseconds. If you do not want immediate expiration, consider a finer unit or an explicit round-up policy.

**Mistake 9 — Mixing APIs across incompatible Java levels.** `TimeUnit.convert(Duration)` has existed since Java 11. If code must stay Java 11-compatible, use `javac --release 11` on a maintained JDK and test on the target runtime rather than relying on a newer JDK's default language level.

## 10. Practice Exercises

### Exercise 1 — Comparing Overloads

Given:

```java
Duration d = Duration.ofSeconds(3).plusMillis(250);
```

This is an illustrative line placed **inside a method** with `Duration` imported. Predict:

- `TimeUnit.MILLISECONDS.convert(d)` → **3250**.
- `TimeUnit.MICROSECONDS.convert(d)` → **3250000**.
- `TimeUnit.SECONDS.convert(d)` → **3**.
- `TimeUnit.SECONDS.convert(3250, TimeUnit.MILLISECONDS)` → **3**.

Then explain why converting `3` seconds back cannot recover the lost `250` milliseconds.

### Exercise 2 — Mastering Negative Durations

Run `TruncationDemo.java` yourself and answer: why does `-999` milliseconds convert to `0` seconds? Why does `Duration.ofMillis(-500).getSeconds()` differ from the `SECONDS.convert` result? Explain **truncation toward zero** and `Duration`'s seconds/nanoseconds structure.

### Exercise 3 — Handling Extreme Values

Run `SaturationDemo.java`, verify the three `true` results and the `Duration.toNanos() overflow` message. Try converting the same `Duration` to `DAYS` to see why a smaller unit count is still representable. Distinguish an **exact value** from a **saturated value**.

### Exercise 4 — Timeout with an Explicit Policy

Test `TimeoutConfigDemo.java` with `1` ns, `1_500_001` ns, `1250` ms, `Duration.ZERO`, and `Duration.ofSeconds(31)`. Explain why the code **rounds up to milliseconds**, and why the application still needs input bounds.

### Exercise 5 — Choosing a Unit for an API

A utility accepts `Duration timeout`, while the underlying library only offers `poll(long, TimeUnit)`. Describe the decisions you need to make: valid duration domain, target unit, precision loss, handling positive values smaller than one unit, overflow, and how to test it. There is no need to implement a countdown mechanism from scratch if the library already supports timeouts as required.

### Completion Checklist

- [ ] Can distinguish `Duration` as a **duration value** from `TimeUnit` as a **unit and conversion utility**.
- [ ] Know that `TimeUnit.convert(Duration)` was introduced in Java 11 and remains in use.
- [ ] Accurately convert `2.75` seconds to `2750` ms, `2750000` µs, `2750000000` ns; explain why converting to minutes yields `0`.
- [ ] State the truncation-toward-zero rule for positive and negative durations.
- [ ] State the saturation rule of `TimeUnit.convert(Duration)` and distinguish it from `Duration.toNanos()`.
- [ ] Have a safe strategy when converting `Duration` to a timeout for an API taking `long`.
- [ ] Do not confuse fixed 24-hour days with calendar days; sample code verified at `--release 11`.

## 11. Official References

1. [Java SE 11 — TimeUnit](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/TimeUnit.html) — `convert(Duration)` (Since 11), `convert(long, TimeUnit)`, truncation, saturation, and `toChronoUnit`/`of`.
2. [Java SE 25 — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html) — confirms the API continues to be supported on modern LTS JDKs.
3. [Java SE 11 — Duration](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/time/Duration.html) — `ofSeconds`, `ofMillis`, `parse`, `getSeconds`, `toNanos`, and overflow conditions.
4. [Java SE 11 — ChronoUnit](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/time/temporal/ChronoUnit.html) — time units belonging to the `java.time` API.
5. [Java SE 11 — BlockingQueue](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/BlockingQueue.html) — example contract of a waiting API taking `long timeout` and `TimeUnit`.

**Practical rule:** When you already have a `Duration`, use `TimeUnit.<UNIT>.convert(duration)` to obtain a whole number in the required unit. Always consider **truncated fractions**, **saturated overflow**, and the **timeout policy** of the receiver. For data needing exact duration precision, avoid converting prematurely to `long` in a coarse unit.
