# Side Effects, Shared Accumulators, and Race Conditions in Pipelines

In Java, `Stream` and `parallelStream` make data transformation pipelines expressive, yet introduce a trap: **callbacks inside a pipeline are still ordinary Java code** capable of mutating variables, writing logs, making HTTP calls, or appending elements to an external collection. When switched to parallel execution, these hidden effects can trigger **data races**, dropped elements, schedule-dependent results, or even corrupted data structures.

A seemingly harmless line of code:

```java
List<Integer> result = new ArrayList<>();

IntStream.range(0, 10_000)
    .parallel()
    .forEach(result::add);
```

**Is not a safe way to collect results.** `ArrayList` is not designed for multiple threads calling `add` concurrently without synchronization; results can lose elements, corrupt structure, or throw exceptions. "Passing in a few test runs" is no proof of safety.

A more contract-compliant expression:

```java
List<Integer> result = IntStream.range(0, 10_000)
    .parallel()
    .boxed()
    .collect(Collectors.toList());
```

Here `collect` manages suitable **accumulators** and combines intermediate results per the Collector contract. Notably, the collector **does not necessarily return a modifiable collection**, and correctness does not come from wrapping a shared list with `synchronized` yourself.

This lesson belongs to the **Concurrency and Parallelism** chapter of the **FUNCTIONAL_PROGRAMMING** module. The focus is how FP thinking — pure functions, immutability, composition, associative reductions — reduces reliance on mutable shared state. At the same time, the lesson clarifies practical limits: the Stream API does not eliminate side effects, automatically handle synchronization, guarantee speedups, or turn every collector into a concurrent collector.

**Versions:** core examples use Java 8+. Code using `Stream.toList()` is noted as Java 16+, and `record` or `sealed` as Java 17+. Short code blocks are standalone snippets or carry stated assumptions; sections marked "complete program" can be saved into a Java 8 file.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **concurrency**, **parallelism**, and **deterministic** outcomes.
2. Explain side effects, shared state, and **data races** inside `map`, `filter`, `peek`, and `forEach` callbacks.
3. Distinguish a **stateless** Stream operation from a potentially **stateful** callback.
4. Explain why concurrently writing to shared `ArrayList`, `HashMap`, or plain counters can fail.
5. Use `collect`, built-in collectors, and lawful `reduce` instead of updating shared accumulators.
6. Understand the roles of `supplier`, `accumulator`, `combiner`, and `finisher`, as well as the difference between **parallel collectors** and **concurrent collectors**.
7. Distinguish **thread safety**, **encounter order**, **side-effect order**, and **result stability**.
8. Design key-based deduplication, grouping, and summation independent of thread ordering.
9. Identify side effects in sources, mutable elements, and closures, even when target collections are thread-safe.
10. State conditions required for effective parallel optimization, testing approaches, and limits of the Stream API.

## 1. Concurrency, Parallelism, and Race Conditions Are Not Synonymous

**Concurrency** is the ability to manage multiple tasks over the same time period, even if the CPU does not execute them at the exact same instant. **Parallelism** is tasks genuinely executing simultaneously on distinct processing units.

A Java pipeline:

```java
values.stream()
    .map(x -> x * 2)
    .collect(Collectors.toList());
```

defaults to requesting **sequential mode**.

Another pipeline:

```java
values.parallelStream()
    .map(x -> x * 2)
    .collect(Collectors.toList());
```

requests **parallel mode**. Thread count, speedup, and exact partitioning depend on the source, pipeline, runtime, resources, and execution environment.

A **race condition** occurs when behavior depends on the timing/order of interleaved operations; a **data race** under the Java Memory Model occurs when conflicting accesses to the same variable, at least one a write, lack a required *happens-before* relationship.

For example, two threads both executing `count++` can suffer **lost updates**. That is both a common race condition and involves a data race when using an unsynchronized plain `int`.

### Three Things to Separate

| Concept | Core Question |
| --- | --- |
| Concurrency | Are multiple tasks managed over overlapping time intervals? |
| Parallelism | Are tasks genuinely executed simultaneously? |
| Determinism | Do identical inputs yield identical observable outputs regardless of valid schedules? |

A program can run in parallel **and remain deterministic** when computations are independent and merged lawfully. Conversely, a single-threaded program can still be nondeterministic due to reading clocks, randomness, or I/O; do not conflate these two axes.

## 2. Stream Pipelines and Where Side Effects Appear

A Stream typically has a source, intermediate operations, and a terminal operation:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class Pipeline {
    static void demo() {
        List<Integer> data = Arrays.asList(1, 2, 3, 4);

        List<Integer> squares = data.stream()
            .filter(n -> n % 2 == 0)
            .map(n -> n * n)
            .collect(Collectors.toList());

        System.out.println(squares); // [4, 16]
    }
}
```

`filter` and `map` can accept **pure** callbacks, yet the API does not verify callback purity.

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();

List<Integer> result = values.stream()
    .map(n -> {
        counter.incrementAndGet();
        return n * n;
    })
    .collect(Collectors.toList());
```

Here `map` remains a **stateless intermediate operation under Stream API classification**, yet the **callback** mutates `counter`, giving the pipeline side effects.

**Do not confuse:**

- *Stateless operation:* an intermediate operation needing no element history to perform its own role.
- *Stateless behavioral parameter:* a callback not relying on externally mutating state.
- *Pure function:* given valid inputs, produces no observable effects and outputs depend solely on inputs.

A stateless `map` operation can receive a **stateful callback**, violating the assumptions Streams rely on for safe and efficient processing.

## 3. Why Is `counter++` Not Atomic?

Suppose we have a variable:

```java
int counter = 0;
```

Conceptually, `counter++` involves:

```text
1. Read counter
2. Compute counter + 1
3. Write counter
```

Two threads can interleave:

```text
Initial value: counter = 0

Thread A              Thread B
--------              --------
read 0
                      read 0
compute 1
                      compute 1
write 1
                      write 1

Final value: 1, not 2.
```

Diagram:

```mermaid
sequenceDiagram
    participant A as Thread A
    participant M as Shared counter
    participant B as Thread B
    A->>M: read: 0
    B->>M: read: 0
    A->>A: compute 0 + 1
    B->>B: compute 0 + 1
    A->>M: write: 1
    B->>M: write: 1
    Note over M: One increment is lost
```

In Java, incrementing an `int` held on an object outside the callback:

```java
final class MutableCounter {
    int value;
}

MutableCounter counter = new MutableCounter();

IntStream.range(0, 100_000)
    .parallel()
    .forEach(i -> counter.value++);
```

**Unsafe.** `counter.value` suffers conflicting unsynchronized reads and writes; the final value is not guaranteed to be `100_000`. A run returning the exact count by luck does not prove the program is race-free.

### Why Can't We Write `int count = 0;` and Mutate It in a Lambda?

Java only allows lambdas to capture local variables that are **final or effectively final**. Hence the following fails to compile:

```java
int count = 0;

// Does not compile: count is not effectively final.
// IntStream.range(0, 100).parallel().forEach(i -> count++);
```

This rule **blocks one form of local variable mutation**, yet does not prevent capturing a **final reference to a mutable object** and mutating its fields. `final` fixes the reference, **not making the object immutable or thread-safe**.

