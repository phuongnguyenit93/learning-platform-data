# Iterable.forEach and Iterator.forEachRemaining in Java 8

> **Topic:** Collection. `Iterable.forEach(Consumer)` and `Iterator.forEachRemaining(Consumer)` were added in Java 8 and remain current APIs. This lesson focuses on the traversal mechanism, cursor state, safe mutation, exceptions, and how to choose the API. The examples use Java 8 syntax and are compatible with JDK 17+.

## 1. Two Interfaces, Two Purposes

`Iterable<T>` describes a **source that can provide an iterator** via `iterator()`. `List`, `Set`, and many collections are `Iterable`. It also provides a default method:

```java
default void forEach(Consumer<? super T> action);
```

The default implementation is semantically equivalent to:

```java
for (T element : this) {
    action.accept(element);
}
```

That is, it performs the action on the elements of the `Iterable`, in iteration order if that order is defined. Exceptions from the action are propagated to the caller. `forEach` returns `void`, does not create a new collection, and does not itself return an aggregated value.

`Iterator<E>` manages **a cursor of a single traversal**:

```java
boolean hasNext();
E next();
default void forEachRemaining(Consumer<? super E> action);
default void remove();
```

`hasNext` indicates whether elements remain; `next` returns the next element and advances the cursor. `forEachRemaining` only performs the action on the **unconsumed part**. The default implementation is semantically equivalent to:

```java
while (hasNext()) {
    action.accept(next());
}
```

An implementation may override both default methods for optimization, so do not rely on internal loop execution details beyond the public contract.

## 2. The Most Important Difference: Where Does It Start?

```java
List<String> colors = Arrays.asList("red", "green", "blue");

// Traverse the collection:
colors.forEach(System.out::println);
// red
// green
// blue

// Traverse the remaining part of an existing iterator:
Iterator<String> it = colors.iterator();
String first = it.next(); // first = "red"
it.forEachRemaining(System.out::println);
// green
// blue

System.out.println(it.hasNext()); // false
```

`Iterable.forEach` operates on the source; for a typical `ArrayList`, each traversal can have a new iterator. `Iterator.forEachRemaining` uses the current iterator instance itself and **does not re-read what was already retrieved with `next()`**.

Diagram:

```text
Iterable<List<String>>
     |-- forEach(action) ----------------> all elements are traversed
     |
     |-- iterator() --> Iterator cursor
                              |
                              |-- next() --> consumes "red"
                              |
                              |-- forEachRemaining(action)
                                            --> "green", "blue"
```

An exhausted iterator cannot be "reset" by calling `forEachRemaining` again. With `ArrayList`, call `list.iterator()` to get a new traversal. However, the `Iterable` interface **does not guarantee that every source can replay the same data multiple times**; a custom data source may be single-use only.

## 3. Quick Comparison Table

| Feature | `Iterable.forEach` | `Iterator.forEachRemaining` |
| --- | --- | --- |
| Declared in | `java.lang.Iterable` | `java.util.Iterator` |
| Receiver | An `Iterable`, e.g., `List` | A specific `Iterator` already obtained from a source |
| Starting point | Elements of the `Iterable` in that call | Current position of the iterator |
| Can process after a `next()` call? | Does not depend on that external cursor | Yes; processes only the remaining part |
| Parameter | `Consumer<? super T>` | `Consumer<? super E>` |
| Return value | `void` | `void` |
| Order | In iteration order if defined | In the iterator's iteration order if defined |
| When action throws an exception | Propagates the exception to the caller | Propagates the exception; subsequent state of using the iterator is **unspecified** |
| Allowed to modify source from action? | No, unless the implementation specifies its own policy | No; including calling `iterator.remove()` in the action, unless a custom policy specifies otherwise |
| Runs in parallel by default? | No | No |

**Note:** `Map.forEach` and `Stream.forEach` are different APIs, even though they share the word `forEach`.

## 4. Lambdas, Method References, and Iteration Order

```java
List<String> names = Arrays.asList("An", "Binh", "Chi");

names.forEach(name -> System.out.println(name));
names.forEach(System.out::println);
```

`System.out::println` is a method reference compatible with `Consumer<String>`. `Consumer.accept` returns no business value. The JavaDoc requires actions to be performed in iteration order **if the source defines such an order**.

