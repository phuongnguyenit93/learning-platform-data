# Testing Associativity, Shared State, and Collector.Characteristics

## 1. Problem: A Collector Works Sequentially Yet Fails When Data Is Split

In the **DATA_PROCESSING** module, Java Collections and the Stream API are used to normalize, filter, group, join, and aggregate records into batch reports or intermediate outputs for streaming/distributed pipelines. `collect` is convenient because it abstracts state creation, accumulation, merging, and result finalization. However, a collector is correct only if every legal Stream execution strategy preserves the **published business semantics**.

For instance, a collector computing per-group revenue may pass `list.stream()` yet fail `list.parallelStream()` because the `combiner` forgot to add part of a total. Another collector returning a shared `ArrayList` from `supplier` can suffer race conditions or duplicate elements. A collector labeled `CONCURRENT` with non-thread-safe state may fail only under heavy load.

**Three central questions in this lesson:**

1. If a Stream is split into chunks and combined using different merge trees, **are the results equivalent**?
2. When multiple accumulator containers coexist, **are they truly independent**, or do they share references/state?
3. If a collector declares `CONCURRENT`, `UNORDERED`, or `IDENTITY_FINISH`, **do those promises hold true** for the implementation and result type?

### 1.1. Learning Objectives

After this lesson, learners will be able to:

- Explain `Collector<T,A,R>` and the roles of `supplier`, `accumulator`, `combiner`, and `finisher`.
- Verify **identity**, **associativity**, and **equivalence** of a collector per contract.
- Detect when `supplier` returns a mutable singleton, leaks mutable references, or accesses external state.
- Distinguish a **non-concurrent** collector that runs safely on parallel streams from one declaring `CONCURRENT`.
- Analyze the three characteristics `CONCURRENT`, `UNORDERED`, and `IDENTITY_FINISH` accurately.
- Write a custom collector with valid `count/sum` merging using `BigDecimal`.
- Test sequential, parallel, source-splitting/merging, empty inputs, conflicts, overflow, and ordering.
- Set proper boundaries on in-memory `collect` across batch, streaming, and distributed pipelines with retries and checkpoints.

### 1.2. Two Execution Paths for the Same Collection

~~~text
Sequential:
e1 -> accumulator(A,e1) -> accumulator(A,e2)
   -> accumulator(A,e3) -> finisher(A)

Parallel (conceptual model):
partition 0: supplier() -> A0 -> accumulate e1
partition 1: supplier() -> A1 -> accumulate e2
partition 2: supplier() -> A2 -> accumulate e3

combine(A0,A1) -> A01
combine(A01,A2) -> A012
finisher(A012)
~~~

Another legal parallel implementation may build a different tree:

~~~text
combine(A1,A2) -> A12
combine(A0,A12) -> A012
~~~

**Final results must be equivalent** per the Collector contract across all legal merge trees. Never write logic depending on how many times state is allocated, `combiner` invocation order, or thread identities.

## 2. Reviewing Collector<T,A,R> and Component Scopes

A collector is parameterized by three types:

| Type | Role | Example |
| --- | --- | --- |
| `T` | Input element type | `Payment` |
| `A` | Intermediate accumulation container | `MutableStats` or `Map<GroupKey,MutableStats>` |
| `R` | Result returned to caller | `Summary` or `Map<GroupKey,Summary>` |

Four core functions:

| Component | Contract | Must Avoid |
| --- | --- | --- |
| `supplier: () -> A` | Create an independent empty accumulator | Returning a shared mutable singleton |
| `accumulator: (A,T) -> void` | Fold one input into `A` | External side effects; mutating global state |
| `combiner: (A,A) -> A` | Merge partial accumulators | Picking only one side; overwriting matching keys |
| `finisher: A -> R` | Finalize result from `A` | Leaking mutable state when a snapshot is needed |

`Collector.characteristics()` provides **a set of additional guarantees** that Stream implementations may exploit. Not every flag should be enabled on every collector.

### 2.1. Two Overloads of Collector.of

~~~java
// Collector.of(supplier, accumulator, combiner)
// R is the accumulation container itself (identity finisher).
var intoList = java.util.stream.Collector.of(
    java.util.ArrayList<String>::new,
    java.util.List<String>::add,
    (left, right) -> {
        left.addAll(right);
        return left;
    });

// Collector.of(supplier, accumulator, combiner, finisher)
// R may differ from A.
record Result(long count) {}
final class Counter {
    long value;
    void add(String ignored) { value++; }
    Counter merge(Counter other) {
        value += other.value;
        return this;
    }
}
var counted = java.util.stream.Collector.of(
    Counter::new,
    Counter::add,
    Counter::merge,
    c -> new Result(c.value));
~~~

These are illustrative Java 17 snippets meant for an enclosing class/method. With a `Counter -> Result` finisher, **do not** attach `IDENTITY_FINISH`. In the first example, both `A` and `R` are `ArrayList<String>`; the container remains mutable when returned to callers.

### 2.2. Never Put Business Side Effects in the Accumulator

~~~java
// ANTI-PATTERN: never use accumulator as a payment sink.
(accumulator, payment) -> {
    gateway.charge(payment);
    accumulator.add(payment);
}
~~~

`gateway` is an assumed dependency. `accumulator` handles local computation only. If the source replays after a crash, a payment may be charged again. Even when a collector computes correctly, **exactly-once business effects** still require idempotency, transactions, or an outbox at the sink.

## 3. Identity: Merging with Empty State Leaves Results Unchanged

The identity property ensures an empty container from `supplier` can participate in `combine` **without adding, dropping, or altering the meaning** of the result.

Let:

- `s = supplier.get()` be an empty state.
- `a` be an accumulated state over some dataset.
- `combine` be the combiner.
- `finish` be the finisher.

Requirement:

\[
finish(combine(a,s)) \equiv finish(a)
\]

`\equiv` denotes **observable equivalence** per contract, not necessarily identical object references.

### 3.1. Valid Identity for Sum/Count

~~~text
a = {count=2, sum=17.50}
empty = {count=0, sum=0.00}

combine(a,empty)
  = {count=2+0, sum=17.50+0.00}
  = {count=2, sum=17.50}
~~~

Zero sum and zero count form the identity element. For list concatenation, an empty list is the identity; for set union, an empty set is the identity.

### 3.2. Broken Identity from Non-Neutral Default State

~~~java
final class BrokenStats {
    long count = 1; // WRONG: empty state already counts a phantom record.
    long sum = 0;
}
~~~

If `supplier` initializes `count=1`, every partial adds "one phantom record," skewing results by the number of Stream splits. Sequential runs skew less than parallel runs, yet both are business-wrong.

### 3.3. Empty Input Must Be Tested Explicitly

~~~java
long total = java.util.List.<Integer>of().stream()
    .collect(java.util.stream.Collectors.counting());
System.out.println(total); // 0
~~~

For average, min/max, or percentiles, empty input may have no defined value. Rather than dividing by zero or returning `"0"` that callers mistake for real observations, return `Optional` or a domain `EMPTY` type with an explicit policy.

### 3.4. Identity Does Not Mean "Same Instance"

A combiner may return a new object or mutate `left` and return `left`. Checking `a == combined` **misses the point**; verify that `finisher` outputs or business values are equivalent. Never expose object identity as an external contract.

## 4. Associativity: Different Merge Trees Must Preserve Meaning

Combining must be associative under the collector contract:

\[
finish(combine(combine(a,b),c))
\equiv
finish(combine(a,combine(b,c))).
\]

For order-independent aggregations like sum/count by key, this enables highly effective partition testing. For ordered collectors, you must **preserve partition concatenation order**; associativity does not permit arbitrarily swapping `a,b,c`.

### 4.1. Integer Addition and Monetary Sums

~~~text
A = {count=1, sum=10.00}
B = {count=2, sum=12.50}
C = {count=1, sum=3.00}

(A+B)+C = {count=4, sum=25.50}
A+(B+C) = {count=4, sum=25.50}
~~~

With `BigDecimal.add`, exact decimal addition avoids intermediate rounding contexts. Guard `long count` against overflow (e.g., `Math.addExact`) instead of letting silent wraparound produce negative counts.

### 4.2. Subtraction Is a Classic Anti-Pattern

~~~text
(10 - 5) - 2 = 3
10 - (5 - 2) = 7
~~~

Using subtraction in a combiner makes results depend on the merge tree. You cannot "fix" this by always running parallel on a fixed input; splitting and scheduling can change.

### 4.3. Averaging Averages Is Also Wrong

Suppose partition A has 1 record of `100`, and B has 9 records of `10`:

~~~text
avg(A) = 100
avg(B) = 10
(avg(A)+avg(B))/2 = 55      // WRONG

sum(A)=100, count(A)=1
sum(B)=90,  count(B)=9
overall avg = (100+90)/(1+9) = 19
~~~

