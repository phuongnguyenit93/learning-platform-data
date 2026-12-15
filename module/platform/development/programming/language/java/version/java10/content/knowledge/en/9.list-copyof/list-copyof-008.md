# Sublists and Modification Paths via Iterators When Using `List.copyOf`

*Java 10 topic — `List.copyOf`. This lesson uses rules currently applicable in Java 17+ and modern Java releases. Focus: `subList`, `Iterator`, `ListIterator`, indirect modification paths, and protecting unmodifiable collection contracts.*

## 1. Core Takeaways

`List.copyOf(collection)` (available since Java 10) creates an **unmodifiable list** containing the elements from the source collection in the source's iteration order. If the source is modified later, the contents of the resulting list **do not reflect those changes**. Key points to understand together:

1. **No direct modification:** `add`, `remove`, `set`, `clear`, `replaceAll`, `sort`, and list-mutating methods are unsupported.
2. **No modification through a sublist:** `subList(from, to)` on a list created by `List.copyOf` is also an **unmodifiable sublist**.
3. **No modification through an iterator:** calling `Iterator.remove()`, or `ListIterator.remove()`, `set(...)`, or `add(...)` from an iterator of the list or its `subList`, is rejected with `UnsupportedOperationException`.
4. **No "workaround" via `Collections` or views to bypass restrictions:** algorithms requiring element or structural changes still cannot mutate that list.
5. **Not deeply immutable:** if **an element itself** is a mutable object, mutating that object via another reference can change the value observed through the list. `List.copyOf` only protects **the list's structure and element mappings**.

Minimal example (import `java.util.List` and `java.util.Iterator` when placing in a Java class):

~~~java
var names = List.copyOf(List.of("An", "Binh", "Chi"));
var middle = names.subList(1, 3);   // [Binh, Chi]
var it = middle.iterator();
System.out.println(it.next());      // Binh
// it.remove();                      // Compiles, throws UnsupportedOperationException
// middle.clear();                   // Compiles, throws UnsupportedOperationException
~~~

In this lesson, "unmodifiable" means **the API forbids structural changes and element slot replacement**, not making `names` or `middle` compile-time constants, nor making element objects deeply immutable.

## 2. Distinguishing Three Concepts: Snapshot, View, and Modifiable Copy

To understand why `subList` is sometimes modifiable and sometimes not, first clearly distinguish:

| Creation approach | Role | Reflects later changes in source? | Modifiable directly / via iterator? |
| --- | --- | --- | --- |
| `List.copyOf(source)` | Unmodifiable result, acting as a snapshot of elements/mappings at copy time | **No** for structural changes or element replacements in source | **No** |
| `List.copyOf(source).subList(a,b)` | View of a selected range of **an already unmodifiable list** | Does not reflect later edits to `source` | **No** |
| `source.subList(a,b)` where `source` is a mutable `ArrayList` | View backed by `source` itself | **Yes**, per the view contract and backing list's modification limits | **Yes**, if the operation is supported by source |
| `Collections.unmodifiableList(source)` | View that cannot be modified through the wrapper | **Yes**; contents can reflect changes in `source` | **No** through the wrapper |
| `Collections.unmodifiableList(source).subList(a,b)` | Unmodifiable subview based on a mutable source | Can observe **non-structural element replacements** of the source | **No** through the subview |
| `new ArrayList<>(source.subList(a,b))` | Mutable copy of the selected range | **No** for structural edits/element replacements on source | **Yes** on the copy |

`List.copyOf` does not necessarily **always create a new object**: if passed an already suitably unmodifiable list, the implementation may reuse it. Thus "snapshot" here describes **a contract where values do not track subsequent source edits**, rather than promising `original != copy` under the `==` operator.

An important design distinction: `subList` **is a view**, not automatically a **copy**. Mutability is inherited from the backing list on which the view is built. If the backing list is unmodifiable, the view is unmodifiable too; if the backing list is a mutable `ArrayList`, the subview can be modified under the conditions permitted by the API.

