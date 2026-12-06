# Safely Sharing EnumSet and EnumMap Across Threads

`EnumSet<E>` and `EnumMap<K, V>` are two data structures specialized for `enum` types. `EnumSet` stores a set of enum constants; `EnumMap` maps each enum constant to a value. They are compact, easy to use, and suited for status sets, permissions, event types, or configurations with a fixed set of choices. However, **neither `EnumSet` nor `EnumMap` automatically guarantees safety when multiple threads modify the same object concurrently**.

In the **EnumSet and EnumMap** chapter of the `JAVA_VERSION_JAVA5` module, this lesson focuses on data-sharing patterns that remain relevant in modern Java: **initialize-once and safe publication, synchronized access, immutable snapshots, and atomic updates**. These techniques rely on Java Collections, `java.util.concurrent`, and Java Memory Model principles, all of which still apply today.

## 1. Why Care About Thread Safety?

Consider a feature set shared across requests:

```java
enum Feature {
    SEARCH, DOWNLOAD, EXPORT, ADMIN
}

EnumSet<Feature> enabled = EnumSet.of(Feature.SEARCH);
```

If one thread calls `enabled.add(Feature.EXPORT)` while another calls `enabled.remove(Feature.SEARCH)` or iterates over the set, operations can interleave without coordination. With `EnumMap`, a similar situation occurs when one thread updates values while another reads or iterates over entries.

There are **three distinct requirements** to distinguish:

1. **Update safety:** avoid data races and lost or corrupted state caused by concurrent operations.
2. **Safe publication:** ensure other threads observe a fully initialized object and updates are validly published under the Java Memory Model.
3. **Consistency of a sequence of operations:** for example, “if READ permission is present, add EXPORT permission” or “read then increment a counter” must be treated as **one logical transaction**, not merely synchronizing individual calls.

The following increment example is **unsafe** when sharing an `EnumMap` without synchronization:

```java
enum EventType {
    LOGIN, LOGOUT
}

EnumMap<EventType, Integer> counts = new EnumMap<>(EventType.class);
counts.put(EventType.LOGIN, 0);

// Hai luồng cùng thực hiện:
int oldValue = counts.get(EventType.LOGIN);
counts.put(EventType.LOGIN, oldValue + 1);
```

Both threads may read `0` and both write `1`, even though the result after two increments should be `2`. This is a **lost update** bug. The issue is not solved by choosing an enum as the key; `EnumMap` only optimizes for that key type, rather than becoming a concurrent map.

### Iterator Behavior Is Not a Synchronization Mechanism

The iterators of `EnumSet` and `EnumMap` are *weakly consistent*: they do not throw `ConcurrentModificationException` to report concurrent modification and may reflect or skip changes during iteration. This **does not mean** all concurrent operations on them are safe, nor does it guarantee that the iterator sees a consistent snapshot. To obtain deterministic results, choose an explicit synchronization or snapshot strategy.

## 2. Choosing a Strategy by Usage Pattern

| Situation | Appropriate approach | Point to remember |
| --- | --- | --- |
| Each thread has its own set/map | Create a thread-local `EnumSet`/`EnumMap` | No sharing or locking needed |
| Created once, multiple threads read only | Isolated copy + `Collections.unmodifiableSet/Map` + safe publication | Do not retain a mutable reference to internal data |
| Shared reads and writes, moderate operations | `Collections.synchronizedSet/Map` | Must lock externally for multi-step operations and during iteration |
| Many readers, rare configuration updates | Immutable snapshot + `AtomicReference` | Each write creates a copy, updated atomically via CAS |
| Heavy updates, needing concurrent per-key operations | `ConcurrentHashMap` or suitable concurrent structure | Loses the specialized storage and iteration order of `EnumMap` |
| Two structures must change as a single unit | One shared lock protecting both, or one combined snapshot | Cross-structure invariants cannot be guaranteed with two independent locks |

The strategy should be based on **read/write frequency** and the level of business consistency required. Having a collection hold enums does not substitute for concurrency design decisions.

