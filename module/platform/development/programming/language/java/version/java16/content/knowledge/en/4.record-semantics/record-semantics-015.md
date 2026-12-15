# Deep Immutability, Safe Publication, and Thread-Safety Limits of Records

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, including modern Java.

Records are designed to carry data. Fields corresponding to record components are `final`, so stored references cannot be reassigned to other objects after initialization. However, that **does not automatically make referenced objects immutable**, does not guarantee deep immutability across the entire object graph, and does not automatically make all operations on a record thread-safe.

To share a record safely across multiple threads, three layers of concerns must be addressed:

1. **Deep immutability:** can components or any objects reachable from components be mutated unintentionally?
2. **Safe publication:** through what mechanism do other threads receive the record reference and how do they observe initialized state?
3. **Thread safety:** after sharing, are reads and writes on components properly protected and coordinated?

A deeply immutable, properly initialized, and safely published record is an excellent way to share read-only data snapshots. However, the `record` keyword itself does not provide those guarantees for mutable components.

## 1. `final` Component Fields Only Fix the Reference

Consider a record holding a list:

```java
import java.util.ArrayList;
import java.util.List;

record SearchState(List<String> filters) {}

List<String> source = new ArrayList<>(List.of("active"));
SearchState state = new SearchState(source);

source.add("premium");
System.out.println(state.filters()); // [active, premium]
```

The record's `filters` field is `final`, yet it holds a reference to a mutable `ArrayList`. When external code mutates the source list, the record observes that change.

Distinguish three concepts:

- **Final reference:** the reference in the field cannot be reassigned.
- **Shallow immutability:** the object's direct fields may not change, yet objects it references can still be mutable.
- **Deep immutability:** all state reachable from the object cannot be modified after creation, according to the data types' contracts.

Records guarantee that component fields are `final`. Whether deep immutability is achieved depends on component types and how constructors/accessors protect the data.

## 2. Copying Collections to Create Structural Snapshots

For lists holding immutable elements such as `String`, an independent snapshot can be created in the compact constructor:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record SearchState(List<String> filters) {
    SearchState {
        filters = List.copyOf(
            new ArrayList<>(
                Objects.requireNonNull(filters, "filters")
            )
        );
    }
}

List<String> source = new ArrayList<>(List.of("active"));
SearchState state = new SearchState(source);

source.add("premium");
System.out.println(state.filters()); // [active]
```

The constructor first makes a structural copy, then produces an unmodifiable list. The auto-generated accessor returns that snapshot list. Since elements are immutable `String`s, the record's observable contents cannot be altered via the input reference.

One detail worth noting: `List.copyOf(collection)` may reuse the input collection if it is already an unmodifiable list. A wrapper such as `Collections.unmodifiableList(source)` disallows mutation through the wrapper, yet still reflects changes if `source` is mutated elsewhere. If an independent snapshot from any input collection is required, make a copy like `new ArrayList<>(input)` before calling `List.copyOf`.

Example of an unmodifiable view still affected by its source:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("active"));
List<String> view = Collections.unmodifiableList(source);

source.add("premium");
System.out.println(view); // [active, premium]
```

Thus, "cannot be modified through the accessor" and "cannot be mutated through any alias" are two distinct requirements.

## 3. Shallow Copies Do Not Protect Inner Mutable Objects

Even after snapshotting a list, elements inside it can still be mutable:

```java
import java.util.List;

final class MutableTag {
    private String name;

    MutableTag(String name) {
        this.name = name;
    }

    String name() {
        return name;
    }

    void rename(String newName) {
        name = newName;
    }
}

record TagCollection(List<MutableTag> tags) {
    TagCollection {
        tags = List.copyOf(tags);
    }
}

MutableTag tag = new MutableTag("java");
TagCollection collection = new TagCollection(List.of(tag));

tag.rename("records");
System.out.println(collection.tags().get(0).name()); // records
```

`List.copyOf` protects the list structure, yet still holds references to the same `MutableTag` objects. When those objects change state, the record observes the changes too.

If the record must represent an immutable snapshot, convert elements to an immutable type or deep-copy according to the data model. Example:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record TagSnapshot(String name) {}

record TagCollection(List<TagSnapshot> tags) {
    TagCollection {
        tags = List.copyOf(new ArrayList<>(
            Objects.requireNonNull(tags, "tags")
        ));
    }
}

List<MutableTag> source =
    new ArrayList<>(List.of(new MutableTag("java")));

List<TagSnapshot> snapshots = source.stream()
    .map(tag -> new TagSnapshot(tag.name()))
    .toList();

TagCollection collection = new TagCollection(snapshots);
source.get(0).rename("records");

System.out.println(collection.tags()); // [TagSnapshot[name=java]]
```

`TagSnapshot` holds only immutable `String`. Data is copied into distinct values, so mutating source objects does not affect the snapshot. `Stream.toList()` has existed since Java 16 and returns an unmodifiable list; the constructor still creates its own snapshot per the record's contract.

There is no single generic deep-clone operation suitable for every object graph. When deep-copying, determine how to handle shared objects, reference cycles, immutable types, non-copyable objects, and identity relationships that must be preserved.

## 4. Arrays Also Require Defensive Copying

Arrays are mutable. If a record directly holds the input array, callers can mutate its contents after record creation:

```java
record Packet(byte[] payload) {}

