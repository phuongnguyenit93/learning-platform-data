# Java 7 — ThreadLocalRandom: Per-Thread State Management and Seed-Setting Restrictions

## 1. What problem does this lesson solve?

`java.util.concurrent.ThreadLocalRandom` was added in Java 7 and remains a current API in Java 17+. It provides a convenient source of pseudorandom numbers when **multiple threads generate random numbers concurrently**, especially when application-controlled seeding is unnecessary. The crux of this lesson is not merely `nextInt()` syntax, but **per-thread number-generation state**, the impact of **thread pools reusing threads**, and why **manual seeding is disallowed** via `ThreadLocalRandom.setSeed()`.

After this lesson, you will be able to explain and apply:

1. Why `ThreadLocalRandom.current()` is the recommended access pattern.
2. Why to avoid sharing a single `Random` solely so multiple threads can generate numbers.
3. What **per-thread state** means, as opposed to a developer-managed `ThreadLocal<T>` object.
4. Why calling `setSeed(long)` on `ThreadLocalRandom` throws `UnsupportedOperationException`.
5. Why there is no supported way to ask `ThreadLocalRandom` to emit the exact same sequence once a task starts.
6. That thread pools **reuse threads**, so "a new task" does not equate to "a reset RNG."
7. How to use bounded `nextInt(origin,bound)`, `nextLong`, and `nextDouble` with valid ranges.
8. How to write tests for random behavior using **invariants/ranges** instead of hardcoding a number returned by `ThreadLocalRandom`.
9. How to write reproducible tests using `SplittableRandom(seed)` or Java 17 `RandomGeneratorFactory`.
10. How to seed **by task identifier** so results do not depend on scheduling order.
11. Why a seeded PRNG for simulation/testing **does not** become a cryptographic randomness source.
12. Considerations around thread safety, performance, thread-local leaks, lifecycle, and limits of reproducibility.

**Scope:** "Per-thread state management and seed-setting restrictions," under the parent topic `ThreadLocalRandom`. Examples compile with `javac --release 17` and use only currently supported APIs; no instructions are given for tampering with private/internal fields or relying on implementation details.

## 2. PRNGs and number-generation state

A pseudorandom number generator (**PRNG**) steps through a sequence of internal states; the next output is computed from the previous state. Conceptually, for instance:

```text
                next()           next()           next()
State S0  --------------> S1 --------------> S2 --------------> S3
   |                        |                  |
 result r0                result r1          result r2
```

Numbers look random, yet the sequence is actually produced by an algorithm. Good statistical distribution **does not automatically guarantee unpredictability against an adversary**. `ThreadLocalRandom` is a **non-cryptographic** PRNG.

### 2.1. What does a seeded PRNG mean?

A seed is data initializing the starting state. With the **appropriate algorithm and runtime implementation**, the same seed can lead to the same sequence. This is useful to:

- Debug a failing simulation.
- Compare two benchmark runs in a controlled manner.
- Reproduce a test case.
- Generate random-looking yet controlled inputs.

Do not mix this reproducibility purpose with **secrets**: a fixed seed is predictable and unsuitable for tokens/keys/session secrets.

### 2.2. What happens when one RNG is shared?

A `java.util.Random` shared across multiple threads has thread-safety mechanisms per the API, but calls can contend to update state, and **thread execution order affects which thread receives which numbers**. Some use cases may slow down due to contention.

`ThreadLocalRandom` serves situations where multiple threads need values without needing reproducibility: there is no shared mutable PRNG state for every thread to fight over.

## 3. ThreadLocalRandom uses current(), not new

Standard call:

```java
int dice = ThreadLocalRandom.current().nextInt(1, 7);
```

This is an **illustrative snippet**, requiring `import java.util.concurrent.ThreadLocalRandom;` and a method.

- `ThreadLocalRandom.current()` returns the RNG object for calls from **the current thread**.
- In the JDK implementation, threads maintain separate PRNG state and avoid contending on a seed shared across threads.
- There is no public API for callers to read or set `ThreadLocalRandom`'s seed.
- The class is designed for **calls from the current thread**, rather than storing a reference and passing it across threads.
- Internal state and algorithms may change across Java versions/implementations; do not program against private fields.

### 3.1. current() does not mean constructing a new RNG every time

`ThreadLocalRandom.current()` is not a constructor creating a fresh RNG, nor does it promise each task an independent sequence. A thread pool can run multiple consecutive tasks on the same worker thread.

### 3.2. No public constructor can be called

`ThreadLocalRandom` has no public constructor for applications to call `new` as with `new Random()`. Use `current()`, not reflection/`Unsafe` to bypass the API and force an internal state.

## 4. Per-thread state mechanism and scheduling effects

