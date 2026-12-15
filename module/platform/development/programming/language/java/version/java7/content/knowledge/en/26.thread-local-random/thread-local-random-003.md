# Java 7 — ThreadLocalRandom: Generating Numbers in a Specified Range

## 1. Lesson objectives

This lesson focuses on a very common task in Java programming: **generating pseudorandom numbers within a given value range**, using `java.util.concurrent.ThreadLocalRandom`. The essential skill is not just remembering the name `nextInt()`, but also:

- Distinguishing an **inclusive lower bound** from an **exclusive upper bound**.
- Choosing the right overload for `int`, `long`, `float`, and `double`.
- Generating numbers in positive ranges, negative ranges, ranges crossing 0, or near data-type limits.
- Converting a **both-endpoints-inclusive** range requirement into **overflow-free** code.
- Validating input bounds, handling empty lists, probabilities, and invalid data.
- Using the random generator on executing threads without improperly sharing a thread-local object.
- Understanding what can be **deterministically tested**, what is a random outcome, and what must not be used for security.

`ThreadLocalRandom` was introduced in Java 7 and **is still supported in Java 17+**. The examples run with current Java 17 APIs and do not use deprecated methods.

**Foundational rule of most two-bound overloads:**

```text
[origin, bound)
 ^ inclusive   ^ exclusive
```

For example, `nextInt(3, 8)` can only return **3, 4, 5, 6, 7**. Some particular value might not appear in a finite run; **a valid range** is not a promise that every value will appear in every sample set.

## 2. What is ThreadLocalRandom and where is it called from?

`ThreadLocalRandom` is a pseudorandom number generator for the current thread, residing in the `java.util.concurrent` package. When multiple workers need numbers, each worker uses:

```java
ThreadLocalRandom rng = ThreadLocalRandom.current();
int value = rng.nextInt(10, 20);
```

This is a **method-body snippet**, requiring:

```java
import java.util.concurrent.ThreadLocalRandom;
```

Meaning: `value` is in **[10, 20)**, i.e., `10..19`. Each worker should call `current()` **from the very thread executing the work**. Do not obtain a `ThreadLocalRandom` on the main thread and pass it as a shared field to multiple workers.

For a quick single draw, the most common syntax is:

```java
int value = ThreadLocalRandom.current().nextInt(10, 20);
```

For a loop within the same worker, keeping a local reference `rng` keeps code clear. There is no need to call `new ThreadLocalRandom()`: the constructor is not meant for direct application calls.

### 2.1. Why choose ThreadLocalRandom when there are multiple threads?

A shared `java.util.Random` object is still **thread-safe** in Java 17, but multiple workers updating the same generator state can create contention. `ThreadLocalRandom.current()` reduces contention on shared random state. This helps when multiple tasks generate numbers very frequently.

That is the reason for choosing the API, **not** a guarantee that it is always faster on every JDK/workload. If only a few numbers are drawn in an I/O-bound request, the difference is usually negligible. This lesson prioritizes **correctness of bounded generation**, without making unmeasured speedup claims.

### 2.2. Thread-local differs from task-local

A pool can reuse the same worker thread across multiple tasks; RNG state is **per-thread**, not automatically reset per request. If you need exact reproducible numbers per task regardless of which worker runs it, give the task a dedicated seeded generator or inject `RandomGenerator`. `ThreadLocalRandom.setSeed(long)` is not a way to create a fixed test sequence: it **throws `UnsupportedOperationException`**.

## 3. Bounded number-generation API table

| Type | API | Result range |
| --- | --- | --- |
| `int` | `rng.nextInt()` | Any `int` value |
| `int` | `rng.nextInt(bound)` | `[0, bound)`, with `bound > 0` |
| `int` | `rng.nextInt(origin, bound)` | `[origin, bound)`, `origin < bound` |
| `long` | `rng.nextLong()` | Any `long` value |
| `long` | `rng.nextLong(bound)` | `[0, bound)`, `bound > 0` |
| `long` | `rng.nextLong(origin, bound)` | `[origin, bound)`, `origin < bound` |
| `double` | `rng.nextDouble()` | `[0.0, 1.0)` |
| `double` | `rng.nextDouble(bound)` | `[0.0, bound)`, positive and finite `bound` |
| `double` | `rng.nextDouble(origin, bound)` | `[origin, bound)`, both bounds finite, `origin < bound` |
| `float` | `rng.nextFloat()` | `[0.0f, 1.0f)` |
| `float` | `rng.nextFloat(bound)` | `[0.0f, bound)`, positive and finite `bound` |
| `float` | `rng.nextFloat(origin, bound)` | `[origin, bound)`, both bounds finite, `origin < bound` |

The `nextFloat(bound)` and `nextFloat(origin,bound)` overloads exist in **Java 17** (in the current `ThreadLocalRandom`/`RandomGenerator` API). There is no need to generate a `double` and cast if the API directly meets your needs.

**Not all overloads accept `int` bounds.** When you want a range above `2^31`, use `long` and `nextLong`; when you want real values, use `float` or `double`. Do not blindly cast results and push data out of bounds.

### 3.1. Why is the upper bound excluded?

The `[origin,bound)` range is very convenient for array indices: a list of `size=N` uses indices `0` to `N−1`, matching `nextInt(N)`. It also works cleanly when splitting contiguous non-overlapping intervals, such as `[0,10)` and `[10,20)`.

Note: the API only guarantees results **lie within the range and follow a pseudorandom distribution per contract**; `bound` is never "also returned in some special case."

## 4. Generating int from 0 to an upper bound

Suppose an array has 8 elements. Valid indices are `0..7`:

```java
int index = ThreadLocalRandom.current().nextInt(8);
```

If you want an integer from 0 to 999:

```java
int value = ThreadLocalRandom.current().nextInt(1_000);
```

In both cases, **`bound` itself can never be returned**.

### 4.1. Bound must be positive

```java
ThreadLocalRandom.current().nextInt(0);  // IllegalArgumentException
ThreadLocalRandom.current().nextInt(-5); // IllegalArgumentException
```

This is **code illustrating error cases**, not sample code to run sequentially. When `bound <= 0`, the call is invalid. If `bound` comes from a list size or user input, validate it **before calling**.

### 4.2. What about N=1?

`rng.nextInt(1)` can only return **0**. This is completely valid; it does not mean the RNG is broken or "not random enough." A domain with one value yields that value every time.

### 4.3. Need a non-zero lower bound as well

Choose the two-parameter overload instead of adding an offset manually:

```java
int delayBucket = ThreadLocalRandom.current().nextInt(50, 151);
```

The result is in **50..150**, never 151. This clarifies range intent and avoids manual formulas prone to overflow or distribution skew.

## 5. Ranges containing negative numbers or crossing 0

`ThreadLocalRandom` does not require `origin` to be non-negative:

```java
int temperature = ThreadLocalRandom.current().nextInt(-10, 11);
```

This can yield values from **−10 to +10**, including 0. The two arguments still follow `[origin,bound)`, meaning `bound` 11 never appears.

Another example:

```java
int negativeOnly = ThreadLocalRandom.current().nextInt(-9, -2);
```

