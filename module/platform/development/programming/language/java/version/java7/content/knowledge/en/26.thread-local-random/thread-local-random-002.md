# Obtaining a Random Generator via ThreadLocalRandom.current() in Java

**Topic:** Java 7 — ThreadLocalRandom  
**Lesson:** Obtaining the generator via `current`  
**Applicable versions:** Java 17+; `java.util.concurrent.ThreadLocalRandom` was introduced in Java 7 and **remains a current, supported API**. Beyond the core API, this lesson only uses APIs still relevant in modern Java, including `java.util.random.RandomGenerator` (Java 17), `SplittableRandom`, and `SecureRandom` for properly scoped comparison.

## 1. The problem: multiple threads need random numbers without contending on a shared generator

Suppose an application runs multiple worker threads. Each worker needs to generate a pseudorandom value for simulation, sampling, picking an element from a list, or assigning an experimental task.

A familiar approach in small programs is to create one `java.util.Random` and have all threads call it:

```java
Random shared = new Random();
int sample = shared.nextInt(100);
```

This is an illustrative **snippet**, requiring proper imports and variable scope. `Random` is **thread-safe**, but multiple threads accessing a single `Random` object can experience contention and reduced throughput depending on the JDK/workload. This is a performance issue, **not a claim that `Random` automatically causes a data race**.

Java provides `ThreadLocalRandom` so each thread performs number generation using **random state associated with the current thread**, rather than multiple threads contending over a single shared state.

Correct usage:

```java
int sample = ThreadLocalRandom.current().nextInt(100);
```

**`ThreadLocalRandom.current()` is the focus of this lesson.** The static `current()` method returns the generator used in **the calling thread's context**. You do not instantiate it with `new ThreadLocalRandom()`, do not set a seed manually, and do not need to create your own `ThreadLocal<Random>` just to get an ordinary per-thread generator.

### 1.1. How to visualize it

```text
                      Executor / thread pool
                              |
                +-------------+-------------+
                |             |             |
             Worker A      Worker B      Worker C
                |             |             |
  ThreadLocalRandom.current() in each worker
                |             |             |
           nextInt()      nextLong()   nextDouble()
                |             |             |
           thread A's     thread B's     thread C's
             state          state          state
```

**Do not infer that every `current()` call must create a new object or that every thread receives an object with distinct identity.** The key contract is that number-generation operations use **state appropriate to the current thread** and avoid contending on a shared generator state by design. The specific mechanism/object identity is an implementation detail that should not be relied upon as an invariant.

### 1.2. What remains true in newer Java?

`ThreadLocalRandom` originated in Java 7 but **is not a legacy API**. In Java 17+, it also integrates with the `RandomGenerator` interface family; obtaining the generator via `ThreadLocalRandom.current()` remains suitable for **non-security** randomness across multiple threads.

The existence of `SplittableRandom`, `RandomGeneratorFactory`, or virtual threads does not make `current()` obsolete. Choose the tool according to concurrency, reproducibility, security, and algorithm requirements.

## 2. Exact concepts: pseudorandom number generator and current thread

`ThreadLocalRandom` is a **pseudorandom number generator (PRNG)**. Generated values have statistical randomness suitable for many ordinary simulations and selection operations, but **are not designed to resist prediction by an adversary**.

**Thread-local state** means the thread executing the number-generation method has its own state serving that operation. This avoids the bottleneck of multiple threads updating the same shared seed variable.

### 2.1. What does current mean?

`current()` is a **static method**:

```java
public static ThreadLocalRandom current();
```

This is a **abbreviated API signature**, not a standalone Java file. It is called where the computation runs:

```java
ThreadLocalRandom random = ThreadLocalRandom.current();
int value = random.nextInt(10);
```

The two steps can be shortened into one line:

```java
int value = ThreadLocalRandom.current().nextInt(10);
```

**Do not call `new ThreadLocalRandom()`:** no constructor is exposed for direct client instantiation. **No `synchronized` is needed around `current()`** in application code to keep threads from contending on random state; handling that multithreaded scenario is the entire purpose of the class.

### 2.2. Calling current inside an executor

Imagine `main` creates 3 jobs and submits them to an executor:

```text
Main thread:
   submit(job1), submit(job2), submit(job3)

Executor:
   worker-1 runs job1 -> ThreadLocalRandom.current()
   worker-2 runs job2 -> ThreadLocalRandom.current()
   worker-3 runs job3 -> ThreadLocalRandom.current()
```

Each job should obtain the generator **inside the job body**, not obtain a generator in `main`, pass it into the job, and treat it as a "job-seeded random source."

In practice the `ThreadLocalRandom` API relies on the currently executing thread, so **generator identity cannot be used to determine which task/thread owns which seed**. If tasks move across workers, calling `current()` inside the executing code is the clearest expression.

### 2.3. Do not confuse thread-local with task-local

**Thread-local ≠ task-local**. Thread pools routinely **reuse worker threads**. Two tasks running back-to-back on the same worker may use the pseudorandom state of the same thread rather than each automatically getting an independent seeded sequence per task ID.

If an algorithm requires **an independent, deterministically seeded PRNG per task**, use a `RandomGenerator` created/injected per task (such as `SplittableRandom` with a managed derived seed); do **not** assume `ThreadLocalRandom.current()` provides per-task reproducibility.

## 3. Basic program: calling current and generating int, long, double

Create `CurrentBasicsDemo.java`:

```java
import java.util.concurrent.ThreadLocalRandom;
public class CurrentBasicsDemo {
  public static void main(String[] args) {
    ThreadLocalRandom generator = ThreadLocalRandom.current();
    int number = generator.nextInt(10, 20);
    long stamp = generator.nextLong(1_000L, 2_000L);
    double fraction = generator.nextDouble(0.0, 1.0);
    System.out.println("current-present=" + (ThreadLocalRandom.current() != null));
    System.out.println("int-in-range=" + (number >= 10 && number < 20));
    System.out.println("long-in-range=" + (stamp >= 1_000L && stamp < 2_000L));
    System.out.println("double-in-range=" + (fraction >= 0.0 && fraction < 1.0));
  }
}
```

Compile and run with Java 17+:

```bash
javac -encoding UTF-8 -Xlint:all CurrentBasicsDemo.java
java CurrentBasicsDemo
```

**Verified stdout:**

```text
current-present=true
int-in-range=true
long-in-range=true
double-in-range=true
```

### 3.1. Why not print specific random numbers?

The numbers `number`, `stamp`, and `fraction` are generated by the PRNG on each run. If a README claimed "it prints 17 every time," that would be an **inaccurate description of `ThreadLocalRandom`'s behavior**.

The test prints only **properties guaranteed by the API**: the generator exists and all numbers lie within the expected ranges. Thus stdout stays deterministic across valid runs even though the actual numbers differ.

### 3.2. One current() call or calling it multiple times?

Both styles are valid:

```java
// Use a local reference within the same worker.
ThreadLocalRandom rng = ThreadLocalRandom.current();
int left = rng.nextInt(100);
int right = rng.nextInt(100);

// Or obtain it right at the callsite.
int third = ThreadLocalRandom.current().nextInt(100);
```

This is a snippet. **Do not cache it in a shared static field believing it is "a PRNG with one controllable seed."** Declaring a local reference inside a method/lambda running on a worker helps readers see clearly where the generator is obtained.