## 3. Calling `List.copyOf` Followed by `subList`: Which Operations Are Valid?

~~~java
var original = new ArrayList<>(List.of("A", "B", "C", "D"));
var stable = List.copyOf(original);  // [A, B, C, D]
var middle = stable.subList(1, 3); // [B, C]
~~~

Valid **read** operations on `middle`:

~~~java
var first = middle.get(0);              // "B"
var length = middle.size();             // 2
var containsC = middle.contains("C");   // true
var array = middle.toArray();           // Object[] containing B, C
for (var name : middle) {
    System.out.println(name);
}
~~~

`subList(fromIndex, toIndex)` uses **inclusive start index, exclusive end index**: range `(1,3)` contains elements at positions 1 and 2. `subList(2,2)` is an empty sublist. Negative indices, `toIndex > size`, or `fromIndex > toIndex` are invalid and throw `IndexOutOfBoundsException`.

Disallowed **write/modify** operations:

~~~java
// Examples INTENTIONALLY causing UnsupportedOperationException at runtime:
middle.add("E");
middle.remove("B");
middle.set(0, "X");
middle.clear();
middle.replaceAll(String::toLowerCase);
middle.sort(String::compareTo);
~~~

Those lines **are not a sequential runnable program**: the first statement already throws an exception, so subsequent statements will not run unless caught. The goal is to illustrate that instead of succeeding, each write path is rejected. Do not assume `subList` strips away the unmodifiability of `List.copyOf`.

**Special note:** lists from `List.of` and `List.copyOf` are unmodifiable by contract: any mutator method on them is unsupported. Do not write code assuming a mutator will "do nothing" just because the list is empty, the element is absent, or the operation looks like a no-op.

## 4. Why Isn't `Iterator.remove()` a Workaround?

`Iterator<E>` provides `hasNext()`, `next()`, and an optional method `remove()`. **Having a method in the interface does not mean the underlying collection allows executing it**.

~~~java
var stable = List.copyOf(List.of("A", "B", "C"));
var iterator = stable.iterator();

System.out.println(iterator.next()); // A
// iterator.remove();                  // UnsupportedOperationException
~~~

Calling `iterator.next()` is valid, whereas `remove()` attempts to mutate the collection the iterator traverses. For a list created by `List.copyOf`, that is unsupported. Likewise:

~~~java
var part = stable.subList(1, 3); // [B, C]
var iterator = part.iterator();
iterator.next();
// iterator.remove();             // UnsupportedOperationException
~~~

There is no difference between the original list's iterator and the sublist's iterator regarding **modification rights**. Even though the method name is `iterator.remove` rather than `list.remove`, it is still a structural modification.

### Positional Rules Still Apply on Mutable Iterators

On a mutable `ArrayList`, `Iterator.remove()` is only valid after an appropriate `next()` call and must not be called repeatedly before advancing to another element. Calling it in the wrong state can throw `IllegalStateException`. With an unmodifiable list, the rule to remember is that **write permission does not exist**; to accurately demonstrate `UnsupportedOperationException`, call `next()` before `remove()` in tests.

## 5. `ListIterator` Has Three Modification Paths: `remove`, `set`, `add`

`ListIterator<E>` extends traversal bidirectionally: `next()`, `previous()`, `hasNext()`, `hasPrevious()`, `nextIndex()`, and `previousIndex()`. Beyond reading, the interface declares **three** methods that can modify the list:

- `remove()`: removes the last element returned by `next()` or `previous()` when iterator state allows.
- `set(E e)`: replaces the last element returned when iterator state allows.
- `add(E e)`: inserts a new element at the iterator's current position.

For `List.copyOf` or its `subList`, **all three are unsupported**:

~~~java
var stable = List.copyOf(List.of("A", "B", "C"));
var view = stable.subList(0, 2);

var setter = view.listIterator();
setter.next();
// setter.set("X");       // UnsupportedOperationException