Results can only be **−9, −8, −7, −6, −5, −4, −3**. Both lower and upper bounds can be negative, as long as `origin < bound`.

### 5.1. Do not build ranges manually with Math.abs

Anti-pattern:

```java
int value = Math.abs(ThreadLocalRandom.current().nextInt()) % 10;
```

Problems:

- `Math.abs(Integer.MIN_VALUE)` stays negative because its absolute value cannot be represented in `int`.
- Modulo can introduce **modulo bias** when the input space is not evenly divisible by the bound.
- Negative inputs can corrupt subsequent calculations.

Use:

```java
int value = ThreadLocalRandom.current().nextInt(10);
```

If negative/positive ranges are needed, use `nextInt(origin,bound)` directly.

### 5.2. Wide ranges can exceed int size when subtracting bounds

For example, a range from `Integer.MIN_VALUE` to a bound near `Integer.MAX_VALUE` has a **mathematical width** larger than the maximum positive `int`. Do not write:

```java
int width = bound - origin; // Can overflow.
int value = origin + rng.nextInt(width);
```

This is an anti-pattern when `bound-origin` does not fit in `int`. Java SE 17 `ThreadLocalRandom.nextInt(origin,bound)` handles valid ranges per contract; if you need such a wide range, **call the overload directly** instead of computing `width` yourself.

## 6. Generating long with large bounds

If counts/timestamps exceed `int` range, use `long`:

```java
long serialPart = ThreadLocalRandom.current()
        .nextLong(1_000_000_000_000L, 1_000_000_000_101L);
```

The result is from **1,000,000,000,000** to **1,000,000,000,100** inclusive. The `L` suffix specifies a `long` literal.

### 6.1. nextLong(bound)

```java
long number = ThreadLocalRandom.current().nextLong(10_000_000_000L);
```

Result in `[0, 10 billion)`. Bound must be positive.

### 6.2. nextLong(origin,bound)

```java
long adjustment = ThreadLocalRandom.current().nextLong(-1_000L, 1_001L);
```

Can return from −1000 to +1000, because 1001 is exclusive.

### 6.3. When the range is very wide

`nextLong(Long.MIN_VALUE, Long.MAX_VALUE)` is valid because `origin < bound`, even though `bound-origin` computed in `long` would overflow. Do **not** subtract the two bounds yourself and call `nextLong(width)` if `width` can overflow.

The API contract permits valid ranges, but do not infer that this is a unique ID generator or security key mechanism. Random `long` values **can collide**.

## 7. Generating float and double in floating-point ranges

If floating-point variables are needed, use:

```java
double ratio = ThreadLocalRandom.current().nextDouble(0.0, 1.0);
double delta = ThreadLocalRandom.current().nextDouble(-2.0, 5.0);
float variation = ThreadLocalRandom.current().nextFloat(-1.5f, 2.5f);
```

This is a method-body snippet. `delta`'s range is `[−2.0,5.0)`; `variation`'s is `[−1.5f,2.5f)`. Nothing forbids a negative `origin`.

### 7.1. Float/double bounds must be finite

Java SE 17 `ThreadLocalRandom.nextDouble(origin,bound)` and `nextFloat(origin,bound)` require **both bounds to be finite** and `origin < bound`. Bounds like `NaN`, `Double.POSITIVE_INFINITY`, or `Float.NEGATIVE_INFINITY` are invalid.

```java
ThreadLocalRandom.current().nextDouble(Double.NaN, 1.0);
ThreadLocalRandom.current().nextDouble(0.0, Double.POSITIVE_INFINITY);
ThreadLocalRandom.current().nextFloat(2.0f, 2.0f);
```

Each line above illustrates **`IllegalArgumentException`**, and should not be run as a succeeding group of operations.

When receiving bounds from configuration:

```java
static double sampleBetween(double minimum, double maximum) {
    if (!Double.isFinite(minimum) || !Double.isFinite(maximum) ||
            !(minimum < maximum)) {
        throw new IllegalArgumentException("Invalid finite range");
    }
    return ThreadLocalRandom.current().nextDouble(minimum, maximum);
}
```

This is a Java 17+ method with `ThreadLocalRandom` imported. Validating at the boundary gives clear error messages and keeps `NaN` config from propagating deeper into the pipeline.

### 7.2. Floating-point is not the continuous set of real numbers

`double` has only a finite set of representable values. Generating `nextDouble(0.0,1.0)` does not mean "every real number from 0 to 1 has equal probability" in continuous mathematics. The result is one of the floating-point values according to the PRNG distribution.

Do not expect fixed decimal endings, and do not use direct equality against an expected value like `0.3` to test a random sample. Use **range/property tests** instead of specific values.

### 7.3. The result can equal origin

Because the lower bound is **inclusive**, the API allows a result exactly equal to `origin`. However, with a finite sample set, **there is no guarantee `origin` will definitely appear**. Hence a test saying "tried 100 times and never saw `origin`, API must be broken" is a faulty test.

### 7.4. The upper bound cannot appear

By contract, if `bound` is `5.0`, the returned value must be `< 5.0`. The generator's internal operations must handle rounding properly to uphold that constraint. Do not write application-level code like "if it returns 5.0, clamp to 4.999999" as a default mechanism.

### 7.5. Do not use a manual scaling formula if a direct overload suffices

A hand-written pattern:

```java
double value = min + (max - min) *
        ThreadLocalRandom.current().nextDouble();
```

looks simple but can suffer from **rounding** issues, very large bounds, or bound-difference computation issues. When the API supports it, call `nextDouble(min,max)` and validate finite bounds. It expresses the `[min,max)` intent cleanly.

## 8. Want both endpoints inclusive: [minimum, maximum]?

Requirements are often stated in everyday language: "generate an integer from 1 to 6," where 6 **is allowed to appear**. However, `nextInt(1,6)` does **not** return 6. For integer ranges where `max` is less than `Integer.MAX_VALUE`, the common approach is:

```java
int dice = ThreadLocalRandom.current().nextInt(1, 7);
```

This transforms **[1,6]** into **[1,7)**.

### 8.1. Overflow bug with max+1

The manual formula:

```java
int value = ThreadLocalRandom.current().nextInt(min, max + 1);
```

is a snippet **only safe when `min <= max` and `max < Integer.MAX_VALUE`**. When `max == Integer.MAX_VALUE`, `max + 1` in `int` **overflows to `Integer.MIN_VALUE`**, corrupting `origin`/`bound`.

Do not put this formula in a helper meant for arbitrary `int` values without addressing edge cases.

### 8.2. Safe approach for the entire inclusive int range

An easy-to-prove technique is to **promote both bounds to `long` first**:

```java
static int nextInclusive(int minimum, int maximum) {
    if (minimum > maximum) {
        throw new IllegalArgumentException("minimum > maximum");
    }
    if (minimum == maximum) return minimum;
    return (int) ThreadLocalRandom.current()
            .nextLong((long) minimum, (long) maximum + 1L);
}
```

This is a Java 17+ method; import `ThreadLocalRandom`. We convert `int` `[minimum,maximum]` into `long` `[(long)minimum,(long)maximum+1L)`. Because `maximum` is an `int`, `(long)maximum+1L` **cannot overflow `long`**, even when `maximum` equals `Integer.MAX_VALUE`. Every result in the range still fits in `int`, so casting back to `int` is valid.