To merge averages, accumulators must store **(sum,count)** and divide only at the end. Rounding partial averages and merging them causes rounding error and partition-count dependence.

### 4.4. Map Combiners Must Merge Overlapping Keys

Wrong:

~~~java
(left, right) -> {
    left.putAll(right); // WRONG if the same key has summaries on both sides.
    return left;
}
~~~

`putAll` overwrites `left`'s contribution whenever `right` shares a key. For sum/count, use:

~~~java
(left, right) -> {
    right.forEach((key, value) ->
        left.merge(key, value, Summary::merge));
    return left;
}
~~~

This assumes `Summary.merge` implements a valid merge without mutating values still referenced elsewhere. Across multiple workers, you must also identify **already-merged partials**, since associative combiners do not prevent retry duplicates.

### 4.5. Equality and Ordering Must Match the Contract

For an encounter-ordered `List`, concatenation is associative:

~~~text
([e1]+[e2])+[e3] = [e1,e2,e3]
[e1]+([e2]+[e3]) = [e1,e2,e3]
~~~

By contrast, reversing order on each merge or "keeping whichever arrived later" based on scheduling breaks encounter-order semantics. If business logic wants "latest," use an authoritative revision/sequence and tie-breaker rather than combiner arrival order.

## 5. Equivalence: Comparing Results Without Relying on Identity or Representation

Two accumulator states can differ in representation yet mean the exact same thing after `finisher`. Examples:

- `LinkedHashMap` and `HashMap` holding identical key/value mappings have different iteration orders.
- `BigDecimal("10.0")` and `BigDecimal("10.00")` are numerically equal under `compareTo`, yet distinct under `equals` due to scale.
- A collector returning a `Set` without encounter order should not be tested by converting it into an ordered `List` and asserting arbitrary order.

### 5.1. Defining Domain-Appropriate Equivalence

| Result | Appropriate Comparison | What Not to Assume |
| --- | --- | --- |
| Ordered `List` | Element-by-element at matching positions | Comparing as `Set` (loses order) |
| `Set` membership | `Set.equals` on membership | Checking iterator order |
| `Map<Key,Summary>` | `Map.equals` with normalized summary policy | Checking `HashMap` traversal order |
| `BigDecimal` money | `compareTo` or canonical scale per contract | Comparing `double` with `==` |
| Sorted Top-K | Compare by comparator/tie-breaker | Checking only size `K` |
| Unique business effects | Compare ID sets + fingerprint/source version | Checking only grand total |

### 5.2. What Does `UNORDERED` Change in Comparisons?

A collector declaring `UNORDERED` states that its result **does not depend on encounter order**. When testing set membership or map summaries, never demand input order. Still, `UNORDERED` **never permits** dropping elements, duplicating elements, or altering business values.

### 5.3. "Matching on 10 Records" Does Not Prove the Laws

Running `parallelStream()` once may happen not to split, or split one fixed way, never triggering a bug. Thorough tests cover:
- Empty inputs, singletons, and odd counts;
- Multiple ways of splitting `N` elements;
- Multiple order-preserving merge trees;
- Nulls, invalids, duplicates, conflicts, and overflows;
- Concurrency stress when `CONCURRENT` is declared.

## 6. Shared State: Root Cause of Races and Double Counting

Associativity can hold on paper while an implementation fails because multiple partial accumulators **point to one shared mutable object**.

### 6.1. Wrong: Supplier Returning a Global Singleton

~~~java
var shared = new java.util.ArrayList<String>();

var broken = java.util.stream.Collector.of(
    () -> shared, // WRONG: fails to create independent state.
    java.util.List<String>::add,
    (left, right) -> {
        left.addAll(right);
        return left;
    });
~~~

In parallel reductions, multiple threads mutate the same `List` unsynchronized. Worse, `left` and `right` can be **the exact same object**, so `left.addAll(right)` duplicates its own elements; never rely on luck here.

### 6.2. Right: Supplier Creating Fresh State

~~~java
var collector = java.util.stream.Collector.of(
    java.util.ArrayList<String>::new,
    java.util.List<String>::add,
    (left, right) -> {
        left.addAll(right);
        return left;
    });
~~~

For collectors **not declaring `CONCURRENT`**, Java Streams manage separate containers per split and combine them afterward; parallel does not mean sharing one `ArrayList` across threads. Never store an accumulator `List` in a `static` variable.

### 6.3. Aliasing Through Nested Members Is Just as Dangerous

~~~java
final class MutableBucket {
    java.util.List<String> events =
        new java.util.ArrayList<>();
}

java.util.List<String> sharedInner =
    new java.util.ArrayList<>();

java.util.function.Supplier<MutableBucket> unsafe = () -> {
    MutableBucket b = new MutableBucket();
    b.events = sharedInner; // New wrapper, still sharing the inner List!
    return b;
};
~~~

Returning a new top-level object from `supplier` is **not enough** if nested lists, maps, or counters are shared. Verify deep ownership of mutable parts; use defensive copies or immutable values where needed.

### 6.4. Mutable Keys and Leaked Results

Use an immutable `record GroupKey` with immutable components for map keys. If a key field affecting `hashCode()` mutates after `HashMap` insertion, lookups and grouping fail. Similarly, returning a mutable map held in an external global variable from `finisher` lets callers mutate published report state.

### 6.5. Shared Counters Do Not Give Atomic Global Reports

A `LongAdder` reduces contention on counters, yet `sum()` is **not an atomic snapshot** while concurrent updates run. A `ConcurrentHashMap` with atomic per-key `merge` likewise **does not** give multi-key transactions. When multi-group consistency is required, quiesce, checkpoint, or snapshot per contract.

## 7. Thread Confinement: Non-Concurrent Collectors Still Run on Parallel Streams

A common misconception is: "To use `parallelStream()`, the collector must declare `CONCURRENT`." **False.** Everyday collectors like `toList` and `groupingBy` do not declare `CONCURRENT`, yet run safely on parallel Streams.

### 7.1. Safety Model of a Non-Concurrent Collector

~~~text
Thread A: supplier() -> A0 -> accumulate partition 0
Thread B: supplier() -> A1 -> accumulate partition 1
Thread C: supplier() -> A2 -> accumulate partition 2

A0, A1, A2 are independent containers.
Later, combiner merges partial containers per contract.
~~~

Per the collector contract, for non-concurrent collectors, the Stream implementation enforces **serial thread confinement for each intermediate container**. Thus an un-synchronized `ArrayList` inside its own container is safe as long as application code never leaks or shares it with other threads.

### 7.2. Patterns That Break Confinement

- `supplier` returning a mutable singleton (containers are not independent).
- `accumulator` writing into a `static HashMap` outside `A`.
- `combiner` retaining references to partials and updating them asynchronously after returning.
- `finisher` publishing `A` to external consumers before accumulation finishes.
- `accumulator` launching an async task that mutates `A`.

Never slap `synchronized` on every method as a cure-all: it may mask certain races while failing to fix broken combiners, wrong ownership, or replayed external side effects.

### 7.3. "Thread-Safe Collector" Needs Clarification

Clarify which of four distinct things is meant:
- Running a non-concurrent collector **on a parallel Stream** where the engine guarantees confinement.
- Allowing **multiple threads to invoke `accumulator` concurrently on the same `A`**.
- Callers **mutating the returned `Map`/`List`** after `collect`.
- Sharing results across **multiple JVMs** via serialization/migration.

Only the second corresponds directly to `CONCURRENT`.

## 8. Collector.Characteristics: Three Promises to Understand Accurately

Java 17 defines three values in `Collector.Characteristics`:

| Characteristic | Primary Promise | What It Does Not Mean |
| --- | --- | --- |
| `CONCURRENT` | `accumulator` **may** be called concurrently on **the same container `A`** safely | Atomic multi-key transactions, or guaranteed multi-threaded execution |
| `UNORDERED` | Result does not depend on input encounter order | Dropping elements, changing values, duplicating, or skipping deterministic business rules |
| `IDENTITY_FINISH` | Finisher is identity; `A` can serve directly as `R` per contract | Deeply immutable results, or allowing extra work inside finisher |

Characteristics are not optional "speed toggles." Each flag is **a contract** that the Stream implementation is allowed to rely on when scheduling execution.

### 8.1. Relationship Between Collectors and Ordered Streams

A Stream may have encounter order (e.g., `List.stream()`), while the collector declares `UNORDERED`; maintaining order is then unnecessary for that collector's result.

Conversely, a non-`UNORDERED` collector can still run over an **unordered** source (e.g., `HashSet.stream()`), though there is no stable input order to preserve. Never take results from a `Set` and assume the "first record" is earliest in business time.

### 8.2. Declaring Zero Characteristics Is Valid

