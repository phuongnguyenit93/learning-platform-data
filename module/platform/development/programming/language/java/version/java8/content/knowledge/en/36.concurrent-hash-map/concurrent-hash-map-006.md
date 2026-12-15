# ConcurrentHashMap: newKeySet and keySet with Default Mapped Value

## 1. Why does `ConcurrentHashMap` have APIs for key sets?

`ConcurrentHashMap<K,V>` is a map supporting concurrent operations. Sometimes we **only need to know whether a key is present** without attaching meaningful per-key data. Examples: seen IDs, in-progress jobs, enabled flags, registered members, or codes requiring deduplication across multiple threads.

You can use a concurrent `Set<K>` instead of manually managing `ConcurrentHashMap<K,Boolean>` every time. Since **Java 8**, `ConcurrentHashMap` provides factories and key views for this:

- `ConcurrentHashMap.newKeySet()` — creates a **new concurrent set**, backed by an internal map from keys to `Boolean.TRUE`.
- `ConcurrentHashMap.newKeySet(initialCapacity)` — same as above, with an initial capacity hint.
- `existingMap.keySet()` — obtains a **live view** of keys in an existing map, **allowing reads/removals but disallowing additions through the view** because it does not know which value to put.
- `existingMap.keySet(mappedValue)` — also a live view of that map, yet **allows adding keys** by mapping **new** keys to the chosen `mappedValue`.

The highlight of this lesson is the **default mapped value**: it is the value used when calling `add`/`addAll` via `KeySetView`, **not** a default value returned by `Map.get`, **not** a mechanism that overwrites existing keys, and **not** a property that changes all values in the map.

### 1.1. One-minute example

```java
Set<String> online = ConcurrentHashMap.newKeySet();

online.add("alice"); // true: newly added
online.add("alice"); // false: already present
online.contains("alice"); // true
online.remove("alice"); // true
```

This is a **method-body snippet**, requiring `import java.util.Set;` and `import java.util.concurrent.ConcurrentHashMap;`. Checking/inserting keys runs on the concurrent data structure without wrapping the whole `Set` in an external `synchronized` lock just to call `add`.

And if you already have a map storing roles:

```java
ConcurrentHashMap<String, String> members =
    new ConcurrentHashMap<>();
members.put("alice", "ADMIN");

Set<String> keysOnly = members.keySet();
// keysOnly.add("bob"); // UnsupportedOperationException.

Set<String> keysWithDefault = members.keySet("PENDING");
keysWithDefault.add("bob");
// members.get("bob") equals "PENDING".
// members.get("alice") is still "ADMIN".
```

Both views reference **the same `members` map**, so changes on one side appear on the other.

## 2. API overview and decisive differences

| Creation call | New map or existing map? | `add(k)`? | Value for new key | `remove(k)`? |
| --- | --- | --- | --- | --- |
| `ConcurrentHashMap.newKeySet()` | **New internal map** | Yes | `Boolean.TRUE` | Yes |
| `ConcurrentHashMap.newKeySet(n)` | **New map**, with sizing hint | Yes | `Boolean.TRUE` | Yes |
| `map.keySet()` | View of **existing map** | **No**; throws `UnsupportedOperationException` | No default | Yes |
| `map.keySet(v)` | View of **existing map** | Yes | `v`, must be non-null | Yes |

All four are APIs **introduced in Java 8 and still maintained**. The return type is `ConcurrentHashMap.KeySetView<K,V>` (or assignable to the `Set<K>` interface). `KeySetView` implements `Set` and additionally provides `getMap()` and `getMappedValue()`.

**The most important distinction:** `newKeySet` is a set with its **own backing map**, whereas `map.keySet(...)` is **a view over the data of an existing map**. If you create a standalone set, do not assume it shares state with any other `ConcurrentHashMap` variable.

### 2.1. Do not confuse `map.keySet()` with `map.keySet(value)`

Both originate from **one map**, both see its keys, and both can remove mappings. However, the **no-argument** version does not know how to construct a value for an added key, so the API intentionally rejects `add`/`addAll`. The **argument-taking** version uses the same `mappedValue` for new keys added via that view.

This difference comes from the **API contract**, not thread count, not an empty map, and not because `Set` in general disallows `add`. Having existing values for some keys in the map does not suddenly tell `keySet()` what value fits a new key.

## 3. `ConcurrentHashMap.newKeySet()`: an independent concurrent Set

Abbreviated signature:

```java
static <K> ConcurrentHashMap.KeySetView<K, Boolean> newKeySet()
```

This factory creates a new `KeySetView<K,Boolean>` backed by **its own `ConcurrentHashMap<K,Boolean>`**. When adding an element with `add(k)`, key `k` is mapped to `Boolean.TRUE`. When removing an element with `remove(k)`, the corresponding mapping is removed from the internal map.

```java
ConcurrentHashMap.KeySetView<String, Boolean> visited =
    ConcurrentHashMap.newKeySet();

boolean first = visited.add("article-7"); // true
boolean again = visited.add("article-7"); // false
boolean present = visited.contains("article-7"); // true
Boolean internal = visited.getMap().get("article-7");
// Boolean.TRUE
```

If you do not need the extended view APIs, you can declare the variable as `Set<String>`:

```java
Set<String> ids = ConcurrentHashMap.newKeySet();

ids.add("A");
ids.add("B");
ids.remove("A");
```

**Choose `newKeySet` when:** your goal is a concurrent set storing **key presence** and there is no existing map holding meaningful values.

### 3.1. Creating multiple sets creates different backing maps

```java
Set<String> first = ConcurrentHashMap.newKeySet();
Set<String> second = ConcurrentHashMap.newKeySet();

first.add("A");
// second.contains("A") == false.
```

Two sets do not automatically share data. If multiple components need concurrent access to the **same** set, pass that shared set instance (via dependency injection, constructor, or a safely published holder), rather than calling the factory per request and expecting sets to share keys.

### 3.2. Internal value `Boolean.TRUE` can be inspected via `getMap()`

`KeySetView.getMap()` returns **the actual backing `ConcurrentHashMap`**, not a copy:

```java
ConcurrentHashMap.KeySetView<String, Boolean> set =
    ConcurrentHashMap.newKeySet();

set.add("A");
ConcurrentHashMap<String, Boolean> backing = set.getMap();
Boolean value = backing.get("A"); // true
```