## 3. Read-Only Case: Copy, Wrap as Unmodifiable, and Safely Publish

This is the simplest case. If permission lists or configuration tables remain fixed after initialization, build them in one place, avoid exposing the mutable underlying collection, and share them as read-only data.

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.Map;
import java.util.Set;

public final class FeatureCatalog {
    public enum Feature {
        SEARCH, DOWNLOAD, EXPORT, ADMIN
    }

    private static final Set<Feature> DEFAULT_FEATURES =
        Collections.unmodifiableSet(
            EnumSet.of(Feature.SEARCH, Feature.DOWNLOAD)
        );

    private static final Map<Feature, Integer> DEFAULT_LIMITS;

    static {
        EnumMap<Feature, Integer> limits = new EnumMap<>(Feature.class);
        limits.put(Feature.SEARCH, 100);
        limits.put(Feature.DOWNLOAD, 10);
        DEFAULT_LIMITS = Collections.unmodifiableMap(limits);
    }

    private FeatureCatalog() {
    }

    public static boolean enabled(Feature feature) {
        return DEFAULT_FEATURES.contains(feature);
    }

    public static int dailyLimit(Feature feature) {
        return DEFAULT_LIMITS.getOrDefault(feature, 0);
    }
}
```

The `static final` fields are initialized during class initialization; Java's class initialization mechanism guarantees safe publication of the established values. No subsequent code mutates the underlying collections. Therefore, multiple threads can call `enabled` and `dailyLimit` concurrently without extra locking.

**Important distinction:** `Collections.unmodifiableSet` and `Collections.unmodifiableMap` create **views that disallow modification through those views**, without freezing the underlying objects. If other code still holds the original `EnumSet` or `EnumMap` and modifies them, the views can change accordingly. In the example above, the original objects exist only during initialization and are not exposed externally. If receiving a set/map from outside, copy before wrapping:

```java
EnumSet<FeatureCatalog.Feature> external = EnumSet.of(
    FeatureCatalog.Feature.SEARCH
);

Set<FeatureCatalog.Feature> snapshot =
    Collections.unmodifiableSet(EnumSet.copyOf(external));

external.add(FeatureCatalog.Feature.EXPORT);
System.out.println(snapshot); // [SEARCH]
```

For `EnumMap`, create `new EnumMap<>(KeyType.class)`, then `putAll(source)` before wrapping. This approach handles empty source maps as well.

If the values of `EnumMap<K, V>` are **mutable objects**, copying the map only copies references to the values, without making the value objects immutable. For truly read-only sharing, use immutable values (such as `String`, `Integer`, or records holding immutable data), or make appropriate copies of individual values.

## 4. Mutable Case: `Collections.synchronizedSet`

If you need an `EnumSet` to which permissions can be granted or revoked from multiple threads, you can wrap it with `Collections.synchronizedSet`:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

public final class SharedPermissions {
    public enum Permission {
        READ, WRITE, EXPORT, ADMIN
    }

    private final Set<Permission> granted =
        Collections.synchronizedSet(
            EnumSet.noneOf(Permission.class)
        );

    public void grant(Permission permission) {
        granted.add(Objects.requireNonNull(permission));
    }

    public void revoke(Permission permission) {
        granted.remove(permission);
    }

    public boolean has(Permission permission) {
        return granted.contains(permission);
    }

    public boolean hasBoth(Permission first, Permission second) {
        synchronized (granted) {
            return granted.contains(first) && granted.contains(second);
        }
    }

    public Set<Permission> snapshot() {
        synchronized (granted) {
            EnumSet<Permission> copy =
                EnumSet.noneOf(Permission.class);
            copy.addAll(granted);
            return Collections.unmodifiableSet(copy);
        }
    }
}
```

What is guaranteed:

- Each single call like `granted.add(...)` or `granted.contains(...)` executes under the wrapper's lock.
- `hasBoth(...)` locks across both checks to obtain **a consistent result at the moment the lock is held**.
- `snapshot()` copies the data while holding the lock, then returns a set that cannot be modified through the returned reference. Subsequent updates do not modify the snapshot.