A custom Collector may return `Set.of()` from `characteristics()`, declaring no flags. That makes it neither "wrong" nor "unable to run in parallel." It simply withholds optimization hints tied to specific flags.

### 8.3. Inspecting Characteristics at Runtime

~~~java
import java.util.stream.Collector;
import java.util.stream.Collectors;

static void printCharacteristics() {
    System.out.println(
        Collectors.toList().characteristics());
    System.out.println(
        Collectors.toSet().characteristics());
    System.out.println(
        Collectors.toUnmodifiableList().characteristics());
    System.out.println(
        Collectors.groupingBy(
            String::length).characteristics());

    Collector<String, ?, ?> custom =
        Collectors.collectingAndThen(
            Collectors.toList(),
            java.util.List::copyOf);
    System.out.println(custom.characteristics());
}
~~~

Check the characteristics published by **each specific collector instance**; never assume every `groupingBy`, `mapping`, or `collectingAndThen` shares identical flags, as downstreams, finishers, and overloads change them. More importantly, declared characteristics must match actual implementation safety.

## 9. CONCURRENT: Concurrent Accumulation on a Shared Container

`CONCURRENT` permits concurrent `accumulator` calls on **the same `A`**. For collectors lacking this flag, the Stream implementation must keep intermediate containers serially confined per contract, even when running in parallel across multiple containers.

### 9.1. Two Execution Strategies

~~~text
Non-CONCURRENT collector on parallel Stream:
  thread-1 -> private A1 -> accumulator(A1,...)
  thread-2 -> private A2 -> accumulator(A2,...)
                      \    /
                      combiner(A1,A2)

CONCURRENT collector when permitted:
  thread-1 -----\
  thread-2 ------> accumulator(shared-A, ...)
  thread-3 -----/
~~~

Never assume a `CONCURRENT` collector is **guaranteed** to take the shared-`A` path: implementations may choose otherwise. Per Stream contract, concurrent accumulation onto one container is normally eligible when the source is `unordered` or the collector is `UNORDERED`; when the source is ordered and the collector is order-sensitive, the engine preserves order semantics or avoids concurrent shared accumulation.

### 9.2. HashMap/ArrayList Are Unsafe Under CONCURRENT

Wrong:

~~~java
java.util.stream.Collector<String,
        java.util.ArrayList<String>,
        java.util.ArrayList<String>> unsafe =
    java.util.stream.Collector.of(
        java.util.ArrayList::new,
        java.util.ArrayList::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        },
        java.util.stream.Collector.Characteristics.CONCURRENT);
~~~

Allowing multiple threads to call `ArrayList.add` simultaneously on one instance loses updates and corrupts internal structure. Never attach `CONCURRENT` just because callers use `parallelStream()`.

### 9.3. LongAdder Works for Hot Counters, Not Atomic Snapshots

`LongAdder.increment()` is thread-safe under high contention, yet `sum()` during ongoing updates **is not an atomic snapshot**. A `CONCURRENT` collector whose finisher reads `LongAdder.sum()` relies on the finisher running **after** terminal accumulation ends with no external mutators touching that state.

### 9.4. ConcurrentHashMap.merge Per Key

Given `ConcurrentHashMap<GroupKey,BigDecimal>`:

~~~java
state.merge(groupKey, amount, BigDecimal::add);
~~~

`ConcurrentHashMap.merge` updates that single key safely per contract; `BigDecimal` is immutable and exact addition does not mutate existing values. However, **two distinct keys** are not updated in a single transaction; never use this Map for atomic multi-account debits and credits.

### 9.5. Keep External Side Effects Out of Concurrent Accumulators

A concurrent accumulator issuing HTTP/DB writes can overwhelm rate limits, finish out of order, time out after commit, or duplicate writes on retries. When durable output is needed, let `collect` compute local results and run sink writes with idempotency, bounded inflight limits, backoff, and transaction boundaries.

## 10. UNORDERED: Encounter-Order Independence, Not Lawlessness

`UNORDERED` declares that the collector does not preserve encounter order in its result. It is a statement **about result semantics**, not merely an excuse for `HashMap`'s unspecified iteration order.

### 10.1. Operations Naturally Independent of Order

- Occurrence counts, with an overflow policy in place.
- Single-currency monetary sums using exact arithmetic and fixed rules.
- Set membership (ignoring element order).
- Keyed maps holding associatively merged counts or sums.
- Min/max using a total-order comparator with deterministic tie-breakers.

### 10.2. Operations That Must Not Blindly Declare UNORDERED

- "Keep the **first-seen** ID."
- "Keep the **last traversed** record."
- Joining strings in **log order**.
- An encounter-ordered list acting as a report.
- Picking winners by arrival/scheduling order instead of revision or source position.

Example:

~~~java
var source = java.util.List.of("B", "A", "C");

var ordered = source.stream().collect(
    java.util.stream.Collectors.toList());
// [B, A, C] on an ordered source.

var members = source.stream().collect(
    java.util.stream.Collectors.toSet());
// {A, B, C} by membership; do not rely on iteration order.
~~~

### 10.3. UNORDERED Does Not Mean Every State Mutation Must Commute

A summary map can update under various schedules yet converge to the same final mapping. It does not mean every accumulator update must be literally commutative integer addition; what matters is that the **observable post-collector result** obeys an order-insensitive contract. For "first/last" logic, dropping encounter order destroys business meaning.

### 10.4. Stream.unordered Is a Stream Operation

`stream.unordered()` permits the pipeline to drop encounter-order constraints if present. `Collector.Characteristics.UNORDERED` is a collector property. They are distinct: a source can remain ordered even when a collector ignores order, and a collector can expect order even when fed an inherently unordered source.

### 10.5. Permutation Testing

For truly unordered aggregations, shuffling the source repeatedly and collecting must produce the exact same **business mapping** under proper comparators/equality. Never check only group count: compare every key, count, sum, event fingerprint, and currency.

## 11. IDENTITY_FINISH: Skipping Conversion from A to R

`IDENTITY_FINISH` asserts that the accumulated container can be returned directly as the final result with an identity cast per contract. When present, the Stream implementation **is allowed to skip calling `finisher`**.

### 11.1. Valid Case: ArrayList from Finisher-Free Collector.of

~~~java
var collector = java.util.stream.Collector.of(
    java.util.ArrayList<String>::new,
    java.util.List<String>::add,
    (left, right) -> {
        left.addAll(right);
        return left;
    });

boolean identity = collector.characteristics()
    .contains(
        java.util.stream.Collector.Characteristics.IDENTITY_FINISH);

System.out.println(identity); // true
~~~

Callers receive the `ArrayList` used for accumulation. It is **mutable**; `IDENTITY_FINISH` does not imply immutability.

### 11.2. Invalid Case: Finisher Must Construct an Immutable Summary

~~~java
record Summary(long count) {}

final class Stats {
    long count;
    void add(String ignored) { count++; }
    Stats merge(Stats other) {
        count = Math.addExact(count, other.count);
        return this;
    }
    Summary finish() { return new Summary(count); }
}
~~~

For `Collector<String,Stats,Summary>`, `A` and `R` differ; the engine **must run the finisher** to produce `Summary`. Never attach `IDENTITY_FINISH`. Doing so lets the engine skip the finisher and cast `Stats` to `Summary`, causing type errors or wrong results.

### 11.3. "A Finisher That Logs and Returns A" Is Still Not Identity

~~~java
a -> {
    audit(a); // Side effect expected to run.
    return a;
}
~~~

Even though it returns the same reference, the finisher carries a required side effect, so `IDENTITY_FINISH` is invalid. Furthermore, putting audit side effects in a finisher rarely gives the right durability guarantees; log or report in a separate stage after `collect` completes.

### 11.4. collectingAndThen Strips Identity Finish

~~~java
var immutable = java.util.stream.Collectors
    .collectingAndThen(
        java.util.stream.Collectors.toList(),
        java.util.List::copyOf);
~~~

Here the List is copied/wrapped in the finisher, so the finisher cannot be skipped. `List.copyOf` does not deep-copy elements; if elements are mutable, callers can still observe them mutating.

### 11.5. Watch Out for Still-Mutable Returned Maps/Lists

With an identity-finish collector, the accumulation container is handed directly to callers. That may fit a contract where callers continue editing, yet if reports or audits require immutable snapshots, use a non-identity finisher returning immutable snapshots or domain objects.

## 12. Decision Table: Picking the Right Characteristics

