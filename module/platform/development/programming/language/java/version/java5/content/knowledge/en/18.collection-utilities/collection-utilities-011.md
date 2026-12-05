# Wrapper Limitations When the Backing Collection Remains Directly Mutable

## 1. The wrapper does not make the backing collection immutable

Java provides methods such as `Collections.unmodifiableList`, `unmodifiableSet`, and `unmodifiableMap` to create a **read-only view** (unmodifiable view) over an existing collection. These APIs are still used in modern Java to restrict modification rights when exposing APIs or sharing data structures across components.

The exact point to understand: the wrapper blocks modification operations **through the wrapper reference**, yet does not automatically eliminate other references pointing to the original collection. If other code still holds a mutable reference to the backing collection, that code can modify the collection; the wrapper will see this change.

Example:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class UnmodifiableViewDemo {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>();
        source.add("Java");
        source.add("Collections");

        List<String> view = Collections.unmodifiableList(source);

        System.out.println(view); // [Java, Collections]

        source.add("Concurrency"); // Sửa qua tham chiếu gốc
        System.out.println(view);  // [Java, Collections, Concurrency]

        // view.add("Reflection");
        // UnsupportedOperationException
    }
}
```

Here, `view` is not an independent copy. It is a **wrapper looking through to the backing collection**:

- `view.add(...)` is blocked.
- `source.add(...)` still succeeds.
- After `source` changes, querying `view` reflects the new state of `source`.

Therefore, the statement “returning an `unmodifiableList` has protected the data” is only true if the requirement is that **the recipient of this reference cannot modify through that API**. It is insufficient if the requirement is “no component can alter the contents observed by the recipient”.

## 2. Distinguishing a read-only view from an unmodifiable copy

Two needs are often confused:

1. **A read-only view over data managed elsewhere:** the recipient may not modify, yet needs to see valid changes from the data owner.
2. **A read-only snapshot at creation time:** the recipient may not modify and must also be unaffected by subsequent structural changes on the source collection.

`Collections.unmodifiableList(source)` satisfies the first need. For the second need, you must **copy the data before wrapping**, or use an unmodifiable collection creation API available in modern Java.

| Creation approach | Can recipient modify via result? | Are structural changes in source reflected in result? | Purpose |
| --- | --- | --- | --- |
| `Collections.unmodifiableList(source)` | No | **Yes** | Read-only view, still observes source |
| `Collections.unmodifiableList(new ArrayList<>(source))` | No | **No** | Structural copy then wrap |
| `List.copyOf(source)` (Java 10+) | No | **No** | Unmodifiable copy by API contract |
| `new ArrayList<>(source)` | Yes | No | Mutable copy for recipient to manage independently |

Example from the same source:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class ViewAndSnapshotDemo {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>();
        source.add("A");

        List<String> view = Collections.unmodifiableList(source);
        List<String> copiedView = Collections.unmodifiableList(
                new ArrayList<>(source)
        );
        List<String> snapshot = List.copyOf(source);

        source.add("B");

        System.out.println(view);       // [A, B]
        System.out.println(copiedView); // [A]
        System.out.println(snapshot);   // [A]
    }
}
```

`List.copyOf`, `Set.copyOf`, and `Map.copyOf` were added in **Java 10**. They are the modern choice when an unmodifiable collection is needed and the result must not reflect future structural changes of the source.

Do not choose a snapshot or a view merely by the generic label “read-only”. Explicitly decide whether the recipient needs to see new updates or needs a fixed state.

## 3. Alias references: the root of the limitation

A collection object can be referenced by multiple variables simultaneously. In the example:

```java
List<String> source = new ArrayList<>();
List<String> view = Collections.unmodifiableList(source);
```

both variables point to **the same backing data object**, though `view` points through the wrapper.

```text
source ───────────────────────┐
                              v
                       +-------------+
                       | ArrayList   |
                       | ["A", "B"]  |
                       +-------------+
                              ^
                              |
view ──> UnmodifiableList ────┘
          (chặn thao tác sửa
           qua view)
```