The `minimum == maximum` branch returns that single value directly. The `minimum > maximum` branch reports an error per the helper's contract rather than producing nonsense numbers.

### 8.3. Why not just call nextInt() for the entire int range?

If you need exactly **[Integer.MIN_VALUE, Integer.MAX_VALUE]**, `rng.nextInt()` returns values across the full `int` domain. However, the helper above supports **all subranges** as well as edge cases under one clear rule.

### 8.4. Special warning for inclusive long ranges

The formula `nextLong(min,max+1)` is **unsafe when `max==Long.MAX_VALUE`** because `long` also has a limit. Do not blindly adapt the `int` helper above to `long` by changing types. If you must generate from a `long` range including `Long.MAX_VALUE`, design an algorithm handling each case or use wider numeric structures and unbiased sampling; prefer the **half-open `long` `[origin,bound)`** model in application APIs whenever possible.

Some use cases only need a `long` in `[0,Long.MAX_VALUE)`, in which case `rng.nextLong(Long.MAX_VALUE)` suffices, though it **excludes `Long.MAX_VALUE`**.

## 9. Why should you not build a range manually with modulo?

Common mistake:

```java
int result = min + (rng.nextInt() % (max - min));
```

Problems: modulo of a negative number can be negative, subtraction can overflow, and distribution can be skewed. Even replacing `nextInt()` with `Math.abs(nextInt())` does not solve `Integer.MIN_VALUE` and modulo bias.

When `[origin,bound)` is needed, write:

```java
int result = ThreadLocalRandom.current().nextInt(origin, bound);
```

This is a method-body snippet with two validated bounds. The library handles range constraints to uphold the contract.

### 9.1. Is nextInt(origin,bound) perfectly uniform?

The Javadoc uses **pseudorandom/uniformly distributed** phrasing for integer overloads. In reality, a PRNG is a deterministic algorithm from an internal seed, not a physical random source. Bounded sampling avoids bias caused by faulty manual modulo, but it does not turn the generator into a source with cryptographic entropy.

### 9.2. Do not use a random range to guarantee uniqueness

If you call `rng.nextInt(1,1_000_001)` a million times, results **can repeat**. A range with a million possibilities does not mean drawing a million times yields a million distinct values. If uniqueness is needed, track used values or pick a suitable permutation/ID generator algorithm.

## 10. Complete Java 17+ program: checking every range kind

**File: `RangeBasicsDemo.java`**

To test the contract **without printing non-deterministic random values**, the program draws 50,000 samples and reports only range conditions. It uses:

- `nextInt(1,7)` for dice.
- `nextInt(-10,11)` for negative and positive integers.
- `nextLong(1_000_000_000_000L,1_000_000_000_101L)` for a large `long` domain.
- `nextFloat(-1.5f,2.5f)`.
- `nextDouble(-2.0,5.0)` and `nextDouble()`.

```java
import java.util.concurrent.ThreadLocalRandom;

public class RangeBasicsDemo {
    public static void main(String[] args) {
        ThreadLocalRandom rng = ThreadLocalRandom.current();
        boolean dice = true, signed = true, large = true;
        boolean floats = true, doubles = true, unit = true;
        final int samples = 50_000;

        for (int i = 0; i < samples; i++) {
            int d = rng.nextInt(1, 7);
            int n = rng.nextInt(-10, 11);
            long largeValue = rng.nextLong(
                    1_000_000_000_000L, 1_000_000_000_101L);
            float f = rng.nextFloat(-1.5f, 2.5f);
            double x = rng.nextDouble(-2.0, 5.0);
            double u = rng.nextDouble();

            dice &= 1 <= d && d < 7;
            signed &= -10 <= n && n < 11;
            large &= 1_000_000_000_000L <= largeValue &&
                    largeValue < 1_000_000_000_101L;
            floats &= -1.5f <= f && f < 2.5f;
            doubles &= -2.0 <= x && x < 5.0;
            unit &= 0.0 <= u && u < 1.0;
        }

        System.out.println("samples = " + samples);
        System.out.println("dice in [1, 7) = " + dice);
        System.out.println("signed int in [-10, 11) = " + signed);
        System.out.println("long in target range = " + large);
        System.out.println("float in [-1.5, 2.5) = " + floats);
        System.out.println("double in [-2.0, 5.0) = " + doubles);
        System.out.println("unit double in [0, 1) = " + unit);
    }
}
```

Compile and run:

```bash
javac --release 17 RangeBasicsDemo.java
java RangeBasicsDemo
```

**Verified stdout on Windows/JDK 24, code using Java 17 APIs:**

```text
samples = 50000
dice in [1, 7) = true
signed int in [-10, 11) = true
long in target range = true
float in [-1.5, 2.5) = true
double in [-2.0, 5.0) = true
unit double in [0, 1) = true
```

### 10.1. What the demo proves

- Overloads are invoked with valid Java syntax.
- All observed samples obey the specified ranges.
- Output consists of **stable** properties, independent of which random numbers are drawn on each run.
- `int`/`long`/`float`/`double` types and numeric literals use appropriate suffixes.

This is **not** a statistical proof that the generator has a perfect distribution. A finite test cannot prove all cases of a PRNG; it confirms key invariants of the code.

### 10.2. Why not print a die value?

Because it can change on every run. If a README listed `dice=4` as fixed stdout for `ThreadLocalRandom`, learners might mistakenly think that result is guaranteed. This lesson prints only properties the API must satisfy.

### 10.3. What does the loop length signify?

50,000 is an illustrative trial count, not a threshold proving correctness or a minimum every application must run. Real application tests should pick sample counts based on test duration and bugs targeted, and should include boundary/unit tests.

## 11. Complete Java 17+ program: inclusive int without upper-bound overflow

**File: `InclusiveIntRangeDemo.java`**

The example shows a `[minimum,maximum]` helper for **any `int` values**, including bounds with `Integer.MIN_VALUE` and `Integer.MAX_VALUE`.

```java
import java.util.concurrent.ThreadLocalRandom;

public class InclusiveIntRangeDemo {
    static int nextInclusive(int minimum, int maximum) {
        if (minimum > maximum) {
            throw new IllegalArgumentException("minimum > maximum");
        }
        if (minimum == maximum) return minimum;
        return (int) ThreadLocalRandom.current()
                .nextLong((long) minimum, (long) maximum + 1L);
    }

    public static void main(String[] args) {
        boolean singleton = nextInclusive(42, 42) == 42;
        boolean maxSupported = true;
        boolean minSupported = true;
        boolean fullIntSupported = true;

        for (int i = 0; i < 10_000; i++) {
            int high = nextInclusive(
                    Integer.MAX_VALUE - 2, Integer.MAX_VALUE);
            int low = nextInclusive(
                    Integer.MIN_VALUE, Integer.MIN_VALUE + 2);
            int whole = nextInclusive(
                    Integer.MIN_VALUE, Integer.MAX_VALUE);
            maxSupported &= high >= Integer.MAX_VALUE - 2;
            minSupported &= low <= Integer.MIN_VALUE + 2;
            fullIntSupported &=
                    whole >= Integer.MIN_VALUE && whole <= Integer.MAX_VALUE;
        }

        boolean reversedRejected = false;
        try {
            nextInclusive(9, 8);
        } catch (IllegalArgumentException expected) {
            reversedRejected = true;
        }

        System.out.println("singleton = " + singleton);
        System.out.println("upper int endpoint safe = " + maxSupported);
        System.out.println("lower int endpoint safe = " + minSupported);
        System.out.println("whole int range safe = " + fullIntSupported);
        System.out.println("reversed range rejected = " + reversedRejected);
    }
}
```