| Collector Design | CONCURRENT | UNORDERED | IDENTITY_FINISH | Rationale |
| --- | --- | --- | --- | --- |
| `ArrayList` + `add`/`addAll` | No | No if encounter order needed | Yes if returning the List itself | `ArrayList` is not thread-safe; list is ordered |
| `LinkedHashSet` + `add`/`addAll` | No | No if preserving first-encounter order | Yes if returning the Set itself | Order-sensitive |
| `HashSet` membership | Optional | Possible | Yes if returning the Set itself | Membership is order-independent |
| Mutable `Stats` -> immutable `Summary` | No | Possible if summary order-independent | **No** | Finisher type differs from `A` |
| `ConcurrentHashMap` + atomic per-key merge, return map | Possible | Possible | Yes | Must verify entire accumulator/combiner |
| `StringBuilder` concatenation in encounter order | No | **No** | No if finishing to `String` | Order alters string output |
| Latest by authoritative revision + total tie-breaker | Optional | Possible | Depends on result | Policy does not use arrival order |
| First-seen by encounter order | No | **No** | Depends on result | First-seen loses meaning if unordered |

"Possible" entries mean **eligible once proved** by contract. Never turn on a characteristic merely because a container type suggests it—for example, a Map can hold ordered `List` values, or a merge function may hold unsafe side effects.

### 12.1. Recognizing Built-In Collectors

`Collectors.toSet()` produces order-independent Sets; `Collectors.groupingByConcurrent` is concurrent and unordered; `Collectors.collectingAndThen` wraps a finisher. Still, when selecting overloads and custom downstreams, verify actual characteristics and semantics rather than guessing from API names.

### 12.2. Never Enable All Three Flags "Just for Speed"

~~~java
// ANTI-PATTERN:
Collector.of(
    java.util.ArrayList<String>::new,
    java.util.List<String>::add,
    (a, b) -> { a.addAll(b); return a; },
    Collector.Characteristics.CONCURRENT,
    Collector.Characteristics.UNORDERED,
    Collector.Characteristics.IDENTITY_FINISH);
~~~

This snippet assumes `Collector` is imported. `IDENTITY_FINISH` may hold, yet `CONCURRENT` and `UNORDERED` are invalid when `ArrayList` is not thread-safe and encounter order matters. One valid flag **never justifies** invalid ones.

## 13. Complete Java 17 Example: Verifiable Collector for Sum/Count

This example uses finite payment data with no replay duplicates to focus on **merge correctness**. Each record belongs to exactly one `(customerId,currency)` group. Deduplicating replayed events by business identity is a separate step required **before** this collector if inputs contain replays.

### 13.1. Self-Contained Source: CollectorLawExample.java

~~~java
import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collector;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class CollectorLawExample {

    record Payment(
        String eventId,
        String customerId,
        String currency,
        BigDecimal amount
    ) {}

    record GroupKey(String customerId, String currency) {}

    record Summary(long count, BigDecimal sum) {}

    // A: mutable intermediate state.
    static final class Stats {
        private long count;
        private BigDecimal sum = BigDecimal.ZERO;

        void add(Payment p) {
            count = Math.addExact(count, 1L);
            sum = sum.add(p.amount());
        }

        Stats merge(Stats other) {
            count = Math.addExact(count, other.count);
            sum = sum.add(other.sum);
            return this;
        }

        Summary finish() {
            return new Summary(count, sum);
        }
    }

    // T=Payment, A=Stats, R=Summary.
    static Collector<Payment, Stats, Summary>
            summaryCollector() {

        return Collector.of(
            Stats::new,      // supplier
            Stats::add,      // accumulator
            Stats::merge,    // combiner
            Stats::finish    // finisher
        );
    }

    static Map<GroupKey, Summary> summarize(
            Stream<Payment> source) {

        return source.collect(
            Collectors.groupingBy(
                p -> new GroupKey(
                    p.customerId(), p.currency()),
                LinkedHashMap::new,
                summaryCollector()));
    }

    static Stats partial(List<Payment> rows) {
        Stats s = new Stats();
        rows.forEach(s::add);
        return s;
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void checkCollectorLaws(
            List<Payment> payments) {

        Summary expected = partial(payments).finish();

        // Identity: a + empty = a.
        Summary withEmpty = partial(payments)
            .merge(new Stats()).finish();
        require(expected.equals(withEmpty),
                "Identity law failed");

        List<Payment> a = payments.subList(0, 1);
        List<Payment> b = payments.subList(1, 3);
        List<Payment> c = payments.subList(3, payments.size());

        // Allocate FRESH containers for each tree so
        // previously mutated objects are never reused.
        Summary leftTree = partial(a)
            .merge(partial(b))
            .merge(partial(c))
            .finish();

        Summary rightTree = partial(a)
            .merge(partial(b).merge(partial(c)))
            .finish();

        require(expected.equals(leftTree),
                "Left-associative merge wrong");
        require(expected.equals(rightTree),
                "Right-associative merge wrong");

        require(!summaryCollector().characteristics()
                .contains(
                    Collector.Characteristics.IDENTITY_FINISH),
                "Stats->Summary cannot be identity finish");
    }

    public static void main(String[] args) {
        List<Payment> payments = List.of(
            new Payment("e1", "A", "USD",
                new BigDecimal("10.00")),
            new Payment("e2", "B", "USD",
                new BigDecimal("5.00")),
            new Payment("e3", "A", "USD",
                new BigDecimal("7.50")),
            new Payment("e4", "A", "EUR",
                new BigDecimal("3.00")),
            new Payment("e5", "C", "USD",
                new BigDecimal("2.50"))
        );

        // Verify addition laws within single currency USD.
        List<Payment> usdOnly = payments.stream()
            .filter(p -> p.currency().equals("USD"))
            .toList();
        checkCollectorLaws(usdOnly);

        Map<GroupKey, Summary> sequential =
            summarize(payments.stream());

        Map<GroupKey, Summary> parallel =
            summarize(payments.parallelStream());

        require(sequential.equals(parallel),
                "Parallel and sequential differ");

        Summary aUsd = sequential.get(
            new GroupKey("A", "USD"));
        require(aUsd != null
                && aUsd.count() == 2
                && aUsd.sum().compareTo(
                    new BigDecimal("17.50")) == 0,
                "A/USD summary wrong");

        long totalCount = sequential.values().stream()
            .mapToLong(Summary::count)
            .sum();

        BigDecimal totalUsd = sequential.entrySet().stream()
            .filter(e -> e.getKey()
                .currency().equals("USD"))
            .map(e -> e.getValue().sum())
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        BigDecimal totalEur = sequential.entrySet().stream()
            .filter(e -> e.getKey()
                .currency().equals("EUR"))
            .map(e -> e.getValue().sum())
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        require(sequential.size() == 4,
                "Expected 4 groups");
        require(totalCount == 5,
                "Expected 5 events");
        require(totalUsd.compareTo(
                new BigDecimal("25.00")) == 0,
                "USD sum wrong");
        require(totalEur.compareTo(
                new BigDecimal("3.00")) == 0,
                "EUR sum wrong");

        System.out.println("Collector laws: PASS");
        System.out.println("groups=" + sequential.size());
        System.out.println("count=" + totalCount);
        System.out.println("USD=" + totalUsd);
        System.out.println("EUR=" + totalEur);
    }
}
~~~

### 13.2. Why Does This Example Omit CONCURRENT?

`Stats` mutates `long` and `BigDecimal` fields. One `Stats` instance **is not safe when multiple threads call `add` on it simultaneously**. The Collector still runs safely on parallel streams because each partial state is confined separately before merging, needing no `CONCURRENT` flag.

### 13.3. Why Omit IDENTITY_FINISH?

`Stats::finish` creates a `Summary` record from state. Because `A=Stats` and `R=Summary` differ, the engine must execute the finisher to return the right type. `IDENTITY_FINISH` would be wrong here even when arithmetic matches.

### 13.4. Associativity and Multi-Currency Data

`Stats.merge` sums counts and amounts **within one group**. The grouping key includes both customer and currency, so USD and EUR are never summed together. `Map.equals` checks mappings without demanding matching iteration order, fitting parallel verification.

### 13.5. Expected Output

~~~text
Collector laws: PASS
groups=4
count=5
USD=25.00
EUR=3.00
~~~

This is the **expected logical output of the program**, not a captured build/test run log. The dataset contains no replayed duplicate events; if `e2` were replayed, counts/sums would increase. That is the boundary of this collector—never cite this test as proof of exactly-once without checkpointing and sink designs.

### 13.6. Caveat on Law Checks

The checks in the program are an illustrative check over one input and two merge trees. They **do not replace** property-based testing across varying lengths, partitions, orderings, edge values, errors, and conflicts. Later learning steps can add formal QA/compile/test verification; here the focus is writing and reasoning about invariants.

## 14. Java 17: Building a Truly CONCURRENT Collector

`CONCURRENT` is valid when multiple threads **can safely invoke `accumulator` concurrently on the same container**. Below we use `ConcurrentHashMap.merge` keyed by `GroupKey` with immutable `BigDecimal`s.

### 14.1. ConcurrentGroupSumExample.java

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collector;

public class ConcurrentGroupSumExample {

    record Payment(
        String id, String customer,
        String currency, BigDecimal amount) {}

    record GroupKey(String customer, String currency) {}

    static Collector<
            Payment,
            ConcurrentHashMap<GroupKey, BigDecimal>,
            ConcurrentHashMap<GroupKey, BigDecimal>>
            concurrentSums() {

        return Collector.of(
            ConcurrentHashMap::new,

            // Single-key update is safe under concurrency.
            (map, p) -> map.merge(
                new GroupKey(p.customer(), p.currency()),
                p.amount(), BigDecimal::add),

            // Combiner must still be valid if partial containers exist.
            (left, right) -> {
                right.forEach((key, amount) ->
                    left.merge(key, amount, BigDecimal::add));
                return left;
            },

            Collector.Characteristics.CONCURRENT,
            Collector.Characteristics.UNORDERED,
            Collector.Characteristics.IDENTITY_FINISH
        );
    }

    static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Payment> input = List.of(
            new Payment("e1", "A", "USD",
                new BigDecimal("10.00")),
            new Payment("e2", "B", "USD",
                new BigDecimal("5.00")),
            new Payment("e3", "A", "USD",
                new BigDecimal("7.50")),
            new Payment("e4", "A", "EUR",
                new BigDecimal("3.00")),
            new Payment("e5", "C", "USD",
                new BigDecimal("2.50"))
        );

        var sequential = input.stream()
            .collect(concurrentSums());
        var parallel = input.parallelStream()
            .collect(concurrentSums());

        require(sequential.equals(parallel),
                "Parallel result differs");
        require(parallel.size() == 4,
                "Wrong group count");

        BigDecimal usd = parallel.entrySet().stream()
            .filter(e -> e.getKey()
                .currency().equals("USD"))
            .map(e -> e.getValue())
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal eur = parallel.entrySet().stream()
            .filter(e -> e.getKey()
                .currency().equals("EUR"))
            .map(e -> e.getValue())
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        require(usd.compareTo(
                new BigDecimal("25.00")) == 0,
                "Wrong USD amount");
        require(eur.compareTo(
                new BigDecimal("3.00")) == 0,
                "Wrong EUR amount");

        System.out.println("Concurrent sums: PASS");
        System.out.println("USD=" + usd);
        System.out.println("EUR=" + eur);
    }
}
~~~

