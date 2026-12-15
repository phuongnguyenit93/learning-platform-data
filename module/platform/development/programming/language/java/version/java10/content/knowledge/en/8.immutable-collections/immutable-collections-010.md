# Risks of Using Value-Based Collections as Synchronization Locks (Java 10+)

## 1. The Problem to Understand

Unmodifiable collections created by factories such as `List.of(...)`, `Set.of(...)`, `Map.of(...)`, and `List.copyOf(...)` are convenient choices for storing read-only data. However, collections produced by this factory group are specified by the Java API as **value-based**. **Do not use them as synchronization locks for `synchronized`.**

```java
var permissions = List.of("read", "write");

// DO NOT DO THIS:
synchronized (permissions) {
    // update shared state
}
```

The snippet above is illustrative code inside a method, requiring `import java.util.List;`. Java may allow compiling and running `synchronized (permissions)` on some current JDKs, yet the official API documentation warns that synchronizing on a value-based instance can lead to unpredictable behavior; the ability to synchronize on such instances may also change in future Java releases.

**Separating two properties:**

- **Collection unmodifiable through its API**: `add`, `remove`, `put`, `set`, etc. are unsupported. This is a property of the collection's structural content.
- **Object identity suitable for locking**: `synchronized` must rely on **the exact same monitor object with a stable identity owned by the coordinating parties**. Value-based instances provide no such identity contract.

A read-only collection is very useful for passing data; it does not automatically become a safe synchronization lock.

## 2. What Does Value-Based Mean and Which Collections Does It Apply To?

A **value-based** object is used by **value** rather than by the distinct identity of each instantiation. For instances of this kind, the Java API requires users to treat `equals`-equivalent instances as interchangeable in operations with value semantics. Factories are free to create new objects or reuse existing instances; they **do not promise a different identity on each call**, nor do they promise that identical contents always return **the same identity**.

Important cases still applicable in modern Java:

| Creation method | Result | Things to remember |
| --- | --- | --- |
| `List.of("A", "B")` | Unmodifiable, value-based List | Do not synchronize using the returned instance itself |
| `List.copyOf(collection)` | Unmodifiable, value-based List | May reuse an already suitable list; no guarantee of creating a new object |
| `Set.of("A", "B")`, `Set.copyOf(source)` | Unmodifiable, value-based Set | Set iteration order is not a basis for locking |
| `Map.of("a", 1)`, `Map.ofEntries(...)`, `Map.copyOf(source)` | Unmodifiable, value-based Map | Do not use the Map instance as a monitor |
| `Map.entry("a", 1)` | Unmodifiable, value-based Map.Entry | Do not use the entry as a synchronization lock |

`List.copyOf`, `Set.copyOf`, and `Map.copyOf` have existed since Java 10; these value-based rules **still apply**. `List.of`, `Set.of`, and `Map.of` were introduced earlier yet remain current APIs directly related to read-only collections.

**Do not overgeneralize:** not every `List`, `Set`, or `Map` implementation is value-based. For instance, `new ArrayList<>()` is a regular collection, while `Collections.unmodifiableList(backingList)` is a **view disallowing direct edits** over a backing list and does not share the same value-based contract as `List.of`/`copyOf`. Regardless of type, exposing an object used as a monitor to outsiders carries coordination and lock-contention risks; a dedicated lock owned by the class is usually easier to control.

## 3. `synchronized` Relies on Monitor Identity, Not `equals`

In Java, every `synchronized (lock)` operation is organized around **the monitor of the actual object** pointed to by the `lock` reference. For two threads to mutually exclude one another over the same state, they must synchronize on **the same monitor**.

```java
var a = List.of("A", "B");
var b = List.of("A", "B");

boolean sameValue = a.equals(b); // true
// Do not infer a == b is true or false!
// Do not use a and b as locks to try to "prove" they share a monitor.
```

Both lists have identical contents under `equals`, yet **equality by value does not guarantee shared identity**. The factory may create two distinct objects or share an object at the implementation's discretion. Source code must not depend on any specific outcome of `a == b`.

Consequently, both of the following lines of reasoning are wrong:

- "Both collections have the same elements, so `synchronized(a)` will block `synchronized(b)`."
- "I called `List.of(...)` twice, so I definitely received two independent monitors."

Even if you observe one result on the running JDK, that is not a guarantee on which to build a long-lived synchronization mechanism.

## 4. Specific Risks of Using a Value-Based Collection as a Lock

### 4.1. Failing to Lock the Intended Same Monitor

Suppose two independent components both want to protect a shared variable, each creating its own value-based "lock":

```java
// Component A
synchronized (List.of("order", 42)) {
    updateSharedState();
}

// Component B
synchronized (List.of("order", 42)) {
    updateSharedState();
}
```

