# ThreadLocalRandom — Choosing Testing Strategies When the Seed Cannot Be Controlled

## 1. The problem: inability to reproduce the exact same random sequence

A Java system uses `ThreadLocalRandom.current().nextInt(100, 200)` to pick a bucket, split experimental traffic, generate jitter delays, or choose one option among valid outcomes. A test author wants to verify correctness, yet every run of the program produces different values. Trying to call `setSeed(123)` to lock the results throws `UnsupportedOperationException`.

This is **by-design behavior**, not a JDK bug. `java.util.concurrent.ThreadLocalRandom` is a pseudorandom generator **bound to the current thread**, initialized with an internal seed, and **does not support resetting its seed via public API**. Its main goal is reducing contention when multiple threads need independent random numbers, not providing an easily replayable number stream for unit tests.

Therefore the practical question is not "how do we force `ThreadLocalRandom` to take a seed at all costs?", but rather:

- What in the business logic **actually needs verification**?
- Can we verify the **result contract** without knowing a specific number ahead of time?
- Should we **decouple the random source from logic** so unit tests control each branch?
- When should another seed-supporting PRNG be used to reproduce a bug?
- Which probabilistic checks easily become **flaky tests**, and how should they be isolated?

**Upfront conclusion:** With `ThreadLocalRandom`, test using **invariants, valid properties, and logic branches controlled via dependency injection**, rather than asserting a sequence through an unsupported seed. When reproducing an exact sequence is genuinely needed, use a generator with **a controllable seed and deterministic algorithm**, such as `java.util.Random(seed)` or `SplittableRandom(seed)`, or via the `RandomGenerator` interface in Java 17+.

`ThreadLocalRandom` has existed since **Java 7** and remains a standard API in modern Java. `SplittableRandom` came in Java 8, and `RandomGenerator` in Java 17. Examples run on Java 17; no deprecated APIs or private/internal JDK tampering techniques are used.

## 2. Understanding ThreadLocalRandom's mechanism accurately

`ThreadLocalRandom` is a subclass extending `java.util.Random` and designed to be used from the current thread:

```java
int selected = java.util.concurrent.ThreadLocalRandom
        .current().nextInt(10, 20);
```

In this snippet, `selected` belongs to **[10,20)**: including 10, **excluding** 20. Each call can return a different value; when rerunning a test, do not assume the sequence of values matches the previous run.

### 2.1. Why can't setSeed be called?

The following **compiles** yet **throws at runtime**:

```java
import java.util.concurrent.ThreadLocalRandom;

ThreadLocalRandom.current().setSeed(2026L);
```

`setSeed(long)` in `ThreadLocalRandom` always throws `UnsupportedOperationException`. This is a guarantee of the Java SE 17 Javadoc and modern JDKs, not a feature temporarily disabled by test configuration.

Some developers notice `ThreadLocalRandom` extends `Random` and assume all `Random` APIs share identical semantics. This is a classic example of **an override altering seed manipulation**: the signature remains present, while changing the seed is rejected.

### 2.2. Thread-local does not mean "per request" or "per task"

`ThreadLocalRandom.current()` uses the generator tied to **the currently running thread**, rather than creating fresh state per HTTP request, `Runnable`, or `CompletableFuture`.

In a thread pool:

- Multiple tasks running sequentially on **the same worker thread** may share that thread's RNG state.
- A single logical request hopping across threads may invoke `current()` from different threads.
- Scheduling order affects random consumption order and observed outputs.
- Do not rely on output ordering across workers to assert correctness.

Recommended call pattern:

```java
int value = ThreadLocalRandom.current().nextInt(100);
```

**Do not obtain a `ThreadLocalRandom` on worker A and pass its reference to worker B for shared use.** The Javadoc explicitly specifies instance methods should only be called by the current thread; call `current()` directly on the worker needing it.

### 2.3. This is not a security randomness source

`ThreadLocalRandom` is a **non-cryptographic pseudorandom generator**. Do not use it to generate session tokens, one-time passwords, reset tokens, or secrets that must resist guessing.

When security is required, use `java.security.SecureRandom`, and test verifiable security properties rather than assuming secret outputs must match a fixed sequence.

**Setting the `java.util.secureRandomSeed` property does not make `ThreadLocalRandom` manually seedable**, nor does it make it suitable for secret generation.

## 3. Choose tests by layer, rather than pinning random numbers

| Testing layer | What needs proving | Appropriate approach |
| --- | --- | --- |
| Pure computation unit test | Correct branching, mapping, invalid input handling | Inject a fake supplier returning preselected values |
| RNG-dependent logic unit test | Proper RNG consumption steps and outputs | Inject `RandomGenerator` or `IntSupplier` |
| `ThreadLocalRandom` contract check | Ranges, exclusive upper bound, exceptions | Property/invariant tests over many real samples |
| Integration/concurrency | Every worker draws numbers in valid bounds | Each thread calls `ThreadLocalRandom.current()` itself |
| Bug-repro regression | Replay the exact past sequence | `new Random(seed)` or named-algorithm generator |
| Statistical test | Suspected bias, distribution model | Dedicated statistical suite with designed sample count and threshold |
| Security test | Unpredictability of secrets | `SecureRandom`, threat model / crypto controls review |