The wrapper cannot revoke `source` references that were already handed out earlier. Nor can it stop another component from modifying the data via another alias.

This is the **aliasing** problem (multiple references accessing the same object). When designing an API, manage data ownership and mutable references, rather than merely changing the return type to `List` or wrapping the collection.

### 3.1. A view created from another view still depends on the source

If you create a sub-view, such as `subList`, from an unmodifiable view, modification operations through the sub-view are also blocked. However, the sub-view remains linked to the backing structure and can reflect changes from the source according to collection rules.

```java
List<String> source = new ArrayList<>(
        List.of("A", "B", "C", "D")
);

List<String> readOnly = Collections.unmodifiableList(source);
List<String> section = readOnly.subList(1, 3);

System.out.println(section); // [B, C]

source.set(1, "B2");
System.out.println(section); // [B2, C]
```

The example uses `List.of` (Java 9+) to initialize input data for `ArrayList`; `source` itself remains mutable. If the source undergoes structural modification such as adding or removing elements, views based on `subList` can become invalid under the `List.subList` contract, and subsequent operations may throw `ConcurrentModificationException` or exhibit undefined behavior per the view's documentation. Do not hold a sub-view long-term when the source structure may be modified unexpectedly.

## 4. Which operations does the wrapper block?

`Collections.unmodifiable...` wrappers are designed to reject modification operations through the wrapper API. This applies not only to `add` or `remove`, but also includes modification paths via iterators, list iterators, map entries, and collection default methods.

Example with `List`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.ListIterator;

public class UnmodifiableMutationDemo {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>();
        source.add("A");
        source.add("B");

        List<String> view = Collections.unmodifiableList(source);

        try {
            view.add("C");
        } catch (UnsupportedOperationException ex) {
            System.out.println("add bị chặn");
        }

        try {
            view.remove("A");
        } catch (UnsupportedOperationException ex) {
            System.out.println("remove bị chặn");
        }

        try {
            ListIterator<String> iterator = view.listIterator();
            iterator.next();
            iterator.set("A2");
        } catch (UnsupportedOperationException ex) {
            System.out.println("listIterator.set bị chặn");
        }

        System.out.println(source); // [A, B]
    }
}
```

Common modification operations that are blocked:

| Group | Examples | Behavior through view |
| --- | --- | --- |
| Adding | `add`, `addAll` | Throws `UnsupportedOperationException` |
| Removing | `remove`, `removeAll`, `retainAll`, `clear`, `removeIf` | Throws `UnsupportedOperationException` |
| Modifying List elements | `set`, `replaceAll`, `sort` | Throws `UnsupportedOperationException` |
| Modifying via iterator | `Iterator.remove`, `ListIterator.add/set` | Throws `UnsupportedOperationException` |
| Modifying Map values | `put`, `putAll`, `replace`, `compute`, `merge` | Throws `UnsupportedOperationException` |
| Modifying via Map views | `entry.setValue`, modifying via `keySet`, `values`, `entrySet` | Cannot modify through view |

Note: modification methods can throw `UnsupportedOperationException` even when the call would not change data, depending on the method contract and implementation. Do not rely on “the list is empty so `addAll(empty)` will definitely succeed”.

Read operations such as `get`, `contains`, `size`, `iterator`, and element traversal continue to work normally. The wrapper does not turn the collection into another type that loses read capabilities.

## 5. For Map: entries must also be protected

A `Map` has views such as `keySet()`, `values()`, and `entrySet()`. If returning an unmodifiable map, modification paths through these views must also be blocked.

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

public class UnmodifiableMapDemo {
    public static void main(String[] args) {
        Map<String, Integer> source = new HashMap<>();
        source.put("A", 1);

        Map<String, Integer> view = Collections.unmodifiableMap(source);

        try {
            view.put("B", 2);
        } catch (UnsupportedOperationException ex) {
            System.out.println("put bị chặn");
        }

        try {
            Map.Entry<String, Integer> entry =
                    view.entrySet().iterator().next();
            entry.setValue(100);
        } catch (UnsupportedOperationException ex) {
            System.out.println("entry.setValue bị chặn");
        }

        source.put("B", 2);
        System.out.println(view); // {A=1, B=2}
    }
}
```

