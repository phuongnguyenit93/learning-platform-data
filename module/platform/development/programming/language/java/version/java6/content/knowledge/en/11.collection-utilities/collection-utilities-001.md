# Collections.newSetFromMap and the Underlying Boolean Marker

## 1. Understanding the Underlying Boolean Correctly

A `Set<E>` only needs to answer whether an element is present; a `Map<K,V>` also needs a value associated with each key. `Collections.newSetFromMap` bridges those two models: the elements of the set are stored as the map's keys, while the value is a `Boolean` presence marker.

In this topic, the underlying structure is a **backing map**. It is not a cache that computes and stores a business result `true`/`false`. If you need to remember the result of an “allowed or not” check, a `Map<Key, Boolean>` itself is a different model from a set.

```text
caller interface: Set<E>
          |
          v
backing map: element E -> Boolean marker

key present -> element belongs to the set
no key      -> element does not belong to the set
```

For example, the set `{alpha, beta}` can be visualized as two map entries `alpha -> TRUE`, `beta -> TRUE`. There is no need for a `gamma -> FALSE` entry to express that gamma is absent; gamma simply has no key.

## 2. Signature and Usage Contract

Method signature:

```java
public static <E> Set<E> newSetFromMap(Map<E, Boolean> map)
```

This is an API signature for reference, not a declaration snippet to copy into a program. `E` is both the map key type and the set element type.