Do not arbitrarily mutate the backing map to store `Boolean.FALSE` if you want the **entire structure to represent a pure set**. Otherwise `set.contains("A")` will still return `true` even though the map holds `Boolean.FALSE`, because `KeySetView` only checks **whether the key exists**, not whether the value equals true.

Do not call `getMap()` in use cases that only need `add`, `contains`, and `remove`. Keeping access to the backing map narrow helps preserve data invariants.

## 4. `newKeySet(initialCapacity)`: a sizing hint, not a cap

Signature:

```java
static <K> ConcurrentHashMap.KeySetView<K, Boolean>
    newKeySet(int initialCapacity)
```

`initialCapacity` is an **estimate of the initial element count** helping the implementation size memory appropriately. It does **not** cap the maximum number of keys and does **not** specify a thread count or mandatory shard count.

```java
Set<String> largeSet = ConcurrentHashMap.newKeySet(1_024);
largeSet.add("job-01");
// Still allows adding more than 1024 elements.
```

Points to remember:

- Negative values are rejected with `IllegalArgumentException`.
- Large values can increase initial memory allocation overhead; do not pick a huge number "just to be safe."
- The map can grow when the element count exceeds the initial estimate.
- Internal allocation/buckets/resizing are **implementation details** that vary across JDKs; do not design around Java 7-era assumptions like "one segment per thread."

For most small and medium sets, `newKeySet()` is clear enough; use the hint when you have a **reliable size estimate** and observed performance benefits.

## 5. `map.keySet()`: existing view, allows removal but not addition

For a map with per-key values, `keySet()` returns a `KeySetView<K,V>` **directly linked** to that map:

```java
ConcurrentHashMap<String, Integer> counters =
    new ConcurrentHashMap<>();

counters.put("A", 10);
counters.put("B", 20);

ConcurrentHashMap.KeySetView<String, Integer> keys =
    counters.keySet();

keys.contains("A");      // true
keys.remove("B");        // true
counters.containsKey("B"); // false
```

This is a **live (backed) view**: it directly reflects `put`/`remove` operations on the map. Removing a key through the view actually removes the **entire corresponding mapping** from the map; it does not merely "hide the key from a display list."

### 5.1. Why is `add` unsupported?

`Set.add(K)` only supplies a key, with no value. On a `ConcurrentHashMap<String, Integer>`, when calling `keys.add("C")`, what should the value of `"C"` be? There is no basis to invent `0`, `null`, or any other number.

Therefore:

```java
ConcurrentHashMap<String, Integer> counters =
    new ConcurrentHashMap<>();
Set<String> keys = counters.keySet();

try {
    keys.add("C");
} catch (UnsupportedOperationException expected) {
    // Expected per contract: no mapped value to allow additions.
}
```

Do not work around this with `counters.put("C", null)`: `ConcurrentHashMap` **does not support null keys or null values**. If you want the map to assign a default when adding keys via a set, choose a **meaningful non-null value** and use `keySet(mappedValue)`.

### 5.2. `getMappedValue()` identifies whether additions are supported

```java
ConcurrentHashMap<String, String> map =
    new ConcurrentHashMap<>();
ConcurrentHashMap.KeySetView<String, String> plain =
    map.keySet();

// plain.getMappedValue() == null
```

Here `null` signals that **the view has no default value for additions**. It does not mean the map contains a null mapping, nor does it mean `getMap()` returns null.

### 5.3. Removals affect the map accordingly

`keySet()` supports `Set` removal operations such as `remove`, `Iterator.remove`, `removeAll`, `retainAll`, and `clear`. When using a view purely to display/traverse keys, avoid calling these methods inadvertently because they **delete data from the underlying map**.

If you need a key set to manipulate independently without affecting the map, create a **copy** in an appropriate structure. When copying from a map undergoing concurrent updates, remember the iterator may yield weakly consistent contents; copying in one line does not automatically produce an atomic snapshot.

## 6. `map.keySet(mappedValue)`: adding keys with a shared value

Abbreviated signature:

```java
ConcurrentHashMap.KeySetView<K,V> keySet(V mappedValue)
```

This method creates a view of **the map on which it is called**, yet besides reading and removing, it permits **adding keys** by using `mappedValue` for **mappings that do not yet exist**.

```java
ConcurrentHashMap<String, String> status =
    new ConcurrentHashMap<>();
status.put("alice", "ACTIVE");

ConcurrentHashMap.KeySetView<String, String> pending =
    status.keySet("PENDING");

boolean inserted = pending.add("bob"); // true
String bob = status.get("bob");        // "PENDING"

boolean existing = pending.add("alice"); // false
String alice = status.get("alice");      // "ACTIVE"
```

Here, `"PENDING"` is the **value used for new insertions via the view**, not a setting that alters all values in the map:

- Adding `"bob"` creates a new mapping `bob → PENDING`.
- `"alice"` already has value `"ACTIVE"`. `add("alice")` does not overwrite it with `"PENDING"`.
- `pending.contains("alice")` still returns true, because the set checks **key presence**, not filtering by value.
- If other code runs `status.put("bob","ACTIVE")`, `pending.contains("bob")` remains true and `status.get("bob")` becomes `"ACTIVE"`.
- Calling `pending.remove("alice")` removes the `"alice"` mapping, **even though its value does not equal `"PENDING"`**.

### 6.1. `mappedValue` must be non-null

`map.keySet(null)` throws `NullPointerException` because `ConcurrentHashMap` does not accept null values. Likewise, `set.add(null)` is unsupported because null keys are forbidden.

```java
ConcurrentHashMap<String, String> map =
    new ConcurrentHashMap<>();

// Invalid:
 // map.keySet(null);       // NullPointerException
 // map.keySet("NEW").add(null); // NullPointerException
```

The two commented lines intentionally illustrate **what not to run**. If your domain must represent "no value yet," use a meaningful **non-null** enum/sentinel or design a result model; never use null directly inside `ConcurrentHashMap`.

### 6.2. Multiple views with different defaults can coexist on the same map

```java
ConcurrentHashMap<String, String> map =
    new ConcurrentHashMap<>();

Set<String> pending = map.keySet("PENDING");
Set<String> active = map.keySet("ACTIVE");

pending.add("alice"); // alice -> PENDING
active.add("bob");     // bob -> ACTIVE
active.add("alice");   // false, alice remains PENDING
```

