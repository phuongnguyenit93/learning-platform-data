# Update Functions Can Be Re-invoked When CAS Fails

## 1. The most important thing to understand

Atomic variables in Java such as `AtomicInteger`, `AtomicLong`, and `AtomicReference` allow shared data to be updated across multiple threads without wrapping every simple update in a `synchronized` block. Since Java 8, these classes support the methods:

- `getAndUpdate(updateFunction)`;
- `updateAndGet(updateFunction)`;
- `getAndAccumulate(x, accumulatorFunction)`;
- `accumulateAndGet(x, accumulatorFunction)`.

These four methods share an easily overlooked contract: **the update function may be called again when an attempted update fails due to contention among threads**. The Javadoc requires the supplied function to be **side-effect-free**. This remains a current requirement in modern Java, not merely a Java 8 note.

That means a single thread's call to `updateAndGet(v -> v + 1)` may:

1. Read the old state.
2. Compute the proposed value.
3. Observe that another thread changed the value, preventing the proposal from being committed.
4. Re-read the new state.
5. **Invoke the same lambda again** with the new value.
6. Only then commit the result of a single atomic update.

Therefore, you must never place actions such as **sending an email, charging money, writing to a database, emitting an event, or incrementing an external business counter** inside the lambda and assume it runs only once.

**Core distinction:** A single atomic method call may **commit exactly one update**, while **the number of function evaluations can be greater than one**. CAS does not guarantee *exactly-once execution* for code inside the update function.

This lesson explains the CAS mechanism, APIs returning old/new values, the difference between pure functions and side-effecting functions, repeatable contention test examples, reference variables, associative/commutative accumulation functions, ABA, placing side effects outside the retry loop, and remaining system-level boundaries.

Complete programs are written for **JDK 17+**; the core atomics API has existed since Java 8 and remains supported. Examples using `record` require Java 16+, so if a project genuinely compiles with Java 8 you can replace `record` with a regular immutable class.

## 2. What is CAS?

CAS stands for **Compare-And-Set**. Given an atomic variable `value`:

```java
// Illustrative snippet:
boolean success = value.compareAndSet(
    expectedValue,
    newValue
);
```

Meaning:

- If the current value equals `expectedValue` at the moment CAS executes, set `newValue` and return `true`.
- If the value has changed, do not write `newValue` and return `false`.

The check and set occur as **a single atomic operation**, so two threads cannot both "win" from the same expected state and apply conflicting changes.

### 2.1. Two-thread timeline example

Suppose `AtomicInteger number` starts at `10`. Thread A calls `updateAndGet(n -> n + 1)`, while thread B changes the value to `100` right while A is computing.

| Step | Thread A | Thread B | Atomic value |
| --- | --- | --- | --- |
| 1 | Reads `10` | — | `10` |
| 2 | Computes `f(10) = 11` | — | `10` |
| 3 | Has not run CAS yet | `compareAndSet(10,100)` succeeds | `100` |
| 4 | `compareAndSet(10,11)` fails | — | `100` |
| 5 | Re-reads `100` | — | `100` |
| 6 | **Re-invokes** `f(100) = 101` | — | `100` |
| 7 | `compareAndSet(100,101)` succeeds | — | `101` |

Afterward:

```text
Final value:                      101
Number of times A's lambda ran:     2
Number of updates committed by A:   1
```

The computation yielding `11` **was not written into the atomic variable** because CAS lost. However, any side effect the lambda executed while computing `11` may already have occurred.

### 2.2. CAS loop model

You can visualize `updateAndGet` as conceptually similar to:

```java
// Conceptual illustration; not specification source code
// or a guarantee of internal strategy across all JDKs.
static int conceptualUpdate(
    AtomicInteger value,
    IntUnaryOperator update
) {
    for (;;) {
        int observed = value.get();
        int proposed = update.applyAsInt(observed);

        if (value.compareAndSet(
                observed, proposed)) {
            return proposed;
        }

        // CAS failed: recompute from the new state.
    }
}
```

The `update.applyAsInt(observed)` call itself sits **inside the retry loop**, which is why it can be re-executed. The Javadoc specifies the behavioral contract; it **does not promise this exact loop syntax** or a fixed retry count across all implementations.

**Note:** CAS can be retried because another thread modified the same variable. There is no guarantee that a given lambda always runs twice, or that every operation has at least one retry. Without contention, the lambda typically runs once; under contention, retry counts depend on scheduling and runtime.

## 3. APIs sharing this callback warning

| Type | Representative APIs | Function type |
| --- | --- | --- |
| `AtomicInteger` | `getAndUpdate`, `updateAndGet` | `IntUnaryOperator` |
| `AtomicInteger` | `getAndAccumulate`, `accumulateAndGet` | `IntBinaryOperator` |
| `AtomicLong` | Corresponding method pairs | `LongUnaryOperator`, `LongBinaryOperator` |
| `AtomicReference<V>` | Corresponding method pairs | `UnaryOperator<V>`, `BinaryOperator<V>` |
| `AtomicIntegerArray` / `AtomicLongArray` | `updateAndGet(index, f)` and corresponding methods | Function on element at `index` |
| `AtomicReferenceArray<V>` | Indexed update methods | Function on element reference |
| `AtomicIntegerFieldUpdater` / `AtomicLongFieldUpdater` / `AtomicReferenceFieldUpdater` | Object field update methods | Function on managed field |
| `LongAccumulator` / `DoubleAccumulator` | `accumulate(x)` with constructor-supplied function | Accumulation function that may be re-evaluated |

Any case where a callback sits inside a retry/synchronization mechanism requires checking **the contract of that exact class**. In particular, with `LongAccumulator`/`DoubleAccumulator`, the accumulation function must not only be side-effect-free, it must also **suit non-deterministic combining orders**.

### 3.1. Core overloads

```java
// Conceptual signatures for AtomicInteger:
int getAndUpdate(IntUnaryOperator updateFunction);

int updateAndGet(IntUnaryOperator updateFunction);

int getAndAccumulate(
    int x,
    IntBinaryOperator accumulatorFunction
);

int accumulateAndGet(
    int x,
    IntBinaryOperator accumulatorFunction
);
```

