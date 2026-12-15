# `SplittableRandom` and Random Sources for Computation

**`java.util.SplittableRandom`** is a **pseudorandom number generator** (*PRNG*) introduced in **Java 8**, particularly useful for providing **dedicated random number streams to forkable computational tasks**. Its standout method is **`split()`**, which creates a child generator whose mutable state is independent of the parent generator. The proper usage pattern is **each task or thread owning its own generator**, rather than sharing a single `SplittableRandom` instance across threads.

**Important note for modern Java:** Since Java 17, the JDK added `java.util.random.RandomGenerator`, `RandomGenerator.SplittableGenerator`, and the **LXM** algorithm family. Current JDK package documentation classifies `SplittableRandom` in the **"legacy" PRNG group by algorithm history**, yet **the class has not been removed and all methods covered here remain supported**. Therefore, this lesson accurately explains the `SplittableRandom` API so you can read and maintain Java 8+ code using it, **without promoting this older algorithm as the best default for brand-new software**. When designing new Java 17+ projects, evaluate modern generators such as **`L64X128MixRandom`** via `RandomGeneratorFactory` and choose an algorithm only after understanding statistical, performance, reproducibility, and security requirements.

Contents include: creating and seeding generators, bounded `nextInt`/`nextLong`/`nextDouble`, `split` and per-task **ownership**, generating streams, Monte Carlo simulation, reproducibility in parallel processing, histogram sanity checks, pitfalls such as shared `Math.random`/`new Random` or modulo bias, selecting modern PRNGs, and security boundaries. There are **seven standalone Java 17+ programs verified on OpenJDK 24**; examples explicitly note which APIs require Java 17 rather than Java 8.

## 1. How does true randomness differ from pseudorandomness?

A PRNG is an algorithm generating a sequence of values from **internal state**. When inputs and call order are preserved, an instance initialized with a fixed seed produces a **reproducible sequence** under matching execution conditions. The sequence appears random under relevant statistical tests yet remains a **deterministic computation**, not physical entropy measurement.

Simulation task examples:
- Rolling a number from 1 to 6 to simulate a die.
- Sampling uniform coordinates in a square to approximate π.
- Generating input samples for Monte Carlo algorithms.
- Splitting a PRNG source across worker subtasks.
- Generating **non-security-sensitive** test data.
- Recording a seed to replay an experiment.

PRNGs differ from **cryptographic sources**: having a uniform-looking histogram does not ensure an attacker cannot predict internal state. Login tokens, password resets, API keys, cryptographic nonces, and salts require a proper security model — **never use `SplittableRandom`**.

In scientific computing, **reproducibility** can matter as much as or more than an "unpredictable" seed. Saving the seed and partition ID helps debug or reproduce a simulation. Still, a seed alone is insufficient if task-splitting schedules or the RNG algorithm change.

## 2. What is `SplittableRandom` designed for?

According to current Javadoc, `SplittableRandom`:
- Generates pseudorandom `int`, `long`, and `double` values with methods resembling `Random`.
- Has a sequence period of **2^64**, per the class description.
- Supports `split()`, creating a new `SplittableRandom` that **shares no mutable state** with the current instance.
- Parent and child generators are expected to exhibit **statistical properties** comparable to independent draws with very high probability; this is not a theorem that "no values ever collide" or an absolute non-collision guarantee.
- **Not thread-safe**: never share one instance for concurrent `nextX` calls across threads.
- **Not cryptographically secure**.
- Provides `ints`, `longs`, and `doubles` streams with splitting support when run as parallel streams.

A fork/join layout works like this:
```text
Parent generator (owner: task A)
   ├─ used exclusively in task A
   ├─ split() → child B (owner: task B)
   │             └─ split() → child D (owner: task D)
   └─ split() → child C (owner: task C)
```

**Each generator has one owner at a time**. `split` does not create a pool of bytes that are mathematically independent in an absolute sense; it is designed to minimize statistical correlation and eliminate shared state.

When spawning a task, call `split()` **on the thread owning the parent** and hand the child to the subtask. Never let multiple tasks call `parent.split()` concurrently on an unsynchronized parent.

## 3. Instantiation: unseeded and seeded constructors

```java
SplittableRandom variable = new SplittableRandom();

SplittableRandom seeded = new SplittableRandom(2026L);
```

This snippet sits inside a method after `import java.util.SplittableRandom;`.

`new SplittableRandom()` initializes with an internally chosen seed that typically varies across runs. It fits when replay from a specific seed is unnecessary. **Do not print a value from the default constructor and hardcode it as a fixed unit-test expectation**: the test does not control the seed.

`new SplittableRandom(long seed)` uses the specified seed. The example `2026L` is a `long`, not a protocol timestamp. Creating two generators with the same seed and calling the same API sequence under identical conditions reproduces the sequence; this is ideal for repeatable test cases.

**There is no `setSeed(long)` on `SplittableRandom` as on `Random`.** To restart from a seed, construct a **new instance**. Every `nextInt` or `split` call advances the instance's state.

Also do not confuse the default seed with a cryptographic seed. Javadoc notes that default construction does not use a cryptographic seed source unless an appropriate system property is configured; even with an unpredictable seed, **the algorithm itself is still not a CSPRNG**.

## 4. Reproducibility is more than remembering one seed

To replay a sequence, you generally must preserve:
1. The **algorithm/generator family** used.
2. The initial generator seed.
3. The exact order and kinds of calls: `nextInt`, `nextLong`, `nextDouble`, `split`, and bounds.
4. The task-splitting tree and child creation order.
5. Runtime version or compatibility verification when golden byte-for-byte output is required across JDKs.
6. Floating-point and reduction ordering when aggregating floating-point results.
7. Identical input datasets and simulation logic versions.

**Using the same seed is not enough if call order changes.** A single extra `nextInt()` in a debug/logging branch shifts all subsequent values. Likewise, `split()` consumes/advances state, so how tasks are partitioned alters each child's sequence.

Do not define "reproducibility" as "regardless of thread count, every run produces the exact same sequence under arbitrary scheduler timing". For stability **per work item**, assign a fixed generator/seed to each work item before running in parallel.

## 5. `nextInt`, `nextLong`, and `nextDouble`

| API | Result |
| --- | --- |
| `nextInt()` | A pseudorandom `int` over the full `int` range |
| `nextInt(bound)` | `int` in **[0, bound)**, `bound` must be positive |
| `nextInt(origin,bound)` | `int` in **[origin, bound)** |
| `nextLong()` | A pseudorandom `long` |
| `nextLong(bound)` | `long` in **[0, bound)**, `bound` must be positive |
| `nextLong(origin,bound)` | `long` in **[origin, bound)** |
| `nextDouble()` | `double` in **[0.0, 1.0)** |
| `nextDouble(bound)` | `double` in **[0.0, bound)** with positive finite `bound` |
| `nextDouble(origin,bound)` | `double` in **[origin, bound)**, both finite and `origin < bound` |

