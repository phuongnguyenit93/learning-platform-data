# Why Not Mutate a Shared Collection Inside reduce

## 1. Objective and Core Problem

Java Stream's `reduce` is an operation that **reduces** multiple elements into a single result using combining functions. For example: computing a sum, finding the maximum value, or calculating a total score according to business rules. When writing:

```java
int sum = java.util.List.of(1, 2, 3, 4)
    .parallelStream()
    .reduce(0, Integer::sum);
```

we describe **how to combine values** rather than maintaining a shared total variable ourselves. As a result, Stream can split data into multiple parts, process them separately, and merge results without the programmer manually locking a sum variable.

Conversely, using `reduce` with a mutable `ArrayList`/`HashMap` and repeatedly calling `add`/`put` on the same object usually **violates the contract of `reduce`**:

```java
// WRONG: illustrative snippet only, do not use in real programs.
java.util.List<String> shared = new java.util.ArrayList<>();
java.util.List<String> result = names.parallelStream().reduce(
    shared,
    (list, name) -> {
        list.add(name);       // Mutates the object received as input.
        return list;
    },
    (left, right) -> {
        left.addAll(right);   // Mutates an intermediate result.
        return left;
    }
);
```

In the snippet above, `names` is assumed to be an existing `List<String>`. Do not conclude that the code is correct just because sequential execution sometimes produces a reasonable-looking list. The issue lies in **shared state, purity of reduce functions, and correctness when Stream splits work**.

Core rule:

> **`reduce` is for producing a reduced value via valid combining functions; `collect` is for mutable reduction—creating and mutating separate result containers.**

Both `reduce` and `collect` remain active APIs in modern Java. The full runnable examples below target Java 17 or later; the core `reduce` and `collect` overloads have existed since Java 8.

## 2. The Contract of reduce: identity, accumulator, combiner

Common forms:

```java
T reduce(T identity, BinaryOperator<T> accumulator);

Optional<T> reduce(BinaryOperator<T> accumulator);

<U> U reduce(
    U identity,
    BiFunction<U, ? super T, U> accumulator,
    BinaryOperator<U> combiner
);
```

The signatures above are **API summaries for learning**, not methods that can be placed standalone in a class and compiled as a program.

With the three-parameter form:

- **`identity`**: neutral element, such as `0` for addition; also the result when the stream is empty.
- **`accumulator`**: takes an intermediate result and a new element, **returning** a new intermediate result.
- **`combiner`**: combines two intermediate results, critical during parallel execution.

Correctness requirements:

1. **Identity:** `combiner.apply(identity, u)` must be equivalent to `u` for every valid intermediate result `u`. For the two-parameter form, `accumulator.apply(identity, t)` must be equivalent to `t`.
2. **Associativity:** grouping of combinations can be changed while still producing equivalent results, e.g., `(a + b) + c = a + (b + c)` in ordinary integer arithmetic.
3. **Compatibility:** in the three-parameter form, `combiner.apply(u, accumulator.apply(identity, t))` must be equivalent to `accumulator.apply(u, t)`.
4. **`Non-interfering`:** do not modify the data source being traversed by the stream; **`stateless`:** results do not depend on external state that changes during pipeline execution.

During parallel execution, Stream **is permitted** to split the input and merge partial results differently from a sequential loop. The requirements above allow various partitioning schemes to produce the same correct result. If a function both mutates the object used as `identity` and mutates intermediate results in place, the algebraic identities become hard to uphold and the same mutable reference can be used by multiple branches.

**Note:** `reduce` does not promise to invoke `accumulator` in a fixed sequential order. Do not place order-dependent or timing-dependent actions inside this function.

## 3. Why Mutable Collections in reduce Break Easily

### 3.1. `identity` Is a Provided Value, Not a Factory

`reduce(new ArrayList<>(), ...)` receives **one specific object** as `identity`, not a `Supplier` to allocate a fresh list for each branch. If multiple parts of the reduction share this reference, the same `ArrayList` can be modified by multiple threads. A standard `ArrayList` is not designed for concurrent updates.

A visualization of possible parallel execution (not a guaranteed execution schedule):

```text
                  identity = same List L
                     /           \
             branch 1             branch 2
             L.add("A")           L.add("B")
                     \           /
                 combiner(L, L)?
```

In a case where `left` and `right` both point to `L`, `left.addAll(right)` can even duplicate data instead of merging two independent results. Actual element order and count depend on execution, so **no fixed output is guaranteed for broken code**. Under concurrent updates, there is also a risk of lost data or unstable behavior.