Because the field has type `Set<Permission>`, you cannot arbitrarily apply `EnumSet.copyOf(granted)` when the wrapper is empty: the `Collection` overload cannot infer the enum type from an empty collection and will throw `IllegalArgumentException`. The `EnumSet.noneOf(Permission.class)` then `addAll(granted)` pattern avoids that error.

### Iterating Over Elements Must Also Hold the Lock

If you need to operate on a mutating view, creating an iterator or using `for-each` does **not lock the entire loop** on its own. With a synchronized wrapper, you must manually synchronize on the wrapper itself:

```java
// Ví dụ đặt bên trong SharedPermissions:
public void printGranted() {
    synchronized (granted) {
        for (Permission permission : granted) {
            System.out.println(permission);
        }
    }
}
```

Do not perform slow tasks such as network queries, long I/O, or calls to uncontrolled external code while holding the lock. If complex processing is needed, call `snapshot()` to obtain a consistent copy and process the copy **outside the lock**.

## 5. `Collections.synchronizedMap` for `EnumMap`

Similarly, you can protect an `EnumMap` with a synchronized wrapper. The easiest mistake to make is combining two individual calls into a **read-then-write** update.

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;
import java.util.Objects;

public final class SharedEventCounts {
    public enum EventType {
        LOGIN, LOGOUT, PURCHASE
    }

    private final Map<EventType, Integer> counts =
        Collections.synchronizedMap(
            new EnumMap<>(EventType.class)
        );

    public void record(EventType event) {
        Objects.requireNonNull(event);

        synchronized (counts) {
            int oldCount = counts.getOrDefault(event, 0);
            counts.put(event, oldCount + 1);
        }
    }

    public int count(EventType event) {
        return counts.getOrDefault(event, 0);
    }

    public Map<EventType, Integer> snapshot() {
        synchronized (counts) {
            EnumMap<EventType, Integer> copy =
                new EnumMap<>(EventType.class);
            copy.putAll(counts);
            return Collections.unmodifiableMap(copy);
        }
    }
}
```

If you write `counts.put(event, counts.getOrDefault(event, 0) + 1)` without a `synchronized` block, the two calls `getOrDefault` and `put` are locked **separately each time**, yet the whole increment is not atomic: another thread can interleave in between. The `synchronized (counts)` block prevents lost updates in the example.

When iterating `entrySet()`, you must also hold the lock on **the wrapper map object** throughout the loop:

```java
// Ví dụ đặt bên trong SharedEventCounts:
public void printAll() {
    synchronized (counts) {
        for (Map.Entry<EventType, Integer> entry
                : counts.entrySet()) {
            System.out.println(entry.getKey() + ": " + entry.getValue());
        }
    }
}
```

In `SharedEventCounts`, the values are immutable `Integer` instances, so a snapshot of the map is sufficient for safe sharing. If values are stateful mutable objects, synchronization or copying of the value objects must also be considered.

### An Invariant Spanning Multiple Collections Needs One Shared Lock

Suppose a system specifies “only count quotas for currently enabled features” and stores state in both an `EnumSet` and an `EnumMap`. Two separate synchronized wrappers **do not guarantee** updating both structures atomically as one unit. When both need to be read and modified under the same rule, use **one shared lock**:

```java
import java.util.EnumMap;
import java.util.EnumSet;

final class FeaturePolicy {
    enum Feature {
        SEARCH, EXPORT
    }

    private final Object lock = new Object();
    private final EnumSet<Feature> enabled =
        EnumSet.noneOf(Feature.class);
    private final EnumMap<Feature, Integer> limits =
        new EnumMap<>(Feature.class);