The notation **[a,b)** means `a` **inclusive**, `b` **exclusive**. This convention is critical when simulating dice, selecting array indices, or sampling intervals.

Example:
```java
SplittableRandom random = new SplittableRandom(17L);

int die = random.nextInt(1, 7);    // 1..6
int index = random.nextInt(10);    // 0..9
long delta = random.nextLong(-5, 6); // -5..5
double ratio = random.nextDouble();  // 0.0 <= ratio < 1.0
```

These local variables hold results of sequential calls. **You cannot predict an exact value without running the same algorithm and seed**, yet you can guarantee they lie within their valid bounds.

Never write `nextInt(1,6)` to simulate a six-sided die: it yields **1..5** only. Never add 1 to every result without checking the bound — an off-by-one shift can push values out of range.

## 6. Why use bounded APIs instead of modulo?

An error-prone pattern:

```java
int bad = Math.abs(random.nextInt()) % 6;
```

This is an **anti-pattern** inside a method with `random`. It carries multiple risks:
- `Math.abs(Integer.MIN_VALUE)` stays negative due to `int` overflow.
- `% 6` introduces **modulo bias** when the input space size is not divisible by 6.
- Getting `1..6` also requires adding 1 and guarding signs.
- For `long` and wide ranges, computing `bound-origin` carelessly can overflow.

Instead use:

```java
int die = random.nextInt(1, 7);
```

The API produces values within `[origin, bound)` and applies proper mapping/rejection sampling per contract rather than naive modulo. There is no need to hand-roll a rejection loop just to draw uniformly from an integer range.

**Statistical note:** a good PRNG still only approximates a uniform distribution under its generator model. Bounded APIs do not make an algorithm cryptographically secure, eliminate modeling flaws, or guarantee exact equal counts in small histograms.

## 7. Example 1 — same seed, same sequence, and reproducible `split`

Create `SeedReproDemo.java`:

```java
import java.util.Arrays;
import java.util.SplittableRandom;

public class SeedReproDemo {
    public static void main(String[] args) {
        SplittableRandom a = new SplittableRandom(2026L);
        SplittableRandom b = new SplittableRandom(2026L);

        int[] seqA = a.ints(8, 1, 11).toArray();
        int[] seqB = b.ints(8, 1, 11).toArray();

        System.out.println(
                "first=" + Arrays.toString(seqA));
        System.out.println(
                "same seed=" + Arrays.equals(seqA, seqB));

        SplittableRandom x = new SplittableRandom(42);
        SplittableRandom y = new SplittableRandom(42);

        SplittableRandom childX = x.split();
        SplittableRandom childY = y.split();

        System.out.println(
                "split child same seed=" +
                (childX.nextLong() == childY.nextLong()));

        System.out.println(
                "parent after split reproducible=" +
                (x.nextInt() == y.nextInt()));
    }
}
```

```bash
javac -encoding UTF-8 SeedReproDemo.java
java SeedReproDemo
```

Output verified on OpenJDK 24:

```text
first=[3, 2, 10, 8, 10, 3, 1, 8]
same seed=true
split child same seed=true
parent after split reproducible=true
```

Why do two children split from two same-seed parents yield identical values? Because both parents shared **the exact same state when `split()` was called**, so both children were derived identically. This verifies **replay**, not that multiple children split sequentially from **the same parent** will match each other.

**Note on golden outputs:** exact numbers reflect the algorithm and implementation in the tested environment. For long-term reproducibility across JDK releases or different algorithms, record the algorithm and verify cross-version compatibility; never hardcode demo numbers into long-lived scientific assertions without cross-version verification.

## 8. Integer bounds, floating-point bounds, and argument validation

For `nextInt(origin,bound)`, `origin < bound` is required, though `origin` may be negative. For `nextInt(bound)`, `bound > 0` is required. The `long` overloads follow the same rules.

For `double`, watch for `NaN`, `Infinity`, and empty intervals. Usage:
```java
random.nextDouble(2.5, 3.5); // [2.5,3.5)
```

If `origin` is non-finite, `bound` is non-finite, or `origin >= bound`, the two-argument overload throws `IllegalArgumentException`. This standard API is safer than hand-writing `origin + (bound-origin) * nextDouble()` without checking overflow, rounding, and `Infinity`.

**`double` samples cannot cover every real number uniformly**, because `double` represents only a discrete set of floating-point values. Finite precision and rounding are inherent to floating-point arithmetic, not an idealized continuous distribution.

**Watch out for "inclusive bound":** for a 6-sided die use `bound=7`; for `double`, keep the API's half-open interval. Never call `nextDouble(0,1+epsilon)` trying to include `1.0`, as doing so distorts the distribution and risks picking a bad epsilon.

## 9. Example 2 — checking bounds and invalid input errors

Create `BoundsDemo.java`:

```java
import java.util.SplittableRandom;

public class BoundsDemo {
    public static void main(String[] args) {
        SplittableRandom r = new SplittableRandom(17);

        boolean valid = true;
        for (int i = 0; i < 10_000; i++) {
            int die = r.nextInt(1, 7);
            long offset = r.nextLong(-5L, 6L);
            double v = r.nextDouble(2.5, 3.5);

            valid &= die >= 1 && die < 7
                    && offset >= -5 && offset < 6
                    && v >= 2.5 && v < 3.5;
        }

        System.out.println("all within bounds=" + valid);

        try {
            r.nextInt(0);
        } catch (IllegalArgumentException ex) {
            System.out.println("bound 0 rejected=true");
        }

        try {
            r.nextInt(9, 9);
        } catch (IllegalArgumentException ex) {
            System.out.println("origin==bound rejected=true");
        }

        try {
            r.nextDouble(Double.NaN, 1);
        } catch (IllegalArgumentException ex) {
            System.out.println("NaN origin rejected=true");
        }

        try {
            r.nextLong(5L, 5L);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "long empty interval rejected=true");
        }

        try {
            r.ints(-1L, 1, 7);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "negative stream size rejected=true");
        }
    }
}
```

```bash
javac -encoding UTF-8 BoundsDemo.java
java BoundsDemo
```

```text
all within bounds=true
bound 0 rejected=true
origin==bound rejected=true
NaN origin rejected=true
long empty interval rejected=true
negative stream size rejected=true
```

A 10,000-iteration loop sanity-checks the **values stay within bounds** property, though it does not prove an ideal distribution. Failure cases are wrapped in `try/catch` so the program continues running and verifies `IllegalArgumentException`.