### 3.2. Side Effects Break the Semantics of reduce

In a proper value-reduction function:

```java
(a, b) -> a + b
```

the inputs are not modified. In contrast:

```java
(list, item) -> {
    list.add(item);
    return list;
}
```

returns **the very same mutated object**. Results of later calls can be affected by other calls and external aliases. This does not express the stateless reduction that the Stream API requires.

Writing `new ArrayList<>(list)` before adding an element can avoid mutating the passed-in object, yet repeatedly copying the entire list is costly in memory and time; if the goal is building a collection, **`collect` expresses the intent more clearly and efficiently**.

### 3.3. Synchronization Does Not Fix the Algebraic Contract

Wrapping `identity` with `Collections.synchronizedList(...)` may synchronize individual update calls, yet it **does not fix** sharing of the identity, aliasing issues, identity/combiner constraints, or result ordering. The problem is not merely a missing lock.

## 4. Runnable Example: Broken Code Can Look Right Sequentially

Save **BadReduceDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;

public class BadReduceDemo {
    public static void main(String[] args) {
        List<String> seed = new ArrayList<>();

        // Intentionally WRONG example to observe side effects.
        List<String> result = List.of("A", "B").stream().reduce(
            seed,
            (acc, value) -> {
                acc.add(value);
                return acc;
            },
            (left, right) -> {
                left.addAll(right);
                return left;
            }
        );

        System.out.println("same object: " + (seed == result));
        System.out.println("seed after: " + seed);
    }
}
```

```bash
javac BadReduceDemo.java
java BadReduceDemo
```

Output with the sequential pipeline in the example:

```text
same object: true
seed after: [A, B]
```

**Explanation:** `seed` started as an empty list, but after the terminal operation it has been modified. `result` and `seed` point to the same object. The output `[A, B]` looks correct while hiding the side effect. Switching `stream()` to `parallelStream()` is not a safe transformation: at that point the runtime can accumulate and merge across multiple branches. Never take the output of a single parallel run as proof that an algorithm is correct.

**Detection tip:** If the `accumulator` or `combiner` of `reduce` calls `add`, `addAll`, `put`, or `append` on a mutable object provided as `identity`, revisit the design. When the goal is creating a collection, you should almost always switch to `collect`.

## 5. Solution 1: reduce Over Unmutated Values

When the target is **a single aggregated value**, use a combination that returns a new value and does not mutate the source.

Save **PureReduceDemo.java**:

```java
import java.util.List;

public class PureReduceDemo {
    public static void main(String[] args) {
        List<Integer> scores = List.of(1, 2, 3, 4);

        int sum = scores.parallelStream()
                        .reduce(0, Integer::sum);

        int doubledSum = scores.parallelStream()
            .reduce(
                0,
                (subtotal, n) -> subtotal + n * 2,
                Integer::sum
            );

        System.out.println("sum=" + sum);
        System.out.println("doubled=" + doubledSum);
    }
}
```

```bash
javac PureReduceDemo.java
java PureReduceDemo
```

Deterministic output:

```text
sum=10
doubled=20
```

In both reductions, each merge produces a new numeric result by value; there is no shared `ArrayList`/`Map` being mutated. `0` is the neutral element of addition, and `Integer::sum` is associative under Java integer addition; therefore, how parallel splits are grouped does not change the result for this data.

If you only want to sum integer elements, there is also a concise way:

```java
// Illustrative snippet, not a standalone Java program.
int total = scores.parallelStream().mapToInt(Integer::intValue).sum();
```

`mapToInt(...).sum()` clarifies the intent to sum; there is no need to use the three-parameter form when the operation is simple.

## 6. Solution 2: collect Builds Collections Properly

**Mutable reduction is valid**, provided there is a mechanism to create and merge independent containers. The API designed for this is `collect`:

```java
<R> R collect(
    Supplier<R> supplier,
    BiConsumer<R, ? super T> accumulator,
    BiConsumer<R, R> combiner
);
```

This is the conceptual signature; in real programs, `Stream.collect` is already declared.

- **`supplier`:** creates a **new container** each time it is called, e.g., `ArrayList::new`.
- **`accumulator`:** mutates the intermediate container assigned to it to insert an element, e.g., `ArrayList::add`.
- **`combiner`:** merges intermediate containers, e.g., `ArrayList::addAll`.

Key difference: with a parallel stream and a standard non-`CONCURRENT` collector, each intermediate container created by the supplier is used independently for its own accumulation segment and then merged. Thus you can use `ArrayList` as an intermediate container without sharing a single `ArrayList` across all threads.

Save **SafeCollectDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

public class SafeCollectDemo {
    public static void main(String[] args) {
        List<String> input = List.of("an", "binh", "chi");

        // Way 1: standard collector, explicitly specifying a mutable ArrayList is needed.
        List<String> mutable = input.parallelStream()
            .map(String::toUpperCase)
            .collect(Collectors.toCollection(ArrayList::new));

        // Way 2: three functions of mutable reduction.
        List<String> manual = input.parallelStream()
            .map(String::toUpperCase)
            .collect(ArrayList::new, ArrayList::add, ArrayList::addAll);

        // Way 3: only need a read-only result List (Java 16+).
        List<String> readOnly = input.parallelStream()
            .map(String::toUpperCase)
            .toList();

        System.out.println("mutable=" + mutable);
        System.out.println("manual=" + manual);
        System.out.println("readOnly=" + readOnly);
        System.out.println("input=" + input);
    }
}
```

