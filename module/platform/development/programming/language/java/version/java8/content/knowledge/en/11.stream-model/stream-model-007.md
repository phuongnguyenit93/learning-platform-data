# Do Not Interfere with the Source During Processing — Stream Non-Interference (Java 8)

## 1. Problem to Solve

In the Java Stream API, a **stream pipeline** draws elements from a **data source** (such as a `List`, `Set`, array, generator, or I/O source), passes them through operations like `filter` and `map`, and runs a **terminal operation** such as `collect`, `count`, `sum`, or `forEach`.

The core rule of this lesson is **non-interference**: behavioral functions passed to a typical stream **must not modify or cause modification of the stream's data source while the pipeline is executing**. This rule applies to **both sequential and parallel streams**, not just `parallelStream()`.

**Flawed design** example:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh"));
names.stream().forEach(name -> names.add(name)); // DO NOT DO THIS.
```

This code is **intentionally wrong**, meant for analysis rather than as a recommended runnable example. While traversing an `ArrayList`, the callback structurally modifies the source `ArrayList` itself; the program may throw `ConcurrentModificationException`, produce wrong results, or behave differently depending on implementation and timing. **Do not treat a specific exception as a guaranteed outcome.**

Lesson objectives:

1. Identify the **stream source** and pipeline execution boundaries.
2. Accurately understand non-interference and how it differs from **statelessness**, **side effects**, and **immutability**.
3. Know why modifying the source inside `map`, `filter`, `peek`, or `forEach` callbacks is dangerous.
4. Distinguish modifying the source **before**, **during**, and **after** a terminal operation; understand lazy traversal and late-binding.
5. Understand the exception for concurrent stream sources with `Spliterator.CONCURRENT`, without assuming all synchronized collections are safe.
6. Choose proper alternatives: **pure pipelines**, `collect`, `groupingBy`, `removeIf` outside the stream, creating a **snapshot**, or managing synchronization/source contracts.
7. Interpret results accurately when using parallel streams, short-circuiting, `forEach`, and `peek`.
8. Test and debug streams to avoid race conditions, unexpected mutations, and false assumptions about `ConcurrentModificationException`.

**Scope:** Java 8 rules still hold in modern Java. This lesson uses current knowledge and APIs rather than obsolete or legacy mechanisms. The complete program below compiles with `--release 8` on JDKs supporting that target and runs on JDK 17+.

## 2. Distinguishing the Source and the Pipeline

Example:

```java
List<String> source = new ArrayList<>(Arrays.asList("a", "bb", "ccc"));
Stream<Integer> lengths = source.stream()
        .filter(s -> s.length() >= 2)
        .map(String::length);
List<Integer> result = lengths.collect(Collectors.toList());
```

This is an illustrative snippet inside a method, with appropriate imports from `java.util` and `java.util.stream`.

- **`source`** is the collection **holding the data**.
- **`source.stream()`** creates a stream backed by that collection.
- **`filter`**, **`map`** are *intermediate operations*, building the pipeline **lazily**.
- **`collect`** is the *terminal operation* and builds the **resulting collection**, containing `[2,3]` in this example.

Calling `filter` or `map` does not itself mutate the source collection. However, the callbacks you supply are still ordinary Java code and **are capable of mutating data if you write them that way**. The Stream API does not automatically turn callbacks into pure functions.

**Working definition:** for an ordinary non-concurrent source, a callback is **interfering** if it modifies or causes modification of the source data while the stream is executing. For example, `source.remove(...)` inside `filter` is interfering; calling another method that ends up invoking `source.add(...)` is also interfering.

## 3. During Which Exact Window Must the Source Remain Stable?

For a typical stream pipeline, **execution time** begins when the **terminal operation** is called and ends when the terminal operation completes. The two "escape hatches" `iterator()` and `spliterator()` transfer traversal control to the caller, so access windows must be reasoned about according to that traversal.

```text
Collection / array / source
        │
        ├── stream()       Create stream
        ├── filter(...)    Define stage, lazy
        └── map(...)       Define stage, lazy
                 │
                 ▼
          terminal operation
               START
        [non-concurrent source
         must not be modified during traversal]
                END
                 │
                 ▼
           Produced result
