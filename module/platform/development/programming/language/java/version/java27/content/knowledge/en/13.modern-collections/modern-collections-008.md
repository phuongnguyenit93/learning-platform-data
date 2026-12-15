# Iterator, Spliterator, and Modifying Collections During Traversal in Java 27

In Java 27, the Java Collections Framework provides several ways to access a collection's elements. `Iterator<E>` supports sequential traversal and, where supported, valid removal of the current element. `ListIterator<E>` extends traversal and editing capabilities for lists. `Spliterator<T>` supports traversing and **splitting** a data source, serving as a foundational mechanism for the Stream API.

What matters is not merely syntax: **when a collection may be modified, through which methods, and whether those changes are observed during traversal**. Some iterators detect structural changes on a *fail-fast* basis, some traverse a *snapshot*, and others are designed to tolerate concurrent modifications (*weakly consistent*). Understanding these differences prevents `ConcurrentModificationException` and subtle, hard-to-reproduce logic bugs.

This article focuses on current **Java SE 27** mechanisms and how to choose appropriately when writing new code.

## 1. Distinguishing Iterable, Iterator, Spliterator, and Stream

These interfaces play related yet distinct roles.

| API | Primary Purpose | Typical Operations |
|---|---|---|
| `Iterable<T>` | Provides a way to obtain an iterator to traverse elements | `iterator()`, `forEach(...)`, `spliterator()` |
| `Iterator<E>` | Unidirectional element-by-element traversal; may support removing the last retrieved element | `hasNext()`, `next()`, `remove()` |
| `ListIterator<E>` | Bidirectional list traversal; may support inserting, replacing, or removing at the iterator position | `previous()`, `add(...)`, `set(...)` |
| `Spliterator<T>` | Traversing elements or splitting a source for processing | `tryAdvance(...)`, `trySplit()` |
| `Stream<T>` | Declaring a data-processing pipeline executed at the terminal operation | `filter(...)`, `map(...)`, `collect(...)`, `toList()` |

Example with an `ArrayList`:

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Spliterator;

public class TraversalWays {
    public static void main(String[] args) {
        List<String> names =
                new ArrayList<>(List.of("An", "Binh", "Chi"));

        // 1. Enhanced for: sequential reading.
        for (String name : names) {
            System.out.println(name);
        }

        // 2. Iterator: step-by-step control.
        Iterator<String> iterator = names.iterator();
        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }

        // 3. Spliterator: traversing via Consumer.
        Spliterator<String> spliterator = names.spliterator();
        spliterator.forEachRemaining(System.out::println);

        // 4. Stream: transforming and collecting data.
        List<String> upperNames = names.stream()
                .map(String::toUpperCase)
                .toList();

        System.out.println(upperNames);
    }
}
~~~

With `Iterable`, the enhanced `for` loop uses an iterator under the hood, yet **does not give you a reference to the iterator** to call `remove()`. For arrays, enhanced `for` uses array indexing without creating an `Iterator`.

`Iterator` and `Spliterator` maintain traversal progress state. Once exhausted, they cannot be assumed to reset to the beginning. If a fresh pass is needed, obtain a new iterator/spliterator from the source.

## 2. Iterator: element-by-element traversal model

`Iterator<E>` has the core methods:

- `hasNext()`: returns `true` when another element remains.
- `next()`: returns the next element and advances the iterator.
- `remove()`: removes the last element returned by `next()`, **if supported by the iterator**.
- `forEachRemaining(action)`: passes remaining elements sequentially to a `Consumer`.

Example:

~~~java
import java.util.Iterator;
import java.util.List;

List<String> languages = List.of("Java", "Kotlin", "Scala");

Iterator<String> iterator = languages.iterator();

while (iterator.hasNext()) {
    String language = iterator.next();
    System.out.println(language);
}
~~~

If `next()` is called when no elements remain, the iterator throws `NoSuchElementException`:

~~~java
Iterator<Integer> iterator = List.of(10).iterator();

System.out.println(iterator.next()); // 10
System.out.println(iterator.hasNext()); // false

// iterator.next(); // NoSuchElementException
~~~

Do not call `next()` twice in a single iteration step just to inspect and retrieve an element, because each call advances the iterator to the next element.

### 2.1. Traversal order depends on the collection

`Iterator` itself does not mandate a single universal order for all collections.

- `ArrayList` traverses in list index order.
- `LinkedHashSet` traverses in insertion order, per that type's contract.
- `TreeSet` traverses in the set's sorted order.
- `HashSet` guarantees no stable traversal order.

If output requires a deterministic order, use a collection with an appropriate ordering contract or sort the data explicitly. Never rely on the incidental order observed when printing a `HashSet`.

### 2.2. forEachRemaining is not an element-removal mechanism

~~~java
Iterator<String> iterator =
        List.of("An", "Binh", "Chi").iterator();

