# Duplicate Elements in `Collectors.toUnmodifiableList()`

## 1. Goal and Core Rule

`Collectors.toUnmodifiableList()` resides in `java.util.stream.Collectors`, was added in **Java 10**, and continues to be supported on modern JDKs. It is a **Collector** used with the terminal operation `Stream.collect(...)` to gather stream elements into an **unmodifiable `List`**.

**Key point of this lesson:** `toUnmodifiableList()` **preserves duplicate occurrences** and does not automatically deduplicate. If the stream has an **encounter order**, the collector also gathers elements in that order.

~~~java
// Illustrative snippet inside a method; requires importing java.util.List and java.util.stream.Collectors.
var events = List.of("LOGIN", "LOGIN", "VIEW", "LOGIN");
var result = events.stream()
        .collect(Collectors.toUnmodifiableList());

System.out.println(result);       // [LOGIN, LOGIN, VIEW, LOGIN]
System.out.println(result.size()); // 4
~~~

The value `"LOGIN"` appears **3 times** at indices `0`, `1`, and `3`. `result.size()` returns `4`, **not** `2`. Equal event names still correspond to separate occurrences in the list.

Three points to distinguish:

1. **Unmodifiable:** consumers cannot call `add`, `remove`, `set`, or any mutator operation to alter the resulting list.
2. **Duplicates are preserved:** the result is a `List`; a List allows elements that are equal by `equals` at multiple positions.
3. **Preserves encounter order if present:** an ordered stream, such as `List.stream()`, has an encounter order. The collector builds the list in that order; it does not sort or pick a representative element.

**Do not confuse with** `Collectors.toUnmodifiableSet()`: a Set keeps unique elements according to equality contracts, so duplicate occurrence counts are lost.

## 2. Why Does List Allow Duplicates While Set Does Not?

In the Java Collections Framework, a **List** stores an ordered, indexed sequence; multiple positions may contain equal values. A **Set** models membership and cannot contain two duplicate elements under the `equals` contract.

~~~java
// Java 17+ illustration inside a method, with java.util.* and Collectors imported.
var values = List.of("A", "B", "A", "A");

var asList = values.stream()
        .collect(Collectors.toUnmodifiableList());

var asSet = values.stream()
        .collect(Collectors.toUnmodifiableSet());

System.out.println(asList);           // [A, B, A, A]
System.out.println(asList.size());    // 4
System.out.println(asSet.size());     // 2
System.out.println(asSet.contains("A")); // true
~~~

Comparison table:

| Feature | `Collectors.toUnmodifiableList()` | `Collectors.toUnmodifiableSet()` |
| --- | --- | --- |
| Result type | `List<T>` | `Set<T>` |
| Allows multiple equal occurrences | **Yes**, keeps every occurrence | **No**, only one representative per duplicate group |
| Element order | Follows encounter order if the stream is ordered | No iteration order guarantee |
| Allows modifying result via mutators | No | No |
| Allows `null` elements | No, throws `NullPointerException` | No, throws `NullPointerException` |
| Indexed access `get(i)` | Yes | No |
| Typical use cases | Event history, line lists, processing order, preserving frequency | Unique code sets, duplicate-free permissions, membership |

**Note on Set:** if the input has two distinct objects that are equal by `equals`, `toUnmodifiableSet()` may keep **an arbitrary representative**; do not assume it keeps the first-encountered object. That is specific to the set collector. `toUnmodifiableList()` performs no representative selection: all positions are retained.

Both collectors have `Since: 10` in the [`Collectors` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html).

## 3. Counting Occurrences Without Losing Data

When duplicate records carry business meaning—such as endpoint hits, repeated transactions, or multiple units of the same product SKU—a list is the right structure.

~~~java
// Illustration inside a method.
var logs = List.of("LOGIN", "LOGIN", "SEARCH", "LOGIN");
var immutableLog = logs.stream()
        .collect(Collectors.toUnmodifiableList());

System.out.println(immutableLog.size()); // 4
System.out.println(
        java.util.Collections.frequency(immutableLog, "LOGIN")
); // 3
~~~

`size()` counts **all elements**, while `Collections.frequency(...)` counts how many times an element equal to the target value appears. `Collectors.toUnmodifiableList()` preserves both pieces of information at collection time.

