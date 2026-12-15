# LongAccumulator, DoubleAccumulator, and Accumulation Operators in Java

**`LongAccumulator`** and **`DoubleAccumulator`** are two classes in the `java.util.concurrent.atomic` package, added in **Java 8** and still used in modern Java today. Both allow multiple threads to **concurrently update an aggregated statistical result**—such as a maximum value, minimum value, sum, bitwise OR of flags, or a custom combining operation—without locking every update onto a single shared variable.

The most important part of this topic is not the class names, but the **accumulation operator**: you supply a two-argument function (`LongBinaryOperator` or `DoubleBinaryOperator`) along with an **identity element**. Java may maintain multiple internal update locations to reduce contention, and then reapply the function when combining results. Consequently, correctness depends on **the combining function, update ordering, identity, and concurrent observation limits**.

This lesson explains: how to construct `LongAccumulator`/`DoubleAccumulator`; `max`, `min`, addition, multiplication, OR, and GCD operators; associativity, commutativity, and identity algebra; how they behave at the public API level; `accumulate`, `get`, `reset`, and `getThenReset`; multi-threaded measurements; comparisons with `LongAdder`, `DoubleAdder`, and `AtomicLong`; floating-point rounding error, `NaN`, signed zero, overflow, testing practices, and common mistakes. The content prioritizes knowledge that **still applies today**, without relying on obsolete APIs.

All complete programs use **Java 17+** while remaining compatible with the core Java 8 APIs, with run commands and stdout verified on OpenJDK. Whenever an example is only an illustrative snippet inside a method, the lesson states so clearly.

## 1. The problem: multiple threads updating a statistic

Suppose a server has multiple workers. Each worker processes a chunk of data and needs to update:
- The number of requests.
- The **maximum** processing time within an observation window.
- The **minimum** score across multiple tasks.
- Total bytes transferred.
- The union of bit flags from multiple results.
- A statistical value computed by a combining operation with well-defined mathematical properties.

Using a regular `long max`:

```java
if (sample > max) {
    max = sample;
}
```

This is a **counterexample placed inside a method**. Multiple threads reading and writing `max` concurrently without synchronization will suffer a **data race** and can lose updates. A `volatile long max` variable does not fix the bug in the "read, compare, write" sequence: `volatile` clarifies visibility, but does not make a multi-step update atomic.

One solution is `AtomicLong.accumulateAndGet(sample, Long::max)`, which provides **a single atomic variable**. Another solution is `LongAccumulator(Long::max, Long.MIN_VALUE)`, suitable when there are very many **updates** and few **reads**, because the structure can split update regions according to contention.

`LongAccumulator` is not a universal replacement for every atomic class; it optimizes **statistics intended for aggregation**, and does not aim to provide a **single linearizable updated value** for fine-grained synchronization control.

## 2. The two classes and their operators

| Class | Input | Operator | Identity | Reading result |
| --- | --- | --- | --- | --- |
| `LongAccumulator` | `long` | `LongBinaryOperator` (`long,long → long`) | `long` | `get(): long` |
| `DoubleAccumulator` | `double` | `DoubleBinaryOperator` (`double,double → double`) | `double` | `get(): double` |

Basic syntax:

```java
LongAccumulator largest =
        new LongAccumulator(Long::max, Long.MIN_VALUE);

DoubleAccumulator highest =
        new DoubleAccumulator(
                Double::max, Double.NEGATIVE_INFINITY);
```

This is a snippet after importing `java.util.concurrent.atomic.*`. Both types have three core operations:

```java
largest.accumulate(12L); // Feed an observation into the accumulator.
long observed = largest.get(); // Compute the current aggregated value.
largest.reset();        // Reset to identity; should only be done when updates have stopped.
```

There is no general-purpose `set(value)` as in `AtomicLong`, because an `Accumulator` **is not a single variable atomically read and written** under a CAS model. To change the operator or identity, you typically create a new accumulator in the appropriate lifecycle rather than assuming a method exists to swap operators after construction.

## 3. `LongBinaryOperator` and `DoubleBinaryOperator` are functional interfaces

`LongBinaryOperator` resides in `java.util.function`, taking two `long`s and returning one `long`:

```java
LongBinaryOperator sum = (a, b) -> a + b;
LongBinaryOperator max = Long::max;
LongBinaryOperator flags = (a, b) -> a | b;
```

`DoubleBinaryOperator` takes and returns `double`:

```java
DoubleBinaryOperator sum = Double::sum;
DoubleBinaryOperator max = Double::max;
DoubleBinaryOperator min = Double::min;
```

This is a snippet inside a method with `java.util.function.*` imported. The two interfaces declare the abstract methods `applyAsLong(long left, long right)` and `applyAsDouble(double left, double right)`. You can pass a lambda or method reference directly to the constructor.

An `Accumulator` class applies the operator with the **stored value** as the first argument and the **newly supplied value** as the second argument, i.e., `f(existing, incoming)`. However, the order in which **multiple updates are combined across threads** is not guaranteed to be fixed, so **do not use order-dependent operations**.

The operator is not a callback that "runs exactly once per `accumulate` call". Under contention, failed CAS updates can cause the implementation to **reapply the function**. Therefore, **the operator must be side-effect-free**.

## 4. Identity is a mathematical unit element, not merely an "initial value"

A valid identity `e` for an accumulation operation `f` must satisfy both sides:

```text
f(e, x) = x
f(x, e) = x
```

Examples:

| Goal | Operator `f(a,b)` | Valid identity |
| --- | --- | --- |
| Sum `long` | `a + b` or `Long::sum` | `0L` |
| Multiply `long` | `a * b` | `1L` |
| Take `max(long)` | `Long::max` | `Long.MIN_VALUE` |
| Take `min(long)` | `Long::min` | `Long.MAX_VALUE` |
| Bitwise OR flags | `a \| b` | `0L` |
| Bitwise AND flags | `a & b` | `-1L`, all bits set to 1 |
| Bitwise XOR | `a ^ b` | `0L` |
| GCD on non-negative integers | `gcd(a,b)` | `0L` |
| Sum `double` | `Double::sum` | `0.0`, noting signed zero caveats |
| Max `double` | `Double::max` | `Double.NEGATIVE_INFINITY` |
| Min `double` | `Double::min` | `Double.POSITIVE_INFINITY` |
| Multiply `double` | `a * b` | `1.0`, noting `NaN`/infinity/rounding caveats |

**A wrong identity causes bugs even with a single thread.**

