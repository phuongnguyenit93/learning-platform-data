# Restrictions on Adding, Removing, Replacing, and Sorting the Result of `List.copyOf` (Java 10+)

## 1. Objectives

`List.copyOf(Collection<? extends E>)` has existed since **Java 10** and remains a common API in modern Java. It returns a list **that cannot be modified through the `List` interface** (*unmodifiable list*) containing the elements of the source collection at copy time.

It is the right choice when handing read-only data to another part of the program, and **not** the right choice if you intend to continue calling `add`, `remove`, `set`, `replaceAll`, or `sort` directly on the result. Those mutating operations are rejected with `UnsupportedOperationException`.

After this lesson, you should know how to:

1. Distinguish **reading a list** from **modifying a list** after calling `List.copyOf`.
2. Understand why not only adding/removing, but also overwriting elements and sorting in place are prohibited.
3. Use `new ArrayList<>(...)` to create a mutable copy when modifications are genuinely needed.
4. Create **a new sorted result** using streams and understand that that result may still be unmodifiable.
5. Distinguish the `List.copyOf` snapshot from `Collections.unmodifiableList`, `Arrays.asList`, and other list APIs.
6. Identify limitations regarding `null`, mutable element objects, ordering, and thread safety.

Only currently supported behaviors and APIs are used. The complete example uses **Java 17+** because of `Stream.toList()` (added in Java 16); `List.copyOf` itself has been available since Java 10.

## 2. What Does `List.copyOf` Guarantee?

Example:

```java
var source = new java.util.ArrayList<>(
        java.util.List.of("pear", "apple", "banana"));

var result = java.util.List.copyOf(source);

System.out.println(result);        // [pear, apple, banana]
System.out.println(result.get(1)); // apple
System.out.println(result.size()); // 3
```

The snippet above is used inside a method body, not as a standalone runnable Java file.

Properties of `result`:

- **Unmodifiable:** `List` methods that modify contents are not supported. The variable's static type may be `List<String>`, but the `List` interface does not mean every implementation permits modification.
- **Structural snapshot:** adding, removing, or replacing element references in `source` after copying does not alter the received result. This is not a live unmodifiable view directly over a mutable source `ArrayList`.
- **Iteration order:** elements are stored in the source collection's iteration order. If the source is a `List`, list order is preserved. The method **does not sort automatically**.
- **Preserves duplicates:** `List.copyOf(List.of("A", "B", "A"))` still has three elements.
- **Rejects `null`:** a `null` source or any `null` element in the source results in `NullPointerException`.
- **Shallow copy:** references to element objects are retained; those objects are not deep-cloned. Mutable objects inside can be modified via other references.
- **No separate identity guarantee:** the JDK may reuse an already suitable unmodifiable list. Do not rely on `source == result` or runtime class names to determine behavior.

Calls such as `get`, `size`, `contains`, `indexOf`, `for-each` traversal, and reading via iterator remain valid. The restriction applies to operations that attempt to **modify the list or the slots holding elements**.

## 3. Matrix of Allowed and Prohibited Operations

| Operation | Example | On a list from `List.copyOf` |
| --- | --- | --- |
| Read by index | `get(0)` | Allowed |
| Count / search | `size()`, `contains(x)`, `indexOf(x)` | Allowed |
| Iterate elements | `for-each`, `iterator().next()`, `stream()` | Allowed |
| Take a slice for reading | `subList(from, to)` | Allowed; the slice also cannot be used to modify the source |
| Add elements | `add`, `addAll` | Not allowed |
| Remove elements | `remove`, `removeAll`, `retainAll`, `clear`, `removeIf` | Not allowed |
| Replace value at index | `set(index, item)` | Not allowed |
| Bulk replace | `replaceAll(operator)` | Not allowed |
| Sort in place | `sort(comparator)`, `Collections.sort(list)` | Not allowed |
| Reverse / shuffle / swap | `Collections.reverse/shuffle/swap/fill/rotate` | Not allowed |
| Modify via iterator | `Iterator.remove`, `ListIterator.set/add/remove` | Not allowed |

Operations attempting modification are rejected at runtime with `UnsupportedOperationException`. An algorithm on an empty list or a case that happens not to invoke a mutator might finish without throwing an error; **that is not a sign that the list is mutable**. Do not rely on a "no-op mutation attempt" to test mutability. Rely on the return contract of `List.copyOf`.

## 4. Adding and Removing: Cannot Change Element Count