### Inspecting Individual Positions

~~~java
// Illustration inside a method.
var data = List.of("A", "B", "A", "A");
var result = data.stream().collect(Collectors.toUnmodifiableList());

System.out.println(result.get(0));      // A
System.out.println(result.get(2));      // A
System.out.println(result.indexOf("A"));     // 0
System.out.println(result.lastIndexOf("A")); // 3
~~~

`indexOf` finds the first index, and `lastIndexOf` finds the last index. There is no “merge duplicates” step in the collector, so indices remain meaningful according to encounter order.

### Value Duplicates vs. Reference Duplicates

Two distinct objects may be considered equal by `equals`. With Java 17, a simple `record` defines `equals` based on its components:

~~~java
// Illustrative record declaration at class or file level, not inside a method header.
record Event(String action) {}

// Inside a method body:
var a = new Event("LOGIN");
var b = new Event("LOGIN");

var result = java.util.stream.Stream.of(a, b)
        .collect(java.util.stream.Collectors.toUnmodifiableList());

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false
System.out.println(result.size()); // 2
~~~

Even though `a.equals(b)` is `true`, the list still has **2 positions**. The collector does not build a hash table to drop equal objects.

Conversely, if a stream emits **the exact same object twice**, the list also has two positions referencing that same object. `toUnmodifiableList` does not deep-copy element objects and does not force objects to become immutable.

## 4. Stream Mechanics: Filter, Transform, Then Collect

Basic pattern:

~~~java
// Illustration inside a method.
List<String> result = source.stream()
        .filter(s -> !s.isBlank())
        .map(String::toUpperCase)
        .collect(Collectors.toUnmodifiableList());
~~~

In this snippet, `source` is an existing collection of strings (not declared here). The pipeline has two kinds of operations:

- **Intermediate:** `filter` keeps or drops each element by predicate; `map` transforms each element. These steps can make some values equal (e.g., `"a"` and `"A"` after `toUpperCase`), yet they do not automatically deduplicate just because transformed values become equal.
- **Terminal:** `collect(Collectors.toUnmodifiableList())` consumes the stream and places the remaining elements into an unmodifiable list.

Standalone example:

~~~java
// Illustration with List and Collectors imported.
var input = List.of(" a ", "A", "b", " a ");
var output = input.stream()
        .map(String::trim)
        .map(String::toUpperCase)
        .collect(Collectors.toUnmodifiableList());

System.out.println(output); // [A, A, B, A]
~~~

`trim` and `toUpperCase` turn multiple values into `"A"`, yet the output list still has 3 `"A"` entries in encounter order.

**Do not infer backward that `toUnmodifiableList` deduplicates when transformations produce duplicates.** Only operations that change the number of elements in the pipeline (such as `filter`, `distinct`, `limit`, or `flatMap` in corresponding cases) cause the collected elements to differ from those fed in.

### `distinct()` Is the Explicit Deduplication Step

~~~java
var input = List.of("A", "B", "A", "A");

var keepAll = input.stream()
        .collect(Collectors.toUnmodifiableList());

var unique = input.stream()
        .distinct()
        .collect(Collectors.toUnmodifiableList());

System.out.println(keepAll); // [A, B, A, A]
System.out.println(unique);  // [A, B]
~~~

`distinct()` uses `equals` to filter out duplicate occurrences. For an **ordered stream** such as a List's stream, `distinct` retains the first element seen in each group. `toUnmodifiableList` simply collects whatever the pipeline passes to it; it is not the deduplicating agent.

If precedence order must be preserved, `distinct()` plus a list collector is more suitable than switching to a Set, which promises no iteration order.

## 5. Encounter Order Must Come from the Stream Source

The statement “`toUnmodifiableList` preserves order” must be understood precisely as **preserving encounter order when the source has an encounter order**. Not every stream has a guaranteed order.

### Stream from a List

~~~java
var source = List.of("C", "A", "C", "B");
var output = source.stream()
        .collect(Collectors.toUnmodifiableList());

System.out.println(output); // [C, A, C, B]
~~~

A List has indexed iteration order, so the pipeline carries a clear encounter order. Duplicate `C` elements remain at indices `0` and `2`.

### Stream from a HashSet