var remover = view.listIterator();
remover.next();
// remover.remove();       // UnsupportedOperationException

var adder = view.listIterator();
// adder.add("X");        // UnsupportedOperationException
~~~

Traversal methods `previous()`/`next()` still work at valid positions. Unmodifiable lists do not block **reading**, only ways of modifying them. Do not guess that `ListIterator.set` is allowed because it "only changes an element without adding/removing": **replacing an element is also modification**.

## 6. Complete Example, Compilable and Runnable on Java 17+

The following program thoroughly demonstrates: `List.copyOf` creates a stable list when source elements are replaced; `subList` remains unmodifiable; all four modification paths `Iterator.remove` and `ListIterator.set/remove/add` are blocked; whereas `ArrayList.subList` can modify via an iterator and mutate the source.

~~~java
// File: CopyOfSubListDemo.java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class CopyOfSubListDemo {
    @FunctionalInterface
    interface Action {
        void run();
    }

    static void expectUoe(String label, Action action) {
        try {
            action.run();
            System.out.println(label + " = unexpected success");
        } catch (UnsupportedOperationException expected) {
            System.out.println(label + " = blocked");
        }
    }

    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("A", "B", "C", "D"));
        var snapshot = List.copyOf(source);
        var middle = snapshot.subList(1, 3);

        System.out.println("snapshot = " + snapshot);
        System.out.println("middle = " + middle);

        source.set(1, "Changed");
        System.out.println("snapshot after source.set = " + snapshot);

        var iterator = middle.iterator();
        System.out.println("iterator next = " + iterator.next());
        expectUoe("iterator.remove", iterator::remove);

        var setter = middle.listIterator();
        setter.next();
        expectUoe("listIterator.set", () -> setter.set("X"));

        var remover = middle.listIterator();
        remover.next();
        expectUoe("listIterator.remove", remover::remove);

        var adder = middle.listIterator();
        expectUoe("listIterator.add", () -> adder.add("X"));
        expectUoe("middle.clear", middle::clear);

        var editableSubList = source.subList(1, 3);
        var mutableIterator = editableSubList.iterator();
        mutableIterator.next();
        mutableIterator.remove();
        System.out.println("source after mutable iterator.remove = " + source);

        var detached = new ArrayList<>(middle);
        detached.add("E");
        System.out.println("detached = " + detached);
        System.out.println("snapshot still = " + snapshot);

        var readOnlyView = Collections.unmodifiableList(source);
        var viewSubList = readOnlyView.subList(1, 3);
        source.set(1, "Updated");
        System.out.println("readOnlyView subList = " + viewSubList);
    }
}
~~~

Save with the exact filename `CopyOfSubListDemo.java` and run with JDK 17+:

~~~bash
javac --release 17 CopyOfSubListDemo.java
java CopyOfSubListDemo
~~~

Standard output:

~~~text
snapshot = [A, B, C, D]
middle = [B, C]
snapshot after source.set = [A, B, C, D]
iterator next = B
iterator.remove = blocked
listIterator.set = blocked
listIterator.remove = blocked
listIterator.add = blocked
middle.clear = blocked
source after mutable iterator.remove = [A, C, D]
detached = [B, C, E]
snapshot still = [A, B, C, D]
readOnlyView subList = [Updated, D]
~~~

**Interpretation:**

