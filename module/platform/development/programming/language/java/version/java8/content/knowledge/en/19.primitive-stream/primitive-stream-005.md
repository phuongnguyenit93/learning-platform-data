# asLongStream, asDoubleStream, and Value Conversions in Primitive Streams

When processing numbers with Java Streams, the element type determines **integer range, floating-point precision, arithmetic type, and result type**. The two methods `asLongStream()` and `asDoubleStream()` let you widen primitive streams without manually boxing elements into `Integer`, `Long`, or `Double`.

In current Java, the three standard primitive stream types are `IntStream`, `LongStream`, and `DoubleStream`. There is no standard `FloatStream` or `ShortStream` in `java.util.stream`. These conversion APIs were introduced in Java 8 and still work on current JDKs; the sample programs in this article run on Java 17+.

This lesson addresses four questions:

1. **What stream type do you currently have?** `IntStream`, `LongStream`, or `DoubleStream`?
2. **What type do you want to convert to?** When to use `asLongStream`, `asDoubleStream`, versus `mapToLong` or `mapToDouble`?
3. **Does the conversion preserve exact values?** `int → long` and `int → double` are exact; `long → double` can lose integer digits.
4. **Does the timing of conversion affect arithmetic?** Yes: computing in `int` before converting to `long` can still overflow prior to conversion.

## 1. Table of Available Conversion Methods

| Source type | Method | Result type | Per-element conversion | Can original value be lost? |
| --- | --- | --- | --- | --- |
| `IntStream` | `asLongStream()` | `LongStream` | Widening `int → long` | No |
| `IntStream` | `asDoubleStream()` | `DoubleStream` | Widening `int → double` | No, each individual `int` value is always represented exactly |
| `LongStream` | `asDoubleStream()` | `DoubleStream` | Widening `long → double` | **Yes**, for some large `long` values |
| `IntStream` | `mapToLong(IntToLongFunction)` | `LongStream` | Computes `long` value via lambda | Depends on arithmetic in lambda |
| `IntStream` | `mapToDouble(IntToDoubleFunction)` | `DoubleStream` | Computes `double` value via lambda | Depends on arithmetic in lambda |
| `LongStream` | `mapToDouble(LongToDoubleFunction)` | `DoubleStream` | Computes `double` value via lambda | Can lose precision |
| `LongStream` | `mapToInt(LongToIntFunction)` | `IntStream` | Narrows to `int` range using a chosen rule | Can lose part of value/overflow range |
| `DoubleStream` | `mapToLong(DoubleToLongFunction)` or `mapToInt(DoubleToIntFunction)` | `LongStream` or `IntStream` | Converts floating-point to integer via custom function | Can lose fractional part or exceed range |

`asLongStream()` and `asDoubleStream()` are **intermediate operations**: they construct a new pipeline without triggering data traversal on their own. Only a terminal operation such as `sum()`, `average()`, `toArray()`, `collect()`, or `forEach()` consumes the pipeline.

There is no `DoubleStream.asLongStream()` or `LongStream.asIntStream()` in the standard API. Narrowing to a smaller range uses `mapToInt`/`mapToLong` with explicit validation policies. `IntStream.asLongStream` cannot be called on a reference `Stream<Integer>`: convert `Stream<Integer>` to a primitive stream first, e.g., via `mapToInt(Integer::intValue)`.

### Widening Differs from Boxing

- `IntStream.asLongStream()`: converts primitive `int` elements to primitive `long`.
- `IntStream.asDoubleStream()`: converts primitive `int` elements to primitive `double`.
- `LongStream.asDoubleStream()`: converts primitive `long` elements to primitive `double`.
- `IntStream.boxed()`: converts primitive `int` to wrapper `Integer`, producing `Stream<Integer>`. This is **boxing**, not numeric widening.
- `IntStream.mapToObj(String::valueOf)`: produces `Stream<String>` via a mapping function, also not `asDoubleStream`.

When you only need standard widening type conversion, `asLongStream/asDoubleStream` expresses the intent concisely and directly. When per-element computation is also needed, use `mapToLong` or `mapToDouble` with a specific transformation.

## 2. `IntStream.asLongStream()`: Exact Integer Widening

`int` is a 32-bit signed integer; `long` is a 64-bit signed integer. Every `int` value fits within `long`, so converting `int → long` **loses no information**. Example:

```java
long x = (long) Integer.MAX_VALUE; // 2147483647L
long y = (long) Integer.MIN_VALUE; // -2147483648L
```

`asLongStream()` applies the equivalent widening to each element:

```java
LongStream longNumbers = IntStream.of(-2, 0, 3).asLongStream();
```

Be careful to **widen before performing addition or multiplication that risks `int` overflow**. If `IntStream.sum()` is called first, the result is already computed in `int`; casting the result to `long` afterward does not recover the true sum.

A common use case is summing counts, quantities, or amounts stored temporarily as `int` where the total may exceed `Integer.MAX_VALUE`:

```java
long total = IntStream.of(2_000_000_000, 2_000_000_000)
        .asLongStream()
        .sum(); // 4_000_000_000L
```

The sum `4_000_000_000L` is outside the `int` range but within `long`. Even so, **`long` also has limits**: `LongStream.sum()` can overflow if the mathematical sum exceeds `long`. Define value bounds and overflow policies, especially for financial values or very large counts.

## 3. `IntStream.asDoubleStream()`: Converting to Floating-Point for Computation

`double` is an IEEE 754 64-bit floating-point type (binary64) with about **53 bits of significand precision**. Because `int` has only 32 signed bits, every `int` integer value converts to `double` **with exact numeric value**. Example:

```java
DoubleStream ds = IntStream.of(-2, 0, 3).asDoubleStream();
// When collected into double[]: [-2.0, 0.0, 3.0]
```

After conversion, you can use `DoubleStream` operations such as `map` with floating-point factors, `sum`, `average`, and `summaryStatistics`. If you simply want the average of integers, `IntStream.average()` **already returns `OptionalDouble`**, so converting to `DoubleStream` is unnecessary:

```java
OptionalDouble mean1 = IntStream.rangeClosed(1, 4).average();
OptionalDouble mean2 = IntStream.rangeClosed(1, 4).asDoubleStream().average();
// Both are OptionalDouble[2.5]
```

Although converting **each individual `int` to `double`** preserves the exact value, subsequent `double` addition, division, and multiplication can still suffer floating-point rounding errors. Do not infer from exact `int → double` conversion that **every calculation on `DoubleStream` is completely exact**.

## 4. `LongStream.asDoubleStream()`: Widening That Can Lose Integer Precision

Every `long` value can be converted to a finite `double`, yet **not every `long` integer is represented exactly** in binary64.

Reason: `long` has 64 signed bits, while the `double` significand provides roughly 53 bits of precision. Integers from `-(2^53)` to `2^53` are all represented exactly; **outside this range**, some integers remain exact while others must be rounded.

Key boundary values:

```text
2^53     = 9007199254740992    (represented exactly as double)
2^53 + 1 = 9007199254740993    (not represented exactly as double)
```

`LongStream.of(9_007_199_254_740_993L).asDoubleStream()` yields an element approximately equal to `9.007199254740992E15`, the value of `2^53`. Casting back to `long` does not yield the original number.

Practical consequences:
- **IDs, sequence numbers, large epoch timestamps, large integer counters**: do not convert to `double` expecting unit-level fidelity.
- **Money in minor units (cents, dong, etc.)**: if exactness is required, prefer keeping `long` within safe bounds or `BigDecimal` with overflow checks. Do not use `asDoubleStream` merely to perform floating-point arithmetic while ignoring exactness requirements.
- **Measurements and statistics accepting approximation**: `double` can be appropriate, provided error tolerances, outliers, and summation behavior are understood.

`asDoubleStream` is purely an element type conversion. It **does not** automatically restore rounded-off digits, nor does it turn floating-point addition into exact integer addition.

## 5. Complete Java 17+ Example: Methods, Result Types, and Empty Sources

Create the file `PrimitiveWideningDemo.java`:

```java
import java.util.Arrays;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class PrimitiveWideningDemo {
    public static void main(String[] args) {
        int[] numbers = {-2, 0, 3};

        System.out.println("int = "
                + Arrays.toString(IntStream.of(numbers).toArray()));
        System.out.println("long = "
                + Arrays.toString(IntStream.of(numbers).asLongStream().toArray()));
        System.out.println("double = "
                + Arrays.toString(IntStream.of(numbers).asDoubleStream().toArray()));

        System.out.println("long to double = "
                + Arrays.toString(
                        LongStream.of(-2L, 3L).asDoubleStream().toArray()));

        System.out.println("average = "
                + IntStream.rangeClosed(1, 4).asDoubleStream().average());
        System.out.println("empty average = "
                + IntStream.empty().asDoubleStream().average());

        System.out.println("ordered = "
                + Arrays.toString(
                        IntStream.rangeClosed(1, 4)
                                .asLongStream()
                                .parallel()
                                .filter(x -> x % 2L == 0)
                                .toArray()));
    }
}
```