iterator.next(); // Already consumed "An"

iterator.forEachRemaining(System.out::println);
// Binh
// Chi
~~~

`forEachRemaining` processes **remaining** elements, not starting over from the beginning. Under the `Iterator` contract, if the callback modifies the source being traversed, behavior is undefined unless the implementation publishes a specific concurrent-modification policy.

Therefore, do not write:

~~~java
// Unsafe with a regular ArrayList.
List<String> names = new ArrayList<>(List.of("An", "Binh"));

names.iterator().forEachRemaining(name -> {
    if (name.equals("An")) {
        names.remove(name);
    }
});
~~~

To filter or remove, use `removeIf` or a `while` loop with `Iterator.remove`.

## 3. Modifying collections during traversal: what is a structural modification?

A **structural modification** is a change to the collection's element structure, typically adding or removing elements.

Example with `ArrayList`:

~~~java
List<String> names =
        new ArrayList<>(List.of("An", "Binh", "Chi"));

names.add("Dung");      // Adding an element: structural modification.
names.remove("Binh");   // Removing an element: structural modification.
names.set(0, "Anh");    // Replacing an element at an existing position.
~~~

For `ArrayList`, replacing a value at an existing index via `set(index, value)` is not a structural modification in the add/remove sense. However, that **does not mean** you can arbitrarily mutate any collection while iterating over it. Read each implementation's contract.

For `HashMap`, inserting a new key or removing a mapping is a structural modification. Updating the value of an existing key does not carry the same structural effect as adding a new key, yet synchronization must still be considered under multithreaded access.

### 3.1. Common case causing ConcurrentModificationException

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> numbers =
        new ArrayList<>(List.of(10, 20, 30, 40));

for (Integer number : numbers) {
    if (number == 20) {
        numbers.remove(Integer.valueOf(20)); // Wrong way during traversal.
    }
}
~~~

With `ArrayList`, this snippet can throw `ConcurrentModificationException` because the collection is structurally modified directly while the iterator used by the enhanced `for` loop is active.

Key point to remember: **the word "Concurrent" in the exception name does not require multiple threads**. A single thread can trigger this exception by mutating a collection directly while iterating over it.

### 3.2. Fail-fast is a best-effort bug-detection mechanism

Iterators of collections that do not support direct concurrent modification—including `ArrayList` and `HashMap`—typically detect structural modifications and throw `ConcurrentModificationException` on a **fail-fast** basis.

However, fail-fast is not an absolute guarantee:

- The error may be detected on the next `next()` call or another traversal operation.
- Not every modification will be caught at every instant.
- Behavior when mutating the source contrary to contract can be undefined.
- Never use this exception to drive business logic or as a cross-thread synchronization mechanism.

Hence, never write algorithms assuming a program is **guaranteed** to throw `ConcurrentModificationException` on improper modification. The right approach is designing mutations that conform to the collection and iterator contracts from the start.

## 4. Safe element removal via Iterator.remove()

If an iterator supports `remove()`, you can remove **the exact element most recently returned by `next()`** using the iterator currently traversing the collection.

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

public class IteratorRemoveExample {
    public static void main(String[] args) {
        List<Integer> numbers =
                new ArrayList<>(List.of(1, 2, 3, 4, 5, 6));

        Iterator<Integer> iterator = numbers.iterator();

        while (iterator.hasNext()) {
            int number = iterator.next();

            if (number % 2 == 0) {
                iterator.remove();
            }
        }

        System.out.println(numbers); // [1, 3, 5]
    }
}
~~~

This is the proper way to remove elements during an `ArrayList` traversal. The iterator keeps its position and modification state consistent, avoiding the drift caused by calling `numbers.remove(...)` directly.

### 4.1. The Iterator.remove() contract

`remove()` has important constraints:

1. Cannot be called before `next()`.
2. Can be called **at most once per call to `next()`**.
3. The operation is **optional**: not every iterator supports it.
4. If unsupported, it may throw `UnsupportedOperationException`.
5. If called in an invalid state, it may throw `IllegalStateException`.

Invalid example:

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

Iterator<String> iterator =
        new ArrayList<>(List.of("An", "Binh")).iterator();

// iterator.remove(); // IllegalStateException: next() has not been called yet.

iterator.next();
iterator.remove();

// iterator.remove(); // IllegalStateException: called a second time
// without a new next().
~~~

With an unmodifiable collection:

~~~java
Iterator<String> iterator =
        List.of("An", "Binh").iterator();

iterator.next();

// iterator.remove(); // UnsupportedOperationException
~~~

`List.of(...)` returns a list that forbids structural changes. Having `remove()` on the interface does not mean the operation is valid on every instance.

### 4.2. Do not call Iterator.remove after forEachRemaining without a specific guarantee