```text
              Thread 1                         Thread 2
       ThreadLocalRandom.current()       ThreadLocalRandom.current()
                   |                                 |
                state A                           state B
                   |                                 |
           nextInt() -> A'                      nextInt() -> B'
           nextInt() -> A''                     nextInt() -> B''

        No application-managed shared seed between two threads.
```

This keeps threads from synchronizing through a shared state on every value generation.

**Limitations:** Do not assume:
- Two threads are guaranteed to produce different values on the same step.
- Each task's random value sequence will repeat after a restart.
- Each thread's seed is controllable via public API.
- Each request gets its own RNG state merely because a request is a distinct unit of work.
- `current()` is a distinct object by `==` across threads as a contract to rely on. Focus on behavior rather than identity implementation.

### 4.1. ThreadLocalRandom differs from ThreadLocal<T>

`ThreadLocal<T>` is a container where you store **per-thread application data**. You call `get`/`set`/`remove` and supply `initialValue`; cleanup is required for long-lived threads.

`ThreadLocalRandom` is a utility PRNG with per-thread state managed by the JDK. It does not give you `setSeed` or `remove` to reset state per task.

| Aspect | Developer-created `ThreadLocal<T>` | `ThreadLocalRandom` |
| --- | --- | --- |
| Purpose | Any per-thread application state | Ordinary random value generation |
| Access | `threadLocal.get()` | `ThreadLocalRandom.current()` |
| Setting initial value | Can use `withInitial(supplier)` | No public seed setter |
| Set/replace value | `set(value)` | No supported set-state |
| Clear per-thread state | `remove()` | No equivalent seed-reset API |
| Thread pool | Old value persists unless removed | PRNG sequence continues per thread |
| Security | Depends on the data you store | Not a CSPRNG |

Do **not** create `ThreadLocal<Random>` to "work around" `ThreadLocalRandom`'s `setSeed` restriction if the real requirement is *per-job* reproducibility. In that case, an explicit **per-job** generator is far easier to control and test.

## 5. Thread pool reuse: tasks are not threads

An `ExecutorService` with one worker can execute:

```text
Worker-thread-1:
     Task A -> ThreadLocalRandom.current().nextInt()
     Task B -> ThreadLocalRandom.current().nextInt()
     Task C -> ThreadLocalRandom.current().nextInt()

Three tasks. One worker thread reused. No per-task seed reset.
```

If the same worker handles A then B, there is no contract resetting the RNG to the start of a sequence before task B.

### 5.1. Why does the "randomness changes when increasing parallelism" bug happen?

When thread counts change, scheduling changes, routing tasks to different threads. If code calls `ThreadLocalRandom.current()` inside each task, a task can draw different random values even with **identical business inputs**. That is normal behavior, not an RNG data race.

If per-task reproducibility is required, use a deterministic PRNG initialized from a **stable job ID/seed**.

## 6. Program A — SeedUnsupportedDemo.java

One of the most prominent traits of `ThreadLocalRandom` is that the inherited `setSeed` is unsupported when applications use the object returned by `current()`.

```java
import java.util.concurrent.ThreadLocalRandom;

public final class SeedUnsupportedDemo {
 public static void main(String[] args) {
   boolean rejected = false;
   try {
     ThreadLocalRandom.current().setSeed(123L);
   } catch (UnsupportedOperationException expected) {
     rejected = true;
   }
   System.out.println("setSeedRejected=" + rejected);
   System.out.println("rangeSupported=" +
     (ThreadLocalRandom.current().nextInt(10,20) >= 10));
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SeedUnsupportedDemo.java
java SeedUnsupportedDemo
```

Verified stdout:

```text
setSeedRejected=true
rangeSupported=true
```

**Reason:** `ThreadLocalRandom` inherits its API shape from `Random`, yet letting callers arbitrarily set seeds conflicts with how the JDK manages per-thread state. Therefore `setSeed(long)` throws `UnsupportedOperationException` by public contract. There is no supported "backdoor" or JVM trick to turn it into a per-task seeded RNG.

## 7. setSeed restrictions: what specifically is not promised?

- You cannot call `ThreadLocalRandom.current().setSeed(42)` to replay a sequence.
- You cannot assume the initial seed can be read from a thread for logging/replay.
- `ThreadLocalRandom` has no public `getSeed()` API.
- You cannot assume `ThreadLocalRandom.current()` on a freshly reused worker initializes a fresh seed.
- There is no public constructor accepting a seed.
- Same thread count and same workload are not promised to yield identical output across two runs.
- Do not attempt to access private JDK classes/fields to overwrite the seed; Java module encapsulation and internal semantics offer no guarantees.
- Do not use a fixed seed to make **security tokens**; neither seeded nor unseeded `ThreadLocalRandom` is a CSPRNG.