The method creates a set backed by the provided map; it does not copy data into an independent `HashSet`. The map must be empty when called; a non-empty map throws `IllegalArgumentException`. After creation succeeds, do not access that map directly anymore. The clearest practice is to create an empty map inline in the argument and not retain another reference to it. [newSetFromMap Contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#newSetFromMap(java.util.Map))

A valid example using object identity semantics:

```java
Set<Object> visited = Collections.newSetFromMap(
        new IdentityHashMap<Object, Boolean>());
```

The snippet above requires importing the types from `java.util`. From that point on, operate through `visited`, without trying to retrieve the map to add data outside the set interface.

The empty map must also support the mutations the application needs. Passing an unmodifiable map does not make it modifiable just because it is wrapped by a `Set`.

## 3. Mechanism: Keys Are Data, Boolean Is the Presence Marker

In the OpenJDK 25 implementation, an add operation sets the `Boolean.TRUE` marker for the key and determines the return value of the add based on whether a mapping already existed. Read/remove operations delegate to the map or the map's key set. [SetFromMap Source in OpenJDK](https://raw.githubusercontent.com/openjdk/jdk/jdk-25-ga/src/java.base/share/classes/java/util/Collections.java)

| Operation viewed from Set | Meaning for backing storage |
| --- | --- |
| `add(e)` | Ensure there is a key corresponding to `e`, attach the presence marker |
| `contains(e)` | Check whether a matching key is present |
| `remove(e)` | Remove the mapping for the corresponding key |
| `size()` | Count the number of keys currently held |
| Iteration | Iterate over keys according to the map's characteristics |
| `clear()` | Clear the contents managed by the set |

Do not manually write `FALSE` into the map after creation and expect the element to disappear. Absence is represented by **no key**, not by a Boolean value meaning negation. Intervening directly on the backing map also violates the usage precondition set by the API.

`Boolean.TRUE` is a pre-existing constant object. Using it as a marker does not require creating a new Boolean object per key. `Boolean.valueOf(true)` also returns the corresponding pre-existing object; this is reuse of the Boolean representation, not a business caching algorithm. [Boolean Documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Boolean.html)

Even though all keys share the same marker, each key still needs space in the map structure. Do not infer that the set only costs one Boolean object and therefore takes almost no memory; the keys and storage tables/entries are the resources to account for.

## 4. Why Create a Set from a Map?

The main purpose is to leverage the characteristics of a map when an application needs a set interface. If there is already a direct set class that fits the need, the direct choice is usually easier to understand.

| Requirement | Backing map that can be used | Direct alternative to consider |
| --- | --- | --- |
| Uniqueness by `equals`/`hashCode` | `HashMap<E, Boolean>` | `HashSet<E>` |
| Preserve regular insertion order | `LinkedHashMap<E, Boolean>` | `LinkedHashSet<E>` |
| Sort by key order | `TreeMap<E, Boolean>` | `TreeSet<E>` if a sorted set interface is needed |
| Distinguish objects by `==` | `IdentityHashMap<E, Boolean>` | `newSetFromMap` is a useful way to represent an identity set |
| Keys with weak reference lifecycle | `WeakHashMap<E, Boolean>` | Requires a clear design for what it means when elements disappear |
| Concurrently updated set | `ConcurrentHashMap<E, Boolean>` | `ConcurrentHashMap.newKeySet()` in modern Java |

The backing map affects the ordering, performance, and concurrency characteristics of the result. However, returning `Set<E>` does not mean it automatically exposes every interface the map suggests. For instance, a sorted backing map does not make the result of `newSetFromMap` automatically a `NavigableSet` on which you can call `floor` or `ceiling`.

Do not swap out the backing map as a harmless optimization if the application relies on how duplicate elements are determined, iteration order, or whether elements are kept alive.

## 5. Runnable Demo Program on Java 17+

The example has three parts: a set preserving insertion order to observe basic operations; an identity set to distinguish two objects with equal values; and a set backed by a concurrent map to illustrate duplicate additions and `null` restrictions.

Save as `SetFromMapDemo.java`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

public class SetFromMapDemo {
    public static void main(String[] args) {
        Set<String> ordered = Collections.newSetFromMap(
                new LinkedHashMap<String, Boolean>());
        System.out.println("add-alpha=" + ordered.add("alpha"));
        System.out.println("add-beta=" + ordered.add("beta"));
        System.out.println("add-alpha-again=" + ordered.add(new String("alpha")));
        System.out.println("order=" + new ArrayList<>(ordered));
        System.out.println("remove-beta=" + ordered.remove("beta"));
        System.out.println("remaining=" + new ArrayList<>(ordered));

        Map<String, Boolean> nonEmpty = new HashMap<>();
        nonEmpty.put("existing", Boolean.TRUE);
        try {
            Collections.newSetFromMap(nonEmpty);
            throw new AssertionError("A non-empty map was accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("non-empty-map=rejected");
        }

        String first = new String("same");
        String second = new String("same");
        Set<String> identity = Collections.newSetFromMap(
                new IdentityHashMap<String, Boolean>());
        Set<String> values = new HashSet<>();
        identity.add(first);
        identity.add(second);
        values.add(first);
        values.add(second);
        System.out.println("equal-values=" + first.equals(second));
        System.out.println("same-reference=" + (first == second));
        System.out.println("identity-size=" + identity.size());
        System.out.println("value-size=" + values.size());
        System.out.println("same-object-again=" + identity.add(first));

        Set<String> concurrent = Collections.newSetFromMap(
                new ConcurrentHashMap<String, Boolean>());
        System.out.println("claim-first=" + concurrent.add("job-1"));
        System.out.println("claim-again=" + concurrent.add("job-1"));
        try {
            concurrent.add(null);
            throw new AssertionError("ConcurrentHashMap accepted null");
        } catch (NullPointerException expected) {
            System.out.println("concurrent-null=rejected");
        }
    }
}
```

Compile and run:

```shell
javac -encoding UTF-8 SetFromMapDemo.java
java SetFromMapDemo
```

Output:

```text
add-alpha=true
add-beta=true
add-alpha-again=false
order=[alpha, beta]
remove-beta=true
remaining=[alpha]
non-empty-map=rejected
equal-values=true
same-reference=false
identity-size=2
value-size=1
same-object-again=false
claim-first=true
claim-again=false
concurrent-null=rejected
```

The program neither reads nor modifies the backing map directly after handing it over successfully. The `nonEmpty` map is only used to test that the input condition rejects it; because the set creation call fails, no valid set is created from that map.

### Reading the Regular Set Output

`new String("alpha")` creates a distinct object whose string value equals `"alpha"`. With a map based on value equality, adding it again returns `false`; the set still contains only one alpha.

The `[alpha, beta]` order in the example comes from `LinkedHashMap` defaulting to insertion order. Do not generalize from this output that every backing map preserves order. If changed to `HashMap`, a test should not hardcode the printed order.

`remove-beta=true` reports that an element was actually removed. The set has `[alpha]` remaining, with no beta entry mapped to `FALSE`.

## 6. Identity Sets: Equal Value Does Not Mean Same Element

`IdentityHashMap` compares keys by reference identity: two keys are considered the same when `k1 == k2`. It is designed for specialized needs and does not follow Map's normal value-equality semantics. [IdentityHashMap Documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IdentityHashMap.html)

In the program:

- `first.equals(second)` is `true` because the string contents are identical.
- `first == second` is `false` because these are two separately created objects.
- The identity set keeps both, so its size is 2.
- `HashSet` keeps one representative by value, so its size is 1.
- Adding the exact same `first` object again to the identity set returns `false`.

One use case is tracking visited object nodes in a graph structure when two different nodes must still be processed separately even if they have equal data.

This semantics must be made clear in naming and scope of use. Do not use an identity set like an ordinary value-based set and assume all comparisons, combinations, or conversions with `HashSet` retain the same meaning. When converted to a `HashSet`, objects with different references but equal values can be merged.

Also do not use string literals to demonstrate two distinct objects and expect `==` to be `false`: sharing literals can cause the example to observe the wrong behavior from what is being taught. The program uses `new String` solely to intentionally create two separate objects in the test.

## 7. Concurrent Maps: Atomic Operations Differ from an Atomic Workflow

A `ConcurrentHashMap`-backed set allows concurrent updates and rejects `null` elements. If you only need a standard concurrent set, `ConcurrentHashMap.newKeySet()` is the direct API available today; you do not always need to write the factory call from `Collections`. [ConcurrentHashMap Documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)

With such a set, when you want only one caller to claim the right to process an ID not yet present, rely on the return value of `add` itself:

```java
// Illustration; seen is a Set<String> backed by ConcurrentHashMap.
if (seen.add(jobId)) {
    process(jobId);
}
```

`jobId` and `process` belong to the application. Do not write `if (!seen.contains(jobId)) { seen.add(jobId); process(jobId); }` and treat the whole sequence as atomic; two callers could both observe it absent before adding.

The runnable example above only illustrates sequential add results, not a multi-threaded contention test. Atomicity contracts must rely on the chosen concurrent structure, not be inferred merely from two printed `true`/`false` lines.

Even when only one `add` call receives `true`, that is only a claim recorded in an in-memory set. It does not guarantee the work succeeds exactly once across process crashes, restarts, or multi-machine systems. If processing fails, whether to keep or remove the ID, or allow retries, is a separate policy.

Bulk operations and iteration also do not automatically become a transaction covering the entire set. Do not use a single `size()` read as a guarantee that no thread modifies the contents immediately afterward.

## 8. Sets Using WeakHashMap: Element Lifecycles Also Change

Another typical example is:

```java
Set<Object> weakMembers = Collections.newSetFromMap(
        new WeakHashMap<Object, Boolean>());
```

The backing map uses weak keys, so presence in the set does not by itself prevent the key object from being collected when it is no longer held by necessary external references. Elements can disappear due to garbage collection, even without application code calling `remove`. `WeakHashMap` is also not inherently safe for multi-threaded updates. [WeakHashMap Documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/WeakHashMap.html)

Do not use this kind of set to guarantee “already-processed job IDs must be remembered forever.” It is useful when the existence of an object elsewhere determines whether we still want to track it.

Also do not write tests forcing `System.gc()` to make the size drop to 0 immediately afterward. Collection timing is not a schedule controlled by the application. If strong references remain in variables or other structures, the object may continue to be kept alive.

A Boolean-valued map here is not a result cache with configurable time-to-live. The factory does not add TTL, capacity limits, reload-on-miss, or custom eviction schedules; those characteristics only exist if a different structure and design actually provide them.

## 9. How Does It Differ from map.keySet()?

`map.keySet()` fits when you already have a business map and want to view its current keys. It does not require an empty map and does not require the map values to be `Boolean`. However, an ordinary key set does not support adding a new key because it does not know what value to associate with that key. [Map.keySet Contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html#keySet())

`newSetFromMap` takes a dedicated, empty map meant exclusively as backing storage for the set. Precisely because the value is only a presence marker, `Set.add` knows how to create the mapping.

| Requirement | Appropriate tool |
| --- | --- |
| Iterate/remove keys of a business map that already holds data | `map.keySet()` per the map's view contract |
| Create a new set having the characteristics of a dedicated map | `Collections.newSetFromMap` with an empty map |
| Create an independent copy of the keys | A new set receiving the keys, e.g., `new HashSet<>(map.keySet())` |

Do not take a business cache map already holding `true`/`false` results and pass it to the factory to “turn it into a Set.” The emptiness precondition will be violated, and the data semantics no longer match a presence marker.

## 10. Usage Mistakes to Avoid

- **Keeping two paths modifying the same data:** using both the Set and the backing map directly after creation. Hand over a dedicated map to the set and expose only the Set to the rest of the application.
- **Using Boolean as a business status:** the set only represents presence/absence of an element. If you need allowed, denied, in-progress, or completed states, design an explicit status type.
- **Assuming the factory makes an ordinary map thread-safe:** `HashMap`, `IdentityHashMap`, `WeakHashMap` do not gain concurrency mechanisms merely by being wrapped.
- **Assuming every kind of Set accepts null:** this property follows the backing structure; for example, `ConcurrentHashMap` rejects `null`.
- **Mutating fields involved in equals/hashCode of a stored key:** with value-hashing structures, subsequent lookups may no longer match. The Boolean marker cannot repair that mutation.
- **Assuming HashSet-like performance in every case:** cost and retention policies depend on the map; ordered maps, identity maps, and concurrent maps serve different needs.

If you need a regular value-based set, start with `HashSet`. If you need a specific characteristic without a suitable direct set API, choose the backing map and clearly document the differing contract.

## 11. Self-Check Exercises

1. With a value-based backing map, add two distinct string objects with the same contents: how many elements are there? Why does the result differ from an identity set?
2. Why is `FALSE` not the way to represent an absent element in a set created from a map?
3. Why must the map be empty at creation time and not accessed directly afterward?
4. Replace `LinkedHashMap` in the program with `HashMap`: which part of the check must drop assumptions about ordering?
5. If an ID in `seen` has been added but processing fails, what retry policy fits the application? Why can't the Set decide that on its own?
6. If you want an element to remain remembered even when the object is no longer held elsewhere, is `WeakHashMap` appropriate?

What to see through the factory is the division of responsibility: **the Set provides membership operations, the map determines storage characteristics, and Boolean serves only as a presence marker**.
