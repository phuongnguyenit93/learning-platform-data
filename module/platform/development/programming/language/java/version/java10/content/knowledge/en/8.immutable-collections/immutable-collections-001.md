# Unmodifiable Collections and Immutable Objects in Modern Java

## 1. Learning Objectives

An **unmodifiable collection** blocks operations such as adding, removing, or replacing elements through that collection itself. An **immutable object** has observable state that does not change after initialization. The two concepts are related but **not synonymous**: a collection that disallows structural modification can still hold references to mutable elements; an *unmodifiable view* can even reflect changes from the source collection.

Java 10 added `List.copyOf`, `Set.copyOf`, `Map.copyOf`, and the `Collectors.toUnmodifiable...` group, making it possible to create copies or Stream results that disallow structural modification. These APIs are still used in modern JDKs alongside `List.of`, `Set.of`, and `Map.of`, which were introduced in Java 9.

After this lesson, you can:

- Distinguish between **mutable collection**, **unmodifiable view**, **unmodifiable snapshot**, and **immutable object**.
- Choose the right option among `Collections.unmodifiableList`, `List.copyOf`, `List.of`, or `Collectors.toUnmodifiableList` based on your needs.
- Explain *shallow immutability* and why `List.copyOf` does not deep-copy elements.
- Prevent unintended data mutation using **defensive copies** when receiving and returning data.
- Understand `null` policies, duplicate elements/keys, iteration order, value comparison, and cross-thread sharing.
- Compile and run a Java 17+ example illustrating real-world scenarios.

**Scope:** Only rules and APIs that remain useful in modern Java. Java 9/16 APIs are mentioned to distinguish when they were introduced; the Java 10 focus is the `copyOf` family and unmodifiable collectors.

## 2. Terms That Must Be Distinguished

| Concept | Can the collection be modified through the held reference? | Are changes from the source reflected? | Can mutable elements change their state? |
| --- | --- | --- | --- |
| **Mutable collection** such as `ArrayList` | Yes, depending on the operation/API | The object itself is being modified | Yes |
| **Unmodifiable view** such as `Collections.unmodifiableList(source)` | No | **Yes**, if the source is modified through another reference | Yes |
| **Unmodifiable snapshot** such as `List.copyOf(source)` | No | **No** for structural changes to the source after the snapshot is taken | Yes, if elements are mutable |
| **Immutable object / truly immutable value** | Not applicable as a state-mutating operation | State changes cannot be observed after initialization | Accessible components must not allow observable state to change |

In the Java Collections Framework, *unmodifiable* primarily expresses **the contract of collection update operations**. It does not automatically guarantee that every object in the reference graph is immutable.

**Simple example:** a `List<String>` created by `List.of("A", "B")` both disallows structural modification and contains immutable `String` elements, so the list value can usually be treated as immutable. However, a `List<StringBuilder>`, even when created with `List.of(...)`, still holds `StringBuilder` instances that can change.

## 3. How Does an Unmodifiable Collection Differ from an Immutable Object?

### 3.1. Disallowing Structural Modification of the Collection

An unmodifiable `List` must reject update operations through its API such as `add`, `remove`, `clear`, and `set`:

~~~java
var names = List.of("An", "Binh"); // List.of: Java 9+
// names.add("Chi");               // UnsupportedOperationException at runtime
// names.set(0, "Chi");            // UnsupportedOperationException at runtime
~~~

The commented-out statements **compile** because `List` declares those methods; they throw `UnsupportedOperationException` at runtime on an unmodifiable list. This is a runtime error, not something the compiler forbids at the call site.

For `Set` and `Map`, operations such as `add`, `remove`, `put`, and `replace` are also rejected when attempting to modify structure through an unmodifiable instance.

### 3.2. Objects Inside Can Still Change

~~~java
var element = new StringBuilder("draft");
var safeOuterList = List.of(element);

element.append("-edited");
System.out.println(safeOuterList.get(0)); // draft-edited
~~~

`safeOuterList` does not allow adding, removing, or replacing element positions. However, the referenced `StringBuilder` object is still mutable. The list observes the new content of **the same element**.

This is **shallow immutability**: the outer structure is protected, while deep internal state of the objects is not automatically copied or frozen.

