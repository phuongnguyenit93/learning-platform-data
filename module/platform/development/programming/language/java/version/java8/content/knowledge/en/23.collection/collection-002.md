# `Collection.removeIf()` and Conditional Removal (Java 8+)

**`Collection.removeIf(Predicate)`** is an API added in Java 8 to **remove directly from a collection every element that satisfies a condition**. This method replaces manual removal loops that easily cause `ConcurrentModificationException`, while clearly expressing the intent: "remove all elements with property X".

Unlike `Stream.filter(...)`, `removeIf(...)` **mutates the original collection**. It does not create a new result list and does not return the removed elements: the return value is a `boolean` indicating **whether at least one element was removed**.

The contracts in this article remain supported in modern JDKs; runnable examples only use APIs available since Java 8. Options introduced in Java 9/10/11/16 and later are explicitly marked with their version to avoid confusing them with Java 8.

## 1. Syntax and Core Behavior

In the `java.util.Collection<E>` interface:

```java
default boolean removeIf(Predicate<? super E> filter)
```

- `E`: the element type stored in the collection.
- `Predicate<? super E>`: a function that takes an element and returns `true` or `false`.
- If `filter.test(element)` returns `true`: that element **is removed** from the collection.
- If it returns `false`: that element **is retained**.
- Returns `true` if the collection changed because at least one element was removed; returns `false` if no elements were removed.
- If `filter` itself is passed as `null`, the method throws `NullPointerException`.
- This is an **optional operation**: some collections do not support removal and may throw `UnsupportedOperationException`.

Short example (snippet assumes `java.util.*` is imported):

```java
List<Integer> numbers =
    new ArrayList<>(Arrays.asList(2, 3, 4, 5, 6, 7, 8));

boolean changed = numbers.removeIf(n -> n % 2 == 0);

System.out.println(changed); // true
System.out.println(numbers); // [3, 5, 7]
```

Note that the condition is **the opposite of retention intent**: `n % 2 == 0` means *remove even numbers*, so odd numbers remain. If you want to keep even numbers, write `removeIf(n -> n % 2 != 0)`.

Another call that finds no elements to remove:

```java
boolean removedNegatives = numbers.removeIf(n -> n < 0);
// false, numbers is still [3, 5, 7].
```

Do not use the `changed` variable as the count of removed elements: it is only a `boolean` flag. If you need the count, you can take the difference in `size()` before/after removal **in a context without concurrent modifications**, or build appropriate reporting logic.

## 2. How Does `removeIf` Differ from `remove`, `removeAll`, `retainAll`, and `filter`?

| API | Criterion | Modifies Original Collection? | Characteristics |
| --- | --- | --- | --- |
| `collection.remove(object)` | A single value by `equals` | Yes | Removes **one matching occurrence** if the collection allows duplicates |
| `collection.removeIf(predicate)` | Logical condition on each element | **Yes** | Removes **every element** evaluated as matching the condition |
| `collection.removeAll(other)` | Elements belonging to another collection | Yes | Removes the intersection according to membership rules |
| `collection.retainAll(other)` | Elements **not belonging** to another collection | Yes | Retains only elements appearing in `other` |
| `collection.clear()` | Unconditional | Yes | Removes everything if the collection supports it |
| `stream.filter(predicate).collect(...)` | Condition to **keep** elements | **Does not** modify the source when used properly | Produces a separate collected result, possibly changing the collection type |

Illustrative example:

```java
List<String> a = new ArrayList<>(Arrays.asList("red", "blue", "red"));
a.remove("red");                  // [blue, red]
a.removeIf("red"::equals);        // [blue]
```

Distinction: `remove("red")` only removes one matching occurrence in a `List`, whereas `removeIf("red"::equals)` removes **all** remaining occurrences of `"red"`. The predicate `"red"::equals` is also **safe when encountering null elements** because the receiver is a non-null string literal.

If the goal is to create a new list while keeping the original intact:

```java
List<Integer> original =
    new ArrayList<>(Arrays.asList(1, 2, 3, 4, 5));

List<Integer> oddCopy = original.stream()
    .filter(n -> n % 2 != 0)
    .collect(Collectors.toList());

// original: [1, 2, 3, 4, 5]
// oddCopy:  [1, 3, 5]
```

`Collectors.toList()` has existed since Java 8, but **does not guarantee** the implementation type or mutability of the returned list. If you explicitly want a mutable `ArrayList`, use `Collectors.toCollection(ArrayList::new)`. Since Java 16, there is also `stream.toList()` (which returns an unmodifiable list), though that **is not a Java 8 API**.

**Rule of thumb:** use `removeIf` when you want to mutate *the existing collection itself* and are allowed to mutate it; use `filter` when you need to preserve the source, want a new result, or are building an immutable pipeline.

## 3. Default Mechanism Based on `Iterator.remove()`

`removeIf` is a **default method** on `Collection`. The API documentation describes the default mechanism as follows:

1. Obtain the collection's `iterator()`.
2. Traverse each remaining element using `Iterator.next()`.
3. Call `filter.test(element)`.
4. If the predicate returns `true`, call **`Iterator.remove()`** to remove the element just visited.
5. Continue until finished, returning `true` if any removal succeeded.

You can visualize the **conceptually** equivalent code:

```java
static <E> boolean removeMatching(Collection<E> c,
                                  Predicate<? super E> filter) {
    Objects.requireNonNull(filter);
    boolean changed = false;
    Iterator<E> it = c.iterator();
    while (it.hasNext()) {
        E item = it.next();
        if (filter.test(item)) {
            it.remove();
            changed = true;
        }
    }
    return changed;
}
```

This is an **illustrative function**, not code to write in an application to replace `removeIf`. Implementations such as `ArrayList` may **override** the method with a more optimized algorithm; do not deduce the exact complexity of every collection type solely from the default implementation.

If the iterator **does not support `remove()`** and there is at least one element the predicate wants to remove, the default implementation will throw `UnsupportedOperationException` at the first matching element. A concrete implementation may override this and have different throwing behavior; therefore, check the **contract of the specific collection**, rather than assuming every `Collection` instance supports removal.

### Why Avoid Removing Directly Inside a `for-each` Loop?

This is a common way to trigger an error when iterating an `ArrayList`:

```java
List<Integer> values = new ArrayList<>(Arrays.asList(1, 2, 3, 4));

// DO NOT do this: structurally modifying the list via the list itself while an iterator is traversing.
// for (Integer value : values) {
//     if (value % 2 == 0) values.remove(value);
// }
```

The `for-each` loop uses an iterator under the hood. Structurally modifying the collection through another path while traversing can cause `ConcurrentModificationException` or undesired behavior. The **fail-fast** mechanism is a best-effort error detection feature in some iterators, **not** a guarantee of correctness or multithreaded safety.

Write instead:

```java
values.removeIf(value -> value % 2 == 0);
// values = [1, 3]
```

If you genuinely need fine-grained operations while iterating, you can use `Iterator.remove()` properly—only after `next()` and at most once per element:

```java
Iterator<Integer> it = values.iterator();
while (it.hasNext()) {
    if (it.next() > 2) {
        it.remove();
    }
}
```

For a single condition, `removeIf` is shorter and more expressive.

## 4. Writing Readable, Accurate, and `null`-Safe Predicates

### Combining Conditions with `&&` and `||`

Suppose a task has `status` and `priority` fields. You want to:

- Remove every task with status `CANCELLED`.
- Or remove `DONE` tasks whose priority is less than 3.
- Keep `OPEN` tasks and `DONE` tasks with priority 3 or higher.

Write:

```java
tasks.removeIf(task ->
    "CANCELLED".equals(task.status)
        || ("DONE".equals(task.status) && task.priority < 3));
```

This is an illustrative snippet; the `Task` class and `tasks` list are fully declared in Section 10. Parentheses clarify precedence between `||` and `&&`, preventing accidental removal.