    public void enableWithLimit(Feature feature, int limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("limit must be >= 0");
        }
        synchronized (lock) {
            enabled.add(feature);
            limits.put(feature, limit);
        }
    }

    public boolean canUse(Feature feature) {
        synchronized (lock) {
            return enabled.contains(feature)
                && limits.getOrDefault(feature, 0) > 0;
        }
    }
}
```

Every access path to `enabled` and `limits` in this class must follow the same locking discipline; adding a new accessor method without locking can break the invariant.

## 6. Read-Heavy, Write-Rare: Immutable Snapshots via `AtomicReference`

`Collections.synchronizedSet/Map` fits when each operation can tolerate waiting on a lock. However, if the data is **frequently read, rarely updated configuration**, you can use a **copy-on-write** pattern:

1. Readers obtain a published immutable snapshot and use it without locking.
2. Writers create **a new copy** and modify the copy.
3. Writers replace the published reference with an atomic operation.

Example managing enabled features with `AtomicReference<Set<Feature>>`:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

public final class FeatureSnapshotStore {
    public enum Feature {
        SEARCH, DOWNLOAD, EXPORT
    }

    private final AtomicReference<Set<Feature>> current =
        new AtomicReference<>(
            Collections.unmodifiableSet(
                EnumSet.noneOf(Feature.class)
            )
        );

    public Set<Feature> snapshot() {
        return current.get();
    }

    public void enable(Feature feature) {
        Objects.requireNonNull(feature);

        current.updateAndGet(oldSnapshot -> {
            EnumSet<Feature> next = EnumSet.noneOf(Feature.class);
            next.addAll(oldSnapshot);
            next.add(feature);
            return Collections.unmodifiableSet(next);
        });
    }

    public void disable(Feature feature) {
        Objects.requireNonNull(feature);

        current.updateAndGet(oldSnapshot -> {
            EnumSet<Feature> next = EnumSet.noneOf(Feature.class);
            next.addAll(oldSnapshot);
            next.remove(feature);
            return Collections.unmodifiableSet(next);
        });
    }

    public boolean isEnabled(Feature feature) {
        return current.get().contains(feature);
    }
}
```

The strength of this approach is that each `snapshot()` call returns **a consistent version**, even while another thread is updating. If two `enable` operations run concurrently for different constants, `updateAndGet` uses compare-and-set (CAS) to retry upon contention, preventing one change from being lost.

**Note:** the lambda passed to `updateAndGet` **may be invoked multiple times** under contention. The lambda should only construct a new snapshot from the received parameter; do not send notifications, write to databases, or perform external side effects inside the lambda. Never mutate a published snapshot.

`AtomicReference.updateAndGet` was added in Java 8 and remains in use in modern Java. Swapping the reference guarantees data visibility under the Java Memory Model; readers do not need additional `synchronized` blocks for a properly constructed snapshot.

### Applying the Same Principle with `EnumMap`

When storing a quota table whose values are immutable `Integer` instances, you can use a `Map` snapshot:

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

public final class LimitSnapshotStore {
    public enum Feature {
        SEARCH, DOWNLOAD, EXPORT
    }

    private final AtomicReference<Map<Feature, Integer>> current =
        new AtomicReference<>(
            Collections.unmodifiableMap(
                new EnumMap<>(Feature.class)
            )
        );

    public int getLimit(Feature feature) {
        return current.get().getOrDefault(feature, 0);
    }

    public Map<Feature, Integer> snapshot() {
        return current.get();
    }

