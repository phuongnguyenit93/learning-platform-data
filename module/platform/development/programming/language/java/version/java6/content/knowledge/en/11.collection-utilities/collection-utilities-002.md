# The Precondition That the Initial Map Must Be Empty When Using Collections.newSetFromMap

## 1. An Empty Map Is a Precondition at Set Creation Time

`Collections.newSetFromMap(map)` creates a `Set` using the passed-in map as its backing storage (backing map).

Crucial condition: **the map must contain no key–value pairs at the time the method is called**. If the map already has even a single mapping, the method throws `IllegalArgumentException`.

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Set;

// Illustrative snippet.
Set<String> names = Collections.newSetFromMap(
        new HashMap<String, Boolean>());
```

After creation succeeds, elements can be added via `names.add(...)`. The backing map having data at that point is normal. The “initially empty” requirement does not mean the set must always remain empty.

This rule is the current API contract, not a quirk specific to one implementation version. See [Collections.newSetFromMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#newSetFromMap(java.util.Map)). The method has existed since Java 6 and remains usable in modern Java; the examples in this article run on Java 17 or later.

## 2. How Are the Set and Backing Map Related?

A set represents whether elements belong to the collection. A map represents mappings from keys to values. For a set created from a map, set elements are represented by the map's keys:

```text
application-side set      internal map storage
       "An"       ─────→       key "An"
       "Binh"     ─────→       key "Binh"
```

The parameter has type `Map<E, Boolean>`: the key type is also the set element type, while the Boolean value serves the adapter's internal representation. The application interacts through the set interface, not by using the Boolean value as a separate business status.

Signature:

```java
public static <E> Set<E> newSetFromMap(Map<E, Boolean> map)
```

This is an API signature for reference, not a method to redeclare.

The emptiness condition ensures starting with dedicated storage for the set, free of pre-existing map data from another purpose. Treat this as an API usage rule; do not infer that you can bypass it merely because the existing keys “look usable as set elements.”

### Boolean.TRUE Creates No Exception to the Rule

None of the following maps are empty:

```text
{"An" → true}
{"An" → false}
{"An" → null}   if the map type permits null values
```

All three fail the initialization precondition. Empty means zero mappings, not “all values are false,” “all values are true,” or “all values are null.”

Even existing data that already uses `Boolean.TRUE` does not turn the method into an API for wrapping a map that already holds data.

## 3. Concepts Not to Confuse with Empty

| Condition | Satisfies the empty-map precondition? |
| --- | --- |
| Newly created `new HashMap<>()`, nothing added yet | Yes |
| Newly created `new HashMap<>(64)`, nothing added yet | Yes; initial capacity is not the number of elements |
| A map that previously held data but has now been completely cleared | Yes at call time, if it truly has no mappings left |
| A map with one key mapped to false | No |
| A map with one key mapped to null | No |
| Map is null | Not an empty map; throws `NullPointerException` |

The condition checks current state, not map history. Even so, the easiest approach to manage is usually creating a fresh map inline at the call site rather than reusing a map previously shared by multiple components.

Do not clear data from a map currently in use just to force the condition to pass. `clear()` discards all mappings; it is not an operation for safely converting map data into a set.

## 4. Complete Program: Valid Condition and Rejected Cases

Save the file **`EmptyBackingMapDemo.java`**:

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

public class EmptyBackingMapDemo {
    private static void rejectNonEmpty(
            String label, Boolean existingValue) {
        Map<String, Boolean> map = new HashMap<>();
        map.put("existing", existingValue);

        try {
            Collections.newSetFromMap(map);
            throw new AssertionError("Non-empty map was accepted");
        } catch (IllegalArgumentException e) {
            System.out.println(label + ": rejected");
        }
    }

    public static void main(String[] args) {
        Set<String> names = Collections.newSetFromMap(
                new HashMap<String, Boolean>(64));

        System.out.println("initially empty: " + names.isEmpty());
        System.out.println("first add: " + names.add("An"));
        System.out.println("duplicate add: " + names.add("An"));
        System.out.println("size after add: " + names.size());
        System.out.println("remove: " + names.remove("An"));
        System.out.println("empty after remove: " + names.isEmpty());

        rejectNonEmpty("true value", Boolean.TRUE);
        rejectNonEmpty("false value", Boolean.FALSE);
        rejectNonEmpty("null value", null);

        try {
            Collections.<String>newSetFromMap(null);
            throw new AssertionError("Null map was accepted");
        } catch (NullPointerException e) {
            System.out.println("null map: rejected");
        }

        Set<String> readOnlyBacked = Collections.newSetFromMap(
                Map.<String, Boolean>of());
        try {
            readOnlyBacked.add("An");
            throw new AssertionError("Unmodifiable map accepted add");
        } catch (UnsupportedOperationException e) {
            System.out.println("empty but unmodifiable: cannot add");
        }
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac EmptyBackingMapDemo.java
java EmptyBackingMapDemo
```

