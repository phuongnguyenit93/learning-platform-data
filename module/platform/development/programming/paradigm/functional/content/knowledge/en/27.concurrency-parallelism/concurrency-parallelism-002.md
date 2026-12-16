# Distinguishing Thread Safety, Determinism, and Parallelizability

Functional programming is often mentioned alongside parallel processing: immutable data, pure functions, and composition can reduce many risks caused by shared state. However, the three concepts **thread safety**, **determinism**, and **parallelizability** are **not synonymous**.

A counter using `AtomicInteger` can be **thread-safe**, yet the order in which threads receive counter values is **nondeterministic**. A function summing values with a single-threaded loop can yield a **deterministic** result, yet a parallel version sharing an accumulator variable is **unsafe**. An algorithm can be **decomposed into parallel tasks**, yet a lock protecting a shared resource makes it run slower than sequential execution.

We will learn how to clearly identify **what is guaranteed**, **within what scope it is guaranteed**, and **what conditions are required**. The focus is on the Java language model, the Stream API, data immutability, side effects, and the algebraic laws of combination — not merely how to call `parallelStream()`.

This lesson belongs to the **Concurrency and Parallelism** chapter of the **FUNCTIONAL_PROGRAMMING** module, supporting reasoning about pure functions, immutable data, higher-order functions, composition, lazy evaluation, Functor/Monad, and design trade-offs in functional-style software.

> **Target version:** Java examples use Java 17 and above, with `record` and `Stream.toList()`. A few examples use APIs from Java 8. Each code block may be treated as a standalone example if variable names, classes, or imports overlap. Results that depend on execution scheduling are explicitly noted as **not guaranteed**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Accurately define **thread safety**, **determinism**, and **parallelizability** according to observable contracts.
2. Identify a program that is **safe yet nondeterministic**, **deterministic sequentially yet unsafe concurrently**, or **correct in parallel yet no faster**.
3. Distinguish **race condition**, **data race**, **atomicity**, **visibility**, **happens-before**, **linearizability**, and execution order.
4. Explain why **pure functions**, **immutable inputs**, and **local state ownership** simplify parallelization without automatically guaranteeing every performance aspect.
5. Write Java Stream pipelines with `map`, `filter`, `reduce`, and `collect` matching ordering and partitioning requirements.
6. Prove the **identity**, **associativity**, and **compatibility** conditions that permit combining results from parallel branches.
7. Avoid shared mutable accumulators, callbacks with side effects, false assumptions about `forEach`/`findAny`, and `double` addition pitfalls.
8. Choose sequential, parallel, asynchronous, or synchronized strategies based on **correctness, observability, and empirical measurement**.

## 2. Three Independent Questions

Before evaluating a program, ask three distinct questions:

| Concept | Key Question | What Must **Not** Be Inferred |
|---|---|---|
| **Thread safety** | When operations are called concurrently per contract, do state and invariants remain valid? | Does not guarantee threads run in a single fixed order |
| **Determinism** | Given the same inputs, initial state, and specified environment, are observable outputs identical across runs? | Does not automatically prove safety under concurrent access |
| **Parallelizability** | Can work be split into overlapping parts and combined into a correct result? | Does not guarantee speedup, nor automatically make existing code thread-safe |

### A Reference Matrix

| Case | Thread-safe? | Deterministic result? | Parallelizable? |
|---|---|---|---|
| Function `x -> x * x` per number, no shared state | Yes, given stable input | Yes, given integer result with clear contract | Yes, elements are independent |
| Multiple threads calling `AtomicInteger.incrementAndGet()` | Yes for atomic increments | **Order threads receive numbers** is nondeterministic; final total upon completion can be deterministic | Can be called concurrently, though contending on one variable |
| Multiple threads writing to a plain `ArrayList` | No | Unreliable | Problem is decomposable; this implementation is wrong |
| Sequential loop summing immutable data | No shared state across threads if called independently | Yes per arithmetic contract | Can be redesigned into a parallel reduction |
| `parallelStream().map(pureFn).toList()` on an ordered `List` | Yes per Stream contract and suitable callback | Values and result order can be deterministic | Yes, though runtime overhead requires measurement |
| Multiple threads logging to a thread-safe logger | Can be safe regarding log structure | Order of log entries is not necessarily deterministic | Possible, though logging can be a bottleneck |

**The scope of observation is critical:** A pipeline may guarantee an identical *result list* yet **not** guarantee the *order of log prints* inside callbacks. Within the same program, one observed aspect may be deterministic while another is nondeterministic.

## 3. Concurrency vs. Parallelism

**Concurrency**: multiple tasks can be in progress during the same time period; their steps can **interleave**. A single-core CPU system can still handle multiple tasks concurrently through scheduling switches.

**Parallelism**: parts of work are genuinely **executed at the exact same instant** on different processing resources.

~~~text
Concurrent, interleaved:
Time ────────────────────────────────────>
Task A:    AAA       AAA        AAA
Task B:        BBB       BBB        BBB

Parallel (illustrating two processors):
Time ────────────────────────────────────>
Core 1:   AAAAAAAA  AAAAAAAA
Core 2:   BBBBBBBB  BBBBBBBB
~~~

An API returning `CompletableFuture` can help **express asynchronous work**, yet does not implicitly prove tasks run simultaneously on two cores. A `parallelStream()` may schedule multiple branches, yet does not promise always delivering speedup or running on a specific number of threads.

Distinguish four layers:

1. Can the **problem** be split?
2. Does the **algorithm** have a valid combination operation?
3. Is the **implementation** safe under concurrent access?
4. Does the **execution environment** have enough resources to run faster?

Skipping any layer can turn "turning on parallel" into an unruly change.

## 4. Thread Safety Is a Contract on Operations and Invariants

An object is **thread-safe** when permitted concurrent operations **uphold the contract** without requiring callers to add external synchronization beyond what is documented.

For example, with a counter:

- After each successful increment call, the value must increase by one unit.
- Once all calls finish, the total must match the number of increments.
- Updates must not be lost simply because threads interleave.

Yet thread safety is not merely "does not throw exceptions." A list can throw no errors and still **lose elements or hold inconsistent state**.

### Multiple Levels of Concurrency Guarantees

| Concept | Question |
|---|---|
| **Mutual exclusion** | Does it prevent multiple threads from entering a critical region simultaneously? |
| **Visibility** | When one thread writes a value, do others observe it per memory rules? |
| **Atomicity** | Is a multi-step operation observed as an indivisible single operation? |
| **Linearizability** | Can each concurrent operation be viewed as taking effect at a point between call and return, respecting real-time order? |
| **Liveness** | Do tasks have the chance to progress, or can deadlock/starvation occur even if data is uncorrupted? |

A structure can be **safe under one specific contract** without providing a **consistent snapshot across multiple consecutive operations**. For example, two separate `get` calls on a concurrent map do not automatically form an atomic transaction across two keys.

## 5. Data Race Example: Non-Atomic Increment