    public void setLimit(Feature feature, int newLimit) {
        if (newLimit < 0) {
            throw new IllegalArgumentException("newLimit must be >= 0");
        }

        current.updateAndGet(oldSnapshot -> {
            EnumMap<Feature, Integer> next =
                new EnumMap<>(Feature.class);
            next.putAll(oldSnapshot);
            next.put(feature, newLimit);
            return Collections.unmodifiableMap(next);
        });
    }
}
```

Creating `new EnumMap<>(Feature.class)` and then `putAll` handles empty source maps properly. Using the `new EnumMap<>(Map)` constructor with an empty non-`EnumMap` source can cause `IllegalArgumentException` because the enum key type cannot be inferred.

A snapshot is useful when a request requires **multiple reads from the same version**: call `Map<Feature, Integer> snapshot = store.snapshot()` once, then read the needed fields from `snapshot`. Calling `getLimit` multiple times independently during updates can read a different version each time.

## 7. When Write-Heavy: Consider `ConcurrentHashMap`

Copy-on-write snapshots must copy the set or table on every update. If many threads frequently increment counters, copying can cause allocation overhead and CAS contention. In that case, a `ConcurrentHashMap<EnumKey, Value>` is usually more suitable than a shared `EnumMap`.

Example counting events by enum:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

public final class ConcurrentEventCounter {
    public enum EventType {
        LOGIN, LOGOUT, PURCHASE
    }

    private final ConcurrentHashMap<EventType, LongAdder> counts =
        new ConcurrentHashMap<>();

    public void record(EventType event) {
        counts.computeIfAbsent(event, ignored -> new LongAdder())
              .increment();
    }

    public long count(EventType event) {
        LongAdder counter = counts.get(event);
        return counter == null ? 0L : counter.sum();
    }
}
```

`LongAdder` supports incrementing under high contention, yet `sum()` **is not an atomic snapshot** while other threads are still incrementing. This is a reasonable choice for near-real-time statistics or metrics; if exact atomic ordering is required for a per-key update, you can use `ConcurrentHashMap.merge` or `compute` with immutable values.

Example of exact per-key increment:

```java
ConcurrentHashMap<EventType, Integer> exactCounts =
    new ConcurrentHashMap<>();

exactCounts.merge(EventType.LOGIN, 1, Integer::sum);
```

`merge` performs an atomic update for the corresponding key; however, if you need a snapshot that is **consistent across all keys simultaneously** while threads are still writing, simply iterating over `ConcurrentHashMap` does not provide a map-wide transaction.

`ConcurrentHashMap` does not guarantee iteration order following enum declaration order like `EnumMap`, and does not optimize representation of enum key sets like `EnumMap`. Choose it for concurrent update needs, not merely out of a desire to “be safe” in every situation.

For an enum set needing continuous concurrent additions/removals, you can consider `ConcurrentHashMap.newKeySet()` for a concurrent key set; in return, that set lacks the specialized representation and iteration order of `EnumSet`.

## 8. Safe Publication and the Limits of `volatile`

The Java Memory Model defines how threads observe memory writes. Even a read-only object still needs to be **safely published**. Common ways include:

- Initializing an immutable snapshot in a `static final` field during class initialization.
- Fully initializing data in a constructor, without letting `this` escape before initialization completes, then publishing via an appropriate mechanism such as properly used `final` fields on the object.
- Publishing a snapshot via a `volatile` field or `AtomicReference`.
- Reading and writing under the same `synchronized` lock.

**`volatile` only guarantees visibility of reference assignments; it does not make operations on the referenced object atomic.** The example below is still problematic:

```java
// Không an toàn:
private volatile EnumSet<Feature> shared =
    EnumSet.noneOf(Feature.class);

public void enable(Feature feature) {
    shared.add(feature); // Đang sửa nội dung tập hiện có!
}
```

Here `shared` is a `volatile` reference, yet `add` still mutates an `EnumSet` object accessible to multiple threads. Even if replacing the entire snapshot via `volatile` while multiple threads perform “read, copy, write”, updates can still **overwrite one another**. To avoid lost updates with multiple writers, use locking or CAS updates such as `AtomicReference.updateAndGet`.

