# ConcurrentModificationException and Structural Modification During Iteration

The **for-each** loop (*enhanced for*) was introduced in Java 5 to iterate over arrays and objects implementing `Iterable` with concise syntax. In modern Java, this remains a popular choice when processing `List`, `Set`, `Map.entrySet()`, and similar structures. A particularly common error is **`ConcurrentModificationException` (CME)** when a program modifies the structure of a collection while an iterator is traversing that collection.

The key point is that the exception name contains the word *Concurrent*, yet **multiple threads are not necessarily involved**. Even on a single thread, calling `list.remove(...)` inside a for-each loop over that same list can cause CME. Conversely, not every modification during iteration causes CME: mutating an element's value, using the iterator's own methods, or choosing a collection with a different iteration contract can be valid.

This lesson focuses on the mechanisms from Java 5 that **still apply** and modern alternatives such as `removeIf` (Java 8), `CopyOnWriteArrayList`, and `ConcurrentHashMap`. The goal is to understand **what is being modified**, **who manages the iterator**, **which operations the collection's contract permits**, and **how to modify data safely**.

## 1. The Phenomenon: Error Even on a Single Thread

Consider a list of names from which elements prefixed with `"Tạm"` must be removed:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
names.add("An");
names.add("Tạm-01");
names.add("Bình");
names.add("Chi");

for (String name : names) {
    if (name.startsWith("Tạm")) {
        names.remove(name); // Sửa trực tiếp collection đang được iterator duyệt
    }
}
```

With a standard `ArrayList`, after `names.remove(name)` modifies the list's structure, the for-each loop's iterator may detect the changed state and throw:

```text
java.util.ConcurrentModificationException
```

There is no secondary thread in the example. The problem is that **the `remove` operation bypasses the active iterator**. The error usually surfaces when the iterator tries to retrieve the next element, not necessarily at the `names.remove(...)` call itself.

**You should not use whether the program throws CME to conclude that a modification is safe.** The error detector normally works using a *fail-fast* mechanism on a *best-effort* basis; certain modifications or certain loop-termination timings may fail to trigger the exception even though the code violated the iteration contract.

## 2. Why Does for-each Relate to `Iterator`?

For an `Iterable<T>`, a for-each loop:

```java
for (String item : names) {
    System.out.println(item);
}
```

is understood as roughly equivalent to:

```java
for (java.util.Iterator<String> it = names.iterator(); it.hasNext(); ) {
    String item = it.next();
    System.out.println(item);
}
```

The compiler creates and uses the iterator internally in the for-each syntax. Therefore, the loop body **has no `it` variable on which to call `it.remove()`**.

Execution flow can be visualized as:

```text
          names.iterator()
                │
                ▼
       iterator có trạng thái duyệt
                │
                ▼
      hasNext() / next() ─────► phần tử hiện tại
                │                     │
                │                     └── names.remove(...) trực tiếp
                │                                  │
                │                           cấu trúc names đổi
                │                                  │
                └──────── next() tiếp theo ◄───────┘
                                  │
                  iterator fail-fast có thể ném CME