`current()` may be called multiple times; there is no reason to use an application lock just to guard calls to this method.

## 4. Range rule: origin inclusive, bound exclusive

This is the most important category of mistakes when using `current()`.

For bounded overloads:

```java
int n = ThreadLocalRandom.current().nextInt(origin, bound);
```

The result lies in **[origin, bound)**, meaning:

- **`origin` is allowed to appear**.
- **`bound` is never returned as a result**.
- **`origin < bound` must hold**, otherwise `IllegalArgumentException` is thrown.

Typical forms:

| Call | Valid range | Application |
| --- | --- | --- |
| `nextInt()` | Full `int` domain | Unbounded pseudorandom integer |
| `nextInt(bound)` | `[0, bound)` | List/array index when `bound = size` |
| `nextInt(origin, bound)` | `[origin, bound)` | Range with a non-zero lower bound |
| `nextLong()` | Full `long` domain | 64-bit integer |
| `nextLong(bound)` | `[0, bound)` | Counts larger than `int` |
| `nextLong(origin, bound)` | `[origin, bound)` | Custom `long` range |
| `nextDouble()` | `[0.0, 1.0)` | Simulation probabilities |
| `nextDouble(bound)` | `[0.0, bound)` | Continuous scale starting at 0 |
| `nextDouble(origin, bound)` | `[origin, bound)` | `double` range |
| `nextBoolean()` | `true` or `false` | A boolean event |
| `nextFloat()` | `[0.0f, 1.0f)` | `float` sample when appropriate |

When writing code or designing APIs, remember that `bound` is **exclusive**. To roll a 1–6 die:

```java
int dice = ThreadLocalRandom.current().nextInt(1, 7);
```

Do not write `nextInt(1, 6)` if you want 6 included. Calling `nextInt(6) + 1` wrong is incorrect — that way is **also valid** for 1–6, though the two-bound overload states intent more clearly and avoids DIY arithmetic.

### 4.1. Single-element range

`nextInt(5, 6)` always returns 5; `nextLong(100L, 101L)` always returns 100, because there is only one integer in the half-open interval.

`nextInt(3, 3)` does not produce an empty set and return a special value. It throws `IllegalArgumentException` because `origin` is not less than `bound`.

### 4.2. Do not use % to force a random number into a range

Anti-pattern:

```java
int chosen = Math.abs(ThreadLocalRandom.current().nextInt()) % size;
```

This snippet is buggy. `Math.abs(Integer.MIN_VALUE)` stays **negative** (due to `int` overflow), and `% size` can introduce modulo bias. If `size==0`, it also divides by zero. The proper way:

```java
if (size <= 0) {
    throw new IllegalArgumentException("size must be positive");
}
int chosen = ThreadLocalRandom.current().nextInt(size);
```

This snippet is used inside a method with a valid `size`. `nextInt(size)` provides bounded randomness per the API without manually balancing modulo values.

### 4.3. Do not compute bound+1 unconditionally

To generate an integer in the **closed** interval `[min,max]`, a common trick is `nextInt(min,max+1)`. **Be careful:** if `max==Integer.MAX_VALUE`, `max+1` overflows and the range breaks. When ranges can reach extremes, use a dedicated approach with validation and a wider numeric type if needed; or design the API directly around **[min,maxExclusive)**.

**Recommendation:** define input domains as half-open intervals from the outset; avoid manual arithmetic on extreme bounds unless safety is proven.

## 5. Example checking boundaries and invalid arguments

Create `CurrentBoundsDemo.java`:

```java
import java.util.concurrent.ThreadLocalRandom;
public class CurrentBoundsDemo {
  public static void main(String[] args) {
    ThreadLocalRandom r = ThreadLocalRandom.current();
    System.out.println("single-int=" + r.nextInt(5, 6));
    System.out.println("single-long=" + r.nextLong(100L, 101L));
    int errors = 0;
    try { r.nextInt(3, 3); } catch (IllegalArgumentException ex) { errors++; }
    try { r.nextLong(9L, 8L); } catch (IllegalArgumentException ex) { errors++; }
    try { r.nextDouble(1.0, 1.0); } catch (IllegalArgumentException ex) { errors++; }
    try { r.nextInt(0); } catch (IllegalArgumentException ex) { errors++; }
    System.out.println("invalid-ranges-rejected=" + errors);
    System.out.println("abs-min-still-negative=" + (Math.abs(Integer.MIN_VALUE) < 0));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrentBoundsDemo.java
java CurrentBoundsDemo
```

**Verified stdout:**

```text
single-int=5
single-long=100
invalid-ranges-rejected=4
abs-min-still-negative=true
```

What the output demonstrates:

1. The `int` range `[5,6)` contains only 5.
2. The `long` range `[100,101)` contains only 100.
3. Four calls with invalid `origin`/`bound` are rejected instead of returning "a best-guess number."
4. `Math.abs(Integer.MIN_VALUE)` does not produce a non-negative number as many assume; do not use it to pick a list index.

### 5.1. Validating bounds before calling current

`ThreadLocalRandom.current()` itself returns a valid generator; **however, it does not validate business constraints on its own**. If bounds come from an HTTP request, database, or config file, check:

- `min < maxExclusive` and both are in the same units.
- The list is non-empty before `nextInt(list.size())`.
- The bound does not overflow when computed from `maxInclusive`.
- For `double`, avoid `NaN`, infinity, or business-meaningless ranges.
- Do not use a random sample to bypass resource authentication/authorization checks.

### 5.2. Distinguish input checks from output checks

If a function returns an `int` in `[10,20)`, the right check is:

```java
boolean valid = sample >= 10 && sample < 20;
```

This is a snippet where `sample` is the generated result. Do not write `sample <= 20` and conclude the range is correct; 20 is an **exclusive bound**, even though 20 is never produced by a valid API call.

## 6. Thread pools: call current **inside** each task

In real applications, threads are managed by an `ExecutorService` rather than manually creating a thread for each sample. Standard pattern:

```java
executor.submit(() -> {
    ThreadLocalRandom rng = ThreadLocalRandom.current();
    int sample = rng.nextInt(100);
    // Use sample on this worker.
});
```

This is a snippet. What matters is that the `current()` call **is inside the lambda executed by the executor**, not in `main` prior to submission.

### 6.1. Runnable example: three workers generating numbers in range

Create `CurrentWorkerTasksDemo.java`:

```java
import java.util.*;
import java.util.concurrent.*;
public class CurrentWorkerTasksDemo {
  public static void main(String[] args) throws Exception {
    ExecutorService pool = Executors.newFixedThreadPool(3);
    try {
      List<Callable<Boolean>> tasks = new ArrayList<>();
      for (int worker = 0; worker < 3; worker++) {
        tasks.add(() -> {
          ThreadLocalRandom local = ThreadLocalRandom.current();
          for (int j = 0; j < 1000; j++) {
            int sample = local.nextInt(-100, 100);
            if (sample < -100 || sample >= 100) return false;
          }
          return true;
        });
      }
      List<Future<Boolean>> results = pool.invokeAll(tasks, 5, TimeUnit.SECONDS);
      int passed = 0;
      for (Future<Boolean> future : results) if (future.get()) passed++;
      System.out.println("workers=" + results.size());
      System.out.println("passed=" + passed);
      System.out.println("all-passed=" + (passed == 3));
    } finally {
      pool.shutdownNow();
      pool.awaitTermination(5, TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrentWorkerTasksDemo.java
java CurrentWorkerTasksDemo
```