Run:

```bash
javac --release 17 InclusiveIntRangeDemo.java
java InclusiveIntRangeDemo
```

**Verified stdout on Windows/JDK 24:**

```text
singleton = true
upper int endpoint safe = true
lower int endpoint safe = true
whole int range safe = true
reversed range rejected = true
```

### 11.1. Why use nextLong for an int helper?

- The `maximum+1` bound is computed **after casting to `long`**, so it never overflows.
- `long` has enough room to represent the entire `int` range.
- Results in `[minimum,maximum]` always lie within the `int` domain.
- The `minimum==maximum` case returns that value directly.
- The `min>max` case is explicitly rejected.

### 11.2. Is the demo guaranteed to generate Integer.MAX_VALUE?

No. The "upper int endpoint safe" check verifies that **every observed sample lies in range**, without requiring that the exact upper endpoint appeared. If a range has three values, the probability of drawing `MAX` in one trial is around `1/3` under a uniform model, but there is no guarantee a specific number of trials will hit `MAX`.

### 11.3. Why does checking whole >= MIN && whole <= MAX look obvious?

Because `whole` is an `int`, both conditions are trivially `true`; that line makes **the full domain** explicit and proves the helper does not throw an exception at extreme bounds. To test distribution algorithms, you must design a different test rather than relying on those two comparisons.

### 11.4. When to use nextInt directly instead of the helper?

If the business API can accept `[origin,bound)`, call `nextInt(origin,bound)` directly — less code, no extra helper, and less chance of misunderstanding. The inclusive helper is only useful when **the business contract truly uses both endpoints inclusive**.

## 12. Using ranges for element selection and retry delays

Number ranges are usually one step in an application algorithm, not the final goal.

### 12.1. Randomly picking an element from a List

For a non-empty list, valid indices are `[0,size)`:

```java
static <T> T choose(List<T> items) {
    if (items.isEmpty()) {
        throw new IllegalArgumentException("No choices");
    }
    int index = ThreadLocalRandom.current().nextInt(items.size());
    return items.get(index);
}
```

This is a Java 17+ method with `java.util.List` and `ThreadLocalRandom` imported.

**Important:** if the list is added to or removed from by another thread between calling `size()` and `get(index)`, a race/`IndexOutOfBoundsException` can still occur. The RNG does not lock the list for you. Use an immutable snapshot, proper synchronization, or thread-safe collection APIs as needed.

### 12.2. Jitter with lower and upper bounds

If you want random `150` to `350` ms **inclusive on both ends**:

```java
long delayMs = ThreadLocalRandom.current().nextLong(150L, 351L);
```

351 will not appear. Random jitter helps spread out retry timing, but **does not replace** deadlines, backoff, rate limits, and max retry counts. Do not call `Thread.sleep()` en masse in request threads for backoff when the architecture provides a suitable scheduler/async API.

### 12.3. Sampling by probability

To select with target probability `p` in `[0,1]`:

```java
boolean chosen = ThreadLocalRandom.current().nextDouble() < p;
```

Here `p` must be validated: finite, `0.0 <= p <= 1.0`. If `p=0`, the result is always `false`; if `p=1`, always `true`. With `p=0.25`, it does **not** mean every 100 trials yields exactly 25; observed ratios vary.

### 12.4. Complete example code for the three cases

**File: `RangeApplicationsDemo.java`**

```java
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;

public class RangeApplicationsDemo {
    static <T> T choose(List<T> items) {
        if (items.isEmpty()) {
            throw new IllegalArgumentException("No choices");
        }
        int index = ThreadLocalRandom.current().nextInt(items.size());
        return items.get(index);
    }

    static boolean selectWithProbability(double probability) {
        if (!Double.isFinite(probability) ||
                probability < 0.0 || probability > 1.0) {
            throw new IllegalArgumentException("Invalid probability");
        }
        return ThreadLocalRandom.current().nextDouble() < probability;
    }

    public static void main(String[] args) {
        boolean validDelay = true;
        for (int i = 0; i < 10_000; i++) {
            long delay = ThreadLocalRandom.current()
                    .nextLong(150L, 351L);
            validDelay &= delay >= 150L && delay < 351L;
        }

        boolean emptyRejected = false;
        try {
            choose(List.<String>of());
        } catch (IllegalArgumentException expected) {
            emptyRejected = true;
        }

        boolean invalidProbabilityRejected = false;
        try {
            selectWithProbability(Double.NaN);
        } catch (IllegalArgumentException expected) {
            invalidProbabilityRejected = true;
        }

        System.out.println("single choice = " + choose(List.of("only")));
        System.out.println("delay in [150, 351) = " + validDelay);
        System.out.println("probability zero = " + selectWithProbability(0.0));
        System.out.println("probability one = " + selectWithProbability(1.0));
        System.out.println("empty list rejected = " + emptyRejected);
        System.out.println("NaN probability rejected = " +
                invalidProbabilityRejected);
    }
}
```

Run:

```bash
javac --release 17 RangeApplicationsDemo.java
java RangeApplicationsDemo
```

**Verified stdout on Windows/JDK 24:**

```text
single choice = only
delay in [150, 351) = true
probability zero = false
probability one = true
empty list rejected = true
NaN probability rejected = true
```

### 12.5. Why pick a single-element list for stdout?

With `List.of("only")`, every valid choice is `"only"`, so output is **deterministic** even though the index is still generated via the RNG. This is better than printing a random element from a large list and claiming fixed stdout.

### 12.6. Why use Double.isFinite?

`NaN` and `±Infinity` have special comparison semantics. Specifically, every comparison `NaN < p` or `NaN > p` is `false`, so writing only:

```java
if (p < 0 || p > 1) throw new IllegalArgumentException();
```

lets `NaN` **slip through**. Use `!Double.isFinite(p)` or equivalent validation to reject `NaN` and `Infinity`.

### 12.7. Do not treat probability as a hard quota

A 5% sample using `nextDouble()<0.05` **does not guarantee** the total selected count equals 5% in a finite set. If you must select **exactly K out of N**, you need a count-based sampling or permutation algorithm, not an independent probability check on each element.

## 13. Generating numbers in a multithreaded environment

When multiple workers need numbers in a range, each worker should obtain:

```java
ThreadLocalRandom rng = ThreadLocalRandom.current();
```

**inside the worker**. Do not pass an `rng` reference from `main` into other tasks. This follows the thread-confined usage recommended by Java documentation and avoids forcing workers to contend on a shared `Random` instance.

### 13.1. Do not use a shared mutable sum to "test" randomness

Anti-pattern:

```java
static long sum = 0;
...
sum += ThreadLocalRandom.current().nextInt(1, 7);
```

This is **buggy code when multiple threads modify `sum` without synchronization**; the addition has a data race even though the generator is thread-safe. The bug is in the **shared result**, not in Random.

Compute a local sum per task and merge after `Future.get()`, or use a synchronization primitive if a shared counter is needed.

### 13.2. Each worker can draw the same number as another worker

Even with two workers using separate generators, both can return 4, or return the same `long`. The API **does not guarantee uniqueness** across threads. If non-duplicate codes are required, use a separate ID allocation/protocol.

### 13.3. Results are not fixed across thread scheduling

A thread pool may run a task on a different thread across runs. `ThreadLocalRandom` manages state per **thread**, not per task ID. Therefore unit tests needing exact replay should use a dedicated task-seeded generator, not assert a specific number from `current()`.

## 14. Complete Java 17+ program: multiple workers generating numbers in the same range

**File: `ParallelRangeAuditDemo.java`**

The program has 4 workers, each generating 20,000 `long` values in **[-100,101)**, i.e., −100 to 100 inclusive. Each worker obtains its own `rng` via `current()` and returns an `Audit` record. `main` waits on all four Futures and aggregates.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public class ParallelRangeAuditDemo {
    private static final int WORKERS = 4;
    private static final int DRAWS_PER_WORKER = 20_000;
    private record Audit(int count, boolean valid, long sum) {}

    private static Audit generate() {
        ThreadLocalRandom rng = ThreadLocalRandom.current();
        long sum = 0L;
        boolean valid = true;
        for (int i = 0; i < DRAWS_PER_WORKER; i++) {
            long n = rng.nextLong(-100L, 101L);
            valid &= n >= -100L && n < 101L;
            sum += n;
        }
        return new Audit(DRAWS_PER_WORKER, valid, sum);
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(WORKERS);
        try {
            List<Future<Audit>> futures = new ArrayList<>();
            for (int i = 0; i < WORKERS; i++) {
                futures.add(pool.submit(ParallelRangeAuditDemo::generate));
            }

            int totalCount = 0;
            long totalSum = 0L;
            boolean allValid = true;
            for (Future<Audit> future : futures) {
                Audit audit = future.get(5, TimeUnit.SECONDS);
                totalCount += audit.count();
                totalSum += audit.sum();
                allValid &= audit.valid();
            }

            System.out.println("workers = " + WORKERS);
            System.out.println("total draws = " + totalCount);
            System.out.println("all values in [-100, 101) = " + allValid);
            System.out.println("sum within possible range = " +
                    (totalSum >= -100L * totalCount &&
                     totalSum <= 100L * totalCount));
            System.out.println("all futures collected = " +
                    (futures.size() == WORKERS));
        } finally {
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Run:

```bash
javac --release 17 ParallelRangeAuditDemo.java
java ParallelRangeAuditDemo
```

**Verified stdout on Windows/JDK 24:**

```text
workers = 4
total draws = 80000
all values in [-100, 101) = true
sum within possible range = true
all futures collected = true
```

### 14.1. Why does output not print the specific sum?

The random sum changes on every run. What is deterministic is: `4 workers × 20,000 numbers = 80,000`; each number is in `[-100,100]`; hence the sum lies in `[-8,000,000, 8,000,000]`. `main` prints **a condition** on the sum, rather than printing a sum value meant to stay fixed.

### 14.2. Why call current() inside generate?

Because `generate()` runs on a worker thread. Each worker uses the current thread's RNG. Calling `current()` in `main` and capturing the reference in a lambda would violate the Javadoc's thread-local usage guidance.

### 14.3. Why use Future.get with a deadline?

`future.get(5,SECONDS)` waits for task completion or throws an exception on failure/timeout. This is far better than `Thread.sleep(100)` followed by reading shared variables with no synchronization guarantees.

If the system is overloaded, the demo may time out instead of printing all five lines; that is a failure per the chosen deadline, not misbehavior by the PRNG.

### 14.4. Where is the total-statistics aggregation safe?

Workers update **local sums**. `main` adds to `totalSum` only after retrieving each `Future`, so no two threads ever write `totalSum` concurrently. Memory safety and aggregation correctness come from ownership and `Future` design, not from randomness.

## 15. Generating streams of random numbers in a range

`ThreadLocalRandom` provides APIs that create streams of pseudorandom numbers. Example on the **same thread**:

```java
int[] draws = ThreadLocalRandom.current()
        .ints(10, 1, 7)
        .toArray();
```

This is a method-body snippet. It creates 10 `int` samples in `[1,7)`. There is no guarantee they are distinct.

For `long` and `double`:

```java
long[] ids = ThreadLocalRandom.current()
        .longs(5, 100L, 200L)
        .toArray();

double[] samples = ThreadLocalRandom.current()
        .doubles(5, 0.0, 1.0)
        .toArray();
```

This is a method-body snippet. The `ints(streamSize,origin,bound)`, `longs(streamSize,origin,bound)`, and `doubles(streamSize,origin,bound)` overloads are current APIs. If `streamSize < 0`, handle `IllegalArgumentException`; invalid bounds also report errors.

### 15.1. Lazy and effectively unlimited

There are overloads returning **effectively unlimited** streams:

```java
int first = ThreadLocalRandom.current().ints(1, 7)
        .findFirst().orElseThrow();
```

This is a method-body snippet. If you want a specific count from an unlimited stream, use `limit(N)` or an equivalent limiting operator. Do **not** call `toArray()` on an unlimited stream without a limit: it can run forever or run out of memory.

### 15.2. Should you use parallel() on a single ThreadLocalRandom's stream?

For ordinary needs, do not turn a stream from a single `ThreadLocalRandom.current()` into a parallel stream and rely on one instance being used from multiple threads. The Javadoc advises obtaining `current()` and calling its methods on the **current thread**. If parallel generation is truly needed, have each task call `ThreadLocalRandom.current()` inside its executing thread, as shown in Section 14; or use a splittable generator with proper ownership.

### 15.3. When is a for loop clearer than a stream?

If you only need one number, `nextInt(origin,bound)` is shortest. When doing complex calculations on a single thread, a `for` loop with a local `rng` is easy to control. Use a stream when it makes the pipeline read more clearly; do not assume streams always outperform `for` loops in throughput.

## 16. Choosing random values for application data

### 16.1. Indices and list sizes

Pick `rng.nextInt(list.size())` after ensuring the list is **non-empty** and not mutated concurrently without synchronization between `size` and `get`. If the list has one element, the index is always 0. If order is unnecessary, choose from an immutable snapshot.

### 16.2. Picking a bucket from 0 to bucketCount−1

```java
if (bucketCount <= 0) {
    throw new IllegalArgumentException("bucketCount must be positive");
}
int bucket = ThreadLocalRandom.current().nextInt(bucketCount);
```

This is a method-body snippet with `bucketCount` defined. If weighted buckets are needed, uniform index distribution is **not appropriate**; use a weighted sampling algorithm with proper bounds and precision.

### 16.3. Choosing a future point in time

To jitter a duration, generate a **duration delta** within a small verified range and add it with controlled addition:

```java
long jitterMillis = ThreadLocalRandom.current().nextLong(100L, 501L);
```

Avoid computing large timestamps directly with `nowMillis + jitterMillis` if overflow is a risk. For real wall-clock times, `java.time.Duration`, `Instant`, and `Math.addExact` or boundary-checked time APIs can be clearer.

### 16.4. Generating simulated coordinates

For example, `nextDouble(-90.0,90.0)` produces latitudes **less than 90.0**, excluding 90.0. If the business model requires both poles exact or uniform distribution over Earth's surface area, you cannot simply pick latitude/longitude uniformly over intervals and conclude the sample is uniform by area. You must choose a distribution suited to the problem's nature.

### 16.5. Monetary amounts should not be arbitrarily generated with double

If simulating currency values in `0.01` increments, consider generating integer **smallest units** (e.g., cents) and converting to `BigDecimal` or appropriate exact arithmetic. Generating `nextDouble(min,max)` and casting/rounding arbitrarily can introduce bias and floating-point inaccuracies at currency boundaries.

### 16.6. Generating numbers with excluded values

If you only want numbers in `[1,10)` **except 5**, you cannot call a simple overload expecting it to know exclusions. Use rejection sampling when the excluded ratio is small, or build a list of valid values and pick an index. When the excluded set is large, looping until a valid value hits can be very slow; better distribution/data-structure design is needed.

## 17. Exceptions, argument checks, and observability

| Call/situation | Behavior |
| --- | --- |
| `nextInt(0)` | `IllegalArgumentException` |
| `nextInt(-1)` | `IllegalArgumentException` |
| `nextInt(5,5)` | `IllegalArgumentException` |
| `nextInt(9,3)` | `IllegalArgumentException` |
| `nextLong(0L)` | `IllegalArgumentException` |
| `nextLong(12L,12L)` | `IllegalArgumentException` |
| `nextDouble(0.0)` | `IllegalArgumentException` (non-positive bound) |
| `nextFloat(-1.0f,1.0f)` | Valid |
| `nextDouble(Double.NaN,1.0)` | `IllegalArgumentException` |
| `nextDouble(0.0,Double.POSITIVE_INFINITY)` | `IllegalArgumentException` |
| `nextFloat(Float.NEGATIVE_INFINITY,1.0f)` | `IllegalArgumentException` |
| `ThreadLocalRandom.current().setSeed(42L)` | `UnsupportedOperationException` |
| Empty list and calling `rng.nextInt(list.size())` | `IllegalArgumentException` |
| Inclusive `int` helper with `minimum > maximum` | Helper should throw `IllegalArgumentException` |

Errors caused by **invalid bounds** should not be broadly caught and silently turned into 0. The value 0 may be a valid business output, leaving the caller unaware of misconfiguration.

### 17.1. Validate right at the boundary

If bounds arrive from requests/config, fail clearly:

```java
static int randomIndex(int size) {
    if (size <= 0) {
        throw new IllegalArgumentException("size must be positive");
    }
    return ThreadLocalRandom.current().nextInt(size);
}
```

This is a Java 17+ method with `ThreadLocalRandom` imported.

### 17.2. Do not use unbounded retries for invalid bounds

A `nextInt(5,5)` call is **always invalid** because the interval is empty. Repeating it a million times will only throw an error a million times. Fix validation or business configuration rather than retrying hoping it becomes valid next time.

### 17.3. Logging should not leak sensitive values

If generating test data or jitter, log configured bounds, call counts, and failures when needed for diagnostics; do not log tokens/passwords/secrets. More importantly: **`ThreadLocalRandom` is not a source for generating secrets in the first place**.

## 18. Random generation without security guarantees

`ThreadLocalRandom` produces **pseudorandom values**, not cryptographically secure randomness. It suits simulation, load sampling, jitter, and non-security selections. It is **not** suitable for generating session tokens, reset-password tokens, OTPs, or sensitive nonces/key material.

Security-sensitive cases must use `java.security.SecureRandom`:

```java
SecureRandom secure = new SecureRandom();
byte[] token = new byte[32];
secure.nextBytes(token);
```

This is a snippet with `import java.security.SecureRandom;`. Outputs must be handled safely per authentication/token protocol; choosing `SecureRandom` alone does not replace expiration, storage/anti-replay, or access controls.

### 18.1. Randomness in a range does not create unique IDs

Values in a finite range can collide, even when the generator has good statistical quality. If unique IDs are needed, use an allocation/sequence/UUID strategy with collision analysis and explicit system requirements. Do not assume picking a large `long` range means "unique guaranteed."

### 18.2. Randomness in a range does not create absolute fairness for every sample

For betting, reward allocation, lotteries, or anti-fraud business rules, appropriate algorithms, entropy sources, auditing, and security design are required. `nextInt(origin,bound)` does not replace an entire fairness/security protocol.

## 19. Reproducing results when testing specific values

`ThreadLocalRandom` does not support `setSeed` for callers to control the sequence. If a unit test needs a specific expected sequence, use `new Random(seed)`, `new SplittableRandom(seed)`, or a `RandomGenerator` supporting a chosen seed/algorithm.

In Java 17:

```java
import java.util.Random;
import java.util.random.RandomGenerator;

static int roll(RandomGenerator rng) {
    return rng.nextInt(1, 7);
}

// Inside a test method:
int value = roll(new Random(2026L));
```

This is a **snippet** combining imports/method/call; it is not a standalone file because the call must sit inside a method/initializer. Using the `RandomGenerator` interface lets the application distinguish a **production RNG** from a **seeded test RNG** without rewriting business logic.

### 19.1. Do not share every seeded generator across multiple threads

A `java.util.Random` instance has a thread-safety contract but can contend; a `SplittableRandom` instance is **not** thread-safe for shared concurrent use. If you want replay by task ID, create a dedicated generator per task with a designed seed mapping and preserve call ordering.

### 19.2. Range testing differs from distribution testing

- **Range test:** all values lie in `[origin,bound)`, without requiring hitting every value.
- **Boundary test:** invalid bounds are rejected; extreme bounds do not overflow.
- **Distribution test:** checks statistical properties over a large enough sample count, with proper error margins/hypothesis tests.
- **Reproducibility test:** same seed + same generator algorithm + same call sequence → expected output.
- **Concurrency test:** multiple workers complete without races during aggregation.

Do not use a test of 10 or 20 samples to assert "each value must appear at least once" or an exact uniform distribution.

## 20. Testing boundary values systematically

An instructive test matrix:

| Input | Expectation |
| --- | --- |
| `nextInt(1)` | Always 0 |
| `nextInt(1,2)` | Always 1 |
| `nextInt(-1,1)` | Only -1 or 0 |
| `nextInt(Integer.MIN_VALUE,Integer.MAX_VALUE)` | Valid; result < MAX |
| `nextInt(0)` | `IllegalArgumentException` |
| `nextInt(3,3)` | `IllegalArgumentException` |
| `nextInt(4,-4)` | `IllegalArgumentException` |
| `nextLong(0L,1L)` | Always 0L |
| `nextLong(Long.MIN_VALUE,Long.MAX_VALUE)` | Valid; excludes MAX |
| `nextDouble(0.0,1.0)` | `0 <= r < 1` |
| `nextDouble(-1.0,1.0)` | `-1 <= r < 1` |
| `nextDouble(Double.NaN,1.0)` | `IllegalArgumentException` |
| `nextDouble(0.0,Double.POSITIVE_INFINITY)` | `IllegalArgumentException` |
| `nextFloat(-2.0f,3.0f)` | `-2 <= r < 3` |
| Inclusive helper `nextInclusive(42,42)` | Always 42 |
| Inclusive helper `nextInclusive(MAX-2,MAX)` | No overflow, result in range |
| Inclusive helper `nextInclusive(9,8)` | `IllegalArgumentException` |

### 20.1. Do not force tests to hit endpoints

A generator can be valid while a trial has not yet drawn `origin` or the value near `bound`. If you need to verify endpoints **can** appear, design a clear test-double/sampling strategy rather than looping randomly until it hits and treating the wait count as a pass criterion.

### 20.2. Very small ranges are easy to verify

- `[5,6)` only returns 5.
- `[-1,1)` only returns -1 or 0.
- `[0.0,1.0)` is the standard floating-point range, without requiring every value to appear.
- `[7,7)` is an empty range with no valid values: the API must report an error.

### 20.3. Large integer ranges are still valid

Java can generate numbers in `[Integer.MIN_VALUE,Integer.MAX_VALUE)` using the two-bound overload; do not subtract `origin` from `bound` in `int` yourself and claim "unusable." The **overload contract** itself differs from manual formulas that can overflow.

## 21. Performance: measure after code is correct

`ThreadLocalRandom` is often a good choice when multiple threads generate non-security numbers. However, performance involves many factors:

- Number of RNG calls per task.
- Concurrent active workers and CPU cores.
- Whether a shared `Random` actually experiences contention.
- Cost of updating data structures after generating numbers.
- Synchronization in result aggregation.
- JVM JIT, GC, hardware, and system load.
- Differences among bounded `int`, `long`, and floating-point generation.

### 21.1. Fair benchmarking

Compare variants with the same thread count, same `nextX` type, same range, and same result consumption:

1. Shared `Random` instance.
2. `ThreadLocalRandom.current()` in each worker.
3. A dedicated `Random` per worker.
4. If applicable: a dedicated `SplittableRandom` per task.

Use JMH, warm-up, multiple iterations/forks, and measure throughput/tail latency. Do not print to stdout in hot loops, and do not allocate `new Random()` per sample in one variant while reusing instances in others.

### 21.2. RNGs do not fix data races in result data

Even with a safe generator, if workers concurrently append to an unsynchronized `ArrayList` or write `counter++`, results can still be corrupted. Generate locally, return results via `Future`, or use appropriate collections/atomics. Do not blame all concurrency bugs on the RNG.

### 21.3. Do not benchmark with the four examples above

The programs above aim to **verify range and concurrency contracts**, not test speed. Do not infer from fast demo completion that `ThreadLocalRandom` has a fixed speedup factor. When writing performance reports, state hardware, JVM version, inputs, and measurement methodology.

## 22. Common bugs and fixes

**1. "`nextInt(1,6)` rolls a 1..6 die."** Wrong: only 1..5. Use `[1,7)`.

**2. "The upper bound of `nextInt(origin,bound)` is inclusive."** Wrong; `bound` is exclusive.

**3. "`nextInt(0)` returns 0."** Wrong; `bound` must be positive.

**4. "Range `[5,5)` returns 5."** Wrong; empty range, `IllegalArgumentException`.

**5. "Cannot generate negative numbers with ThreadLocalRandom."** Wrong; use a negative `origin`.

**6. "Can use `nextInt(-10,10)` to generate -10..10 inclusive."** Wrong; cannot return 10.

**7. "Range width can always be computed in int."** Wrong; `bound-origin` can overflow.

**8. "`Math.abs(nextInt())` is always non-negative."** Wrong at `Integer.MIN_VALUE`.

**9. "Taking modulo of a random result is always uniform and valid."** No; can be negative or skew the distribution.

**10. "For inclusive max, just use max+1 in int."** Wrong when `max==Integer.MAX_VALUE`.

**11. "Using long in the inclusive int helper is unnecessary because int is big enough."** No; using `long` safely handles the upper endpoint `MAX`.

**12. "An inclusive long helper only needs max+1L too."** Wrong when `max==Long.MAX_VALUE`.

**13. "`nextLong(100L)` has the same return type as `nextInt(100)`."** No; one returns `long`, one returns `int`.

**14. "`nextDouble(0.0,1.0)` can return 1.0."** No, `bound` is exclusive.

**15. "Negative origin breaks nextFloat/nextDouble."** Wrong; fine as long as bounds are finite and `origin < bound`.

**16. "`NaN` is a valid bound because it is a double."** Wrong; finite bounds are required.

**17. "`Infinity` is a valid bound because it is larger than all numbers."** Wrong for bounded `float`/`double` overloads.

**18. "Just checking `p<0 || p>1` validates NaN."** Wrong; `NaN` slips past both checks.

**19. "Probability 0.25 guarantees exactly 25 selections out of 100."** No; it is a probability, not a quota.

**20. "Picking a random index does not need an empty-list check."** Wrong; `size=0` makes `bound` invalid.

**21. "Modifying a concurrent list while calling size/get is still safe."** Not necessarily; ownership/snapshot/synchronization is needed.

**22. "ThreadLocalRandom is a cryptographic generator."** Wrong; use `SecureRandom` for secrets.

**23. "A random number in a wide range is always unique."** Wrong; collisions are normal.

**24. "`current()` creates a new thread."** Wrong; gets the generator for the current thread.

**25. "Getting one ThreadLocalRandom instance in main and sharing it with a pool is standard."** Wrong; obtain `current()` inside each worker.

**26. "`ThreadLocalRandom.setSeed` gives deterministic tests."** Wrong; `UnsupportedOperationException`.

**27. "A task always receives the same random sequence regardless of which worker runs it."** No; state is per-thread.

**28. "You can print random values in sample stdout and expect learners to see the exact numbers."** No, unless using a controlled seeded generator.

**29. "A 10,000-sample range test proves a perfectly uniform distribution."** Wrong; it only checks the observed samples.

**30. "Multiple threads using ThreadLocalRandom makes all other variables thread-safe too."** Wrong; data races on shared mutable state still occur.

**31. "Calling toArray on an unlimited random stream is safe."** No; it must be limited in length.

**32. "A fast RNG definitely makes the entire service faster."** No; benchmark the real bottleneck.

**33. "Security can be improved just by raising the bound very high."** Insufficient; CSPRNG and proper protocols are required.

**34. "Floating-point has infinitely many representable values in `[0,1)`."** Wrong; IEEE-754 has a finite value set.

**35. "An origin value not appearing after 50 draws proves the API excludes the lower bound."** No; `origin` is allowed to appear, not guaranteed in a finite sample count.

## 23. Practice checklist

- [ ] Determined whether the required result type is `int`, `long`, `float`, or `double`?
- [ ] Determined whether the business range is `[min,max)` or `[min,max]`?
- [ ] Aware that the lower bound is inclusive and upper bound is exclusive for `nextX(origin,bound)`?
- [ ] When using only `bound`, ensured `bound > 0`?
- [ ] When using `origin,bound`, ensured `origin < bound`?
- [ ] Handled empty lists before `nextInt(list.size())`?
- [ ] Avoided races if the list can be modified concurrently between `size` and `get`?
- [ ] If `max` is inclusive, chose the right new bound without overflow?
- [ ] If inclusive `int` at `MAX_VALUE` is needed, used a `long` intermediate?
- [ ] Avoided blindly applying `max+1L` at `Long.MAX_VALUE`?
- [ ] Avoided computing `bound-origin` in `int` where overflow is possible?
- [ ] Avoided `Math.abs(nextInt())%bound`?
- [ ] For `float`/`double`, ensured both bounds are finite and properly ordered?
- [ ] For probabilities, rejected `NaN`/`Infinity` and `p` outside `[0,1]`?
- [ ] Understood probabilistic sampling does not guarantee hard quotas?
- [ ] For jitter, enforced min/max bounds, deadlines, and retry policy?
- [ ] Avoided relying on raw random numbers to guarantee uniqueness?
- [ ] Avoided `ThreadLocalRandom` for tokens/nonces/secrets?
- [ ] When security is needed, used `SecureRandom` matching the threat model?
- [ ] In multithreading, called `current()` in the executing worker?
- [ ] Avoided caching `current()` in a singleton field used across threads?
- [ ] Avoided `ThreadLocalRandom.setSeed` for deterministic unit tests?
- [ ] When replay is needed, used a per-task seeded generator and injection?
- [ ] Avoided sharing a mutable `SplittableRandom` instance across multiple threads?
- [ ] Ensured shared counters/results have proper synchronization/ownership?
- [ ] Used Futures/await instead of `sleep` to wait for workers to finish?
- [ ] Asserted ranges/invariants and exceptions in tests instead of fixed random numbers?
- [ ] Included boundary tests for 0, negative, equal, `MAX_VALUE`, and `NaN`?
- [ ] Limited unlimited random streams before terminal operations?
- [ ] Avoided conflating range tests with statistical distribution tests?
- [ ] Benchmarked with real workloads before claiming speedups?
- [ ] Used supported Java SE 17+ APIs rather than copying legacy patterns?

## 24. Self-check questions

**1.** Which API generates an `int` from 0 to 9? — `nextInt(10)`.

**2.** Which API generates a 1 to 6 die roll? — `nextInt(1,7)`.

**3.** Can `nextInt(1,7)` return 7? — No.

**4.** Does `nextInt(5,5)` return any result? — No; throws `IllegalArgumentException`.

**5.** What can `nextInt(-3,3)` return? — -3, -2, -1, 0, 1, or 2.

**6.** Can a negative `origin` be used with `nextLong`? — Yes, if `origin < bound`.

**7.** What should be used to generate a `long` larger than `Integer.MAX_VALUE`? — `nextLong` with `long`-typed bounds.

**8.** What range does `nextDouble()` return? — `[0.0,1.0)`.

**9.** Is the upper bound of `nextDouble(origin,bound)` inclusive? — No.

**10.** Does `nextFloat(origin,bound)` exist in Java 17? — Yes.

**11.** Are `NaN` bounds valid for `Float`/`Double`? — No.

**12.** What happens when calling `nextInt(0)`? — `IllegalArgumentException`.

**13.** Why is `Math.abs(nextInt())%n` dangerous? — `MIN_VALUE` and modulo bias.

**14.** Why not write `width=bound-origin` in `int` when the range is very wide? — It can overflow.

**15.** What is a safe way to generate an `int` in inclusive `[a,b]` with `b=MAX_VALUE`? — Promote bounds to `long`, call `nextLong(a,b+1L)`, and cast when valid.

**16.** Can the same `b+1L` addition be applied for `b=Long.MAX_VALUE`? — No, overflow.

**17.** What can `nextInt(1,2)` return? — Always 1.

**18.** What should be used to pick an index for a `List` of size `N`? — `nextInt(N)` if `N>0`.

**19.** What must be done for an empty list? — Report an error / do not pick an element.

**20.** Does `nextDouble()<0.2` guarantee exactly 20 out of 100 samples? — No.

**21.** How should `probability` be validated? — Finite and `0<=p<=1`.

**22.** How to generate `[150,350]` ms jitter with `nextLong`? — `nextLong(150L,351L)`.

**23.** Where should `ThreadLocalRandom` be obtained in a pool? — In the executing worker thread.

**24.** Does `ThreadLocalRandom.setSeed` work? — No, throws `UnsupportedOperationException`.

**25.** What should be used if a test needs the same seed to produce a fixed sequence? — Seeded `Random`/`RandomGenerator`, with a fixed call order.

**26.** Can `ThreadLocalRandom` be used to generate session secrets? — No, use `SecureRandom`.

**27.** Can two workers both generate 5? — Yes.

**28.** In a multithreaded program, what should be tested? — Task/draw counts, range validity per draw, and proper completion.

**29.** Does testing 50,000 samples prove a perfectly uniform distribution? — No.

**30.** Can `ints(10,1,7)` be used to take 10 samples? — Yes.

**31.** Can `toArray` be called on an unlimited stream without `limit`? — No.

**32.** When should `nextInt` be used directly instead of an inclusive helper? — When the contract allows `[origin,bound)`.

**33.** Is `nextLong(Long.MIN_VALUE,Long.MAX_VALUE)` valid? — Yes; `MAX` is exclusive.

**34.** Why not print random values as fixed expected stdout? — They vary by seed/sequence.

**35.** Is choosing the right range enough to guarantee application safety? — Not yet; concurrency, error handling, data, and security requirements also matter.

## 25. Official Java SE 17 documentation

- [ThreadLocalRandom — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html): `nextInt`, `nextLong`, `nextFloat`, `nextDouble` overloads, inclusive/exclusive bounds, `current()`, `setSeed()`.
- [RandomGenerator — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/random/RandomGenerator.html): common generator contract and bounded APIs.
- [Random — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Random.html): seeded deterministic tests, sequences, and overloads.
- [SplittableRandom — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/SplittableRandom.html): dedicated generators for tasks needing reproducibility.
- [SecureRandom — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): RNG for security purposes.
- [ExecutorService — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): managing worker threads, shutdown, and Futures.
- [Future — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): completion, timeouts, exception propagation.
- [Java Streams — IntStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/IntStream.html): limiting and processing integer streams.

**Remember:** With `ThreadLocalRandom.current()`, choose the overload by **data type** and understand **[origin,bound)**. Generate a 1–6 die with `nextInt(1,7)`, an index for N elements with `nextInt(N)` when `N>0`, and real values with `nextFloat`/`nextDouble` using finite bounds. If business rules require **both min and max inclusive**, adjust bounds carefully; for any `int` range, use a `long` intermediate to avoid overflow at `Integer.MAX_VALUE`. Avoid manual modulo/`Math.abs`, do not expect a finite sample to contain every endpoint, do not use `ThreadLocalRandom` for secrets, and always test **range properties** instead of pinning a fixed random value.