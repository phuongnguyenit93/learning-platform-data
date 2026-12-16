# Data Ordering and Trade-Offs in Parallel Processing

When converting sequential processing into parallel processing, many developers simply add `.parallel()` and expect the application to run faster while still doing everything **in the exact same order**. Yet "order" is not a single concept: **input** element order, task **execution** order, callback **side-effect** order, and **observable output** order can differ greatly.

~~~java
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3, 4);

List<Integer> squares = numbers.parallelStream()
    .map(n -> n * n)
    .toList();

System.out.println(squares); // [1, 4, 9, 16]

numbers.parallelStream().forEach(System.out::println);
// May print 3, 2, 4, 1 or another order.
~~~

**Why is there no contradiction?** `List` has an **encounter order** and `Stream.toList()` preserves that order in its result. Conversely, `forEach` on a parallel stream **makes no promise about action execution order**. The two statements specify **two different contracts**.

This lesson belongs to the **Concurrency and Parallelism** chapter of the **FUNCTIONAL_PROGRAMMING** module. It applies principles of pure functions, immutable data, higher-order functions, composition, associative combination laws, lazy evaluation, and side-effect management to reason about when parallelization is safe, when ordering must be preserved, and when maintaining order is not worth the cost.

After this lesson, you will:

- Distinguish **concurrency** from **parallelism**, and distinguish *encounter order*, *execution order*, *result order*, and *side-effect order*.
- Explain why `parallelStream().map(...).toList()` preserves order even when `map` runs across multiple threads.
- Choose correctly among `forEach`, `forEachOrdered`, `findFirst`, `findAny`, `limit`, `skip`, `takeWhile`, `distinct`, `sorted`, and `unordered`.
- Understand how **data sources**, `Spliterator`, **collectors**, associativity, and task splitting impact results.
- Avoid shared mutable state, callbacks performing I/O, clock dependencies, and unsafe parallel operations.
- Weigh CPU, memory, synchronization, latency, reproducibility, and Amdahl's Law limits.
- Design a report using **order-independent parallel aggregation** with **explicitly sorted output**, then test sequential and parallel execution.

Examples primarily use **Java 17**. Standalone snippets are noted; short snippets assume surrounding variables/imports are declared in context. Running programs is not required while reading this document.

## 1. Concurrency Does Not Mean Parallelism

Two foundational terms:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Concurrency** | Multiple tasks with overlapping lifetimes, potentially interleaved | One CPU thread switching among multiple I/O tasks |
| **Parallelism** | Multiple tasks executed **at the same real-time instant** on different resources | Two cores processing two halves of an array simultaneously |

A system can be concurrent without multiple computations running at the same instant if only one core exists; it can also use multiple cores in parallel without handling multiple network requests.

~~~text
Concurrency on one worker (interleaved model):
Time -->  A A B B A A B B

Parallelism on two workers:
Worker 1 -->  A A A A
Worker 2 -->  B B B B
~~~

This is merely a **conceptual diagram**. Real threads experience preemption, scheduling, contention, and context-switching overhead; the Java Stream API promises no specific worker count.

### 1.1. CPU-Bound vs. I/O-Bound

- **CPU-bound:** image transformation, numeric computation, in-memory data processing. Splitting across cores can help if each chunk is sizable and independent.
- **I/O-bound:** database queries, network reads, waiting on responses. Multiple tasks can overlap waiting time, yet `parallelStream()` is not automatically the right I/O orchestration tool.

Evaluating parallelization must rely on **the nature of the work**, not simply the number of elements in a list.

## 2. Four Kinds of Order to Separate

Consider the source `List.of("A", "B", "C", "D")`.

| Name | Question | What Can Be Guaranteed |
| --- | --- | --- |
| **Encounter order** | Which element does the source/pipeline consider ahead of another? | `List.stream()` has order `A,B,C,D` |
| **Execution order** | Which element does a worker actually process first? | Parallel execution may run `C` before `A` |
| **Result order** | What order does the final value have? | `toList()` on an ordered stream returns encounter order |
| **Side-effect order** | In what order are logs/console/database updated? | `parallel().forEach(...)` guarantees no order |

~~~text
Encounter order:  A --- B --- C --- D

Worker X:        C ------- D
Worker Y:        A -- B

Result toList(): A --- B --- C --- D
Print forEach(): C --- A --- B --- D  (one possible schedule)
~~~

Remember: **output can still be ordered even when tasks compute elements out of order**. Conversely, callbacks being invoked in order does not mean the entire pipeline used only one thread.

### 2.1. Do Not Confuse "Completion Order" With "Source Order"

If one element takes 100 ms and another takes 1 ms, the worker handling the later element may finish earlier. The framework can **buffer and merge** results to return the required order.

~~~text
Input:      x1        x2        x3
Duration:  100 ms     1 ms      20 ms
Complete:        x2   x3              x1
Output:    [f(x1), f(x2), f(x3)]  if the terminal operation preserves order
~~~

Preserving output order can require extra **buffering** or **waiting for slower branches**, adding cost compared to problems accepting results in any order.

## 3. Where Does Encounter Order Come From?

Not every Stream source has a well-defined encounter order.

| Source or Operation | Ordering Characteristic |
| --- | --- |
| `ArrayList.stream()` / `List.parallelStream()` | Has encounter order by list position |
| `List.of(...)` | Has encounter order by element order |
| `IntStream.range(a,b)` | Increasing order from `a` to `b-1` |
| `LinkedHashSet.stream()` | Ordered per `LinkedHashSet` iteration policy |
| `TreeSet.stream()` | Ordered per comparator/natural ordering |
| `HashSet.stream()` | No encounter-order guarantee |
| `HashMap.entrySet().stream()` | Promises no specific traversal order |
| `Stream.generate(...)` | Source with no guaranteed encounter order |
| `.unordered()` | **Drops the encounter-order constraint** on the pipeline if present |
| `.sorted(comparator)` | Establishes comparator order, even from an unordered source |

**No guaranteed order does not mean random.** A `HashSet` might repeat the same iteration order in tests, yet the API makes no stability promise across runs, sizes, Java versions, or structural modifications.

### 3.1. Collection Order Is Not Real-Time Business Order

`LinkedHashMap` generally iterates in insertion order (or access order when configured), which does not automatically mean **business timestamp order**. `TreeSet` relies on a comparator, not object creation time.

If a report requires chronological transaction order, store a **defined timestamp/sequence** and sort by that field rather than inferring from incidental `Map` iteration order.

### 3.2. `unordered()` Is Not a Shuffle Function

~~~java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4);

List<Integer> result = source.parallelStream()
    .unordered()
    .toList();
~~~

Do not conclude `result` **must** be reversed or randomized. `.unordered()` simply **removes the requirement to maintain encounter order**, giving downstream operations more execution freedom. Observed output may still be `[1,2,3,4]` on a given run.

### 3.3. `sorted` Can Re-Establish Result Order

~~~java
List<Integer> sorted = source.parallelStream()
    .unordered()
    .sorted()
    .toList();

System.out.println(sorted); // [1, 2, 3, 4]
~~~

After `sorted()`, the output follows comparator/natural order, **not the original encounter order**. If the comparator returns 0 for two elements, their relative order can depend on whether the input is ordered/unordered and `sorted`'s stability contract.

## 4. Ordered Parallel Map: Distributed Computation, Ordered Output

Practical example:

~~~java
import java.util.List;

record Item(int id, int quantity) {}
record Processed(int id, int doubledQuantity) {}

List<Item> items = List.of(
    new Item(10, 3),
    new Item(11, 4),
    new Item(12, 5)
);

List<Processed> processed = items.parallelStream()
    .map(item -> new Processed(
        item.id(), Math.multiplyExact(item.quantity(), 2)
    ))
    .toList();

System.out.println(processed);
// [Processed[id=10, doubledQuantity=6],
//  Processed[id=11, doubledQuantity=8],
//  Processed[id=12, doubledQuantity=10]]
~~~

Two distinct properties:

1. Each `map` takes **one `Item`**, creates a new `Processed`, and does not mutate the input.
2. The source is an ordered `List`; `toList()` returns results in that order, even though `map` calls **may** run in parallel on varying schedules.

This is a relatively easy case to reason about thanks to **pure transformations** and **stable input data**.

### 4.1. An Ordered Pipeline Does Not Require Sequential Execution of Every Step

The framework can split the source into segments, compute them, and merge segments in the right order. Do not infer from `toList()` returning proper positions that `map` on the first element necessarily ran before the second.

**Correctness is a result contract**, not a claim about every internal scheduling step.

### 4.2. When Output Order Does Not Matter

If the final calculation is a commutative aggregation, simply needs a set of elements, or builds a statistics map by key, ordering requirements can be dropped at an appropriate point. This can enable more flexible parallel execution, though it **does not guarantee speedup**. Details still depend on stateful operations, collectors, and data structures.