The general `Iterator` contract does not guarantee behavior when calling `remove()` after `forEachRemaining(...)`. If conditional removal is needed, use a `while (iterator.hasNext())` loop and call `remove()` right after the corresponding `next()`.

## 5. removeIf: concise conditional removal

For collections supporting modification, `Collection.removeIf(Predicate)` is usually the clearest expression of intent:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> numbers =
        new ArrayList<>(List.of(1, 2, 3, 4, 5, 6));

boolean changed = numbers.removeIf(n -> n % 2 == 0);

System.out.println(changed); // true
System.out.println(numbers); // [1, 3, 5]
~~~

`removeIf` returns `true` if the collection changed. Under `Collection`'s default contract, this operation iterates with an iterator and calls `Iterator.remove()` for elements matching the predicate. Specific implementations may provide dedicated optimizations.

Points to keep in mind:

- Use only when the collection allows removal.
- The predicate should only **test the condition**, never modify the collection being processed.
- If the collection does not support removing a matching element, the call may throw `UnsupportedOperationException`.
- If the predicate throws an exception, it is propagated to the caller.

Business data example:

~~~java
record Task(String name, boolean completed) {}

List<Task> tasks = new ArrayList<>(List.of(
        new Task("Design", true),
        new Task("Test", false),
        new Task("Implement", true)
));

tasks.removeIf(Task::completed);

System.out.println(tasks);
// [Task[name=Test, completed=false]]
~~~

### 5.1. When to use removeIf, Iterator.remove, or filter into a new list?

| Requirement | Usually Appropriate Approach |
|---|---|
| Remove all elements matching a predicate from a mutable collection | `removeIf` |
| Process each element and then decide whether to remove that element | `Iterator.remove` |
| Avoid modifying the original collection | `stream().filter(...).toList()` |
| Modify values or at specific positions while traversing a list | `ListIterator.set` or appropriate `List` APIs |
| Multiple threads reading and writing concurrently | Choose an appropriate concurrent collection and consistency policy |

Example creating a new list without mutating source data:

~~~java
List<Integer> source = List.of(1, 2, 3, 4, 5, 6);

List<Integer> oddNumbers = source.stream()
        .filter(n -> n % 2 != 0)
        .toList();

System.out.println(source);     // [1, 2, 3, 4, 5, 6]
System.out.println(oddNumbers); // [1, 3, 5]
~~~

`Stream.toList()` returns an unmodifiable list. If a mutable result is needed, collect into an `ArrayList` via `Collectors.toCollection(ArrayList::new)`.

## 6. ListIterator: bidirectional traversal and list editing

`ListIterator<E>` is a specialized iterator for `List`, supporting forward traversal, backward traversal, and certain edits at the iterator's position.

| Method | Purpose |
|---|---|
| `hasNext()`, `next()` | Check and retrieve the next element |
| `hasPrevious()`, `previous()` | Check and retrieve the previous element |
| `nextIndex()`, `previousIndex()` | Obtain the corresponding element index |
| `remove()` | Remove the element last returned by `next()` or `previous()` |
| `set(value)` | Replace the last returned element, if supported |
| `add(value)` | Insert an element at the iterator's position, if supported |

Example with `ArrayList`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;

public class ListIteratorExample {
    public static void main(String[] args) {
        List<String> names =
                new ArrayList<>(List.of("An", "Binh"));

        ListIterator<String> iterator = names.listIterator();

        while (iterator.hasNext()) {
            String name = iterator.next();

            if (name.equals("An")) {
                iterator.set("Anh"); // Replaces the element just traversed.
            }

            if (name.equals("Binh")) {
                iterator.add("Chi"); // Inserts at the iterator position.
            }
        }

        System.out.println(names); // [Anh, Binh, Chi]

        while (iterator.hasPrevious()) {
            System.out.println(iterator.previous());
        }
        // Chi, Binh, Anh
    }
}
~~~

`ListIterator` maintains a **cursor position between elements**. Calling `next()` moves the cursor right; calling `previous()` moves it left. `add` inserts at the cursor position and affects subsequent calls according to the `ListIterator` contract.

`set` and `remove` depend on the most recent `next` or `previous` call and have state constraints after `add` or `remove`. Therefore, never assume `set` or `remove` can be called arbitrarily at any moment.

### 6.1. Supported only if permitted by the implementation

A `ListIterator` from `List.of(...)` forbids adding, removing, or replacing elements. Likewise, `CopyOnWriteArrayList`'s `ListIterator` forbids modifications through the iterator, even though the list itself has update methods.

### 6.2. SequencedCollection and reversed order

Modern Java provides `SequencedCollection` and APIs such as `reversed()` to access encounter-ordered collections in reverse. For `List`, you can write:

~~~java
List<String> names =
        new ArrayList<>(List.of("An", "Binh", "Chi"));

for (String name : names.reversed()) {
    System.out.println(name);
}
~~~