## 4. Familiar Bug: Appending to a Shared `ArrayList`

Suppose we want even numbers from `0` to `9_999`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

class UnsafeList {
    static void demo() {
        List<Integer> out = new ArrayList<>();

        IntStream.range(0, 10_000)
            .parallel()
            .filter(n -> n % 2 == 0)
            .forEach(out::add);

        System.out.println(out.size()); // Not guaranteed 5000.
    }
}
```

`ArrayList.add` modifies **internal size and backing array**. Multiple threads writing to the same `ArrayList` without coordination can cause:

- Missing elements or wrong counts.
- Overwritten elements.
- Inconsistent structural observations.
- Exceptions or unpredictable results.

There is no need to reproduce the failure on every run: **safety is absent by contract**.

### Proper Pattern: Collect via Collector

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<Integer> evens = IntStream.range(0, 10_000)
    .parallel()
    .filter(n -> n % 2 == 0)
    .boxed()
    .collect(Collectors.toList());

System.out.println(evens.size()); // 5000
```

With an encounter-ordered `IntStream.range` source and standard `toList` collector, the result List preserves source order under ordered collection; if an `ArrayList` type is specifically needed, use `Collectors.toCollection(ArrayList::new)`.

**Key point:** `Collectors.toList()` **does not guarantee the result is an `ArrayList` or modifiable**, yet it provides an **appropriate collection mechanism** for both sequential and parallel pipelines per contract.

## 5. Why Is `collect` Safe Even Though `ArrayList` Is Not Thread-Safe?

A collector without the `CONCURRENT` characteristic can allocate multiple **separate accumulators** for data partitions:

```text
Source 0..9
   |
   +-- partition A [0,1,2] -> private ArrayList A
   +-- partition B [3,4,5] -> private ArrayList B
   +-- partition C [6,7,8,9] -> private ArrayList C
   |
   +-- combiner merges accumulators
   |
   +-- resulting List
```

```mermaid
flowchart TD
    A["Stream source"] --> B["Partition data"]
    B --> C["Accumulator A"]
    B --> D["Accumulator B"]
    B --> E["Accumulator C"]
    C --> F["Combiner"]
    D --> F
    E --> F
    F --> G["Resulting Collection"]
```

We do not need multiple threads **concurrently calling `add` on the same `ArrayList`**. The library splits work and merges data per the Collector contract.

Specifying `ArrayList`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

ArrayList<Integer> result = IntStream.range(0, 1000)
    .parallel()
    .boxed()
    .collect(Collectors.toCollection(ArrayList::new));
```

`ArrayList::new` is a **supplier creating a fresh empty instance**. That differs fundamentally from providing one pre-created shared list.

**Do not conclude `ArrayList` magically became thread-safe.** It remains unsafe for arbitrary concurrent writes after being returned; collector correctness comes from **lawful accumulation and merging**.

## 6. Another Mistake: A Supplier Returning the Same Shared Object

Never write:

```java
List<Integer> shared = new ArrayList<>();

// WRONG: supplier returns the exact same instance for every accumulator.
// List<Integer> result = values.parallelStream()
//     .collect(Collectors.toCollection(() -> shared));
```

Why is this wrong?

1. The supplier may be called multiple times during parallel collection.
2. Always returning `shared` lets branches write to **the same object**.
3. The combiner may receive **two references to the same object**, causing severe bugs (like adding a list to itself).
4. Reusing the collector or re-running the pipeline mixes data across runs.

Right way:

```java
List<Integer> result = values.parallelStream()
    .collect(Collectors.toCollection(ArrayList::new));
```

Here `values` is an existing `Collection<Integer>` not mutated during stream traversal.

**Essential supplier requirement:** return a **fresh, empty, independent accumulator** on every invocation per the collector contract.

## 7. Does `synchronizedList` Solve Everything?

A list can be wrapped with a synchronized wrapper:

```java
List<Integer> shared =
    java.util.Collections.synchronizedList(
        new java.util.ArrayList<>()
    );

IntStream.range(0, 10_000)
    .parallel()
    .forEach(shared::add);
```

The wrapper synchronizes individual `add` calls per contract, preventing internal data races inside `add` **provided all accesses go properly through the wrapper**.

However:

- **Insertion order** depends on thread scheduling; not necessarily `0,1,2,...`.
- Contending on one lock per `add` can make parallel runs **slower**.
- Combining multiple operations into a **logical transaction** is not atomic just because individual calls are synchronized.
- When iterating a `synchronizedList`, callers must **manually synchronize around iteration** per JDK contract if concurrent modification occurs.
- Reading or writing through another reference bypassing the wrapper breaks safety.

Thus, `synchronizedList` is a **purpose-specific** synchronization tool, not the default way to collect a Stream.

**When collecting a `List` from a Stream, prefer `collect`.** When multiple producers genuinely must write concurrently to a shared structure, design explicit **event flows and synchronization policies**.

## 8. `AtomicInteger`: No Lost Updates, Yet Still an Effect

For a shared counter:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger count = new AtomicInteger();

IntStream.range(0, 10_000)
    .parallel()
    .forEach(i -> count.incrementAndGet());

System.out.println(count.get()); // 10000
```

`incrementAndGet` is **atomic**: no lost updates like plain `count++`. Yet the callback still has **side effects on shared state**, and all branches update one object.

If the goal is simply counting elements, a clearer way is:

```java
long count = IntStream.range(0, 10_000)
    .parallel()
    .count();

System.out.println(count); // 10000
```

`AtomicInteger` fits when business logic genuinely needs a **concurrently updated counter**. It is unnecessary when the problem is merely aggregating a stream that already has a dedicated terminal operation.

### Atomic Does Not Mean Free of Business Races

Suppose:

```java
if (balance.get() >= cost) {
    balance.addAndGet(-cost);
}
```

The read and write are two separate operations. **The check-then-subtract sequence is not atomic**; two threads can pass the check concurrently and both subtract. Use an appropriate atomic compound operation or transaction depending on domain.

**Per-operation thread safety does not guarantee correctness for multi-step sequences.**

## 9. `LongAdder` and Contended Counters

For counters facing heavy concurrent updates, `LongAdder` can reduce contention compared to a single atomic variable:

```java
import java.util.concurrent.atomic.LongAdder;

LongAdder adder = new LongAdder();

IntStream.range(0, 10_000)
    .parallel()
    .forEach(i -> adder.increment());

System.out.println(adder.sum()); // 10000 after all tasks finish.
```

`LongAdder.sum()` is **not an atomic snapshot** while concurrent updates are in progress. Thus it suits metrics/statistics tolerant of approximate live reads, rather than replacing counters enforcing transactional invariants.

For simple Stream numeric summation, use:

```java
long total = IntStream.rangeClosed(1, 1000)
    .parallel()
    .asLongStream()
    .sum();

System.out.println(total); // 500500
```

**Comparison by goal:**

| Need | Usually Suitable Expression |
| --- | --- |
| Count Stream elements | `count()` |
| Sum Stream numbers | `sum()` or valid `reduce` |
| Metric counter updated long-term by many threads | `LongAdder` if observation semantics fit |
| Atomic counter with explicit read/update semantics | `AtomicInteger`/`AtomicLong` |
| Check-then-update balance or inventory | Atomic compound operation or transaction |

