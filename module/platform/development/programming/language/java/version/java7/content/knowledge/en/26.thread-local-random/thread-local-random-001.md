# Java 7 — ThreadLocalRandom: Reducing Contention When Multiple Threads Need Random Numbers

## 1. The problem: multiple threads simultaneously needing random numbers

In multithreaded applications, some tasks frequently need to generate random numbers for simulation, sampling, adjusting retry delays (*jitter*), trying non-security choices, or distributing load in an appropriately designed algorithm. If all workers **call into a single shared stateful generator object**, each generation of a new number may contend with other threads to update the generator's state.

A common approach:

```java
private static final Random SHARED_RANDOM = new Random();
```

This is an **illustrative declaration** inside a class that imports `java.util.Random`. In Java SE 17, `Random` is **thread-safe**, so sharing it does not make the result "not thread-safe". However, the same instance must coordinate updates to its state; when multiple threads call it frequently at the same time, synchronization/contention overhead can reduce throughput. This is a **performance issue**, and should not be mischaracterized as a data race bug in `Random`. <https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Random.html>

Instead of sharing a single instance, Java provides:

```java
int value = ThreadLocalRandom.current().nextInt(1, 7);
```

This is a **method-body snippet** with `java.util.concurrent.ThreadLocalRandom` imported. The statement returns a die roll from **1 to 6**, because the lower bound is **inclusive** and the upper bound is **exclusive**.

**`ThreadLocalRandom`** is designed to generate pseudorandom numbers with **state dedicated to the currently executing thread**, allowing multiple workers to make progress without continuously contending to update **a single shared generator state**. According to the Java 17 Javadoc, when appropriate, it typically has lower overhead and contention than sharing a single `Random` in concurrent programs.

**Lesson focus:** Understand why contention is reduced, use `current()` properly in each thread, choose bounded generation overloads with valid ranges, distinguish thread-local from task-local, understand limits around reproducibility and security, and test and measure performance without making absolute speedup claims.

The `ThreadLocalRandom` API has existed since Java 7 and **still applies in Java 17+**. The material uses currently supported APIs, while introducing `RandomGenerator` and `SplittableRandom` as modern options when other needs arise.

## 2. What is contention? The problem is not the "random" operation itself

Suppose four threads share a single `Random` generator:

```text
                   A shared Random instance
                    [single RNG state]
                           ^
         +-----------------+-----------------+
         |                 |                 |
      Worker A          Worker B          Worker C ... 
      nextInt()         nextInt()         nextInt()

Every call may contend to update the shared state.
```

Inside traditional `java.util.Random`, the seed state is updated atomically. Updates may need to retry when multiple threads interfere concurrently. This preserves safety, but under heavy load it can create contention.

When tasks use `ThreadLocalRandom.current()`:

```text
Worker A --------> RNG state for thread A
Worker B --------> RNG state for thread B
Worker C --------> RNG state for thread C

There is no single shared seed that all nextInt() calls
from the three workers must fight over to update.
```

**Distinguish two meanings:**

- **Thread safety:** multiple threads using one `Random` concurrently still obey the thread-safety contract.
- **Contention avoidance:** the design of `ThreadLocalRandom` reduces threads having to contend over a single generator state.

Therefore, the statement "shared `Random` causes data corruption" is **incorrect**. The accurate statement is "shared `Random` can create a performance bottleneck when called frequently and concurrently."

### 2.1. Is this always a bottleneck?

No. If each request only needs one random number, DB/HTTP latency, data locks, serialization, or network I/O are usually much larger. Replacing `Random` with `ThreadLocalRandom` may yield no measurable improvement.

However, if there are millions of number generations inside CPU-bound workers, contention on a shared generator can be significant. Measure on a real workload. **Do not claim a fixed speedup percentage** based purely on theory.

### 2.2. Why not just create new Random() for every call?

Creating `new Random()` every time you want a number adds allocation/initialization cost and also makes managing the sequence harder to reason about. For frequent per-thread randomness needs, `ThreadLocalRandom.current()` provides convenient access and does not require the application to manage a new `Random` object per call.

If the problem instead requires **reproducible results per specific task**, independent of which thread runs the task, creating a dedicated generator **per task with an intentional seed** may be more appropriate. We will see this in the `RandomGenerator` and `SplittableRandom` sections.

## 3. Proper usage of ThreadLocalRandom.current()

The Javadoc-recommended usage:

```java
int index = ThreadLocalRandom.current().nextInt(100);
long delayMillis = ThreadLocalRandom.current().nextLong(100L, 251L);
double sample = ThreadLocalRandom.current().nextDouble();
```

This is a method-body snippet, with `ThreadLocalRandom` imported. Results:

- `index` is in **[0, 100)**, i.e., 0–99.
- `delayMillis` is in **[100, 251)**, i.e., from 100 to 250 milliseconds.
- `sample` is in **[0.0, 1.0)**, excluding 1.0.

The current instance is accessed via **`ThreadLocalRandom.current()` inside the exact thread using it**. If a method calls it multiple times in succession on the same thread, it can hold a local variable:

```java
ThreadLocalRandom rng = ThreadLocalRandom.current();
for (int i = 0; i < 100; i++) {
    int number = rng.nextInt(1, 7);
    // Use number inside this same thread.
}
```

This is a method-body snippet. Keeping a **local** variable keeps the code clean without passing the generator to another thread.

### 3.1. Do not store the generator from current() in a field shared across threads

Pattern to avoid:

```java
class DiceService {
    private final ThreadLocalRandom cached = ThreadLocalRandom.current();

    int roll() {
        return cached.nextInt(1, 7);
    }
}
```

This is a **thread-ownership anti-pattern**. The `cached` object is obtained on the thread that constructs the service, and may then be used on other threads. The Java 17 Javadoc states that methods on the object obtained from `current()` should be invoked **only from the current thread**, and not passed to other threads.

Replace with:

```java
class DiceService {
    int roll() {
        return ThreadLocalRandom.current().nextInt(1, 7);
    }
}
```

This is a Java 17+ class snippet with `ThreadLocalRandom` imported. Any worker calling `roll()` obtains the RNG in **the thread executing the method**.

Do not rely on specific implementation details such as whether the same internal instance may be returned, JDK internal seed field names, or thread field layouts. The stable public contract is to **use `current()` in the thread that needs the number**.

### 3.2. current() does not create a new Thread

It accesses the generator for the current thread. Calling `current()` does not spawn a new OS thread, create a new `ExecutorService`, or submit a task to a pool. Nor do you need a lock around each `nextInt` call to protect a shared `Random`.

### 3.3. One request does not necessarily correspond to one thread

In an `ExecutorService`, a thread pool may **reuse the same worker** for multiple tasks. Random state is **per-thread**, so two tasks running sequentially on the same worker may continue using that thread's sequence. This is different from "each task gets its own fresh generator."

In `CompletableFuture` or callbacks that may execute on different threads, call `ThreadLocalRandom.current()` **inside the running callback**. Do not obtain an RNG on thread A and pass its reference to a callback that is sure to run on B.

Similarly in modern Java with virtual threads (JDK 21+): do not equate "each logical task" with "a fixed pool thread"; measure workload characteristics and choose ownership properly. The examples in this lesson use Java 17+ and do not require virtual threads.

## 4. Number-generation methods to master