`reversed()` creates a **reverse-ordered view**, not a detached copy. If editing through the view is supported, changes can affect the original collection. Do not confuse this view with a snapshot safe for arbitrary source modification during traversal.

## 7. For Map: iterating entrySet and removing mappings

`Map` is not directly an `Iterable`. Typically, you iterate via `entrySet()`, `keySet()`, or `values()`.

If you need to remove mappings from a `HashMap` during traversal, use the iterator of a removal-supporting view:

~~~java
import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;

public class MapRemovalExample {
    public static void main(String[] args) {
        Map<String, Integer> scores = new HashMap<>(
                Map.of("An", 0, "Binh", 9, "Chi", 0)
        );

        Iterator<Map.Entry<String, Integer>> iterator =
                scores.entrySet().iterator();

        while (iterator.hasNext()) {
            Map.Entry<String, Integer> entry = iterator.next();

            if (entry.getValue() == 0) {
                iterator.remove();
            }
        }

        System.out.println(scores); // {Binh=9}
    }
}
~~~

`iterator.remove()` removes the mapping for the entry just retrieved. Conversely, calling `scores.remove(key)` directly on the same `HashMap` while iterating `entrySet` can invalidate the iterator due to structural modification.

To replace all values without removing entries, you can use `Map.replaceAll` outside the traversal loop:

~~~java
scores.replaceAll((name, score) -> score + 1);
~~~

If conditional removal is needed as a separate step, you can also use a removal-supporting view:

~~~java
scores.entrySet().removeIf(entry -> entry.getValue() < 0);
~~~

Note that `HashMap` guarantees no element order when printed; the example above has only one remaining entry, so display output is unaffected by ordering.

## 8. Not all iterators are fail-fast

Behavior when the underlying data changes depends on the collection and iterator specification. Three mechanism groups should be distinguished:

| Mechanism | Idea | Common Examples |
|---|---|---|
| **Fail-fast (best effort)** | May detect improper structural changes and throw `ConcurrentModificationException` | Iterators of `ArrayList`, `HashMap` |
| **Snapshot** | Traverses data according to a snapshot captured at iterator creation; ignores later structural edits | Iterator of `CopyOnWriteArrayList` |
| **Weakly consistent** | Can continue traversing while collection changes; does not promise a fixed snapshot of all elements | Iterator of `ConcurrentHashMap` |

These names describe **data observation policies**; there is no standard Java interface called "FailSafeIterator". The term "fail-safe" sometimes appears in informal writing, but should not be treated as a single standard contract.

### 8.1. CopyOnWriteArrayList: snapshot iterator

`CopyOnWriteArrayList` is a thread-safe list suitable when reads/traversals vastly outnumber modifications.

~~~java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>();

names.add("An");
names.add("Binh");

Iterator<String> iterator = names.iterator();

names.add("Chi");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
// An
// Binh

System.out.println(names);
// [An, Binh, Chi]
~~~

The iterator was created before adding `"Chi"`, so it sees only the state at iterator creation time. Update operations on the list copy the backing array, making writes generally more expensive than on `ArrayList`.

Important points:

- Snapshot iterators **do not throw `ConcurrentModificationException` due to list modifications after iterator creation**.
- The iterator does not observe elements added or removed after the snapshot time.
- The iterator does not support `remove`, `set`, or `add`; those calls throw `UnsupportedOperationException`.
- An iterator snapshot is a snapshot of **element references**, not a deep copy of internal mutable object state.

### 8.2. ConcurrentHashMap: weakly consistent iterator

`ConcurrentHashMap` allows concurrent map access and updates with high concurrency. Iterators of its views do not throw `ConcurrentModificationException` on concurrent map modifications.

~~~java
import java.util.Iterator;
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, Integer> scores =
        new ConcurrentHashMap<>();

scores.put("An", 5);
scores.put("Binh", 8);

Iterator<String> keys = scores.keySet().iterator();

scores.put("Chi", 10);

while (keys.hasNext()) {
    System.out.println(keys.next());
}
~~~

No exact output is guaranteed regarding whether an iterator created before `put("Chi", 10)` will observe `"Chi"`. It may observe updates occurring after iterator creation, per the collection's contract.

**Weakly consistent does not mean snapshot.** If business logic requires a consistent point-in-time snapshot, design an appropriate synchronization, snapshot, or transaction strategy; simply switching to `ConcurrentHashMap` does not provide that by itself.

### 8.3. Collections.synchronizedList and traversal loops

`Collections.synchronizedList(...)` provides a synchronized view for individual access operations, yet the returned iterator **is not automatically synchronized across the entire traversal**.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

List<String> shared =
        Collections.synchronizedList(new ArrayList<>());

shared.add("An");
shared.add("Binh");