```

**Distinguish three moments:**

| Time of Source Modification | Assessment |
| --- | --- |
| **Before the terminal operation**, while the pipeline has not traversed yet | With *well-behaved* sources such as streams from standard JDK collections, source changes prior to terminal execution **may be reflected** in the data the stream traverses. Do not assume every stream takes an early snapshot. |
| **While the terminal operation is running** | For ordinary non-concurrent sources, **violates non-interference** and can cause errors or unreliable results. |
| **After the terminal operation completes** | The source may be modified per the collection's contract; materialized results do not auto-update, and to process the new source create a **new stream**. |

Example from the Java specification for a *late-binding* JDK collection source:

```java
List<String> items = new ArrayList<>(Arrays.asList("one", "two"));
Stream<String> stream = items.stream();
items.add("three"); // Before terminal; for this source, may be observed.
String joined = stream.collect(Collectors.joining(" "));
System.out.println(joined); // one two three
```

This is illustrative code **inside a method**, with imports `List`, `ArrayList`, `Arrays`, `Stream`, `Collectors`. **Do not infer that every stream automatically snapshots its source at `stream()`**. File streams, custom spliterators, caches, or concurrent sources may behave differently; read the source's contract.

More importantly: **do not assume late binding grants permission to modify the source during the terminal operation**. When changes are allowed versus when the pipeline pulls data are two separate concerns.

## 4. Common Forms of Interference

### 4.1. Adding Elements While Traversing

```java
List<Integer> list = new ArrayList<>(Arrays.asList(1, 2, 3));
list.stream().forEach(n -> list.add(n)); // Wrong: mutating the source list itself.
```

`forEach` is still a terminal operation; it does not grant permission to modify a source `ArrayList` while traversing it. Even in a single-threaded program, this can violate the rule.

### 4.2. Removing Elements Inside `filter`

```java
List<String> source = new ArrayList<>(Arrays.asList("A", "B"));
source.stream()
        .filter(s -> {
            if (s.equals("A")) source.remove(s); // Wrong.
            return true;
        })
        .count();
```

This is also an **intentionally wrong** example. Another issue is that `count()` is allowed to optimize the pipeline in appropriate situations, so **there is no guarantee a side-effecting `filter` callback will even be called if unnecessary to compute the result**. Never rely on side effects in an intermediate operation for mandatory mutations.

### 4.3. Modifying the Source Indirectly Through Another Method

```java
source.stream().map(s -> {
    auditAndAddToSource(s); // If this method mutates source: interfering.
    return s.toUpperCase();
}).collect(Collectors.toList());
```

This is **illustrative pseudocode** with a hypothetical `auditAndAddToSource` method; it is not standalone Java. Non-interference cares about the **effect on the source**, not just which API names appear directly in the callback.

### 4.4. Another Thread Modifying the Source While the Stream Runs

Even if callbacks are pure, another thread calling `source.add(...)` while the current thread traverses an `ArrayList` still causes interference. Data races or inconsistent traversal do not vanish simply because the stream code uses a clean `map(String::trim)`.

**Principle:** for non-concurrent sources, all actors capable of modifying the source must respect the **traversal window**, not just lambdas inside the pipeline.

## 5. What Can Happen Upon Violation?

Java Streams do not promise "modifying a source during a pipeline will definitely throw `ConcurrentModificationException`." For non-concurrent sources, documented possibilities include:

- Throwing `ConcurrentModificationException` or another exception.
- Skipping or duplicating data, leading to wrong results.
- Observing inconsistent data due to races or update timing.
- No exception thrown yet behavior still violates the contract.
- For certain sources/pipelines, optimizations may prevent side-effecting callbacks **from being called**.

`ConcurrentModificationException` typically occurs via the *fail-fast* mechanism of certain collections/iterators, which is a **best-effort bug-detection aid**, not synchronization and not a safety guarantee. Never rely on:

```java
try {
    source.stream().forEach(...);
} catch (ConcurrentModificationException e) {
    // "Controlling" concurrency via exceptions: flawed design.
}
```

This is an **anti-pattern**, not valid error handling. If consistency is needed, use proper data design or synchronization, not exceptions as locks.

## 6. Non-Interference Differs from Statelessness and Side Effects

Three concepts are frequently conflated:

| Concept | Requirement / Warning | Example |
| --- | --- | --- |
| **Non-interference** | Callbacks must not modify a non-concurrent stream source during execution | Do not call `source.add` from `filter` or `forEach` |
| **Stateless behavioral parameter** | Callback result must not depend on **shared mutable state** changing while the pipeline runs | `n -> n * n` instead of using a shared counter |
| **Side effect** | Callback affects state outside the computation, e.g., logging, I/O, mutating variables or objects | `System.out.println(n)`, `counter.incrementAndGet()` |

A side-effecting callback is **not necessarily** interfering if it only writes logs without modifying the **source**. Still, side effects carry risks regarding thread safety, ordering, and whether the callback is actually invoked.

Example that **does not mutate the source yet still has shared mutable state**:

```java
List<Integer> seen = new ArrayList<>();
numbers.parallelStream()
        .filter(n -> {
            seen.add(n); // Does not mutate numbers, yet races on seen.
            return true;
        })
        .count();
