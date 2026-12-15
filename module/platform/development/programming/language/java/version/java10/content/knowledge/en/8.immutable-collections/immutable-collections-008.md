# `UnsupportedOperationException` and Modification Operations on Read-Only Collections

**Topic:** Read-Only Collections — Java 10 and above. This lesson explains why many collections can be read, iterated, and passed via `List`/`Set`/`Map` APIs yet reject `add`, `remove`, `put`, `set`, or other mutating operations with `UnsupportedOperationException`. These rules still apply in modern Java. Every standalone program in this lesson compiles under Java 10 language mode on a JDK supporting `--release 10`.

## 1. What Does `UnsupportedOperationException` Mean?

`UnsupportedOperationException` is an **unchecked exception** (subclassing `RuntimeException`) indicating that an object does not support the requested operation. In the Collections Framework, several mutating operations are designed as **optional operations**: interfaces like `List`, `Set`, or `Map` declare them, yet a concrete implementation may disallow executing them.

For example, a declared type of `List<String>` tells you the object supports the `List` interface; it **does not guarantee the list is modifiable**:

~~~java
List<String> names = List.of("An", "Binh");
System.out.println(names.get(0)); // An
names.add("Chi");                  // throws UnsupportedOperationException
~~~

This is an **illustrative snippet inside a method**. The `add` line compiles because `List` declares that method; yet at runtime, the object created by `List.of` is an **unmodifiable list** and rejects modifications. The error happens at runtime due to the instance's contract, not because Java lacks the method declaration.

**Distinguishing three issues:**

- **Does not compile:** the static type lacks the method, or parameter types do not match. For example, `Collection<String> c` does not have `c.set(0, "x")` because `set` is a `List` method.
- **Compiles yet throws `UnsupportedOperationException`:** the method exists, but the implementation does not support the operation. For example, `List.of(...).add(...)`.
- **Compiles yet throws another exception:** input violates rules, such as `List.of((String) null)` throwing `NullPointerException`, or `Set.of("a", "a")` throwing `IllegalArgumentException`. Do not attribute every collection error to `UnsupportedOperationException`.

Read methods such as `size`, `get`, `contains`, `iterator().next()`, and iteration are not mutating operations by default; they remain usable as appropriate for the interface.

## 2. Collections That Disallow Modification in Modern Java

| Way of creating/obtaining collection | Meaning | Structural/content changes rejected |
| --- | --- | --- |
| `List.of(...)` (Java 9+) | Unmodifiable list, rejects `null` | `add`, `addAll`, `remove`, `clear`, `set`, `sort`, `replaceAll`, `removeIf`... |
| `Set.of(...)` (Java 9+) | Unmodifiable set, rejects `null`, disallows duplicate elements in factory call | `add`, `remove`, `clear`, `removeIf`... |
| `Map.of(...)` / `Map.ofEntries(...)` (Java 9+) | Unmodifiable map; keys and values reject `null`, no duplicate keys | `put`, `remove`, `clear`, `replace`, `compute`, `merge`... |
| `List.copyOf(source)` / `Set.copyOf(source)` / `Map.copyOf(source)` (Java 10+) | Creates an unmodifiable result from source; performs structural copy when needed | Mutating operations on the result |
| `stream.collect(Collectors.toUnmodifiableList())` and corresponding collectors (Java 10+) | Collects a stream into an unmodifiable collection | Mutating operations on the result |
| `Collections.unmodifiableList(source)`, plus wrappers for `Set`/`Map` | **Unmodifiable view** wrapping original collection; does not automatically create an independent snapshot | Modifications through the wrapper are rejected |
| `Arrays.asList(array)` | **Fixed-size** list backed by an array | `add`/`remove` are rejected, yet `set` is valid |

`List.of`, `Set.of`, and `Map.of` syntax arrived in Java 9; `List.copyOf`, `Set.copyOf`, `Map.copyOf`, and the `toUnmodifiable...` collectors arrived in Java 10. All remain current APIs.

**Note on newer versions:** `Stream.toList()` (Java 16+) also returns an unmodifiable list. This is a common API in Java 17+ projects, yet **does not exist in Java 10**; the runnable examples under `--release 10` below use `Collectors.toUnmodifiableList()`.

