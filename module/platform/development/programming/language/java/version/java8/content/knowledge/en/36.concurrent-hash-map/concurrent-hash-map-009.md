# ConcurrentHashMap: Ordering, null, and the Map Contract in Java 8+

## 1. Why understand the contract, not just how to call put/get?

A Java service stores jobs, caches, hit counts, or shared state in a **ConcurrentHashMap<K,V>** so multiple threads can update the same structure. Although it is a `Map`, you cannot infer every property from the name `Map` or from console output.

Three core questions:

1. **Ordering:** do `keySet`/`entrySet` follow insertion order, key order, or update order?
2. **null:** can keys or values be null? When `get` returns null, what does it mean?
3. **Map contract:** what do `equals`, `hashCode`, views, updates, and iterators guarantee, especially with concurrent writers?

**Short answer:** `ConcurrentHashMap` **does not guarantee traversal order**; **does not accept null keys/values**; `Map.equals/hashCode` consider mappings rather than order; operations such as **putIfAbsent, compute, and merge** support per-key atomicity; iterators are **weakly consistent**, not a transactional snapshot.

**`ConcurrentHashMap` is a current API** in `java.util.concurrent`, existing since before Java 8. Methods such as `computeIfAbsent`, `compute`, and `merge` from Java 8 still apply and are not legacy techniques.

## 2. A Map is not a List; a key has at most one mapping

~~~java
ConcurrentHashMap<String, Integer> scores =
        new ConcurrentHashMap<>();

scores.put("alice", 10);
scores.put("alice", 12);

System.out.println(scores.get("alice")); // 12
~~~

The second `put` **replaces the value** of key `"alice"`, rather than creating a second entry.

`Map<K,V>` describes a `key→value` relation rather than having a "0th element" like `List`. Some implementations have ordering rules (`LinkedHashMap` or sorted maps), yet **the `Map` interface itself does not promise insertion order for every implementation**.

~~~java
Map<String, Integer> a = new ConcurrentHashMap<>();
Map<String, Integer> b = new LinkedHashMap<>();
~~~

Both variables are declared as `Map`, yet at runtime `a` and `b` carry different rules for null, thread-safety, and ordering. Distinguish the **interface type** from the **actual implementation contract**.

## 3. ConcurrentHashMap does not guarantee iteration order

~~~java
ConcurrentHashMap<String, Integer> map =
        new ConcurrentHashMap<>();
map.put("third", 3);
map.put("first", 1);
map.put("second", 2);
~~~

There is no guarantee that `map.keySet()` traverses **third, first, second** in `put` order. Nor does it guarantee traversing **first, second, third** alphabetically, or by `hashCode`, bucket, or thread completion order.

**Do not write assertions like this:**

~~~java
// Invalid test per contract:
// assertEquals("[third, first, second]", map.keySet().toString());
~~~

One run coincidentally printing the desired order is not proof of a guarantee. Map size, hash distribution, concurrent updates, and implementation details can change the order.

**If ordering is a business requirement, model it explicitly.** Sorting serves display; an event sequence serves event order. Do not use CHM `keySet` order as a transaction history.

## 4. Comparing Map implementations still used today

| Map type | Safe for concurrent updates? | Traversal order | null keys/values |
| --- | --- | --- | --- |
| **HashMap** | Not thread-safe on its own | Not guaranteed | Allows null key and null values |
| **LinkedHashMap** | Not thread-safe on its own | Insertion-order by default; optional access-order | Allows null |
| **TreeMap** | Not thread-safe on its own | Sorted by key/comparator | null key depends on comparator; null values supported |
| **ConcurrentHashMap** | Yes, per concurrent map contract | Not guaranteed | Forbids null keys and null values |
| **ConcurrentSkipListMap** | Yes | Sorted by key/comparator | Forbids null keys and null values |

**ConcurrentSkipListMap** is the choice when you need both a concurrent map and key order. It does not mean insertion-order traversal.