### 14.2. Why All Three Characteristics Apply Here

- **CONCURRENT:** `ConcurrentHashMap.merge` updates per key safely, `BigDecimal` is immutable, and there are no shared external `ArrayList`s or counters.
- **UNORDERED:** per-group sums with exact `BigDecimal` do not require first/last encounter order.
- **IDENTITY_FINISH:** `A=R=ConcurrentHashMap<GroupKey,BigDecimal>`, requiring no conversion step.

Combiner still uses `merge`, not `putAll`. Even if a current JDK implementation accumulates directly into a shared map, never write a broken combiner hoping it goes uncalled.

### 14.3. Missing Guarantees

The resulting Map remains **mutable**; there are no atomic multi-key transactions, no `eventId` dedup, no automatic checkpoints, and no protection against double counting on source replay. On a hot key, concurrent merges cause heavy contention; benchmark against local partial aggregation plus merge.

### 14.4. The ConcurrentHashMap Holding ArrayList Trap

~~~java
var groups = new java.util.concurrent.ConcurrentHashMap<
    GroupKey, java.util.ArrayList<Payment>>();

input.parallelStream().forEach(p ->
    groups.computeIfAbsent(
        new GroupKey(p.customer(), p.currency()),
        k -> new java.util.ArrayList<>())
    .add(p)); // WRONG: ArrayList value is not thread-safe.
~~~

`computeIfAbsent` safely initializes the key's value, yet `ArrayList.add` outside is unprotected. Use `groupingByConcurrent` with a compliant downstream collector, or immutable per-key merges/explicit locking.

## 15. Testing Properties Across Many Partitionings and Merge Trees

Running `parallelStream()` once does not prove a collector right: the runtime may choose a split tree that hides a bug.

### 15.1. Partitioning the Same Source

~~~text
[e1,e2,e3,e4,e5]

[e1,e2] | [e3,e4,e5]

[e1] | [e2,e3] | [e4,e5]

[e1] | [e2] | [e3] | [e4] | [e5]
~~~

For **each partitioning**, allocate a fresh accumulator per slice, fold slice inputs via `accumulator`, and merge along legal trees. For **ordered** collectors, preserve partition order; for `UNORDERED`, also test permutations.

### 15.2. Allocate Fresh State for Every Trial

Wrong:

~~~java
var left = combine(combine(a, b), c);
var right = combine(a, combine(b, c));
~~~

If `combiner` mutates `a` or `b`, the second branch runs on already-mutated state, invalidating the test. Invoke `supplier` and re-accumulate partials for **each tree**. `CollectorLawExample` demonstrates this via `partial(...)`.

### 15.3. Conceptual Property Harness

~~~text
expected = finish(fold(all, newAccumulator()))

for each legalPartitioning:
  for each legalMergeTree:
    partials = foldEachPartitionWithFreshAccumulators()
    actual = finish(combineTree(partials))
    assertEquivalent(expected, actual)
~~~

Verify Lists in exact order, Sets by membership, Maps by key/value, and `BigDecimal` by scale/rounding policy. Include empty/singleton, null, conflict, overflow, and skewed-group cases.

### 15.4. Bidirectional Identity and Empty Partitions

~~~text
combine(a, empty) equivalent to a
combine(empty, a) equivalent to a
~~~

Standard sum/count/list-concatenation collectors must satisfy both directions. A `supplier` initializing `count=1` or a combiner assuming non-empty `left` breaks on certain partitionings.

### 15.5. Stress Tests Find Bugs; They Are Not Proofs

Running repeated loops with `IntStream.range(0,100_000).parallel()` comparing exact counts and sums while varying parallelism/splits exposes aliasing and races. Still, passing stress runs does not replace verifying identity, associativity, honest characteristics, and domain invariants.

### 15.6. Testing Failure Boundaries

- Null inputs, invalid keys, equality/`hashCode`, and composite group keys.
- Large numbers overflowing `long`, `BigDecimal` precision/scale.
- Finisher returning immutable summaries without leaking mutable accumulators.
- I/O-backed Streams closed via try-with-resources when `collect` throws.
- Duplicate business IDs with differing payloads never silently discarded.
- Per-currency group counts and sums reconciled, not solely grand totals.

## 16. Pitfalls That Break Associativity or Business Correctness

### 16.1. Rounding Inside Partial Sums

`BigDecimal.add` is exact by default, yet applying a bounded `MathContext` precision/rounding per step makes totals depend on the merge tree. For money, fix currency scale, keep exact minor units or exact `BigDecimal`, and round only at the final output if required.

### 16.2. Double Addition Is Not Strictly Associative

~~~text
(1e16 + -1e16) + 1.0 = 1.0
1e16 + (-1e16 + 1.0) = 0.0
~~~

Due to floating-point rounding, sequential and parallel runs can differ by ULPs. Test within numeric tolerances/contracts when using `double`, and account for `NaN`, Infinity, and signed zero.

### 16.3. Combiner Returning Only Left

~~~java
(left, right) -> left // WRONG: discards right partial.
~~~

Sequential runs using one container may skip calling the combiner and appear fine. Manual partition/merge tests expose lost contributions immediately.

### 16.4. New-Object Combiners Must Still Retain All Contributions

A combiner may allocate a fresh object instead of mutating `left`, provided it keeps all data/metadata from both inputs. For Maps, `putAll` overwrites shared-key summaries, whereas `Map.merge` with an associative rule keeps both.

### 16.5. Scheduling-Based "First/Last"

`(left,right)->right` does not define business newest on parallel/unordered streams. Pick winners by authoritative source revision, log position, and tie-breakers; when equal revisions differ in payload, enforce a conflict policy.

### 16.6. Comparators Lacking Tie-Breakers

`TreeSet<Event>` comparing only timestamps collapses two distinct-ID events sharing a timestamp. Use `List.sort` or include `eventId` in the comparator to retain both.

### 16.7. Callers Mutating Results Post-Collect

~~~java
var result = input.stream().collect(
    java.util.stream.Collectors.toCollection(
        java.util.ArrayList::new));
result.clear(); // Can corrupt report snapshot.
~~~

When post-validation results must stay intact, return defensive copies or immutable results. Remember `List.copyOf` does not deep-copy mutable elements.

### 16.8. Valid Math Does Not Make External Effects Idempotent

Associative addition does not make email or payment APIs idempotent. Keep external side effects out of collector accumulators/combiners; isolate sinks behind commit and replay policies.