1. `source` starts as a mutable `ArrayList<String>`. `snapshot` is created from `List.copyOf(source)`; `middle` is the slice of elements 1..2 of `snapshot`.
2. `source.set(1, "Changed")` does **not** alter `snapshot` or `middle`. The relationship is a value snapshot, not a direct view of `source`.
3. `iterator.next()` reads `"B"`. `iterator.remove()` is blocked even though the iterator is in a state with an element available to remove.
4. `ListIterator.set`, `remove`, and `add` are each tested on **a fresh iterator**, avoiding mixing state errors with unsupported modification.
5. `middle.clear()` is also blocked. You cannot rely on `subList` to clear a range of `snapshot`.
6. By contrast, `editableSubList` is taken from mutable `source`; calling `mutableIterator.remove()` removes `"Changed"` directly in `source`. Afterward the source has `[A, C, D]`.
7. `new ArrayList<>(middle)` creates a detached mutable list. Calling `detached.add("E")` succeeds, while the original snapshot remains `[A, B, C, D]`.
8. `Collections.unmodifiableList(source)` is a wrapper/view; its subview `viewSubList` **observes** the `source.set(1, "Updated")` change that does not alter element count. Therefore it prints `[Updated, D]`. This is an intentional example of a **non-structural change**; do not generalize that structurally modifying the backing list outside a `subList` is safe.

The `expectUoe` method is used solely in this example to detect the right exception type. It does not print specific error messages, since messages or stack traces may differ across JDK versions.

## 7. `source.subList` on a Mutable List: A View That Can Modify the Source

On a mutable `ArrayList`, `subList` allows many modification operations **supported by the parent list**, for example:

~~~java
var source = new ArrayList<>(List.of("A", "B", "C", "D", "E"));
var range = source.subList(1, 4); // [B, C, D], a view

range.set(0, "X");       // source: [A, X, C, D, E]
range.remove(1);         // source: [A, X, D, E]
range.add("Y");          // source: [A, X, D, Y, E]

var it = range.iterator();
it.next();               // X
it.remove();             // source: [A, D, Y, E]
~~~

`range` mutates the parent as well because it is a view backed by `source`. Conversely, if you do:

~~~java
var stable = List.copyOf(source);
var range = stable.subList(1, 3);
// range.remove(0); // UnsupportedOperationException
~~~

then mutability does not magically appear just because the method shares the name `subList`. **The underlying list object and its mutability contract are what make the difference**.

### A Special Pitfall: Modifying the Backing List Directly While Using `subList`

According to `List.subList`, if the backing list is **structurally modified** in any way other than via the returned sublist, the semantics of the sublist become **undefined** under the API contract:

~~~java
var base = new ArrayList<>(List.of("A", "B", "C"));
var part = base.subList(0, 2); // View [A, B]
base.add("D");                 // Structural edit outside part
// Do not continue using part and assume it remains valid.
~~~

On some implementations, subsequent operations on `part` may throw `ConcurrentModificationException`; **do not write code relying on that exception being guaranteed**. This warning is a limitation of mutable views, **not** a bug present in an independent `List.copyOf(source)` after the source changes.

If stability against source changes is needed, snapshot the desired range into a separate list, e.g. `List.copyOf(base.subList(0, 2))`, while the source is still in a valid state.

## 8. Taking a Snapshot of a Range Instead of Storing a Subview

Suppose you only need elements from `from` up to just before `to` of the source:

~~~java
var source = new ArrayList<>(List.of("A", "B", "C", "D"));
var selected = source.subList(1, 3); // Mutable view [B, C]
var result = List.copyOf(selected);  // Unmodifiable snapshot [B, C]

source.set(1, "Changed");
// result is still [B, C]
~~~

This is often a good idiom when a method wants to **return a selected slice of data without letting callers modify it and without reflecting later changes to `source`**. Notes:

- `List.copyOf` rejects `null`: if the source collection contains a `null` element, no result is created and `NullPointerException` is thrown.
- `subList` has index bounds; ensure valid `from` and `to` before calling.
- If mutable `source` is being modified concurrently, taking a sublist and copying **is not automatically atomic**; protect source access using an appropriate thread-safety strategy.
- A snapshot does not mean deep-copying element objects.

Distinguish two approaches:

~~~java
var selectedView = List.copyOf(source).subList(1, 3);
var selectedCopy = List.copyOf(source.subList(1, 3));
~~~