~~~java
// Do not predict a specific order from HashSet.
var source = new java.util.HashSet<>(List.of("C", "A", "B"));
var output = source.stream()
        .collect(Collectors.toUnmodifiableList());
~~~

`HashSet` does not guarantee iteration order. The resulting list has the order produced by the stream on that run, but **there is no stable source order to preserve**. Changing the JVM or implementation can yield a different order. This is not a collector bug.

### Stream with Order Constraint Explicitly Dropped

~~~java
var source = List.of("C", "A", "B");
var unordered = source.stream().unordered()
        .collect(Collectors.toUnmodifiableList());
~~~

`unordered()` lets the stream drop its encounter order constraint. Do not write tests expecting `[C, A, B]` when the contract has waived ordering.

### Sorting Before Collecting

~~~java
var source = List.of("B", "A", "B", "C");
var sorted = source.stream()
        .sorted()
        .collect(Collectors.toUnmodifiableList());

System.out.println(sorted); // [A, B, B, C]
~~~

`sorted()` establishes order via natural ordering or a comparator. It **does not remove duplicates**: both `B`s remain. The result has a deterministic order because of the **sort step**, not because the collector sorts on its own.

## 6. Do Parallel Streams Still Preserve Duplicates?

Yes. When using `parallel()` with an **ordered stream** and `Collectors.toUnmodifiableList()`, the collector produces a list following the stream's encounter order by contract, even though element processing may happen across multiple threads.

~~~java
var source = List.of("A", "B", "A", "C", "A");

var serial = source.stream()
        .collect(Collectors.toUnmodifiableList());

var parallel = source.parallelStream()
        .collect(Collectors.toUnmodifiableList());

System.out.println(serial);   // [A, B, A, C, A]
System.out.println(parallel); // [A, B, A, C, A]
~~~

**Do not confuse processing order with result order.** In a parallel pipeline, the order of intermediate processing calls may differ from encounter order. Yet the collector's result preserves encounter order as long as the stream context retains an ordering constraint.

Therefore, do not use `System.out.println` or side effects inside `map`/`peek` to guess the final list's order; side effects in a parallel stream can appear in a different execution order. Avoid mutating shared mutable state inside `map`/`filter` without proper synchronization.

### When `unordered()` Drops the Constraint

~~~java
var values = List.of("A", "B", "A");
var unorderedResult = values.parallelStream()
        .unordered()
        .collect(Collectors.toUnmodifiableList());
~~~

The collector still collects emitted elements, including duplicates, but there is no guarantee to preserve `A, B, A` in original order once you explicitly removed the ordering requirement.

### Should You Use Parallel Just to Collect a List?

No. `parallel()` does not automatically improve performance: splitting/combining overhead and source characteristics, data size, and transformations determine efficiency. Only use it when workload and measurements show a benefit—never to change duplicate rules.

## 7. Unmodifiable Result Does Not Mean Deep Copy

`toUnmodifiableList` returns a list that rejects structural modifications:

~~~java
var result = List.of("A", "A").stream()
        .collect(Collectors.toUnmodifiableList());

// If executed, the following throws UnsupportedOperationException:
// result.add("B");
~~~

This does not affect existing elements, including duplicate occurrences, and **does not automatically make objects inside immutable**.

~~~java
// Illustration: class Box is a mutable object.
static final class Box {
    String label;
    Box(String label) { this.label = label; }
}

// Inside a method of the same class:
var box = new Box("old");
var result = java.util.stream.Stream.of(box, box)
        .collect(java.util.stream.Collectors.toUnmodifiableList());

box.label = "new";

System.out.println(result.size());          // 2
System.out.println(result.get(0).label);    // new
System.out.println(result.get(1).label);    // new
System.out.println(result.get(0) == result.get(1)); // true
~~~

The List has **2 positions referencing the same object**. Mutating the object changes the value observed at both positions. However, you still cannot add, remove, or replace elements through the resulting list.

If an application needs completely stable data for reports or caches, prefer immutable elements like `String`, `record` types containing only immutable components, or copy object state appropriately before collecting. Note that `record` does not automatically deep-copy mutable reference fields either.

### Mutating the Source After `collect` Finishes