You can extract predicates into business-readable names:

```java
Predicate<Task> cancelled = t -> "CANCELLED".equals(t.status);
Predicate<Task> lowPriorityDone =
    t -> "DONE".equals(t.status) && t.priority < 3;

tasks.removeIf(cancelled.or(lowPriorityDone));
```

`Predicate.and(...)`, `Predicate.or(...)`, and `Predicate.negate()` are Java 8 APIs; they let you compose rules clearly and **short-circuit** with standard logical semantics.

### Handling `null` Elements

Some collections, such as `ArrayList`, allow `null`. The following statement is unsafe if `null` is present:

```java
// Unsafe if s == null:
// tokens.removeIf(s -> s.trim().isEmpty());
```

Correct way in Java 8:

```java
List<String> tokens = new ArrayList<>(
    Arrays.asList("Java", null, "", "  ", "Stream"));

tokens.removeIf(s -> s == null || s.trim().isEmpty());
// [Java, Stream]
```

Thanks to `||` short-circuiting, when `s == null` is `true`, Java does not call `s.trim()`. `String.trim().isEmpty()` is a simple way to handle basic whitespace, though it is not completely identical to `String.isBlank()` (added in Java 11) because whitespace recognition rules differ. Choose checks suited to internationalized data and your target JDK.

### Predicates Should Be Pure and Stable

An ideal predicate only **reads the element and necessary immutable data** and returns a boolean; avoid:

- Calling `collection.add/remove/clear` directly inside the predicate traversing that collection.
- Modifying fields involved in `equals/hashCode` of elements in a `HashSet` or keys in a `Map`.
- Accessing mutable state updated concurrently by multiple threads without synchronization.
- Performing network calls, database writes, emitting events, or logging with hard-to-repeat side effects inside element selection logic.
- Relying on the order in which the predicate is invoked when the collection does not guarantee iteration order.

If the predicate throws an exception, the exception is propagated to the caller. **There is no general guarantee that `removeIf` will roll back all prior removals**, because handling depends on the implementation; do not treat `removeIf` as an all-or-nothing business data transaction.

## 5. Removal Support by Collection Type

| Collection / List Source | Is `removeIf` Suitable? | Notes |
| --- | --- | --- |
| `ArrayList` | Yes | Supports removal; preserves relative order of remaining elements |
| `LinkedList` | Yes | Supports removal; performance differs from `ArrayList` depending on the operation |
| `HashSet` | Yes | Removes elements matching predicate; iteration order is not guaranteed |
| `LinkedHashSet` | Yes | When iterating, preserves insertion order of remaining elements |
| `TreeSet` | Yes | Maintains comparator sort order after removal |
| `Arrays.asList(...)` | **Does not allow element removal** | Fixed-size list; if an element matches for removal, throws `UnsupportedOperationException` |
| `Collections.unmodifiableList(...)` | **No** | Unmodifiable view; mutation operations are rejected |
| `List.of(...)` | **No** | Unmodifiable list, introduced in Java 9; does not accept `null` elements |
| `List.copyOf(...)` | **No** | Introduced in Java 10; unmodifiable copy and does not accept null |
| `CopyOnWriteArrayList` | Yes, via override | Suitable for read-heavy workloads; updates incur copy overhead |
| `Map.entrySet()/keySet()/values()` | Depends on map/view | These are `Collection` views; removing on a supported view can remove **entries from the underlying map** |

`Collection` is an abstraction with many implementations; **you cannot infer mutability solely from a variable type of `List`, `Set`, or `Collection`**.

### `Arrays.asList`: Fixed-Size List

```java
List<Integer> fixedSize = Arrays.asList(1, 2, 3);

// Matching element exists, but the list does not support removal:
// fixedSize.removeIf(n -> n == 2); // UnsupportedOperationException
```

`Arrays.asList` allows replacing an element via `set(index, value)` but **does not change the number of elements** via `add` or `remove`. To remove elements, copy first:

```java
List<Integer> editable = new ArrayList<>(Arrays.asList(1, 2, 3));
editable.removeIf(n -> n == 2);
// [1, 3]
```

Do not rely on whether `removeIf` necessarily throws an exception when **no elements match**: implementations that do not support modification may handle that case differently. The key point to remember is that it **is not a source for performing actual removals**.

### Unmodifiable Lists

`Collections.unmodifiableList(source)` (available before Java 8 and still supported) creates a **view that disallows modification through that view**. Calling `removeIf` will be rejected. If the underlying `source` is still referenced and modified via another path, the contents seen through the view can change; an "unmodifiable view" **does not mean the data is a snapshot or deeply immutable**.

Java 9+ has `List.of(...)`; Java 10+ has `List.copyOf(...)`. Neither supports removal, and both are APIs added in modern versions rather than original Java 8. For a mutable list, explicitly convert to `new ArrayList<>(readOnly)` when you want an independent copy before removing.

### `CopyOnWriteArrayList` in Multithreaded Environments

`CopyOnWriteArrayList` manages snapshots for iterators, and mutating operations like `removeIf` are supported by the implementation according to its policy. Because it must copy data on updates, this structure **should not be chosen just for frequent bulk removals** on very large lists. It is better suited when reads heavily outnumber mutations.

`CopyOnWriteArrayList` has an `Iterator` that does not support `Iterator.remove()`, yet **the collection itself overrides `removeIf`**, so do not assume every collection whose iterator lacks `remove` must also reject `removeIf`. Only the *default implementation* depends directly on `Iterator.remove()`.

## 6. Conditional Removal in `Set` and `Map`

### `Set`

`Set` inherits `Collection.removeIf`. Example:

```java
Set<String> tags = new LinkedHashSet<>(
    Arrays.asList("java", "old", "stream", "archived"));

tags.removeIf(tag -> tag.equals("old") || tag.startsWith("a"));
// [java, stream]
```

If you replace `LinkedHashSet` with `HashSet`, the result still contains only `"java"` and `"stream"`, but **iteration order is not guaranteed**. If replaced with `TreeSet`, the set always adheres to comparator order.

Do not use `removeIf` as a way to "edit" fields inside an object currently serving as a key in a hash-based collection; mutating fields that determine `equals/hashCode` while the element remains in the set can leave the structure inconsistent.

### `Map`: Operating on Views

The `Map` interface **does not extend `Collection`**, so you cannot call `map.removeIf(...)` directly. Instead, `entrySet()`, `keySet()`, and `values()` return `Collection`-family views where, on maps that support mutation, removing elements from the view removes the corresponding **mappings** from the map.

Example removing every entry with a value less than 3:

```java
Map<String, Integer> counts = new LinkedHashMap<>();
counts.put("java", 5);
counts.put("old", 1);
counts.put("stream", 4);

counts.entrySet().removeIf(entry -> entry.getValue() < 3);
// {java=5, stream=4}
```

Other options:

```java
counts.keySet().removeIf(key -> key.startsWith("tmp-"));
counts.values().removeIf(value -> value == 0);
```

These snippets assume `counts` is a map whose views support removal (such as `LinkedHashMap` in the example). `keySet()` selects by **key**, `values()` selects by **value**, and `entrySet()` sees both key and value simultaneously. For an unmodifiable map or a view with other constraints, `UnsupportedOperationException` may be thrown.

When the condition depends on both key and value, `entrySet().removeIf(...)` is usually more readable than manually iterating `keySet()` and calling `map.remove(key)`.

## 7. Removing in `subList`: Modifying the Parent List Too

`List.subList(fromIndex, toIndex)` typically returns a **view** of a slice of the list, not an independent data copy. Therefore:

```java
List<Integer> parent =
    new ArrayList<>(Arrays.asList(0, 1, 2, 3, 4, 5));

parent.subList(1, 5).removeIf(n -> n % 2 == 0);
// parent = [0, 1, 3, 5]
```

