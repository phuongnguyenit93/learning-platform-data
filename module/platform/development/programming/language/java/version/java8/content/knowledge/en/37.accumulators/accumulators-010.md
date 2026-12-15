# Testing Correctness and Performance of Accumulators Under Contention

When multiple threads concurrently update a counter or an aggregated value, a program has two **distinct yet mandatory** goals:

1. **Correctness:** no lost updates, no double counting, and accumulation satisfies the mathematical properties and consistency rules promised by the application.
2. **Performance under contention:** as the number of threads mutating a variable increases, how do throughput/latency, CPU/memory usage, and result-reading cost change?

In Java 8, the common current tools are `AtomicLong`, `LongAdder`, `LongAccumulator`, `DoubleAdder`, and `DoubleAccumulator`. These classes reside in `java.util.concurrent.atomic`, yet **do not share the same read, update, and consistency contracts**. You cannot simply run an increment loop across multiple threads, see the right total, and declare every implementation correct; even less can you use a single `System.nanoTime()` measurement to conclude which class is "fastest".

This lesson belongs to the **Accumulators** group, directly addressing **Testing correctness and performance under contention**. It provides repeatable testing methodologies, how to distinguish exact counters from monitoring metrics, JMH benchmark design, contention testing, common mistakes, and **a complete runnable Java program**. The APIs presented have existed since Java 8 and **still apply in modern Java**; when referencing tools outside the JDK, the lesson clearly separates standalone JDK examples from snippets requiring dedicated libraries.

## 1. Accumulator classes and what they guarantee

| Class | Update methods | Observation method | Key mechanism/characteristics | Suitable when |
| --- | --- | --- | --- | --- |
| `AtomicLong` | `incrementAndGet`, `getAndAdd`, `updateAndGet`, `compareAndSet` | `get` | Single `long` value; specific reads/modifications are atomic | Need to read current value under atomic contract, CAS, sequence numbers, or coordination |
| `LongAdder` | `increment`, `add(long)`, `decrement` | `sum` | Can spread updates across internal cells to reduce contention; `sum` **is not an atomic snapshot** | Multi-writer event/metric counting with infrequent concurrent reads and without using the read as a synchronization condition |
| `LongAccumulator` | `accumulate(long)` with `LongBinaryOperator` | `get` | Accumulates using a supplied function, can spread updates; `get` **is not an atomic snapshot** | `min`/`max`, associative/commutative combining functions, contended statistics |
| `DoubleAdder` | `add(double)` | `sum` | Similar to adder for floating-point numbers; addition order is not guaranteed | Floating-point metrics where rounding error is acceptable |
| `DoubleAccumulator` | `accumulate(double)` with `DoubleBinaryOperator` | `get` | `double` accumulation function requiring appropriate mathematical properties | Floating-point statistics with an explicit precision policy |

**Decision point:** `LongAdder`/`LongAccumulator` are usually better suited to **collecting statistics** than to **exact per-operation synchronization control**. Current Javadoc notes that when multiple threads update a common sum, they often achieve higher throughput than `AtomicLong` under high contention, **at the expense of more memory**. This is a **design expectation**, not proof that every workload will be faster.

### Things you must not attribute to the whole group

- `LongAdder.sum()` does not return a linearizable value at a single point in time while writers are still running.
- `LongAccumulator.get()` does not carry the same semantics as `AtomicLong.get()` in all contexts.
- `LongAdder` does not provide `compareAndSet` or `getAndIncrement` APIs equivalent to `AtomicLong`.
- Not every arbitrary function is safe as an accumulator function; with `LongAccumulator`, combination order can vary.
- `DoubleAdder` does not always produce bitwise-identical results to sequential addition; floating-point arithmetic is not strictly associative in real-number math.

## 2. When is contention created?

**Contention** arises when multiple threads must coordinate on a single update location or shared resource. For instance, eight workers concurrently call:

~~~java
atomic.incrementAndGet();
~~~

on **the exact same `AtomicLong`**. Each call must perform an atomic update on the same state. As many cores compete, cache-coherence traffic and retries can increase, lowering throughput compared to each thread updating an independent variable.

`LongAdder` mitigates the hotspot via a mechanism that can expand internal write locations when contention occurs. A reader calling `sum()` adds the currently held values; that explains the **trade-off**:

- **Heavy concurrent writes:** can reduce contention on a single shared variable.
- **Reading results:** requires combining multiple locations, with no atomic snapshot while updates are active.
- **Memory:** may use more internal structures than a single `AtomicLong`.
- **Few threads:** gains may be small or negligible; decide via realistic workload benchmarks.

**Do not rely on the concrete cell structure of a particular JDK release** in application logic. Rely strictly on the API contract and measure on your target runtime. Striping details can change across implementations, CPUs, and JDK versions.

### 2.1. Do not use "thread count" as the sole measure of contention

Eight threads updating eight separate counters **differs completely** from eight threads updating **the exact same counter**. Benchmarks must distinguish:

~~~text
LOW CONTENTION:
Thread 1 -> Counter A
Thread 2 -> Counter B
Thread 3 -> Counter C

HIGH CONTENTION:
Thread 1 --\
Thread 2 ---+--> SAME COUNTER
Thread 3 --/
~~~

Same worker count, different contention point. If the real application has thousands of keys with only a few updates per key, measuring a **single hot key** misrepresents actual load. Conversely, if one global metric is a hotspot, a per-thread counter benchmark hides the bottleneck.

## 3. Correctness testing must define the contract first

Before running tests, write down the **invariants** (mandatory conditions that must hold) of the structure:

| Contract to verify | Valid observation method |
| --- | --- |
| `AtomicLong.incrementAndGet` updates atomically; final read after all tasks finish equals update count | Use `Future.get` or a latch ensuring quiescence; compare `atomic.get()` against expected total |
| `LongAdder.increment` loses no updates once all writers finish | Wait for all writers to finish; assert `adder.sum() == expected` |
| `LongAccumulator(Long::max, Long.MIN_VALUE)` picks maximum of inputs | Wait for writers to finish; assert `acc.get() == maxExpected` |
| `LongAccumulator(Long::sum, 0L)` computes sum with a valid combining operation | Wait for writers to finish; assert `acc.get() == expectedSum` |
| `LongAdder.sum()` during updates | **Do not assert** it equals "updates started" or "updates completed" at a global instant |
| `LongAdder.sumThenReset()` when writers have stopped | Read period total and reset; assert post-reset equals `0` |
| `LongAccumulator.getThenReset()` when writers have stopped | Read period result; assert post-reset equals identity |
| Accumulation function with side effects | **Invalid design** if relying on callback executing exactly once |

