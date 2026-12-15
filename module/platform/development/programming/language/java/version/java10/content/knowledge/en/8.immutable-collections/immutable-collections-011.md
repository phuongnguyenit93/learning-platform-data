# Java 10 – Structural Immutability vs. Safe Publication Across Threads

> **Scope:** Java 10 → **Read-Only Collections** → **Structural Immutability vs. Safe Publication Across Threads**. This lesson uses Java 17+ for hands-on practice. `List.copyOf`, `Set.copyOf`, and `Map.copyOf` were introduced in Java 10 and are still used in modern Java. `List.of` arrived in Java 9; `record` became an official feature in Java 16. The Java Memory Model mechanisms (`happens-before`, `volatile`, `final`, `synchronized`, threads, and `java.util.concurrent`) remain the current foundation.

## 1. Objectives and Key Takeaways Upfront

After this lesson, you can:

1. Distinguish **disallowing collection structural modification**, **element immutability**, **deep object immutability**, and **safe publication across threads**.
2. Accurately explain `List.copyOf`, `List.of`, and `Collections.unmodifiableList`: which is a snapshot, which is a view, and whether source edits are reflected.
3. Understand why data not being modified after creation **does not replace** Java Memory Model rules on cross-thread visibility.
4. Choose an appropriate publication mechanism: `volatile`, `AtomicReference`, `synchronized` locks, `static final`, `Thread.start/join`, and `java.util.concurrent` utilities.
5. Design the **immutable snapshot + safe publication** pattern, properly handling mutable elements and data ownership.
6. Avoid misconceptions: `final List` is automatically thread-safe, a read-only wrapper equals a snapshot, or copying a collection while the source is concurrently mutated will always be consistent.

**One sentence to remember:** *"Unmodifiable" describes the operations permitted on data; "safe publication" describes how created data becomes properly visible across threads.* Both must be considered independently.

## 2. Four Distinct Layers of Guarantees

| Property | Question it answers | Example | What it does NOT guarantee by itself |
| --- | --- | --- | --- |
| Non-reassignable variable | Can this variable point to another object? | `final List<String> names = ...` | The object held by the variable may still be mutable |
| Unmodifiable collection | Can elements be added, removed, or replaced via the collection API? | `List.of`, `List.copyOf` | Mutable elements can change; does not govern publication |
| Immutable / deeply immutable object | Can observable state change after construction? | `String`; record guarding nested elements as well | Does not fully describe how references are exchanged across threads |
| Safe publication | Are writes before publication guaranteed to be seen by receiving threads via `happens-before`? | `volatile` reference, lock, `Thread.start` | Does not block edits **after** publication |

These properties can be combined:

- `final var list = new ArrayList<String>();`: the **variable** cannot be reassigned; the `ArrayList` can still be modified.
- `var list = List.of("A");`: the `List` object cannot be modified; the **variable** can still be assigned another `List` reference.
- `volatile List<String> current = List.of();`: the reference is read/written under `volatile` rules; an assigned object does not automatically become immutable if it is actually a mutable `List`.
- `List.copyOf(source)`: freezes structure from a suitable source; handing the result to another thread still requires an explicit handoff mechanism.

Do not deduce properties of an object solely from variable names or modifiers on the reference.

## 3. What Does "Structural Immutability" of a Collection Mean?

Suppose:

~~~java
var snapshot = java.util.List.of("A", "B");
~~~

This `List` object is **unmodifiable**: operations like `snapshot.add("C")`, `snapshot.remove("A")`, or `snapshot.set(0, "X")` are unsupported; they throw `UnsupportedOperationException`.

Collection **structural immutability** means:

- Size, positions, and element references cannot be modified via that collection's mutating APIs.
- Anyone receiving the reference cannot use the `List` API to add, remove, or replace elements.
- It does **not** promise that individual element objects were deep-copied, nor does it mean the data was transferred to another thread through any communication mechanism.

If elements belong to an immutable type such as `String`, a `List<String>` created by `List.of` or a proper copy is usually very convenient to share. If elements are mutable objects, observable state through the list can still change even though the `List` itself is unmodifiable.

### 3.1. `List.of`, `Set.of`, and `Map.of`

~~~java
var flags = java.util.List.of("read", "write");    // List<String>
var roles = java.util.Set.of("admin", "viewer");    // Set<String>
var limits = java.util.Map.of("read", 10);          // Map<String,Integer>
~~~

These factories arrived in Java 9 and remain appropriate on modern JDKs. They create unmodifiable collections; for `List`, input element order is preserved. Do not rely on the iteration order of `Set`/`Map` created by these factories, as that order is not guaranteed.

The factories reject `null` elements (`Map` rejects `null` keys/values). With `Set.of`, **duplicate elements** are rejected; `Map.of` rejects duplicate keys. When handling sources that may contain `null` or duplicate keys, validate and normalize at the input boundary before creating the collection.