The `subList(1,5)` slice is initially `[1,2,3,4]`; `removeIf` removes 2 and 4 from the parent list itself. The view/parent contract of each implementation must be respected. With `ArrayList`, structurally modifying the parent list through another path while still using an old `subList` can make operations on the view invalid.

If you want to remove **without** touching `parent`:

```java
List<Integer> part = new ArrayList<>(parent.subList(1, 3));
part.removeIf(n -> n > 1);
```

Here `part` is an independent list; removing elements from `part` does not remove elements from `parent`.

## 8. Exceptions, Ordering, and Atomicity Limits

### Common Exceptions to Know

| Situation | Possible Behavior |
| --- | --- |
| Passing `null` as `Predicate` | `NullPointerException` |
| Element is null, but predicate calls a method on it | `NullPointerException` inside the predicate |
| Collection/view does not support removal and a removal is requested | `UnsupportedOperationException` |
| Predicate itself throws a `RuntimeException` | Exception is propagated to the caller |
| Other code mutates an `ArrayList` without synchronization during traversal | May throw `ConcurrentModificationException` or exhibit undefined behavior that cannot be relied upon |
| Predicate mutates the same collection being processed | Violates stable traversal assumptions; may cause errors or unexpected results |

**Core point:** `removeIf` is an **in-memory** collection update operation, not a database transaction. It does not automatically issue `DELETE` to a database, synchronize to storage, or promise rollback if the predicate or traversal fails. If business data requires **all-or-nothing**, design a transaction or build a new result and swap the reference only after validation.

### Order of Remaining Elements

For a `List` that maintains encounter order, `removeIf` is not a sorting operation. It **preserves the relative order of unremoved elements**. Example:

```java
List<String> stages = new ArrayList<>(
    Arrays.asList("NEW", "DONE", "RUNNING", "DONE", "FAILED"));

stages.removeIf("DONE"::equals);
// [NEW, RUNNING, FAILED]
```

`HashSet` does not guarantee iteration order, and `removeIf` cannot be used to establish a specific order for that set either.

## 9. Performance and Multithreading Notes

### Implementation-Dependent Performance

- `ArrayList` has an optimized bulk removal mechanism in common JDKs; multiple elements are filtered in a single pass, making it well suited for in-place removal.
- `LinkedList` uses a linked structure; removing via an iterator has different characteristics from index-based shifting in an array-backed list.
- `HashSet` and `LinkedHashSet` are not array-backed lists and carry hash-structure overhead; ordering is not a strength of `HashSet`.
- The default `Collection.removeIf` relies on `Iterator.remove()`; if an implementation's per-element removal is expensive, total runtime can differ significantly from `ArrayList`.
- `CopyOnWriteArrayList` pays the cost of creating a copy on modification; suitable for read-heavy workloads.

Do not claim every collection runs `removeIf` in `O(n)` with the same constant factor or zero allocations. For large datasets, measure with the actual collection type and removal ratio.

### Thread Safety

`ArrayList.removeIf` **is not automatically safe if other threads concurrently modify or traverse the same list**. Having a method named `removeIf` does not eliminate the collection's synchronization requirements. Likewise, calling `parallelStream().forEach(list::remove)` is not equivalent to `removeIf` and can corrupt data structures without synchronization.

If multiple threads need to update concurrently, choose a concurrent structure suited to the **actual operations needed**, define a consistency policy, and protect multi-step operation sequences. `CopyOnWriteArrayList` is an option for frequently read, rarely updated lists; do not assume it is optimal for high-frequency bulk removals.

Predicates carrying state modifiable by another thread are also hard to test and reproduce. For business-rule removals, pin down required inputs/snapshots or synchronize at an appropriate scope before calling.

## 10. Complete, Runnable Java Program

Create file **`CollectionRemoveIfDemo.java`**. The program uses Java 8 APIs and runs on JDK 17+; cases that disallow removal catch the exception and print a deterministic message to observe behavior.