For instance, `new LongAccumulator(Long::max, 0L)` is **incorrect** if data can be negative: the accumulator initializes at 0, so `max(-9,-3,-7)` will not drop to -3 but remains clamped at 0. Use `Long.MIN_VALUE` for the full `long` range.

Similarly, `new DoubleAccumulator(Double::max, 0.0)` returns 0 if every observation is negative. The valid identity for `max` over the extended `double` domain is **negative infinity**.

**Identity does not distinctly mean "no data yet".** If real values can equal the identity (`max` receives an actual `Long.MIN_VALUE`, `min` receives `Double.POSITIVE_INFINITY`), inspecting `get()` alone cannot distinguish "no samples yet" from "received a sample equal to the identity". If business logic needs that distinction, track a separate count or flag **and specify consistency rules when reading both**.

## 5. Associativity, commutativity, and non-deterministic ordering

So that multiple threads can update concurrently and Java can combine branches in any order, the operator should satisfy:

**Associative**:

```text
f(f(a, b), c) = f(a, f(b, c))
```

**Commutative**:

```text
f(a, b) = f(b, a)
```

**Identity element**, as in the previous section.

Good examples:
- `Long::max`, `Long::min`.
- `Long::sum` over the `long` domain with addition modulo $2^{64}$ per Java's overflow semantics (though the sum is **no longer mathematically exact** if it overflows).
- Bitwise AND, OR, XOR with their corresponding identities.
- GCD for non-negative integers with a suitable implementation.
- `long` multiplication with identity 1 modulo $2^{64}$; can overflow at the business level.

**Example to avoid:** `(a,b) -> a - b`. Subtraction is neither commutative nor associative; `0` is not a **two-sided** identity:

```text
5 - 0 = 5
0 - 5 = -5
(10 - 4) - 2 = 4
10 - (4 - 2) = 8
```

Do not try to concatenate strings to "preserve update order" via an order-dependent fold (even though these classes only support `long`/`double`) to simulate a queue. If semantics require **exact ordering**, use an ordered processing mechanism with appropriate synchronization.

### Double is an important mathematical exception

Machine `double` addition is **not strictly associative** due to rounding:
- `(a + b) + c` can differ from `a + (b + c)`.
- `DoubleAccumulator` with addition is still a usable API for statistics when **floating-point rounding error is acceptable**.
- If requirements demand sums that are **bit-for-bit identical across every interleaving**, do not use unordered multi-threaded floating-point aggregation.
- The Javadoc advises considering numerical stability when values span many orders of magnitude.

## 6. The purity principle: operators must have no side effects

Major mistake:

```java
AtomicInteger invocations = new AtomicInteger();

LongAccumulator bad = new LongAccumulator(
        (a, b) -> {
            invocations.incrementAndGet(); // DO NOT DO THIS.
            return Math.max(a, b);
        },
        Long.MIN_VALUE);
```

This is a **counterexample** placed inside a method, importing `java.util.concurrent.atomic.*`. Under contention, the JVM can retry an update and **re-invoke the function**; `invocations` does not equal the number of samples added, and side effects can happen multiple times for a single `accumulate` call.

An operator should be:
- **Deterministic** with respect to its arguments on the defined domain.
- Free of mutating shared objects or state.
- Free of logging, DB writes, sending messages, or incrementing counters inside the lambda.
- Free of I/O, sleeping, blocking, or acquiring locks.
- Independent of current time, randomness, `ThreadLocal`, or thread scheduling order.
- Minimal, because it may be invoked frequently on the hot path.

Any side effect must live **outside** the operator according to application semantics. If a single `accumulate` call must trigger an exactly-once business transaction, `Accumulator` is not a side-effect control framework; you need proper transactions, queues, or idempotency.

## 7. How it works: multiple update regions reduce contention

At the API level, each object maintains **one or more internal variables** contributing to the same accumulated result. When multiple threads contend on updates, the implementation can **expand the number of storage locations** to spread collisions. This is the model shared by `LongAdder`, `LongAccumulator`, `DoubleAdder`, and `DoubleAccumulator`.

Conceptual illustration:

```text
      thread A ─────┐
      thread B ─────┼──> separate update regions when needed
      thread C ─────┤       [cell 0] [cell 1] [cell 2] ...
      thread D ─────┘                   │
                                      │ get()
       base value ────────────────────┼──> combine via operator
                                      │
                         current statistical result
```

This is a **conceptual diagram**, not a memory-layout contract or a guarantee on cell counts. Do not rely on private implementation details, `Unsafe`, or memory offsets in application code. Internal details may change across JDK releases without altering the supported public API.

Expected advantage: when many threads update the same statistic while reads are rare, contention can be lower than a single `AtomicLong`, **in exchange for memory overhead and aggregation cost on reads**.

Never claim it is always faster:
- Under low contention, `AtomicLong` can be comparable or preferable.
- Frequent continuous `get()`/`reset()` calls reduce the advantage.
- A very heavy operator can itself become a bottleneck.
- Thread count, cores, JVM, CPU cache, NUMA, GC, and input distribution all affect performance.
- Specific speedup claims require JMH benchmarks and representative workloads; never assume a default multiplier.

## 8. Official API of both Accumulators

| Method | `LongAccumulator` | `DoubleAccumulator` | Notes |
| --- | --- | --- | --- |
| Constructor | `(LongBinaryOperator, long identity)` | `(DoubleBinaryOperator, double identity)` | Function should be pure, associative/commutative |
| Supply sample | `accumulate(long x)` | `accumulate(double x)` | Thread-safe update |
| Read | `get(): long` | `get(): double` | **Not an atomic snapshot** while updates are active |
| Reset | `reset(): void` | `reset(): void` | Restores identity; **racy** if updates are ongoing |
| Read then reset | `getThenReset()` | `getThenReset()` | Equivalent in effect to `get` + `reset`; **not atomic** |
| String representation | `toString()` | `toString()` | Based on current observed value |
| Number conversion | `longValue()` | `doubleValue()` | Equivalent to `get()` |
| Other conversions | `intValue()`, `floatValue()`, `doubleValue()` | `intValue()`, `longValue()`, `floatValue()` | Performs Java primitive narrowing/widening |

Both classes extend `Number`. **Do not use instances as value objects or keys in a `Map` or `Set` requiring value-based equality**, because they are mutable stateful objects that do not define `equals`/`hashCode` based on their computed result.

`getThenReset()` **is not** `AtomicLong.getAndSet(identity)` with a single linearization point. This distinction is crucial when collecting windowed statistics.

## 9. `LongAccumulator`: max, min, OR, GCD, and sum operators

**Max**: `new LongAccumulator(Long::max, Long.MIN_VALUE)`.