**LinkedHashMap** preserves insertion order, but is not safe for multiple writers on its own. If you must share an insertion-ordered map, provide proper synchronization; if using `Collections.synchronizedMap(...)`, synchronize during iteration as well.

**A comparator consistent with equals** matters when choosing a sorted map. If a comparator evaluates two keys as 0 while the keys' `equals` disagrees, the sorted map may treat two keys as the same mapping, making the `Map` contract confusing.

## 5. If ordering is needed for reports, sort explicitly

~~~java
ConcurrentHashMap<String, Integer> map =
        new ConcurrentHashMap<>();
map.put("third", 3);
map.put("first", 1);
map.put("second", 2);

List<String> sortedKeys = map.keySet().stream()
        .sorted()
        .collect(Collectors.toList());

System.out.println(sortedKeys);
// [first, second, third]
~~~

This is a method-body snippet importing `java.util.*`, `java.util.concurrent.*`, and `java.util.stream.Collectors`.

**`Stream.sorted()` sorts the read results; it does not change CHM's internal order.**

To build a sorted copy of the Map:

~~~java
Map<String, Integer> orderedCopy = new TreeMap<>(map);
~~~

However, a traversal/copy while writers keep updating does not create an **atomic snapshot**. Sorting keys and ensuring all values belong to the same data version are **two separate problems**.

If you need a sorted concurrent map that **maintains** key order, consider `ConcurrentSkipListMap`. If you need event insertion order, a key-sorted structure does not replace an event log or sequence ID.

## 6. Neither null keys nor null values are allowed

**`ConcurrentHashMap` does not support null in either position**:

~~~java
ConcurrentHashMap<String, Integer> map =
        new ConcurrentHashMap<>();
map.put("exists", 1);

// The following statements throw NullPointerException:
// map.put(null, 2);
// map.put("missing", null);
// map.get(null);
// map.containsValue(null);
~~~

It is not only `put` that is restricted; null-key lookups and `containsValue(null)` follow specific rules too. These calls were verified in a runnable program.

**Why does this matter?** When a map cannot store null values, **`get(k)` returning null** means **no mapping for `k` was found** at that lookup, not "this key stores a null value."

`HashMap` permits null keys/values, so on `HashMap`, `get` returning null can mean either an absent key or a null value; `containsKey` may be needed to distinguish them when no concurrent updates occur.

**Do not apply `ConcurrentHashMap`'s null rules to the entire `Map` interface.** Each implementation has its own contract for nulls and optional operations.

## 7. get(k)==null means missing at that read, not permanently absent

~~~java
ConcurrentHashMap<String, String> registry =
        new ConcurrentHashMap<>();

System.out.println(registry.get("unknown") == null);
// true
~~~

If multiple threads mutate the map, another thread can add or remove the key **right after `get` returns**. Do not write code assuming the key stays absent for subsequent statements.

**Broken due to check-then-act:**

~~~java
if (registry.get("job") == null) {
    registry.put("job", "READY");
}
~~~

Two threads can both observe absence and both call `put`.

**Appropriate approach for insert-if-absent:**

~~~java
String previous = registry.putIfAbsent("job", "READY");
~~~

`putIfAbsent` performs the operation per its atomic contract on that key. If absent, it can insert `"READY"` and return null. If a value existed previously, it returns the old value.

**`getOrDefault(k, defaultValue)`** returns the fallback when `k` has no mapping, yet **does not insert the fallback** into the map:

~~~java
String result = registry.getOrDefault("unknown", "MISSING");
~~~

## 8. computeIfAbsent returns null without storing null

In Java 8+:

~~~java
ConcurrentHashMap<String, Integer> map =
        new ConcurrentHashMap<>();

Integer value = map.computeIfAbsent("optional", k -> null);

System.out.println(value); // null
System.out.println(map.containsKey("optional")); // false
~~~

This is a **function return value** meaning "no value produced," not a null value inside `ConcurrentHashMap`.

If `mappingFunction` returns a non-null value, CHM can associate it with the absent key under the method's atomic semantics.