With a negative stream size, the exception is thrown immediately when calling `ints(-1L,...)`. You do not need to consume the stream to detect an invalid count parameter.

## 10. `split()`: splitting one generator into two separate states

Core Java 8 API:

```java
SplittableRandom parent = new SplittableRandom(123L);

SplittableRandom child = parent.split();

int a = parent.nextInt(1, 7);
int b = child.nextInt(1, 7);
```

After `split()`, `parent` and `child` are **two distinct objects** sharing no mutable state. Either can generate values, and either can be split again to build a PRNG tree.

Key facts:
- `split` **updates `parent`'s state**, so split order matters for replay.
- `split` does not create a thread-safe shared "pool" for arbitrary concurrent callers.
- `child` should be handed off to a new owner (thread/task) and not also used by the parent while the child task runs.
- Generating low-correlation sequences is a **statistical expectation**, not a guarantee that two generators can never emit the same number.
- "Independent state" refers to **object state**, not an absolute mathematical guarantee of statistical independence.

Ownership diagram:

```text
Thread A:
  parent = seeded PRNG
  childB = parent.split()
  childC = parent.split()
  submit Task B(childB)
  submit Task C(childC)
  continue using parent on Thread A

Thread B uses childB only
Thread C uses childC only
```

If an application processes 4 fixed tasks, a clean pattern is to **split 4 children in deterministic task-ID order before submitting**. Pre-splitting deterministically keeps each task's output independent of scheduler execution order.

## 11. Why shouldn't one `SplittableRandom` be shared across threads?

Javadoc explicitly states `SplittableRandom` is **not thread-safe**. If two threads call `nextInt` concurrently on the same instance, state updates can race; the generated sequence and internal state may violate program assumptions.

Anti-pattern:

```java
// ANTI-PATTERN: same generator instance used across multiple threads.
SplittableRandom shared = new SplittableRandom(123);
executor.submit(() -> shared.nextInt());
executor.submit(() -> shared.nextInt());
```

This snippet assumes an `ExecutorService executor` inside a class. Even if both calls return an `int`, there is **no thread-safety contract**, so you cannot rely on lucky scheduling to assume correctness.

Instead:

```java
SplittableRandom master = new SplittableRandom(123);
SplittableRandom forTaskA = master.split();
SplittableRandom forTaskB = master.split();

executor.submit(() -> forTaskA.nextInt());
executor.submit(() -> forTaskB.nextInt());
```

Children are created **sequentially before submission** on the single thread owning `master`. Thereafter each task uses only its own instance.

Do not reflexively wrap `synchronized(shared)` when your goal is **parallel throughput**, as that reintroduces contention on a shared resource and makes results depend on lock-acquisition order. Full synchronization may be thread-safe, yet defeats the purpose of `SplittableRandom`.

## 12. Reproducibility in parallel tasks: bind the RNG to the **work item**

Two easily confused models:
1. **Per-thread generator:** each thread owns an RNG; good for throughput, yet results depend on which worker receives which task. Changing thread counts or scheduling changes the numbers each work item receives.
2. **Per-work-item generator:** each job ID receives its own RNG, created in a deterministic order. Whichever thread executes that job uses the exact same RNG and call sequence, making per-job output reproducible.

When comparing sequential vs. parallel runs, the second model is far stronger.

Example:
- Start from one master seed.
- Call `master.split()` four times **on the caller thread**, in task order 0,1,2,3.
- Each task runs exactly 10,000 calls to `nextInt(1,7)` on its own child.
- Collect `Future` results **in job order**, not completion order.
- Compare against a sequential run creating `master` from the same seed and splitting children in the same order.

When each job's computation is deterministic and free of shared mutable state, per-job outputs match. The scheduler does not need to execute jobs in any fixed order.

**No guarantee** applies that arbitrary parallel floating-point tree reductions are bitwise-identical to sequential summation, because floating-point addition is not strictly associative. Exact comparisons require matching reduction structure or ordering.

## 13. Example 3 — splitting children per work item, parallel vs. sequential

Create `OwnedSplitTasksDemo.java`:

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.SplittableRandom;

public class OwnedSplitTasksDemo {
    static List<Long> compute(
            boolean threaded) throws Exception {

        SplittableRandom master = new SplittableRandom(99L);
        List<Callable<Long>> jobs = new ArrayList<>();

        for (int i = 0; i < 4; i++) {
            SplittableRandom local = master.split();

            jobs.add(() -> {
                long total = 0;
                for (int n = 0; n < 10_000; n++) {
                    total += local.nextInt(1, 7);
                }
                return total;
            });
        }

        List<Long> output = new ArrayList<>();

        if (threaded) {
            ExecutorService pool =
                    Executors.newFixedThreadPool(4);

            try {
                for (Future<Long> f : pool.invokeAll(jobs)) {
                    output.add(f.get());
                }
            } finally {
                pool.shutdown();
            }
        } else {
            for (Callable<Long> job : jobs) {
                output.add(job.call());
            }
        }

        return output;
    }

    public static void main(String[] args) throws Exception {
        List<Long> serial = compute(false);
        List<Long> parallel = compute(true);

        System.out.println(
                "parallel per-job totals=" + parallel);
        System.out.println(
                "parallel equals serial=" +
                        serial.equals(parallel));
        System.out.println(
                "total=" +
                        parallel.stream()
                                .mapToLong(Long::longValue)
                                .sum());
    }
}
```

```bash
javac -encoding UTF-8 OwnedSplitTasksDemo.java
java OwnedSplitTasksDemo
```

```text
parallel per-job totals=[35336, 35082, 34952, 34998]
parallel equals serial=true
total=140368
```

**Why is the output reproducible?** Both calls to `compute` start with master seed `99L`, split 4 children in the exact same order, and dedicate each child to one `Callable` summing **10,000 die rolls**. `invokeAll` returns the `Future` list in input job order, and the code collects in that order. Even if the scheduler runs job 3 before job 0, each job uses its own child PRNG.

Never share a child across two jobs. Never use an `AtomicInteger` to pull numbers concurrently from `master` across threads expecting per-task reproducibility. If the job count changes, the split sequence changes; comparative experiments must record **both seed and partition scheme**.

## 14. Streams from `SplittableRandom`

In addition to single-value methods, the Java 8 API provides:
- `ints()`: effectively infinite stream of pseudorandom `int` values.
- `ints(streamSize)`: bounded-length stream.
- `ints(origin,bound)`: stream with value bounds.
- `ints(streamSize,origin,bound)`: bounded in both count and value range.
- Matching `longs()`/`longs(...)` and `doubles()`/`doubles(...)`.

Example:

```java
SplittableRandom r = new SplittableRandom(123);

