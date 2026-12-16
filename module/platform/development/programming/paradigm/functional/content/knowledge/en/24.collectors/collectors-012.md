# Equivalence Between Sequential and Parallel Collection

In the Java Stream API, the same pipeline can be executed **sequentially** or **in parallel**. For example, from a list of transactions, we can sum total amounts, group transactions by status, or collect a list of order IDs using **collect**. A crucial requirement is: **changing how work is split and combined must not corrupt the meaning of the result**.

This does not mean two runs must execute the exact same sequence of callback calls, the same thread order, or at the same speed. **Collection equivalence** concerns **the result value under the collector's contract**, provided the source, transformation functions, and combination logic satisfy the required constraints. An ordered list, an unordered set, and a grouping map each evaluate equivalence differently.

This lesson belongs to the **Collector** chapter of the **FUNCTIONAL_PROGRAMMING** module. We apply pure functions, immutable data, higher-order functions, composition, algebraic laws, and reasoning about side effects to understand why **supplier**, **accumulator**, **combiner**, and **finisher** must cooperate properly. From there, you can use built-in collectors, write safe custom collectors, and know when you should not expect parallel results to match sequential ones down to every representation detail.

Core examples use **Java 8+**; examples needing newer version features are noted separately.

## Learning Objectives

After this lesson, you can:

1. Explain how sequential and parallel collection differ in **splitting, accumulation, and combination**.
2. State the components of a Collector and the meaning of **identity**, **associativity**, and **equivalence**.
3. Distinguish **value equality of results** from **same object identity**, **same element encounter order**, **same execution schedule**, and **same side effects**.
4. Understand the roles of **UNORDERED**, **CONCURRENT**, and **IDENTITY_FINISH** characteristics.
5. Write custom collectors using a mutable accumulator **managed under contract**, without sharing an external container outside the pipeline.
6. Diagnose collectors broken by a bad combiner, bad identity, shared state, non-associative merge, or false ordering assumptions.
7. Test collector results across sequential runs, parallel runs, empty sets, and multiple partitionings.
8. Evaluate trade-offs involving performance, memory, floating point, ordering constraints, and auditing/I/O needs.

## 1. Same Intent, Two Execution Modes

Suppose we have a list of payments and want to compute the sum using **Collectors.summingLong**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<Long> amounts = Arrays.asList(120L, 80L, 300L, 50L);

long sequential = amounts.stream()
    .collect(Collectors.summingLong(Long::longValue));

long parallel = amounts.parallelStream()
    .collect(Collectors.summingLong(Long::longValue));

System.out.println(sequential); // 550
System.out.println(parallel);   // 550
~~~

With a stable data source and a side-effect-free mapper, both collections compute the same integer sum. This is a simple example of **value equivalence**; it does not require the JVM to spawn the same number of tasks on both runs.

### 1.1. Visualizing Sequential Execution

~~~text
Source: [120, 80, 300, 50]

supplier -> initial accumulator: 0

accumulate(120) -> 120
accumulate( 80) -> 200
accumulate(300) -> 500
accumulate( 50) -> 550

finisher -> 550
~~~

A sequential collection can traverse elements and update **one accumulation area created by the collector**.

### 1.2. Visualizing Parallel Execution

~~~text
Source: [120, 80, 300, 50]
            /            \
       [120, 80]      [300, 50]
          |               |
       acc A = 200      acc B = 350
            \            /
             combiner
                 |
                 v
              acc = 550
                 |
               finisher
                 |
                 v
                550
~~~

This is **an illustrative split**, not an execution schedule guaranteed by the JVM. The runtime may split the source into a different number of partitions, run on different threads, or choose another intermediate combination tree.

The key point: if parallel results must mean the same as sequential ones, the collector must allow **accumulating parts and merging those parts without corrupting values**.

### 1.3. Do Not Confuse collect with forEach

~~~java
List<Long> data = Arrays.asList(1L, 2L, 3L, 4L);

// Do not use this to compute a sum:
// long[] sharedTotal = {0L};
// data.parallelStream().forEach(n -> sharedTotal[0] += n);

long total = data.parallelStream()
    .collect(Collectors.summingLong(Long::longValue));
~~~

In the broken snippet, **sharedTotal** is external state mutated by multiple callbacks, lacking proper merge logic and unsafe in parallel. With standard collectors, accumulation and merging stay inside the Stream API's contract.

## 2. The Collector<T, A, R> Model

A Java Collector has three type parameters:

~~~text
Collector<T, A, R>
          |  |  |
          |  |  +--- Final result published externally
          |  +------ Intermediate accumulation container type
          +--------- Element type from the Stream
~~~

For example, collecting strings into an ArrayList and returning the list can be represented as:

~~~java
Collector<String, List<String>, List<String>>
~~~

Here **T = String**, **A = List<String>**, **R = List<String>**. However, there are collectors where **A and R differ**: A can be a count/sum structure, while R is the computed average.

### 2.1. Five Components in the Contract

| Component | Role | List example |
| --- | --- | --- |
| **supplier** | Creates a fresh accumulation container | Creates empty ArrayList |
| **accumulator** | Adds one element T into container A | list.add(item) |
| **combiner** | Merges two A containers | left.addAll(right), returns left |
| **finisher** | Turns container A into result R | Returns list, or builds an immutable result |
| **characteristics** | Declares properties to the Stream runtime | IDENTITY_FINISH, UNORDERED, CONCURRENT if true |

Related functional interfaces:

~~~java
Supplier<A> supplier();
BiConsumer<A, T> accumulator();
BinaryOperator<A> combiner();
Function<A, R> finisher();
Set<Collector.Characteristics> characteristics();
~~~

These are **conceptual signatures** of Collector after substituting T, A, R. Supplier creates A, accumulator takes A and T, combiner takes two A's and returns A, finisher returns R.

### 2.2. Intermediate Results Can Be Mutable

In functional programming, we usually prefer functions turning values into new values. Yet **Collector intentionally supports mutable reduction**: each accumulation region can be an ArrayList, HashMap, or counter with local state.

This **does not contradict** the goal of minimizing hard-to-observe side effects. The difference lies in **who owns the state and when state is published**:

- **Supplier** creates an accumulation region for the collection.
- **Accumulator** operates on its assigned region, rather than mutating an arbitrary global variable.
- **Combiner** merges independent accumulation regions according to laws.
- **Finisher** publishes the result per contract; it can create an immutable value to block mutable internal access.

The Stream API manages container lifecycles per the collector contract. When using a *non-concurrent* collector, each accumulation container is managed under **serial thread confinement** during accumulation; combining occurs after required parts have accumulated. This differs from letting multiple callbacks write directly to an external ArrayList.

