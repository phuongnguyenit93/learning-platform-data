# Do Not Access the Backing Map Directly After Creating a `Set`

## Objectives

After this lesson, you will be able to:

- Explain why `Collections.newSetFromMap(Map<E, Boolean>)` can create a `Set` from a `Map` and why the `Map` must be empty.
- Maintain proper data ownership: after creating the `Set`, perform additions, removals, and membership checks through the `Set`; do not continue using the `Map` reference as a backing store.
- Distinguish `Collections.newSetFromMap(...)` from `Map.keySet()`, and know when to use `HashSet`, `LinkedHashSet`, or `ConcurrentHashMap.newKeySet()`.
- Identify common pitfalls regarding `Boolean` values, concurrency, and element lifecycle when using `WeakHashMap`.

## 1. What Is a Backing Map?

`Set<E>` represents a collection of non-duplicate elements. One way to implement a set is to place each element in the **key** of a `Map<E, Boolean>`; the `Boolean` value is solely auxiliary data for the implementation. In that setup:

| Operation via `Set` | Meaning in the backing map |
| --- | --- |
| `set.add(e)` | Write key `e` into the map; return `true` when `e` is newly present under the set's semantics |
| `set.contains(e)` | Check whether the map has key `e` |
| `set.remove(e)` | Remove key `e` from the map |
| `set.size()` / `set.clear()` | Reflect the key count / clear mappings in the map |

The JDK provides the method:

```java
public static <E> Set<E> newSetFromMap(Map<E, Boolean> map)
```

This API **is still supported in modern Java**, used when you need the characteristics of a `Map` implementation without a matching `Set` implementation. For example, `WeakHashMap` has weak-reference keys; through it, you can create a `Set` with weak-reference behavior.

Crucially, the returned `Set` **is backed by the passed-in map itself**, not an independent copy. Ordering, concurrency capabilities, and performance depend on that map type.

## 2. Two Mandatory Constraints to Understand

Under the contract of `Collections.newSetFromMap(...)`:

1. **The map must be empty at the time the factory is called.** If the map already has elements, the method throws `IllegalArgumentException`.
2. **After the factory returns, do not access the backing map directly anymore.** Constructing the map inline in the call and retaining no reference to it is the simplest way to follow the rule.

Correct style:

```java
Set<Object> weakSet = Collections.newSetFromMap(
        new WeakHashMap<Object, Boolean>());
```

Here, external code only holds the `weakSet` reference. All business operations use `weakSet.add(...)`, `weakSet.remove(...)`, `weakSet.contains(...)`, `weakSet.clear()`, and so on.

Style prone to violating the contract:

```java
Map<String, Boolean> backing = new HashMap<>();
Set<String> names = Collections.newSetFromMap(backing);

names.add("An");
backing.put("Bình", null); // WRONG: continuing to mutate the backing map directly
backing.clear();           // WRONG: bypassing the Set API
```

The snippet above **only illustrates improper usage, not a pattern to run or reuse**. `HashMap` permits `null` values, whereas the factory manages auxiliary values in its own way. Manually writing `null`, `Boolean.FALSE`, removing keys, or mutating the map through another path can break the set's internal assumptions, making operation outcomes (especially the return values of `add`/`remove`) unreliable. Even when a direct change *appears* reflected in the `Set`, that is not usage permitted or encouraged by the factory contract.

Similarly, this snippet fails immediately at initialization:

```java
Map<String, Boolean> prefilled = new HashMap<>();
prefilled.put("An", Boolean.TRUE);
Set<String> invalid = Collections.newSetFromMap(prefilled);
// IllegalArgumentException: map is not empty
```

## 3. Why Must You Not Use Both References?

**A data structure needs a consistent owning interface for operations.** With `newSetFromMap`, that interface is `Set`.

- **Preserve semantics:** `Set` treats keys as elements; `Map` lets callers manipulate auxiliary values, where `HashMap` even accepts `null`. Mixing both interfaces easily invalidates assumptions about `add`, `remove`, and presence.
- **Prevent out-of-band mutations:** Other code holding the map can call `put`, `remove`, or `clear` without going through the API the `Set`'s owner expects. When bugs occur, it becomes very hard to trace where the mutation actually came from.
- **Maintain map characteristics:** Maps have ordering, weak keys, or concurrent access behavior in specific ways. Improper access can break logic relying on those traits; the factory does not automatically add synchronization or lifecycle control.
- **Reduce iteration risks:** Mutating the map while iterating the set can yield undefined results or errors depending on map structure and context; one successful run must not be treated as a concurrency guarantee.