```

This is an **intentionally wrong pattern**. `seen` is not the source `numbers`, so this bug falls under **statefulness/thread safety**, not strictly source interference. `ArrayList` is not safe for concurrent writes from multiple threads; moreover, `count()` can optimize without calling every callback.

**Solution:** to produce a result, use `collect`; to count, use `count`; to aggregate, use `reduce`, `sum`, or an appropriate collector.

## 7. The Right Approach: Let Streams Produce Results Without Mutating the Source

### 7.1. Transforming into a New Collection

```java
List<String> transformed = source.stream()
        .filter(s -> s.length() > 2)
        .map(String::toUpperCase)
        .collect(Collectors.toList());
```

This is a snippet inside a method, where `source` is a `List<String>`. The pipeline neither removes nor adds elements in `source`. `collect` materializes the **result collection**. `Collectors.toList()` **makes no promise** on concrete List type or mutability, even if an implementation returns `ArrayList`.

If a specific new `ArrayList` is needed:

```java
List<String> copy = source.stream()
        .map(String::trim)
        .collect(Collectors.toCollection(ArrayList::new));
```

This is a collector designed to create a target collection, rather than a callback manually invoking `source.add` during processing.

### 7.2. Computing Aggregations with Collectors

```java
Map<String, Long> counts = people.stream()
        .collect(Collectors.groupingBy(Person::department, Collectors.counting()));
```

This is a snippet inside a method with an assumed `Person` class and `department()` method. It shows how grouping builds a result map instead of `forEach` arbitrarily mutating a shared `HashMap`, especially in parallel streams.

If a specific ordered map structure is needed, you can supply a map factory like `TreeMap::new` matching the `groupingBy` signature. Do not rely on `HashMap` iteration order when there is no contract.

### 7.3. If You Want to Mutate the Source Collection Itself, Do It Outside the Stream

If the business requirement is to **remove elements from the source List**, use the collection API directly:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "", "Binh"));
names.removeIf(String::isEmpty); // Remove outside stream traversal.
```

`Collection.removeIf` has been supported since Java 8 and remains in use today. It is a **Collection mutation operation**, unlike manually calling `remove` inside a `names.stream()` callback. Never run `removeIf` concurrently with a pipeline traversing that same source collection.

Similarly, if you want to update each `List` element in place, look at `List.replaceAll` per the `List` contract, or use a loop/iterator designed to support mutation when appropriate; never use a Stream pipeline as a structural source-mutation API.

## 8. Snapshot: Separating Data Being Read from Data That Can Change

When independent threads read and modify a source, a simple solution is creating a **snapshot** and processing that snapshot:

```java
List<String> snapshot = new ArrayList<>(source);
List<String> output = snapshot.stream()
        .filter(s -> !s.isEmpty())
        .map(String::toUpperCase)
        .collect(Collectors.toList());
```

This is a snippet inside a method. After creating `snapshot`, adding/removing elements on `source` does not alter the **structure** of `snapshot`.

**Important limitations:**