**Verified stdout:**

```text
workers=3
passed=3
all-passed=true
```

**Explanation:**

- `main` creates 3 `Callable<Boolean>` tasks and submits them to the pool.
- Each callable **obtains `ThreadLocalRandom.current()` itself** inside the worker executing it.
- Each job tests 1,000 samples in `[-100,100)`, returning `true` only if **all** samples lie in range.
- `main` uses `ExecutorService.invokeAll(tasks,5,SECONDS)` to enforce a batch deadline; `Future.get` retrieves the boolean.
- No specific random samples are printed, so test output is stable.
- `finally` shuts down the executor so worker threads do not linger indefinitely after the demo.

**Note:** `pool.invokeAll` is an `ExecutorService` API, not `ThreadLocalRandom`. It is only used to illustrate running jobs across multiple threads; it does not alter the semantics of `current()`.

### 6.2. Do you need to create a new Random in every task?

Not if you only need fast pseudorandom numbers without per-task reproducible seeds. Calling `current()` in the worker is readable and avoids constructing a new `Random`/`SplittableRandom` per request.

**However**, if tests require each task to have a fixed sequence per task ID, `ThreadLocalRandom` is insufficient; use a dependency-injected `RandomGenerator` whose seed is controlled by tests/configuration.

### 6.3. Do not assume three threads are always running concurrently

`newFixedThreadPool(3)` sets an appropriate maximum worker count, but an actual task might finish before all three workers become active simultaneously. `current()` does not guarantee thread counts, execution ordering, or a predictable sequence.

Test correctness based on **each sample lying in range**, not on thread names or worker scheduling.

## 7. ThreadLocalRandom.current() does not allow manual seeding

This is a critical boundary for testing and replay.

`ThreadLocalRandom.current()` manages each thread's seed state via the runtime. The `setSeed(long)` method is inherited from `Random` but **throws `UnsupportedOperationException` when callers try to reset the seed** after the generator is initialized.

**Do not use**:

```java
ThreadLocalRandom.current().setSeed(12345L); // UnsupportedOperationException
```

This snippet deliberately throws an exception; it is **not** how reproducibility is configured.

Java also has `new Random(seed)` and `new SplittableRandom(seed)` for seeded testing/simulation needs. `SplittableRandom` is useful for branching computations, though one instance **should not be used concurrently by multiple threads**; when parallelized, create/split generators following ownership rules.

### 7.1. Runnable example: attempting setSeed and using seeded generators

Create `CurrentSeedDemo.java`:

```java
import java.util.Random;
import java.util.SplittableRandom;
import java.util.concurrent.ThreadLocalRandom;
public class CurrentSeedDemo {
  public static void main(String[] args) {
    boolean rejected = false;
    try { ThreadLocalRandom.current().setSeed(42L); }
    catch (UnsupportedOperationException ex) { rejected = true; }
    Random a = new Random(12345L);
    Random b = new Random(12345L);
    boolean sameRandom = true;
    for (int i = 0; i < 10; i++) sameRandom &= a.nextInt() == b.nextInt();
    SplittableRandom s1 = new SplittableRandom(2026L);
    SplittableRandom s2 = new SplittableRandom(2026L);
    boolean sameSplit = true;
    for (int i = 0; i < 10; i++) sameSplit &= s1.nextLong() == s2.nextLong();
    System.out.println("thread-local-set-seed-rejected=" + rejected);
    System.out.println("seeded-random-repeatable=" + sameRandom);
    System.out.println("seeded-splittable-repeatable=" + sameSplit);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrentSeedDemo.java
java CurrentSeedDemo
```

**Verified stdout:**

```text
thread-local-set-seed-rejected=true
seeded-random-repeatable=true
seeded-splittable-repeatable=true
```

**Key points:**

- `ThreadLocalRandom.setSeed` is rejected via exception as specified by the API.
- Two `Random` instances with the same seed produce the same output sequence for the same calls in the example.
- Two `SplittableRandom` instances with the same seed also produce identical sequences in the test environment.
- **This demonstrates reproducibility of seeded generators**, not a claim that `ThreadLocalRandom` can be seeded or will emit the same sequence across runs.

### 7.2. Why is ThreadLocalRandom's seed not a test input?

In parallel applications, the order in which tasks reach workers is non-deterministic; moreover, one worker can execute multiple tasks under different schedules. Thus "setting the same seed on all threads" would not automatically produce per-task reproducible output.

To replay:

1. Specify the seed at the job/task level.
2. Create a seeded generator for **each task or each partition**, without mixing state across tasks.
3. Avoid depending on worker scheduling order.
4. Save the seed and algorithm/config version if long-term reproducibility is needed.
5. Verify properties with property-based assertions rather than hardcoding production random values in stdout.

### 7.3. Determinism ≠ security

`Random(seed)` or `SplittableRandom(seed)` can reproduce pseudorandom sequences, which suits simulations and tests. That very reproducibility and PRNG design make them **unsuitable for generating security secrets**. Nor is `ThreadLocalRandom` **suitable for security-sensitive randomness** merely because it prevents you from setting its seed.

## 8. Sampling an element from a list using current()

A familiar scenario is picking an arbitrary element from a list of candidates.

**Correct way:** verify the list is non-empty and generate an index in `[0,size)`.

```java
int index = ThreadLocalRandom.current().nextInt(items.size());
T selected = items.get(index);
```

This is a generic snippet, requiring `items` and `T` in an appropriate method.

### 8.1. Runnable example: picking a candidate and rolling a die

Create `CurrentChoiceDemo.java`:

```java
import java.util.*;
import java.util.concurrent.ThreadLocalRandom;
public class CurrentChoiceDemo {
  static <T> T choose(List<T> items) {
    if (items.isEmpty()) throw new IllegalArgumentException("empty candidates");
    return items.get(ThreadLocalRandom.current().nextInt(items.size()));
  }
  public static void main(String[] args) {
    List<String> names = List.of("An", "Binh", "Chi");
    String selected = choose(names);
    System.out.println("choice-valid=" + names.contains(selected));
    boolean rejected = false;
    try { choose(List.of()); } catch (IllegalArgumentException ex) { rejected = true; }
    System.out.println("empty-rejected=" + rejected);
    int dice = ThreadLocalRandom.current().nextInt(1, 7);
    System.out.println("dice-valid=" + (dice >= 1 && dice <= 6));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrentChoiceDemo.java
java CurrentChoiceDemo
```

**Verified stdout:**

```text
choice-valid=true
empty-rejected=true
dice-valid=true
```

**Reading the output:** the lesson does not promise the chosen candidate is always "An," because it is random; it only confirms the candidate belongs to the list. For an empty list, `nextInt(0)` would be invalid, so the helper throws `IllegalArgumentException` earlier and more clearly.

### 8.2. Picking one element is not the same as shuffling without replacement

`items.get(nextInt(items.size()))` samples **with replacement** if called multiple times. The same element may be picked repeatedly. If you need to choose N **distinct** elements, a different algorithm is required:

- Shuffle an appropriate copy of the list and take the first N items, or
- Reservoir sampling when data is large or streaming, or
- Track already-selected items with an appropriate structure.

**Do not** write a retry loop picking randomly until enough distinct elements are collected when N is close to the candidate count without considering cost and termination conditions.

### 8.3. Random selection is not automatically business-fair

`nextInt(size)` generates a valid pseudorandom index; however, if the source list contains duplicate entries or unequal weights, selection probability per **list entry** differs from selection probability per **real user**.

If used to allocate rewards or privileges requiring transparency, define a sampling policy, check input data for bias, and use an RNG of the proper security level when anti-fraud value is involved.

## 9. Parallel streams: calling current on the worker executing the lambda

An `IntStream.parallel()` may run parts of its pipeline across multiple worker threads. If each element should draw a random number on the thread actually processing it, the clear approach is to call `current()` **inside the lambda**:

```java
IntStream.range(0, 1_000)
    .parallel()
    .map(i -> ThreadLocalRandom.current().nextInt(100))
    .toArray();
```

This is a snippet; `IntStream` must be imported and the result used.

**Avoid** obtaining a reference in `main`, capturing it in the lambda, and assuming the generator is seeded per task. `ThreadLocalRandom` is designed around the calling thread's context, and calling it where the lambda runs expresses the contract clearly. If reproducible parallel simulation is needed, each logical task needs its own seeded generator instead of depending on worker scheduling.

### 9.1. Runnable example: 2,000 elements, all in [100,200)

Create `CurrentParallelStreamDemo.java`:

```java
import java.util.concurrent.ThreadLocalRandom;
import java.util.stream.IntStream;
public class CurrentParallelStreamDemo {
  public static void main(String[] args) {
    long valid = IntStream.range(0, 2_000).parallel()
        .map(index -> ThreadLocalRandom.current().nextInt(100, 200))
        .filter(value -> value >= 100 && value < 200)
        .count();
    System.out.println("count=" + valid);
    System.out.println("all-in-range=" + (valid == 2_000));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrentParallelStreamDemo.java
java CurrentParallelStreamDemo
```

**Verified stdout:**

```text
count=2000
all-in-range=true
```

Each input position is mapped to a number in `[100,200)`, and the filter retains valid numbers. Since **all** samples generated by the API lie in that domain, `count` remains 2,000.

**This is not a benchmark** proving parallel is faster than sequential. Very small pipelines can be slower due to parallel execution overhead. In practice, choose parallel streams only when data and per-element cost justify it; `ThreadLocalRandom` avoids shared-generator contention but does not automatically solve every bottleneck.

### 9.2. Do not overuse parallel streams for simple random generation

If you only need one number, call `ThreadLocalRandom.current().nextInt(...)` directly. Creating a parallel stream to generate a single value adds needless complexity. For a large multi-element simulation, consider:

- How truly CPU-bound the work is.
- Reproducibility by test seed.
- Allocation/collection cost.
- Whether result ordering matters.
- Executor/common-pool thread limits.
- Whether the pipeline performs blocking I/O.

## 10. Java 17 RandomGenerator: keeping algorithm logic independent of the generator

Java 17 provides the `java.util.random.RandomGenerator` interface to express a common abstraction across many pseudorandom algorithms. `ThreadLocalRandom` can be used through this interface:

```java
RandomGenerator rng = ThreadLocalRandom.current();
int roll = rng.nextInt(1, 7);
```

This snippet requires imports. Separating interface from implementation makes testing straightforward:

- **Typical production:** inject `ThreadLocalRandom.current()` inside the worker or call directly in the helper.
- **Reproducible tests:** pass a `SplittableRandom(seed)` or `Random(seed)` with clear ownership.
- **Partitioned simulations:** manage a separate generator per partition, avoiding a non-thread-safe mutable generator across multiple threads.
- **Security:** switch to `SecureRandom` and an appropriate protocol when outputs must resist prediction.

### 10.1. Runnable example: injecting RandomGenerator for repeatable tests

Create `CurrentInjectedGeneratorDemo.java`:

```java
import java.util.SplittableRandom;
import java.util.concurrent.ThreadLocalRandom;
import java.util.random.RandomGenerator;
import java.util.stream.IntStream;
public class CurrentInjectedGeneratorDemo {
  static int roll(RandomGenerator generator) {
    return generator.nextInt(1, 7);
  }
  public static void main(String[] args) {
    RandomGenerator a = new SplittableRandom(42L);
    RandomGenerator b = new SplittableRandom(42L);
    int[] first = IntStream.range(0, 20).map(i -> roll(a)).toArray();
    int[] second = IntStream.range(0, 20).map(i -> roll(b)).toArray();
    boolean matches = java.util.Arrays.equals(first, second);
    int live = roll(ThreadLocalRandom.current());
    System.out.println("repeatable-test=" + matches);
    System.out.println("real-dice-valid=" + (live >= 1 && live <= 6));
    System.out.println("test-sample-count=" + first.length);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrentInjectedGeneratorDemo.java
java CurrentInjectedGeneratorDemo
```

**Verified stdout:**

```text
repeatable-test=true
real-dice-valid=true
test-sample-count=20
```

### 10.2. Why is a helper accepting RandomGenerator good design?

`roll(RandomGenerator generator)` keeps its value-domain logic independent of any concrete class. In tests, two `SplittableRandom` instances receive the same seed and the same call order, so all 20 generated elements match; in production, `ThreadLocalRandom.current()` supplies randomness for the current worker.

**Do not assume every RandomGenerator is automatically thread-safe.** The interface does not impose a uniform synchronization policy across implementations. `SplittableRandom` fits exclusive per-thread/per-task use or branching via `split`; if multiple threads use one mutable instance not designed to be thread-safe, races can occur.

### 10.3. Notes on deterministic testing

A test can verify:

- For a seeded generator, the same seed and same algorithm/calls produce the expected sequence in a controlled environment.
- Every die value lies in `1..6`.
- No exceptions occur for valid ranges.
- Invalid inputs are properly rejected.

With `ThreadLocalRandom.current()`, you should **not** assert specific sequences like `[3,2,1,6]` across runs or across threads. If you want to test probabilities, use statistical testing with proper sample sizes and confidence/tolerances rather than asserting a chance event in a unit test.

## 11. When must SecureRandom be used instead of current?

**Never use `ThreadLocalRandom` to generate secrets that must be hard to guess**, such as:

- Password reset tokens.
- Session secrets/bearer tokens.
- API keys/OTPs that must not be easily predictable.
- CSRF secrets when the design requires unpredictability.
- Encryption keys, nonces with cryptographic requirements.
- Auth parameters or rewards at risk of prediction/cheating by adversaries.

`ThreadLocalRandom` is optimized for **non-security** workloads, not as a cryptographically secure RNG (CSPRNG). Not allowing users to set the seed manually does not mean an attacker cannot predict outputs under a cryptographic security model.

Choose `java.security.SecureRandom` when entropy/cryptographic unpredictability is needed, and choose token format/length according to security level and threat model. Do not build a homebrew security PRNG out of `current().nextLong()`.

### 11.1. Runnable example: fast simulation RNG and SecureRandom