Compile/run commands:

```bash
javac -encoding UTF-8 PrimitiveWideningDemo.java
java PrimitiveWideningDemo
```

Verified output:

```text
int = [-2, 0, 3]
long = [-2, 0, 3]
double = [-2.0, 0.0, 3.0]
long to double = [-2.0, 3.0]
average = OptionalDouble[2.5]
empty average = OptionalDouble.empty
ordered = [2, 4]
```

Explanation:

- `toArray()` is a terminal operation; each expression creates **a new Stream** from the `numbers` array.
- `IntStream.asLongStream().toArray()` returns `long[]`, whereas `IntStream.asDoubleStream().toArray()` returns `double[]`. When printed, double elements format as `-2.0`, `0.0`, `3.0`.
- `average()` returns `OptionalDouble` because a Stream can be empty. `OptionalDouble.empty` is a valid result, not an error.
- `parallel()` does not discard the encounter order of an ordered source in `toArray()`; `filter` retains the even numbers 2 and 4. Do not assume all parallel terminal operations print in order: `forEach` makes no ordering guarantee, whereas `forEachOrdered` is designed for ordering requirements.

## 6. Complete Java 17+ Example: Precision Loss and Overflow

Create the file `PrecisionDemo.java`:

```java
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class PrecisionDemo {
    public static void main(String[] args) {
        long n = 9_007_199_254_740_993L; // 2^53 + 1
        double d = LongStream.of(n).asDoubleStream()
                .findFirst()
                .orElseThrow();

        System.out.println("original = " + n);
        System.out.println("asDouble = " + d);
        System.out.println("cast back = " + (long) d);
        System.out.println("same after round trip = " + (n == (long) d));

        int maxInt = Integer.MAX_VALUE;
        double exactInt = IntStream.of(maxInt)
                .asDoubleStream()
                .findFirst()
                .orElseThrow();
        System.out.println("max int exact = " + (exactInt == maxInt));

        System.out.println("int overflow sum = "
                + IntStream.of(2_000_000_000, 2_000_000_000).sum());
        System.out.println("long safe sum = "
                + IntStream.of(2_000_000_000, 2_000_000_000)
                        .asLongStream()
                        .sum());
        System.out.println("double sum = "
                + IntStream.of(2_000_000_000, 2_000_000_000)
                        .asDoubleStream()
                        .sum());
        System.out.println("long overflow sum = "
                + LongStream.of(Long.MAX_VALUE, 1L).sum());
    }
}
```

```bash
javac -encoding UTF-8 PrecisionDemo.java
java PrecisionDemo
```

```text
original = 9007199254740993
asDouble = 9.007199254740992E15
cast back = 9007199254740992
same after round trip = false
max int exact = true
int overflow sum = -294967296
long safe sum = 4000000000
double sum = 4.0E9
long overflow sum = -9223372036854775808
```

**Three phenomena to distinguish:**

1. **Widening `long → double` rounding**: `2^53 + 1` becomes `2^53`. No exception is raised automatically because this is a valid primitive conversion.
2. **`int` sum overflow**: adding two `2_000_000_000` values returns negative `-294967296` under `int` arithmetic. Converting elements to `long` **before summing** returns `4000000000`.
3. **`long` sum can also overflow**: `Long.MAX_VALUE + 1` wraps to `Long.MIN_VALUE` under modular integer arithmetic. `asLongStream` does not give `long` an infinite range.

`IntStream.asDoubleStream().sum()` also gives `4.0E9` in this example because these inputs and sum are still exactly representable, but that is no basis for replacing `long` with `double` for general integer problems.

## 7. Order of Conversion and Operations: "Widen Later" Cannot Fix Prior Overflow

You must choose not only the right target type, but also the right **timing** for conversion.

Consider multiplying `2_000_000_000` by `3`:

```text
Wrong order: int * int → can overflow → asLongStream() preserves the wrong number.
Right order: int → asLongStream() → long * long → yields 6000000000 within long range.
```

