# Testing Concurrency and Result Determinism

A learning platform processes progress events in batches using four workers. With one worker, a course's total progress equals 1,000; with four workers, it occasionally equals 999. Another team gets the right **total**, yet the list of completed learners changes order on every run. A floating-point aggregation produces results differing by a few bits across runs, even without exceptions or obvious data races.

These three phenomena are not the same:

- **Lost update** is a correctness bug caused by multiple operations not being coordinated atomically.
- **Unstable output ordering** can be a contract bug if the API promises a specific order; or it can be completely valid if the API promises only a set of elements.
- **Floating-point differences from addition order** can be an inherent property of the arithmetic, even when every thread accesses data safely.

Therefore, a strong concurrency test suite does not merely "run multiple threads and see if it crashes". It must define **what must stay identical**, **which execution schedules are allowed**, **which invariants must never break**, and **what degree of reproducibility** the business genuinely needs.

This lesson belongs to the **Testing** chapter of the **DATA_ORIENTED_PROGRAMMING** module. In **Data Oriented Programming (DOP)** thinking, we specify data and contracts before running transformations; minimize shared mutable state, separate processing from representation, and verify layout/ownership before optimizing with batches, SoA, ECS, or SIMD. The practice section includes a **standalone Java 17** program testing a lost update forced via latches, checking parallel execution against a **sequential oracle**, varying input order and worker counts, and testing overflows and malformed events.

## 1. Learning Objectives

Upon completing this lesson, you can:

1. Distinguish **thread safety**, **data-race freedom**, **atomicity**, **linearizability**, **liveness**, and **determinism**.
2. State determinism levels: equal values, equal order, equal bytes, bitwise equality, and equal business effects.
3. Explain why a concurrency test passing once is insufficient to prove concurrency safety.
4. Distinguish generator seeds, input order, and runtime **thread scheduling**.
5. Use `CountDownLatch`, `CyclicBarrier`, `Future`, timeouts, and executors to craft controlled interleavings.
6. Write tests that catch **lost updates** reliably rather than hoping the scheduler triggers the bug by luck.
7. Design an **independent sequential oracle** for per-entity transformations.
8. Verify result invariance when **shuffling inputs**, changing worker counts, and altering partitions, when permitted by contract.
9. Understand how `SET`, `ADD`, duplicate events, sequence gaps, and overflows affect determinism.
10. Handle floating-point additions with explicit numeric contracts and reduction orders.
11. Test immutable snapshots, SoA, ECS, batches, and ownership-based publication.
12. Evaluate liveness, deadlocks, starvation, retries, cancellations, and fault injection.
13. Use tools like JCStress or Lincheck within their proper scope, distinguishing stress tests from formal proof.
14. Design test matrices, triage workflows, and metrics sufficient to reproduce rare concurrency bugs.

## 2. First: Define What "Right Result" Means

A system updates progress from commands:

```text
entityId | sequence | operation | operand
---------+----------+-----------+--------
101      | 1        | SET       | 10
101      | 2        | ADD       |  3
101      | 3        | SET       |  2
202      | 1        | ADD       |  7
```

For entity 101, the result must be:

```text
SET 10 -> ADD 3 -> SET 2
=> 2
```

If workers apply commands in the order picked from a thread pool, it could become:

```text
SET 2 -> ADD 3 -> SET 10
=> 10
```

Even with zero data races, this is still **business-wrong**, because logic requires `sequence` order while the implementation executed in completion schedule order.

Conversely, when processing two independent entities, we may permit:

```text
entity 101 processed before 202
or
entity 202 processed before 101
```

provided:

- Command order **within each entity** is preserved.
- State never leaks across entities.
- Final per-key results are accurate.
- The API sorts output when required.

**Tests must derive from the contract**, not from one incidentally observed execution schedule.

## 3. Six Concepts to Distinguish

| Concept | Question It Answers | Example |
| --- | --- | --- |
| Thread safety | Do multiple threads using the API uphold the contract? | Counter never loses updates |
| Data-race freedom | Are there unsynchronized conflicting accesses to mutable state? | No read/write race on a shared array |
| Atomicity | Does an operation appear indivisible with no partial state exposed? | Atomic read-modify-write increment |
| Linearizability | Can concurrent operations be ordered sequentially while respecting real-time order? | `put`, `get` on a concurrent map |
| Liveness | Does the system continue making progress? | No deadlock, starvation, or livelock |
| Determinism | Do identical inputs and defined conditions yield identical observable output? | Same state table, record order, hash |

They are related yet **not interchangeable**.

### 3.1. Thread-Safe Yet Non-Deterministic

A thread-safe queue can accept events in different orders when two producers call `offer` concurrently. No data structure corrupts, yet FIFO order reflects **when the `offer` calls linearized**, not the business event timestamps desired.

### 3.2. Deterministic in One Test Does Not Prove Thread-Safe

An implementation using an unsynchronized shared `int` can return the exact right result 1,000 times on your machine. Under different workload/CPU/JIT conditions, a new interleaving drops updates.

**Observing no failure is not proof of no bugs.**

### 3.3. A Right Final Number Does Not Prove a Right History

Suppose balance starts at 10, thread A withdraws 8, and thread B withdraws 8. A final state of 2 could come from a path that validly rejected one command, or one that read the balance concurrently and overdrew, depending on contract. Asserting only one final number is insufficient: check **per-operation outcomes** and non-negative invariants at commit boundaries.

## 4. Levels of Determinism

You may require one or more levels:

**Final values by key:**

```text
balances = {101:2, 202:7}
```

Execution order between the two entities does not matter.

**Output order:**

```text
[(101,2), (202,7)]
```

If the API promises sorted output, verify ordering.

**Bytewise output:**

```text
serialize(result) -> exact same bytes
```

Do not check only `Map.equals`, since maps do not promise identical iteration orders.

**Bitwise floating-point:**

```text
Double.doubleToRawLongBits(sum)
```

An arithmetically "close" result is not necessarily bitwise identical.

**Business side effects:**

```text
each eventId applied at most once,
never send two notifications for the same commit
```

Same final sum does not prove side effects were not duplicated.

**Conclusion:** in tests, write the **observation unit** and **required precision** explicitly into assertions.

## 5. Execution Schedule (*Interleaving*) Is a Hidden Input Variable

With two threads:

```java
int current = counter;
counter = current + 1;
```

each thread has two logical steps:

```text
read
write
```

One schedule:

```text
A.read(0)
A.write(1)
B.read(1)
B.write(2)
```

yields 2.

Another schedule:

```text
A.read(0)
B.read(0)
A.write(1)
B.write(1)
```

yields 1: **lost update**.

Execution schedules depend on the scheduler, JIT, CPU, contention, locks, I/O, pauses, and many factors. **`Random` seeds do not fix thread schedules.**

### 5.1. Two Distinct Sources of Non-Determinism

**Input randomness:** shuffling commands, picking data, picking partitions from a seed. Reproducible with the same seed.

**Scheduling nondeterminism:** execution order across threads. `Random(123)` does not control the JVM scheduler.

A test with a fixed seed can still produce varying outputs due to scheduling. Conversely, identical outputs across many runs can reflect lack of schedule diversity.

### 5.2. When Should Schedules Be Modeled?

A small unit test can actively force interleavings with latches/barriers. A concurrency stress test can run many threads, repeat many times, vary worker counts, and insert yields/sleeps to hunt interleavings, yet cannot guarantee visiting **all schedules**.

Systematic concurrency testing or model-checking tools can expand schedule coverage within bounded scopes. They still require explicit models and assumptions.

## 6. Java Memory Model: Visibility, Ordering, and Atomicity

In Java, the **Java Memory Model (JMM)** defines constraints across thread actions. Key `happens-before` relationships to remember:

- Actions before `Thread.start()` happen-before actions inside the newly started thread per contract.
- Actions in a thread happen-before another thread completes the corresponding `Thread.join()`.
- Unlocking a monitor happens-before subsequent locking of the same monitor under synchronization rules.
- A `volatile` write happens-before a corresponding `volatile` read for synchronization ordering.
- `Future.get()` after task completion establishes the necessary publication visibility for the task's result per the `Future` contract.
- `CountDownLatch`: actions before `countDown()` are guaranteed visible to threads passing the corresponding `await()`.

Interpret these strictly within API/JMM rules; **a `volatile` write does not make a multi-variable update sequence atomic**.

### 6.1. `volatile` Cannot Fix Read-Modify-Write

```java
volatile int count;

void increment() {
    count++;
}
```

`count++` still comprises read, add, write. Two threads can read the same stale value.

Fix:

```java
private final AtomicInteger count = new AtomicInteger();

void increment() {
    count.incrementAndGet();
}
```