- `new ArrayList<>(source)` only creates a **shallow copy**: object elements may still be **the exact same references**. If another thread mutates an element object's state, a snapshot List does not itself keep object data immutable.
- Taking a snapshot of a concurrently modified collection **still requires proper synchronization/consistency design**. It is not automatically safe merely because the constructor accepts a Collection.
- If you want a truly stable snapshot, use **immutable element values** or deep-copy per domain contract, capturing the data at a consistent point.
- A List view like `Collections.unmodifiableList(source)` only blocks mutation **through the view**, not by the original owner modifying `source`; it is **not a snapshot**.
- `List.copyOf` (Java 10+) creates an unmodifiable List with its own semantics; it **does not automatically deep-copy** element objects. When targeting Java 8, use appropriate Java 8 APIs.

**Choosing a strategy:** if stable reads are required while the source keeps changing, decide whether updates can pause for copying, immutable snapshots can be used, event/queue designs fit, or a concurrent source with a clear contract is needed.

## 9. Verified Complete Program

Create the file **`StreamNonInterferenceDemo.java`**. The example uses a `List<Order>` with **Order immutable in its stored fields**, computes via non-mutating pipelines, saves a structural snapshot, and then updates the source **after** the first terminal operations complete. Finally, it processes the source again with a **fresh** stream to observe the updated result.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class StreamNonInterferenceDemo {
    static final class Order {
        final String customer;
        final int amount;
        Order(String customer, int amount) {
            this.customer = customer;
            this.amount = amount;
        }
    }

    public static void main(String[] args) {
        List<Order> orders = new ArrayList<>(Arrays.asList(
                new Order("An", 20),
                new Order("Binh", 40),
                new Order("An", 30),
                new Order("Chi", 5)));

        List<Order> snapshot = new ArrayList<>(orders);

        List<String> customers = orders.stream()
                .filter(order -> order.amount >= 20)
                .map(order -> order.customer)
                .distinct()
                .sorted()
                .collect(Collectors.toList());

        Map<String, Integer> totals = orders.stream()
                .collect(Collectors.groupingBy(
                        order -> order.customer,
                        TreeMap::new,
                        Collectors.summingInt(order -> order.amount)));

        System.out.println("customers=" + customers);
        System.out.println("totals=" + totals);
        System.out.println("originalSize=" + orders.size());

        // Change the source ONLY after each terminal operation has finished.
        orders.add(new Order("Duy", 10));

        System.out.println("snapshotSize=" + snapshot.size());
        System.out.println("currentSize=" + orders.size());
        System.out.println("snapshotSum=" + snapshot.stream()
                .mapToInt(order -> order.amount).sum());
        System.out.println("currentSum=" + orders.stream()
                .mapToInt(order -> order.amount).sum());
        System.out.println("parallelSum=" + orders.parallelStream()
                .mapToInt(order -> order.amount).sum());
    }
}
```

**Compile and run:**

```bash
javac --release 8 StreamNonInterferenceDemo.java
java StreamNonInterferenceDemo
```

`--release 8` is available on modern JDKs supporting Java 8 targets. If a very recent toolchain emits a *warning* about an older target, that is a compiler warning, not the program's stdout. You can also compile with `javac StreamNonInterferenceDemo.java` when targeting your active JDK.

**Program stdout:**

```text
customers=[An, Binh]
totals={An=50, Binh=40, Chi=5}
originalSize=4
snapshotSize=4
currentSize=5
snapshotSum=95
currentSum=105
parallelSum=105
```

### Line-by-Line Interpretation

- **`customers=[An, Binh]`**: `filter` keeps orders with `amount >= 20`, `map` selects customer, `distinct` removes duplicates, `sorted` imposes order. Every operation only reads Order fields; `orders` is untouched.
- **`totals={An=50, Binh=40, Chi=5}`**: `groupingBy` and `summingInt` build a new Map. `TreeMap::new` guarantees key order in output, avoiding reliance on unguaranteed `HashMap` order.
- **`originalSize=4`**: the first two pipelines neither added nor removed elements from the source list.
- **`snapshotSize=4`**: the structural snapshot was taken when the source held four Orders, so it still has four elements after adding a new Order to the original list.
- **`currentSize=5`**: `orders.add` ran after the first terminal operations; the original list now includes Order `Duy`.
- **`snapshotSum=95`**: the snapshot still contains Orders 20 + 40 + 30 + 5.
- **`currentSum=105`**: created a **fresh** stream from the updated source; total increases by 10.
- **`parallelSum=105`**: `mapToInt` only reads an immutable field, `sum()` is an appropriate terminal reduction; no shared accumulator variable mutated by callbacks. On the sample data, the result is still 105.

For business data with large numbers, `int` can overflow; choose `long`/`mapToLong` or an exact numeric type per contract. That does not alter the non-interference rule.

**Testing boundary:** the correct example has deterministic output. Examples **violating non-interference** in other sections are intentionally omitted from `main`, because one should not promise a fixed runtime error for out-of-contract behavior.

## 10. Concurrent Sources: A Conditional Exception, Not Blanket Immunity

The `java.util.stream` documentation notes one notable exception: streams backed by a **concurrent collection** designed to permit concurrent modification. Under the Stream contract, a concurrent source is identified when the source's **`Spliterator` reports the `Spliterator.CONCURRENT` characteristic**.

That means:

- The source may be **designed** to tolerate changes during traversal under **its own consistency semantics**.
- Results are normally **not a fixed snapshot** if the collection exposes concurrent updates via weak consistency.
- You cannot assume determinism for element count, order, or whether a concurrent update appears in the result.
- Lambdas should still be **stateless** and avoid shared mutable accumulators; a concurrent source **does not automatically make every callback thread-safe**.
- If the application needs a consistent snapshot or an exact versioned dataset, use an appropriate snapshot/coordination mechanism rather than merely picking a concurrent collection.

### `ConcurrentHashMap` Differs from `HashMap`

A stream from views of `ConcurrentHashMap` can have a concurrent source and weakly consistent traversal per that collection's contract. Conversely, a stream from `HashMap` does not become concurrent merely because `parallelStream()` was called.

**Remember:** `parallelStream()` changes how the pipeline runs; **it does not change the thread safety of the source collection**.

### `Collections.synchronizedList` Is Not Equivalent to `Spliterator.CONCURRENT`

A `List` wrapped with `Collections.synchronizedList` locks individual method calls per the wrapper's contract, yet **that does not mean arbitrary stream traversal over that List may occur concurrently with arbitrary mutations**. For consistent traversal/iteration, collection docs generally require **external synchronization** across the entire traversal using the shared lock.

Do not assume wrapping `synchronized` around one callback suffices; when mutations happen concurrently elsewhere, the same locking protocol must cover both reading/traversal and writing. With parallel streams, lock coordination is complex and can ruin performance, so consider a snapshot or a proper concurrent data structure.

### Still Avoid Self-Mutating Even Concurrent Sources Unnecessarily

Even when a source permits concurrent modification, a callback modifying the very source it traverses can yield logic that is hard to reason about, such as spawning new elements mid-traversal or obscuring termination conditions. Collection-contract exceptions **do not make that design a good default**.

## 11. `forEach`, `peek`, and Side Effects: When Are They Permitted?

### `forEach` Is a Terminal Operation for Side Effects

Example:

```java
notifications.stream()
        .filter(Notification::isReady)
        .forEach(notification -> sender.send(notification));