```java
var names = java.util.List.copyOf(
        java.util.List.of("Ada", "Linus", "Grace"));

// names.add("James");                 // UnsupportedOperationException
// names.add(0, "James");              // UnsupportedOperationException
// names.addAll(List.of("Ken"));       // UnsupportedOperationException
// names.remove("Ada");                // UnsupportedOperationException
// names.remove(0);                    // UnsupportedOperationException
// names.clear();                      // UnsupportedOperationException
// names.removeIf(s -> s.startsWith("A")); // UnsupportedOperationException
```

The commented lines are **deliberate examples of rejected statements**, not statements to execute. Having a result of type `List<String>` or declaring the variable with `var` does not make the object mutable.

If you need to add elements before returning a result to callers:

```java
var working = new java.util.ArrayList<>(
        java.util.List.of("Ada", "Linus"));

working.add("Grace");
var published = java.util.List.copyOf(working);

System.out.println(published); // [Ada, Linus, Grace]
```

This pattern can be called **build mutable, publish unmodifiable**:

1. Intentionally create a mutable list to process the data.
2. Perform additions, removals, sorting, or replacements.
3. Use `List.copyOf` to finalize a read-only snapshot.
4. After publishing, do not call mutators on the snapshot; if a new version is needed, create another mutable copy.

Declaring `final var published` is also not the reason the list is unmodifiable. `final` forbids **reassigning the variable reference**, whereas `List.copyOf` forbids **modifying the list contents via the `List` API**. These are two separate concepts.

## 5. Replacing: `set` and `replaceAll` Are Also Forbidden

Many people assume only size-changing operations are disallowed, while replacing an element at an existing index is allowed. That is **wrong**:

```java
var colors = java.util.List.copyOf(
        java.util.List.of("red", "green", "blue"));

// colors.set(1, "yellow");                 // UnsupportedOperationException
// colors.replaceAll(String::toUpperCase);  // UnsupportedOperationException
```

`set(1, ...)` replaces the element reference at position 1. `replaceAll` replaces values at positions after applying a function. Both are still mutators even though the list size does not change.

### Right Way to Replace A: Make a Mutable Copy First

```java
var original = java.util.List.copyOf(
        java.util.List.of("red", "green", "blue"));

var editable = new java.util.ArrayList<>(original);
editable.set(1, "yellow");
editable.replaceAll(String::toUpperCase);

var revised = java.util.List.copyOf(editable);

System.out.println(revised);  // [RED, YELLOW, BLUE]
System.out.println(original); // [red, green, blue]
```

`editable` can be modified because it is a new `ArrayList`. `revised` is a new unmodifiable snapshot. `original` remains intact.

### Right Way to Replace B: Create a New Result from a Stream

```java
var original = java.util.List.copyOf(
        java.util.List.of("red", "green", "blue"));

var uppercase = original.stream()
        .map(String::toUpperCase)
        .toList();

System.out.println(uppercase); // [RED, GREEN, BLUE]
```

`Stream.toList()` has existed since **Java 16**, and its result is **unmodifiable**. It does not create a list where `set` or `add` can be called afterward. On projects restricted to Java 10, you can replace it with:

```java
var uppercase = original.stream()
        .map(String::toUpperCase)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

`Collectors.toUnmodifiableList()` was introduced in Java 10. For problems requiring modification by index, creating `new ArrayList<>(original)` is usually clearer than using a stream.

## 6. Sorting: `sort` and `Collections.sort` Do Not Create a Copy

```java
var values = java.util.List.copyOf(
        java.util.List.of("pear", "apple", "banana"));

// values.sort(java.util.Comparator.naturalOrder()); // Disallowed
// java.util.Collections.sort(values);               // Disallowed
```

Both `List.sort(comparator)` and `Collections.sort(list)` aim to **sort the passed-in list itself** (*in-place*). They need to reassign elements by position, so they are incompatible with lists returned by `List.copyOf`.

Likewise, calls like `Collections.reverse`, `shuffle`, `swap`, `fill`, and `rotate` are operations that mutate the input list, not operations that produce a new resulting list. Do not view them as ways to "bypass" the restrictions of `List.copyOf`.

### Approach 1: Copy and Then Sort

```java
var values = java.util.List.copyOf(
        java.util.List.of("pear", "apple", "banana"));

var sortedMutable = new java.util.ArrayList<>(values);
sortedMutable.sort(java.util.Comparator.naturalOrder());