Both views see **both alice and bob**; one does not filter for `PENDING` and the other for `ACTIVE`. The default only determines **the value when adding an absent key**. If you need "the set of keys whose value is PENDING," filter `entrySet()` by value at read time or maintain a secondary index under a consistency policy.

## 7. What does `KeySetView.add(k)` do for new vs. existing keys?

`KeySetView.add(k)` on an addition-capable view follows **set semantics**:

- Returns `true` if the operation changed the key set by **inserting a new key**.
- Returns `false` if the key was already present when the operation resolved, even if the value stored in the map **differs from `mappedValue`**.
- Inserting a new key uses the configured mapped value, so the caller does not pass a value on each `add`.
- On `keySet()` **without a default**, `add` throws `UnsupportedOperationException`.
- On `newKeySet()`, the mapped value corresponds to `Boolean.TRUE`.

An error-prone example:

```java
ConcurrentHashMap<String, Boolean> flags =
    new ConcurrentHashMap<>();
flags.put("enabled", Boolean.FALSE);

Set<String> enabledKeys = flags.keySet(Boolean.TRUE);

boolean changed = enabledKeys.add("enabled"); // false
Boolean stored = flags.get("enabled");        // false
boolean present = enabledKeys.contains("enabled"); // true
```

**Do not** use `flags.keySet(true).add("enabled")` to *turn on* a flag that is already `false`. It only inserts the key **if absent**; it does not update existing values.

If you need to flip `false → true`, use a map API with value semantics:

```java
flags.put("enabled", Boolean.TRUE);

// Or conditional update matching the old value:
boolean changedOnlyIfFalse =
    flags.replace("enabled", Boolean.FALSE, Boolean.TRUE);
```

In the two-line snippet above, `replace` returns `false` if the mapping is no longer `false`. Choose `put` or `replace`/`compute`/`merge` per your update contract; do not force `Set.add` to modify values.

### 7.1. `add` means atomic membership, not an external transaction

When two threads concurrently call `set.add("A")` on the same concurrent set where `"A"` is initially absent:

```text
Thread T1: set.add("A") ───┐
                          ├── only one key insertion wins
Thread T2: set.add("A") ───┘
Result: one call returns true, the other returns false
```

**Which thread wins is unpredictable.** Two threads cannot simultaneously make the same key "newly added for the first time" twice under set semantics. This is useful for **in-process** deduplication when data and the set are shared properly.

However, this does **not** guarantee an external action (DB write, money transfer, sending email) runs **exactly once** across processes, restarts, or mid-way failures. With `if (set.add(id)) { publishMessage(id); }`, an error after `add` and before `publish` can leave the task incomplete while retries get skipped. Systems with critical side effects need system-wide idempotency keys/transactions/outboxes.

### 7.2. `addAll` is not a monolithic transaction

`addAll(Collection<? extends K>)` adds each element as if calling `add` and returns a boolean indicating whether the collection changed. With multiple threads, elements can be observed/contended **key by key**; there is no guarantee the entire list appears as **one atomic commit**.

```java
Set<String> names = ConcurrentHashMap.newKeySet();
boolean changed = names.addAll(Arrays.asList("A", "B", "C"));
// changed == true when the set starts empty.
```

This snippet requires importing `Arrays`, `Set`, and `ConcurrentHashMap`. If an element is null or an operation fails, do not assume prior elements are automatically rolled back. If the application needs "all or nothing," design an independent transaction/synchronization mechanism.

## 8. Live view: changes via map and via set are mutually visible

Both `map.keySet()` and `map.keySet(mappedValue)` are **backed by the map**. Therefore:

```java
ConcurrentHashMap<String, String> map =
    new ConcurrentHashMap<>();
Set<String> view = map.keySet("NEW");

map.put("a", "OLD");
boolean seen = view.contains("a"); // true

view.add("b");
String newValue = map.get("b");     // "NEW"

map.remove("a");
boolean gone = !view.contains("a"); // true
```

The view is not captured once when `keySet` is called. If multiple threads update the map, the view likewise observes **live changing data** with no fixed iteration order.

### 8.1. `getMap()` returns the backing map, not a clone

```java
ConcurrentHashMap<String, Integer> map =
    new ConcurrentHashMap<>();
ConcurrentHashMap.KeySetView<String, Integer> view =
    map.keySet(0);

boolean sameObject = (view.getMap() == map); // true
Integer defaultForAdd = view.getMappedValue(); // 0
```

`getMap()` is useful for inspecting/testing which map backs the view. If your API should only let consumers inspect a set, **do not carelessly expose `getMap()`** or a view with `clear/remove` permissions to untrusted code. This is not a read-only facade.

### 8.2. `getMappedValue()` is only the default on addition

A key-view with default `"PENDING"` may contain keys whose values are `"ACTIVE"`, `"FAILED"`, or `"DONE"`. `getMappedValue() == "PENDING"` does not mean all entries in the map map to `"PENDING"`.

Similarly, `getMappedValue() == null` on a view from `keySet()` means **additions are unsupported**; no null mapping exists.

### 8.3. Creating a view does not alter existing mappings

```java
ConcurrentHashMap<String, String> map =
    new ConcurrentHashMap<>();
map.put("x", "CUSTOM");

ConcurrentHashMap.KeySetView<String, String> view =
    map.keySet("DEFAULT");

// map.get("x") is still "CUSTOM"; merely creating the view changes nothing.
```

`keySet(mappedValue)` is not `map.replaceAll(...)`. It merely records a rule for **future additions through the view**. If the value is a mutable object shared across every newly added key, all those keys will reference **the same object**, easily causing aliasing bugs. Prefer immutable default values (enums, `Boolean`, immutable `String`) and use map APIs to create per-key values when needed.

## 9. Removing via the set removes the mapping from the map

`newKeySet`, `keySet()`, and `keySet(mappedValue)` all support `Set.remove` and bulk removal operations:

- `remove(key)`: removes **one mapping** by key.
- `Iterator.remove()`: removes the mapping for the element currently being visited by the iterator.
- `removeAll(collection)`: removes keys present in the collection.
- `retainAll(collection)`: retains only keys present in the provided collection.
- `clear()`: removes **all mappings** from the backing map.

