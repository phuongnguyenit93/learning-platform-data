# Decoupling the Result Structure from Source Map Changes with `Map.copyOf` (Java 10+)

## 1. Goal: A Map Snapshot That Does Not Change with the Source

When a class holds a `Map` that can be updated over time, we sometimes need to return a result **representing the mapping state at the time of the call** instead of an object that continues reflecting every `put`, `remove`, or `replace` on the source. Since Java 10, `Map.copyOf` directly supports this need.

```java
var source = new HashMap<String, Integer>();
source.put("apple", 10);
source.put("banana", 20);

var snapshot = Map.copyOf(source); // Map<String, Integer>
source.put("apple", 99);
source.remove("banana");

// snapshot still maps "apple" -> 10 and "banana" -> 20
```

The lines above are **illustrative code placed inside a method**; `import java.util.HashMap;` and `import java.util.Map;` are required.

**Core contract:** `Map.copyOf(source)` returns a `Map` whose **mappings cannot be modified** and that **does not reflect changes to the source Map after creation**. The retained content consists of key–value pairs at the `Map` structural level, not a deep copy of every object.

This is knowledge that **still applies in modern Java**. `Map.copyOf` is not a deprecated method, nor is it a way to create a live view.

## 2. Exact API Contract

Method signature:

```java
static <K, V> Map<K, V> copyOf(Map<? extends K, ? extends V> map)
```

This is an **API signature**, not a method you implement yourself in your program. With a `Map<String, Integer>` argument, the result can infer the type `Map<String, Integer>`:

```java
Map<String, Integer> source = new HashMap<>();
source.put("a", 1);

var snapshot = Map.copyOf(source); // static type Map<String, Integer>
```

Key clauses of `Map.copyOf`:

1. **Unmodifiable:** you cannot add, remove, or replace mappings in the result using `put`, `remove`, `clear`, `replace`, `compute`, etc. Mutator calls are unsupported and throw `UnsupportedOperationException`.
2. **No `null` allowed:** the map argument must not be `null`; keys and values in the source map must also not be `null`. Violations cause `NullPointerException` when calling `copyOf`.
3. **Independent of subsequent structural changes to the source:** when adding, removing, or replacing mapping values on the source, the created result does not reflect those operations.
4. **No guaranteed iteration order:** Maps created by the `Map.of`/`Map.ofEntries`/`Map.copyOf` factories have an unspecified iteration order. Do not rely on the order of `entrySet()`, `keySet()`, or `toString()` for stable output.
5. **No promise to return a new instance:** if the source is already a suitable unmodifiable Map, the implementation may reuse the instance; the result belongs to the **value-based** category. Do not rely on `==` or identity hash to verify semantics.
6. **Shallow copy:** `Map.copyOf` does not clone each key or each value. If a value or key is a mutable object, changing that object through another reference can still affect observable behavior.

Most importantly for this topic: **changing mappings in the source Map and changing the state of an object referenced inside the Map are two different issues**.

## 3. Comparison with a View and a New Modifiable Map

The three expressions below may initially contain the same key–value pairs, but their long-term guarantees differ:

```java
Map<String, String> source = new LinkedHashMap<>();
source.put("team", "A");
source.put("version", "1");

var liveView = Collections.unmodifiableMap(source);
var snapshot = Map.copyOf(source);
var editableCopy = new HashMap<>(source);
```

The snippet above requires imports from `java.util`.

| Criterion | `Map.copyOf(source)` | `Collections.unmodifiableMap(source)` | `new HashMap<>(source)` |
| --- | --- | --- | --- |
| Does the result allow `put`/`remove`? | No | Not through the view | Yes |
| When calling `source.put(...)` after creation | **Does not change snapshot mappings** | **Sees changes**, because the view tracks the source | Does not change copy's mappings |
| Can the result contain `null` keys/values? | **No** | Yes, if the backing map allows | Yes for `HashMap` |
| Creates an independent structural copy? | Yes by result contract; may reuse a suitable already-unmodifiable Map | No; view relies on the source | Yes, a new `HashMap` |
| Preserves source `LinkedHashMap` iteration order? | **No** | View reflects backing map order | `HashMap` does not guarantee order |
| Deep-copies mutable values/keys? | No | No | No |
| Guarantees new identity on every call? | No; value-based | Do not use view as a lock/identity design tool | `new` creates a new `HashMap` instance |

**When to choose which?**

- Need a **read-only result unaffected by later source changes** → `Map.copyOf`, if input contains no `null`.
- Need a **read-only view reflecting live source updates** → `Collections.unmodifiableMap(source)`, while clearly understanding coupling to the backing map.
- Need a **separate Map for adding/editing/removing** → `new HashMap<>(source)` or `new LinkedHashMap<>(source)` depending on ordering needs.