### 3.1. Separating the write phase and finalization phase

Reliable test pattern:

1. Create the accumulator object and a fixed set of inputs.
2. Create N workers, each performing M updates.
3. Synchronize start timing with a `CountDownLatch` when encouraging contention.
4. Wait for **all** workers to complete via `Future.get()` or an equivalent mechanism; propagate worker errors to the test.
5. Only **after all writers stop**, call `sum`/`get` to assert the final number.
6. Afterward, if testing reset, call `sumThenReset`/`getThenReset` with no remaining updates and verify the post-reset value.

Use data that will not overflow `long` and an operator with a deterministic outcome. For example, N = 8, M = 10,000, each worker incrementing once per iteration: the exact final value is **80,000**, regardless of thread execution order.

### 3.2. Why is `Thread.sleep` insufficient to confirm completion?

~~~java
new Thread(() -> adder.increment()).start();
Thread.sleep(100);
System.out.println(adder.sum());
~~~

This is a **testing counterexample**, not a way to confirm task completion: the scheduler might not have run the worker yet, and `sleep` hides exceptions thrown by the worker. Replace it with `Thread.join`, `Future.get`, `CountDownLatch`, or a synchronization mechanism with a proper contract.

A `CountDownLatch` letting workers start close together **does not** replace **awaiting worker completion**. In the complete program below, both a start barrier and `Future.get` are used.

## 4. Counterexample: incrementing a regular long variable

~~~java
long counter = 0;

// Two threads both execute:
// counter++;
~~~

This is pseudocode for a shared field, not a complete Java program. `counter++` consists of **read → add → write**, not an atomic operation under contract when multiple threads update the same plain `long` variable.

~~~text
Initial value = 0

Thread A reads 0
Thread B reads 0
Thread A writes 1
Thread B writes 1

Result = 1 (one increment lost)
Expected value if both increment once = 2
~~~

Adding `volatile` to a `long` variable helps with **visibility/atomicity of individual reads and writes** under the `volatile` contract, yet **does not turn `counter++` into an atomic read-modify-write**. Two threads can still suffer lost updates. Use `AtomicLong.incrementAndGet()` or `LongAdder.increment()` as appropriate for your requirements.

### 4.1. Why shouldn't you print a fixed wrong number?

If you launch 8 threads incrementing a plain variable a few hundred thousand times, the result **might happen to look right by coincidence** or turn out lower depending on timing and JIT. Never put a number like "definitely outputs 57,000" as expected stdout. Concurrency tests must assert **what the Java Memory Model and APIs guarantee**, rather than expecting a data race to yield deterministic output.

You can write a `jcstress` test to explore legal or faulty outcomes; even then, stress tests passing many times do not replace correctness and happens-before analysis.

## 5. `AtomicLong`: exact at the level of a single atomic update

~~~java
AtomicLong atomic = new AtomicLong();

long afterFirst = atomic.incrementAndGet(); // 1
long oldValue = atomic.getAndIncrement();    // 1
long current = atomic.get();                 // 2
~~~

This is an illustrative snippet; requires importing `AtomicLong`. The methods provide atomic operations on a single value:

- `incrementAndGet()`: atomically increments and returns the **new value**.
- `getAndIncrement()`: atomically increments and returns the **old value**.
- `getAndAdd(delta)` / `addAndGet(delta)`: atomically adds; differing in return value.
- `compareAndSet(expected, update)`: updates only if the current value matches `expected`.
- `updateAndGet(fn)` / `accumulateAndGet(x,fn)`: atomically updates via a function; the function must be **side-effect-free** because it may be re-executed under contention.

If a requirement is **"issue unique sequence numbers"**, `AtomicLong.getAndIncrement()` can be a suitable primitive within a single JVM given explicit overflow, initialization, and persistence management. `LongAdder.increment()` **does not return a distinct sequence number** to each caller.

### 5.1. Correctness does not stop at one value

An `AtomicLong` guarantees atomicity only for operations on **that variable itself**. If business logic requires **updating two accounts simultaneously**, reading two `AtomicLong`s back-to-back does not create a two-variable transactional snapshot. You need transactions, locking, domain invariants, or another data model.

Example:

~~~java
long a = accountA.get();
long b = accountB.get();

// No guarantee (a,b) were read at the same instant
// if another writer transfers money between the two variables.
~~~

This is pseudocode using two externally declared `AtomicLong`s.

### 5.2. `compareAndSet` is not mathematically interchangeable with LongAdder

If you need "unique consecutive IDs", a single-value CAS/`getAndIncrement` makes sense. If you only need to count requests to draw a chart, `AtomicLong`'s hotspot may be unnecessary compared to `LongAdder`. Do not replace every `AtomicLong` with `LongAdder` simply because a microbenchmark showed higher throughput.

## 6. `LongAdder`: exact after quiescence, not atomic while `sum` reads

~~~java
LongAdder adder = new LongAdder();
adder.increment();
adder.add(4L);
adder.decrement();

System.out.println(adder.sum()); // 4 with no other writers
~~~

`LongAdder` may maintain multiple update cells to reduce contention. `sum` aggregates those cells. Oracle's documentation states clearly:

> `sum()` **is not an atomic snapshot** under concurrent updates.

That means if a worker is incrementing while a reader executes `sum`, **do not use the result as a control barrier or transactional decision requiring an exact point-in-time total**. Updates occurring while `sum` is computing may not be included in the returned number.

### 6.1. Proper testing approach

~~~java
for (Future<?> task : tasks) {
    task.get();
}
long finalCount = adder.sum();
assert finalCount == expected;
~~~

This is an illustrative snippet; `tasks`, `adder`, and `expected` were created beforehand. Once `Future.get` guarantees all workers have finished and no other writers exist, `sum` accurately reflects all updates performed.

### 6.2. Do not read `sum` and conclude "exactly N completions occurred"

~~~java
while (adder.sum() < target) {
    // Waiting for enough updates based on observed value...
}
~~~

This is a counterexample when `target` is an exact synchronization condition and writers are still running. `sum` does not provide an atomic snapshot, and polling in a tight loop wastes CPU. If you genuinely need a "all workers finished" barrier, use `CountDownLatch`/`Phaser`/`Future`. If you only want best-effort dashboard observation, `sum` fits.