```

With **arrays**, enhanced for works differently: it iterates by index, without using a collection's `Iterator`. Arrays have fixed size; changing an array slot's value during iteration does not cause a collection iterator's `ConcurrentModificationException`:

```java
int[] values = {1, 2, 3};
for (int value : values) {
    values[0] = 99; // Không có iterator fail-fast của collection
    System.out.println(value);
}
```

The example above does not illustrate a data-processing pattern to use in every case, yet it helps distinguish **for-each on arrays** from **for-each on Iterable**. If you need to update an array by position, an indexed `for` loop usually expresses intent more clearly.

## 3. What Is “Structural Modification”?

In collections like `ArrayList`, **structural modification** typically includes operations that change the number of elements or affect the traversal structure. Typical examples:

| Operation on an `ArrayList` Being Iterated by for-each | Structural Modification? | Typical Impact |
| --- | --- | --- |
| `list.add(value)` | Yes | Fail-fast iterator may throw CME. |
| `list.remove(index)` / `list.remove(value)` when actually removing an element | Yes | Fail-fast iterator may throw CME. |
| `list.clear()` when altering contents | Yes | Fail-fast iterator may throw CME. |
| `list.set(index, newValue)` | Does not change count; typically not an `ArrayList` structural modification | Typically does not cause CME just from calling `set`. |
| Reading `list.get(index)` / `list.size()` | No | Does not modify the collection. |
| Mutating a property of an object inside the `List` | Not modifying the structure of the `List` itself | Does not implicitly cause CME; may cause other data issues. |
| `Iterator.remove()` on the active iterator itself | Proper modification via iterator | Valid if the iterator supports `remove` and call ordering is obeyed. |

**Do not generalize this table to every collection.** Each implementation can have its own traversal behavior and contract. With `HashMap`, adding or removing a mapping is normally a structural modification; replacing the value of an existing key normally does not increase the mapping count. With `LinkedHashMap` in *access order* mode, even accessing an entry can change iteration order and affect an iterator.

Changing **an element's internal state** also carries risk: if an object is already in a `HashSet` or used as a `HashMap` key, mutating fields participating in `equals`/`hashCode` can break key lookups. CME is not a tool for detecting that problem.

## 4. The Right Fix When Removal Is Needed: `Iterator.remove()`

When needing to **both iterate and remove the current element**, obtain an explicit iterator and use its own `remove()` method:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

public class IteratorRemoveDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<String>();
        names.add("An");
        names.add("Tạm-01");
        names.add("Bình");
        names.add("Tạm-02");

        for (Iterator<String> it = names.iterator(); it.hasNext(); ) {
            String name = it.next();
            if (name.startsWith("Tạm")) {
                it.remove();
            }
        }

        System.out.println(names); // [An, Bình]
    }
}
```

Here `it.remove()` removes **the last element returned by `it.next()`**. The iterator knows it just performed the change and updates its internal state accordingly, so iteration continues properly if the collection supports the operation.

Conditions of use:

1. `next()` must be called successfully before `remove()`.
2. `remove()` must not be called a second time for the same `next()` without a subsequent traversal step; violating this produces `IllegalStateException`.
3. Not every iterator supports `remove()`; if unsupported, the call may throw `UnsupportedOperationException`.
4. Do not perform another direct structural modification on the collection while still using that iterator, unless the implementation's contract allows it.

Example of incorrect usage:

```java
Iterator<String> it = names.iterator();
// it.remove(); // IllegalStateException: chưa gọi next().

if (it.hasNext()) {
    it.next();
    it.remove();
    // it.remove(); // IllegalStateException: đã remove sau lần next() này.
}
```

**When removal is needed in an existing for-each loop**, normally convert that loop itself into an explicit iterator loop. Do not create a secondary iterator and remove via the secondary iterator while letting the original for-each loop keep running: two iterators do not automatically synchronize traversal state with each other.

## 5. Modern Approach for Filtering: `removeIf` From Java 8

If the requirement is simply **removing every element matching a condition**, `Collection.removeIf(Predicate)` is usually clearer than a manual loop:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> names = new ArrayList<String>(
        Arrays.asList("An", "Tạm-01", "Bình", "Tạm-02"));

names.removeIf(name -> name.startsWith("Tạm")); // Java 8+
System.out.println(names); // [An, Bình]
```

`removeIf` has existed since **Java 8**, whereas for-each and `Iterator.remove()` existed earlier. For `ArrayList` in modern JDKs, `removeIf` has a dedicated implementation that filters efficiently, especially when many elements must be removed.

### 5.1. Do Not Modify the Same Collection Inside the Predicate

The following example creates side-effect operations that are hard to control:

```java
// KHÔNG NÊN:
// names.removeIf(name -> {
//     names.add("Mới");
//     return name.startsWith("Tạm");
// });
```

The predicate used for `removeIf` should only **decide whether an element needs to be removed**. Calling `add`/`remove` on the same collection from inside the predicate interferes with the traversal/filtering process and can lead to CME or unexpected behavior. If new elements must be added based on results, collect them separately and add them after the filtering step finishes.

### 5.2. `removeIf` Does Not Make an Unmodifiable Collection Modifiable

```java
List<String> fixed = Arrays.asList("A", "B"); // Kích thước cố định
// fixed.removeIf(s -> s.equals("A")); // UnsupportedOperationException
```

`Arrays.asList` allows replacing elements via `set` but does not support size-changing removals. Similarly, unmodifiable lists from `List.of(...)` (**Java 9+**) are unsuitable for removal operations.

If needing to process an unmodifiable source, create a new result list or copy into an `ArrayList` and then call `removeIf`.

## 6. When Replacement or Insertion Is Needed: `ListIterator`

`Iterator.remove()` only solves removing the iterated element. With `List`, `ListIterator<E>` also supports replacing `set(E)`, adding `add(E)`, and bidirectional traversal, depending on the list's capabilities.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

List<String> tasks = new ArrayList<String>(
        Arrays.asList("build", "review"));

ListIterator<String> it = tasks.listIterator();
while (it.hasNext()) {
    String task = it.next();

    if ("build".equals(task)) {
        it.set("build:done");     // Thay thế phần tử vừa đọc.
        it.add("test");           // Chèn đúng cách thông qua iterator.
    }
}

System.out.println(tasks); // [build:done, test, review]
```