| Call | Value domain | Use case |
| --- | --- | --- |
| `nextInt()` | All possible `int` values | Unbounded integer values |
| `nextInt(bound)` | `[0, bound)` | Index into a collection of positive size |
| `nextInt(origin,bound)` | `[origin,bound)` | Integer variable within a range |
| `nextLong()` | Random `long` value | Non-security dummy data |
| `nextLong(bound)` | `[0,bound)` | Large value with an upper bound |
| `nextLong(origin,bound)` | `[origin,bound)` | Backoff/jitter or simulation |
| `nextDouble()` | `[0.0,1.0)` | Probability sampling |
| `nextDouble(bound)` | `[0.0,bound)` | Positive floating-point range |
| `nextDouble(origin,bound)` | `[origin,bound)` | Floating-point variable in a range |
| `nextBoolean()` | `true` or `false` | Non-security binary choice |
| `nextFloat(...)` | Java 17 float overloads | Floating-point variable of type `float` |
| `ints(...) / longs(...) / doubles(...)` | Streams of random values | When streams fit the data design |

**Key formula:** most bounded overloads use **origin inclusive, bound exclusive**. That is, `[a,b)` includes `a` but excludes `b`. Do not flip the brackets or assume `nextInt(1, 6)` can return 6.

### 4.1. Rolling a six-sided die

```java
int face = ThreadLocalRandom.current().nextInt(1, 7);
```

Produces values 1, 2, 3, 4, 5, 6. **The upper bound 7 does not appear**.

### 4.2. Picking an array index with at least one element

```java
if (items.isEmpty()) {
    throw new IllegalArgumentException("items must not be empty");
}
int index = ThreadLocalRandom.current().nextInt(items.size());
var selected = items.get(index);
```

This is a **method-body snippet**, where `items` is a valid `List<T>`. If `items.size()==0`, calling `nextInt(0)` throws `IllegalArgumentException`. You must validate size before picking.

### 4.3. Selecting by probability percentage

```java
double probability = 0.25;
boolean sampled = ThreadLocalRandom.current().nextDouble() < probability;
```

This snippet illustrates a **non-security sampling** policy with a 25% target probability. It does not guarantee exactly 25% in every 100 runs; probability is a property of **the distribution over many trials**, not a hard quota. Validate that `probability` is in `[0,1]` and finite before using input configuration data.

If the business requires "exactly 25 out of 100 items," random comparison **does not satisfy an exact quota**; you need an appropriate count/partition sampling algorithm.

### 4.4. Generating jitter for retries

```java
long jitterMillis = ThreadLocalRandom.current().nextLong(100L, 251L);
```

The value lies in `100..250` ms. It can be used as a **randomized delay component** in a properly designed backoff policy. Do not infer that calling `Thread.sleep(jitterMillis)` is optimal in every server: sleeping/blocking too many request threads can exhaust the thread pool. When a scheduler or asynchronous API is available, use the appropriate mechanism.

### 4.5. Invalid bounds

Typical errors:

```java
ThreadLocalRandom.current().nextInt(0);
ThreadLocalRandom.current().nextInt(5, 5);
ThreadLocalRandom.current().nextLong(9L, 2L);
ThreadLocalRandom.current().nextDouble(2.0, 2.0);
```

These are **illustrative anti-patterns**; each call throws `IllegalArgumentException` due to invalid ranges. For `nextInt(bound)`, `bound` must be **positive**. For `nextInt(origin,bound)`, `origin` must be **less than** `bound`. Floating-point overloads also have valid/finite bound requirements in the API.

## 5. Why not use modulo or Math.abs for ranges?

A common mistake:

```java
int index = Math.abs(ThreadLocalRandom.current().nextInt()) % size;
```

Even if `size` is validly positive, this expression still has two problems:

1. `Math.abs(Integer.MIN_VALUE)` remains **negative**, because there is no corresponding positive `int` value.
2. Taking modulo from a range whose size is not divisible by `bound` can make the distribution uneven (*modulo bias*).

Replace with:

```java
int index = ThreadLocalRandom.current().nextInt(size);
```

with `size > 0`. The bounded API handles in-range sampling according to the contract without the author manually adding `abs` and `%`.

### 5.1. Do not blindly add bound + 1

For example, suppose you want a number from `min` to `max` **inclusive of max**. Someone might write:

```java
int value = ThreadLocalRandom.current().nextInt(min, max + 1);
```

This snippet is **only valid if `max < Integer.MAX_VALUE`** and `min <= max`. If `max==Integer.MAX_VALUE`, `max+1` overflows, producing a wrong bound and throwing an error.

If you need to cover the full `int` range including `Integer.MAX_VALUE`, consider working with `nextLong((long)min, (long)max + 1L)` and casting when the value lies within `int`, or designing a verified bounding/conversion helper. Do not blindly apply the inclusive formula at extreme integer boundaries.

### 5.2. Do not multiply nextDouble when a bounded overload exists

Manual `(int)(Math.random()*range) + start` makes it easy to forget bounds, overflow, bias, or data type differences. For `int`, use `nextInt(origin,bound)`; for `long`, use `nextLong(origin,bound)`. For `double`, use `nextDouble(origin,bound)` and validate the bounds.

## 6. Complete Java 17+ program: multiple workers rolling dice

**File: `ConcurrentDiceDemo.java`**

The example creates **4 tasks** on an `ExecutorService` with 4 worker threads. Each task:

1. Obtains `ThreadLocalRandom.current()` **inside the task**, i.e., in the executing thread.
2. Rolls a die **10,000 times** with `nextInt(1,7)`.
3. Computes a local sum, counts draws, and checks that all results are in `[1,7)`.
4. Returns an immutable `record Result` to `main`.