## 5. `forEach` and `forEachOrdered`: Same Action, Different Contracts

An ordered source:

~~~java
import java.util.stream.IntStream;

IntStream.rangeClosed(1, 5)
    .parallel()
    .forEach(System.out::println);
// Can print in any execution order.
~~~

If callbacks must execute in **encounter order**:

~~~java
IntStream.rangeClosed(1, 5)
    .parallel()
    .forEachOrdered(System.out::println);
// Prints lines in order 1, 2, 3, 4, 5.
~~~

In an ordered stream, `forEachOrdered` guarantees **actions** execute in encounter order. Java also establishes a *happens-before* relationship between executing the action for an earlier element and the next in encounter order. However:

- A **single worker thread** is not promised by the API for all actions.
- Preceding `map`/`filter` steps **can still run out of order** across multiple threads.
- Enforcing side-effect order can increase **waiting/synchronization**, reducing parallel benefits.

### 5.1. `forEachOrdered` Does Not Make Arbitrary Callbacks Safe

~~~java
List<Integer> source = List.of(1, 2, 3, 4);

source.parallelStream()
    .map(n -> {
        // Still an intermediate operation that may run in parallel.
        return n * n;
    })
    .forEachOrdered(System.out::println);
~~~

If `map` above mutates a shared `HashMap`, `forEachOrdered` at the end **does not protect side effects inside `map`**. It only governs action order of the terminal operation itself.

### 5.2. For Critical Side Effects, Prefer Explicit Boundaries

Instead of sending emails directly inside a parallel pipeline:

~~~java
// Not recommended for work needing guaranteed order, retry, or exactly-once:
// messages.parallelStream().forEach(mailService::send);
~~~

compute a **list of commands/transactions** as data, sort per policy if needed, and have a dedicated I/O orchestration layer handle ordering, retries, idempotency, and per-command errors. `forEachOrdered` **does not provide transactions or exactly-once delivery**.

## 6. `findFirst` and `findAny`: Does "First" Mean Exact Position?

In an ordered stream, `findFirst()` honors the **first element in encounter order**:

~~~java
import java.util.List;
import java.util.Optional;

List<Integer> numbers = List.of(5, 3, 9, 1);

Optional<Integer> firstOdd = numbers.parallelStream()
    .filter(n -> n % 2 == 1)
    .findFirst();

System.out.println(firstOdd.orElseThrow()); // 5
~~~

With `findAny()`, Java permits picking **any matching element**, not necessarily the first:

~~~java
Optional<Integer> anyOdd = numbers.parallelStream()
    .filter(n -> n % 2 == 1)
    .findAny();
// May be 5, 3, 9, or 1.
~~~

| Method | Primary Contract |
| --- | --- |
| `findFirst()` | Returns the first element in encounter order if the stream has encounter order |
| `findAny()` | Returns any matching element; allows nondeterministic optimization in parallel |
| `unordered().findFirst()` | No longer bound to "first" from the source once order is dropped |

**Never** assume `findAny` on a sequential stream always returns the first element, even if that often happens experimentally. The contract only requires **a matching value**.

### 6.1. When to Choose `findAny`?

When you only need to **confirm an element matches** or retrieve **any matching object**, without needing the first record. If you only need existence, `anyMatch` states intent even more clearly:

~~~java
boolean hasNegative = List.of(4, -1, 7).parallelStream()
    .anyMatch(n -> n < 0); // true
~~~

If business logic requires the **earliest transaction by timestamp**, "first" must tie to a **defined business order**, possibly requiring sorting or `min` by `(timestamp, id)` rather than relying on incidental `HashSet` order.

## 7. `limit`, `skip`, and `unordered()`: Trading Semantics for Optimization

`limit(n)` and `skip(n)` depend strongly on encounter order when the source is ordered.

~~~java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> firstTen = IntStream.range(0, 100_000)
    .parallel()
    .limit(10)
    .boxed()
    .toList();

System.out.println(firstTen);
// [0,1,2,3,4,5,6,7,8,9]
~~~

To return the **exact first ten elements** of an ordered stream, the framework may have to coordinate segments even if later elements finish first. This can make `limit` and `skip` costly on certain ordered parallel pipelines.

~~~java
List<Integer> arbitraryTen = IntStream.range(0, 100_000)
    .parallel()
    .unordered()
    .limit(10)
    .boxed()
    .toList();
// Permitted to be any 10 elements from the source, not guaranteed [0..9].
~~~

**`unordered()` is only appropriate when requirements genuinely allow any ten elements.** If the UI needs "the first ten rows by creation date," calling `unordered()` can silently break product semantics even if benchmarks run faster.

### 7.1. `skip` Also Has Positional Overhead

~~~java
List<Integer> page = IntStream.range(0, 1000)
    .parallel()
    .skip(100)
    .limit(20)
    .boxed()
    .toList();
// Contains exactly elements 100..119 from the ordered source.
~~~

Parallelism does not mean "paginating with skip/limit will be faster." For large database datasets, use **source-level pagination**, business ordering, and proper cursor/keyset strategies instead of loading everything into memory and calling `.parallel().skip(...)`.

### 7.2. `unordered()` Does Not Help Every Pipeline

Removing order constraints only **opens optimization opportunities**. If the computation had no order-induced synchronization, or partitioning/merge overhead dominates, this change may yield zero speedup.

Benchmark before treating it as a sure optimization; re-read requirements to confirm arbitrary results are genuinely valid.

## 8. `takeWhile` and `dropWhile`: Prefixes of Ordered Streams

Java 9 added two intermediate operations:

- `takeWhile(predicate)`: retains the **longest contiguous prefix** where all elements satisfy the predicate in an **ordered stream**.
- `dropWhile(predicate)`: drops the **longest contiguous prefix** satisfying the predicate in an ordered stream, keeping the rest.

~~~java
import java.util.List;

List<Integer> values = List.of(2, 4, 6, 7, 8, 10);

List<Integer> taken = values.parallelStream()
    .takeWhile(n -> n % 2 == 0)
    .toList();
System.out.println(taken); // [2,4,6]

List<Integer> dropped = values.parallelStream()
    .dropWhile(n -> n % 2 == 0)
    .toList();
System.out.println(dropped); // [7,8,10]
~~~

**Do not confuse with `filter`:**

~~~java
List<Integer> allEven = values.stream()
    .filter(n -> n % 2 == 0)
    .toList();
System.out.println(allEven); // [2,4,6,8,10]
~~~

`takeWhile` does not keep picking 8 and 10 after encountering 7 because it processes a **prefix**, not "all matching elements."

### 8.1. When the Source Is Unordered

On an unordered stream, `takeWhile`/`dropWhile` are allowed **looser** behavior: they may take or drop **a subset** of matching elements per contract, with no source-prefix concept left. Thus, **never use `unordered()`** when event processing needs exact "all elements up to the first violation."

### 8.2. Performance in Parallel

The **longest prefix** constraint can require tracking element positions and coordinating branches. Parallel `takeWhile`/`dropWhile` on ordered sources can sometimes be slower than sequential; when order is unneeded, an unordered pipeline can optimize better but **changes semantics**.

## 9. `distinct`: Stabilizing the First Element or Taking Any Representative?

`distinct()` removes duplicates via `equals`/`hashCode` for object streams. On ordered streams, this operation is **stable**: if multiple elements are equal, it retains the one appearing **first in encounter order**.

~~~java
import java.util.List;

List<String> words = List.of("A", "B", "A", "C", "B");

List<String> unique = words.parallelStream()
    .distinct()
    .toList();

System.out.println(unique); // [A, B, C]
~~~

To preserve first occurrences in parallel, the framework may need **barriers, buffering, or coordination** across branches. Depending on data, `distinct` on an ordered parallel stream can be more expensive than on an unordered stream.

~~~java
List<String> anyOrder = words.parallelStream()
    .unordered()
    .distinct()
    .toList();
// Contents are A, B, C; output order is not guaranteed.
~~~

### 9.1. "First Representative" Can Be a Business Requirement

Suppose two records are considered equal by `id`, yet other fields represent **snapshots at different times**. Using `distinct()` with ID-only equality decides which record stays:

~~~text
Ordered input:
  (id=U1, name="Lan old")
  (id=U1, name="Lan new")

If equality is by id only:
  ordered distinct -> keeps the first snapshot.
~~~

This is only a **business diagram**, not default Java `record` behavior: a two-component `record` compares both fields. If you need "keep the newest record by time," write an **explicit representative-selection rule** (e.g., by `updatedAt` plus tie-breaker), rather than making the stream unordered and letting scheduling pick arbitrarily.

### 9.2. Hash Collisions and Correctness

`distinct()` does not treat **same hash as same value**: equality determines equivalent elements. However, types violating the `equals`/`hashCode` contract can break results. Running in parallel **cannot fix a broken key model**.