int[] dice = r.ints(12, 1, 7).toArray();

long sum = r.longs(100, -5, 6).sum();

double average = r.doubles(10_000).average()
        .orElseThrow();
```

This is a snippet inside a method. **Stream methods are lazy**: values are drawn only when consumed by a terminal operation. An instance backing an active stream must not be mutated concurrently by another thread calling `nextX` without an explicit ownership protocol.

Overloads without `streamSize` create an **effectively unbounded** stream. Never call `r.ints().count()` expecting termination; always use `limit(n)` or the `streamSize` parameter.

Calling `toArray()`/`sum()`/`average()` suits controlled sample sizes; streams drawing hundreds of millions of values consume significant CPU and time even without storing every element.

## 15. What does `ints(...).parallel()` mean?

Per Javadoc, streams created by `SplittableRandom` are designed to support **splitting during parallel stream execution**. The runtime can split generators across worker traversals.

Example:

```java
long count = new SplittableRandom(123)
        .ints(100_000, 1, 7)
        .parallel()
        .count();
```

Here `count` is deterministically **100000** per the requested stream size; however, never assume the element sequence in a parallel stream matches **the sequential order**. How the stream splits and consumes elements affects which generator produces each number.

**Do not assume a `SplittableRandom` becomes thread-safe just because its stream supports `parallel()`.** The class's stream implementation manages internal splitting; sharing the same `SplittableRandom` instance directly across threads yourself is completely different.

If you need **deterministic per-job results**, create dedicated owned generators as in `OwnedSplitTasksDemo` instead of using a parallel random stream and expecting identical element-by-element placement across schedules.

## 16. Example 4 — finite streams and basic statistics

Create `StreamsAndStatisticsDemo.java`:

```java
import java.util.Arrays;
import java.util.IntSummaryStatistics;
import java.util.SplittableRandom;

public class StreamsAndStatisticsDemo {
    public static void main(String[] args) {
        SplittableRandom r = new SplittableRandom(123);

        System.out.println(
                "dice sample=" +
                        Arrays.toString(
                                r.ints(12, 1, 7).toArray()));

        System.out.println(
                "empty stream count=" +
                        new SplittableRandom(1)
                                .ints(0, 1, 7).count());

        int[] sample = new SplittableRandom(123)
                .ints()
                .limit(5)
                .toArray();

        System.out.println(
                "limit 5 count=" + sample.length);

        IntSummaryStatistics stats =
                new SplittableRandom(123)
                        .ints(100_000, 1, 7)
                        .parallel()
                        .summaryStatistics();

        System.out.println(
                "parallel count=" + stats.getCount());

        System.out.println(
                "parallel min/max valid=" +
                (stats.getMin() >= 1
                        && stats.getMax() <= 6));

        System.out.println(
                "sample and stream finite=" +
                        (stats.getCount() == 100_000));
    }
}
```

```bash
javac -encoding UTF-8 StreamsAndStatisticsDemo.java
java StreamsAndStatisticsDemo
```

```text
dice sample=[3, 2, 1, 1, 4, 1, 3, 4, 2, 6, 4, 1]
empty stream count=0
limit 5 count=5
parallel count=100000
parallel min/max valid=true
sample and stream finite=true
```

The test avoids asserting specific numbers emitted by the parallel stream — what is stable under the **API contract** is the exact count and values falling in `[1,7)`. For a fixed seed and the same implementation, the initial sequential array can repeat as shown; for parallel streams, never write regression checks against element order without controlling splitting.

`ints(0,1,7)` returns an empty stream of size 0, unlike unbounded `ints()`.

## 17. What is Monte Carlo simulation and why does it fit PRNGs?

Monte Carlo methods use many **pseudorandom samples** to approximate quantities that are hard to compute directly. Classic example estimating π:

- Pick independent `x`, `y` in **[0,1)**.
- A point lies inside the unit quarter-circle of radius 1 when `x*x + y*y <= 1`.
- Ideal probability is the quarter-circle area divided by the unit square area: **π/4**.
- After `N` points, let `hits` be the points inside the circle: **π ≈ 4 × hits / N**.

Formula:

```text
N = 100000
hits = count where x*x + y*y <= 1
estimatedPi = 4.0 * hits / N
```

This is a **statistical estimate**, not an exact calculation of π. More samples typically reduce average error at roughly `1/sqrt(N)`, though increasing `N` does not guarantee every single run gets closer to π. PRNG quality, summation method, and floating-point arithmetic all play a role.

`SplittableRandom` serves well as a Java 8 example for **non-cryptographic** simulation; for Java 17+ and heavy scientific workloads, compare against modern PRNGs in `java.util.random` per current documentation.

## 18. Example 5 — replayable Monte Carlo estimation of π

Create `PiMonteCarloDemo.java`:

```java
import java.util.Locale;
import java.util.SplittableRandom;

public class PiMonteCarloDemo {
    static long hits(long seed, int count) {
        SplittableRandom r = new SplittableRandom(seed);
        long hits = 0;

        for (int i = 0; i < count; i++) {
            double x = r.nextDouble();
            double y = r.nextDouble();

            if (x * x + y * y <= 1.0) {
                hits++;
            }
        }

        return hits;
    }

    public static void main(String[] args) {
        int n = 100_000;
        long hits = hits(12345, n);
        double pi = 4.0 * hits / n;

        System.out.println("samples=" + n);
        System.out.println("inside=" + hits);

        System.out.printf(
                Locale.ROOT,
                "estimated pi=%.5f%n", pi);

        System.out.println(
                "replay equal=" +
                        (hits == hits(12345, n)));

        System.out.println(
                "plausible=" +
                        (pi > 3.0 && pi < 3.3));
    }
}
```

```bash
javac -encoding UTF-8 PiMonteCarloDemo.java
java PiMonteCarloDemo
```

```text
samples=100000
inside=78644
estimated pi=3.14576
replay equal=true
plausible=true
```

`3.14576` is the result of **a single verified run on OpenJDK 24** with that specific seed and algorithm. It is an estimate, not the true value of π. Never require every JDK or algorithm to produce identical digits unless cross-version portability is contracted.

`Locale.ROOT` ensures a consistent `.` decimal separator when formatting across environments with different locales.

For multi-task simulations, give each task **its own seed or split child**, then sum `hits` as `long` in a deterministic order. Never share a mutable generator across tasks. For massive sample counts, guard against `int`/`long` overflow when summing counts.

## 19. Histograms: uniform randomness does not mean equal bin counts

Rolling a fair die `N=120000` times gives an **expected** count of `20000` per face, not an exact `20000` in a single trial.

Simple sanity checks:
- Generate many `nextInt(1,7)` draws.
- Tally into six bins.
- Verify no value falls outside `1..6`.
- Verify the sum of bins equals `N`.
- Check whether bin spread looks reasonable for the sample size.
- To rigorously evaluate PRNG quality, use dedicated statistical test suites; never infer security from a small histogram.

Counts like `[19822,20149,...]` do not prove perfection, yet catch mapping, bound, and tally bugs. Even modulo instead of bounded APIs can yield a fairly even short histogram, so a histogram alone does not prove absence of modulo bias.

## 20. Example 6 — die distribution tally

Create `DistributionSanityDemo.java`:

```java
import java.util.Arrays;
import java.util.SplittableRandom;