Two things must be distinguished:

- `entry.setValue(...)` through an entry obtained from the **unmodifiable map view** is blocked.
- `source.put(...)` through the original reference still modifies the backing map, and the view reads the result.

If an API returns a read-only `Map`, do not expose `source` or another mutable entry of the backing map. For data requiring a snapshot, copy the map before wrapping or use `Map.copyOf` (Java 10+).

## 6. Wrappers do not create deep immutability

Even when a collection forbids adding, removing, or replacing elements, **the objects located inside can still be mutable**. The wrapper protects the collection's structure; it does not automatically make each element immutable.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

final class User {
    private String displayName;

    User(String displayName) {
        this.displayName = displayName;
    }

    void rename(String newName) {
        this.displayName = newName;
    }

    @Override
    public String toString() {
        return displayName;
    }
}

public class ShallowUnmodifiableDemo {
    public static void main(String[] args) {
        User user = new User("An");

        List<User> source = new ArrayList<>();
        source.add(user);

        List<User> view = Collections.unmodifiableList(source);

        user.rename("An Nguyen");

        System.out.println(view); // [An Nguyen]
        // view.add(new User("Binh")); // UnsupportedOperationException
    }
}
```

Although `view` forbids structural modification, it still holds **the same `User` object** that the `user` variable references. When that object changes, the state observed through the view also changes.

Even `List.copyOf(source)` only creates a **shallow copy**: the resulting list does not reflect structural changes of the source, yet the element references are still the old objects.

If deeply immutable data is needed, design the elements themselves to be immutable or create immutable copies/representations for each element according to the domain model. No general collection wrapper automatically freezes an entire object graph.

## 7. Choosing between unmodifiable view, defensive copy, and collection factory

The three common approaches have different contracts:

### 7.1. Returning a read-only view

```java
private final List<String> internalItems = new ArrayList<>();

public List<String> itemsView() {
    return Collections.unmodifiableList(internalItems);
}
```

Suitable when the class owns `internalItems` and wants callers to **observe the current state** without modifying directly. The owner can continue updating through its own methods; the view will see the changes.

However, if `internalItems` is shared with other code, or another method returns that mutable list directly, the view's restriction is bypassed for those aliases.

### 7.2. Copying then wrapping to return a snapshot

```java
private final List<String> internalItems = new ArrayList<>();

public List<String> itemsSnapshot() {
    return Collections.unmodifiableList(
            new ArrayList<>(internalItems)
    );
}
```

This creates a structural copy at the time of the call and then wraps the copy. Later structural changes to `internalItems` do not alter the returned snapshot.

This pattern is compatible with older Java versions and remains useful when wanting to decide the copy type yourself or transform data before exposing it.

### 7.3. Using `copyOf` in modern Java

```java
private final List<String> internalItems = new ArrayList<>();

public List<String> itemsSnapshot() {
    return List.copyOf(internalItems);
}
```

`List.copyOf` has existed since Java 10; similarly there are `Set.copyOf` and `Map.copyOf`. The result is unmodifiable and does not reflect subsequent structural changes of the source collection.

| Criterion | Unmodifiable view | Defensive copy + unmodifiable wrapper | `copyOf` |
| --- | --- | --- | --- |
| Prevents modification through result | Yes | Yes | Yes |
| Reflects source structural changes | Yes | No | No |
| Creates structural copy | No | Yes | Yes by contract |
| Allows `null` elements/values | Depends on backing collection | Depends on copy collection and wrapper | No |
| Available since | Java 2 Collections Framework | Java 2 Collections Framework | Java 10 |

**Choose based on API contract**, not solely syntax brevity. If you need a view that stays up to date, use an unmodifiable view; if you need an unmodifiable snapshot, use a defensive copy or `copyOf`.

## 8. Limitations of snapshots and `copyOf`

`List.copyOf`, `Set.copyOf`, `Map.copyOf` do not mean every inner object is deep-copied. In addition, they reject `null`:

```java
import java.util.ArrayList;
import java.util.List;