## 17. Diagnosis: How Collector Bugs Manifest in Production

| Symptom | Likely Cause | Check to Run |
| --- | --- | --- |
| Sequential passes, parallel loses records | Combiner drops one partial | Partition + multi-tree merge tests |
| Parallel produces more records than input | Shared supplier state or partial replay | Check aliasing / partial IDs |
| Count varies across runs | Unsafe concurrent mutation | Stress tests, thread-safety review |
| Key counts right, money sum wrong | Rounding, missing currency key, overflow | Reconcile per-key sums, `BigDecimal` scale |
| Multi-update key loses items | Shared mutable `ArrayList`/`HashMap` values | Per-key concurrent merge test |
| Empty input yields `count > 0` | Broken `supplier` identity | Empty / identity property test |
| `ClassCastException` after `collect` | Wrong `IDENTITY_FINISH` with `A != R` | Inspect finisher / characteristics |
| Audit finisher never runs | Wrong `IDENTITY_FINISH` flag | Remove flag and separate audit |
| Unstable first/last result | Wrong `UNORDERED` or arrival-time policy | Encounter order / revision tests |
| List order reverses under parallel | Prepending combiner or `UNORDERED` | Ordered partition tests |
| Fails after raising worker threads | Shared static state outside accumulator | Instrument supplier instance identity |
| Fails when `K` is huge | OOM, GC pressure, partial map explosion | Memory / cardinality load tests |
| Sum matches, ID set wrong | Missing + duplicate of equal amount | Identity reconciliation |
| Retries double totals | Missing partial/event effect dedup | Durable ledger / checkpoint |
| Job cancelled yet DB still written | Async side effect inside Collector | In-flight + status reconciliation |

### 17.1. Metrics to Measure

- `collector_input_occurrences_total`: elements flowing past filters into collection.
- `collector_accumulator_calls`: useful for overhead diagnostics, **not a business effect count** when transforms exist.
- `collector_supplier_calls`, `collector_combiner_calls`: reveals changing split/merge strategies.
- `collector_distinct_keys` and `collector_max_group_size`: tracks cardinality and hot keys.
- `collector_state_bytes`, `collector_heap_peak`, `collector_gc_pause_seconds`: monitors resource boundaries.
- `collector_conflicts_total`, `collector_invalid_key_total`, `collector_overflow_total`: business/numeric errors.
- `collector_reconciliation_mismatch_total`: baseline discrepancies.
- `partial_replays_suppressed_total`: guards cross-attempt partial merges (**not** a local combiner property).

Never put raw event IDs, emails, or sensitive data into high-cardinality metric labels. Keep auditable references in appropriately secured, retention-bounded audit stores.

### 17.2. Define Equivalence Explicitly

A `HashMap` iterating differently from a `LinkedHashMap` is not wrong if only key-value mapping matters. Conversely, a report required in sorted-by-time order **is wrong** if records appear out of order. Define the oracle by business semantics rather than object identity or accidental order.

### 17.3. Do Not Treat Supplier Invocation Counts as Partition Counts

The Stream implementation can allocate more accumulator containers than logical batch partitions; changing CPU count, input size, spliterator, or execution strategy alters invocation counts. Your `supplier` must be valid for **any legal number of state creations**, not a hardcoded setup.

## 18. Batch, Stream API, and Resource Boundaries

### 18.1. Collect Is Not Automatically Bounded

~~~java
// Risk of OOM on very large inputs.
var lines = java.nio.file.Files.readAllLines(path);
var report = lines.stream().collect(myCollector);
~~~

`path` and `myCollector` are application variables. With 10 million records, `readAllLines` loads everything into RAM before collection starts. For large files, stream via readers/cursors in bounded batches; keep `Map<GroupKey,Summary>` of size `K` rather than `Map<GroupKey,List<Row>>` of size `N`.

### 18.2. `K` Near `N` Is Still Dangerous

If 10 million rows have 10 million distinct `GroupKey`s, even an O(K) `Map<Key,Summary>` can exhaust RAM. Account for `String`/`BigDecimal`/`HashMap` entry overhead, concurrent partial maps, combiner copies, and GC. Enforce `maxBatchBytes`, `maxDistinctKeys`, spill/external sort, or state stores.

### 18.3. Hot Keys and Concurrent Contention

A key receiving 60% of inputs causes heavy contention on `ConcurrentHashMap.merge`. When merges are associative, local partial aggregation followed by merging outperforms shared concurrent updates. Benchmark throughput, tail latency, CPU contention, and heap with realistic key skew.

### 18.4. Closing I/O-Backed Streams

`collect` consumes the Stream yet **never calls `Stream.close()`**. For `Files.lines`, wrap in try-with-resources:

~~~java
try (java.util.stream.Stream<String> source =
        java.nio.file.Files.lines(path)) {

    var counts = source
        .filter(line -> !line.isBlank())
        .collect(java.util.stream.Collectors.groupingBy(
            line -> line,
            java.util.stream.Collectors.counting()));

    consume(counts);
}
~~~

`path` and `consume` belong to the application. Even if the collector throws, TWR closes the reader. If building a Stream via `StreamSupport` over a resource-owning Iterator, register `onClose` to close upstream resources.

### 18.5. Backpressure Lives Outside the Collector

If inputs arrive at 8,000 events/s while the sink processes 3,000/s, pending buffers grow without regulation. `Collector` provides no demand/credits, queue bounds, or checkpoints. Bounded batches, source pausing, inflight limits, and retry backoff belong in pipeline orchestration.

### 18.6. Finishing Collector State Does Not Mean Output Committed

After `collect`, the in-RAM Map may be complete yet a worker can crash before publishing. If source checkpoints already advanced, outputs are lost. If outputs committed before checkpoints, replays re-emit them; use idempotency and versioned manifests. Never discard state solely because the collector finished before downstream confirmed durability.

## 19. Streaming, CDC, and Distributed Processing: Merges Need Identity and Lifecycle

### 19.1. Associative Does Not Mean Replay-Safe

~~~text
micro-batch 1: A/USD {count=2,sum=17.50}
micro-batch 2: A/USD {count=1,sum=2.50}

correct merge: A/USD {count=3,sum=20.00}

micro-batch 1 retries and applies again:
naive merge:   A/USD {count=5,sum=37.50} -> WRONG
~~~

`Stats.merge` remains associative; the bug is **merging the same logical partial twice**. Enforce stable `partialId`, source version/ranges, dedup/checkpoints, or transactional apply. Never substitute random `attemptId`s for logical identity when preventing replays.

### 19.2. CDC INSERT/UPDATE/DELETE Is Not Plain Addition

A `Collector` summarizes a static snapshot; incremental materialized views must handle:

- `INSERT`: add new contribution.
- `UPDATE`: retract `before` from old group/window, add `after` to new group/window.
- `DELETE`: retract existing contribution.
- `Replay`: never apply the same change ID/revision twice.
- `Out-of-order`: compare source log positions/revisions and conflict policies.

Never apply every `after` image as a new `INSERT`, or updates will double-count or linger in stale groups.

### 19.3. Event-Time Windows and Late Corrections

~~~text
Window [10:00,10:05), A/USD:
 v1 = {count=1, sum=10.00}

Late e2 amount=5.00 in the same window:
 v2 = {count=2, sum=15.00}
~~~

If the sink consumes **snapshot `v2`**, it must replace `v1`, never summing `10+15`. If it consumes deltas, emit correction IDs/retractions. `Collector` provides no watermarks, allowed lateness, state TTL, or output revision protocols.

### 19.4. Distributed Processing Needs Shuffles, Merges, and Ownership

~~~text
Worker-A -> Map<GroupKey,Stats> partial A
Worker-B -> Map<GroupKey,Stats> partial B
Worker-C -> Map<GroupKey,Stats> partial C
     |
     v
repartition / shuffle / merge by key
     |
     v
final Map<GroupKey,Summary>
     |
     v
idempotent/transactional publication
~~~

`Collector.combiner` merges accumulators inside **a single Java Stream**. Multi-JVM execution demands network exchange, partition ownership, serialization/schema versioning, checkpoints, retries, fencing, and sink commit protocols. `parallelStream()` does not replace a distributed engine.

### 19.5. Associativity Is Not Commutativity

List concatenation is associative yet non-commutative:

~~~text
[A]+[B] = [A,B]
[B]+[A] = [B,A]
~~~

In distributed jobs, never concatenate partition outputs in completion order when business rules demand source/global order. For single-key sums/counts, order does not affect numeric policy, yet partial-replay idempotency is still mandatory.

### 19.6. Fencing and Schema Evolution

If group key schemas, Unicode normalization, comparators, or hash-partition plans change, old checkpoints may stop matching. On rebalance, stale owners may hold in-flight writes; sinks need generation/version guards so stale writes never overwrite new owners.