Create the file `ConversionOrderDemo.java`:

```java
import java.util.stream.IntStream;

public class ConversionOrderDemo {
    public static void main(String[] args) {
        int n = 2_000_000_000;

        long after = IntStream.of(n)
                .map(x -> x * 3)
                .asLongStream()
                .sum();

        long before = IntStream.of(n)
                .asLongStream()
                .map(x -> x * 3L)
                .sum();

        long direct = IntStream.of(n)
                .mapToLong(x -> x * 3L)
                .sum();

        System.out.println("multiply before widen = " + after);
        System.out.println("widen before multiply = " + before);
        System.out.println("mapToLong = " + direct);
    }
}
```

```bash
javac -encoding UTF-8 ConversionOrderDemo.java
java ConversionOrderDemo
```

```text
multiply before widen = 1705032704
widen before multiply = 6000000000
mapToLong = 6000000000
```

`map(x -> x * 3)` runs on `IntStream`, so multiplication uses `int` and overflows before `asLongStream` runs. `mapToLong(x -> x * 3L)` evaluates the multiplication in the `long` domain; this is the direct approach when both type conversion and calculation are needed.

General rule: **the types in the expression inside the lambda determine the arithmetic**, not merely the downstream stream type. For the same reason, `(long) (a * b)` can still overflow if `a` and `b` are `int`; `(long) a * b` widens one operand before multiplication.

If the calculation can also exceed `long`, use `Math.multiplyExact`/`Math.addExact` to detect overflow where appropriate, or use `BigInteger`/`BigDecimal` depending on the problem domain.

## 8. When to Choose `mapToLong`, `mapToDouble`, `boxed`, or `mapToObj`?

`asLongStream` and `asDoubleStream` simply perform standard Java primitive widening. The `mapTo*` methods are more flexible because the callback can transform each value:

| Purpose | Example |
| --- | --- |
| Only convert `int → long` | `intStream.asLongStream()` |
| Multiply each integer in the `long` domain | `intStream.mapToLong(x -> x * 1000L)` |
| Only convert `int → double` | `intStream.asDoubleStream()` |
| Compute fractions from `int` | `intStream.mapToDouble(x -> x / 4.0)` |
| Only convert `long → double` | `longStream.asDoubleStream()`, may lose precision |
| Divide to change units on `long` | `longStream.mapToDouble(x -> x / 1000.0)`, mind rounding error |
| Pass primitives into APIs requiring wrappers | `intStream.boxed()` / `longStream.boxed()` |
| Create strings or objects per number | `intStream.mapToObj(String::valueOf)` |
| Convert `Stream<Integer>` back to primitive | `streamOfInteger.mapToInt(Integer::intValue)`, watch for null elements |

Example:

```java
double[] quarters = IntStream.of(10, 20)
        .mapToDouble(x -> x / 4.0)
        .toArray();
// [2.5, 5.0]

List<Long> boxed = IntStream.of(5, 6)
        .asLongStream()
        .boxed()
        .toList();
// [5, 6], type List<Long> (Java 16+ Stream.toList)
```

These are **illustrative snippets inside a method** with imports `java.util.List` and `java.util.stream.IntStream`. Use `boxed()` when an API requires wrappers/`Stream<T>`, while keeping numeric pipelines primitive in heavy computation if wrappers are unneeded. `Stream.toList()` exists since Java 16; on Java 8, use `collect(Collectors.toList())` on reference streams.

Distinguish between **casting for API compatibility** and **business transformations**. For example, converting meters to kilometers or cents to major currency units requires explicit division and rounding rules. `asDoubleStream` has no built-in knowledge of desired scales or precision.

## 9. Narrowing Conversions: No `asIntStream`, Data Loss Must Be Decided Explicitly

Going from `long → int` or `double → int/long` is not widening and has no `as...` methods. When narrowing is required, use `mapToInt`/`mapToLong` with a callback and control the outcome.

### 9.1. `long → int`: Casting Can Alter Values

`(int) someLong` keeps only the low 32 bits of the `long` value (per narrowing rules), so numbers outside the `int` range can become negative or different values:

```java
int wrapped = LongStream.of(2_147_483_648L)
        .mapToInt(x -> (int) x)
        .findFirst()
        .orElseThrow();
// wrapped == -2147483648
```