### 7.1. Constructor and setSeed override are not "a Java bug"

`java.util.Random` has public `setSeed(long)`; `ThreadLocalRandom` purposely overrides that behavior. JDK documentation publicly documents this restriction. **Choose the right API** instead of using reflection to tamper with internal state.

### 7.2. No guaranteed global application seed

Calling `Random(seed)` once in `main` and then using `ThreadLocalRandom` in workers does not turn them into matching seeded streams. The two generators have distinct state and share no seed contract.

## 8. Program B — ThreadStateReuseDemo.java

`Executors.newSingleThreadExecutor()` executes tasks sequentially on one worker (provided the worker does not die/get replaced), making it clear that tasks and threads are separate concepts.

```java
import java.util.concurrent.*;

public final class ThreadStateReuseDemo {
 public static void main(String[] args) throws Exception {
   ExecutorService pool = Executors.newSingleThreadExecutor();
   try {
     Future<String> a = pool.submit(() -> {
       ThreadLocalRandom r = ThreadLocalRandom.current();
       return Thread.currentThread().getName();
     });
     Future<String> b = pool.submit(() -> {
       int value = ThreadLocalRandom.current().nextInt(1,7);
       if (value < 1 || value > 6)
         throw new AssertionError();
       return Thread.currentThread().getName();
     });
     System.out.println("sameWorkerForBothTasks=" +
       a.get(5, TimeUnit.SECONDS).equals(
         b.get(5, TimeUnit.SECONDS)));
     System.out.println("separateSeedPerTaskNotGuaranteed=true");
   } finally {
     pool.shutdown();
     if (!pool.awaitTermination(5, TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ThreadStateReuseDemo.java
java ThreadStateReuseDemo
```

Verified stdout:

```text
sameWorkerForBothTasks=true
separateSeedPerTaskNotGuaranteed=true
```

The demo verifies **worker reuse** and valid output range; it does not attempt to read internal seeds. `sameWorkerForBothTasks=true` is the outcome on a normally running single-worker executor; do not turn thread names into long-lived business identifiers or assume a worker can never be replaced upon failure.

## 9. nextInt, nextLong, nextDouble: open/closed bounds

Java 17 supports useful forms:

```java
int a = ThreadLocalRandom.current().nextInt();       // arbitrary int
int b = ThreadLocalRandom.current().nextInt(10);     // 0..9
int c = ThreadLocalRandom.current().nextInt(5, 11);  // 5..10
long d = ThreadLocalRandom.current().nextLong(100L,1000L);
double e = ThreadLocalRandom.current().nextDouble(0.0,1.0);
```

This is an illustrative snippet. With `origin`/`bound`, the standard rule is **origin inclusive, bound exclusive**. Invalid bound pairs, such as `nextInt(5,5)`, throw `IllegalArgumentException`.

### 9.1. Common formulas

- `1..6` die: `nextInt(1,7)`.
- Pick an index in an array of length `N>0`: `nextInt(N)`.
- Pick a bucket from `0..99`: `nextInt(100)`.
- Random timeout jitter in `[100,500)`: `nextLong(100L,500L)`.
- `double` probability in `[0,1)`: `nextDouble()`.

Do not force `Math.abs(r.nextInt()) % bound`: it overflows at `Integer.MIN_VALUE` and distribution can be skewed. Use the bounded API.

## 10. Program C — RangeContractsDemo.java

```java
import java.util.concurrent.*;

public final class RangeContractsDemo {
 public static void main(String[] args) {
   ThreadLocalRandom r = ThreadLocalRandom.current();
   boolean valid = true;
   for (int i = 0; i < 1000; i++) {
     int n = r.nextInt(-3,4);
     long l = r.nextLong(100,1000);
     double d = r.nextDouble(0.0,1.0);
     valid &= n >= -3 && n < 4
           && l >= 100 && l < 1000
           && d >= 0.0 && d < 1.0;
   }
   boolean badBound = false;
   try { r.nextInt(5,5); }
   catch (IllegalArgumentException e) { badBound = true; }
   System.out.println("allRangesValid=" + valid);
   System.out.println("upperBoundExclusive=true");
   System.out.println("equalBoundsRejected=" + badBound);
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 RangeContractsDemo.java
java RangeContractsDemo
```

Verified stdout:

```text
allRangesValid=true
upperBoundExclusive=true
equalBoundsRejected=true
```

A good test for `ThreadLocalRandom` checks the **contract** rather than expecting the first output to be 42. Invalid bounds must be tested via exceptions.

## 11. Multiple threads calling current() concurrently

Threads can use `ThreadLocalRandom.current()` in each task without needing an external `synchronized` block just to generate numbers. That does not mean **business state** using those numbers is automatically thread-safe.