```

This is an **illustrative snippet**, assuming `Notification` and `sender` are application-defined. `sender.send` has an external side effect (sending a notification). It **does not necessarily modify the `notifications` source**, so it does not automatically violate non-interference. Still, you must handle:

- duplicate delivery, retries, and exceptions per application contract;
- thread safety of `sender` if using parallel streams;
- ordering: parallel `forEach` **does not guarantee encounter order**;
- whether `sender.send` indirectly mutates the `notifications` collection.

If side effects require transactional exactly-once semantics, the Stream API alone provides no such guarantee; the system needs an appropriate business mechanism.

### `peek` Is Primarily for Observation/Debugging, Not Mandatory Logic

```java
long count = items.stream()
        .peek(System.out::println)
        .count();
```

This snippet illustrates inside a method. **There is no guarantee** `println` runs for every element: a Stream implementation can optimize `count()` using source size, skipping stages unnecessary for computing the result. Stream documentation explicitly states **side effects in behavioral parameters are not guaranteed to always execute**, aside from specific guarantees provided by operation contracts (such as terminal `forEach` and `forEachOrdered`).

Never use `peek` to persist data, record mandatory audits, or update business-decision variables.

### What Does `forEachOrdered` Solve?

`forEachOrdered` performs its action in **encounter order if the stream has encounter order**, even when the pipeline runs in parallel. It can incur coordination overhead and still does not legalize mutating the **source** during traversal. If the requirement is computing an ordered list, `collect` is usually easier to verify than arbitrary side effects.

## 12. Parallel Streams Require Even Clearer Data Boundaries

In parallel pipelines, callbacks may run across **multiple threads**, with no guarantee an element passes through stages on the same thread. Bugs involving shared mutable state surface much more readily.

Example to avoid:

```java
List<Integer> output = new ArrayList<>();
numbers.parallelStream()
        .map(n -> n * 2)
        .forEach(output::add); // Race on shared ArrayList.