~~~java
var source = new java.util.ArrayList<>(List.of("A", "A"));
var result = source.stream()
        .collect(Collectors.toUnmodifiableList());

source.add("B");
source.remove(0);

System.out.println(source); // [A, B]
System.out.println(result); // [A, A]
~~~

The result is a list of elements collected when the stream ran. **Structural changes to the source after the terminal operation** do not automatically add or remove elements in the result. This differs from a live view like `Collections.unmodifiableList(source)`, which can reflect source changes.

**Concurrency caution:** Do not treat `collect(...)` as an atomic transactional snapshot of a mutable source being concurrently modified by other threads. If a consistent snapshot is needed, ensure proper synchronization with writers.

## 8. `null` Values Are Rejected — Do Not Confuse with Duplicates

`Collectors.toUnmodifiableList()` **does not accept null**. If the stream feeds a null element to the collector, the terminal operation throws `NullPointerException`:

~~~java
// Snippet illustrating a runtime error.
java.util.stream.Stream.of("A", null, "A")
        .collect(Collectors.toUnmodifiableList()); // NullPointerException
~~~

Duplicate `"A"` is completely valid; the problem is the **`null` element**, not the repetition count.

If input data can contain null, decide your policy before collecting:

~~~java
// Drop null elements when business rules permit:
var input = java.util.Arrays.asList("A", null, "A");

var result = input.stream()
        .filter(java.util.Objects::nonNull)
        .collect(Collectors.toUnmodifiableList());

System.out.println(result); // [A, A]
~~~

Both `"A"` values are kept; only null is dropped. Do not automatically discard null when null carries business meaning that must be preserved; in that case, pick a structure/mechanism whose contract supports null appropriately.

### Difference from `Stream.toList()` on Java 17+

Since Java 16, `Stream.toList()` also returns an unmodifiable list and preserves encounter order if present. However, **it is a different API**:

- `stream.collect(Collectors.toUnmodifiableList())`: available since **Java 10**, a collector that rejects null.
- `stream.toList()`: available since **Java 16**, allows null elements per the operation's contract without the null-prohibition of the collector above.
- Both keep duplicate occurrences, and you must not infer from the word “unmodifiable” that they remove duplicates.
- `Collectors.toList()`: available since Java 8, yet **does not guarantee result mutability**; do not use it when an API must guarantee an unmodifiable list.

Java 17+ example:

~~~java
var data = java.util.Arrays.asList("A", null, "A");

// Valid with Stream.toList() on Java 17:
var allowNull = data.stream().toList();
System.out.println(allowNull); // [A, null, A]

// Passing the same data to Collectors.toUnmodifiableList()
// will cause a NullPointerException.
~~~

Decide based on actual null requirements, target Java version, and the API needed; do not swap this collector for another API solely because the names sound similar.

## 9. Complete Java 17+ Program with Exact Stdout

The runnable file below illustrates keeping duplicates, preserving encounter order, pipeline transformations, source independence, parallel streams, Set comparison, and rejection of null/mutation. Every printed result has either a guaranteed order or is a membership check.