synchronized (shared) {
    Iterator<String> iterator = shared.iterator();

    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
~~~

All threads accessing `shared` must follow the same locking discipline to prevent modifying the source while a traversal loop holds the lock. Otherwise, behavior can still be unsafe.

## 9. What is Spliterator?

`Spliterator<T>` is an interface for **traversing** and **partitioning** elements of a source. Its name combines *splitting* and *iterator*.

The source can be a collection, array, or custom programmatic source. Primary methods:

- `tryAdvance(Consumer)`: processes the next element and returns `true` if one existed.
- `forEachRemaining(Consumer)`: processes all remaining elements.
- `trySplit()`: attempts to split off a portion of the source into a new spliterator.
- `estimateSize()`: estimates the number of remaining elements.
- `getExactSizeIfKnown()`: returns the exact count if determinable, otherwise `-1`.
- `characteristics()` and `hasCharacteristics(flags)`: reports source characteristics.
- `getComparator()`: applies when the spliterator has the `SORTED` characteristic.

Unlike `Iterator`, `Spliterator` **has no `remove()`**. It focuses on element consumption and work partitioning, not mutating the source during traversal.

### 9.1. Traversing element by element with tryAdvance

~~~java
import java.util.List;
import java.util.Spliterator;

public class SpliteratorAdvance {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Binh", "Chi");
        Spliterator<String> spliterator = names.spliterator();

        boolean first = spliterator.tryAdvance(
                name -> System.out.println("First: " + name)
        );

        System.out.println(first); // true

        spliterator.forEachRemaining(System.out::println);
        // Binh
        // Chi

        System.out.println(
                spliterator.tryAdvance(System.out::println)
        ); // false
    }
}
~~~

`tryAdvance` takes a `Consumer`; lambdas or method references work. It advances traversal by one element when data is available.

`forEachRemaining` continues from the current position. Once exhausted, the spliterator does not automatically restart.

### 9.2. Partitioning data with trySplit

~~~java
import java.util.List;
import java.util.Spliterator;

public class SpliteratorSplit {
    public static void main(String[] args) {
        List<Integer> numbers =
                List.of(1, 2, 3, 4, 5, 6, 7, 8);

        Spliterator<Integer> remainder =
                numbers.spliterator();

        Spliterator<Integer> prefix =
                remainder.trySplit();

        if (prefix != null) {
            System.out.println("Split part:");
            prefix.forEachRemaining(System.out::println);
        }

        System.out.println("Remainder:");
        remainder.forEachRemaining(System.out::println);
    }
}
~~~

`trySplit()` returns a new spliterator if splitting is possible, or `null` if it cannot or should not split. After splitting, the two spliterators cover non-overlapping portions of the remaining data per the splitting contract.

For a spliterator with `ORDERED`, the returned part represents a **prefix** of the remaining elements in encounter order. Thus traversing the prefix followed by the remainder reproduces the original order. However, **never assume it always splits exactly in half**, and a spliterator is not required to be splittable.

### 9.3. Visualizing the split flow

~~~text
Source: [1, 2, 3, 4, 5, 6, 7, 8]
                      |
                      v
                 Spliterator
                      |
                  trySplit()
                 /          \
                v            v
            prefix        remainder
             [1..4]          [5..8]
             (illustrative; split ratio not guaranteed)
~~~

A parallel-processing algorithm can recursively split parts, assign each child spliterator to an appropriate thread, and combine results.

`Spliterator` itself creates no threads. Work distribution and result coordination belong to the program or framework, such as the Stream API.

## 10. Spliterator characteristics

`Spliterator` defines characteristic constants as bit flags. They help libraries process data sources accurately and efficiently.

| Characteristic | Meaning |
|---|---|
| `ORDERED` | Has a defined **encounter order** |
| `DISTINCT` | No two elements at different positions are equal under `equals` |
| `SORTED` | Elements follow a comparator/natural sorted order |
| `SIZED` | Size estimate is exact assuming no structural source changes |
| `SUBSIZED` | Child spliterators produced by further splits also satisfy `SIZED` and `SUBSIZED` per contract |
| `NONNULL` | Source guarantees no `null` elements are returned |
| `IMMUTABLE` | Source cannot be structurally modified during traversal |
| `CONCURRENT` | Source supports concurrent modification per the policy published by the implementation |

Example checking characteristics:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Spliterator;

List<String> names =
        new ArrayList<>(List.of("An", "Binh", "Chi"));

Spliterator<String> spliterator = names.spliterator();

System.out.println(
        spliterator.hasCharacteristics(Spliterator.ORDERED)
); // true

System.out.println(
        spliterator.hasCharacteristics(Spliterator.SIZED)
); // true

System.out.println(spliterator.estimateSize()); // 3
~~~

When checking multiple flags, `hasCharacteristics(mask)` requires the spliterator to possess **all** flags in the mask.

### 10.1. ORDERED does not mean SORTED