This ensures an atomic increment per `AtomicInteger`'s contract, yet if an invariant spans **two fields**, two `AtomicInteger`s still do not give an atomic snapshot of both together.

### 6.2. What Scope Does `synchronized` Protect?

Two methods mutating the same state must use the **same monitor** or an equivalent synchronization protocol, and readers must follow a matching protocol so they never observe partial state.

Creating a separate lock per line of code does not magically make an aggregate atomic.

### 6.3. Thread-Safe Collections Are Not Transactions

`ConcurrentHashMap` supports safe concurrent individual operations, yet:

```java
if (!map.containsKey(k)) {
    map.put(k, value);
}
```

is not a combined atomic operation **without an API-level atomic primitive**. `putIfAbsent`, `compute`, or `merge` provide per-key atomic semantics; invariants spanning multiple keys require broader design.

## 7. Which Tests Catch Lost Updates Reliably?

A weak test:

```java
// Run two incrementing threads and hope to see final=1.
```

can run 10,000 times without reproducing the bug.

A **forced-schedule** test:

1. Let both workers **read** value 0.
2. Hold both at a barrier.
3. Only after confirming both finished reading, release them to write.
4. Both write 1.
5. Assert `final=1` to **demonstrate that separate get/set calls** drop an increment.

Here we **intentionally test a broken implementation** as an illustration. Unit tests for the fixed implementation must assert `final=2` regardless of interleaving.

### 7.1. Never Use `Thread.sleep` as a Correctness Condition

```java
Thread.sleep(10);
```

does not guarantee thread B read before A wrote. High CPU load, GC pauses, and scheduler delays can defeat the intended timing.

`CountDownLatch` and `CyclicBarrier` establish **state-based synchronization points**, independent of timing guesses.

### 7.2. Latches Also Need Timeouts and Cleanup

If a worker fails before calling `countDown`, the test thread can hang forever in `await()`. Use timeouts, check `Future.get`, release latches in `finally` when needed, and shut down executors.

A failing test must terminate in bounded time, never hanging all of CI.

## 8. Sequential Oracle: A Clear Comparison Standard

Suppose a system processes commands for multiple entities:

```text
entity 101:
  sequence 1: SET 10
  sequence 2: ADD 3
  sequence 3: SET 2

entity 202:
  sequence 1: ADD 7
  sequence 2: ADD 1
```

A **sequential oracle** can:

1. Validate IDs, sequences, and duplicate events.
2. Group commands by entity ID.
3. Sort by sequence within each entity.
4. Verify sequences start at 1 with no gaps/duplicates.
5. Fold in order to obtain final state.
6. Merge results ordered stably by entity ID.

A parallel implementation can then process **each entity on a separate worker**, yet must still match the exact same final state.

### 8.1. The Oracle Must Not Call the Code Under Test

**Bad:**

```java
expected = parallel(commands, 1);
actual = parallel(commands, 8);
```

Both can share a bug, differing only in thread count. That can serve as an **extra metamorphic test**, yet is insufficient as an independent oracle.

**Better:** write a simple reference interpreter applying each command per spec rules without using executors.

### 8.2. Never Sort by Unpermitted Criteria

If commands have business `sequence`, never substitute `System.nanoTime` or worker start time. Tests aim to **preserve authoritative source order**, not make output look stable via an arbitrary ordering.

## 9. Commutative vs. Non-Commutative Commands

**Commutative** means:

\[
a \circ b = b \circ a
\]

Integer addition in an overflow-free domain is generally commutative. However, `SET` and `ADD` do not commute:

```text
SET(10); ADD(3) -> 13
ADD(3); SET(10) -> 10
```

**Associative** means:

\[
(a \circ b) \circ c = a \circ (b \circ c)
\]

Ideal integer addition is associative. With floating-point `double`, addition is **not strictly associative** due to rounding.

**Idempotent** means:

\[
f(f(x)) = f(x)
\]

A `SET(10)` command at the same version can be value-idempotent. `ADD(10)` is not idempotent: retrying twice doubles the addition.

### 9.1. What Is Allowed to Change?

If there are only `ADD`s in a suitable algebraic structure with no overflow/other constraints, reordering can preserve the final result. With `SET`, `DELETE`, version checks, or conditional rules ("add only if ..."), reordering can alter outcomes.

Tests must model **rules for each operation kind**, not just pick convenient examples.

## 10. Per-Entity Ordering and Partitioning

A work-splitting scheme:

```text
group(entityId=101) -> worker A
group(entityId=202) -> worker B
group(entityId=303) -> worker C
```

If each worker applies commands in its group **in exact sequence**, independent groups can run concurrently.

Requirements to guarantee:

- One entity is never assigned to two simultaneous owners causing write races.
- Commands inside a group follow explicit sequence.
- No critical events are dropped.
- Duplicate events are never accidentally applied.
- Merged output follows contracted ordering or semantics.
- Memory/queues are bounded and worker failures handled.

### 10.1. More Partitions Do Not Automatically Increase Correctness

You can partition via:

```java
partition = Math.floorMod(Long.hashCode(entityId), partitions);
```

Yet hashing only assigns an owner; it does not preserve event sequence if upstream queues reorder messages. You still need dedicated **ordering, versioning, and deduplication** protocols.

### 10.2. Key-Ordered Is a Contract, Not Global Total Order

If two entities are independent, global total order across all events may be unnecessary. Forcing global total order cuts throughput and increases coordination.

If events involve cross-entity invariants (e.g., transferring funds between two accounts), grouping by a single entity may **not suffice**. You need an aggregate owner, transactions, or an explicit coordination protocol.

## 11. Java 17: Standalone Verification Program

We build **`ConcurrentDeterminismTests.java`** using only the JDK 17 standard library. It includes:

- `Command` with `eventId`, `entityId`, `sequence`, `SET`/`ADD` operation, and `operand`.
- A **sequential oracle** executing commands in sequence per entity.
- A **per-entity parallel** implementation processing groups on an executor.
- Testing across 4 worker counts and multiple input-shuffle seeds.
- Testing known final states, duplicate event IDs, sequence gaps, invalid inputs, and overflows.
- A test deliberately triggering a **lost update** using latches.
- A verification that `AtomicInteger.incrementAndGet()` fixes the atomic increment path.
- Timeouts and reading all `Future`s so worker exceptions are never swallowed.

**Test scope:** in-process command logic, not durable transactions across databases, queues, or networks. Parallel code handles each entity independently and does not promise atomic updates across two distinct entities.

## 12. Complete Java 17 Program