**No single assertion fits all layers.** Tests relying solely on real random outputs to verify complex logic are hard to reproduce on failure and may miss rare branches.

### 3.1. Three priority strategies

1. **Checking invariants**: for `nextInt(origin,bound)`, assert `origin <= value && value < bound` on every draw; also test invalid arguments.
2. **Controlling dependencies** (*dependency injection*): decouple decision logic from direct RNG calls, injecting a number source returning specific values to exercise each branch.
3. **Seeded generators for reproducible tests**: use `Random(seed)`, `SplittableRandom(seed)`, or a specific `RandomGenerator`, keeping call order identical; log both algorithm and seed when debugging.

Apply all three: isolate business logic for determinism while keeping a small check verifying the production adapter using `ThreadLocalRandom` obeys the API contract.

## 4. Invariant testing: verify what is guaranteed true

Given:

```java
int value = ThreadLocalRandom.current().nextInt(-5, 8);
```

The output contract is `-5 <= value < 8`, not `value == 3` or any specific number.

Verification example:

```java
for (int i = 0; i < 10_000; i++) {
    int value = ThreadLocalRandom.current().nextInt(-5, 8);
    if (value < -5 || value >= 8) {
        throw new AssertionError("Out of range");
    }
}
```

This snippet can sit inside a Java method; it does not print an unpredictable random sequence. If all calls are valid, the loop finishes.

### 4.1. Checking [origin, bound) bounds

| API | Valid range | Notes |
| --- | --- | --- |
| `nextInt(bound)` | `0 <= x < bound` | `bound > 0` |
| `nextInt(origin,bound)` | `origin <= x < bound` | `origin < bound` |
| `nextLong(bound)` | `0 <= x < bound` | `bound > 0` |
| `nextLong(origin,bound)` | `origin <= x < bound` | `origin < bound` |
| `nextDouble()` | `0.0 <= x < 1.0` | Do not expect 0 always appears |
| `nextDouble(origin,bound)` | `origin <= x < bound` | Arguments must be valid per contract |

**Half-open** intervals are easy to misread. In `nextInt(1,7)`, values can be `1,2,3,4,5,6` — **never 7**.

If business rules need integer values **inclusive of the upper bound**, determine arguments properly and guard against overflow rather than blindly adding 1 when the upper bound might be `Integer.MAX_VALUE`.

### 4.2. Testing invalid arguments

`nextInt(0)` has no valid integers in `[0,0)`; `nextInt(5,5)` and `nextInt(10,2)` likewise have no valid range.

```java
boolean rejected = false;
try {
    ThreadLocalRandom.current().nextInt(5, 5);
} catch (IllegalArgumentException expected) {
    rejected = true;
}
if (!rejected) {
    throw new AssertionError("Expected invalid range");
}
```

This test is **deterministic**: independent of seed or scheduling. It verifies the API's preconditions without requiring probability measurements.

### 4.3. Testing special types

With `double` arguments, watch out for `NaN`, infinity, invalid ranges, and floating-point rounding rules. For application models needing real ranges, **validate business input data** and test API exceptions per the JDK Javadoc in use. Never use a random `double` to test exact equality against a decimal string representation.

### 4.4. Should you assert every value has appeared?

**Never put in ordinary unit tests** an assertion like "after 100 calls, all ten digits must appear." There is a tiny yet **non-zero** probability that a rare outcome omits a value; that makes a flaky test.

Similarly, never assert that two consecutive `nextInt` calls must differ. Drawing the same number twice is valid RNG behavior; "random numbers" does not mean "no duplicates."

## 5. Decoupling the random source with IntSupplier

Suppose a service assigns an experiment group based on a number from `0` to `9`: numbers below 3 go to `EARLY`, the rest to `NORMAL`.

Hard-to-test code:

```java
String bucket() {
    int number = ThreadLocalRandom.current().nextInt(0, 10);
    return number < 3 ? "EARLY" : "NORMAL";
}
```

This is an illustrative method inside a class. Nothing guarantees a test will draw below 3 on the desired call. A test calling it 100 times expecting to see both branches can suddenly fail if the RNG emits a rare streak.

**Better design: inject a number source**:

```java
import java.util.Objects;
import java.util.function.IntSupplier;

final class BucketService {
    private final IntSupplier draw;

    BucketService(IntSupplier draw) {
        this.draw = Objects.requireNonNull(draw);
    }

    String bucket() {
        int value = draw.getAsInt();
        if (value < 0 || value >= 10) {
            throw new IllegalArgumentException("out of [0, 10)");
        }
        return value < 3 ? "EARLY" : "NORMAL";
    }
}
```

This is an illustrative class that compiles when placed in an appropriate Java file.

In production:

```java
BucketService service = new BucketService(
        () -> ThreadLocalRandom.current().nextInt(0, 10));
String currentBucket = service.bucket();
```

In unit tests:

```java
BucketService early = new BucketService(() -> 2);
BucketService normal = new BucketService(() -> 9);

if (!"EARLY".equals(early.bucket())) {
    throw new AssertionError("Early branch");
}
if (!"NORMAL".equals(normal.bucket())) {
    throw new AssertionError("Normal branch");
}
```

### 5.1. Why is this a better approach?

- Tests **reliably** traverse every desired branch.
- Does not touch internal state or seeds of `ThreadLocalRandom`.
- Easily tests boundaries `0`, `2`, `3`, `9`, and invalid case `10`.
- Error messages and test outcomes remain stable.
- Production still calls `ThreadLocalRandom.current()` **on the actual calling thread**, via the supplier lambda.
- The exact same logic can be tested under multiple data sources.

**Decoupling randomness from business logic** is usually far more valuable than any seed trick.

### 5.2. Place validation responsibility in the right spot

If `BucketService` accepts an arbitrary external `IntSupplier`, it should check that the returned value is within the valid range. Do not trust fake test suppliers to always return valid values and accidentally omit production validation.

Conversely, if an RNG adapter guarantees the range and the domain layer rejects out-of-range numbers, you can define a stronger wrapper like `BucketIndex` and enforce the invariant in its constructor. What matters is testing the contract independently of random draws.

### 5.3. Do not use a fake with unsynchronized shared state

A fake supplier:

```java
int[] values = {2, 9};
int[] index = {0};
IntSupplier fake = () -> values[index[0]++];
```

This is an illustrative snippet: it holds mutable state in arrays and is **unsafe if multiple threads use it concurrently**. In sequential unit tests, such a fake can be fine; in concurrency tests, use per-thread state or proper synchronization.

If call ordering must be verified, build a fake with an explicit sequence, call-count assertions, and an exhaustion policy. Never assume a stateful fake is thread-safe simply because it is passed as an `IntSupplier`.

## 6. Using RandomGenerator to swap RNG backends when needed

In **Java 17+**, the `java.util.random.RandomGenerator` interface provides common `nextInt`, `nextLong`, and `nextDouble` methods. Many current RNG sources implement this interface, including `Random` and `ThreadLocalRandom`.

Design:

```java
import java.util.Objects;
import java.util.random.RandomGenerator;

final class Picker {
    private final RandomGenerator random;

    Picker(RandomGenerator random) {
        this.random = Objects.requireNonNull(random);
    }

    int choose() {
        return random.nextInt(100, 200);
    }
}
```

In production, rather than caching a `ThreadLocalRandom` instance from another thread, instantiate `Picker` in an appropriate scope or use an `IntSupplier` obtaining `current()` when needed. **Do not share a `ThreadLocalRandom` object across workers** just because it implements `RandomGenerator`.

In deterministic tests:

```java
import java.util.SplittableRandom;

Picker first = new Picker(new SplittableRandom(2026L));
Picker second = new Picker(new SplittableRandom(2026L));

for (int i = 0; i < 100; i++) {
    if (first.choose() != second.choose()) {
        throw new AssertionError("Same seed, same sequence expected");
    }
}
```

Two instances with **the same algorithm and seed**, invoked **in the same order**, produce the same results in the tested environment. The test need not hardcode specific numeric literals.

### 6.1. If strong replayability across JDKs is required

Traditional `java.util.Random` specifies a standard algorithm in its Javadoc guaranteeing reproducibility for the same seed and call sequence across compatible Java implementations. Hence it can fit tests needing long-term stable results, even if it is not always the strongest performer or statistical choice.

`SplittableRandom` is a seeded generator useful for internal tests; for extremely strict cross-environment/JDK regression needs, record the **algorithm name, version, and value-consumption pattern**, rather than recording only "seed = 2026" and forgetting the algorithm.

With Java 17, `RandomGeneratorFactory` lets you pick specific algorithms when required. Avoid picking an arbitrary "default" algorithm and expecting an invariant golden sequence across all JVMs or upgrades.

### 6.2. Do not silently swap the production random source

If a system uses `ThreadLocalRandom`, switching production wholesale to a shared `new Random(123)` instance merely to make tests easier can alter contention, performance, and distribution across workers.

Prefer **injecting the source only at the controllable seam**. Tests use a seeded generator, while production uses a lambda calling `ThreadLocalRandom.current()` or gives each worker its own suitable RNG.

### 6.3. Why not extract seeds via reflection or private fields?

Relying on `Unsafe`, reflection into internal packages, static `Thread` state, or unpublicized implementation details can fail due to module encapsulation, JDK changes, contention with other threads, and poor portability.

This direction is **not recommended**. Reproducibility needs should be designed into the business API rather than tampering with PRNG internals.

## 7. Avoiding flaky unit tests: properties first, exact sequences second

Distinguish:

**Stable test:**