```java
import java.util.*;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.stream.Collectors;

public class CollectionRemoveIfDemo {
    static final class Task {
        final int id;
        final String status;
        final int priority;

        Task(int id, String status, int priority) {
            this.id = id;
            this.status = status;
            this.priority = priority;
        }

        @Override
        public String toString() {
            return id + ":" + status + ":" + priority;
        }
    }

    public static void main(String[] args) {
        List<Integer> numbers = new ArrayList<>(
                Arrays.asList(2, 3, 4, 5, 6, 7, 8));
        boolean changed = numbers.removeIf(n -> n % 2 == 0);
        boolean changedAgain = numbers.removeIf(n -> n < 0);
        System.out.println("removed evens: " + changed + " -> " + numbers);
        System.out.println("removed negatives: " + changedAgain);

        List<String> tokens = new ArrayList<>(
                Arrays.asList("Java", null, "", "  ", "Stream"));
        tokens.removeIf(s -> s == null || s.trim().isEmpty());
        System.out.println("clean tokens: " + tokens);

        List<Task> tasks = new ArrayList<>(Arrays.asList(
                new Task(101, "DONE", 2),
                new Task(102, "OPEN", 4),
                new Task(103, "CANCELLED", 1),
                new Task(104, "DONE", 5)));
        tasks.removeIf(t -> "CANCELLED".equals(t.status)
                || ("DONE".equals(t.status) && t.priority < 3));
        System.out.println("active tasks: " + tasks);

        Set<String> tags = new LinkedHashSet<>(
                Arrays.asList("java", "old", "stream", "archived"));
        tags.removeIf(tag -> tag.equals("old") || tag.startsWith("a"));
        System.out.println("tags: " + tags);

        Map<String, Integer> counts = new LinkedHashMap<>();
        counts.put("java", 5);
        counts.put("old", 1);
        counts.put("stream", 4);
        counts.entrySet().removeIf(e -> e.getValue() < 3);
        System.out.println("map: " + counts);

        List<Integer> original = new ArrayList<>(
                Arrays.asList(1, 2, 3, 4, 5));
        List<Integer> oddCopy = original.stream()
                .filter(n -> n % 2 != 0)
                .collect(Collectors.toList());
        System.out.println("filter original: " + original);
        System.out.println("filter result: " + oddCopy);

        List<Integer> fixedSize = Arrays.asList(1, 2, 3);
        try {
            fixedSize.removeIf(n -> n == 2);
        } catch (UnsupportedOperationException ex) {
            System.out.println("fixed-size: UnsupportedOperationException");
        }

        List<Integer> readOnly = Collections.unmodifiableList(
                new ArrayList<>(Arrays.asList(1, 2, 3)));
        try {
            readOnly.removeIf(n -> n == 2);
        } catch (UnsupportedOperationException ex) {
            System.out.println("read-only: UnsupportedOperationException");
        }

        CopyOnWriteArrayList<Integer> cow =
                new CopyOnWriteArrayList<>(Arrays.asList(1, 2, 3, 4));
        cow.removeIf(n -> n > 2);
        System.out.println("copy-on-write: " + cow);

        List<Integer> parent = new ArrayList<>(
                Arrays.asList(0, 1, 2, 3, 4, 5));
        parent.subList(1, 5).removeIf(n -> n % 2 == 0);
        System.out.println("subList parent: " + parent);
    }
}
```

Run command (JDK 17+):

```bash
javac -encoding UTF-8 CollectionRemoveIfDemo.java
java CollectionRemoveIfDemo
```

**Expected Output:**

```text
removed evens: true -> [3, 5, 7]
removed negatives: false
clean tokens: [Java, Stream]
active tasks: [102:OPEN:4, 104:DONE:5]
tags: [java, stream]
map: {java=5, stream=4}
filter original: [1, 2, 3, 4, 5]
filter result: [1, 3, 5]
fixed-size: UnsupportedOperationException
read-only: UnsupportedOperationException
copy-on-write: [1, 2]
subList parent: [0, 1, 3, 5]
```