~~~java
import java.util.stream.IntStream;

class UnsafeCounter {
    int value;
}

UnsafeCounter counter = new UnsafeCounter();

IntStream.range(0, 100_000)
    .parallel()
    .forEach(i -> counter.value++);

System.out.println(counter.value);
// NOT guaranteed to be 100000.
~~~

`value++` is not an atomic operation:

~~~text
Thread A reads value = 7
Thread B reads value = 7
Thread A computes 8, writes value = 8
Thread B computes 8, writes value = 8

Two increments occurred, yet value only increased by one.
~~~

This is a **lost update**, a classic race condition. Having two threads access the same non-volatile variable via reads/writes lacking an appropriate happens-before relationship is also a **data race** in the Java memory model.

Occasionally small examples still print 100000; that **does not prove thread safety**. Race conditions depend on scheduling and JVM optimizations, so bugs can appear rarely or only surface under heavy load.

### Fixing With an Atomic Increment

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger counter = new AtomicInteger();

IntStream.range(0, 100_000)
    .parallel()
    .forEach(i -> counter.incrementAndGet());

System.out.println(counter.get()); // 100000 after terminal completes.
~~~

`AtomicInteger.incrementAndGet` increments under an appropriate atomic contract, so no updates are lost. Still, this remains a **shared write point**; all tasks must contend to update the same variable. If you only want to count or sum, a **reduction** without shared side effects is usually more appropriate.

## 6. volatile Solves Visibility, Not Atomicity of ++

~~~java
class MisleadingCounter {
    volatile int count = 0;
}
~~~

`volatile` establishes guarantees for reads/writes and memory ordering under the Java Memory Model. However:

~~~java
MisleadingCounter c = new MisleadingCounter();

IntStream.range(0, 100_000)
    .parallel()
    .forEach(i -> c.count++);

// NOT guaranteed c.count == 100000.
~~~

Reason: `count++` consists at least conceptually of **read → add → write**; `volatile` does not merge those three steps into a single compound atomic update.

Right choices depending on requirements:

- `AtomicInteger`/`AtomicLong` for atomic operations on a single value.
- `synchronized` or locks when protecting **invariants spanning multiple fields**.
- `LongAdder` when accumulating counts under high contention; note `sum()` is **not an atomic snapshot** while updates are ongoing.
- `Stream.mapToLong(...).sum()` or `reduce` when the task is really aggregation, needing no shared variable.

**No synchronization tool substitutes for defining the right contract.** If transferring funds between two accounts, atomically updating each balance individually does not automatically preserve the **total-assets invariant** across the operation.

## 7. Visibility and the Happens-Before Relationship

When threads communicate through memory, the issue is not just whether two threads overwrite each other: it is also **when a change becomes observable**.

~~~java
class StopSignal {
    volatile boolean stop;
}

StopSignal signal = new StopSignal();

Thread worker = new Thread(() -> {
    while (!signal.stop) {
        // Assumes short work, no long blocking.
    }
});

worker.start();
signal.stop = true;
worker.join();
~~~

This is a **simple signaling** example. The `volatile` update lets the worker observe the signal per the Java Memory Model; it is not an optimal way to wait because busy-looping wastes CPU. In real systems, prefer appropriate waiting/cancellation mechanisms like interruption, blocking queues, or synchronization primitives.

A **happens-before** relationship lets us reason about memory-visibility ordering across actions. For example:

- All actions by a thread before calling `Thread.start()` happen-before actions in the started thread according to Java rules.
- Actions of a completed thread happen-before another thread returns successfully from `join()` on that thread.
- `volatile` accesses, monitors (`synchronized`), and primitives in `java.util.concurrent` provide specific synchronization rules.

Do not rely on **`Thread.sleep(...)`** as proof that another thread's updates have appeared. Sleeping for a duration creates neither a result contract nor the required synchronization relationship.

## 8. Final Data, Records, and the Limits of Shallow Immutability

Unmodifiable values reduce the need for synchronization:

~~~java
record Point(int x, int y) {
    Point moved(int dx, int dy) {
        return new Point(x + dx, y + dy);
    }
}

Point original = new Point(1, 2);
Point updated = original.moved(3, 4);

System.out.println(original); // Point[x=1, y=2]
System.out.println(updated);  // Point[x=4, y=6]
~~~

`moved` does not mutate `original`'s state. Multiple threads reading the same record containing final primitives can work independently without write contention.

However, **records do not automatically make every referenced object immutable**:

~~~java
import java.util.ArrayList;
import java.util.List;

record Batch(List<Integer> values) {}

List<Integer> source = new ArrayList<>(List.of(1, 2));
Batch batch = new Batch(source);

source.add(3);
System.out.println(batch.values()); // [1, 2, 3]
~~~

The `values` field is final, yet the mutable list inside can still be mutated via an alias. Merely switching to a record is **not enough to make a multi-threaded pipeline safe**.

### Defensive Copying at the Right Layer

~~~java
import java.util.List;
import java.util.Objects;

record SafeBatch(List<Integer> values) {
    SafeBatch {
        values = List.copyOf(
            Objects.requireNonNull(values, "values")
        );
    }
}
~~~

`List.copyOf` creates a structurally unmodifiable snapshot from a mutable source, and `Integer` is immutable, so elements in the example remain stable. If a list contains **mutable objects**, copying the list is still **shallow immutability**; nested elements must also be addressed.

Note: objects must be **safely published** (*safe publication*) per Java Memory Model rules when sharing data across threads. The `final` keyword supports specific guarantees upon proper construction, yet does not permit letting `this` escape during construction or sharing unprotected mutable references.

## 9. Determinism Must Specify "What" Is Deterministic

A computation is considered **deterministic** if, given the **same inputs and specified initial conditions/environment**, we obtain the same **observable output** per contract.

~~~java
static int square(int value) {
    return value * value;
}

System.out.println(square(7)); // 49
~~~

Under Java integer semantics, `square(7)`'s output is deterministic. Yet determinism must always specify its scope:

| Observation | Can Be Deterministic? | Conditions |
|---|---|---|
| Return value of a pure function | Yes | Stable inputs and data domain |
| Element count in an aggregated result | Yes | Valid combiner, no lost elements |
| Log print order across multiple threads | Not by default | Needs an explicit ordering protocol |
| Element order of a `HashSet` | No encounter-order guarantee | Must sort/define order if important |
| Results using clock or random numbers | Not from pure function inputs alone | Must model clock/RNG seed and state explicitly |
| `double` sum when changing combination tree | Not guaranteed bit-for-bit identical | Must account for floating-point rounding |

A function calling `System.currentTimeMillis()` is not pure with respect to its passed arguments, even if invoked on a thread-safe thread. A function reading global mutable state likewise lacks deterministic output solely from its parameters.

**Result determinism does not mean the execution sequence of intermediate steps is fixed.**

## 10. Thread-Safe Yet Nondeterministic Result Order

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger sequence = new AtomicInteger(0);