This is **illustrative pseudocode**, assuming `updateSharedState()` is already defined. Both expressions can produce `equals`-equivalent instances that **are not guaranteed to share the same monitor**, so mutual exclusion is not guaranteed. A single run that happens to synchronize successfully does not turn relying on factory identity into a valid design.

### 4.2. Unintentional Lock Contention with Unrelated Code

The opposite scenario is also dangerous: if the factory reuses instances, pieces of code believing they hold "private locks" may be synchronizing on the exact same object. That can cause **unintended contention**, long waits, or coupling to execution paths of unrelated components.

The value-based contract does not require factories to always share instances; the risk here is that **the application does not control the identity used for coordination**.

### 4.3. Replacing a Snapshot Changes the Monitor

When using read-only collections to represent configuration versions, a variable may be assigned a new snapshot:

```java
private List<String> currentRules = List.of("read");

// DO NOT DO THIS: the lock depends on the snapshot value currently pointed to
void update() {
    synchronized (currentRules) {
        currentRules = List.copyOf(List.of("read", "write"));
    }
}
```

The snippet above belongs to **an illustrative class**, requiring `import java.util.List;`. Beyond the value-based issue, reading and replacing `currentRules` across threads can cause a later thread to lock **a different reference** from an earlier thread. When the monitor changes, mutual exclusion is not guaranteed. A **stable** lock object is needed, along with proper read/write rules and snapshot publication.

### 4.4. Code That Seems to Work Today Has No API Guarantee

The Java API documentation explicitly states that value-based instances **should not** be used for synchronization, and synchronization behavior may change in the future. Do not rely on whether a current JDK release permits monitor operations to claim the code will always be correct.

Other identity-dependent mechanisms should also be avoided when working with value-based collections, such as:

- Using `==` instead of `equals` to compare contents.
- Using `System.identityHashCode(...)` as a durable identifier.
- Using them as keys in an `IdentityHashMap` when business logic actually requires **value**-based identification.
- Relying on `wait()`/`notify()` on the value-based instance itself.

These operations rely on identity, whereas the value-based contract encourages value usage and does not guarantee identity in the way that code assumes.

## 5. Proper Design: Private, Stable Lock Owned by the Component

When shared state inside an object needs protection, use a dedicated private monitor:

```java
final class Counter {
    private final Object lock = new Object();
    private int count;

    void increment() {
        synchronized (lock) {
            count++;
        }
    }

    int get() {
        synchronized (lock) {
            return count;
        }
    }
}
```

This is a syntactically standalone Java class declaration that can be called from another program.

**Why is this safer?**

1. `lock` is privately created with `new Object()` and stored in a `private final` field: external code cannot access it, and no value-based factory decides to reuse its identity.
2. Every method protecting `count` locks on **one stable object**.
3. Adding or replacing read-only collections does not affect the monitor.
4. Lock ownership is explicitly encapsulated within the class, preventing external code from accidentally holding the lock too long.

Do not write `synchronized (new Object())` on every call, because each call creates a new object and threads cannot coordinate. Nor should you create a local `Object` inside each method when they must protect **the same** state.

A useful variant when an application has multiple independent states is creating a separate lock **per state-managing object**. Do not use a single global `static` lock if instances do not need to block each other.

## 6. When Multi-Statement Blocks Aren't Needed, Use Dedicated Concurrency Utilities

For a simple counter, `AtomicInteger` is a concise choice:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    void increment() {
        count.incrementAndGet();
    }

    int get() {
        return count.get();
    }
}
```

`AtomicInteger` provides atomic increments with library-managed concurrency; there is no need to pick any collection as a monitor.

For structures requiring multi-step updates under one invariant, you can use `synchronized` on a private lock or `ReentrantLock` (with `unlock()` in `finally`). For maps updated independently by multiple threads, `ConcurrentHashMap` can fit depending on the problem. These are current tools; the choice depends on **the state needing protection**, not on whether you happen to have a read-only collection at hand.

## 7. An Unmodifiable Collection Does Not Make All Data Thread-Safe

A list created by `List.of` disallows direct structural modification, yet **element objects can be mutable**:

```java
var buffer = new StringBuilder("A");
var list = List.of(buffer); // cannot add/remove elements
buffer.append("B");         // element object can still change
System.out.println(list.get(0)); // AB
```

This is an example inside a method, requiring `import java.util.List;`. If multiple threads access and mutate `StringBuilder` concurrently, the list being structurally unmodifiable **does not automatically protect `StringBuilder`'s state**.

Similarly, `List.copyOf` captures element references at creation time and does not reflect subsequent **element additions/removals** in the source collection, yet does not deep-copy every element object. Thread safety for mutable elements must be designed independently.

*Unmodifiability*, **safe publication** of a snapshot, and **synchronizing access to shared state** are separate concerns. A snapshot can be read lock-free if data and publication are designed appropriately; that does not turn the snapshot itself into a reliable monitor.

## 8. `copyOf` May Reuse Instances: Do Not Rely on the Copy's Identity

When using `List.copyOf`, do not assume "copy" means "a new object":

```java
var original = List.of("A", "B");
var copy = List.copyOf(original);