**`compute`** has different semantics: the function can receive `oldValue == null` when the key is absent; if it returns null, the mapping is removed or remains absent:

~~~java
map.put("optional", 4);
map.compute("optional", (key, old) -> null);

// Key "optional" no longer has a mapping.
~~~

**`merge`** requires a non-null incoming value parameter; when the key already has a value, the combining function is invoked and if it returns null, the mapping is removed:

~~~java
map.put("counter", 2);
map.merge("counter", 3, Integer::sum); // 5
map.merge("counter", 1, (oldValue, incoming) -> null);
// Key counter is removed.
~~~

**Never call `put(key,null)` or `merge(key,null,fn)` to remove a key.** To remove, use `remove` or a remapping result per contract.

## 9. Quick table on CHM's null contract

| Call | Result |
| --- | --- |
| `put(null, value)` | `NullPointerException` |
| `put(key, null)` | `NullPointerException` |
| `get(null)` | `NullPointerException` |
| `containsValue(null)` | `NullPointerException` |
| `get(nonexistent key)` | `null` |
| `putIfAbsent(key, nonnullValue)` | Atomically inserts when absent |
| `computeIfAbsent(key, fn returning null)` | Creates no mapping |
| `computeIfPresent(key, fn returning null)` | Removes existing mapping |
| `compute(key, fn returning null)` | Removes or keeps absent |
| `merge(key, nonnullValue, fn returning null)` | Removes mapping if key already had a value |
| `getOrDefault(key, fallback)` | Returns fallback when absent, does not write |
| `keySet().add(key)` | `UnsupportedOperationException` |
| `keySet(mappedValue).add(key)` | Adds key with the given value |

**Note on `merge`:** if the key is **absent**, `merge` does not call the remapping function and installs the incoming value directly. Therefore, do not say "merge with a callback returning null always removes the key" without noting the key-present condition.

**`compute`/`merge` functions should be short and must not modify the same map** from inside the callback, per Oracle API guidance. Other updates may be blocked while computing for the key.

## 10. When business logic has a missing state, use a meaningful non-null value

Distinct states like `PENDING`, `RUNNING`, `DONE`, `FAILED` should not be crammed into `null`:

~~~java
enum Status { PENDING, RUNNING, DONE, FAILED }

ConcurrentHashMap<String, Status> jobs =
        new ConcurrentHashMap<>();
jobs.put("job-7", Status.PENDING);
~~~

This is an illustrative snippet with an enum in class scope.

**An absent key** can mean the job does not exist. **`Status.PENDING`** means the job exists but has not run yet. **`Status.FAILED`** means the job failed. All three have distinct business semantics.

You can use a value object carrying status and payload; if representing an optional missing value depending on context, `Optional<T>` is also a current Java type, though you do not necessarily need to store `Optional` as a value in every map.

Do not use sentinels like `-1` or `"UNKNOWN"` if they could collide with real data, unless the API publishes explicit disambiguation rules.

## 11. Map.equals and Map.hashCode are independent of traversal order

~~~java
ConcurrentHashMap<String, Integer> concurrent =
        new ConcurrentHashMap<>();
concurrent.put("third", 3);
concurrent.put("first", 1);
concurrent.put("second", 2);

LinkedHashMap<String, Integer> insertion =
        new LinkedHashMap<>();
insertion.put("third", 3);
insertion.put("first", 1);
insertion.put("second", 2);

System.out.println(concurrent.equals(insertion));
// true
~~~

**`Map.equals`** is based on key/value mappings, not iterator order. `Map`'s `hashCode` per contract is computed from its entries, not position.

While writers run, a whole-map comparison is not an atomic transactional snapshot of every key. If you must prove two registries agree at the same instant, design synchronization or snapshots at a higher layer.

**Keys must have stable `equals`/`hashCode`.** When a mutable key object changes fields involved in `hashCode` after insertion, lookups may fail to locate the mapping. Prefer immutable keys such as `String` or IDs with clear invariants.

## 12. keySet, values, and entrySet are live views

Collection views:

- **`keySet()`**: the keys in the map.
- **`values()`**: the values in the map.
- **`entrySet()`**: the current mappings.

These are **views backed by the map**, not immutable copies.

~~~java
ConcurrentHashMap<String, Integer> map =
        new ConcurrentHashMap<>();
map.put("a", 1);
map.put("b", 2);

Set<String> keys = map.keySet();
keys.remove("a");
System.out.println(map.containsKey("a")); // false
~~~

The default `keySet` supports `remove`, `removeAll`, `iterator.remove`, and `clear` under documented conditions, yet **does not support `add`/`addAll`** because there is no value for new keys.

~~~java
// Throws UnsupportedOperationException:
// map.keySet().add("new");
~~~

When you want to add keys paired with a **fixed value**, use:

~~~java
ConcurrentHashMap<String, Boolean> flags =
        new ConcurrentHashMap<>();
Set<String> enabled = flags.keySet(Boolean.TRUE);
enabled.add("feature-A");
// flags.get("feature-A") == true.
~~~

Additionally, **`ConcurrentHashMap.newKeySet()`** creates a concurrent `Set` concerned solely with keys. View methods and iterators still must follow their own contracts rather than being assumed immutable copies.
## 13. Weakly consistent iteration: no CME, yet no snapshot either

`ConcurrentHashMap`'s `Iterator`, `Spliterator`, and `Enumeration` are **weakly consistent**.

- They do not throw **`ConcurrentModificationException`** merely because the map is updated concurrently.
- A traversal may reflect entries at some point during or after iterator creation.
- There is no guarantee of seeing every key added during traversal.
- There is no guarantee that a set of entries existed simultaneously at one logical instant.
- **A single iterator instance is not designed for two threads calling `next` concurrently**; the map is safe with separate iterators, not sharing one iterator arbitrarily.

~~~java
Iterator<String> iterator = map.keySet().iterator();

map.put("new", 100);

while (iterator.hasNext()) {
    String key = iterator.next();
    // Do not conclude the iterator definitely includes or excludes "new".
}
~~~

The snippet above is an illustration inside a method with a `map` variable.

Unlike `HashMap`, which does best-effort fail-fast on structural changes, CHM traverses weakly consistently to remain usable across updates. **No CME does not prove a consistent snapshot**.

## 14. Whole-map status methods do not replace synchronization

**`size()`, `isEmpty()`, and `containsValue()`** reflect an aggregate observation; if other threads are updating, results can change rapidly and should not be used for system-wide synchronization conditions.

**`mappingCount()`** returns a `long` and is described by Oracle as an **estimate** under concurrent updates. It helps when a map grows beyond the `int` range, yet still does not mean an atomic snapshot was captured.

~~~java
long numberObserved = map.mappingCount();
~~~

**Never write `if(map.isEmpty())` to conclude all workers finished.** Workers may not have written mappings yet or may insert right after the check.

To await tasks, use **`Future.get()`, `CountDownLatch`, `Phaser`**, or a completion protocol with clear business meaning. To get exact point-in-time figures for reconciliation, use an appropriate snapshot/quiescence/transaction mechanism.

## 15. Atomic per-key, not multi-key transactions

Operations suited for concurrency:

~~~java
map.putIfAbsent(key, value);
map.replace(key, expectedOld, newValue);
map.remove(key, expectedValue);
map.computeIfAbsent(key, mappingFunction);
map.compute(key, remappingFunction);
map.merge(key, delta, combiningFunction);
~~~

These are calls with placeholder variables, not a standalone program.

**Counter increment prone to lost updates:**

~~~java
Integer old = map.get("hits");
map.put("hits", old == null ? 1 : old + 1);
~~~

Two writers can read the same `old` and write the same new number. Use:

~~~java
map.merge("hits", 1, Integer::sum);
~~~

**`merge`** updates the mapping for one key with CHM's atomic semantics. However, debiting account A and crediting account B via two separate `compute` calls **does not** form an atomic transaction across two keys. Multi-key invariants require dedicated mechanisms.