Runnable taskA = () ->
    System.out.println("A=" + sequence.incrementAndGet());

Runnable taskB = () ->
    System.out.println("B=" + sequence.incrementAndGet());

Thread a = new Thread(taskA);
Thread b = new Thread(taskB);

a.start();
b.start();
a.join();
b.join();

System.out.println(sequence.get()); // 2
~~~

Atomic increments ensure the two tasks never receive the same incremented value. Yet:

~~~text
One schedule may yield:
A=1
B=2

Another schedule may yield:
B=1
A=2
~~~

Both outcomes are **valid**. The final total is `2` once both threads finish, yet **which thread gets which number** depends on the schedule.

Even the order of **printed lines** does not necessarily reflect the order numbers were acquired; a thread may acquire a number first and be paused before calling `println`. The problem has multiple observation levels, so you must define what constitutes the business result.

### The Concept of Linearizability

`AtomicInteger.incrementAndGet` provides an atomic update point: increments can be viewed as occurring in an order compatible with real-time ordering. Yet **that order can vary between runs**.

Therefore:

\[
\text{linearizable} \not\Rightarrow \text{deterministic scheduling}.
\]

Thread safety guarantees **results stay within the valid set of outcomes**, not that the valid set contains only one outcome.

## 11. Deterministic Sequentially Yet Unsafe Concurrently

A function using a shared accumulator:

~~~java
class SharedAccumulator {
    long total;

    void add(long value) {
        total += value;
    }
}

SharedAccumulator shared = new SharedAccumulator();

for (int n : new int[]{1, 2, 3, 4}) {
    shared.add(n);
}

System.out.println(shared.total); // 10 in sequential run.
~~~

If two or more threads concurrently call `shared.add(...)`, the read-add-write `total += value` can lose updates. **Deterministic sequential output does not prove an implementation is safe under concurrent access**.

If each call creates a local accumulator:

~~~java
static long sum(int[] values) {
    long total = 0L;
    for (int value : values) {
        total += value;
    }
    return total;
}
~~~

Each invocation owns its own `total` variable. Given an input array not mutated concurrently, multiple threads can call this function without sharing an accumulator. This is **thread confinement**: mutation exists, yet never escapes a single task's private scope.

Functional programming emphasizes minimizing observable effects; it **does not strictly forbid local mutable variables** when callers cannot observe that mutation.

## 12. Thread Safety Does Not Guarantee Multi-Step Transactions

~~~java
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, Integer> balances =
    new ConcurrentHashMap<>();

balances.put("A", 100);
balances.put("B", 200);
~~~

Appropriate operations on `ConcurrentHashMap` are designed to be safe under concurrent calls. However, if you do:

~~~java
int from = balances.get("A");
int to = balances.get("B");

balances.put("A", from - 10);
balances.put("B", to + 10);
~~~

the two update calls **do not form an atomic transaction**. Another thread may observe A decreased while B has not yet increased; two concurrent transfers can interleave and break business rules.

Better choices require **modeling the invariant**:

- Protect the **entire state transition** with an appropriate lock or transaction.
- Combine multiple fields into an immutable state and update the whole atomically via mechanisms like `AtomicReference<State>` with a CAS loop when appropriate.
- Use database transactions when invariants span persisted data.
- Assign state ownership to an actor/task that serializes commands if the architecture fits.

**A thread-safe container does not mean any sequence of calls on it forms a business-level thread-safe operation.**

## 13. Parallelizability Begins With Problem Decomposition

A well-parallelizable problem typically satisfies:

1. Input can be split into \(X_1,\ldots,X_k\).
2. Parts \(f(X_i)\) can be computed independently or with controlled communication.
3. A combination operator \( \otimes \) exists to form the final result.
4. The combination preserves semantics when the runtime changes the split or combination tree.

~~~mermaid
flowchart TD
    A["Input X"] --> B["Split X1, X2, ..., Xk"]
    B --> C["f(X1): private state"]
    B --> D["f(X2): private state"]
    B --> E["f(Xk): private state"]
    C --> F["combine under valid laws"]
    D --> F
    E --> F
    F --> G["Result R"]
~~~

An **element-wise map** transformation fits very well:

~~~java
import java.util.List;

List<Integer> values = List.of(1, 2, 3, 4);

List<Integer> squares = values.parallelStream()
    .map(n -> n * n)
    .toList();

System.out.println(squares); // [1, 4, 9, 16]
~~~

Here:

- Each `n -> n * n` depends only on `n` and mutates no shared state.
- The `List` source has encounter order.
- `Stream.toList()` preserves result encounter order for ordered sources, even if mappers run on different schedules.
- Each element is processed independently in meaning; **do not** infer the pipeline is faster on four tiny elements.

## 14. Pure Functions Aid Parallelization, Yet All Dependencies Must Be Examined

Consider:

~~~java
static long tax(long cents) {
    return cents / 10;
}
~~~

If integer rounding is the chosen contract, this function **reads no external state and writes no effects**, so multiple elements can be processed independently.

Conversely:

~~~java
static long taxUsingClock(long cents) {
    long second = System.currentTimeMillis() / 1000L;
    return second % 2 == 0 ? cents / 10 : cents / 20;
}
~~~

The second function can return different results for the same argument at different times; it is not pure with respect to `cents` alone. Another callback might read mutable configuration, files, or the network and face the same issue.

To improve determinism, **pass dependencies as parameters**:

~~~java
record TaxRate(long numerator, long denominator) {
    TaxRate {
        if (denominator <= 0 || numerator < 0) {
            throw new IllegalArgumentException("Invalid rate");
        }
    }
}

static long applyTax(long cents, TaxRate rate) {
    return Math.multiplyExact(cents, rate.numerator())
        / rate.denominator();
}
~~~

When `TaxRate` is immutable and supplied as a snapshot, computation is easier to test and reason about. If multiplication overflow is a risk, the example fails fast using `Math.multiplyExact`; real monetary systems may require `BigInteger`/`BigDecimal` and explicit rounding rules.

**Pure functions are a major advantage**, yet if all tasks must still call a single sequential service, the source is locked, or merging results is too costly, the whole pipeline still might not speed up.

## 15. Stateless and Non-Interfering in the Stream API

Java Streams encourage callbacks to be:

- **Stateless:** callback results do not depend on mutable state changing across invocations.
- **Non-interfering:** callbacks do not modify the Stream source in a contract-breaking way.

~~~java
List<Integer> source = List.of(1, 2, 3, 4);

List<Integer> evenSquares = source.parallelStream()
    .filter(n -> n % 2 == 0)
    .map(n -> n * n)
    .toList();

System.out.println(evenSquares); // [4, 16]
~~~

In the example's data semantics, `filter` and `map` operate independently, are easy to test, and leave the source untouched.

Counterexample:

~~~java
import java.util.ArrayList;

List<Integer> source = new ArrayList<>(
    List.of(1, 2, 3, 4)
);