## 4. Demonstration with `put`, `remove`, and `replace` Operations

```java
var source = new LinkedHashMap<String, String>();
source.put("team", "A");
source.put("version", "1");

var snapshot = Map.copyOf(source);
var view = Collections.unmodifiableMap(source);

source.put("version", "2"); // change value of an existing key
source.remove("team");      // remove a key
source.put("status", "live"); // add a new key
```

After modification:

| Read expression | Result for key | Meaning |
| --- | --- | --- |
| `snapshot.get("team")` | `"A"` | Still retains the mapping from creation time |
| `snapshot.get("version")` | `"1"` | Not altered by `source.put("version","2")` |
| `snapshot.containsKey("status")` | `false` | Does not add new keys from the source |
| `view.containsKey("team")` | `false` | View sees key removal in the source |
| `view.get("version")` | `"2"` | View reads the new state |
| `view.get("status")` | `"live"` | View sees the new key |

Attempting to modify the result directly also differs:

```java
// snapshot.put("new", "X"); // compiles under the Map interface,
// but if executed it throws UnsupportedOperationException.

// view.remove("status");   // also throws UnsupportedOperationException.
// source.remove("status"); // valid; view will reflect the removal.
```

For both snapshot and view, **compiling** a mutator call does not mean the runtime object **allows modification**. The unmodifiable contract is enforced at runtime.

## 5. `Map.copyOf` on an Unmodifiable View Still Produces a Mapping-Independent Result

A confusing case: the input is a `Collections.unmodifiableMap`, so it looks like it is already "immutable":

```java
var source = new LinkedHashMap<String, String>();
source.put("A", "1");
var view = Collections.unmodifiableMap(source);
var snapshot = Map.copyOf(view);

source.put("B", "2");

System.out.println(view.containsKey("B"));     // true
System.out.println(snapshot.containsKey("B")); // false
```

**Why?** `Collections.unmodifiableMap(source)` only forbids modifying *through the view*. The `source` object can still be modified, so the view is **not a snapshot**. `Map.copyOf` must satisfy its contract: the result does not reflect subsequent modifications to the input. Therefore, passing a view as the source does not turn `copyOf` into a live view.

This does not contradict the Javadoc note that when the input is already an unmodifiable Map, `copyOf` can generally avoid creating a new copy. That is an **allowed implementation optimization**, not a guarantee that every unmodifiable view will keep the same reference regardless of whether its backing map can change. What matters is the result contract, not an assumption about identity.

## 6. Do Not Confuse a Shallow Snapshot with Deep Immutability

Suppose the value is a mutable object:

```java
var note = new StringBuilder("draft");
var source = new HashMap<String, StringBuilder>();
source.put("note", note);

var snapshot = Map.copyOf(source);

note.append("-done");
System.out.println(snapshot.get("note")); // draft-done
```

Here there is no `snapshot.put(...)`. The Map still contains **the same `StringBuilder` reference** stored at creation time; the object's content was modified externally.

Distinguish:

- **Replacing a mapping:** `source.put("note", new StringBuilder("new"))` binds key `note` to a different object on the source; `snapshot` does not automatically pick up the new mapping.
- **Mutating a referenced object:** `oldBuilder.append("...")` alters the content of an object that both Maps may still reference; the value observed through `snapshot` changes accordingly.

With **mutable keys**, the risk is even more notable: if a key's `equals`/`hashCode` changes after it is used as a key, `get` and entry lookup can behave unexpectedly. Therefore, prefer immutable keys and values with an immutable contract or appropriate copying when you need a long-lived stable data snapshot.

**Technical conclusion:** `Map.copyOf` isolates the **set of mappings**, and does not automatically deep-copy the underlying object graph.

## 7. The `null` Rule: A Difference That Can Break Programs

`HashMap` allows one `null` key and `null` values; `Map.copyOf` rejects any `null` key or value:

```java
var source = new HashMap<String, String>();
source.put("x", null);

var editable = new HashMap<>(source);            // valid
var view = Collections.unmodifiableMap(source); // valid
// var snapshot = Map.copyOf(source);            // throws NullPointerException
```

You also cannot pass a `null` map itself:

```java
// Map.copyOf(null); // throws NullPointerException
```

This is a **runtime exception** of the copy call, not an "auto-filter null elements" behavior. If business data distinguishes "key absent" from "key with null value", decide on a policy before using `copyOf`:

1. If `null` is invalid: validate/normalize input data, then call `Map.copyOf`.
2. If `null` must be preserved: you can use `Collections.unmodifiableMap(new HashMap<>(source))` to get a structural copy unmodifiable through the view, provided the backing copy is not exposed or mutated through another reference.
3. If you only need a separate mutable Map: use `new HashMap<>(source)`.

Do not silently drop `null` or replace it with an empty string when doing so distorts business meaning.

## 8. Do Not Rely on Iteration Order of the Result

`Map.copyOf` makes no commitment to preserve the encounter order of an input `LinkedHashMap`. Two Maps may have the same mappings while `keySet`/`entrySet` iteration order and `toString()` formatting differ.

```java
var source = new LinkedHashMap<String, Integer>();
source.put("z", 10);
source.put("a", 20);

var snapshot = Map.copyOf(source);

// Do not assert println(snapshot) always prints "{z=10, a=20}".
System.out.println(new TreeMap<>(snapshot)); // {a=20, z=10}
```

The example uses `TreeMap` **only for deterministic key-sorted display**; not because `Map.copyOf` sorted anything itself. For comparable keys such as `String`, `TreeMap` produces natural ordering. When **insertion order** must be preserved as part of the result contract, choose an appropriate structure, such as creating a `LinkedHashMap` copy and wrapping it in an unmodifiable view without exposing the backing copy:

```java
Map<String, Integer> orderedSnapshot =
        Collections.unmodifiableMap(new LinkedHashMap<>(source));
```

This is a different choice from `Map.copyOf`, and requires stating clearly that the internal copy is not updated through another reference. If order does not matter, `Map.copyOf` is usually simpler for a read-only snapshot.

## 9. Do Not Rely on the Identity of the Returned Instance

Maps created by `Map.of`, `Map.ofEntries`, and `Map.copyOf` are **value-based**. Correct code should care about mappings and `equals`, not identity.

```java
var original = Map.of("A", 1, "B", 2);
var copy = Map.copyOf(original);

System.out.println(original.equals(copy)); // true
// Do not use original == copy as a correctness condition in your program.
```

Depending on the implementation, `copyOf` may return an already suitable unmodifiable Map instead of creating a new object. Operations you should not perform on a `Map.copyOf` result:

- Using `synchronized(snapshot)` for thread coordination.
- Storing the snapshot in an `IdentityHashMap` to identify data by identity rather than value.
- Using `System.identityHashCode(snapshot)` as a durable identifier.
- Relying on `snapshot1 == snapshot2` to conclude whether data is identical.

If you need a lock, create a dedicated, stable object owned by the component:

```java
private final Object lock = new Object();
```

The line above is an illustrative field declaration inside a class, not a statement to put inside a method body. Being value-based does not prevent `Map.copyOf` from being used as read-only data; it simply means the application should not depend on the **identity of the Map**.

## 10. Taking a Snapshot When the Source Map May Be Updated Concurrently

`Map.copyOf(source)` guarantees **the result does not reflect later source modifications**. However, that **does not mean** copying a Map being mutated concurrently by multiple threads produces a consistent/atomic snapshot at a single point in time.

For example, if one thread is performing multiple `put` calls and another thread calls `copyOf` concurrently on a plain `HashMap` without synchronization rules, the application can hit a race condition or inconsistent state. `Map.copyOf` is not a synchronization primitive for arbitrary mutable Maps.