**Important pitfall:** With `map.keySet("NEW")`, `view.remove("a")` removes mapping `a` **regardless of what `a`'s current value is**. It does not only remove entries whose value equals `"NEW"`.

```java
ConcurrentHashMap<String, Integer> map =
    new ConcurrentHashMap<>();
map.put("x", 1);
map.put("y", 2);
map.put("z", 3);

Set<String> keys = map.keySet(0);

keys.retainAll(Arrays.asList("x", "z"));
// map no longer has "y", even though y's original value was 2.

keys.clear();
// map becomes empty.
```

If you want to **remove only if the value still equals an expected value**, the right API is `map.remove(key, expectedValue)`:

```java
ConcurrentHashMap<String, String> map =
    new ConcurrentHashMap<>();
map.put("A", "ACTIVE");

boolean removedWrong = map.remove("A", "PENDING"); // false
boolean removedRight = map.remove("A", "ACTIVE");  // true
```

This is useful when multiple threads update a key's status. `view.remove("A")` takes no expected value and could delete a mapping whose value another thread changed between business steps.

### 9.1. Do not expose a view for "read-only" use and lose data accidentally

An API returning `Set<K>` does not guarantee the caller only reads. If it points to `map.keySet()`, calling `clear()` still empties the map. If you need a non-mutating surface, consider `Collections.unmodifiableSet(map.keySet())` — this wrapper blocks mutations **through the wrapper**, while **displayed data remains live** when the map changes elsewhere.

If you need an unchanging snapshot after collection time, build `Collections.unmodifiableSet(new HashSet<>(map.keySet()))` **after writers have stopped**. While the map is still being modified, copying does not promise an instantaneous consistent snapshot because the iterator is weakly consistent.

## 10. Concurrent add: only one call succeeds for the same key

The reason to choose `ConcurrentHashMap.newKeySet()` over a plain `HashSet` shared across threads is its ability to perform core key-set operations using the backing map's thread-safe mechanism.

With:

```java
if (visited.add(taskId)) {
    // This thread added a previously absent key into visited.
    processFirstObservation(taskId);
}
```

This is an architectural snippet; `visited` and `processFirstObservation` are defined by the application. When `add` returns `true`, you know that call transitioned the key from absent to present per the contract at insertion time. Do not manually write:

```java
// Race when two threads both see absent:
if (!visited.contains(taskId)) {
    visited.add(taskId);
    processFirstObservation(taskId);
}
```

Both threads can observe `contains == false` and both enter `processFirstObservation`. Only the boolean returned by a single `add` signals the winner.

### 10.1. Do not infer key order from thread order

`ConcurrentHashMap` does not preserve insertion order like `LinkedHashSet`. Output from `for (String s : concurrentSet)` is not guaranteed to be `A,B,C...`. If ordered logs or tests are needed, collect keys **after writers finish** and sort:

```java
List<String> sorted = new ArrayList<>(concurrentSet);
Collections.sort(sorted);
System.out.println(sorted);
```

This snippet requires `ArrayList`, `Collections`, `List`, and an existing `concurrentSet`. Sorting provides **stable presentation** without changing the unordered nature of the set.

### 10.2. Do not equate an in-JVM set with a global deduplication system

If two backend instances hold **two** separate `newKeySet()`s, both can receive `true` when adding the same task ID. If the application restarts, RAM sets lose their data. If deduplication across processes or persistence across restarts is required, use unique constraints, distributed locks/conditional writes, or a domain idempotency store.

`ConcurrentHashMap.newKeySet` works well **within a single JVM**, not by itself as a distributed store.

## 11. Traversing `KeySetView`: weakly consistent, not a snapshot

The iterator and spliterator of `ConcurrentHashMap.KeySetView` are **weakly consistent**:

- They can traverse while other threads add/remove without following `HashMap`'s traditional fail-fast iterator model.
- They **may or may not** reflect concurrent changes; do not assume traversal sees the exact data "at the start" or "at the end."
- Element order is not guaranteed.
- An iteration does not represent an **atomic snapshot** of the entire map.
- `Spliterator` reports `CONCURRENT`, `DISTINCT`, and `NONNULL` characteristics for keys.

Example:

```java
ConcurrentHashMap.KeySetView<String, Boolean> keys =
    ConcurrentHashMap.newKeySet();
keys.add("A");
keys.add("B");

// Another thread may continue calling keys.add("C") during traversal.
for (String key : keys) {
    // Do not rely on seeing exactly A, B, or C
    // if concurrent updates are still occurring.
}
```

This is an illustrative snippet. It is not a recommendation to write an empty loop in production; in practice you process each key while accepting the visibility model of a mutating set.

### 11.1. `size`, `mappingCount`, and checks during concurrent updates

`Set.size()`, `map.mappingCount()`, and iteration results can change while threads are updating. `mappingCount()` returns `long` and suits very large maps, yet during concurrent updates the count may only be an **estimate at a point in time**.

If you need "exactly N tasks processed before ending the batch," synchronize the **batch lifecycle** via `Future.get`, `CountDownLatch`, `Phaser`, transactions, or a work-completion mechanism; do not treat `keys.size() == N` as proof that all side effects finished.

### 11.2. `Stream`, `parallelStream`, and bulk operations

You can call `stream()` and `parallelStream()` on `Set`, but do not use streams to create a **consistent snapshot** while the map is updating. When processing needs per-key accuracy, use appropriate concurrent APIs and define clear win/loss conditions.

`ConcurrentHashMap` also provides bulk operations `forEach`, `search`, and `reduce` for concurrent data processing. They do not turn iterators into transactional snapshots and are unnecessary for simple set-membership checks. Never use `parallelStream` merely because a set is "concurrent": weigh CPU cost, side effects, executor contention, and data size.

## 12. Null, equals/hashCode, and key types

`ConcurrentHashMap` **forbids null keys and null values**. Therefore:

- `newKeySet().add(null)` throws `NullPointerException`.
- `map.keySet(null)` throws `NullPointerException` immediately when creating the view.
- `view.contains(null)` and `view.remove(null)` must not be used either.
- `newKeySet(-1)` throws `IllegalArgumentException` due to negative capacity.

### 12.1. Membership is based on `equals` and `hashCode`