An `ArrayList` has an index-based encounter order, so its spliterator normally reports `ORDERED`. However, its elements can hold values in any order, so they are not necessarily sorted.

A `TreeSet` orders elements by comparator/natural ordering, so its spliterator can report both `ORDERED` and `SORTED`.

For a `SORTED` spliterator, `getComparator()` returns the explicit comparator, or `null` if natural ordering applies. Without `SORTED`, calling `getComparator()` throws `IllegalStateException`.

### 10.2. SIZED and SUBSIZED

`estimateSize()` is an estimate and may return `Long.MAX_VALUE` if the finite size is unknown. `getExactSizeIfKnown()` returns the exact length only when supported by the characteristics; otherwise it returns `-1`.

Do not report `SIZED` on a custom spliterator unless the actual emitted element count matches the reported number under the conditions required by the characteristic.

`SUBSIZED` matters for splitting: it ensures sub-splits can also report exact sizes per the contract.

### 10.3. IMMUTABLE and CONCURRENT differ

`IMMUTABLE`: the source structure cannot be modified while the spliterator traverses. `CONCURRENT`: the source structure **can** safely be modified concurrently according to its published policy.

A top-level spliterator should not report both `IMMUTABLE` and `CONCURRENT` because those meanings conflict. Similarly, a top-level `CONCURRENT` spliterator should not report `SIZED` because element count can change during traversal.

Do not equate an **unmodifiable view** with `IMMUTABLE`: `Collections.unmodifiableList(backing)` may disallow edits through the view, yet the underlying `backing` collection can still be changed via another reference.

## 11. Late-binding, fail-fast, and interaction with source modification

Some spliterators are **late-binding**: they bind concretely to the source only when traversal, splitting, or size checking begins.

Example:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Spliterator;

List<String> names =
        new ArrayList<>(List.of("An", "Binh"));

Spliterator<String> spliterator = names.spliterator();

// Modify before the spliterator binds.
names.add("Chi");

spliterator.forEachRemaining(System.out::println);
// With ArrayList's late-binding spliterator:
// An, Binh, Chi
~~~

Once a spliterator has bound and begun traversing, structurally modifying a fail-fast collection may cause `ConcurrentModificationException`. Even so, as with `Iterator`, this mechanism is **best effort**, not synchronization.

Specifically, a spliterator's `forEachRemaining` may check for structural changes **after** processing a batch of elements rather than after each element. Therefore, never infer from a thrown exception exactly which elements were processed.

### 11.1. One spliterator must not be driven by multiple threads simultaneously

Under the general contract, `Spliterator` is not expected to be thread-safe. When one thread calls `trySplit()` and hands the child spliterator to another thread, each spliterator must be used by only one thread at a time under proper coordination.

Do not invoke `tryAdvance` or `trySplit` concurrently on the same spliterator without a contract explicitly permitting it.

### 11.2. Do not interfere with the source inside callbacks

~~~java
List<Integer> numbers =
        new ArrayList<>(List.of(1, 2, 3, 4));

Spliterator<Integer> spliterator = numbers.spliterator();

// Violates rules for a regular ArrayList:
spliterator.forEachRemaining(n -> {
    if (n % 2 == 0) {
        numbers.remove(n);
    }
});
~~~

This snippet intentionally illustrates unsafe usage. When filtering to build a new result, handle it externally:

~~~java
List<Integer> odds = numbers.stream()
        .filter(n -> n % 2 != 0)
        .toList();
~~~

When the source must be modified, call `removeIf` directly on the mutable collection **before or after** traversal, never mutate the source while a standard spliterator is actively using it.

## 12. Spliterator and the Stream API

`Collection.stream()` and `parallelStream()` use the source's spliterator to drive traversal, splitting, and processing.

~~~java
List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

int sum = numbers.stream()
        .filter(n -> n % 2 == 0)
        .mapToInt(Integer::intValue)
        .sum();

System.out.println(sum); // 12
~~~

For standard collections, **prefer `collection.stream()`** over manually building streams from spliterators. You only need `StreamSupport` when you have a custom source or need low-level stream construction.

Example wrapping an iterator into a spliterator:

~~~java
import java.util.Iterator;
import java.util.List;
import java.util.Spliterator;
import java.util.Spliterators;
import java.util.stream.StreamSupport;

public class StreamSupportExample {
    public static void main(String[] args) {
        Iterator<String> iterator =
                List.of("Java", "Kotlin", "Scala").iterator();

        Spliterator<String> spliterator =
                Spliterators.spliteratorUnknownSize(
                        iterator,
                        Spliterator.ORDERED
                );

        List<String> upper = StreamSupport
                .stream(spliterator, false)
                .map(String::toUpperCase)
                .toList();

        System.out.println(upper);
    }
}
~~~