For a business/domain object, immutability must consider all **observable state** exposed through its API. A `final` field only prevents reassigning the reference; if the reference points to an `ArrayList`, `add` can still be called on that list.

## 4. Unmodifiable Factory Methods

### 4.1. `List.of`, `Set.of`, and `Map.of` (Java 9+)

Use these when elements or key/value pairs are already known at initialization time:

~~~java
var cities = List.of("Ha Noi", "Da Nang", "Hue");
var roles = Set.of("reader", "writer");
var limits = Map.of("retry", 3, "batch", 20);
~~~

- `List.of` preserves the order of arguments and **allows duplicate elements**.
- `Set.of` disallows duplicate elements according to `equals`; if duplicate elements are passed, the method throws `IllegalArgumentException`.
- `Map.of` disallows duplicate keys; duplicate keys cause `IllegalArgumentException`. For more pairs than supported by the fixed overloads, use `Map.ofEntries(...)`.
- All three factory groups **do not accept `null`** as an element, key, or value, respectively; violating this causes `NullPointerException`.
- The results disallow structural modification. Do not rely on the iteration order of `Set.of` or `Map.of`, because the API does not guarantee a stable order.

`List.of` is well suited for fixed data in source code. If data has already been gathered into a modifiable collection, Java 10's `copyOf` is usually more appropriate.

### 4.2. `List.copyOf`, `Set.copyOf`, and `Map.copyOf` (Java 10+)

These three methods create an unmodifiable collection based on **existing data**:

~~~java
var mutableList = new ArrayList<>(List.of("A", "B"));
var snapshotList = List.copyOf(mutableList);

var mutableSet = new HashSet<>(Set.of("reader", "writer"));
var snapshotSet = Set.copyOf(mutableSet);

var mutableMap = new HashMap<String, Integer>();
mutableMap.put("retry", 3);
var snapshotMap = Map.copyOf(mutableMap);
~~~

| Method | Input | Characteristics |
| --- | --- | --- |
| `List.copyOf(Collection<? extends E>)` | Collection of elements | The resulting list preserves **the input's iteration order** at creation time; disallows structural modification. |
| `Set.copyOf(Collection<? extends E>)` | Collection of elements | Deduplicates according to `Set` rules; does not promise iteration order. |
| `Map.copyOf(Map<? extends K, ? extends V>)` | Key/value Map | Keeps the mappings at creation time; unmodifiable; does not promise iteration order. |

The `copyOf` factories reject `null` as input and reject `null` elements; for `Map`, **neither keys nor values may be `null`**.

**Snapshot semantics:** when created from a modifiable collection, the snapshot **does not reflect subsequent additions, removals, or mapping changes in the source**. If the original source object is already unmodifiable, the runtime may reuse the instance instead of creating a new one. **Do not rely on `==` comparison to conclude whether a copy was made**, and do not use instance identity as an API contract.

### 4.3. Differences When Duplicate Elements Exist

~~~java
var duplicates = List.of("A", "A", "B");

var list = List.copyOf(duplicates); // still has 3 elements
var set = Set.copyOf(duplicates);   // has 2 elements
// Set.of("A", "A");                 // throws IllegalArgumentException at runtime
~~~

`Set.copyOf` does not throw an error simply because the source `Collection` has duplicate elements; it retains one representative element from each equivalence group under `equals`. If distinct objects are considered equal, the choice of **representative object** is not guaranteed. Do not rely on that detail to pick a "winning record."

## 5. Unmodifiable View vs. Unmodifiable Snapshot

This is the most important distinction when designing API boundaries.

### 5.1. View: `Collections.unmodifiableList(source)`

~~~java
var source = new ArrayList<>(List.of("A", "B"));
var view = Collections.unmodifiableList(source);

source.add("C");
System.out.println(view); // [A, B, C]
~~~

`view` blocks update operations **through `view`**, but still uses the current state of `source`. If someone else holds a reference to `source` and adds/removes elements, the values observed through `view` will change.

### 5.2. Snapshot: `List.copyOf(source)`

~~~java
var source = new ArrayList<>(List.of("A", "B"));
var snapshot = List.copyOf(source);

source.add("C");
System.out.println(snapshot); // [A, B]
~~~

`snapshot` retains the elements present at the time of structural copying. After `source.add("C")`, `snapshot` still has two elements.