The set maps elements using the map's key definition. With a custom class:

```java
final class JobKey {
    private final String id;

    JobKey(String id) {
        this.id = id;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof JobKey)) return false;
        JobKey that = (JobKey) other;
        return id.equals(that.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
```

This is a **class snippet** without `main`. Two keys with the same `id` count as the same set member; do not rely on `==` identity when the business key is value-based. Ensure `id` is non-null via constructor/data contracts.

### 12.2. Do not mutate hash-affecting fields after adding

If a key contains a mutable field affecting `equals`/`hashCode`, changing it after `set.add(key)` can prevent `contains`/`remove` from locating the old mapping as expected. This is a general rule for hash-based collections, and even harder to debug with multiple threads.

Prefer immutable keys (such as `String`, an immutable ID class, or `record` if the project uses Java 16+; `record` **does not exist in Java 8**). For multi-field key objects, clearly specify which fields determine business identity.

## 13. Shared default value: when appropriate and when dangerous?

`keySet(mappedValue)` is appropriate when **every new key added via the view can share a single value**. That value is typically:

- `Boolean.TRUE` for pure membership sets.
- An enum such as `Status.NEW` when every new key starts in `NEW` state.
- An immutable `String` like `"PENDING"` in illustrative examples.
- An immutable marker object safely shareable per clear domain rules.

**Inappropriate** when each new key needs a distinct value, such as an independent `UserSession`, a fresh creation timestamp, a counter, or an unshareable mutable object.

### 13.1. Use `putIfAbsent` or `computeIfAbsent` for per-key values

```java
ConcurrentHashMap<String, Integer> attempts =
    new ConcurrentHashMap<>();

Integer first = attempts.putIfAbsent("A", 0);
// If A is absent, puts A -> 0.

Integer current = attempts.computeIfAbsent("B",
    key -> calculateInitialValue(key));
```

This is a **snippet** requiring an application-provided `calculateInitialValue(key)` method. When values are computed per key, `computeIfAbsent` with a mapping function fits better than `keySet(sameValue).add(key)`. With maps holding mutable objects or atomic counters, still account for lifecycle, atomic updates, and mapping function cost/side effects.

### 13.2. Different values in the map? The view still sees every key

```java
ConcurrentHashMap<String, String> map =
    new ConcurrentHashMap<>();
map.put("a", "ACTIVE");
map.put("b", "FAILED");

Set<String> pendingAdder = map.keySet("PENDING");

// pendingAdder.contains("a") and contains("b") are both true.
// pendingAdder.add("c") adds c -> PENDING.
```

The variable name `pendingAdder` emphasizes this is an **addition-capable view with a default**, not a `Set` containing only keys with status `PENDING`. To query "all keys with status PENDING," filter entries by value or maintain a suitable index. When the map mutates concurrently, interpret filtered results under non-snapshot semantics.

## 14. Complete program: all three APIs and concurrent additions

The following example uses **only APIs available since Java 8**, and still compiles/runs on modern JDKs. It tests `newKeySet()`, `newKeySet(int)`, `keySet()`, `keySet(V)`, `getMappedValue`, `getMap`, preserving existing values, null handling, removals through views, and three workers concurrently adding overlapping keys.

For deterministic output, the program **sorts keys before printing** and **waits for all worker `Future`s to finish** rather than relying on thread ordering. The test does not use `Thread.sleep` to guess results.