A common point of confusion: `Collectors.toList()` **does not guarantee** the result is always a modifiable list under the API contract. If you need to be certain of a modifiable `ArrayList`, use `Collectors.toCollection(ArrayList::new)`. If an unmodifiable result is needed, use `toUnmodifiableList()` or `Stream.toList()` at supported Java levels.

## 3. Which Mutating Methods Commonly Throw?

### On `List`

- **Adding or removing:** `add`, `addAll`, `remove(index)`, `remove(object)`, `removeAll`, `retainAll`, `clear`.
- **Replacing content at an index:** `set(index, value)`; even though size does not change, this is still a mutating operation.
- **Bulk changes:** `replaceAll`, `sort`, `removeIf`.
- **Mutating via iterator/view:** `Iterator.remove()`, `ListIterator.add/set/remove`, or attempting to mutate via `subList` must also obey the source collection's contract.

### On `Set`

`add`, `addAll`, `remove`, `removeAll`, `retainAll`, `clear`, and `removeIf` are all operations that may be unsupported. `Set.of` preserves the unmodifiability of the set, even when the caller knows the element and only wants to remove one element.

### On `Map`

`put`, `putAll`, `remove`, `clear`, `replace`, `replaceAll`, `compute`, `computeIfAbsent`, `computeIfPresent`, `merge`, and edits through entries or views must all obey the `Map`'s contract. With `Map.of` and `Map.copyOf`, do not rely on these operations to change mappings.

**"No-op" cases are also unsafe to assume:** Java permits an optional operation to be rejected even when the call appears to make no difference (e.g., removing a non-existent element or clearing an already empty list). Some implementations might not throw in certain no-change cases. Therefore, do not use `remove("missing")` or `clear()` on an empty list as a test to infer whether a collection is modifiable. Rely on **the explicit API contract**.

## 4. Hands-On Program: Operations That Throw `UnsupportedOperationException`

Save the standalone program as **`ReadOnlyOperationsDemo.java`**:

~~~java
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class ReadOnlyOperationsDemo {
    static void expectUnsupported(String operation, Runnable action) {
        try {
            action.run();
            System.out.println(operation + " -> succeeded");
        } catch (UnsupportedOperationException expected) {
            System.out.println(operation + " -> UnsupportedOperationException");
        }
    }

    public static void main(String[] args) {
        List<String> names = List.of("An", "Binh");
        expectUnsupported("List.of.add", () -> names.add("Chi"));
        expectUnsupported("List.of.set", () -> names.set(0, "Chi"));
        expectUnsupported("List.of.remove", () -> names.remove("An"));
        expectUnsupported("List.of.clear", names::clear);
        expectUnsupported("List.of.addAll", () -> names.addAll(List.of("Chi")));
        expectUnsupported("List.of.replaceAll", () -> names.replaceAll(String::toUpperCase));
        expectUnsupported("List.of.sort", () -> names.sort(Comparator.reverseOrder()));
        expectUnsupported("List.of.removeIf", () -> names.removeIf("An"::equals));

        Set<String> tags = Set.of("core", "api");
        expectUnsupported("Set.of.add", () -> tags.add("new"));
        expectUnsupported("Set.of.remove", () -> tags.remove("core"));

        Map<String, Integer> scores = Map.of("java", 10);
        expectUnsupported("Map.of.put", () -> scores.put("java", 20));
        expectUnsupported("Map.of.remove", () -> scores.remove("java"));

        List<String> copy = List.copyOf(List.of("A", "B"));
        expectUnsupported("List.copyOf.set", () -> copy.set(0, "C"));

        List<String> collected = Stream.of("x", "y")
                .collect(Collectors.toUnmodifiableList());
        expectUnsupported("toUnmodifiableList.add", () -> collected.add("z"));

        System.out.println("original=" + names);
    }
}
~~~

Compile and run with a JDK supporting Java 10 source mode:

~~~bash
javac --release 10 ReadOnlyOperationsDemo.java
java ReadOnlyOperationsDemo
~~~

**Exact stdout:**