**Min**: `new LongAccumulator(Long::min, Long.MAX_VALUE)`.

**Bitwise OR**: `new LongAccumulator((a,b) -> a | b, 0L)`. Suitable when multiple workers report "which error categories occurred" as bit flags; OR is associative and commutative, requiring no ordering.

**GCD**: when inputs are non-negative integers, Euclidean GCD is associative and commutative and `gcd(0,x) = x`. Watch input ranges and `Long.MIN_VALUE` if normalizing negatives, since `Math.abs(Long.MIN_VALUE)` remains negative due to overflow.

**Sum**: `new LongAccumulator(Long::sum, 0L)`. This works correctly, but if you only need counting/summing, **`LongAdder` is simpler** and avoids passing an operator and identity on every construction.

**Do not use `Long::max` with identity 0 if data permits negative values.** If the domain guarantees all values are non-negative, 0 can serve as an identity for `max` **on that domain**; domain documentation and policies must make that explicit. For arbitrary `long` data, `Long.MIN_VALUE` is the comprehensive choice.

## 10. Complete program: five long operators

Create `LongOperatorsDemo.java`:

```java
import java.util.concurrent.atomic.LongAccumulator;

public class LongOperatorsDemo {
    static long gcd(long a, long b) {
        // This example only accepts non-negative numbers.
        while (b != 0) {
            long r = a % b;
            a = b;
            b = r;
        }
        return a;
    }

    public static void main(String[] args) {
        LongAccumulator max =
                new LongAccumulator(
                        Long::max, Long.MIN_VALUE);
        System.out.println(
                "max starts at identity = " +
                        (max.get() == Long.MIN_VALUE));

        max.accumulate(-9);
        max.accumulate(-3);
        max.accumulate(-7);
        System.out.println(
                "max negative values = " + max.get());

        LongAccumulator min =
                new LongAccumulator(
                        Long::min, Long.MAX_VALUE);
        min.accumulate(8);
        min.accumulate(5);
        min.accumulate(12);
        System.out.println("min = " + min.get());

        LongAccumulator mask =
                new LongAccumulator(
                        (a, b) -> a | b, 0L);
        mask.accumulate(0b1010);
        mask.accumulate(0b0101);
        System.out.println("flags = " + mask.get());

        LongAccumulator gcdAcc =
                new LongAccumulator(
                        LongOperatorsDemo::gcd, 0L);
        gcdAcc.accumulate(24);
        gcdAcc.accumulate(36);
        gcdAcc.accumulate(60);
        System.out.println("gcd = " + gcdAcc.get());

        LongAccumulator sum =
                new LongAccumulator(Long::sum, 0L);
        sum.accumulate(7);
        sum.accumulate(-2);
        System.out.println("sum = " + sum.get());
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 LongOperatorsDemo.java
java LongOperatorsDemo
```

Verified deterministic output:

```text
max starts at identity = true
max negative values = -3
min = 5
flags = 15
gcd = 12
sum = 5
```

Explanation:
- `max starts at identity = true`: before any sample, `get()` returns `Long.MIN_VALUE`.
- All three samples are negative, yet `max` correctly picks **-3**, unblocked by a 0 identity.
- Bitwise OR of flags `1010` and `0101` produces `1111`, i.e., **15**.
- `gcd(24,36,60) = 12`; the operator can combine in any order with the same result **on the non-negative domain**.
- `sum = 5` because 7 + (-2) = 5.

This example uses **a single thread** to demonstrate operators and identities, not to prove concurrent throughput. Multi-threaded examples follow in later sections.

## 11. `DoubleAccumulator`: max/min/sum with floating-point numbers

Formulas:

```java
DoubleAccumulator max =
        new DoubleAccumulator(
                Double::max, Double.NEGATIVE_INFINITY);

DoubleAccumulator min =
        new DoubleAccumulator(
                Double::min, Double.POSITIVE_INFINITY);

DoubleAccumulator sum =
        new DoubleAccumulator(
                Double::sum, 0.0);
```

This is an illustrative snippet inside a method with `import java.util.concurrent.atomic.DoubleAccumulator`.

**Choose identity over the extended `double` domain**:
- `Double.NEGATIVE_INFINITY` for `max`, covering negative numbers and negative infinity.
- `Double.POSITIVE_INFINITY` for `min`.
- `0.0` for typical arithmetic sums, while also considering **signed zero**, `NaN`, and floating-point precision if bit-for-bit behavior matters.
- `1.0` for multiplication, with caveats around rounding and special floating-point values.

`Double::max` / `Double::min` handle **NaN** and **signed zero** per Java's contract:
- `Double.max(NaN, 1.0)` returns `NaN`.
- `Double.min(NaN, 1.0)` returns `NaN`.
- `Double.max(-0.0, +0.0)` returns **+0.0**.
- `Double.min(-0.0, +0.0)` returns **-0.0**.

Thus **`NaN` is not ignored automatically**: if any sample is `NaN`, `DoubleAccumulator(Double::max, NEGATIVE_INFINITY)` can yield `NaN`. If business logic wants to skip non-finite data, **filter before calling `accumulate`**.

```java
if (Double.isFinite(sample)) {
    max.accumulate(sample);
} else {
    // Record invalid samples in a separate metric if needed.
}
```

This is an illustrative snippet where `sample` and `max` belong to an application method. `Double.isFinite` has existed since Java 8. This filter excludes both `NaN` and `±Infinity`; **only do so if your domain rejects them**.

## 12. Complete program: DoubleAccumulator, NaN, and signed zero

Create `DoubleOperatorsDemo.java`:

```java
import java.util.concurrent.atomic.DoubleAccumulator;

public class DoubleOperatorsDemo {
    public static void main(String[] args) {
        DoubleAccumulator max =
                new DoubleAccumulator(
                        Double::max, Double.NEGATIVE_INFINITY);
        System.out.println(
                "initial max = " + max.get());

        max.accumulate(-1.5);
        max.accumulate(3.25);
        max.accumulate(2.0);
        System.out.println("max = " + max.get());

        DoubleAccumulator min =
                new DoubleAccumulator(
                        Double::min, Double.POSITIVE_INFINITY);
        min.accumulate(-3.5);
        min.accumulate(1.25);
        System.out.println("min = " + min.get());

        DoubleAccumulator sum =
                new DoubleAccumulator(Double::sum, 0.0);
        sum.accumulate(0.25);
        sum.accumulate(1.5);
        sum.accumulate(2.25);
        System.out.println("sum = " + sum.get());

        DoubleAccumulator zeroMin =
                new DoubleAccumulator(
                        Double::min, Double.POSITIVE_INFINITY);
        zeroMin.accumulate(0.0);
        zeroMin.accumulate(-0.0);
        System.out.println(
                "min signed zero = " + zeroMin.get());

        DoubleAccumulator zeroMax =
                new DoubleAccumulator(
                        Double::max, Double.NEGATIVE_INFINITY);
        zeroMax.accumulate(-0.0);
        zeroMax.accumulate(0.0);
        System.out.println(
                "max signed zero = " + zeroMax.get());

        DoubleAccumulator nan =
                new DoubleAccumulator(
                        Double::max, Double.NEGATIVE_INFINITY);
        nan.accumulate(5.0);
        nan.accumulate(Double.NaN);
        System.out.println(
                "max contains NaN = " +
                        Double.isNaN(nan.get()));
    }
}
```