Both produce an unmodifiable result that does not reflect structural edits or element replacements subsequently performed on `source`. However, the first expression creates/holds an unmodifiable list representing the entire source and then takes a range view; the second takes a mutable view of the source range at copy time and creates a snapshot of that range. Do not rely on assumptions about which intermediate objects are allocated or `==` between results.

## 9. How Do You Edit Part of a `List.copyOf`?

**You cannot directly modify an already-published list via `subList` or an iterator**. Intentionally create a new mutable list, modify it, and republish if needed:

~~~java
var published = List.copyOf(List.of("A", "B", "C", "D"));
var editing = new ArrayList<>(published); // Mutable copy
editing.subList(1, 3).clear();          // Remove B, C in the copy
editing.add("E");

var updatedPublication = List.copyOf(editing);
// published: [A, B, C, D]
// updatedPublication: [A, D, E]
~~~

This snippet illustrates the **copy → modify → publish** pattern:

1. Create a mutable working copy with `new ArrayList<>(published)`.
2. Perform needed modifications, such as `subList.clear` or `ListIterator.set/remove/add`, on that copy.
3. Call `List.copyOf` to publish a new unmodifiable snapshot.
4. Do not mistakenly assume "`published` was modified too"; it retains its old values.

If only a slice needs editing:

~~~java
var readOnly = List.copyOf(List.of("A", "B", "C", "D"));
var editableSegment = new ArrayList<>(readOnly.subList(1, 3));
editableSegment.set(0, "X");
editableSegment.add("Y");
// editableSegment: [X, C, Y]
// readOnly still: [A, B, C, D]
~~~

This is a safe alternative when the need is **editing a private copy of data** rather than breaking the original object's unmodifiability.

## 10. Other Indirect Modification Paths Are Also Blocked

Not only `add` or `remove` modify a list. For an object returned by `List.copyOf` and its sublists, other paths cannot be used either:

| Attempted modification path | Example | Meaningful outcome |
| --- | --- | --- |
| List API | `list.set(0, "X")`, `list.clear()` | `UnsupportedOperationException` |
| Sublist API | `list.subList(1,3).clear()` | `UnsupportedOperationException` |
| Iterator | `list.iterator().remove()` | Unsupported; to test properly, call `next()` first |
| ListIterator | `set`, `remove`, `add` | Unsupported; for `set/remove`, call `next()` first |
| Default mutators | `replaceAll`, `sort`, `removeIf` | Not permitted to modify an unmodifiable list |
| Collections API | `Collections.sort(list)`, `Collections.reverse(list)`, `Collections.fill(list,"X")` | Cannot be used to modify elements of an unmodifiable list |
| Stream/lambda | `list.stream().forEach(...)` | Only traverses elements; grants no list modification rights |
| Second variable pointing to same list | `var alias = list; alias.add("X")` | Aliasing does not change modification permissions |
| Casting to another interface | `Collection<String> c = list; c.clear()` | Changing reference type does not change mutability |

Read operations such as `get`, `contains`, `indexOf`, `stream`, `forEach`, `iterator.next`, and `ListIterator.previous` still execute validly subject to each method's index/position preconditions.

**Regarding `Collections.sort/reverse/shuffle`:** those are algorithms that mutate order/elements through updates. If a sorted sequence is needed, copy first:

~~~java
var stable = List.copyOf(List.of("C", "A", "B"));
var sorted = new ArrayList<>(stable);
sorted.sort(String::compareTo);
var sortedReadOnly = List.copyOf(sorted); // [A, B, C]
~~~

Do not pass an unmodifiable list directly into algorithms requiring mutation. With `removeIf` and default methods, rely only on the list's unmodifiable contract; do not rely on whether some implementation inspects or traverses elements in a particular order before failing.

## 11. "Unmodifiable" Does Not Mean "Deeply Immutable" or "Thread-Safe"

Suppose an element is a mutable object:

~~~java
var item = new StringBuilder("A");
var stable = List.copyOf(List.of(item));
item.append("B");
System.out.println(stable.get(0)); // AB
~~~