Save as **`ConcurrentDeterminismTests.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Random;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class ConcurrentDeterminismTests {
    private ConcurrentDeterminismTests() {}

    public enum Op {
        SET, ADD
    }

    public record Command(
            long eventId,
            long entityId,
            int sequence,
            Op operation,
            long operand
    ) {
        public Command {
            if (eventId <= 0 || entityId <= 0
                    || sequence <= 0 || operand < 0
                    || operation == null) {
                throw new IllegalArgumentException(
                        "Invalid Command"
                );
            }
        }
    }

    public record Result(
            Map<Long, Long> balances,
            long total
    ) {
        public Result {
            balances = Map.copyOf(
                    Objects.requireNonNull(balances)
            );
        }
    }

    private record EntityValue(
            long entityId,
            long balance
    ) {}

    // Normalize and validate independently of scheduling.
    private static Map<Long, List<Command>> normalize(
            List<Command> input
    ) {
        Objects.requireNonNull(input, "input");

        Map<Long, List<Command>> byEntity =
                new TreeMap<>();

        Set<Long> seenEventIds = new HashSet<>();

        for (Command command : input) {
            Objects.requireNonNull(command, "command");

            if (!seenEventIds.add(command.eventId())) {
                throw new IllegalArgumentException(
                        "Duplicate event ID"
                );
            }

            byEntity.computeIfAbsent(
                    command.entityId(),
                    ignored -> new ArrayList<>()
            ).add(command);
        }

        for (List<Command> group : byEntity.values()) {
            group.sort(
                    Comparator.comparingInt(
                            Command::sequence
                    )
            );

            for (int i = 0; i < group.size(); i++) {
                if (group.get(i).sequence() != i + 1) {
                    throw new IllegalArgumentException(
                            "Duplicate or missing sequence"
                    );
                }
            }
        }

        return byEntity;
    }

    // Simple reference interpreter, single-threaded.
    private static long foldCommands(
            List<Command> ordered
    ) {
        long value = 0L;

        for (Command command : ordered) {
            if (command.operation() == Op.SET) {
                value = command.operand();
            } else {
                value = Math.addExact(
                        value, command.operand()
                );
            }
        }

        return value;
    }

    // Totals merged by sorted keys; exact integer arithmetic.
    private static Result resultOf(
            Map<Long, Long> values
    ) {
        Map<Long, Long> sorted =
                new TreeMap<>(values);

        long total = 0L;
        for (long value : sorted.values()) {
            total = Math.addExact(total, value);
        }

        return new Result(sorted, total);
    }

    // Sequential oracle: straightforward calculation,
    // independent of worker completion order.
    public static Result sequential(
            List<Command> input
    ) {
        Map<Long, List<Command>> groups =
                normalize(input);

        Map<Long, Long> results = new TreeMap<>();

        for (Map.Entry<Long, List<Command>> entry
                : groups.entrySet()) {
            results.put(
                    entry.getKey(),
                    foldCommands(entry.getValue())
            );
        }

        return resultOf(results);
    }

    // Multiple entities run in parallel; commands of ONE
    // entity are folded sequentially by sequence.
    public static Result parallel(
            List<Command> input,
            int workers
    ) throws InterruptedException,
            ExecutionException {
        if (workers < 1 || workers > 64) {
            throw new IllegalArgumentException(
                    "workers must be in [1,64]"
            );
        }

        Map<Long, List<Command>> groups =
                normalize(input);

        ExecutorService executor =
                Executors.newFixedThreadPool(workers);

        try {
            List<Callable<EntityValue>> tasks =
                    new ArrayList<>();

            for (Map.Entry<Long, List<Command>> entry
                    : groups.entrySet()) {
                long entityId = entry.getKey();

                // Dedicated snapshot, nobody mutates inside task.
                List<Command> commands =
                        List.copyOf(entry.getValue());

                tasks.add(() -> new EntityValue(
                        entityId,
                        foldCommands(commands)
                ));
            }

            // Timeout so a bug never hangs tests forever.
            List<Future<EntityValue>> futures =
                    executor.invokeAll(
                            tasks, 10, TimeUnit.SECONDS
                    );

            Map<Long, Long> results = new TreeMap<>();

            for (Future<EntityValue> future : futures) {
                if (future.isCancelled()) {
                    throw new AssertionError(
                            "Parallel task timed out"
                    );
                }

                EntityValue value = future.get();

                if (results.put(
                        value.entityId(),
                        value.balance()
                ) != null) {
                    throw new AssertionError(
                            "Duplicate result entity"
                    );
                }
            }

            return resultOf(results);
        } finally {
            executor.shutdownNow();
        }
    }

    private static List<Command> sample() {
        return List.of(
                new Command(1, 101, 1, Op.SET, 10),
                new Command(2, 101, 2, Op.ADD, 3),
                new Command(3, 101, 3, Op.SET, 2),

                new Command(4, 202, 1, Op.ADD, 7),
                new Command(5, 202, 2, Op.ADD, 1),

                new Command(6, 303, 1, Op.SET, 4),
                new Command(7, 303, 2, Op.ADD, 9),

                new Command(8, 404, 1, Op.ADD, 2),
                new Command(9, 404, 2, Op.SET, 6)
        );
    }

    private static void assertSame(
            Result expected,
            Result actual,
            String context
    ) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    context
                    + "\nexpected=" + expected
                    + "\nactual=" + actual
            );
        }
    }

    // Vary input order and worker counts while keeping
    // event IDs and per-entity sequences intact.
    private static void testShufflesAndWorkers()
            throws Exception {
        List<Command> original = sample();

        Result oracle = sequential(original);

        Map<Long, Long> expectedBalances = Map.of(
                101L, 2L,
                202L, 8L,
                303L, 13L,
                404L, 6L
        );

        if (!oracle.balances().equals(expectedBalances)
                || oracle.total() != 29L) {
            throw new AssertionError(
                    "Sample oracle mismatch"
            );
        }

        int cases = 0;

        for (int workers : new int[]{1, 2, 4, 8}) {
            for (int seed = 0; seed < 25; seed++) {
                List<Command> shuffled =
                        new ArrayList<>(original);

                long effectiveSeed =
                        seed * 37L + workers;

                Collections.shuffle(
                        shuffled,
                        new Random(effectiveSeed)
                );

                Result sequentialShuffled =
                        sequential(shuffled);

                assertSame(
                        oracle, sequentialShuffled,
                        "Oracle changed for seed "
                                + effectiveSeed
                );

                Result actual =
                        parallel(shuffled, workers);

                assertSame(
                        oracle, actual,
                        "workers=" + workers
                                + ", seed=" + effectiveSeed
                );

                cases++;
            }
        }

        System.out.println(
                "Deterministic parallel cases: " + cases
        );
    }

    private static void expectRejected(
            Runnable action
    ) {
        boolean rejected = false;

        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }

        if (!rejected) {
            throw new AssertionError(
                    "Invalid input must be rejected"
            );
        }
    }

    private static void expectOverflow(
            Runnable action
    ) {
        boolean overflowed = false;

        try {
            action.run();
        } catch (ArithmeticException expected) {
            overflowed = true;
        }

        if (!overflowed) {
            throw new AssertionError(
                    "Overflow must be detected"
            );
        }
    }

    private static void testInvalidInput() {
        // Two events with distinct IDs yet duplicate sequence
        // for the same entity: reject.
        expectRejected(() -> sequential(List.of(
                new Command(11, 10, 1, Op.SET, 5),
                new Command(12, 10, 1, Op.ADD, 2)
        )));

        // Missing sequence 1: reject.
        expectRejected(() -> sequential(List.of(
                new Command(13, 10, 2, Op.ADD, 2)
        )));

        // Duplicate event ID across entities: reject.
        expectRejected(() -> sequential(List.of(
                new Command(14, 10, 1, Op.ADD, 2),
                new Command(14, 20, 1, Op.ADD, 2)
        )));

        expectRejected(() -> new Command(
                15, 10, 0, Op.ADD, 2
        ));

        // When sum exceeds long range, never wrap negative.
        expectOverflow(() -> sequential(List.of(
                new Command(
                        16, 10, 1, Op.SET,
                        Long.MAX_VALUE
                ),
                new Command(17, 10, 2, Op.ADD, 1)
        )));

        System.out.println(
                "Invalid/overflow cases: rejected"
        );
    }

    // Task illustrating a BUG: individual get/set are atomic,
    // yet the combined read-modify-write is NOT atomic.
    private static Runnable staleReadThenWrite(
            AtomicInteger counter,
            CountDownLatch bothRead,
            CountDownLatch release
    ) {
        return () -> {
            int observed = counter.get();

            bothRead.countDown();

            try {
                if (!release.await(
                        10, TimeUnit.SECONDS
                )) {
                    throw new AssertionError(
                            "Barrier did not open"
                    );
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(ex);
            }

            counter.set(observed + 1);
        };
    }

    private static void testControlledLostUpdate()
            throws Exception {
        ExecutorService pool =
                Executors.newFixedThreadPool(2);

        CountDownLatch bothRead =
                new CountDownLatch(2);
        CountDownLatch release =
                new CountDownLatch(1);

        AtomicInteger broken =
                new AtomicInteger(0);

        try {
            Future<?> first = pool.submit(
                    staleReadThenWrite(
                            broken, bothRead, release
                    )
            );

            Future<?> second = pool.submit(
                    staleReadThenWrite(
                            broken, bothRead, release
                    )
            );

            // Release only once BOTH have read 0.
            if (!bothRead.await(
                    10, TimeUnit.SECONDS
            )) {
                throw new AssertionError(
                        "Workers did not reach read point"
                );
            }

            release.countDown();

            first.get(10, TimeUnit.SECONDS);
            second.get(10, TimeUnit.SECONDS);

            if (broken.get() != 1) {
                throw new AssertionError(
                        "Failed to reproduce lost update schedule"
                );
            }

            // Fix by making the entire increment atomic.
            AtomicInteger correct =
                    new AtomicInteger(0);

            Future<?> fixed1 = pool.submit(
                    () -> {
                        correct.incrementAndGet();
                    }
            );

            Future<?> fixed2 = pool.submit(
                    () -> {
                        correct.incrementAndGet();
                    }
            );

            fixed1.get(10, TimeUnit.SECONDS);
            fixed2.get(10, TimeUnit.SECONDS);

            if (correct.get() != 2) {
                throw new AssertionError(
                        "Atomic increment failed"
                );
            }

            System.out.println(
                    "Controlled lost update: observed"
            );
            System.out.println(
                    "Atomic fix: verified"
            );
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }

    public static void main(String[] args)
            throws Exception {
        testInvalidInput();
        testControlledLostUpdate();
        testShufflesAndWorkers();

        System.out.println(
                "All concurrency/determinism checks passed"
        );
    }
}
```

## 13. How to Run and Read the Output

Requires JDK 17 or newer:

```bash
javac ConcurrentDeterminismTests.java
java ConcurrentDeterminismTests
```

Expected output:

```text
Invalid/overflow cases: rejected
Controlled lost update: observed
Atomic fix: verified
Deterministic parallel cases: 100
All concurrency/determinism checks passed
```

### 13.1. Is This a Test Framework Like JUnit?

No. This is a **standalone test harness** using `main` and `AssertionError` to learn the mechanics. In real projects, integrate each test into JUnit or your chosen framework, with CI and test reporting.

### 13.2. Why Is `testControlledLostUpdate` More Reliable Than `sleep`?

Both tasks execute:

```text
read broken=0
signal bothRead
await release
write observed+1
```

The test thread opens `release` only when **both tasks have signaled they read**. Hence both write 1. We **deliberately constructed a failing schedule** instead of waiting for a random scheduler.

**Caution:** `AtomicInteger` here clarifies only that `get()` and `set()` **individually** are atomic, while `get → add → set` is not a single atomic operation. It does not prove arbitrary `AtomicInteger` usage safeguards multi-field invariants.

### 13.3. Why Does `incrementAndGet` Yield 2?

Both tasks call an atomic increment. After `Future.get()` finishes for both, we verify the final state is 2. That verifies this test's contract, without implying a complex multi-field system is automatically transactional.

### 13.4. Why Shuffle Input Order?

`Collections.shuffle` alters the **delivery order of commands into the pipeline**, while preserving `eventId`, `entityId`, `sequence`, and operands.

The lesson's contract is:

```text
Commands per entity must be applied
by sequence, not by input position.
```

Thus results must be invariant under shuffling. If a business source defines order by input position, change tests accordingly; never assume every input is permutation-invariant.

### 13.5. Why Does `normalize` Check Both Gaps and Duplicates?

Two commands:

```text
entity=101, seq=1
entity=101, seq=3
```

cannot assume `seq=2` is safe to skip. If business rules require a contiguous prefix, reject or buffer until complete per policy.

If two commands share `seq=1`, reject duplicates or deduplicate by event ID and payload under a clear contract. **Sorting** alone cannot fix duplicate sequences.

### 13.6. Why Does `Map.copyOf` Work Here?

Keys are `Long`; values are `Long`, both immutable. `Result` exposes no mutable arrays or objects.

If changed to:

```java
Map<Long, long[]> state;
```

`Map.copyOf` is still a **shallow copy**: callers can mutate inner `long[]` arrays. Snapshot isolation tests must add defensive copies or ownership protocols.

### 13.7. Why Does `parallel` Call `Future.get()`?

A task can throw `ArithmeticException`, `IllegalStateException`, or `AssertionError`. If you only call `executor.submit(task)` and ignore `get`, exceptions in workers can go unobserved on the test thread.

`Future.get()` surfaces exceptions as test outcomes and provides the completion/visibility guarantees needed for results.

### 13.8. Why Does `invokeAll` Use a Timeout?

A regression can make a task never finish. `invokeAll(tasks, timeout, unit)` returns futures where unfinished tasks are cancelled. The example checks `isCancelled()` and fails.

This **does not guarantee terminating all running code immediately**: tasks blocked in native I/O or ignoring interrupts may not stop right away. CI still needs job-level timeouts, leak checks, and proper cleanup.

### 13.9. Limitations of This Test Harness

The tests above:

- Do not cover every possible interleaving.
- Do not model multiple JVM processes or databases.
- Do not prove exactly-once network delivery.
- Do not check out-of-process side effects.
- Do not measure performance.
- Do not guarantee another runtime/hardware lacks bugs.
- Do not replace model checking or deep JMM audits.

They provide **clear oracles, seeds, forced schedules, assertions, and timeouts** as a foundation for systematic testing.

## 14. How Many Passing Runs Are Enough?

There is no magic number like "1,000 passes proves it is right". The probability of triggering a race can be tiny or depend on conditions the test never creates.

A stress test:

```text
for each configuration:
    repeat N runs
    vary seed
    vary worker count
    vary partitions
    record failures and diagnostics
```

expands detection odds, yet:

\[
P(\text{no failure in }N\text{ runs})
\]

depends on the failure probability under **the actual schedule distribution produced by the test**, rather than yielding a universal proof.

If runs were independent with failure probability \(p\), the probability of missing the bug would be:

\[
(1-p)^N
\]

That is only a **simplified probability model**. Runs on identical hardware, with identical schedule biases and configurations, are rarely truly independent.

### 14.1. Configuration Coverage Matters More Than Merely Raising `N`

Vary:

- Worker counts `1,2,4,8`.
- Batch sizes and partition counts.
- Sorted, reverse-sorted, and shuffled inputs.
- Contention levels on the same keys.
- Dataset sizes and skew.
- Supported JVMs/JDKs/GCs/CPUs.
- Exception/cancellation/retry paths.
- Empty and pre-populated initial states.
- Sequence gaps and duplicates.

Intentional variations usually uncover far more bugs than repeating one overly simple scenario.

## 15. When Multiple Workers Update the Same Key

Buggy example:

```java
Map<Long, Long> balances = new HashMap<>();

// Concurrently across multiple threads:
long old = balances.getOrDefault(entityId, 0L);
balances.put(entityId, old + delta);
```

`HashMap` is not designed for unsynchronized concurrent mutation; both correctness and structural integrity can break.

Switching to `ConcurrentHashMap` while still doing:

```java
long old = map.getOrDefault(key, 0L);
map.put(key, old + delta);
```

can still lose updates due to **non-atomic read-modify-write**.

If per-key addition applies:

```java
ConcurrentHashMap<Long, Long> map =
        new ConcurrentHashMap<>();

map.merge(key, delta, Math::addExact);
```

merging for a single key has atomic update semantics per `ConcurrentHashMap`'s contract, when used properly without side effects in the remapping function.

### 15.1. Yet `merge` Does Not Solve Everything

- If business logic mixes sequenced `SET` and `ADD`, merging additions cannot preserve sequence order.
- If invariants span two entities, per-key atomicity is insufficient.
- If duplicate events retry, `merge` can still double-add.
- If `delta` can overflow, enforce `Math.addExact` or suitable numeric bounds.
- If a stable snapshot of the whole map is needed, implement a separate snapshot protocol.

**Per-key correctness tests do not replace cross-key invariant tests.**

## 16. Determinism Differs from Task Submission Order

`ExecutorService` does not promise tasks **complete in submission order**. For example:

```text
submit A
submit B

finish B
finish A
```

is normal.

`invokeAll` returns `Future`s in the input collection's task order per contract, yet **that does not mean tasks execute sequentially**. Never treat `Future.get` order as proof of execution order.

### 16.1. Separate Processing from Result Emission

A sound pipeline:

```text
parallel compute -> results keyed by ID
          |
          v
sort keys / stable merge
          |
          v
serialize output
```

If output is a `Map`, `Map.equals` ignores iteration order. If the API emits an ordered JSON array or CSV, test the **output sequence** directly.

### 16.2. Never Use `HashMap` Iteration Order as Published Order

`HashMap` makes no iteration-order guarantee. JDK versions, data, hash collisions, and map resizing can alter order.

If canonical output is needed:

```java
Map<Long, Long> sorted =
        new TreeMap<>(results);

for (Map.Entry<Long, Long> entry : sorted.entrySet()) {
    // encode in deterministic key order
}
```

**Canonicalization must cover full serialization**, including number formatting, character encoding, field order, and schema version when byte-exactness is required.

## 17. Floating-Point Reduction: Arithmetically Valid Yet Not Bitwise Identical

IEEE 754 floating-point rounds on every operation. An intuitive example:

\[
(10^{16} + (-10^{16})) + 1 = 1
\]

yet:

\[
10^{16} + ((-10^{16}) + 1)
\]

can become \(0\) in `double` because \(-10^{16}+1\) loses the `1` to precision limits.

Hence:

```text
sum(chunk A) + sum(chunk B)
```

can differ bitwise from:

```text
sum(all elements in original order)
```

when changing chunk splits or reduction trees.

### 17.1. Two Result Contracts

**Approximate numerical reproducibility:**

```text
abs(actual - expected)
    <= absoluteTolerance
    + relativeTolerance * abs(expected)
```

Appropriate if the app permits bounded rounding error grounded in the domain.

**Bitwise reproducibility:**

```text
Double.doubleToRawLongBits(actual)
    == Double.doubleToRawLongBits(expected)
```

Required when replay/auditing/checksums demand identical bits, including handling `-0.0`, NaN payloads, and edge cases per contract.

### 17.2. A Comparator Broken for `NaN`

```java
Math.abs(actual - expected) < 1e-9
```

behaves wrongly when a value is `NaN`: the comparison evaluates to `false` or can distort checks. `Infinity` and near-zero expectations also need rules.

Illustrative helper:

```java
static boolean approximatelyEqual(
        double actual,
        double expected,
        double absTolerance,
        double relTolerance
) {
    if (Double.isNaN(actual)
            || Double.isNaN(expected)) {
        return false;
    }
    if (actual == expected) {
        return true; // Includes matching Infinity.
    }
    if (!Double.isFinite(actual)
            || !Double.isFinite(expected)) {
        return false;
    }
    if (absTolerance < 0 || relTolerance < 0) {
        throw new IllegalArgumentException(
                "Negative tolerance"
        );
    }

    double difference = Math.abs(actual - expected);
    double scale = Math.max(
            Math.abs(actual),
            Math.abs(expected)
    );

    return difference <=
            absTolerance + relTolerance * scale;
}
```

This is a simple template; choosing tolerances properly depends on magnitudes, operation counts, data sources, and business rules. The formula can overflow on extreme `double` values; rigorous numerical tests require dedicated analysis.

## 18. Building Reproducible Floating Reductions

To keep bits stable across varying worker counts:

1. Fix **logical input order**.
2. Fix **chunk splitting** independently of worker count.
3. Fix the computation inside each chunk.
4. Fix the merge tree across chunk results.
5. Avoid uncontracted optimizations/reassociations; control FMA/`NaN` if relevant.
6. Test across supported JDKs/hardware/runtimes.

Example:

```text
N = 12
fixed chunk size = 4

chunk0 = [0..3]
chunk1 = [4..7]
chunk2 = [8..11]

parallel compute chunks
       |
       v
merge in index order:
  chunk0 -> chunk1 -> chunk2
```

Worker counts can vary from 1 to 8 while chunk boundaries and merge order stay fixed.

**Note:** computing totals from partial sums in a fixed order defines the result by **that exact algorithm**, not necessarily element-by-element sequential addition. Test oracles must reflect the chosen contract.

### 18.1. Pairwise and Kahan Summation

Pairwise reduction or compensated summation like Kahan reduces error in many scenarios. Yet changing order/chunks can still alter bitwise results.

**Numerical accuracy** and **bitwise reproducibility** can complement each other, yet are not synonymous.

### 18.2. Must Results Always Be Bitwise Identical?

No. For analytics reporting averages, relative tolerance may suffice. For deterministic simulation replay or authoritative state hashes, bitwise reproducibility may be mandatory.

State the goal upfront before building tests to avoid false positives or missed discrepancies.

## 19. Integer Sums: Overflow Also Breaks Contracts

In Java `long`, ordinary addition **wraps modulo \(2^{64}\)** by language semantics. For money or hard caps, wrapping negative breaks business rules.

Use:

```java
long total = Math.addExact(total, value);
```

to reject overflows, or use `BigInteger`/decimal types if the numeric domain requires larger values.

### 19.1. Additions Valid at the End Can Still Overflow Mid-Way

Suppose values:

```text
Long.MAX_VALUE
1
-1
```

The final mathematical sum fits in range, yet adding in one order can overflow transiently. If the contract states "no intermediate addition may overflow", order affects rejection.

If the contract checks only the final exact mathematical sum, use a **wider accumulator** (e.g., `BigInteger`) or an equivalent algorithm. Never silently change semantics when parallelizing.

### 19.2. Boundary Domain Tests

Include:

```text
0
1
-1 if permitted by domain
Long.MAX_VALUE
Long.MIN_VALUE
MAX + 1
MIN - 1
combinations with intermediate overflow
```

The demo intentionally restricts operands to non-negative values and catches overflow via `Math.addExact`; that is **one contract choice**, not mandatory for all DOP systems.

## 20. Testing Linearizability: Don't Check Only the Final Map

Suppose a concurrent API has:

```text
put(k, v)
get(k)
remove(k)
```

Linearizability requires finding a sequential ordering of operations consistent with:

- Data structure semantics.
- Real-time order of **non-overlapping operations**.

If a `put` completes before a `get` starts, `get` must reflect it. If two operations overlap in time, multiple orderings may be valid.

### 20.1. Operation History

A test might record:

```text
thread A:
  invoke put(k,1) at t1
  return success at t4

thread B:
  invoke get(k) at t2
  return 0 at t3
```

Because `get` **overlaps** with `put`, `get=0` can be valid depending on initial state and semantics.

However:

```text
put(k,1) returns success before get(k) starts
get(k) returns 0
```

violates linearizability in a key-value store lacking special stale-read allowances.

### 20.2. Recording History Does Not Prove Linearizability by Itself

A checker is needed to search for valid serializations obeying real-time order and the state-machine specification. On long histories, searching for linearizations can be expensive.

Tools like **Lincheck** assist in testing concurrent data structures via scenarios and consistency models, though you must match library/version/API rules. They do not replace business-level validation or distributed data testing.

## 21. JCStress: Probing Outcomes Permitted by the JMM

**JCStress** is a Java concurrency testing tool useful for declaring shared state, multiple actors, and outcomes permitted or forbidden under the Java Memory Model.

Conceptual scenario:

```text
Shared state:
  x = 0
  y = 0

Actor A:
  x = 1
  read y -> r1

Actor B:
  y = 1
  read x -> r2
```

Allowed outcome pairs **depend** on whether `x` and `y` are plain, `volatile`, atomic, or synchronized.

A JCStress test classifies outcomes:

```text
ACCEPTABLE
FORBIDDEN
ACCEPTABLE_INTERESTING
```

and executes vast numbers of schedules on a target runtime.

### 21.1. Never Label a JMM Outcome "Forbidden" Without Analysis

If two variables are plain non-volatile fields, compiler/hardware reordering and visibility effects can surface surprising pairs. Do not infer from sequential intuition alone that a pair is forbidden by the JMM.

Check **the JMM and exact actor test design** before drawing conclusions.

### 21.2. JCStress Is Not Part of the Standard JDK

The Java 17 example in this lesson uses pure JDK. Using JCStress requires separate dependencies/harnesses, compatible versions, and adequate runtime/hardware resources.

Observing zero forbidden outcomes is **bounded empirical evidence**, not formal proof across all JDKs, CPUs, and schedules.

## 22. Deadlock, Livelock, and Starvation

Three liveness bugs where data is not necessarily corrupted yet the system **fails to finish**.

**Deadlock:** two or more threads wait forever on resources held by each other.

```text
T1: holds lock A -> waits for B
T2: holds lock B -> waits for A
```

**Livelock:** threads continually change state or retry without making useful progress.

**Starvation:** one thread goes unserved for a long period even while overall throughput remains positive.

### 22.1. Use Timeouts, Yet Never Equate Timeout with Deadlock

A slow test can stem from:

- GC pauses.
- CPU contention.
- Slow I/O.
- Worker starvation.
- True deadlock.
- Resource leaks.
- Overloaded CI hosts.

On timeout, capture diagnostics: thread dumps, lock ownership, queue depths, task IDs, and start timestamps. Never automatically assume `TimeoutException == deadlock`.

### 22.2. Lock Ordering

When two locks are needed simultaneously:

```text
lock(course 10)
lock(course 20)
```

enforcing a canonical order by ID reduces deadlock risk. Tests should update two entities in opposite input orders, especially in resource-transfer operations.

### 22.3. Reasonable Bounded Timeouts

Tests should enforce:

- Latch/barrier timeouts.
- Future wait timeouts.
- Executor shutdown and liveness checks where needed.
- CI job-level timeouts.
- Slow-run diagnostics.
- Never relying on `Thread.stop()` or arbitrary thread killing inside internal tests.

## 23. Retries, Duplicates, and Idempotency

A worker can process an event and crash **before acknowledgment**. The broker redelivers:

```text
E101: ADD(5)
E101: ADD(5) // retry with same eventId
```

Adding both yields wrong final state even if the code is thread-safe and race-free.

Test:

1. Event arriving once.
2. Same `eventId` arriving twice with identical payload.
3. Same `eventId` arriving twice with differing payloads.
4. Events arriving out of order.
5. Missing event delivered later.
6. Crash after commit before acknowledgment.
7. Two workers attempting to commit the same `eventId` concurrently.

### 23.1. In-Memory `HashSet` Is Not Durable Deduplication

An in-process `Set<Long>` can block duplicates temporarily, yet restarts wipe it unless persisted.

For durable side effects, commit receipts/dedup markers in the same transaction or an equivalent consistent protocol if exactly-once business effects are required.

### 23.2. Retry Tests Must Check Outcomes

Matching final totals is not enough; verify:

```text
E101 first time -> APPLIED
E101 retry      -> ALREADY_APPLIED
E101 same ID, different payload -> CONFLICT
```

If your API uses a different design, assert against its contract. Never substitute "same total" for an event-application record.

## 24. Cancellation, Interruption, and Partial Results

In Java, `Thread.interrupt` is a **cooperative** cancellation request; it does not guarantee instant termination of arbitrary tasks.