```bash
javac -encoding UTF-8 DoubleOperatorsDemo.java
java DoubleOperatorsDemo
```

```text
initial max = -Infinity
max = 3.25
min = -3.5
sum = 4.0
min signed zero = -0.0
max signed zero = 0.0
max contains NaN = true
```

This snippet illustrates three important properties:
1. The `-Infinity` identity of `max` is not a "negative-infinity statistical result" from a sample—it is the **initial value before any samples**.
2. `Double::min`/`max` distinguish zero signs per the API, and **`NaN` propagates** into the combined result.
3. `0.25`, `1.5`, and `2.25` are represented exactly in binary, so this `sum` example avoids rounding discrepancy; **this does not prove all `double` additions are exact**.

## 13. `accumulate(x)` is a thread-safe update, but `get()` is not an atomic snapshot

This is where the Javadoc must be read very carefully.

`accumulate(x)` is designed for concurrent invocation by multiple threads on the same accumulator. The implementation handles internal contention so updates are combined according to the operator. However, **`get()` is not an atomic snapshot across all regions**.

When updates are **not occurring concurrently** with `get()`:
- `get()` returns the complete result of completed updates.
- You can inspect the final result after all tasks have genuinely completed and been awaited via `Future.get()`/`join()` or another appropriate synchronization mechanism.

When **concurrent** updates occur:
- `get()` may read multiple regions sequentially at different times.
- Some updates arriving during the computation may not appear in that read's result.
- No single instantaneous boundary is promised by the API for the result.
- With an operator that violates the algebraic conditions, the result is even harder to interpret.
- `get()` **does not provide compare-and-set or locking to protect a multi-variable invariant**.

**Thread-safe updates do not mean atomic snapshot reads.** This is not a bug; it is a design trade-off for statistical throughput.

## 14. Complete program: multiple threads updating and reading at quiescence

Create `ParallelAccumulatorsDemo.java`:

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class ParallelAccumulatorsDemo {
    public static void main(String[] args) throws Exception {
        int workers = 4;
        int iterations = 1_000;

        LongAccumulator count =
                new LongAccumulator(Long::sum, 0L);
        LongAccumulator min =
                new LongAccumulator(
                        Long::min, Long.MAX_VALUE);
        LongAccumulator max =
                new LongAccumulator(
                        Long::max, Long.MIN_VALUE);
        DoubleAccumulator sum =
                new DoubleAccumulator(Double::sum, 0.0);

        ExecutorService pool =
                Executors.newFixedThreadPool(workers);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> jobs = new ArrayList<>();

        try {
            for (int worker = 0; worker < workers; worker++) {
                final int base = worker * iterations;

                jobs.add(pool.submit(() -> {
                    try {
                        start.await();
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new RuntimeException(ex);
                    }

                    for (int i = 1; i <= iterations; i++) {
                        count.accumulate(1);
                        min.accumulate(base + i);
                        max.accumulate(base + i);
                        sum.accumulate(0.25);
                    }
                }));
            }

            start.countDown();

            for (Future<?> job : jobs) {
                job.get(); // Wait for all workers to finish.
            }

            System.out.println("count = " + count.get());
            System.out.println("min = " + min.get());
            System.out.println("max = " + max.get());
            System.out.println("quarter sum = " + sum.get());
        } finally {
            start.countDown();
            pool.shutdown();
        }
    }
}
```

```bash
javac -encoding UTF-8 ParallelAccumulatorsDemo.java
java ParallelAccumulatorsDemo
```

```text
count = 4000
min = 1
max = 4000
quarter sum = 1000.0
```

There are four workers, each updating 1,000 times. `count` receives 4,000 ones; `min` and `max` receive numbers from 1 to 4,000; `sum` receives 4,000 values of 0.25, so the exact total is 1,000.0.

**Why stdout is deterministic:** the program only calls `get()` **after awaiting `Future.get()` for every worker**. It does not read partway through while updates are running. `0.25` is exact in binary floating-point in this range; do not generalize that to arbitrary floating-point numbers.

`CountDownLatch` starts work at roughly the same time, but **does not control interleaving order**. The operator must tolerate not knowing which worker updates first.

## 15. `reset()`: returns to identity, but unsafe amid updates

`LongAccumulator.reset()` and `DoubleAccumulator.reset()` reset stored values to the **identity** supplied at construction:

```java
LongAccumulator max =
        new LongAccumulator(Long::max, Long.MIN_VALUE);

max.accumulate(10L);
max.reset();

long after = max.get(); // Long.MIN_VALUE when there are no concurrent updates.
```

This is an illustrative snippet inside a method.

**Warning explicitly stated by the Javadoc:** `reset()` is **intrinsically racy** under concurrent updates. It should only be used when you know **no threads are calling `accumulate`**. During reset, storage locations may be reset piecemeal; updates racing with `reset` may fall outside the intended "window".

Therefore, **do not call `reset()` every second in an independent scheduler thread while workers update continuously**, and assume every data point is counted exactly once in the right window.

If you need windowed metrics without loss or double-counting, design a handoff protocol, rotate accumulators, or use a metrics system with proper snapshot semantics instead of assuming `reset` protects concurrency on its own.

## 16. `getThenReset()`: read and reset do not form an atomic transaction

`getThenReset()` is equivalent in effect to `get()` followed by `reset()`. However, this **does not mean an atomic read-and-clear** across the multi-region structure.

Under **quiescent** conditions—after awaiting completion of all updates:
- It returns the aggregated value of the previous window.
- Afterward, `get()` returns the identity (until new updates arrive).
- Suitable for statistical batches with clear boundaries and no updates during the snapshot.

While updates **are ongoing**:
- The return value is not guaranteed to contain every update before the reset moment.
- The before/after window boundary has no single linearizable instant.
- An update may fail to land in the intended window.
- This call **does not replace** `AtomicLong.getAndSet(...)`.

A valid lifecycle example: pause producers, wait for all workers to finish the batch, call `getThenReset()` to collect batch statistics, and only then start the next batch. If producers cannot be paused, you need a different snapshot protocol or must accept approximate semantics per the metrics specification.

## 17. Complete program: getThenReset after updates have stopped

Create `QuiescentResetDemo.java`:

```java
import java.util.concurrent.atomic.*;

