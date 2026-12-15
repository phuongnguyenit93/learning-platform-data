# Random.ints, longs, doubles — Creating Pseudo-Random Number Stream Sources in Java 8

## 1. Overview

In Java 8, `java.util.Random` provides three method groups — **`ints(...)`**, **`longs(...)`**, and **`doubles(...)`** — to generate **primitive streams** of **pseudorandom** values. These are **stream sources**, not methods returning pre-populated lists of numbers.

```java
Random random = new Random();

IntStream a = random.ints(5L, 0, 10);
LongStream b = random.longs(3L, 100L, 200L);
DoubleStream c = random.doubles(4L, 0.0, 1.0);
```

This is an illustrative snippet inside a method, importing `java.util.Random` and types from `java.util.stream`. No terminal operation has run yet, so `a`, `b`, and `c` are **pipelines**, not materialized `List`s or arrays.

**After this lesson, you will:**

1. Distinguish `IntStream`, `LongStream`, `DoubleStream`, and the `Random` overloads.
2. Properly use `streamSize`, `randomNumberOrigin`, and `randomNumberBound`; know **lower bound inclusive, upper bound exclusive**.
3. Understand finite vs. **effectively unlimited** sources, `limit`, `toArray`, `boxed`, `collect`, `sum`, and `average`.
4. Understand **lazy evaluation**, **single-use**, PRNG state, and reproducing results with a seed.
5. Know the causes and fixes for `IllegalArgumentException`, infinite streams, overflow, duplicate values, `double` precision issues, and sharing an RNG in parallel.
6. Distinguish `Random` from `ThreadLocalRandom`, `SplittableRandom`, `SecureRandom`, and the newer `RandomGenerator` API.
7. Choose the right API for simulations, tests, batch processing, sampling, and security needs.

**Module special note:** this covers only knowledge still applicable in modern Java. These Java 8 methods remain supported; newer options are noted by version rather than calling the older APIs obsolete.

## 2. Why Is Random a Stream Source?

`Random` is a stateful **pseudo-random number generator (PRNG)**; generating successive values mutates the generator's state. A Stream created from `Random` describes how values are fed into the pipeline on demand, rather than owning an indexable collection.

```text
Random(seed)
    │
    ├── ints(...)       → IntStream
    ├── longs(...)      → LongStream
    └── doubles(...)    → DoubleStream
                               │
                        map/filter/limit
                      (intermediate, lazy)
                               │
                      toArray/sum/collect
                       (terminal operation)
                               │
                         Result values
```

Example generating a sequence and storing it in an array:

```java
int[] sample = new Random(123L).ints(6L, 0, 10).toArray();
```

`sample` is an **`int[]` array** storing six elements, which can be reused repeatedly. The Stream consumed by `toArray()` is **single-use**; a second terminal operation cannot be called on that same instance.

**Do not confuse:** `ints(6L)` is a finite stream of six numbers; `ints(6, 10)` is an unlimited stream where each value lies in `[6,10)`. The overload signature, not the shared method name, determines parameter meaning.

## 3. Table of the 12 Random Overloads

The three groups each have **four overloads**:

| Method | Return type | Element count | Value range |
| --- | --- | --- | --- |
| `ints()` | `IntStream` | Effectively unlimited | Entire `int` range |
| `ints(long streamSize)` | `IntStream` | `streamSize` | Entire `int` range |
| `ints(int origin, int bound)` | `IntStream` | Effectively unlimited | `origin <= x < bound` |
| `ints(long streamSize, int origin, int bound)` | `IntStream` | `streamSize` | `origin <= x < bound` |
| `longs()` | `LongStream` | Effectively unlimited | Entire `long` range |
| `longs(long streamSize)` | `LongStream` | `streamSize` | Entire `long` range |
| `longs(long origin, long bound)` | `LongStream` | Effectively unlimited | `origin <= x < bound` |
| `longs(long streamSize, long origin, long bound)` | `LongStream` | `streamSize` | `origin <= x < bound` |
| `doubles()` | `DoubleStream` | Effectively unlimited | `0.0 <= x < 1.0` |
| `doubles(long streamSize)` | `DoubleStream` | `streamSize` | `0.0 <= x < 1.0` |
| `doubles(double origin, double bound)` | `DoubleStream` | Effectively unlimited | `origin <= x < bound` |
| `doubles(long streamSize, double origin, double bound)` | `DoubleStream` | `streamSize` | `origin <= x < bound` |