## 10. `sorted`: Order Defined by Comparator, Not Worker Progress

`sorted()` is a **stateful intermediate operation**; sorting generally requires observing many elements, buffering intermediate data, and coordinating across branches.

~~~java
import java.util.Comparator;
import java.util.List;

record Item(String code, int priority) {}

List<Item> items = List.of(
    new Item("B", 2),
    new Item("A", 1),
    new Item("C", 2)
);

List<Item> sorted = items.parallelStream()
    .sorted(
        Comparator.comparingInt(Item::priority)
            .thenComparing(Item::code)
    )
    .toList();

System.out.println(sorted);
// [Item[code=A, priority=1],
//  Item[code=B, priority=2],
//  Item[code=C, priority=2]]
~~~

Here the Comparator establishes a **total order across the examined keys**: lower priority first, then by code. An explicit tie-breaker avoids leaving distinct records that compare `0` dependent on sort stability or input encounter order.

### 10.1. Stability of sorted Depends on an Ordered Source

On an **ordered stream**, the Stream API's sort is **stable**: elements the comparator treats as equal preserve their relative encounter order. On an **unordered stream**, there is no corresponding stability guarantee.

~~~java
record Ticket(String id, int priority) {}

List<Ticket> tickets = List.of(
    new Ticket("T1", 2),
    new Ticket("T2", 2),
    new Ticket("T3", 1)
);

List<Ticket> byPriority = tickets.parallelStream()
    .sorted(Comparator.comparingInt(Ticket::priority))
    .toList();

System.out.println(byPriority);
// [Ticket[id=T3, priority=1],
//  Ticket[id=T1, priority=2],
//  Ticket[id=T2, priority=2]]
~~~

Tickets T1 and T2 share priority, so they preserve encounter order from the ordered `List` source. If data came from a `HashSet`, requiring "keep T1 before T2" **has no basis** without adding a tie-breaker.

### 10.2. Comparators Must Not Read Mutating State

~~~java
// Avoid:
// .sorted((a, b) -> Integer.compare(
//     externalMutableScores.get(a.id()),
//     externalMutableScores.get(b.id())
// ))
~~~

If the scoreboard changes during sorting, comparing the same pair can yield different results, violating sorting's consistency/transitivity assumptions. Safer approaches are taking an **immutable snapshot** of ranking keys before sorting, or preventing mutations during computation.

### 10.3. Maintaining Order Has a Cost

Sorting large sets requires memory allocation and cross-branch data exchange; simply calling `.parallel()` does not automatically run faster. When only the top 10 elements out of millions are needed, consider selecting top K via heaps and a valid combiner instead of a full sort, though implementation is trickier and still needs an accurate tie-breaker.

## 11. Collectors, `toList`, and Result Ordering

A well-designed `collect` can use **branch-local mutable containers**, then combine them into a single result per contract.

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> result = List.of("A", "B", "C", "D")
    .parallelStream()
    .map(String::toLowerCase)
    .collect(Collectors.toList());

System.out.println(result); // [a, b, c, d]
~~~

Here:

- `Collectors.toList()` **does not guarantee a specific implementation or mutability** of the returned List.
- On an ordered stream, elements are collected in encounter order.
- The framework can accumulate in separate containers per branch and **combine lawfully**, rather than having threads mutate a single `ArrayList`.

If a structurally unmodifiable `List` is needed, Java 16+ provides `Stream.toList()`:

~~~java
List<String> frozen = List.of("A", "B", "C", "D")
    .parallelStream()
    .map(String::toLowerCase)
    .toList();

// frozen.add("e"); // UnsupportedOperationException
~~~

An unmodifiable output **does not deep-freeze** child objects if elements have mutable state.

### 11.1. `toSet` Makes No Iteration-Order Guarantee

~~~java
import java.util.Set;

Set<String> unique = List.of("B", "A", "B", "C")
    .parallelStream()
    .collect(Collectors.toSet());
~~~

Do not write tests demanding iteration order `B,A,C` or `A,B,C`. If the result is truly a set, assert **contents by equality**, not an unpromised iteration order.

### 11.2. `toMap` and Duplicate Keys

~~~java
record Sale(String region, long cents) {}

List<Sale> sales = List.of(
    new Sale("HCM", 100),
    new Sale("HN", 200),
    new Sale("HCM", 300)
);

java.util.Map<String, Long> totals = sales.parallelStream()
    .collect(Collectors.toMap(
        Sale::region,
        Sale::cents,
        Long::sum
    ));

System.out.println(totals.get("HCM")); // 400
~~~

You must supply a **merge function** when keys can collide; the two-arg `toMap(keyMapper, valueMapper)` overload throws on duplicate keys.

**Warning:** `Long::sum` uses `long` arithmetic which can overflow; adding `parallel` provides no overflow checks. If totals must be exact for all valid values, design an explicit numeric domain such as `BigInteger`.

### 11.3. Map Iteration Order Does Not Reflect Source Order

`Collectors.groupingBy` and `toMap` by default promise no Map type with specific iteration order. Separate:

~~~text
Input element order
        ≠
Resulting Map key order
        ≠
Value order inside a grouped list
~~~

If the UI needs results sorted by region ascending, **sort the final entries/DTOs** or specify an appropriate map implementation/comparator where needed. Do not depend on incidental hash-table ordering.

## 12. `groupingBy` vs. `groupingByConcurrent`

Suppose we need to count logs by category:

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

record LogEvent(String category) {}

List<LogEvent> logs = List.of(
    new LogEvent("INFO"),
    new LogEvent("WARN"),
    new LogEvent("INFO")
);

Map<String, Long> grouped = logs.parallelStream()
    .collect(Collectors.groupingBy(
        LogEvent::category,
        Collectors.counting()
    ));

ConcurrentMap<String, Long> concurrent = logs.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        LogEvent::category,
        Collectors.counting()
    ));

System.out.println(grouped.get("INFO"));    // 2
System.out.println(concurrent.get("INFO")); // 2
~~~

| Collector | Main Characteristic | Ordering |
| --- | --- | --- |
| `groupingBy` | Standard grouping, can combine intermediate maps | Default Map type/iteration order not promised; downstream can preserve order when requested |
| `groupingByConcurrent` | **Concurrent, unordered** collector | Does not guarantee encounter order inside groups like standard ordered collectors |

`groupingByConcurrent` **can** be more efficient for some parallel workloads, yet is not always better: many elements contending on a few keys cause contention; with many keys, memory and hashing costs can grow large. Measure on real key counts and distributions.

### 12.1. ConcurrentMap Does Not Make Every Value Thread-Safe

~~~java
ConcurrentMap<String, List<LogEvent>> lists = logs.parallelStream()
    .collect(Collectors.groupingByConcurrent(LogEvent::category));
~~~

The Map is a `ConcurrentMap`, yet **the List values are not guaranteed safe for callers to mutate concurrently after collection**. The Collector mechanism can manage accumulation properly during reduction without granting permission to use values as external concurrent collections.

### 12.2. `toConcurrentMap` Does Not Guarantee Keeping the "First" Record

~~~java
ConcurrentMap<String, Long> sums = sales.parallelStream()
    .collect(Collectors.toConcurrentMap(
        Sale::region,
        Sale::cents,
        Long::sum
    ));
~~~

Summation is a good candidate when the combiner obeys laws and order is unneeded; however, do not use a merge like `(first, second) -> first` assuming "first" means the first record encountered in an ordered source. With an unordered concurrent collector, **merge order is not necessarily encounter order**.

If business logic needs the **highest-priority record**, write a comparison rule **independent of merge order** with an explicit tie-breaker rather than picking whichever value happens to accumulate first.

## 13. Parallel `reduce`: Associativity Is a Requirement, Not a Trick

A reduction using:

~~~java
import java.util.List;

int sum = List.of(1, 2, 3, 4).parallelStream()
    .reduce(0, Integer::sum);

System.out.println(sum); // 10
~~~

Foundational concepts:

~~~text
identity: e
combine:  op

identity law:
  op(e, a) = a
  op(a, e) = a

associativity:
  op(op(a,b),c) = op(a,op(b,c))
~~~

In algebra, a set with an associative operation and an identity element forms a **monoid**. Monoid thinking is especially useful for parallelism: split data, compute parts, and combine while preserving equivalent results under the operation.

### 13.1. Associativity Differs From Commutativity

- **Associative:** `(a op b) op c = a op (b op c)`.
- **Commutative:** `a op b = b op a`.

String concatenation is **associative** yet **non-commutative**:

~~~text
("A" + "B") + "C" = "A" + ("B" + "C") = "ABC"
"A" + "B" != "B" + "A"
~~~

Thus, a string-concatenating reduction can **merge in a tree** and stay right on an ordered stream as long as segment order is preserved. You must not **arbitrarily swap segments** just because concatenation is associative.