A 100-entity batch might be in a state where:

- 60 tasks finished.
- 20 are running.
- 20 haven't started.
- One task failed.

The system must choose:

**All-or-nothing:** publish no new aggregates until the whole batch validates.

**Partial outcome:** publish permitted items with detailed per-item statuses.

**Resume/checkpoint:** persist committed progress and resume from the right marker.

### 24.1. Never Publish Half-Finished State

If workers write directly into shared SoA arrays and task 61 fails, readers could observe a half-updated batch.

One alternative:

```text
compute into private buffers
       |
       v
validate all results
       |
       v
publish one immutable snapshot
```

If incremental updates are needed, define **partial commit boundaries** and reader semantics explicitly.

### 24.2. Test Cancellation at Awkward Points

- Right before publication.
- After a task finishes yet before `Future.get`.
- Mid-way while updating two columns.
- While a worker holds a lock.
- Between DB commit and message acknowledgment.
- When queues are full or under backpressure.
- When retried tasks reuse event IDs.

Verify cleanup, no leaked locks/buffers, and no duplicate side effects.

## 25. Testing Immutable Snapshots and Atomic Publication

Suppose:

```java
record Snapshot(
        long version,
        Map<Long, Long> totals,
        Map<Long, Long> versions
) {}
```

An `AtomicReference<Snapshot>` publishes only **complete** snapshots:

```java
Snapshot one = reference.get();
long total = one.totals().get(entityId);
long version = one.versions().get(entityId);
```

Readers grab **one snapshot handle**; writers construct a new object and CAS or set once.

### 25.1. A Useful Test

1. Writer continuously publishes `Snapshot(version=n, value=n*2)`.
2. Reader continuously grabs **a single reference**.
3. Assert `value == version*2` within that snapshot.
4. Contrast with publishing `version` and `value` through **two separate references**.
5. Test that old snapshots stay unchanged after new commits.

Checking only the final snapshot after the writer stops misses fractured reads occurring mid-update.

### 25.2. `Map.copyOf` Is Not Deep Immutability

If a snapshot holds:

```java
Map<Long, int[]> mutableArrays;
```

callers can still mutate the arrays. Tests must try keeping an alias before publication and mutating after publication, or clone data properly.

**Snapshot immutability is a property of the whole object graph and ownership**, not merely `final` fields.

## 26. SoA: Every Column Must Share Row and Version

In **Structure of Arrays (SoA)**:

```text
entityIds[]   long
positionX[]   double
positionY[]   double
velocityX[]   double
velocityY[]   double
```

Invariant:

```text
entityIds[i]
positionX[i], positionY[i]
velocityX[i], velocityY[i]
```

all belong to the same entity at index `i`.

### 26.1. Permutation Tests

When sorting by entity ID, apply **the same permutation** to every column. Tests can keep an oracle:

```text
id -> immutable tuple(x,y,vx,vy)
```

and compare after sorting. Never compare only `sum(positionX)`, because many wrong permutations keep identical sums.

### 26.2. Swap-Remove Tests

Suppose deleting the entity at slot 2 moves the last entity into slot 2. Verify:

- All columns swapped accordingly.
- `idToSlot` for the moved entity updated.
- Deleted entity's ID is no longer found.
- `size` decremented properly.
- Old cached slots are invalidated when layout version changes.
- Readers holding old snapshots never see mutable new state if snapshots are promised.

### 26.3. False Sharing and Correctness Tests

Two workers writing distinct elements on the same cache line can cause **false sharing** slowdowns without causing data races if indices are disjoint and memory semantics are sound.

Therefore separate:

```text
correctness tests -> is data wrong or racy?
performance tests -> does cache-line contention slow things down?
```

Never treat a fast or slow benchmark as proof of thread safety.

## 27. ECS: Phase Boundaries and Entity Ownership

In **Entity–Component–System (ECS)**, multiple systems can read/write shared components:

```text
PhysicsSystem   -> Position
CollisionSystem -> Position / Health
RenderSystem    -> Position
```

If Physics writes `Position` while Render reads it, you risk:

- Data races.
- Torn position states between ticks.
- Entity ID/slot mappings shifting mid-read on swap-remove.
- Results depending on undefined update order.

### 27.1. Phase-Based Testing

A schedule:

```text
Phase 1: read prior snapshot
Phase 2: parallel compute next components
Phase 3: barrier
Phase 4: publish next snapshot
Phase 5: consumers render/query
```

Tests:

1. Render never observes next state before the barrier.
2. All components of an entity share the same tick/version.
3. Entities added/removed in permitted phases never corrupt slot mappings.
4. Any worker failing before publish exposes no partial next state.
5. Same inputs and tick order replay identical results at the promised determinism level.

### 27.2. Scheduler Dependency Graphs

If System B reads data System A writes, enforce a dependency edge:

```text
A -> B
```

If A and B have disjoint read/write sets, they can run in parallel.

Test the scheduler across multiple **valid** topological orderings of the dependency graph; outputs must match if the contract claims order independence. If two systems fail to commute, fix the graph or update model.

## 28. Never Compare Results Using Only One Checksum

A checksum/hash helps when sweeping many configurations:

```text
seed=123, workers=8, stateHash=...
```

Yet two distinct states can collide to the same hash, and a non-canonical hash changes with iteration order.

In small unit tests, **compare fields directly** or canonicalized full snapshots.

For large states:

1. Canonicalize entity and field ordering.
2. Serialize under an explicit schema/version.
3. Hash the canonical bytes.
4. On hash mismatch, compute key/field diffs.
5. When high assurance is needed, never treat an unanalyzed hash as absolute proof.

### 28.1. Hashes and Floating-Point

If state contains `double`, define policies:

- Bitwise vs. tolerance?
- How are `NaN` and `-0.0` handled?
- Are `NaN` payloads canonicalized before hashing?
- Does the algorithm permit varying reduction order?

You cannot claim a "deterministic hash" until encoding order and numeric semantics are specified.

## 29. Database-Level and Distributed-Service Testing

Many concurrency bugs never appear in pure-Java unit tests:

- Two transactions claiming the last seat in a course.
- `READ COMMITTED` mixing reads across two snapshots.
- Slow projections mixing stale and fresh report data.
- Outbox events published twice after relay crashes.
- CDC connectors restarting and replaying offsets.
- Consumers processing event v6 before v5.
- Projection rebuilds interrupted mid-publication.
- Cache invalidations racing with stale readers.

### 29.1. Fault Injection Must Hit the Right Boundaries

Inject faults along:

```text
T0: validate command
T1: begin transaction
T2: update authoritative rows
T3: insert outbox
T4: commit DB
T5: publish to queue
T6: acknowledge client
T7: update projection
T8: persist checkpoint
```

Inject crashes/retries at each boundary and compare:

- Authoritative source state.
- Event receipt/idempotency tables.
- Outbox backlogs.
- Projection checkpoints.
- Emitted side effects.
- Cache read behavior.

Never call the entire chain "one transaction" when only T1–T4 actually execute inside the database transaction.

### 29.2. Eventual Consistency Needs Deadline-Bounded Assertions

An async projection test should usually avoid:

```java
Thread.sleep(200);
assertEquals(expected, projection.get());
```

because 200 ms never guarantees the worker finished.

Instead, **poll on a condition** within a deadline:

```text
until projection checkpoint >= target
or timeout
```

Even then, a high checkpoint does not always mean every event was processed if gaps are allowed. Require **contiguous progress** contracts or per-event-ID conditions.

### 29.3. Determinism Across Processes

Two processes can differ in:

- JDK/CPU.
- Source partitions and offsets.
- Clocks.
- Random seeds.
- Config/feature flags.
- Cached data.
- Local timezones/locales.
- Schema versions.
- Floating-point algorithms.
- Error recovery paths.

If bitwise/semantic replay is the goal, persist **all outcome-affecting conditions**, not just the input command list.

## 30. Property-Based and Metamorphic Testing

**Property-based tests** generate structured data and assert invariants. For a command engine, a generator should:

1. Generate valid entity IDs.
2. Generate contiguous per-entity sequences.
3. Generate `SET` and `ADD` within value domains.
4. Generate unique event IDs.
5. Compute sequential oracle baselines.
6. Shuffle inputs and vary worker counts.
7. Compare outputs per contract.

### 30.1. Metamorphic Properties

When expected outputs for huge inputs are hard to compute, check relations:

**Permutation invariance:** when order is determined by sequence, shuffling inputs preserves the final map.

**Worker-count invariance:** scaling from 1 to 8 workers preserves final per-key state.

**Partition invariance:** if partitioning preserves per-entity order, changing partition count preserves semantic results.

**Idempotency:** repeating the same event ID creates no second side effect when contracted.