```java
int x = ThreadLocalRandom.current().nextInt(1, 4);
if (x < 1 || x >= 4) {
    throw new AssertionError("Invalid range");
}
```

**Unstable test:**

```java
int x = ThreadLocalRandom.current().nextInt(1, 4);
if (x != 3) {
    throw new AssertionError("Expected a lucky random number");
}
```

Because `x` can be 1, 2, or 3, the second check has a high failure rate even when the library works correctly.

### 7.1. Safe assertions

- Every value lies within the valid range.
- Invalid inputs are rejected as documented.
- Business logic returns the right result **when the injected supplier** provides boundary values.
- Never produces `null` when the API returns primitives.
- Consistency of post-processing transforms, e.g., ensuring modulo or mapping does not break invariants; even better, use the bounded API directly instead of bias-prone modulo.
- In concurrency tests, each worker calls `current()` itself and never shares mutable test state carelessly.
- Independent operations do not treat internal seeds as an output contract.

### 7.2. Assertions to avoid

- "After 50 random draws, all values must have appeared."
- "Two consecutive draws must be different."
- "All workers must produce completely distinct sequences."
- "Exact 50/50 split after 20 samples."
- "`ThreadLocalRandom` sequence must match the developer's machine."
- "Every test run must print a different ID."
- "Tomorrow's IDs will definitely never collide with today's."

Pseudorandom numbers can collide; **do not use an RNG as a guaranteed-unique ID generator**. If uniqueness is mandatory, add duplicate checks and dedicated allocation/transaction mechanisms.

### 7.3. Strategy selection table

| Scenario | Testing approach |
| --- | --- |
| Pick 1 of N buckets | Inject supplier for each boundary value, assert mapping |
| Choose delay jitter | Assert delay in range; inject numbers to test boundaries |
| Thread pool splitting tasks | Each worker calls `current()`, assert invariants/concurrency |
| Need to reproduce a bug | Replay using seed on `Random`/`SplittableRandom` via abstraction |
| API using bounded `int` | Test origin inclusive, bound exclusive, invalid ranges |
| Code generating random tokens | Switch to `SecureRandom`; test encoding/length/policy, never log raw tokens |
| Check uniformity | Dedicated statistical test with designed significance level and sample size |
| Test business retry logic | Inject deterministic sequence to traverse success/fail/timeout branches |

## 8. Checking distribution: should you use statistical tests?

`ThreadLocalRandom.nextInt(bound)` aims for a nearly uniform distribution over the valid range. Yet a finite sample **always exhibits random fluctuation**. A naive test like:

```java
int n = 1_000;
int[] frequency = new int[10];
for (int i = 0; i < n; i++) {
    frequency[ThreadLocalRandom.current().nextInt(10)]++;
}
for (int count : frequency) {
    if (count != 100) {
        throw new AssertionError("Not exactly uniform");
    }
}
```

**This is an intentional anti-pattern**. Most runs will not have every bucket at exactly 100. This test checks something never promised.

A proper statistical test should define:

1. Clear null and alternative hypotheses.
2. Bucket count and sample size sufficient for meaningful power.
3. Significance level `alpha` and false-positive rate.
4. Test independence or adjustments if run thousands of times continuously.
5. Effects of shared test environments, rounding, sampling, and parallelism.
6. Repeatable/debuggable criteria; log aggregate counts and parameters, **without promising a production random run will reproduce**.

**Do not place a statistical test with a small false-positive probability in a mandatory CI gate without flaky-test governance.** Seed-injected and invariant tests can run continuously; statistical suites should be separated.

### 8.1. Chi-square is not cryptographic proof

Even if a histogram check passes, a generator **does not become cryptographically secure**. Token security depends on state predictability and entropy, not merely bucket frequencies.

### 8.2. High test cost does not equal strong testing

Looping a million times checking the same invariant increases coverage over real values, yet **does not prove the algorithm can never fail**. Keep unit suites fast, add property-based/soak tests where needed, and focus the strongest assertions on **controlled logic**.

## 9. Concurrency testing without controlling execution schedules

One benefit of `ThreadLocalRandom` is that each worker uses thread-associated random state. When running on an `ExecutorService`, code should call `ThreadLocalRandom.current()` **inside each worker's lambda**:

```java
var pool = java.util.concurrent.Executors.newFixedThreadPool(4);
try {
    var future = pool.submit(() -> {
        int value = ThreadLocalRandom.current().nextInt(0, 100);
        return value >= 0 && value < 100;
    });
    if (!future.get()) throw new AssertionError("Invalid value");
} finally {
    pool.shutdownNow();
}
```

This illustrative snippet sits inside a method with `throws Exception` and properly imports `ThreadLocalRandom`. In real systems, call `awaitTermination` per your shutdown policy.

**Avoid:**

```java
ThreadLocalRandom random = ThreadLocalRandom.current();
pool.submit(() -> random.nextInt(100)); // Not recommended: obtained on another thread.
```

The Javadoc specifies instance methods should only be called by the current thread. Obtain `current()` inside the worker lambda instead of capturing the main thread's instance.