Create `CurrentSecureRandomDemo.java`:

```java
import java.security.SecureRandom;
import java.util.HexFormat;
import java.util.concurrent.ThreadLocalRandom;
import java.util.random.RandomGenerator;
public class CurrentSecureRandomDemo {
  public static void main(String[] args) {
    RandomGenerator simulation = ThreadLocalRandom.current();
    int sample = simulation.nextInt(100);
    SecureRandom secure = new SecureRandom();
    byte[] secret = new byte[16];
    secure.nextBytes(secret);
    String hex = HexFormat.of().formatHex(secret);
    System.out.println("simulation-sample-valid=" + (sample >= 0 && sample < 100));
    System.out.println("secure-token-bytes=" + secret.length);
    System.out.println("secure-hex-length=" + hex.length());
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrentSecureRandomDemo.java
java CurrentSecureRandomDemo
```

**Verified stdout:**

```text
simulation-sample-valid=true
secure-token-bytes=16
secure-hex-length=32
```

Analysis:

- `simulation.nextInt(100)` generates an ordinary pseudorandom number for simulation.
- `SecureRandom.nextBytes(secret)` fills 16 random bytes suited for security purposes.
- 16 bytes converted to **hex** yield 32 characters because each byte becomes 2 hex characters.
- The lesson **does not print the real token** to stdout, avoiding putting secret bytes in logs; only lengths are printed.
- Using 16 bytes in the example illustrates encoding, **not a security policy for every system**. Choose byte count based on entropy/guess-resistance and business requirements.

**Do not choose an RNG solely by speed.** For keys/tokens, security requirements take precedence over the throughput of a bounded number generator.

### 11.2. Good randomness does not replace authorization

Even tokens from `SecureRandom` still need expiration, secure transport/storage, scope, replay controls, and proper auditing. Conversely, a `ThreadLocalRandom` number should not be used as an authorization secret merely because its range is huge.

## 12. Counting statistics across multiple tasks: keep results local before merging

A common mistake in multithreaded simulations is having all workers mutate the same counter array:

```java
counts[ThreadLocalRandom.current().nextInt(4)]++;
```

This snippet is an anti-pattern **if multiple threads concurrently operate on the same `counts[]`**. The `++` operation is not atomic; updates can be lost even though the random generator is thread-friendly.

**`ThreadLocalRandom` solves PRNG contention, not data races in application data.** The usually simple solution is for each worker to keep its own `long[] localCounts` and have `main` merge them after tasks succeed.

### 12.1. Runnable example: 4 workers, 4 buckets, no shared writes

Create `CurrentLocalAggregationDemo.java`:

```java
import java.util.*;
import java.util.concurrent.*;
public class CurrentLocalAggregationDemo {
  public static void main(String[] args) throws Exception {
    ExecutorService pool = Executors.newFixedThreadPool(4);
    try {
      List<Callable<long[]>> tasks = new ArrayList<>();
      for (int worker = 0; worker < 4; worker++) {
        tasks.add(() -> {
          long[] local = new long[4];
          ThreadLocalRandom rng = ThreadLocalRandom.current();
          for (int sample = 0; sample < 1_000; sample++) local[rng.nextInt(4)]++;
          return local;
        });
      }
      long[] combined = new long[4];
      for (Future<long[]> f : pool.invokeAll(tasks, 5, TimeUnit.SECONDS)) {
        long[] local = f.get();
        for (int bucket = 0; bucket < 4; bucket++) combined[bucket] += local[bucket];
      }
      long total = 0;
      for (long amount : combined) total += amount;
      System.out.println("buckets=" + combined.length);
      System.out.println("samples=" + total);
      System.out.println("no-shared-counter=" + (total == 4_000));
    } finally {
      pool.shutdownNow();
      pool.awaitTermination(5, TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CurrentLocalAggregationDemo.java
java CurrentLocalAggregationDemo
```

**Verified stdout:**

```text
buckets=4
samples=4000
no-shared-counter=true
```

### 12.2. Why is the sum always 4,000?

Four tasks, each generating exactly **1,000** samples. Each sample is placed into **one** bucket `0..3` in a worker's **local array**. Therefore, regardless of which random samples appear, the sum of a worker's four buckets is always 1,000; the sum across four workers is always 4,000.

The individual bucket counts **are not fixed**; the program does not print them and does not assert "each bucket is exactly 1000." Uniform randomness **does not guarantee** that every small sample batch has perfectly balanced counts.

### 12.3. What "no shared counter" means here

Each task returns a local `long[]`, and `main` merges them **after the Future completes**. The arrays are never mutated by multiple threads concurrently. Only completed results are handed back to `main`. Safety comes from **ownership + Future synchronization**, not from `ThreadLocalRandom` automatically "synchronizing the whole program."

## 13. Comparing current generators

| API | Goal | Seed reproducibility | Concurrency notes | Usable for secrets? |
| --- | --- | --- | --- | --- |
| `ThreadLocalRandom.current()` | Fast non-secure pseudorandom generation in worker threads | **No manual `setSeed`** | State fits current thread, reduces contention | **No** |
| `new Random(seed)` | Simple logic, seeded tests | **Yes** | Instances thread-safe; shared instance can contend | **No** |
| `new SplittableRandom(seed)` | Independent simulation/branching, seeded tests | **Yes** | Do not share one instance across threads; has `split` | **No** |
| `RandomGenerator` (interface) | Decouple RNG-using logic from implementation | Depends on implementation | No uniform thread-safety policy across all implementations | Depends on algorithm, not guaranteed |
| `RandomGeneratorFactory` | Select JDK-provided PRNG algorithms | Depends on algorithm and creation method | Depends on created generator | Does not guarantee crypto security |
| `SecureRandom` | Randomness for cryptographic/security-sensitive workloads | Has seeding mechanism, should not be misused as an arbitrary test PRNG | Dedicated design, depends on implementation/provider | **Yes, when used properly** |
| `Math.random()` | Convenient `[0,1)` `double` in very small code | No seed injection at callsite | Does not explicitly manage current-thread RNG like `ThreadLocalRandom` | **No** |

**Do not conclude that `Random` is "not thread-safe"**: the Javadoc confirms `Random` instances are thread-safe; the primary issues are shared-instance contention under concurrency and differing test-seed needs. `ThreadLocalRandom` is the option Java documentation recommends considering for multithreaded designs needing reduced contention.

### 13.1. When reproducibility is needed alongside parallel execution

Suppose a computation has 100 partitions that must yield identical results even if the worker count changes. If each worker calls `ThreadLocalRandom.current()`, the order in which partitions are processed can change, so sequences are no longer tied to fixed partitions.

Solution: assign each partition a seed computed as a deterministic function of the job seed and partition ID, creating an exclusive generator for that partition; ensure the seed-derivation function is designed to avoid collisions or identical sequences across two partitions when simulation quality matters. Do not use the same mutable `SplittableRandom` instance across multiple threads.

### 13.2. Should you write static final ThreadLocalRandom SHARED?

**No.** Even if an implementation lets calls operate on the current thread's state, a static field named `SHARED` misleads readers into thinking it is **one** ordinary generator with a controlled seed inside the object. Writing `ThreadLocalRandom.current()` at the point of use communicates semantics clearly and does not rely on object identity.