### 19.7. How Far Do Result Guarantees Reach?

A mathematically sound collector does not guarantee end-to-end exactly-once. Committing sinks before source checkpoints risks duplicate effects on replay; checkpointing before sinks risks losing data. Claim "exactly once" only after pinning source, state, and sink scopes with proper idempotency, transactions, and reconciliation.

## 20. Test Matrix for Associativity, State, and Characteristics

A collector is not proven just because it "runs" on a tiny list. This matrix separates **algebraic laws**, **mutable state safety**, **Characteristics promises**, **result correctness**, **performance**, and **recovery**.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Supplier creates empty accumulator | `count=0, sum=0` per policy |
| T02 | Empty input through `collect` | Valid empty result |
| T03 | Supplier creates two containers | Two objects share zero mutable state |
| T04 | Supplier returns mutable singleton | Test exposes aliasing |
| T05 | Supplier creates fresh wrapper sharing inner List | Nested aliasing caught |
| T06 | Accumulator folds one record | Count/sum increment by one occurrence |
| T07 | Accumulator receives null record | Rejected/quarantined per contract |
| T08 | Accumulator receives null amount | Never silently treated as zero |
| T09 | Long count near overflow | `Math.addExact` throws |
| T10 | `BigDecimal` scale 2 | Sum follows monetary policy |
| T11 | Group containing one record | Accurate `Summary` |
| T12 | Equal `GroupKey(customer,currency)` | Mapped to same group |
| T13 | Keys `(AB,C)` and `(A,BC)` | Never merged into one group |
| T14 | Mutable key mutated after `HashMap.put` | Test detects broken lookup |
| T15 | Empty state combined with `right` | Result equivalent to `right` |
| T16 | Non-empty state combined with empty | Result equivalent to original |
| T17 | Supplier initializes `count=1` | Identity test fails |
| T18 | Partial count/sum across 3 partitions | Total retains all records |
| T19 | Left-associative merge tree | Equivalent to sequential oracle |
| T20 | Right-associative merge tree | Equivalent to sequential oracle |
| T21 | Balanced merge tree | Equivalent to oracle |
| T22 | Combiner returns `left`, drops `right` | Test exposes lost contribution |
| T23 | Combiner returns `right`, drops `left` | Test exposes lost contribution |
| T24 | Combiner calls `Map.putAll` on shared keys | Test exposes overwritten partial |
| T25 | Combiner merges shared keys via `Summary.merge` | Accurate total |
| T26 | Combine with left/right empty | Adds no phantom records |
| T27 | Combine Lists A, B, C across trees | Encounter order preserved |
| T28 | Reverse partition order of ordered List | Not equal to ordered result |
| T29 | Subtraction used as combiner | Associativity test fails |
| T30 | Average-of-averages on unequal sizes | Must merge `sum/count`, yielding 19 |
| T31 | Exact `BigDecimal.add` with no mid-rounding | Consistent sum |
| T32 | Small `MathContext` per partial | Test proves rounding/order sensitivity |
| T33 | Doubles `1e16, -1e16, 1` | Discrepancy from floating-point order |
| T34 | Sum with `NaN`/Infinity | Numeric policy enforced |
| T35 | Finisher returns `Summary` record | Immutable result type |
| T36 | Finisher returns mutable `Stats` when API promises `Summary` | Test rejects |
| T37 | Side-effecting finisher marked `IDENTITY_FINISH` | Test catches bad flag |
| T38 | Finisher-free `Collector.of` returning `ArrayList` | `IDENTITY_FINISH` valid |
| T39 | `Stats→Summary` Collector | Lacks `IDENTITY_FINISH` |
| T40 | `collectingAndThen` calling `List.copyOf` | Does not promise identity finish |
| T41 | `List.copyOf` with mutable elements | Test exposes shallow immutability |
| T42 | `CONCURRENT` on `ArrayList.add` | Race/contract violation caught |
| T43 | Non-`CONCURRENT` `ArrayList` collector on parallel Stream | Correct when containers isolated/merged properly |
| T44 | Shared static Map in non-concurrent accumulator | Test detects external race |
| T45 | Accumulator mutating `A` async after return | Ownership violation caught |
| T46 | `ConcurrentHashMap.merge` per key | Exact per-key sum |
| T47 | `ConcurrentHashMap` holding shared `ArrayList` values | Unsafe value caught |
| T48 | `LongAdder.sum` during concurrent updates | Never treated as atomic snapshot |
| T49 | `CONCURRENT` Collector with mismatched finisher type | Independent error caught |
| T50 | `ConcurrentCollector` skipping combiner in one run | Combiner still proved independently |
| T51 | `UNORDERED` Collector for sum/count | Invariant under permutations |
| T52 | `UNORDERED` Collector for first-seen semantics | Misdeclared flag caught |
| T53 | `LinkedHashSet` keeping first-encounter order | Not marked unordered when order needed |
| T54 | `toSet` giving no iteration order guarantee | Compared by membership only |
| T55 | `toMap` by authoritative revision | Merge independent of arrival order |
| T56 | Latest picks `right` ignoring revision | Wrong business policy caught |
| T57 | Same revision, differing payload | Explicit conflict raised |
| T58 | `TreeSet` comparator using timestamp only | Key collapse detected |
| T59 | Comparator using timestamp + ID | Distinct events preserved |
| T60 | `IDENTITY_FINISH` with `A` different from `R` | `ClassCastException`/contract bug caught |
| T61 | Identity finisher returning mutable Map | Caller aware of mutable contract |
| T62 | Caller mutates immutable report snapshot | Mutation rejected or data copied |
| T63 | `Collectors.groupingByConcurrent` result | Per-key values right, no order reliance |
| T64 | `toConcurrentMap` with null key | Reject/null validation policy |
| T65 | Ordered Stream + `UNORDERED` collector | Required encounter order not assumed |
| T66 | `Stream.unordered` on ordered source | Test verifies dropped order guarantee |
| T67 | Sequential vs. parallel `CollectorLawExample` | Maps equal by key/value |
| T68 | Sequential vs. parallel `ConcurrentGroupSumExample` | Map sums equal |
| T69 | Demo `A/USD` | `count=2, sum=17.50` |
| T70 | Demo `USD` | `25.00` |
| T71 | Demo `EUR` | `3.00` |
| T72 | Demo group count | `4` |
| T73 | Demo total counts | `5` |
| T74 | Inject exact `e2` replay into input | Local collector counts extra unless deduped |
| T75 | Exact dedup before `collect` | Count unchanged on replay |
| T76 | Same `eventId`, different amount | Not silently treated as exact duplicate |
| T77 | Distinct counts from two workers with overlapping IDs | Never blindly sum local distinct counts |
| T78 | Micro-batch partial published twice | Stable partial ID stops double merge |
| T79 | CDC `UPDATE` moving group `A→B` | Retract `A`, add `B` |
| T80 | CDC `DELETE` | Retract current contribution |
| T81 | Late event updating published window | Accurate result version/correction |
| T82 | Source checkpoint before sink commit then crash | Lost-effect risk detected |
| T83 | Sink commit before checkpoint then replay | Idempotent effect/output |
| T84 | Hot key dominating input | Contention/skew measured |
| T85 | Group cardinality `K` near `N` | Memory budget warning |
| T86 | `Files.lines` Stream fails mid-collect | TWR closes reader |
| T87 | Parallel Stream making external API call in accumulator | Duplicate/retry/safety risk caught |
| T88 | Worker rebalance, stale owner writes | Fencing blocks stale writes |
| T89 | Schema/partition plan changes across deploys | Migrate state/checkpoint or reject |
| T90 | Grand total matches while event IDs are wrong | Identity reconciliation detects mismatch |

### 20.1. Basic Invariant Checks

In `CollectorLawExample`, 5 logical events each map to exactly one group:

\[
N_{\mathrm{events}}
=
\sum_{\mathrm{groups}} count(g)
=
2+1+1+1=5.
\]

Per currency:

\[
\mathrm{USD} = 10.00+5.00+7.50+2.50 = 25.00,
\]

\[
\mathrm{EUR}=3.00.
\]

Never combine USD and EUR into a single meaningless total without an FX policy. Adding a replayed occurrence of `e2` raises **source occurrences** to 6 while **logical events** stay 5 only if an event-identity and payload check runs beforehand. A sum/count collector alone cannot tell which occurrence is a replay.

### 20.2. Test Both State Equivalence and Result Equivalence

- `Stats` state holds mutable fields; never test correctness with `==`.
- `Summary` is a record with component-wise `equals`; for `BigDecimal`, enforce a scale policy.
- Compare Map outputs via `Map.equals` on mappings; never compare `HashMap` iteration order.
- Compare Set outputs by membership, not arrays built from iteration order.
- Ordered Lists must verify both elements and order.
- For `double`, assert within numeric tolerance rather than assuming bit-exactness.