### 3.2. `List.copyOf`, `Set.copyOf`, and `Map.copyOf` Since Java 10

~~~java
var source = new java.util.ArrayList<>(java.util.List.of("A"));
var snapshot = java.util.List.copyOf(source);
source.add("B");

System.out.println(source);   // [A, B]
System.out.println(snapshot); // [A]
~~~

`List.copyOf(source)` creates an unmodifiable result holding `source`'s element references at copy time. When `source` is a mutable collection and elements are subsequently added or removed, this **structural** change does not appear in `snapshot`.

Similarly:

~~~java
var userIds = java.util.Set.copyOf(java.util.List.of("u1", "u2"));
var quotas = java.util.Map.copyOf(java.util.Map.of("basic", 5));
~~~

- `List.copyOf` preserves `source`'s iteration order; `Set.copyOf` does not guarantee order and can collapse duplicate elements from the source; `Map.copyOf` does not guarantee order.
- The methods reject `null` in the data according to their respective contracts.
- The copy is **not a deep copy** of individual element objects; elements remain the same references.
- If the input is already a compatible unmodifiable collection, an implementation may reuse the object; do not assume `copyOf` always allocates a new object.
- `List.of`/`List.copyOf` return value-based `List` objects; do not rely on their identity and **do not use those objects themselves as `synchronized` locks**.

### 3.3. `Collections.unmodifiableList` Is a Live View

~~~java
var source = new java.util.ArrayList<>(java.util.List.of("A"));
var view = java.util.Collections.unmodifiableList(source);
var snapshot = java.util.List.copyOf(source);

source.add("B");
System.out.println(view);     // [A, B]
System.out.println(snapshot); // [A]
~~~

`view` rejects calling `add` through the wrapper, yet still references `source`. Another part of the program holding and modifying `source` will cause **the values seen through `view` to change**. With a snapshot from `List.copyOf`, adding elements to a mutable source after copying does not alter the snapshot's structure.

**Concurrency consequence:** If one thread is reading an unmodifiable view while another thread mutates the backing `ArrayList` without synchronization, the wrapper does not prevent data races and can cause inconsistent results or exceptions during iteration. "Cannot modify through the view" **is not synonymous with** "safe to read concurrently while the backing collection is being modified."

## 4. Element Immutability Differs from Structural Immutability

### 4.1. Mutable Elements Still Change Through Aliases

The snippet below illustrates a `Label` object modified through another reference even though the `List` is locked down:

~~~java
final class Label {
    private String text;
    Label(String text) { this.text = text; }
    void rename(String value) { text = value; }
    @Override public String toString() { return text; }
}

var item = new Label("draft");
var labels = java.util.List.copyOf(java.util.List.of(item));
item.rename("edited");
System.out.println(labels); // [edited]
~~~

`labels.add(...)` is forbidden, yet `item.rename(...)` still runs. The set of referenced elements in the `List` did not change; **the state observed** when accessing the element changed. This is why you must not call a `List<MutableType>` "deeply immutable" merely because `List.copyOf` was used.

### 4.2. Choosing Immutable Element Types and Defensive Copying

An immutable class or record should satisfy these conditions:

1. State is fully determined at construction.
2. There are no operations mutating published state.
3. No alias to mutable fields leaks via constructors or getters.
4. If nested collections/arrays exist, elements must be guarded or deep-copied when needed.
5. `this` is not allowed to escape the constructor before initialization completes.

Modern example (`record` is Java 16+, usable on Java 17+):

~~~java
record Rule(String id, java.util.List<String> permissions) {
    Rule {
        java.util.Objects.requireNonNull(id);
        permissions = java.util.List.copyOf(permissions);
    }
}
~~~

In the record's compact constructor, the `permissions` parameter is replaced with an unmodifiable list before the field is assigned. Since the elements are `String` (immutable), a caller modifying the input list later does not affect `Rule`'s state.

~~~java
var input = new java.util.ArrayList<>(java.util.List.of("read"));
var rule = new Rule("r1", input);
input.add("write");
System.out.println(rule.permissions()); // [read]
~~~

If a record contains `List<Label>` with mutable `Label`, `List.copyOf` alone **is not enough**; convert each `Label` to an immutable DTO/value object, or create a deep copy with explicit rules.

### 4.3. Pay Special Attention to Arrays

`byte[]` and `String[]` can still have their contents mutated even if the field holding the array is marked `final`. A class wanting immutability while owning a primitive array needs defensive copies on entry and exit:

~~~java
public final class Packet {
    private final byte[] payload;

    public Packet(byte[] input) {
        payload = input.clone();
    }

    public byte[] payload() {
        return payload.clone();
    }
}
~~~

`clone()` on `byte[]` copies the bytes; for an array containing mutable objects, cloning the array is still only a **shallow copy of references**, requiring evaluation of each element.

## 5. Safe Publication Is a Java Memory Model Concern