`ListIterator` tracks the traversal position, so its `set` and `add` operations have contracts aligned with the current traversal.

| Goal | Common API | Condition |
| --- | --- | --- |
| Remove current iterated element | `Iterator.remove()` | Iterator supports removal; a valid `next()`/`previous()` occurred. |
| Replace element just iterated | `ListIterator.set(E)` | Iterator supports replacement and call-state rules are followed. |
| Insert element at iterator position | `ListIterator.add(E)` | List/iterator supports addition. |
| Remove by a predicate | `Collection.removeIf(...)` | Java 8+; collection supports removal. |
| Create transformed data without mutating source | Iterate and write into a new collection | Appropriate when wanting to preserve source data. |

Do not call `list.add(...)` directly instead of `it.add(...)` while `it` is iterating `list` and the collection has a fail-fast iterator. Although they look similar in desired outcome, the two methods do not share the same iterator state-updating mechanism.

## 7. Does Replacing a Value Differ From Changing Structure?

In `ArrayList`, `set(index, value)` replaces an element at an existing position without changing the list size. For example:

```java
List<String> values = new ArrayList<String>(
        Arrays.asList("a", "b", "c"));

int index = 0;
for (String value : values) {
    values.set(index, value.toUpperCase());
    index++;
}
System.out.println(values); // [A, B, C]
```

This snippet works with `ArrayList` because `set` is not a structural modification under its contract. However, this style forces readers to track two states `value` and `index`, whereas an indexed loop is simpler:

```java
for (int i = 0; i < values.size(); i++) {
    values.set(i, values.get(i).toLowerCase());
}
```

With Java 8+, `List.replaceAll(UnaryOperator)` directly expresses the intent to replace each element:

```java
values.replaceAll(String::toUpperCase); // Java 8+
```

These operations can still throw `UnsupportedOperationException` on lists that do not support replacement, and correctness also depends on concurrent access. You should not treat “does not change element count” as an absolute guarantee that every iterator of every implementation behaves like `ArrayList`.

### 7.1. The for-each Loop Does Not Automatically Replace Elements in a Collection

```java
List<String> values = new ArrayList<String>(
        Arrays.asList("a", "b"));

for (String value : values) {
    value = value.toUpperCase(); // Chỉ gán biến cục bộ value.
}
System.out.println(values); // [a, b]
```

The `value` variable is a local variable receiving the element's value during iteration. Reassigning that variable **does not call `List.set`** and does not update the source element. For mutable reference types, calling a state-mutating method on the element object itself can mutate the object; that is a different operation from reassigning the loop variable.

## 8. Indexed for Loop: Flexible but Watch Out for Skipped Elements

One way to remove `ArrayList` elements is using indices, yet removal causes trailing elements to **shift left**. The following loop easily skips elements:

```java
List<Integer> numbers = new ArrayList<Integer>(
        Arrays.asList(2, 4, 5));

for (int i = 0; i < numbers.size(); i++) {
    if (numbers.get(i) % 2 == 0) {
        numbers.remove(i);
    }
}

System.out.println(numbers); // [4, 5] — số 4 bị bỏ sót.
```