### 5.3. Direct Comparison

| Criterion | `Collections.unmodifiableList(source)` | `List.copyOf(source)` |
| --- | --- | --- |
| Can `add` or `set` be called directly on the result? | No | No |
| Do structural changes to the source appear in the result? | Yes, because it is a view | No |
| Suitable as a snapshot at an API boundary? | No, if the source can still be modified | Yes |
| Does it deep-copy mutable elements? | No | No |
| What if the source is already unmodifiable? | Still a view | May reuse the unmodifiable collection |
| `null` policy on the result | Depends on the source collection | Rejects `null` |

**Counterintuitive example:** if a view is created from a list containing `null`, that is not automatically forbidden. In contrast, `List.copyOf` rejects `null` values. Therefore, "unmodifiable" is **not automatically synonymous** with "contains no null"; you must read each API's contract.

### 5.4. When Is an Unmodifiable View Still Useful?

A view remains a valid tool when the collection owner **deliberately wants others to read the latest state** while only granting access through an unmodifiable interface. For example, a progress tracker maintains an internally updated list and exposes a view so other components can only read it.

However, a view does not provide a stable snapshot. If multiple threads read/write the source collection, merely using an unmodifiable view **does not solve synchronization and thread safety by itself**.

## 6. `copyOf` Is a Shallow Copy: Mutable Elements Still Share References

~~~java
var note = new StringBuilder("first");
var source = new ArrayList<StringBuilder>();
source.add(note);

var copy = List.copyOf(source);
note.append("-changed");

System.out.println(copy.get(0)); // first-changed
~~~

`List.copyOf` only copies **element references into a new structure if needed**; it does not call `clone()` on each element. `source.get(0)` and `copy.get(0)` can point to **the same `StringBuilder` object**.

Therefore, both of these are true:

1. `copy.add(new StringBuilder("extra"))` is not allowed.
2. `copy.get(0).append("...")` can be valid because `get(0)` returns a mutable element.

Similarly, `Map.copyOf` creates a map that disallows adding, removing, or modifying mappings, but it does not automatically deep-copy values; if a value is a mutable `List`, anyone holding a reference to that value can still affect the content observed through the map.

**Special note for `Set` and `Map` keys:** objects used in `equals`/`hashCode` should have stable equality-determining properties. Mutating state used for hashing/equality after inserting into a `Set` or using as a `Map` key can break lookup assumptions. It is best to use immutable keys.

## 7. Creating Truly Immutable Domain Objects with Defensive Copies

A class or record with `final` fields does not automatically protect a collection passed into its constructor. You need a **defensive copy on input**, while also not returning a reference that allows mutating internal data.

### 7.1. Example Prone to State Leakage

~~~java
record UnsafeTicket(String id, List<String> labels) { }
~~~

A `record` automatically has a `labels()` accessor and stores components in final fields, but it **does not automatically copy `labels`**:

~~~java
var labels = new ArrayList<>(List.of("open"));
var ticket = new UnsafeTicket("T-1", labels);
labels.add("late"); // ticket.labels() also reflects the new element
~~~

This is a Java 17+ syntax example. `UnsafeTicket` demonstrates the difference between "a field reference that cannot be reassigned" and "an immutable object."

### 7.2. Defensive Copy Using `List.copyOf`

~~~java
import java.util.List;
import java.util.Objects;

record Ticket(String id, List<String> labels) {
    public Ticket {
        Objects.requireNonNull(id);
        labels = List.copyOf(labels);
    }
}
~~~

This is a **standalone record definition at class/package level**, not code to type arbitrarily inside the middle of a method.

In the record's compact constructor, `labels = List.copyOf(labels)` normalizes the data before Java assigns it to the record field. Therefore:

~~~java
var original = new ArrayList<>(List.of("open"));
var ticket = new Ticket("T-1", original);

original.add("late");     // does not change ticket.labels()
// ticket.labels().add("x"); // UnsupportedOperationException
~~~

With `String` as an immutable element, this record protects the state observed through `labels()` from collection mutations. Using `List.copyOf` also rejects `null` elements under a clear rule.

If you need to allow `null` or keep an internally modifiable collection type, you must design an explicit contract rather than assuming `copyOf` is always appropriate.