// Do not mutate the source like this:
// source.parallelStream()
//     .forEach(n -> source.add(n * 2));
~~~

Mutating the source while traversing it is **interference**. Depending on the collection and traversal mode, this can throw `ConcurrentModificationException`, corrupt data, or behave inconsistently with the Stream contract.

**Caution:** `List.copyOf(source)` provides a structural snapshot, yet only **shallowly**; if elements remain mutable and are edited concurrently, callbacks can still observe inconsistent state.

## 16. Do Not Use a Shared Mutable Result in Parallel forEach

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> result = new ArrayList<>();

List.of(1, 2, 3, 4).parallelStream()
    .map(n -> n * 2)
    .forEach(result::add); // WRONG: ArrayList is not thread-safe.
~~~

The number-transformation algorithm is **parallelizable**, yet the implementation using an unsynchronized shared result list is **unsafe**.

Appropriate way to write it:

~~~java
List<Integer> result = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(n -> n * 2)
    .toList();

System.out.println(result); // [2, 4, 6, 8]
~~~

The framework manages splitting/merging data chunks and returns a list in encounter order. Users do not need to mutate a shared `ArrayList` via `forEach`.

### What About Using synchronizedList?

~~~java
List<Integer> output =
    java.util.Collections.synchronizedList(
        new java.util.ArrayList<>()
    );

List.of(1, 2, 3, 4).parallelStream()
    .forEach(output::add);
~~~

Individual `add` calls are synchronized by the wrapper, avoiding structural list races. However:

- **Insertion order** depends on scheduling, not guaranteed to be `[1,2,3,4]`.
- A shared lock can negate parallel speedups.
- Iterating over a synchronized collection may require **external synchronization** per API documentation; the wrapper does not turn arbitrary sequences of operations into a transaction.

**Operation safety**, **result order**, and **speedup potential** are three independent conditions.

## 17. Ordered Output Does Not Mean Callbacks Run in Order

~~~java
import java.util.List;

List<Integer> ordered = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(n -> {
        System.out.println("processing " + n);
        return n * 10;
    })
    .toList();

System.out.println(ordered); // [10, 20, 30, 40]
~~~

With an ordered `List` source, the final list **preserves positional order**. However, the `processing ...` lines may appear in a different order, or in other optimization contexts callbacks may be processed in ways unsuitable for inferring effect counts.

### Four Types of Order to Distinguish

1. **Encounter order:** the order declared by the source and pipeline, if any.
2. **Execution order:** the order in which the runtime executes callbacks; sequential execution is not promised for parallel streams.
3. **Completion order:** which task finishes first; may differ from start order.
4. **Result order:** the order guaranteed by the terminal operation in the final value.

Specifically, `Stream.toList()` on an ordered stream preserves **result order**; it does not promise mapper **execution order**.

Do not turn logging, sending emails, or updating accounts into mandatory side effects inside `map` just because the final result is properly ordered.

## 18. findFirst, findAny, forEach, and forEachOrdered

~~~java
import java.util.List;

List<Integer> numbers = List.of(5, 8, 12, 3);

int first = numbers.parallelStream()
    .filter(n -> n % 2 == 0)
    .findFirst()
    .orElse(-1); // 8

int any = numbers.parallelStream()
    .filter(n -> n % 2 == 0)
    .findAny()
    .orElse(-1); // Either 8 or 12 is valid.
~~~

**`findFirst`** honors encounter order of ordered sources; **`findAny`** allows picking any matching element, favoring certain parallel strategies.

~~~java
numbers.parallelStream()
    .forEach(System.out::println);
// Print order is not guaranteed.

numbers.parallelStream()
    .forEachOrdered(System.out::println);
// Follows List encounter order: 5, 8, 12, 3.
~~~

`forEachOrdered` enforces action execution order per encounter order when the stream is ordered, which can reduce parallel execution opportunities at the terminal stage. `forEach` imposes no such order.

**Do not confuse:** `findAny` does not make results wrong if the contract only asks for *a valid matching element*. It is only **unsuitable** when business logic demands *the first element*.

## 19. Short-Circuiting and Optimizations Do Not Guarantee Callback Counts

Intermediate Stream operations are typically lazy:

~~~java
List<Integer> source = List.of(10, 20, 30);

long count = source.stream()
    .map(n -> {
        System.out.println("map: " + n);
        return n * 2;
    })
    .count();

System.out.println(count); // 3
~~~

Java can deduce the element count from a sized source and **never invoke `map` at all**. This is permitted when callbacks are not used to produce business effects.

Similarly, `anyMatch`, `findFirst`, or `limit` can stop before traversing every element. In a parallel stream, multiple running branches may already have started processing other elements before the stop condition is observed; do not infer exact callback counts from short-circuiting results.

### Flawed Example of Effect Expectations

~~~java
// WRONG if guaranteed notification for every element is required:
// source.parallelStream()
//     .peek(notificationService::send)
//     .count();
~~~

`peek` is intermediate and meant mainly for observation/debugging; the runtime can skip the callback when unneeded for the terminal operation. If sending notifications is the goal, **extract the target dataset** and place the sending action at an orchestration boundary with proper error and ordering policies.

## 20. Valid Combination: Associativity and Identity

A pipeline splitting data for aggregation can work independently if the combination operator \(\otimes\) has an **identity element** \(e\) and **associativity**:

\[
e\otimes a = a\otimes e = a
\]

\[
(a\otimes b)\otimes c = a\otimes(b\otimes c).
\]

For instance, mathematical integer addition has identity \(0\):

\[
0+a=a+0=a,\qquad
(a+b)+c=a+(b+c).
\]

In Java, `BigInteger` can represent sums without overflowing finite integer types:

~~~java
import java.math.BigInteger;
import java.util.List;

List<Long> values = List.of(
    Long.MAX_VALUE, 1L, -2L, 7L
);

BigInteger sum = values.parallelStream()
    .map(BigInteger::valueOf)
    .reduce(BigInteger.ZERO, BigInteger::add);

System.out.println(sum); // 9223372036854775813
~~~

With `BigInteger` addition, the runtime can split into segments and combine along different trees while still getting the exact same sum.

### Compatibility Between Accumulation and Combination

Associativity alone is not enough. A collector/reducer also requires:

\[
\operatorname{fold}(X\mathbin{+\!\!+}Y)
=\operatorname{combine}(\operatorname{fold}(X),\operatorname{fold}(Y))
\]

in result semantics for all valid sequences \(X,Y\). That is, **running the whole sequence in one pass** must equal **running each part and merging**.

A valid combination over **summaries** (sum/count/min/max) parallelizes more easily than one relying on order, global counters, or shared mutable state.

## 21. Counterexample: Subtraction and Tree-Dependent Results

~~~java
int result = List.of(10, 3, 2).parallelStream()
    .reduce(0, (a, b) -> a - b);
~~~

Subtraction is **not associative**:

\[
(10-3)-2 = 5
\]

yet:

\[
10-(3-2) = 9.
\]

`0` is also **not** a two-sided identity for subtraction:

\[
0-a\neq a.
\]

Thus, the code violates the preconditions of `reduce(identity, accumulator)` for grouping-independent results. A single run's output cannot serve as proof that the algorithm works across all parallel splits.

If you truly want *subtract each element from 0* in a defined order, a sequential loop can express that contract. If you want the **sum of negated numbers**, transform each element to its negation and use proper associative addition.

## 22. Floating-Point: Mathematical Addition vs. Machine Addition

On \(\mathbb{R}\), addition is associative; however, `double` addition rounds at every step:

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;   // 1.0
double right = a + (b + c);  // 0.0
~~~

Consequently, a parallel reduction over `double` can yield different results depending on splitting and grouping, even with zero data races and when the combiner represents real-number addition in the mathematical model.

Distinguish:

- **Thread-safe:** no concurrent access corrupts an accumulator.
- **Algorithmically aggregatable:** parts are merged via an operation.
- **Bit-for-bit deterministic:** is every bit of the result identical when regrouped?

These three statements are **not equivalent**.

### When Exact Reproducibility Is Needed

- Use the **smallest integer currency unit** (`long` with overflow checks or `BigInteger`) for money when domain permits.
- Use `BigDecimal` with defined precision and rounding rules; avoid rounding in each branch if grouping-independent merging is desired.
- If `double` must be used, define **acceptable error tolerance**, summation strategy, and reproducibility expectations; do not compare bit-for-bit unless algorithm and combination schedule are controlled.
- Do not enable `parallel()` solely because the combination *looks* like a numeric sum.

## 23. Collector: Parallelism Does Not Require CONCURRENT

Java's `Collector<T,A,R>` separates:

- `supplier` creating an accumulator `A`.
- `accumulator` folding an element `T` into `A`.
- `combiner` merging two accumulators.
- `finisher` producing final result `R`.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<Integer, ?, List<Integer>> collector =
    Collector.of(
        ArrayList::new,
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );

List<Integer> output = List.of(1, 2, 3, 4)
    .parallelStream()
    .collect(collector);
~~~

`ArrayList` is not thread-safe if multiple threads call `add` on **one instance**, yet this collector works in a parallel stream because the framework creates **independent accumulators**, accumulates separately, and merges them via `combiner` per contract.

Do not attach `Collector.Characteristics.CONCURRENT` to this implementation: that characteristic promises the accumulator is **safe when called concurrently by multiple threads on the same container**.

### Collector Characteristics Table

| Characteristic | What It Promises | What It Does Not Mean |
|---|---|---|
| `CONCURRENT` | Concurrent accumulation on the same container is supported | Every parallel collector must have it |
| `UNORDERED` | Collector does not require preserving encounter order | Data is automatically sorted |
| `IDENTITY_FINISH` | Accumulator can be used directly as final result | Finisher can perform arbitrary conversions |

For a collector returning a snapshot of a different type or needing defensive copying in the finisher, **do not** declare `IDENTITY_FINISH`.

### Built-In Collectors

~~~java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

Map<String, Long> counts = List.of("A", "B", "A")
    .parallelStream()
    .collect(Collectors.groupingBy(
        Function.identity(),
        Collectors.counting()
    ));

System.out.println(counts.get("A")); // 2
~~~

Choose standard collectors when they fit; they avoid many bugs from custom non-associative combiners or shared accumulators.

## 24. Thread-Safe Yet Poorly Scalable

Consider a structure protecting every operation with `synchronized`:

~~~java
final class LockedCounter {
    private long count;

    synchronized void increment() {
        count++;
    }

    synchronized long value() {
        return count;
    }
}
~~~

Calls under this contract are synchronized; no updates are lost when all threads follow the API. Yet all increments must acquire the **same monitor**, forcing threads to contend on a single sequential bottleneck.

For parallel aggregation, you can **avoid sharing a counter**:

~~~java
long count = java.util.stream.IntStream
    .range(0, 100_000)
    .parallel()
    .filter(n -> n >= 0)
    .count();

System.out.println(count); // 100000
~~~

The computation still carries split/merge overhead and is not guaranteed faster than a loop, yet it avoids every element writing to a single external mutable cell.

**A thread-safe structure can become a performance bottleneck.** Parallelism helps when we reduce shared state, not merely by swapping an unsafe structure for a locked one.

## 25. Amdahl's Law: Divisibility Does Not Equal Speedup

Suppose a task has fraction \(p\) that can be parallelized while the rest must run sequentially. A simple Amdahl model gives the theoretical speedup with \(N\) processors:

\[
S(N) = \frac{1}{(1-p)+\frac{p}{N}}.
\]

If \(p=0.8\) and \(N=4\):

\[
S(4)=\frac{1}{0.2+0.8/4}=2.5.
\]

This is an **idealized upper bound**, excluding task splitting, synchronization, data movement, allocation, garbage collection, cache contention, and hardware limits.

### When Parallel Streams Can Be Slower

- Data has only dozens of elements with very cheap per-element work.
- `sorted`/`distinct`/`limit` with ordering requirements restrict splitting.
- Every callback contends on the same lock or calls a sequential service.
- The source splits poorly or data is skewed, leaving one branch overloaded.
- Running multiple parallel pipelines simultaneously causes resource contention.
- Blocking I/O shares an executor not designed for blocking.

**Functional correctness** and **higher speed** are two separate goals that must be proven/measured independently.

## 26. CPU Parallelism and I/O Concurrency Are Different Design Problems

**CPU-bound**: computation primarily uses CPU, e.g., image transformation, encryption, numeric processing. Splitting data into independent parts can exploit multiple cores.

**I/O-bound**: most time is spent waiting on network, database, disk, or external services. Using concurrency/asynchrony helps avoid blocking an orchestration thread, yet requires **bounding concurrent requests**, timeouts, retries, and backpressure.

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> first =
    CompletableFuture.supplyAsync(() -> 10 * 10);

CompletableFuture<Integer> second =
    CompletableFuture.supplyAsync(() -> 20 * 20);

int total = first.thenCombine(second, Integer::sum).join();

System.out.println(total); // 500
~~~

`thenCombine` describes combining two results once both are ready. In this pure example, the sum is value-deterministic even if the tasks finish in different orders.

**Important caveat:** `supplyAsync` does not by default guarantee the two tasks run simultaneously, guarantee speedup, and `join` can throw `CompletionException` on failure. For real I/O, supply a suitable executor and cancellation/timeout policies rather than spawning unbounded work just because the API is asynchronous.

### Do Not Mask Errors With Missing Values

If a database request fails, do not casually convert it to `Optional.empty()` and report "not found." You can use:

~~~text
CompletableFuture<Result<Optional<Customer>, RepositoryError>>
~~~

or exceptional future completion policies, depending on architecture. A future completing with an empty result **differs** from a failed future. That distinction remains essential in functional-style concurrent design.