### 2.3. Basic Collector.of

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<String, List<String>, List<String>> intoList =
    Collector.of(
        () -> new ArrayList<String>(),
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

The three arguments to **Collector.of** are supplier, accumulator, and combiner. The three-argument overload creates a collector with an **identity finisher**: result type and accumulation type are both List<String>, so no special result conversion step is needed.

~~~java
import java.util.Arrays;
import java.util.List;

List<String> result = Arrays.asList("a", "b", "c")
    .parallelStream()
    .collect(intoList);

System.out.println(result); // [a, b, c]
~~~

When the source has **encounter order** like a List and the collector is not marked UNORDERED, merging in the right direction preserves result order. Never arbitrarily swap **left** and **right** when result semantics require order preservation.

## 3. Identity: An Empty Container Must Not Corrupt the Result

For a collector, **identity** requires an accumulation container holding data to remain equivalent when combined with **a fresh empty container** created by supplier.

Symbolically:

~~~text
a = accumulation region after inserting some elements
e = supplier.get()  (fresh container, nothing accumulated yet)

combiner(a, e) ≡ a
~~~

The symbol **≡** denotes **equivalence under the collector's observable contract**, not necessarily the same object reference. For an ordered list collector, equivalence means equal elements in equal positions; for an UNORDERED collector, equivalence can ignore order.

### 3.1. Valid Example: Merging with an Empty List

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> left = new ArrayList<>(
    Arrays.asList("A", "B")
);

List<String> empty = new ArrayList<>();

left.addAll(empty);
System.out.println(left); // [A, B]
~~~

For list concatenation, the empty list is the identity element. When merging two ordered lists, **appending the right branch after the left branch** is the natural merge.

### 3.2. Broken Example: Supplier Containing Default Data

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collector;

Collector<String, List<String>, List<String>> broken =
    Collector.of(
        () -> new ArrayList<String>(
            Collections.singletonList("DEFAULT")
        ),
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

The supplier creates an accumulation region pre-filled with **DEFAULT**. If parallel execution splits into three branches, each branch can carry its own DEFAULT copy; merging duplicates the value. A sequential collect may add DEFAULT only once, so the two partitionings **are no longer equivalent**.

This is not a bug because supplier "didn't use `new`"; the bug is that **the initial state does not act as an identity for the merge operation**.

### 3.3. Identity for Statistics

For integer summation:

~~~text
empty container: sum = 0
combine(a, b):   sum = a.sum + b.sum

sum + 0 = sum
~~~

For multiplication, the identity is normally 1 rather than 0. For string concatenation, the identity is the empty string. Identity depends on **the operation and result semantics**, not a universal default value across all problems.

## 4. Associativity: Any Grouping Must Produce the Right Result

The **associativity** condition ensures collecting all elements sequentially is equivalent to splitting the source into parts, accumulating separately, and merging in the proper order.

For data partitions A, B, C:

~~~text
(A ⊕ B) ⊕ C ≡ A ⊕ (B ⊕ C)
~~~

Where **⊕** represents combining containers via **combiner**. Associativity **does not mean commutativity**:

~~~text
May change grouping: (A ++ B) ++ C = A ++ (B ++ C)
May not arbitrarily swap: A ++ B ≠ B ++ A
~~~

### 4.1. List Concatenation Example

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.ArrayList;

List<String> a = Arrays.asList("A");
List<String> b = Arrays.asList("B", "C");
List<String> c = Arrays.asList("D");

List<String> left = new ArrayList<>();
left.addAll(a);
left.addAll(b);
left.addAll(c);

List<String> right = new ArrayList<>();
right.addAll(a);
right.addAll(b);
right.addAll(c);

System.out.println(left.equals(right)); // true
~~~

With list concatenation, **preserving element order** keeps the result invariant across groupings. In practice, list combiners usually mutate the left container and append the right container; this law concerns **result values**, not requiring every concatenation to allocate a fresh object.

### 4.2. A Broken Combiner That Reverses Order

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<String, List<String>, List<String>> badOrder =
    Collector.of(
        () -> new ArrayList<String>(),
        List::add,
        (left, right) -> {
            right.addAll(left); // Right branch placed before left branch.
            return right;
        }
    );
~~~

When collecting sequentially, the combiner might not be called. Yet when collecting in parallel, the combiner can reverse partition positions: the result no longer preserves source encounter order, even though the collector **never declared UNORDERED**. This violates equivalence with the expected result of an ordered collector. Furthermore, keeping left/right orientation is critical for non-commutative operations like string joining.

### 4.3. A Broken Combiner Using Subtraction

~~~java
import java.util.stream.Collector;

Collector<Integer, int[], Integer> brokenSum =
    Collector.of(
        () -> new int[1],
        (box, value) -> box[0] += value,
        (left, right) -> {
            left[0] -= right[0]; // Wrong: subtract instead of add.
            return left;
        },
        box -> box[0]
    );
~~~

The accumulator adds elements to a local sum, while the combiner **subtracts the other branch's sum**. If the source runs sequentially, the combiner may not execute and the output **looks right**. Yet when the runtime splits into multiple accumulation regions, the value depends on merge structure because the combiner is incompatible with addition semantics.

**Never conclude a collector is right just because one parallel run happens to match sequential.** Check **laws and partitioned data**, not just simple inputs.

## 5. Equivalence: What Does "Same" Mean?

Identity and associativity refer to **equivalence**, not "every byte in memory, every call, or every thread order is identical". We must examine the result type and the collector's contract.

### 5.1. For a List from an Ordered Source

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> source = Arrays.asList(
    "first", "second", "third", "fourth"
);

List<String> sequential = source.stream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());

List<String> parallel = source.parallelStream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());

System.out.println(sequential.equals(parallel)); // true
~~~

A List source has **encounter order**. The standard `toList` collector is not declared UNORDERED; `collect` preserves the ordered stream's element order in the result list. Two lists are equal when they have **the same elements in the same positions per `equals`**.

**Do not infer** that `String::toUpperCase` calls execute sequentially in that order during parallel execution. **Result order after `collect`** and **callback execution order by the scheduler** are two separate things.

### 5.2. For a Set, Iteration Order Is Not Part of the Contract

~~~java
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;

Set<String> a = Arrays.asList("A", "B", "A")
    .stream()
    .collect(Collectors.toSet());

Set<String> b = Arrays.asList("A", "B", "A")
    .parallelStream()
    .collect(Collectors.toSet());

System.out.println(a.equals(b)); // true
~~~

Sets compare by **present elements**, without requiring the same iteration order. **`Collectors.toSet()`** is an **UNORDERED** collector, and the API does not guarantee the concrete Set class, iteration order, mutability, or thread safety of the returned Set.

If the UI requires **a fixed display order**, an unordered Set may be **set-equivalent** yet fail business requirements. In that case add an explicit sorting step or a collector with appropriate ordering constraints.

### 5.3. For a Map, Entry Order Is Not Equality

~~~java
import java.util.Arrays;
import java.util.Map;
import java.util.stream.Collectors;

Map<Integer, Long> counts1 = Arrays.asList(
    "a", "bb", "c", "dd", "eee"
).stream().collect(
    Collectors.groupingBy(
        String::length,
        Collectors.counting()
    )
);

Map<Integer, Long> counts2 = Arrays.asList(
    "a", "bb", "c", "dd", "eee"
).parallelStream().collect(
    Collectors.groupingBy(
        String::length,
        Collectors.counting()
    )
);

System.out.println(counts1.equals(counts2)); // true
// Both represent the same mapping: 1 -> 2, 2 -> 2, 3 -> 1.
~~~

**`Map.equals`** checks key → value mappings, without requiring matching entry iteration order. If the downstream collector builds lists, **the order inside each list** may still matter; do not ignore it just because the outer container is a Map.

### 5.4. For Joined Strings, Order Is Usually Part of the Result

~~~java
String first = Arrays.asList("A", "B", "C")
    .stream()
    .collect(Collectors.joining("-"));

String second = Arrays.asList("A", "B", "C")
    .parallelStream()
    .collect(Collectors.joining("-"));

System.out.println(first);  // A-B-C
System.out.println(second); // A-B-C
~~~

Joined strings are **ordered results**. You cannot swap A-B-C for C-A-B and call them equivalent if output must follow encounter order.

### 5.5. For Floating-Point Data, Define the Equivalence Level

~~~java
import java.util.Arrays;

double leftAssociated =
    (1.0e16 + (-1.0e16)) + 1.0;

double rightAssociated =
    1.0e16 + ((-1.0e16) + 1.0);

System.out.println(leftAssociated);  // 1.0
System.out.println(rightAssociated); // 0.0
~~~

Reason: **`double`** uses finite-precision floating-point rounding, so addition **is not strictly bit-associative**. Parallel reduction may group terms differently from sequential execution; results can differ in low-order bits, or significantly when large numbers cancel out.

Therefore, for **`Collectors.summingDouble`**, **`averagingDouble`**, or floating-point merges, do not treat **bitwise equality** as a universal guarantee across all datasets and schedules. Define tolerance requirements; when exact money is needed, use **integers in minor units**, **`BigDecimal`** with explicit rounding rules, or operations with suitable algebraic properties.