System.out.println(original.equals(copy)); // true
// Do not deduce or test once and then rely on original == copy.
```

Per the implementation note on `List.copyOf`, if the input is already an unmodifiable List, calling `copyOf` **generally does not create a new copy**. Even so, this is not an identity promise across all calls or all JDK versions. `Set.copyOf` and `Map.copyOf` should also not be used in ways that rely on instance identity.

**Do not use either `original` or `copy` as locks expected to be independent or expected to be identical.** Use a dedicated object created by the component itself for thread coordination.

## 9. Complete Program: Read-Only Snapshot and Private Lock (Java 17+)

Save the following code to `ValueBasedLockDemo.java`:

```java
import java.util.List;

public class ValueBasedLockDemo {

    static final class Counter {
        private final Object lock = new Object();
        private final List<String> permissions = List.of("read", "write");
        private int value;

        void increment() {
            synchronized (lock) {
                value++;
            }
        }

        int get() {
            synchronized (lock) {
                return value;
            }
        }

        List<String> permissions() {
            return permissions;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        var counter = new Counter();

        Runnable task = () -> {
            for (int i = 0; i < 1_000; i++) {
                counter.increment();
            }
        };

        var first = new Thread(task);
        var second = new Thread(task);
        first.start();
        second.start();
        first.join();
        second.join();

        var fromFactory = List.of("read", "write");
        var copied = List.copyOf(fromFactory);

        System.out.println("permissions=" + counter.permissions());
        System.out.println("count=" + counter.get());
        System.out.println("equal=" + fromFactory.equals(copied));
        System.out.println("copy=" + copied);
    }
}
```

Compile and run:

```bash
javac ValueBasedLockDemo.java
java ValueBasedLockDemo
```

Output:

```text
permissions=[read, write]
count=2000
equal=true
copy=[read, write]
```

**Explanation:**

- `Counter.permissions` is a read-only list used to represent **data**. No method synchronizes on that list.
- `Counter.lock` is a private, stable `Object` instance owned solely by the class.
- Two threads each call `increment()` exactly 1,000 times. `join()` ensures the main thread reads the result only after both threads finish; `synchronized(lock)` protects `value++`, so the result is `2000`.
- `fromFactory` and `copied` are compared using `equals`, so the result is `true`. The program **intentionally avoids `==` comparison** and does not use them as locks.

Note: this example demonstrates a **design with a private lock** and value-based collection usage; it does not intentionally trigger an observable race condition. Synchronization bugs from wrong identity often depend on thread scheduling and implementation choices, so a few successful runs do not prove an unsafe locking approach is safe.

## 10. Distinguishing Data Containers from Coordination Locks

The following table helps choose the right object:

| Object | Recommended role | Should it be used as a monitor? |
| --- | --- | --- |
| `List.of(...)`, `List.copyOf(...)` | Read-only list data, compared by `equals` | **No**: value-based |
| `Set.of(...)`, `Set.copyOf(...)` | Unmodifiable set of values | **No**: value-based |
| `Map.of(...)`, `Map.copyOf(...)` | Unmodifiable mappings | **No**: value-based |
| `Collections.unmodifiableList(backing)` | View disallowing direct edits, can reflect changes from backing list | Should not be exploited as a public lock; choose a private lock |
| `private final Object lock = new Object();` | Dedicated monitor for an instance's state | **Yes**, when all accesses needing protection consistently use this monitor |
| `AtomicInteger` | Counter with atomic operations | No external monitor needed for its own atomic operations |
| `ReentrantLock` | Coordinating critical sections per `Lock` contract | Use `lock()`/`unlock()` properly; do not use a collection as a lock |

A regular `ArrayList` can technically be used in `synchronized` because it has object identity, yet using a collection as a lock can also cause other code to synchronize on it unintentionally. A standalone `private final Object` usually makes scope and ownership clearer.

## 11. Real-World Scenario: Versioned Read-Only Configuration

Suppose an access-control configuration contains a list of actions. The application needs to:

- Publish read-only list snapshots for consumers to read.
- Increment the configuration update count.
- Prevent replacing the list from changing the lock protecting the counter.

A suitable design:

```java
import java.util.List;

final class Configuration {
    private final Object lock = new Object();
    private volatile List<String> actions = List.of("read");
    private int updates;