After removing `2` at index 0, `4` shifts to index 0; yet the loop increments `i` to 1, so `4` is never checked again.

If an indexed loop is genuinely needed, you can adjust:

```java
for (int i = 0; i < numbers.size(); ) {
    if (numbers.get(i) % 2 == 0) {
        numbers.remove(i); // Không tăng i sau khi xóa.
    } else {
        i++;
    }
}
```

Or iterate from end to start:

```java
for (int i = numbers.size() - 1; i >= 0; i--) {
    if (numbers.get(i) % 2 == 0) {
        numbers.remove(i);
    }
}
```

The approaches above do not use an iterator, so they do not automatically trigger CME due to iterator violation in **that loop itself**; however, they can still be wrong if the collection is concurrently modified by another thread without an appropriate synchronization contract. For simple filtering requirements, `removeIf` remains more readable.

Regarding performance, `ArrayList.remove(index)` typically has to shift subsequent elements. If removing many elements, repeated individual removals can be significantly costly; `removeIf` or filtering into a new list is usually more suitable. Do not apply the same complexity conclusion to every type of `List`.

## 9. Iterating Over `Set` and `Map`: Rules Remain Similar

Not only `ArrayList`, many iterators of `HashSet`, `HashMap`, and `LinkedHashMap` also use fail-fast structural modification detection.

### 9.1. Removing Elements From a `Set`

```java
import java.util.HashSet;
import java.util.Iterator;
import java.util.Set;

Set<String> tags = new HashSet<String>();
tags.add("java");
tags.add("temporary");
tags.add("collections");

for (Iterator<String> it = tags.iterator(); it.hasNext(); ) {
    String tag = it.next();
    if ("temporary".equals(tag)) {
        it.remove();
    }
}
```

`HashSet` does not guarantee iteration order, yet removal via its iterator still aligns with its contract. Since Java 8, you can use:

```java
tags.removeIf(tag -> "temporary".equals(tag));
```

### 9.2. Removing Mappings From a `Map`

`Map` does not directly implement `Iterable`; we iterate over *views* such as `entrySet()`, `keySet()`, or `values()`. When needing to remove entries based on conditions on both key and value:

```java
import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;

Map<String, Integer> stock = new HashMap<String, Integer>();
stock.put("pen", 5);
stock.put("paper", 0);
stock.put("folder", 2);

for (Iterator<Map.Entry<String, Integer>> it =
        stock.entrySet().iterator(); it.hasNext(); ) {
    Map.Entry<String, Integer> entry = it.next();
    if (entry.getValue() == 0) { // Integer được unbox thành int.
        it.remove();            // Xóa ánh xạ mà iterator vừa trả về.
    }
}

System.out.println(stock.containsKey("paper")); // false
```

Avoid the following when using a fail-fast iterator:

```java
// for (String key : stock.keySet()) {
//     if (key.equals("paper")) {
//         stock.remove(key); // Sửa trực tiếp Map qua một view đang được duyệt.
//     }
// }
```

Since Java 8, for maps whose `entrySet()` supports removal, you can write:

```java
stock.entrySet().removeIf(e -> e.getValue() == 0); // Java 8+
```

### 9.3. Replacing the Value of an Existing Key

For `HashMap`, replacing the **value** of an existing key is not changing the number of mappings:

```java
for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    entry.setValue(entry.getValue() + 1);
}
```

This is a reasonable way to update values via each `Map.Entry` when the implementation supports `setValue`. With Java 8+, `Map.replaceAll((key, value) -> ...)` can also express the update operation.

Do not apply this mechanically to every `Map`: some maps are unmodifiable, access-order maps have distinct iteration semantics, and concurrent writes by other threads must still obey the collection's concurrency contract.

## 10. Distinguishing `ConcurrentModificationException` From Multithreaded Safety

In collections like `ArrayList` and `HashMap`, fail-fast iterators typically compare expected structural state against the collection's current state. In `ArrayList`'s implementation, a structural modification counter such as `modCount` is used to detect mismatches.

That is **an error-detection mechanism when using an iterator**, not a lock, transaction, or detector for every data race.