### 5.6. Result Equivalence Is Not Side-Effect Equivalence

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

List<Integer> values = Arrays.asList(1, 2, 3, 4);
List<Integer> result = values.parallelStream()
    .map(value -> {
        calls.incrementAndGet();
        return value * 2;
    })
    .collect(Collectors.toList());
~~~

Even when **result** holds the expected contents, the callback here has an external side effect. Getting the right list does not prove mutating the counter is a reliable business design. Valid pipelines may optimize away callbacks in other contexts, and parallel callbacks promise no execution order.

**Conclusion:** design result contracts around data (ordered List, element Set, key-value Map, numeric sum under an arithmetic model), never using side-effect logs or object identity as measures of Collector correctness.

## 6. Three Collector Characteristics and Their Impact on Collection

Collectors commonly use three **Characteristics** values:

| Characteristic | Meaning | Not synonymous with |
| --- | --- | --- |
| **UNORDERED** | Collection does not promise to preserve input encounter order | Runtime always scrambles order, or results always match under List.equals |
| **CONCURRENT** | Accumulator can safely receive the same container from multiple threads | Collector spawns threads itself, or parallel is always faster |
| **IDENTITY_FINISH** | Accumulation container can be used directly as result without a real finisher conversion | Result is immutable or cannot be modified |

### 6.1. UNORDERED Is a Semantic Declaration

If a collector returns a **Set**, element order is not part of result content. Thus UNORDERED can fit. Yet a collector building a **List displayed in encounter order** must not mark itself UNORDERED.

~~~java
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;

Set<Integer> values = Arrays.asList(3, 1, 2, 3)
    .parallelStream()
    .collect(Collectors.toSet());

System.out.println(values.contains(1)); // true
System.out.println(values.size());       // 3
// Do not assume Set print order.
~~~

The UNORDERED characteristic enables optimizations assuming order does not matter. It **does not** mean a collector drops data or returns random values.

### 6.2. CONCURRENT Concerns Accumulator, Not Only Supplier

With a CONCURRENT collector, the Stream may let **multiple threads call accumulator on the same result container**. Hence adding into a plain `int[]` or appending to an unsynchronized ArrayList **is unsafe** if the collector declares CONCURRENT and can be accumulated that way.

~~~java
// INCORRECT: marking CONCURRENT
// when accumulator writes to a non-thread-safe ArrayList.
//
// Collector.of(
//     ArrayList::new,
//     List::add,
//     (left, right) -> { left.addAll(right); return left; },
//     Collector.Characteristics.CONCURRENT
// );
~~~

Conversely, **`Collectors.toList()`** still works with parallelStream even though **not CONCURRENT**. The runtime can use **multiple independent containers**, accumulate separately per container, and merge with the combiner. Hence "non-concurrent" **does not mean sequential-only**.

### 6.3. UNORDERED and CONCURRENT Interact with Ordered Sources

With an encounter-ordered Stream, using **concurrent reduction on the same container** is appropriate only when **the collector does not require encounter order**, or when **the stream is marked unordered**.

~~~java
import java.util.Arrays;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

ConcurrentMap<Integer, Long> counts = Arrays.asList(
    "a", "bb", "c", "ddd"
).parallelStream().collect(
    Collectors.groupingByConcurrent(
        String::length,
        Collectors.counting()
    )
);
~~~

**groupingByConcurrent** is a **CONCURRENT** and **UNORDERED** collector; its result has type ConcurrentMap. Its ability to aggregate groups efficiently **does not guarantee element order or group order**.

If using **`groupingByConcurrent(classifier)`** with the default List downstream, you may get **elements in the right groups yet without guaranteed order inside each List matching sequential groupingBy**. Do not treat results as equal under `Map.equals` when Map values are Lists in different orders; define equivalence according to business requirements before comparing.