    void replaceActions(List<String> input) {
        var snapshot = List.copyOf(input);
        synchronized (lock) {
            actions = snapshot;
            updates++;
        }
    }

    List<String> actions() {
        return actions;
    }

    int updateCount() {
        synchronized (lock) {
            return updates;
        }
    }
}
```

This is an illustrative class that compiles when placed in an appropriate Java file. The `actions` field is published via `volatile` so reader threads receive the new snapshot reference; this works well when the list's elements themselves are safely managed. `lock` keeps the same identity when `actions` changes and protects updating `updates`. If a **simultaneous, mutually consistent read of both `actions` and `updates`** is needed, read both under the same lock or use a combined snapshot object; two independent getters do not provide an atomic snapshot of the pair of values.

Note: this is an example of protecting a counter and publishing a snapshot reference. If elements in `input` are objects with mutable state, `List.copyOf` does not turn them into immutable objects.

## 12. Checklist for Reviewing Synchronization Code

When encountering `synchronized (expression)`, ask yourself:

1. **What kind of object does `expression` return?** If it is a result of `List.of`/`copyOf`, `Set.of`/`copyOf`, or `Map.of`/`copyOf`, do not use it as a monitor.
2. **Are all coordinating threads guaranteed to use the exact same object?** Equality under `equals` is not enough.
3. **Does the lock get replaced when data is updated or a new snapshot is created?** If yes, separate the lock into a `private final` field.
4. **Is the lock exposed outside the API?** If yes, unrelated code can hold or contend on the lock; restrict ownership.
5. **What mechanism actually protects the state?** `List.of` does not make `count++` atomic.
6. **Can it be replaced by standard concurrency primitives?** For counters, consider `AtomicInteger`; for maps updated by multiple threads, consider `ConcurrentHashMap`; for multi-step atomic operations, use a dedicated lock.
7. **Does it rely on `==`, `identityHashCode`, or JDK-specific behavior?** If yes, remove the identity assumption.

Some JDK diagnostic tools can warn about synchronizing on **certain** value-based classes (see JEP 390), yet **the absence of a warning must not be treated as proof that a collection is safe as a lock**. API signatures and factory contracts are the authoritative basis.

## 13. Self-Check

### Question 1

```java
var a = List.of("X");
var b = List.of("X");
System.out.println(a.equals(b));
// System.out.println(a == b);
```

What can be concluded?

**Answer:** `a.equals(b)` is `true`. You cannot rely on the API to conclude whether `a == b` will be `true` or `false` across all JDKs/calls. Neither instance is a reliable synchronization lock.

### Question 2

```java
private final Object lock = new Object();
private List<String> rules = List.of("read");

void replace(List<String> next) {
    synchronized (lock) {
        rules = List.copyOf(next);
    }
}
```

Why is this better than `synchronized(rules)`?

**Answer:** Every update uses the exact same `lock` object created and owned by the class; replacing the snapshot does not change the monitor. If other threads read `rules`, there must be rules for reading under `lock` or an appropriate publication mechanism, rather than assuming a read-only List alone suffices for full thread safety.

### Question 3

A method calls `List.copyOf(alreadyUnmodifiable)`. Should the resulting list be used as a "new independent lock"?

**Answer:** No. `List.copyOf` may reuse an already unmodifiable instance. In addition, value-based results do not provide identity guarantees suitable for synchronization.

## Conclusion

**Value-based collections serve data by value; monitors serve thread coordination by object identity.** These two purposes have different contracts. When using unmodifiable collections from `List.of`/`copyOf`, `Set.of`/`copyOf`, or `Map.of`/`copyOf`, use them to store, pass, and compare data with `equals`; when a lock is needed, create a `private final Object` monitor or choose an appropriate concurrent structure.

## Official References

- [Java SE 26 — `java.util.List`, Unmodifiable Lists section](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html): `List.of`/`List.copyOf` return value-based instances and advise against using them for synchronization.
- [Java SE 26 — `java.util.Set`, Unmodifiable Sets section](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html): similar contract for `Set.of`/`Set.copyOf`.
- [Java SE 26 — `java.util.Map`, Unmodifiable Maps section](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html): value-based and identity contract for `Map.of`/`Map.copyOf`; `Map.entry` is also value-based.
- [OpenJDK JEP 269 — Convenience Factory Methods for Collections](https://openjdk.org/jeps/269): foundation of the collection factories.
- [OpenJDK JEP 390 — Warnings for Value-Based Classes](https://openjdk.org/jeps/390): warnings when misusing identity/synchronization on value-based classes.