### 9.1. Tests need not predict worker identity

Thread pools can reuse workers. A task running on `worker-1` last time **does not mean** it will run on `worker-1` next time. Do not assert thread names, implicit seeds, or output ordering in results.

### 9.2. Avoid double-random inside an assertion

A subtle yet dangerous bug:

```java
if (ThreadLocalRandom.current().nextInt(10) !=
        ThreadLocalRandom.current().nextInt(10)) {
    // These are two distinct draws, not the same value.
}
```

If validation is needed, **store the result once** and assert on that variable. Tests must not covertly consume extra draws to "compare against itself," which alters PRNG state and complicates debugging.

## 10. Complete, executed Java 17+ program

The file **`ThreadLocalRandomTestingDemo.java`** below illustrates the testing layers:

1. Call `setSeed(42)` and catch `UnsupportedOperationException` per contract.
2. Draw 50,000 values from `nextInt(-5,8)` and verify **every** value lies in range.
3. Use `nextInt(4,4)` to verify `IllegalArgumentException`.
4. Deterministically unit-test `EARLY` and `NORMAL` branches via fake `IntSupplier`; test a supplier returning 10 to verify validation.
5. Two `SplittableRandom(2026L)` instances with identical call order yield 500 matching results.
6. Two `Random(7)` instances with identical call order yield 500 matching results.
7. A 4-worker pool; each worker calls `ThreadLocalRandom.current()` itself 20,000 times and checks ranges; no RNG shared across threads.
8. Shut down/await the pool and print stable status lines.

There are no assertions on **specific random values**, duplicate counts, or histograms. Thus output can be verified accurately without depending on internal seeds.

### 10.1. Full source code

```java
import java.util.Objects;
import java.util.Random;
import java.util.SplittableRandom;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.IntSupplier;
import java.util.random.RandomGenerator;

public final class ThreadLocalRandomTestingDemo {
    private static void check(boolean ok, String why) {
        if (!ok) throw new AssertionError(why);
    }

    static final class BucketService {
        private final IntSupplier draw;

        BucketService(IntSupplier draw) {
            this.draw = Objects.requireNonNull(draw);
        }

        String bucket() {
            int value = draw.getAsInt();
            if (value < 0 || value >= 10) {
                throw new IllegalArgumentException("out of [0, 10)");
            }
            return value < 3 ? "EARLY" : "NORMAL";
        }
    }

    static final class Picker {
        private final RandomGenerator random;

        Picker(RandomGenerator random) {
            this.random = Objects.requireNonNull(random);
        }

        int choose() {
            return random.nextInt(100, 200);
        }
    }

    public static void main(String[] args) throws Exception {
        boolean seedRejected = false;
        try {
            ThreadLocalRandom.current().setSeed(42);
        } catch (UnsupportedOperationException expected) {
            seedRejected = true;
        }
        check(seedRejected, "ThreadLocalRandom seed should be unavailable");
        System.out.println("ThreadLocalRandom.setSeed rejected = true");

        for (int i = 0; i < 50_000; i++) {
            int value = ThreadLocalRandom.current().nextInt(-5, 8);
            check(value >= -5 && value < 8, "bound invariant");
        }
        System.out.println("range invariant without fixed seed = PASS");

        boolean invalidBoundRejected = false;
        try {
            ThreadLocalRandom.current().nextInt(4, 4);
        } catch (IllegalArgumentException expected) {
            invalidBoundRejected = true;
        }
        check(invalidBoundRejected, "equal bounds should fail");
        System.out.println("invalid bounds rejected = true");

        BucketService fixedLow = new BucketService(() -> 2);
        BucketService fixedHigh = new BucketService(() -> 9);
        check("EARLY".equals(fixedLow.bucket()), "low branch");
        check("NORMAL".equals(fixedHigh.bucket()), "high branch");
        boolean rejectedStub = false;
        try {
            new BucketService(() -> 10).bucket();
        } catch (IllegalArgumentException expected) {
            rejectedStub = true;
        }
        check(rejectedStub, "invalid stub should fail");
        System.out.println("stubbed branches and validation = PASS");

        Picker a = new Picker(new SplittableRandom(2026L));
        Picker b = new Picker(new SplittableRandom(2026L));
        for (int i = 0; i < 500; i++) {
            check(a.choose() == b.choose(), "same seed, same call order");
        }
        Random specA = new Random(7);
        Random specB = new Random(7);
        for (int i = 0; i < 500; i++) {
            check(specA.nextInt(1_000) == specB.nextInt(1_000),
                    "seeded Random sequence");
        }
        System.out.println("seeded alternatives repeat = PASS");

        ExecutorService workers = Executors.newFixedThreadPool(4);
        try {
            @SuppressWarnings("unchecked")
            Future<Boolean>[] results = (Future<Boolean>[]) new Future<?>[4];
            for (int i = 0; i < results.length; i++) {
                results[i] = workers.submit(() -> {
                    for (int step = 0; step < 20_000; step++) {
                        int value = ThreadLocalRandom.current().nextInt(0, 100);
                        if (value < 0 || value >= 100) return false;
                    }
                    return true;
                });
            }
            for (Future<Boolean> result : results) {
                check(result.get(5, TimeUnit.SECONDS),
                        "concurrent range failed");
            }
        } finally {
            workers.shutdownNow();
            check(workers.awaitTermination(5, TimeUnit.SECONDS),
                    "pool termination failed");
        }
        System.out.println("concurrent worker ranges = PASS");
        System.out.println("checks = PASS");
    }
}
```