In a multithreaded application, thread A **creating** an object and thread B **receiving a reference** to it is a separate matter from whether that object is mutable. The Java Memory Model specifies when a write by thread A is guaranteed to be **visible** to a read by thread B and how operations are validly ordered.

The central concept is the **`happens-before` (HB)** relationship:

- If write action A *happens-before* read action B, the Java Memory Model guarantees appropriate ordering and visibility relationships.
- **Within the same thread**, program order creates an HB relationship.
- Synchronization actions (`synchronized`, `volatile`, `Thread.start()`, `Thread.join()`, and `java.util.concurrent` utilities) can establish cross-thread HB relationships.
- **Without proper HB**, one thread reading shared mutable state being written by another thread can be a data race; "it usually works on my machine" must never be cited as a guarantee.

Comparing two independent questions:

| Question | Appropriate mechanism |
| --- | --- |
| "No one may alter the elements or snapshot structure itself after creation?" | `List.copyOf` + immutable elements / defensive copying |
| "After thread A finishes creating the snapshot, is thread B guaranteed to observe the constructed state?" | Publish via `volatile`, locks, static initialization, proper contract-based thread/task handoff, etc. |

A prepared unmodifiable `List` helps **reduce synchronization needs for post-publication reads**, yet unmodifiability must not be used to justify passing references in a racy way or mutating component objects externally.

### 5.1. Unsafe Publication – Example for Analysis, Not for Production

~~~java
class UnsafeHolder {
    java.util.List<String> value;

    void publish(java.util.List<String> incoming) {
        value = java.util.List.copyOf(incoming); // plain reference field
    }

    java.util.List<String> read() {
        return value;
    }
}
~~~

If a writer and reader call these methods concurrently **without** any other HB/synchronization constraint, the `value` field is a shared reference read and written without synchronization. Having `List.copyOf` on the right-hand side does not automatically generate a volatile write or monitor release for the field.

Do not write an "empirical" demo and claim a reader is guaranteed to see `null` or stale data in a given run; race outcomes depend on the environment and the JVM is allowed to optimize under JMM rules. What is certain is that this code **fails to define a guaranteed publication protocol** for cross-thread updates.

### 5.2. `final` Does Not Mean a Publication Protocol for All Changes

~~~java
final class Holder {
    private final java.util.List<String> values;

    Holder(java.util.List<String> source) {
        values = java.util.List.copyOf(source);
    }

    java.util.List<String> values() { return values; }
}
~~~

`final` on the field and not letting `this` escape the constructor leverage the JMM's **final-field semantics**: properly initialized `final` fields carry special visibility guarantees for constructed state. However, distinguish clearly:

- `final` locks reassigning the **field**, not mutation of the object the field points to.
- Final-field semantics do not replace a general HB protocol when you want to **swap versions** of an object across threads or when shared mutable state exists.
- If an object has non-final fields, mutable nested structures, or is published before construction finishes (e.g., `this` escapes the constructor), you cannot conclude everything is safe solely from the `final` keyword.
- For multithreaded applications, choose an **explicit handoff/publication mechanism**, even when objects are well-designed as immutable.

## 6. Mechanisms Establishing `happens-before` Used Today

| Mechanism | Key guarantee | Limits and caveats |
| --- | --- | --- |
| `volatile` field | A write to a volatile happens-before **subsequent in synchronization order** volatile reads of the same field | Does not make the pointed-to object immutable; does not turn a sequence of separate operations into a transaction |
| `synchronized` | Unlock of a monitor happens-before a subsequent lock of the same monitor | Threads must use **the same monitor** by convention |
| `Thread.start()` | Actions before `start()` happen-before actions in the started thread | Does not guarantee unsynchronized mutations after `start()` |
| Successful `Thread.join()` | Actions in the terminated thread happen-before actions after `join()` in the waiting thread | Does not automatically turn a shared mutable object into a concurrent collection |
| Safe `static final` initialization | Class initialization provides coordination so threads observe the properly initialized value | The field can still point to a mutable object; state must be protected |
| `AtomicReference.set/get` | Has memory effects equivalent to corresponding volatile operations | Requires CAS/atomic updates when multiple writers depend on prior versions |
| `Executor`, `Future.get()` | Task handoff / result retrieval carries memory-consistency guarantees in `java.util.concurrent` | Each API has its own contract; use the specified operations properly |
| Concurrent collections | Putting/getting elements via methods with Javadoc-specified HB guarantees | A thread-safe container does not fix races inside element objects |

The authoritative reference for these relationships is **JLS 17.4–17.5** and the `java.util.concurrent` package Javadoc.

### 6.1. `volatile`: Publishing an Entire **Snapshot Reference**

~~~java
final class Registry {
    private volatile java.util.List<Rule> current = java.util.List.of();

    void publish(java.util.List<Rule> next) {
        current = java.util.List.copyOf(next);
    }

    java.util.List<Rule> snapshot() {
        return current;
    }
}
~~~