`compute`/`merge` callbacks should be short, simple, and must not re-update the same map while running; contention or illegal recursive updates can occur if misused.

## 16. Functions returning null, throwing exceptions, and single-key updates

| API | Model | Function returns null |
| --- | --- | --- |
| `computeIfAbsent` | Lazy initialization when no mapping exists | Does not insert |
| `computeIfPresent` | Runs only when a value exists | Removes |
| `compute` | Computes mapping from old value; old can be null if absent | Removes / keeps absent |
| `merge` | Combines old and new values if mapping exists | Removes if callback runs and returns null |
| `replaceAll` | Transforms seen values | Cannot write null values into CHM |

In CHM, `compute`/`merge` methods coordinate updates **on the invocation's key**. **This does not mean an entire `forEach` loop or multiple `compute` calls across keys are atomic together.**

When a function throws an unchecked exception, it propagates to the caller; the mapping does not receive a new computed value as if the function succeeded.

Never put non-idempotent email sending or payments inside a `compute` callback without dedicated design. An atomic map operation does not ensure external side effects execute only once if the caller retries.

## 17. Map thread-safety does not automatically make values thread-safe

~~~java
ConcurrentHashMap<String, List<String>> groups =
        new ConcurrentHashMap<>();

groups.put("team", new ArrayList<String>());
~~~

Multiple threads concurrently calling `groups.get("team").add(...)` can still race because `ArrayList` is not thread-safe.

Depending on requirements:

- Use immutable values and replace/compute a new mapping.
- Use `ConcurrentLinkedQueue` if the value needs a concurrent queue.
- Use `LongAdder` if the value is a multi-writer counter, understanding `sum()` is not an atomic snapshot during updates.
- Synchronize separately for invariants on objects stored in values if needed.

CHM provides visibility/happens-before between updates and non-null reads observing that mapping, **yet does not turn multiple operations on a mutable value into a transaction**.

## 18. Java 17 program: null, ordering, and the Map contract

Create the file **ConcurrentMapContractDemo.java**:

~~~java
import java.util.*;
import java.util.concurrent.*;
import java.util.stream.Collectors;

public class ConcurrentMapContractDemo {
    static String thrownBy(Runnable action) {
        try {
            action.run();
            return "no exception";
        } catch (RuntimeException ex) {
            return ex.getClass().getSimpleName();
        }
    }