**Finite:** with a valid `streamSize`, the stream is designed to emit exactly that many elements **if the whole stream is traversed**. A pipeline adding `filter` may output fewer elements; a short-circuiting terminal may stop before exhausting the source.

**Effectively unlimited:** overloads without `streamSize` have no natural termination point. Never call `collect(toList())` or `toArray()` on them without a suitable stopping condition.

### Quick Guide to Easily Confused Signatures

```java
rng.ints(10);                 // Ten int values across the entire int range.
rng.ints(10, 20);             // Unlimited count; each number from 10 to 19.
rng.ints(5L, 10, 20);         // Five numbers; each from 10 to 19.

rng.longs(10L);               // Ten long values across the entire long range.
rng.longs(10L, 20L);          // Unlimited; longs from 10 to 19.
rng.longs(5L, 10L, 20L);      // Five longs from 10 to 19.

rng.doubles();                // Unlimited; doubles in [0,1).
rng.doubles(4L);              // Four doubles in [0,1).
rng.doubles(0.2, 0.8);        // Unlimited; doubles in [0.2,0.8).
rng.doubles(4L, 0.2, 0.8);    // Four doubles in [0.2,0.8).
```

These are snippets inside a method with a `rng` variable of type `Random`. **There is no single-bound `doubles(double bound)` overload**: for `[0,bound)`, call `doubles(0.0, bound)` or the overload taking size and both bounds.

## 4. `Random.ints(...)` and int Intervals

### 4.1. Unlimited vs. Finite

```java
int[] fromInfinite = new Random().ints().limit(5).toArray();
int[] fromFinite = new Random().ints(5L).toArray();
```

Both produce a five-element int array, but **their sources and pipeline structures differ**. `ints()` is effectively unlimited, requiring `limit(5)` to yield a five-element array. `ints(5L)` is already finite.

The two approaches do not necessarily yield **identical number sequences** when substituted into an arbitrary pipeline: RNG state, consumption pattern, splitting, or other terminal operations can affect how values are generated.

### 4.2. Lower Bound Inclusive, Upper Bound Exclusive

```java
int[] dice = new Random().ints(6L, 1, 7).toArray();
int[] grades = new Random().ints(10L, 0, 101).toArray();
int[] signed = new Random().ints(4L, -3, 4).toArray();
```

- `dice`: six values in `[1,7)`, i.e., **1 to 6**.
- `grades`: ten values in `[0,101)`, i.e., **0 to 100**.
- `signed`: four values in `[-3,4)`, i.e., **-3 to 3**.

An interval containing only a single valid integer is still allowed:

```java
int[] zeros = new Random().ints(3L, 0, 1).toArray();
// zeros is [0, 0, 0].
```

**Does not promise unique data:** `Random.ints(6L,1,7)` can roll the same die face multiple times. Generating pseudorandom samples does not mean distinct values.

## 5. `Random.longs(...)` and the 64-Bit Integer Range

For `long` integers:

```java
Random rng = new Random();

long[] allRange = rng.longs(3L).toArray();
long[] bounded = rng.longs(4L, 100_000L, 200_000L).toArray();
long[] firstFour = rng.longs(100L, 200L).limit(4L).toArray();
```

- `longs(3L)`: three values across the entire `long` range.
- `longs(4L,100_000L,200_000L)`: four values in `[100000,200000)`.
- `longs(100L,200L)`: **origin/bound overload**, still effectively unlimited; `limit(4L)` bounds the output.

**Do not compute ranges manually with unchecked modulo:**

```java
long r = Math.abs(rng.nextLong()) % (bound - origin); // Approach to avoid.
```

This snippet is **intentionally discouraged**. `bound - origin` can overflow, `Math.abs(Long.MIN_VALUE)` stays negative, and naive modulo can introduce distribution bias. Use the library's bounded `longs(..., origin, bound)` overload when you need that range.