public class DistributionSanityDemo {
    public static void main(String[] args) {
        SplittableRandom r = new SplittableRandom(321);
        int[] bins = new int[6];

        for (int i = 0; i < 120_000; i++) {
            bins[r.nextInt(1, 7) - 1]++;
        }

        System.out.println(
                "counts=" + Arrays.toString(bins));

        int minimum =
                Arrays.stream(bins).min().orElseThrow();
        int maximum =
                Arrays.stream(bins).max().orElseThrow();

        System.out.println(
                "total=" + Arrays.stream(bins).sum());
        System.out.println(
                "all bins populated=" + (minimum > 0));
        System.out.println(
                "spread=" + (maximum - minimum));
    }
}
```

```bash
javac -encoding UTF-8 DistributionSanityDemo.java
java DistributionSanityDemo
```

```text
counts=[19822, 20149, 20006, 20035, 19942, 20046]
total=120000
all bins populated=true
spread=327
```

Bin counts were verified on OpenJDK 24. `spread` is `max - min`, not a sufficient statistical quality metric for choosing a research generator. For major scientific experiments, evaluate autocorrelation, independence, period, and relevant statistical properties; for stronger statistical quality, inspect the modern algorithms in `java.util.random`.

Because `nextInt(1,7)` produces `1..6`, the bin index is `face - 1`, staying within `0..5`. Never write `r.nextInt(7)` minus 1, which can produce `-1`.

## 21. Uniform distribution does not replace other distributions

`SplittableRandom.nextDouble()` draws uniformly from `[0,1)`. Many problems require **non-uniform** distributions:
- Gaussian/normal for measurement noise.
- Exponential for certain waiting-time models.
- Poisson for event counts in fixed intervals.
- Weighted categorical sampling for unequal probabilities.
- Uniform sampling over non-rectangular geometric regions.

Never use `nextInt(1,7)` to model a loaded die with unequal face probabilities. Use an appropriate sampling algorithm for the target distribution.

**Version distinction:** since Java 17, `SplittableRandom` implements `RandomGenerator` and inherits current default methods such as `nextGaussian`/`nextExponential`. **Do not teach that these newer methods existed on `SplittableRandom` in Java 8.** For Java 17+ applications, design against the `RandomGenerator` interface and choose an appropriate algorithm; for specialized statistical distributions, use a dedicated library rather than ad-hoc combinations of `nextDouble`.

## 22. How does Java 17's `RandomGenerator` API change design?

`java.util.random` was introduced in **JDK 17** to provide a unified framework for PRNGs. Key interfaces:
- `RandomGenerator`: contract for PRNGs with bounded and stream methods.
- `RandomGenerator.SplittableGenerator`: supports `split()` for task-based generators.
- `RandomGenerator.StreamableGenerator`: produces streams of generators for parallel computing.
- `RandomGeneratorFactory`: creates instances by algorithm name and supports discovery.

`SplittableRandom` has existed since Java 8 and implements the corresponding interfaces on JDK 17+. However, `java.util.random` documentation **places `SplittableRandom` in the legacy group** alongside older generators; that classification reflects **algorithm families predating JDK 17**, not class removal or breakage of existing code.

**Modern choice for new code:** current Java SE docs highlight `L64X128MixRandom` as an algorithm with a good balance of speed, state size, and period for many non-cryptographic workloads. Other LXM variants suit different period or correlation needs. Do not assume one algorithm wins every workload; consult documentation, simulation requirements, and benchmarks.

If a project must run on Java 8, `RandomGeneratorFactory` and the LXM interfaces are **unavailable** on that runtime. Within Java 8, `SplittableRandom` and `split()` remain valid tools for existing algorithms; when planning an upgrade, this is a clear migration point.

## 23. Comparing current random sources in Java

| Option | Purpose | Limits/warnings |
| --- | --- | --- |
| `SplittableRandom` | Java 8+ simulation, fork/join with per-child RNG | Legacy family in Java 17+, not thread-safe, not a CSPRNG |
| `RandomGeneratorFactory.of("L64X128MixRandom")` | Java 17+ non-crypto simulation with modern LXM generator | Manage ownership explicitly; not thread-safe by default |
| `ThreadLocalRandom.current()` | Per-thread RNG reducing contention vs. shared `Random` | Not easily seeded for per-task replay; not cryptographic |
| `java.util.Random` | Legacy code needing `Random` API/seeding compatibility | Traditional algorithm in legacy group; not recommended default for statistical quality |
| `SecureRandom` | Security tokens, keys, nonces, salts | Different cost and provider behavior; requires proper cryptographic design |
| `Math.random()` | Quick `double` convenience for simple logic | No API for explicit seeding or per-task partitioning; unsuitable for large replayable simulations |
| `RandomGenerator` interface | Decouples random consumers from concrete algorithm | Java 17+; concrete implementations have distinct contracts/state |

For new non-cryptographic Java 17+ code, **program to `RandomGenerator` or `SplittableGenerator`** instead of tying every method parameter to `SplittableRandom`, unless a class-specific feature is needed. That makes swapping algorithms straightforward as benchmarks or statistical evaluations evolve.

**`SecureRandom` is not the default simulation generator** simply because "more secure means better"; it serves cryptographic use cases with different trade-offs. Conversely, **never use `SplittableRandom`/LXM for security tokens** even with a seemingly secret or multi-byte seed.

## 24. Example 7 — modern LXM generator via `RandomGeneratorFactory`

Create `ModernRngDemo.java` (requires **JDK 17+**):

```java
import java.util.SplittableRandom;
import java.util.random.RandomGenerator;
import java.util.random.RandomGeneratorFactory;

