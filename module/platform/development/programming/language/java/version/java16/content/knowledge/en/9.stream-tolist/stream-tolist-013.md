# Do Not Rely on Identity or Use the Resulting List as a Synchronization Lock

`Stream.toList()` returns an *unmodifiable List*. The Javadoc also explicitly notes that the resulting list may be *value-based*: the program must not assume each call creates an object with a distinct or stable identity. Therefore, avoid comparing two results with `==`, using `System.identityHashCode()` as an identifier, or using the list itself as a monitor for `synchronized`.

When you need to compare contents, use `equals()`. When you need to synchronize access to shared state, create a dedicated lock object owned by the application. If you use a list as a key in a `HashMap`, rely on `equals()`/`hashCode()` and ensure the contents participating in the hash calculation do not change while the list is in the map.

## 1. What does value-based mean in the case of `Stream.toList()`?

The contract of `Stream.toList()` specifies an unmodifiable `List<T>` return type. The Javadoc allows the implementation to return a value-based list and instructs callers not to make assumptions about the identity of the resulting object.

This means the program should treat the result as a value used according to its contents. The API does not guarantee object identity across calls; source code should not depend on whether two variables share the same reference.

```java
import java.util.List;
import java.util.stream.Stream;

List<String> first = Stream.of("An", "Bình").toList();
List<String> second = Stream.of("An", "Bình").toList();

// Do not rely on the result of this comparison:
boolean sameReference = first == second;

// Compare contents per the List contract:
boolean sameContents = first.equals(second);

System.out.println(sameContents); // true
```

`List.equals()` compares elements in order. If two lists have the same number of elements and each corresponding pair of elements is equal according to `equals()`, the two lists are considered equal.

Null checks such as `result == null` remain ordinary null checks. What to avoid is using `==` to decide whether two result objects are the same instance.

## 2. Avoid using `==` to compare two result lists

`==` on two reference variables checks whether they point to the same object. It does not compare list contents.

```java
import java.util.List;

List<String> namesA = List.of("Java", "Stream").stream().toList();
List<String> namesB = List.of("Java", "Stream").stream().toList();

if (namesA.equals(namesB)) {
    System.out.println("Both lists have the same contents");
}
```

If the goal is checking contents, `equals()` expresses that exact intent and does not depend on object identity. Do not write cache logic, duplicate checks, or business decisions based on `first == second` with lists returned from `toList()`.

If the application genuinely needs to identify a specific data generation event, create a separate identifier—such as a `UUID`—or an application-managed token object. Do not use the value-based list itself as a version identifier or creation identifier.

## 3. Distinguishing `hashCode()` from `System.identityHashCode()`

The two methods serve different purposes:

| API | Meaning | When to use |
| --- | --- | --- |
| `list.hashCode()` | Hash per the `List` contract, consistent with `equals()` | Value-based data structures such as `HashMap` and `HashSet`. |
| `System.identityHashCode(list)` | Hash based on object identity, independent of `hashCode()` overrides | Do not use as a stable identifier for `Stream.toList()` results. |

For example, `hashCode()` can be used to verify consistency with `equals()`:

```java
import java.util.List;

List<String> first = List.of("An", "Bình").stream().toList();
List<String> second = List.of("An", "Bình").stream().toList();

System.out.println(first.equals(second));
System.out.println(first.hashCode() == second.hashCode());
```

If two lists are equal according to `equals()`, they must have the same `hashCode()`. The converse is not guaranteed: two lists with the same hash can still have different contents.

Do not use `System.identityHashCode()` to build cache keys, business IDs, or to determine whether a list is a stale version. This value is not a unique ID and does not replace an application-managed identifier.

## 4. Can the list be used as a `HashMap` key?

A list can be used as a key in value-based structures like `HashMap`, because `HashMap` uses `equals()` and `hashCode()`, not key identity. The condition is that the contents affecting `equals()`/`hashCode()` must remain stable for as long as the list is used as a key.

Example with immutable `String` elements:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

List<String> key = List.of("An", "Bình").stream().toList();

Map<List<String>, String> labels = new HashMap<>();
labels.put(key, "Group A");