The writer must finish constructing `next` and its `Rule`s before assigning `current`. Writing to the `volatile` field creates the publication point; other threads read `current` with a volatile read and see a **reference version** consistent with synchronization order. Reading a stable reference **does not** protect element state if another thread mutates elements after publication.

To avoid mixing two versions within a single pass:

~~~java
var localSnapshot = registry.snapshot();
for (var rule : localSnapshot) {
    // Use the exact same version throughout the operation
}
~~~

If `registry.snapshot()` is called multiple times in one business operation, each read can return a **different version** while a writer is publishing; that is not a volatile bug. Reading once into a local variable keeps the version consistent for that processing pass.

### 6.2. `synchronized`: Synchronizing Both Updating and Taking a Copy

~~~java
final class SynchronizedRegistry {
    private java.util.List<String> mutable = new java.util.ArrayList<>();

    synchronized void add(String value) {
        mutable.add(value);
    }

    synchronized java.util.List<String> snapshot() {
        return java.util.List.copyOf(mutable);
    }
}
~~~

Because both reading and writing the source use **the same instance monitor**, `snapshot()` never runs concurrently with `add()` inside the class. The copy is created while the source state is protected. The class must still avoid leaking the `mutable` reference to callers that could modify it outside the lock.

This differs from calling `List.copyOf(source)` while another thread mutates `source`: merely creating a copy **does not** turn the entire iteration/copy process into an atomic transaction and does not eliminate data races. With a concurrently modified `ArrayList`, results can be inconsistent or throw exceptions; do not rely on a specific exception type as a synchronization signal.

### 6.3. `Executor` and `Future`: Handoff via Contract-Defined APIs

~~~java
var executor = java.util.concurrent.Executors.newSingleThreadExecutor();
try {
    var future = executor.submit(() -> java.util.List.of("A", "B"));
    var result = future.get(); // List<String>
    System.out.println(result); // [A, B]
} finally {
    executor.shutdown();
}
~~~

This is **an illustrative snippet inside a method declaring `throws Exception` or handling exceptions appropriately**. `ExecutorService.submit` and `Future.get` have memory-consistency effects per Javadoc: actions before submitting HB the task; actions in the task HB actions after `get` retrieves the result. The `List.of` result disallows structural modification, yet the publication guarantee comes from **the handoff mechanism**, not from the method name `List.of`.

`ExecutorService` in Java 17 should not be assumed to support `try-with-resources` from newer JDKs; `shutdown()` in `finally` is valid for a Java 17 example.

## 7. Designing Versioned Snapshots with `AtomicReference`

`AtomicReference<T>` is useful when threads need to read/swap references via atomic operations with clear memory semantics:

~~~java
final class RouteTable {
    private final java.util.concurrent.atomic.AtomicReference<java.util.List<String>>
            routes = new java.util.concurrent.atomic.AtomicReference<>(java.util.List.of());

    java.util.List<String> snapshot() {
        return routes.get();
    }

    void replace(java.util.List<String> input) {
        routes.set(java.util.List.copyOf(input));
    }
}
~~~

This is also an **application-level copy-on-write** strategy: finish constructing a new object and then swap a single reference. Readers holding an old snapshot continue reading the old version; new readers can read the new version. When objects/elements are immutable, readers need no lock merely to iterate a received snapshot.

### 7.1. Multiple Writers Adding Elements: Avoiding Lost Updates

The **wrong** way if multiple threads concurrently read-modify-write:

~~~java
var old = routes.get();
var next = new java.util.ArrayList<>(old);
next.add("new");
routes.set(java.util.List.copyOf(next)); // another writer may overwrite an intermediate version
~~~

Separating read and `set` does not make the entire "read → compute → write" sequence atomic; two writers seeing the same old version can lose an update. When updates depend on the current version, use CAS or `updateAndGet`:

~~~java
routes.updateAndGet(old -> {
    var next = new java.util.ArrayList<>(old);
    next.add("new");
    return java.util.List.copyOf(next);
});
~~~

**Important:** The function passed to `updateAndGet` may be executed multiple times under CAS contention; keep the function pure with respect to input data—do not write to a database, send emails, emit events, or perform non-repeatable side effects inside it. For large datasets or frequent writes, copying the entire list on every update has significant cost; consider appropriate concurrent structures or locks.

### 7.2. Multiple Related Fields: Encapsulate Into a Single Immutable State

If business state consists of `version`, `rules`, and `updatedAt` that must be mutually consistent, publish **one** state object:

~~~java
record State(long version, java.util.List<String> rules) {
    State {
        rules = java.util.List.copyOf(rules);
    }
}
~~~

Use `volatile State current` or `AtomicReference<State> current` instead of three mutable fields updated one after another. A single read of the `current` reference yields **the same version** of the entire state; nested immutability must still be ensured. With multiple writers, use synchronization/CAS to avoid lost updates.