**Explanation of Each Result:**

1. Even numbers 2, 4, 6, 8 are removed from `numbers`, leaving 3, 5, 7; the second call finds no negative numbers and returns `false`.
2. `tokens` removes null, empty strings, and strings consisting of basic whitespace without throwing `NullPointerException`.
3. Task 101 is removed because it is `DONE` with priority 2; task 103 is removed because it is `CANCELLED`. Task 104 is kept because it is `DONE` with priority 5.
4. `LinkedHashSet` removes the two tags `"old"` and `"archived"`, preserving the insertion order of `"java"` and `"stream"`.
5. `counts.entrySet().removeIf(...)` removes the `old=1` mapping from the original map, keeping the remaining two mappings.
6. `Stream.filter` creates `oddCopy` without modifying `original`.
7. `Arrays.asList` and `Collections.unmodifiableList` illustrate two distinct reasons for **not supporting removal**.
8. `CopyOnWriteArrayList` supports `removeIf` through its own implementation, even though its snapshot iterator does not allow `remove()`.
9. `subList` is a view of `parent`; removing 2 and 4 in the visible range also leaves the parent list with `[0,1,3,5]`.

All examples whose output depends on order use `List`, `LinkedHashSet`, or `LinkedHashMap` to avoid relying on the unspecified iteration order of `HashSet`/`HashMap`.

## 11. Common Mistakes and How to Handle Them

| Mistake | Why It Can Be Wrong | How to Handle |
| --- | --- | --- |
| Thinking `removeIf(p)` **keeps** elements when `p == true` | Confusing it with `Stream.filter` | Remember `true` = **remove** |
| Using `remove(object)` when intending to remove all occurrences | `List.remove(Object)` removes only one matching occurrence | Use `removeIf(x -> Objects.equals(x, value))` |
| Removing with `list.remove(x)` inside `for-each` | Structurally modifies the list outside the active iterator | Use `removeIf` or `Iterator.remove` properly |
| Assuming every `List` is resizable | `Arrays.asList` is fixed-size, and many lists are unmodifiable | Create `new ArrayList<>(source)` when a mutable copy is needed |
| Calling a method on an element that could be `null` | Predicate throws `NullPointerException` | Check `x == null` first or use a null-safe pattern |
| Assuming `removeIf` returns the number of removed elements | It returns `boolean` | Compute the size difference when no concurrent modifications exist |
| Adding/removing collection elements inside the predicate | Can break the iterator or cause unpredictable state | Predicates should only evaluate the condition |
| Using `stream.filter` and thinking the original list changed | `filter` only creates a pipeline; it does not mutate the source list | Use `removeIf` when in-place updates are required |
| Calling `map.removeIf` | `Map` does not extend `Collection` | Use `entrySet()/keySet()/values().removeIf` as needed |
| Treating `Collections.unmodifiableList` as a snapshot | It is a view; changes via the backing list can still show up | Copy or use an appropriate immutable API |
| Thinking `removeIf` automatically rolls back if the predicate throws | The API does not guarantee general atomic rollback | Separate validation and controlled update steps if transactionality is needed |
| Thinking `removeIf` is automatically thread-safe because Java 8 has lambdas | Thread safety depends on the collection and how it is used | Choose an appropriate concurrent collection or lock scope |
| Using `CopyOnWriteArrayList` for very large, continuously mutated data | Copy-on-write increases update cost | Choose a structure based on actual read/write ratios |
| Assuming `List.of` or `String.isBlank` exists in Java 8 | They were introduced in Java 9 and Java 11 | Use APIs matching the target JDK; document the version |
| Removing via `subList.removeIf` and being surprised the parent list changed | `subList` is typically a view, not a copy | Create `new ArrayList<>(subList)` if independence is desired |

## 12. Self-Check Exercises

### Exercise 1 — Remove by Value Range

Given:

```java
List<Integer> scores =
    new ArrayList<>(Arrays.asList(4, 7, 10, 12, 15, 20));
```