The `getAnd...` pair returns **the value before the successful update**, while the `...AndGet` pair returns **the value after the successful update**.

For binary functions, the parameter order is:

```java
(currentValue, suppliedUpdate) -> newValue
```

Do not swap the two parameters if the operation is non-commutative, such as subtraction, string concatenation, or updating a multi-field record.

### 3.2. How are getAndAdd/incrementAndGet different?

`AtomicInteger.incrementAndGet()`, `getAndIncrement()`, `addAndGet(delta)`, and `getAndAdd(delta)` do not take a user-supplied lambda, so there is no risk of **re-invoking a callback containing side effects**. They are usually the simpler choice when you only want to increment, decrement, or add a fixed number.

That does not make every business workflow using increments exactly-once across requests, databases, or multiple machines. It only eliminates **arbitrary callbacks** from the in-memory atomic update.

## 4. Example 1 — Identifying old/new values and parameter order

Create the file **ApiBasicsDemo.java**:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class ApiBasicsDemo {
    public static void main(String[] args) {
        AtomicInteger number = new AtomicInteger(10);

        System.out.println(
            "getAndUpdate.old=" +
            number.getAndUpdate(value -> value + 2)
        );

        System.out.println(
            "afterGetAndUpdate=" + number.get()
        );

        System.out.println(
            "updateAndGet.new=" +
            number.updateAndGet(value -> value * 2)
        );

        System.out.println(
            "getAndAccumulate.old=" +
            number.getAndAccumulate(
                3,
                (current, delta) -> current + delta
            )
        );

        System.out.println(
            "accumulateAndGet.new=" +
            number.accumulateAndGet(
                5,
                (current, delta) -> current - delta
            )
        );

        System.out.println("final=" + number.get());
    }
}
```

Compile and run:

```bash
javac ApiBasicsDemo.java
java ApiBasicsDemo
```

Verified stdout:

```text
getAndUpdate.old=10
afterGetAndUpdate=12
updateAndGet.new=24
getAndAccumulate.old=24
accumulateAndGet.new=22
final=22
```

Step by step:

1. `getAndUpdate(v -> v+2)` changes `10 → 12` but returns `10`.
2. `updateAndGet(v -> v*2)` changes `12 → 24` and returns `24`.
3. `getAndAccumulate(3,(current,delta)->current+delta)` changes `24 → 27`, returning the old value `24`.
4. `accumulateAndGet(5,(current,delta)->current-delta)` changes `27 → 22`, returning the new value `22`.

This uncontended example clarifies return values. Under CAS retry, the returned "old" value is the value immediately before **the update attempt that actually succeeded**, not necessarily the value read during the **first lambda evaluation**.

## 5. Example 2 — Proving deterministically that the lambda is re-invoked

You should not test retry behavior by running two fast threads and *hoping* they collide. Every run has different thread scheduling, so a CAS failure might happen not to occur.

Instead, use a `CountDownLatch` to force thread A to pause **after the lambda reads its input but before CAS commits**, and then let the main thread mutate the value. When A resumes, its first CAS is guaranteed to fail in this coordinated experiment.

**This is a testing technique, not production code.** Never place `await`/`sleep` inside an atomic callback in a real system.

Create the file **CASRetryDeterministicDemo.java**:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class CASRetryDeterministicDemo {
    public static void main(String[] args)
            throws Exception {
        AtomicInteger value = new AtomicInteger(10);
        AtomicInteger calls = new AtomicInteger();

        CountDownLatch firstRead =
            new CountDownLatch(1);
        CountDownLatch resume =
            new CountDownLatch(1);

        ExecutorService executor =
            Executors.newSingleThreadExecutor();

        try {
            Future<Integer> pending = executor.submit(
                () -> value.updateAndGet(old -> {
                    int attempt = calls.incrementAndGet();

                    if (attempt == 1) {
                        firstRead.countDown();
                        try {
                            if (!resume.await(
                                    3, TimeUnit.SECONDS)) {
                                throw new IllegalStateException(
                                    "timeout"
                                );
                            }
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                            throw new IllegalStateException(ex);
                        }
                    }

                    return old + 1;
                })
            );

            if (!firstRead.await(
                    3, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "not started"
                );
            }

            // A has read old=10 but has not performed CAS yet.
            boolean changed =
                value.compareAndSet(10, 100);

            // Let A proceed: the CAS expecting 10 will lose.
            resume.countDown();

            System.out.println(
                "interferenceCAS=" + changed
            );

            System.out.println(
                "updated=" +
                pending.get(3, TimeUnit.SECONDS)
            );

            System.out.println(
                "callbackCalls=" + calls.get()
            );

            System.out.println(
                "stored=" + value.get()
            );
        } finally {
            resume.countDown();
            executor.shutdownNow();
        }
    }
}
```

```bash
javac CASRetryDeterministicDemo.java
java CASRetryDeterministicDemo
```

Verified stdout:

```text
interferenceCAS=true
updated=101
callbackCalls=2
stored=101
```

**Why exactly two times in this experiment?**

- A is synchronized to read `10` and wait, so the callback evaluates first from `10`.
- The main thread executes `compareAndSet(10,100)` successfully.
- After release, A attempts CAS `10 → 11`, but the current value is `100`; CAS loses.
- A re-reads `100`, the lambda runs a second time, and it proposes `101`.
- No new competing thread intervenes, so the second CAS commits `101`.

The takeaway **is not** "the lambda always runs twice". The crucial point is that **Java is permitted to re-invoke the lambda**, and a correct callback must remain safe when that happens. In production, invocation counts cannot be deduced solely from thread count.

## 6. Why are side effects dangerous?

A lambda with a side effect is one that changes anything other than returning the proposed value for the atomic variable:

- Sending an email, SMS, notification, or calling a webhook.
- Calling an API to create an order, charge money, issue a token, or create a file.
- Writing to a DB, emitting an event, or pushing a message to a queue.
- Writing to a mutable `List` or mutating a field on another object.
- Incrementing a metric or counter outside the callback.
- Writing a business-significant log entry or audit event.
- Reading `Random`/clock or continuously changing external state to decide the value.

When CAS fails, **the proposed value from the losing evaluation is discarded**, yet any side effect already executed **is not rolled back**.

### 6.1. One update, yet two event emissions

```java
// Counterexample; do not put this code into production.
AtomicInteger value = new AtomicInteger(10);

int updated = value.updateAndGet(old -> {
    emailService.send("updated");  // Side effect!
    return old + 1;
});
```

Suppose one CAS loses and the lambda is re-invoked:

```text
Lambda attempt 1: email sent, proposes 11, CAS fails.
Lambda attempt 2: email sent, proposes 101, CAS succeeds.

Result: the atomic variable receives one update from
the calling thread, yet two emails may have been sent.
```

This bug can occur even with **a single invocation** from thread A: the cause is **internal retry due to contention**, not necessarily the caller invoking the API twice.

### 6.2. Why is idempotency important?

A side-effect-free function does not need to be **mathematically idempotent**. For example, `f(x)=x+1` is **not idempotent** because `f(f(x)) != f(x)`, yet it is **safe to re-evaluate inside a CAS loop**, because failed results are never committed.

What is required is a **side-effect-free** function based on appropriate inputs that can recompute from the new state without repeating external actions.

If the business action sends an event or charges money, idempotency in the external system is an additional requirement—you cannot turn a side-effecting callback into a "pure" one merely by hoping it rarely retries.

## 7. Example 3 — Measuring excess side-effect executions