Stdout:

```text
initially empty: true
first add: true
duplicate add: false
size after add: 1
remove: true
empty after remove: true
true value: rejected
false value: rejected
null value: rejected
null map: rejected
empty but unmodifiable: cannot add
```

### What the Example Demonstrates

A new map with an initial capacity of 64 still has zero elements, so it is valid. After creation, all modifications go through the set.

The first `add("An")` succeeds; the second does not increase the element count. The set becoming non-empty after the first addition does not violate the precondition checked at initialization.

All three maps in `rejectNonEmpty` are rejected regardless of their Boolean value. The program does not reuse them as the backing map of any successfully created set.

The final section illustrates another limitation: **being empty is not enough to guarantee all set mutation operations are supported**. `Map.of()` creates an unmodifiable map, so a set backed by it cannot add elements. This is a mutability issue, distinct from the emptiness condition. See [Map.of characteristics](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html#of()).

## 5. After Creation Succeeds, Do Not Continue Using the Map Directly

The contract of `newSetFromMap` also requires avoiding direct access to the map after the method returns. The clearest usage pattern is:

```java
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

// Illustrative member method.
static <E> Set<E> newIdentitySet() {
    return Collections.newSetFromMap(
            new IdentityHashMap<E, Boolean>());
}
```

Here the map:

1. Is created fresh in an empty state.
2. Is passed immediately into the set-creation method.
3. Leaves no map reference for the rest of the application.
4. Is used exclusively through the returned set.

Then populate data:

```java
// Illustrative snippet; initialElements is the source dataset.
Set<String> names = newIdentitySet();
names.addAll(initialElements);
```

Do not do “create the set first, then load data using `map.putAll`.” Likewise, do not keep both the set and the map as two business interfaces to read and write back and forth at will.

This is not only a multithreading issue. Even a single-threaded program must respect the storage ownership handed over to the set. There is no exception in the contract for accessing the map directly just because the application runs on a single thread.

### Checking isEmpty Beforehand Does Not Solve Ownership

Checking `map.isEmpty()` yourself before calling the method does not replace creating and handing over the map properly. If the map is shared, another component could add data between the check and set creation, or continue using it afterward.

A concurrent map also does not make that sequence an atomic initialization operation. Finish constructing the set before sharing the set; do not expose the backing map externally.

## 6. Why Use a Map with Special Behavior?

If you only need an ordinary hash-based set, using `HashSet` is usually more direct than creating a `HashMap` yourself and calling `newSetFromMap`.

This utility is useful when you want a set with the characteristics of a specific map type, such as a set distinguishing objects by identity with `IdentityHashMap`.

`IdentityHashMap` compares keys using `==`, so two distinct objects remain two distinct elements even if `equals` returns true. This is specialized semantics, used only when the problem truly requires identifying individual object instances; do not treat it as a regular `equals`-based set. See [IdentityHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IdentityHashMap.html).

The empty-map condition still holds for specialized map types. The right way to initialize with data is to create the set from a fresh empty map, then add elements **through the set**, under that set's semantics.

### Runnable Example: Populating Data After Creating an Identity Set

Save the file **`InitializeIdentitySetDemo.java`**:

```java
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Set;

public class InitializeIdentitySetDemo {
    public static void main(String[] args) {
        String first = new String("same");
        String second = new String("same");
        List<String> initial = List.of(first, second);

        Set<String> seen = Collections.newSetFromMap(
                new IdentityHashMap<String, Boolean>());
        seen.addAll(initial);

        System.out.println("equal contents: " + first.equals(second));
        System.out.println("same reference: " + (first == second));
        System.out.println("identity set size: " + seen.size());
        System.out.println("add same reference again: " + seen.add(first));
    }
}
```

Run:

```shell
javac InitializeIdentitySetDemo.java
java InitializeIdentitySetDemo
```

Stdout:

```text
equal contents: true
same reference: false
identity set size: 2
add same reference again: false
```

`new String` in the example is used intentionally to create two distinct objects for observing identity, not as a recommendation to create redundant strings in application code.

The key point is initialization order: empty map → create set → add data via set. Do not load `first` and `second` into the map and then call the set-creation method.

## 7. If You Already Have a Map Containing Data

First distinguish the real requirement:

| Requirement | Appropriate expression |
| --- | --- |
| Only want to view the existing keys and reflect map changes | `existing.keySet()` |
| Want an independent set container holding current keys under normal semantics | `new HashSet<>(existing.keySet())` |
| Want a set with a backing map's special semantics | Create a new empty backing map, create the set, then add data via the set |
| Only need a new ordinary set | `new HashSet<>()` |

`keySet()` is a view, not an independent set. Removing keys through the view can remove mappings from the corresponding map; the `Map.keySet()` interface does not support adding keys with `add` or `addAll` because there is no corresponding map value to insert. See [Map.keySet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html#keySet()).

If you create a `HashSet` from the keys, the new set uses `HashSet`'s `equals/hashCode` semantics. When the source has special key semantics like `IdentityHashMap`, switching to `HashSet` can collapse objects the source considered distinct. Choose the desired semantics first, rather than merely choosing a way to avoid exceptions.

Pattern for loading from an existing source:

```java
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

// Illustrative snippet; existing is the data source, not the backing map.
Set<Object> result = Collections.newSetFromMap(
        new IdentityHashMap<Object, Boolean>());
result.addAll(existing.keySet());
```

The new internal map serves only the set. `existing` remains a separate data source, is not `clear()`-ed, and is not handed over as the set's storage.

The copied set only separates the container: the key objects themselves are still references from the source. If they are mutable, you must understand the impact of mutating them on the chosen set semantics.

## 8. Relationship to Concurrent Sets

If the current goal is simply a hash-based concurrent set, modern Java has a direct way:

```java
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

// Illustrative snippet.
Set<String> visited = ConcurrentHashMap.newKeySet();
```

This avoids having the application manage a backing map reference itself. It does not require preloading data into a map and converting. When initial data is needed, add it via the set after creation.

`ConcurrentHashMap.newKeySet()` is a current API available since Java 8; see [newKeySet documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html#newKeySet()). This is an option depending on the use case and does not alter the precondition of `Collections.newSetFromMap` when you choose to use that method.

Do not infer that any empty map will create a thread-safe set across multiple threads. The characteristics of the backing storage still matter; obeying the emptiness precondition does not automatically add synchronization mechanisms.

## 9. Common Mistakes and Fixes Matching Intent

- **Populating the map first to make the set have elements immediately:** create the set first, then `addAll` via the set.
- **Assuming `true` values are valid:** any mapping makes the map non-empty; changing the value does not satisfy the condition.
- **Treating a `null` map as empty:** an actual map instance is required.
- **Using `Map.of()` because it is empty, then expecting adds to work:** choose a modifiable map if the set needs mutations.
- **Calling `clear()` on a map holding business data:** do not use data deletion as a conversion step; create new storage.
- **Keeping the map to inspect or update after creating the set:** publish only the set, not the backing map.
- **Using `HashSet` instead of an identity set without reviewing semantics:** this can accidentally merge objects with distinct identities.

## 10. Hands-on Practice

1. Can a `HashMap` with an initial capacity of 100 but zero keys added be used? Explain based on mapping count, not capacity configuration.
2. Does a map with a single key mapped to `Boolean.FALSE` satisfy the condition? Does changing it to `Boolean.TRUE` help?
3. Write a function that creates an identity set with initial data, ensuring no backing map reference is retained and data is loaded only through the set.
4. If you want the key set of an existing populated map to continue reflecting the map, compare `keySet()` with a new `HashSet` built from the keys.
5. Inspect a hypothetical design to find who still holds the map after handing it to `newSetFromMap`. Fix ownership rather than merely adding an `isEmpty()` check.

What must be ensured is the right order and ownership: create an empty map dedicated to the set, create the set, then perform data operations through the set.