System.out.println(sortedMutable); // [apple, banana, pear]
System.out.println(values);        // [pear, apple, banana]
```

`sortedMutable` allows adding, removing, setting, and sorting. If the resulting API must still be read-only:

```java
var sortedSnapshot = java.util.List.copyOf(sortedMutable);
```

For criteria that may not use natural order, specify a Comparator:

```java
sortedMutable.sort(java.util.Comparator.reverseOrder());
```

### Approach 2: Stream Creating a New Sorted List

```java
var values = java.util.List.copyOf(
        java.util.List.of("pear", "apple", "banana"));

var sortedImmutable = values.stream().sorted().toList();
System.out.println(sortedImmutable); // [apple, banana, pear]

// sortedImmutable.add("kiwi"); // UnsupportedOperationException
```

`sorted()` produces a stream sorted in natural order, and `toList()` creates an **unmodifiable** result. The original `values` is not modified. To sort descending:

```java
var descending = values.stream()
        .sorted(java.util.Comparator.reverseOrder())
        .toList();

System.out.println(descending); // [pear, banana, apple]
```

Version note: `Stream.toList()` is only available since Java 16; on **Java 10**, you can use:

```java
var sortedOnJava10 = values.stream()
        .sorted()
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

### Approach 3: Stream and Collector Returning a Mutable List

If you want a list that is both sorted and modifiable afterward:

```java
var editable = values.stream()
        .sorted()
        .collect(java.util.stream.Collectors.toCollection(
                java.util.ArrayList::new));

editable.add("kiwi"); // Valid
```

Do not assume that `Collectors.toList()` *guarantees* a mutable `ArrayList`: the `Collectors.toList()` specification makes no guarantees on implementation type, mutability, serializability, or thread safety. If the application contract requires mutability, use `toCollection(ArrayList::new)` or `new ArrayList<>(...)`.

## 7. Iterators and `subList` Do Not Grant Modification Rights

```java
var values = java.util.List.copyOf(
        java.util.List.of("A", "B", "C"));

var it = values.listIterator();
System.out.println(it.next()); // A

// it.set("X"); // UnsupportedOperationException
// it.remove(); // UnsupportedOperationException
// it.add("Y"); // UnsupportedOperationException
```

`ListIterator` has both reading and modifying APIs, but the iterator implementation of an unmodifiable list rejects modification operations. Just because you called `next()` to reach an element does not mean you can `set` or `remove` it.

Similarly:

```java
var slice = values.subList(0, 2);
System.out.println(slice); // [A, B]

// slice.clear(); // Cannot clear through subList.
```

`subList` returns a subview over that range, not a new mutable `ArrayList`. To edit independently:

```java
var editableSlice = new java.util.ArrayList<>(values.subList(0, 2));
editableSlice.set(0, "X");
System.out.println(editableSlice); // [X, B]
System.out.println(values);        // [A, B, C]
```

Whether acting via another variable, an iterator, or a sublist, if an operation attempts to modify the `List.copyOf` snapshot itself, it is unsupported.

## 8. Snapshot Differs from Unmodifiable View

`List.copyOf` and `Collections.unmodifiableList` may both prevent callers from modifying through the returned result, but they differ in their relationship to the source.

```java
var source = new java.util.ArrayList<>(
        java.util.List.of("pear", "apple"));

var snapshot = java.util.List.copyOf(source);
var view = java.util.Collections.unmodifiableList(source);

source.add("banana");

System.out.println(snapshot); // [pear, apple]
System.out.println(view);     // [pear, apple, banana]
```

Why?

- `snapshot` stores the list of element references at the time `List.copyOf` was called. Adding, removing, or replacing elements through `source` does not alter it.
- `view` is a **read-only wrapper over the backing list**. You cannot call `view.add(...)`, yet the owner of `source` can still modify the original list; `view` reflects those changes.
- If the input list to `List.copyOf` is already a suitable unmodifiable list, the implementation may reuse the same object. What matters is the **snapshot contract**, not that every call allocates a separate object.

Use `List.copyOf` when you need a result structurally independent of subsequent changes to the source collection. Use `Collections.unmodifiableList` only when you intentionally want a *view* updating with the source and have already managed source ownership, concurrency, and lifecycle appropriately.

## 9. An Unmodifiable List Can Still Contain Mutable Elements

`List.copyOf` is a **shallow copy**: it copies references to element objects, without making deep copies or freezing the state of those objects.