**Do not use `longs()` as an ID service** when uniqueness must be guaranteed. `Random` can produce collisions and does not guarantee unpredictability.

## 6. `Random.doubles(...)` and Floating-Point Ranges

The two unbounded-range overloads return `double` in **[0.0,1.0)**:

```java
double[] rates = new Random().doubles(5L).toArray();
```

Bounded overloads:

```java
double[] prices = new Random().doubles(6L, 10.5, 25.0).toArray();
double[] deviations = new Random().doubles(-1.0, 1.0)
        .limit(4L).toArray();
```

- `prices`: six values in `[10.5,25.0)`.
- `deviations`: four values in `[-1.0,1.0)`, using an unlimited source with `limit(4L)`.

**`double` has finite precision**: the API generates pseudorandom floating-point values within the specified range; it does not sample continuously over all mathematical real numbers. Values can repeat. `double` is also unsuitable for representing currency requiring exact decimal precision.

### Double Bounds Must Be Validly Ordered

`origin < bound` is a key requirement for bounded overloads; `NaN` fails this condition. In typical simulations, use meaningful **finite bounds** and avoid infinities or intervals where floating-point arithmetic breaks the model.

**Do not confuse with `nextGaussian()`:** `Random.doubles()` generates from a uniform distribution over `[0,1)`, not a normal (Gaussian) distribution. If the problem needs Gaussian or another distribution, pick the matching algorithm/API rather than naming a variable `normal` and assuming `doubles()` changes distributions.

## 7. Parameter Validation and Edge Cases

| Call | Result |
| --- | --- |
| `rng.ints(-1L)` | `IllegalArgumentException`: negative size |
| `rng.longs(-1L)` | `IllegalArgumentException`: negative size |
| `rng.doubles(-1L)` | `IllegalArgumentException`: negative size |
| `rng.ints(5L, 10, 10)` | `IllegalArgumentException`: origin == bound |
| `rng.longs(5L, 20L, 10L)` | `IllegalArgumentException`: origin > bound |
| `rng.doubles(5L, 1.0, 1.0)` | `IllegalArgumentException`: origin == bound |
| `rng.ints(0L)` | Empty stream |
| `rng.longs(0L, 5L, 10L)` | Empty stream, since size = 0 and range is valid |
| `rng.doubles(0L)` | Empty stream |

**General rule:** `streamSize >= 0` and (for bounded overloads) **`origin < bound`**. Validate inputs before building pipelines; do not wait for `collect` to uncover bad arguments.

`streamSize` is a `long`, yet JVM memory and array sizes remain finite. Avoid `rng.ints(Long.MAX_VALUE).toArray()` or calling `collect` on huge sources without a data-bounding strategy.

Specifically, to achieve an **inclusive upper bound** of `max` on integers, `bound=max+1` works **only without overflow**. With `Integer.MAX_VALUE` or `Long.MAX_VALUE`, you cannot add one in the same type while preserving meaning; pick another value-range strategy per requirements.

## 8. Lazy Generation, PRNG State, and Seed

`Random` has state and a seed. Using a specific seed is helpful for simulations and unit tests because **two fresh generators with the same seed, consumed by the same sequential sequence of operations**, can yield identical results:

```java
int[] left = new Random(42L).ints(5L, 0, 100).toArray();
int[] right = new Random(42L).ints(5L, 0, 100).toArray();
boolean same = Arrays.equals(left, right); // true
```

This is a snippet inside a method. Do not conclude that two different streams created from **the same Random instance** will have identical values:

```java
Random rng = new Random(42L);
int[] first = rng.ints(5L, 0, 100).toArray();
int[] next = rng.ints(5L, 0, 100).toArray();
// "first" and "next" consume successive PRNG states.
```

**Streams are lazy and single-use:** `filter`, `map`, and `limit` configure the pipeline, while the terminal operation drives traversal on demand. A consumed stream instance **cannot be reused** for a second terminal. To generate new numbers, create a new stream from the RNG; to replay previous numbers, save the array/list or construct a fresh generator with the right seed and consumption sequence.