For mathematical integer sums, addition is both associative and commutative, so part order does not matter. However, when using finite numeric types, **overflow** and error-detection requirements must be considered.

### 13.2. Do Not Use Subtraction as an Arbitrary Combiner

~~~java
int value = List.of(10, 4, 2).parallelStream()
    .reduce(0, (a, b) -> a - b);
~~~

Subtraction is **non-associative**, and 0 is also not a **two-sided** identity for subtraction: `0 - 10 != 10`. Results depend on how partitions are split and merged, so the expression violates parallel reduction safety semantics.

If the problem is "10 minus the sum of subsequent values," express it separately:

~~~java
int initial = 10;
int subtract = List.of(4, 2).parallelStream()
    .reduce(0, Integer::sum);

int result = initial - subtract; // 4, when arithmetic domain fits
~~~

### 13.3. Do Not Use a Mutable Identity for `reduce`

~~~java
import java.util.ArrayList;

// Anti-pattern for parallel reduction:
List<Integer> wrong = List.of(1, 2, 3).parallelStream()
    .reduce(
        new ArrayList<Integer>(),
        (list, n) -> {
            list.add(n);
            return list;
        },
        (a, b) -> {
            a.addAll(b);
            return a;
        }
    );
~~~

The `reduce` identity object can be used across multiple branches; mutating it inside the accumulator breaks the laws and can cause races/duplicated data. Use instead:

~~~java
List<Integer> correct = List.of(1, 2, 3).parallelStream()
    .collect(Collectors.toList());
~~~

`collect` is designed for **mutable reductions with framework-managed containers**, unlike `reduce` using a shared mutable identity.

## 14. Arithmetic Precision and Reproducibility

In ideal real arithmetic, addition is associative. In machine `double`, **rounding** causes:

~~~java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
~~~

Because `b+c` rounds to `-1.0e16`, adding `a` yields 0.0. Addition grouping therefore changes the result. Parallel reduction can group differently depending on branching and algorithms; **never promise bitwise-identical results** across runs when reducing with standard floating-point summation.

### 14.1. `DoubleStream.sum()` Has Its Own Strategy

The JDK may apply compensated summation to improve accuracy in `DoubleStream.sum()`/`Collectors.summingDouble`, yet results still obey machine floating-point rules and can depend on summation order. Do not use a simple floating-point calculation to **prove absolute reproducibility** of a parallel pipeline.

When monetary totals are needed:

- Use **the smallest integer currency unit** when currency rules are clear and check overflow.
- Use `BigInteger` if integer sums can exceed `long`.
- Use `BigDecimal` for decimals with defined scale and rounding policy, and **do not round arbitrarily in each branch** if exact associative calculation is required.

### 14.2. `Math.addExact` and Step-by-Step Associativity

`Math.addExact` detects overflow. With datasets containing both positive and negative numbers:

~~~text
Long.MAX_VALUE + 1 + (-1)
~~~

one grouping can **throw overflow at an intermediate step**, whereas another can reduce `1 + (-1)` to 0 before adding `Long.MAX_VALUE` without throwing. Thus, `long` addition with *throw-on-overflow* is a **partial operation** that is not fully associative across all sequences if intermediate sums may go out of range.

For **non-negative** data, if the final sum fits in `long`, every non-negative partial sum also fits. When arbitrary positive/negative values and exact results are required, `BigInteger` avoids grouping-dependent overflow differences.

### 14.3. Order Reproducibility Is a Separate Property

**Deterministic order** does not guarantee **deterministic numerical results**. Conversely, a `BigInteger` sum can yield the exact same value regardless of summation order, even if map key iteration order is not promised.

Specify **what needs to be reproducible**:

~~~text
Output row order?     -> sorted key + tie-breaker
Output element set?   -> equality/set contract
Arithmetic total?     -> numeric type + associative operation
Side effects?         -> I/O protocol + transaction/idempotency
Execution schedule?   -> typically uncontrolled by the Stream API
~~~

## 15. Shared Mutable State Breaks Computation Independence

This is a classic anti-pattern:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> source = java.util.stream.IntStream
    .range(0, 100_000)
    .boxed()
    .toList();

List<Integer> shared = new ArrayList<>();
source.parallelStream().forEach(shared::add); // UNSAFE
~~~

`ArrayList` has no multi-threaded concurrent write contract. Results can **lose elements**, report wrong `size`, throw access errors, or leave inconsistent internal state. Insertion order is also unguaranteed.

### 15.1. Synchronization Solves Races, Not Semantics

~~~java
List<Integer> synchronizedList =
    java.util.Collections.synchronizedList(new ArrayList<>());

source.parallelStream().forEach(synchronizedList::add);
~~~

The wrapper synchronizes each `add` operation, yet:

- Multiple threads contend on **one shared container**.
- `add` order depends on scheduling, not encounter order.
- The computation has an **external side effect outside the pipeline**.
- Performance may suffer due to locking and contention.

Replace with:

~~~java
List<Integer> snapshot = source.parallelStream()
    .map(n -> Math.multiplyExact(n, 2))
    .toList();
~~~

The framework handles accumulation; the caller receives a **new result** in the source's encounter order. The `map` step is pure and mutates no external variables.

### 15.2. `AtomicInteger` Does Not Make a Pipeline Pure

~~~java
java.util.concurrent.atomic.AtomicInteger counter =
    new java.util.concurrent.atomic.AtomicInteger();

source.parallelStream().forEach(x -> counter.incrementAndGet());
~~~

The counter uses atomic increments, avoiding lost updates on the counter itself, yet processing still relies on **shared mutable state** and creates contention. If you only want to count, use:

~~~java
long count = source.parallelStream().count();
~~~

If operational metrics are needed in a live system, an atomic counter can make sense; keep it at the monitoring boundary rather than making it a hidden dependency of a business transformation function.

### 15.3. `ThreadLocal` Does Not Replace Collector Laws Either

`ThreadLocal` attaches state to a thread, not to a **logical task**. Fork-join workers can serve multiple computations and be reused; data lifecycle, cleanup, merging, and exception handling still must be designed.

When pure computation over input datasets is the goal, a **collector with valid supplier/accumulator/combiner** is usually cleaner than an unruly set of `ThreadLocal` variables.

## 16. Side Effects, Lazy Evaluation, and Short-Circuiting

Intermediate Stream operations like `map`, `filter`, and `peek` are **lazy**: actions can be deferred until the terminal operation. With short-circuiting terminals like `anyMatch`, `findAny`, `findFirst`, and `limit`, do not expect every element to pass through every callback.

~~~java
List<Integer> numbers = List.of(1, 2, 3, 4, 5);

boolean found = numbers.parallelStream()
    .filter(n -> n > 0)
    .anyMatch(n -> n == 3);

System.out.println(found); // true
~~~

You cannot rely on this expression to claim the predicate ran **exactly once for every element**. Once the outcome is decided, the framework can stop or skip remaining work; in parallel, other tasks may already be running concurrently before the stop is observed.

### 16.1. `peek` Is Not an Audit Mechanism

~~~java
long count = numbers.stream()
    .peek(n -> System.out.println("processed " + n))
    .count();
~~~

With a sized `List` source, an implementation can determine `count()` **without traversing each element**, so `peek`'s callback may **not run at all**. Even when `peek` runs, callbacks in parallel carry no general execution-order guarantee.

**Never place email sending, payments, or mandatory audit logging** inside `peek`, `map`, or `filter` expecting exactly-once execution.

### 16.2. Hard to Roll Back Side Effects When One Branch Fails

~~~text
Worker 1: wrote to DB for item A
Worker 2: wrote to DB for item B
Worker 3: encountered exception at C

Terminal outcome: exception
DB writes for A/B: NOT automatically rolled back
~~~

To guarantee transactions, coordinate I/O in a layer with transaction/retry/idempotency contracts. A Parallel Stream is not a transaction manager.

### 16.3. Non-Interference: Do Not Mutate the Source During Traversal

~~~java
List<Integer> mutableSource = new ArrayList<>(
    List.of(1, 2, 3, 4)
);

// Anti-pattern:
// mutableSource.parallelStream().map(n -> {
//     mutableSource.add(n * 10);
//     return n;
// }).toList();
~~~

Stream callbacks must not interfere with the source during traversal unless the source has a specific concurrency policy. This rule applies regardless of sequential or parallel mode: **source mutation can corrupt traversal or make it inconsistent**.

## 17. Source Structure, `Spliterator`, and Branch Splittability

A Parallel Stream needs to **split its data source** into independently processable parts. In Java, `Spliterator` provides an interface to traverse and split elements:

~~~text
                   Source
                     |
                trySplit()
                 /       \
             Part A     Part B
             /   \       /   \
           A1    A2    B1    B2
             \   /       \   /
             combine -> final result
~~~