public class QuiescentResetDemo {
    public static void main(String[] args) {
        LongAccumulator product =
                new LongAccumulator(
                        (a, b) -> a * b, 1L);

        product.accumulate(2);
        product.accumulate(3);
        product.accumulate(4);

        System.out.println(
                "product before = " + product.get());
        System.out.println(
                "product then reset = " + product.getThenReset());
        System.out.println(
                "product identity after = " + product.get());

        product.accumulate(5);
        System.out.println(
                "product next = " + product.get());

        product.reset();
        System.out.println(
                "product reset identity = " + product.get());

        DoubleAccumulator doubleProduct =
                new DoubleAccumulator(
                        (a, b) -> a * b, 1.0);
        doubleProduct.accumulate(1.5);
        doubleProduct.accumulate(2.0);

        System.out.println(
                "double product before = " +
                        doubleProduct.get());
        System.out.println(
                "double then reset = " +
                        doubleProduct.getThenReset());
        System.out.println(
                "double identity after = " +
                        doubleProduct.get());
    }
}
```

```bash
javac -encoding UTF-8 QuiescentResetDemo.java
java QuiescentResetDemo
```

```text
product before = 24
product then reset = 24
product identity after = 1
product next = 5
product reset identity = 1
double product before = 3.0
double then reset = 3.0
double identity after = 1.0
```

For multiplication, **the identity is 1**, not 0. After `getThenReset`, `get()` returns 1; adding sample 5 gives 5. Calling `reset()` returns 1 again.

The example has **no concurrent updates** at reset time. That is intentional so the result is deterministic and faithful to Javadoc semantics. **Do not use this stdout as proof that reset is safe amid concurrent producers.**

## 18. Comparison with `LongAdder` and `DoubleAdder`

When the operator is purely **addition**, Java provides two simpler classes:

| Need | Typically suitable API |
| --- | --- |
| Count/`long` sum with many writers | `LongAdder` |
| `double` sum with many writers and floating error acceptable | `DoubleAdder` |
| `max`/`min`/`gcd`/OR or custom operator on `long` | `LongAccumulator` |
| `max`/`min` or custom operator on `double` | `DoubleAccumulator` |

Example:

```java
LongAdder count = new LongAdder();
count.increment();
count.add(5);
long value = count.sum();

DoubleAdder amount = new DoubleAdder();
amount.add(0.5);
amount.add(1.25);
double total = amount.sum();
```

This is a snippet inside a method with `import java.util.concurrent.atomic.*`.

The Javadoc notes that `new LongAdder()` is functionally equivalent for summation to `new LongAccumulator((a,b) -> a+b, 0L)`. Likewise, `DoubleAdder` is equivalent in summation purpose to `DoubleAccumulator((a,b) -> a+b, 0.0)`.

**That does not mean the two classes are the same instance type or use the same floating-point addition order**, because combination order can differ. Neither Adder's `sum()` nor Accumulator's `get()` **is an atomic snapshot under concurrent updates**.

For a simple counter, `LongAdder` is usually more readable than `LongAccumulator(Long::sum, 0L)`. However, if you need `min`/`max`, Adders do not accept custom operators.

## 19. Comparison with `AtomicLong` and `AtomicReference`

`AtomicLong` represents **a single `long` value that is read and updated atomically**, offering:
- `get()`, `set()`.
- `compareAndSet(expect, update)`.
- `getAndIncrement()`, `addAndGet(delta)`.
- `getAndAccumulate(x, operator)` and `accumulateAndGet(x, operator)` (Java 8+).

Example:

```java
AtomicLong max = new AtomicLong(Long.MIN_VALUE);
long current = max.accumulateAndGet(5L, Long::max);
```

This is a snippet inside a method. `accumulateAndGet` updates **a single atomic location** using the operator and returns the **new** value; `getAndAccumulate` returns the value **before** the update. Under contention, CAS can retry the operator, so **the operator must also be side-effect-free**.

`AtomicLong.get()` is a single atomic read of one value, not a traversal of multiple regions. `LongAccumulator.get()` **aggregates storage regions**, so it lacks the same snapshot guarantee.

| Question | `AtomicLong` | `LongAccumulator` |
| --- | --- | --- |
| Single `long` value for CAS / invariant control? | **Yes** | **No** |
| Update `max`/sum from multiple threads? | Yes | Yes |
| Is a single `get` an atomic read of one variable? | **Yes** | **Not an atomic snapshot** |
| High contention, write-heavy, read-light | Can become a contention hotspot | May be more efficient |
| Need custom operator identity | Initialize single value | Constructor accepts identity |
| Need result per update | `accumulateAndGet` returns value | `accumulate` returns `void` |
| Space overhead | One atomic value | Potentially multiple storage regions |
| Need `getAndSet` with atomic point | Yes | `getThenReset` is **not equivalent** |

When multiple variables must satisfy a joint invariant (for example `min <= max` in the same snapshot, or `count` and `sum` of the same sample set), **reading two separate accumulators does not create a multi-variable transaction**. Use a lock, immutable snapshot/publish, or epoch-based management if strong consistency is needed.

## 20. Complete program: AtomicLong, Adder, and Accumulator

Create `AtomicAndAdderDemo.java`:

```java
import java.util.concurrent.atomic.*;