Using `Atomic*` or `LongAdder` to "patch" every side-effecting lambda changes the **mechanism** without fixing the **data model or business requirements**.

## 10. Result Correctness Differs From Execution Order

A pure pipeline:

```java
List<Integer> values = Arrays.asList(1, 2, 3, 4);

List<Integer> squares = values.parallelStream()
    .map(n -> n * n)
    .collect(Collectors.toList());

// [1, 4, 9, 16] with an encounter-ordered List source.
```

Mapper invocations may run in an order other than `1,2,3,4`, yet the collected List **preserves encounter order** by result contract.

If `System.out.println` is added:

```java
values.parallelStream()
    .map(n -> {
        System.out.println("Processing " + n);
        return n * n;
    })
    .collect(Collectors.toList());
```

Log lines may appear in varying orders even though the output list stays right.

**Distinguish:**

```text
Result element order:
  governed by encounter order and terminal/collector contracts.

Callback execution or log order:
  governed by scheduling; never infer it from the result list.
```

Never rely on console/log order inside `map` as a **business ordering key**. If deterministic processing order is required, model that order in data or pick a terminal operation with matching contracts.

## 11. `forEach` and `forEachOrdered` Are Not the Same

On a parallel stream:

```java
IntStream.range(0, 5)
    .parallel()
    .forEach(System.out::println);
```

`forEach` **does not guarantee encounter order**. Output may print in orders other than `0,1,2,3,4`.

To perform actions in encounter order:

```java
IntStream.range(0, 5)
    .parallel()
    .forEachOrdered(System.out::println);
```

`forEachOrdered` ensures actions execute **in encounter order** when the source has encounter order.

However:

- There is no promise each action runs on a **specific thread**.
- Enforcing order can curb parallel speedups.
- If the source is unordered, you cannot demand an undefined "original order."
- `forEachOrdered` does not turn side effects into pure data transformations.

**Choose methods by business output.** If an ordered collection is what you need, `collect(Collectors.toList())` is usually clearer than `forEachOrdered(shared::add)`.

## 12. `peek` Is Not a Place for Business Logic

`peek` is designed primarily for pipeline **observation/debugging**:

```java
List<Integer> result = values.stream()
    .peek(n -> System.out.println("Saw: " + n))
    .map(n -> n * 2)
    .collect(Collectors.toList());
```

**Never use `peek` for mandatory audit logging**, payments, event publishing, or job status updates.

Why?

1. Intermediate Stream ops are **lazy**: without a terminal operation, `peek` does not run.
2. Optimizations may **skip evaluating certain stages/callbacks** when the terminal result can still be determined accurately; never treat `peek` invocation counts as an invariant contract.
3. In parallel streams, callback order can vary.
4. Critical side effects need **error handling, retries, transactions, and idempotency**, rather than hanging on an observation callback.

Example:

```java
long count = Arrays.asList(1, 2, 3).stream()
    .peek(System.out::println)
    .count();
```

In situations where the JDK determines `count()` from a `SIZED` source without traversing elements, `peek` lines **may never print**. Business logic **must never depend on `peek` definitely running**.

If auditing is needed, perform it at an explicit orchestration boundary with proper success/failure policies.

## 13. `reduce`: Combining Values, Not Mutating One Object Together

`reduce` expresses **combining multiple values into a single value**:

```java
import java.util.Arrays;
import java.util.List;

List<Integer> numbers = Arrays.asList(1, 2, 3, 4);

int total = numbers.parallelStream()
    .reduce(0, Integer::sum);

System.out.println(total); // 10
```

For `reduce(identity, accumulator)`, Java can partition the source and combine branch results. Essential conditions: the combiner is **associative**, has a valid identity, is independent of thread schedule, and mutates no shared state.

Associativity:

\[
(a \oplus b)\oplus c = a \oplus(b\oplus c)
\]

Identity \(e\):

\[
e \oplus a = a \oplus e = a
\]

For integer summation under Java's arithmetic rules, identity is `0`. For multiplication, identity is `1`.

### Why Not Use Subtraction in a Parallel Reduction?

```java
int result = numbers.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

Subtraction is not associative:

```text
(10 - 4) - 2 = 4
10 - (4 - 2) = 8
```

Nor is `0` a two-sided identity (`0 - a` does not equal `a`). In parallel pipelines, splitting and merging branches can yield results differing from the sequential order the author imagined.

**Reduction laws are semantic requirements, not optional optimization hints.**

### When Floating-Point Numbers Are Not Strictly Associative

`double` addition can differ due to rounding and merge order. Although mathematical real addition is associative, IEEE floating-point does not guarantee:

```text
(a + b) + c == a + (b + c)
```

for all `double` values.

When exact currency units are required, use integer minor units with overflow checks or `BigDecimal` with defined scale/rounding rules. Never assume parallel `double` `sum()` gives **identical bits** to sequential execution.

## 14. Mistake: Using `reduce` With a Mutable Accumulator

An anti-pattern:

```java
import java.util.ArrayList;
import java.util.List;