## 27. Order and Effects: The Functional Core Boundary

We generally want:

1. **Pure core:** produces a list of commands or results from immutable inputs.
2. **Effectful shell:** executes commands (send email, write DB, charge payment) under ordering, retry, and idempotency policies.

~~~java
import java.util.List;

record Order(String id, long totalInCents, boolean approved) {}
record ChargeCommand(String orderId, long cents) {}

static List<ChargeCommand> planCharges(List<Order> orders) {
    return orders.stream()
        .filter(Order::approved)
        .map(order ->
            new ChargeCommand(order.id(), order.totalInCents())
        )
        .toList();
}
~~~

`planCharges` is pure over stable data and **charges no real money**. Executing those `ChargeCommand`s is separate work:

~~~java
// Effect boundary (illustration):
// for (ChargeCommand command : commands) {
//     paymentGateway.charge(command);
// }
~~~

If parallel execution is desired, verify:

- Are commands independent by business key?
- Is a specific order required to prevent double charging?
- Are idempotency, partial failures, and cancellation handled?
- Is there a concurrency limit toward the payment provider?

**Pure functions simplify planning; they do not automatically make a sequence of external effects safe or deterministic.**

## 28. A Multi-Goal Example: Transaction Statistics

Compute:

- Count of approved transactions (or total processed).
- Total `long` cents per transaction, summed using `BigInteger` to avoid overflow.
- Sorted list of approved IDs for stable ordering.

~~~java
import java.math.BigInteger;
import java.util.List;

record Transaction(
    String id,
    long cents,
    boolean approved
) {}

record TransactionSummary(
    long count,
    BigInteger totalCents,
    List<String> approvedIds
) {
    TransactionSummary {
        approvedIds = List.copyOf(approvedIds);
    }
}

static TransactionSummary summarize(
    List<Transaction> transactions,
    boolean parallel
) {
    var source = parallel
        ? transactions.parallelStream()
        : transactions.stream();

    // Independent pipelines: each call creates a new Stream.
    long count = source.count();

    BigInteger total = transactions.stream()
        .map(t -> BigInteger.valueOf(t.cents()))
        .reduce(BigInteger.ZERO, BigInteger::add);

    List<String> approved = transactions.stream()
        .filter(Transaction::approved)
        .map(Transaction::id)
        .sorted()
        .toList();

    return new TransactionSummary(count, total, approved);
}
~~~

This design is **readable yet not optimized for parallelism**: only `count` can use the parallel Stream per the `parallel` flag, while the other two pipelines stay sequential. **Do not claim the entire aggregation runs in parallel.**

If all three outputs need parallelization and measurement confirms benefit, switch each pipeline to the same parallel strategy or design **a single summary collector** with proper accumulator/combiner and a finisher sorting the IDs. That design is more complex and requires proving no data is lost during combination.

### Benefit of Stable Results

When:

- Inputs are not mutated during the call.
- `Transaction` records have immutable components.
- `id` is non-null and unchanged.
- Sums use `BigInteger` and the ID list is sorted under consistent rules.

then `TransactionSummary` is deterministic by **value**. There is no need to reason about which thread handled which transaction.

## 29. Controlled Parallelization Without Reusing a Stream

To let all three computations follow the same strategy, create a **fresh stream per terminal operation**:

~~~java
import java.util.List;
import java.util.function.Supplier;
import java.util.stream.Stream;

static TransactionSummary summarizeConsistently(
    List<Transaction> transactions,
    boolean parallel
) {
    Supplier<Stream<Transaction>> source =
        () -> parallel
            ? transactions.parallelStream()
            : transactions.stream();

    long count = source.get().count();

    BigInteger total = source.get()
        .map(t -> BigInteger.valueOf(t.cents()))
        .reduce(BigInteger.ZERO, BigInteger::add);

    List<String> approved = source.get()
        .filter(Transaction::approved)
        .map(Transaction::id)
        .sorted()
        .toList();

    return new TransactionSummary(count, total, approved);
}
~~~

`Supplier<Stream<Transaction>>` creates a **new Stream** each time. A Stream object can only be consumed once; calling `count()` then `map(...)` on the same Stream violates its contract.

**Do not confuse:** the three terminal operations above run **sequentially one after another**. If `parallel=true`, *each pipeline* may run in parallel internally; the method does not run all three pipelines simultaneously. For small datasets, a single-pass approach or loop may be faster; measure before optimizing.

### Testing Consistency

~~~java
List<Transaction> data = List.of(
    new Transaction("T-2", 2_000, true),
    new Transaction("T-1", 3_000, false),
    new Transaction("T-3", -500, true)
);

TransactionSummary sequential =
    summarizeConsistently(data, false);

TransactionSummary parallel =
    summarizeConsistently(data, true);

assert sequential.equals(parallel);
assert sequential.count() == 3L;
assert sequential.totalCents().equals(
    BigInteger.valueOf(4_500)
);
assert sequential.approvedIds().equals(
    List.of("T-2", "T-3")
);
~~~

`TransactionSummary` is a record with properly normalized components, so `equals` checks value equality; do not compare references with `sequential == parallel`.

## 30. Hidden Costs: Sorting, Partitioning, and Synchronization

A simple pure `map` is typically suitable for parallelization by **algorithmic structure**. However, `sorted`, `distinct`, `limit`, `findFirst`, and operations needing **encounter order** can increase overhead:

~~~java
List<Integer> data = List.of(9, 4, 7, 1, 3);

List<Integer> firstTwoSmallest = data.parallelStream()
    .sorted()
    .limit(2)
    .toList(); // [1, 3]

List<Integer> firstTwoThenSorted = data.parallelStream()
    .limit(2)
    .sorted()
    .toList(); // [4, 9]
~~~

Swapping `sorted` and `limit` changes **semantics**. Do not optimize by reordering operations without proving equivalent results.

An infinite source with `sorted()` cannot produce results on demand, as sorting requires knowing the entire source order. An order-sensitive collector may require merge structures that preserve encounter order and add synchronization overhead.

**Functional programming does not exempt us from complexity analysis.** Consider source size, per-element cost, accumulator count, memory footprint, and coordination steps.

## 31. Liveness Failures and Task Cancellation

Thread safety in the sense of **uncorrupted data** is not enough for a concurrent program to behave well:

- **Deadlock:** two tasks wait on each other's locks and make no progress.
- **Starvation:** a task is delayed indefinitely while others keep progressing.
- **Livelock:** tasks keep reacting to one another without completing useful work.
- **Prolonged blocking:** a task holds a resource or pool worker while waiting on I/O without timeout.

~~~java
// Lock ordering bug pattern (illustration only):
// Thread A: lock(X), then wait for lock(Y).
// Thread B: lock(Y), then wait for lock(X).
// If both acquire their first lock, deadlock can occur.
~~~

A pipeline with only pure functions over immutable data **reduces contention points**, yet if surrounding frameworks or adapters use locks and I/O, liveness issues can still occur.