If **data loss is not permitted**, use `Math.toIntExact(long)` (available since Java 8). For values outside the `int` range, it throws `ArithmeticException`, catching data errors instead of silently corrupting values.

```java
int exact = LongStream.of(123L)
        .mapToInt(Math::toIntExact)
        .findFirst()
        .orElseThrow();
// exact == 123
```

### 9.2. `double → int/long`: Truncating Fractions and Handling Special Values

When casting floating-point values to integers:
- Finite numbers with fractions: **truncated toward 0**, e.g., `3.9 → 3` and `-3.9 → -3`; this is not `Math.round`.
- `Double.NaN`: casting to `int` or `long` produces `0`.
- Out-of-range or infinite values: cast results saturate to the target type's extreme bounds (e.g., an overly large positive `double` cast to `int` yields `Integer.MAX_VALUE`).
- Integer target types cannot preserve `NaN`, infinity, or fractional parts; **validate `Double.isFinite`, range bounds, and rounding policy** if the API requires accuracy before converting.

You cannot "repair" precision lost during `long → double` by calling `mapToLong(d -> (long) d)` afterward: the original data was already rounded earlier.

### Complete Java 17+ Example: Widening, Boxing, and Narrowing Together

Create the file `NarrowingDemo.java`:

```java
import java.util.Arrays;
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public class NarrowingDemo {
    public static void main(String[] args) {
        int[] trunc = DoubleStream.of(3.9, -3.9, Double.NaN, 1e100)
                .mapToInt(x -> (int) x)
                .toArray();
        System.out.println("double to int = " + Arrays.toString(trunc));

        int wrapped = LongStream.of(2_147_483_648L)
                .mapToInt(x -> (int) x)
                .findFirst()
                .orElseThrow();
        System.out.println("long to int cast = " + wrapped);

        try {
            LongStream.of(2_147_483_648L)
                    .mapToInt(Math::toIntExact)
                    .sum();
        } catch (ArithmeticException e) {
            System.out.println("toIntExact = ArithmeticException");
        }

        System.out.println("boxed longs = "
                + IntStream.of(5, 6).asLongStream().boxed().toList());
        System.out.println("map numeric = "
                + Arrays.toString(
                        IntStream.of(10, 20)
                                .mapToDouble(x -> x / 4.0)
                                .toArray()));
    }
}
```

```bash
javac -encoding UTF-8 NarrowingDemo.java
java NarrowingDemo
```

```text
double to int = [3, -3, 0, 2147483647]
long to int cast = -2147483648
toIntExact = ArithmeticException
boxed longs = [5, 6]
map numeric = [2.5, 5.0]
```

This example is for **observing the behavior** of casts and exceptions, not a recommendation to silently turn `NaN` or out-of-range numbers into integers. In production systems, enforce validation/rejection policies before `mapToInt`/`mapToLong`.

## 10. Pipeline Behavior: Empty, Lazy, Ordering, and Reuse

### 10.1. Type Conversion Never Manufactures Elements

`IntStream.empty().asLongStream()` returns an empty `LongStream`; `IntStream.empty().asDoubleStream()` and `LongStream.empty().asDoubleStream()` return an empty `DoubleStream`. No spurious `0` or `0.0` appears solely from type conversion.

However, terminal operations have their own rules:

| Empty pipeline | Terminal | Result |
| --- | --- | --- |
| `IntStream.empty().asLongStream()` | `sum()` | `0L` |
| `IntStream.empty().asDoubleStream()` | `sum()` | `0.0` |
| `IntStream.empty().asDoubleStream()` | `average()` | `OptionalDouble.empty()` |
| `LongStream.empty().asDoubleStream()` | `findFirst()` | `OptionalDouble.empty()` |
| `IntStream.empty().asLongStream()` | `findFirst()` | `OptionalLong.empty()` |
| `IntStream.empty().asLongStream()` | `count()` | `0L` |

`OptionalDouble.empty()` and `OptionalLong.empty()` represent **no element**; calling `getAsDouble()` or `getAsLong()` on an empty Optional throws `NoSuchElementException`. Do not confuse "no result" with conversion fabricating a 0 value.

### 10.2. Lazy and Single-Use

`asLongStream`/`asDoubleStream` are intermediate operations. They do not pre-collect all data into a collection and do not run arbitrary business mappers until a terminal operation demands elements. Do not rely on side effects in `peek` or `map` to infer how many times elements are processed: pipeline optimizations may skip unnecessary callbacks or stop early on short-circuiting terminals.