String label = labels.get(List.of("An", "Bình"));
System.out.println(label); // Group A
```

The lookup succeeds because the query list equals the key list per `List.equals()` and has the same `hashCode()`. The two variables do not need to reference the same object.

However, an unmodifiable list only prevents structural changes. If an element is a mutable object and its `equals()`/`hashCode()` depend on mutable state, the list's hash can also change. In that case, the map may fail to find the key in its original bucket.

Example of a situation to avoid:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

class MutableKey {
    private String name;

    MutableKey(String name) { this.name = name; }
    void setName(String name) { this.name = name; }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey that && name.equals(that.name);
    }

    @Override
    public int hashCode() { return name.hashCode(); }
}

class MutableListKeyExample {
    public static void main(String[] args) {
        List<MutableKey> source = List.of(new MutableKey("An"));
        List<MutableKey> key = source.stream().toList();
        Map<List<MutableKey>, String> map = new HashMap<>();

        map.put(key, "Value");
        key.get(0).setName("New name");

        // The key's hash has changed; the map may fail to find the entry again.
        System.out.println(map.get(key));
    }
}
```

If you need to use a list as a key, prefer immutable elements or create a key snapshot containing only immutable values. Do not confuse list unmodifiability with deep immutability of all elements.

## 5. Do not use the resulting list as a monitor for `synchronized`

Do not write:

```java
import java.util.List;

List<String> source = List.of("An", "Bình");
List<String> result = source.stream().toList();

synchronized (result) {
    // Synchronizing on the identity of a value-based list
}
```

The Javadoc warns that identity-sensitive operations, including synchronization, are unreliable on value-based objects and should be avoided. Furthermore, synchronizing on an unmodifiable list does not automatically make mutable element objects thread-safe.

The major issue with using a data object as a monitor is that every participant must lock on the exact same object. If the implementation is permitted to alter identity or reuse instances, synchronization code based on result identity lacks a stable contract.

Create a dedicated lock object:

```java
import java.util.List;

class NameRegistry {
    private final Object stateLock = new Object();
    private List<String> snapshot = List.of();

    void replace(List<String> source) {
        List<String> next = source.stream().toList();

        synchronized (stateLock) {
            snapshot = next;
        }
    }

    List<String> snapshot() {
        synchronized (stateLock) {
            return snapshot;
        }
    }
}
```

`stateLock` is a private object owned by `NameRegistry` with a stable identity throughout the instance's lifetime. Every read or replacement of the `snapshot` field uses the same lock. The returned list is unmodifiable; in this example, the elements are immutable `String` instances, so callers can read the snapshot after the method returns without locking on the list itself.

## 6. When locking is needed, manage the lifecycle and scope of the lock

A lock should have clear ownership scope and must not be exposed externally to unrelated code. Typically, use a `private final Object` field inside the class managing state:

```java
class Inventory {
    private final Object lock = new Object();
    private int quantity;

    void add(int amount) {
        synchronized (lock) {
            quantity += amount;
        }
    }

    int quantity() {
        synchronized (lock) {
            return quantity;
        }
    }
}
```

In this example, `lock` protects the `quantity` state. Do not use a collection returned from an API as a monitor. If a class has multiple independent state groups, separate locks can be used per group when that reduces contention while maintaining data consistency.

Do not create `new Object()` directly inside each `synchronized` statement; threads that need to coordinate must synchronize on the same lock instance. Also do not return the lock outside the class, because callers could accidentally or intentionally alter internal synchronization behavior.

## 7. Do not use `IdentityHashMap` or identity-based caches for this result

`IdentityHashMap` intentionally compares keys using `==` instead of `equals()`. This structure fits certain problems requiring true object identity, such as traversing an object graph by reference. However, lists from `Stream.toList()` do not provide identity guarantees for use as keys in that manner.

If the goal is caching by list contents, use a regular `HashMap` with keys that have stable `equals()`/`hashCode()`. If the goal is identifying a creation instance, use a separate ID. Choose data structures based on required semantics, not incidental identity of a collection object.

## 8. Key takeaways

- The result of `Stream.toList()` may be value-based; do not assume instance identity.
- Use `equals()` to compare list contents, not `==` between two results.
- `List`'s `hashCode()` fits value-based structures; `System.identityHashCode()` is not a business ID.
- A `List` can be used as a `HashMap` key if values participating in `equals()`/`hashCode()` are stable.
- Unmodifiable only protects list structure; mutable objects inside can still change `equals()`/`hashCode()` results.
- Do not use the resulting list as a monitor for `synchronized` or as a key in `IdentityHashMap`.
- Create a dedicated lock with `private final Object` and ensure all threads use the same lock to protect shared state.

Treat the list from `Stream.toList()` as a value to be read and compared by content. If identification or synchronization is needed, build a separate mechanism whose identity and lifecycle are controlled by the application. This avoids relying on identity guarantees the Java API does not make.

## References

- [Stream.toList() – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Stream.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList())
- [List.equals() and List.hashCode() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html)
- [Object identity and synchronization – Java Language Specification, §17](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html)
- [IdentityHashMap – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/IdentityHashMap.html)