### Do Not Rely on Side Effects in `peek`

```java
long count = new Random(7L).ints(10L)
        .peek(System.out::println)
        .count();
```

This is **illustrative code to avoid if the goal is printing all ten numbers**. `count()` can be optimized by the Stream implementation when size is known, skipping `peek` callbacks that do not affect the result. Never infer that `peek` always runs `count` times, or that the RNG always advanced its state by the counted element count.

**When exact PRNG state reproducibility is needed**, control the seed, consumption order, and work partitioning, and avoid relying on unguaranteed side effects. Seeds serve tests/simulations, **not security secrets**.

## 9. Using Primitive Streams with Terminal Operations

Because `ints`, `longs`, and `doubles` return **primitive specializations**, you can process numbers without boxing every element:

```java
int sum = new Random(3L).ints(100L, 1, 7).sum();

OptionalDouble average = new Random(4L)
        .doubles(100L, 0.0, 100.0)
        .average();

IntSummaryStatistics stats = new Random(5L)
        .ints(100L, 0, 10)
        .summaryStatistics();
```

These are snippets inside a method importing `Random`, `OptionalDouble`, and `IntSummaryStatistics`. `average()` returns `OptionalDouble` because an empty stream has no average.

**Overflow note:** `IntStream.sum()` returns `int`. For large counts, the sum can exceed `int`'s range. When `long` is needed, use `mapToLong(...).sum()`, for instance:

```java
long sum = new Random(3L).ints(100_000L, 1, 1_000_000)
        .mapToLong(n -> n)
        .sum();
```

With `DoubleStream.sum()`, the sum is floating-point and subject to rounding inaccuracies. Do not use `DoubleStream` when accounting tasks require exact decimals.

### Need `List<Integer>`? Use `boxed()`

```java
List<Integer> scores = new Random(6L).ints(5L, 0, 101)
        .boxed()
        .collect(Collectors.toList());
```

`IntStream` is not a `Stream<Integer>`; `boxed()` converts primitive values into wrappers. For long/double, `LongStream.boxed()` and `DoubleStream.boxed()` behave analogously.

If only `int[]` is needed, `toArray()` is usually simpler. In Java 17+, `Stream.toList()` exists (since Java 16), though **code that must compile on Java 8** should still use `Collectors.toList()`. Never assume `Collectors.toList()` guarantees a specific List implementation or mutability.

## 10. Sampling and Distribution: Random Numbers Do Not Mean Unique

The bounded random methods generate numbers following an **approximately uniform pseudorandom model** over the supported interval. For a small sample, there is no guarantee values distribute in exact desired proportions, nor any guarantee against duplicates.

Dice simulation example:

```java
int[] frequencies = new int[6];
new Random().ints(600L, 1, 7)
        .forEach(face -> frequencies[face - 1]++);
```

This snippet is for a **sequential stream**. The sum `frequencies[0] + ... + frequencies[5]` equals 600, though the six frequencies generally differ. If you switch the pipeline to **parallel**, updating a shared `int[] frequencies` inside `forEach` introduces a data race; use an appropriate collector/reduction instead.

Three concepts must remain separate:

- **Randomness:** pseudorandom distribution.
- **Uniqueness:** no repeated values — **not** guaranteed by `Random.ints/longs/doubles`.
- **Cryptographic unpredictability:** hard for an attacker to predict — `java.util.Random` **does not** provide adequate guarantees.

If you need sampling **without replacement** from a finite domain, choose a suitable sampling/shuffling algorithm. Calling `distinct().limit(k)` on an unlimited source can become very slow as k approaches the domain's cardinality, and will **never terminate** if k exceeds the domain's cardinality.

Avoid rolling your own `Math.abs(rng.nextInt()) % n` or unverified modulo formulas to construct ranges: they risk bias and `Integer.MIN_VALUE` bugs. Use the library's bounded overloads.

## 11. Complete Java Example — `RandomStreamsDemo.java`

The following program demonstrates **all three stream types**, bound verification, seeds, empty streams, reduction, invalid arguments, and single-use enforcement.