Practical rule: **create empty map → pass straight to factory → pass and use only the `Set` afterward**. Do not store the backing map in a field, do not return both the map and set, and do not pass the map to another component for updates.

## 4. Complete, Runnable Java Example

The example uses `WeakHashMap` when you *genuinely* want elements not to be kept alive solely by the set. The `token` variable still holds a strong reference so the output in the example is deterministic; the example does not depend on when the garbage collector runs. The final part uses the concise modern way to create a concurrently updated set.

File **`BackingMapSetDemo.java`**:

```java
import java.util.Collections;
import java.util.Set;
import java.util.WeakHashMap;
import java.util.concurrent.ConcurrentHashMap;

public class BackingMapSetDemo {
    public static void main(String[] args) {
        Object token = new Object();

        Set<Object> observed = Collections.newSetFromMap(
                new WeakHashMap<Object, Boolean>());

        System.out.println(observed.add(token));
        System.out.println(observed.contains(token));
        System.out.println(observed.add(token));
        System.out.println(observed.remove(token));
        System.out.println(observed.isEmpty());

        Set<String> runningTasks = ConcurrentHashMap.newKeySet();
        runningTasks.add("task-01");
        System.out.println(runningTasks.contains("task-01"));
    }
}
```

Compile and run on **JDK 17+**:

```bash
javac BackingMapSetDemo.java
java BackingMapSetDemo
```

Standard output:

```text
true
true
false
true
true
true
```

Interpretation: the first add succeeds, the membership check returns `true`, the duplicate add returns `false`, removal returns `true`, the set is now empty, and `runningTasks` holds the task ID. Not a single line in the program needs to access the backing map after creating the set.

**Specific note on `WeakHashMap`:** When a key has no remaining external strong references, the garbage collector *may* reclaim it and the corresponding entry disappears from the set; do not rely on when that event happens. `WeakHashMap` does not inherently guarantee thread safety. Choose weak-reference behavior only if the problem truly calls for it; do not use it as a durable storage set.

## 5. Do Not Confuse with `map.keySet()`

Both APIs produce a `Set` associated with a `Map`, but they serve different purposes:

| API | Purpose | Can add via `Set.add`? | Can the source map be used directly? |
| --- | --- | --- | --- |
| `Collections.newSetFromMap(emptyMap)` | Construct a new set using an empty map and **transfer usage ownership to the set** | Yes, if the backing map supports `put` | **Should not** after creation; this is an API documentation constraint |
| `map.keySet()` | Obtain a **live view** of keys in an active map | For standard `Map` views: **no** (`UnsupportedOperationException`) | **Yes**, if you intentionally work with the map and understand the view reflects changes |

Example of an intentional live view (a different purpose from the factory):

```java
Map<String, Integer> scores = new HashMap<>();
scores.put("An", 10);
Set<String> keys = scores.keySet();

keys.remove("An");              // Also removes the "An" mapping from scores
System.out.println(scores.isEmpty()); // true
// keys.add("Bình");            // Adding keys via standard view is unsupported
```

In this case, `scores` is the primary data; `keys` is merely a view of the keys. Calling `scores.put(...)` and then reading `keys` is intentional behavior of `Map.keySet()`. However, do not mutate the map while iterating the view without appropriate guarantees from the map implementation used. If you want an **independent copy**, use `new HashSet<>(scores.keySet())`; subsequent updates to the map do not automatically alter the copy.

**Do not mechanically apply** the rule “do not touch the backing map” to every `Map.keySet()`. This lesson's rule targets `Collections.newSetFromMap(...)` specifically and designing clear ownership.

## 6. Choosing the Right Way to Create a `Set` Today