Create the file **SideEffectOvercountDemo.java**. `AtomicInteger events` simulates how many times a side effect occurs; it is **not** a recommended pattern for emitting events inside a callback.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class SideEffectOvercountDemo {
    public static void main(String[] args)
            throws Exception {
        AtomicInteger value = new AtomicInteger(10);
        AtomicInteger events = new AtomicInteger();

        CountDownLatch first =
            new CountDownLatch(1);
        CountDownLatch release =
            new CountDownLatch(1);

        ExecutorService pool =
            Executors.newSingleThreadExecutor();

        try {
            Future<Integer> pending = pool.submit(
                () -> value.updateAndGet(old -> {
                    // Deliberately placing a side effect in the wrong place.
                    int call = events.incrementAndGet();

                    if (call == 1) {
                        first.countDown();

                        try {
                            if (!release.await(
                                    3, TimeUnit.SECONDS)) {
                                throw new IllegalStateException(
                                    "timeout"
                                );
                            }
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                            throw new IllegalStateException(ex);
                        }
                    }

                    return old + 1;
                })
            );

            if (!first.await(
                    3, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "not called"
                );
            }

            System.out.println(
                "otherCAS=" +
                value.compareAndSet(10, 100)
            );

            release.countDown();

            System.out.println(
                "workerResult=" +
                pending.get(3, TimeUnit.SECONDS)
            );

            System.out.println(
                "sideEffects=" + events.get()
            );

            System.out.println(
                "workerCommittedUpdates=1"
            );
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }
}
```

```bash
javac SideEffectOvercountDemo.java
java SideEffectOvercountDemo
```

Stdout:

```text
otherCAS=true
workerResult=101
sideEffects=2
workerCommittedUpdates=1
```

Here, the worker thread commits **one** update from `100` to `101`, yet its callback ran twice. The counter outside the target map/atomic received **two** increments. A system placing payment/email logic right inside the callback could record duplicates.

Use latches only in tests to construct a controlled execution schedule. In real execution, the lambda can be evaluated once, twice, or many times depending on contention; **never base business correctness on assumed callback counts**.

## 8. The right way: pure computation in the lambda, action after success

When an operation only needs to add or compute state, keep the lambda **pure**:

```java
// Illustrative snippet, atomic is already initialized.
int committed = atomic.updateAndGet(
    old -> Math.addExact(old, 1)
);

// Execute only after the atomic call returns.
auditLogger.recordCommittedValue(committed);
```

`Math.addExact` detects overflow instead of silently wrapping integers. This is safer than logging inside the lambda because a successful `updateAndGet` call returns **once**, and only then logs.

However, two guarantee levels must be distinguished:

- **Not multiplied by internal CAS retries:** When the side effect runs after `updateAndGet` returns, internal retries do not re-trigger that side effect.
- **No system-wide exactly-once guarantee:** If the process crashes after the atomic update but before emitting the event, the event can be lost. If the caller retries after a timeout or the request arrives twice, the external side effect can still repeat. An atomic update and a DB/email call do not form a shared transaction.

For business actions involving money or durable data, design transactions, idempotency keys, outboxes, or appropriate confirmation mechanisms.

### Example 4 — PureAfterCommitDemo.java

Create the following file to demonstrate the same CAS-loss scenario, except the notification counter sits **after** the atomic method returns:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class PureAfterCommitDemo {
    public static void main(String[] args)
            throws Exception {
        AtomicInteger value = new AtomicInteger(10);
        AtomicInteger calls = new AtomicInteger();
        AtomicInteger notifications =
            new AtomicInteger();

        CountDownLatch first =
            new CountDownLatch(1);
        CountDownLatch release =
            new CountDownLatch(1);

        ExecutorService pool =
            Executors.newSingleThreadExecutor();

        try {
            Future<Integer> pending = pool.submit(() -> {
                int updated = value.updateAndGet(old -> {
                    int attempt = calls.incrementAndGet();

                    if (attempt == 1) {
                        first.countDown();

                        try {
                            if (!release.await(
                                    3, TimeUnit.SECONDS)) {
                                throw new IllegalStateException(
                                    "timeout"
                                );
                            }
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                            throw new IllegalStateException(ex);
                        }
                    }

                    return old + 1;
                });

                // Outside the CAS loop: runs only when
                // updateAndGet completes normally.
                notifications.incrementAndGet();
                return updated;
            });

            if (!first.await(
                    3, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "not called"
                );
            }

            value.compareAndSet(10, 100);
            release.countDown();

            System.out.println(
                "result=" +
                pending.get(3, TimeUnit.SECONDS)
            );

            System.out.println(
                "callbackCalls=" + calls.get()
            );

            System.out.println(
                "notifications=" +
                notifications.get()
            );
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }
}
```

```bash
javac PureAfterCommitDemo.java
java PureAfterCommitDemo
```

Stdout:

```text
result=101
callbackCalls=2
notifications=1
```

**Limitation of the example:** `calls.incrementAndGet()` and the latches **are still side effects inside the lambda**, placed there **solely to instrument and force a CAS failure in the test**. In real code, the callback should only compute `old + 1` or another pure result. What this proves is that **notifications outside the callback are not multiplied by internal CAS retry attempts**.

## 9. Multiple threads: correct result, unpredictable evaluation count

With an `AtomicLong`, multiple threads can concurrently call `updateAndGet(v -> v + 1)`. The final total remains exact if all calls complete without overflow, while the callback evaluation count **varies with contention**.

### Example 5 — ParallelIncrementDemo.java

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public class ParallelIncrementDemo {
    public static void main(String[] args)
            throws Exception {
        AtomicLong count = new AtomicLong();
        AtomicLong evaluations =
            new AtomicLong();

        ExecutorService executor =
            Executors.newFixedThreadPool(4);

        try {
            List<Future<?>> jobs =
                new ArrayList<>();

            for (int i = 0; i < 4; i++) {
                jobs.add(executor.submit(() -> {
                    for (int j = 0; j < 1000; j++) {
                        count.updateAndGet(old -> {
                            evaluations.incrementAndGet();
                            return old + 1;
                        });
                    }
                }));
            }

            for (Future<?> job : jobs) {
                job.get(5, TimeUnit.SECONDS);
            }

            System.out.println(
                "final=" + count.get()
            );

            System.out.println(
                "callbackAtLeastOperations=" +
                (evaluations.get() >= 4000)
            );
        } finally {
            executor.shutdownNow();
        }
    }
}
```

```bash
javac ParallelIncrementDemo.java
java ParallelIncrementDemo
```

Stdout does not depend on exact execution scheduling once all tasks complete:

```text
final=4000
callbackAtLeastOperations=true
```

4 threads × 1000 operations = 4000 committed updates. `evaluations` must be at least 4000 (each successful update requires evaluating the lambda), and **may be higher** when contention causes CAS failures.

Do not print an **exact** callback count from a random benchmark run and treat it as fixed stdout; that count is not guaranteed. The demo uses `>= 4000` to check the invariant, while the latch-based test in Section 5 produces a retry deterministically.

**Performance note:** When the sole goal is incrementing a counter, `count.incrementAndGet()` or `count.addAndGet(1)` is usually simpler. `LongAdder` may fit when many threads increment a frequency counter needing high throughput, though it has snapshot differences discussed later.

## 10. What properties should a pure function have?

A good update function inside a CAS loop should:

1. **Compute from `old` value and immutable inputs**, without arbitrarily reading/accessing external mutable state.
2. **Cause no observable side effects** beyond returning the new value.
3. **Be re-invocable** with a new `old` value after a CAS failure without altering business meaning.
4. Perform no I/O, lock waits, futures, sleeps, or timers.
5. Not mutate a mutable object that other threads can already observe.
6. Not require an exact invocation count of one for business logic.
7. Have bounded computation cost, avoiding extra latency under contention.
8. Handle overflow, `null`, and validation explicitly.
9. Not recursively update the same state in ways causing unpredictable interference.
10. Return the **new value** for CAS to publish, rather than publishing state directly from inside the lambda.

Suitable example:

```java
// Illustrative snippet: safe addition when overflow is forbidden.
AtomicLong counter = new AtomicLong(0L);

long after = counter.updateAndGet(
    old -> Math.addExact(old, 5L)
);
```

`Math.addExact` is a pure function on its inputs. On overflow, it throws `ArithmeticException`; the call commits no erroneous value. This is not a CAS failure retry: an exception thrown by the lambda propagates to the caller by contract.

### 10.1. Pure functions do not need to be idempotent

A common misconception is demanding `f(f(x)) == f(x)`. That is mathematical *idempotence*, **not a requirement** for CAS updates.

`f(x)=x+1` is not idempotent yet is **safe to re-evaluate** because failed CAS attempts never commit prior results. What must be avoided are side effects or dependencies on uncontrolled external values.

### 10.2. Can a function read time or Random?

Example:

```java
// Unsuitable if each retry must obey a single stable decision.
atomic.updateAndGet(old ->
    old + (int) (System.currentTimeMillis() % 3)
);
```

Each CAS retry can read a new timestamp, altering the proposed value based on an **untracked input**. There is no state-mutating side effect, yet results can be irreproducible or violate business contracts. If a timestamp or random value belongs to a single request's intent, generate it **once outside** and capture the immutable value:

```java
// Illustrative snippet.
final int increment = computeDeltaOnceOutside();

atomic.updateAndGet(
    old -> Math.addExact(old, increment)
);
```

This preserves the same request input across retries, though it is only appropriate when business logic wants a fixed delta.

## 11. AtomicReference: avoid mutating shared objects

`AtomicReference<V>` ensures CAS updates of the **reference**. It does not automatically make all fields of object `V` thread-safe, nor does it guarantee snapshots if the callback mutates the old object in place.

Counterexample:

```java
// Wrong: old is an object other threads may already observe.
reference.updateAndGet(old -> {
    old.items.add(newItem); // Mutates old object before CAS.
    return old;
});
```

Even if CAS fails, `old.items.add(...)` has already mutated externally visible state. Worse, when returning the **exact same reference**, CAS cannot detect how mutable fields changed. If the lambda runs again, the same object can be mutated yet another time.

**How to fix:** Use an **immutable value** and return a **new object** containing the updated state. Never mutate `old`.

### Example 6 — ImmutableReferenceDemo.java

```java
import java.util.concurrent.atomic.AtomicReference;

public class ImmutableReferenceDemo {
    record State(int count, String status) {}

    public static void main(String[] args) {
        AtomicReference<State> reference =
            new AtomicReference<>(
                new State(5, "OPEN")
            );

        State previous =
            reference.getAndUpdate(
                old -> new State(
                    old.count() + 1,
                    old.status()
                )
            );

        State latest = reference.get();

        System.out.println("old=" + previous);
        System.out.println("new=" + latest);
        System.out.println("differentObjects=" +
            (previous != latest));
    }
}
```

```bash
javac ImmutableReferenceDemo.java
java ImmutableReferenceDemo
```

Stdout:

```text
old=State[count=5, status=OPEN]
new=State[count=6, status=OPEN]
differentObjects=true
```

This is the pattern for updating an **immutable snapshot**. CAS publishes the new object only when the old state still matches the expected reference. If CAS loses, the lambda constructs **another new object** from the fresh snapshot. The object built during a failed attempt can be reclaimed by GC **without corrupting shared state**.

**Trade-off:** If each retry allocates a large object, high contention can cause CPU/GC overhead. Consider value structure, allocation volume, and update frequency, without sacrificing correctness by mutating old objects.

## 12. LongAccumulator and DoubleAccumulator: additional ordering requirements

`LongAccumulator` and `DoubleAccumulator` are also **concurrent accumulators**, differing from `AtomicLong.updateAndGet` in how updates are optimized.

A `LongAccumulator` takes a binary function and an identity at construction:

```java
// Illustrative snippet.
LongAccumulator maximum =
    new LongAccumulator(
        Long::max,
        Long.MIN_VALUE
    );
```

Threads call `maximum.accumulate(x)`. The Java documentation states:

- The accumulation function must be **side-effect-free**, as it may be recomputed when CAS fails.
- **The order in which values are combined is not guaranteed** across or within threads.
- For predictable results, the function should be **associative** and **commutative**.
- A suitable **identity** is needed so `f(identity, x)=x` under the combining semantics.

Good examples: `Long::sum` with identity `0L`, `Long::max` with `Long.MIN_VALUE`, `Long::min` with `Long.MAX_VALUE`.

Error-prone example: `(a,b)->a-b`, because subtraction lacks commutativity and associativity required for order-independent combining.

### 12.1. How is LongAdder different?

`LongAdder` optimizes the common case: **counting and summing**. It takes no user-supplied callback per `increment`/`add`, so there is no risk of a user callback running repeatedly. Under high contention, it often achieves higher throughput than a single atomic counter, trading space and how the sum is computed.

**`LongAdder.sum()` and `LongAccumulator.get()` are not atomic snapshots** when concurrent updates are occurring. `reset()` or `getThenReset()` require caution amid concurrent updates; if business logic demands a strictly consistent point-in-time result, a different synchronization model is needed.

### Example 7 — AccumulatorDemo.java

```java
import java.util.concurrent.atomic.LongAccumulator;
import java.util.concurrent.atomic.LongAdder;

public class AccumulatorDemo {
    public static void main(String[] args) {
        LongAccumulator maximum =
            new LongAccumulator(
                Long::max,
                Long.MIN_VALUE
            );

        maximum.accumulate(7);
        maximum.accumulate(3);
        maximum.accumulate(9);

        System.out.println("max=" +
            maximum.get());

        System.out.println("getThenReset=" +
            maximum.getThenReset());

        System.out.println("afterReset=" +
            maximum.get());

        LongAdder sum = new LongAdder();
        sum.add(3);
        sum.increment();

        System.out.println("sum=" + sum.sum());
    }
}
```

```bash
javac AccumulatorDemo.java
java AccumulatorDemo
```

Stdout when there are no concurrent updates at read time:

```text
max=9
getThenReset=9
afterReset=-9223372036854775808
sum=4
```

`Long.MIN_VALUE` is the identity for taking the maximum; after reset, the value returns to the identity. Do not treat `getThenReset` as a "snapshot transaction" while multiple threads are still updating.

**Floating-point note:** `DoubleAccumulator` with floating-point addition can exhibit rounding differences when combination order changes. If business logic requires exact monetary results, do not assume concurrent `double` addition is suitable; choose dedicated numeric representations and consistency requirements.

## 13. Atomic arrays and field updaters: same retry hazard

The callback re-invocation warning also applies to element-update methods:

```java
// Illustrative snippet, array is already initialized.
AtomicLongArray slots = new AtomicLongArray(2);

long previous = slots.getAndUpdate(
    0, old -> old * 3
);

long newValue = slots.accumulateAndGet(
    1, 7L, (current, delta) -> current + delta
);
```

This atomic update applies to **the element at the selected index**, not a transaction across the entire array. If multiple indices must change together under a joint invariant, two separate atomic calls do not guarantee consistent state across elements.

### Example 8 — AtomicArrayDemo.java

```java
import java.util.concurrent.atomic.AtomicLongArray;

public class AtomicArrayDemo {
    public static void main(String[] args) {
        AtomicLongArray values =
            new AtomicLongArray(2);

        values.set(0, 4);

        System.out.println("old=" +
            values.getAndUpdate(
                0, value -> value * 3
            ));

        System.out.println("slot0=" +
            values.get(0));

        System.out.println("slot1=" +
            values.accumulateAndGet(
                1, 7,
                (current, delta) -> current + delta
            ));
    }
}
```

```bash
javac AtomicArrayDemo.java
java AtomicArrayDemo
```

Stdout:

```text
old=4
slot0=12
slot1=7
```

Similarly, `AtomicIntegerFieldUpdater`, `AtomicLongFieldUpdater`, and `AtomicReferenceFieldUpdater` update fields conditionally via CAS and can re-evaluate lambdas under contention. They carry specific requirements on field type, `volatile`, access rights, and updater creation. Do not use updaters merely to replace a simple counter; choose the least complex structure that satisfies the real need.

## 14. When the update function throws an exception

What happens if the callback **itself throws an exception**?

```java
// Illustration:
AtomicInteger value = new AtomicInteger(5);

value.updateAndGet(old -> {
    throw new IllegalArgumentException("bad");
});
```

If an exception occurs before the function returns a proposed value, that invocation **commits no proposed update**, and the exception propagates to the caller. This is **not** a normal CAS failure followed by automatic retry.

However, if the callback performed a side effect before throwing, that side effect is not undone:

```java
// Counterexample:
value.updateAndGet(old -> {
    externalService.writeSomething(); // May have already succeeded.
    throw new IllegalStateException("failed");
});
```

`AtomicInteger` cannot roll back an external service. If the caller retries the invocation, the action can be called again. This gives yet another reason to keep callbacks pure.

### Example 9 — FailedFunctionDemo.java

```java
import java.util.concurrent.atomic.AtomicInteger;

public class FailedFunctionDemo {
    public static void main(String[] args) {
        AtomicInteger value =
            new AtomicInteger(5);

        AtomicInteger calls =
            new AtomicInteger();

        try {
            value.updateAndGet(old -> {
                calls.incrementAndGet();

                throw new IllegalArgumentException(
                    "bad"
                );
            });
        } catch (IllegalArgumentException ex) {
            System.out.println("error=" +
                ex.getMessage());
        }

        System.out.println("value=" +
            value.get());

        System.out.println("calls=" +
            calls.get());
    }
}
```

```bash
javac FailedFunctionDemo.java
java FailedFunctionDemo
```

Stdout:

```text
error=bad
value=5
calls=1
```

With no contention in this example, the lambda runs once and throws, leaving the value at `5`. Do not infer from this that a failing callback always runs only once in all situations—if prior retry attempts finished computing yet lost CAS before a subsequent evaluation threw an exception, side effects in those earlier attempts could still have occurred.

## 15. ABA: CAS can succeed even though state changed

This is a related problem, yet **distinct** from lambda re-invocation.

CAS only compares the expected value against the current value (for `AtomicReference`, the **object reference**). If state changes:

```text
A -> B -> A
```

then a CAS expecting `A` can succeed because the current value is `A` again. CAS cannot tell on its own that state visited `B`.

### Example 10 — AbaDemo.java

```java
import java.util.concurrent.atomic.AtomicReference;

public class AbaDemo {
    public static void main(String[] args) {
        AtomicReference<String> reference =
            new AtomicReference<>("A");

        String first = reference.get();

        System.out.println("toB=" +
            reference.compareAndSet("A", "B"));

        System.out.println("backA=" +
            reference.compareAndSet("B", "A"));

        System.out.println("staleCAS=" +
            reference.compareAndSet(first, "C"));

        System.out.println("final=" +
            reference.get());
    }
}
```

```bash
javac AbaDemo.java
java AbaDemo
```

Stdout:

```text
toB=true
backA=true
staleCAS=true
final=C
```

The string literals `"A"` in this example share the same interned reference, so reference CAS sees the same object when state returns to `A`.

**Lesson:** CAS checks only current state, not history. If a system invariant requires detecting that a state changed and was restored, consider **versions/stamps**, such as `AtomicStampedReference` or an immutable state carrying a version updated alongside CAS.

Do not use ABA as a catch-all explanation for every CAS failure. The main topic of this lesson is: **when CAS fails, the update function may be re-evaluated**; ABA is a separate case where CAS can succeed despite intermediate changes.

## 16. Choosing the right accumulator tool

| Problem | Tool to consider | Why |
| --- | --- | --- |
| Increment an integer by 1 | `AtomicInteger.incrementAndGet()` | No user lambda needed |
| Add a delta to a value | `AtomicLong.addAndGet(delta)` | Atomic update without user callback |
| New value depends on current value | `updateAndGet(old -> pureFunction(old))` | CAS retry is safe if function is pure |
| Need the old value of an update | `getAndUpdate` | Returns state before successful CAS |
| Combine current with a specific input | `accumulateAndGet`/`getAndAccumulate` | Binary function re-invoked if needed |
| Update a state object | `AtomicReference<ImmutableState>` | Never mutates shared old object |
| Update array element | `AtomicLongArray` and sibling classes | Per-index atomicity |
| Multi-threaded sum, high-load stats | `LongAdder` | Good throughput; `sum()` not atomic snapshot |
| Accumulate max/min in arbitrary order | `LongAccumulator` with associative/commutative function | Suits order-independent combining |
| External DB/email/payment | Business-layer transaction/idempotency/outbox | In-JVM CAS does not guarantee cross-system exactly-once |
| Detect A→B→A | Version/stamp, `AtomicStampedReference` | Plain CAS does not detect history |
| Invariant spanning multiple variables/keys | Appropriate state/transaction/lock design | One atomic variable creates no multi-state transaction |

### 16.1. AtomicInteger or LongAdder?

`AtomicLong` is convenient when **a single atomic value** is needed and `get`/CAS have direct semantics. `LongAdder` is often better for multi-threaded statistical updates, though `sum()` is not an atomic snapshot amid writes.

Do not pick `LongAdder` merely for throughput if business logic requires **threshold checks and exact state-based decisions**. Weigh consistency, ordering, and precision criteria before choosing.

### 16.2. Is a lock needed?

CAS is usually effective for short computations, yet not every invariant fits CAS. If multiple mutable fields must stay consistent or coordinate with external resources, an immutable design, ordered lock, database transaction, or actor/event loop can be far easier to prove correct. Never stuff long I/O into a CAS lambda just to "avoid `synchronized`".

## 17. Contention cost and computation duration

A CPU-heavy lambda does not necessarily make CAS wrong, yet **widens the window between reading `old` and attempting CAS**. During that calculation time, other threads have more opportunity to alter the value, causing CAS to fail and forcing full recomputation.

Example:

```java
// Counterexample of high computation cost.
atomic.updateAndGet(old -> {
    BigDecimal complicated =
        expensiveCalculation(old);

    return complicated.longValueExact();
});
```

If `expensiveCalculation` is very expensive, it can run repeatedly under contention. Consequences:

- Increased CPU and allocations.
- p95/p99 latency can be far higher than a single execution's duration.
- No cap on retry counts or fixed fairness guarantee.
- A thread may retry for a long time under heavy load.

**Improvements:**

1. Move computations independent of `old` outside the lambda.
2. Keep the `old → proposed` transition short and pure.
3. Use built-in `addAndGet`/`incrementAndGet` for simple arithmetic.
4. For hot statistical counters, consider `LongAdder`/`LongAccumulator` and check snapshot needs.
5. For complex invariants, consider locks or other data structures instead of long CAS loops.
6. Measure contention with proper benchmarks; never invent a "callback runs at most N times" claim without an application-controlled retry policy.

### 17.1. Do not use callbacks to wait on I/O

A lambda performing HTTP/database calls or `Future.get` can take seconds and easily be re-evaluated when CAS loses. Besides side effects, it keeps CPU/tasks busy and increases contention probability. If external data is needed:

- Fetch the data with a timeout **before** entering the callback.
- Snapshot the required inputs.
- Inside the callback, only inspect current state and compute output quickly.
- If state changed during I/O, decide whether to accept stale data or retry I/O per version/contract.
- Dispatch external side effects after commit or via a transactional/outbox mechanism with suitable guarantees.

**An I/O timeout is not a CAS-retry timeout.** `updateAndGet` has no callback timeout parameter or retry limit.

## 18. Code-review checklist

When reviewing a call to `getAndUpdate`, `updateAndGet`, `getAndAccumulate`, `accumulateAndGet`, or `LongAccumulator.accumulate`, ask:

1. Could the callback be invoked again when CAS fails? **Yes — always assume that can happen.**
2. Does the callback send email, call APIs, write to a DB, or emit events?
3. Does the callback mutate an external mutable variable?
4. Does the callback write logs/audits meaning "one event per update"?
5. Does the callback read external time/randomness producing varying decisions?
6. Does the callback depend on inputs mutated between retries?
7. Does the callback construct/mutate an old object shared across other threads?
8. Can side effects be moved **after** the atomic call succeeds?
9. If moved outside, have crashes between commit and external action been considered?
10. Does the external action have an idempotency key/transaction/outbox?
11. Is the computation short and bounded in CPU/memory?
12. Do you understand the difference between `getAndUpdate` and `updateAndGet`?
13. For binary functions, do you respect `(current, update)` parameter order?
14. If merely adding 1 or a delta, can `incrementAndGet`/`addAndGet` be used?
15. If using `LongAccumulator`, is the combining function associative and commutative?
16. Is the accumulator's identity valid?
17. Do you understand `LongAdder.sum`/`LongAccumulator.get` are not atomic snapshots under writes?
18. If multiple states must change together, does the design exceed one atomic variable?
19. Are overflow and validation errors handled deliberately?
20. Is CAS retry tested **deterministically**, not just via random sleeps?
21. Are exceptions before CAS and side effects before exceptions tested?
22. If using `AtomicReference`, have ABA and versioning been evaluated where required?
23. Do benchmarks reflect hot-key contention and multi-threaded load?
24. Does the system assume "exactly once" callbacks on atomic classes beyond JDK guarantees?

## 19. Common anti-patterns

### 19.1. Sending notifications right inside the lambda

`atomic.updateAndGet(old -> { sendEmail(); return old+1; })` can send multiple emails when CAS fails. **Move notifications outside the lambda**, using business mechanisms to prevent duplicates if needed.

### 19.2. Charging money inside the lambda

`chargeCreditCard()` inside an update function is a broken transaction model. CAS does not roll back payment when an update loses. **Place payments in an idempotent transaction/workflow.**

### 19.3. Writing to DB and returning the new state

If CAS loses, the DB write occurred while the atomic variable did not commit. **Do not use atomic variables as transactions across databases.**

### 19.4. Calling `AtomicInteger.incrementAndGet` on an external metric inside the callback

If the metric means "successful business updates", it can count **lambda evaluations**, not commits. In demos, this instrumentation is intentional to expose the bug, **not valid transaction accounting**.

### 19.5. Mutating the old object and returning `old` in `AtomicReference`

CAS checks references, not fields modified prior to CAS. **Use immutable state and allocate a new object.**

### 19.6. Thinking `f(x)=x+1` is unsafe because it is not idempotent

This is a misconception. A non-idempotent yet **pure** function can safely be re-evaluated in a CAS loop. **Do not confuse the side-effect-free requirement with mathematical idempotence.**

### 19.7. Assuming every update invokes the lambda exactly once

The Javadoc allows reapplication when CAS fails. **Never rely on callback counts to generate IDs, emit logs, or grant permissions.**

### 19.8. Thinking a callback throwing an exception is retried like CAS failure

Exceptions from the callback propagate out; they are not failed CAS attempts to retry. **Handle errors per the API contract** rather than expecting automatic retries.

### 19.9. Testing with `Thread.sleep` to force two lambda invocations

Thread scheduling does not guarantee the intended interleaving. **Use latches/barriers** to create controlled interleavings.

### 19.10. Comparing LongAdder with AtomicLong while forgetting snapshots

`LongAdder.sum` offers good throughput yet is not necessarily an atomic snapshot under concurrent updates. **Choose by read-value semantics.**

### 19.11. Using subtraction as a `LongAccumulator` function

Accumulation order can vary; subtraction lacks associativity/commutativity for deterministic results. **Use a suitable mathematical operation** such as `max`/`min`/`sum`.

### 19.12. Forgetting the identity when constructing `LongAccumulator`

A wrong identity corrupts results, especially with `max`/`min` and negative numbers. **Choose the proper neutral identity for the operator.**

### 19.13. Using callbacks that depend on clock or random on every retry

Outputs can vary unexpectedly. **Compute a stable input once if business logic wants it fixed**, then use a pure callback.

### 19.14. Grouping two atomic variables and assuming an atomic transaction

Two CAS operations on two variables do not form a joint commit. **Design shared immutable state or dedicated transactions** when invariants span fields.

### 19.15. Using very CPU-heavy callbacks

Widens the gap between read and CAS, increasing failures/recomputations under contention. **Shorten callbacks, precompute independent parts, or change models.**

### 19.16. Treating a successful CAS as proof the state never changed

ABA allows a value to return to a prior state. If change history matters, **use versions/stamps**.

### 19.17. Printing unstable numbers as if always deterministic

Retry counts and completion times vary by scheduling. **Test invariants and use latches when proving retries.**

### 19.18. Using `AtomicReference` expecting it to make any mutable object thread-safe

An atomic reference protects only **swapping the reference**, not thread safety of internal mutable contents. **Use immutable snapshots or synchronized values.**

## 20. Comprehension check questions

**Question 1.** Why can a function passed to `AtomicInteger.updateAndGet` run more than once?

**Answer:** Because a CAS attempt can fail when another thread modifies the value, forcing the method to re-read and re-evaluate the function on the new state.

**Question 2.** If the lambda runs twice, is the value added twice by the same invocation?

**Answer:** No. Proposed values from failed CAS attempts are never committed; one normally completing invocation commits one update.

**Question 3.** When CAS fails, is an email sent inside the lambda rolled back?

**Answer:** No. CAS only controls the atomic state, not external side effects.

**Question 4.** Does `getAndUpdate` return the value from the first read or the value before the successful CAS?

**Answer:** The value **immediately before the update that succeeded**.

**Question 5.** What does `updateAndGet` return?

**Answer:** The new value that was atomically committed.

**Question 6.** In `accumulateAndGet(x, f)`, in what order does `f` receive its two arguments?

**Answer:** `(currentValue, suppliedX)`.

**Question 7.** Is `f(x)=x+1` safe in `updateAndGet` even though it is not idempotent?

**Answer:** Yes, provided it is pure, side-effect-free, and handles overflow as required.

**Question 8.** To increment a counter by 1, what simpler API exists?

**Answer:** `incrementAndGet` or `getAndIncrement`.

**Question 9.** Why is measuring "business commits" by incrementing a counter inside the lambda wrong?

**Answer:** It may also count failed evaluations caused by CAS contention.

**Question 10.** Does a callback throwing an exception automatically retry like a CAS failure?

**Answer:** No. Exceptions from the computation function propagate out, and that call commits no new proposal.

**Question 11.** In the latch example, why does the callback run exactly twice?

**Answer:** Because the first read is paused, the other thread changes `10→100`, causing the worker's first CAS to lose and recompute from `100`.

**Question 12.** Does `AtomicReference` protect mutating an `ArrayList` stored inside the reference?

**Answer:** No. It protects reference replacement, not concurrent mutation of mutable contents.

**Question 13.** What approach suits updating complex state with `AtomicReference`?

**Answer:** Use an immutable value/snapshot and return a new object from a pure lambda.

**Question 14.** What additional requirements does `LongAccumulator` place on its combining function?

**Answer:** Side-effect-free; for predictable results, the function should be associative and commutative, with a valid identity.

**Question 15.** Is `LongAdder.sum()` an atomic snapshot under concurrent updates?

**Answer:** No.

**Question 16.** Can you read time/random inside a lambda and still behave consistently across retries?

**Answer:** Not by default. Each retry may read a different value; if business logic requires a fixed input, generate it outside and capture it.

**Question 17.** Does a side effect placed outside the lambda after the method returns guarantee exactly-once DB/email?

**Answer:** No. It avoids duplication from internal CAS retries, yet does not create a cross-system transaction or eliminate request retries.

**Question 18.** Does `AtomicLongArray.updateAndGet(index,f)` atomically update the entire array?

**Answer:** No; atomicity applies only to the specified element.

**Question 19.** What is ABA?

**Answer:** State changes `A→B→A`, allowing a CAS expecting `A` to succeed despite intermediate changes.

**Question 20.** When should `AtomicStampedReference` be used?

**Answer:** When logic needs to know whether state changed via a version/stamp, not only its current value.

**Question 21.** Under high contention, what problems does a very slow callback cause?

**Answer:** Increases wait time, CAS failure probability, recomputation count, and CPU/GC overhead.

**Question 22.** How do you test reapplication deterministically instead of depending on scheduling?

**Answer:** Use a `CountDownLatch`/barrier to pause a callback after its read, have another thread update the value, and then release to force a CAS failure.

## 21. Official Java documentation

- [Oracle Java SE 27 — AtomicInteger](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): contracts for `getAndUpdate`, `updateAndGet`, `getAndAccumulate`, and `accumulateAndGet`, warnings on reapplication and side-effect-free functions.
- [Oracle Java SE 27 — AtomicLong](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): corresponding overloads for `long` integers.
- [Oracle Java SE 27 — AtomicReference](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): CAS on object references and updates via `UnaryOperator`/`BinaryOperator`.
- [Oracle Java SE 27 — AtomicLongArray](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicLongArray.html): per-index updates and warning that callbacks may be re-evaluated.
- [Oracle Java SE 27 — LongAccumulator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/LongAccumulator.html): side-effect-free requirement, associativity/commutativity, and unspecified combining order.
- [Oracle Java SE 27 — LongAdder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): distributed counter, `sum()` not an atomic snapshot amid updates.
- [Oracle Java SE 27 — AtomicStampedReference](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicStampedReference.html): using stamps/versions when ABA must be detected.
- [Oracle Java SE 27 — java.util.concurrent.atomic](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/package-summary.html): overview of atomic variables and concurrent accumulators.

**Conclusion:** A CAS update method can **evaluate its lambda multiple times** while **committing only the value from the successful CAS**. Therefore, the lambda must be **side-effect-free**, safely recomputable from new state, and never mutate published objects. Simple additions should use built-in atomic APIs; specialized accumulators need compatible operators. External events/DB/emails must be handled with dedicated transactions and idempotency rather than relying on CAS callback invocation counts.