    public static void main(String[] args) throws Exception {
        ConcurrentHashMap<String, Integer> map = new ConcurrentHashMap<>();
        map.put("third", 3);
        map.put("first", 1);
        map.put("second", 2);

        System.out.println("sorted keys: " +
                map.keySet().stream().sorted().collect(Collectors.toList()));
        LinkedHashMap<String, Integer> insertion = new LinkedHashMap<>();
        insertion.put("third", 3);
        insertion.put("first", 1);
        insertion.put("second", 2);
        System.out.println("linked keys: " + insertion.keySet());
        System.out.println("equal mappings: " + map.equals(insertion));
        System.out.println("equal hash codes: " +
                (map.hashCode() == insertion.hashCode()));
        System.out.println("missing get null: " + (map.get("absent") == null));
        System.out.println("missing containsKey false: " +
                !map.containsKey("absent"));

        System.out.println("put null key: " +
                thrownBy(() -> map.put(null, 1)));
        System.out.println("put null value: " +
                thrownBy(() -> map.put("bad", null)));
        System.out.println("get null key: " +
                thrownBy(() -> map.get(null)));
        System.out.println("contains null value: " +
                thrownBy(() -> map.containsValue(null)));

        System.out.println("putIfAbsent existing: " +
                map.putIfAbsent("first", 999));
        System.out.println("first unchanged: " + map.get("first"));
        System.out.println("computeIfAbsent null: " +
                map.computeIfAbsent("fourth", key -> null));
        System.out.println("null mapping absent: " +
                !map.containsKey("fourth"));
        System.out.println("computeIfAbsent value: " +
                map.computeIfAbsent("fourth", key -> 4));
        System.out.println("compute null removes: " +
                map.compute("fourth", (key, old) -> null));
        System.out.println("fourth removed: " + !map.containsKey("fourth"));
        System.out.println("merge result: " +
                map.merge("first", 5, Integer::sum));
        System.out.println("merge null removes: " +
                map.merge("second", 1, (old, value) -> null));
        System.out.println("second removed: " +
                !map.containsKey("second"));

        Set<String> liveKeys = map.keySet();
        System.out.println("keySet.add rejected: " +
                thrownBy(() -> liveKeys.add("x")));
        liveKeys.remove("third");
        System.out.println("keySet.remove changed map: " +
                !map.containsKey("third"));

        Iterator<String> weak = map.keySet().iterator();
        map.put("added", 7);
        while (weak.hasNext()) {
            weak.next();
        }
        System.out.println("weak iterator finished without CME: true");

        ConcurrentSkipListMap<String, Integer> sorted =
                new ConcurrentSkipListMap<>(map);
        System.out.println("skip list keys: " + sorted.keySet());
        System.out.println("skip list null key: " +
                thrownBy(() -> sorted.put(null, 1)));

        final int workers = 4;
        final int operationsPerWorker = 2000;
        ConcurrentHashMap<String, Integer> tally = new ConcurrentHashMap<>();
        ExecutorService executor = Executors.newFixedThreadPool(workers);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> futures = new ArrayList<>();
        try {
            for (int i = 0; i < workers; i++) {
                futures.add(executor.submit(() -> {
                    try {
                        start.await();
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new RuntimeException(ex);
                    }
                    for (int j = 0; j < operationsPerWorker; j++) {
                        tally.merge("hits", 1, Integer::sum);
                    }
                }));
            }
            start.countDown();
            for (Future<?> f : futures) f.get();
        } finally {
            executor.shutdown();
        }
        System.out.println("atomic hits: " + tally.get("hits"));
        System.out.println("mapping count: " + tally.mappingCount());
    }
}
~~~

Run command with JDK 17+:

~~~bash
javac ConcurrentMapContractDemo.java
java ConcurrentMapContractDemo
~~~

**Actually verified stdout:**

~~~text
sorted keys: [first, second, third]
linked keys: [third, first, second]
equal mappings: true
equal hash codes: true
missing get null: true
missing containsKey false: true
put null key: NullPointerException
put null value: NullPointerException
get null key: NullPointerException
contains null value: NullPointerException
putIfAbsent existing: 1
first unchanged: 1
computeIfAbsent null: null
null mapping absent: true
computeIfAbsent value: 4
compute null removes: null
fourth removed: true
merge result: 6
merge null removes: null
second removed: true
keySet.add rejected: UnsupportedOperationException
keySet.remove changed map: true
weak iterator finished without CME: true
skip list keys: [added, first]
skip list null key: NullPointerException
atomic hits: 8000
mapping count: 1
~~~

**Explanation:** sorted keys come from `sorted()`, not from CHM. `LinkedHashMap` preserves insertion order yet still satisfies `Map.equals` with CHM when mappings match. Null calls throw NPE. `computeIfAbsent` callback returning null does not insert; `compute` and `merge` callbacks returning null remove existing mappings. `keySet` view supports `remove` but not default `add`. The weak iterator raises no CME, yet is not asserted by seen key count. Counter `merge` totals 8000 from 4 workers × 2000 operations, and `main` awaits all Futures before reading.

## 19. Runnable Java 8: LongAdder and keySet(mappedValue)

Create the file **ConcurrentMapJava8Demo.java**:

~~~java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.LongAdder;