## 8. Runnable Example: Unmodifiable Structure, Mutable Elements, and Safe Publication

Save the entire snippet below to **`PublicationVsImmutability.java`**. The program runs on JDK 17+ and demonstrates scenarios in deterministic order. `Rule` uses a record (Java 16+) and `List.copyOf` (Java 10); `Registry` publishes snapshots via a volatile field. `Thread.join()` is used **solely to give test output a deterministic order**, while also establishing a happens-before relationship; thus, the example is not a benchmark or empirical proof to "measure the effect" of `volatile` in isolation.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class PublicationVsImmutability {
    static final class MutableLabel {
        private String value;

        MutableLabel(String value) {
            this.value = value;
        }

        void rename(String next) {
            value = next;
        }

        @Override
        public String toString() {
            return value;
        }
    }

    record Rule(String id, List<String> permissions) {
        Rule {
            Objects.requireNonNull(id);
            permissions = List.copyOf(permissions);
        }
    }

    static final class Registry {
        private volatile List<Rule> current = List.of();

        void publish(List<Rule> next) {
            current = List.copyOf(next);
        }

        List<Rule> snapshot() {
            return current;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        var source = new ArrayList<>(List.of("A"));
        var view = Collections.unmodifiableList(source);
        var snapshot = List.copyOf(source);
        source.add("B");
        System.out.println("view=" + view);
        System.out.println("snapshot=" + snapshot);

        try {
            snapshot.add("C");
        } catch (UnsupportedOperationException exception) {
            System.out.println("snapshot-write=blocked");
        }

        var item = new MutableLabel("draft");
        var shallow = List.copyOf(List.of(item));
        item.rename("edited");
        System.out.println("mutable-element=" + shallow);

        var permissions = new ArrayList<>(List.of("read"));
        var rule = new Rule("r1", permissions);
        permissions.add("write");
        System.out.println("rule-permissions=" + rule.permissions());

        var registry = new Registry();
        var before = registry.snapshot();
        Thread publisher = new Thread(() -> registry.publish(List.of(rule)));
        publisher.start();
        publisher.join();
        var after = registry.snapshot();
        System.out.println("before-publish=" + before);
        System.out.println("after-publish=" + after);
        System.out.println("same-old-snapshot=" + (before == registry.snapshot()));
    }
}
~~~

Compile from the directory containing the file:

~~~bash
javac --release 17 PublicationVsImmutability.java
java PublicationVsImmutability
~~~

**Exact stdout**:

~~~text
view=[A, B]
snapshot=[A]
snapshot-write=blocked
mutable-element=[edited]
rule-permissions=[read]
before-publish=[]
after-publish=[Rule[id=r1, permissions=[read]]]
same-old-snapshot=false
~~~

### 8.1. Line-by-Line Explanation of Key Outputs

1. `view=[A, B]` because the unmodifiable view still sees changes to `source`; `snapshot=[A]` because the snapshot was taken before `source` added `B`.
2. `snapshot-write=blocked` because `snapshot.add` throws `UnsupportedOperationException`; no addition took place.
3. `mutable-element=[edited]` proves an unmodifiable `List` **does not freeze element objects** when an alias `item` remains to mutate them.
4. `rule-permissions=[read]` because the record's constructor copies the input `List<String>`. Modifying the `permissions` source after creating the record does not alter the stored `List` structure.
5. `Registry.current` is a volatile reference, and `publish` creates the `List` snapshot before assigning. `Thread.start`/`join` in the demo ensures writer execution finishes before `main` prints the new value.
6. `before-publish=[]` and `after-publish=[Rule[...]]` show the reader observing two distinct collection versions, even though each version is unmodifiable.
7. `same-old-snapshot=false` here compares **two reference variables from different versions**, not as a recommendation to compare identity of objects returned from `List.of`/`List.copyOf`. In production code, do not use the identity of value-based collections as a version signal; use an explicit business version number when needed.

**Limitations:** This is a simple example with a single writer and deterministic ordering via `join`. It does not test arbitrary concurrent schedules; nor does it imply that a volatile reference makes `MutableLabel` thread-safe. To guarantee deep immutability, every object shared in a snapshot must also adhere to immutable design or have its own synchronization.

## 9. Why `volatile List<T>` Does Not Replace Concurrent Collections/Algorithms

### 9.1. `volatile` Applies to the Reference, Not Automatically to `ArrayList.add`

~~~java
class RiskyRegistry {
    volatile java.util.List<String> names = new java.util.ArrayList<>();

    void add(String name) {
        names.add(name); // no synchronization for ArrayList's internal state
    }
}
~~~

Multiple threads calling `add` on **the same** `ArrayList` can still race. `volatile` on a field only governs reading/writing **the field's reference value**; it does not wrap the object's internal update logic. How to handle it:

- If there are many **readers, few writers**, and consistent snapshots are needed: create a new immutable copy and publish via `volatile`/`AtomicReference`.
- If multiple **writers modify concurrently**: use appropriate locks, `ConcurrentHashMap` for maps, suitable concurrent collections/structures, or partition state per task as requirements dictate.
- If a task only needs an already-built immutable object: hand it off through an API with HB, and avoid mutating the object/elements after publishing.

### 9.2. `CopyOnWriteArrayList` Differs from `List.copyOf`

`CopyOnWriteArrayList` is a concurrent collection: update operations create a new backing array and carry copy costs; iterators provide a stable snapshot at the time the iterator was created. It fits read/iteration-heavy, write-rare workloads of suitable size.

However, `CopyOnWriteArrayList` **is not an immutable `List`**: it still allows adding/removing elements through its API, simply managing modifications safely for the provided operations. `List.copyOf` creates an unmodifiable result; choose it when you want to **publish a read-only version** without recipients updating the collection.

### 9.3. `ConcurrentHashMap` Protects Map Operations, Does Not Freeze Values

`ConcurrentHashMap` supports concurrent access per its contract; yet if a value is a mutable object and threads access/mutate fields of that value without coordination, the map does not automatically synchronize **fields of the value object**. Furthermore, iterators on a concurrent map can be weakly consistent; do not treat them as fixed immutable snapshots. If a complete snapshot at a specific logical point in time is needed, design a proper snapshot-taking mechanism.

## 10. Copying from a Concurrently Modified Source: An Easily Overlooked Boundary

Suppose:

~~~java
List<String> source = new ArrayList<>();
// Thread A: source.add(...)
// Thread B: List.copyOf(source)
~~~

When `add` and `copyOf` can run concurrently without synchronization, there is no guarantee that `copyOf` produces a "point-in-time image" of the `ArrayList`. Data races, inconsistent data, or exceptions can occur. **Do not use `List.copyOf` as an automatic locking mechanism**.

If `source` is updated by all writers under the same lock, copy while holding that lock:

~~~java
final class LockedSource {
    private final Object lock = new Object();
    private final List<String> source = new ArrayList<>();

    void add(String value) {
        synchronized (lock) {
            source.add(value);
        }
    }

    List<String> snapshot() {
        synchronized (lock) {
            return List.copyOf(source);
        }
    }
}
~~~

This is **an illustrative snippet inside a class with `List` and `ArrayList` imported**, not a standalone program. Because writer and copier use the same `lock`, the source structure is not altered during copying. If a caller obtains a reference to the real source to mutate outside the lock, this guarantee breaks; keep the field `private` and do not expose mutable aliases.

For `Collections.synchronizedList`, when iterating or copying through the wrapper, the Javadoc requires users to synchronize manually on the wrapper's monitor during appropriate iteration operations. Avoid creating a wrapper while leaving a direct modification path through the backing list that does not follow the same convention.

## 11. Data Design Rules from Input to Reader Threads

A healthy pipeline can follow these steps:

~~~text
Mutable data source (input-handling thread)
       │
       ▼
Validate/normalize, build data
       │
       ▼
Defensive copy and finalize each immutable element
       │
       ▼
List.copyOf / Map.copyOf → structural snapshot
       │
       ▼
Publish reference via volatile / AtomicReference / lock / task handoff
       │
       ▼
Reader reads once into a local variable and only iterates that snapshot
~~~

This mechanism cleanly separates three responsibilities:

- **Builder:** performs mutation within a controlled scope, never publishing the object while under construction.
- **Publisher:** finalizes the version and transfers the reference using a mechanism with memory-consistency guarantees.
- **Reader:** receives the published reference, treats it as read-only; does not mutate element objects and does not make assumptions about when the writer updates.

When the writer creates a new version, readers already holding an old version can finish their work stably. If the application requires all readers to see updates immediately, an eventual-read snapshot model may not suffice; add coordination, versioning, or synchronization requirements per business needs.

### 11.1. Data Types Suitable as Snapshot Elements

Consider:

- `String`, `Integer`, `BigDecimal`, `Instant`, `LocalDate`: types that are immutable under standard contracts.
- Records containing only immutable types, or records whose compact constructor makes defensive copies of nested collections/arrays.
- Custom `final` classes with `private final` fields that do not leak mutable state.
- Data transfer objects separate from mutable ORM entities or caches.

Do not assume a JPA entity, an object containing a `List`, an array, or a custom mutable class is immutable simply because it has getters and no setters. Reflection/frameworks and aliases can also affect state; inspect the type's contract and how its lifecycle operates.

## 12. Which Option Fits the Workload?

| Practical need | Suggested choice | Trade-off |
| --- | --- | --- |
| Small configuration list, initialized once | `List.of` or `List.copyOf` in immutable state; pass via safe handoff | Any change requires creating another version |
| Very many readers, few writers, consistent per-read view needed | `volatile List<ImmutableElement>` + build snapshot + single assignment | Copies on every update, may cost memory/CPU |
| Multiple writers adding/editing based on old version | `AtomicReference<State>` with CAS/update, or lock | Must manage contention / lost updates |
| Listener list that rarely changes yet is iterated heavily | `CopyOnWriteArrayList` | High write/copy cost |
| Multiple threads updating a map by key | `ConcurrentHashMap` with appropriate atomic APIs | Iterator is not an immutable snapshot; values need separate safety |
| Mutable source needing a snapshot at a consistent point | Lock source on update and copy; or snapshot from a transactional data store | Synchronization has cost and may cause waiting |
| Running tasks on an executor and collecting results | `submit`/`Future.get` per memory-consistency contract | Must handle cancellation, errors, timeouts, and shutdown |

There is no single optimal structure for every application. Choose based on read/write ratio, snapshot size, consistency requirements, latency, and element mutation risk.

## 13. Common Design Mistakes

| Mistake | Why it is wrong | Direction to fix |
| --- | --- | --- |
| "`Collections.unmodifiableList` is a snapshot" | It is typically a view of a backing list | Choose `List.copyOf` to decouple structure from a mutable source |
| "`List.copyOf` made all elements immutable" | It copies element references, not a deep copy | Use immutable elements or copy each element |
| "Unmodifiable automatically gives safe publication" | Specifies no HB for a shared field read/written without synchronization | Use appropriate volatile/lock/task handoff |
| "`final List` guarantees concurrency safety" | A final reference can still point to a mutable `ArrayList` | Do not mutate after publication or synchronize mutations |
| "`volatile ArrayList` makes every `add` thread-safe" | Volatile does not lock internal `List` state | Use concurrent collections or immutable snapshots |
| "`List.copyOf` always creates a new object" | May reuse an unmodifiable instance | Do not rely on identity; use logical versions when needed |
| "Copying from a list being edited is automatically atomic" | No locking or transactional snapshot is guaranteed | Coordinate updates/copies under the same lock |
| "One thread printing right data proves no data race" | Races depend on schedule, JIT, CPU | Reason with HB and model-based testing |
| "`AtomicReference.set` suffices for multiple read-modify-write writers" | Two writers can overwrite each other | Use compare-and-set or `updateAndGet` with side-effect-free functions |
| "`record` is always deeply immutable" | Components can hold mutable arrays/Lists/objects | Defensive copy and immutable elements |
| "Reading volatile multiple times always gives the same version" | Writer can publish between reads | Capture a single local snapshot for the whole processing pass |
| "Synchronizing on `List.of` is safe" | Value-based Lists do not promise identity suitable for locking | Use a dedicated private/explicitly owned lock object/monitor |

### 13.1. Why Multithreaded Tests Cannot Replace Proper Design

A stress test running millions of times without seeing an error **does not prove** the absence of data races. The JMM permits many schedules, varying by CPU, JIT, program warmup, and execution environment. Testing should focus on invariants: each snapshot has a consistent version, readers never see unexpected mutations, multiple writers do not lose updates, and cancellation leaves no half-written state.

Solution quality comes from **reasoning about happens-before + ownership/mutability + atomicity**, then using tests to catch implementation bugs. When deep memory-model litmus testing is needed, refer to the `jcstress` tool in the OpenJDK ecosystem; it is a specialized testing tool, not a replacement for the JLS.

## 14. Self-Check Exercises with Answers

**Exercise 1.** `var source = new ArrayList<>(List.of("A")); var view = Collections.unmodifiableList(source); source.add("B");`. What does printing `view` output?

**Answer:** `[A, B]`. The wrapper is a view; when `source` changes, data observed through `view` changes.

**Exercise 2.** Replace `view` with `List.copyOf(source)` before `source.add("B")`; what is the output?

**Answer:** `[A]`. The snapshot does not reflect **structural** changes to the mutable source after copying.

**Exercise 3.** `var list = List.of(new MutableLabel("A"));`. Can `list.get(0).rename("B")` be called?

**Answer:** Yes, if `rename` is accessible and `MutableLabel` permits modification. The list disallows adding/removing elements, while the element object remains mutable.

**Exercise 4.** Which case suffices to conclude a `List` can be safely read by multiple threads when readers do not modify: `List.copyOf(List<MutableLabel>)` or `List.copyOf(List<String>)`?

**Answer:** With a fully constructed and **safely handed-off** `List<String>`, both the `List` structure and `String` elements never change, making concurrent snapshot reading straightforward. With `MutableLabel` still modified unsynchronized by another thread, `copyOf` alone is insufficient for safe reading.

**Exercise 5.** Why doesn't `volatile List<String> names = new ArrayList<>()` allow multiple threads to call `names.add(...)` safely?

**Answer:** `volatile` on **the field reference** does not make writes to `ArrayList`'s internal state atomic or synchronized.

**Exercise 6.** A writer creates `List.copyOf(input)` and assigns it to a plain field, while a reader in another thread loops reading the field. Is the reader guaranteed to observe the new update as intended?

**Answer:** There is no HB guarantee without other synchronization. Use volatile/lock/atomic or an appropriate HB handoff mechanism.

**Exercise 7.** What is wrong with calling `List.copyOf(arrayList)` at the same time another thread continuously adds/removes on `arrayList` without locking?

**Answer:** There is no atomic snapshot guarantee and no synchronization when reading/writing the source. Coordinate copying with source mutations, or use an appropriate snapshot structure.

**Exercise 8.** Does `private final List<String> names = new ArrayList<>();` make the object holding that field immutable?

**Answer:** No. The `final` field cannot be reassigned, yet the `ArrayList` contents can still be modified; if a getter or external alias operates on it, observed state can change.

**Exercise 9.** With `volatile List<String> current`, a reader accesses `current` twice in one business operation. Must both reads see the same version?

**Answer:** No. The writer may swap the reference between the two reads. Read once into a local `var snapshot = current;` and use `snapshot` for the whole operation.

**Exercise 10.** Why can `AtomicReference.set` lose updates when two writers both read and then add an element?

**Answer:** Both writers can build new copies from the same old version, and then the later writer overwrites the earlier writer's result. Use CAS/`updateAndGet` with proper retry logic, or a lock.

**Exercise 11.** What role does `Thread.join()` play in the runnable demo program?

**Answer:** It waits for the writer to finish, giving stdout a deterministic order and establishing a happens-before relationship with the main thread. Therefore, the demo does not isolate the effect of `volatile`; refer to JMM documentation to understand each mechanism.

**Exercise 12.** Is `CopyOnWriteArrayList` the same as a `List.copyOf`?

**Answer:** No. `CopyOnWriteArrayList` is a mutable collection with mechanisms supporting concurrent operations and snapshot iterators; `List.copyOf` is an unmodifiable collection. Costs and contracts differ.

**Exercise 13.** A record has a `byte[]` component and a final field. Is that record deeply immutable?

**Answer:** Not yet. Arrays are mutable; copy on input and do not return the internal array directly if data immutability is desired.

**Exercise 14.** When multiple threads only read an already-constructed `List<String>`, must a lock be held on every read?

**Answer:** If the `List` has an unchangeable structure, `String` elements are immutable, the object is safely published, and no other mutations occur, readers can read the snapshot without locking each operation. If the `List` or elements can be mutated concurrently, redesign or add synchronization.

## 15. Code Review Checklist

Before declaring a collection "read-only and safe to share," ask:

1. **Structure:** Is the collection genuinely unmodifiable, or merely a wrapper view over a mutable source?
2. **Elements:** Are the elements deeply immutable? Are any aliases still being mutated?
3. **Builder:** Are all fields/elements fully initialized before publishing? Could `this` leak during construction?
4. **Snapshot:** If copying from a mutable collection, what ensures the source is not concurrently modified during copying?
5. **Publication:** Which HB mechanism transfers the reference to readers? Volatile, lock, static init, task handoff, Future?
6. **Versioning:** Should readers capture a single local snapshot per transaction/operation?
7. **Writers:** Are there multiple writers? If so, how are lost updates prevented?
8. **API contract:** May callers modify the result? Snapshot or live view? How are ordering, nulls, and thread safety documented?
9. **Performance:** Are snapshot size, update frequency, GC/allocations, and memory footprint appropriate?
10. **Testing:** Have both functional outputs and concurrency invariants been verified rather than just checking one lucky race outcome?

## 16. Current Official Documentation

1. [Java SE 25 API – `List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): unmodifiable characteristics of `List.of`/`List.copyOf`, null, element mutability, and value-based identity.
2. [Oracle – Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html): snapshot vs. view, `copyOf`, thread-safety characteristics when elements are immutable.
3. [Java Language Specification – Threads and Locks, `17.4` and `17.5`](https://docs.oracle.com/en/java/javase/specs/jls/se21/html/jls-17.html): `happens-before`, `synchronizes-with`, and final-field semantics.
4. [Java SE API – Package `java.util.concurrent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html): memory consistency effects of executors, `Future`, and concurrent collections.
5. [Java SE API – `AtomicReference`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): atomic updates, get/set, and compare-and-set.
6. [Java SE API – `CopyOnWriteArrayList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): snapshot-style iteration and write-copy costs.
7. [Java SE API – `Collections`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): `unmodifiableList` and `synchronizedList`.
8. [OpenJDK – JEP 286](https://openjdk.org/jeps/286): `var` introduced in Java 10; this syntactic feature does not affect the Java Memory Model or synchronization characteristics.

**Lesson conclusion:** `List.copyOf` protects the **structure** of a snapshot, while immutable elements and defensive copying protect **deep state**. When multiple threads share data, use a **publication mechanism with a happens-before relationship** and avoid uncontrolled mutations after publishing. Only when those conditions work together properly is a read-only collection design trustworthy in concurrent applications.