### 7.3. Nested Objects Must Be Handled at Each Level

Suppose you have `List<List<String>>`:

~~~java
var inner = new ArrayList<>(List.of("A"));
var outer = new ArrayList<List<String>>();
outer.add(inner);

var outerCopy = List.copyOf(outer);
inner.add("B");

System.out.println(outerCopy.get(0)); // [A, B]
~~~

`outerCopy` does not allow replacing the sublist at index 0, but it still holds a reference to the mutable `inner`.

To be immutable at **both list levels**, you can copy each sublist:

~~~java
var twoLevelCopy = outer.stream()
        .map(List::copyOf)
        .toList();
~~~

`Stream.toList()` was introduced in Java 16 and returns an unmodifiable list. `List.copyOf` for each sublist was introduced in Java 10. This approach only protects **the two collection levels in question**; it is not a general-purpose deep copy algorithm for arbitrary object graphs.

If the list contains mutable domain objects, you need to convert them into **immutable values** (for example, a record containing only `String`, primitives, and other immutable values) or explicitly create a snapshot for each object according to its own contract.

## 8. Collectors That Produce Unmodifiable Stream Results (Java 10+)

Java 10 provides these collectors:

| API | Result | Things to remember |
| --- | --- | --- |
| `Collectors.toUnmodifiableList()` | Unmodifiable list | Preserves encounter order if the Stream has an order; rejects `null`. |
| `Collectors.toUnmodifiableSet()` | Unmodifiable set | Eliminates duplicate elements; does not promise order; rejects `null`. |
| `Collectors.toUnmodifiableMap(keyMapper, valueMapper)` | Unmodifiable map | Duplicate keys throw `IllegalStateException`; `null` keys/values are rejected. |
| `Collectors.toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)` | Unmodifiable map | Lets you specify how to merge on duplicate keys. |

Example of filtering data and finalizing a list:

~~~java
var words = List.of("java", "api", "java");
var selected = words.stream()
        .filter(value -> value.length() > 3)
        .collect(Collectors.toUnmodifiableList());

System.out.println(selected); // [java, java]
~~~

Because `List` allows duplicate values, both `"java"` elements remain present. With the collector to `Set`, duplicate elements by equality appear only once; do not rely on iteration order when printing a set.

Example of counting grouped duplicate keys:

~~~java
var counts = List.of("tea", "water", "tea").stream()
        .collect(Collectors.toUnmodifiableMap(
                word -> word,
                word -> 1,
                Integer::sum));

System.out.println(counts.get("tea")); // 2
~~~

If you omit `Integer::sum` and use the two-mapper overload, two elements with the same key `"tea"` cause the collector to throw `IllegalStateException`. When business logic allows duplicate keys, you must choose an explicit merge rule instead of expecting the map to pick a record automatically.

### 8.1. Comparison with Similar Methods

- `Collectors.toList()` **makes no guarantee** about whether the returned collection is modifiable or not; it should not be treated as an immutable contract.
- `Stream.toList()` (Java 16+) returns **an unmodifiable list** and preserves encounter order when present. It differs from `Collectors.toUnmodifiableList()` in its `null` policy; do not swap the two methods mechanically if the stream can contain `null`.
- `Collectors.toCollection(ArrayList::new)` creates a specific modifiable list when business logic needs to continue updating it.
- `List.copyOf(existing)` is suited for finalizing an existing collection; `Collectors.toUnmodifiableList()` is suited for finalizing a pipeline's output; `List.of(...)` is suited for elements defined directly at creation time.

## 9. Nulls, Iteration Order, Identity, and Subtle Rules

### 9.1. `null` Policy

~~~java
// List.of("A", null);       // NullPointerException
// Set.of("A", null);        // NullPointerException
// Map.of("x", null);        // NullPointerException

var values = new ArrayList<String>();
values.add(null);
// List.copyOf(values);       // NullPointerException
~~~

The `of`/`copyOf` factories and `toUnmodifiable...` collectors are designed with a policy that does not accept `null`. However, an **unmodifiable view** of a list containing `null` can still contain `null`. When ingesting data from a database, JSON, or external source, decide whether a missing value is an error, a default value, or a valid state **before** creating a snapshot.

### 9.2. Duplicates and Order