| Claim | True or False? | Explanation |
| --- | --- | --- |
| CME only occurs when two threads modify data at the same time. | False | A single thread calling `list.remove` during for-each can also cause CME. |
| Not seeing CME means the program is safe when multiple threads access concurrently. | False | Fail-fast does not mean guaranteed detection of every race condition. |
| `Iterator.remove` eliminates all concurrency risks. | False | It helps modify via iterator per contract in appropriate contexts; it does not synchronize with other threads. |
| Concurrent collections usually do not have `ArrayList`-style fail-fast iterators. | Depends on implementation | Read the iteration consistency contract of each specific collection. |
| You should `catch (ConcurrentModificationException)` and continue iterating normally. | Usually wrong | Fix how the collection is modified; catching the exception does not restore iterator state. |

**CME does not guarantee algorithm correctness.** If two threads work on an unsynchronized `ArrayList` together, the program might encounter CME, might not encounter CME yet read wrong results, or encounter other errors. Absence of an exception is not proof of absence of a data race.

## 11. `Collections.synchronizedList`: Still Must Lock During Iteration

`Collections.synchronizedList(...)` provides a wrapper synchronizing operations passing through the wrapper, yet when traversing via iterator, the caller must synchronize externally on the wrapper's lock:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

List<String> shared = Collections.synchronizedList(
        new ArrayList<String>());
shared.add("A");
shared.add("B");

synchronized (shared) {
    for (Iterator<String> it = shared.iterator(); it.hasNext(); ) {
        String value = it.next();
        if ("A".equals(value)) {
            it.remove();
        }
    }
}
```

Other tasks must obey the same locking discipline and work through the wrapper to ensure no competing modifications occur while holding the lock. The external lock **stabilizes the traversal against operations from other threads using the same lock**. Meanwhile, `it.remove()` properly handles element removal **by the iterating thread itself**.

Do not replace `it.remove()` with `shared.remove(value)` simply because you are inside `synchronized`. Holding the lock does not make the iterator automatically update its internal state after the collection is structurally modified through another path.

## 12. Collections With Different Iteration Contracts: Choosing by Need

### 12.1. `CopyOnWriteArrayList`: Iterator Uses a Snapshot

`CopyOnWriteArrayList` dates from Java 5, in `java.util.concurrent`. Its iterator traverses a **snapshot of the array at the time the iterator was created**, so subsequent changes to the list do not cause that iterator to throw CME.

```java
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> messages =
        new CopyOnWriteArrayList<String>();
messages.add("A");
messages.add("B");

for (String message : messages) {
    if ("A".equals(message)) {
        messages.remove(message); // Không làm iterator snapshot ném CME.
    }
    System.out.println(message);
}

System.out.println(messages); // [B]
```

The loop above still prints `A` and `B` because the iterator's snapshot holds both elements. After the loop, the current list only contains `B`.

Characteristics and limitations:

- The iterator **does not reflect** updates occurring after snapshot creation.
- `Iterator.remove`, `Iterator.set`, and `Iterator.add` operations are not supported by snapshot-style iterators; for standard `Iterator`, only `remove` exists.
- Each modification typically creates a copy of the backing array, so cost is high under **frequent writes** or large lists.
- Better suited when **reads greatly outnumber writes**, such as listener or subscriber lists; not a default choice for every collection.

### 12.2. `ConcurrentHashMap`: *Weakly Consistent* Iterator

`ConcurrentHashMap` also dates from Java 5, supporting concurrent operations across threads. Iterators on its views are described as **weakly consistent**: they do not throw fail-fast CME while the map is updated, and may reflect some changes occurring after the iterator is created.

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

Map<String, Integer> counters =
        new ConcurrentHashMap<String, Integer>();
counters.put("a", 1);
counters.put("b", 2);

for (Map.Entry<String, Integer> entry : counters.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
```

In a multithreaded system, this iterator does not promise **an atomic snapshot** of the entire map. If a report with a point-in-time consistent state is needed, design a snapshot/transaction mechanism or synchronization matching business requirements.

`ConcurrentHashMap` also has atomic methods such as `putIfAbsent` (since Java 5), and `compute`/`merge` (Java 8+). When updating a value based on an old value in a concurrent environment, atomic methods are usually more suitable than a separate `get` then `put` sequence. `ConcurrentHashMap` does not accept `null` keys or values.