### 20.3. Additional Fault Tests Beyond Collector Tests

Valid algebraic laws alone do not guarantee production safety. Inject faults across every boundary:

~~~text
source read
  -> validate
  -> accumulate
  -> combine
  -> finish
  -> staging output
  -> sink commit
  -> source checkpoint
  -> cleanup
~~~

Test crashes **before and after** sink commit and checkpoint; verify IDs/versions, absence of double-applied partials, and zero data loss when the source is not yet checkpointed. Measure state allocations, peak heap, `K` keys, hot groups, reader-close errors, and merge times.

## 21. Case Study: Designing a Collector for DATA_PROCESSING

Suppose a payment pipeline runs:

~~~text
Kafka payments + CSV backfill + Orders CDC
  -> parse/normalize
  -> dedup events
  -> join orders
  -> collect per (customer,currency,window)
  -> publish reports
  -> checkpoint source/state
~~~

Conditions:

- 8,000 events/s from Kafka, 10 million occurrences in CSV backfill.
- Crashes cause event replays; identical IDs can carry payload conflicts.
- One group represents 60% of traffic while others have just 1 event.
- Reports are scoped by currency and event-time windows allowing late corrections.
- Job scales from 4 to 8 workers with rebalances and partial retries.
- Financial figures must never double-count; sink DB has rate limits.
- Workers have bounded RAM and cannot hold the whole input in a `List`.

### 21.1. Design Requirements

1. Define input identity: `(sourceSystem,eventId)`, record key, and group key.
2. Design accumulator state sufficient for exact count, sum, and average.
3. Prove empty-state identity and `combine`.
4. Verify associativity across at least three partitionings and two merge trees.
5. Explain why average-of-averages fails on unequal partition sizes.
6. Write a collector returning immutable `Summary` and state whether `IDENTITY_FINISH` may be declared.
7. Write a collector returning `ConcurrentHashMap` and justify each `CONCURRENT`/`UNORDERED`/`IDENTITY_FINISH` flag.
8. Give an example of a **non-`CONCURRENT`** collector still working accurately with `parallelStream`.
9. Build the singleton-supplier anti-pattern and explain the aliasing/race bug.
10. Build the `Map.putAll` anti-pattern for merging same-key partials.
11. Pick sorting rules if reports need global order; distinguish associative vs. commutative.
12. Use `BigDecimal` or minor units, specifying scale, rounding, and overflow handling.
13. Design replay detection for partials via stable IDs rather than expecting a combiner to deduplicate.
14. Describe how `UPDATE` and `DELETE` retract/update materialized state.
15. Define watermarks and late-correction versions for event-time windows.
16. Design bounded micro-batches, spill/state stores, and backpressure for large `K`.
17. Propose dashboard metrics: `collector_state_bytes`, `max_group_size`, `source_lag`, `partial_replays_suppressed`.
18. Trace crash handling between sink commit and source checkpoint.
19. Identify owners of source state, output manifests, and durable ledgers across rebalances.
20. Reconcile event IDs, group keys, counts/sums, and output versions.

### 21.2. Extended Java Exercises

Starting from `CollectorLawExample` and `ConcurrentGroupSumExample`:

1. Add `sourceSystem` and deduplicate via `Map<EventKey,Payment>` prior to `collect`.
2. Inject both exact duplicates and conflicting duplicates, testing two handling policies.
3. Write a property harness generating contiguous partitionings of a `List`.
4. Swap in combiner `(left,right)->left` and verify tests fail.
5. Swap in a singleton/shared-inner-list supplier and stress-test on a parallel stream.
6. Build a Sum/Count using `LongAdder` and read `sum()` mid-update to observe snapshot limits.
7. Add property tests for empty inputs, singletons, and single-group inputs.
8. Emit sorted `TreeMap` output using an explicit comparator for reporting.
9. Accumulate multiple currencies and ensure USD/EUR never mix.
10. Replace `Stats::finish` with `List.copyOf`/domain records and test immutability bounds.
11. Remove `CONCURRENT` from the `ConcurrentHashMap` collector and verify correctness while noting strategy differences.
12. Wrongly attach `CONCURRENT` to an `ArrayList` collector to observe races (in a test sandbox only).
13. Compare sequential vs. parallel on 100,000 records under memory limits.
14. Benchmark one hot key against uniform `K` groups.
15. Simulate a replayed partial ID and enforce dedup in sink state.
16. Simulate a late event revising window `v1` to `v2`, ensuring output does not double-sum snapshots.

### 21.3. Evaluation Rubric

| Criterion | Expected Evidence |
| --- | --- |
| Collector laws | Unit/property tests for empty/identity/associativity |
| Concurrency | Shared-`A` stress test and atomicity/ownership analysis |
| Characteristics | Flags match implementation rather than "go faster" guesses |
| Business correctness | Reconciliation per ID, group, currency, and revision |
| Resources | Bounded `K`/`N`/inflight, measured heap/GC/latency |
| Recovery | Replay-safe partial IDs, checkpoint/sink commits, fencing |

## 22. Pre-Deployment Checklist for Custom Collectors

- [ ] Defined `T`, `A`, `R`, and explicitly noted which are mutable.
- [ ] `supplier` creates a truly empty, independent container on every call.
- [ ] Zero singletons, nested aliases, or static mutable state outside the accumulator.
- [ ] `accumulator` updates exactly one traversed occurrence per business policy.
- [ ] Zero external side effects inside `accumulator`, `combiner`, or `finisher`.
- [ ] `combiner` merges both partials completely instead of returning one side.
- [ ] For Maps, overlapping key values merge via the right rule rather than blind `putAll`.
- [ ] Empty state satisfies identity, and empty input has explicit semantics.
- [ ] Merge operation satisfies associativity under defined equivalence.
- [ ] For ordered outputs, `combiner` preserves encounter order across legal trees.
- [ ] Associativity is not confused with commutativity.
- [ ] For min/max/latest, comparators and tie-breakers are complete.
- [ ] For averages, `(sum,count)` are retained and divided at the end.
- [ ] For money, currencies never mix, and scale/rounding/overflow are enforced.
- [ ] `CONCURRENT` is omitted unless shared `A` safely supports concurrent accumulation.
- [ ] Non-concurrent collectors on parallel Streams use isolated containers / thread confinement.
- [ ] Thread safety of `ConcurrentHashMap` is not confused with thread safety of nested `ArrayList`s.
- [ ] `LongAdder.sum` is never used as an atomic snapshot mid-update.
- [ ] `UNORDERED` is omitted whenever business logic requires first/last encounter order.
- [ ] `stream.unordered()` and `Collector.UNORDERED` are not treated as identical.
- [ ] `IDENTITY_FINISH` is omitted if `finisher` converts types, validates, copies, or logs.
- [ ] Mutable results are distinguished from immutable domain snapshots.
- [ ] Verified characteristics of all collectors used, including downstream wrappers.
- [ ] Tested multiple partitionings and merge trees using fresh state each time.
- [ ] Tested empty, singleton, duplicate/conflict, null, numeric extremes, and skew.
- [ ] Compared sequential vs. parallel under domain-accurate output equivalence.
- [ ] Ran stress tests when `CONCURRENT` is declared, without mistaking stress passes for proofs.
- [ ] Measured `N`/`K`/max group size/peak heap/GC and enforced budgets.
- [ ] Read large sources in bounded batches instead of unbounded materialization.
- [ ] Closed I/O-backed Streams via try-with-resources.
- [ ] Implemented dedicated checkpoints, state TTL, watermarks, and corrections for streaming/CDC.
- [ ] Protected partial retries with stable identity/idempotency rather than blind re-addition.
- [ ] Designed repartitioning, merging, ownership, and schema/plan versions for distributed group-by.
- [ ] Aligned output commits and source checkpoints per contract.
- [ ] Reconciled IDs, per-currency counts/sums, and output revisions after crashes/replays.
- [ ] Never claimed "exactly-once" beyond the scope explicitly guaranteed by protocols.

**Conclusion:** **Verifying associativity, shared state, and `Collector.Characteristics`** ensures a Collector does not merely work on a sequential Stream, but preserves semantics across all legal split layouts, combine trees, and parallel executions. A trustworthy collector needs **a `supplier` allocating independent state, an `accumulator` free of out-of-scope side effects, a `combiner` obeying identity/associativity, a properly typed `finisher`, and honest `CONCURRENT`/`UNORDERED`/`IDENTITY_FINISH` flags**. In `DATA_PROCESSING`, pair those with **multi-tree testing, per-key/currency/event-identity reconciliation, memory budgets, and replay/checkpoint/sink-commit protocols**: valid algebra inside one JVM does not by itself equal exactly-once business effects in batch, streaming, or distributed systems.