`stable.set(0, new StringBuilder("X"))` is disallowed, yet the `StringBuilder` held inside the list still changes when the external `item` reference calls `append`. A `subList` containing that element will observe the change as well.

When an application requires **deep immutability**, design immutable elements or copy elements according to a specific policy. Likewise, do not treat `List.copyOf` as a solution for synchronizing all interactions across threads. It provides an unmodifiable contract for the list structure; safety when element objects are shared and mutated concurrently must still be evaluated separately.

### Do Not Use `==` as a Snapshot Test

Results of `List.of`/`List.copyOf` and their sublists are specified as *value-based* in the API documentation. Do not rely on object identity, do not use the list itself as a synchronization lock monitor, and do not write tests assuming two calls always yield different `==` references. Test **values/behavior**, such as `equals`, `size`, immunity to source edits, and rejection of mutators.

### `null` and `copyOf`

`List.copyOf` rejects a collection containing a `null` element. Nor can you use its `subList` to "produce a null value" and still call it a list from `copyOf`. If the source is an `ArrayList` that permits null, `List.copyOf(source.subList(a,b))` will reject it if **the selected range** contains null; policy must be clear at data boundaries.

## 12. Common Mistakes and Fixes

| Misconception | Corrected understanding |
| --- | --- |
| "`subList` always creates a new `ArrayList`." | No. `subList` creates a view of a list range, not a promise to copy. |
| "A sublist of `List.copyOf` is modifiable because it is a view." | False. That view remains unmodifiable like its backing list. |
| "Using `iterator.remove` bypasses `List.copyOf`." | False. An iterator does not grant modification rights beyond the underlying collection. |
| "`ListIterator.set` only replaces an element so it is allowed." | False. `set` is a mutator and is rejected. |
| "`ListIterator.add` does not need `next` so it must be able to add." | False. Even though the API allows calling it when positioned appropriately on a mutable list, it is still rejected on an unmodifiable list. |
| "You cannot clear a range using `subList.clear` on an `ArrayList`." | You can. It directly modifies the mutable backing list, though it does not work on `List.copyOf`. |
| "`Collections.unmodifiableList(source)` creates a snapshot." | No. It is a read-only view and can reflect backing list edits. |
| "`List.copyOf` definitely creates a new object." | Do not assume this; the result may reuse a suitable unmodifiable list. |
| "Unmodifiable means elements are immutable." | False. Elements referencing mutable objects can still change state. |
| "Editing the backing `ArrayList` outside `subList` always updates the `subList` safely." | False for structural edits: the `subList` contract does not guarantee behavior. |
| "`ConcurrentModificationException` always appears when a view is invalidated." | Not guaranteed; fail-fast is a best-effort detection mechanism in many implementations. |
| "Using `var` makes the list mutable." | False. `var` only infers the local variable's static type and does not alter the API contract. |

## 13. Practice Exercises and Answers

**Exercise 1.** Given:

~~~java
var readOnly = List.copyOf(List.of("A", "B", "C"));
var part = readOnly.subList(0, 2);
~~~

Question: Do `part.add("X")` and `part.listIterator().add("X")` succeed?

**Answer:** No. Both are modifications to an unmodifiable list/sublist and throw `UnsupportedOperationException` if executed. `part` still contains `[A, B]`.

**Exercise 2.** Given:

~~~java
var src = new ArrayList<>(List.of(1, 2, 3));
var stable = List.copyOf(src);
src.set(1, 99);
~~~

Question: What does `stable.get(1)` equal?

**Answer:** `2`. `List.copyOf` produced a result that does not reflect the subsequent replacement at index 1 in the source.

**Exercise 3.** Given:

~~~java
var src = new ArrayList<>(List.of("A", "B", "C"));
var part = src.subList(1, 3);
var it = part.iterator();
it.next();
it.remove();
~~~

Question: What remains in `src`?