public class AtomicAndAdderDemo {
    public static void main(String[] args) {
        AtomicLong atomicMax =
                new AtomicLong(Long.MIN_VALUE);

        System.out.println(
                "atomic updated max = " +
                        atomicMax.accumulateAndGet(
                                5L, Long::max));
        System.out.println(
                "atomic max after 3 = " +
                        atomicMax.accumulateAndGet(
                                3L, Long::max));

        LongAdder longAdder = new LongAdder();
        longAdder.increment();
        longAdder.add(4);
        System.out.println(
                "LongAdder sum = " + longAdder.sum());

        DoubleAdder doubleAdder = new DoubleAdder();
        doubleAdder.add(0.5);
        doubleAdder.add(1.25);
        System.out.println(
                "DoubleAdder sum = " + doubleAdder.sum());

        LongAccumulator custom =
                new LongAccumulator(
                        Long::max, Long.MIN_VALUE);
        custom.accumulate(5);
        custom.accumulate(3);
        System.out.println(
                "LongAccumulator max = " + custom.get());
        System.out.println(
                "LongAccumulator longValue = " +
                        custom.longValue());
    }
}
```

```bash
javac -encoding UTF-8 AtomicAndAdderDemo.java
java AtomicAndAdderDemo
```

```text
atomic updated max = 5
atomic max after 3 = 5
LongAdder sum = 5
DoubleAdder sum = 1.75
LongAccumulator max = 5
LongAccumulator longValue = 5
```

When there are no concurrent updates, all APIs yield the expected statistical results. **Do not infer that identical stdout means identical concurrency semantics**:
- `AtomicLong` provides atomic CAS methods on **a single value**.
- `Adder` and `Accumulator` can distribute updates and combine on read.
- An accumulator's `get()` is equivalent to `longValue()` or `doubleValue()` of its matching type; converting to another type can lose precision.

## 21. `LongAccumulator` and long overflow risk

Java `long` is a signed 64-bit integer:
- `Long.MAX_VALUE = 9223372036854775807`.
- `Long.MIN_VALUE = -9223372036854775808`.

`+`/`*` on `long` **wraps around** on overflow by default without throwing `ArithmeticException`. For example, `Long.MAX_VALUE + 1` becomes `Long.MIN_VALUE`.

```java
LongAccumulator sum =
        new LongAccumulator(Long::sum, 0L);

sum.accumulate(Long.MAX_VALUE);
sum.accumulate(1L);

// sum.get() == Long.MIN_VALUE due to overflow.
```

This is an illustrative snippet. For goals like **counting mathematically exact total bytes, total money, or total units**, overflow can be a severe business bug even though updates are thread-safe.

Do not conclude "LongAccumulator is atomic, so the sum will not overflow". **Atomic/concurrent-safe and numeric-range-safe are two independent properties.**

If you need to prevent overflow:
- Define a clear upper bound and monitor before exceeding the range.
- Use a `BigInteger` aggregation scheme with proper synchronization/partitioning if arbitrary precision is required.
- You can use `Math.addExact` where failing on overflow is genuinely desired, though putting a **throwing** operator into a concurrent accumulator requires examining update state, exception/retry behavior, and failure policy; it is not always a good statistical design.
- For money, use smallest integer units in `long` **if the range suffices**, or `BigDecimal`/a transactional ledger system; do not casually use floating-point `double` to store money.

Note that operations like `Long::max`/`min` have no addition overflow, yet unit-conversion logic applied to a sample **before `accumulate`** can still overflow if unchecked `long` arithmetic is used.

## 22. Floating-point rounding error and non-strict associativity

In IEEE 754 `double`, addition requires rounding after every step. For example:

```java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

double left = (a + b) + c;  // 1.0
double right = a + (b + c); // 0.0
```

Both results come from **the exact same three numbers**, yet because grouping differs and `1` is tiny compared to `10^16`, the results differ.

This directly affects `DoubleAccumulator((x,y)->x+y, 0.0)`:
- The implementation may accumulate parts across multiple regions.
- The order of combination across regions/threads is not guaranteed.
- The final result may differ from a single-variable sequential sum.
- An algorithm sensitive to numerical stability may require a different technique.

**Do not rely on `sum` always matching a sequential `for` loop bit-for-bit.** If reproducible results are required, consider fixed partitioning, deterministic reduction order, or a numerically stable summation algorithm, and measure the performance trade-off. If exact precision is required for finance, use exact decimal representations/appropriate integer units rather than treating `DoubleAccumulator` as the solution.

### NaN, Infinity, and ±0.0

`DoubleAccumulator` permits all `double` values, including `NaN`, `Infinity`, and both signs of zero. `Double::max`/`min` carry specific semantics:
- `NaN` typically causes the `min`/`max` result to become `NaN`.
- `-0.0` and `+0.0` can produce outputs of different signs with `max`/`min`.
- `double` addition can yield `Infinity` if it exceeds the finite range.
- Some problems want to ignore non-finite samples (`Double.isFinite`), while others want to flag data errors; **set the policy before accumulating**.

Do not check `sample != Double.NaN`—that expression is **always `true`** under `NaN` semantics. Use `Double.isNaN(sample)` or `Double.isFinite(sample)` depending on your goal.

## 23. Complete program: broken subtraction, overflow, and non-associative double

Create `FloatingAndOverflowDemo.java`:

```java
import java.util.concurrent.atomic.LongAccumulator;

public class FloatingAndOverflowDemo {
    public static void main(String[] args) {
        double a = 1.0e16;
        double b = -1.0e16;
        double c = 1.0;

        System.out.println(
                "floating (a+b)+c = " + ((a + b) + c));
        System.out.println(
                "floating a+(b+c) = " + (a + (b + c)));

        LongAccumulator overflow =
                new LongAccumulator(Long::sum, 0L);
        overflow.accumulate(Long.MAX_VALUE);
        overflow.accumulate(1L);
        System.out.println(
                "long overflow sum = " + overflow.get());

        LongAccumulator bad =
                new LongAccumulator((x, y) -> x - y, 0L);
        bad.accumulate(5);
        bad.accumulate(3);

        System.out.println(
                "bad subtract fold = " + bad.get());
        System.out.println(
                "bad identity right = " + (5 - 0));
        System.out.println(
                "bad identity left = " + (0 - 5));
    }
}
```

```bash
javac -encoding UTF-8 FloatingAndOverflowDemo.java
java FloatingAndOverflowDemo
```

```text
floating (a+b)+c = 1.0
floating a+(b+c) = 0.0
long overflow sum = -9223372036854775808
bad subtract fold = -8
bad identity right = 5
bad identity left = -5
```

**`bad subtract fold = -8` is not a recommended pattern.** This is merely the result of **a single thread in a sample run**; subtraction is unsuitable for a multi-threaded accumulator. More important evidence is that `5 - 0` differs from `0 - 5`, proving `0` **is not a two-sided identity**, and subtraction is neither associative nor commutative.

The first part demonstrates floating-point rounding; the second part demonstrates `long` overflow. These two bugs belong to different domains: **result-combination ordering** and **finite numeric ranges**.

## 24. A practical metrics problem: peak request latency

You can collect maximum elapsed time in nanoseconds or milliseconds:

```java
final LongAccumulator maxLatencyNanos =
        new LongAccumulator(
                Long::max, Long.MIN_VALUE);