This is a tree visualization, **not** a promise about branch count, branch size, executing threads, or scheduling order.

### 17.1. Spliterator Characteristics

| Characteristic | Processing Implication |
| --- | --- |
| `ORDERED` | Source has encounter order, affecting `findFirst`, `limit`, `toList`, `forEachOrdered` |
| `SIZED` | Remaining element count is accurately known at appropriate times |
| `SUBSIZED` | Split-off spliterators also have exact sizes |
| `SORTED` | Elements follow comparator/natural order |
| `DISTINCT` | Elements are unique under specified equality |
| `IMMUTABLE` | Source is structurally immutable per spliterator contract |
| `CONCURRENT` | Source supports concurrent updates per its contract |

These characteristics have **specific API definitions**; do not stick flags on a custom spliterator just for speed when the source does not actually satisfy them.

### 17.2. Why Does `IntStream.range` Split Better Than Many Other Sources?

~~~java
long count = java.util.stream.IntStream.range(0, 10_000_000)
    .parallel()
    .filter(n -> n % 2 == 0)
    .count();

System.out.println(count); // 5_000_000
~~~

A bounded numeric range splits easily into **index sub-ranges**. A file source with variable-length records or an I/O-bound stream can be hard to split evenly even with the same total element count.

### 17.3. Load Balancing Is Not Free

If one branch gets all the heavy elements, remaining workers sit idle while it finishes. Fork-join/work stealing can redistribute work in some scenarios, yet still incurs scheduling and communication overhead.

An algorithm with **fairly uniform per-element CPU cost**, no shared state, and a well-splittable source typically leverages parallelism better than one with a long sequential step or heavily skewed data.

## 18. ForkJoinPool and Resource Contention

Typical Java parallel streams use **ForkJoinPool.commonPool** to execute parallel work. This resource is **shared with other tasks** in the same JVM, so you cannot simply check core count and assume a single parallel stream owns all cores exclusively.

~~~text
Application:
  Request A ----\
  Batch B -------+--> ForkJoinPool/commonPool tasks
  Report C -----/

Concurrent capacity depends on available workers,
workload volume, resource limits, and execution policies.
~~~

### 18.1. Do Not Put Large-Scale Blocking I/O Into `parallelStream` by Default

~~~java
// Design illustration requiring caution:
// ids.parallelStream()
//    .map(id -> remoteClient.fetch(id)) // network blocking
//    .toList();
~~~

When many workers block on network calls, other CPU tasks in the pool can suffer. Connection counts, rate limits, timeouts, retries, backpressure, and cancellation need dedicated management.

For independent I/O tasks, a configured `ExecutorService` with an **explicit concurrency limit**, `CompletableFuture` with a dedicated executor, or an appropriately managed async API is usually easier to control. On Java 17, do not assume virtual-thread APIs standardized in newer Java releases are present.

### 18.2. Parallel Streams Are Not a General Batch Scheduler

Do not use them as an "unbounded arbitrary job runner" for payments, sending emails, or transactional mutations. Streams fit **data transformations/aggregations**, whereas worker queues/job schedulers own retries, monitoring, load limits, and lifecycles.

### 18.3. Do Not Tweak JVM-Wide Pool Settings Just to Fix One Pipeline

Changing common pool configuration or worker counts can affect the entire application. In production, evaluate **overall workload, stream usage, container environment, and latency targets**, not a single isolated benchmark.

## 19. Time Trade-Offs: Amdahl's Law

Suppose a program takes time `T` sequentially. Fraction **p** can be ideally parallelized, while the remaining **1 − p** stays sequential. With **N** compute workers, Amdahl's ideal upper bound on speedup is:

\[
S(N) = \frac{1}{(1-p) + \frac{p}{N}}.
\]

This is an **idealized model**, ignoring overhead from splitting, merging, synchronization, allocation, and memory contention.

For example, with **90%** parallelizable time and **8 workers**:

\[
S(8) = \frac{1}{0.1 + 0.9/8}
     \approx 4.71.
\]

Even under ideal conditions, you cannot claim an 8x speedup. The 10% sequential part is a substantial limit.

### 19.1. Ideal Speedup Table for p = 0.9

| Workers N | Ideal Max Speedup | Notes |
| --- | ---: | --- |
| 1 | 1.00x | Sequential baseline |
| 2 | 1.82x | Clear gain, yet under double |
| 4 | 3.08x | Already limited by sequential part |
| 8 | 4.71x | Adding 4 workers adds ~1.63x over N=4 |
| 16 | 6.40x | Diminishing marginal returns |
| Approaching infinity | Approaches 10.00x | Capped by the 10% sequential fraction |

These numbers are **bounds from Amdahl's model**, not Java benchmarks. In reality, `T_parallel` includes **task creation, splitting, combining, waiting, and memory traffic** and can sometimes exceed `T_sequential`.

### 19.2. Practical Cost Model

~~~text
T_parallel =
    T_split
  + T_parallel_work
  + T_coordination
  + T_combine
  + T_memory
  + T_other
~~~

This model prompts useful questions:

- Is `T_parallel_work` large enough to offset overhead?
- Are there order barriers at `limit`, `distinct`, or `sorted`?
- Does the combiner have to merge huge maps?
- Are workers hitting the same cache lines or shared structures?
- Is the source split evenly?
- Do GC and intermediate container allocations spike?

Parallelization **changes the cost structure**, rather than simply dividing total time by core count.

## 20. Trading Off Order, Correctness, and Performance

To decide whether to keep order, separate **business requirements** from **engineering habits**.

| Requirement | Where Order Must Be Preserved | Design Approach |
| --- | --- | --- |
| Emit result list in input order | Result `List` | Ordered source + `map`/`toList` |
| Print logs in input order | Terminal action | `forEachOrdered` if truly needed, accepting cost |
| Find first matching record by input | Short-circuit result | `findFirst` on ordered source |
| Find any matching record | No position requirement | `findAny` or `anyMatch` |
| Sum money by key | Addition order should not matter in domain | Exact/associative sum, group then sort output if needed |
| Collect set of unique IDs | Order has no meaning | Set/`distinct` with `unordered` when acceptable |
| Take earliest N records by timestamp | **Business** order | Sort/min/top K by timestamp + tie-breaker |
| Send emails in order with guaranteed retries | I/O effect sequence | Separate from parallel stream into an orchestration workflow |
| Report must be identically reproducible | Both data and serialization order | Stable input, numeric types, comparator, output canonicalization |

### 20.1. Sort Results at the End Instead of Enforcing Order Everywhere

Suppose grouping needs no order, yet the UI must display groups by name. A semantically clean design:

~~~text
Input events
    |
    v
side-effect-free filter/map
    |
    v
parallel aggregation by key
    |
    v
Map<K, Total>   (no iteration-order promise)
    |
    v
entrySet().stream().sorted(by key)
    |
    v
List<Row>  (explicitly defined display order)
~~~

There is no need to force **completion order for every addition** when totals rely on an exact associative operation. At the end of the pipeline, **define output order** with a meaningful key comparator.

### 20.2. Sorting at the End Is Not Always Cheaper

If a large stream already needs sorting for another requirement or business logic genuinely depends on "first occurrence," processing unordered and sorting afterward can lose information. Distinguish **order-free aggregation** from **source-order element selection**.

### 20.3. Choose the Required Level of Reproducibility

A regional total report only needs **equal BigInteger totals** and sorted region names. An audit system may require **original event order, event IDs, and timestamps**. Asking "is the result deterministic?" leads to different contracts depending on context.

## 21. Benchmarking: Measure Differences, Not Gut Feelings

A trustworthy benchmark must isolate at least:

1. **JVM warmup and JIT compilation:** initial runs suffer class-loading/JIT costs.
2. **Input volume:** dozens, thousands, or millions of elements have different break-even points.
3. **Data distribution:** many grouping keys or few? Do elements have equal CPU cost?
4. **Core count and background load:** is the machine running other services? Is the JVM CPU-capped in a container?
5. **GC and allocation:** does parallel create extra containers/buffers?
6. **Operation type:** CPU-bound, I/O-bound, stateful, or pure map?
7. **Ordering and collectors:** are there `distinct`, `limit`, `findFirst`, or `sorted` barriers?
8. **Correctness:** compare speeds only when **both approaches produce semantically equivalent results**.

### 21.1. Why Not Just Use One `System.nanoTime()` Measurement?

~~~java
// Preliminary check illustration, NOT a proper benchmark.
long start = System.nanoTime();
long value = java.util.stream.IntStream.range(0, 1_000_000)
    .parallel()
    .mapToLong(n -> (long) n * n)
    .sum();
long elapsed = System.nanoTime() - start;

System.out.println(value);
System.out.println(elapsed);
~~~

A single measurement is noisy due to JIT, system load, CPU scaling, GC, and more. For Java micro-optimization conclusions, use **JMH** with warmup, multiple iterations/forks, blackhole/result consumption to avoid dead-code elimination, and timing distribution analysis.