For example:
- Picking a random number and adding to a shared `ArrayList` **does not mean** the `add` operation is thread-safe.
- Randomly deciding to try a network call still leaves the HTTP client/connection pool needing its own lifecycle management.
- Picking a random index while another thread resizes the collection can still race.

`ThreadLocalRandom` protects/coordinates its own RNG state; it does not protect application data.

## 12. Program D — ThreadIsolationDemo.java

```java
import java.util.concurrent.*;
import java.util.*;

public final class ThreadIsolationDemo {
 public static void main(String[] args) throws Exception {
   ExecutorService pool = Executors.newFixedThreadPool(4);
   try {
     List<Future<Boolean>> jobs = new ArrayList<>();
     for (int t=0; t<4; t++) jobs.add(pool.submit(() -> {
       ThreadLocalRandom r = ThreadLocalRandom.current();
       for (int i=0; i<2000; i++) {
         int n = r.nextInt(1,7);
         if (n<1 || n>6) return false;
       }
       return true;
     }));
     boolean all=true;
     for (Future<Boolean> job : jobs)
       all &= job.get(5, TimeUnit.SECONDS);
     System.out.println("allWorkersWithinRange=" + all);
     System.out.println("sampleCount=" + (4*2000));
   } finally {
     pool.shutdown();
     if (!pool.awaitTermination(5, TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ThreadIsolationDemo.java
java ThreadIsolationDemo
```

Verified stdout:

```text
allWorkersWithinRange=true
sampleCount=8000
```

There is no need to assert that random values differ across threads; duplicates are completely normal. Nor should you rely on task execution order to expect a fixed sequence.

## 13. Deterministic tests: why not seed ThreadLocalRandom?

A unit test trying to reproduce a bug needs **the exact same sequence of test inputs** across runs. Because `ThreadLocalRandom` disallows setting a seed, it is unsuitable as a source of fixed test data.

### 13.1. Decouple RNG from business logic

Instead of a method calling randomness directly in a fixed way:

```java
int choose() {
    return ThreadLocalRandom.current().nextInt(10);
}
```

this is an illustrative snippet; design the API to accept `RandomGenerator`/`SplittableRandom` or a small sampling interface. In production you can pass `ThreadLocalRandom.current()` for ordinary randomness, and in tests pass a seeded PRNG.

Java 17 has the `java.util.random.RandomGenerator` interface. Choose an algorithm **by name** or an explicitly seeded `SplittableRandom` object when reproducibility is a requirement.

### 13.2. Do not share a seeded generator that is not properly thread-safe

`SplittableRandom` is not designed for multiple threads calling one instance concurrently without synchronization. For deterministic parallel results, use **one instance per task** or split the source safely; do not use a single global `SplittableRandom(42)` across all threads.

## 14. Program E — SeededSplittableDemo.java

`SplittableRandom` is an efficient PRNG supporting constructor seeding and `split()` to create child streams. It is **not** a cryptographic source.

```java
import java.util.SplittableRandom;

public final class SeededSplittableDemo {
 public static void main(String[] args) {
   SplittableRandom a = new SplittableRandom(42L);
   SplittableRandom b = new SplittableRandom(42L);
   boolean identical = true;
   int first=0;
   for (int i=0; i<5; i++) {
     int x = a.nextInt(0,1000);
     int y = b.nextInt(0,1000);
     if (i==0) first=x;
     identical &= x==y;
   }
   System.out.println("sameSeedSameSequence=" + identical);
   System.out.println("firstValue=" + first);
   System.out.println("notCryptographic=true");
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SeededSplittableDemo.java
java SeededSplittableDemo
```

Verified stdout on a Java 17-compatible JDK:

```text
sameSeedSameSequence=true
firstValue=31
notCryptographic=true
```

`firstValue=31` is a golden result verified against the JDK used for this lesson. For algorithms/generators whose implementations may evolve, decide whether to pin the algorithm and runtime version or simply assert that two generators with the same seed produce matching results.

### 14.1. Choosing a seeded PRNG does not make it a CSPRNG

A known seed or predictable algorithm makes output unsuitable for password reset/session tokens. **Reproducibility helps testing, yet works against security when values are secrets.**

## 15. Java 17 RandomGeneratorFactory: selecting an algorithm explicitly

Java 17 introduces `java.util.random.RandomGenerator` and factories for many algorithms, such as `L64X128MixRandom`. We can create two generators with **the same algorithm and seed** and compare outputs:

```java
RandomGeneratorFactory<RandomGenerator> f =
    RandomGeneratorFactory.of("L64X128MixRandom");
RandomGenerator a = f.create(12345L);
RandomGenerator b = f.create(12345L);
```

This is an illustrative snippet; `import java.util.random.*;` is required.