```java
import java.util.Arrays;
import java.util.Random;
import java.util.stream.IntStream;

public class RandomStreamsDemo {
    public static void main(String[] args) {
        Random rng = new Random(2026L);

        int[] digits = rng.ints(7, 0, 10).toArray();
        long[] codes = rng.longs(4, 100L, 1000L).toArray();
        double[] rates = rng.doubles(5, 0.0, 1.0).toArray();

        System.out.println("digits=" + Arrays.toString(digits));
        System.out.println("digitsInRange=" + Arrays.stream(digits)
                .allMatch(n -> n >= 0 && n < 10));
        System.out.println("codes=" + Arrays.toString(codes));
        System.out.println("codesInRange=" + Arrays.stream(codes)
                .allMatch(n -> n >= 100L && n < 1000L));
        System.out.println("rateCount=" + rates.length);
        System.out.println("ratesInRange=" + Arrays.stream(rates)
                .allMatch(n -> n >= 0.0 && n < 1.0));

        int[] a = new Random(42L).ints(5, 0, 100).toArray();
        int[] b = new Random(42L).ints(5, 0, 100).toArray();
        System.out.println("sameSeed=" + Arrays.equals(a, b));

        int[] zeros = new Random(11L).ints(3, 0, 1).toArray();
        System.out.println("zeros=" + Arrays.toString(zeros));

        long empty = new Random(8L).longs(0L).count();
        System.out.println("emptyCount=" + empty);

        int sum = new Random(5L).ints(10, 1, 7)
                .filter(n -> n % 2 == 0)
                .sum();
        System.out.println("evenSum=" + sum);

        try {
            new Random().ints(3L, 10, 10);
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidBounds=rejected");
        }

        try {
            new Random().doubles(-1L);
        } catch (IllegalArgumentException expected) {
            System.out.println("negativeSize=rejected");
        }

        IntStream oneShot = new Random(1L).ints(2L);
        System.out.println("consumedCount=" + oneShot.count());
        try {
            oneShot.sum();
        } catch (IllegalStateException expected) {
            System.out.println("reused=rejected");
        }
    }
}
```

**Compile/run with JDK 17+** (the code uses only Java 8 APIs):

```bash
javac RandomStreamsDemo.java
java RandomStreamsDemo
```

**Exact stdout of the program run on OpenJDK 24:**

```text
digits=[9, 0, 7, 0, 9, 8, 3]
digitsInRange=true
codes=[690, 375, 135, 814]
codesInRange=true
rateCount=5
ratesInRange=true
sameSeed=true
zeros=[0, 0, 0]
emptyCount=0
evenSum=22
invalidBounds=rejected
negativeSize=rejected
consumedCount=2
reused=rejected
```

### Result Analysis

1. **`digits=[9,...]` and `digitsInRange=true`**: seven ints in `[0,10)`; duplicates are possible, and bound 10 is excluded.
2. **`codes=[690,...]` and `codesInRange=true`**: four longs in `[100,1000)`.
3. **`rateCount=5` and `ratesInRange=true`**: five doubles in `[0,1)`; the program checks range invariants instead of printing arbitrary random decimal digits.
4. **`sameSeed=true`**: two independent `Random(42L)` instances consumed identically produce equal arrays.
5. **`zeros=[0,0,0]`**: the integer interval `[0,1)` contains only 0, so every element is 0.
6. **`emptyCount=0`**: size 0 validly produces an empty stream.
7. **`evenSum=22`**: `filter` picks even numbers among ten pseudorandom values, and `sum` totals them.
8. **`invalidBounds=rejected`, `negativeSize=rejected`**: invalid parameters throw `IllegalArgumentException`.
9. **`consumedCount=2`, `reused=rejected`**: a finite stream is consumed once; calling `sum` again on the same `IntStream` is rejected.

These random values in stdout are purely illustrative results for this seed and code sequence; **do not use fixed seeds as secret data**.

## 12. Modern Java: Random, SplittableRandom, ThreadLocalRandom, RandomGenerator

### `java.util.Random` Remains Usable

`Random` has not been removed. It fits exercises, simple simulations, seeded unit tests, and sequential tasks. With a single `Random` instance **shared across multiple threads**, state updates can cause contention; task consumption order can vary across runs even with the same initial seed.