**Snapshot immutability:** reading an old snapshot after updates yields identical values.

**Locality independence:** changing AoS/SoA layouts without altering logical representation produces identical outputs.

### 30.2. Properties That Do Not Always Hold

Never apply `permutation invariance` to an event stream **ordered by arrival** lacking explicit sequence numbers.

Never require bitwise float sum equality when the algorithm permits arbitrary reduction order.

If an operation spans multiple entities, processing each entity independently may not match the oracle.

**A property must follow from the contract, not from wishful thinking to make tests pass.**

### 30.3. Shrinking

When large inputs fail, property-based frameworks can shrink down to:

```text
2 entities
3 commands
2 threads
1 particular interleaving
```

A small test case is far easier to explain than a 100,000-event failure. Under concurrency, shrinking must preserve **all failure-inducing conditions**, including dependencies and interaction schedules.

## 31. Test Generators and Reproducible Seeds

A failure report should include at least:

```text
testName
seed
input generator version
generated input or saved case path
worker count
partition count
batch size
JDK/JVM version
OS/CPU/config
snapshot/checkpoint
expected result
actual result
exception/thread dump if any
```

### 31.1. Why Seeds Alone Are Not Enough

Identical seeds with updated generator code produce different inputs. Identical inputs with different schedulers produce different interleavings.

Therefore save the **generated input** and, if possible, **operation/barrier/scheduling checkpoint traces** to aid reproduction.

### 31.2. Keep Wall-Clock Timestamps Out of Oracles

If an algorithm stamps `Instant.now()` onto events and tests compare byte-exact outputs, two runs differ even when concurrent logic is right.

Inject clocks as dependencies:

```java
Clock clock = Clock.fixed(
        Instant.parse("2026-01-01T00:00:00Z"),
        ZoneOffset.UTC
);
```

This uses an injectable `Clock`; in complete code, import `java.time.Clock`, `Instant`, and `ZoneOffset`.

Likewise, inject `Random`/ID providers rather than calling hidden non-determinism on hot paths when tests need reproducibility.

## 32. Never Couple Tests to Meaningless Timings

A weak test:

```java
long started = System.nanoTime();
runParallel();
assertTrue(System.nanoTime() - started < threshold);
```

Latency varies with CI load, JIT warmup, GC, and CPU scaling. Tight thresholds make tests flaky and **prove nothing about concurrent correctness**.

Separate:

**Correctness suite:** assert state/outcomes/invariants, generous liveness deadlines, controlled interleavings.

**Performance suite:** benchmarks with warmup, multiple forks, stable hosts, and dedicated metrics.

### 32.1. JMH Is Not a Concurrency Correctness Checker

JMH measures JVM throughput/latency under benchmark conditions. It **does not** verify linearizability or JMM outcomes.

A buggy implementation can be very fast. Never pick it merely for high benchmark `ops/s`.

### 32.2. Stress Tests Do Not Replace Invariant Specifications

Stress tests catch only bugs that assertions look for. If a test never checks for duplicate emails or drifting totals, it can pass even while those bugs occur.

## 33. Concurrency Testing CI Pipeline

A layered design:

| Layer | Goal | When It Runs |
| --- | --- | --- |
| Unit pure transformations | Oracles, boundaries, invalid inputs | Every commit |
| Controlled interleaving tests | Lost updates, publication, ordering | Every commit |
| Multi-worker property tests | Shuffles/seeds/partitions | Every commit or nightly |
| JCStress/Lincheck scenarios | JMM / concurrent object histories | Nightly or release |
| Database isolation integration | Locks, write skew, transactions | Integration CI |
| Fault injection | Crashes/retries/outbox/checkpoints | Staging/nightly |
| End-to-end load | Throughput, P95/P99, lag | Performance environment |
| Long-running soak | Leaks, starvation, rare interleavings | Scheduled/soak environment |

Not every suite must run on every pull request. What matters is balancing **risk and detection capability** appropriately.

### 33.1. Failures Must Be Categorized

When a test fails:

- **Wrong result:** wrong invariant/value/ordering.
- **Safety violation:** unauthorized/duplicate effect, negative counts, invalid state.
- **Liveness failure:** timeout, suspected deadlock/starvation.
- **Infrastructure:** CI resource exhaustion, dead network/test service.
- **Nondeterministic specification:** test expects something stricter than the contract.
- **Performance regression:** worse latency/throughput with intact semantics.

Never slap a "flaky" label on an uninvestigated race bug and ignore it.

## 34. Test Matrix by Data Characteristics

| Dimension | Cases to Try | Bugs Exposed |
| --- | --- | --- |
| Worker count | 1,2,4,8, more than entity count | Partitioning/races/ordering |
| Input order | sorted, reversed, shuffled | Arrival-order dependence |
| Event type | `SET`, `ADD`, mixed | Non-commutativity |
| Sequence | contiguous, gaps, duplicates | Drops/reordering |
| Event identity | unique, retries, same ID different payload | Idempotency/conflicts |
| Entity skew | uniform, single hot key | Contention/starvation |
| Numeric range | 0, near max, overflow | Wrapping/precision |
| Snapshot lifecycle | old/new readers | Fractured reads/alias mutations |
| Cancellation | before/after publish | Partial state/resource leaks |
| Transport | out-of-order, duplicate, delayed | Replay/checkpoints |
| Layout | AoS, SoA, reordered slots | Alignment/cached slots |
| Floating reduction | fixed/random chunk sizes | Bitwise drift |

**Use the matrix to pick meaningful cases**, not necessarily taking the Cartesian product across all dimensions.

## 35. Common Mistakes

**1. Running two threads once and declaring thread safety.** Gives no evidence of covering tricky schedules.

**2. Asserting only no exceptions.** Results may lose updates or duplicate effects.

**3. Treating `Random` seed as scheduler seed.** Two independent sources of non-determinism.

**4. Using `sleep()` to force thread ordering.** Establishes no reliable happens-before guarantee.

**5. Using latches without timeouts.** A failing task can hang CI indefinitely.

**6. Submitting tasks without calling `Future.get()`.** Exceptions in workers can go unnoticed.

**7. Assuming `volatile counter++` is atomic.** Read-modify-write still drops updates.

**8. Using `ConcurrentHashMap` `get` then `put`.** Two separate calls do not form an atomic update.

**9. Checking only final counts.** Misses wrong ordering, duplicate side effects, and torn snapshots.

**10. Using the concurrent implementation with 1 worker as the sole oracle.** Baseline and candidate can share bugs.

**11. Sorting outputs by thread completion time.** Alters business ordering.

**12. Catching sequence gaps and silently skipping them.** Applies incomplete state.

**13. Assuming all additions commute/reassociate.** `double`, overflows, and side effects have different semantics.

**14. Comparing `double` with arbitrary tolerances.** Can hide large domain errors.

**15. Requiring bitwise equality when contract promises only tolerance.** Causes false failures.

**16. Using `HashMap` iteration order as canonical output.** Order is not guaranteed.

**17. Copying a `Map` while keeping mutable array values.** Old snapshots mutate via aliases.

**18. Publishing SoA columns separately.** Readers can mix versions.

**19. Using cached ECS slots after swap-remove.** Can update the wrong entity.

**20. Believing single atomic increments guard cross-field invariants.** Transactions or aggregate snapshots are needed.

**21. Firing side effects inside a CAS retry loop.** Failed CAS retries send duplicates.

**22. Relying on an in-memory event ID Set for durable idempotency.** Restarts wipe dedup state.

**23. Auto-retrying deterministic exceptions forever.** Causes infinite loops.

**24. Assuming timeouts always mean deadlocks.** Classify and gather diagnostics.

**25. Assuming `shutdownNow` instantly stops all workers.** Interruption is cooperative.

**26. Testing only algorithms without parse/queue/commit boundaries.** Bugs often hide in delivery/checkpoints.

**27. Treating JMH throughput as proof of correctness.** Performance and semantics are independent.

**28. Discarding failing inputs.** Changes to seeds/generators/JDKs/schedules hinder reproduction.

**29. Checking only hashes without per-entity diffs.** Hard to debug and risks masking collisions.

**30. Ignoring data ownership when migrating AoS to SoA.** Layout changes do not eliminate data races.

## 36. Practice Exercises

### 36.1. Exercise 1 — Classify the Failures

A parallel pipeline exhibits:

```text
A. Final counter = 999 instead of 1000
B. Final counter = 1000 yet output list order reversed
C. Final double sum differs by 1 ULP
D. Runs endlessly without terminating
E. Two emails sent for the same event
```

Classify each by thread safety, order contract, numerical determinism, liveness, and idempotency. For each, write an assertion and state whether it is definitely a bug.

### 36.2. Exercise 2 — Controlled Lost Update