Do not swap `.stream()` for `.parallelStream()` in one benchmark and generalize across all problems. **Output order and numeric values** must be verified equivalent before comparing timings.

### 21.2. A Decision Table for Choosing Parallel

| Signal | Favors Parallel? | Notes |
| --- | --- | --- |
| Large, well-splittable source, heavy per-element CPU | Potentially | Benchmark on real data |
| Small source, trivial per-element add/subtract | Usually not | Overhead likely dominates |
| `findFirst`/`limit` on ordered source | Potentially inefficient | Must preserve prefix |
| Ordered `distinct` on large set | Can hit costly barriers | Is "keep first occurrence" really needed? |
| `groupingByConcurrent` with few hot keys | Possible contention | Key distribution matters |
| Shared counters / shared mutable maps | Do not use | Races and contention |
| Blocking I/O, API rate limits | Not by default | Needs dedicated concurrency management |
| Pure, independent calculations, order unneeded | Strong candidate | Check numeric types, source, collector |

## 22. Java 17 Case Study: Parallel Aggregation, Ordered Report Output

### 22.1. Business Requirements

A sales system receives a list of `Sale` events, each having:

~~~text
eventId       : event identifier
region        : sales region
sequence      : business sequence number
amountCents   : non-negative amount in smallest currency unit
~~~

Two outputs are required:

1. **Total amount per region**, computable from a parallel stream, accurate and **independent of input order or branch splitting**.
2. **Chronological list of events by business sequence**, sorted by `sequence` ascending with clear tie-breakers on equal sequences.

Design constraints:

- No shared mutable counters or maps outside the stream.
- Each `Sale` is a record with immutable components (`String`, `long`).
- Do not use `double` for money; sum using `BigInteger` to avoid `long` overflow.
- Do not rely on `Map` iteration order produced by `groupingBy`.
- Final regional report is sorted by `region` so the UI gets a **deterministic order**.
- The first branch computing totals **does not ask "which region finishes first"**; the second branch enforces **business display order**.
- No database calls or emails inside callbacks.

### 22.2. Standalone Java 17 Code

~~~java
import java.math.BigInteger;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class ParallelOrderReport {

    record Sale(
        String eventId,
        String region,
        long sequence,
        long amountCents
    ) {
        Sale {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(region, "region");
            if (eventId.isBlank() || region.isBlank()
                    || sequence < 0 || amountCents < 0) {
                throw new IllegalArgumentException("Invalid sale");
            }
        }
    }

    record RegionTotal(String region, BigInteger totalCents) {}

    // Execution mode can be toggled to test equivalence.
    static List<RegionTotal> summarize(
            List<Sale> input, boolean parallel) {
        Objects.requireNonNull(input, "input");

        Stream<Sale> stream = parallel
            ? input.parallelStream()
            : input.stream();

        Map<String, BigInteger> sums = stream.collect(
            Collectors.groupingBy(
                Sale::region,
                Collectors.mapping(
                    sale -> BigInteger.valueOf(sale.amountCents()),
                    Collectors.reducing(
                        BigInteger.ZERO,
                        BigInteger::add
                    )
                )
            )
        );

        return sums.entrySet().stream()
            .map(entry -> new RegionTotal(
                entry.getKey(),
                entry.getValue()
            ))
            .sorted(Comparator.comparing(RegionTotal::region))
            .toList();
    }

    // This is designed business order, not the order
    // workers execute map/filter in a parallel stream.
    static List<Sale> chronology(List<Sale> input) {
        Objects.requireNonNull(input, "input");
        return input.parallelStream()
            .sorted(
                Comparator.comparingLong(Sale::sequence)
                    .thenComparing(Sale::eventId)
                    .thenComparing(Sale::region)
                    .thenComparingLong(Sale::amountCents)
            )
            .toList();
    }

    public static void main(String[] args) {
        List<Sale> events = List.of(
            new Sale("E03", "HN", 30, 200),
            new Sale("E01", "HCM", 10, 100),
            new Sale("E04", "HCM", 40, 400),
            new Sale("E02", "HN", 20, 300),
            new Sale("E05", "DN", 50, 50)
        );

        List<RegionTotal> parallel = summarize(events, true);
        List<RegionTotal> sequential = summarize(events, false);

        System.out.println(parallel);
        // [RegionTotal[region=DN, totalCents=50],
        //  RegionTotal[region=HCM, totalCents=500],
        //  RegionTotal[region=HN, totalCents=500]]

        System.out.println(parallel.equals(sequential));
        // true

        List<Sale> timeline = chronology(events);
        System.out.println(
            timeline.stream().map(Sale::eventId).toList()
        );
        // [E01, E02, E03, E04, E05]

        System.out.println(events.get(0).eventId());
        // E03: source was not sorted in place.
    }
}
~~~

This example requires **Java 17** and no extra dependencies. `summarize` returns a structurally unmodifiable `List<RegionTotal>` per `Stream.toList`; records hold immutable `String` and `BigInteger` values suitable as **report values**.

### 22.3. Why Use `BigInteger`?

At the merge step:

~~~java
Collectors.mapping(
    sale -> BigInteger.valueOf(sale.amountCents()),
    Collectors.reducing(BigInteger.ZERO, BigInteger::add)
)
~~~

`BigInteger.ZERO` is the additive identity; `BigInteger::add` returns a **new BigInteger**. Exact integer addition is associative:

\[
(a+b)+c = a+(b+c).
\]

Over the integer domain, the sum does not depend on how the framework groups branches. With `long`, totals can overflow; with `double`, results can shift by digits due to rounding. Choosing `BigInteger` prioritizes **correctness**; the trade-off is higher allocation/compute cost than primitive integers, so numeric types should match monetary range and real performance needs.

### 22.4. Why Not Put `unordered()` Everywhere?

The `summarize` branch only needs totals by region and does not need event order when adding `BigInteger`. `.unordered()` could be considered if operations and collectors permit, after benchmarking; the example keeps the API simple because **semantic correctness and parallel gains do not depend on calling `.unordered()`**.

The `chronology` branch requires **business order**, so it must sort. Calling `.unordered()` without a comparator re-establishing proper order, or using `forEach` to populate a list via side effects, would violate this contract.

### 22.5. Why Sort Regions After Grouping?

`groupingBy` does not guarantee map key iteration order. Writing only:

~~~java
// Does not guarantee key order by region:
// sums.entrySet().stream().map(...).toList()
~~~

could produce reports with the same totals in varying orders. `sorted(Comparator.comparing(RegionTotal::region))` turns **output ordering into a testable rule**.

### 22.6. Tie-Breakers and Duplicate-Order Data

`chronology` sorts by:

~~~text
(sequence, eventId, region, amountCents)
~~~

If two events share `sequence`, `eventId` breaks the tie. If both `eventId` and `region` match while amounts differ, `amountCents` breaks the tie. When all components are equal, the two records are equal by value, so swapping two instances does not alter the observable record sequence.

In production, maintain clear invariants around **eventId uniqueness** and validated data sources. A good comparator cannot substitute for ID generation or business-duplicate detection.

### 22.7. Resource Limits Are Still Necessary

`groupingBy` can build a Map across very many distinct regions; `sorted` buffers required data for sorting. For massive sources, batched streaming, distributed aggregation, or database-side aggregation may be more appropriate.

The case study aims to **separate two ordering contracts** and control aggregation, not claim `.parallelStream()` is always fast.

## 23. Testing Parallel Semantics and Reproducibility

In concurrency, a single error-free run **does not prove** there are no data races or that every schedule yields the right result. Tests should focus on **output contracts**, using datasets prone to exposing errors.

### 23.1. JUnit for the Case Study