### 12.3. Comparing Strategies

| Option | Traversal Style | Strengths | Caveats |
| --- | --- | --- | --- |
| Standard `ArrayList`, `HashMap` | Usually has fail-fast iterator | Simple, fits single-threaded or properly synchronized access | Do not structurally modify directly while iterator is traversing. |
| `Iterator.remove` | Removes via the iterator itself | Removes current element per contract | Not supported on every iterator; does not solve multi-threading by itself. |
| `removeIf` | Predicate-based filtering | Concise, clear, and usually efficient | Java 8+; collection must support removal. |
| `Collections.synchronizedList` + external lock | Iterates inside synchronized block | Can block other threads from modifying while holding the right lock | Do not hold the lock too long; still use `iterator.remove` when removing in the loop. |
| `CopyOnWriteArrayList` | Snapshot iterator | Read-heavy, write-rare; no CME from list updates | Iterator does not see new updates; writes are expensive; no `iterator.remove`. |
| `ConcurrentHashMap` | Weakly consistent iterator | Map for concurrent access; no fail-fast CME | Does not provide an atomically consistent snapshot of the whole map. |

## 13. Complete Example: Filtering, Replacing, and Swapping

The snippet below illustrates three different tasks: removing via iterator, replacing values via `ListIterator`, and removing via `removeIf`. Both iterator mechanisms have existed since Java 5; `removeIf` requires Java 8 or later.

Save the code as `CollectionModificationDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;

public final class CollectionModificationDemo {
    private CollectionModificationDemo() {
    }

    public static void main(String[] args) {
        List<String> tasks = new ArrayList<String>(
                Arrays.asList("todo:build", "todo:test", "skip:old"));

        // 1. Xóa khi duyệt bằng chính Iterator.
        for (Iterator<String> it = tasks.iterator(); it.hasNext(); ) {
            String task = it.next();
            if (task.startsWith("skip:")) {
                it.remove();
            }
        }
        System.out.println(tasks); // [todo:build, todo:test]

        // 2. Thay thế và chèn thông qua ListIterator.
        ListIterator<String> it = tasks.listIterator();
        while (it.hasNext()) {
            String task = it.next();
            if ("todo:build".equals(task)) {
                it.set("done:build");
                it.add("todo:review");
            }
        }
        System.out.println(tasks);
        // [done:build, todo:review, todo:test]

        // 3. Java 8+: lọc theo predicate.
        tasks.removeIf(task -> task.startsWith("todo:"));
        System.out.println(tasks); // [done:build]
    }
}
```

Output:

```text
[todo:build, todo:test]
[done:build, todo:review, todo:test]
[done:build]
```

The three steps correspond to three different purposes:

1. **Removing the currently iterated element:** `it.remove()` uses the same iterator.
2. **Modifying list positions:** `ListIterator.set` and `ListIterator.add` perform changes through the traversal object.
3. **Bulk filtering:** `removeIf` expresses the condition selecting elements to discard.

For projects only supporting Java 5–7, replace the `removeIf` step with a corresponding `Iterator.remove` loop. In modern Java, `removeIf` is usually the cleanest choice for a simple filter.

## 14. Common Mistakes

| Situation | Actual Issue | How to Fix |
| --- | --- | --- |
| `for (E e : list) { list.remove(e); }` | Structural modification via collection while implicit iterator is traversing. | Use `Iterator.remove()` or `removeIf`. |
| `for (E e : list) { list.add(x); }` | Direct addition into the collection being iterated. | Collect elements to add after the loop or use `ListIterator.add` when suitable. |
| `it.remove()` before `it.next()` | No current element to remove. | Call `next()` first; only `remove` once per traversal step. |
| `it.remove()` on an iterator not supporting removal | Throws `UnsupportedOperationException`. | Use a modifiable collection or create a new result collection. |
| `list.remove(i)` then always increment `i` | Elements shift positions, potentially skipping the next element. | Do not increment `i` after removal or iterate from the end. |
| `list.remove(1)` on `List<Integer>` | Prefers `remove(int index)` overload, possibly removing by index rather than by value. | Use `list.remove(Integer.valueOf(1))` if wanting to remove value `1`. |
| `for (E e : list) { e = changed; }` | Only changes the local loop variable. | Use `ListIterator.set`, an indexed loop, or `replaceAll`. |
| `catch (ConcurrentModificationException)` and ignore | Hides iteration contract violation; data may be half-processed. | Fix how iteration and structural changes are performed. |
| Using `CopyOnWriteArrayList` then expecting the loop to immediately see new elements | Snapshot iterator uses data from creation time. | Pick another collection or start a new traversal as required. |
| Using `ConcurrentHashMap` then treating traversal result as an atomic snapshot | Weakly consistent iterator does not guarantee seeing a single consistent state. | Design a consistent snapshot mechanism when business logic requires it. |
| Only adding `synchronized` while still calling `list.remove` inside for-each | The lock does not update the implicit iterator's state. | Iterate with an iterator and use `it.remove` inside the synchronized block. |
| Using `removeIf` with `Arrays.asList` or unmodifiable lists | Does not support size-changing removal operations. | Copy into an `ArrayList` or create a result list. |