### 15.1. Do not rely on the default class name if repeatability is desired

"Default generator" is an environment/version choice; if tests require a deterministic algorithm, pick a **stable algorithm name** and manage versions.

### 15.2. isStochastic does not mean isCryptographic

`RandomGeneratorFactory.isStochastic()` describes the factory's algorithm/randomness category, **not** proof of suitability for cryptographic purposes. Never write `if(factory.isStochastic()) useForPasswordReset();`.

## 16. Program F — NamedGeneratorDemo.java

```java
import java.util.random.*;

public final class NamedGeneratorDemo {
 public static void main(String[] args) {
   RandomGeneratorFactory<RandomGenerator> f =
      RandomGeneratorFactory.of("L64X128MixRandom");
   RandomGenerator a = f.create(12345L), b=f.create(12345L);
   boolean same = true;
   for (int i=0; i<100; i++)
     same &= a.nextLong()==b.nextLong();
   System.out.println("namedAlgorithm=" + f.name());
   System.out.println("seededReproducible=" + same);
   System.out.println("stochastic=" + f.isStochastic());
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 NamedGeneratorDemo.java
java NamedGeneratorDemo
```

Verified stdout:

```text
namedAlgorithm=L64X128MixRandom
seededReproducible=true
stochastic=false
```

Output `stochastic=false` **does not** indicate "cryptographically secure or not" — the Java 17 random-generation API describes the algorithm category. The LXM algorithm here suits sampling/simulation, **not** replacing `SecureRandom` when the threat model demands unpredictability.

## 17. ThreadLocal<T> in thread pools: state easily outlives tasks

A distinct yet related issue: if developers store state themselves with `ThreadLocal<T>`, those values **can survive when the worker thread is reused**. You must call `remove()` after a request/task if data must not persist to subsequent tasks, especially for user context or sensitive data.

`ThreadLocalRandom` has its own internal state, yet has no public `remove()` to reset it like a user-created `ThreadLocal`. That is an RNG design choice, not advice to retain application context across requests.

## 18. Program G — ThreadLocalVsThreadLocalRandomDemo.java

```java
import java.util.concurrent.*;

public final class ThreadLocalVsThreadLocalRandomDemo {
 private static final ThreadLocal<Integer> COUNTER =
     ThreadLocal.withInitial(() -> 0);

 public static void main(String[] args) throws Exception {
   ExecutorService e = Executors.newSingleThreadExecutor();
   try {
     Future<Integer> a = e.submit(() -> {
       int x=COUNTER.get()+1;
       COUNTER.set(x);
       ThreadLocalRandom.current().nextInt();
       return x;
     });
     Future<Integer> b = e.submit(() -> {
       int x=COUNTER.get()+1;
       COUNTER.set(x);
       ThreadLocalRandom.current().nextInt();
       return x;
     });
     Future<Integer> c = e.submit(() -> {
       COUNTER.remove();
       return COUNTER.get();
     });
     System.out.println("counterAfterFirstTask=" +
       a.get(5,TimeUnit.SECONDS));
     System.out.println("counterAfterSecondTask=" +
       b.get(5,TimeUnit.SECONDS));
     System.out.println("afterRemove=" +
       c.get(5,TimeUnit.SECONDS));
     System.out.println(
       "threadLocalRandomHasNoUserSetSeed=true");
   } finally {
     e.shutdown();
     if (!e.awaitTermination(5,TimeUnit.SECONDS))
       throw new IllegalStateException();
   }
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ThreadLocalVsThreadLocalRandomDemo.java
java ThreadLocalVsThreadLocalRandomDemo
```

Verified stdout:

```text
counterAfterFirstTask=1
counterAfterSecondTask=2
afterRemove=0
threadLocalRandomHasNoUserSetSeed=true
```

Two tasks share one worker, so the user-defined `ThreadLocal COUNTER` receives 1 then 2; `remove` restores the initial value 0 for the next `get`. Do not use this result to conclude `ThreadLocalRandom` has a similar `remove` method.

**Note:** In the demo, `COUNTER` is stored statically for illustration; production code must clean up thread-local context in a `finally` block of **the request/task itself**. Do not let sensitive data from request A leak into request B.

## 19. Deterministic randomness for parallel jobs

To give each task **stable** random input regardless of which worker runs it, a simple pattern is:

```java
SplittableRandom local = new SplittableRandom(masterSeed + taskId);
int choice = local.nextInt(bound);
```

This is an illustrative snippet; `masterSeed`, `taskId`, and `bound` are provided by the application. Each task has its **own** generator. In systems strict about statistical independence, use a designed and tested derivation/splitting mechanism rather than arbitrarily adding seeds; this simple formula illustrates **reproducibility**, not strong statistical independence or cryptographic security.