`main` awaits the Futures and aggregates. It does not use a shared `Random` object or an unsynchronized mutable sum variable across workers.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public class ConcurrentDiceDemo {
    private static final int TASKS = 4;
    private static final int ROLLS_PER_TASK = 10_000;

    private record Result(int count, long sum, boolean inRange) {}

    private static Result rollDice() {
        ThreadLocalRandom rng = ThreadLocalRandom.current();
        long sum = 0L;
        boolean inRange = true;
        for (int i = 0; i < ROLLS_PER_TASK; i++) {
            int dice = rng.nextInt(1, 7);
            inRange &= dice >= 1 && dice < 7;
            sum += dice;
        }
        return new Result(ROLLS_PER_TASK, sum, inRange);
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(TASKS);
        try {
            List<Future<Result>> futures = new ArrayList<>();
            for (int i = 0; i < TASKS; i++) {
                futures.add(pool.submit(ConcurrentDiceDemo::rollDice));
            }

            int count = 0;
            long sum = 0L;
            boolean valid = true;
            for (Future<Result> future : futures) {
                Result result = future.get(5, TimeUnit.SECONDS);
                count += result.count();
                sum += result.sum();
                valid &= result.inRange();
            }

            System.out.println("tasks = " + TASKS);
            System.out.println("rolls = " + count);
            System.out.println("all dice in [1, 7) = " + valid);
            System.out.println("sum within limits = " +
                    (sum >= count && sum <= count * 6L));
            System.out.println("one result per task = " +
                    (futures.size() == TASKS));
        } finally {
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Run with Java 17+:

```bash
javac --release 17 ConcurrentDiceDemo.java
java ConcurrentDiceDemo
```

**Verified stdout on Windows/JDK 24 (code uses Java 17 features):**

```text
tasks = 4
rolls = 40000
all dice in [1, 7) = true
sum within limits = true
one result per task = true
```

### 6.1. Why not print the specific total score?

The total score depends on pseudorandom draws and **usually differs across runs**. If `sum` were printed, no reliable fixed stdout could be written for every run. Therefore, the demo prints only **invariant** conditions:

- There are 4 tasks.
- Each task rolls 10,000 times, totaling 40,000.
- All values are in `[1,7)` — as guaranteed by the API.
- The total score lies in `[40,000, 240,000]`.
- There is one Future/result per task.

This is the right testing style for random production paths: **assert properties**, do not assert an imagined random number sequence.

### 6.2. Why use Future<Result>?

`Callable<Result>` returns a value to `main`. `main` waits on `future.get(timeout)` to know the work finished, then aggregates. It does not use `Thread.sleep(100)` hoping workers are done. If a worker throws an exception, `Future.get` can report `ExecutionException`; if it exceeds the deadline, it can report `TimeoutException`. Such errors must not be silently turned into fake results.

### 6.3. Inside the task, where is each RNG used?

The `rng` variable is obtained **after the task has started running in the worker thread** and is used exclusively inside `rollDice()` on that same thread. No code pushes `rng` into a shared field, a queue for another consumer, or a parameter to a task running on another thread.

### 6.4. Why use a local sum?

So the demo does not introduce contention outside the RNG. Each worker updates only a local `long sum` and returns a record. If you used `static long sum` and had all four threads execute `sum += dice`, that sum variable itself would create a data race. You could use `LongAdder` for counters updated by multiple threads, but returning a local result and combining in `main` is simpler and easier to prove correct.

### 6.5. Is this pattern always faster than sequential?

No. The work is only 40,000 number generations; executor, `Future`, and scheduling overhead can be large compared to a plain loop. The example demonstrates **correct API usage and thread ownership**, not a benchmark claiming a speedup. When you actually need to optimize, measure with JMH and a sufficiently large workload.

## 7. Complete Java 17+ program: bounds, range checks, and setSeed

**File: `BoundsAndSeedDemo.java`**

The program uses a `ThreadLocalRandom` in the current thread to generate 20,000 samples across three types:

- `int` in `[5,11)`.
- `long` in `[1,000,000, 2,000,000)`.
- `double` in `[-2.0,3.0)`.

It also checks two important failure contracts: invalid bounds and that you cannot manually change the seed of `ThreadLocalRandom`.

```java
import java.util.concurrent.ThreadLocalRandom;

public class BoundsAndSeedDemo {
    public static void main(String[] args) {
        ThreadLocalRandom rng = ThreadLocalRandom.current();
        boolean allIntsInRange = true;
        boolean allLongsInRange = true;
        boolean allDoublesInRange = true;

        for (int i = 0; i < 20_000; i++) {
            int a = rng.nextInt(5, 11);
            long b = rng.nextLong(1_000_000L, 2_000_000L);
            double c = rng.nextDouble(-2.0, 3.0);
            allIntsInRange &= a >= 5 && a < 11;
            allLongsInRange &= b >= 1_000_000L && b < 2_000_000L;
            allDoublesInRange &= c >= -2.0 && c < 3.0;
        }

        boolean invalidBoundsRejected = false;
        try {
            rng.nextInt(7, 7);
        } catch (IllegalArgumentException expected) {
            invalidBoundsRejected = true;
        }

        boolean seedChangeRejected = false;
        try {
            rng.setSeed(12345L);
        } catch (UnsupportedOperationException expected) {
            seedChangeRejected = true;
        }

        System.out.println("ints in [5, 11) = " + allIntsInRange);
        System.out.println("longs in [1000000, 2000000) = " + allLongsInRange);
        System.out.println("doubles in [-2.0, 3.0) = " + allDoublesInRange);
        System.out.println("invalid bounds rejected = " + invalidBoundsRejected);
        System.out.println("setSeed unsupported = " + seedChangeRejected);
    }
}
```

Run:

```bash
javac --release 17 BoundsAndSeedDemo.java
java BoundsAndSeedDemo
```

**Verified stdout on Windows/JDK 24:**

```text
ints in [5, 11) = true
longs in [1000000, 2000000) = true
doubles in [-2.0, 3.0) = true
invalid bounds rejected = true
setSeed unsupported = true
```

### 7.1. Are 20,000 draws enough to "prove randomness"?

No. The checks in the demo verify the **range contract** of the methods and that exceptions are thrown properly. They **do not test statistical randomness**, do not prove sequences are uncorrelated, and do not test security.

If you need to evaluate the statistical quality of a PRNG for simulation, you must use specially designed test suites/experiments, appropriate sample sizes, and distribution/hypothesis analysis, rather than merely checking that all values lie within a range.

### 7.2. Why is setSeed unsupported?

`ThreadLocalRandom` initializes its internal seed per thread; calling `setSeed(long)` from application code **always throws `UnsupportedOperationException`**. This differs from `new Random(seed)` or `new SplittableRandom(seed)`. You cannot force `ThreadLocalRandom` to emit a predetermined sequence simply by calling `setSeed(123)`.

### 7.3. Is a negative value a bug?

No, if using unbounded `nextInt()` or `nextInt(origin,bound)` with a negative origin. Only a value **outside the requested domain** is a bug. `nextInt()` can return negative numbers per contract, so algorithms using `Math.abs(nextInt())` to generate indices can fail at `MIN_VALUE`.

## 8. Seeds, reproducibility, and the testing problem

For simulations or tests, sometimes more important than throughput is **reproducibility** — rerunning the same input/seed produces the same output. `ThreadLocalRandom` does not let the application explicitly set a seed via `setSeed`, so it is not the right choice when a test needs a **deterministic** sequence of values.

Separate the two concerns:

- **Non-security production path:** use `ThreadLocalRandom.current()` in the running thread to reduce contention.
- **Testing/replay path:** pass the RNG via dependency injection; tests use a deterministically seeded implementation, production uses `ThreadLocalRandom`.

In Java 17, `java.util.random.RandomGenerator` is a **common interface** implemented by `Random`, `ThreadLocalRandom`, `SplittableRandom`, and many modern generators.

### 8.1. Depend only on RandomGenerator instead of a concrete class

```java
static int rollDie(RandomGenerator rng) {
    return rng.nextInt(1, 7);
}
```

This is a snippet with `import java.util.random.RandomGenerator;`. The die-rolling logic only needs the `nextInt(1,7)` method; it does not need to know whether the RNG is thread-local, a seeded `Random`, or another generator.

### 8.2. Complete Java 17+ program: InjectedRandomDemo

**File: `InjectedRandomDemo.java`**

```java
import java.util.Arrays;
import java.util.Random;
import java.util.concurrent.ThreadLocalRandom;
import java.util.random.RandomGenerator;

public class InjectedRandomDemo {
    static int rollDie(RandomGenerator rng) {
        return rng.nextInt(1, 7);
    }

    static int[] sample(RandomGenerator rng) {
        int[] result = new int[6];
        for (int i = 0; i < result.length; i++) {
            result[i] = rollDie(rng);
        }
        return result;
    }

    public static void main(String[] args) {
        int[] first = sample(new Random(2026L));
        int[] second = sample(new Random(2026L));
        int productionSample = rollDie(ThreadLocalRandom.current());

        System.out.println("seeded rolls = " + Arrays.toString(first));
        System.out.println("same seed reproducible = " +
                Arrays.equals(first, second));
        System.out.println("all seeded values in [1, 7) = " +
                Arrays.stream(first).allMatch(n -> n >= 1 && n < 7));
        System.out.println("production value in [1, 7) = " +
                (productionSample >= 1 && productionSample < 7));
    }
}
```

Run:

```bash
javac --release 17 InjectedRandomDemo.java
java InjectedRandomDemo
```

**Verified stdout on Windows/JDK 24:**

```text
seeded rolls = [6, 5, 2, 1, 4, 5]
same seed reproducible = true
all seeded values in [1, 7) = true
production value in [1, 7) = true
```

With `new Random(2026L)` and **the same sequence of six calls**, Java guarantees a deterministic sequence according to the `Random` class algorithm. The last line does not print a specific thread-local RNG value, only verifying that it lies within the valid domain.

### 8.3. Dependency injection does not automatically create thread safety

`RandomGenerator` is only a **functional/behavioral interface**; not every implementation is thread-safe. If you take a test-created `RandomGenerator` and share it across dozens of workers, you must consider that implementation's thread safety. In production, when each worker calls `ThreadLocalRandom.current()` itself, you are **avoiding** sharing a single stateful instance.

### 8.4. Tests should be separated into layers

- **Unit tests of business logic:** inject a seeded generator or test double with deterministic output; verify mapping from random inputs to decisions.
- **Concurrency/integration tests:** use real `ThreadLocalRandom` across multiple workers, assert ranges, total counts, and completion, without relying on specific numbers.
- **Performance tests:** benchmark shared `Random` vs per-thread RNG under equivalent workloads; do not mix correctness results with performance results.

When tests need to reproduce every detail even if task scheduling changes, provide **one generator per logical task**, independent of which thread the thread pool assigns to the task.

## 9. Thread-local vs task-local: the issue when tasks switch threads

This is an important distinction:

```text
Thread pool:
  worker-A: task-1, then task-4
  worker-B: task-2, then task-5
  worker-C: task-3

ThreadLocalRandom:
  state-A is used by task-1 and then continued by task-4
  state-B is used by task-2 and then continued by task-5
  state-C is used by task-3
```

On the next run, the scheduler might route `task-4` to `worker-B`. In that case, **`task-4` receives a different sequence**. This does not mean `ThreadLocalRandom` is broken; it simply shows that the RNG is **thread-local**, not **job-local**.

### 9.1. When is task-local beneficial?

- Simulations split into multiple tasks that must replay identically given the same seed/input.
- Unit tests with fixed expected output for task N.
- Distributed pipelines needing each partition to have a deterministic sequence.
- A fork/join algorithm splitting subproblems that must avoid a shared mutable RNG making results scheduling-dependent.

You can give each task a generator from its own seed, or from `SplittableRandom.split()` called by the owner before handing the generator to the task.

### 9.2. Distinguish "splitting seeds" from "sharing an instance"

If each task has its own `SplittableRandom`, there is no contention updating the same generator. However, creating **one** `SplittableRandom root` and having multiple workers concurrently call `root.nextInt()` or `root.split()` on **the same instance** is not a valid pattern: `SplittableRandom` is **not thread-safe**.

The owner creates child generators in a deterministic order, then hands each child generator to **exactly one task**. If creation/splitting happens across multiple threads without coordination, replay can change.

## 10. Complete Java 17+ program: dedicated SplittableRandom per task

**File: `SplitPerTaskDemo.java`**

This example does not replace `ThreadLocalRandom` in all scenarios; it illustrates a **more suitable approach when per-task reproducibility is required**:

1. The owner creates `SplittableRandom(2026L)`.
2. The owner calls `split()` **sequentially**, giving each child generator to exactly one task.
3. Workers use their own generators so they do not mutate a shared state concurrently.
4. `main` awaits Futures in submission order and collects task sums.
5. Rerunning with the same seed and the same split procedure yields **the same results** even if task scheduling varies.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.SplittableRandom;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class SplitPerTaskDemo {
    private static List<Long> calculate(long seed) throws Exception {
        SplittableRandom root = new SplittableRandom(seed);
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            List<Future<Long>> jobs = new ArrayList<>();
            for (int task = 0; task < 4; task++) {
                SplittableRandom child = root.split();
                jobs.add(pool.submit(() -> {
                    long sum = 0L;
                    for (int i = 0; i < 100; i++) {
                        sum += child.nextInt(0, 10);
                    }
                    return sum;
                }));
            }

            List<Long> totals = new ArrayList<>();
            for (Future<Long> job : jobs) {
                totals.add(job.get(5, TimeUnit.SECONDS));
            }
            return totals;
        } finally {
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }

    public static void main(String[] args) throws Exception {
        List<Long> a = calculate(2026L);
        List<Long> b = calculate(2026L);
        System.out.println("tasks = " + a.size());
        System.out.println("all task sums in [0, 900] = " +
                a.stream().allMatch(v -> v >= 0 && v <= 900));
        System.out.println("fixed-seed replay = " + a.equals(b));
    }
}
```

Compile and run:

```bash
javac --release 17 SplitPerTaskDemo.java
java SplitPerTaskDemo
```

**Verified stdout on Windows/JDK 24:**

```text
tasks = 4
all task sums in [0, 900] = true
fixed-seed replay = true
```

### 10.1. Why do sums lie in [0,900]?

Each task generates 100 integers in `[0,10)`, i.e., each number is `0..9`. The minimum sum is 0 and the maximum is `100 × 9 = 900`. The example prints only membership in the valid domain, rather than printing a specific random sum.

### 10.2. Why is replay independent of thread scheduling?

Each task owns its own `SplittableRandom child` and performs the same 100 calls in the same order. No other thread uses that child, so which task runs first does not alter another task's sequence. The owner creates the child generators in a deterministic order from root seed `2026L`; building the Future list also follows a fixed order.

### 10.3. What can still make results differ?

If you change the number of `split()` calls, the order of assigning generators to tasks, the number of times each task calls the RNG, or the RNG algorithm/version, results can differ. When long-term replay across environments/versions is needed, record the **generator algorithm, seed, task partitioning, call counts, and version**. `SplittableRandom` is not a CSPRNG and does not make seeds secret.

### 10.4. When should ThreadLocalRandom still be chosen?

When a fixed seed is unnecessary and non-security numbers must be generated from multiple worker threads, such as small randomized sampling, jitter, or randomized backoff across many independent tasks. `ThreadLocalRandom.current()` is more convenient than manually splitting a root seed and managing per-task generators.

## 11. Comparing Random, ThreadLocalRandom, SplittableRandom, and SecureRandom

| API | Share one instance across threads? | Explicit seed/replay | Primary fit |
| --- | --- | --- | --- |
| `java.util.Random` | Thread-safe, but shared instance can contend | Yes: `new Random(seed)` | Simple programs/tests needing a seed |
| `ThreadLocalRandom` | Should be accessed via `current()` in the **current thread**, do not pass instances across threads | No application `setSeed` | Multiple threads generating non-security numbers frequently |
| `SplittableRandom` | **Not thread-safe**; use dedicated/split per task | Yes: constructor seed and ordered splitting | Parallel simulation/fork-join managing task state |
| `RandomGenerator` | Interface; thread-safety depends on implementation | Depends on implementation | Abstraction/test injection/swapping algorithms |
| `SecureRandom` | CSPRNG API, has its own providers/implementation characteristics | Has seed/provider mechanisms, unlike `Random` | Tokens, nonces, key material, and security data |

**Do not use `ThreadLocalRandom`, `Random`, or `SplittableRandom` to generate secrets, OTP codes, session tokens, or password-reset tokens.** They are pseudorandom generators **not guaranteed to be cryptographically secure**. Use `SecureRandom` and proper security design.

### 11.1. Random is not forbidden legacy

`java.util.Random` **is still supported** and remains valuable in tests needing seeded deterministic output or legacy-compatible code. However, under heavy load with many threads sharing one instance, it can suffer contention. Java SE 17 also provides many new RNG algorithms via `java.util.random` to choose based on statistical/performance needs. Not every option should be used for security.

### 11.2. RandomGenerator in Java 17

`RandomGenerator` and `RandomGeneratorFactory` live in `java.util.random`. This is the modern API for writing code against an **interface** instead of hardcoding one implementation. A factory can select an algorithm based on requirements and environment, though authors should consult documentation on statistical properties, seeding, period, split/jump support, and version guarantees.

**Do not assume every RandomGenerator is thread-safe.** The Java SE 17 Javadoc explicitly warns about this; choose per-thread or per-task ownership accordingly.

### 11.3. When to use SecureRandom?

Cases such as:

- Password-reset tokens and session secrets.
- Key material.
- Random nonces when required by a protocol.
- Random verification codes requiring resistance to guessing.
- Security-sensitive identifiers.

Simple example:

```java
SecureRandom secure = new SecureRandom();
byte[] tokenBytes = new byte[32];
secure.nextBytes(tokenBytes);
```

This is a method-body snippet requiring `import java.security.SecureRandom;`. The result is 32 bytes sourced from a CSPRNG/appropriate provider, without printing the plaintext token. Converting the token to a string, storing hashes, setting expiration/authorization, and preventing replay must also follow the system's security design.

`SecureRandom` can have different overhead/provider behavior than ordinary PRNGs. Do not "optimize" by switching to `ThreadLocalRandom` for sensitive tokens just because it seems faster.

### 11.4. Can Math.random still be used?

`Math.random()` still exists and is handy in simple examples. However, it does not clearly expose per-thread configuration like `ThreadLocalRandom.current()`. If concurrent code generates many values on a hot path and needs reduced contention, `ThreadLocalRandom` or a thread/task-confined generator is better suited. Do not conclude `Math.random()` is always slow based on a single run on one machine.

## 12. Choosing an RNG by purpose rather than one rule for every system

### 12.1. Randomized retry jitter

Problem: multiple requests failing simultaneously and retrying concurrently can cause a *thundering herd*. Use jitter computed with:

```java
long retryDelayMs = ThreadLocalRandom.current().nextLong(100L, 251L);
```

Incorporate jitter into a **backoff policy** with retry limits, an overall deadline, cancellation, and rate limiting. Do not replace exponential backoff with a single random number if business needs a serious retry strategy. Randomness only provides **one component** of the policy.

### 12.2. Sampling telemetry

If you want to sample roughly 5% of requests to collect non-sensitive telemetry:

```java
boolean include = ThreadLocalRandom.current().nextDouble() < 0.05;
```

The actual ratio in any small batch fluctuates; do not use this as a hard quota, billing decision, or sampling method requiring proven unbiased per-cohort guarantees without dedicated design. You must still apply privacy/data-minimization policies to telemetry data.

### 12.3. Generating multithreaded test data

To stress-test concurrency, `ThreadLocalRandom` can generate varied non-security data across workers. However, when a hard-to-reproduce bug is discovered, record the seed/algorithm or switch to task-local seeded generators for replay. Only log necessary metadata; do not print sensitive data.

### 12.4. Monte Carlo simulation

If you only need fast execution and do not require exact per-task replay, `ThreadLocalRandom` can fit. If results must be reproducible despite work-stealing variations, `SplittableRandom` or a `RandomGenerator.SplittableGenerator` assigned per subtask typically manages state/seeds better.

### 12.5. Should load balancing pick servers randomly?

Consider stability requirements, load balance, health status, and routing consistency. Random choice does not replace weighted/least-load/consistent-hashing if the system has an explicit policy. If a non-security random tie-breaker is needed, `ThreadLocalRandom` is a good primitive; however, the load-balancing algorithm determines overall correctness.

## 13. Does per-thread randomness always produce different results?

**No.** Two threads using separate RNGs can both generate 42 on a given trial. Finite value ranges carry no uniqueness guarantee merely because generators are separated. Even a single generator can repeat values.

Example:

```java
int ticket = ThreadLocalRandom.current().nextInt(1_000_000);
```

`ticket` cannot be treated as a guaranteed unique ID in a distributed system or as an unguessable secret. If unique IDs are required, use an appropriate ID generator mechanism (such as a database sequence, a properly designed Snowflake-like service, or UUIDs with collision/uniqueness evaluation). If security is required, use a CSPRNG and proper protocol.

### 13.1. Separating state differs from guaranteeing absolute statistical independence

`ThreadLocalRandom` is designed to provide per-thread random sequences with quality suited for many non-security use cases. It does not promise that all numbers across threads differ or that zero statistical correlation exists for every problem. For serious simulations, evaluate the algorithm/period/test suite if needed.

### 13.2. Do not infer "separate seed means as unguessable as SecureRandom"

Per-thread state reduces contention; it **does not provide cryptographic unpredictability**. Attackers may have ways to predict PRNG outputs or state depending on the algorithm and context. Keep performance and security requirements strictly separate.

## 14. How to measure contention properly

To answer "Does `ThreadLocalRandom` reduce contention on my workload?", build a controlled benchmark.

### 14.1. Fair comparison variants

1. **Shared Random:** all worker threads use the **same** `Random`.
2. **ThreadLocalRandom:** each worker obtains `ThreadLocalRandom.current()`.
3. **Per-thread Random:** each thread has its own dedicated `Random`, not shared.
4. **Per-task SplittableRandom:** each task has its own generator, intentionally seeded/split.

Options 3 and 4 matter: if you compare **shared Random** against `ThreadLocalRandom` without comparing against **per-thread Random**, you cannot distinguish gains from avoiding shared state from gains due to the specific RNG algorithm/class cost.

### 14.2. Keep workloads equivalent

- Same number of worker threads and draw counts.
- Same API shape, e.g., both generating `int` in `[0,100)`.
- Same consumption of outputs, preventing the compiler from eliminating results.
- Same data allocation/aggregation where possible.
- Warm up the JVM/JIT before measuring.
- Measure across multiple forks/iterations with JMH or a reliable benchmark tool.
- Avoid `System.out.println()` inside hot loops because console I/O skews results.
- Do not instantiate `new Random()` inside every iteration of one variant but not another; that measures allocation rather than contention alone.

### 14.3. Metrics to observe

- Throughput (random draws/second).
- Mean and tail latency of the work unit.
- CPU utilization and active core count.
- Lock/CAS contention if supported by the profiler.
- Allocation rate and GC pauses.
- Worker count, task scheduling, and context switches.
- How differences scale from 1 → 2 → 4 → 8 threads and higher depending on CPU.
- End-to-end service latency, not only microbenchmarks.

### 14.4. Do not conclude "ThreadLocalRandom is x times faster" across all JDKs

Results depend on CPU, JIT, JDK version, sample generation cost, work distribution, actual contention, and measurement setup. With 1 thread, shared `Random` may cause no contention. With I/O-heavy code, changing the RNG may show no difference. With multi-threaded CPU loops, the difference can be clear.

If numbers are needed, **actually run the benchmark**, and state the environment and measurement methodology. Do not take arbitrary numbers from theory or range-check test output and turn them into performance claims.

## 15. Optimizing non-RNG bottlenecks

In multithreaded problems, performance issues often lie elsewhere:

- Shared counters updated via `synchronized` or excessive atomics.
- A global lock guarding an object unnecessarily.
- Too few workers in the thread pool for the workload.
- Full producer–consumer queues or blocked consumers.
- Long network/DB I/O overshadowing RNG costs.
- Each task allocating thousands of new objects.
- Random results pushed directly into an unsafe shared `ArrayList`.
- Logging every random number in a hot loop.

Optimization should start with a profiler, not "switching the RNG will eliminate all contention." `ThreadLocalRandom` itself **only** reduces contention on random generation; if every thread then contends on the same lock to use the result, the bottleneck remains.

### 15.1. LongAdder or local results?

If you only count successful generations, `LongAdder` is a suitable counter tool in multithreaded environments. However, simple aggregation problems can be more efficient when each task computes a **local result** and `main` merges them after `Future.get()`. Both are current Java idioms; choose based on the concurrency model and update frequency.

### 15.2. ThreadLocalRandom does not replace application ThreadLocal

`ThreadLocalRandom` provides per-thread random generation; it is **not** a place to store arbitrary business objects. If you need context/request data, review parameter passing and worker thread lifecycle design. Overusing `ThreadLocal` for request context in a thread pool risks retaining state from a previous request; this is unrelated to `ThreadLocalRandom.current()`, which is managed by the JDK.

## 16. Considerations when using ForkJoinPool and parallel tasks

The `ThreadLocalRandom` Javadoc notes that it is a suitable choice when multiple tasks, such as `ForkJoinTask`, need random numbers in parallel.

A divide-and-conquer task might be written as:

```java
@Override
protected Long compute() {
    if (to - from <= THRESHOLD) {
        ThreadLocalRandom rng = ThreadLocalRandom.current();
        long sum = 0L;
        for (int i = from; i < to; i++) {
            sum += rng.nextInt(0, 100);
        }
        return sum;
    }
    // Split tasks, fork one branch, compute the other, join and combine.
}
```

This is a **snippet inside a `RecursiveTask<Long>` subclass**, with `from/to/THRESHOLD` defined by the class. It only illustrates a leaf generating local numbers on **the worker thread executing the leaf**. It is not a full runnable program; task splitting must be implemented.

### 16.1. Work-stealing changes replay

If a subtask runs on `worker-A` today and `worker-B` next time, `ThreadLocalRandom.current()` may yield a different sequence. This is acceptable if the application only needs valid random samples rather than exact per-task replay.

If you want per-subtask replay, carry a dedicated generator or a seed derived from the subtask ID rather than relying on the worker's thread-local seed.

### 16.2. ThreadLocalRandom reduces RNG contention, not starvation

If `ForkJoinPool` workers are all waiting on locks/I/O, throughput remains poor even with zero RNG contention. For I/O-bound tasks, choose an appropriate executor or asynchronous flow. RNG optimization will not fix a task graph with cyclic waits, excessive blocking operations, or uneven splitting.

### 16.3. Do not treat identical random samples across two workers as a race

Two workers can legitimately generate the same number 5 in `[1,7)`. Random collisions are normal. Correctness must be verified via distribution/statistics or business constraints, not "all threads must return different numbers."

## 17. Using RandomGenerator in clean API design

A service can accept an RNG via a method parameter:

```java
static int chooseBucket(RandomGenerator rng, int bucketCount) {
    if (bucketCount <= 0) {
        throw new IllegalArgumentException("bucketCount must be positive");
    }
    return rng.nextInt(bucketCount);
}
```

This is a Java 17+ snippet with `import java.util.random.RandomGenerator`, not a standalone program. Callers can pass:

- `ThreadLocalRandom.current()` when running **on the thread needing the sample**.
- `new Random(fixedSeed)` for unit tests.
- `new SplittableRandom(seed)` for tasks with dedicated generators.
- Another generator with properties chosen by the application.

### 17.1. Do not hold a thread-dependent RNG in a singleton service

Misguided optimization:

```java
final class BucketService {
    private final RandomGenerator rng = ThreadLocalRandom.current();

    int select(int count) {
        return rng.nextInt(count);
    }
}
```

This is an anti-pattern because the field can be used from other threads. If a singleton service handles multiple concurrent requests, call `ThreadLocalRandom.current()` **at the point of number generation**, or accept an RNG **per call**.

### 17.2. Testing approach without changing production code

Unit tests call `chooseBucket(new Random(2026L), 10)`. Production calls `chooseBucket(ThreadLocalRandom.current(), 10)`. The same validation rules can be tested without forcing the production path to take a fixed seed or use a shared RNG.

### 17.3. RandomGenerator is not a lock

The `RandomGenerator` interface does not automatically guarantee that every implementation is safe to share across threads. Do not place an implementation of the interface into a singleton field assuming "it's a concurrency interface" so no checks are needed.

## 18. Security: a serious mistake when using fast RNGs for tokens

Random generation speed and secret unguessability are **two distinct requirements**.

**Do not use ThreadLocalRandom to generate:**

- Session IDs requiring guess resistance.
- Password-reset tokens.
- OTPs or verification codes requiring protection against attackers.
- Cryptographic secret keys/nonces required by protocols.
- Access tokens granting access capabilities.
- Security codes used as proof of user authentication.

### 18.1. Why is it unsafe?

`ThreadLocalRandom` is a **pseudorandom generator not designed to resist prediction attacks**. Having the seed managed by the JDK and per-thread state does not make it a cryptographically secure PRNG. The Java SE 17 Javadoc explicitly states to consider `SecureRandom` for security-sensitive applications.

### 18.2. When is "non-security" still fine?

- Probability simulations.
- Telemetry random sampling governed by a data policy.
- Retry jitter.
- Game mechanics unrelated to money/assets and not requiring strong anti-cheat.
- Load simulation/test data.
- Random choices that do not affect access permissions.

However, for games with rewards or lotteries subject to fairness and anti-tampering requirements, stronger verifiable and secure mechanisms may be needed; do not rely solely on `ThreadLocalRandom`.

### 18.3. Do not elevate a seed into a secret

Using `new Random(secretSeed)` does not automatically create a CSPRNG. `Random`'s algorithm and state updates carry no cryptographic unpredictability guarantee. When security is needed, use `SecureRandom`/an appropriate provider instead of "hiding the seed."

## 19. Failure modes and remediation

| Situation | Behavior/consequence | Fix |
| --- | --- | --- |
| Using one `Random` instance across many workers in a hot loop | Thread-safe but may suffer contention | Consider `ThreadLocalRandom` or per-thread RNG |
| Calling `ThreadLocalRandom.current()` on thread A and passing the object to B | Violates API usage recommendation | Call `current()` in the executing thread |
| `nextInt(0)` | `IllegalArgumentException` | Validate positive bound |
| `nextInt(5,5)` | `IllegalArgumentException` | Origin must be less than bound |
| `nextLong(10,5)` | `IllegalArgumentException` | Validate bounds |
| `nextDouble(a,b)` with invalid bounds | `IllegalArgumentException` | Validate finite/range |
| `setSeed(123)` on `ThreadLocalRandom` | `UnsupportedOperationException` | Use another seeded RNG for tests |
| Using `Math.abs(nextInt()) % n` | `MIN_VALUE` stays negative and modulo bias | Use `nextInt(n)` |
| Using `nextInt(min,max+1)` when `max==MAX_VALUE` | `int` overflow | Use `long` bound logic or handle edge cases |
| Using `ThreadLocalRandom` to issue tokens | Not cryptographically secure | Use `SecureRandom` |
| Assuming every sample must be unique | Collisions are normal | Use an ID protocol if uniqueness is required |
| Expecting identical random outputs across test runs | Thread-local seed is uncontrollable | Inject a seeded `RandomGenerator` |
| Sharing one `SplittableRandom` across workers | Not thread-safe | Split and assign each child to one task |
| Benchmarking with logging inside the loop | Measures logging more than RNG | Separate logging from the hot path |
| Caching a `ThreadLocalRandom` in a singleton | Object may be used off the current thread | Obtain `current()` in the running method |
| CPU-bound generation loop using a shared result `List` | Race/contended result collection | Use local results, combine after `Future` |
| Using `ThreadLocalRandom` to speed up an I/O-bound API | May yield no improvement | Profile and optimize the real bottleneck |

The exceptions in the table are **expected API behaviors**. Do not catch every `RuntimeException` and return 0 arbitrarily: 0 may be a valid business value and hide misconfiguration.

## 20. Testing correctness and performance

### 20.1. Property tests with ThreadLocalRandom

Draw many samples and assert:

- `nextInt(1,7)` is always in `1..6`.
- `nextInt(0, n)` is always in `0..n-1` when `n>0`.
- `nextLong(origin,bound)` stays within range.
- `nextDouble()` is in `[0,1)`.
- Calls with `origin>=bound` throw exceptions.
- `setSeed` throws `UnsupportedOperationException`.
- Multiple tasks finish; draw counts/totals are not lost.
- No shared mutable result is updated without synchronization.

Do not assert "every die test must see all six faces" with a small sample count, as that is a probabilistic event, not an absolute guarantee.

### 20.2. Seeded tests for business logic

If business rules need predictable output:

- Pass `RandomGenerator` as a dependency.
- Use `new Random(fixedSeed)` or a supported seeded generator.
- Keep call count and call order fixed.
- Test expected outputs/decisions.
- Do not make tests depend on thread pool scheduling unless that is what is being tested.
- Create a fresh generator per test if tests should remain independent.

### 20.3. Benchmark tests for contention

Use JMH or a reliable tool, multiple threads, and a sufficiently large workload. Compare shared `Random`, `ThreadLocalRandom`, and per-thread/per-task alternatives using the same call shape. Collect throughput, latency, GC, allocation, and correctness, rather than drawing conclusions from a single trial.

### 20.4. Testing helpers that validate before calling the RNG

An index-picking helper must fail early if `n<=0`; do not call the RNG and accidentally swallow `IllegalArgumentException`. When testing indices in a potentially empty collection, include cases for `empty`, `size=1`, and `size=Integer.MAX_VALUE` if the logic computes bounds that need verification.

### 20.5. Which conditions are deterministic?

- **Deterministic:** number of submitted tasks, draws per task, sums lying within bounds, exception rules, seeded sequences for a fixed algorithm.
- **Non-deterministic:** which thread runs each task, actual random numbers from `ThreadLocalRandom`, log ordering from workers, timing/steal counts.
- **Environment-dependent:** throughput and contention levels, CPU/JIT/runtime/JDK version.

## 21. Code review checklist

- [ ] Is an RNG actually needed across multiple threads on a hot path?
- [ ] Have we distinguished "shared `Random` is thread-safe" from "can suffer contention"?
- [ ] Is `ThreadLocalRandom.current()` called on the actual executing thread?
- [ ] Is an RNG captured on a singleton initialization thread never saved and reused across other threads?
- [ ] If a local variable `rng` is kept, is it used only within the same thread?
- [ ] Are we avoiding uselessly creating `new Random()` on every call?
- [ ] Are `nextInt/nextLong/nextDouble` chosen with valid bounds?
- [ ] Is origin inclusive / bound exclusive understood?
- [ ] Does `nextInt(1,7)` return `1..6`, not `1..7`?
- [ ] Are zero or negative bounds never passed?
- [ ] Is `Math.abs(nextInt()) % bound` avoided?
- [ ] Is overflow risk at `max+1` handled if inclusive max is needed?
- [ ] Is input probability `[0,1]` validated when using `nextDouble()<p`?
- [ ] If using jitter, are there an upper bound, retry policy, and cancellation/deadline?
- [ ] Is random sampling never treated as a hard quota or absolute statistical proof?
- [ ] Is `ThreadLocalRandom` never used for tokens, passwords, OTPs, or security keys?
- [ ] When security is needed, is `SecureRandom` used with an appropriate protocol?
- [ ] Are random integers never assumed to be unique IDs?
- [ ] When reproducible tests are needed, is `ThreadLocalRandom.setSeed` avoided?
- [ ] Is there an injection seam such as `RandomGenerator`?
- [ ] Are `RandomGenerator` implementations not verified as thread-safe never shared?
- [ ] When per-task replay is needed, does each task get its own seeded/split generator?
- [ ] With `SplittableRandom`, is the same instance never shared across workers?
- [ ] Is thread-local RNG never relied upon for fixed output across task scheduling?
- [ ] Are `Future`/await used instead of arbitrary `sleep` to wait for tasks?
- [ ] Are shared sums/counters never updated with data races?
- [ ] Do benchmarks include warm-up, multiple threads, and proper output consumption?
- [ ] Is console printing avoided inside benchmark hot loops?
- [ ] Were per-thread `Random`/per-task `SplittableRandom` compared before drawing conclusions?
- [ ] Are end-to-end throughput/latency measured, not just RNG cost?
- [ ] Are Java SE 17+ docs and version requirements verified?
- [ ] Are JDK implementation details never assumed to be part of the public contract?

## 22. Common misconceptions

**1. "A shared Random instance is definitely prone to races."** False; Java `Random` is thread-safe, though it can suffer contention.

**2. "ThreadLocalRandom makes all threads share the same seed more efficiently."** False; its goal is to isolate state per current thread rather than fighting over one seed.

**3. "current() creates a new thread."** False; it retrieves the RNG for the currently running thread.

**4. "You can call current() in main and pass it to all workers."** Not the Javadoc-recommended usage; call `current()` inside each worker.

**5. "ThreadLocalRandom is a per-request RNG variable."** Not necessarily; thread pools can reuse threads across many requests/tasks.

**6. "Running a task twice will receive the same numbers from ThreadLocalRandom."** No; the seed/sequence is not controlled by the application and scheduling varies.

**7. "ThreadLocalRandom.setSeed enables reproducible tests."** False; it throws `UnsupportedOperationException`.

**8. "ThreadLocalRandom.nextInt(1,7) can return 7."** False; the bound is exclusive.

**9. "ThreadLocalRandom.nextInt(0) returns 0."** False; it throws `IllegalArgumentException`.

**10. "Math.abs(nextInt()) is always non-negative."** False for `Integer.MIN_VALUE`.

**11. "Modulo produces a completely uniform distribution for every bound."** No; modulo bias can occur.

**12. "nextInt(min,max+1) is safe for every int max."** False if `max+1` overflows.

**13. "Each worker has its own generator so all random values are always distinct."** False; random collisions are normal.

**14. "Per-thread means cryptographically secure."** False; `ThreadLocalRandom` is not a CSPRNG.

**15. "Replace SecureRandom with ThreadLocalRandom to speed up reset-token generation."** Unsafe.

**16. "Just using a secret seed turns Random into a secure RNG."** False.

**17. "The RandomGenerator interface guarantees every implementation is thread-safe."** False; an implementation may not be thread-safe.

**18. "SplittableRandom can be shared across threads because its name has split."** False; split per task, do not share an instance.

**19. "Using ThreadLocalRandom lets you ignore thread scheduling when replay is needed."** False; a task moving threads can alter output.

**20. "Running 100 samples without duplicates proves the RNG guarantees uniqueness."** False.

**21. "Sampling ratio deviation is a bug if 100 samples do not hit exactly 25%."** False for probabilistic sampling.

**22. "Calling Thread.sleep with jitter in every callback is always optimal."** False; it can block request threads.

**23. "A shared result List is automatically thread-safe because random generation is thread-safe."** False; data races on result collection are an independent issue.

**24. "JMH is unnecessary because one System.nanoTime run is enough."** No; JVM warm-up, JIT, scheduling, and environment matter greatly.

**25. "ThreadLocalRandom is guaranteed faster than every other RNG on every machine."** No such guarantee exists.

**26. "Non-security random sources can replace DB sequences when unique IDs are needed."** False; you must consider a uniqueness protocol.

**27. "A token String/byte[] generated from TLR is secure enough if it is long."** False; security does not depend solely on length.

**28. "Using RandomGenerator automatically gives a deterministic sequence."** No; reproducibility depends on implementation, seed, and call order.

**29. "Unit tests should assert ThreadLocalRandom.current().nextInt(1,7)==3."** False; there is no fixed value.

**30. "Ignoring invalid bounds by catching and returning 0 is always safe."** False; it hides configuration bugs and can violate business logic.

## 23. Self-check questions

**1.** Why is `ThreadLocalRandom` useful when multiple threads need random numbers? — It isolates RNG state per current thread, reducing contention compared to a single shared `Random` instance.

**2.** Is `Random` thread-safe? — Yes in Java 17, though sharing across many threads can contend.

**3.** What is the right way to obtain `ThreadLocalRandom`? — `ThreadLocalRandom.current()` in the thread using it.

**4.** Should you share a `ThreadLocalRandom` object obtained in `main` across workers? — No, use `current()` inside each worker.

**5.** What values does `nextInt(10)` return? — `0..9`.

**6.** What does `nextInt(1,7)` return? — `1..6`.

**7.** How are bounds on range overloads interpreted? — Origin inclusive, bound exclusive.

**8.** Can `nextLong(100,251)` return 251? — No; maximum is 250.

**9.** What range does `nextDouble()` return? — `[0.0,1.0)`.

**10.** What does `nextInt(0)` cause? — `IllegalArgumentException`.

**11.** Is `nextInt(5,5)` valid? — No, origin is not less than bound.

**12.** Why avoid `Math.abs(nextInt())%n`? — `MIN_VALUE` and modulo bias.

**13.** Why is `max+1` dangerous at `int MAX_VALUE`? — Overflow.

**14.** What does `setSeed` on `ThreadLocalRandom` do? — Throws `UnsupportedOperationException`.

**15.** What should you choose for reproducible tests? — Seeded `Random` or `SplittableRandom` via the `RandomGenerator` abstraction.

**16.** What common RNG interface exists in Java 17? — `java.util.random.RandomGenerator`.

**17.** Is `RandomGenerator` always thread-safe? — No, it depends on the implementation.

**18.** Why is per-thread not per-task? — Thread pools reuse threads across tasks and scheduling varies between runs.

**19.** How do you get per-task replay? — Assign a dedicated seeded/split generator and preserve seed-assignment order.

**20.** Is `SplittableRandom` thread-safe for sharing an instance? — No; split and assign each child to one task.

**21.** Does `ThreadLocalRandom` guarantee threads never generate the same number? — No; collisions can occur.

**22.** Can this RNG be used for security tokens? — No; use `SecureRandom`.

**23.** Does `nextDouble()<0.1` guarantee exactly 10 samples out of 100? — No; it is a probability, not a quota.

**24.** What does jitter help with? — Spreading out retry times, though a backoff/deadline policy is still required.

**25.** Why not print random values in fixed test stdout? — They can differ across runs.

**26.** What does the 4 tasks × 10,000 rolls example verify? — A total of 40,000 samples and all outputs in `[1,7)`, not a speed benchmark.

**27.** How should results be safely aggregated from multiple workers? — Local results combined after `Future.get`, or an appropriate synchronization primitive.

**28.** Which alternatives should a performance test compare? — Shared `Random`, per-thread `ThreadLocalRandom`, per-thread `Random`, and per-task `SplittableRandom`.

**29.** What determines actual performance? — Workload, contention, JIT/JDK, CPU, thread count, allocation, and downstream bottlenecks.

**30.** When is `ThreadLocalRandom` a good choice? — When multiple threads need non-security pseudorandom numbers with a simple API and without requiring per-task seeded replay.

## 24. Official documentation — Java SE 17

- [ThreadLocalRandom — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html): per-thread generator, `current()`, bounded `nextInt`/`nextLong`/`nextDouble`, unsupported `setSeed`, and noncryptographic warning.
- [Random — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Random.html): thread safety, shared instance contention, seed/reproducibility, and security limitations.
- [SplittableRandom — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/SplittableRandom.html): generator splitting, use in parallel computations, and non-thread-safety when sharing an instance.
- [RandomGenerator — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/random/RandomGenerator.html): common interface for pseudorandom generators, thread-safety per implementation.
- [java.util.random — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/random/package-summary.html): modern RNG algorithm selection, statistics, and groupings.
- [SecureRandom — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): CSPRNG for cases requiring unpredictability.
- [ExecutorService — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): managing concurrent tasks, Futures, and lifecycle.
- [Future — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): completion, timeouts, and passing results between worker and `main`.

**Remember:** A shared `java.util.Random` is **thread-safe but can cause contention** under multithreaded load. Calling `ThreadLocalRandom.current()` in **each executing thread** avoids a shared generator state and is a simple choice for **non-security** randomness. Use bounded APIs with **inclusive lower bound, exclusive upper bound**; do not call `setSeed` manually as it throws `UnsupportedOperationException`. When **per-task seeded replay** is needed, inject `RandomGenerator` or use a dedicated `SplittableRandom` per task. When **unguessable secrets** are needed, use `SecureRandom`. Real performance can only be concluded from proper benchmarks, not from an assumed speedup number.