```java
final class Note {
    String text;

    Note(String text) {
        this.text = text;
    }
}

var note = new Note("draft");
var notes = java.util.List.copyOf(java.util.List.of(note));

note.text = "approved";
System.out.println(notes.get(0).text); // approved
```

The snippet above consists of a class declaration and statements placed in a valid context, not a standalone Java file.

Comparison:

- `notes.set(0, new Note("new"))`: **invalid**, because it replaces the element at index 0.
- `notes.get(0).text = "approved"`: **can be valid**, because it modifies the state of the referenced object without changing the element at the list slot.
- If elements are `String` or an appropriate immutable type, both the list and elements have far fewer mutation risks. If elements are mutable, a separate defensive-copy or immutable-element policy is needed.

Do not infer that a `List.copyOf` result is automatically **deeply immutable**, automatically **thread-safe** at all levels, or freely shareable regardless of what elements it holds. Guaranteeing list structural immutability and ensuring safety of **the entire object graph** are two separate questions.

## 10. `null`, Order, and Duplicate Elements

### `null` Elements

```java
var nullable = new java.util.ArrayList<String>();
nullable.add("A");
nullable.add(null);

// var failed = java.util.List.copyOf(nullable); // NullPointerException
```

`List.copyOf(null)` also throws `NullPointerException`. Do not silently drop `null` before understanding the meaning of the data; choose a null policy prior to calling `copyOf`.

### Duplicates

```java
var result = java.util.List.copyOf(
        java.util.List.of("B", "A", "B"));

System.out.println(result); // [B, A, B]
```

`List.copyOf` has no distinct behavior; it preserves all three elements. If deduplication is needed, transform the data before copying or produce a different result.

### Order

`List.copyOf` preserves the source's **iteration order**, rather than sorting automatically. With a `List`, iteration order is the list order. With a collection like `HashSet`, iteration order has no fixed guarantee; `List.copyOf` does not add deterministic ordering. To guarantee a business order, sort intentionally.

## 11. Comparison with Commonly Confused APIs

| List creation API | Add/remove | `set` | In-place sort | Relationship to source |
| --- | --- | --- | --- | --- |
| `new ArrayList<>(source)` | Yes | Yes | Yes | Copies references; source structural changes are not reflected |
| `List.copyOf(source)` | No | No | No | Snapshot whose structure does not change with source |
| `List.of(...)` | No | No | No | Creates unmodifiable list directly |
| `Collections.unmodifiableList(source)` | Not via wrapper | Not via wrapper | Not via wrapper | View reflecting backing list changes |
| `Arrays.asList(array)` | Cannot resize | Yes | Yes | Fixed-size list backed by the array |
| `Stream.toList()` (Java 16+) | No | No | No | Unmodifiable resulting list |

**Key point about `Arrays.asList`:** this is a **fixed-size** list backed by an array, not an unmodifiable list in the sense of `List.copyOf`. It allows `set` and in-place sorting (reordering existing elements), while disallowing `add/remove` size changes. Therefore, the fact that `Arrays.asList(...).sort(...)` works does not mean `List.copyOf(...).sort(...)` works too.

**Key point about `Stream.toList`:** this Java 16 method returns an **unmodifiable** list. If a mutable list is needed from a stream, choose `toCollection(ArrayList::new)`.

## 12. Complete Java 17+ Example: Running and Testing the Restrictions

Create the file **`ListCopyOfRestrictionsDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.ListIterator;

public final class ListCopyOfRestrictionsDemo {
    private static void check(String name, Runnable action) {
        try {
            action.run();
            System.out.println(name + ": succeeded");
        } catch (UnsupportedOperationException ex) {
            System.out.println(name + ": UnsupportedOperationException");
        }
    }

    private static final class Note {
        String text;

        Note(String text) {
            this.text = text;
        }

        @Override
        public String toString() {
            return text;
        }
    }

    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("pear", "apple", "banana"));
        var snapshot = List.copyOf(source);
        System.out.println("snapshot=" + snapshot);

        check("add", () -> snapshot.add("kiwi"));
        check("remove", () -> snapshot.remove("apple"));
        check("set", () -> snapshot.set(0, "plum"));
        check("replaceAll", () -> snapshot.replaceAll(String::toUpperCase));
        check("sort", () -> snapshot.sort(Comparator.naturalOrder()));
        check("Collections.sort", () -> Collections.sort(snapshot));
        check("clear", snapshot::clear);

        ListIterator<String> it = snapshot.listIterator();
        it.next();
        check("iterator.set", () -> it.set("plum"));

        source.add("kiwi");
        System.out.println("source=" + source);
        System.out.println("snapshot after source change=" + snapshot);

        var sortedMutable = new ArrayList<>(snapshot);
        sortedMutable.sort(Comparator.naturalOrder());
        sortedMutable.set(0, "apricot");
        System.out.println("sorted mutable=" + sortedMutable);
        System.out.println("snapshot still=" + snapshot);

        var sortedImmutable = snapshot.stream().sorted().toList();
        System.out.println("stream sorted=" + sortedImmutable);
        check("stream result.add", () -> sortedImmutable.add("fig"));

        var sortedSnapshot = List.copyOf(sortedMutable);
        System.out.println("sorted snapshot=" + sortedSnapshot);

        var view = Collections.unmodifiableList(source);
        source.add("fig");
        System.out.println("view after source change=" + view);

        var note = new Note("draft");
        var noteSnapshot = List.copyOf(List.of(note));
        note.text = "approved";
        System.out.println("mutable element=" + noteSnapshot.get(0));

        var nullableSource = new ArrayList<String>();
        nullableSource.add(null);
        try {
            List.copyOf(nullableSource);
            System.out.println("null element: accepted");
        } catch (NullPointerException ex) {
            System.out.println("null element: NullPointerException");
        }
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 17 ListCopyOfRestrictionsDemo.java
java ListCopyOfRestrictionsDemo
```

**Exact** output (verified against the running program):

```text
snapshot=[pear, apple, banana]
add: UnsupportedOperationException
remove: UnsupportedOperationException
set: UnsupportedOperationException
replaceAll: UnsupportedOperationException
sort: UnsupportedOperationException
Collections.sort: UnsupportedOperationException
clear: UnsupportedOperationException
iterator.set: UnsupportedOperationException
source=[pear, apple, banana, kiwi]
snapshot after source change=[pear, apple, banana]
sorted mutable=[apricot, banana, pear]
snapshot still=[pear, apple, banana]
stream sorted=[apple, banana, pear]
stream result.add: UnsupportedOperationException
sorted snapshot=[apricot, banana, pear]
view after source change=[pear, apple, banana, kiwi, fig]
mutable element=approved
null element: NullPointerException
```

Explanation:

1. The `check` calls intentionally attempt mutators and catch `UnsupportedOperationException` to clarify the contract; this is **not** the normal way to modify a list.
2. `source.add("kiwi")` does not appear in the already-created `snapshot`, confirming that source structural modifications do not affect the snapshot.
3. `sortedMutable` is created from `new ArrayList<>(snapshot)`, so `sort`/`set` succeed; the original snapshot keeps its old order.
4. `stream().sorted().toList()` returns a new sorted yet unmodifiable list. Calling `add` on it fails as well.
5. `List.copyOf(sortedMutable)` gives a new snapshot with the edited order and values.
6. `Collections.unmodifiableList(source)` is a view: when `fig` is added to `source`, the view sees it.
7. The `Note` case shows that mutable element objects can change; the `null` case shows that `copyOf` rejects null elements.

The example uses `Stream.toList()`, so `--release 17` is appropriate. If strict Java 10 compatibility is needed, replace `toList()` with `collect(Collectors.toUnmodifiableList())`. Core behaviors of `List.copyOf`, `ArrayList`, and `Collections.unmodifiableList` remain accurate in modern Java.

## 13. Design Patterns Applied in Projects

### Returning Public Read-Only Data

```java
static java.util.List<String> publishedNames(
        java.util.List<String> incoming) {
    return java.util.List.copyOf(incoming);
}
```

This makes clear that callers **cannot modify the result structure via `List`**. Subsequent structural edits to `incoming` do not alter the returned snapshot. Because elements are immutable `String`s, the result also avoids many element state-sharing issues.

### Receiving a Read-Only List When Modifications Are Needed

```java
var received = java.util.List.copyOf(
        java.util.List.of("B", "A"));

var work = new java.util.ArrayList<>(received);
work.add("C");
work.sort(java.util.Comparator.naturalOrder());

var result = java.util.List.copyOf(work);
System.out.println(result);   // [A, B, C]
System.out.println(received); // [B, A]
```

This is a clear workflow: **copy mutable → transform → copy unmodifiable**. No step attempts to mutate `received`.

### Only Sorting Without Needing Mutable State

```java
var received = java.util.List.copyOf(
        java.util.List.of("B", "A"));

var sorted = received.stream().sorted().toList();
System.out.println(sorted); // [A, B]
```