// Do not use this reduction style:
List<Integer> result = values.parallelStream()
    .reduce(
        new ArrayList<Integer>(),
        (acc, value) -> {
            acc.add(value); // mutate acc
            return acc;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
```

In `reduce(identity, accumulator, combiner)`, `identity` must be a **neutral value** usable across multiple branches, and combination must not depend on **mutating the same object** reused as identity.

Here, `new ArrayList<Integer>()` can be shared across branches as the identity, creating mutable shared state and violating reduction laws. `reduce` is **not** the right tool for appending elements to a mutable list.

**Use `collect`**:

```java
List<Integer> result = values.parallelStream()
    .collect(Collectors.toList());
```

Or when an `ArrayList` specifically is needed:

```java
ArrayList<Integer> result = values.parallelStream()
    .collect(Collectors.toCollection(ArrayList::new));
```

**Distinction:**

| Question | `reduce` | `collect` |
| --- | --- | --- |
| Building an immutable value result | Ideal when combiner obeys laws | Possible, often unneeded |
| Accumulating into mutable `List`/`Map` | Do not share mutable identity | Primary Collector use case |
| Merging branches | Associative value combiner | Combiner merges separate accumulators |
| Internal state | Avoid mutating side effects | Can encapsulate local mutation |
| Parallel requirements | Associativity/identity/non-interference | Contract-valid supplier/accumulator/combiner/finisher |

There is no rule that "`reduce` always beats `collect` for FP." **Correctness and result type** determine the choice.

## 15. `collect`: Supplier, Accumulator, Combiner

There are two key forms.

### Built-In Collector

```java
List<String> names = users.parallelStream()
    .map(User::name)
    .collect(Collectors.toList());
```

`User` is a hypothetical business type with a pure `name()` method.

### Three-Argument `collect`

```java
import java.util.ArrayList;
import java.util.Arrays;

ArrayList<String> list = Arrays.asList("A", "B", "C")
    .parallelStream()
    .collect(
        ArrayList::new,    // supplier
        ArrayList::add,    // accumulator
        ArrayList::addAll  // combiner
    );
```

Meaning:

1. **Supplier:** creates an empty, independent accumulator.
2. **Accumulator:** adds each element to the partition's accumulator.
3. **Combiner:** combines two accumulators from different partitions.

A broken combiner:

```java
// WRONG if multiple branches exist:
// (left, right) -> { }
```

can drop all data in `right`.

Another broken combiner might duplicate data by appending `left` to itself multiple times or using a shared object.

**For collections, standard collectors are safer by design** than writing intricate custom accumulators, because the library enforces the needed contracts.

## 16. Custom Collectors and Combination Laws

`Collector.of` builds a reusable collector:

```java
import java.util.ArrayList;
import java.util.stream.Collector;

static <T> Collector<T, ?, ArrayList<T>> toArrayList() {
    return Collector.of(
        ArrayList::new,
        ArrayList::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
}
```

In `Collector.of`, the combiner **returns the combined accumulator**, unlike the `void`-returning `BiConsumer<R,R>` of three-arg `Stream.collect`.

A valid Collector must obey key principles:

- Supplier creates an accumulator in an **empty/neutral** state.
- Accumulator uses its branch container without sharing state across branches, unless designed and properly declared concurrent.
- Combiner can merge different partitions and yield **equivalent results**.
- When a finisher exists, it transforms accumulated state into the final result per contract.
- Declared characteristics match the implementation.

A buggy example is a combiner concatenating strings while arbitrarily **reversing order** on one branch; outputs change when partitioning changes.

### Encapsulated Mutability Is Not a Bug

Using `ArrayList` as a mutable accumulator **inside a collector** is valid. What is wrong is an **uncontrolled shared mutable list** mutated across callbacks/branches without coordination.

## 17. `CONCURRENT` Does Not Mean "Usable in Parallel Streams"

A collector can run **correctly** on parallel streams **without** `Collector.Characteristics.CONCURRENT`.

- **Non-concurrent** collectors like `toList` use separate accumulators and combiners.
- A collector with **`CONCURRENT`** declares its accumulator can be **called concurrently by multiple threads on the same container** per contract.
- `UNORDERED` states results do not promise encounter order.
- `IDENTITY_FINISH` states finishing needs no meaningful type/state conversion beyond the accumulator (per Collector conditions).

Characteristics interact; `CONCURRENT` **does not imply `UNORDERED`**. For pipelines with encounter order, whether the runtime can use concurrent accumulation also depends on ordering demands and collector traits.

**Never slap `CONCURRENT` onto a collector using unthread-safe `ArrayList` or `HashMap`** hoping for a speedup.

### When Concurrent Collection Makes Sense

Example:

```java
java.util.concurrent.ConcurrentMap<String, Long> counts =
    events.parallelStream().collect(
        Collectors.groupingByConcurrent(
            Event::category,
            Collectors.counting()
        )
    );
```

`Event` is a hypothetical type with a pure, stable `category()` method. `groupingByConcurrent` supports concurrent accumulation and has **unordered** semantics. The resulting `ConcurrentMap` guarantees neither key order nor element order within groups.

Note that a "concurrent map" **does not automatically make mutable values inside the map thread-safe**, and downstream collectors may require separate synchronization coordinated by the library.

## 18. `groupingBy` and `groupingByConcurrent`

These two options are frequently misunderstood:

```java
Map<String, List<Event>> orderedStyle = events
    .parallelStream()
    .collect(Collectors.groupingBy(Event::category));
```

```java
java.util.concurrent.ConcurrentMap<String, List<Event>> concurrent =
    events.parallelStream()
        .collect(
            Collectors.groupingByConcurrent(Event::category)
        );
```

`Event` and `category()` are application-provided components.

**Key differences:**

| Aspect | `groupingBy` | `groupingByConcurrent` |
| --- | --- | --- |
| Default return type | `Map<K,List<T>>` | `ConcurrentMap<K,List<T>>` |
| Collector characteristics | Not concurrent by default | Concurrent, unordered |
| Usable on parallel stream | Yes, via local accumulators and combiners | Can accumulate concurrently |
| Group element order | Per encounter order/downstream contract when preserved | **Does not guarantee** source order |
| Specific map class | Do not assume `HashMap` | ConcurrentMap contract; do not guess concrete class |
| Best suited for | Grouping needing specific order/merge semantics | Unneeded encounter order, suitable group/data distribution |

If downstream is `Collectors.toList()`, lists inside `groupingByConcurrent`'s result **must not be assumed thread-safe for concurrent writes after collection**. Subsequent accesses to shared lists need their own contract.

### When Does Concurrent Grouping Help?

When data is large, the source splits cleanly, classification functions are pure, order inside groups is unneeded, and key count/distribution fit well. However, if all elements fall under **one single key**, accumulation contention can spike and speed suffers.

**Benchmark with real data**, rather than inferring speed from the word `Concurrent`.

## 19. `toMap`, `toConcurrentMap`, and Lawful Merge Functions

A pipeline counting quantities by SKU:

```java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

Map<String, Long> counts = orders.parallelStream()
    .collect(Collectors.groupingBy(
        Order::sku,
        Collectors.counting()
    ));
```

`Order` is a hypothetical type with a stable `sku()` method.

Another case: selecting the highest-version record per SKU:

```java
Map<String, Order> latest = orders.parallelStream()
    .collect(Collectors.toMap(
        Order::sku,
        Function.identity(),
        (a, b) -> a.version() >= b.version() ? a : b
    ));
```

Caution: if **two records have equal version**, the merge picks `a`. In **unordered or concurrent** pipelines, `a` must not be assumed to mean **the first record encountered in the source**. If records sharing a version differ in non-key fields, results can depend on merge order.

A better policy uses a **value-deterministic tie-breaker**, such as version then event ID:

```java
Comparator<Order> byVersionThenEventId =
    Comparator.comparingLong(Order::version)
        .thenComparing(Order::eventId);

Map<String, Order> latest = orders.parallelStream()
    .collect(Collectors.toMap(
        Order::sku,
        Function.identity(),
        java.util.function.BinaryOperator.maxBy(
            byVersionThenEventId
        )
    ));
```

This assumes `eventId()` is a distinct/stable secondary key deciding a unique representative. If the comparator returns `0` for two distinct objects that business logic distinguishes, an even finer policy is needed.

### `toConcurrentMap`

```java
java.util.concurrent.ConcurrentMap<String, Order> latest =
    orders.parallelStream().collect(
        Collectors.toConcurrentMap(
            Order::sku,
            Function.identity(),
            java.util.function.BinaryOperator.maxBy(
                byVersionThenEventId
            )
        )
    );
```

`toConcurrentMap` serves **concurrent, unordered accumulation**; it carries no contract for keeping "the first encountered record."

**The merge function** must obey reduction/collector laws and produce schedule-independent outputs if determinism is needed. Never read or mutate shared state inside a merge function.

## 20. `distinct` by Key: Stateful Predicates Are a Trap

A common trick:

```java
static <T> Predicate<T> distinctByKey(
    Function<T, ?> extractKey
) {
    Set<Object> seen = new HashSet<>();
    return item -> seen.add(extractKey.apply(item));
}
```

Usage:

```java
List<User> unique = users.parallelStream()
    .filter(distinctByKey(User::id))
    .collect(Collectors.toList());
```

**Unsafe.** `HashSet` cannot tolerate unsynchronized concurrent writes from multiple callbacks. Worse, the predicate retains historical state and depends on which elements other threads already processed.

Swapping `HashSet` for `ConcurrentHashMap.newKeySet()` makes adding keys **thread-safe**, yet **does not make the predicate stateless**. In a parallel stream, which record among matching keys "wins first" depends on schedule, not encounter order.

Better alternatives:

1. If you **only need the keys**, use `map(User::id).distinct()`.
2. If `User.equals/hashCode` matches business ID equality, call `distinct()` directly on `User`.
3. If you want **one record per ID by criteria**, use `toMap`/`toConcurrentMap` with a **lawful, deterministic** merge function.
4. If you must keep the **first record in encounter order**, use an order-preserving algorithm/collector instead of assuming a concurrent set picks the first one.

**Takeaway:** synchronizing shared data is one problem; **representative-selection semantics** is another.

## 21. `sorted`, `distinct`, `limit` Are Stateful, Unlike Stateful Callbacks

In the Stream API:

- `map` and `filter` are **stateless intermediate operations** by API classification.
- `distinct` must track seen values.
- `sorted` must buffer data to perform global sorting.
- `limit`/`skip` maintain positional counts and on ordered parallel pipelines may coordinate to decide which elements remain.

These stateful operations are **implemented cleanly by the library**. They are unlike users manually writing:

```java
Set<Integer> seen = new HashSet<>();

stream.parallel().filter(seen::add);
```

The library organizes `distinct()` with internal memory and synchronization to honor the **Stream contract**. A custom predicate holding `seen` easily breaks safety or correctness.

### Parallel Costs Are Not Free

`sorted().limit(10)` cannot just inspect the first 10 elements to find the 10 smallest values globally. Ordered parallel `distinct()` can incur costly barriers or buffering to keep the **first representative**.

Reordering operations solely for speed can alter **semantics**:

```text
sorted().limit(10): 10 smallest values from the entire source
limit(10).sorted(): sort the first 10 elements of the source
```

Likewise, `distinct().limit(k)` yields the first k unique values, while `limit(k).distinct()` deduplicates only the first k positions.

## 22. Encounter Order and Output Determinism

A `List` has encounter order:

```java
List<Integer> values = Arrays.asList(4, 1, 3, 2);
```

Even though mappers may run across multiple threads:

```java
List<Integer> doubled = values.parallelStream()
    .map(n -> n * 2)
    .collect(Collectors.toList());

// [8, 2, 6, 4]
```

The result List preserves encounter order because the source is ordered and list collection honors that contract.

Conversely:

```java
List<Integer> unpredictable = new CopyOnWriteArrayList<>();

values.parallelStream()
    .forEach(n -> unpredictable.add(n * 2));
```

`CopyOnWriteArrayList` has thread-safe operations per contract, yet **insertion order** depends on thread scheduling. There is no list-corruption data race here, yet results may lose source order, and copy-on-write overhead can be huge under heavy writes.

### Order in a Set

```java
Set<Integer> set = values.parallelStream()
    .collect(Collectors.toSet());
```

`Collectors.toSet()` guarantees neither a specific Set class nor iteration order. Never assert a fixed `set` order in tests.

If an ordered `List` is needed, use a List collector. If an insertion-ordered set is needed, consider `Collectors.toCollection(LinkedHashSet::new)` on an **ordered stream** per contract.

**Thread-safe does not mean ordered; ordered does not mean thread-safe.**

## 23. `.unordered()`: Drops Order Requirements, Does Not Shuffle Randomly

```java
List<Integer> unique = values.parallelStream()
    .unordered()
    .distinct()
    .collect(Collectors.toList());
```

`unordered()` lets processing **skip preserving encounter order**; it does not command shuffling data.

Relaxing order constraints allows some stateful operations to execute more efficiently. However:

- Do not expect "the first representative in the source."
- `findAny` and `findFirst` have different contracts; on unordered streams, you cannot rely on "first in the original list."
- `limit(k)` on an unordered stream need not pick the **first k elements** of the original source.
- Order-sensitive transformations can alter business outputs.

Use `unordered()` only when the application **truly does not care about encounter order**, including when equal records carry distinct secondary data.

## 24. Java Memory Model: Visibility and Happens-Before

Another distinction to make is **atomicity** vs. **visibility**.

- **Atomicity:** is an operation observed by other threads as an indivisible unit?
- **Visibility:** when one thread writes a value, are other threads guaranteed to observe the latest write via required synchronization relationships?
- **Ordering:** what reorderings may compiler/CPU/runtime perform while obeying the JMM?

Shared flag example:

```java
final class TaskState {
    boolean done;
}
```

If thread A writes `done = true` and thread B spins reading `done` without synchronization, **there is no visibility/happens-before guarantee** ensuring B observes the update promptly.

You can use:

```java
final class TaskState {
    volatile boolean done;
}
```

`volatile` provides appropriate visibility and ordering guarantees for flag variables when used rightly. However:

```java
volatile int counter;
```

still **does not** make `counter++` atomic.

Compound updates need `AtomicInteger`, locks, or proper synchronization.

### Terminal Operations and Completed Results

A synchronous terminal operation on a parallel stream returns only after completing its work per contract. The caller receives the **aggregated result**. However, do not conclude that unsynchronized shared-state mutations inside callbacks suddenly become a valid pattern. **Non-interference, stateless callbacks, and shared-data safety remain separate obligations.**

### Safe Publication and Mutable Elements

Even when the result list is constructed properly, if elements inside hold mutable fields modified concurrently by another thread, mapper reads can still hit race/visibility issues.

```java
final class Score {
    int points;
}
```

Sharing `Score` across threads and mutating `points` without synchronization can make `mapToInt(s -> s.points)` inconsistent regardless of Collector correctness.

**Prefer immutable snapshots or explicit synchronization**, rather than treating `parallelStream()` as a "thread-safe solution for the entire object graph."

## 25. Complete Java 8 Example: Pure Transformations, Lawful Merging

Problem: receive multiple order revisions per SKU. We want to:

1. Keep lines with `units > 1` and return SKUs in source order.
2. Compute total units across **all records**, without a shared counter.
3. Select the **latest record by revision and event ID** per SKU.
4. Output a report sorted by SKU ascending, independent of worker thread order.

Save as `ParallelStreamSafety.java`:

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.stream.Collectors;

public final class ParallelStreamSafety {

    static final class Order {
        private final String sku;
        private final long units;
        private final long revision;
        private final String eventId;

        Order(String sku, long units, long revision, String eventId) {
            this.sku = java.util.Objects.requireNonNull(sku);
            this.eventId = java.util.Objects.requireNonNull(eventId);
            this.units = units;
            this.revision = revision;
        }

        String sku() { return sku; }
        long units() { return units; }
        long revision() { return revision; }
        String eventId() { return eventId; }
    }

    static final Comparator<Order> NEWEST =
        Comparator.comparingLong(Order::revision)
            .thenComparing(Order::eventId);

    static List<String> selectedSkus(List<Order> input) {
        return input.parallelStream()
            .filter(o -> o.units() > 1)
            .map(Order::sku)
            .collect(Collectors.toList());
    }

    static long totalUnits(List<Order> input) {
        return input.parallelStream()
            .mapToLong(Order::units)
            .sum();
    }

    static Map<String, Order> latestBySku(List<Order> input) {
        return input.parallelStream()
            .collect(Collectors.toMap(
                Order::sku,
                Function.identity(),
                BinaryOperator.maxBy(NEWEST)
            ));
    }

    static String report(Map<String, Order> latest) {
        return latest.values().stream()
            .sorted(Comparator.comparing(Order::sku))
            .map(o -> o.sku() + "=" + o.units())
            .collect(Collectors.joining(" | "));
    }

    public static void main(String[] args) {
        List<Order> input = Arrays.asList(
            new Order("P-01", 2, 2, "e2"),
            new Order("P-02", 3, 1, "e3"),
            new Order("P-01", 4, 3, "e5"),
            new Order("P-03", 1, 1, "e9")
        );

        List<String> selected = selectedSkus(input);
        long total = totalUnits(input);
        Map<String, Order> latest = latestBySku(input);

        System.out.println(selected);
        // [P-01, P-02, P-01]

        System.out.println(total);
        // 10

        System.out.println(report(latest));
        // P-01=4 | P-02=3 | P-03=1
    }
}
```

### Why Does This Example Need No Shared Accumulator?

- `Order` is immutable by field structure here; field types (`String`, `long`) are also immutable.
- `filter`, `map`, `mapToLong`, and comparator only read input.
- `selectedSkus` uses a Collector for the result list rather than `forEach` into an external list.
- `totalUnits` uses arithmetic aggregation rather than incrementing a shared `counter`.
- `latestBySku` uses a comparator-based merge function with explicit tie-breaking: on equal `revision`, compare `eventId`, assuming `(revision, eventId)` suffices to pick the business winner.
- `report` sorts by SKU for an **explicit output order**, independent of `HashMap` iteration or thread ordering.

### Explicit Limitations

- `long` sums can overflow on huge datasets; `LongStream.sum()` does not throw `ArithmeticException` on overflow. For money or large ranges, use an overflow policy or wider numeric types.
- If two `Order` instances share SKU, revision, and eventId yet differ in `units`, the comparator returns `0`, making selection ambiguous. Add tie-breakers or reject such data as invalid.
- The program does not mutate the source during stream traversal. If sources or elements mutate concurrently, apply snapshots or synchronization.
- There is no claim that the parallel version is **faster** than sequential. This demonstrates **parallel semantic correctness**, not a performance benchmark.

## 26. Testing: Beyond One Lucky Run

Good tests focus on **output contracts**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;

class ParallelStreamTests {
    static void demo() {
        List<ParallelStreamSafety.Order> orders =
            Arrays.asList(
                new ParallelStreamSafety.Order(
                    "P-01", 2, 1, "e1"
                ),
                new ParallelStreamSafety.Order(
                    "P-01", 4, 2, "e2"
                ),
                new ParallelStreamSafety.Order(
                    "P-02", 3, 1, "e3"
                )
            );

        List<String> skus =
            ParallelStreamSafety.selectedSkus(orders);

        if (!skus.equals(
                Arrays.asList("P-01", "P-01", "P-02")
            )) {
            throw new AssertionError("Encounter order");
        }

        long total =
            ParallelStreamSafety.totalUnits(orders);

        if (total != 9L) {
            throw new AssertionError("Total units");
        }

        Map<String, ParallelStreamSafety.Order> latest =
            ParallelStreamSafety.latestBySku(orders);

        if (latest.get("P-01").units() != 4L) {
            throw new AssertionError("Merge rule");
        }
    }
}
```

Given the same `input`, verify **sequential and parallel pipelines** match per contract:

```java
List<Integer> source = Arrays.asList(1, 2, 3, 4);

List<Integer> sequential = source.stream()
    .map(n -> n * n)
    .collect(Collectors.toList());

List<Integer> parallel = source.parallelStream()
    .map(n -> n * n)
    .collect(Collectors.toList());

if (!sequential.equals(parallel)) {
    throw new AssertionError("Different results");
}
```

### Additional Cases to Test

- Empty, single-element, and multi-element sources.
- All elements sharing a key.
- Zero duplicate keys.
- Tied tie-breakers or missing discriminating fields.
- Ordered and unordered sources.
- Large numbers risking overflow.
- Concurrently mutated mutable data (designed to **expose risk**, without treating exceptions as an oracle).
- Broken comparators or non-associative merge functions.
- Pipelines with `limit`, `findAny`, `distinct`, or `sorted` carrying ordering constraints.

**There is no "running 1,000 times proves zero data races" strategy.** Data races can hide behind rare schedules. Combine tests with synchronization contracts, non-interference, and proper data design.

## 27. Subtler Races: Mutable Sources and Hidden Closure State

Even without writing outputs to a shared list, a pipeline may read mutating data:

```java
List<MutableOrder> orders = loadOrders();

// Another thread is mutating MutableOrder.amount.
long total = orders.parallelStream()
    .mapToLong(MutableOrder::amount)
    .sum();
```

`MutableOrder` and `loadOrders()` are hypothetical components. If `amount` lacks synchronization and concurrent writes happen, totals can be inconsistent.

A closure can also hold state:

```java
Map<String, Integer> counts = new HashMap<>();

// Unsuitable:
users.parallelStream()
    .forEach(user -> counts.merge(user.role(), 1, Integer::sum));
```

`HashMap` is not thread-safe. `ConcurrentHashMap` can protect each `merge` call, yet **result semantics**, merge rules, and post-processing ownership still need care.

A cleaner aggregation:

```java
Map<String, Long> countsByRole = users.parallelStream()
    .collect(Collectors.groupingBy(
        User::role,
        Collectors.counting()
    ));
```

When shared state is unavoidable, **explicitly design synchronization** instead of letting it slip accidentally into pipeline callbacks.

### `ConcurrentModificationException` Is Not a Diagnostic Guarantee

Mutating an `ArrayList` structure during stream traversal may trigger `ConcurrentModificationException` in some cases. Yet fail-fast behavior **does not guarantee catching every concurrent edit**. Zero exceptions does not prove data consistency.

## 28. Immutable Sources and Elements Shrink Synchronization Scope

An FP approach is **building a snapshot before processing**:

```java
List<Order> snapshot = new ArrayList<>(orders);

List<Long> amounts = snapshot.parallelStream()
    .map(Order::amountCents)
    .collect(Collectors.toList());
```

`Order` is a hypothetical immutable type with a pure `amountCents()` method.

A structural copy prevents the **caller from mutating the collection** via the original list afterward, yet note:

- `new ArrayList<>(orders)` copies **element references**, not deep copies of `Order`.
- If `Order` is mutable or adapters still mutate them, the snapshot is **not deeply immutable**.
- If `orders` mutates concurrently during the copy itself, copying alone does not ensure a consistent snapshot; coordinate with writers or use source snapshots/transactions.
- `Collections.unmodifiableList(...)` blocks edits via the view, yet reflects changes if the backing list mutates.

**Right mindset:** separate **capturing data from the environment** from **transforming a stable set of values**. When snapshots are impossible, enforce synchronization and semantic consistency at the boundary.

## 29. I/O Side Effects: `parallelStream` Is Not an Arbitrary Executor

A common pattern:

```java
List<User> users = ...;

users.parallelStream()
    .map(user -> remoteApi.loadProfile(user.id()))
    .collect(Collectors.toList());
```

`User`, `remoteApi`, and `loadProfile` are hypothetical components. The code may run, yet never treat this as the default way to issue network API calls:

- Blocking I/O stalls workers, impacting other pools/tasks.
- Concurrency levels may violate rate limits or connection pool limits.
- Timeouts, retries, cancellation, circuit breakers, and backpressure are absent.
- One failing call may fail the terminal op, yet other started requests **are not automatically rolled back**.
- Return or log orders can differ from input order.
- `parallelStream` offers no clear contract to control scheduling/executors through the Stream API itself.

For heavy network I/O, prefer **configured executors, `CompletableFuture`, or async libraries** with proper concurrency limits, timeouts, and error policies. Choose by requirements, not just the `parallel` keyword.

### Batch Instead of N Requests

If the API/DB has a bulk endpoint, a solid pattern is:

```text
Read ID list
    -> call one batch API at boundary
    -> build snapshot data
    -> use pure functions to filter, map, group
```

This reduces round-trips and clarifies transactions/observability, though real efficiency must be measured.

## 30. Errors and Cancellation in Side-Effecting Pipelines

An exception in a callback:

```java
values.parallelStream()
    .map(value -> mayThrow(value))
    .collect(Collectors.toList());
```

can fail the terminal operation. Yet **never assume other callbacks have not run**, or that executed side effects will undo.

Example:

```java
orders.parallelStream()
    .forEach(order -> paymentGateway.charge(order));
```

If one charge fails, others may already have succeeded. Streams provide no global transaction or rollback.

### Safer Design Direction

- Let the core compute **command data** or pure decisions.
- Let the boundary decide how to **execute commands**.
- Define **partial failure**, retry, and idempotency policies.
- Cap parallelism to match real resource limits.
- Log/measure with clear correlation IDs rather than relying on thread ordering.
- If "all or nothing" is required, use transactions/compensation in an appropriate execution layer, not `forEach`.

**Never use the Stream API as a distributed transaction manager.** It is a data-processing abstraction, not an exactly-once business orchestrator.

## 31. Performance: When Is Parallel Worth Using?

Switching `.stream()` to `.parallelStream()` **does not guarantee** speedup. Speed depends on:

1. Source size: too few elements fail to amortize overhead.
2. Source *splitting*: arrays and `ArrayList` split well; poorly splittable sources lag.
3. Computation weight: `n -> n + 1` is usually far too cheap on small datasets.
4. Core count and system load.
5. Allocation, boxing/unboxing, CPU cache, and memory bandwidth costs.
6. Stateful operations like `sorted`, `distinct`, ordered `limit`.
7. Accumulator creation/merging overhead.
8. Lock contention or concurrent map contention.
9. Callbacks doing I/O or hitting constrained resources.
10. Measurement methodology: JIT warmup, realistic data, heap allocation, and environment.

Design-level comparison:

| Workload | Mode to Try First | Reason |
| --- | --- | --- |
| A few hundred integers, simple addition | Sequential | Parallel overhead can exceed work |
| Large array, heavy independent CPU math | Measure both | High splitting potential |
| Stream sum with shared stateful counter | Redesign | Must eliminate shared updates before benchmarking |
| Many network requests needing timeouts/rate limits | Controlled executor/async | Streams are not full I/O orchestrators |
| Pipeline needing encounter order and global sort | Measure carefully | Barriers, buffering, and merges can be costly |

**Good measurement practice:** use proper benchmarks (e.g., JMH in a dedicated QA/perf step) measuring **throughput, latency, allocations, and GC**, not a single `System.nanoTime()` run.

Do not assume `Concurrent`/`parallel` always increases throughput. Often sequential processing is **simpler and faster**.

## 32. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "`parallelStream()` makes every collection thread-safe." | No; shared `ArrayList`/`HashMap` still races on concurrent writes. |
| "Lambdas in `map` are always pure." | No; callbacks can mutate state or perform I/O. |
| "Stateless `map` means the callback has no state." | Operation classification differs from actual callback behavior. |
| "`final` makes every object thread-safe." | `final` does not make mutable fields/objects deeply immutable. |
| "Passing a few times proves zero data races." | No; thread schedules can hide bugs in tests. |
| "`counter++` is atomic." | No; read, compute, write can interleave. |
| "`volatile int` makes `++` atomic." | No; `volatile` addresses JMM visibility/ordering. |
| "Switching `++` to `AtomicInteger` solves the entire problem." | Atomic updates do not cover compound invariants or side-effect semantics. |
| "`synchronizedList` preserves input order." | It synchronizes operations; call order across threads remains nondeterministic. |
| "`collect(toList())` fails in parallel because ArrayList isn't thread-safe." | Non-concurrent collectors use separate accumulators and valid combiners. |
| "Supplier returning one shared list saves memory." | Breaks accumulator independence, risking races and double merges. |
| "Collectors usable in parallel must have `CONCURRENT`." | No; non-concurrent collectors parallelize via separate containers. |
| "`CONCURRENT` always runs faster." | Depends on lock contention and workload; unguaranteed. |
| "`groupingByConcurrent` keeps source element order." | It is unordered and promises no encounter order within groups. |
| "`toConcurrentMap` always keeps the first item per source." | No; merging and ordering need explicit contracts. |
| "`reduce` can mutate a shared `ArrayList` identity." | Violates reduction model; use `collect`. |
| "Subtraction is fine for parallel reduction." | Lacks required associativity and identity. |
| "Using ConcurrentHashMap in `distinctByKey` ensures first encounter." | Thread-safe sets do not preserve encounter-order selection. |
| "`forEachOrdered` forces execution onto one fixed thread." | It preserves action order by encounter order, not thread ID. |
| "`peek` is suitable for mandatory audit logs." | No; callbacks can be skipped by laziness/optimizations. |
| "Stream returning means all prior side effects succeeded rightly." | Non-interference, sync, and side-effect integrity are separate duties. |
| "Parallel is faster on every source." | Overhead, stateful ops, I/O, and contention can slow execution. |
| "One callback error rolls back external actions." | No; Streams provide no transactions or exactly-once guarantees. |

## 33. Exercises and Solutions

### Exercise 1. Find the Bug in Shared `ArrayList`

```java
List<Integer> out = new ArrayList<>();

IntStream.range(0, 1_000)
    .parallel()
    .forEach(out::add);
```

**Answer:** Multiple threads call `ArrayList.add` unsynchronized; results can drop/corrupt elements. Use:

```java
List<Integer> out = IntStream.range(0, 1_000)
    .parallel()
    .boxed()
    .collect(Collectors.toList());
```

### Exercise 2. Why Does `AtomicInteger` Differ From `int++`?

An `AtomicInteger` using `incrementAndGet` is incremented 10,000 times inside a finished parallel pipeline.

**Answer:** Atomic increments prevent lost updates. However, the callback still has side effects, and for simply counting elements `.count()` expresses intent better.

### Exercise 3. Is `volatile` Enough?

```java
volatile int count;
```

Two threads call `count++`.

**Answer:** No; `volatile` does not merge read-modify-write into an atomic operation. Use `AtomicInteger.incrementAndGet` or `count()` aggregation depending on goal.

### Exercise 4. Unlawful `reduce`

```java
numbers.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

**Answer:** Subtraction is non-associative, and `0` is not a two-sided identity. Results lack stable parallel reduction semantics like addition. Choose a lawful operation or a clearly ordered sequential algorithm.

### Exercise 5. Shared Supplier

```java
List<String> shared = new ArrayList<>();

stream.parallel().collect(
    Collectors.toCollection(() -> shared)
);
```

**Answer:** The supplier returns the same accumulator, violating independence; it risks races and the combiner merging an object into itself. Use `ArrayList::new`.

### Exercise 6. Does a Thread-Safe Structure Guarantee Ordered Output?

```java
List<Integer> out =
    new CopyOnWriteArrayList<>();

values.parallelStream().forEach(out::add);
```

**Answer:** No; `add` is thread-safe yet insertion order depends on scheduling. To get a List preserving encounter order, use `collect(toList())` on an ordered stream.

### Exercise 7. `forEach` vs. `forEachOrdered`

On `IntStream.range(0, 4).parallel()`, which method guarantees printing `0,1,2,3`?

**Answer:** `forEachOrdered` on an encounter-ordered Stream. `forEach` makes no such guarantee. Neither makes actions pure or fixes specific threads.

### Exercise 8. Total Units Without a Shared Variable

```java
List<Order> orders = ...;
```

Given `Order::units` returning `long`, write the sum.

**Answer:**

```java
long total = orders.parallelStream()
    .mapToLong(Order::units)
    .sum();
```

If `long` range may be exceeded, design an overflow policy or larger numeric types.

### Exercise 9. Selecting the Latest Revision Record

Multiple `Order` records share an SKU. Why does a custom `distinct()` by SKU using a `HashSet` fail to reliably pick the latest record?

**Answer:** `distinct` only checks equality, providing no max-version selection policy. Use `toMap(Order::sku, identity(), BinaryOperator.maxBy(comparator))` with a tie-breaking comparator.

### Exercise 10. Does `groupingByConcurrent` Guarantee Group List Order?

**Answer:** No; the collector is unordered and may accumulate concurrently. If element order within groups is required, consider `groupingBy` on an ordered stream or an explicit sorting step.

### Exercise 11. Can a `peek` Callback Write Audits?

**Answer:** Do not do it. `peek` may not run without a terminal op or can be optimized away in some pipelines. Auditing is a business action needing an explicit boundary contract.

### Exercise 12. When Is `.unordered()` Suitable?

A pipeline only needs a set of unique SKUs, caring neither about the first representative nor ordering.

**Answer:** `.unordered().distinct()` on a parallel stream can be considered if encounter order truly does not matter; still benchmark performance, as speedup is not guaranteed.

### Exercise 13. Mutable Sources

Does copying `new ArrayList<>(orders)` make each `Order` immutable?

**Answer:** No; it is a shallow copy of the list structure. You need immutable `Order` values or per-element snapshots, plus ensuring the source does not mutate concurrently during copying.

### Exercise 14. Failing Payment Task

A parallel `forEach` issues four payment commands. The third throws an exception. Are the remaining three guaranteed rolled back?

**Answer:** No. Some commands may already have executed. Design idempotency, state recording, retry/compensation mechanisms, and partial-failure policies.

### Exercise 15. Should `parallelStream` Call Thousands of Network APIs?

**Answer:** Not by default. You need concurrency caps, timeouts, rate limits, retries, and backpressure; usually prefer controlled executors/async calls or batch APIs depending on architecture.

### Exercise 16. Find the Bug in a Stateful Predicate

```java
Set<String> seen = new HashSet<>();

List<User> unique = users.parallelStream()
    .filter(user -> seen.add(user.id()))
    .collect(Collectors.toList());
```

**Answer:** `HashSet` is updated concurrently without safety, and the `filter` callback is stateful. Use `map(User::id).distinct()` if only IDs are needed, or `toMap` with an explicit merge policy to keep records.

## 34. Checklist When Writing Concurrent/Parallel Pipelines

1. **Is the goal transforming data or executing side effects?** If I/O is needed, is there a separate orchestration boundary?
2. **Is the source stable?** Could the collection or elements mutate during traversal?
3. **Do callbacks depend on external state?** Closures capturing lists, maps, counters, caches, or clocks?
4. **Do operations update the same object?** If so, why not use a reduction/collector?
5. **Using `forEach` to collect?** Can it become `collect(toList/toSet/toMap)`?
6. **Does the supplier return fresh, empty accumulators?** Or reuse a shared object?
7. **Does the combiner merge completely and lawfully?** Could elements be lost or duplicated?
8. **Is `reduce` associative with valid identity?** Are subtraction, floats, or mutable identities used?
9. **Is `CONCURRENT` declared accurately on Collectors?** Does the container support concurrent accumulation on one instance?
10. **Must encounter order be preserved?** Could `unordered`, `forEach`, or `groupingByConcurrent` break requirements?
11. **Is thread safety confused with deterministic output?** A synchronized list still has nondeterministic insertion order.
12. **Do merge functions have stable tie-breakers?** On duplicate keys, is selection unambiguous?
13. **Are there stateful operations in the pipeline?** Do `sorted`, `distinct`, `limit` create buffering/barriers?
14. **Is `peek` used for business work?** Move audits/notifications to a boundary with clear policies.
15. **Are there visibility/happens-before races?** Are `volatile` and atomicity distinguished properly?
16. **Are compound invariants protected?** `check-then-act` needs atomic updates/transactions.
17. **Are exceptions/partial failures handled?** Are retries, idempotency, and compensation decided?
18. **Is I/O concurrency capped?** Are APIs, DB pools, rate limits, and timeouts controlled?
19. **Has speed been measured?** With warmup, representative data, throughput/latency/allocations?
20. **Have sequential and parallel been tested under the same contract?** Checking order, uniqueness, counts, errors, and edge cases?
21. **Are immutable snapshots used where appropriate?** Controlling freshness and copy cost?
22. **Which logic can be extracted into pure functions?** Shrinking the surface needing locks/sync.
23. **Which assumptions depend on JDK/implementation?** Avoid assuming thread counts, concrete List types, or callback order.
24. **Are we optimizing the right problem?** Parallelism is an execution choice, not a substitute for data design and correctness.

**Conclusion:** Race conditions in Stream pipelines typically emerge when developers **introduce mutable shared state into callbacks** or use a shared accumulator instead of letting reductions/collectors manage state. Functional programming thinking — immutable inputs, pure callbacks, algebraic combination — reduces synchronization points and lets outputs be reasoned about independently of thread schedules. Yet **thread-safe does not mean ordered, concurrent does not mean faster, and `parallelStream` is not a transaction or I/O orchestrator**. Choose `reduce`, `collect`, concurrent collections, locks, or application services according to **real contracts**, test the right properties, and optimize in parallel only after verifying correctness.