`spliteratorUnknownSize` fits when the element count is unknown. Declare only the characteristics that the source genuinely guarantees; reporting inaccurate characteristics can cause consuming algorithms to misbehave.

### 12.1. Parallel streams are not faster by default

~~~java
long total = List.of(1, 2, 3, 4, 5, 6)
        .parallelStream()
        .mapToLong(Integer::longValue)
        .sum();

System.out.println(total); // 21
~~~

`parallelStream` can split the source and run work chunks across multiple threads. However:

- Splitting, scheduling, and merging results incur overhead.
- For small datasets, parallel execution can be slower than sequential execution.
- Both the source and intermediate operations must suit parallel execution.
- Processing functions must be **non-interfering** with the source; any shared state must be thread-safe.
- Never assume `forEach` on a parallel stream preserves encounter order.

If preserving encounter order during ordered actions is required, consider `forEachOrdered`, recognizing that enforcing order can reduce parallel speedup.

### 12.2. Primitive Spliterators

Java provides specialized interfaces:

- `Spliterator.OfInt`
- `Spliterator.OfLong`
- `Spliterator.OfDouble`

They allow traversing primitive values and avoid unnecessary boxing/unboxing overhead where applicable.

~~~java
import java.util.Spliterator;
import java.util.stream.IntStream;

Spliterator.OfInt ints =
        IntStream.rangeClosed(1, 4).spliterator();

ints.forEachRemaining((int n) ->
        System.out.println(n * n)
);
// 1
// 4
// 9
// 16
~~~

## 13. Safe strategies when modification is needed during processing

There is no single rule for every collection. Choose according to the actual goal.

### 13.1. Single thread, direct removal needed

~~~java
List<String> names =
        new ArrayList<>(List.of("", "An", "", "Binh"));

names.removeIf(String::isEmpty);

System.out.println(names); // [An, Binh]
~~~

`removeIf` is concise and expresses the filtering condition clearly.

### 13.2. Single thread, combining processing and removal

~~~java
List<Integer> numbers =
        new ArrayList<>(List.of(3, 8, 12, 15));

Iterator<Integer> iterator = numbers.iterator();

while (iterator.hasNext()) {
    int n = iterator.next();

    if (n > 10) {
        iterator.remove();
    } else {
        System.out.println("Keep: " + n);
    }
}
~~~

Inside the loop, use only **the current iterator** to remove the element just retrieved.

### 13.3. Keep source unchanged, produce a new result

~~~java
List<String> names = List.of("An", "Binh", "Chi");

List<String> selected = names.stream()
        .filter(name -> name.length() >= 3)
        .toList();
~~~

This avoids affecting other code holding references to the original collection.

### 13.4. Many reader threads, occasional writes

If a list is read frequently yet rarely modified, `CopyOnWriteArrayList` may fit. Each modification typically copies the backing array, so list size and write frequency must be weighed.

### 13.5. Multiple threads updating a map

If concurrent reads and writes on a map are frequent, consider `ConcurrentHashMap`. However, iterating over the map during updates may observe changing state; if a consistent snapshot is needed, a separate mechanism is required.

### 13.6. Iterating stably while other code updates data

Create a copy first, then traverse the copy:

~~~java
List<String> source =
        new ArrayList<>(List.of("An", "Binh"));

List<String> snapshot = List.copyOf(source);

source.add("Chi");

for (String name : snapshot) {
    System.out.println(name);
}
// An
// Binh
~~~

`List.copyOf` produces an unmodifiable list isolated from later structural changes to the source list. Remember it is a **shallow copy**: mutable element objects can still be modified via other references.

Furthermore, if multiple threads **are modifying the source at the exact time the copy is made**, copying must be coordinated per the source's thread-safety contract. `List.copyOf` does not magically turn an un-synchronized collection into a thread-safe snapshot source.

## 14. Mechanism selection table by requirement

| Scenario | Choice | What to Remember |
|---|---|---|
| Read-only traversal | Enhanced `for` or `forEach` | Do not structurally modify source in callbacks |
| Traverse and remove current element | `Iterator.remove` | Must be supported by the implementation |
| Bulk conditional removal | `Collection.removeIf` | Predicate should not modify source |
| Bidirectional list traversal, insert or replace at iterator position | `ListIterator` | Follow `next/previous/add/set/remove` contract |
| Filter while leaving source intact | Stream + `filter` + `toList` | Resulting list is unmodifiable |
| Process splittable data | `Spliterator` or Stream API | Do not assume even splits or that parallel is always faster |
| Many concurrent reads and rare writes | `CopyOnWriteArrayList` | Snapshot iterator; writes incur copy cost |
| Concurrently updated map | `ConcurrentHashMap` | Weakly consistent iterator |
| Need a stable order | Ordered or sorted collection | `HashSet` and `HashMap` promise no order |
| Need a multi-step consistent snapshot | Business-level synchronization/snapshot mechanism | Concurrent collections are not transactions |