| Requirement | Usually recommended solution | Reason |
| --- | --- | --- |
| General set, no iteration order required | `new HashSet<>()` | Clear intent, no need to create or manage a map |
| Maintain insertion order | `new LinkedHashSet<>()` | Dedicated set implementation available |
| Iterate in sorted order | `new TreeSet<>()` | Sorted set implementation available |
| Multiple threads adding/removing elements | `ConcurrentHashMap.<E>newKeySet()` | Concurrent set without exposing an intermediate map |
| Only want a set holding keys via weak references | `Collections.newSetFromMap(new WeakHashMap<E, Boolean>())` | Case with specific map behavior not directly offered by standard sets |
| Already have a business map and want to view/remove via keys | `map.keySet()` | Live view linked to the map; operation limits must be understood |
| Need a key set independent of the map | `new HashSet<>(map.keySet())` | Copies keys at creation time, independent of later map changes |

With `ConcurrentHashMap.newKeySet()`, individual element additions/removals are safe across multiple threads under the concurrent structure's contract, though that **does not** turn a sequence of multiple operations into an atomic transaction. Do not infer a fixed iteration order. `null` support also depends on each set/map type; for instance, `ConcurrentHashMap` rejects `null` keys.

With `Collections.newSetFromMap(...)`, thread-safety characteristics **come from the backing map**, not from anything added by the factory itself. Avoid choosing an ordinary map and assuming a set created from it is naturally thread-safe.

## 7. Workflow for Applying in Production Code

1. **Identify the requirement.** If `HashSet`, `LinkedHashSet`, `TreeSet`, or `ConcurrentHashMap.newKeySet()` already satisfies it, prefer that direct approach.
2. **Use the factory only for a specific map trait.** Pick an empty `Map<E, Boolean>` with the exact trait needed.
3. **Hand over in a single expression.** For example, `Collections.newSetFromMap(new WeakHashMap<E, Boolean>())`; do not create a long-lived `backing` variable elsewhere.
4. **Encapsulate the API.** Other components see only `Set<E>`. Calls to `add`, `remove`, `contains`, `clear` go through the set.
5. **Verify non-default traits.** Evaluate concurrency, ordering, `null` acceptance, and weak references against the actual map's documentation.
6. **When both a map and a key view are genuinely needed**, design around `Map<K,V>` and use `map.keySet()` knowingly as a view; do not force `newSetFromMap`.

## 8. Common Mistakes to Self-Check

- **Passing a populated map:** the factory immediately throws `IllegalArgumentException`; it does not “convert an existing map” into a set.
- **Keeping the backing map variable for further edits:** violates API guidance even when the code compiles; also avoid accessing it through another alias.
- **Confusing `Boolean` values with elements:** the set elements are the **keys**; map values are not business data for the application to manually write `true`/`false`/`null`.
- **Confusing the `keySet` view with a factory-created set:** standard `map.keySet()` does not support `add`, whereas a set from `newSetFromMap` can add if the map supports `put`.
- **Using `WeakHashMap` for data that must reliably persist:** keys can disappear when no strong references remain; there is no exact reclamation schedule.
- **Assuming a factory-created set is thread-safe:** evaluate the actual map type; for a general concurrent set, use `ConcurrentHashMap.newKeySet()`.

## 9. Comprehension Self-Check

**Scenario A:** Need a set of task IDs updated from multiple threads; no associated values needed. **Choice:** `ConcurrentHashMap.newKeySet()` and interact solely through the `Set`.

**Scenario B:** You have `Map<String, Integer> scores` and want to remove a person via a list of names so the score map also updates. **Choice:** `scores.keySet().remove(name)` is valid because it is a live view of an existing map, not a factory-created set.

**Scenario C:** You want a set with weak-key semantics and write:

```java
Map<Object, Boolean> m = new WeakHashMap<>();
Set<Object> s = Collections.newSetFromMap(m);
m.put(new Object(), Boolean.TRUE);
```

**Evaluation:** The last line accesses the backing map directly after creating the set, violating API guidance. Write `Set<Object> s = Collections.newSetFromMap(new WeakHashMap<Object, Boolean>());` and only call `s.add(...)`, while understanding that the element may be lost once no external strong references remain.

## Reference Documentation

- [`Collections.newSetFromMap` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html#newSetFromMap(java.util.Map))
- [`Map.keySet` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html#keySet())
- [`ConcurrentHashMap.newKeySet` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html#newKeySet())
- [`WeakHashMap` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/WeakHashMap.html)

**Takeaway:** With `Collections.newSetFromMap`, **pass in an empty map and retain/operate only on the returned set**. With `map.keySet()`, recognize it clearly as a live view of the original map and use it under its distinct contract.