~~~text
List.of.add -> UnsupportedOperationException
List.of.set -> UnsupportedOperationException
List.of.remove -> UnsupportedOperationException
List.of.clear -> UnsupportedOperationException
List.of.addAll -> UnsupportedOperationException
List.of.replaceAll -> UnsupportedOperationException
List.of.sort -> UnsupportedOperationException
List.of.removeIf -> UnsupportedOperationException
Set.of.add -> UnsupportedOperationException
Set.of.remove -> UnsupportedOperationException
Map.of.put -> UnsupportedOperationException
Map.of.remove -> UnsupportedOperationException
List.copyOf.set -> UnsupportedOperationException
toUnmodifiableList.add -> UnsupportedOperationException
original=[An, Binh]
~~~

Here `expectUnsupported` is solely for **demonstrating and verifying** API behavior. In application code, do not rely on catching exceptions and then trying to mutate a read-only collection anyway. Choose the right data structure for the requirement from the start or create a modifiable copy.

**Point to remember:** `set`, `sort`, and `replaceAll` do not add or remove elements, yet still modify the list. Hence an **unmodifiable list** rejects these operations too. `Map.put` replacing the value of an existing key is also a modification and is rejected.

## 5. `Collections.unmodifiableList` Is a View; `List.copyOf` Is a Structural Snapshot

Two ways to create a collection that can be read yet cannot be modified through the result are:

~~~java
var source = new ArrayList<>(List.of("A", "B"));

List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);
~~~

- `view` is an **unmodifiable view** wrapping `source`. If someone else still holds a reference to `source` and changes it, the content seen through `view` can change accordingly. Attempting to modify **through `view`** throws `UnsupportedOperationException`.
- `snapshot` takes an **unmodifiable collection** from `source`'s content at creation time. In this example, subsequent structural modifications to `source` do not add, remove, or replace element positions in `snapshot`.
- `List.copyOf` may **reuse** the input object if the input is already a suitable unmodifiable list; do not assume it always creates a new object or compare references with `==`.
- Neither approach **deep-copies** modifiable elements. If an element is a mutable object referenced from multiple places, internal changes to that object can still be observed through the result.

### Program Verifying Views, Snapshots, and Fixed-Size Lists