## 9. Common Mistakes When Sharing `EnumSet` and `EnumMap`

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Sharing raw `EnumSet`/`EnumMap` while reading and writing concurrently | Data races, unpredictable results | Synchronize or use snapshots |
| Assuming an iterator that does not throw is safe | Iteration results may miss or mix changes | Lock the loop or iterate a snapshot |
| Wrapping with `synchronizedMap` yet doing `get` then `put` outside a lock | Lost updates | Lock the entire operation or use a concurrent map |
| Iterating `entrySet`/`keySet` of a wrapper without holding the lock | No stable snapshot | `synchronized(wrapper)` during iteration |
| Returning an `unmodifiable` view of an underlying collection still being mutated | View can change unexpectedly | Make a separate copy before wrapping |
| Using `EnumSet.copyOf` on an empty wrapper | `IllegalArgumentException` due to unknown enum type | `noneOf(EnumType.class)` then `addAll` |
| Storing mutable value objects in a map treated as immutable | Value state can still be mutated | Immutable values or appropriate deep copies |
| Thinking `volatile EnumSet` makes `add/remove` safe | Only the reference has visibility rules | Swap the whole snapshot or lock mutations |
| Using two locks for data sharing a joint invariant | Skewed state observed between the two structures | One shared lock or a combined snapshot |

### Avoiding Exposing References to Mutable Objects

If a class has a `private final EnumSet<Permission>` field yet a getter returns that field directly, callers can still mutate it. `private` and `final` do not make the contents of a collection immutable. Similarly, returning `values()` or `entrySet()` directly from a mutating `EnumMap` can cause callers to depend on live views of the map.

Prefer APIs that clearly express intent: `hasPermission(...)`, `grant(...)`, `revoke(...)`, `snapshot()`, `getLimit(...)`. These methods let the class owning the collection control locking, publication, and invariant checks.

## 10. Practice Exercises Testing Concurrency Reasoning

**Exercise 1 — Bug analysis:** a class has:

```java
private final Map<EventType, Integer> counts =
    Collections.synchronizedMap(
        new EnumMap<>(EventType.class)
    );

void record(EventType type) {
    int value = counts.getOrDefault(type, 0);
    counts.put(type, value + 1);
}
```

Question: when two threads call `record(LOGIN)` concurrently, is the count guaranteed to increase by exactly two? **Answer: no.** Each `getOrDefault` and `put` call is synchronized individually, yet the read–increment–write sequence is not atomic. Wrap the entire method body with `synchronized (counts)` or choose a concurrent map with an atomic update operation.

**Exercise 2 — Snapshot check:** what output can the following program produce?

```java
EnumSet<Feature> original = EnumSet.of(Feature.SEARCH);
Set<Feature> view = Collections.unmodifiableSet(original);
original.add(Feature.EXPORT);
System.out.println(view);
```

**Answer:** `[SEARCH, EXPORT]` in enum declaration order. The view disallows modification **through itself**, yet still reflects changes to `original`. If an unchanging snapshot is desired, create `Collections.unmodifiableSet(EnumSet.copyOf(original))` **before** modifying `original`.

**Exercise 3 — Choosing a solution:** a configuration table of 15 enum keys is read by many requests and updated only a few times a day. Meanwhile, an event counter map by enum is incremented thousands of times in a short span. **Suggestion:** the configuration table suits an immutable snapshot + `AtomicReference`; the counter can use `ConcurrentHashMap` combined with `LongAdder` if the purpose is statistics. For business calculations requiring completely consistent results, choose synchronization and update boundaries accordingly.

## 11. Rules to Apply in Modern Java

1. Keep `EnumSet` and `EnumMap` **thread-confined or immutable** whenever possible; this is the easiest design to reason about.
2. For shared read-only data, create **an isolated copy**, publish only after construction completes, and do not allow external code to mutate the underlying collection or inner value objects.
3. If using `Collections.synchronizedSet` or `Collections.synchronizedMap`, lock on **the wrapper** for loops and for every operation sequence requiring atomicity.
4. If multiple structures must uphold a joint invariant, design **a single shared synchronization boundary**.
5. For read-heavy/write-rare configuration, consider `AtomicReference` holding an immutable snapshot; the update function must have no side effects because CAS may retry.
6. For high per-key update loads, choose a concurrent structure and clearly define the consistency level of reads or statistics.

`EnumSet` and `EnumMap` remain good choices for fixed enum types. When shared across multiple threads, what determines correctness is **data ownership rules, safe publication, synchronization, and the boundaries of a business operation**. Choosing the right mechanism preserves the advantages of these collections while avoiding hard-to-reproduce concurrency bugs.
