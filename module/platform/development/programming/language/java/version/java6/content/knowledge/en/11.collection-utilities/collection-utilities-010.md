# Testing Aliasing and Shared-Data Views in Java Collections

## Objectives

When working with Java Collections, two variables can point to the **exact same object** (aliasing), or two different collection objects can **share underlying data** (a backed view). Some collections are read-only through their wrapper yet still reflect changes from the source; others are structurally independent copies that still share references to elements.

This lesson focuses on **testing those relationships through observable behavior**, to avoid unexpected data mutations, confusing views with copies, or writing tests that depend on exceptions not guaranteed by the API. The illustrated APIs remain in use in modern Java; the standalone runnable program uses Java 17 or later.

After this lesson, you will be able to:

- Distinguish same-reference aliases, backed views, fixed-size views, unmodifiable views, and shallow copies.
- Test data changes in **both directions**: modifying via the view and observing the source; modifying the source and observing the view, using operations allowed by the API.
- Test element additions, removals, replacements, and `UnsupportedOperationException` according to each API's exact contract.
- Choose defensive copying when state isolation is required and avoid tests relying on undefined behavior.

## 1. Understanding the Types of Data Relationships

**Aliasing** occurs when two variables hold references to the exact same object:

```java
List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> alias = source; // alias == source
alias.set(0, "X");           // source also contains "X"
```

A **backed view** is an object providing a way to inspect or operate on the data of an underlying collection or array. A view is usually not the same object as the source; therefore, **`assertSame(source, view)` is not how to test a view**. You must test the mutations that the API documentation guarantees are reflected across sides.

| Creation pattern | Relationship to source | Typical operations and traits to test |
| --- | --- | --- |
| `List<T> alias = source` | Same object, same reference | `alias == source`; any mutation on one variable is visible via the other. |
| `source.subList(from, to)` | View of a list range | `set` via view affects the original list and vice versa; `clear` via view removes that slice from the source if the source supports it. |
| `Arrays.asList(array)` | Fixed-size list backed by an array | `set` updates the array; writing array elements reflects in the list; size-changing `add`/`remove` calls are rejected. |
| `Collections.unmodifiableList(source)` | Read-only view for operations via the wrapper | Calling mutators via wrapper throws `UnsupportedOperationException`, yet editing `source` can still show through the wrapper. |
| `map.keySet()`, `map.values()`, `map.entrySet()` | Map-backed views | `put`/`remove` on the map reflects in views; removing via a view can remove mappings from the map; `add` is unsupported. |
| `new ArrayList<>(source)` | New container, shallow copy | Structural or slot edits in one list do not alter the other list's structure; element objects may still be shared. |
| `List.copyOf(source)` (Java 10+) | Unmodifiable list unaffected by changes to a mutable source | With a mutable source, structural source edits do not alter the copied result. Copying remains shallow and rejects `null` elements. |

`List.of(...)` (Java 9+) also creates an unmodifiable list. It is not a backed view of an existing mutable `ArrayList`. Do not equate **unmodifiable** with **deeply immutable**: if elements are mutable objects, element state can still change externally.

## 2. Designing Tests by Contract, Not Implementation Class Name

For each API under test, create a small source, create the alias/view/copy, and independently verify the following groups:

1. **Same identity or not?** Only use `==` or `assertSame` when genuinely proving two references are the same object. Two `equals` lists only prove equal contents at the moment of the check.
2. **View → source:** Perform a supported operation through the view, then inspect the source contents. For example, `subList.set`, `subList.clear`, `keySet.remove`, or `Map.Entry.setValue` on a mutable map.
3. **Source → view:** Make a valid change on the source, then inspect the view. For `subList`, prefer replacing elements with `set`; do not structurally mutate the source list outside the active view.
4. **Operation limits:** Assert `UnsupportedOperationException` for disallowed operations. `Arrays.asList` allows `set` but forbids `add`; `Collections.unmodifiableList` forbids mutations through the wrapper.
5. **Copy independence:** After copying a mutable source, modify the source and confirm the copied container retains the structure/element contents from copy time (unless a mutable element itself was mutated).
6. **Element object sharing:** Use a mutable object like `StringBuilder` to verify that a shallow copy still points to the same element.

Each test should construct its own fresh data so it does not depend on test execution order. Use `LinkedHashMap` when verifying a specific iteration order; do not assume order from `HashMap`.

### Special Warning About `subList`

Under the `List.subList` contract, if the backing list is **structurally modified outside the view**, the semantics of the view afterward become **undefined**. For example:

```java
List<String> source = new ArrayList<>(List.of("A", "B", "C"));
List<String> view = source.subList(1, 3);
source.add("D"); // direct structural modification on source
// Do not write assertions about view.get(0) after this line.
```

A current implementation may throw `ConcurrentModificationException`, but **you must not write a test requiring that exception to be thrown** as if it defined the contract. To delete a range, call `source.subList(from, to).clear()`; if you need an independent sublist for long-term use, use `new ArrayList<>(source.subList(from, to))`.

## 3. Standalone Runnable Self-Check Program (Java 17+)

Save as `AliasingViewChecks.java`. The program uses simple checks so it runs easily without installing a test framework; any failing condition halts with `AssertionError`. The `expectUoe` helper accepts only the exact exception type being tested, so it never swallows arbitrary errors.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class AliasingViewChecks {
    private static int checks = 0;

    private static void check(boolean ok, String name) {
        if (!ok) {
            throw new AssertionError(name);
        }
        checks++;
    }

    private static void expectUoe(Runnable action, String name) {
        try {
            action.run();
        } catch (UnsupportedOperationException expected) {
            checks++;
            return;
        }
        throw new AssertionError(
                "Expected UnsupportedOperationException: " + name);
    }

    public static void main(String[] args) {
        // 1. Alias: two variables point to the same ArrayList.
        List<String> source =
                new ArrayList<>(List.of("A", "B", "C", "D"));
        List<String> alias = source;
        check(alias == source, "same reference");
        alias.set(0, "X");
        check(source.get(0).equals("X"), "alias write");

        // 2. subList: bidirectional replacement; range removal via view.
        List<String> slice = source.subList(1, 3);
        slice.set(0, "Y");
        check(source.get(1).equals("Y"), "subList to source");
        source.set(2, "Z"); // non-structural change
        check(slice.get(1).equals("Z"), "source to subList");
        slice.clear();
        check(source.equals(List.of("X", "D")), "subList clear");

        // 3. Arrays.asList: array-backed and fixed-size.
        String[] array = {"red", "blue"};
        List<String> arrayView = Arrays.asList(array);
        arrayView.set(1, "green");
        check(array[1].equals("green"), "list to array");
        array[0] = "black";
        check(arrayView.get(0).equals("black"), "array to list");
        expectUoe(() -> arrayView.add("white"), "fixed size");

        // 4. Unmodifiable wrapper: read-only through view, still live.
        List<String> mutable =
                new ArrayList<>(List.of("one", "two"));
        List<String> readOnly =
                Collections.unmodifiableList(mutable);
        mutable.set(0, "ONE");
        check(readOnly.get(0).equals("ONE"), "unmodifiable is live");
        expectUoe(() -> readOnly.set(0, "X"),
                "unmodifiable mutation");

        // 5. List.copyOf: copy does not follow source list edits.
        List<String> copy = List.copyOf(mutable);
        mutable.set(1, "TWO");
        check(copy.equals(List.of("ONE", "two")),
                "independent copy");
        expectUoe(() -> copy.add("three"),
                "copy unmodifiable");

        // 6. Map collection views.
        Map<String, Integer> map = new LinkedHashMap<>();
        map.put("a", 1);
        map.put("b", 2);
        Set<String> keys = map.keySet();
        keys.remove("a");
        check(!map.containsKey("a"), "keySet removal");
        map.put("c", 3);
        check(keys.contains("c"), "keySet live view");
        Collection<Integer> values = map.values();
        values.remove(Integer.valueOf(2));
        check(!map.containsKey("b"), "values removal");
        Map.Entry<String, Integer> entry =
                map.entrySet().iterator().next();
        entry.setValue(30);
        check(map.get("c") == 30, "entry value write");

        // 7. Shallow copy: mutable element objects remain shared.
        List<StringBuilder> objects = new ArrayList<>();
        objects.add(new StringBuilder("start"));
        List<StringBuilder> shallow = List.copyOf(objects);
        objects.get(0).append("-changed");
        check(shallow.get(0).toString().equals("start-changed"),
                "shallow element");

        System.out.println("PASS: " + checks + " checks");
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 AliasingViewChecks.java
java AliasingViewChecks
```

Result on a JDK supporting Java 17 or later:

```text
PASS: 17 checks
```

Here, 17 checks cover reference sharing, backed views, restricted operations, `Map` views, and element aliasing. When any check fails, the program reports the failing case name instead of continuing to print a pass summary.

## 4. Interpreting Results and Avoiding Wrong Conclusions

### `subList` Is Not a Copy

`subList(1, 3)` selects index 1 (inclusive) through 3 (exclusive). Initially `source = [A, B, C, D]`; after writing through `alias`, the source is `[X, B, C, D]`. `slice.set(0, "Y")` changes the source to `[X, Y, C, D]`. `source.set(2, "Z")` makes the view `[Y, Z]`. Finally, `slice.clear()` removes those exact two elements from the source, leaving `[X, D]`. These operations stay within contract because the structural modification (removal) occurs **through the view**.

### `Arrays.asList` Has Fixed Length Yet Still Allows Element Edits

`Arrays.asList(array)` returns a list backed by an array. It supports `get`/`set`, while size-changing `add` or `remove` calls throw `UnsupportedOperationException`. A test that only checks the exception from `add` and concludes the list is immutable is wrong: `set` still modifies the array elements directly.

For primitive arrays, `Arrays.asList(new int[]{1, 2})` produces a `List<int[]>` with **one element**, not a `List<Integer>` with two elements. When `Integer` elements are needed, use an `Integer[]` array or convert appropriately.

### Unmodifiable View vs. Snapshot

`Collections.unmodifiableList(mutable)` blocks mutating operations **going through the wrapper**. However, it reads data from `mutable`, so anyone holding a reference to `mutable` can update it and reads through the wrapper change accordingly.

Conversely, `List.copyOf(mutable)` returns an unmodifiable list retaining the elements of the mutable source as of copy time. Do not assert that two objects always differ in identity with `assertNotSame`: implementations may reuse an already unmodifiable collection. Only test what the application genuinely needs, such as the copied state remaining unaffected when mutating the mutable source.

**Both `List.copyOf` and `new ArrayList<>(...)` only copy the container**, without deep-copying elements. The `StringBuilder` example in the program shows element state still changing via another reference. If you need a content-immutable snapshot, convert each element to an immutable value or explicitly copy elements per the data model.

### `Map` Views Can Modify the Map

`keySet`, `values`, and `entrySet` are views linked to the map. When the map is mutable and supports the corresponding operation:

- `map.keySet().remove(key)` removes the entire mapping; `map.values().remove(value)` removes one mapping carrying that value (if multiple keys share that value, do not assume which key is removed).
- `map.put(key, value)` is immediately observable through a previously obtained view.
- With a mutable `LinkedHashMap`, `entry.setValue(newValue)` on an entry from `entrySet()` modifies the underlying mapping.
- Views do not support `add` to insert keys/values/entries; to add mappings, call `map.put(...)`.

Do not hold onto a view's iterator, structurally mutate the map outside the iterator, and assert a fixed outcome; iteration and fail-fast contracts do not guarantee that. Only use `Iterator.remove()` if the view and iterator support it.

## 5. Translating These Ideas into JUnit Jupiter Unit Tests

In a project that **already has JUnit Jupiter** on the test classpath, you can place the following example in `src/test/java/AliasingViewTest.java`. This is a JUnit Jupiter-dependent test class, separate from the standalone Java program above.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AliasingViewTest {
    @Test
    void aliasSharesIdentityAndState() {
        List<String> source = new ArrayList<>(List.of("a", "b"));
        List<String> alias = source;

        assertSame(source, alias);
        alias.set(0, "A");
        assertEquals(List.of("A", "b"), source);
    }

    @Test
    void subListReflectsNonStructuralWritesBothWays() {
        List<String> source =
                new ArrayList<>(List.of("a", "b", "c"));
        List<String> view = source.subList(1, 3);

        view.set(0, "B");
        assertEquals(List.of("a", "B", "c"), source);

        source.set(2, "C");
        assertEquals(List.of("B", "C"), view);
    }

    @Test
    void unmodifiableViewRejectsWriteButReflectsSource() {
        List<String> source = new ArrayList<>(List.of("a"));
        List<String> view = Collections.unmodifiableList(source);

        assertThrows(UnsupportedOperationException.class,
                () -> view.add("b"));
        source.add("b");
        assertEquals(List.of("a", "b"), view);
    }

    @Test
    void defensiveCopyDoesNotFollowSourceMutation() {
        List<String> source = new ArrayList<>(List.of("a"));
        List<String> snapshot = List.copyOf(source);

        source.set(0, "A");
        assertEquals(List.of("a"), snapshot);
        assertThrows(UnsupportedOperationException.class,
                () -> snapshot.set(0, "B"));
    }
}
```

How to choose assertions:

- `assertSame` is for **true same-object aliasing**; `assertEquals` compares observable state. Two views having equal content does not prove they are the same object.
- `assertThrows(UnsupportedOperationException.class, ...)` is for operations documented as unsupported by the API. Do not use it to assume all edits are prohibited on `Arrays.asList`.
- For backed views, always verify **post-operation values**; checking only class type or `toString()` is insufficient.
- With `subList`, never mutate the backing list's structure directly between obtaining the view and reading it, because the test would depend on undefined behavior.

## 6. Common Mistakes When Testing and Designing APIs

**Mistake 1: Testing with `equals` and concluding there is no aliasing.** Two independent lists can currently hold equal contents; conversely, two variables pointing to one list always observe the same state. To prove state isolation, make a copy, mutate one side, and inspect the other.

**Mistake 2: Calling `Collections.unmodifiableList` to get a snapshot.** It is a live view, not an independent copy. If you need an unmodifiable list detached from a mutable source, use `List.copyOf(source)` (when there are no `null` elements). If you still need a mutable copy, use `new ArrayList<>(source)`.

**Mistake 3: Treating `Arrays.asList` as a dynamically resizable `ArrayList`.** Writing via `set` is valid, while size-changing operations are invalid. Internal JDK implementation class names are not something to assert.

**Mistake 4: Reading `subList` after calling `source.add/remove` outside the view.** When the source changes structure that way, the view has undefined semantics. Avoid both mutating the source and retaining a view long-term; create a copy when needed.

**Mistake 5: Assuming unmodifiable means deeply immutable.** Wrappers only restrict mutations through the wrapper; shallow copies still share element objects. Add a test with a mutable object to catch unintended sharing.

**Mistake 6: Treating `ConcurrentModificationException` as a guarantee.** Fail-fast is only a best-effort check for concurrent/external modification; do not make the presence or absence of this exception the correctness contract of a backed view.

**Mistake 7: Ignoring thread boundaries.** Backed views do not automatically make the underlying collection safe for concurrent access. Unmodifiable wrappers do not automatically synchronize mutations occurring via the source either. When multiple threads are involved, pick a dedicated synchronization strategy or concurrent structure; do not use single-threaded tests to infer thread safety.

## 7. When to Choose a View, When to Choose a Copy?

If a method **needs to observe live changes from a source**, a view can fit, provided lifetimes and mutation rights are clearly managed. If a method **must neither affect nor be affected by external structural edits**, a defensive copy is usually needed.

```java
List<String> source = new ArrayList<>(List.of("a", "b"));

List<String> liveReadOnly = Collections.unmodifiableList(source);
// Cannot modify via liveReadOnly, yet changes to source can appear in the view.

List<String> mutableCopy = new ArrayList<>(source);
// New container; mutable and does not track structural changes to source.

List<String> fixedSnapshot = List.copyOf(source);
// Unmodifiable container; does not track structural changes to source.
// Requires non-null input elements (Java 10+).
```

Before writing tests, ask: **Who owns the underlying data? Who is permitted to mutate it? Where must changes be visible? Does the snapshot need to go down to every element?** The answers determine whether to choose a view or a copy and which assertions are meaningful.

## 8. Short Self-Check

1. A list created via `Arrays.asList(String[])` is modified with `set(0, "x")`. Does the source array change? **Yes**, because the list is backed by the array. What happens on `add` to that list? **Throws `UnsupportedOperationException`**, because it changes size.
2. Does `Collections.unmodifiableList(original)` keep its original value if `original.set(0, "new")` is called? **No**; the wrapper still reads from the source.
3. Create `List.copyOf(source)` from a mutable `ArrayList<String>`, then call `source.set(0, "new")`. Does the copy change? **No** for the container of copied `String` instances. If elements are mutable `StringBuilder` instances whose contents are mutated via another reference, the copy can observe the mutation because copying is shallow.
4. After creating a `subList`, calling `source.add(...)`, and then asserting that `ConcurrentModificationException` must be thrown—is that test correct? **No**: after external structural modification of the source, view behavior is undefined; tests must not tie themselves to a specific exception.

## Current API Documentation

- [`List.subList`, `List.of`, and `List.copyOf` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
- [`Arrays.asList` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html)
- [`Collections.unmodifiableList` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html)
- [`Map` and collection views — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html)

The links use current Javadoc to verify API contracts. The behaviors in this lesson (aliasing, backed views, shallow copying, mutator limits) remain valid in modern Java and do not depend on deprecated APIs or internal details of a specific JDK release.