Create the file **ConcurrentKeySetDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.List;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class ConcurrentKeySetDemo {
    static String sorted(Collection<String> keys) {
        List<String> result = new ArrayList<>(keys);
        Collections.sort(result);
        return result.toString();
    }

    public static void main(String[] args) throws Exception {
        ConcurrentHashMap.KeySetView<String, Boolean> independent =
            ConcurrentHashMap.newKeySet();
        System.out.println("newKeySet default: " +
            independent.getMappedValue());
        System.out.println("newKeySet add A: " + independent.add("A"));
        System.out.println("newKeySet add A again: " + independent.add("A"));
        System.out.println("newKeySet contains A: " + independent.contains("A"));
        System.out.println("newKeySet backing A: " + independent.getMap().get("A"));

        Set<String> sized = ConcurrentHashMap.newKeySet(32);
        sized.add("capacityHint");
        System.out.println("sized set contains: " + sized.contains("capacityHint"));

        ConcurrentHashMap<String, String> map = new ConcurrentHashMap<>();
        map.put("alice", "OWNER");
        map.put("bob", "REVIEWER");
        ConcurrentHashMap.KeySetView<String, String> plain = map.keySet();
        System.out.println("plain mappedValue is null: " +
            (plain.getMappedValue() == null));
        boolean cannotAdd = false;
        try {
            plain.add("carol");
        } catch (UnsupportedOperationException expected) {
            cannotAdd = true;
        }
        System.out.println("plain add unsupported: " + cannotAdd);

        ConcurrentHashMap.KeySetView<String, String> pending =
            map.keySet("PENDING");
        System.out.println("mapped view default: " +
            pending.getMappedValue());
        System.out.println("mapped view same map: " +
            (pending.getMap() == map));
        System.out.println("add carol: " + pending.add("carol"));
        System.out.println("carol value: " + map.get("carol"));
        System.out.println("add alice again: " + pending.add("alice"));
        System.out.println("alice unchanged: " + map.get("alice"));
        System.out.println("addAll change: " +
            pending.addAll(Arrays.asList("dave", "erin")));
        System.out.println("after addAll keys: " + sorted(map.keySet()));
        System.out.println("dave value: " + map.get("dave"));

        map.put("frank", "ACTIVE");
        System.out.println("view sees direct put: " + pending.contains("frank"));
        System.out.println("view remove bob: " + pending.remove("bob"));
        System.out.println("map removed bob: " + !map.containsKey("bob"));
        System.out.println("plain view remove frank: " + plain.remove("frank"));
        System.out.println("map removed frank: " + !map.containsKey("frank"));

        ConcurrentHashMap<String, Boolean> flags = new ConcurrentHashMap<>();
        flags.put("disabled", Boolean.FALSE);
        ConcurrentHashMap.KeySetView<String, Boolean> enable =
            flags.keySet(Boolean.TRUE);
        System.out.println("existing false add result: " + enable.add("disabled"));
        System.out.println("existing false remains: " + flags.get("disabled"));

        boolean nullMappedRejected = false;
        try {
            map.keySet(null);
        } catch (NullPointerException expected) {
            nullMappedRejected = true;
        }
        System.out.println("null mappedValue rejected: " + nullMappedRejected);
        boolean nullKeyRejected = false;
        try {
            independent.add(null);
        } catch (NullPointerException expected) {
            nullKeyRejected = true;
        }
        System.out.println("null key rejected: " + nullKeyRejected);

        ConcurrentHashMap<String, Integer> deletion = new ConcurrentHashMap<>();
        deletion.put("x", 1);
        deletion.put("y", 2);
        deletion.put("z", 3);
        Set<String> deletionView = deletion.keySet(0);
        System.out.println("retainAll changed: " +
            deletionView.retainAll(Arrays.asList("x", "z")));
        System.out.println("after retainAll: " + sorted(deletion.keySet()));
        deletionView.clear();
        System.out.println("clear removes map mappings: " + deletion.isEmpty());

        final Set<String> concurrentKeys = ConcurrentHashMap.newKeySet();
        ExecutorService executor = Executors.newFixedThreadPool(3);
        CountDownLatch start = new CountDownLatch(1);
        try {
            String[][] batches = {
                {"A", "B", "C"},
                {"B", "C", "D"},
                {"A", "D", "E"}
            };
            List<Future<Integer>> results = new ArrayList<>();
            for (final String[] batch : batches) {
                results.add(executor.submit(new Callable<Integer>() {
                    public Integer call() throws Exception {
                        start.await();
                        int newlyAdded = 0;
                        for (String key : batch) {
                            if (concurrentKeys.add(key)) {
                                newlyAdded++;
                            }
                        }
                        return newlyAdded;
                    }
                }));
            }
            start.countDown();
            int totalSuccessfulAdds = 0;
            for (Future<Integer> result : results) {
                totalSuccessfulAdds += result.get(10, TimeUnit.SECONDS);
            }
            System.out.println("concurrent distinct keys: " + sorted(concurrentKeys));
            System.out.println("concurrent accepted adds: " + totalSuccessfulAdds);
            System.out.println("concurrent set size: " + concurrentKeys.size());
        } finally {
            start.countDown();
            executor.shutdownNow();
        }
    }
}
```

Compile and run:

```bash
javac --release 8 -encoding UTF-8 ConcurrentKeySetDemo.java
java ConcurrentKeySetDemo
```

If running **directly on JDK 8** without the `--release` flag, use `javac -encoding UTF-8 ConcurrentKeySetDemo.java`; the code only calls Java 8 APIs.

**Exact expected stdout:**

```text
newKeySet default: true
newKeySet add A: true
newKeySet add A again: false
newKeySet contains A: true
newKeySet backing A: true
sized set contains: true
plain mappedValue is null: true
plain add unsupported: true
mapped view default: PENDING
mapped view same map: true
add carol: true
carol value: PENDING
add alice again: false
alice unchanged: OWNER
addAll change: true
after addAll keys: [alice, bob, carol, dave, erin]
dave value: PENDING
view sees direct put: true
view remove bob: true
map removed bob: true
plain view remove frank: true
map removed frank: true
existing false add result: false
existing false remains: false
null mappedValue rejected: true
null key rejected: true
retainAll changed: true
after retainAll: [x, z]
clear removes map mappings: true
concurrent distinct keys: [A, B, C, D, E]
concurrent accepted adds: 5
concurrent set size: 5
```

### 14.1. Result explanation by group

1. **`newKeySet`:** `getMappedValue()` returns `true` because the default value used is `Boolean.TRUE`. First `add("A")` returns `true`, second returns `false`. `getMap().get("A")` confirms the backing map contains `true`.
2. **Initial capacity:** `newKeySet(32)` behaves as a set; `32` is merely a sizing hint, not a maximum element limit.
3. **Plain `keySet()`:** `getMappedValue() == null` and `add("carol")` throws `UnsupportedOperationException`. The map does not invent values for keys.
4. **`keySet("PENDING")`:** the view uses `PENDING` for new keys `carol`, `dave`, `erin`. On `add("alice")`, the existing `OWNER` value stays unchanged.
5. **Liveness:** `map.put("frank","ACTIVE")` makes the view see `frank`; `view.remove("bob")` and `plain.remove("frank")` both remove mappings from the map.
6. **Existing key with value false:** `flags.keySet(Boolean.TRUE)` still contains `disabled` whose value is `false`; `add("disabled")` does not modify that value.
7. **Null forbidden:** `keySet(null)` and `newKeySet.add(null)` both throw `NullPointerException`, caught to print deterministic booleans.
8. **Bulk removals:** `retainAll` keeps `x,z` and removes `y` from the backing map; `clear` removes all mappings of that test map.
9. **Three workers:** each worker receives a list with overlapping keys, totaling `A,B,C,D,E` distinct keys. Each key has **only one `add` returning true**, so total successful adds equal `5` regardless of scheduling. The program waits for all `Future`s before sorting and printing; output does not assume thread order.

## 15. Practical application scenarios

### 15.1. Seen IDs set during parallel processing

```java
Set<String> seen = ConcurrentHashMap.newKeySet();

records.parallelStream().forEach(record -> {
    if (seen.add(record.getId())) {
        process(record);
    }
});
```

This is an architectural snippet; `records` and `process` are defined by the application. The goal is avoiding duplicate processing of two records with the same ID within **a single run**. Verify `process` is thread-safe and order-independent; if side effects matter, add transactions/idempotency rather than assuming `seen.add` guarantees system-wide exactly-once execution. With I/O, `parallelStream` may also not be the optimal executor; consider a resource-bounded pool.

### 15.2. In-flight token set within a service

```java
Set<String> inFlight = ConcurrentHashMap.newKeySet();

boolean claimed = inFlight.add("task-7");
if (claimed) {
    try {
        // Perform the claimed work.
    } finally {
        inFlight.remove("task-7");
    }
}
```

This snippet illustrates an in-process claim. It has an **ownership trap** if tasks retry or if completion/cleanup lags: `remove` does not check the owner, so one worker could remove a key already claimed by another task generation after the key was removed and re-added. When owner/token verification is needed, use a `key → token` map with conditional `remove(key,token)`.

Do not use an in-RAM set as a distributed lock or liveness guarantee across multiple instances.

### 15.3. Registering new keys with a default status

```java
enum State { NEW, RUNNING, DONE }