public class ConcurrentMapJava8Demo {
    public static void main(String[] args) throws Exception {
        ConcurrentHashMap<String, LongAdder> frequencies =
                new ConcurrentHashMap<>();
        final int workers = 4;
        final int repeats = 3000;
        ExecutorService executor = Executors.newFixedThreadPool(workers);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> futures = new ArrayList<Future<?>>();
        try {
            for (int i = 0; i < workers; i++) {
                futures.add(executor.submit(() -> {
                    try {
                        start.await();
                    } catch (InterruptedException exception) {
                        Thread.currentThread().interrupt();
                        throw new RuntimeException(exception);
                    }
                    for (int n = 0; n < repeats; n++) {
                        frequencies.computeIfAbsent("click",
                                key -> new LongAdder()).increment();
                    }
                }));
            }
            start.countDown();
            for (Future<?> task : futures) {
                task.get();
            }
        } finally {
            executor.shutdown();
        }
        System.out.println("click count: " +
                frequencies.get("click").sum());
        System.out.println("missing key get null: " +
                (frequencies.get("missing") == null));
        System.out.println("contains click: " +
                frequencies.containsKey("click"));

        ConcurrentHashMap<String, Boolean> flags = new ConcurrentHashMap<>();
        Set<String> active = flags.keySet(Boolean.TRUE);
        active.add("feature-A");
        System.out.println("mapped key set: " + flags.get("feature-A"));
        active.remove("feature-A");
        System.out.println("removed from map: " +
                !flags.containsKey("feature-A"));

        Map<String, String> snapshot = new TreeMap<String, String>();
        snapshot.put("z", "end");
        snapshot.put("a", "start");
        System.out.println("sorted snapshot keys: " + snapshot.keySet());
    }
}
~~~

Run command (compiled targeting Java 8):

~~~bash
javac ConcurrentMapJava8Demo.java
java ConcurrentMapJava8Demo
~~~

**Stdout:**

~~~text
click count: 12000
missing key get null: true
contains click: true
mapped key set: true
removed from map: true
sorted snapshot keys: [a, z]
~~~

The program uses 4 workers × 3000 `LongAdder.increment` calls. **`LongAdder.sum()` is not an atomic snapshot during updates**; output is deterministic here because `main` waits for `Future.get()` on all tasks. `keySet(Boolean.TRUE)` allows `add` and writes `TRUE` into the map, unlike default `keySet()`.

## 20. Snapshots and exports: ordering differs from consistency

~~~java
Map<String, Integer> sortedCopy = new TreeMap<>(map);
sortedCopy.forEach((key, value) ->
        System.out.println(key + "=" + value));
~~~

This is an illustrative snippet inside a method where `map` is the source `Map`.

**What `sortedCopy` solves:** key ordering of the copied data. **What it does not automatically solve:** whether the copied entries form a consistent transactional state at a single instant if writers continue modifying the map.

**`Map.copyOf(map)`** (Java 10+) creates an unmodifiable copy per contract, yet does not stop writers on the source, promises no specific iteration order, and rejects null keys/values.

When an auditable point-in-time state is needed, the application must use quiescence, versioned immutable state, database transactions, or an explicit synchronization protocol. Never call copy/sort and label the result an atomic snapshot.

## 21. Bulk operations and processing order

CHM offers bulk operations such as **forEach, search, and reduce**, including overloads accepting `parallelismThreshold`. Oracle documentation emphasizes they can be useful on concurrent maps, yet **must not depend on element order**.

- Parallel search/reduce callbacks must not rely on traversal order.
- The combining function in `reduce` should be **associative and commutative** when results must not depend on splitting/parallel execution.
- `search` may return any non-null result found, **not the "first element by key."**
- In some functions, returning null means no result / exclude from reduction, not that the map stores null values.
- Parallelism is not guaranteed faster on small maps due to overhead.
- An aggregated result while writers update reflects per-element observations, typically not a whole-map atomic snapshot.

If you want top N by a deterministic criterion, define an explicit comparator and process the observed dataset under an appropriate snapshot policy.

## 22. Checklist to prevent production bugs

**Ordering:** do you need insertion order, sorted keys, or just stable display? CHM provides neither insertion nor sorted order on its own. Sort results or use `ConcurrentSkipListMap`/proper ordering design.

**Null:** can inputs be null? Do `compute`/`merge` callbacks returning null accidentally remove or fail to insert mappings? Are non-null values expressing all business states clearly?