**Note:** saying "do not share the reference" is a readability/ownership guideline, not a claim that every operation through that reference is guaranteed to suffer a data race. The API is designed around thread-local state; do not invent invariants about generator object identity.

### 13.3. Do virtual threads change the API?

Java 21+ introduces virtual threads, yet `ThreadLocalRandom.current()` remains valid in the current thread. Tasks may wait on I/O more often, whereas CPU-bound simulations remain CPU-limited. Do not spawn millions of virtual threads just to generate a few random numbers; choose concurrency levels according to actual work.

If request/job reproducibility is needed, virtual threads do not automatically tie seeds to requests either. Use a generator with explicit ownership per logical task when that is required.

## 14. Using current in real-world scenarios

### 14.1. Backoff with jitter — at the normal scheduling level

When multiple workers retry a service concurrently, if all retry after exactly 1 second, a thundering herd can occur. A delay can be picked from a valid domain:

```java
long jitterMillis = ThreadLocalRandom.current().nextLong(200L, 500L);
```

This snippet returns a value from 200 to 499 ms. **Do not** use this value as a security nonce or auth token. Production backoff needs exponential limits, max retries, deadlines, and distinction between retryable and permanent errors; random jitter is only one part of the policy.

**Do not call `Thread.sleep(jitterMillis)` on an event loop or a task holding an important lock.** Delays should be scheduled via an appropriate mechanism rather than occupying a worker thread when that creates a bottleneck.

### 14.2. Random sampling for telemetry

A collector might sample a fraction of events:

```java
boolean sampled = ThreadLocalRandom.current().nextDouble() < 0.01;
```

This snippet assumes random values are generated in `[0,1)`, so the condition matches roughly one percent of events over many independent trials under the PRNG model.

**Never assert that out of 100 events exactly 1 is sampled.** It is a probability, not a quota. If you need "exactly 1% sent" with a strict budget cap, use sampling + quota/counters or another algorithm.

### 14.3. Mixing demo workloads

To generate varied input in stress tests that do not need reproducibility, each worker can do:

```java
int workloadKind = ThreadLocalRandom.current().nextInt(3); // 0, 1, or 2
```

This is a snippet. If bugs are hard to reproduce, saving the seed of a deterministic per-test generator is better than using `ThreadLocalRandom` and trying to guess the sequence on subsequent runs.

### 14.4. Partition routing

Picking a shard randomly can give approximate distribution, **but is not stable by key**:

```java
int shard = ThreadLocalRandom.current().nextInt(shardCount);
```

In this snippet, `shardCount>0` must be validated. If the same customer/key must always route to the same shard to preserve ordering, do **not** use random routing; use a stable hash/partition-key policy. This is another example of **randomness not replacing business semantics**.

### 14.5. Random selection for retries does not equal workload fairness

A scheduler distributing jobs randomly can cause one worker/tenant to receive fewer or more jobs than expected over a short window. If SLAs require fairness, use appropriate scheduling/quota/priority algorithms. `ThreadLocalRandom` only generates numbers; it does not define a fairness strategy.

## 15. Concurrency: bugs independent of the PRNG

Replacing `Random` with `ThreadLocalRandom` **does not automatically fix the following bugs**:

- Two workers concurrently updating a non-thread-safe `HashMap` or `ArrayList`.
- Workers picking a random index and then concurrently modifying the object at that index without synchronization.
- Worker A performing side effects before Worker B finishes the previous phase.
- Two tasks grabbing a saved seeded generator and accidentally sharing mutable task state.
- A non-thread-safe generator instance used concurrently by multiple threads.
- A shared accumulator executing `sum += value` without atomics or partitioning.
- A holding lock L while waiting for B, while B needs lock L.
- A worker pool having too few threads for mutually blocking/waiting tasks.

`ThreadLocalRandom` helps **reduce contention around random state**, not act as a tool for critical sections, barriers, or transactions.

### 15.1. What to take away from the Javadoc

`ThreadLocalRandom`'s documentation notes that using it in multithreaded designs can reduce contention compared to a shared `Random`. However, that statement **does not** mean it always runs faster on every platform, CPU/JDK version, or workload. Most application time may be spent in I/O, DB, other locks, memory bandwidth, or GC.

### 15.2. When should a local reference be used?

A method on one worker generating many samples can use:

```java
ThreadLocalRandom rng = ThreadLocalRandom.current();
for (int index = 0; index < count; index++) {
    int sample = rng.nextInt(100);
    // Process sample without improperly sharing mutable state.
}
```

This is a snippet. There is no need to invoke `current()` a million times just to produce a million numbers, lightweight as the method is. A local variable makes the code clearer. However, if a coroutine/task switches **executing threads** across boundaries, obtain `current()` where the work actually executes rather than assuming "this task always uses one thread" throughout the entire flow.

## 16. Edge cases to control

### 16.1. Bound equal to zero or negative

`nextInt(0)` and `nextInt(-1)` throw `IllegalArgumentException`; `nextInt(size)` is valid only when `size` is positive. If a list is empty, decide the policy: throw, return `Optional.empty()`, or a business fallback — do not blindly call and catch it as if it were a valid sample.

### 16.2. origin equal to bound

`nextInt(5,5)` is invalid. Likewise `nextLong(100,100)` and `nextDouble(0.0,0.0)`. For a domain with **a single integer**, use `[5,6)`, not `[5,5)`.

### 16.3. Double NaN and Infinity

When `double` bounds come from external data, validate that they are **finite** and properly ordered. Probability/measurement rules make no sense if `origin`/`bound` is `NaN` or infinity without an explicit application domain policy.

### 16.4. Maximum and minimum values

`Math.abs(Integer.MIN_VALUE)` is not a safe non-negative coercion; `max+1` can overflow. If you need to generate across the full `int` domain, `nextInt()` already supports it. If you need a bounded range, use the direct overload with explicit bounds.

### 16.5. Do not use randomness as a fixed unit test result

Wrong:

```java
assertEquals(6, ThreadLocalRandom.current().nextInt(1, 7));
```

This snippet illustrates an **unstable** unit test: across runs it can return `1..6`. Assert properties instead:

```java
int value = ThreadLocalRandom.current().nextInt(1, 7);
assertTrue(value >= 1 && value <= 6);
```

This is also a snippet; `assertTrue` is a test-framework assertion function (not part of default Java SE). Or inject a seeded generator if you need to compare an exact deterministic sequence.

## 17. Rules for stating probabilities and statistics

`ThreadLocalRandom` uses a PRNG and provides no "guarantee that each trial hits an exact ratio." For example, calling `nextInt(10)` 1,000 times:

- Each value `0..9` is a valid value.
- It does not mean each value will appear exactly 100 times.
- It does not mean consecutive results cannot repeat.
- A small sample cannot be used to judge the distribution quality of the algorithm.
- There is no guarantee of security unpredictability.

### 17.1. Do not write tests assuming no duplicates

`ThreadLocalRandom.current().nextLong()` has a huge domain, yet it can still produce **two equal values** across separate calls. If unique IDs are needed, you must have a **uniqueness protocol** such as a database constraint/sequence/appropriate UUID; a plain PRNG provides no uniqueness guarantee.

### 17.2. Numeric distribution and fairness