The result is sorted and unmodifiable; if elements need to be added afterward, use the strategy of creating a mutable list from the start.

### When the Source Collection Continues Changing Continuously

If an API needs data that **updates with the source**, each `List.copyOf` call only gives a snapshot at that moment. A view from `Collections.unmodifiableList(source)` reflects the backing source, but does not replace concurrency and ownership rules. Explicitly choose either the "snapshot" or "live view" contract, without conflating them.

## 14. Common Mistakes

1. **Using `List.copyOf` expecting a mutable result.** The name `copyOf` does not mean `new ArrayList<>(...)`.
2. **Checking only `add/remove` while forgetting `set/replaceAll/sort`.** Replacing at the same index is still modifying the list.
3. **Calling `Collections.sort` on the result.** That is an in-place sort, not a method returning a new sorted list.
4. **Modifying via iterator or `subList`.** Iterators/views do not grant write access to an unmodifiable list.
5. **Confusing a snapshot with `Collections.unmodifiableList`.** A view reflects the backing source when the source is modified; a `copyOf` snapshot does not reflect structural source changes.
6. **Assuming an unmodifiable list means deeply immutable.** Mutable elements can still be modified through another reference.
7. **Forgetting `null`.** `List.copyOf` does not accept null sources or elements.
8. **Thinking `List.copyOf` automatically sorts or deduplicates.** It preserves iteration order and duplicate elements.
9. **Relying on identity or internal implementations.** Do not use `==` with the input or JDK class names to dictate contract behavior.
10. **Thinking `Collectors.toList()` is always mutable** or `Stream.toList()` is mutable; read the API contract and choose the right collector.
11. **Using `final var` hoping to freeze internal objects.** `final` only prevents reassigning the variable, not creating deep immutability.

## 15. Self-Check Questions and Answers

**Question 1.** Is `var x = List.copyOf(List.of("b", "a")); x.sort(Comparator.naturalOrder());` valid?

**Answer:** No. `sort` is a mutator; the unmodifiable list throws `UnsupportedOperationException`. Create `new ArrayList<>(x)` and sort it, or use `x.stream().sorted().toList()` (Java 16+) for a new result.

**Question 2.** Is `x.set(0, "z")` valid since the list size does not change?

**Answer:** No. It is still replacing the element at index 0, so it is forbidden.

**Question 3.** After `var x = List.copyOf(source); source.add("new");`, does `x` gain the new element?

**Answer:** No. `List.copyOf` captures a structural snapshot, independent of subsequent structural modifications to `source`.

**Question 4.** Can you modify a field of an element object residing inside `x`?

**Answer:** Potentially yes, if that object is mutable and access permits. That is mutating the referenced object's state, not replacing the element at a list slot.

**Question 5.** Why can `Arrays.asList(...).set(...)` work while `List.copyOf(...).set(...)` does not?

**Answer:** `Arrays.asList` returns a fixed-size list that allows overwriting slots; `List.copyOf` returns an unmodifiable list that disallows mutators.

**Question 6.** Can `Stream.toList()` replace `new ArrayList<>(...)` when adding/removing is needed later?

**Answer:** No. `Stream.toList()` returns an unmodifiable list. To get a mutable list, use `toCollection(ArrayList::new)` or construct an `ArrayList` explicitly.

**Question 7.** Does `List.copyOf` deduplicate/sort automatically and accept null elements?

**Answer:** No deduplication, no sorting, and no null elements accepted. It keeps elements in source iteration order.

**Question 8.** You need to add, remove, replace, and sort data and then return a read-only list: how?

**Answer:** Perform the operations on a mutable `ArrayList` within controlled scope, then `return List.copyOf(workingList);`. If elements have mutable state, also design element-level defensive policies.

## Official Currently Applicable References

- [Java SE — `List.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): unmodifiable contract, null rules, element order, and copying from collections.
- [Java SE — `List.sort`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#sort(java.util.Comparator)): in-place sorting requiring a list that supports element replacement.
- [Java SE — `Collections.unmodifiableList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)): read-only wrapper over a backing list.
- [Java SE — `Stream.toList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html#toList()): unmodifiable result since Java 16.
- [Java SE — `Collectors.toCollection` and `toUnmodifiableList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): intentionally choosing a mutable collection or creating an unmodifiable list.
- [Java SE — `Arrays.asList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html#asList(T...)): fixed-size list backed by an array, unlike the unmodifiable snapshot of `List.copyOf`.