byte[] source = {1, 2, 3};
Packet packet = new Packet(source);

source[0] = 99;
System.out.println(packet.payload()[0]); // 99
```

To create an independent snapshot, copy the array in the constructor and return a copy from the accessor:

```java
import java.util.Objects;

record Packet(byte[] payload) {
    Packet {
        payload = Objects.requireNonNull(payload, "payload").clone();
    }

    public byte[] payload() {
        return payload.clone();
    }
}
```

The constructor protects against mutation through the input reference; the accessor protects against mutation through the output reference. The internal array is never exposed directly.

For nested arrays such as `int[][]`, `clone()` on the outer array performs only a shallow copy. Copy each sub-array as well if a deep snapshot is needed. If an array is a component of a value record whose equality must be content-based, also customize `equals`/`hashCode` together using `Arrays.equals`/`Arrays.hashCode` or their deep counterparts. Defensive copying does not automatically change an array's default equality.

## 5. Records Do Not Automatically Make Components Thread-Safe

A record can hold an `ArrayList`, `HashMap`, or any mutable object. The `record` keyword adds no synchronization locks, does not turn collections into concurrent collections, and does not prevent threads from concurrently mutating state.

Unsafe example:

```java
import java.util.ArrayList;
import java.util.List;

record SharedState(List<String> events) {}

List<String> events = new ArrayList<>();
SharedState state = new SharedState(events);

// Thread A
state.events().add("started");

// Thread B
int count = state.events().size();
```

If two threads access the same `ArrayList` without coordination, concurrent reads and writes are not guaranteed safe. Inconsistent state or errors during collection iteration/usage can occur. The `final` component field only ensures the `events` reference is not reassigned; it does not synchronize operations on the list.

If read-only snapshot data is needed, use immutable components and expose no mutable aliases. If concurrently mutable state is needed, choose a concurrent data structure or a class with explicit synchronization responsibilities.

## 6. Final-Field Semantics Does Not Mean Comprehensive Thread Safety

The Java Memory Model has special rules for `final` fields. When an object is properly constructed, threads observing the object have special visibility guarantees regarding `final` field values after the constructor completes. For `final` references, this rule also covers state initialized prior to constructor completion in the referenced objects.

This helps records because component fields are `final`. However, do not overgeneralize this into "everything a record references is thread-safe":

- Final-field semantics protects observing properly initialized state; it does not make post-constructor mutable operations safe.
- It does not turn `ArrayList` or `HashMap` into concurrent structures.
- It does not guarantee updates made after object creation become consistently visible to other threads.
- It does not make a multi-step sequence of operations atomic.
- It does not prevent data races on shared mutable state.

Never let `this` escape while a constructor is running. For example, do not register listeners, store `this` into a static field, or invoke callbacks that could publish the object before components are fully initialized. In records, custom constructors must still adhere to this safe-initialization principle.

## 7. Safely Publishing an Immutable Record

When multiple threads need to read the same snapshot, use a safe publication mechanism. Common approaches include:

- Assigning to a `volatile` field.
- Writing and reading under the same `synchronized` lock.
- Initializing via a static initializer or `static final` field.
- Placing into a concurrent collection or task-submission mechanism with appropriate memory-consistency guarantees.
- Using `AtomicReference` when snapshots must be swapped or references updated atomically.

Example using `volatile` to publish a read-only snapshot:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record CatalogSnapshot(List<String> products) {
    CatalogSnapshot {
        products = List.copyOf(
            new ArrayList<>(Objects.requireNonNull(products))
        );
    }
}

final class CatalogStore {
    private volatile CatalogSnapshot current =
        new CatalogSnapshot(List.of());

    CatalogSnapshot current() {
        return current;
    }

    void publish(CatalogSnapshot next) {
        current = Objects.requireNonNull(next);
    }
}
```

The writer creates a new snapshot and assigns it to the `volatile` field. Readers read the reference via the same `volatile` field. A volatile write *happens-before* subsequent volatile reads of that field, safely publishing the initialized state. Because the snapshot and its list cannot be mutated through any alias, multiple readers can read concurrently without per-read locking.

`volatile` only protects reference reads/writes and visibility ordering under the memory model; it does not make an inner mutable component thread-safe. If `CatalogSnapshot` held a mutable `ArrayList` with another alias, the problem would remain.

## 8. Using `AtomicReference` to Replace Snapshots

When updates depend on the previous snapshot, `AtomicReference` provides atomic operations on the reference:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

record InventorySnapshot(Map<String, Integer> quantities) {
    InventorySnapshot {
        quantities = Map.copyOf(quantities);
    }
}

AtomicReference<InventorySnapshot> current =
    new AtomicReference<>(
        new InventorySnapshot(Map.of("SKU-1", 10))
    );