A clear design is to require all updates and snapshot operations to use the same lock:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class SettingsStore {
    private final Object lock = new Object();
    private final Map<String, String> mutable = new HashMap<>();

    void put(String key, String value) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(value);
        synchronized (lock) {
            mutable.put(key, value);
        }
    }

    Map<String, String> snapshot() {
        synchronized (lock) {
            return Map.copyOf(mutable);
        }
    }
}
```

This is a standalone compilable illustrative Java class. Important points:

- `mutable` is a private Map; external callers cannot modify it directly.
- `put` and `snapshot` both synchronize on `lock`, so no intermediate updates interleave during copying.
- `Objects.requireNonNull` enforces the non-`null` contract required by `Map.copyOf`.
- The result of `snapshot()` does not reflect `put` calls performed **after the snapshot is created**.

If the application also has `remove`, `clear`, or bulk update methods, those operations must follow the same locking discipline. If mutable value objects are placed in the Map instead of `String`, their safety and immutability must also be accounted for.

## 11. Complete Program Verifying the Contract (Java 17+)

Save to `MapSnapshotDemo.java`:

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;

public class MapSnapshotDemo {
    static void checkFailure(String name, Runnable action) {
        try {
            action.run();
            System.out.println(name + "=none");
        } catch (UnsupportedOperationException | NullPointerException e) {
            System.out.println(name + "=" + e.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        var source = new LinkedHashMap<String, String>();
        source.put("team", "A");
        source.put("version", "1");

        var liveView = Collections.unmodifiableMap(source);
        var snapshot = Map.copyOf(source);
        var editable = new HashMap<>(source);

        source.put("version", "2");
        source.remove("team");
        source.put("status", "live");
        editable.put("extra", "only-copy");

        System.out.println("source=" + new TreeMap<>(source));
        System.out.println("liveView=" + new TreeMap<>(liveView));
        System.out.println("snapshot=" + new TreeMap<>(snapshot));
        System.out.println("editable=" + new TreeMap<>(editable));

        checkFailure("snapshot.put", () -> snapshot.put("x", "y"));
        checkFailure("liveView.put", () -> liveView.put("x", "y"));

        var withNull = new HashMap<String, String>();
        withNull.put("x", null);
        checkFailure("copyOf.null", () -> Map.copyOf(withNull));
        System.out.println("hashMap.null=" + withNull.containsKey("x"));

        var note = new StringBuilder("draft");
        var withMutableValue = new HashMap<String, StringBuilder>();
        withMutableValue.put("note", note);
        var shallowSnapshot = Map.copyOf(withMutableValue);
        note.append("-done");
        System.out.println("shallow.note=" + shallowSnapshot.get("note"));

        var viewSnapshot = Map.copyOf(liveView);
        source.put("status", "changed");
        System.out.println("liveView.after=" + new TreeMap<>(liveView));
        System.out.println("viewSnapshot.after=" + new TreeMap<>(viewSnapshot));
    }
}
```

Compile and run:

```bash
javac MapSnapshotDemo.java
java MapSnapshotDemo
```

Output:

```text
source={status=live, version=2}
liveView={status=live, version=2}
snapshot={team=A, version=1}
editable={extra=only-copy, team=A, version=1}
snapshot.put=UnsupportedOperationException
liveView.put=UnsupportedOperationException
copyOf.null=NullPointerException
hashMap.null=true
shallow.note=draft-done
liveView.after={status=changed, version=2}
viewSnapshot.after={status=live, version=2}
```

**Why is the output deterministic?** Every printed Map is converted to a `TreeMap` before printing so it is sorted by key. If `snapshot` were printed directly, the order of mappings is **not guaranteed** and could differ across JDKs.

**Reading the output piece by piece:**

1. `source` had `version` changed from `"1"` to `"2"`, `team` removed, and `status` added. `liveView` reflects these changes accurately because it uses the backing map.
2. `snapshot` still has `{team=A, version=1}`, the exact mappings at creation time, unchanged when source changed.
3. `editable` is a structurally separate `HashMap`, so it keeps the two old mappings plus `extra` from its own operation.
4. Calling `put` on `snapshot` or `liveView` throws `UnsupportedOperationException`; these are two ways to achieve unmodifiability **through the result**, but only `snapshot` is decoupled from `source`.
5. `Map.copyOf` rejects `null` values; the example's `HashMap` still accepts them.
6. `shallowSnapshot` sees the modified `StringBuilder` content, illustrating the limit of a shallow copy.
7. `viewSnapshot` was created from the unmodifiable view when `status=live`; after source changed to `status=changed`, the live view follows the source while `viewSnapshot` still retains the old mapping.

## 12. Frequently Asked Questions

### Does `Map.copyOf` create a new object on every call?

**There is no such guarantee.** Java documentation notes that when the source is already an unmodifiable map, the factory can avoid unnecessary copying. Rely on **content and the contract of not changing with the source**, not on `==`.

### Does `Map.copyOf` require the source Map to be a specific type?

No. The parameter is `Map<? extends K, ? extends V>`, so suitable implementations can be used as input: `HashMap`, `LinkedHashMap`, `TreeMap`, unmodifiable views, etc. However, the input must satisfy the no-`null` contract and must be safely accessible/iterable. The result does not retain the ordering or comparator guarantees of the source implementation.

### Can mappings be added to a snapshot and reused?

You cannot modify the returned Map itself. If you need to produce a new version, build a mutable Map from the snapshot, edit it, and create a new snapshot:

```java
Map<String, Integer> current = Map.of("A", 1);
var draft = new HashMap<>(current);
draft.put("B", 2);
var next = Map.copyOf(draft);

// current still has only A -> 1; next has A -> 1 and B -> 2.
```

This preserves distinct point-in-time result versions, useful when publishing configuration snapshots or lookup data.

### Does `Map.copyOf` make value elements thread-safe or immutable?