| Case | Behavior |
| --- | --- |
| `List.of("A", "A")` or `List.copyOf(...)` | Allows duplicate elements and preserves list order. |
| `Set.of("A", "A")` | Throws `IllegalArgumentException`. |
| `Set.copyOf(List.of("A", "A"))` | Result has only one `"A"` element. |
| `Map.of("k", 1, "k", 2)` | Throws `IllegalArgumentException` due to duplicate key. |
| `Collectors.toUnmodifiableMap(...)` with duplicate key and no merge function | Throws `IllegalStateException`. |
| `Set.of`, `Set.copyOf`, `Map.of`, `Map.copyOf` | Does not guarantee iteration order; avoid logic that depends on the order printed to the console. |

If you need to represent a business order, choose an appropriate structure and ordering contract (such as a sorted list) rather than assuming `Map`/`Set` from these factories will preserve insertion order.

### 9.3. Do Not Use `==` as a Measure of "Being a Copy"

Collections created by `List.of`/`copyOf`, as well as the `Set`/`Map` factories, may be **value-based**. They are allowed to reuse instances; your contract should rely on **value** via `equals`, not on reference equality (`==`), `System.identityHashCode`, or `synchronized` locking on the instance itself.

~~~java
var first = List.of("A", "B");
var second = List.copyOf(first);

System.out.println(first.equals(second)); // true
// Do not rely on first == second.
~~~

Protecting data from structural modification does not require two objects to have different memory addresses.

## 10. `final`, Arrays, Records, and the Meaning of Immutability

Several concepts look similar but have different contracts:

- **`final List<String> names = new ArrayList<>();`**: only forbids reassigning the variable `names`; elements can still be added/removed because the `ArrayList` itself is mutable.
- **`List<String> names = List.of("A");`**: the list structure cannot be modified; the variable `names` can still be reassigned another reference if not declared `final`.
- **`final List<String> names = List.copyOf(source);`**: neither can the variable be reassigned nor can the collection structure be modified through that reference; you still must check whether the elements are mutable.
- **`final byte[] data`**: the array still allows modifying `data[0]`; `final` does not make an array immutable.
- **Record with mutable components**: a record does not automatically clone a list, array, or object passed in. To achieve observable-state immutability, you must use defensive copies or immutable values.

**A good test criterion:** ask "does the caller or another component still hold any path to mutate the state that my object exposes?" If yes, the design does not yet guarantee observable immutability.

## 11. Sharing Collections Across Threads

Collections that disallow structural modification are often easier to share for **reading** because there are no structural update operations on the object itself. However:

1. **An unmodifiable view** can reflect source changes; if another thread modifies the source without synchronization, race conditions and inconsistent observations can still occur.
2. **An unmodifiable snapshot** does not change structure after creation, but if it contains mutable elements modified from another thread, the observed data can still change and race conditions can occur.
3. **A truly immutable object** with immutable components that is safely *published* is generally suitable for shared reading across multiple threads without needing locks to protect that immutable state.

An unmodifiable collection is **not** an automatically synchronized structure. If concurrent updates are required, choose a concurrency management strategy suited to the business requirements; do not simply wrap a concurrently modified list in `Collections.unmodifiableList` and treat it as safe.

## 12. Complete, Runnable Java 17+ Program

Create the file **`UnmodifiableVsImmutableDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public class UnmodifiableVsImmutableDemo {
    static final class Tag {
        private String name;

        Tag(String name) {
            this.name = name;
        }

        String name() {
            return name;
        }

        void rename(String next) {
            name = next;
        }
    }

    record Ticket(String id, List<String> labels) {
        public Ticket {
            Objects.requireNonNull(id);
            labels = List.copyOf(labels); // defensive copy
        }
    }

    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("A", "B"));
        var view = Collections.unmodifiableList(source);
        var snapshot = List.copyOf(source);

        source.add("C");
        System.out.println("source=" + source);
        System.out.println("view=" + view);
        System.out.println("snapshot=" + snapshot);

        try {
            view.add("D");
        } catch (UnsupportedOperationException ex) {
            System.out.println("view add blocked");
        }

        try {
            snapshot.set(0, "Z");
        } catch (UnsupportedOperationException ex) {
            System.out.println("snapshot set blocked");
        }

        var tag = new Tag("draft");
        var shallow = List.copyOf(List.of(tag));
        tag.rename("edited");
        System.out.println("shared element=" + shallow.get(0).name());

        var raw = new ArrayList<>(List.of("open"));
        var ticket = new Ticket("T-1", raw);
        raw.add("late");
        System.out.println("ticket labels=" + ticket.labels());

        var counts = List.of("tea", "water", "tea").stream()
                .collect(Collectors.toUnmodifiableMap(
                        word -> word,
                        word -> 1,
                        Integer::sum));
        System.out.println("tea count=" + counts.get("tea"));

        var unique = Set.copyOf(List.of("A", "A", "B"));
        System.out.println("unique count=" + unique.size());

        var nullable = new ArrayList<String>();
        nullable.add(null);
        try {
            List.copyOf(nullable);
        } catch (NullPointerException ex) {
            System.out.println("null rejected");
        }
    }
}
~~~

Run from the directory containing the file using **JDK 17 or newer**:

~~~bash
javac UnmodifiableVsImmutableDemo.java
java UnmodifiableVsImmutableDemo
~~~

**Exact stdout:**

~~~text
source=[A, B, C]
view=[A, B, C]
snapshot=[A, B]
view add blocked
snapshot set blocked
shared element=edited
ticket labels=[open]
tea count=2
unique count=2
null rejected
~~~

### Line-by-Line Explanation of the Output

1. `source` had `"C"` added to it. `view` reflects the change because it is a **view**; `snapshot` still holds `[A, B]` because it is a structural copy.
2. `view.add` and `snapshot.set` are both blocked with `UnsupportedOperationException`.
3. `shallow` cannot be structurally modified through the `List` API, but it still contains the same mutable `Tag` object. `tag.rename("edited")` causes the read element to be `edited`.
4. `Ticket` copies `labels` using `List.copyOf` in its compact constructor. Therefore, adding `"late"` to `raw` does not change `ticket.labels()`; here the `String` elements are also immutable.
5. The `toUnmodifiableMap` collector finalizes an unmodifiable result; `Integer::sum` handles the key `"tea"` appearing twice, producing count `2`.
6. `Set.copyOf` eliminates duplicate elements; the program prints only the **size** so it does not depend on an unspecified iteration order.
7. `List.copyOf` rejects `null` with `NullPointerException`, which is caught to clearly demonstrate the data policy.

The program depends only on the standard JDK and compiles on Java 17+. Java 10 APIs such as `List.copyOf`/`Set.copyOf`/`Collectors.toUnmodifiableMap` continue to operate with the exact same semantics in modern JDKs.

## 13. Common Mistakes and How to Fix Them

| Mistake / wrong assumption | Consequence | How to handle it |
| --- | --- | --- |
| Using `Collections.unmodifiableList(source)` and treating the data as a snapshot | Anyone holding `source` can cause the view to change | Use `List.copyOf(source)` when data needs to be frozen. |
| Creating `List.copyOf` containing mutable elements and treating it as deeply immutable | Element objects can still change | Convert elements to immutable values or copy them in a controlled way. |
| Only adding `final` to an `ArrayList` reference | Does not block `add`/`remove` | Design immutability for the collection itself or switch to an unmodifiable factory. |
| A record containing a `List` whose constructor does not copy it | Callers retaining the reference can modify it | Make a defensive copy in the canonical/compact constructor. |
| Passing `null` into `of`/`copyOf` | Throws `NullPointerException` | Establish the missing-data policy before creation. |
| Calling `Set.of` with duplicate elements | Throws `IllegalArgumentException` | Deduplicate first or use `Set.copyOf` when merging duplicates is desired. |
| Using `toUnmodifiableMap` with duplicate keys | Throws `IllegalStateException` | Provide a `mergeFunction` with business semantics. |
| Relying on the print order of `Map.of`/`Set.of` | Output may vary across runs | Sort when needed or use a structure with an appropriate ordering contract. |
| Relying on `==` to tell copy from reuse | May fail when the runtime reuses instances | Compare values with `equals`; follow the API contract. |
| Assuming an unmodifiable view is safe when the source is modified concurrently | Risk of races and inconsistent state | Manage concurrency or use a snapshot with immutable components and safe publication. |

## 14. Self-Check Exercises

**Question 1.** Given:

~~~java
var source = new ArrayList<>(List.of("x"));
var view = Collections.unmodifiableList(source);
var copy = List.copyOf(source);
source.add("y");
~~~

Predict `view.size()` and `copy.size()`.

**Answer:** `view.size() == 2` and `copy.size() == 1`. The view tracks the source; the copy does not track subsequent structural changes.

**Question 2.** Why is `List.of(new StringBuilder("a"))` not a deeply immutable value?

**Answer:** The list cannot be structurally modified, but the `StringBuilder` element is mutable. A reference to the element can call `append`, causing the observable content to change.

**Question 3.** Does `Set.copyOf(List.of("a", "a", "b"))` throw a duplicate error? What about `Set.of("a", "a", "b")`?

**Answer:** `Set.copyOf` creates a set with 2 elements; `Set.of` throws `IllegalArgumentException`.

**Question 4.** If a record has a `List<String> labels` component and does not copy it in the constructor, does the record protect its data against a caller adding to the source list?

**Answer:** No. The record stores the same reference that was passed in. Use `labels = List.copyOf(labels);` in a compact constructor when the intent is an unmodifiable snapshot.

**Question 5.** Why should `Collectors.toList()` and `Collectors.toUnmodifiableList()` not be treated as equivalent?

**Answer:** `Collectors.toList()` makes no guarantee about the mutability/unmodifiability of the result; `toUnmodifiableList()` guarantees no structural modification and rejects `null` elements.

**Question 6.** A `Map<String, ArrayList<String>>` is converted using `Map.copyOf`. Can users still change the lists stored as values?

**Answer:** Yes, if they retain a reference to the inner `ArrayList`. `Map.copyOf` does not deep-copy values. Each value needs to be copied into an unmodifiable list or immutable data as required.

**Question 7.** Can `synchronized(snapshot)` or `snapshot1 == snapshot2` be used as a basis for logic on Lists created from factories?

**Answer:** It should not be. These factory collections can be value-based; do not rely on object identity for synchronization or logical contracts. Use dedicated synchronization mechanisms when needed.

## 15. Checklist Before Returning a Collection from an API

- [ ] Do I want a **live view** that updates with the source, or a **snapshot** independent of structural changes?
- [ ] Does the collection need further modification after initialization? If yes, use an appropriate mutable collection.
- [ ] If using `copyOf`, can the input contain `null`? Have I defined a handling policy?
- [ ] If using `Set`/`Map`, can the data have duplicate elements/keys? What is the deduplication/merge rule?
- [ ] Are the values inside mutable? If yes, do I need per-level defensive copies or conversion to immutable values?
- [ ] Do constructors, getters, or other APIs leak internal mutable references?
- [ ] Does the code accidentally rely on iteration order or identity of factory collections?
- [ ] If shared across threads, is the data truly immutable and safely published?
- [ ] Have I chosen the right API for the purpose: `of`, `copyOf`, `toUnmodifiable...`, `Stream.toList`, or `Collections.unmodifiable...`?

## 16. Official Documentation

- [Oracle Java 25 — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): differences between snapshots and views, mutable elements, duplicate handling, iteration order, and thread safety.
- [Java SE 25 — `List` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): `List.of` and `List.copyOf` contracts, `null`, value-based instances, and snapshots.
- [Java SE 25 — `Set` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html): `of`/`copyOf` rules, duplicate elements, and order.
- [Java SE 25 — `Map` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): keys/values, factory methods, and unmodifiable maps.
- [Java SE 25 — `Collections` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): `unmodifiableList` and **read-only views**.
- [Java SE 25 — `Collectors` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): `toUnmodifiableList`/`Set`/`Map` and handling duplicate keys.
- [Java SE 25 — `Stream` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html#toList()): `Stream.toList` since Java 16.
- [Java SE 25 — `UnsupportedOperationException` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/UnsupportedOperationException.html): exception thrown when an operation is not supported.

**Remember:** `unmodifiable` is about **the operations forbidden on the collection**, `copyOf` creates a **snapshot of the structure**, and an **immutable object** requires that observable state cannot change through any permitted reference. Distinguishing these three levels makes Java API designs safer, clearer, and easier to maintain.