### 6.4. IDENTITY_FINISH Is Not a Promise to Return a Fresh Object

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<String, List<String>, List<String>> listCollector =
    Collector.of(
        () -> new ArrayList<String>(),
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

Here **the accumulation container is the result**. There is no transformation from A to a distinct R; the collector has IDENTITY_FINISH. This **does not guarantee the returned List is unmodifiable**, nor does it mean preserving object identity with any source object.

Conversely, if a collector finishes by computing an average or wrapping an immutable DTO, **A and R differ** and IDENTITY_FINISH must not be declared:

~~~java
// A is StatsMutable, R is StatsSummary.
// Finisher converts A -> R; cannot attach IDENTITY_FINISH
// if the conversion is essential.
~~~

### 6.5. Never Declare Characteristics Just Hoping for Speed

Characteristics are **semantic commitments to the runtime**. If a collector does not truly support CONCURRENT yet is marked CONCURRENT, you risk race conditions. If a collector relies on encounter order yet is marked UNORDERED, results can reorder unexpectedly. If a finisher is essential yet IDENTITY_FINISH is marked, the runtime can skip the finisher and produce wrong types or broken contracts.

**Prefer built-in collectors** when an existing operation fits; add characteristics to custom collectors only after understanding and verifying their requirements.

## 7. Ordered vs. Unordered Collection

Several commonly confused distinctions:

| Case | Reasonable expectation |
| --- | --- |
| Ordered List + pure map + Collectors.toList() | List preserves encounter order, even when run in parallel |
| Ordered List + Collectors.joining() | String joined in encounter order |
| Ordered List + Collectors.toSet() | Same element set, no guarantee on iteration order |
| Ordered List + Collectors.groupingBy(classifier) | Correct group Map; key iteration order not promised; downstream varies |
| Ordered List + Collectors.groupingByConcurrent(classifier) | Grouped by key; order inside group lists may not be preserved |
| Stream.unordered() + order-dependent collector | Must not rely on fixed encounter order in results |
| Parallel + Collectors.toConcurrentMap(...) | Needs contracted key/merge; do not assume ordered merge steps |

### 7.1. Sorting Before Collect When Output Must Be Ordered

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> sorted = Arrays.asList(
    "bb", "ccc", "a"
).parallelStream()
    .sorted()
    .collect(Collectors.toList());

System.out.println(sorted); // [a, bb, ccc]
~~~

**sorted** establishes meaningful ordering when inputs need an explicit order. In some problems, instead of forcing a collector to preserve source encounter order, you can choose to **sort the final result** for deterministic ordering.

### 7.2. unordered() Is Not a Shuffle Command

~~~java
List<Integer> values = Arrays.asList(3, 1, 2);

List<Integer> result = values.parallelStream()
    .unordered()
    .collect(Collectors.toList());
~~~

**unordered()** drops encounter-order constraints when helpful, **never asking the runtime to reverse or randomly shuffle elements**. Results may sometimes still resemble source order; that is not a guarantee to rely on in business logic.

When deterministic ordering is required, **explicitly sort** using a comparator sufficient to distinguish elements, or keep the pipeline ordered with an appropriate collector.

### 7.3. Pitfall in toMap: Merge Function on Key Collisions

~~~java
import java.util.Arrays;
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Integer> maxByKey = Arrays.asList(
    "A:3", "B:4", "A:7", "B:2"
).parallelStream().collect(
    Collectors.toMap(
        item -> item.substring(0, 1),
        item -> Integer.parseInt(item.substring(2)),
        Integer::max
    )
);

System.out.println(maxByKey.get("A")); // 7
System.out.println(maxByKey.get("B")); // 4
~~~

**Integer::max** is associative and commutative for these integers. For order-independent per-key aggregation, a merge like max is a great choice.

A merge function **picking the first value**:

~~~java
// Relies on an unstable notion of "first"
// if placed inside an unordered/concurrent collector:
//
// (left, right) -> left
~~~

This can be associative, yet **not commutative**: swapping arguments changes the result. When requirements call for selecting records by **timestamp, priority, or explicit order**, design a clear comparison rule (e.g., smallest timestamp, breaking ties by ID) rather than assuming "left is always the earliest record in the source" under every execution mode.

## 8. Writing a Custom Collector Returning an Immutable Result

Let's build a collector computing **transaction count** and **total amount in minor units**. During processing, a mutable container can be used for accumulation. Externally, we return only an **immutable summary**.

### 8.1. Data Model

~~~java
final class Summary {
    final long count;
    final long totalCents;

    Summary(long count, long totalCents) {
        this.count = count;
        this.totalCents = totalCents;
    }
}

final class Accumulator {
    long count;
    long totalCents;
}
~~~

Here:

- **Accumulator** is the intermediate type A; its fields may be mutated within the collector's scope.
- **Summary** is the result type R; `final` fields and primitive types avoid exposing mutable state.
- Separating the two types illustrates that **A does not have to equal R**.

### 8.2. Supplier, Accumulator, Combiner, and Finisher

~~~java
import java.util.stream.Collector;

Collector<Long, Accumulator, Summary> summaryCollector =
    Collector.of(
        Accumulator::new,
        (acc, cents) -> {
            acc.count += 1;
            acc.totalCents += cents;
        },
        (left, right) -> {
            left.count += right.count;
            left.totalCents += right.totalCents;
            return left;
        },
        acc -> new Summary(acc.count, acc.totalCents)
    );
~~~

Analysis:

1. Supplier creates **Accumulator(0,0)**, the identity for both additions.
2. Each `cents` element increments **count by 1** and **totalCents by cents**.
3. Combiner adds **count** and **totalCents** from both branches separately, returning the merged container.
4. Finisher allocates a **new Summary**. This collector **does not have IDENTITY_FINISH**, because types A and R differ.

Algebraically, accumulation state is the pair:

~~~text
Stats = (count, total)
identity = (0, 0)

(c1, t1) ⊕ (c2, t2) = (c1 + c2, t1 + t2)

(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
~~~

Merging two pairs is associative under **ideal integer arithmetic**. With **`long`**, watch out for overflow; in Java, `long` addition wraps around modularly, so the result may no longer represent true money totals. Even if modular addition produces consistent values across groupings, financial logic **must never silently accept overflow**.

If real data requires safety, validate **non-negative cents**, enforce total bounds, or use **BigInteger/BigDecimal** with an explicit policy. With **`Math.addExact`**, overflow errors can happen on intermediate additions; when mixing large negative and positive numbers, some groupings can overflow even if the final sum fits within bounds. When identical behavior is required across all partitionings, analyze **failure behavior** too, not only non-failing sums.

### 8.3. Comparing Sequential and Parallel Collection

~~~java
import java.util.Arrays;
import java.util.List;

List<Long> amounts = Arrays.asList(
    100L, 200L, 50L, 150L
);

Summary sequential = amounts.stream()
    .collect(summaryCollector);

Summary parallel = amounts.parallelStream()
    .collect(summaryCollector);

System.out.println(sequential.count);      // 4
System.out.println(sequential.totalCents); // 500
System.out.println(parallel.count);        // 4
System.out.println(parallel.totalCents);   // 500
~~~

Two Summary objects **need not be the same instance**. To compare full results, compare fields or implement semantic `equals`/`hashCode`:

~~~java
boolean equivalent =
    sequential.count == parallel.count &&
    sequential.totalCents == parallel.totalCents;

System.out.println(equivalent); // true
~~~

### 8.4. Complete Example Running on Java 8

The snippet below brings all required types into one file **CollectorEquivalenceDemo.java**. It compiles and runs standalone once named accordingly.

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public final class CollectorEquivalenceDemo {
    static final class Acc {
        long count;
        long total;
    }

    static final class Summary {
        final long count;
        final long total;

        Summary(long count, long total) {
            this.count = count;
            this.total = total;
        }

        @Override
        public String toString() {
            return "Summary(" + count + ", " + total + ")";
        }
    }

    static Collector<Long, Acc, Summary> summaryCollector() {
        return Collector.of(
            Acc::new,
            (acc, value) -> {
                acc.count++;
                acc.total += value;
            },
            (left, right) -> {
                left.count += right.count;
                left.total += right.total;
                return left;
            },
            acc -> new Summary(acc.count, acc.total)
        );
    }

    static boolean sameSummary(Summary a, Summary b) {
        return a.count == b.count && a.total == b.total;
    }

    public static void main(String[] args) {
        List<Long> amounts = Arrays.asList(
            100L, 200L, 50L, 150L, 0L
        );

        Summary sequential = amounts.stream()
            .collect(summaryCollector());
        Summary parallel = amounts.parallelStream()
            .collect(summaryCollector());

        if (!sameSummary(sequential, parallel)) {
            throw new AssertionError("Collections are not equivalent");
        }

        if (sequential.count != 5L ||
            sequential.total != 500L) {
            throw new AssertionError("Wrong aggregation");
        }

        Summary empty = java.util.Collections.<Long>emptyList()
            .stream()
            .collect(summaryCollector());
        if (empty.count != 0L || empty.total != 0L) {
            throw new AssertionError("Identity failed");
        }

        List<String> input = Arrays.asList("A", "B", "C");
        List<String> left = input.stream()
            .collect(Collectors.toList());
        List<String> right = input.parallelStream()
            .collect(Collectors.toList());
        if (!left.equals(right)) {
            throw new AssertionError("Encounter order not preserved");
        }

        System.out.println(sequential); // Summary(5, 500)
        System.out.println(parallel);   // Summary(5, 500)
        System.out.println("PASS");
    }
}
~~~

**Example scope note:** Amounts are non-negative, small, and their sum stays within `long` bounds; they illustrate merge laws rather than a complete financial library. The program does not benchmark and does not prove other collectors are right. Testing a single input is only **one test case** and must be paired with general law analysis.

## 9. Systematic Testing of Collector Contracts

Testing **sequential** and **parallel** on one dataset is necessary, yet **not sufficient** to catch collectors with broken combiners. A collector can sometimes run in parallel with only one partition, or bugs may surface only on large or specific data.

### 9.1. Questions to Test

| Rule | Important test |
| --- | --- |
| Supplier is identity | Collect empty; combine populated container with empty container |
| Accumulator and combiner compatible | Single branch with all data vs. two/multiple branches |
| Associativity | Compare (A ⊕ B) ⊕ C and A ⊕ (B ⊕ C) |
| Correct result type | Distinct A and R have an appropriate finisher |
| Ordered | Data A, B, C retains exact order when required |
| Unordered | Compare by Set/Map/multiset rather than blind List.equals |
| Concurrent | Accumulator is safe when the same container is accessed concurrently |
| Statelessness | Callbacks do not depend on external counters/mutable resources |
| Data boundaries | Empty, 1 element, duplicates, nulls per contract, large numbers, errors |

### 9.2. Testing via Manual Partitioning

For an integer sum, we can construct partitioned results directly:

~~~java
import java.util.Arrays;
import java.util.List;

List<Integer> a = Arrays.asList(1, 2);
List<Integer> b = Arrays.asList(3);
List<Integer> c = Arrays.asList(4, 5);

int sumA = a.stream().mapToInt(Integer::intValue).sum();
int sumB = b.stream().mapToInt(Integer::intValue).sum();
int sumC = c.stream().mapToInt(Integer::intValue).sum();

int leftGrouped = (sumA + sumB) + sumC;
int rightGrouped = sumA + (sumB + sumC);

System.out.println(leftGrouped);  // 15
System.out.println(rightGrouped); // 15
~~~

For custom collectors, you can do the same by invoking **supplier**, **accumulator**, **combiner**, and **finisher** on separate containers. This **forces the combiner to appear**, testing paths a `parallelStream` run might never trigger.

### 9.3. Invoking Collector Components Directly to Test Laws

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.BiConsumer;
import java.util.function.BinaryOperator;
import java.util.function.Supplier;
import java.util.stream.Collector;

Collector<Integer, List<Integer>, List<Integer>> c =
    Collector.of(
        () -> new java.util.ArrayList<Integer>(),
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );

Supplier<List<Integer>> supply = c.supplier();
BiConsumer<List<Integer>, Integer> add = c.accumulator();
BinaryOperator<List<Integer>> merge = c.combiner();

List<Integer> all = supply.get();
for (int n : new int[] {1, 2, 3, 4}) {
    add.accept(all, n);
}

List<Integer> first = supply.get();
add.accept(first, 1);
add.accept(first, 2);

List<Integer> second = supply.get();
add.accept(second, 3);
add.accept(second, 4);

List<Integer> split = merge.apply(first, second);

if (!all.equals(split)) {
    throw new AssertionError("Equivalence violated");
}
~~~

Both `first` and `second` containers are created **independently**. This is essential: reusing **the same container** across branches fails to simulate normal partitioned collection.

### 9.4. Testing Empty Input and Different Sizes

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

List<List<Integer>> cases = Arrays.asList(
    Collections.<Integer>emptyList(),
    Collections.singletonList(7),
    Arrays.asList(1, 2),
    Arrays.asList(1, 1, 1, 1),
    Arrays.asList(3, 2, 1, 0, -1)
);

for (List<Integer> values : cases) {
    List<Integer> sequential = values.stream()
        .collect(Collectors.toList());
    List<Integer> parallel = values.parallelStream()
        .collect(Collectors.toList());

    if (!sequential.equals(parallel)) {
        throw new AssertionError("Mismatch at " + values);
    }
}
~~~

For floating-point aggregating collectors, include canceling values like 1e16, -1e16, 1 and use **an appropriate tolerance criterion**, rather than requiring bitwise equality when the algorithm does not promise it.

### 9.5. Property-Based Testing Complements but Does Not Replace Laws

You can generate many lists, partitionings, and valid merge orders to hunt for counterexamples. However, finite test runs do not prove a law for **all inputs**. You must read and reason carefully:

- the identity container truly acts as a neutral element for the combiner;
- the accumulator produces partial results compatible with the combiner;
- the combiner is associative under the published result equivalence;
- UNORDERED/CONCURRENT/IDENTITY_FINISH characteristics are honest.

This is **algebraic law** thinking applied to a concrete Java API.

## 10. Concurrent Collectors: When Multiple Threads Truly Share One Accumulator

Not every parallel-capable collector is a **CONCURRENT** collector. Both strategies work with `parallelStream` using different mechanisms:

~~~text
Strategy A — Non-CONCURRENT Collector

  Thread 1 ---> A1
  Thread 2 ---> A2
  Thread 3 ---> A3
                 |
     combine(A1, A2, A3)
                 |
             finisher

Strategy B — CONCURRENT Collector
 (when used in a context permitting concurrent reduction)

  Thread 1 --\
  Thread 2 ----> Shared A (accumulator must be concurrent-safe)
  Thread 3 --/
                 |
             finisher
~~~

Both diagrams **illustrate contracts and optimization opportunities**, without promising the JVM always executes that exact thread structure.

### 10.1. A True CONCURRENT Collector Enables Unordered Aggregation

For integer sums independent of encounter order, you can use **LongAdder** so additions from multiple threads safely update one container:

~~~java
import java.util.concurrent.atomic.LongAdder;
import java.util.stream.Collector;

Collector<Long, LongAdder, Long> concurrentTotal =
    Collector.of(
        LongAdder::new,
        (adder, value) -> adder.add(value),
        (left, right) -> {
            left.add(right.sum());
            return left;
        },
        LongAdder::sum,
        Collector.Characteristics.CONCURRENT,
        Collector.Characteristics.UNORDERED
    );
~~~

**Analysis:**

- **Supplier** creates a fresh LongAdder, initial sum 0.
- **Accumulator** uses LongAdder's `add`, designed for concurrent updates.
- **Combiner** adds the right branch's sum into the left branch if separate containers need merging.
- **Finisher** reads the sum as a Long after collection finishes.
- **CONCURRENT** declares that accumulator calls on the same container are supported.
- **UNORDERED** declares that term order does not affect integer sum semantics.
- No **IDENTITY_FINISH**, because A = LongAdder while R = Long.

~~~java
import java.util.Arrays;
import java.util.List;

List<Long> amounts = Arrays.asList(10L, 20L, 30L);

long sequential = amounts.stream().collect(concurrentTotal);
long parallel = amounts.parallelStream().collect(concurrentTotal);

System.out.println(sequential); // 60
System.out.println(parallel);   // 60
~~~

**Note:** `LongAdder.sum()` is not an atomic snapshot while other threads are **concurrently updating** the LongAdder. Inside a Collector, finisher runs after accumulation completes per the collection protocol, so the final result is meaningful; never pass a concurrently mutated LongAdder elsewhere assuming mid-flight `sum()` calls are consistent snapshots.

This example explains **CONCURRENT**, rather than recommending replacing `Collectors.summingLong` with LongAdder everywhere. Concurrent collectors carry contention, allocation, thread-count, and other trade-offs; benchmark on real data.

### 10.2. Why Must a Custom Collector Using ArrayList Not Be Marked CONCURRENT?

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<String, List<String>, List<String>> listCollector =
    Collector.of(
        () -> new ArrayList<String>(),
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

This collector **works fine with `parallelStream`** when following merge contracts and not sharing external containers, because the Stream can accumulate into independent lists. Yet if **marked CONCURRENT**, the runtime may let multiple threads call **`List.add`** on the same ArrayList, leading to races or lost data.

Mark CONCURRENT only when **both the accumulator and container** carry a safety contract for simultaneous multi-threaded use. Using an AtomicInteger inside a callback or wrapping part of the data in `synchronizedList` **does not automatically prove the whole collector is safe** across all operations.

### 10.3. groupingBy or groupingByConcurrent?

~~~java
import java.util.Arrays;
import java.util.Map;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

Map<Integer, Long> normal = Arrays.asList(
    "a", "bb", "ccc", "dd", "a"
).parallelStream().collect(
    Collectors.groupingBy(
        String::length,
        Collectors.counting()
    )
);

ConcurrentMap<Integer, Long> concurrent = Arrays.asList(
    "a", "bb", "ccc", "dd", "a"
).parallelStream().collect(
    Collectors.groupingByConcurrent(
        String::length,
        Collectors.counting()
    )
);

System.out.println(normal.equals(concurrent)); // true
~~~

With a pure classifier and downstream **counting**, results hold identical counts per key. Yet if downstream creates **element Lists**, `groupingByConcurrent` may discard encounter order within each group. Never choose the concurrent version just because its name sounds "faster"; ordering requirements, container types, and map-merging costs must all be weighed.

### 10.4. Is UNORDERED Required to Run in Parallel?

**No.** `Collectors.toList` and `joining` work with `parallelStream` on ordered sources while still preserving result order. UNORDERED merely lets the runtime skip maintaining encounter order for the collector when it genuinely does not matter.

If the output is an event timeline list for display, **do not drop ordering requirements** just to unlock concurrent reduction. If the data is an order-independent ID set or count table, UNORDERED can fit better.

## 11. Errors, Nulls, and Operation Boundaries

### 11.1. Collector Does Not Automatically Handle Exceptions

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> rawNumbers = Arrays.asList("12", "bad", "30");

// May throw NumberFormatException:
// long total = rawNumbers.parallelStream()
//     .collect(Collectors.summingLong(Long::parseLong));
~~~

If a mapper throws an exception, `collect` does not turn the error into a **Result** or default value. In parallel mode, other tasks may have already processed part of the data before the failure surfaces; never infer from an exception that **earlier side effects were rolled back**.

With untrusted inputs, **validate first** and then aggregate converted values, or define a type representing success/failure.

### 11.2. Null Must Follow Each Collector's Contract

There is no rule that "all collectors accept null". For example:

- **`Collectors.toList()`** can hold null elements.
- **`Collectors.joining()`** converts CharSequences to strings; do not assume business-intended null handling if the source contains null.
- **`Collectors.toMap()`** typically disallows null values under its Map-building mechanics; key/null and merge rules depend on the overload.
- **`groupingBy`** can throw when classifier returns a null key, depending on the implementation contract.

In real systems, **define the null policy before `collect`**: reject, filter out, substitute a named sentinel, or use Optional/domain types. Never treat null-containing data as "obviously must be equivalent" if the path does not support null.

### 11.3. Duplicate Keys in toMap

~~~java
import java.util.Arrays;
import java.util.Map;
import java.util.stream.Collectors;

// WITHOUT merge function, fails on duplicate keys:
// Map<Integer, String> invalid = Arrays.asList(
//     "aa", "bb"
// ).stream().collect(
//     Collectors.toMap(String::length, s -> s)
// );
~~~

If multiple elements share a key, the `toMap` overload without a merge function **throws a duplicate-key error**, sequentially or in parallel. To merge, define a **merge function** compatible with the operation:

~~~java
Map<Integer, Long> counts = Arrays.asList(
    "aa", "bb", "c"
).parallelStream().collect(
    Collectors.toMap(
        String::length,
        ignored -> 1L,
        Long::sum
    )
);

System.out.println(counts.get(2)); // 2
System.out.println(counts.get(1)); // 1
~~~

`Long::sum` is associative for integer counts within appropriate bounds. When selecting by "first record", check source ordering and the specific collector rather than relying on merge schedules in unordered/concurrent collectors.

### 11.4. Immutable Result Types After Collection

A List returned by `Collectors.toList` is often used as a result value, yet the API **does not promise it is unmodifiable**. To block structural edits by callers, use `Collectors.collectingAndThen`:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

List<String> fixed = Arrays.asList("a", "b", "c")
    .parallelStream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        values -> Collections.unmodifiableList(
            new ArrayList<>(values)
        )
    ));
~~~

**collectingAndThen** invokes an extra finisher after the downstream result. The result is a **structurally unmodifiable** list; `String` elements are also immutable here. If elements were mutable objects, the wrapper would not provide deep immutability. This mechanism has existed since **Java 8**.

Java 10+ adds `Collectors.toUnmodifiableList`, and Java 16+ adds `Stream.toList`; those APIs have specific contracts regarding mutability/nulls/order and should not be treated as drop-in equivalents without reading version requirements.

## 12. Performance and Deciding Between Sequential and Parallel

**Algebraic correctness** is necessary for a collector to be parallel-safe, yet **not sufficient** to make parallel faster.

### 12.1. Sources of Parallel Overhead

- Splitting the source into parts and scheduling tasks.
- Creating multiple accumulators; potential extra memory allocation pressure.
- Merging intermediate results; e.g., `groupingBy` on large Maps may merge many keys.
- Synchronization contention when using a CONCURRENT collector.
- Maintaining encounter order, sorting, ordered combining.
- I/O side effects, locks, contention, or cache misses in callbacks.

### 12.2. When Sequential Can Be Better

With a few hundred elements and trivial operations like additions, **parallel overhead** is usually not worthwhile. When a collector merges large structures or business logic requires strict ordering, sequential collection can be easier to read and steadier.

### 12.3. When Parallel Can Pay Off

If data is huge, the source splits cleanly, per-element transformations are CPU-intensive, functions are stateless, and the combiner is efficient, parallel streams can reduce latency. **Measure on real workloads** and never assume **`groupingByConcurrent`** always beats **`groupingBy`**.

### 12.4. What to Measure Beyond Raw Time?

When deciding, inspect:

| Criterion | Meaning |
| --- | --- |
| **Correctness** | Do results stay equivalent per contract? |
| **Latency** | Wall-clock time to finish one collection |
| **Throughput** | Elements or tasks completed per unit time |
| **Allocation** | Count of intermediate containers, maps, lists, and objects |
| **Contention** | Update contention when using concurrent collectors |
| **Memory footprint** | Memory required for accumulation and merging |
| **Ordering constraints** | Cost of preserving encounter order |
| **Failure behavior** | How exceptions propagate and partial data/side effects behave |

Benchmarks must **isolate setup, warm-up, JIT, GC, and CPU contention** properly; a single `System.nanoTime` measurement proves nothing. In Java, use JMH when serious performance evaluation is needed, though this lesson does not require running benchmarks.

## 13. Design Checklist and Common Misconceptions

### 13.1. Check Not Only the Combiner, but Also the Accumulator

Requiring **the combiner alone to be associative** is **not enough**. The accumulator must also be compatible with the semantics of merging partial data.

Consider trying to join digits into a number:

~~~java
import java.util.stream.Collector;

Collector<Integer, int[], Integer> brokenDigits =
    Collector.of(
        () -> new int[1],
        (acc, digit) -> acc[0] = 10 * acc[0] + digit,
        (left, right) -> {
            left[0] += right[0]; // Wrong for joining digits.
            return left;
        },
        box -> box[0]
    );
~~~

Here **the combiner adds integers**, which is associative on its own. Yet the accumulator "concatenates digits" by multiplying by 10 and adding. For example:

~~~text
Sequential digits [1, 2, 3]:
  0 -> 1 -> 12 -> 123

Split into [1, 2] and [3]:
  left branch: 12
  right branch: 3
  combiner adds: 12 + 3 = 15

15 ≠ 123
~~~

Thus the collector is broken even though the combiner is independently associative with identity 0 for addition. **Equivalence laws must link all three parts: supplier, accumulator, and combiner**, not just an arbitrary binary operator.

If joining digits into a number is genuinely needed, intermediate state must retain **value** and **digit count**, so the combiner multiplies by 10 raised to the right branch's length. If only a String of digits is needed, collect into a StringBuilder with order-preserving concatenation. Pick a data algebra that fits the problem.

### 13.2. Supplier Must Create Independent Accumulation Regions

Never capture a single mutable list and return it every time supplier is called:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

List<String> shared = new ArrayList<>();

// AVOID:
// Collector<String, List<String>, List<String>> broken =
//     Collector.of(
//         () -> shared, // Same container every time.
//         List::add,
//         (a, b) -> { a.addAll(b); return a; }
//     );
~~~

When the Stream needs multiple accumulation regions, different branches reference the same list. Not only are races likely, the combiner can **merge a container with itself** and duplicate data. **Supplier must create an appropriate fresh container on every call.** Even if a collector has CONCURRENT, that **does not validate** a supplier always returning the same global mutable ArrayList.

### 13.3. Never Put Mandatory I/O Inside Accumulator or Finisher

~~~java
// Do not design an accumulator to send an email per element
// just because collect ultimately returns the right list.
//
// (list, order) -> {
//     mailer.send(order);
//     list.add(order);
// }
~~~

The collector contract focuses on the collected result, offering no **exactly-once delivery**, rollback if a branch fails, global I/O order, or retry mechanism. When notifications must be sent, compute **the decision/action data** first, and coordinate I/O in a layer with explicit responsibility.

### 13.4. Identifying Ordered vs. Unordered Merges

| Aggregation | Associative | Commutative | Does order matter? |
| --- | --- | --- | --- |
| Integer sum within representation bounds | Yes mathematically | Yes | No |
| Element count | Yes | Yes | No |
| Min/max with stable comparator | Yes | Yes | No |
| Set union | Yes | Yes | No |
| List concatenation | Yes | No in general | Yes |
| String concatenation | Yes | No in general | Yes |
| Subtraction | No | No | Yes and grouping-dependent |
| Double addition | Not bitwise-strict | Ideal math yes; IEEE has NaN/zero quirks | Grouping can affect result |
| Pick "first" element via left-keep merge | Yes as choosing left arg | No | Yes if "first" is semantic |

Do not treat the table as a guarantee that every operation is **always safe**. Real integer addition has overflow bounds and result types; min/max depend on a stable, contract-compliant comparator; Sets need proper `equals`/`hashCode`.

### 13.5. Decision Tree for a Collector

~~~mermaid
flowchart TD
  A["What result is needed?"] --> B{"Suitable built-in collector exists?"}
  B -->|"Yes"| C["Prefer built-in collector"]
  B -->|"No"| D["Define T, A, R"]
  D --> E["Supplier creates fresh identity"]
  E --> F["Accumulator folds T into A"]
  F --> G["Combiner merges A's by law"]
  G --> H["Finisher publishes R"]
  H --> I{"Need encounter order?"}
  I -->|"Yes"| J["Preserve order; do not mark UNORDERED"]
  I -->|"No"| K["Consider UNORDERED if valid"]
  J --> L["Check identity and equivalence"]
  K --> L
  L --> M{"Accumulator safe on same A concurrently?"}
  M -->|"Yes and needed"| N["Consider CONCURRENT"]
  M -->|"No"| O["Use separate containers and combiner"]
  N --> P["Test multiple splits + benchmark"]
  O --> P
  C --> P
~~~

### Checklist Before Using parallelStream.collect

1. **Is the source stable?** Do not mutate the source while the stream runs unless it has a suitable contract.
2. **Are callbacks stateless and non-interfering?** Mappers, classifiers, comparators must not rely on counters or mutate shared data.
3. **Does supplier return a fresh container per call?** Never reuse a global ArrayList.
4. **Is identity truly neutral to combiner?** Empty input gives the right result.
5. **Is accumulator compatible with combiner?** Splitting the source in two and merging must match sequential processing.
6. **Is combiner associative?** Never pick subtraction or groupings that break on order.
7. **Does finisher have the right type and policy?** Never mark IDENTITY_FINISH if A → R conversion is needed.
8. **Must the collector preserve order?** Use UNORDERED only when business logic allows.
9. **Is it genuinely concurrent-safe?** Mark CONCURRENT only if accumulator/container satisfy it.
10. **What does equivalence mean?** List.equals, Set.equals, Map.equals, floating-point tolerance, or another domain relation?
11. **How are errors and side effects handled?** Collect provides no transaction or exactly-once side-effect guarantee.
12. **Have you measured performance?** Parallel is not automatically faster; get correctness first, then optimize.

## 14. Practice Exercises

### Exercise 1 — Two Ways to Sum

Given integer list [2, 4, 6, 8]. Compute the sum sequentially and simulate splitting [2,4] / [6,8] and merging. Identify the corresponding **supplier, accumulator, combiner** if using Collectors.summingInt.

### Exercise 2 — Identity

A string-joining collector uses a supplier always returning a StringBuilder pre-filled with prefix "START". When a parallel stream splits into three branches, what can happen? Explain why a business prefix belongs in the **finisher** or after collection, rather than inside every accumulator identity.

### Exercise 3 — Associativity and Order

Given three lists A = ["a"], B = ["b","c"], C = ["d"]. Compare **(A ++ B) ++ C** and **A ++ (B ++ C)**. Can you reorder to C ++ A ++ B and still claim correctness under associativity?

### Exercise 4 — Broken Combiner

Given:

~~~java
Collector<Integer, int[], Integer> broken =
    Collector.of(
        () -> new int[1],
        (box, n) -> box[0] += n,
        (left, right) -> {
            left[0] -= right[0];
            return left;
        },
        box -> box[0]
    );
~~~

For source [1,2,3,4], predict the sequential result and one possible result if split into [1,2], [3,4] and combined.

### Exercise 5 — Checking Both Accumulator and Combiner

Why is the digit-joining collector in section 13.1 **wrong** even though its combiner uses associative addition? What extra information must state store to merge two digit segments in order accurately?

### Exercise 6 — Set Equivalence

Sets produced sequentially and in parallel by **Collectors.toSet()** contain elements A, B, C, yet print in different orders. Can you conclude the collector is broken? If results must be displayed chronologically, what design change is needed?

### Exercise 7 — Map Equivalence

With **groupingBy(String::length, counting())**, two Maps have identical counts per length yet different entry iteration orders. Pick an appropriate comparison. If Map values were Lists with different element orders, could `Map.equals` declare the two results equivalent?

### Exercise 8 — UNORDERED and Encounter Order

Given ordered list ["A","B","C"], compare the contracts of **toList**, **toSet**, and **joining(",")**. Which collectors are allowed to ignore encounter order in result semantics?

### Exercise 9 — CONCURRENT

A collector has supplier ArrayList::new, accumulator List::add, combiner addAll. Can it be used with `parallelStream`? Can **Collector.Characteristics.CONCURRENT** be added safely? Why?

### Exercise 10 — groupingByConcurrent

Compare:

~~~java
Collectors.groupingBy(
    String::length,
    Collectors.counting()
)

Collectors.groupingByConcurrent(
    String::length,
    Collectors.counting()
)
~~~

With a pure mapper/classifier and stable data, by what criterion must count results match? When downstream switches to List, is element order inside each group still guaranteed like ordered `groupingBy`?

### Exercise 11 — IDENTITY_FINISH

A collector accumulates into **MutableStats(count,total)** and finishes by creating **ImmutableStats(count,total)**. May **IDENTITY_FINISH** be declared? If returning a List that is the accumulation container itself, when might this characteristic fit?

### Exercise 12 — Testing Laws by Partitioning

Write a collector collecting Strings into an order-preserving List. Use **collector.supplier()**, **accumulator()**, **combiner()** to test:

1. Merging a populated container with an empty container.
2. Collecting all of ["A","B","C","D"] into one container.
3. Collecting ["A","B"] and ["C","D"] separately and merging.
4. Comparing results with List.equals.

Why can invoking the combiner directly catch bugs missed by a `parallelStream` run on a tiny dataset?

### Exercise 13 — Floating Point and Error

Evaluate two expressions:

~~~java
double a = (1e16 + (-1e16)) + 1.0;
double b = 1e16 + ((-1e16) + 1.0);
~~~

Can the two values differ? For scientific statistics, how should comparisons and arithmetic policies be designed? For exact money, which numeric types do you prefer?

### Exercise 14 — Duplicate Keys in toMap

Given elements ["A:1", "A:2", "B:3"]. Collect a Map from the letter before the colon to the **sum** of right-hand values. Pick the right merge function. If replaced with **(left,right) -> left** and switched to a concurrent/unordered collector, what is no longer guaranteed?

### Exercise 15 — Supplier Not Creating Fresh Containers

A custom collector uses a global ArrayList and supplier **() -> sharedList**. Describe why this collector is broken even if **combiner** has `left.addAll(right)`. Redesign the supplier.

### Exercise 16 — Real-World Performance

One pipeline sums 100 integers. Another processes millions of records grouped by key with significant CPU work per element. Which is a better candidate for parallel? Name at least four costs or risks to measure.

### Exercise 17 — Side Effects and I/O

A custom collector sends an email inside the accumulator and returns a list of recipients. If one branch of `parallelStream` throws an exception, can you guarantee **no emails were sent**? Can you guarantee each email was sent once? Propose how to split computation and execution.

### Exercise 18 — Designing an Immutable Summary

Write a collector taking `Long` non-negative minor-unit currency amounts, accumulating `count` and `total`, and returning a `Summary` with final fields. Identify:

1. What are T and R; what is A?
2. Why is identity (0,0)?
3. Why does combiner add component-wise?
4. Why is IDENTITY_FINISH not declared?
5. Which bounds of `long` must be checked?

## 15. Suggested Answers and Reference Criteria

**Exercise 1.** Total is 20. Branch [2,4] yields 6, branch [6,8] yields 14, combiner sums to 20. Supplier creates sum 0; accumulator adds a number to local sum; combiner adds two sums. Do not assume the JVM uses the exact branch count shown.

**Exercise 2.** Supplier adds "START" to **each accumulation region**. When merging three branches, the prefix can appear three times, corrupting the result. The right identity for string concatenation is the empty string; to add a prefix once, do it in the finisher or after collection finishes. If a prefix belongs to source data, model it intentionally rather than baking it into every accumulator.

**Exercise 3.** Both groupings preserve order and produce ["a","b","c","d"]. Reordering to C ++ A ++ B gives ["d","a","b","c"], not equal under List.equals. Associativity permits **regrouping**, not **reordering**.

**Exercise 4.** Sequential gives 10. If left accumulates 1+2 = 3 and right 3+4 = 7, combiner yields 3-7 = -4. Collector is wrong because combiner is incompatible with addition; actual output is not guaranteed from one assumed split.

**Exercise 5.** Accumulator shifts digits by **10 × current + digit**, while combiner merely adds two values. For [1,2] and [3], branch results are 12 and 3, summing to 15 instead of 123. To merge properly, also store **segment length** and compute **left.value × 10^(right.length) + right.value**, handling overflow if using finite integer types. This illustrates the accumulator–combiner compatibility law.

**Exercise 6.** You cannot conclude a bug if both contain the exact same elements under **Set.equals**. However, do not use an unordered Set for chronological display expecting iteration order. Use an ordered/sorted List with a business comparator, or sort the Set into a list before display.

**Exercise 7.** For Map<Integer,Long>, comparing with **Map.equals** by keys and counts is appropriate. If values are Lists with differing element orders, **Map.equals can be false** because List.equals checks positions; to treat them as order-independent, define an appropriate domain comparison such as per-group multisets, rather than assuming Map.equals ignores List order.

**Exercise 8.** With an ordered List source and `toList`, results preserve encounter order. `joining(",")` joins in that order. `toSet` represents an element set, so iteration order is outside the contract. UNORDERED can fit `toSet`, yet is unsuitable when business rules require ordered concatenation.

**Exercise 9.** Yes, a collector using separate containers and a valid combiner works with `parallelStream`. Never mark CONCURRENT for `List::add` on a plain ArrayList, because it is unsafe if multiple threads mutate the same container.

**Exercise 10.** With **counting**, both groupings compute the exact same key → count mapping when the classifier is pure and data stable. When downstream values are Lists, `groupingByConcurrent` is **UNORDERED** and does not promise element order inside groups like ordered `groupingBy`.

**Exercise 11.** Cannot declare IDENTITY_FINISH when converting **MutableStats** to **ImmutableStats**. IDENTITY_FINISH fits when the accumulation container is returned **directly** as the result, such as a List created by supplier and populated by accumulator; that characteristic **does not** claim the List is unmodifiable.

**Exercise 12.** You can write:

~~~java
Collector<String, List<String>, List<String>> collector =
    Collector.of(
        () -> new ArrayList<String>(),
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );

List<String> a = collector.supplier().get();
List<String> b = collector.supplier().get();

collector.accumulator().accept(a, "A");
collector.accumulator().accept(a, "B");
collector.accumulator().accept(b, "C");
collector.accumulator().accept(b, "D");

List<String> combined = collector.combiner().apply(a, b);
// combined = [A, B, C, D]
~~~

A fresh empty container must leave contents unchanged when merged. **Directly invoking the combiner** makes paths that might stay hidden in sequential or small parallel runs actively testable.

**Exercise 13.** `a` equals 1.0; `b` can equal 0.0 under double rounding in the example. With floating point, define acceptable tolerance and numerical stability; for exact monetary amounts, use **`long` in minor units when overflow is prevented**, or BigDecimal with an appropriate precision/rounding policy.

**Exercise 14.** Example:

~~~java
import java.util.Arrays;
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Integer> totals = Arrays.asList(
    "A:1", "A:2", "B:3"
).parallelStream().collect(
    Collectors.toMap(
        item -> item.substring(0, 1),
        item -> Integer.parseInt(item.substring(2)),
        Integer::sum
    )
);

System.out.println(totals.get("A")); // 3
System.out.println(totals.get("B")); // 3
~~~

Picking "left value" is non-commutative; in unordered/concurrent contexts, results depend on how the runtime combines, not matching "pick earliest by time" without timestamps and an explicit tie-breaker.

**Exercise 15.** Supplier must create a **fresh appropriate accumulation container**. Returning `sharedList` lets working regions share one reference, merging a list with itself, duplicating data or causing races. Use **`ArrayList::new`** or **`() -> new ArrayList<>()`** in an appropriate generic context.

**Exercise 16.** Large, CPU-intensive, easily splittable pipelines are stronger candidates for parallel; 100 integers is usually too small. Measure task splitting, allocation/GC, combiner/merge, contention, encounter-order preservation, interference with other tasks, and result quality. Never assume `groupingByConcurrent` always wins.

**Exercise 17.** You cannot guarantee no emails were sent or that every email was sent exactly once based solely on a collector. Side effects already executed before failure cannot be undone. **Generate the delivery plan/recipient list** using pure functions and collectors, then execute I/O in a separate layer with retry, deduplication, idempotency, timeout, and logging rules.

**Exercise 18.** T = Long, A = mutable accumulation type holding count/total, R = immutable Summary type. Identity (0,0) neutralizes addition. Combiner adds count and total from two independent regions. No IDENTITY_FINISH because A must be converted to R. Validate non-negative inputs, handle `long` overflow, and satisfy financial/business requirements.

## 16. Summary and Rules to Remember

| Rule | Practical question |
| --- | --- |
| **Identity** | Does an empty container act as an identity element when merged? |
| **Associativity** | Does changing merge grouping alter the result? |
| **Accumulator–combiner compatibility** | Does splitting the source and merging match sequential accumulation? |
| **Equivalence** | Are you comparing properly by List, Set, Map, arithmetic, or domain rules? |
| **Ordering** | Is encounter order part of the result? |
| **Concurrent safety** | Can multiple threads safely update one A concurrently? |
| **Identity finish** | Is converting A to R genuinely unnecessary? |
| **Non-interference / statelessness** | Do callbacks avoid mutating the source or relying on external mutable state? |
| **Failure / side effects** | Are you expecting `collect` to guarantee rollback or exactly-once effects? |
| **Performance** | Does parallel actually help after measurement? |

### Short Takeaways

- **Parallel collection** may split the source, create multiple accumulation regions, and invoke **combiner**. The runtime promises no fixed partitioning scheme.
- A **valid Collector** requires supplier to provide identity, accumulator compatible with combiner, and an associative merge under the published result equivalence. **Associativity of the combiner alone is not enough**.
- **Equivalence** depends on result type. Ordered Lists require matching order; Sets compare elements; Maps compare mappings; floating-point needs appropriate tolerance policies.
- **CONCURRENT** lets multiple threads update one shared accumulator when collection context permits, whereas non-CONCURRENT collectors still work in parallel via **independent accumulation regions**.
- **UNORDERED** means encounter order does not matter for the result; **IDENTITY_FINISH** means A can be used directly as R. Never add characteristics to "speed up" unless genuinely true.
- **Mutable reduction** is allowed inside a collector under container-ownership contracts. It is not a license to mutate global ArrayLists, counters, or trigger arbitrary I/O side effects inside callbacks.
- **Algebraic laws** evaluate parallelizability; **testing and benchmarking** catch real bugs and measure costs, yet cannot replace the laws.

When deciding whether a Collector can move from **`stream()`** to **`parallelStream()`**, do not merely ask "did this trial produce the same output?". Ask more precisely: **"Can I split the data in any valid way, accumulate each part, combine the parts per contract, and still get a semantically equivalent result?"**. The answer to that question is the foundation of correct and safe collection in the Java Stream API.