```bash
javac SafeCollectDemo.java
java SafeCollectDemo
```

Deterministic output:

```text
mutable=[AN, BINH, CHI]
manual=[AN, BINH, CHI]
readOnly=[AN, BINH, CHI]
input=[an, binh, chi]
```

**Explanation:**

1. The `List` source has encounter order; the collection methods above preserve element order for this example even when processed in parallel.
2. `Collectors.toCollection(ArrayList::new)` creates an `ArrayList` result as requested, which can be modified further after collection.
3. `collect(ArrayList::new, ArrayList::add, ArrayList::addAll)` demonstrates container creation, element insertion, and container merging.
4. `Stream.toList()` (available since Java 16) returns an **unmodifiable** list; do not use it if you later must call `add` or `remove`. When focusing specifically on Java 8 APIs, you can use `collect(Collectors.toList())`, but **do not assume** that collector guarantees a specific implementation or mutability.
5. `input` remains `[an, binh, chi]`: the pipeline does not modify the source.

Using `ArrayList` in `collect` is **correct** even though `ArrayList` is not thread-safe, because the program does not force the same container into every branch. What matters is that `supplier` returns a fresh object each time; if you wrote `() -> sharedList`, you would reintroduce shared state into collection and break safety.

## 7. Distinguishing Three Commonly Confused Cases

| Action | Correct/wrong and why |
| --- | --- |
| `parallelStream().reduce(0, Integer::sum)` | **Correct:** computes over values with a suitable identity and combining operation. |
| `parallelStream().reduce(new ArrayList<>(), (l,x) -> { l.add(x); return l; }, ...)` | **Wrong:** mutates a mutable identity, causing aliasing and potential sharing across parallel branches. |
| `parallelStream().collect(ArrayList::new, ArrayList::add, ArrayList::addAll)` | **Correct:** new result containers are created by the supplier, then intermediate results are merged. |
| `parallelStream().forEach(sharedList::add)` with an external `ArrayList` | **Wrong:** multiple actions directly mutate a shared collection, risking data races; order is also not guaranteed. |
| `parallelStream().map(...).collect(Collectors.toCollection(ArrayList::new))` | **Correct:** transforms elements and gathers them via a collector with a mutable reduction mechanism. |
| `stream().map(x -> { source.add(x); return x; })` when `source` is the traversed collection | **Wrong:** interferes with the source being read by the stream; violates the non-interfering requirement. |

Do not conflate **a container created specifically for `collect`** with **an external collection mutated simultaneously by multiple branches**. Java Stream does not forbid all state mutation; it requires state mutation to stay in its proper place and obey the operation's contract.

## 8. Why Modifying the Source Inside the Pipeline Is Also Dangerous

Suppose you have a list `source` used as input:

```java
// WRONG: illustrates interfering with the collection being traversed.
java.util.List<Integer> source =
    new java.util.ArrayList<>(java.util.List.of(1, 2, 3));
source.stream().map(n -> {
    source.add(n + 10);
    return n;
}).toList();
```

This is an example **not to run in real code**. Adding elements while the stream traverses `source` can throw `ConcurrentModificationException` or exhibit unreliable behavior, depending on the source and execution. Even without an exception, the pipeline still violates the non-interfering condition.

Instead, build a **separate result**:

```java
// Illustrative snippet: builds a new List from source without mutating source.
java.util.List<Integer> transformed = source.stream()
    .map(n -> n + 10)
    .toList();
```

If you genuinely need to update the original collection, finish reading/computing the required data first and then apply an explicit, controlled update step. Do not mutate the source inside callbacks of a stream that is reading that same source.