current.updateAndGet(previous -> {
    Map<String, Integer> next =
        new HashMap<>(previous.quantities());
    next.put("SKU-1", next.get("SKU-1") - 1);
    return new InventorySnapshot(next);
});
```

Each update creates a new map and a new snapshot record. `updateAndGet` atomically swaps the reference; readers obtain a consistent point-in-time snapshot.

The function passed to `updateAndGet` may be invoked multiple times under update contention. Therefore, keep the update function free of external side effects; do not send emails, write files, or increment external counters inside the lambda assuming it runs only once.

`Map.copyOf` creates a map unmodifiable through the map API. This example is safe because `String` keys and `Integer` values are immutable. If a map holds mutable values, snapshot or synchronize those values separately.

## 9. When to Use Concurrent Components Instead of Snapshots?

Not every system suits an immutable-snapshot model. If business logic requires multiple threads to concurrently update a data structure, choose an abstraction designed for concurrent updates:

| Requirement | Design approach |
| --- | --- |
| Many threads reading a rarely changing configuration | Immutable record snapshot, published via `volatile` or `AtomicReference`. |
| Many threads updating a map by individual keys | Use `ConcurrentHashMap` and clearly define required atomicity per operation. |
| Updating a counter | Use `AtomicInteger`, `LongAdder`, or synchronization matching requirements. |
| Multiple operations must succeed/fail together | Use a lock or transaction/abstraction with appropriate atomicity; do not assume multiple concurrent calls form a transaction. |
| Retaining immutable history per version | Create a new snapshot record per version and publish the new reference. |

A concurrent object can be placed inside a record, provided you understand that component's equality, ownership, and how operations are synchronized. The record only carries the reference; it does not supply an update policy.

## 10. Safety When Sharing Differs from Business Immutability

An object can be thread-safe yet mutable. For instance, a concurrent collection allows multiple threads to update safely while its contents change over time. Conversely, a record with immutable components accessed via an improper publication path still requires attention to memory visibility and reference lifecycle.

Distinguish:

- **Immutable:** state does not change after creation.
- **Thread-safe:** concurrent operations uphold the abstraction's contract.
- **Safely published:** threads receive the reference via a mechanism guaranteeing proper visibility and ordering.
- **Atomic:** an operation is observed as an indivisible unit per the API's contract.

These concepts are related but do not substitute for one another. For snapshot records, the goal is usually immutability + safe publication for multi-reader access. For continuously updated structures, concurrent abstractions or proper synchronization are required.

## 11. Misconceptions to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| Components are `final`, so inner objects cannot change. | **False** | `final` fixes the reference, not freezing the referenced object. |
| `List.copyOf` automatically deep-copies all elements. | **False** | It protects list structure, without cloning mutable elements. |
| `Collections.unmodifiableList` is always an independent snapshot. | **False** | The wrapper can reflect mutations from the source collection. |
| Records automatically make `ArrayList` thread-safe. | **False** | Operations on the component still follow `ArrayList`'s contract. |
| Final-field semantics makes all post-constructor updates safely visible. | **False** | It does not synchronize subsequent mutations. |
| Immutable snapshots published via `volatile` suit multiple readers. | **True** | Volatile write/read establishes happens-before; the snapshot must truly be non-mutable via aliases. |
| `AtomicReference` automatically makes the referenced object thread-safe. | **False** | It protects operations on the reference; object state still requires separate design. |
| A record can hold a concurrent component. | **True** | Yet ownership, equality, and concurrent operations must still be defined. |

## 12. Checklist for Designing Records Shared Across Threads

1. Which components are immutable, and which are mutable?
2. Does any external alias still retain ability to mutate objects referenced by the record?
3. Are collections independently snapshotted, including when inputs are unmodifiable views?
4. Are elements inside collections mutable? Do they need conversion to immutable snapshots or deep copying?
5. Are arrays copied in both constructor and accessor?
6. Does the constructor allow `this` to escape before initialization completes?
7. Is the record published via `volatile`, a lock, static initialization, a concurrent collection, or another mechanism?
8. Are post-publication mutations synchronized or replaced with new snapshots?
9. Do multiple fields need atomic updates as a single unit?
10. If using an `AtomicReference` update function, does it avoid side effects since it may be retried?
11. Does the record's equality/hash depend on mutable components?
12. Is the right model an immutable snapshot or a concurrent object with an update lifecycle?

**Key Takeaway:** Records make only component references `final`. For safe sharing, create deeply immutable data via snapshots and defensive copies, prevent mutable aliases from escaping, construct objects properly, and publish through an appropriate memory-consistency mechanism. If state needs concurrent updates, use concurrent abstractions or explicit synchronization; a record by itself does not make components thread-safe.

## Official Documentation

- [Java Language Specification, Section 8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [Java Language Specification, Section 17.5 — Final Field Semantics](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html#jls-17.5).
- [Java Language Specification, Section 17.4.5 — Happens-before Order](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html#jls-17.4.5).
- [Java SE 26 API — `java.util.List.copyOf`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)).
- [Java SE 26 API — `java.util.concurrent.atomic.AtomicReference`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