## 15. Comprehensive example: cleaning a job list and gathering statistics

The following example combines `removeIf`, `Iterator`, `Spliterator`, and Stream while avoiding source mutations while another traversal is running.

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Spliterator;

public class CollectionTraversalDemo {
    record Job(String id, int priority, boolean completed) {}

    public static void main(String[] args) {
        List<Job> jobs = new ArrayList<>(List.of(
                new Job("J-101", 1, true),
                new Job("J-102", 8, false),
                new Job("J-103", 4, false),
                new Job("J-104", 9, false)
        ));

        // 1. Remove all completed jobs before beginning traversal.
        jobs.removeIf(Job::completed);

        // 2. Traverse to display remaining elements.
        Iterator<Job> iterator = jobs.iterator();
        while (iterator.hasNext()) {
            Job job = iterator.next();
            System.out.println(job.id());
        }

        // 3. Create a new list of high-priority jobs only.
        List<String> urgentIds = jobs.stream()
                .filter(job -> job.priority() >= 8)
                .map(Job::id)
                .toList();

        System.out.println(urgentIds); // [J-102, J-104]

        // 4. Obtain a new Spliterator to traverse current elements.
        Spliterator<Job> spliterator = jobs.spliterator();
        spliterator.forEachRemaining(job ->
                System.out.println(job.id() + ": " + job.priority())
        );
    }
}
~~~

Analysis:

1. `jobs.removeIf(Job::completed)` removes elements before creating an iterator.
2. The subsequent iterator sees only remaining jobs and undergoes no structural modification during traversal.
3. The Stream produces a new result without altering `jobs`.
4. The Spliterator is acquired after the edits and traverses the list's current state.
5. `ConcurrentModificationException` is not used for control flow, and the spliterator is not assumed to execute in parallel on its own.

## 16. Common mistakes and checks

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `ConcurrentModificationException` in enhanced `for` | Calling `remove/add` directly on collection while iterator is traversing | Use `removeIf` or `Iterator.remove` |
| `IllegalStateException` calling `Iterator.remove` | Called before `next` or called `remove` more than once | At most one `remove` per `next` |
| `UnsupportedOperationException` on removal | Iterator or collection forbids editing | Read collection contract; use a mutable instance if needed |
| `NoSuchElementException` | Calling `next` when no elements remain | Check `hasNext` |
| Filtered yet source did not change | `stream().filter(...).toList()` creates a new result | Assign the new result or use `removeIf` if mutation was intended |
| Iterator misses newly added element | Snapshot iterator of `CopyOnWriteArrayList` | Understand snapshot policy; get a new iterator when needed |
| Iterator sometimes sees edits, sometimes not | Weakly consistent iterator | Do not use it for consistent snapshot reports |
| Spliterator does not split data | `trySplit()` returns `null` | Never assume every source splits effectively |
| Parallel stream yields wrong results | Callback has shared state or mutates source | Use non-interfering operations and appropriate result structures |
| `parallelStream().forEach` order varies | Parallel execution does not preserve action order | Use `forEachOrdered` if order is actually needed |
| Iterating synchronized collection still fails | Failed to hold lock throughout traversal | Synchronize per the wrapper's contract |
| Removing elements skips subsequent ones | Iterating by ascending index while deleting shifts indices | Use `removeIf`, an iterator, or an appropriate index strategy |

## 17. Checklist when writing Java 27 code

- Does the collection being used guarantee traversal order?
- Is the code read-only, modifying elements, or structurally adding/removing?
- When removing during traversal, can `removeIf` or `Iterator.remove` be used?
- Does the implementation's iterator support `remove`/`set`/`add`?
- Do `forEach`, `forEachRemaining`, or Stream callbacks accidentally mutate the source?
- Is fail-fast being mistaken for synchronization or a guaranteed exception?
- Across multiple threads, is the collection snapshot, weakly consistent, or in need of explicit locking?
- Is a point-in-time consistent result needed, or are incremental updates acceptable?
- Does the Spliterator report the exact characteristics the algorithm relies on?
- After splitting, is each Spliterator handed to a single thread with clear ownership?
- Are sequential or parallel streams being used, and are processing functions non-interfering?
- When copying is required, are structural copies distinguished from deep copies of element objects?

## Official references

- [Iterator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Iterator.html)
- [Iterable — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Iterable.html)
- [ListIterator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ListIterator.html)
- [Collection — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collection.html)
- [Spliterator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Spliterator.html)
- [Spliterators — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Spliterators.html)
- [ArrayList — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ArrayList.html)
- [ConcurrentModificationException — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ConcurrentModificationException.html)
- [CopyOnWriteArrayList — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html)
- [ConcurrentHashMap — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
- [StreamSupport — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/StreamSupport.html)