| Source | What order can you rely on? |
| --- | --- |
| `ArrayList` and `LinkedList` | List order |
| `LinkedHashSet` | Iteration order defined by the collection |
| `TreeSet` | Comparator or natural order |
| `HashSet` | No guaranteed iteration order |
| `CopyOnWriteArrayList` iterator | Order of the snapshot at creation time |
| `ConcurrentLinkedQueue` iterator | Weakly consistent under concurrent updates |

Do not write unit tests relying on the order of `HashSet.toString()` just because it happens to look the same across multiple runs.

### `return` Inside a Callback Is Not `break`

```java
names.forEach(name -> {
    if ("Binh".equals(name)) {
        return; // Only exits the current lambda invocation.
    }
    System.out.println(name);
});
// Prints "An", then "Chi".
```

To stop the entire loop when encountering `Binh`, use a loop:

```java
for (String name : names) {
    if ("Binh".equals(name)) break;
    System.out.println(name);
}
// Prints only "An".
```

Do not use `RuntimeException` as a "break trick" for normal processing. Choose a control structure that clearly expresses your intent.

## 5. When Is `Iterator.forEachRemaining` Especially Useful?

A practical case is needing special handling for a header or the first record:

```java
List<String> lines = Arrays.asList("HEADER", "row-1", "row-2");
Iterator<String> cursor = lines.iterator();

if (!cursor.hasNext()) {
    throw new IllegalArgumentException("Missing header");
}
String header = cursor.next();
if (!"HEADER".equals(header)) {
    throw new IllegalArgumentException("Invalid header");
}

cursor.forEachRemaining(row -> System.out.println("Process " + row));
// Process row-1
// Process row-2
```

The essence of the API: "I **already have** an iterator at a specific position; process all the rest." If you called `lines.forEach` instead, the header would be processed again from the beginning.

If the iterator is already exhausted, `forEachRemaining` no longer invokes the action. Calling `next()` when exhausted may throw `NoSuchElementException`.

## 6. Complete Java Program

The following program tests full traversal, remaining traversal, creating a new pass, removing via `Iterator`, predicate-based removal, and snapshot iterators. There are no thread races, so stdout is deterministic.

Create file `IterationActionsDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

public class IterationActionsDemo {
    public static void main(String[] args) {
        List<String> colors = new ArrayList<>(
                Arrays.asList("red", "green", "blue"));

        List<String> all = new ArrayList<>();
        colors.forEach(all::add);

        Iterator<String> cursor = colors.iterator();
        String consumed = cursor.next();
        List<String> remaining = new ArrayList<>();
        cursor.forEachRemaining(remaining::add);
        boolean exhausted = !cursor.hasNext();

        List<String> fresh = new ArrayList<>();
        colors.forEach(fresh::add);

        List<Integer> odds = new ArrayList<>(
                Arrays.asList(1, 2, 3, 4, 5, 6));
        Iterator<Integer> removing = odds.iterator();
        while (removing.hasNext()) {
            if (removing.next() % 2 == 0) {
                removing.remove();
            }
        }

        List<Integer> removeIfExample = new ArrayList<>(
                Arrays.asList(1, 2, 3, 4, 5, 6));
        removeIfExample.removeIf(n -> n % 2 == 0);

        CopyOnWriteArrayList<String> cow =
                new CopyOnWriteArrayList<>(Arrays.asList("A", "B"));
        Iterator<String> snapshot = cow.iterator();
        cow.add("C");
        List<String> snapshotValues = new ArrayList<>();
        snapshot.forEachRemaining(snapshotValues::add);

        List<String> nulls = Arrays.asList("a", null, "b");
        List<String> nullSafe = new ArrayList<>();
        nulls.forEach(x -> nullSafe.add(x == null ? "(null)" : x));

        System.out.println("Iterable.forEach: " + all);
        System.out.println("Consumed first: " + consumed);
        System.out.println("Iterator remaining: " + remaining);
        System.out.println("Cursor exhausted: " + exhausted);
        System.out.println("Fresh traversal: " + fresh);
        System.out.println("Iterator.remove odds: " + odds);
        System.out.println("removeIf odds: " + removeIfExample);
        System.out.println("Snapshot traversal: " + snapshotValues);
        System.out.println("CopyOnWrite current: " + cow);
        System.out.println("Null-safe traversal: " + nullSafe);

        if (!all.equals(Arrays.asList("red", "green", "blue"))
                || !consumed.equals("red")
                || !remaining.equals(Arrays.asList("green", "blue"))
                || !exhausted || !fresh.equals(all)
                || !odds.equals(Arrays.asList(1, 3, 5))
                || !removeIfExample.equals(Arrays.asList(1, 3, 5))
                || !snapshotValues.equals(Arrays.asList("A", "B"))
                || !cow.equals(Arrays.asList("A", "B", "C"))
                || !nullSafe.equals(Arrays.asList("a", "(null)", "b"))) {
            throw new AssertionError("Unexpected traversal result");
        }
        System.out.println("Checks passed.");
    }
}
```