A `Stream` can only be used for a single terminal operation:

```java
IntStream source = IntStream.of(1, 2, 3);
long sum = source.asLongStream().sum(); // 6L
// source.asDoubleStream().sum();       // Invalid: source has already been consumed.
```

Whenever you want another calculation from a reusable source (such as a `List` or array), create a new Stream. Never reuse a consumed or closed pipeline.

### 10.3. Ordering and Parallelism

Widening operations convert elements individually without sorting or reversing them. When the source has an **encounter order**, a pipeline like `IntStream.rangeClosed(1, 4).asLongStream().filter(...).toArray()` preserves the corresponding element order. For unordered sources, do not infer a stable order merely from type conversion.

`parallel()` is an execution mode, not a value-altering rule. However, floating-point arithmetic is not strictly associative like safe-range integer addition; parallel summation grouping can affect rounded digits. Do not enable `parallel()` expecting automatic speedups on small datasets; benchmark and verify precision requirements where applicable.

## 11. Common Design Mistakes

1. **Assuming widening is always exact.** `int → long` and `int → double` preserve every value; `long → double` can round. Widening means converting to a type with a wider representation range, **not promising every source value remains bit-exact**.
2. **Calling `IntStream.sum()` and only then casting to `long`.** `long total = (long) intStream.sum();` can still receive an overflowed `int` value. Widen elements with `asLongStream()` before the terminal operation.
3. **Multiplying in `IntStream.map` before `asLongStream`.** The expression `x * 3` executes in `int` arithmetic; if it overflows, converting to `long` afterward does not help. Widen first or use `mapToLong(x -> x * 3L)`.
4. **Using `asDoubleStream()` for `long` identifiers.** IDs above `double`'s exact integer threshold can collapse into the same value. Keep IDs as `long`/`String`, not floating-point approximations.
5. **Treating `double` as exact decimal currency.** `double` is binary floating-point, cannot represent every decimal fraction exactly, and can round. When accounting precision is required, pick an appropriate representation like `BigDecimal` or integer minor units with explicit rounding/bounds rules.
6. **Confusing boxing and widening.** `boxed()` returns a reference stream like `Stream<Integer>`; `asLongStream()` returns primitive `LongStream`. The output type determines which downstream APIs are available.
7. **Assuming `DoubleStream` has `asLongStream()`.** There is no such automatic narrowing method in the API; use `mapToLong` with explicit policies for fractions, `NaN`, infinities, and bounds.
8. **Unchecked narrowing cast from `long` to `int`.** Values outside the `int` range can flip sign; use `Math.toIntExact` if an exact integer result is required and overflow must be detected.
9. **Treating `sum() == 0` on an empty Stream as a real element.** Terminal `sum` returns the additive identity when empty; use `count`/`Optional` if business logic must distinguish "no data".
10. **Calling `average()` then `getAsDouble()` without checking.** `average()` returns `OptionalDouble`, which has no value for empty sources. Handle `isPresent`/`orElse`/`orElseThrow` per requirements.
11. **Assuming double summation behaves like integer summation.** Even when each `int` converts cleanly, summing many `double` values can suffer rounding and summation-order sensitivity. If exact integer sums are required, use a sufficiently wide integer type or arbitrary-precision arithmetic.
12. **Reusing the same primitive Stream after a terminal operation.** `sum`, `toArray`, and `average` are all terminal operations; create a new pipeline from the source for each additional calculation.

## 12. Choosing Conversions in Practice

| Situation | Recommendation | Reason |
| --- | --- | --- |
| Summing many `int` quantities where total may exceed 2.1 billion | `intStream.asLongStream().sum()` | Widens before summing, keeping exact integers within `long` |
| Converting `int` values to `double` to compute ratios | `asDoubleStream()` or `mapToDouble` | Each `int` converts exactly; floating-point arithmetic may round |
| Only computing the average of `int` values | `intStream.average()` | Directly returns `OptionalDouble` without building a DoubleStream |
| Preserving large `long` IDs | Keep `long` or String | `long → double` does not guarantee preserving every value |
| Multiplying `int` by a large factor needing a `long` result | `mapToLong(x -> x * factorLong)` | Evaluates the expression in the `long` domain |
| Calling an API requiring `Stream<Long>` | `intStream.asLongStream().boxed()` | Widens primitives first, then boxes only where actually needed |
| Converting `long` to `int` when values must stay intact | `longStream.mapToInt(Math::toIntExact)` | Throws an error if outside the `int` range |
| Converting `double` to integer | Validate finiteness, fraction, bounds, then `mapToLong/mapToInt` | Casting truncates fractions and saturates out-of-range values |
| Sums exceeding `long` or money requiring exactness | `BigInteger`/`BigDecimal` after choosing data structure | Primitive streams do not support arbitrary-precision arithmetic |