### 10.2. Compile and run with Java 17

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 ThreadLocalRandomTestingDemo.java
java ThreadLocalRandomTestingDemo
```

Compiled and run directly on JDK 17, **exact seven-line stdout**:

```text
ThreadLocalRandom.setSeed rejected = true
range invariant without fixed seed = PASS
invalid bounds rejected = true
stubbed branches and validation = PASS
seeded alternatives repeat = PASS
concurrent worker ranges = PASS
checks = PASS
```

The printed lines represent verified conditions. The program intentionally **prints no random values** because that sequence varies across runs and is not a reliable expected output.

### 10.3. Why is there no expected sequence for ThreadLocalRandom?

Because the API **provides no public way to set a seed** and each worker holds internal state. Even if you observe `21,14,37,...` on one run, that does not become a guarantee for future runs. Tests must anchor on contracts like ranges, exceptions, and stubbed logic.

### 10.4. Why test two seeded generators by comparing them against each other?

Two generators of the same kind, with the same seed and same call count/order, yield matching sequences in a controlled test environment. This verifies **reproducibility of the chosen dependency**, rather than testing `ThreadLocalRandom` values.

If a golden sequence must remain stable for years, choose an algorithm with explicit guarantees and record the specific version; traditional `Random` has a standardized algorithmic contract as noted.

### 10.5. Why not assert random values always differ across threads?

Two threads can completely validly draw the same number. Concurrency tests should verify ranges and absence of exceptions/data races from **correct API usage**, not assert non-collision.

### 10.6. Why use Future.get?

`Future.get(5,TimeUnit.SECONDS)` collects results and propagates worker errors, letting `main` detect failed assertions. Tests must not just submit tasks and print `"PASS"` while workers might still be incomplete.

If a CI machine is overloaded, timeouts may fail even when logic is sound; investigate resource capacity rather than hiding it by swallowing exceptions.

## 11. Designing tests for real-world programs

### 11.1. A/B assignment example

Suppose a user is assigned to bucket A with roughly 10% probability:

```java
String assign(IntSupplier draw) {
    int n = draw.getAsInt();
    if (n < 0 || n >= 100) {
        throw new IllegalArgumentException("invalid bucket");
    }
    return n < 10 ? "A" : "B";
}
```

This is an illustrative method. Unit tests should inject:

- `() -> 0`: A, lower boundary.
- `() -> 9`: A, upper edge.
- `() -> 10`: B, lower edge.
- `() -> 99`: B, valid upper boundary.
- `() -> -1` and `() -> 100`: validation failures.

**There is no need** to loop 1,000 times with real randomness hoping to hit `9` and `10`.

If bucket assignment needs to be **consistent for the same user** across requests, `ThreadLocalRandom` may be the **wrong business model**: consider stable hashing with salt/versioning or persistent group storage, rather than an RNG generating a fresh bucket every time.

### 11.2. Jitter and backoff

A jitter calculator might look like:

```java
long addJitter(long baseMillis, java.util.function.LongSupplier jitter) {
    long delta = jitter.getAsLong();
    if (delta < 0 || delta > 100) {
        throw new IllegalArgumentException("invalid jitter");
    }
    return Math.addExact(baseMillis, delta);
}
```

This is an illustrative method using `Math.addExact` to avoid silent overflow. Test deterministically at `delta=0`, `delta=100`, `delta=101`, or `baseMillis` near `Long.MAX_VALUE`. The production supplier can call `ThreadLocalRandom.current().nextLong(0,101)` for **[0,101)**; keep the exclusive upper bound in mind.

If jitter in `[0,100]` ms is desired without hard SLAs, adding up to 100 ms is fine. For strict retry/backoff, calculations need an overall deadline, retry count limits, and cancellation policy — not just a random number.

### 11.3. Random choices in business rules

When logic depends on multiple draws, extract those draws behind a clear abstraction testable with a fixed sequence. For example, a fake `IntSupplier` returning `2`, `9`, `3` sequentially for three decisions; unit tests verify the exact call sequence and outcome.

Avoid calling `ThreadLocalRandom.current()` deep inside multiple private methods if business tests need to control the whole flow: constructor or method-parameter injection lets tests run without reflection.

### 11.4. Testing correctness across multiple threads

In a thread pool, each worker calls `current()` right where needed. Tests should collect results via `Future`/structured coordination with appropriate timeouts, shut down the pool, and check that all returned values lie within domain bounds.

If tasks also mutate a shared map/list, test the thread-safety of the **map/list** separately. `ThreadLocalRandom` does not make other objects safe automatically.

## 12. Common mistakes

| Mistake | Why it is wrong | Right approach |
| --- | --- | --- |
| `ThreadLocalRandom.current().setSeed(123)` | Throws `UnsupportedOperationException` | Use a seedable generator for tests |
| Asserting a specific random number | Internal seed cannot be controlled | Verify invariants / inject fakes |
| Capturing `ThreadLocalRandom` in `main` and sharing across workers | Instance should only be used by current thread | Call `current()` inside each worker |
| Assuming thread-local equals request-local | Pool threads are reused | Do not rely on request/seed mapping |
| Asserting two consecutive draws must differ | Random duplicates are valid | Test ranges and mapping |
| Asserting workers must produce unique values | No uniqueness guarantee | Use controlled mechanisms for unique IDs |
| Expecting exact 50/50 split over 20 samples | Random samples fluctuate | Use dedicated statistical tests |
| Calling random multiple times in one assertion | Consumes different states | Store one output and check it |
| Using `Math.abs(nextInt())%N` | Can overflow at `MIN_VALUE` and introduce bias | `nextInt(bound)` |
| Using modulo to pick buckets | Can cause bias | Use the bounded API |
| Using real randomness to test rare branches | Tests may miss the branch | Inject fakes with boundary values |
| Replacing production with `Random(42)` everywhere | Changes output predictability and contention | Separate test/production dependencies |
| Believing all PRNGs share identical seed outputs | Different algorithms yield different outputs | Record both algorithm and seed |
| Using reflection to read TLR state | Not a supported API | Do not tamper with internal implementation |
| Enabling `secureRandomSeed` property to control seeds | Property differs from `setSeed` API | Use a seedable alternative |
| Using TLR for OTP/secrets | Not cryptographically secure | `SecureRandom` |
| Using small histograms as a CI gate | False positives / flakiness | Separate statistical tests |
| Benchmarking throughput with random sampling without controlling seeds | Introduces benchmark noise | Fix workload/test data |
| Testing workers by just submitting and printing PASS | Doesn't confirm completion/errors | `Future.get` and timeouts |
| Using `sleep` to guess worker ordering | Scheduler is non-deterministic | Use latches/barriers when needed |
| Treating seeded unit tests as real TLR tests | That tests business logic with a different dependency | Add invariant integration tests with TLR |
| Using RNG to stabilize user buckets across requests | Results change every time | Stable hash/versioned mapping |
| Hardcoding "Java 7 is latest" | Many modern APIs arrived in later JDKs | Note clearly that `RandomGenerator` is Java 17+ |

## 13. Self-study exercises with answers

### Exercise 1 — setSeed

Does `ThreadLocalRandom.current().setSeed(7)` make the sequence repeatable?

**Answer:** No. `setSeed` throws `UnsupportedOperationException` by contract.

### Exercise 2 — Range check

What is a reliable assertion for `nextInt(10,20)`?

**Answer:** `value >= 10 && value < 20`. Do not assert `value == 15`.

### Exercise 3 — Upper bound

Can `nextInt(0,10)` return 10?

**Answer:** No. Upper bound is exclusive; valid values are `0..9`.

### Exercise 4 — Invalid range

What error occurs on `nextInt(3,3)`?

**Answer:** `IllegalArgumentException`; no numbers exist in an empty range.

### Exercise 5 — Rare branch

An application has a branch entered only when random equals 0 in `[0,1000)`. What should a unit test do?

**Answer:** Inject a supplier returning 0 for that branch, plus test boundary values and the production adapter.

### Exercise 6 — Repeatability

Can calling `new Random(42)` twice with the same call order yield the same sequence?

**Answer:** Yes. `Random` defines a standard algorithm so instances with the same seed and call pattern emit identical output.

### Exercise 7 — SplittableRandom

What is the purpose of two `SplittableRandom(42)` instances in a unit test?

**Answer:** To provide a seedable number source reproducing a sequence under matching algorithm and call order; not to call `setSeed` on TLR.

### Exercise 8 — Thread pool

Should you store `static final ThreadLocalRandom RANDOM = ThreadLocalRandom.current()` in `main` and use it across all workers?

**Answer:** No. Call `current()` inside each thread to comply with the contract.

### Exercise 9 — Security

Can `ThreadLocalRandom` be used to generate reset tokens?

**Answer:** No. Use `SecureRandom` and an appropriate cryptographic/authentication protocol.

### Exercise 10 — Uniqueness test

If two consecutive `nextInt(100)` values are equal, is that a bug?

**Answer:** No. Collisions are valid outcomes in random sampling.

### Exercise 11 — Statistical test

Why not assert each bucket gets exactly 100 hits out of 1000 samples?

**Answer:** Misunderstands finite distributions; frequencies fluctuate. Use a statistical test with a significance level if bias genuinely needs checking.

### Exercise 12 — Fake supplier

What should `new BucketService(() -> 9).bucket()` return?

**Answer:** `NORMAL`, deterministically, with no real randomness needed.

### Exercise 13 — Faulty supplier

Should `new BucketService(() -> 10).bucket()` be accepted?

**Answer:** No. 10 is outside `[0,10)`, rejected with `IllegalArgumentException`.

### Exercise 14 — Same seed, different algorithms

Must two generators with different algorithms yet the same seed 2026 produce identical output?

**Answer:** No. A seed only has meaning within a specific algorithm/implementation.

### Exercise 15 — Concurrency testing

Across four independent workers, what should be asserted for `nextInt(0,100)`?

**Answer:** Every value lies in `[0,100)`, and all futures complete without errors. Do not assert outputs differ across workers.

### Exercise 16 — Business mapping

Bucket A is selected if `n < 10` over `[0,100)`. Which boundaries should be tested?

**Answer:** `0`, `9` map to A; `10`, `99` map to B; `-1` and `100` must be rejected by validation.

### Exercise 17 — Stable allocation

You want user ID 123 to always belong to the same group across requests. Is `ThreadLocalRandom` suitable?

**Answer:** Not a natural fit. Use stable hashing/versioned assignment or persist group assignments.

### Exercise 18 — Reproducibility

To reproduce a bug a month later, is logging only `"seed=17"` sufficient?

**Answer:** Not necessarily. You also need the algorithm, version or algorithmic contract, call order, and relevant inputs/config.

### Exercise 19 — Math.abs and modulo

Can `Math.abs(random.nextInt()) % 10` safely replace `nextInt(10)`?

**Answer:** No. `Math.abs(Integer.MIN_VALUE)` remains negative and modulo can introduce bias. Use the bounded API.

### Exercise 20 — Property-based test

What should a practical unseeded property test on TLR focus on?

**Answer:** Ranges, invalid inputs, transformation invariants, and properties holding for **every valid output**, without forcing randomness to return a specific number.

## 14. Project checklist

- [ ] Clearly distinguished **production randomness** from **deterministic replay** in tests.
- [ ] Avoided calling `ThreadLocalRandom.setSeed`; the API does not support it.
- [ ] Avoided obtaining/retaining a TLR instance for cross-thread use.
- [ ] Called `ThreadLocalRandom.current()` in the worker needing it.
- [ ] Tested ranges with exclusive upper bounds and invalid arguments.
- [ ] Avoided asserting TLR outputs match a golden sequence.
- [ ] Avoided asserting uniqueness or exact histograms from small samples.
- [ ] Decoupled business logic from RNG via `IntSupplier`, `RandomGenerator`, or a suitable abstraction.
- [ ] Unit-tested branches using fake suppliers with boundary values.
- [ ] Tested seeded generators using identical algorithm, seed, and call pattern.
- [ ] Recorded algorithm/version/config and inputs when long-term replay is needed.
- [ ] Avoided converting all production code to a seeded RNG just for tests.
- [ ] Avoided TLR for cryptographic secrets/tokens.
- [ ] Had each concurrency worker obtain TLR itself and collected all Futures to surface errors.
- [ ] Enforced timeouts and executor shutdown in tests.
- [ ] Separated statistical tests from deterministic unit CI.
- [ ] Measured false-positive/flaky probabilities when using real random tests.
- [ ] Avoided `Math.abs(nextInt())%N` in place of bounded APIs.
- [ ] Used a controlled unique-ID allocator when duplicates are disallowed.
- [ ] Used only currently appropriate Java APIs; recognized `RandomGenerator` since Java 17.

## 15. Official Java documentation

- [Java SE 17 — ThreadLocalRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html): `current`, per-thread usage restrictions, always-rejected `setSeed`, bounds, and non-cryptographic suitability notice.
- [Java SE 17 — Random](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Random.html): seeded PRNG with deterministic algorithm and replay contract.
- [Java SE 17 — SplittableRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/SplittableRandom.html): seeded generator suited to many program/test styles.
- [Java SE 17 — RandomGenerator](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/random/RandomGenerator.html): modern abstraction for many generators and bounded methods.
- [Java SE 17 — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): appropriate RNG source for security-sensitive cases.

## 16. Summary

`ThreadLocalRandom`'s seed cannot be controlled via public API: `setSeed(long)` **always throws `UnsupportedOperationException`**. For reliable testing, **verify invariants and preconditions** on random methods, **inject controllable number sources** into business logic, and only use **seeded** PRNGs when a test genuinely requires replaying a sequence.

Variations in thread scheduling, call ordering, worker counts, JDK implementations, and runtime conditions can cause an observed random number to change. Good unit tests **do not depend on that specific number**, yet still thoroughly test every important branch and boundary condition.

In modern Java, `IntSupplier`, `RandomGenerator`, and seedable generators are effective tools for achieving testability without intruding on JVM private state. Meanwhile, `ThreadLocalRandom.current()` keeps its proper role as **a low-contention, non-security per-thread random source** in production.