```

This is an **intentionally wrong pattern**. Even though `output` is not the stream **source** (the source is `numbers`), updating a shared `ArrayList` from multiple threads is unsafe and order is not guaranteed. This is an example of **statefulness and data race**, distinct from **source interference**.

Change to:

```java
List<Integer> output = numbers.parallelStream()
        .map(n -> n * 2)
        .collect(Collectors.toList());
```

This is a replacement snippet; do not put both `output` declarations in the same scope. The Collector is managed by the Stream API per contract during accumulation. When you need a specific implementation or mutability, use an explicit collector.

If you only need the sum:

```java
long total = numbers.parallelStream()
        .mapToLong(Integer::longValue)
        .sum();
```

No shared `AtomicLong` is needed for callbacks to `addAndGet`. Atomics may prevent one kind of data race yet still cause contention and fail to fix source interference, ordering, or semantic correctness automatically.

**Parallel is not automatically faster than sequential.** For small datasets, splitting/merging overhead exceeds gains; benchmark on realistic workloads.

## 13. Mutable Objects in the Source: Add/Remove Differs from Mutating Element State

This is an advanced distinction worth making carefully.

Suppose `List<User>` holds `User` objects with mutable fields. Two kinds of mutation mean different things:

1. **Structural mutation of the source:** `users.add(...)`, `users.remove(...)`, `users.clear()` while the stream traverses `users`. With a non-concurrent `ArrayList` source, this is clearly **interference**.
2. **Mutation of an element object:** `user.setName(...)` inside a callback. This does not necessarily alter **the source collection's structure**, yet it is still a **side effect** that can break purity, surprise the source and other holders of the same objects, create races in parallel, and destabilize results if other stages read that state.

Example to avoid if the intent is producing new data:

```java
List<User> normalized = users.stream()
        .peek(user -> user.setName(user.getName().trim()))
        .collect(Collectors.toList());
```

This is **illustrative pseudocode** with an application-defined `User`. It mutates the state of the very objects inside `users` because the result normally contains **the same references**, not deep copies. Another component reading `users` will observe the mutation.

A clearer way is **creating new value objects** (if `User`'s contract allows):

```java
List<User> normalized = users.stream()
        .map(user -> new User(user.getName().trim()))
        .collect(Collectors.toList());
```

This is also illustrative code assuming a `User(String)` constructor exists. Each result element is a new object; the source keeps the old references. Still, for a deep snapshot, you must examine the **entire object graph**, not just one `String` field.

When business logic truly requires in-place mutation, write a loop with a clear policy, ensure no competing traversal exists, or use a dedicated mutation operation (like `List.replaceAll` outside a stream) instead of hiding side effects inside `peek`.

## 14. `count` Optimizations, Short-Circuiting, and Testing Side Effects

Even without modifying the source, using side effects to "prove" how many times a callback ran is a weak testing strategy.

For example:

```java
AtomicInteger seen = new AtomicInteger();
long count = source.stream()
        .peek(x -> seen.incrementAndGet())
        .count();