ConcurrentHashMap<String, State> jobs =
    new ConcurrentHashMap<>();

Set<String> initial = jobs.keySet(State.NEW);

initial.add("job-1");
// jobs.get("job-1") == State.NEW

jobs.replace("job-1", State.NEW, State.RUNNING);
// Conditional update; do not use initial.add("job-1") to change state.
```

This is a snippet inside an appropriate class or method (enums must be declared in a valid scope). `State.NEW` is an explicit default. After the job transitions to `RUNNING` or `DONE`, it **still remains in the set view** because the key still exists. If you want a set exclusively for `NEW` jobs, maintain a separate structure/index or filter entries by value.

### 15.4. Reading keys from a map storing meaningful data

```java
ConcurrentHashMap<String, UserProfile> profiles =
    new ConcurrentHashMap<>();

Set<String> userIds = profiles.keySet();
// Use contains/iterate when you need to inspect existing user IDs.
```

This is an architectural snippet; `UserProfile` is defined by the application. Normally you **should not** use `profiles.keySet(defaultProfile)` if each profile is an independent object, because the shared value would be aliased across keys. To create per-user-ID profiles, use `computeIfAbsent`/`putIfAbsent` with a per-key creation policy.

## 16. Concurrency and performance considerations

### 16.1. Thread-safe does not mean every sequence of operations is atomic

`set.add(k)` is safe under concurrent updates, yet:

```java
if (set.contains(k)) {
    // Another thread may remove(k) before the next line.
    use(k);
}
```

This is an architectural snippet. The `contains` result reflects a point-in-time check, not a lock preserving membership forever. If a multi-step block must be protected, add coordination — such as conditional map updates, a state machine, explicit locks, or a task-ownership protocol.

Similarly, `size()==0` before `add` does not stop another thread from inserting a key; never rely on `if (set.isEmpty())` to run a once-only side effect in a concurrent system.

### 16.2. Map-key views and memory visibility

`ConcurrentHashMap` is designed for concurrent access and provides visibility guarantees for key update/retrieval operations. However, that does not automatically make a mutable object stored as a **value** thread-safe after insertion. If a value is shared across keys or threads continue mutating its internal state, design synchronization/immutability for that object explicitly.

For structures whose meaning is purely key presence, `newKeySet()` uses `Boolean.TRUE`, avoiding allocating complex value objects per key.

### 16.3. Large sizes and holding keys forever

A set storing all seen IDs **never expires entries automatically**, does not self-bound capacity, and can grow indefinitely if keys keep arriving. `newKeySet(initialCapacity)` only hints initial sizing; it applies **no** TTL, LRU, max size, or eviction policy.

If the problem needs a 10-minute deduplication window or a bounded cache, consider a cache with expiration/maximumSize or a timestamped structure with an explicit cleanup policy. Never create `newKeySet` expecting the runtime to reclaim unremoved keys automatically.

### 16.4. When exact statistics or whole snapshots are needed

For end-of-batch statistics, wait for workers to finish before calling `size`/traversing. If you need a consistent snapshot while concurrent writes continue, define a dedicated synchronization or data-versioning mechanism; copying a set through a weakly consistent iterator does not automatically become a transaction.

Never benchmark by guesswork. To compare `ConcurrentHashMap.newKeySet` with another design, use realistic workloads with adequate warm-up and varying contention levels; in Java you can use JMH. Do not assume "concurrent operations are always faster than `HashSet`," since `HashSet` is often better when **there is no cross-thread sharing**.

## 17. Common mistakes to avoid

1. **Calling `map.keySet().add(k)`:** throws `UnsupportedOperationException`. To add via view, use `map.keySet(nonNullDefault).add(k)`.
2. **Assuming `newKeySet()` connects to an existing map:** wrong, the factory creates its **own** backing map; use `map.keySet(...)` to operate on an existing map.
3. **Thinking `keySet(mappedValue)` filters keys whose value equals the default:** wrong, it displays **all keys** in the map.
4. **Thinking `add(existingKey)` overwrites the old value:** wrong, it returns false and keeps the existing mapping.
5. **Using `keySet(true).add(k)` to flip a value from false to true:** wrong; use `put`/`replace`/`compute`.
6. **Passing null as a mapped value or key:** `ConcurrentHashMap` forbids null keys/values.
7. **Confusing `getMappedValue()==null` with a null mapping:** null from this getter means the view does not support additions.
8. **Removing through the view and forgetting the map is affected:** `remove`/`retainAll`/`clear` delete real mappings, not just display filters.
9. **Using `remove(k)` when wanting to delete only a specific value:** may delete state updated by another thread; use `map.remove(k,expectedV)`.
10. **Assuming `addAll` is an atomic transaction:** it adds multiple elements individually without an all-or-nothing guarantee.
11. **Iterating the set and expecting stable ordering:** iterators are weakly consistent, guaranteeing neither insertion order nor snapshots.
12. **Using `contains` then `add` to decide key ownership:** race condition; inspect the boolean returned by `add` directly.
13. **Trusting `size` proves all task side effects finished:** set membership only records keys, not task completion.
14. **Passing a mutable object as a shared `mappedValue`:** multiple keys will alias one object; manage aliasing carefully.
15. **Using mutable keys that change `equals/hashCode` after adding:** membership/removal may fail to find the old key.
16. **Thinking `newKeySet(int)` caps element count:** no, it is only a capacity hint.
17. **Using an in-JVM set to deduplicate across multiple servers:** state is not shared across processes/restarts; use a shared store/transaction.
18. **Letting a cache set retain IDs forever:** no default TTL/eviction, can grow memory continuously.
19. **Exposing a live `KeySetView` as a read-only set:** callers can still invoke `remove`/`clear`. Use a proper facade/wrapper.
20. **Depending on legacy `ConcurrentHashMap` segment internals:** internal implementations change across JDKs; rely only on currently documented concurrency APIs.

## 18. Decision table by use case

| Scenario | Suitable approach | Why |
| --- | --- | --- |
| Just need a new concurrent Set | `ConcurrentHashMap.newKeySet()` | No manual value management needed |
| Expect many keys initially | `newKeySet(initialCapacity)` | Sizing hint, not a hard limit |
| Already have a map, want to inspect keys | `map.keySet()` | Live view; no additions through view |
| Already have a map, add keys with shared value | `map.keySet(defaultValue)` | `add` creates new mappings to default |
| Want to insert into map with distinct per-key values | `putIfAbsent`/`computeIfAbsent` | Can construct values per key |
| Want to change value when key already exists | `put`/`replace`/`compute`/`merge` | `Set.add` does not overwrite |
| Want to remove key regardless of value | `map.keySet().remove(k)` or `map.remove(k)` | Removes mapping by key |
| Remove only if value still matches expected | `map.remove(k,expectedV)` | Protects against concurrent updates |
| Want keys whose value is `PENDING` | Filter `entrySet()` by value, or separate index | `keySet("PENDING")` does not filter |
| Deduplicate IDs within one JVM | `if (set.add(id))` | Only one initial insertion per key |
| Deduplicate across servers/restarts | Database unique key / shared idempotency store | In-RAM set is not shared |
| Traverse for debugging requiring stable output | After writers stop, copy and sort | Set promises no order |
| Key set for a read-only API | Read-only wrapper or copy where appropriate | Live view still permits removals |
| Need consistent whole-map metrics | Batch synchronization or dedicated snapshot mechanism | Iterator/size are not transactions |
| Want keys to expire automatically | TTL/bounded cache with explicit policy | `newKeySet` has no auto-eviction |

## 19. Self-check questions and answers

**1.** What default mapped value does `ConcurrentHashMap.newKeySet()` use?  
**Answer:** `Boolean.TRUE` in a new backing `ConcurrentHashMap<K,Boolean>`.

**2.** Can `map.keySet()` add new keys via `add`?  
**Answer:** No. It throws `UnsupportedOperationException` because it has no default mapped value for additions.

**3.** What does `map.keySet("NEW").add("A")` do if `"A"` is absent?  
**Answer:** Adds mapping `A → NEW` to the map and returns true.

**4.** If `map.get("A") == "ACTIVE"`, does `map.keySet("NEW").add("A")` change it to `NEW`?  
**Answer:** No; `add` returns false and preserves value `ACTIVE`.

**5.** Can two views `map.keySet("NEW")` and `map.keySet("DONE")` partition keys by status?  
**Answer:** No. Both see all keys in the same map; they differ only in the default value **when adding**.

**6.** What does `KeySetView.getMappedValue() == null` indicate?  
**Answer:** The view has no default for `add`, typically a view created by `map.keySet()`, not an entry with a null value.

**7.** Does `KeySetView.getMap()` return a clone or the original map?  
**Answer:** It returns the **actual backing map**; changes through one side affect the other.

**8.** Does `map.keySet("NEW").remove("A")` remove only if the value is still `NEW`?  
**Answer:** No. It removes the mapping by key regardless of current value; use `map.remove("A","NEW")` for conditional removal.

**9.** Why does `keySet(Boolean.TRUE).add("A")` fail to "turn on" key `A` currently mapped to `Boolean.FALSE`?  
**Answer:** The key already exists; `add` checks membership only and does not update values.

**10.** Does `newKeySet(100)` cap the set at 100 elements?  
**Answer:** No, `100` is only an initial capacity hint.

**11.** Are `newKeySet().add(null)` and `map.keySet(null)` valid?  
**Answer:** No, both are rejected with `NullPointerException`.

**12.** Does `KeySetView`'s iterator guarantee seeing every insert made during traversal?  
**Answer:** No. It is weakly consistent and promises neither a snapshot nor all concurrent changes.

**13.** If two threads call `add("X")` concurrently when `X` is initially absent, can both receive true?  
**Answer:** No for inserting that same key; only one call succeeds in creating the new member, assuming no `remove` occurs between the two adds.

**14.** If a thread removes `X` between two `add` calls by other threads, can `add("X") == true` happen more than once over time?  
**Answer:** Yes. Because after removal, `X` is absent again; another `add` can create a new membership. "Once for the first time" applies only **per period without removal**.

**15.** Does `Set.size() == 5` while multiple writers run prove 5 tasks finished processing?  
**Answer:** No. That is only the observed element count, not side-effect completion; await completion / synchronize the workflow.

**16.** If each new key needs its own configuration object, should you use `keySet(sharedMutableObject)` or `computeIfAbsent`?  
**Answer:** Usually `computeIfAbsent` to initialize per key; never accidentally share one mutable object.

**17.** Does `view.clear()` on a view of a map with distinct values leave the original map intact?  
**Answer:** No. It removes all mappings from the backing map.

**18.** Is `addAll` through a view treated as an atomic transaction?  
**Answer:** No. It performs individual additions per the `Collection` contract with no whole-batch transaction guarantee.

**19.** When needing a thread-safe `Set` for seen IDs within the same JVM, what is a concise choice?  
**Answer:** `Set<Id> ids = ConcurrentHashMap.newKeySet();` with `Id` as an appropriate key type.

**20.** When deduplicating across multiple instances and surviving restarts, is `newKeySet` alone enough?  
**Answer:** Not enough. You need a shared storage/coordination mechanism suited to the domain.

## 20. Official API documentation still maintained

The main APIs in this lesson were introduced in **Java 8** and remain supported. There is no reliance on old segment designs or legacy APIs:

- [`ConcurrentHashMap` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): `newKeySet`, `keySet()`, `keySet(mappedValue)`, concurrent updates, nulls, weakly consistent iterators, `mappingCount`.
- [`ConcurrentHashMap.KeySetView` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.KeySetView.html): `getMap()`, `getMappedValue()`, `add`/`addAll`, `remove`, `clear`, and `Set` methods.
- [`ConcurrentHashMap` — Java 8 API](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ConcurrentHashMap.html): confirms the `newKeySet()`, `newKeySet(int)`, and `keySet(V)` overloads have existed since Java 8.
- [`Set` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html): `add`, `remove`, `equals`/`hashCode`, membership semantics.
- [`Map` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): `putIfAbsent`, `remove(key,value)`, `computeIfAbsent`, and distinguishing key/value operations.
- [`CountDownLatch` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): coordinating worker start times.
- [`ExecutorService` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): running workers and shutting down the pool.