Example using JUnit Jupiter, placed in the same package as `ParallelOrderReport` with JUnit declared in project dependencies:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ParallelOrderReportTest {

    private static List<ParallelOrderReport.Sale> sample() {
        return List.of(
            new ParallelOrderReport.Sale("E03", "HN", 30, 200),
            new ParallelOrderReport.Sale("E01", "HCM", 10, 100),
            new ParallelOrderReport.Sale("E04", "HCM", 40, 400),
            new ParallelOrderReport.Sale("E02", "HN", 20, 300),
            new ParallelOrderReport.Sale("E05", "DN", 50, 50)
        );
    }

    @Test
    void sequentialAndParallelAggregationAgree() {
        assertEquals(
            ParallelOrderReport.summarize(sample(), false),
            ParallelOrderReport.summarize(sample(), true)
        );
    }

    @Test
    void outputsSortedRegions() {
        var result = ParallelOrderReport.summarize(sample(), true);

        assertEquals(
            List.of("DN", "HCM", "HN"),
            result.stream()
                .map(ParallelOrderReport.RegionTotal::region)
                .toList()
        );
        assertEquals(
            BigInteger.valueOf(500),
            result.get(1).totalCents()
        );
    }

    @Test
    void chronologyUsesBusinessSequenceNotInputOrder() {
        var timeline = ParallelOrderReport.chronology(sample());

        assertEquals(
            List.of("E01", "E02", "E03", "E04", "E05"),
            timeline.stream()
                .map(ParallelOrderReport.Sale::eventId)
                .toList()
        );
    }

    @Test
    void aggregationDoesNotDependOnInputOrder() {
        List<ParallelOrderReport.Sale> original = sample();
        List<ParallelOrderReport.Sale> reversed =
            new ArrayList<>(original);
        java.util.Collections.reverse(reversed);

        assertEquals(
            ParallelOrderReport.summarize(original, true),
            ParallelOrderReport.summarize(reversed, true)
        );
    }

    @Test
    void totalsCanExceedLongWithoutOverflow() {
        long max = Long.MAX_VALUE;
        List<ParallelOrderReport.Sale> large = List.of(
            new ParallelOrderReport.Sale("A", "HN", 1, max),
            new ParallelOrderReport.Sale("B", "HN", 2, max)
        );

        BigInteger expected =
            BigInteger.valueOf(max).multiply(BigInteger.TWO);

        assertEquals(
            expected,
            ParallelOrderReport.summarize(large, true)
                .get(0).totalCents()
        );
    }

    @Test
    void emptyInputProducesEmptyOutput() {
        assertEquals(
            List.of(),
            ParallelOrderReport.summarize(List.of(), true)
        );
    }
}
~~~

These tests verify **values** and ordering policies without depending on which worker processed the first element.

### 23.2. Property-Based Testing

Given valid `Sale` lists, many datasets can be generated to verify:

~~~text
1. summarize(data, false) == summarize(data, true)
2. summarize(data, true) == summarize(permutation(data), true)
3. Regions in the report are sorted ascending by comparator.
4. Each region total equals the exact arithmetic sum of all Sales for that region.
5. chronology(data) does not mutate data.
6. chronology(data) is sorted by (sequence, eventId, region, amount).
7. Input data remains unmutated after calling functions.
8. Empty input yields empty output.
~~~

In the permutation test, all additions use exact `BigInteger`, so reordering does not alter totals. If the problem replaced `BigInteger` with **"pick the first record"**, property 2 **would not necessarily hold** and would need rewriting to match the business contract.

### 23.3. Testing `findFirst`/`findAny`

- With an ordered source, `findFirst` can be asserted against the expected value at the first matching position.
- With `findAny`, only verify the returned value **belongs to the set of elements matching the predicate**; do not assert it is always the first element.
- With `unordered().limit(n)`, verify size/subset membership and validity conditions, **not exact prefix equality**.
- With `forEachOrdered`, you can check action order on an ordered source, but do not put stateful side effects in intermediate stages and assume they are ordered too.

### 23.4. Using Stress Tests Appropriately

A race bug might surface only under busy CPUs or sufficiently large datasets. Stress tests **increase detection likelihood**, yet do not prove thread safety.

To ensure correctness, you still need:

- Clear API contracts.
- Stable or immutable input/value data.
- No shared mutation outside collectors.
- Collectors and combiners obeying algebraic laws.
- Tests asserting schedule-independent outcomes.

## 24. Common Misconceptions

| Misconception | Truth |
| --- | --- |
| "Adding `.parallel()` makes a stream lose output order." | With ordered sources and order-preserving terminals, results keep encounter order. |
| "Ordered `toList()` means `map` ran sequentially." | Execution order can differ completely from result order. |
| "`forEach` on a parallel stream still prints in input order." | No action order is promised. |
| "`forEachOrdered` runs the entire pipeline on one thread." | It only enforces terminal action order on ordered sources. |
| "`HashSet` always iterates in a familiar order." | The API promises no encounter order. |
| "`unordered()` shuffles the data." | It **drops order constraints**, without forcing shuffling. |
| "`unordered().limit(10)` still takes the first 10 elements." | It may pick any 10 matching elements. |
| "`findAny` always picks the first element sequentially." | The contract allows returning any element. |
| "`findFirst` is always as cheap as `findAny`." | Preserving the first element on ordered parallel sources can add coordination cost. |
| "`takeWhile` is equivalent to `filter`." | On ordered streams, `takeWhile` takes a **contiguous prefix**, not all matches. |
| "`distinct` only uses hashes so order does not matter." | Ordered `distinct` must stabilize the first representative element. |
| "`sorted` gives elements comparing equal a business order." | Source order/stability and tie-breakers must be understood. |
| "Maps from `groupingBy` iterate in input order." | Default map iteration order is not guaranteed. |
| "`groupingByConcurrent` is always both faster and ordered." | Concurrent/unordered; can suffer contention and does not guarantee order. |
| "`ConcurrentMap<String,List<T>>` makes every List thread-safe." | Only the map contract is concurrent; value lists require separate consideration. |
| "`reduce` works safely in parallel with any operation." | Requires proper identity and associativity. |
| "`double` addition always gives exact same bits when split differently." | Floating-point rounding means grouping changes results. |
| "An `AtomicInteger` makes a pipeline pure." | It only synchronizes the counter; shared mutable side effects remain. |
| "`SynchronizedList` fixes ordering too." | Protects `add`, yet insertion order depends on scheduling. |
| "`peek` always runs once per element." | Lazy optimization/short-circuiting can skip callbacks. |
| "Parallel streams roll back side effects on exceptions." | External I/O is not transactionalized by Streams. |
| "An 8-worker pool runs 8x faster." | Amdahl, overhead, and contention impose limits. |
| "One `nanoTime` benchmark suffices to conclude." | Warmup, multiple samples, JMH, and result equivalence checks are needed. |
| "`parallelStream` is the default choice for network I/O." | Blocking I/O needs resource limits, timeouts, and proper orchestration. |
| "Determinism means controlling worker execution order." | We usually specify **output contracts**, not internal worker scheduling. |

## 25. Practice Exercises With Solutions

### Exercise 1 — Processing Order vs. Output Order

~~~java
List<Integer> values = List.of(2, 4, 6, 8);
List<Integer> squares = values.parallelStream()
    .map(n -> n * n)
    .toList();
~~~

**Question:** must `map` callbacks run in order 2,4,6,8? What is `squares`?

**Solution:** callbacks **do not have to** run in that order. Because the `List` source is ordered and terminal `toList` preserves encounter order, the result is `[4,16,36,64]`.

### Exercise 2 — Two Terminal Operations

Compare `source.parallelStream().forEach(action)` and `source.parallelStream().forEachOrdered(action)` with an ordered `List` source.

**Solution:** `forEach` makes no promise about action order; `forEachOrdered` runs actions in encounter order. Neither promises preceding `map`/`filter` steps ran sequentially or that I/O inside actions is transactional.

### Exercise 3 — `findFirst` and `findAny`

~~~java
List<Integer> nums = List.of(7, 3, 5, 9);
~~~

Two expressions:

~~~java
nums.parallelStream().findFirst();
nums.parallelStream().findAny();
~~~

**Solution:** `findFirst` returns `7`; `findAny` may return any element in `7,3,5,9`. Do not write tests requiring `findAny` to always return 7.

### Exercise 4 — `limit` Requiring a Prefix

~~~java
IntStream.range(0, 100).parallel().limit(5).boxed().toList();
~~~

And:

~~~java
IntStream.range(0, 100).parallel().unordered()
    .limit(5).boxed().toList();
~~~

**Solution:** the first pipeline must yield `[0,1,2,3,4]` due to encounter order. The second is allowed **any 5 numbers** in `[0,99]`, not necessarily the prefix. `unordered()` does not promise to alter order on every run.

### Exercise 5 — `takeWhile` vs. `filter`

Given `[2,4,5,6,8]` and condition `n % 2 == 0`.

**Solution:** `takeWhile` on an ordered stream yields `[2,4]`; `filter` yields `[2,4,6,8]`. `takeWhile` stops the prefix at the first non-matching element, 5.

### Exercise 6 — Ordered `distinct`

Source is `List.of("A","B","A","C","B")`. What does `parallelStream().distinct().toList()` output?

**Solution:** `[A,B,C]`. On an ordered stream, `distinct` stabilizes by first occurrence. Adding `.unordered()` still yields values `A,B,C`, yet traversal order is no longer promised.

### Exercise 7 — Sorting by Priority

Two tasks have equal priority but different IDs. The UI always wants order by priority then ID. Is `sorted(comparingInt(Task::priority))` alone enough?

**Solution:** Not enough if the source may be unordered or the UI needs source-independent ordering. Use:

~~~java
Comparator<Task> order = Comparator
    .comparingInt(Task::priority)
    .thenComparing(Task::id);
~~~