The bounded generator `nextInt(origin,bound)` is designed to return pseudorandom numbers suitably distributed over the range. However, fairness of a **system** also depends on:

- How input data is selected.
- Formulas mapping random numbers to choices.
- Selection counts and retry rules.
- Exclusion/priority rules.
- Thread/task scheduling.
- How outcomes are observed and business-layer biases.

If verifying distribution statistically, use large enough frequencies and clear statistical criteria without turning tests into checks that "every bucket must be equal."

## 18. Security and safe operations

### 18.1. Security-sensitive randomness must be separated

A **security-incorrect** example:

```java
String token = Long.toHexString(ThreadLocalRandom.current().nextLong());
```

This snippet is an anti-pattern. The token looks long and hard to read, yet **fails** cryptographic randomness requirements. Use `SecureRandom` to generate secret bytes with sufficient entropy, along with proper expiry/authorization/threat model. Do not log secret bytes to stdout.

### 18.2. Input validation and quotas

Just because numbers can be generated in a range does not mean users should be allowed to pass huge ranges or spawn 10 million jobs. The system needs to:

1. Validate bounds and payload types.
2. Cap how many samples can be requested per request.
3. Bound CPU/RAM/time per job.
4. Never use randomness as rate limiting in place of quotas.
5. Never use randomness to bypass authentication/authorization.
6. Never use `Math.abs(...) % size` to create indices.
7. Never treat a PRNG as a secure secret generator.
8. Never emit raw random secrets into metrics/logs.
9. Attach request IDs if the system has retries/deduplication.
10. Enforce cancellation/deadlines for long-running jobs.

### 18.3. Thread pools and virtual threads

Even though `current()` avoids a shared-random bottleneck, each worker still performs other work. If a service spawns thousands of CPU-intensive threads to "generate random numbers faster," throughput can drop due to context switches, cache pressure, and CPU quotas. With Java 21+, virtual threads mainly help handle many blocking tasks, **not create more CPU cores**. Choose the executor suited to the workload.

### 18.4. Monitoring

Collect metrics:

- Total samples/second.
- Latency of the whole job, not only `nextInt`.
- CPU utilization, GC allocation, memory pressure.
- Number of actually active workers.
- Request failures due to invalid input.
- Latency of operations following number generation.
- Actual sampled telemetry ratio over long intervals when analysis is needed.

There is no need to log every random number to prove performance; logging inside a hot loop can overwhelm PRNG cost.

## 19. Performance: optimize where bottlenecks actually exist

**Before claiming `ThreadLocalRandom` is faster than `Random`**, measure:

- A worker-local `Random` baseline.
- Shared `Random` under real concurrency.
- `ThreadLocalRandom.current()`.
- `SplittableRandom` with clear ownership.
- Total work processing time, not just generation.
- CPU cores/container quotas and worker thread counts.
- Allocation/GC if the benchmark allocates unnecessary objects.
- Locking costs in other parts of the code.

With a single thread, contention-reduction gains may be negligible; with many workers competing over one shared `Random`, `ThreadLocalRandom` can help. No fixed speedup (such as "10x faster") is guaranteed by the API.

### 19.1. Use JMH instead of a single nanoTime call

For microbenchmarks:

1. Warm up sufficiently so JIT kicks in.
2. Use OpenJDK's JMH and isolate benchmark state properly.
3. Prepare inputs before measurement if setup is not being measured.
4. Consume random outputs so the compiler does not eliminate the work.
5. Run multiple forks/iterations.
6. Compare on the actual JDK and hardware used in production.
7. Distinguish **generator throughput** benchmarks from **application throughput**.
8. Avoid putting `System.out.println` in hot loops.
9. Verify correctness and output distribution assumptions.
10. Also measure object selection/data update costs if that is the real workload.

**Do not use JMH to "prove a generator is secure"**; performance and cryptographic security are distinct properties.

## 20. Common anti-patterns

| Anti-pattern | Problem | Fix |
| --- | --- | --- |
| `new ThreadLocalRandom()` | Not a client instantiation API | `ThreadLocalRandom.current()` |
| Seeding via `current().setSeed(42)` | Throws `UnsupportedOperationException` | Use `Random(seed)`/`SplittableRandom(seed)` for tests |
| Caching a PRNG in `main` believing the seed binds to the task | Thread context differs from task context | Call `current()` in the worker |
| Claiming every `current()` creates a new object | Not part of the API contract | Depend only on per-thread state semantics |
| Asserting a specific number from `current()` | Flaky tests | Assert ranges or inject a seeded generator |
| `nextInt(1,6)` for a `1..6` die | Upper bound is exclusive; misses 6 | `nextInt(1,7)` |
| `nextInt(list.size())` on an empty list | `bound = 0`, throws IAE | Validate non-empty |
| `Math.abs(nextInt()) % size` | Overflows at `MIN_VALUE`, bias | `nextInt(size)` |
| `nextInt(min,max+1)` at maximum `max` | Upper bound overflows | Half-open bounds and extreme handling |
| `nextDouble() <= 0.01` when wanting below 1% | Boundary rule can drift from policy | Specify `< 0.01` explicitly per contract |
| Unnecessary `synchronized` around `current()` | Lock overhead, defeats purpose | Remove lock if only protecting generator |
| Sharing `Random` and calling it "not thread-safe" | Contradicts Javadoc | State accurately: thread-safe but can contend |
| Sharing mutable `SplittableRandom` across threads | Not designed to be thread-safe | Give each task/thread its own generator |
| Using `ThreadLocalRandom` to create API keys | No cryptographic security guarantee | `SecureRandom` |
| Using a random number as a guaranteed unique ID | Collisions can occur | Sequences/uniqueness constraints/UUID policy |
| Using a PRNG to "guarantee fairness" | Fairness requires business logic | Define selection/rate policies |
| Treating random selection as authorization | Randomness does not replace permissions | Check Auth/ACL before allowing actions |
| Multithreaded `++` counters on a shared array | Lost updates | Local arrays + merge or atomics |
| Using a parallel stream for a single number | Unnecessary overhead | A single `current().nextInt` |
| Assuming parallel is always faster | Costs scheduling/GC/memory bandwidth | Benchmark representative workloads |
| Using `current` when seeded replay is needed | Seed cannot be controlled | Inject a seeded `RandomGenerator` |
| Putting seeds/secrets in logs | Leaks info if sensitive | Restrict logging and handle secrets safely |
| Inferring thread from object identity | Not part of the contract | Use explicit thread/task context for tracking |
| Not validating request data | Illegal bounds, resource exhaustion | Validate inputs, quotas, and deadlines |

## 21. Code review checklist