public class CopyOfDemo {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>();
        source.add("A");

        List<String> snapshot = List.copyOf(source);
        source.add("B");

        System.out.println(snapshot); // [A]
        System.out.println(source);   // [A, B]

        // List.copyOf(List.of("A", null));
        // Ném NullPointerException vì copyOf không chấp nhận null.
    }
}
```

Points to remember:

- `List.copyOf` creates an unmodifiable result that does not reflect subsequent structural changes of the source.
- If the source is already an appropriate unmodifiable collection, the implementation may reuse the result instead of making a new copy; **do not rely on object identity** or assume an allocation always happens.
- `Set.copyOf` creates an unmodifiable set; if the input has duplicates, the result is still a set so only one occurrence remains.
- `Map.copyOf` does not accept `null` keys or values.
- Mutable elements can still have their contents altered via external aliases.

If business logic allows `null`, you cannot mechanically replace every `Collections.unmodifiable... ` with `copyOf`. Clarify the data contract first and then choose the appropriate copying approach.

## 9. Wrappers do not automatically ensure thread safety

An unmodifiable view only prevents modification operations through the view itself; it **does not synchronize** the backing collection. If one thread reads the view while another modifies the source, the program can still encounter race conditions, inconsistent data, or `ConcurrentModificationException` depending on the collection and access pattern.

```java
List<String> source = new ArrayList<>();
List<String> view = Collections.unmodifiableList(source);

// Luồng A đọc view
// Luồng B thêm/xóa qua source
// Việc đọc và sửa không tự động được đồng bộ chỉ vì view là unmodifiable.
```

If a data structure must be shared across multiple threads, design a synchronization mechanism or use an appropriate concurrent data structure. A snapshot created safely after the source stabilizes can give readers their own data to observe, yet the snapshot creation itself also needs synchronization if the source is being modified concurrently.

### 9.1. Combining with a synchronized wrapper does not fix old aliases

`Collections.synchronizedList(source)` provides a synchronized wrapper for operations through the wrapper. However, if `source` is still retained and used directly, operations via that alias bypass the wrapper's lock.

```java
List<String> source = new ArrayList<>();
List<String> synchronizedView = Collections.synchronizedList(source);

synchronizedView.add("A"); // Đi qua wrapper đồng bộ
source.add("B");           // Bỏ qua cơ chế khóa của wrapper
```

If all threads access through the same synchronized wrapper, operations are synchronized by the wrapper per contract. When iterating, Java documentation requires **manually synchronizing on the wrapper**:

```java
synchronized (synchronizedView) {
    for (String item : synchronizedView) {
        System.out.println(item);
    }
}
```

Common lesson for both unmodifiable and synchronized wrappers: **a wrapper only controls access paths going through it**. Direct references to the backing object can defeat the guarantees intended by the API designer.

## 10. Complete example: encapsulating a collection in an API

A class managing a list of members can retain ownership of the collection and only provide controlled operations:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class Team {
    private final List<String> members = new ArrayList<>();

    public void addMember(String name) {
        members.add(Objects.requireNonNull(name, "name"));
    }

    public boolean removeMember(String name) {
        return members.remove(name);
    }

    // View cập nhật theo trạng thái hiện tại, nhưng không cho caller sửa.
    public List<String> membersView() {
        return java.util.Collections.unmodifiableList(members);
    }

    // Snapshot độc lập về cấu trúc tại thời điểm gọi.
    public List<String> membersSnapshot() {
        return List.copyOf(members);
    }

    public static void main(String[] args) {
        Team team = new Team();
        team.addMember("An");
        team.addMember("Binh");

        List<String> view = team.membersView();
        List<String> snapshot = team.membersSnapshot();

        team.addMember("Chi");

        System.out.println(view);     // [An, Binh, Chi]
        System.out.println(snapshot); // [An, Binh]

        // view.add("Dung"); // UnsupportedOperationException
        // snapshot.add("Dung"); // UnsupportedOperationException
    }
}
```