No. It only blocks modifying the **mapping structure in the result Map**. If a value is a mutable `ArrayList` or an updatable entity, the same reference can still be mutated elsewhere. Choose immutable values, copy elements, or establish separate synchronization rules.

### If I only want callers not to modify the Map, do I need `copyOf`?

It depends on API intent. `Collections.unmodifiableMap(source)` prevents modification through the view while letting callers see source updates. If callers need **point-in-time fixed data**, `Map.copyOf` expresses that contract more clearly. If you intentionally want to provide a **live read-only view**, `Collections.unmodifiableMap` may be right.

## 13. Checklist Before Using `Map.copyOf`

1. **Do you actually need a snapshot?** If the source will change and the result must preserve its mappings, `Map.copyOf` fits.
2. **Does the source have `null` keys/values?** If so, design a different data policy or normalize per business rules.
3. **Are keys and values mutable?** If a deep immutable snapshot is required, handle element immutability, especially keys used in hash-based maps.
4. **Is preserving iteration order required?** If so, `Map.copyOf` gives no guarantee; consider `Collections.unmodifiableMap(new LinkedHashMap<>(source))`.
5. **Are multiple threads modifying/reading the source Map concurrently?** If so, coordinate when taking the snapshot; `copyOf` does not perform an atomic transaction over a mutable Map.
6. **Are you depending on reference identity or synchronizing on the snapshot?** Drop that assumption; factory results are value-based.
7. **Should callers be able to modify the returned data?** If so, use a mutable copy instead of `copyOf`.
8. **Does the API need to distinguish a live view from a snapshot?** Name methods and document contracts clearly, e.g., `snapshot()` vs. `view()`.

## 14. Self-Check Exercises

Inside a method with `import java.util.*;`:

```java
var source = new HashMap<String, Integer>();
source.put("x", 1);

var a = Map.copyOf(source);
var b = Collections.unmodifiableMap(source);
var c = new HashMap<>(source);

source.put("x", 2);
source.put("y", 3);
c.put("z", 4);
```

**Question 1:** What are the values of `a.get("x")`, `b.get("x")`, and `c.get("x")`?

**Answer:** `a.get("x")` = `1`; `b.get("x")` = `2`; `c.get("x")` = `1`. `a` keeps the snapshot; `b` is a live view; `c` is a structurally separate Map.

**Question 2:** Which Map has key `y`? Which Map has key `z`?

**Answer:** `b` sees `y` from the source, while `a` and `c` do not have `y`. Only `c` has `z` from its own update. `a` keeps only the single mapping `x=1` from creation time.

**Question 3:** Are `a.put("q", 5)` and `b.put("q", 5)` valid?

**Answer:** Both are compilable calls that throw `UnsupportedOperationException` at runtime. `c.put("q", 5)` is allowed.

**Question 4:** If `source.put(null, 9)` is called afterward, what is the result of `Map.copyOf(source)`?

**Answer:** `HashMap` accepts the `null` key; when calling a new `Map.copyOf(source)`, it throws `NullPointerException`. Snapshot `a` created earlier is unaffected by the source adding a `null` key.

**Question 5:** If `Map.copyOf(source)` is created from an unmodifiable view backed by a mutable map, does the snapshot become a live view?

**Answer:** No. `copyOf` has a contract that the result does not reflect subsequent changes to the input Map. Do not draw conclusions from wrapper classes or result identity.

## Conclusion

`Map.copyOf(source)` is the direct choice to **freeze key–value mappings at creation time in an unmodifiable Map**, isolated from later additions, removals, or mapping replacements on the source. It **differs** from `Collections.unmodifiableMap(source)` because that view still observes the backing map, and **differs** from `new HashMap<>(source)` because that copy remains modifiable.

Using the contract properly also requires attention to `null`, **unspecified iteration order**, **shallow copying of keys/values**, **value-based identity**, and **synchronization rules** if the source is updated by multiple threads.

## Official References

- [Java SE 27 — `Map.copyOf(Map)`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): unmodifiable result, does not reflect source changes after creation; since Java 10.
- [Java SE 27 — `Map`, Unmodifiable Maps section](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html): rules on `null`, iteration order, value-based identity, and mutable keys/values.
- [Java SE 27 — `Collections.unmodifiableMap`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html#unmodifiableMap(java.util.Map)): view disallowing direct modification over a backing Map.
- [Java SE 27 — `HashMap`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/HashMap.html): mutable map, allows `null` key and values, does not guarantee iteration order.
- [Java SE 27 — `LinkedHashMap`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/LinkedHashMap.html): when a structure maintaining encounter order is needed.