1. Is this random result used for **security** or only simulation/sampling?
2. If used for security tokens/keys, has it been switched to `SecureRandom`?
3. Is `ThreadLocalRandom.current()` called on **the actual executing thread**?
4. Are unnecessary new generator allocations avoided in hot code?
5. Are `new ThreadLocalRandom()` and `setSeed` avoided?
6. Does the code avoid relying on per-thread generator object identity?
7. Is it understood that thread-local state is not a task-local seed?
8. If reproducibility is needed, is a seeded `RandomGenerator` injected?
9. If a generator is shared, is that implementation genuinely thread-safe?
10. Do bounded calls use origin inclusive, bound exclusive?
11. Are bounds validated from business data?
12. Are empty lists handled before `nextInt(size)`?
13. Are `Math.abs(randomInt)%size` and arithmetic overflows on bounds avoided?
14. Are extreme values and `NaN`/Infinity handled when using `double`?
15. Do tests avoid asserting specific random values from `current`?
16. Do tests verify ranges/semantics instead of exact bucket frequencies?
17. Is it clear that multiple samples can collide, and unique IDs need a dedicated protocol?
18. Are results kept local when multiple threads aggregate statistics?
19. Are other threads prevented from mutating data a worker uses without synchronization?
20. Is randomness avoided as a substitute for real authorization/rate-limiting policies?
21. When running parallel streams, is `current` called inside the lambda if the executing thread is needed?
22. Is generator speed distinguished from whole-pipeline throughput?
23. Was JMH/real-data benchmarking done before optimizing?
24. Are there limits on task/sample counts, CPU, and RAM on public APIs?
25. Are seed, algorithm, and input order recorded if replay is needed?
26. Are seeded test PRNGs avoided as secure secret generators?
27. Does the code avoid assuming each worker only ever runs a single task?
28. Are executors/resources released after tests?
29. Are logs kept free of random tokens/secret bytes?
30. Is it understood that `ThreadLocalRandom` and the APIs in this lesson **remain valid in Java 17+**?

## 22. Practice exercises

**Exercise 1 — basic current.** Run `CurrentBasicsDemo` three times. Compare the boolean properties without trying to guess specific random values.

**Exercise 2 — Two overloads of nextInt.** Use `nextInt(6)` and `nextInt(1,7)` to roll a `1..6` die. Why are both valid even though their bounds differ?

**Exercise 3 — Range checks.** Run `CurrentBoundsDemo`; add `nextInt(-5,5)` and verify outputs always lie in `[-5,5)`.

**Exercise 4 — Invalid bounds.** Try `nextLong(7,7)`, `nextDouble(2,1)`, `nextInt(-1)`, and verify `IllegalArgumentException`.

**Exercise 5 — Thread pool.** Run `CurrentWorkerTasksDemo` with 8 tasks on a 3-worker pool. Why doesn't task-local behavior equate to having 8 separate threads?

**Exercise 6 — Seed injection.** Run `CurrentSeedDemo`. Explain why `setSeed` cannot be called on `ThreadLocalRandom.current()`.

**Exercise 7 — Element selection.** Run `CurrentChoiceDemo` with a 20-element list, verifying indices and results always belong to the list. Choose an explicit policy for empty lists.

**Exercise 8 — Random selection with replacement.** Call `choose` 100 times on a 10-element list; explain why elements can be picked repeatedly and why that is not a PRNG bug.

**Exercise 9 — Parallel stream.** Run `CurrentParallelStreamDemo` with 20,000 elements and also run a sequential version. Check correctness and perform a controlled benchmark.

**Exercise 10 — RandomGenerator.** Run `CurrentInjectedGeneratorDemo` with several seeds; verify that the same seed and same calls yield reproducible results in tests.

**Exercise 11 — Deterministic partitions.** Assign each partition a `SplittableRandom(seedForPartition)` and run with 1 worker vs 4 workers; verify per-partition outputs match.

**Exercise 12 — Security.** Run `CurrentSecureRandomDemo`, explain why real tokens are not printed and why `ThreadLocalRandom` should not generate tokens.

**Exercise 13 — Local aggregation.** Run `CurrentLocalAggregationDemo` with 8 workers × 5,000 samples; check that the total equals 40,000 without asserting each bucket is exactly 10,000.

**Exercise 14 — Data race.** Create a sandbox example where multiple workers update a shared `int[]`, and compare with local arrays + merge. Explain why the random generator is fine yet the counters still go wrong.

**Exercise 15 — Boundary extremes.** Analyze `Integer.MAX_VALUE + 1`, `Math.abs(Integer.MIN_VALUE)`, and how half-open bounds prevent index errors.

**Exercise 16 — Jitter.** Design exponential backoff with jitter using `nextLong(low,highExclusive)`, including max delay, max attempts, time budget, and without blocking the event loop.

**Exercise 17 — Sampling rate.** Use `nextDouble() < 0.01` in a simulation; distinguish a 1% expectation from "exactly 1 time out of every 100."

**Exercise 18 — Reproducible test.** Write a helper accepting `RandomGenerator` and test it with `Random(seed)`/`SplittableRandom(seed)`. Do not assert hardcoded sequences from `current`.

**Exercise 19 — API design.** Write a service that randomly selects a load-test scenario per worker, with validation, bounded concurrency, and metrics.

**Exercise 20 — Threat model.** For the three goals "simulation," "pick a random avatar," and "password reset token," choose `ThreadLocalRandom`, a seeded generator, or `SecureRandom` and explain why.

## 23. Summary

- The core usage is **`ThreadLocalRandom.current()`**, a static method that gets the generator appropriate for **the calling thread**, rather than calling `new` or forcing `setSeed`.
- `ThreadLocalRandom` is useful for **non-security** randomness in multithreaded designs because it avoids multiple threads contending over the same random state.
- `nextInt(origin,bound)`, `nextLong(origin,bound)`, and `nextDouble(origin,bound)` use **[origin,bound)**; the upper bound **is not included**.
- In executors or parallel streams, obtain `current()` **inside the worker/lambda** to express the execution context accurately; thread pools reuse threads, so thread-local does not automatically become task-local.
- **You cannot call `setSeed`** on `ThreadLocalRandom.current()`; tests requiring reproducibility should inject a seeded `RandomGenerator`, such as `Random` or `SplittableRandom` with clear ownership.
- Do not use `random % listSize` or `Math.abs(nextInt())` to generate indices, because of bias/overflow; use the `nextInt(size)` overload.
- `ThreadLocalRandom` does not produce cryptographically secure tokens; use `SecureRandom` and an appropriate security policy.
- A thread-friendly random generator **does not automatically make shared counters/collections thread-safe**; partition state or use proper synchronization.
- Do not assert specific random numbers in unit tests; verify **ranges, input validation, result invariants**, and deterministic seeded paths when required.
- `ThreadLocalRandom` **remains a current Java API in Java 17+** despite appearing in Java 7; newer options complement it by purpose rather than making it legacy.

## Official documentation

- [ThreadLocalRandom — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html): `current()`, bounded generation, per-thread state, `setSeed`, random stream APIs, and thread-use semantics.
- [ThreadLocalRandom — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html): minimum version for example code.
- [Random — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Random.html): seeded pseudorandom generator, thread safety, and contention considerations.
- [RandomGenerator — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/random/RandomGenerator.html): Java 17+ abstraction, bounded methods, and generator behavior.
- [RandomGeneratorFactory — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/random/RandomGeneratorFactory.html): selecting PRNG algorithms via factory.
- [SplittableRandom — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SplittableRandom.html): seeded and splittable generator for parallel computations.
- [SecureRandom — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html): cryptographically secure randomness.
- [ExecutorService — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): task submission, futures, shutdown, timed `invokeAll`.
- [IntStream — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/IntStream.html): parallel streams and map/filter.
- [HexFormat — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/HexFormat.html): formatting bytes as hex without writing custom encoding.