```

This illustrates inside a method, with an appropriate `AtomicInteger` and `source`. **Do not conclude that `seen.get() == count` is guaranteed by Java.** A pipeline with a known-size source and no intermediate operations changing element count can be optimized to return `count` without calling `peek`.

`findFirst`, `anyMatch`, `noneMatch`, and `limit` can also stop early or alter how many elements pass through a stage. That is valid stream behavior when computing a terminal result, not a "skipped element" bug to patch with mutations.

**Tests should verify results**, not use unguaranteed side effects as indicators that every element passed through a callback. When mandatory side effects are required per element, examine the contract of terminal `forEach` or `forEachOrdered` and design proper error handling, idempotency, and ordering.

## 15. Systematically Testing and Debugging Non-Interference

A test suite should separate the following categories of issues:

| Test Case | What to Verify |
| --- | --- |
| Pure pipeline | `filter`/`map`/`collect` output is right; source has no unintended mutation. |
| Re-run after terminal | Create a **new** stream from source; result reflects updated source state. |
| Snapshot | Snapshot has independent structure; mutable elements are properly controlled. |
| Concurrent modification | Test under load/multithreading to catch races, yet **never conclude no exception = contract compliance**. |
| Parallel reduction | Result matches sequential when operations have associative/appropriate semantics; no shared accumulator. |
| Ordered/unordered | Do not rely on parallel `forEach` order unless promised by contract. |
| Side-effect optimization | Do not expect `peek` to be fully called in `count` or short-circuiting pipelines. |
| Resource-backed streams | For `Files.lines` or I/O, ensure `close`/try-with-resources; unrelated to interference directly, yet vital for correctness. |
| Concurrent source contract | Inspect `Spliterator.CONCURRENT`, traversal/visibility semantics; decide if a snapshot is needed. |

### A Code Review Checklist

Before approving a stream pipeline, ask yourself:

1. **What is the source?** `List`, `Map`, array, file, or concurrent source?
2. **Who can modify the source** while the terminal operation is running? Could code in callbacks, listeners, other threads, or scheduled tasks do so?
3. **Do lambdas mutate captured state or element objects?** If yes, is that an allowed/controlled side effect or a source of races?
4. **What should the output be?** A new List, grouped Map, count, or I/O writes? Should a collector replace a shared mutable accumulator?
5. **Is a snapshot/consistency guarantee required?** If so, where are copy/synchronization boundaries?
6. **Does the source `Spliterator` have `CONCURRENT`?** If so, is weakly consistent behavior acceptable for the business case?
7. **Are tests verifying results rather than side-effect execution counts?** Avoid relying on callbacks that optimizations can omit.
8. **Is parallel actually needed?** If so, are callbacks and data thread-safe and stateless?

This check is especially helpful when refactoring a `for` loop into a stream: an earlier loop may have intentionally mutated a collection via an iterator or maintained step-by-step state; you cannot simply copy mutation logic into `stream().forEach(...)` and expect the contract to hold.

## 16. Common Pitfalls and Fixes Table

| Pitfall | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Modifying `ArrayList` inside `stream().forEach` | Violates non-interference on a non-concurrent source | Build result with `collect`, or mutate list **outside traversal** |
| Removing elements inside `filter` | Callback modifies the source currently being traversed | Use `filter` to build a new list, or `removeIf` directly outside stream |
| Thinking sequential streams are safe to mutate | Non-interference applies to sequential too | Do not mutate source while terminal runs |
| Thinking `parallelStream()` makes a collection thread-safe | Parallelism does not change source contract | Appropriate concurrent source, snapshot, or coordinated synchronization |
| Relying on `ConcurrentModificationException` as protection | Fail-fast is not a consistency/thread-safety mechanism | Design mutation boundaries and proper tests |
| Creating a stream early and treating it as a snapshot | Standard JDK sources can be late-binding | Take an intentional snapshot when needed |
| Using `Collections.unmodifiableList` as a snapshot | View does not stop the source owner from mutating the List | Create an independent copy per domain |
| Using `new ArrayList<>(source)` and assuming deep copy | Mutable element objects may be shared | Immutable values/appropriate deep copy |
| Using `peek` for mandatory audit logging | Side effects may be elided by optimization | Use terminal action/transaction or dedicated business API |
| Using a shared `ArrayList` in parallel `forEach` | Data race, lack of ordering | Use a collector or suitable result structure |
| Thinking `AtomicInteger` makes every pipeline right | Atomic handles one kind of race; doesn't prevent source interference or stateful semantics | Stateless operations/reductions |
| Thinking concurrent source = stable snapshot | Concurrent traversal has its own consistency semantics | Determine if snapshot/versioning is needed or weak consistency suffices |
| Mixing source mutation and result transformation in `map` | Hidden side effect, can alter input for other stages | Separate data transformation from state writes |
| Neglecting resource management on I/O-backed streams | Resources may stay open after terminal finishes | Try-with-resources for closable sources |

## 17. Self-Check Exercises with Answers

**1.** Does `list.stream().map(x -> x * 2).collect(toList())` automatically modify `list`?  
**No.** The pipeline only reads the source and builds a result. This assumes a pure callback as in the example.

**2.** Is `list.stream().forEach(x -> list.add(x))` valid if single-threaded?  
**No.** Non-interference applies to non-concurrent sources even in sequential streams.

**3.** Is `ConcurrentModificationException` always thrown when modifying a List inside a stream?  
**No.** There is no guarantee of complete detection or a single uniform failure mode.

**4.** Why might `peek(log).count()` not invoke `log`?  
**Because Java Streams may optimize counting** when enough information comes from the source and stages that do not affect the result need not execute.

**5.** Can a List be modified after a terminal `collect` completes?  
**Yes**, per the List contract; however, that change does not auto-update the prior result. To process the source again, create a new stream.

**6.** Can a source be modified before a terminal operation if a stream has already been created?  
**For well-behaved late-binding sources, yes**, and the change is reflected during traversal. Do not extrapolate this to every custom source.

**7.** Does `new ArrayList<>(source)` deep-copy element objects?  
**No.** It copies the collection structure and may still share object references.

**8.** Does `Collections.unmodifiableList(source)` guarantee an immutable snapshot?  
**No.** The view can reflect mutations made to the underlying List by its owner.

**9.** Does a concurrent source like `ConcurrentHashMap` mean stream results are guaranteed to reflect every latest update?  
**No.** You must check its consistency contract; it may have weak consistency rather than an atomic snapshot.

**10.** Should `parallelStream().forEach(sharedArrayList::add)` be used to gather results?  
**No.** That is a non-thread-safe shared mutable accumulator; use `collect`.

**11.** Does `forEach(System.out::println)` violate non-interference?  
**Not inherently**, since printing logs does not modify the source. However, ordering and exception/I/O side effects must be understood, especially in parallel.

**12.** If `map` calls `user.setName` on objects stored in the source, does the code keep the source immutable?  
**No.** It mutates element object state; this can affect other holders of the same references, causing side effects/races.

**13.** To remove empty elements from a List in place, what should you choose?  
Use `list.removeIf(String::isEmpty)` **outside stream traversal**, rather than manually calling `remove` inside `filter`/`forEach`.

**14.** To sum a List in parallel without a shared accumulator variable, what should you choose?  
`list.parallelStream().mapToLong(...).sum()` or a reduction matching the operation's mathematical properties.

**15.** Does `Collections.synchronizedList` automatically permit unbounded concurrent mutations while a stream traverses it?  
**No.** A synchronized wrapper does not equate to a concurrent Spliterator; external synchronization or a snapshot may still be required.

## 18. Conclusion and References

**Non-interference** is a foundational condition of Stream pipelines: **do not modify or cause modification of a non-concurrent stream source while the pipeline is executing**. This rule lets the Stream API organize traversal, fusion, parallelism, and optimizations under contract without guessing how the source might mutate mid-flight.

To write safe code, **keep callbacks non-interfering**, favor stateless transformations, use **`collect`/`reduce`/`sum`** over shared mutable accumulation, mutate collections with collection APIs at separate times, or operate on a **snapshot** with appropriate consistency. Distinguish source interference from side effects on other state, and rely on the concurrent-source exception only when you explicitly understand `Spliterator.CONCURRENT` and the source's consistency policy.

These principles apply to Java 8 and remain true in modern Java.

**Official references:**

- [Oracle Java SE — `java.util.stream` package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html): sections on *Non-interference*, *Stateless behaviors*, and *Side-effects*.
- [Oracle Java SE — `Stream` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): non-interfering parameters, pipeline optimization, `peek`, `count`, `forEach`.
- [Oracle Java SE — `Spliterator` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterator.html): `CONCURRENT`, `IMMUTABLE`, `ORDERED`, and `SIZED` characteristics.
- [Oracle Java SE — `Collection.removeIf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html#removeIf(java.util.function.Predicate)): modifying a Collection outside stream traversal.
- [Oracle Java SE — `Collectors` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): materializing/reducing instead of manual shared accumulation.