Compile with JDK 17+ checking Java 8 compatibility:

```bash
javac --release 8 IterationActionsDemo.java
java IterationActionsDemo
```

Verified stdout on OpenJDK 24:

```text
Iterable.forEach: [red, green, blue]
Consumed first: red
Iterator remaining: [green, blue]
Cursor exhausted: true
Fresh traversal: [red, green, blue]
Iterator.remove odds: [1, 3, 5]
removeIf odds: [1, 3, 5]
Snapshot traversal: [A, B]
CopyOnWrite current: [A, B, C]
Null-safe traversal: [a, (null), b]
Checks passed.
```

Reading the output:

- `all` contains all three colors; `cursor` already took `red` via `next`, so it only passed `green` and `blue` to `forEachRemaining`.
- After traversing completely, `cursor.hasNext()` equals `false`. A new `colors.forEach` pass on `ArrayList` returns all three elements again.
- `Iterator.remove` and `removeIf` produce identical lists of odd numbers; they have different use scopes.
- The `CopyOnWriteArrayList` iterator captures `[A,B]` at creation time. The collection after modification is `[A,B,C]`, but the old snapshot does not change.
- `null` is possible data in some `List`s. The action here specifies displaying `"(null)"` instead of calling a method on null.

## 7. Modifying the Source During Traversal: What NOT to Do

### 7.1. Do Not Mutate the Collection Inside `Iterable.forEach`

```java
List<Integer> values = new ArrayList<>(
        Arrays.asList(1, 2, 3, 4));

// WRONG: structurally modifying the collection that is the source of the traversal itself.
values.forEach(n -> {
    if (n % 2 == 0) {
        values.remove(n);
    }
});
```

For `ArrayList`, this violates the traversal policy and may cause `ConcurrentModificationException` or undefined behavior. Do not rely on "running it once didn't throw an error".

If you only need conditional removal:

```java
values.removeIf(n -> n % 2 == 0);
// [1, 3]
```

`Collection.removeIf(Predicate)` was introduced in Java 8 and remains the right choice for removing elements matching a condition, provided the collection supports mutation.

### 7.2. Do Not Call `iterator.remove` Inside a `forEachRemaining` Action

```java
Iterator<Integer> it = values.iterator();

// WRONG: do not modify the collection/iterator from the forEachRemaining callback.
it.forEachRemaining(n -> {
    if (n % 2 == 0) {
        it.remove();
    }
});
```

The JavaDoc for `Iterator.forEachRemaining` states that behavior is **unspecified** if the action modifies the collection, **including calling `remove` or another mutator of the iterator**, unless the implementation has its own concurrent modification policy.

Use a loop with a directly managed cursor:

```java
Iterator<Integer> it = values.iterator();
while (it.hasNext()) {
    int n = it.next();
    if (n % 2 == 0) {
        it.remove();
    }
}
```

`Iterator.remove` is an **optional operation**; not every iterator supports it. One `next()` call allows calling `remove()` validly at most once before the next `next()`. `Arrays.asList(...)` yields a fixed-size list, and the snapshot iterator of `CopyOnWriteArrayList` does not support `remove`.

**Especially:** The `Iterator.remove` documentation also states that behavior is unspecified if `remove()` is called **after** `forEachRemaining()`. Do not try to call `remove` after traversal finishes to delete the last element.

## 8. Exceptions and Null Elements

Both methods accept a `Consumer`; if the action throws an exception, the exception propagates to the caller, and side effects already performed are **not automatically rolled back**.

```java
List<String> words = Arrays.asList("A", "B", "C");
List<String> seen = new ArrayList<>();

try {
    words.forEach(word -> {
        if ("B".equals(word)) {
            throw new IllegalStateException("Stop");
        }
        seen.add(word);
    });
} catch (IllegalStateException ex) {
    System.out.println(ex.getMessage());
}
// With this List source, seen already contains "A"; there is no rollback.
```