Save the file **`ViewsAndCopiesDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class ViewsAndCopiesDemo {
    static void expectUnsupported(String name, Runnable action) {
        try {
            action.run();
            System.out.println(name + " -> succeeded");
        } catch (UnsupportedOperationException expected) {
            System.out.println(name + " -> UnsupportedOperationException");
        }
    }

    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("A", "B"));
        List<String> view = Collections.unmodifiableList(source);
        List<String> snapshot = List.copyOf(source);

        System.out.println("before-view=" + view);
        System.out.println("before-copy=" + snapshot);
        expectUnsupported("view.add", () -> view.add("X"));

        source.set(0, "Z");
        source.add("C");
        System.out.println("after-view=" + view);
        System.out.println("after-copy=" + snapshot);

        String[] raw = {"red", "blue"};
        List<String> fixed = Arrays.asList(raw);
        fixed.set(0, "green");
        System.out.println("array-first=" + raw[0]);
        expectUnsupported("fixed.add", () -> fixed.add("extra"));
        expectUnsupported("fixed.remove", () -> fixed.remove(0));

        StringBuilder mutable = new StringBuilder("x");
        var originals = new ArrayList<StringBuilder>();
        originals.add(mutable);
        List<StringBuilder> shallowCopy = List.copyOf(originals);
        mutable.append("y");
        originals.clear();

        System.out.println("copied-element=" + shallowCopy.get(0));
        System.out.println("copied-size=" + shallowCopy.size());
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 ViewsAndCopiesDemo.java
java ViewsAndCopiesDemo
~~~

**Exact stdout:**

~~~text
before-view=[A, B]
before-copy=[A, B]
view.add -> UnsupportedOperationException
after-view=[Z, B, C]
after-copy=[A, B]
array-first=green
fixed.add -> UnsupportedOperationException
fixed.remove -> UnsupportedOperationException
copied-element=xy
copied-size=1
~~~

Explanation:

1. Calling `view.add("X")` fails, yet `source.set(...)` and `source.add(...)` succeed because `source` is a modifiable `ArrayList`. `view` reflects `[Z, B, C]`.
2. `snapshot` is unaffected by structural modifications to `source` after copying, so it stays `[A, B]`.
3. `Arrays.asList(raw)` creates a **fixed-size** list backed by the array. `set(0, "green")` is allowed and updates the `raw` array; `add`/`remove` are rejected. Thus, **fixed-size** is not synonymous with **unmodifiable**.
4. `shallowCopy` holds the same `StringBuilder` element reference. The change from `"x"` to `"xy"` is still visible in the unmodifiable list, whereas `originals.clear()` does not reduce `shallowCopy`'s element count.

If you want a snapshot whose **element internal contents do not change either**, you must create appropriate deep copies per type (or use immutable elements) before putting them into the collection; `List.copyOf` does not do that.

## 6. When Do Exceptions OTHER Than `UnsupportedOperationException` Occur?

Collection factories have their own input constraints. Creation failure **is not an operation modifying an existing collection**.

| Scenario | Result | Why |
| --- | --- | --- |
| `List.of((String) null)` | `NullPointerException` | `List.of` factory does not accept `null` elements |
| `Set.of("a", "a")` | `IllegalArgumentException` | `Set.of` factory does not accept duplicate elements |
| `Map.of("a", 1, "a", 2)` | `IllegalArgumentException` | `Map.of` factory does not accept duplicate keys |
| `Map.of("a", null)` | `NullPointerException` | `Map.of` factory does not accept `null` as key/value |
| `List.copyOf(Arrays.asList("a", null))` | `NullPointerException` | Unmodifiable copy from `List.copyOf` does not accept `null` elements |
| `Collectors.toUnmodifiableList()` given stream with `null` | `NullPointerException` | This collector does not accept `null` elements |
| `Set.copyOf(List.of("a", "a", "b"))` | Creates set with 2 elements | `Set.copyOf` removes duplicate elements from the source instead of throwing like `Set.of` |
| `list.get(index)` with out-of-range index | `IndexOutOfBoundsException` | Invalid access position, unrelated to modifiability |
| `map.get(missingKey)` | Normally returns `null` if no mapping exists | Reading an absent key is not a modification; some Maps have specific key/null restrictions |

Some implementations allow `null` (such as `ArrayList`), while `List.of` and `List.copyOf` factories do not. Determine exceptions based on **the concrete implementation and action**, not merely on the interface type.

### Program Testing Creation Constraints

Save **`FactoryConstraintsDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class FactoryConstraintsDemo {
    static void check(String name, Runnable action) {
        try {
            action.run();
            System.out.println(name + " -> succeeded");
        } catch (RuntimeException error) {
            System.out.println(name + " -> " + error.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        check("List.of(null)", () -> List.of((String) null));
        check("Set.of(duplicate)", () -> Set.of("a", "a"));
        check("Map.of(duplicate-key)", () -> Map.of("a", 1, "a", 2));
        check("List.copyOf(null-element)",
                () -> List.copyOf(Arrays.asList("a", null)));
        check("toUnmodifiableList(null)",
                () -> Stream.of("a", null)
                        .collect(Collectors.toUnmodifiableList()));

        Set<String> unique = Set.copyOf(List.of("a", "a", "b"));
        System.out.println("Set.copyOf-size=" + unique.size());
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 FactoryConstraintsDemo.java
java FactoryConstraintsDemo
~~~

Stdout:

~~~text
List.of(null) -> NullPointerException
Set.of(duplicate) -> IllegalArgumentException
Map.of(duplicate-key) -> IllegalArgumentException
List.copyOf(null-element) -> NullPointerException
toUnmodifiableList(null) -> NullPointerException
Set.copyOf-size=2
~~~

`Set.of` and `Map.of` do not guarantee an iteration order of elements/entries suitable for inferring order from stdout, so the program **only prints sizes or deterministic results**, not the order of set elements.

## 7. Proper Fixes When Data Actually Needs to Change

### Case A — Create a Modifiable Copy

~~~java
List<String> original = List.of("An", "Binh");
List<String> editable = new ArrayList<>(original);

editable.add("Chi");       // valid
editable.set(0, "Anh");    // valid
editable.remove("Binh");  // valid
// original remains unchanged
~~~

This is an **illustrative snippet inside a method**, assuming `List` and `ArrayList` are imported. Do not use `((ArrayList<String>) original)`: the actual runtime class of a list from `List.of` is not contracted to be `ArrayList`, so casting can cause `ClassCastException` or mask a design flaw.

Similarly:

~~~java
Set<String> editableSet = new HashSet<>(Set.of("a", "b"));
Map<String, Integer> editableMap = new HashMap<>(Map.of("a", 1));

editableSet.add("c");
editableMap.put("b", 2);
~~~

These examples use standard mutable structures. The constructors copy data into new instances, though for mutable elements or values, this is still a **shallow copy** of references.

### Case B — Keep Data Read-Only as a Public Contract

If the goal is to let callers observe data without modifying internal structure, return a snapshot:

~~~java
private final List<String> names = new ArrayList<>();

public List<String> namesSnapshot() {
    return List.copyOf(names);
}
~~~

This is a **member-declaration snippet inside a class**, not a standalone program. Callers cannot add/remove on the result, and subsequent structural changes to `names` do not appear in that snapshot.

If `Collections.unmodifiableList(names)` is used instead of `List.copyOf(names)`, callers receive a **view** that can reflect later changes from the class itself. Explicitly choose **snapshot** vs. **live view** per the API contract; neither lets callers mutate directly through the returned reference.

### Case C — Design APIs Taking Readable Inputs

If a method only needs to iterate, count, search, or read elements, it should work with unmodifiable collections:

~~~java
static int countLongNames(List<String> names) {
    int count = 0;
    for (var name : names) {
        if (name.length() >= 4) {
            count++;
        }
    }
    return count;
}
~~~

Do not call `sort`, `removeIf`, `clear`, or `add` on an input when the method is described as read-only. If sorting is needed for a computation, create a modifiable copy and sort the copy:

~~~java
var sorted = new ArrayList<>(names);
sorted.sort(String::compareTo);  // does not modify names
~~~

If the main goal is to return data in a new order, `stream().sorted().collect(...)` can also be used; choose the collector matching the result's modifiability contract.

## 8. "Unmodifiable" Is Not Synonymous with "Deeply Immutable"

Concepts often confused:

- **Unmodifiable collection:** a holder of a reference to the collection cannot execute mutating operations through that collection's API. Examples: `List.of(...)`, `List.copyOf(...)`.
- **Unmodifiable view:** cannot be modified through the view, yet the backing collection can still be modified elsewhere; the view can reflect changes. Example: `Collections.unmodifiableList(source)`.
- **Fixed-size list:** cannot change size, yet elements at existing positions can be replaced. Example: `Arrays.asList(array)`.
- **Immutable element / deep immutability:** the element itself and state reachable through it cannot change either. `List.copyOf` does not automatically deep-copy every element.
- **Read-only interface usage:** code only performs read accesses by convention. The `List` interface still has mutating methods; an application-level "read-only" convention does not automatically make an object unmodifiable.

This is especially important for collections containing mutable objects such as `StringBuilder`, entities with setters, arrays, or objects containing other mutable structures. A list disallowing `set` can still have elements whose internal properties you mutate.

**Multithreading:** Do not deduce that an unmodifiable view of a concurrently modified backing collection is automatically thread-safe. If a consistent snapshot or synchronization is required, design for thread safety of the entire data structure and element objects.

## 9. Diagnosing `UnsupportedOperationException` in a Project

When receiving a stack trace from `add`, `remove`, `sort`, `set`, or `Map.put`, check in order:

1. **Identify the statement actually throwing.** Find the mutating call in the stack trace or project method; do not assume a collection typed as `List` must be modifiable.
2. **Find where the instance was created:** `List.of`, `copyOf`, `toUnmodifiableList`, `Collections.unmodifiableList`, `Arrays.asList`, `Stream.toList`, or a result from another API with a read-only contract.
3. **Read the data source's contract:** wrapper/view, snapshot, fixed-size, or mutable? The static type `List` or the `var` keyword alone does not fully answer this question.
4. **Determine intent:** does the source actually need to be modified? If only computing/sorting temporarily, copy to modify. If the source must be modified, use a collection designed to be mutable at the data ownership point.
5. **Check consequences:** copying is shallow; could edits on the copy mix with mutable elements? Does the API rely on `Set`/`Map` iteration order? Is a snapshot or a live view needed?
6. **Test against the actual implementation and supported Java level:** some optional operations can throw even when the result would not change. Use tests expressing the actual contract rather than relying on variable names like `readOnly` or no-op probes.

**Avoid "fixing" by catching and ignoring the error:**

~~~java
// Do not do this in business code:
try {
    results.add(newItem);
} catch (UnsupportedOperationException ignored) {
    // Silently causes the add-element request to be skipped.
}
~~~

This is an **illustrative example of an anti-pattern**; `results` and `newItem` are hypothetical application variables. If data needs to be added, explicitly fix where the collection is created or copy to modify. `UnsupportedOperationException` is valuable for signaling a contract violation; swallowing the exception typically makes bugs harder to detect.

## 10. Common Mistakes

| Misconception / mistake | Outcome | How to handle |
| --- | --- | --- |
| `List.of(...)` returns `List`, so `add` must work | `UnsupportedOperationException` | Choose `new ArrayList<>(List.of(...))` when modification is needed |
| `list.set(i, x)` does not change size, so it works on an unmodifiable list | Still modifies content, rejected | Modify a mutable copy |
| `sort` or `replaceAll` only "processes data" | Still mutates the list in place, can throw | Use a copy or produce a new result |
| `Collections.unmodifiableList(source)` is a snapshot | View reflects changes made through `source` | Use `List.copyOf(source)` if a structural snapshot is needed |
| `List.copyOf` makes element objects immutable | Only shallow-copies / keeps element references | Use immutable elements or defensive deep-copy when needed |
| `Arrays.asList` is unmodifiable in all respects | `set` can change values, `add`/`remove` fail | Distinguish fixed-size from unmodifiable |
| Catching `UnsupportedOperationException` and ignoring it | Business operation silently fails to happen | Fix the mutable/unmodifiable contract at creation and usage sites |
| Using `List.of(null)` and expecting `UnsupportedOperationException` | `NullPointerException` at creation | Check null data and factory contract |
| Assuming `Collections.unmodifiableList` guarantees synchronization | Can read changing backing data | Design thread safety separately |
| Assuming `Stream.toList()` exists in Java 10 | This API does not exist in Java 10 | For Java 10 use `Collectors.toUnmodifiableList()` or `List.copyOf` |

## 11. Self-Check

1. Why does `List<String> list = List.of("A"); list.add("B");` **compile** yet throw an exception at runtime?
2. On `List.of("A", "B")`, are `set(0, "C")`, `sort(...)`, and `replaceAll(...)` valid? Why?
3. What is the main difference between `Collections.unmodifiableList(source)` and `List.copyOf(source)` when `source` is modified after creating the result?
4. With `String[] arr = {"A"}; var fixed = Arrays.asList(arr);`, can `fixed.set(0, "B")` and `fixed.add("C")` be called?
5. If you want to add elements to a list obtained from `List.of`, what is a reasonable approach?
6. Why doesn't `List.copyOf(List<StringBuilder>)` guarantee that the contents of the `StringBuilder`s won't change?
7. What are the two errors other than `UnsupportedOperationException` when creating collections with `List.of(null)` and `Set.of("a", "a")`?
8. Should you catch and ignore `UnsupportedOperationException` to let an `add` operation "keep going"?

**Answers:** (1) `List` declares `add`, yet it is an optional operation and the instance from `List.of` does not support it; (2) no, all three modify list contents; (3) the view reflects changes on the backing source, whereas `copyOf` provides an unmodifiable result independent of structural changes to a mutable source; (4) `set` works, `add` does not; (5) create `new ArrayList<>(original)` and modify the copy; (6) mutable elements still share the same references, not deep-copied; (7) `NullPointerException` and `IllegalArgumentException`; (8) no, fix how the collection is owned and used.

## 12. Current API Documentation

- **`UnsupportedOperationException`:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/UnsupportedOperationException.html
- **`List` and factory methods `of`/`copyOf`:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html
- **`Set` and `Map`:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Set.html and https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html
- **`Collections.unmodifiableList`:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html
- **`Arrays.asList`:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html
- **`Collectors.toUnmodifiableList`:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Collectors.html
- **`Stream.toList` (Java 16+):** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Stream.html

All APIs and rules presented here remain supported. In a real project, distinguish **interface type**, **implementation modification contract**, and **compiled Java level** to handle operations causing `UnsupportedOperationException` accurately.