**Map contract:** are key `equals`/`hashCode` stable? Are two `Map`s compared by mappings rather than order? Are `keySet`, `values`, and `entrySet` treated as live views with awareness of `remove` effects?

**Concurrency:** are there `get`-then-`put` snippets prone to lost updates? Are per-key atomic `compute`/`merge` semantics right? Is `size`/`isEmpty` mistaken for a worker-done signal? Can `Future`/latches replace `sleep`?

**Snapshot:** are copy/sort results understood as observed data rather than transactions? If multi-key consistency is required, is a dedicated mechanism in place?

**Value:** if values are mutable, are they safe when multiple threads mutate them? Do you need immutable keys/values or an internal concurrent collection?

## 23. Exercises with answers

**1.** `map.put("x",null)` on `ConcurrentHashMap`? — **`NullPointerException`**.

**2.** Does `map.get("x")==null` mean `x→null`? — **No**. The read found no mapping, though a writer may update right afterward.

**3.** Do `put("c")`, `put("a")`, `put("b")` promise `keySet` is `c,a,b`? — **No**; explicit ordering must be defined separately.

**4.** Are a `ConcurrentHashMap` and a `LinkedHashMap` with identical mappings but different display order `equals`? — **Yes**, when mappings match and are quiescent.

**5.** `computeIfAbsent` callback returns null? — **Inserts no mapping**.

**6.** `compute` callback returns null on a key with a mapping? — **Removes the mapping**.

**7.** `merge` callback returns null when key already exists? — **Removes the mapping**; when absent, `merge` uses the incoming value.

**8.** Is `keySet().add(key)` allowed? — **No**, `UnsupportedOperationException`; `keySet(mappedValue)` is a different view.

**9.** Do weakly consistent iterators see every new key? — **No guarantee**; they are not snapshots.

**10.** Is `map.size()==0` enough to prove all workers finished? — **No**, a completion protocol is required.

**11.** Is an `ArrayList` value automatically thread-safe because it sits inside CHM? — **No**.

**12.** Does `new TreeMap<>(chm)` create an atomic snapshot while writers keep running? — **No**, only a sorted copy of observed data.

**13.** Are two per-key atomic updates a two-key transaction? — **No**, multi-key invariants need separate synchronization.

**14.** Why did the counter equal 8000? — 4 workers × 2000 atomic `merge`s, and `main` awaited all `Future.get()` calls before reading.

## 24. Summary and current Oracle documentation

**10 principles:**

1. **`ConcurrentHashMap` does not guarantee iteration order** by insertion, key, or hash.
2. **Forbids null keys/values**; `get` returns null when the read finds no mapping.
3. **`Map.equals/hashCode` are independent of traversal order**; keys need stable `hashCode/equals`.
4. **`computeIfAbsent` returning null writes no mapping**, whereas `compute`/`merge` remapping returning null can remove mappings.
5. **`putIfAbsent`/`compute`/`merge` are atomic at the key level**, not multi-key transactions.
6. **`keySet`/`values`/`entrySet` are backed views**, not copies; default `keySet` allows remove, not add.
7. **Weakly consistent iterators** do not throw CME on concurrent updates, yet provide no atomic snapshot.
8. **`size`/`isEmpty`/`mappingCount`** do not replace coordination across workers.
9. **Sorting results** orders the observed data without guaranteeing whole-map consistency.
10. **Mutable values must protect themselves**; a thread-safe map does not resolve races inside values.

**Official Java SE 25 documentation currently supported:**

- ConcurrentHashMap: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html
- ConcurrentMap: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentMap.html
- Map: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html
- HashMap: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HashMap.html
- LinkedHashMap: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashMap.html
- ConcurrentSkipListMap: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html
- LongAdder: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html

**Version:** CHM has existed since before Java 8, yet every method covered in this lesson still applies. The main example ran on Java 17; the second example compiled targeting Java 8. `Map.copyOf` mentioned is marked Java 10+, not to be confused with Java 8.