Save the file with the exact name **`UnmodifiableListDuplicatesDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class UnmodifiableListDuplicatesDemo {

    static final class Box {
        private String label;

        Box(String label) {
            this.label = label;
        }

        void rename(String label) {
            this.label = label;
        }

        String label() {
            return label;
        }
    }

    public static void main(String[] args) {
        var source = new ArrayList<>(
                List.of("LOGIN", "LOGIN", "VIEW", "LOGIN")
        );

        var result = source.stream()
                .map(String::toLowerCase)
                .collect(Collectors.toUnmodifiableList());

        System.out.println("list=" + result);
        System.out.println("size=" + result.size());
        System.out.println("loginCount="
                + Collections.frequency(result, "login"));
        System.out.println("firstLogin=" + result.indexOf("login"));
        System.out.println("lastLogin=" + result.lastIndexOf("login"));

        source.add("LOGOUT");
        System.out.println("afterSourceEdit=" + result);

        Set<String> uniqueSet = result.stream()
                .collect(Collectors.toUnmodifiableSet());
        System.out.println("setSize=" + uniqueSet.size());
        System.out.println("setContainsLogin="
                + uniqueSet.contains("login"));

        var uniqueList = result.stream()
                .distinct()
                .collect(Collectors.toUnmodifiableList());
        System.out.println("distinct=" + uniqueList);

        var parallelResult = source.parallelStream()
                .map(String::toLowerCase)
                .collect(Collectors.toUnmodifiableList());
        System.out.println("parallel=" + parallelResult);

        var box = new Box("old");
        var boxes = Stream.of(box, box)
                .collect(Collectors.toUnmodifiableList());

        box.rename("new");
        System.out.println("boxCount=" + boxes.size());
        System.out.println("boxValues="
                + boxes.get(0).label() + "," + boxes.get(1).label());
        System.out.println("sameBox="
                + (boxes.get(0) == boxes.get(1)));

        try {
            result.add("new");
        } catch (UnsupportedOperationException expected) {
            System.out.println("mutationRejected=true");
        }

        try {
            Stream.of("A", null, "A")
                    .collect(Collectors.toUnmodifiableList());
        } catch (NullPointerException expected) {
            System.out.println("nullRejected=true");
        }

        var withNull = Arrays.asList("A", null, "A").stream().toList();
        System.out.println("streamToList=" + withNull);
    }
}
~~~

Compile and run commands using JDK 17 or later supporting `--release 17`:

~~~bash
javac --release 17 UnmodifiableListDuplicatesDemo.java
java UnmodifiableListDuplicatesDemo
~~~

**Exact stdout:**

~~~text
list=[login, login, view, login]
size=4
loginCount=3
firstLogin=0
lastLogin=3
afterSourceEdit=[login, login, view, login]
setSize=2
setContainsLogin=true
distinct=[login, view]
parallel=[login, login, view, login, logout]
boxCount=2
boxValues=new,new
sameBox=true
mutationRejected=true
nullRejected=true
streamToList=[A, null, A]
~~~

### Checking Each Result

1. `map(String::toLowerCase)` converts content to lowercase without changing element count: still `[login, login, view, login]`, four positions, and three `login` occurrences.
2. `Collections.frequency(result,"login")` equals `3`; `indexOf` returns `0` and `lastIndexOf` returns `3`.
3. `source.add("LOGOUT")` happens **after** collecting, so `result` does not gain the element; it retains its original four values.
4. `toUnmodifiableSet` from `result` has only two distinct values: `login` and `view`. The program prints `size` and `contains` rather than printing the set, avoiding reliance on an unguaranteed iteration order.
5. `distinct()` on the list's ordered stream drops repeated `login` copies, keeping `[login, view]` in first-appearance order.
6. `source.parallelStream()` is still an ordered stream from `ArrayList`, so the collector returns five elements in encounter order, including `logout` added to `source` before the second stream ran.
7. Both positions in `boxes` reference **the same `Box` object**; changing the label to `new` affects both, without changing element count or list unmodifiability.
8. Mutator `result.add` throws `UnsupportedOperationException`; the collector receiving null throws `NullPointerException`.
9. Java 17+'s `Stream.toList()` retains a null element in this example, showing it **does not share `toUnmodifiableList`'s null policy**.

The program uses no unguaranteed iteration order to produce stdout. The illustrative error snippets from the theory sections are not placed directly in `main`, except calls wrapped in `try/catch`.

## 10. Comparing List Collection Approaches

| Syntax | Available since Java | Duplicates | Order | Result mutability | Null |
| --- | --- | --- | --- | --- | --- |
| `collect(Collectors.toUnmodifiableList())` | **10** | Kept | Preserves encounter order if present | Unmodifiable | Rejected |
| `collect(Collectors.toList())` | 8 | Kept | Preserves encounter order if present | **No guarantee** | Do not rely on a null policy without knowing source/collector |
| `stream.toList()` | **16** | Kept | Preserves encounter order if present | Unmodifiable | Allowed |
| `collect(Collectors.toCollection(ArrayList::new))` | 8 | Kept | Preserves encounter order if present | Mutable `ArrayList` | May contain null |
| `collect(Collectors.toUnmodifiableSet())` | **10** | **Deduplicated** | UNORDERED collector, no iteration order guarantee | Unmodifiable | Rejected |
| `stream.distinct().collect(Collectors.toUnmodifiableList())` | 10 | **Explicitly deduplicated** | Keeps first appearance if ordered stream | Unmodifiable | After `distinct`, still rejects null |

**Do not confuse with `List.copyOf(source)`:** that is a static factory on `List` taking an existing `Collection` (since Java 10), returning an unmodifiable list preserving elements in iteration order. `Collectors.toUnmodifiableList()` is a **collector** for a stream pipeline. Both keep duplicates and reject null, yet apply at different points in processing.

Equivalent example in terms of **value** when input is a null-free list:

~~~java
var source = List.of("A", "A", "B");

var viaCollection = List.copyOf(source);
var viaStream = source.stream()
        .collect(Collectors.toUnmodifiableList());

System.out.println(viaCollection.equals(viaStream)); // true
~~~

List `equals` compares elements in order. Do not rely on `viaCollection == viaStream` or a specific implementation class; content equality is what should be verified.

## 11. Common Mistakes and How to Fix Them

| Misconception / Mistake | Reason | Correct Approach |
| --- | --- | --- |
| “`toUnmodifiableList` removes duplicates because it is unmodifiable” | Unmodifiable only restricts list mutators, not duplicates | Use a list if occurrence counts matter; deduplicate intentionally |
| “Two identical `LOGIN` events count as one” | `List` preserves every position; `size` and `frequency` reflect occurrence counts | Handle according to business rules for events/frequencies |
| Using `toUnmodifiableSet` instead of `toUnmodifiableList` to be “read-only” | Set drops duplicates and does not guarantee order, losing information | Use a list collector when order and duplicates matter |
| Seeing `map` produce equal values and thinking the collector merges them | `map` can create new duplicates without filtering them | Add `distinct()` if genuinely needed |
| Using `distinct` and being surprised occurrences are missing | `distinct` itself intentionally removes duplicates | Omit `distinct` if data must retain every occurrence |
| Assuming order is fixed even when streaming a HashSet | Source has no reliable encounter order | Sort explicitly or stream from an ordered collection |
| Assuming parallelism breaks ordered list collector results | `toUnmodifiableList` must preserve encounter order when present | Distinguish result order from element processing timing |
| Thinking `toUnmodifiableList` allows null like every other list | This collector actively rejects null | Filter/replace null before collecting, or pick an API matching requirements |
| Thinking `Collectors.toList()` always returns a mutable `ArrayList` | Javadoc guarantees neither implementation nor mutability | To guarantee mutability, use `toCollection(ArrayList::new)` |
| Thinking unmodifiable means deeply immutable | Mutable elements can still change state | Use immutable value objects or defensively copy elements |
| Thinking the result is a live view of the original collection | The collected list does not track later structural source changes | Re-collect if a fresh snapshot is needed; live view is a different contract |
| Relying on identity or concrete implementation class | API guarantees no concrete implementation | Program to `List<T>` and data content |

### When Does the Result Not Keep Duplicates?

Only when **elements do not reach the collector** or **the pipeline explicitly removes duplicates**. For instance, `filter` can drop some occurrences; `distinct` removes equal elements; `limit` takes only the first few elements; `sorted` only changes order and does not deduplicate. The `toUnmodifiableList` collector has no secret “unique” option.

If business logic needs **occurrence counts while avoiding storing a huge list**, you can model it with a frequency map instead. Example:

~~~java
var values = List.of("A", "B", "A");
var counts = values.stream()
        .collect(Collectors.groupingBy(
                java.util.function.Function.identity(),
                Collectors.counting()
        ));

System.out.println(counts.get("A")); // 2
~~~

This is an intentional key-grouping and counting aggregation, not equivalent to an order-preserving list. Do not change the model if order or individual occurrence positions still need to be kept.

## 12. Project Application Checklist

1. **Identify data requirements:** does every occurrence matter or only membership? If frequency and order matter, List is the natural choice.
2. **Check the stream source:** does it have an encounter order? With `List.stream()` or `Stream.of(...)`, yes; with unordered collections or pipelines using `unordered()`, do not assume a fixed output order.
3. **Check intermediate operations:** `map` can create additional equal values; `filter`/`distinct`/`limit` can change element count. The collector itself merely collects what reaches it.
4. **Choose the collector for the requirement:** `toUnmodifiableList` for an unmodifiable list retaining duplicates; `toUnmodifiableSet` for unique membership without ordering needs.
5. **Handle null before collecting:** decide whether to filter, replace, error out, or pick an API allowing null; `toUnmodifiableList` rejects null.
6. **Distinguish mutable from unmodifiable:** if subsequent steps must add/edit the list, `toUnmodifiableList` is unsuitable; consider `toCollection(ArrayList::new)`.
7. **Evaluate element data:** an unmodifiable list can still hold mutable objects or point to the same instance multiple times. If a deeply immutable contract is needed, handle it separately.
8. **Evaluate concurrency:** if a mutable source can be modified concurrently, design thread-safety and consistent snapshots rather than expecting the collector to handle it.
9. **Test against the right target:** on Java 10–15 use `collect(Collectors.toUnmodifiableList())`; if targeting Java 16+ you may also consider `Stream.toList()` with the null differences noted.
10. **Write proper tests:** assert `List.equals`, `size`, `get`, `indexOf`, or `Collections.frequency`. Do not check only `contains` if duplicates are an important requirement.

### Self-Check

**Question 1.** What is `Stream.of("A","A","B").collect(Collectors.toUnmodifiableList())`'s `size()`?

**Answer:** `3`, with data `[A, A, B]`; duplicates are not removed.

**Question 2.** With the same stream using `toUnmodifiableSet()`, what is `size()`?

**Answer:** `2`. The Set retains two distinct values; iteration order is not guaranteed.

**Question 3.** What does `Stream.of("a","A").map(String::toUpperCase).collect(Collectors.toUnmodifiableList())` return?

**Answer:** `[A, A]`; `map` produces two equal elements, and the collector keeps both.

**Question 4.** Does `Stream.of("A",null,"A").collect(Collectors.toUnmodifiableList())` return a list containing null?

**Answer:** No. The terminal operation throws `NullPointerException` because the collector rejects null.

**Question 5.** Is the result of `toUnmodifiableList` always in the order elements were produced during parallel execution?

**Answer:** Do not infer from processing-time order. The result follows **encounter order if the stream is ordered**, while intermediate processing in parallel may run concurrently out of that order.

**Question 6.** If you want an unmodifiable list keeping only one `"A"` from `[A,B,A]`, what should you write?

**Answer:** Use `source.stream().distinct().collect(Collectors.toUnmodifiableList())` with an ordered source; the result is `[A,B]`. `distinct` itself removes duplicates.

**Question 7.** When a mutable source is modified after `collect` finishes, does the resulting list update automatically?

**Answer:** Not for structural changes to the source. However, referenced mutable element objects can continue changing state.

**Question 8.** Can `var result = source.stream().collect(Collectors.toUnmodifiableList());` be called deeply immutable?

**Answer:** No. `var` is only local-variable type inference; the collector produces an unmodifiable List, but does not automatically deep-copy element objects.

## 13. Standard Documentation Still Applicable Today

- [Oracle Java SE 25 — Collectors API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): `toUnmodifiableList()` collects elements in encounter order, returns an unmodifiable List, rejects null, has `Since: 10`; `toUnmodifiableSet()` drops duplicates and is an UNORDERED collector.
- [Oracle Java SE 26 — Collectors API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): confirms these collector contracts continue to apply in newer JDKs.
- [Oracle JDK 25 — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): how to use `toUnmodifiableList`/`toUnmodifiableSet` collectors, mutable element limitations, and Set iteration order.
- [Oracle Java SE 25 — List API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): List is an ordered collection allowing duplicates; unmodifiable results do not automatically make element objects immutable.
- [Oracle Java SE 25 — Stream API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): `Stream.toList()` since Java 16 creates an unmodifiable list in encounter order if present; see differences with the collector.
- [Oracle Java SE 25 — Collections.frequency](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#frequency(java.util.Collection,java.lang.Object)): counts how many times an element appears in a collection, useful when testing duplicates.

**Key takeaway:** `Collectors.toUnmodifiableList()` **keeps all duplicate occurrences**, preserves the stream's encounter order if present, and returns an unmodifiable list. To remove duplicates, you must do so **intentionally** with `distinct()` or switch to a Set (while accepting changes to ordering and count contracts). Do not confuse unmodifiability with element uniqueness.