### `ThreadLocalRandom` for Independent Threads

`java.util.concurrent.ThreadLocalRandom.current()` is useful when multiple threads need random numbers without contending on a shared `Random`. It is typically used via `ThreadLocalRandom.current().nextInt(...)` and matching bounded APIs. Do not try to force reproducible tests with it by manually setting seeds arbitrarily; its purpose differs from `new Random(seed)`.

### `SplittableRandom` (Since Java 8)

`java.util.SplittableRandom` also has `ints`, `longs`, `doubles`, plus `split()` to spawn independent generators for parallel branches:

```java
SplittableRandom parent = new SplittableRandom(2026L);
SplittableRandom child = parent.split();

int[] parentValues = parent.ints(3L, 0, 10).toArray();
int[] childValues = child.ints(3L, 0, 10).toArray();
```

This is a snippet inside a method importing `java.util.SplittableRandom`. **Never share the same SplittableRandom instance across threads** because the class is not thread-safe; spawn child generators per contract to split work.

### `RandomGenerator` (Java 17+)

Since Java 17, `java.util.random.RandomGenerator` and related APIs let you select different generator algorithms. This is a modern option, **without making Random.ints/longs/doubles obsolete**.

```java
// Use only when the project targets Java 17+.
java.util.random.RandomGenerator generator =
        java.util.random.RandomGenerator.getDefault();

int[] sample = generator.ints(5L, 0, 10).toArray();
```

Do not use this snippet if the compiler targets Java 8, because the `java.util.random` package did not exist in Java 8.

### `SecureRandom` for Security

`Random`, `ThreadLocalRandom`, and `SplittableRandom` **are not cryptographically secure generators**. When generating OTPs, reset tokens, session secrets, nonces, or unpredictable codes, use **`java.security.SecureRandom`** with appropriate security practices. Never substitute a fixed seed or timestamp seed.

**Parallel streams do not automatically guarantee reproducibility:** parallel execution can alter how random values are consumed. If reproducibility is required in parallel simulations, assign seeds/subgenerators **per work unit** and control scheduling semantics rather than sharing one `Random` and calling `.parallel()`.

## 13. Common Mistakes

| Mistake | Right approach |
| --- | --- |
| Interpreting `ints(10,20)` as "10 numbers below 20" | These are **origin/bound**, unlimited source |
| Interpreting `ints(3L,1,6)` as generating 1..6 | Bound 6 is **excluded**; values are 1..5 |
| Assuming `doubles(1.0)` exists as a single-bound overload | There is no `doubles(double bound)`; use `doubles(0.0,1.0)` |
| Calling `ints().toArray()` on an unlimited source | Use a size overload or `limit(n)` |
| Negative size | Validate `streamSize >= 0` |
| `origin >= bound` | Validate `origin < bound` |
| Thinking `Random.longs` produces unique IDs | Collisions can happen; uniqueness is a separate problem |
| Thinking the same seed always gives identical results regardless of pipeline | Must control call order, stream consumption, and parallelism |
| Using `Math.abs(nextLong()) % width` | Prone to overflow/bias; use bounded APIs |
| Calling a terminal twice on the same stream | Stream is single-use; create a fresh stream |
| Thinking `peek` always runs during `count` | Unnecessary stages can be optimized away |
| Using shared `ArrayList` in parallel `forEach` | Data race; choose an appropriate collector/reduction |
| Using `Random` to generate security tokens | Use `SecureRandom` |
| Using `Stream.toList()` and expecting Java 8 compilation | `Stream.toList()` is Java 16+; use `Collectors.toList()` |
| Thinking `boxed()` is unneeded for collectors on `IntStream` | `boxed()` converts primitive stream to wrapper Stream |
| Using `IntStream.sum()` for huge sums without overflow checks | Convert with `mapToLong` or pick an appropriate numeric type |

## 14. Exercises and Answers

**1.** How many elements does `new Random().ints(5L)` produce if fully traversed?  
**Answer:** Five `int` values across the entire `int` range.