void onRequestFinished(long startedNanos) {
    long elapsed = System.nanoTime() - startedNanos;
    maxLatencyNanos.accumulate(elapsed);
}
```

This is a snippet **inside a service class**, not a standalone runnable class. `System.nanoTime()` is used to **measure elapsed time** inside a JVM via tick differences, not raw nano ticks as epoch timestamps. In request-latency domain modeling, elapsed time is normally `>= 0` over valid intervals; you could choose identity `0` if every sample is confirmed non-negative, though `Long.MIN_VALUE` expresses `max` over the full `long` domain.

When building a dashboard:

```java
long observedMax = maxLatencyNanos.get();
```

If many requests are still completing concurrently, `get()` is an **observed statistic**, not an atomic snapshot containing every request strictly before a UTC boundary. For a frequently updated "recently observed max" metric, this consistency level can be acceptable.

If you need **p99 latency**, `max` is insufficient. An accumulator computes only a single aggregate quantity; percentiles require a histogram/quantile estimator or suitable sample distribution—never approximate p99 using `get()` of a `max`. If a dashboard needs `count`, `sum`, and `max`, you can use multiple accumulators, but the three numbers **are not read from a single atomic snapshot** while requests are updating.

## 25. Designing windowed reading and resetting of statistics

Common scenario: "publish statistics every minute and reset". If producers write continuously while the scheduler calls `getThenReset()`, there is a risk that a sample fails to be assigned to any window along the intended boundary.

More semantically sound strategies, depending on requirements:
1. **Pause updates / quiescent point**: wait for all producers of the prior period to finish before calling `getThenReset`, then open the new period. This is the scenario the Javadoc supports well.
2. **Rotate accumulator epochs/objects**: publish a new accumulator so new writers target it; you must have a protocol guaranteeing writers that already grabbed the old epoch reference **have actually finished** before reading/resetting the old epoch.
3. **Use locks/transactions or data snapshots**: if `count`/`sum`/`max` must be published consistently together, guard publication with a synchronization point.
4. **Accept approximate metrics**: many operational observability systems do not need per-request exactness at every tick, provided expected accuracy is documented and the numbers are not used for ledgers/billing.
5. **Use a dedicated metrics library**: if you need sliding windows, histograms, tags, retention, and exporters, choose a system with clear semantics rather than building everything from a single accumulator.

**Merely changing a `volatile` field** from the old accumulator to a new one does not guarantee quiescence: a writer can hold the old reference from before the swap and still update after the scheduler starts reading/resetting. To avoid lost or double-counted updates, you need a complete handoff protocol.

Likewise, `getThenReset` is not a "grab this minute's money total and clear transactions" button for financial applications; business correctness demands its own transaction model.

## 26. Questions to answer before choosing an Accumulator

| Question | Decision guidance |
| --- | --- |
| Is the operator associative and commutative on the **actual input domain**? | If not, do not use a striped accumulator |
| Is the identity valid on **both sides**? | If wrong, results can be wrong even with one thread |
| Does the operator have side effects? | If yes, move side effects out of the operator |
| Are updates very frequent and reads rare? | `Accumulator`/`Adder` may be appropriate |
| Do you need point-in-time atomic snapshot reads? | `AtomicLong` or another synchronization mechanism |
| Only need a counter/sum? | Prefer `LongAdder`/`DoubleAdder` |
| Need `max`/`min` or a custom operator? | `LongAccumulator`/`DoubleAccumulator` |
| Need exact floating-point precision? | Avoid unordered `double` reductions |
| Can `long` overflow? | Check numeric bounds / pick a more exact representation |
| Are `NaN`/`Infinity`/`-0.0` possible? | Define a policy and test it |
| Resetting while producers are running? | Requires quiescence or a snapshot protocol |
| Multiple aggregates that must be mutually consistent? | Needs a shared snapshot mechanism, not disjoint reads |
| Must the empty state be distinguishable from identity? | Needs a separate count/flag with clear consistency |
| Need a throughput benchmark? | Use JMH/load tests and monitor CPU/memory/latency |

This practical checklist matters more than memorizing method names. The APIs are tools for **multi-threaded statistics**; correctness is governed by **operator, domain, and lifecycle**.

## 27. Common mistakes and fixes

| Mistake | Why is it wrong? | Better approach |
| --- | --- | --- |
| `new LongAccumulator(Long::max, 0L)` with negative data | Identity `0` breaks `max` | Use `Long.MIN_VALUE` |
| `new DoubleAccumulator(Double::max, 0.0)` with negative data | Never accepts negative max | Use `Double.NEGATIVE_INFINITY` |
| Using `(a,b)->a-b` | Not associative/commutative, wrong identity | Pick an algebraically valid operator |
| Lambda updating counters/logs/DB inside operator | Can be re-invoked under contention | Pure operator |
| Expecting `accumulate` to return the updated value | Method returns `void` | For immediate update results, consider `AtomicLong.accumulateAndGet` |
| Using `get()` as an atomic checkpoint amid concurrent updates | Not an atomic snapshot | Wait for quiescence or use a snapshot protocol |
| Using `reset()` while producers are running | Reset is racy | Quiescent epoch/handoff |
| Using `getThenReset()` as `getAndSet` | Not an atomic read-clear | Use atomic/lock if linearization is required |
| Reading count and sum from two accumulators and treating them as one transaction | Two reads can happen at different instants | Joint snapshot |
| Using `LongAccumulator` for simple addition instead of `LongAdder` | Unnecessary complexity | `LongAdder` for counts/sums |
| Using `DoubleAccumulator` to sum money | Floating-point has rounding and varying order | Exact representation suited to the domain |
| Assuming `double` sum always matches sequential execution | Non-associative due to rounding | Accept tolerance or use a stable algorithm |
| Using `Double::max` assuming it skips `NaN` | `NaN` can propagate | Filter samples per policy |
| Ignoring `-0.0` vs `+0.0` | `max`/`min` have signed-zero semantics | Test against domain |
| Letting identity stand for "no data" when valid samples can equal identity | Cannot distinguish empty state | Track a separate count/flag |
| Ignoring overflow when summing `long` | Wraps into negative numbers | Bounds checking / safe arithmetic |
| Using `Math.abs(Long.MIN_VALUE)` to normalize all negatives | Absolute value is unrepresentable in `long` | Non-negative domain or `BigInteger` |
| Assuming `LongAccumulator` is always faster than `AtomicLong` | Overhead of extra regions and reads | Benchmark realistic workloads |
| Trying to inspect private cells via reflection/Unsafe | Internal details are not API | Rely on official APIs |
| Using mutable instances as `Map` keys by value | No value-based equality on statistics | Store `long`/`double` snapshots as keys when appropriate |
| Confusing `System.nanoTime` ticks with epoch millis | Two different kinds of time | Only subtract ticks to measure elapsed time |
| Demanding exact point-in-time numbers amid continuous updates | Contract does not provide snapshots | Synchronization/epoch design |

A statistic can be **thread-safe on updates** yet **wrong for business logic** due to overflow, wrong identity, floating-point ordering, or ill-timed resets. Always check both dimensions.

## 28. Exercises and self-check questions

**Question 1.** What operator type does `LongAccumulator` take?  
**Answer:** `LongBinaryOperator`, taking two `long`s and returning one `long`, along with a `long` identity.

**Question 2.** How does `DoubleAccumulator` fundamentally differ from `LongAccumulator`?  
**Answer:** Inputs, output, operator, and identity use `double`; hence `NaN`, `Infinity`, signed zero, and floating-point rounding apply.

**Question 3.** What is the valid identity for `Long::max` across all `long`s?  
**Answer:** `Long.MIN_VALUE`, not `0` if negative numbers are possible.

**Question 4.** What is the valid identity for `Double::min` on the extended `double` domain?  
**Answer:** `Double.POSITIVE_INFINITY`.

**Question 5.** Why should the operator be side-effect-free?  
**Answer:** Under contention, update attempts can fail and the operator can be reapplied, repeating side effects.

**Question 6.** Is `get()` an atomic snapshot while multiple workers are updating?  
**Answer:** No. It may miss concurrent updates occurring during computation.

**Question 7.** Is `reset()` safe while multiple workers are calling `accumulate`?  
**Answer:** No. The Javadoc warns it is racy; use it only when you know no concurrent updates remain.

**Question 8.** Is `getThenReset()` equivalent to `AtomicLong.getAndSet(identity)`?  
**Answer:** No. It has the effect of `get` followed by `reset` and does not guarantee atomic read-clear across concurrent updates.

**Question 9.** When you only need to count requests, should you use `LongAdder` or `LongAccumulator`?  
**Answer:** `LongAdder` is usually clearer and more convenient; `LongAccumulator` fits when a custom operator is needed.

**Question 10.** When you need to know the value immediately after an **atomic** `max` update, what should you consider?  
**Answer:** `AtomicLong.accumulateAndGet(value, Long::max)`, which returns the new result of a single atomic value.

**Question 11.** Does `LongAccumulator` with `Long::sum` automatically prevent overflow?  
**Answer:** No. Java `long` addition can wrap; domain checks or a wider representation are needed.

**Question 12.** Why can `DoubleAccumulator` sums with the same inputs differ from sequential results?  
**Answer:** Combination order across threads/cells is not guaranteed, and floating-point addition is not strictly associative.

**Question 13.** Does `Double::max` ignore `NaN` by default?  
**Answer:** No. A `NaN` sample can turn the result into `NaN`; filtering policy must run beforehand.

**Question 14.** Why do `-0.0` and `+0.0` matter?  
**Answer:** `Double.min`/`max` distinguish zero signs; output can differ depending on the operator.

**Question 15.** To merge error flags from multiple workers independently of order, what operation do you use?  
**Answer:** Bitwise OR `(a,b)->a|b` with identity `0L` if flags are represented as bits in a `long`.

**Question 16.** Why is the subtraction operator unsuitable?  
**Answer:** It is neither commutative nor associative, and `0` is not a two-sided identity.

**Question 17.** Does `LongAccumulator` guarantee no sample has arrived when `get() == Long.MIN_VALUE` with `max`?  
**Answer:** No, because a real sample could equal `Long.MIN_VALUE`.

**Question 18.** Why is swapping the variable holding an old accumulator reference to a new one insufficient for window snapshots?  
**Answer:** A worker already holding the old reference can still update it after the variable is swapped; a handoff/quiescence protocol is required.

**Question 19.** Are `AtomicLong.get()` and `LongAccumulator.get()` the same regarding snapshots?  
**Answer:** No. `AtomicLong` reads a single atomic value; `LongAccumulator` aggregates multiple regions and is not an atomic snapshot under concurrent updates.

**Question 20.** Should an `Accumulator` replace a ledger or database transaction?  
**Answer:** No. It suits high-update statistics, not transactional consistency of business data.

## 29. Summary

- **`LongAccumulator` and `DoubleAccumulator`** belong to `java.util.concurrent.atomic`, have existed since Java 8, and remain suitable for **write-heavy, read-light** statistics.
- **The operator and identity determine correctness**: prefer functions that are side-effect-free, associative, and commutative on the domain, with a valid two-sided identity.
- **`accumulate(x)` is a thread-safe update; `get()` is not an atomic snapshot** if concurrent updates occur.
- **`reset()` and `getThenReset()` are racy**; use them only at a quiescent point or when a synchronization protocol guarantees safety.
- **`LongAdder`/`DoubleAdder`** fit simple counting and summation; **`AtomicLong`** fits when atomic reads/CAS and single-value linearizability are required.
- **`Double`** requires controlling `NaN`, `Infinity`, signed zero, and order-dependent rounding error; **`long`** requires controlling overflow if business logic needs exact sums.
- Accumulators work well for **`max`/`min`/bit flags/GCD** when the operation fits; do not use subtraction or order-dependent logic.
- **Ownership, quiescence, and snapshot consistency** are required when aggregating across multiple accumulators or computing windowed reports.
- Measure real performance with realistic workloads/JMH; do not assume an accumulator is always faster than every atomic in all conditions.

### Applicable official documentation

- [Oracle Java SE 26 — `LongAccumulator`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAccumulator.html): operator, identity, `accumulate`, `get`, `reset`, and `getThenReset` contracts.
- [Oracle Java SE 26 — `DoubleAccumulator`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/DoubleAccumulator.html): numerical stability, unspecified order, and snapshot limits.
- [Oracle Java SE 26 — `LongAdder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html), [`DoubleAdder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/DoubleAdder.html): dedicated addition classes.
- [Oracle Java SE 26 — `AtomicLong`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): `accumulateAndGet`, `getAndAccumulate`, and atomic CAS.
- [Oracle Java SE 26 — `LongBinaryOperator`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/LongBinaryOperator.html), [`DoubleBinaryOperator`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/DoubleBinaryOperator.html): two-argument primitive operators.
- [Oracle Java SE 26 — `Double`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Double.html): `NaN`, signed zero, and floating-point comparisons.
- [Oracle Java SE 26 — `Executors`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Executors.html), [`CountDownLatch`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html): tools for running and testing multi-threaded updates.