Requirement: remove elements where `x < 10` or `x > 15`.

**Answer:**

```java
scores.removeIf(x -> x < 10 || x > 15);
// [10, 12, 15]
```

### Exercise 2 — Keep Valid Names

Given:

```java
List<String> names =
    new ArrayList<>(Arrays.asList("An", null, " ", "Binh", ""));
```

Remove null names and empty/basic-whitespace-only names using Java 8 syntax.

**Answer:**

```java
names.removeIf(s -> s == null || s.trim().isEmpty());
// [An, Binh]
```

### Exercise 3 — Choose In-Place or Copy

A service receives a list of orders from a caller; the service contract **must not mutate the caller's list**. Should you use `orders.removeIf(...)`?

**Answer:** You should not mutate the caller's object directly. Choose `orders.stream().filter(keepCondition).collect(...)` or create `new ArrayList<>(orders)` and then call `removeIf`. The decision must be based on ownership and mutability contracts, not merely statement brevity.

### Exercise 4 — Remove Mappings from a Map

Given a `Map<String,Integer>` storing occurrence counts, remove every mapping with value 0 without manually creating an iterator to call `map.remove(key)`.

**Answer:**

```java
counts.entrySet().removeIf(entry -> entry.getValue() == 0);
```

This assumes `counts` is a mutable map and values are non-null. If values can be null, define the policy explicitly and write the predicate accordingly.

### Exercise 5 — Mid-Execution Exception

A predicate processes three elements and then throws `IllegalArgumentException` on the fourth element. Can you assert that the collection definitely retains all its original data?

**Answer:** No. `removeIf` has no general rollback contract. Specific implementations and removal timing may vary across collections; business logic needing transactions must be designed separately.

### Exercise 6 — Fixed-Size List

Why is the following snippet not a valid way to remove the value 2?

```java
List<Integer> values = Arrays.asList(1, 2, 3);
// values.removeIf(x -> x == 2);
```

**Answer:** `Arrays.asList` creates a fixed-size list that does not support actual removal. You must copy it into a mutable `ArrayList` before removing, or use `Stream.filter` to build a new result list.

## 13. Checklist for Using `removeIf` in Real Projects

- [ ] Do you genuinely want to mutate **the original collection itself**, or do you need to preserve the source and create a new result?
- [ ] Does the current collection support removal? Is it `Arrays.asList`, an unmodifiable view, or a custom collection?
- [ ] Does the predicate return `true` specifically for **elements to remove**?
- [ ] Is the predicate safe with `null` and nullable fields?
- [ ] Does the predicate have any side effect that mutates the collection being traversed?
- [ ] When removing through a `subList` or `Map` view, have you accepted the impact on the underlying structure?
- [ ] Are there requirements for removed element counts, audit logging, or recovery? Is a `boolean` sufficient?
- [ ] Could an exception in the predicate leave business state needing rollback or recovery?
- [ ] Are other threads concurrently reading/modifying the data and requiring synchronization?
- [ ] Are you using APIs actually available in the target deployment JDK version?
- [ ] Have you tested enough edge cases: empty list, no matching elements, all matching elements, duplicates, null values, unmodifiable collection?

**Remember:** `Collection.removeIf(predicate)` is a concise, modern, and still-supported way to perform **conditional in-place removal**. Use it when the collection permits mutation, the predicate is clear, and access is controlled; use `Stream.filter` when you need a new result and want to keep the source unchanged.

### Official, Still-Applicable API Documentation

- [`Collection.removeIf` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collection.html): signature, optional operation, default implementation using `Iterator.remove`, return value, and exceptions.
- [`Predicate` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/function/Predicate.html): `test`, `and`, `or`, and `negate`.
- [`ArrayList` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ArrayList.html): mutable list behavior.
- [`Collections.unmodifiableList` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html): unmodifiable view.
- [`CopyOnWriteArrayList` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): snapshot read policy and copy-on-write updates.
- [`Stream.filter` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): retaining elements to produce a new result.