**2.** Is `new Random().ints(5,10)` a finite source or not?  
**Unlimited:** it is the bounded overload with origin=5, bound=10.

**3.** Write a way to generate three `int` numbers in `[-2,2]`.  
`new Random().ints(3L,-2,3)`.

**4.** Generate four `long` numbers in `[100,200)`.  
`new Random().longs(4L,100L,200L)`.

**5.** Can `doubles(3L)` generate `1.0`?  
**No.** Each value is in `[0.0,1.0)`.

**6.** Is size 0 valid?  
**Yes**, yielding an empty stream if remaining parameters are valid.

**7.** Is `origin == bound` valid?  
**No**, bounded overloads require `origin < bound`.

**8.** Why might `Random.ints().collect(...)` never terminate?  
The source is effectively unlimited and the terminal tries to traverse all elements without a stopping point.

**9.** How do you turn an `IntStream` into a `List<Integer>`?  
`boxed().collect(Collectors.toList())`.

**10.** Does using the same seed always reproduce number order in `parallel()`?  
**Not guaranteed**, because consumption order/splitting and scheduling can vary.

**11.** Does `Random.longs()` guarantee all numbers are unique?  
**No.**

**12.** Is `Random` suitable for generating OTPs or reset tokens?  
**No.** Use `SecureRandom` and an appropriate security policy.

**13.** When should you consider `SplittableRandom`?  
When you want to **split generators** across computation branches; its instances must not be arbitrarily shared across threads.

**14.** Are `Random.ints/longs/doubles` obsolete just because Java 17 introduced `RandomGenerator`?  
**No.** These APIs remain maintained.

**15.** Does `new Random().ints(10L).peek(log).count()` guarantee logging ten times?  
**No.** Streams may optimize away callbacks that do not affect the count result.

## 15. Pre-Adoption Checklist

- [ ] Chose the right `IntStream`, `LongStream`, or `DoubleStream`.
- [ ] Clearly distinguished **size** overloads from **origin/bound** overloads.
- [ ] Used **inclusive origin, exclusive bound**; checked for overflow when adding 1.
- [ ] Validated `streamSize >= 0`, `origin < bound`, and finiteness/validity of double bounds.
- [ ] Did not materialize an unbounded source without a limit.
- [ ] Used the terminal operation matching intent: `toArray`, `sum`, `average`, `boxed`/collector.
- [ ] When reproducibility is needed, controlled seed, consumption order, and RNG usage in parallel.
- [ ] Avoided unsafe shared mutable state in parallel pipelines.
- [ ] Did not treat random values as unique IDs or cryptographic secrets.
- [ ] If targeting Java 8, avoided APIs introduced in Java 16/17.
- [ ] For real applications, benchmarked generators and Stream pipelines under actual workloads instead of assuming parallel is always faster.

## 16. Summary and Official Sources

**`Random.ints()`, `Random.longs()`, and `Random.doubles()` are primitive stream sources generating pseudorandom numbers**. Each group offers overloads for unlimited sources, finite counts, value bounds, and both size+bounds. Bounded values **include origin and exclude bound**; size must be non-negative; streams are consumed once and intermediate operations are lazy.

Choose `Random` for ordinary PRNG needs or seed-reproducible tests, `SplittableRandom`/other generators when structuring parallel computations, `ThreadLocalRandom` for independent threads, and **`SecureRandom`** when cryptographic properties are required. These Java 8 methods remain fully applicable in modern Java.

**Official documentation:**

- [Oracle Java SE — Random](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Random.html): overloads, bounds, sizes, and exceptions.
- [Oracle Java SE — java.util.stream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html): sources, laziness, single-use, and terminal operations.
- [Oracle Java SE — IntStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/IntStream.html): `boxed`, `sum`, `summaryStatistics`.
- [Oracle Java SE — SplittableRandom](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/SplittableRandom.html): splitting and parallel computations.
- [Oracle Java SE — ThreadLocalRandom](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html): per-thread randomness.
- [Oracle Java SE — java.util.random package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/random/package-summary.html): RandomGenerator since Java 17.
- [Oracle Java SE — SecureRandom](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/SecureRandom.html): generator suited for cryptographic scenarios.