The `Team` class does not return `members` directly, so callers have no mutable alias to modify the internal list. `membersView()` allows observing new updates; `membersSnapshot()` provides the structural state at the time of the call.

If using `List.copyOf` in the example, the project must run Java 10 or newer. When Java 8 compatibility is needed, you can write:

```java
public List<String> membersSnapshot() {
    return java.util.Collections.unmodifiableList(
            new ArrayList<>(members)
    );
}
```

This pattern creates a defensive copy before wrapping. If multiple threads can call `addMember` and `membersSnapshot` concurrently, add synchronization or choose an appropriate structure; returning a snapshot does not automatically make the copy operation safe while the source is mutating.

## 11. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Thinking `unmodifiableList(source)` creates a copy | Changes from source still appear in view | Copy before wrapping if a snapshot is needed |
| Returning a read-only view while exposing another mutable alias | Callers can modify backing data through the alias | Keep collection ownership inside the class |
| Thinking inner elements are also immutable | Mutable objects can still change state | Use immutable elements or deep copy per model |
| Using `copyOf` when source contains `null` | `NullPointerException` | Clarify null contract; choose appropriate defensive copy if needed |
| Thinking an unmodifiable view is thread-safe | Race conditions still happen when source is modified concurrently | Synchronize or use concurrent structures |
| Using a synchronized wrapper yet modifying via original collection | Original operations bypass the wrapper's lock | Only expose and use the same wrapper |
| Assuming a snapshot protects element objects | Only collection structure is isolated, objects remain shared | Use immutable objects or element copies |
| Holding a `subList` view long-term when source structure changes | View can become invalid or error on access | Create a snapshot when a stable data range is needed |
| Catching `UnsupportedOperationException` to guess whether a collection is mutable | Cannot reliably determine contract and may mask bugs | Design public APIs to clearly state collection kind and modification rights |

## 12. Practice exercises

**Exercise 1 — Observing a backed view.** Create an `ArrayList<String>`, wrap it with `Collections.unmodifiableList`, then add an element via the original list. Note why the view sees the new element even though `add` cannot be called on it.

**Exercise 2 — Creating a snapshot.** Create three results from the same source: a read-only view, `Collections.unmodifiableList(new ArrayList<>(source))`, and `List.copyOf(source)`. Modify the source afterward and compare the contents of each result.

**Exercise 3 — Trying with Map.** Wrap a `HashMap` with `Collections.unmodifiableMap`. Try `put`, `entry.setValue`, then modify the original map. Explain which paths are blocked and which path still changes the view.

**Exercise 4 — Mutable elements.** Create a `List<User>`, wrap it with an unmodifiable view, then change a `User`'s name field through a separate reference. Why does the list not change size yet its displayed content changes?

**Exercise 5 — API design.** Write a `Configuration` class owning a `Map<String, String>`. Provide one method returning a read-only view and one method returning a snapshot. Clearly decide when callers need to see updates and when they need a stable state.

## 13. Key takeaways

- `Collections.unmodifiable...` creates a **read-only view**, does not copy by default, and does not make the backing collection immutable.
- If a mutable alias to the backing collection remains, changes through that alias still succeed and are reflected in the unmodifiable view.
- For a structural snapshot, create a **defensive copy then wrap**, or use `List.copyOf`, `Set.copyOf`, `Map.copyOf` on Java 10+.
- A snapshot via `copyOf` is still a **shallow copy**: mutable element objects can change through other references; `copyOf` APIs also reject `null`.
- Modification paths through the wrapper, iterators, and Map views are blocked; that does not protect original references or objects stored inside.
- Unmodifiable wrappers are not automatically thread-safe. Protecting data requires controlling ownership, aliases, element mutability, and synchronization in accordance with the API contract.