public class ModernRngDemo {
    public static void main(String[] args) {
        RandomGeneratorFactory<RandomGenerator> factory =
                RandomGeneratorFactory.of(
                        "L64X128MixRandom");

        RandomGenerator a = factory.create(123L);
        RandomGenerator b = factory.create(123L);

        System.out.println(
                "algorithm=" + factory.name());

        System.out.println(
                "seed repeatable=" +
                        (a.nextLong() == b.nextLong()));

        System.out.println(
                "supports splitting=" +
                        (a instanceof
                                RandomGenerator.SplittableGenerator));

        RandomGenerator.SplittableGenerator p =
                (RandomGenerator.SplittableGenerator)
                        factory.create(123L);

        RandomGenerator child = p.split();

        System.out.println(
                "child is generator=" + (child != null));
        System.out.println(
                "split stream size=" + p.splits(4).count());

        System.out.println(
                "legacy SplittableRandom supported=" +
                        (new SplittableRandom(123L)
                                instanceof RandomGenerator
                                        .SplittableGenerator));
    }
}
```

```bash
javac -encoding UTF-8 ModernRngDemo.java
java ModernRngDemo
```

```text
algorithm=L64X128MixRandom
seed repeatable=true
supports splitting=true
child is generator=true
split stream size=4
legacy SplittableRandom supported=true
```

Explanation:
- `RandomGeneratorFactory.of("L64X128MixRandom")` selects a specific LXM algorithm rather than an unnamed default implementation.
- Two generators created with the same algorithm and seed produce identical results on matching `nextLong` calls.
- This LXM algorithm supports splitting; casting to `SplittableGenerator` enables `split` and `splits(4)`.
- `splits(4).count()` counts **four generated child generators from the stream**, not four random integers.
- `SplittableRandom` still implements the splitting interface in JDK 17+ even though classified in the legacy group.

**Check API availability:** this program **does not run on Java 8**, because `java.util.random` was introduced in Java 17. On Java 8, use concrete `SplittableRandom` with `split()` and `ints`/`longs`/`doubles` as shown in earlier examples.

Do not blindly cast every `RandomGenerator` to `SplittableGenerator`; check `instanceof` or select a factory algorithm documented to support splitting.

## 25. Java 17+ features not to back-attribute to Java 8

| Capability | Java 8 `SplittableRandom` | JDK 17+ |
| --- | --- | --- |
| `SplittableRandom(long seed)` constructor | Yes | Yes |
| `nextInt`, `nextLong`, `nextDouble`, bounded overloads | Yes | Yes |
| No-arg `split()` | Yes | Yes |
| `ints`, `longs`, `doubles` and size/range overloads | Yes | Yes |
| `nextBytes(byte[])` | **Not in Java 8** (added later) | Yes |
| `RandomGenerator` interface | No | Yes |
| `RandomGenerator.SplittableGenerator` | No | Yes |
| `RandomGeneratorFactory` | No | Yes |
| `SplittableRandom.splits(n)` generator stream | No | Yes |
| `RandomGenerator` default methods like `nextGaussian` | Not via new interface | Yes per JDK 17+ API |
| `L64X128MixRandom` | No | Yes |

Studying a module titled "Java 8" does not imply Java 8 is the best runtime for new applications. It means original Java 8 concepts are taught accurately and distinguished from modern APIs **without mixing up versions**.

JDK 17+ provides new PRNG options engineered for improved statistical properties. When upgrading systems, assess replay requirements for past studies: **changing the algorithm changes the entire random sequence even with the same seed**. Never swap RNG implementations silently and expect old golden outputs to match number-for-number.

## 26. Reproducibility and scientific testing: different levels of "same"

Distinguish:
1. **Same seed, same generator, same call order**: identical sequence in matching environments.
2. **Same seed, different algorithm**: sequences are not expected to match.
3. **Same seed, different split tree**: child RNGs and per-task outputs change.
4. **Same seed, different worker count**: outputs can change if generators are bound to threads rather than work items.
5. **Same stochastic model, different seed**: individual samples differ, while expected statistics converge with enough samples.
6. **Same source, parallel floating-point sum**: different summation orders can alter low-order bits.
7. **Same distribution, different hardware/JDK**: verify implementation, floating-point modes, and versions for strict exactness.

In CI, prefer property tests such as:
- Every `nextInt(1,7)` lies in `1..6`.
- Generators with identical seed and call sequence produce identical outputs.
- Per-task results from dedicated generators match between sequential and parallel runs under the same partition scheme.
- Monte Carlo estimates lie within justified statistical tolerances rather than asserting π to many fixed digits.
- Mutable generators are never shared across tasks.

**Never run randomized test data without recording the seed**, causing flaky failures you cannot reproduce. When tests fail, log the **seed and test case ID**, without logging secrets or sensitive user data.

## 27. Seed management for replayable jobs

A practical workflow:
1. Pick a **master seed** (e.g. `long 20261106L`) and store it in job metadata.
2. Record the **algorithm name** and JDK/build version when long-term reproducibility is required.
3. Establish a stable ordering of work-item IDs.
4. Derive child generators sequentially via `split()` or use a dedicated, tested deterministic seed-derivation scheme.
5. Assign each child to its exact work item without sharing mutable RNGs.
6. Never let scheduler timing or queue order alter child creation order.
7. Collect results in the defined deterministic order.
8. Record model parameters, input data versions, and summary statistics.
9. When migrating from `SplittableRandom` to LXM, record the algorithm in metadata and expect different sample sequences.
10. When statistical reproducibility rather than bitwise identity is required, specify tolerances and validation criteria.

Do not call `System.nanoTime()` inside each task as a reproducibility strategy: it cannot be replayed and does not guarantee well-separated seeds across designs.

`split()` works well when the task tree follows a clear deterministic order; when job IDs are dynamic and must be completely independent of arrival order, a well-designed **derive-seed-by-stable-ID** scheme can fit better. Evaluate mixing quality and collision risk rather than writing `masterSeed + id` and assuming it is safe everywhere.

## 28. Security: never use `SplittableRandom` for secrets

Cases where you must **never use** `SplittableRandom`, `Random`, `ThreadLocalRandom`, or ordinary LXM PRNGs:
- Generating **password reset tokens** or magic login links.
- Generating session secrets, API keys, or OAuth state requiring unpredictability.
- Generating cryptographic salts, IVs, or nonces when protocols require security properties.
- Generating private keys or entropy bytes for key derivation.
- Generating verification codes if an adversary could exploit output predictability.
- Generating secrets relying merely on a "hard-to-guess" seed.

Use `java.security.SecureRandom` or a dedicated cryptographic library designed for your use case. `SecureRandom` has its own providers, seeding strategies, and APIs; follow system security guidelines rather than merely swapping class names.

**Do not misunderstand:** `java.util.secureRandomSeed=true` does not make `SplittableRandom` cryptographically secure. That property affects only the default seed source, **not the algorithm**, which remains non-CSPRNG.

Even when seeds are logged, a seed is not always a secret, though it reveals how to replay a simulation. For security-sensitive tasks, build a proper threat model instead of applying Monte Carlo replay ideas to token generation.

## 29. `ThreadLocalRandom` vs. `SplittableRandom`: different goals

`ThreadLocalRandom.current()` gives a generator bound to the current thread. It is ideal when threads just need random numbers **without controlling seeds** and without contending on a shared `Random` instance.

`SplittableRandom` fits when a computation **forks subtasks** and needs to hand dedicated child generators to each subtask. It supports **explicit seeds** for testing and clear tree branching via `split()`.

| Question | `ThreadLocalRandom` | `SplittableRandom` |
| --- | --- | --- |
| Used directly across threads on one instance? | Each thread calls its own `current()` | Never share instances; each task owns a child |
| Need explicit seed for per-task replay? | Not its strength | Has `long seed` constructor and split strategy |
| Has `split()`? | Not a public task-splitting API | Yes |
| Safe for cryptographic secrets? | No | No |
| Easy in thread pools when replay isn't needed? | Yes | Requires explicit ownership and setup |
| Choosing for new Java 17+ code? | Evaluate alongside modern PRNGs | Consider legacy classification and LXM |

**Do not confuse "ThreadLocalRandom avoids manual sharing" with "per-work-item determinism".** If task A runs on thread 1 today and thread 3 tomorrow, numbers from `ThreadLocalRandom` will differ even with identical inputs.

## 30. Performance: measure rather than guess

No single random source is fastest across every workload. Measure:
- `nextX` call frequency per job.
- Cost of creating/splitting generators vs. actual simulation compute.
- Task count and physical CPU cores.
- Workload partitioning and memory locality.
- Lock contention if anyone mistakenly shares a synchronized generator.
- Distribution and bound shapes (rejection sampling cost varies).
- PRNG overhead relative to core scientific math.
- Single-thread vs. parallel stream vs. per-task generator behavior.
- Distribution and period requirements of the model.
- Impact of switching from `SplittableRandom` to `L64X128MixRandom` or other LXM generators.

For JVM microbenchmarks, use **JMH** instead of `System.nanoTime` loops without warmup. The JIT compiler can eliminate unused values, creating bogus speedups. Never run heavy profilers or logging inside hot loops and attribute that cost to RNG overhead.

**Correctness first, speed second**: a fast generator shared unsafely across threads invalidates simulation results. A higher-quality algorithm seeded poorly can likewise produce unintended correlations.

## 31. Common pitfalls and fixes

| Pitfall | Why is it dangerous? | Proper approach |
| --- | --- | --- |
| Sharing one `SplittableRandom` across threads | Class is not thread-safe | Split per task with clear ownership |
| Assuming `split` yields sequences with **zero overlap** | Misunderstands probability | Means "good statistical properties with high probability" |
| Calling `split()` concurrently from multiple threads on one parent | Parent has shared mutable state | Split on owner thread before submitting |
| Assuming same seed guarantees parallel replay | Task scheduling and call order vary | Bind RNG per work-item ID |
| Allocating a new RNG on every loop iteration | Higher overhead, loses seed control | Reuse RNG within owner scope |
| `Math.abs(nextInt()) % n` | `MIN_VALUE` overflow, modulo bias | `nextInt(n)` |
| `nextInt(1,6)` for a 6-sided die | Exclusive upper bound omits 6 | `nextInt(1,7)` |
| `nextInt(0)` | Bound must be positive | Validate before calling |
| `nextInt(7,7)` | Empty interval | `origin < bound` |
| `nextDouble(NaN,1)` | `NaN` is not finite | Valid finite bounds |
| `ints()` then `count()` unbounded | Effectively infinite stream | `ints(n)` / `limit(n)` |
| Using `parallel` and asserting identical sequence to sequential | Splitting/scheduling alters order | Test bounds/stats or per-job RNGs |
| Using `ThreadLocalRandom` expecting per-job seeded replay | Thread-bound, not job-bound | Seeded per-task generator |
| Switching to LXM while asserting exact `SplittableRandom` output | Different algorithm | Record algorithm/version, update expectations |
| Calling `java.util.random` APIs in Java 8 | Available only in Java 17+ | Scope code to minimum target JDK |
| Assuming `nextBytes` was on `SplittableRandom` in Java 8 | Added after Java 8 | Version-check APIs |
| Treating a PRNG as cryptographic because its seed is secret | Not a CSPRNG | `SecureRandom` for secrets |
| Using `secureRandomSeed` to "upgrade" `SplittableRandom` | Affects seed source only | Pick a real CSPRNG |
| Comparing a single Monte Carlo run directly to exact π | Sampling variance exists | Tolerance / statistical CI |
| Assuming slightly uneven histogram means broken RNG | Natural sampling noise | Proper sample size / statistical tests |
| Assuming uniform histogram proves crypto-safety | Does not prove unpredictability | Threat model / cryptographic analysis |
| Keeping seed while changing task count expecting exact match | Split tree changed | Fixed partition scheme |
| Expecting bitwise equality from parallel floating-point sum | Floating-point addition isn't strictly associative | Fixed reduction / tolerance |
| Failing to log algorithm, seed, and config | Cannot reproduce failures | Experimental metadata |
| Using fixed seeds for security tokens | Easily predicted | `SecureRandom` + threat model |
| Confusing legacy classification of `SplittableRandom` with removal | Still a supported API | Teach API accurately alongside modern options |
| Treating `SplittableRandom` as the top default recommendation in JDK 26 | JDK provides stronger LXM generators | Evaluate `RandomGeneratorFactory` |

## 32. Code review checklist for randomized computation

1. Does the use case require **cryptographic unpredictability** or statistical simulation?
2. Are the algorithm name and JDK version documented?
3. For new JDK 17+ code, have `RandomGenerator` and LXM algorithms been evaluated?
4. For Java 8, is `SplittableRandom` used strictly with Java 8-compatible APIs?
5. Are seeds fixed/logged appropriately to reproduce failures?
6. Have simulation seeds been kept distinct from cryptographic secrets/entropy?
7. Does **each instance have a single owner** or a proven synchronization protocol?
8. Is `split()` called on the owner thread without sharing the parent concurrently?
9. Are child generators mapped to fixed **work items** before parallel execution?
10. Does reproducibility avoid depending on thread scheduler timing?
11. Does the bounded range `[origin,bound)` match business rules?
12. Are bounded APIs used instead of `Math.abs(nextInt()) % n`?
13. Are invalid bounds, `NaN`/`Infinity`, and negative stream sizes guarded?
14. Are infinite random streams bounded before terminal operations?
15. Are external side effects such as shared mutable accumulators kept out of parallel streams?
16. Are same-seed same-call-order and deterministic task partitioning tested?
17. Are value bounds and adequate sample sizes tested statistically?
18. For floating-point aggregations, are tolerances or fixed reduction orders used instead of unconditional exact checks?
19. For Monte Carlo outputs, is uncertainty reported rather than false precision?
20. Was performance benchmarked on realistic workloads before optimizing?
21. Are Java 17+ APIs excluded from Java 8 compilation targets?
22. Are ordinary PRNGs strictly avoided for security tokens, keys, or nonces?
23. Does experiment metadata capture algorithm, seed, task partition, and model version?
24. Is there a migration/compatibility plan when switching PRNG algorithms?

## 33. Self-check questions

**Question 1.** Which Java version introduced `SplittableRandom`?  
**Answer:** Java 8. It remains supported, though classified in the legacy PRNG group in Java 17+ `java.util.random` docs.

**Question 2.** Why is it called pseudorandom?  
**Answer:** Values are computed deterministically by an algorithm from internal state/seed, not direct physical entropy.

**Question 3.** Should a single instance be shared across multiple threads?  
**Answer:** No, the class is not thread-safe; each task or thread should own its own generator.

**Question 4.** What does `split()` return?  
**Answer:** A new `SplittableRandom` sharing no mutable state with its parent.

**Question 5.** Does `split()` guarantee two generators never emit the same number?  
**Answer:** No. The API describes strong statistical independence properties, not zero collisions.

**Question 6.** Do two generators with the same seed guarantee the same sequence when called identically?  
**Answer:** That is the basis of replay within the same algorithm/conditions, subject to version, call order, and split pattern.

**Question 7.** Why does `nextInt(1,7)` simulate a 6-sided die?  
**Answer:** `1` is inclusive and `7` is exclusive, producing `1..6`.

**Question 8.** Can `nextDouble()` return `1.0`?  
**Answer:** No, per its `[0.0,1.0)` contract.

**Question 9.** What is wrong with `Math.abs(nextInt()) % 6`?  
**Answer:** `Integer.MIN_VALUE` overflow and modulo bias; use bounded APIs instead.

**Question 10.** Are `nextInt(0)` and `nextInt(5,5)` valid?  
**Answer:** No, both throw `IllegalArgumentException`.

**Question 11.** Should concurrent running tasks call `split()` on a shared parent?  
**Answer:** No; split on the owner thread before handing children off.

**Question 12.** How do you make sequential and parallel runs match per task?  
**Answer:** Assign child generators by job ID with a fixed split/call order, independent of thread scheduling.

**Question 13.** Does `ints()` produce a finite stream?  
**Answer:** No automatic small limit; use `ints(n)` or `limit(n)`.

**Question 14.** Must `parallel()` on a random stream emit the exact same sequence as sequential?  
**Answer:** Never rely on that; splitting can alter consumption patterns.

**Question 15.** What condition does Monte Carlo π estimation check?  
**Answer:** Sample `x,y` in `[0,1)`; count a hit when `x²+y²<=1`; `pi≈4*hits/N`.

**Question 16.** Why does estimated π differ from true π?  
**Answer:** Sampling variance and floating-point arithmetic; more samples only improve accuracy probabilistically.

**Question 17.** Must a 120,000-roll histogram hit exactly 20,000 for every face?  
**Answer:** No. 20,000 is the expectation; actual counts fluctuate.

**Question 18.** Is `RandomGeneratorFactory` available in Java 8?  
**Answer:** No; `java.util.random` was added in JDK 17.

**Question 19.** Name an LXM algorithm recommended for evaluating new code.  
**Answer:** `L64X128MixRandom`, per current `java.util.random` package documentation.

**Question 20.** Can `SplittableRandom` generate API tokens?  
**Answer:** No. Use `SecureRandom` or a cryptographic library with proper security design.

**Question 21.** Does the default constructor produce the same sequence on every app run?  
**Answer:** There is no such guarantee; use an explicit seed when replay is needed.

**Question 22.** Can keeping the same seed while changing work-item count alter output?  
**Answer:** Yes, because the split tree and call sequence can change.

**Question 23.** Is `RandomGenerator.SplittableGenerator` only for `SplittableRandom`?  
**Answer:** No, many modern LXM generators also implement it.

**Question 24.** What must be recorded to reproduce an experiment?  
**Answer:** Algorithm, seed, JDK/build when relevant, model version, inputs, split tree/partition, and call order.

## 34. Summary of still-applicable knowledge

- **`SplittableRandom` is a Java 8 PRNG supporting `split()`**, still runnable with valid APIs in modern Java.
- **Not thread-safe**: never share one generator across threads. Split and assign child generators per task.
- `nextInt`, `nextLong`, and `nextDouble` offer **`[origin,bound)`** overloads that avoid off-by-one errors and modulo bias.
- **Same seed + same algorithm + same call/split order** enables replay; thread scheduling shifts results if generators are thread-bound instead of work-item-bound.
- Use finite streams or `limit`, avoiding terminal operations on unbounded random streams.
- Monte Carlo simulations and histograms illustrate statistics, yet carry sampling variance and never prove cryptographic safety.
- **Never use `SplittableRandom` for secrets**: use `SecureRandom` or appropriate cryptographic APIs.
- Java 17+ introduced `RandomGenerator`, `SplittableGenerator`, and **LXM** algorithms. `SplittableRandom` is categorized as "legacy" by algorithm history, so new designs should evaluate modern RNGs rather than assuming the older class is optimal.
- The Java 17+ demos here use current APIs; if targeting Java 8, use the corresponding constructors/`split`/`nextX`/streams and **avoid `java.util.random`**.

### Official documentation

- [Oracle Java SE 26 — `SplittableRandom`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/SplittableRandom.html): `split()` contract, thread safety, `nextInt/Long/Double` ranges, streams, seeding, non-cryptographic limits.
- [Oracle Java SE 8 — `SplittableRandom`](https://docs.oracle.com/javase/8/docs/api/java/util/SplittableRandom.html): verify original Java 8 API and overloads available then.
- [Oracle Java SE 26 — `java.util.random`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/random/package-summary.html): algorithm guidance, legacy/LXM/Xoroshiro groups, `RandomGenerator`, and modern `SplittableGenerator` sources.
- [Oracle Java SE 26 — `RandomGeneratorFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/random/RandomGeneratorFactory.html): creating PRNGs by algorithm name.
- [Oracle Java SE 26 — `RandomGenerator.SplittableGenerator`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/random/RandomGenerator.SplittableGenerator.html): splitting interface and generator streams.
- [Oracle Java SE 26 — `ThreadLocalRandom`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html): per-thread generator source.
- [Oracle Java SE 26 — `SecureRandom`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/SecureRandom.html): suitable generator for security purposes.