### Cancellation and Interruption

When working with `Thread`, `ExecutorService`, or futures, design cancellation and `InterruptedException` handling per contract. Do not assume canceling a running parallel stream or a blocking I/O operation will **immediately halt every task**.

Opening files, sockets, or database connections requires a **clear lifecycle**. With `Files.lines`, use `try-with-resources` to close the resource:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long nonEmptyLines(Path path) throws java.io.IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines
            .filter(line -> !line.isBlank())
            .count();
    }
}
~~~

The terminal operation `count` **does not replace closing**; deciding whether to use parallel on an I/O source must consider source characteristics, cost, and resource ownership.

## 32. Testing Concurrency Differs From Testing Pure Functions

A simple single test run is usually **not enough** to expose race conditions; one clean run does not prove an appropriate happens-before relationship exists.

For pure logic, verify:

- Same input produces same value.
- Invariants and edge cases.
- Sequential and parallel outputs match by **value**.
- Combiner satisfies identity/associativity/compatibility.

For concurrent stateful logic, also verify:

- Multiple tasks starting together (using barriers/latches).
- Varied input sizes and distributions.
- High-contention schedules, race/stress testing.
- No lost updates and no invalid states.
- Timeouts, interruptions, retries, completion, and cleanup.
- **Liveness** or completion bounds per system requirements.

### Example Verifying Aggregation Output

~~~java
import java.math.BigInteger;
import java.util.List;

static void checkParallelSum() {
    List<Long> data = List.of(
        Long.MAX_VALUE, Long.MIN_VALUE, 10L, 20L
    );

    BigInteger sequential = data.stream()
        .map(BigInteger::valueOf)
        .reduce(BigInteger.ZERO, BigInteger::add);

    BigInteger parallel = data.parallelStream()
        .map(BigInteger::valueOf)
        .reduce(BigInteger.ZERO, BigInteger::add);

    assert sequential.equals(parallel);
    assert parallel.equals(BigInteger.valueOf(29L));
}
~~~

Since `Long.MAX_VALUE + Long.MIN_VALUE = -1`, adding `10 + 20` gives `29`. Using `BigInteger` ensures split-and-merge partitioning does not alter the result due to overflow.

### Do Not Turn Side Effects Into Test Conditions

Do not write tests expecting "`peek` must print exactly 100 lines" and treat it as a `count` contract. Test **output data**, and move side effects requiring exact counts into a dedicated orchestration API.

For serious concurrent structures, specialized tools can explore schedules and concurrent correctness (e.g., stress tests/litmus tests, concurrency test frameworks), yet **no finite test suite replaces defining invariants and synchronization reasoning**.

## 33. Common Mental Traps Table

| Misconception | Accurate Understanding |
|---|---|
| "Thread-safe means results are always identical" | Thread safety permits multiple valid schedules; ordering may differ |
| "Deterministic function is safe concurrently" | Depends on shared state, publication, and synchronization |
| "Parallelizable means definitely faster" | Overhead, contention, data size, and sequential parts still apply |
| "Using record makes all data deeply immutable" | Final fields do not make mutable components immutable |
| "Using volatile makes ++ atomic" | Volatile does not merge read–add–write into one atomic operation |
| "AtomicInteger guarantees thread number order" | Guarantees only atomic updates, not scheduling |
| "ConcurrentHashMap makes multiple puts a transaction" | Per-operation safety does not guarantee multi-step invariants |
| "parallelStream automatically makes ArrayList safe" | Callbacks mutating a shared list still race |
| "Ordered toList result means map ran in order" | Result order and execution order differ |
| "findAny always returns the first element" | Only needs to return any matching element |
| "forEachOrdered makes all pipeline steps sequential" | Only commits terminal action order per encounter order |
| "Parallel requires collector to be CONCURRENT" | Separate accumulators and a combiner can be used |
| "Double addition is strictly associative" | Per-step rounding changes results when regrouped |
| "One passing stress test proves no races exist" | Races can depend on hard-to-reproduce schedules |
| "Side effects in peek run the full count" | Intermediate callbacks may be skipped |
| "Stream resources close automatically after terminal" | I/O sources require explicit close management |

## 34. Design Decision Process

~~~mermaid
flowchart TD
    A["Have work to process concurrently"] --> B{"Are inputs and dependencies stable?"}
    B -- "No" --> C["Snapshot / isolate I/O / define ownership"]
    B -- "Yes" --> D{"Can parts be split independently?"}
    C --> D
    D -- "No" --> E["Design explicit state machine / synchronization"]
    D -- "Yes" --> F{"Is there a valid combiner?"}
    F -- "No" --> G["Design accumulator and combination laws"]
    F -- "Yes" --> H{"Shared effects or data races?"}
    G --> H
    H -- "Yes" --> I["Remove shared mutation / pick sync mechanism"]
    H -- "No" --> J["Check determinism and required ordering"]
    I --> J
    J --> K["Test sequential/parallel, errors, and concurrency"]
    K --> L["Benchmark on real workload"]
    L --> M["Decide sequential, parallel, or async"]
    E --> K
~~~

This process separates **correctness** from **performance**. Do not use benchmarks to excuse data races; nor turn on parallelism when a simple sequential algorithm already meets requirements.

## 35. Practice Exercises

**Exercise 1 — Three concepts.** Define thread safety, determinism, and parallelizability in three distinct sentences. Explain why neither of the other two can be inferred from just one concept.

**Exercise 2 — AtomicInteger.** Two threads each call `incrementAndGet()` once on the same counter starting at `0`. What is the final total? Must thread A necessarily receive `1`?

**Exercise 3 — Lost update.** Why is `int count; count++;` unsafe when mutated by multiple threads? Does `volatile int count` fix the bug?

**Exercise 4 — Happens-before.** State a way to ensure the main thread knows a worker has finished and observes the proper result, instead of using `Thread.sleep(100)`.

**Exercise 5 — Record and List.** Is `record Batch(List<MutableItem> items)` enough to share safely? What does `List.copyOf` solve and what does it miss?

**Exercise 6 — Pure map.** Write `parallelStream().map(n -> n * n).toList()` on `List.of(2,3,4)`. What result order can be expected? What about callback execution order?

**Exercise 7 — Shared ArrayList.** Explain why `parallelStream().forEach(sharedList::add)` can fail. Rewrite it to collect results without shared mutation.

**Exercise 8 — synchronizedList.** Does wrapping `ArrayList` with `Collections.synchronizedList` make individual `add` calls safe? Does it guarantee encounter order or speedup?

**Exercise 9 — findFirst and findAny.** Given `List.of(5,8,12,3)`, filter even numbers using a parallel stream. What must `findFirst` return? What can `findAny` return?

**Exercise 10 — Short-circuiting.** Why must you not rely on `map`/`peek` being invoked a full number of times before `count` or `findFirst`?