**Answer:** `[A, C]`. `part` is a mutable-backed view; the iterator removes the first element of the sublist, which is `"B"` in the source.

**Exercise 4.** Given:

~~~java
var immutable = List.copyOf(List.of("X", "Y"));
var it = immutable.listIterator();
it.next();
// it.set("Z");
~~~

If the last line is uncommented?

**Answer:** `UnsupportedOperationException`. `next` only advances the iterator's position state; it does not make `set` valid on an unmodifiable list.

**Exercise 5.** Write a snippet creating a modifiable list from elements 1 through 2 of a snapshot:

**Answer:**

~~~java
var stable = List.copyOf(List.of("A", "B", "C", "D"));
var editable = new ArrayList<>(stable.subList(1, 3));
editable.add("E");  // [B, C, E], stable unchanged
~~~

**Exercise 6.** Is the following snippet safe?

~~~java
var source = new ArrayList<>(List.of("A", "B", "C"));
var view = source.subList(0, 2);
source.add("D");
// Continue using view
~~~

**Answer:** It should not be done. `source.add` is a structural modification outside `view`; subsequent sublist behavior is not guaranteed. Instead, either modify solely through the view for the intended operation, or create an independent snapshot before modifying `source`.

**Exercise 7.** Are `Collections.unmodifiableList(source).subList(0,2)` and `List.copyOf(source).subList(0,2)` the same?

**Answer:** Both prevent callers from modifying through the sublist, yet they **differ in reflecting source changes**: the wrapper is a view backed by `source`, whereas the `List.copyOf` result does not reflect source edits after copying. Distinguish non-structural and structural contexts of the backing list.

**Exercise 8.** If `List.copyOf` contains a `StringBuilder`, does calling `append` on the original `StringBuilder` affect the printed value?

**Answer:** Potentially yes. `List.copyOf` does not deep-copy element objects; it only protects list structure.

## 14. Checklist When Designing an API Returning Part of a List

- Do you need a **view updating with the source** or a **stable snapshot**?
- Is the source object mutable? Can other threads modify it concurrently?
- Have you protected against all of `list.set`, `subList.clear`, `iterator.remove`, and `listIterator.set/add/remove`?
- Have the `from` and `to` indices been validated?
- Does the selected slice contain `null` (which will be rejected when using `List.copyOf`)?
- Are the elements mutable, and is a deep snapshot needed at the element level?
- Have you tested both allowed read operations and rejected modification operations?
- Do callers actually need to modify **a copy**? In that case returning `new ArrayList<>(...)` may fit better.
- Have you avoided relying on `==`, allocation order, error messages, or `ConcurrentModificationException` always being thrown?

## 15. Authoritative, Currently Applicable References

- [Java SE API — `List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): describes Unmodifiable Lists, `copyOf`, `subList`, optional operations, and view rules. In particular, the documentation confirms that sublists of lists from `List.of`/`List.copyOf` are also unmodifiable and support `RandomAccess`.
- [Java SE API — `ListIterator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ListIterator.html): `next`/`previous`, `remove`, `set`, and `add` along with state preconditions.
- [Java SE API — `Iterator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html): the `remove` method is an optional operation.
- [Java SE API — `ArrayList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayList.html): `subList` backed by the source list, modifying through the view, and limitations when modifying the backing list directly.
- [Java SE API — `Collections.unmodifiableList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): unmodifiable wrapper is a read-only view, not a snapshot.
- [JEP 269 — Convenience Factory Methods for Collections](https://openjdk.org/jeps/269): background on unmodifiable collection factories, still applicable in modern JDKs.
- [Java Language Specification — Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4): rules for `var` on local variables, which does not affect list mutability.

**Remember:** `List.copyOf` blocks both **direct modification paths** and **indirect modification paths via `subList`, `Iterator`, and `ListIterator`**. A `subList` only permits modification if the underlying list actually supports that operation. To modify data already published as unmodifiable, create **a separate mutable copy**, modify that copy, and publish a new result when needed.