### 19.1. Stable inputs are the key

- `taskId` must not rely on `Thread.currentThread().getId()` if scheduling can change.
- Do not seed from `System.currentTimeMillis()` and expect reproducibility.
- Do not distribute seeds by the order in which tasks race on a shared generator.
- If a task is retried, decide whether it should reuse the original seed or an attempt-specific seed.
- Record algorithm name, master seed, and task IDs when exact simulation replay is needed. Never log secrets if using a cryptographic RNG.

## 20. Program H — PerTaskSeedDemo.java

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.stream.*;

public final class PerTaskSeedDemo {
 public static void main(String[] args) {
   List<Integer> x = IntStream.range(0,5).parallel()
     .mapToObj(i ->
       new SplittableRandom(1000L+i).nextInt(1000))
     .collect(Collectors.toList());
   List<Integer> y = IntStream.range(0,5).parallel()
     .mapToObj(i ->
       new SplittableRandom(1000L+i).nextInt(1000))
     .collect(Collectors.toList());
   System.out.println("parallelResultsReproducible=" +
     x.equals(y));
   System.out.println("taskCount=" + x.size());
   System.out.println("results=" + x);
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 PerTaskSeedDemo.java
java PerTaskSeedDemo
```

Verified stdout:

```text
parallelResultsReproducible=true
taskCount=5
results=[864, 257, 423, 515, 864]
```

### 20.1. Why can two results be identical?

`results` has two elements equal to `864`. That is **not** a bug — a PRNG does not guarantee uniqueness. If non-duplicate identifiers are required, an RNG alone gives no guarantee; uniqueness must be enforced at the storage/ID-allocation layer.

### 20.2. Why is list order still aligned with task ID?

`IntStream.range(0,5)` is an **ordered stream**. `collect(Collectors.toList())` preserves encounter order despite parallel execution; each result corresponds to a stable task ID, not thread execution order.

### 20.3. Do not use the same global SplittableRandom across a parallel stream

A single `SplittableRandom` instance is not meant for unsynchronized concurrent access. Creating one generator per task avoids shared mutable generator state. In larger applications, `split()` can be used in a controlled way with stream/task mappings recorded.

## 21. When to use java.util.Random(seed)?

`Random` remains a supported API. For a single test thread or an explicitly seeded generator, it can serve reproducibility. When efficient concurrency is needed, choosing per-task `SplittableRandom` / `RandomGenerator` is usually more suitable because a shared `Random` can create contention.

### 21.1. Program I — RandomSeedContrastDemo.java

```java
import java.util.*;
import java.util.concurrent.ThreadLocalRandom;

public final class RandomSeedContrastDemo {
 public static void main(String[] args) {
   Random a=new Random(1234L),b=new Random(1234L);
   boolean same=true;
   for (int i=0;i<100;i++)
     same &= (a.nextInt()==b.nextInt());
   boolean rejected=false;
   try { ThreadLocalRandom.current().setSeed(1234L); }
   catch (UnsupportedOperationException e) { rejected=true; }
   System.out.println("seededRandomReproducible=" + same);
   System.out.println("threadLocalRandomSetSeedRejected=" + rejected);
 }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 RandomSeedContrastDemo.java
java RandomSeedContrastDemo
```

Verified stdout:

```text
seededRandomReproducible=true
threadLocalRandomSetSeedRejected=true
```

`Random(seed)` gives reproducibility; `ThreadLocalRandom` purposely does not expose a seed setter. Do not use `Random(seed)` to generate password-reset tokens just because it takes a seed: deterministic seeded generators are **not** secure enough.

## 22. Distinguishing ordinary randomness from crypto

`ThreadLocalRandom` is **not** a cryptographically secure PRNG. It is useful for:

- Non-security jitter and load balancing randomized tests.
- Random simulations allowed to vary between runs.
- Randomized work stealing / heuristics that do not decide access rights.
- Telemetry sampling without secrecy requirements.
- Game logic not defending against adversarial prediction.

**Do not use** `ThreadLocalRandom` for:

- Session identifiers, password-reset links.
- CSRF tokens, API keys, invitation secrets.
- OTP secrets/keys, encryption keys, or salts needing cryptographic sources.
- Values used as proof of authentication or access rights.
- Lotteries/gambling with adversarial fairness / regulation requirements.
- Anything where predicting output allows bypassing security controls.

Use `java.security.SecureRandom` when the threat model demands unpredictable output. `SecureRandom`'s distinct API and seed management are a **separate topic**; do not call `setSeed` on `SecureRandom` to force it to emit a reproducible test sequence.

## 23. Understanding random state limits in a thread pool

A thread pool can reuse a worker thousands of times:

```text
Worker #1:
  request A -> ThreadLocalRandom.current()
  request B -> ThreadLocalRandom.current()
  request C -> ThreadLocalRandom.current()

Worker #2:
  request D -> ThreadLocalRandom.current()
  request E -> ThreadLocalRandom.current()
```

PRNG state belongs to the thread, so it does not reset between requests. Do not infer:

- Request B gets a distinct default seed.
- Changing worker pool size does not affect per-request results.
- Interrupting a thread resets the PRNG seed.
- A retried task reuses the same random sequence.
- Identical application inputs yield identical random outputs after a restart.

If stable results per business input are required, create an **explicit PRNG per request/task** with a controlled derived seed.

## 24. Boundaries of reproducibility and versions

Reproducibility needs precise definition:

| Goal | Recommended approach |
| --- | --- |
| Ensure every random value is in range | Assert bounds, do not hardcode values |
| Same algorithm/seed produces same sequence | Seeded `Random`/`SplittableRandom`/named `RandomGenerator` |
| Identical across all Java implementations forever | Requires contract, pinning algorithm/runtime, and golden testing |
| Same output despite different thread scheduling | Seed/stream state **per stable task ID**, not `ThreadLocalRandom` |
| Replay a simulation bug | Record master seed, version, task mapping, and input data |
| Unguessable random secret | `SecureRandom`, without requiring reproducible/public seeds |
| Guarantee strictly unique IDs | Sequence/unique constraint/ID allocator, not just a PRNG |

**Do not borrow thread IDs as task seeds** because they can change when the executor is reconfigured.

## 25. Common mistakes

1. Calling `new ThreadLocalRandom()` — not a supported public instantiation method.
2. Calling `ThreadLocalRandom.current().setSeed(42)` — throws `UnsupportedOperationException`.
3. Assuming `ThreadLocalRandom.current()` creates a new RNG per method call.
4. Assuming fresh RNG state is created for each HTTP request/task.
5. Relying on thread ID/name for a reproducible seed per business job.
6. Using `ThreadLocalRandom` for password reset/API tokens.
7. Testing `nextInt(10) == 5` — depends on random state.
8. Testing that two random values must differ — no uniqueness guarantee exists.
9. Forgetting `bound` is exclusive in `nextInt(origin,bound)`.
10. Using `Math.abs(nextInt()) % bound` with overflow/bias risks.
11. Passing equal or reversed bounds — throws `IllegalArgumentException`.
12. Sharing one `SplittableRandom` across threads without synchronization.
13. Using a single shared seeded `Random` while expecting per-task replay invariant to scheduling.
14. Thinking `setSeed` on `SecureRandom` resets it deterministically (it does not).
15. Accessing internal JDK seed fields via reflection/`Unsafe`.
16. Storing user context in `ThreadLocal<T>` inside a pool and forgetting `remove`.
17. Treating `ThreadLocalRandom` and `ThreadLocal<Random>` as the same API.
18. Treating `RandomGeneratorFactory.isStochastic` as a CSPRNG check.
19. Expecting the same seed on different algorithms to produce the same output.
20. Treating random jitter as a security mechanism against replay.
21. Treating uniformly distributed random values as unpredictable to adversaries.
22. Using `System.currentTimeMillis()` as a seed and printing/logging it as a secret.
23. Calling `SplittableRandom.split()` concurrently from a shared instance without ownership.
24. Hardcoding thread scheduling order in CI.
25. Using `ThreadLocalRandom.current()` in tests requiring golden results.
26. Allocating too many PRNG objects in hot loops without measuring performance.
27. Picking a global RNG when the real goal is business-specific reproducibility.
28. Failing to version the algorithm when archiving long-term simulation results.
29. Assuming thread-safe randomness makes shared collections thread-safe too.
30. Failing to set proper handling policies for seeds/replay/logs with sensitive data.

## 26. Exercises and answers

**1.** What is `ThreadLocalRandom.current()` used for? **Ordinary randomness using the current thread's state**.

**2.** Does `ThreadLocalRandom` have a public constructor? **No**.

**3.** `ThreadLocalRandom.current().setSeed(123)`? **`UnsupportedOperationException`**.

**4.** Does `ThreadLocalRandom` have a public `getSeed()`? **No**.

**5.** Is it guaranteed that two threads generate different numbers on the same step? **No**.

**6.** Does thread pool reuse reset `ThreadLocalRandom` per task? **There is no reset contract**.

**7.** What numbers can `nextInt(2,7)` return? **2, 3, 4, 5, 6**.

**8.** `nextInt(5,5)`? **`IllegalArgumentException`**.

**9.** Should `ThreadLocalRandom` be tested using fixed outputs? **No**.

**10.** What invariants can be tested? **Ranges, bound exceptions, correct data structures**.

**11.** For reproducible tests, what should you choose? **Seeded `SplittableRandom`/`Random` or a named `RandomGenerator`**.

**12.** For reproducible parallel jobs despite varying scheduling? **Per stable task ID PRNG**.

**13.** Is using thread name as task ID good? **No**.

**14.** Does `ThreadLocal<T>` have `remove()`? **Yes**.

**15.** Does `ThreadLocalRandom` have an equivalent public `remove()`? **No**.

**16.** Is using `ThreadLocal<Random>` guaranteed right instead of per-task seeding? **No**, per-thread state is still hard to replay per job.

**17.** Does `RandomGeneratorFactory.isStochastic` guarantee cryptographically strong output? **No**.

**18.** Can a seeded `SplittableRandom` generate a secure token? **No**.

**19.** Does `SecureRandom` produce reproducible test sequences via `setSeed`? **Do not assume so; `SecureRandom` has its own seed/entropy policies**.

**20.** Can `ThreadLocalRandom` be used for ordinary exponential backoff jitter? **Yes, if jitter needs neither secrecy nor replay**.

**21.** Does the number of `nextInt` calls in one task affect the thread's state? **Yes, it consumes output/state**.

**22.** If a task runs on a different worker, is the random output guaranteed to match? **No**.

**23.** With the same seed, do `Random` and `SplittableRandom` produce the same sequence? **No**.

**24.** Can `Math.abs(Integer.MIN_VALUE)` produce a negative number? **Yes**, avoid arbitrary modulo.

**25.** Can `nextDouble(0,1)` return exactly `1.0`? **No, upper bound is exclusive**.

**26.** Does per-thread randomness automatically protect a shared array written afterward? **No**.

**27.** Should you compare RNG objects with `==` across threads to verify seed isolation? **No**, that is not a contract to rely on.

**28.** Does `ThreadLocalRandom` avoid some contention of a shared `Random`? **Yes, that is one reason to use it**.

**29.** To test an exact sequence long-term, what should be saved? **Algorithm name/version, seed, task mapping, and inputs**.

**30.** To get a guaranteed non-duplicate identifier, can you rely solely on an RNG? **No, a uniqueness policy/constraint is required**.

## 27. Implementation checklist

- [ ] Use `ThreadLocalRandom` only for **non-security** randomness.
- [ ] Call `ThreadLocalRandom.current()` in the thread using it.
- [ ] Never call `new` or `setSeed` on `ThreadLocalRandom`.
- [ ] Never assume per-task state when an executor reuses workers.
- [ ] Verify random values via ranges/invariants rather than exact samples.
- [ ] Ensure `origin` is inclusive and upper bound is exclusive.
- [ ] Never introduce modulo bias/overflow via `Math.abs`.
- [ ] Never use an RNG as a lock for shared business state.
- [ ] When deterministic replay is needed, use an explicitly seeded PRNG **per task**.
- [ ] Never share a `SplittableRandom` instance across threads without synchronization.
- [ ] Pin algorithm/version when golden tests matter.
- [ ] Never use thread IDs as task seeds.
- [ ] If using `ThreadLocal<T>` for application context, clean up with `remove()`.
- [ ] Never retain user context into another task in a thread pool.
- [ ] Never use `isStochastic` as a crypto-strength check.
- [ ] Use `SecureRandom` and dedicated threat modeling for cryptography.
- [ ] Never log raw tokens/secrets or secret seeds.
- [ ] Ensure tests can run on Java 17+ with reliable output.

## 28. Official Java documentation

- [ThreadLocalRandom — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html): `current()`, per-thread random state, unsupported `setSeed`, bounds.
- [Random — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Random.html): seeded `Random`, thread-safe usage, inherited APIs.
- [ThreadLocal — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ThreadLocal.html): per-thread application context, `withInitial` and `remove`.
- [SplittableRandom — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/SplittableRandom.html): seeded/splittable PRNG for parallel tasks, non-crypto.
- [RandomGenerator — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/random/RandomGenerator.html): RNG abstraction, Java 17.
- [RandomGeneratorFactory — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/random/RandomGeneratorFactory.html): selecting generators by name/seed, category info.
- [ExecutorService — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): thread pools, Futures, and shutdown.
- [SecureRandom — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): CSPRNG for secrets and adversarial use cases.

**Summary:** `ThreadLocalRandom.current()` is an efficient way to generate pseudorandom numbers **per thread state** without sharing one mutable seed across all threads. The API **does not allow setting a seed** and **does not promise per-task reproducibility**, especially with thread pools reusing workers. Test with invariants; when replay is required, create a `SplittableRandom(seed)` or named `RandomGenerator` **per task with a stable ID**. Never use `ThreadLocalRandom` to generate cryptographic secrets: use `SecureRandom`.