## 9. Special Cases and Boundaries

**9.1. Can a mutable object ever be used with `reduce`?** It is not the class name that decides right/wrong; what matters is whether the reduction functions preserve associativity, neutrality, statelessness, and non-interference. However, if data is being accumulated by **mutating a collection directly**, `collect` is the appropriate API, easier to prove correct and easier to maintain.

**9.2. If running sequentially, can the contract be ignored?** No. Contract-violating code may appear to work sequentially, yet easily break when refactored to parallel, when partitioning changes, or when the identity object is used elsewhere. Write to the contract from the start.

**9.3. Does adding `synchronized` solve it?** Locking only addresses part of concurrent access; it does not ensure the reduction functions have valid algebraic semantics. In many cases, locking also defeats parallelism benefits.

**9.4. Does every collector allow multiple threads to mutate the same container?** No. For ordinary collection, the runtime may create multiple intermediate containers and merge them. Some collectors with the `CONCURRENT` characteristic may allow accumulating into a shared container under the collector's own contract; when writing such a collector, the author must design concurrency properly rather than arbitrarily using a shared `ArrayList`.

**9.5. What if original order must be preserved?** Check the source's encounter order and collector characteristics. For instance, an ordered `List` combined with the collection methods in `SafeCollectDemo` preserves order; whereas `forEach` on a parallel stream does not guarantee order. If order is a business requirement, do not use `unordered()` or assume a source like `HashSet` has a stable order.

**9.6. What about `reduce` with a non-associative operator?** Even without mutating a collection, reduction can still be wrong when using a non-associative operation such as repeated subtraction. For example, `(10 - 3) - 2` differs from `10 - (3 - 2)`. Do not use parallel `reduce` with a function that violates associativity and expect the same result as a sequential loop.

## 10. Operation Selection Workflow in Code Review

When encountering a stream that must return a result, ask yourself:

1. **Need a scalar/summary** like sum, min/max, or composite score? → Use `reduce` with a neutral identity and valid combining functions; for integer sums, consider `mapToInt(...).sum()`.
2. **Need to build a `List`, `Set`, `Map`, `StringBuilder`, or group elements?** → Use `collect` with a suitable collector, such as `Collectors.toCollection`, `Collectors.toMap`, `Collectors.groupingBy`, or `Collectors.joining`.
3. **Is there a collection declared outside the pipeline whose elements are added/removed by callbacks?** → Immediately check for shared mutable state risk; replace with `collect` output or deliberate sequential processing if side effects are truly needed.
4. **Is the source collection modified while the pipeline runs?** → Eliminate interference unless using a concurrent source designed and permitted by the Stream contract; normally create a separate result collection.
5. **Running in parallel?** → Ensure identity/accumulator/combiner satisfy the contract, collectors create independent containers when required, and actually benchmark before concluding parallel is better.

### Self-Check

**Question 1.** Is the following snippet right or wrong?

```java
// Illustrative only, input is already defined as List<String>.
List<String> out = input.parallelStream()
    .collect(ArrayList::new, ArrayList::add, ArrayList::addAll);
```

**Answer:** Right; `collect` has a `supplier` that creates new containers. Necessary imports must be added in a real program.

**Question 2.** Should you keep `new ArrayList<>()` as the identity in `reduce` and mutate it with `add` if you only run sequentially?

**Answer:** No. That mutates the identity, violates reduction semantics based on valid functions, and is unsafe whenever the pipeline may run in parallel.

**Question 3.** Why does `Collections.synchronizedList` not fix a broken `reduce` by itself?

**Answer:** Because thread safety of individual `add` calls does not resolve the identity contract, aliasing, and the combiner's role. You should switch the algorithm to an appropriate `collect`.

**Question 4.** What is the key difference between `reduce` and `collect`?

**Answer:** `reduce` represents combining **values** under neutral/associative contracts; `collect` represents mutable reduction via **container creation, accumulation, and merging**. Mutating dedicated containers inside `collect` is valid; mutating the same collection shared across branches inside `reduce` is a flawed design.

## Current API References

- [Oracle Java SE 25 — Stream API: `reduce` and `collect`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html).
- [Oracle Java SE 25 — Stream package: reduction, mutable reduction, non-interference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html).
- [Oracle Java SE 25 — Collectors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html).

**Conclusion to remember:** Avoid passing shared mutable collections into `reduce`. If you want to gather elements into a collection, let `collect` create containers properly; if you want to compute an aggregated value, use `reduce` with a neutral identity and an accumulator/combiner free of contract-breaking side effects.