`Task` is a hypothetical business type with appropriate `priority()` and `id()` accessors. The tie-breaker gives a clear order between two tasks with different IDs.

### Exercise 8 — Ordered Group Map?

Does `parallelStream().collect(groupingBy(Event::category, counting()))` guarantee the Map iterates in the order categories appeared in the source List?

**Solution:** **No.** Default Map iteration order is not promised. If A→Z display is needed, map entries to DTOs and `sorted` by key, or use a map strategy with an explicit comparator.

### Exercise 9 — `groupingByConcurrent` With Lists

After `groupingByConcurrent(Event::category)`, can multiple threads freely mutate `result.get("A")`?

**Solution:** Do not assume so. Even though the map is a `ConcurrentMap`, the `List` values are not necessarily thread-safe for post-collection mutation.

### Exercise 10 — Checking Combiner Laws

A reduction uses `identity=0`, `op(a,b)=a-b`. Is it suitable for parallel `reduce`?

**Solution:** No, subtraction is non-associative and 0 is not a two-sided identity. Rewrite using a valid associative operation or keep a clearly defined sequential computation order.

### Exercise 11 — Can String Concatenation Be Parallelized?

Can `"A" + "B" + "C"` be grouped as `(A+B)+C` or `A+(B+C)`? Can it be reordered to `C+(A+B)`?

**Solution:** The first two both yield `"ABC"` because string concatenation is associative. Reordering to `"CAB"` breaks order because concatenation is **non-commutative**. For ordered output, the combiner must preserve segment order.

### Exercise 12 — Floating-Point

~~~java
double a = 1.0e16, b = -1.0e16, c = 1.0;
~~~

Compare `(a+b)+c` and `a+(b+c)`.

**Solution:** Typically yields `1.0` and `0.0` under Java IEEE 754 `double`. Rounding causes the difference, showing floating-point addition is not strictly associative; parallel reductions can change grouping.

### Exercise 13 — Mutable Accumulator

~~~java
List<Integer> shared = new ArrayList<>();
values.parallelStream().forEach(shared::add);
~~~

What is the main bug? Does switching to `Collections.synchronizedList` fix the order?

**Solution:** `ArrayList` is unsafe for concurrent `add`; there is a race. `synchronizedList` protects individual `add` calls from races yet **does not guarantee encounter order** and introduces contention. Use `values.parallelStream().toList()` when an ordered new result is desired.

### Exercise 14 — `peek` for Auditing

Why should `.peek(auditService::record).count()` not be used to guarantee auditing every element?

**Solution:** `peek` is an intermediate operation that can be skipped when terminal `count` determines the result from a sized source without traversing. Parallel/short-circuiting execution can also change callback order/frequency. Mandatory auditing belongs in an I/O workflow with an explicit contract.

### Exercise 15 — Amdahl's Law

Suppose 90% of work parallelizes ideally across 8 workers. Approximately what is Amdahl's ideal maximum speedup?

**Solution:**

\[
\frac{1}{(1-0.9)+0.9/8}
=\frac{1}{0.2125}\approx 4.71.
\]

This is an **ideal speedup**, excluding overhead. You cannot conclude real execution runs 4.71x faster.

### Exercise 16 — Report Case Study

Given events:

~~~text
(E3, HN, amount=200)
(E1, HCM, amount=100)
(E4, HCM, amount=400)
(E2, HN, amount=300)
(E5, DN, amount=50)
~~~

If the regional report should sort by region name ascending, what are its values?

**Solution:**

~~~text
DN  -> 50
HCM -> 500
HN  -> 500
~~~

This order comes from `.sorted(comparing(RegionTotal::region))` **after** aggregation, not from worker completion order.

### Exercise 17 — Why Was BigInteger Used?

Two events in the same region have `amountCents = Long.MAX_VALUE`. What is the exact total, and why avoid `Long::sum` if domain allows such values?

**Solution:** Total is `2 * Long.MAX_VALUE`, exceeding `long` range. `Long::sum` overflows; `BigInteger.valueOf(max).multiply(BigInteger.TWO)` gives the exact integer result and associative addition over integers.

### Exercise 18 — Finding the Earliest Record

An application receives events from a `HashSet`, then calls `.parallelStream().findFirst()` to grab the oldest record. Where is the flaw?

**Solution:** `HashSet` has no guaranteed encounter order, and "first" in iteration does not mean minimum timestamp. Use `min(Comparator.comparing(Event::timestamp).thenComparing(Event::id))` with valid fields, or sort with the same comparator and take the first, instead of relying on `findFirst`.

### Exercise 19 — Blocking I/O

There are 100,000 outbound HTTP requests. Should you use `ids.parallelStream().forEach(client::get)` and treat it as a retry/throttling mechanism?

**Solution:** No. Parallel streams provide no dedicated concurrency limit, rate limit, timeout, backpressure, or transactions. A bounded executor, async client, and proper error-handling/scheduling pipeline are far clearer.

### Exercise 20 — Choosing What to Test

For a parallel report, must you assert that a worker processed `E1` before `E2`?

**Solution:** No. Test **output semantics**: totals are accurate and permutation-independent, lists sort per comparator, input is unmutated, no shared mutation occurs, and errors/overflow are handled. Worker scheduling order is not a Stream contract.

## 26. Checklist Before Enabling Parallel Processing

Ask yourself:

1. **Is the work CPU-bound or I/O-bound?** Does it actually suit a parallel stream?
2. **Does the source have encounter order?** `List`, `TreeSet`, `HashSet`, database data, or file?
3. **Which order is required?** Input, output, side effects, business order, or just Map iteration order?
4. **Can order be relaxed?** Would `.unordered()` break `findFirst`, `limit`, `takeWhile`, or "first record" semantics?
5. **Are callbacks stateless and non-interfering?** Do they read/mutate shared mutable variables?
6. **Is the input stable during execution?** Can another thread alter objects, maps, lists, or comparators?
7. **Does the collector satisfy identity/associativity laws?** Is a mutable identity mistakenly passed to `reduce`?
8. **Are numeric types suitable?** `long` overflow, `double` rounding error, `BigDecimal` scale/rounding?
9. **Does the first representative matter?** `distinct`, duplicate-key merges, comparator returning 0?
10. **Is a tie-breaker needed?** When sorting by timestamp/priority, how are tied keys ordered?
11. **Does `groupingByConcurrent` truly help?** How many hot keys and how much contention exist?
12. **How much intermediate memory is used?** Sorting, distinct, grouping maps, and list outputs can expand footprint.
13. **Does the source split cleanly?** Does its `Spliterator` have needed characteristics and low split overhead?
14. **Are long blocking tasks running in the common pool?** Might they starve other tasks?
15. **Is there short-circuiting?** Never rely on `peek`/`map` to guarantee an action runs on all elements.
16. **Are there irreversible side effects?** Move them to an I/O boundary with appropriate transactions/retries/idempotency.
17. **Has it been measured on real workloads?** Warmup, JIT, GC, p95 latency, JMH, concurrent load?
18. **Have sequential and parallel equivalence been tested?** Compare values per contract, not worker schedules.
19. **Has reproducibility been verified?** Re-runs/permutations on canonical inputs, float and overflow tests, canonical output checks.
20. **Are trade-offs documented?** Ordering choices, collectors, and worker limits must serve business needs.

## 27. Summary: Preserve Order When Needed, Relax Constraints When Permitted

"Parallel processing" does not mean "every element gets scrambled," and "proper order" does not mean "every callback must run sequentially."

~~~text
                  Choose the right contract
                             |
              +--------------+---------------+
              |                              |
     Need business order?          Need only totals/sets?
              |                              |
              v                              v
   Ordered source / Comparator     Stateless operations
   findFirst / toList / sort       Associative reduction
   forEachOrdered if mandatory     Unordered when permitted
              |                              |
              +--------------+---------------+
                             |
                             v
                   Verify correctness
                   + real benchmarks
~~~

Stream methods express different contracts: `forEach` does not keep action order, `forEachOrdered` keeps action order on ordered streams, `findFirst` relies on encounter order to define "first," `findAny` carries no such constraint, ordered `distinct` stabilizes the first representative, and `sorted` establishes comparator order. `unordered()` can unlock optimizations yet **is never a default recommendation when results must preserve prefixes or business order**.

At the computation layer, **pure functions** and **immutable values** make branches more independent; **associative reductions with proper identities** enable splitting/merging; **collectors** manage internal mutation instead of writing into a shared accumulator. For floating-point and finite numeric types, evaluate rounding and overflow before claiming reproducible output.

Finally, **parallel does not guarantee faster**: worker count, sequential fractions, split/merge cost, synchronization, memory limits, and I/O can consume all gains. Preserve order where business logic demands it, **relax order only when semantics allow**, test results against contracts, and measure on real data. That is how to apply Functional Programming to parallel processing while keeping software **correct, easy to reason about, and in control of side effects**.