Using two workers and `CountDownLatch`:

1. Have both read 0.
2. Wait until both have read.
3. Open the barrier.
4. Both write 1.
5. Assert the broken state matches the forced schedule.
6. Switch to `incrementAndGet`.
7. Assert 2 without relying on random race scheduling.

Explain why `Thread.sleep` cannot replace a barrier.

### 36.3. Exercise 3 — Run the Java 17 Code

With `ConcurrentDeterminismTests`:

1. Compile/run and record output.
2. Test 1, 2, 4, 8 workers.
3. Increase seed count to 100.
4. Add entity 505 with two `SET` and `ADD` commands.
5. Permute input order and verify the oracle stays unchanged.
6. Intentionally delete sequence sorting and watch tests fail.
7. Add tests for sequence gaps and duplicate sequences.

### 36.4. Exercise 4 — Independent Oracle

Write a reference interpreter **without calling `parallel`**:

- Accept a command list.
- Group by entity.
- Sort by sequence.
- Validate event IDs.
- Fold each entity.
- Return map and total.

Compare it with a `ConcurrentHashMap.merge` implementation when commands contain only `ADD`. Explain why that implementation cannot directly handle interleaved `SET`s.

### 36.5. Exercise 5 — Floating-Point Nondeterminism

Data:

```text
[1e16, -1e16, 1.0]
```

1. Compute under both groupings.
2. Compare using `==` and raw bits.
3. Design a fixed-chunk reduction.
4. Vary worker counts while holding chunk boundaries fixed.
5. Pick a suitable tolerance when bitwise equality is not needed.
6. State limitations of Kahan/pairwise under reproducibility requirements.

### 36.6. Exercise 6 — Lost Updates and Cross-Field Invariants

A snapshot holds:

```text
enrolledCount
finishedCount
```

Invariant:

```text
0 <= finishedCount <= enrolledCount
```

Two workers increment the two fields separately via `AtomicInteger`.

1. When can a reader see `finished>enrolled`?
2. Why is per-field atomic increment insufficient?
3. Design an `AtomicReference<Snapshot>` with a single CAS.
4. Write a concurrent reader test asserting the invariant from **one handle**.
5. If snapshots hold arrays, how must aliases be handled?

### 36.7. Exercise 7 — Tick-Based ECS Updates

An ECS with `Position`/`Velocity`:

1. Separate compute phase and publish phase.
2. Design a barrier.
3. Ensure `Position` currently being rendered is never mutated.
4. Add swap-remove and check ID-to-slot mappings.
5. Run the same inputs across varying worker counts and verify deterministic replay.
6. If `double` outputs change bitwise, determine whether it comes from reduction order or a data race.

### 36.8. Exercise 8 — Deadlock with Two Locks

Two threads need locks for courses 10 and 20:

```text
T1: lock(10) then lock(20)
T2: lock(20) then lock(10)
```

1. Construct a schedule causing deadlock.
2. Enforce ascending-ID lock ordering.
3. Add test timeouts.
4. On timeout, collect thread dumps/lock diagnostics.
5. Explain why a timeout alone does not prove deadlock.

### 36.9. Exercise 9 — Retries and Duplicates

A queue redelivers event E101 after an ACK loss post-commit.

1. Test the event is applied only once.
2. Test retry with identical event ID/payload.
3. Test same ID with differing payload.
4. Test consumer crash after commit before ACK.
5. Design a receipt table sharing the transaction.
6. Explain why an in-RAM dedup `Set` is insufficient.

### 36.10. Exercise 10 — Database Isolation

Two transactions race for the last seat in a course.

1. Write a schedule where both read `enrolled=capacity-1`.
2. Choose suitable locks/transaction isolation.
3. Test cases where one transaction rolls back.
4. Test unique constraints and request retries.
5. Try `SERIALIZABLE` with bounded retries.
6. Measure conflict rate/latency, not only final count.

### 36.11. Exercise 11 — Fault Injection at Boundaries

Pipeline:

```text
DB transaction -> outbox -> broker -> projector
```

Inject faults:

- Before DB commit.
- After DB commit, before publish.
- After publish, before ACK.
- After projector apply, before checkpoint.

For each fault, write expected states for DB, outbox, broker, and projection. Test idempotency and contiguous checkpoints.

### 36.12. Exercise 12 — Designing a CI Matrix

Suppose a team has:

```text
PR CI budget: 5 minutes
Nightly budget: 2 hours
Release gate: staging database available
```

Schedule:

- Controlled lost-update tests.
- Oracle/property tests.
- SoA/ECS invariants.
- JCStress/Lincheck scenarios.
- DB transactions/fault injection.
- Load benchmarks.
- Soak tests.

Describe how to store seeds, inputs, JDK info, and schedule diagnostics, and when to avoid flagging an unexplained bug as merely flaky.

### 36.13. Exercise 13 — Building an Output Verifier

An API returns:

```json
{
  "records": [
    {"entityId": 202, "balance": 8},
    {"entityId": 101, "balance": 2}
  ],
  "total": 10
}
```

1. If the contract requires only a set of records, how do you compare?
2. If the contract requires sorting by entity ID, what assertion is added?
3. If byte-exact JSON is needed, what else must be canonicalized?
4. If each balance is `double`, should you use tolerance or raw bits?
5. Does an output hash prove equality on its own?

## 37. Self-Check Questions

1. Why does a concurrency test passing once not prove thread safety?
2. How do data-race freedom and determinism differ?
3. Why can a thread-safe structure still return events in non-deterministic order?
4. Can lost updates occur when using `AtomicInteger.get()` followed by `set()`?
5. Which part of the bug does `incrementAndGet` solve?
6. Why is `volatile count++` not atomic?
7. How does JMM `happens-before` relate to visibility?
8. How does a latch differ from `Thread.sleep` for forcing schedules?
9. Why should every `await`/`Future.get` have a timeout in CI?
10. How does `Future.get` surface worker failures?
11. Why does an input generator seed not fix thread scheduling?
12. In what ways should a sequential oracle be independent of concurrent code?
13. When is shuffling inputs allowed to leave results unchanged?
14. Why do `SET` and `ADD` generally not commute?
15. What policies are needed for sequence gaps and duplicates?
16. Can worker completion order be used as business order?
17. What does `ConcurrentHashMap.merge` guarantee, and what doesn't it guarantee?
18. Why doesn't an identical final sum guarantee identical history/side effects?
19. Why is `HashMap` iteration unsuitable for canonical output?
20. When is bitwise floating-point equality required?
21. Why can `double` summation change when splitting batches?
22. What must fixed-chunk reduction keep fixed?
23. Does Kahan summation automatically guarantee bitwise reproducibility?
24. Why might `long` addition require `Math.addExact`?
25. What does linearizability check beyond final state?
26. How does JCStress differ from JMH in goals?
27. What kinds of objects does Lincheck target?
28. How does deadlock differ from starvation and livelock?
29. Why doesn't a timeout automatically prove deadlock?
30. Does `shutdownNow` always terminate tasks immediately?
31. When a batch task fails, may partial state be published?
32. Is a snapshot holding `Map<Long,int[]>` deeply immutable?
33. Which invariants keep SoA ID-to-slot mappings aligned?
34. How does ECS swap-remove invalidate cached slots?
35. At which DB/outbox/queue boundaries is fault injection needed?
36. Why can a projection checkpoint reporting only the highest offset be wrong?
37. If test output matches yet sends duplicate emails, did correctness pass?
38. Which metadata must be saved to reproduce a failure?
39. Why doesn't a fast benchmark prove a program is safe?
40. Which determinism level best fits your DOP workload?

## 38. Summary

**Testing concurrency and result determinism** requires distinguishing **running without errors**, **data-race freedom**, **preserving invariants**, **liveness**, and **producing results under a reproducible contract**. Thread safety cannot be proven by repeated runs alone; build deliberate interleavings, independent oracles, checks over both final state and effect histories, and tests for timeouts/retries.

A Java 17 program can demonstrate both sides: **forcing a lost update** by letting two threads read before writing, and **verifying multi-entity parallel processing** by grouping, sorting, and validating sequences against a sequential oracle across seeds and worker counts. For floating-point, specify **reduction-order or tolerance policies**, not just "no data races". For snapshots, SoA, and ECS, uphold **ownership, ID alignment, versions, and phase boundaries**; cache, batch, or SIMD optimizations do not guarantee correctness on their own.

In the spirit of **Data Oriented Programming**, define data contracts and transformations first; bake mutation ownership, invariants, and required orderings into the design; then apply controlled scheduling, property-based tests, stress/JCStress/Lincheck, fault injection, and benchmarks at the right layers. **A good parallel pipeline doesn't just run faster—it makes clear which results must match, which variations are allowed, and which test evidence justifies trusting it.**