**Exercise 11 — Reduce laws.** Prove identity/associativity for `BigInteger` summation. Why cannot subtraction be used as a monoid with identity `0`?

**Exercise 12 — Double.** Given `a=1e16`, `b=-1e16`, `c=1.0`, compute both groupings and explain the impact on parallel reduction.

**Exercise 13 — Concurrent collector.** Can a collector using separate `ArrayList` instances per branch be used in a parallel stream? Should it declare `CONCURRENT`? Why?

**Exercise 14 — Multi-operation.** Do two `get`/`put` calls on `ConcurrentHashMap` create an atomic money transfer between two accounts? State two alternative designs.

**Exercise 15 — Performance.** Given \(p=0.8\), \(N=4\), compute the ideal Amdahl speedup. Why might real measurements be lower?

**Exercise 16 — I/O vs CPU.** State the difference between CPU-bound processing with parallel streams and issuing many async I/O requests. What runtime limits must be considered?

**Exercise 17 — Functional core.** Why can `planCharges` be pure while `paymentGateway.charge` cannot? If dispatching in parallel, what additional contracts are needed?

**Exercise 18 — Deterministic output.** Given a parallel stream pipeline with pure `map` and ordered `toList`, where the mapper logs output, do the final list and logs share the same determinism?

**Exercise 19 — Testing.** Design at least five checks to compare a parallel collector against sequential processing, including empty sources and multi-partition merges.

**Exercise 20 — Design decision.** A transformation processes only 50 elements, each needing a few additions; it is parallelizable, yet the sequential version meets SLA. Should you enable `parallel()` immediately? Explain why.

### Suggested Answers

1. Thread safety: preserves contract and invariants under allowed concurrent access. Determinism: same inputs/conditions produce the same defined observable output. Parallelizability: work can be split and merged into a correct result. None automatically implies the others.
2. Final total is `2` once both increments succeed and finish. A can receive `1` or `2` depending on call scheduling.
3. `++` comprises read–add–write; two threads can read the same value and overwrite each other. `volatile` does not make the compound operation atomic; use atomic types, locks, or unshared reductions.
4. Use `Thread.join()` or a synchronization primitive / `Future.get()` with a completion and result-handover contract.
5. Insufficient because both list and elements can be mutable. `List.copyOf` prevents aliasing to the **list structure** at a point in time, without cloning `MutableItem` instances; element snapshots and safe publication are needed.
6. `[4,9,16]` for an ordered `List` source and terminal `toList`. Callback execution order is not promised.
7. `ArrayList` is not thread-safe; concurrent `add` calls can race and lose data. Use `parallelStream().map(f).toList()` with a pure mapper.
8. Yes for individual `add` calls properly synchronized via the wrapper. Does not guarantee element order since threads call `add` per schedule, nor speedup due to contention.
9. `findFirst` returns `8` per source order; `findAny` may return `8` or `12`.
10. Intermediate operations are generally lazy and may skip callbacks that do not affect the terminal result; short-circuiting may halt before full traversal.
11. `BigInteger.ZERO` is the identity and exact addition is associative. Subtraction is non-associative and `0-a != a`, violating two-sided identity.
12. `(a+b)+c=1.0`, `a+(b+c)=0.0` in standard `double` arithmetic. Different merge trees can yield different results even without data races.
13. Yes, when each accumulator is separate, the combiner is correct, and the framework handles branching. Do not declare `CONCURRENT` for `ArrayList` because concurrent accumulation on a single instance is unsafe.
14. No. Lock the **entire transfer step** or use a database transaction; or use immutable state updated atomically if contracts and scope permit.
15. \(S(4)=1/(0.2+0.8/4)=2.5\). Overhead, load balance, memory bandwidth, lock contention, and system resources can reduce speedup.
16. CPU-bound exploits multiple cores when work is independent and substantial. I/O-bound requires managing waiting tasks, executors, concurrency limits, timeouts, retries, cancellation, and backpressure; parallel execution alone does not solve this.
17. `planCharges` only transforms immutable data into commands; `charge` interacts with external systems. Parallel dispatch requires idempotency, business-key ordering, error handling, request limits, and result tracking.
18. The final list can be deterministic per encounter order; mapper logs have nondeterministic order and must not be treated as business output.
19. Compare empty; single element; large/negative/positive data; all two-way split points; three partitions with two merge trees; identity; sequential vs. parallel; test under concurrency and verify no leaked mutable containers.
20. No need to enable immediately. With 50 simple additions, parallel overhead easily outweighs useful work; keep code readable and benchmark only if real performance demands arise.

## 36. Pre-Parallelization Review Checklist

1. **Inputs:** Is the source immutable, properly snapshotted at the right level, and safely published across threads?
2. **Dependencies:** Do callbacks read global mutable state, clocks, randomness, or I/O that changes results?
3. **Purity:** Can a pure transformation be separated from external effects?
4. **Races:** Are multiple threads reading/writing the same memory location without appropriate synchronization?
5. **Atomicity:** Are multi-step business operations protected as a single unit where needed?
6. **Visibility:** Are proper happens-before relationships and completion contracts in place?
7. **Thread safety:** Do shared mutable structures provide guarantees matching their usage?
8. **Determinism:** Must values, result order, or also effect order be deterministic?
9. **Encounter order:** Are `findFirst`, `findAny`, `forEach`, and `forEachOrdered` chosen appropriately?
10. **Laziness:** Does anything depend on `map`/`peek` invocation counts?
11. **Reduction:** Do identity, associativity, and compatibility hold when splitting and merging?
12. **Numerics:** Are there integer overflows, `double` rounding issues, or unstated monetary rules?
13. **Collector:** Are `CONCURRENT`/`UNORDERED`/`IDENTITY_FINISH` declared accurately per contract?
14. **Resources:** Are I/O sources closed; do tasks have timeouts, cancellation, and error policies?
15. **Liveness:** Is there any risk of deadlock, starvation, contention, or prolonged blocking?
16. **Performance:** Do per-element cost, source size, balance, allocations, and GC support parallelism?
17. **Testing:** Have sequential/parallel value equivalence, shared-data stress tests, and edge cases been verified?
18. **Architecture:** Is a dedicated executor, concurrency limit, or business-key ordering required?
19. **Simplicity:** Would a pure sequential loop satisfy requirements with less risk?
20. **Evidence:** Are benchmarks/profiles and business contracts available to justify the choice?

**Summary:** **Thread safety** concerns maintaining invariants under permitted concurrent access; **determinism** concerns reproducing defined observable outputs; **parallelizability** concerns decomposing, overlapping execution, and combining correctly. These three properties are related yet **do not replace one another**. Pure functions, immutable data, and algebraic combination laws reduce shared state, making parallelization easier to reason about. However, scheduling, effect ordering, floating-point arithmetic, I/O, synchronization overhead, and sequential work still require separate contracts and verification. Choose parallel execution **after** ensuring correctness, then use real measurements to decide whether it is worthwhile.