## 13. Self-Check Exercises

**Question 1.** Does `IntStream.of(Integer.MAX_VALUE).asDoubleStream().findFirst()` lose any integer digits?  
**Answer:** No. Every `int` is represented exactly by `double`. However, subsequent `double` operations can still round.

**Question 2.** Does `LongStream.of(9_007_199_254_740_993L).asDoubleStream()` preserve `2^53 + 1` exactly?  
**Answer:** No. This number rounds to the representable value at `2^53`. Do not use the converted result to compare large integer IDs.

**Question 3.** Why does `IntStream.of(2_000_000_000, 2_000_000_000).sum()` not equal `4_000_000_000`?  
**Answer:** Terminal `sum` on `IntStream` returns `int` and overflows its range. Use `asLongStream().sum()` before summing if the total fits in `long`.

**Question 4.** Is `IntStream.of(2_000_000_000).map(x -> x * 3).asLongStream().sum()` safe?  
**Answer:** No. Multiplication runs in `int` and already overflows before widening. Use `asLongStream().map(x -> x * 3L)` or `mapToLong(x -> x * 3L)`.

**Question 5.** What does `IntStream.empty().asDoubleStream().average()` return?  
**Answer:** `OptionalDouble.empty()`. There is no average value for an empty source.

**Question 6.** Does `DoubleStream.asLongStream()` exist?  
**Answer:** No. Use `mapToLong` with controlled conversion rules; default casting can drop fractional parts or lose information.

**Question 7.** What number does `LongStream.of(2_147_483_648L).mapToInt(x -> (int) x)` produce, and what option detects the error?  
**Answer:** `-2147483648` due to narrowing. Use `mapToInt(Math::toIntExact)` to throw `ArithmeticException` if out of range.

**Question 8.** Is `IntStream.asLongStream()` the same as `IntStream.boxed()`?  
**Answer:** No. The first returns a primitive `LongStream` with `long` elements; the second returns `Stream<Integer>` containing wrappers.

## 14. Key Takeaways

- `IntStream.asLongStream()`: **exact `int → long`** for each element.
- `IntStream.asDoubleStream()`: **exact `int → double`** for each element, though operations on `double` can round.
- `LongStream.asDoubleStream()`: **`long → double` can lose precision**, especially for integers beyond 53 bits of precision.
- **Convert types before operations** if you want operations to run in the wider domain; converting after overflow cannot rescue the value.
- `mapToLong`/`mapToDouble` are for mappings with custom logic; `boxed` is for obtaining wrapper objects; `mapToInt`/`mapToLong` for narrowing require safety policies.
- Empty streams remain empty after type conversion; terminal operations like `sum`/`average` follow their own result rules. Primitive streams are single-use pipelines.
- For integer IDs, currency, and counts requiring exactness, pick types by range and error policy rather than using `double` simply because it can hold large magnitudes.

### Official Java API Documentation Still Applicable

- [`IntStream`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html): `asLongStream`, `asDoubleStream`, `mapToLong`, `mapToDouble`, `boxed`, `sum`, `average`.
- [`LongStream`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/LongStream.html): `asDoubleStream`, `mapToInt`, `mapToDouble`, and terminal operations.
- [`DoubleStream`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/DoubleStream.html): `mapToInt`, `mapToLong`, `sum`, `average`.
- [Java Language Specification — Widening Primitive Conversion](https://docs.oracle.com/javase/specs/jls/se26/html/jls-5.html#jls-5.1.2): `int → long/double`, `long → double` conversions, and precision loss rules.
- [Java Language Specification — Narrowing Primitive Conversion](https://docs.oracle.com/javase/specs/jls/se26/html/jls-5.html#jls-5.1.3): `long → int` and `double → int/long` conversions.
- [`Math.toIntExact`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html): converts `long` to `int` and reports overflow.