## 15. Self-Check

### Question 1. Why Are Two Threads Not Needed?

```java
List<String> values = new ArrayList<String>(
        Arrays.asList("A", "remove", "C", "D"));

for (String value : values) {
    if ("remove".equals(value)) {
        values.remove(value);
    }
}
```

**Answer:** For-each uses an internal iterator; `values.remove(value)` structurally modifies the list without going through that iterator. With `ArrayList`, when the iterator continues traversing it usually detects the change and throws CME. A single thread is enough to cause the error. Do not rely on whether the exception appears in a specific run.

### Question 2. Which Way Removes Properly?

```java
for (Iterator<String> it = values.iterator(); it.hasNext(); ) {
    String value = it.next();
    if ("remove".equals(value)) {
        it.remove();
    }
}
```

**Answer:** Correct for `ArrayList`. `it.remove()` removes the last element returned by `next()` and updates the iterator's own state. When only filtering is needed, `values.removeIf(v -> "remove".equals(v))` (Java 8+) is more concise.

### Question 3. Why Does the Indexed Loop Skip Elements?

```java
List<Integer> values = new ArrayList<Integer>(
        Arrays.asList(2, 4, 6));

for (int i = 0; i < values.size(); i++) {
    if (values.get(i) % 2 == 0) {
        values.remove(i);
    }
}
```

**Answer:** After each removal, subsequent elements shift left. The loop increments `i`, thus skipping the element that just shifted into the current position. The snippet above fails to remove all even numbers. You can keep `i` unchanged after removal, iterate backwards, use an iterator, or use `removeIf`.

### Question 4. Why Does `CopyOnWriteArrayList` Still Print the Removed Element?

**Answer:** `CopyOnWriteArrayList`'s iterator relies on a snapshot created at the start of the loop. The removal operation updates the current list but does not change the snapshot that the iterator is traversing. This is intentional design to support read-heavy, write-rare access patterns.

### Question 5. What If You Want to Update Quantities in `HashMap`?

```java
for (Map.Entry<String, Integer> e : stock.entrySet()) {
    e.setValue(e.getValue() + 1);
}
```

**Answer:** For a modifiable `HashMap`, `Map.Entry.setValue` is a way to update the current entry's value without changing the number of mappings. If the goal is **removing keys**, use `Iterator<Map.Entry<K, V>>` and `it.remove()`, or `entrySet().removeIf(...)` from Java 8.

## 16. Takeaways to Apply

Before modifying a collection during iteration, determine: **is the loop iterating over an array or an iterator**, **is the intended operation reading, replacing values, adding, or removing**, and **does the collection allow that modification**. With `ArrayList` or `HashMap`, directly adding/removing inside a for-each loop can cause a fail-fast iterator to throw `ConcurrentModificationException`, even on a single thread.

If needing to remove the current element, use `Iterator.remove()`; if only filtering conditionally in Java 8+, prefer `removeIf`; if wanting to replace or insert into a `List` during iteration, consider `ListIterator`. When multithreading is needed, choosing `CopyOnWriteArrayList`, `ConcurrentHashMap`, or synchronization mechanisms must be based on traversal contracts and data consistency requirements. **CME is a signal about iterator usage, not a multithreaded safety checker.**