### 6.3. `sumThenReset()` is not an "atomic delta counter" when writers run continuously

~~~java
long lastPeriod = adder.sumThenReset();
~~~

The documentation says this is equivalent in effect to `sum()` followed by `reset()`. While updates remain active, the returned value **is not guaranteed** to be the exact final sum right before reset, and races/losses can occur when partitioning periods.

**Safe approaches if exact per-window counts are needed:** close the write window via a coordination mechanism, wait for all prior-period updates to finish, and then call `sumThenReset`; or **swap references to a new counter per epoch**, ensuring no writer still holds the old reference before finalizing. Using `AtomicReference<Counter>` to swap references **without checking writers still holding the old counter** is likewise **insufficient** to guarantee exact windows.

`reset`/`sumThenReset` are very useful when **quiescent** intervals exist between batches, not as a primitive for every continuous-write system.

## 7. `LongAccumulator`: test both function and identity

`LongAccumulator` takes a `LongBinaryOperator` along with an **identity** (neutral value). Under contention, it can also spread updates and combine via the operator.

Example computing the maximum value:

~~~java
LongAccumulator max =
    new LongAccumulator(Long::max, Long.MIN_VALUE);

max.accumulate(-9);
max.accumulate(12);
max.accumulate(3);

System.out.println(max.get()); // 12
~~~

The identity must satisfy:

~~~text
max(Long.MIN_VALUE, x) = x  for all x in long
max(x, Long.MIN_VALUE) = x
~~~

For addition `Long::sum`, a valid identity is `0L`. For multiplication, the identity is normally `1L` if the arithmetic range and `long` overflow behavior are acceptable.

### 7.1. Associative, commutative, and side-effect-free

Because combination order across threads **is not guaranteed**, for predictable results the function should be:

- **Associative:** `f(f(a,b),c) = f(a,f(b,c))`.
- **Commutative:** `f(a,b) = f(b,a)`.
- **Side-effect-free:** never write files, increment external counters, initiate payments, or perform I/O.
- **Valid identity:** `f(identity,x) = x` and `f(x,identity) = x` over the domain of interest.

For example, `Long::max` and `Long::min` are good choices. Functions like subtraction or order-dependent string concatenation **will not** produce stable results when split or reordered.

The function can be reapplied when updates contend, so **do not count callback invocations using a side effect**. To count requests, update a corresponding counter independently and ensure accuracy at the caller.

### 7.2. `get()` and `getThenReset()`

`LongAccumulator.get()` shares `LongAdder.sum()`'s snapshot limitation: while updates are ongoing, it does not yield an atomic value at a common instant. `reset()` restores the identity; `getThenReset()` is suitable once quiescent.

~~~java
LongAccumulator max =
    new LongAccumulator(Long::max, Long.MIN_VALUE);

max.accumulate(10);
long beforeReset = max.getThenReset();
// beforeReset == 10 (no other writers)
// max.get() == Long.MIN_VALUE
~~~

If the wrong identity is chosen (such as `0` for `max` when all inputs are negative), tests might "pass" on positive inputs yet fail completely on real data. Always test **negative values, 0, the identity itself, and boundaries** when supported by the function.

### 7.3. Overflow and `long` arithmetic

Java `long` has a finite range. Overflowing `long` addition wraps around in 64-bit arithmetic; `LongAdder` and `AtomicLong` themselves **do not throw `ArithmeticException`** when a sum exceeds `Long.MAX_VALUE`.

If a system must compute **money** or huge totals with no overflow permitted, do not pick an adder merely for throughput. You need proper domain modeling (e.g., `BigInteger`/decimal/partitioning and range checks), overflow reporting, and consistent transactions.

## 8. `DoubleAdder`/`DoubleAccumulator`: correctness includes floating-point error

For `double`, addition is not strictly associative due to IEEE-754 rounding:

~~~java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

// (a + b) + c = 1.0
// a + (b + c) can equal 0.0 due to rounding.
~~~

`DoubleAdder` can vary addition order across update locations, so **there is no guarantee every run returns the same bit pattern** or matches sequential addition in a fixed order. The Javadoc warns that values differing vastly in magnitude can yield numerically unstable results.

**When testing DoubleAdder:**

1. Pick reasonable inputs and define acceptable business tolerance.
2. When comparing results, compare within an appropriate tolerance/ULP rather than bitwise `==` across all datasets.
3. Test negative/positive values, large/small magnitudes, and `NaN`/`Infinity` if the domain allows them.
4. Do not use floating-point results to settle monetary sums requiring exact precision; consider smallest-unit integers or `BigDecimal` per domain.
5. With `DoubleAccumulator`, also verify associativity/commutativity and identity over the domain; do not overlook `NaN` policies.

**Important:** tolerance does not replace testing **for no lost updates**. When the domain can use integer `long`s and sums stay within bounds, exact equality testing is superior. Use tolerance only when floating-point nature is truly needed.

## 9. Method for creating controlled contention

A concurrency test typically has at least three phases:

~~~text
MAIN:    create shared state -> submit N tasks -> [ready.await]
WORKERS: initialize -----------> ready.countDown -> [start.await]
MAIN:    start.countDown
WORKERS: N updates to shared counter -> finish
MAIN:    Future.get for all -> assert final state
~~~

`CountDownLatch ready` confirms tasks have reached the starting gate. `start` lets them proceed nearly simultaneously to increase contention probability. `Future.get` captures exceptions from workers, ensuring a failing task fails the test visibly rather than silently skewing final numbers.

**Design note:** if you have 8 workers on a 2-thread executor, `ready.await()` will deadlock because 6 tasks have not even started. In the complete example, the pool has **as many threads as tasks** to avoid this. In production you should not create a thread pool sized like this for thousands of requests; this is a controlled test harness.

### 9.1. Test isolation

Every measurement or test case must use **fresh counters**, never reusing results from a previous run. Avoid letting a later JUnit test read a `static` variable already incremented by an earlier test. If using a reusable fixture, reset only when no writers exist.

### 9.2. Do not just check "no exceptions"

A lost-update race can run hundreds of times without manifesting in a short test. Check quantitative invariants, vary thread counts, and analyze the memory model. When genuinely investigating low-level instruction races, use OpenJDK's dedicated **jcstress** tool, which provides an outcome model across many schedules and iterations; even then, valid outcomes must be determined from Java's contract.

### 9.3. Watch for bugs in the test harness itself