**Another important point:** When an action in `Iterator.forEachRemaining` throws an exception, **the behavior of continuing to use the iterator is unspecified**. Do not assume `it.next()` is definitely the element immediately after the failing element; redesign the flow with a `while` loop and explicit checkpoints if per-record recovery is needed.

### 8.1. A Null Action and Null Elements Are Two Different Things

```java
List<String> data = Arrays.asList("a", null, "b");

// data.forEach(null);                    // NullPointerException.
// data.iterator().forEachRemaining(null); // NullPointerException.

// Null elements are handled according to business rules.
data.forEach(s -> System.out.println(
        s == null ? "(missing)" : s.toUpperCase()));
```

Not every collection accepts null elements. If missing data must raise an error rather than be skipped, validate and handle it explicitly.

## 9. Concurrent Modification, Fail-Fast, and Snapshots

`ArrayList`'s iterator is described as **fail-fast**: if the collection is structurally modified after the iterator is created, outside allowed operations through the iterator, it attempts to detect the violation and may throw `ConcurrentModificationException`. **Fail-fast is only best-effort**; in a data race between threads, Java does not guarantee the exception will always appear. The exception can also occur in a single thread when modifying the collection directly while iterating.

**Not seeing CME does not mean the code is thread-safe.** If there are concurrent writers, you need to synchronize the source, create a snapshot via an appropriate coordination mechanism, or use a concurrent collection whose consistency satisfies the problem.

`CopyOnWriteArrayList` is an example of a snapshot: its iterator sees the array structure at creation time. Meanwhile, the collection can be updated; the old iterator does not observe new elements. The snapshot only captures the reference array and **does not deep-copy mutable objects**.

Collections such as `ConcurrentLinkedQueue` provide **weakly consistent** iterators: they can traverse in the presence of valid updates, but do not guarantee an atomic snapshot of the entire source. If an accurate point-in-time report is needed, you must design an appropriate snapshot/transaction/locking mechanism.

## 10. Distinguishing from `Stream.forEach` and `Map.forEach`

```java
List<String> names = Arrays.asList("A", "B", "C");

names.forEach(System.out::println);                   // Iterable.forEach
names.parallelStream().forEach(System.out::println);  // Stream.forEach
names.parallelStream().forEachOrdered(System.out::println);
```

`Iterable.forEach` is a default method on `Iterable` (which may be overridden). `Stream.forEach` is a terminal operation; on a parallel stream it **does not guarantee encounter order**. `Stream.forEachOrdered` preserves the Stream's encounter order if one exists, but that does not make the entire upstream pipeline run sequentially.

`Map<K,V>` does not extend `Iterable`. `Map.forEach` takes a `BiConsumer<K,V>`:

```java
Map<String, Integer> scores = new LinkedHashMap<>();
scores.put("A", 10);
scores.put("B", 20);

scores.forEach((key, value) ->
        System.out.println(key + "=" + value));

// entrySet is a Collection, so Iterable.forEach can be used:
scores.entrySet().forEach(entry ->
        System.out.println(entry.getKey() + "=" + entry.getValue()));
```

Do not confuse `Map.forEach`'s two-parameter lambda with `Iterable.forEach`'s single-parameter `Consumer`.

## 11. Choosing an API for Practical Requirements

| Requirement | API to Consider |
| --- | --- |
| Traverse and perform an action on the entire collection | `Iterable.forEach` or enhanced `for` |
| Already consumed some elements from an iterator and want to process the rest | `Iterator.forEachRemaining` |
| Need `break`/`continue`, early exit, or fine-grained cursor control | `for` / `while(hasNext())` |
| Need to remove elements while iterating with a supporting iterator | `next` + `Iterator.remove` in a `while` loop |
| Need to remove all elements matching a condition | `Collection.removeIf` |
| Need to transform into a new collection | `Stream.map/filter/collect` or a loop |
| Need conditional parallel processing | `parallelStream` with thread-safe action/collector and suitable logic |
| Need to preserve action order on an ordered parallel Stream | `forEachOrdered` |
| Need a snapshot or consistency while writers run | Source/snapshot/locking with a dedicated contract |

Example of transforming into another list instead of using side effects inside `forEach`:

```java
List<String> raw = Arrays.asList(" a ", " b ", " c ");
List<String> trimmed = raw.stream()
        .map(String::trim)
        .collect(Collectors.toList());
// [a, b, c]
```

`Collectors.toList()` has existed since Java 8; `Stream.toList()` was introduced after Java 8, so it is not used in examples that must compile with `--release 8`.

### Do Not Assume Which Method Is Faster

`forEachRemaining` is not documented as guaranteed faster than `Iterable.forEach`. Performance depends on the Collection class, action, JIT, data size, boxing count, and how data is stored. If measurement is needed, use **JMH** with warmup, forks, multiple iterations, and an equivalent workload. Do not draw conclusions from a single `System.nanoTime` call. Even if performance is better, never trade away correctness of iterator state or source modification.

## 12. Common Mistakes and Fixes

| Mistake | Solution |
| --- | --- |
| Calling `forEachRemaining` expecting it to restart from the first element | Create a new iterator if the source allows |
| Calling `next` when already exhausted | Check `hasNext` |
| Using `return` inside a lambda to stop the whole loop | Use `for` or `while` with `break` |
| Modifying the source inside `Iterable.forEach` | Use `removeIf` or mutate after traversal finishes |
| Calling `iterator.remove` inside the `forEachRemaining` callback | Use a `while` loop and `remove` after `next` |
| Calling `remove` after `forEachRemaining` | Do not rely on this behavior; use an appropriate iterator loop |
| Assuming every `Iterator` allows removal | `remove` may throw `UnsupportedOperationException` |
| Continuing to use an iterator after an action throws an exception | Do not rely on subsequent state; use an explicit recovery mechanism |
| Relying on CME as a synchronization tool | Fail-fast is only best-effort |
| Testing the order of a `HashSet` | Use an ordered collection or compare as a set |
| Treating a `CopyOnWriteArrayList` iterator as a live view | The iterator sees a snapshot from creation time |
| Confusing `Iterable.forEach` with `Stream.parallel().forEach` | Different ordering/parallel semantics |
| Forgetting to handle null inside the action | Define a missing-data handling policy |
| Assuming exceptions roll back side effects | Require transactions/idempotency if business logic demands it |

## 13. Self-Check Questions

1. Is `Iterable.forEach` called on a `List` or an `Iterator`? — **On an `Iterable`**, such as a `List`.
2. Given `["A","B","C"]`, after `next()` returns `A`, what does `forEachRemaining` process? — **B and C**.
3. Does calling `forEachRemaining` again on an exhausted iterator re-traverse from the beginning? — **No**.
4. Does `return` inside a `forEach` lambda stop the entire traversal? — **No**.
5. To remove even numbers from an `ArrayList`, what should you use? — **`removeIf`** or an `Iterator` loop with `remove` following the rules.
6. Can you call `it.remove()` inside the action of `it.forEachRemaining`? — **You must not rely on that behavior** unless there is a specific policy.
7. After a `forEachRemaining` action throws an exception, can you reliably use `next` to resume properly? — **No**.
8. Does a `CopyOnWriteArrayList` iterator see elements added after the iterator was created? — **No**, it is a snapshot.
9. Does `Iterable.forEach` automatically switch to parallel? — **No**.
10. Does `Map.forEach` take a single-parameter `Consumer`? — **No**, it takes a `BiConsumer` with key and value.
11. Does not seeing `ConcurrentModificationException` prove the code is safe? — **No**, fail-fast is best-effort.

## 14. Authoritative Official Documentation

- [Oracle Java SE 25 — Iterable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Iterable.html): `forEach` and default implementation.
- [Oracle Java SE 25 — Iterator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html): `forEachRemaining`, `hasNext`, `next`, `remove`, and post-exception rules.
- [Oracle Java SE 25 — ArrayList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayList.html): best-effort fail-fast.
- [Oracle Java SE 25 — Collection](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): `removeIf`.
- [Oracle Java SE 25 — CopyOnWriteArrayList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): snapshot iterator.
- [Oracle Java SE 25 — Stream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): `forEach` and `forEachOrdered`.
- [OpenJDK — Java Microbenchmark Harness](https://github.com/openjdk/jmh): controlled benchmarking if performance is a requirement.

**Key takeaway:** `Iterable.forEach` traverses the elements of an `Iterable` source; `Iterator.forEachRemaining` continues from the **current cursor**. Both return `void`, are not removal APIs, and do not automatically protect against concurrent collection modification.