Tests can be buggy even when the library is right:

- Test reads `sum` before writers actually stop.
- Test uses `Thread.sleep` instead of a barrier.
- Test swallows worker exceptions or ignores `Future.get`.
- Test resets while workers continue writing and then asserts the final total.
- Test uses unrecorded random seeds, making failures hard to reproduce.
- Test uses `AtomicInteger` for expected count, yet expected count itself is updated inconsistently.
- Test puts side effects inside a `LongAccumulator` function and miscounts callbacks.
- Test spawns thousands of threads on a low-core machine, measuring mostly scheduling overhead.

## 10. Complete Java program: correctness with multiple threads updating concurrently

The following program uses **`AtomicLong`, `LongAdder`, `LongAccumulator`, and `ConcurrentHashMap<String,LongAdder>`** in one test suite. It inspects values **only after all writers finish**, avoiding bogus assertions on `sum()` during active updates.

Save as **`AccumulatorContentionCorrectnessDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAccumulator;
import java.util.concurrent.atomic.LongAdder;

public final class AccumulatorContentionCorrectnessDemo {
    private static final int WORKERS = 8;
    private static final int UPDATES_PER_WORKER = 10_000;

    private AccumulatorContentionCorrectnessDemo() {
    }

    public static void main(String[] args) throws Exception {
        final AtomicLong atomic = new AtomicLong();
        final LongAdder adder = new LongAdder();
        final LongAccumulator max =
                new LongAccumulator(Long::max, Long.MIN_VALUE);
        final LongAccumulator additive =
                new LongAccumulator(Long::sum, 0L);

        final ConcurrentHashMap<String, LongAdder> frequencies =
                new ConcurrentHashMap<>();

        ExecutorService pool =
                Executors.newFixedThreadPool(WORKERS);
        CountDownLatch ready =
                new CountDownLatch(WORKERS);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Void>> futures = new ArrayList<>();

        try {
            for (int w = 0; w < WORKERS; w++) {
                final int worker = w;

                Callable<Void> task = () -> {
                    ready.countDown();
                    start.await();

                    for (int i = 0; i < UPDATES_PER_WORKER; i++) {
                        atomic.incrementAndGet();
                        adder.increment();
                        additive.accumulate(1L);

                        long candidate =
                                (long) worker * UPDATES_PER_WORKER + i;
                        max.accumulate(candidate);

                        String key =
                                worker % 2 == 0 ? "even" : "odd";
                        frequencies.computeIfAbsent(
                                key, k -> new LongAdder())
                                .increment();
                    }
                    return null;
                };

                futures.add(pool.submit(task));
            }

            // Release start only after all 8 tasks are ready.
            ready.await();
            start.countDown();

            // Await all and propagate exceptions if any occur.
            for (Future<Void> future : futures) {
                future.get();
            }

            final long expected =
                    (long) WORKERS * UPDATES_PER_WORKER;

            if (atomic.get() != expected
                    || adder.sum() != expected
                    || additive.get() != expected
                    || max.get() != expected - 1) {
                throw new AssertionError("wrong final accumulation");
            }

            System.out.println("expected=" + expected);
            System.out.println("atomic=" + atomic.get());
            System.out.println("adder=" + adder.sum());
            System.out.println("accumulatorSum=" + additive.get());
            System.out.println("accumulatorMax=" + max.get());
            System.out.println("even="
                    + frequencies.get("even").sum());
            System.out.println("odd="
                    + frequencies.get("odd").sum());

            // ONLY reset AFTER all writers have stopped.
            long beforeAdderReset = adder.sumThenReset();
            long beforeMaxReset = max.getThenReset();
            long beforeAddReset = additive.getThenReset();

            System.out.println("adderBeforeReset="
                    + beforeAdderReset);
            System.out.println("adderAfterReset=" + adder.sum());
            System.out.println("maxBeforeReset="
                    + beforeMaxReset);
            System.out.println("maxAfterReset=" + max.get());
            System.out.println("addBeforeReset="
                    + beforeAddReset);
            System.out.println("addAfterReset="
                    + additive.get());

            long previous = atomic.getAndIncrement();
            System.out.println("atomicPrevious=" + previous);
            System.out.println("atomicNow=" + atomic.get());

            // Instead of sum() during writes, the test finalizes
            // at the point where writers have completed.
            System.out.println("correctnessPassed=true");
        } finally {
            // Also release the latch if code changes and an error
            // occurs before the normal start.countDown call.
            start.countDown();
            pool.shutdown();
        }
    }
}
~~~

### Compile and run

~~~bash
javac -encoding UTF-8 AccumulatorContentionCorrectnessDemo.java
java AccumulatorContentionCorrectnessDemo
~~~

**Expected output (independent of thread completion order):**

~~~text
expected=80000
atomic=80000
adder=80000
accumulatorSum=80000
accumulatorMax=79999
even=40000
odd=40000
adderBeforeReset=80000
adderAfterReset=0
maxBeforeReset=79999
maxAfterReset=-9223372036854775808
addBeforeReset=80000
addAfterReset=0
atomicPrevious=80000
atomicNow=80001
correctnessPassed=true
~~~

### Output explanation

1. **`expected=80000`:** 8 workers × 10,000 updates = 80,000. The test does not depend on individual worker execution speeds.
2. **`atomic=80000`:** `incrementAndGet` on a single `AtomicLong` loses no updates.
3. **`adder=80000`:** once `Future.get` returns successfully for **all writers**, `sum` is called in quiescence and must match 80,000.
4. **`accumulatorSum=80000`:** `LongAccumulator(Long::sum,0L)` has the right identity and sums all 80,000 `1L` inputs.
5. **`accumulatorMax=79999`:** each worker supplies candidates from `worker*10000` to `worker*10000+9999`; the maximum value is 79,999.
6. **`even=40000` and `odd=40000`:** four workers have even indices and four have odd indices, each performing 10,000 updates. `ConcurrentHashMap.computeIfAbsent` creates an adder per key if absent.
7. **`adderBeforeReset=80000`, `adderAfterReset=0`:** reset executes after all writers have stopped, avoiding races.
8. **`maxBeforeReset=79999`, `maxAfterReset=Long.MIN_VALUE`:** the max accumulator resets to its identity rather than defaulting to `0`.
9. **`addBeforeReset=80000`, `addAfterReset=0`:** the additive accumulator resets to identity `0L`.
10. **`atomicPrevious=80000` and `atomicNow=80001`:** `AtomicLong.getAndIncrement` returns the old value—per-update information that `LongAdder.increment` does not provide.
11. Does not print `Thread.currentThread().getName()` or `sum()` during active writes, keeping output deterministic. This is a **correctness test**, not a measurement of how much faster `LongAdder` is than `AtomicLong`.

**Test limitations:** a passing program does not prove no bugs can exist under any schedule. Stronger assurance comes from Java's API contracts combined with testing varied configurations and memory-model analysis. This example reports no performance benchmark numbers because speed depends on CPU, JIT, GC, background load, and contention pattern.

## 11. Testing mid-flight reads: what may be asserted?

Suppose a reader samples `adder.sum()` while writers are incrementing. You **must not** assert the invariant:

~~~java
// Counterexample of an invalid ASSERT:
assert adder.sum() == completedOperations.get();
~~~

Because updates to `completedOperations` and `adder` are not committed as **a single transaction**, the two reads can disagree due to observation timing. Moreover, `sum()` itself does not produce an atomic snapshot across accumulation cells.

**A sounder testing approach** separates:

- During updates: check that calling `sum` throws no errors and falls within reasonable bounds for the specific workload; **do not enforce an exact instantaneous number**.
- After quiescence: assert exact equality with the total number of updates performed.
- For business logic requiring atomic reads: use a primitive with the right contract such as `AtomicLong.get`, and only for a single value whose atomic read is meaningful.
- For multi-variable business logic: use transactions, snapshots, or a multi-variable synchronization protocol, rather than merely swapping `LongAdder` for `AtomicLong`.

### 11.1. What memory guarantees apply when reading after `Future.get`?

In Java concurrency, actions inside a task happen-before the task result is successfully retrieved via `Future.get()` under `Future`'s memory-consistency effects. Once all `Future.get` calls complete and no other writers exist, the test has a well-defined boundary for observing final state.

**Do not confuse:** `Thread.sleep(100)` establishes no equivalent guarantee proving all work is finished.

### 11.2. What if a callback throws an exception?

A future may complete exceptionally. `Future.get` will throw `ExecutionException`; the test must fail or explicitly handle that error rather than proceeding to assert final totals in an incomplete state. With `CompletableFuture.join`, errors may be wrapped in `CompletionException`. Never catch all exceptions and assume the sum is valid.

## 12. Moving from correctness to performance: two different experiments

A **correctness test** checks whether values obey the API contract. A **benchmark** measures cost/throughput once results are verified correct and the workload is well defined.

A benchmark is unreliable if:

- There is no JIT warmup.
- Only a single run is measured.
- `System.currentTimeMillis()` is used for very short loops.
- Objects, threads, or Executors are created inside the measured loop and counted as counter-update cost.
- Results are not consumed/sunk, allowing JIT to dead-code-eliminate the work.
- Two implementations are compared with different worker counts or update counts.
- Benchmarks run while unrelated application writers/readers interfere.
- GC, CPU frequency, core count, hyperthreading, thermals, and power management are uncontrolled.
- Both `AtomicLong` and `LongAdder` are placed in **the exact same loop**, making them contend together and preventing isolated timing.

OpenJDK's **JMH** (*Java Microbenchmark Harness*) is the current standard tool for building JVM benchmarks. It manages warmup, measurement iterations, forks, thread groups, state scopes, modes, and aggregation far better than manual stopwatches. JMH is not bundled in the standard JDK: running it requires adding JMH project dependencies/plugins.

## 13. Benchmarking with JMH: meaningful contention design

### 13.1. Choosing what to measure

Valid questions include:

1. With **1 writer**, does `AtomicLong` vs `LongAdder` update throughput differ significantly?
2. With **2/4/8/16 writers updating the same object**, how does throughput scale?
3. If **80% of operations are writes and 20% are reads**, how does that compare to 100% writes?
4. How much extra cost does `LongAdder.sum()` incur as internal locations expand?
5. With **one thousand hot keys** in `ConcurrentHashMap<String,LongAdder>`, how does speed compare to one hot key?
6. When threads exceed core count, does throughput grow or only queueing and context switches?
7. Do allocation rate and memory footprint grow when contention expands the adder?

Never start from the conclusion "LongAdder is X times faster"; formulate a hypothesis and measure on the specific workload.

### 13.2. A JMH skeleton for experimentation

The code below is a **standalone example for a JMH-enabled project**, **not a class that compiles with plain `javac` and JDK alone**: `org.openjdk.jmh.annotations` annotations belong to the JMH library and require JMH's annotation processor. It shows how to share counters **across a thread group** and measure each type separately:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(2)
public class AccumulatorJmh {

    @State(Scope.Group)
    public static class GroupCounters {
        AtomicLong atomic;
        LongAdder adder;

        @Setup(Level.Iteration)
        public void setup() {
            atomic = new AtomicLong();
            adder = new LongAdder();
        }
    }

    @Benchmark
    @Group("atomicCounter")
    @GroupThreads(4)
    public void atomicIncrement(GroupCounters c) {
        c.atomic.incrementAndGet();
    }

    @Benchmark
    @Group("stripedCounter")
    @GroupThreads(4)
    public void longAdderIncrement(GroupCounters c) {
        c.adder.increment();
    }
}
~~~

**Design rationale:**

- `@State(Scope.Group)` lets all workers in the same benchmark group share one counter object, creating genuine contention on one key.
- `@Group("atomicCounter")` and `@Group("stripedCounter")` run in separate groups so the two update mechanisms never compete in the same measurement.
- `@GroupThreads(4)` assigns four threads to call the corresponding benchmark method.
- `@Setup(Level.Iteration)` creates fresh counters **before** each measurement iteration rather than resetting inside each invocation.
- `@Warmup`/`@Measurement`/`@Fork` run multiple phases and forks to reduce dependence on a single JIT warmup.
- `Mode.Throughput` measures **operations per unit time**, without automatically reporting per-operation p99 latency.
- `AtomicLong.incrementAndGet` returns `long`, though in this benchmark only its side effect on state is exercised; `LongAdder.increment` returns `void`. When the caller actually consumes the returned value, that is a different workload and should be measured separately.

Follow the official instructions at <https://github.com/openjdk/jmh>: generate a **Maven JMH project** with the archetype/dependencies and annotation processing configured, place the class in the benchmark source package, build with Maven, and run the benchmark jar. Do not run `javac AccumulatorJmh.java` without JMH on the classpath.

**Warning:** one group of four writers does not represent every contention level. To compare 1, 2, 8, and 16 threads, create corresponding test groups or configure JMH per group semantics while keeping the workload constant and reporting all conditions completely.

### 13.3. Never use a correctness test to draw speed conclusions

In `AccumulatorContentionCorrectnessDemo`, each task updates four counters and a frequency map in the same loop; that is **intentional** for testing correctness, **not** a fair benchmark across structures. Taking the total runtime of that program to compare `AtomicLong` against `LongAdder` conflates far too many factors.

A fair benchmark measures implementations separately under controlled state, worker count, and operation mix.

## 14. Key benchmark configurations

| Independent variable | Levels to test | Why |
| --- | --- | --- |
| Thread count | 1, 2, 4, 8, equal to and above core count | Contention and scheduling scale non-linearly |
| Counter count | One hot key, few hot keys, many distributed keys | Changes contention point |
| Read/write ratio | 100% write; 95/5; 50/50 | `LongAdder` has a write/read trade-off |
| Operation type | `increment`, `add(delta)`, `max`, other functions | Function costs differ |
| Surrounding compute intensity | Update only; compute before/after | In real apps, counters are only part of the cost |
| Executor/thread type | Platform threads; other configs if needed | Scheduling impacts throughput |
| JDK/CPU | Multiple supported JDKs, multiple CPU architectures | Benchmark results depend on implementation and hardware |
| Warmup duration | Long enough for JIT/GC stabilization | Avoid measuring mostly startup |
| Data/map size | Small, medium, large | Affects cache locality and memory |
| Allocation/GC | Measure and record | `LongAdder` can allocate more memory |

Run each configuration enough times to assess variance. Reports should include **JDK vendor/version, CPU model/core count, OS, memory, JMH version, flags, fork count, iteration count, threads**, and JMH mean/score/error values. Never turn measurements from a busy laptop into hard production SLAs on a different architecture.

### 14.1. Throughput vs. latency

- **Throughput:** completed operations per second; suited for evaluating high-load capacity.
- **Mean latency:** duration of one operation; affected by scheduling and GC.
- **Tail latency:** p95/p99 must be measured at the layer experiencing queueing and real workloads; throughput microbenchmarks do not answer request p99.
- **CPU utilization:** higher throughput can trade off CPU or power; monitor resources.
- **Memory:** striped counters can grow footprint under contention; measure carefully if millions of counters exist.

A good conclusion reads like "at 8 threads incrementing one counter on JDK/CPU X, `LongAdder` showed higher throughput in benchmark Y while `sum` read cost and memory footprint increased", **never citing numbers you did not actually measure**.

## 15. Common benchmark pitfalls leading to false conclusions

### 15.1. Measuring thread creation and counter initialization

~~~java
long started = System.nanoTime();
ExecutorService pool = Executors.newFixedThreadPool(8);
// ... submit and wait ...
long elapsed = System.nanoTime() - started;
~~~

This is **illustrative code**, not a benchmark comparing `AtomicLong` and `LongAdder` on their own; elapsed time includes thread startup, queueing, warmup, surrounding code, and GC. It can serve as an end-to-end measurement **only if** that is truly the cost users care about, never as "nanoseconds/op of increment".

### 15.2. Measuring `adder.sum()` inside the increment loop when comparing update throughput

If one test runs `LongAdder.increment(); LongAdder.sum();` on every iteration while the `AtomicLong` test calls only `incrementAndGet()`, you changed the operation being measured. Compare **update to update**, **read to read**, and a separate mixed read/write workload.

### 15.3. Unisolated global mutable state across forks

If a benchmark inherits state from a singleton mutated by an earlier run, numbers will not be repeatable. Use `@State` and `@Setup` with proper scope/lifecycle rather than resetting on every operation unless the real app does so.

### 15.4. Confusing multiple threads with sharing one object

In JMH, `@State(Scope.Thread)` creates per-thread state; if your goal is contention **on the same counter**, `Scope.Thread` eliminates contention. Use `Scope.Group` or `Scope.Benchmark` as appropriate and confirm workers **actually touch the same object**.

### 15.5. Concluding "no contention" from one quick run

JIT, GC, CPU affinity, turbo boost, and background load can skew a run. Use warmup/forks/multiple iterations and inspect error bars and effect sizes rather than staring at one number.

### 15.6. Failing to measure read, reset, and lifecycle costs

A service may update metrics fast yet have to export a snapshot every 10 ms. If each `sum` costs more and is non-atomic, factor in **the cost of the read requirement**. If window resets are needed, you need a quiescent protocol; high increment throughput does not solve reset correctness.

### 15.7. Optimizations eliminating or distorting the measurement

A benchmark whose work is optimized away by JIT, or whose results are not properly consumed, yields unrealistic numbers. In JMH, maintain observable state effects or use `Blackhole` where appropriate to consume results; avoid measuring constant computations that do not reflect production.

### 15.8. Comparing operations with different semantics

`AtomicLong.getAndIncrement()` both **increments** and **returns the prior value**, enabling sequence-number allocation. `LongAdder.increment()` **only increments** and returns no distinct ID. If a benchmark shows `LongAdder` is faster and you swap it in where a sequence is required, that is **functionally broken**, regardless of higher throughput.

## 16. Testing resets and windowed metrics

Some systems want to emit per-minute request counts and reset the counter:

~~~java
long perMinute = requests.sumThenReset();
~~~

If writers continue incrementing, this is **best-effort** per contract, **not exact partitioning of every request along minute boundaries**.

### 16.1. When is best-effort enough?

For example, observational dashboards where per-minute counts show trends; small discrepancies at rollover are acceptable under monitoring SLAs. Even then, `sumThenReset` under continuous writers must be documented honestly as **racy with no exactness guarantee**, never used for billing or penalties.

### 16.2. When is exactness required?

If a system bills per request or enforces hard caps, a clear **linearization/epoch point** is required. Approaches include:

1. Stop admitting updates to the old period and **wait for all writers submitted to the old period to finish**.
2. After quiescence, call `sumThenReset` on the old counter and record auditable results.
3. Transition writers to the new epoch using a verified mechanism with no late updates landing in the old epoch.
4. If quiescing is impossible, use a transactional event log/sequence or coordinated snapshot model instead of assuming `LongAdder` can close windows exactly.

**Watch out with `AtomicReference<LongAdder>`:** swapping the reference via CAS alone is insufficient if a worker already read the old reference and got paused; after the swap it can keep updating the already-finalized old adder. Coordinate in-flight writers / epoch handoff.

### 16.3. Testing reset properly

After awaiting `Future.get` on all writers, assert:

~~~java
long period = adder.sumThenReset();

if (period != expected || adder.sum() != 0) {
    throw new AssertionError("period mismatch");
}
~~~

This is **illustrative code**, assuming `adder`/`expected` were prepared beforehand. If other writers continue writing, the assertion is no longer guaranteed. Tests must explicitly establish a **no-update** window.

## 17. Frequency map: adding a per-key contention layer

The `LongAdder` Javadoc provides a current example for building a frequency map:

~~~java
ConcurrentHashMap<String, LongAdder> frequencies =
    new ConcurrentHashMap<>();

frequencies
    .computeIfAbsent("error", k -> new LongAdder())
    .increment();
~~~

`computeIfAbsent` atomically creates the key's value if missing per the map's contract. Then `increment` operates on the adder stored under that key.

### 17.1. Testing properly when multiple threads count the same key

- Do not remove or replace a key's value while workers still hold a reference to its adder if end-of-period totals must include all increments.
- Once all workers stop, use `frequencies.get("error").sum()` to verify the increment count.
- Do not assert intermediate `sum` calls as an exact snapshot of all updates.
- When creating distinct keys, verify each key and the overall sum after quiescence.
- If atomic "update map and snapshot whole map" is required, `ConcurrentHashMap` plus adders does not provide multi-key transactions.

### 17.2. When keys change or get removed

A worker can grab an adder reference, another writer removes the mapping, and the old worker still calls `increment` on a reference no longer in the map. That update may vanish from later map reads. If business logic needs exact accounting, never remove/swap values while writers still hold old references without a handoff mechanism.

Frequency maps are a great pattern for **metrics**, yet do not equate to a crash-durable or multi-JVM distributed event accounting system.

## 18. From stress tests to jcstress: using the right tool for the question

A loop spawning 8 threads and performing 80,000 updates can catch a lost update in custom code, yet cannot "prove" every memory-model interaction. OpenJDK's **jcstress** is the tool for investigating concurrency correctness across the JVM, libraries, and hardware by running multiple actors against shared state and **collecting observed outcomes**.

### 18.1. An illustrative outcome model

Suppose two actors both execute `counter++` on an unsynchronized variable and an arbiter reads the result. Depending on the memory model and test setup, a value lower than expected can be observed. When replaced with `AtomicLong.incrementAndGet`, if each actor increments once and the arbiter reads after both actors finish, the expected final state is 2. However, to use `jcstress` properly, actors, arbiters, state, and outcomes must be declared via the `jcstress` API—do not turn this pseudo-illustration into a claim of a harness-verified test.

### 18.2. When should you use jcstress?

- Checking custom CAS loops, cache publication, double-checked locking, or concurrent state machines.
- Exploring legal outcomes of racy code.
- Verifying what is guaranteed vs. unguaranteed under the Java Memory Model.
- Detecting bugs in a custom accumulator or utility, rather than re-testing standard JDK implementations that already have published contracts.

See the official project <https://github.com/openjdk/jcstress> and its samples. Never call a plain JUnit test "`jcstress`" unless it actually uses that harness. **JMH measures speed; jcstress explores concurrency outcomes; unit tests verify functionality**—the three tools complement one another.

### 18.3. Performance tests never replace correctness tests

A racy implementation can appear dramatically faster because **it does less work** (lost updates). Before comparing throughput, verify that all implementations perform the **exact same number of updates under the same semantics**. Never rank a broken counter first merely because it reports high ops/s.

## 19. Choosing the structure by business requirement

| Requirement | Option to consider | Why |
| --- | --- | --- |
| Monotonic unique sequence number in one process | `AtomicLong.getAndIncrement()` | Atomically returns prior value |
| Global request counter for dashboards | `LongAdder.increment()` | Optimized for many updates, few reads; best-effort reads amid writes |
| Per-endpoint request counter | `ConcurrentHashMap<String,LongAdder>` | Further spreads contention per key |
| Observed max latency (integer) | `LongAccumulator(Long::max, Long.MIN_VALUE)` | `max` satisfies associativity rules |
| Floating-point sum for monitoring | `DoubleAdder` | Rounding/non-snapshot acceptable |
| Monetary sum needing exact reconciliation | Appropriate decimal/transaction/ledger design | Never trade correctness for throughput |
| High update throughput with exact per-minute cutoffs | Counter + epoch/quiescence protocol or event log | `sumThenReset` is not atomic under writes |
| Summing across multiple keys at one snapshot T | Multi-record snapshot/transaction mechanism | Single-counter atomicity does not span keys |
| Updating with a side-effecting function | Move side effects out of accumulator function | Function can be reapplied under contention |

**There is no "best counter" for every scenario.** The right choice is the class whose **semantics satisfy your SLAs and invariants**, followed by JMH measurements to verify whether it meets performance targets.

## 20. List of common mistakes

### Mistake 1 — Using `LongAdder.sum()` as CAS

`LongAdder` provides neither `compareAndSet` nor `getAndIncrement`. If an atomic value is needed to enforce exact per-transaction limits, choose a design with the right primitive.

### Mistake 2 — Comparing mid-flight `sum` against submitted task count

Submitted tasks have not necessarily executed; `sum` is also not an atomic snapshot under concurrent updates. Compare totals only after quiescence, or use a separate synchronization mechanism.

### Mistake 3 — Swallowing worker exceptions

`ExecutorService.submit` returns a `Future` that may hold an exception; failing to call `Future.get` hides errors. A low count may come from failed tasks rather than `LongAdder`.

### Mistake 4 — Using sleep as a barrier

`Thread.sleep` proves neither task start nor completion. Use `CountDownLatch`, `Future.get`, `Phaser`, or `join` as appropriate.

### Mistake 5 — Resetting while writers remain active

`sumThenReset`/`getThenReset` do not partition exact windows while writers update concurrently. Use quiescence or epoch handoffs.

### Mistake 6 — Wrong identity for max/min

`LongAccumulator(Long::max,0L)` fails if all inputs can be negative. Use `Long.MIN_VALUE` for `max` and `Long.MAX_VALUE` for `min` across the full `long` range.

### Mistake 7 — Using non-commutative/non-associative operations

Subtraction or order-dependent functions fail under striped accumulation. Pick valid, side-effect-free functions.

### Mistake 8 — Side-effecting functions in CAS/accumulate

Functions may be re-invoked; never charge money, send messages, or increment an external counter inside the callback relying on "exactly once".

### Mistake 9 — Mistaking `LongAdder` for single-value read atomicity

Adders guarantee proper updates and exact sums without concurrent writers; mid-flight `sum` **is not an atomic snapshot**.

### Mistake 10 — Comparing benchmarks without warmup/forks

JIT, GC, and CPU scaling make single runs noisy; use JMH and report full environment details.

### Mistake 11 — Measuring thread-local state instead of shared contention

`@State(Scope.Thread)` gives every worker its own counter. To measure contention on one counter, use shared `Scope.Group`/`Scope.Benchmark`.

### Mistake 12 — Treating whole-program timing as increment latency

Thread startup, allocations, scheduling, and logging add noise. Separate correctness tests from microbenchmarks, and never print to console in hot loops.

### Mistake 13 — Ignoring `sum` cost and memory footprint

`LongAdder` can raise update throughput while making reads slower and consuming extra memory for internal cells. Measure realistic workloads including read frequency.

### Mistake 14 — Comparing benchmarks of operations with different semantics

`AtomicLong` returns sequences; `LongAdder` only updates. If sequences are needed, `LongAdder` throughput is not an apples-to-apples comparison.

### Mistake 15 — Ignoring overflow

`long` accumulators do not prevent wraparound automatically. Test boundaries and use wider types/strategies for long-lived or financial figures.

### Mistake 16 — Comparing `DoubleAdder` with strict `==`

Different floating-point addition orders change rounding. Use domain-appropriate tolerance, and avoid `double` when exact decimals are required.

### Mistake 17 — Reporting throughput without error bars

Averages without environment conditions and variance are untrustworthy. Report score, error, forks, threads, JDK, CPU, and workload.

### Mistake 18 — Claiming one benchmark applies to all JVMs

JDK/CPU/cache topology and data distribution strongly influence results. Re-measure on the target environment, version, and load.

### Mistake 19 — Removing `LongAdder` from a frequency map while writers still hold references

Workers can increment a removed/swapped adder, causing updates to vanish from the new map. Define key-lifecycle and in-flight update policies.

### Mistake 20 — Using `LongAdder` for multi-JVM financial accuracy

It is an in-heap JVM structure, not a distributed transaction/ledger. If a service crashes, unpersisted state is lost.

## 21. Correctness testing checklist

- [ ] Distinguished contracts across classes: `AtomicLong` vs `LongAdder` vs `LongAccumulator`?
- [ ] Tested `0`, negative numbers, identity, and boundaries when using `LongAccumulator`?
- [ ] Verified the accumulator function is appropriately associative/commutative and side-effect-free?
- [ ] Confirmed all workers actually touch **the exact same object** when testing contention?
- [ ] Used a start barrier to encourage contention without deadlocking small executors?
- [ ] Awaited **all** `Future.get` calls and avoided swallowing exceptions before asserting?
- [ ] Computed expected counts independently from worker count × update count rather than a shared racy counter?
- [ ] Asserted exact `sum`/`get` equality **only after quiescence**?
- [ ] Avoided demanding mid-flight `sum` to behave like an exact snapshot?
- [ ] Verified `sumThenReset`/`getThenReset` only inside writer-free windows?
- [ ] Tested CAS/sequence numbers if business logic needs per-call atomic values?
- [ ] Tested against `long` overflow and `double` precision issues?
- [ ] Verified frequency maps never swap mappings while workers hold old references?
- [ ] Stress-tested across varied worker counts, key distributions, and repetitions without treating passing stress tests as formal proof?

## 22. Performance benchmarking and design checklist

- [ ] Chosen specific metrics: update throughput, read latency, tail latency, memory, or end-to-end request latency?
- [ ] Benchmarked the exact same operation and update volume?
- [ ] Separated a single hot counter from distributed counters?
- [ ] Tested 1/2/4/8/... writers relative to core count?
- [ ] Confirmed benchmark state is truly shared at the right scope across workers?
- [ ] Used warmup, multiple forks, measurement iterations, and proper JMH setup?
- [ ] Kept thread startup, scheduling, and console output out of the hot path?
- [ ] Accounted for GC, JIT, CPU contention, and thermal/power states?
- [ ] Measured mixed workloads with `sum` reads alongside writes, not just 100% increments?
- [ ] Inspected memory footprint when many adders exist or under high contention?
- [ ] Recorded JDK, JMH, OS, CPU, flags, thread count, and error margins?
- [ ] Avoided claiming "`LongAdder` is always faster than `AtomicLong`"?
- [ ] Verified correctness before acting on benchmark conclusions?
- [ ] Determined whether business logic genuinely needs atomic figures or best-effort metrics?
- [ ] Where durability or multi-JVM consistency is required, used event logs, persistence, or transactions rather than heap-only adders?

**Conclusion:** `AtomicLong` is suitable when updating/reading **a single atomic value** and performing CAS/sequence operations. `LongAdder` and `LongAccumulator` often reduce write contention across many threads, yet `sum`/`get` under concurrent writes **are not atomic snapshots**; `reset`/`sumThenReset`/`getThenReset` must be paired with quiescence when end-of-period accuracy matters. Tests must assert **after writers complete**, use valid data/identities/combining functions, and then measure throughput with JMH on realistic workloads. **Correctness is a prerequisite for any performance number to be meaningful**, never something to trade away for a prettier ops/s chart.

## Official and specialized documentation

- [Oracle Java SE 26 — LongAdder: contention, non-snapshot sum, and reset](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html)
- [Oracle Java SE 26 — LongAccumulator: identity, associativity/commutativity, side-effect-free, get/getThenReset](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAccumulator.html)
- [Oracle Java SE 26 — AtomicLong: CAS, updateAndGet, getAndIncrement](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html)
- [Oracle Java SE 26 — DoubleAdder: accumulation-order rounding and non-atomic sum](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/DoubleAdder.html)
- [Oracle Java SE 26 — ConcurrentHashMap: frequency map with LongAdder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Oracle Java SE 26 — Future: memory consistency effects and get](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html)
- [OpenJDK JMH — official Java benchmarking tool, archetypes, and samples](https://github.com/openjdk/jmh)
- [OpenJDK jcstress — concurrency correctness and outcome exploration harness](https://github.com/openjdk/jcstress)