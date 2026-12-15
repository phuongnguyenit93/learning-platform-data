# Limitations of Read-Only Data Snapshots When the Source Is Concurrently Modified by Another Thread

*Java 10 Topic — Read-Only Data Design. This lesson explains the limitations of `List.copyOf`, `Set.copyOf`, `Map.copyOf`, and approaches to publishing data to multiple threads in Java 17+ and modern JDKs. The focus is snapshot consistency, not a general introduction to concurrency.*

## 1. Key Conclusions

`List.copyOf(source)`, `Set.copyOf(source)`, and `Map.copyOf(source)` are great for **publishing an unmodifiable collection**. Given a stable and valid input, the result does not reflect subsequent additions, removals, or replacements of elements/entries in the source collection. However:

> **You cannot infer an “atomic point-in-time snapshot” merely from calling `copyOf` on a mutable source being modified by another thread.**

Specifically:

- “Unmodifiable” means recipients cannot use mutators of the resulting collection to alter its structure or element mappings.
- “Stable snapshot” (*snapshot*) means a successfully created result does not reflect **subsequent** structural/element changes to the source collection.
- “Consistent snapshot” (*consistent snapshot*) means the data pieces in the result correspond to a valid state defined by the application's synchronization model.
- “Atomic snapshot” (*atomic snapshot*) requires the data-capture operation to have a correspondingly guaranteed logical point of effect; using an ordinary copy factory **does not automatically create** this guarantee while writers are modifying the source.
- “Safe publication” (*safe publication*) means passing the reference of a fully initialized object to reader threads through a mechanism with appropriate memory guarantees, such as `AtomicReference` or a `volatile` field.

The last four terms **are not synonymous**. A collection can be unmodifiable yet **already hold inconsistent data because reading the source happened across multiple modifications**. Once copying finishes, unmodifiability cannot fix bad data that was already observed.

## 2. Example of a Risky Situation

Suppose a service stores a list of configuration codes:

~~~java
var source = new ArrayList<>(List.of("A", "B"));

// Reader thread:
var snapshot = List.copyOf(source);

// Writer thread, potentially running concurrently:
source.add("C");
~~~

If the two threads run **without synchronization**, you cannot assert that `snapshot` is guaranteed to be `[A, B]` or `[A, B, C]` in all cases. Copying may encounter state mid-modification inside an `ArrayList` not designed for unsynchronized concurrent reads and writes.

Depending on the collection, timing, and implementation, the application may observe inconsistent data, exceptions like `ConcurrentModificationException`, or other unreliable behavior. **Never write tests hoping “concurrent execution will throw one exact exception.”**

Crucial point: `List.copyOf` is a collection API. It **does not automatically manage a locking protocol for every mutable collection passed to it**.

### A Possible Sequence Leading to Confusing Results

~~~text
Time           Reader Thread                   Writer Thread
T1             Starts copying source
T2             Observes partial data
T3                                             Modifies source
T4             Continues reading remaining data
T5             Finishes or fails
~~~

This is a **risk diagram**, not a promise about internal implementation order. The compiler/JVM and collection classes are permitted to implement operations differently under the Java contract. Do not depend on `copyOf` iterating via iterator, `toArray`, or any specific internal technique.

If business logic requires the entire configuration to be consistent with itself, ensure that **data capture is coordinated with writers**.

## 3. What Does `copyOf` Guarantee — and What Does It Not?

### 3.1. When the Source Is Not Concurrently Modified

~~~java
var source = new ArrayList<>(List.of("A", "B"));
var published = List.copyOf(source);
source.add("C");

// published still contains A and B.
~~~

The result does not reflect the structural change `source.add("C")` occurring after `copyOf` completes. This is a standard use case.

Similarly:

~~~java
var rawFlags = new HashSet<>(Set.of("READ"));
var immutableFlags = Set.copyOf(rawFlags);
rawFlags.add("WRITE");
// immutableFlags does not automatically add WRITE.
~~~

~~~java
var rawConfig = new HashMap<>(Map.of("min", 1));
var immutableConfig = Map.copyOf(rawConfig);
rawConfig.put("max", 10);
// immutableConfig does not automatically add max.
~~~

`List.copyOf`, `Set.copyOf`, and `Map.copyOf` all reject invalid `null` data per their respective APIs. However, null checking **is not a synchronization mechanism**: if the source is concurrently modified, whether a null exception is thrown does not prove an atomic snapshot.

### 3.2. Claims to Avoid

Incorrect:

> “Because `copyOf` returns an unmodifiable collection, it is thread-safe and always reflects an exact point in time when any thread is updating `source`.”

More accurate:

> “Once successfully created from properly protected data, the copy is an unmodifiable collection structure. To obtain a consistent snapshot when a mutable source is shared across threads, coordinate writes and copying or use a different immutable-state/snapshot-publication model.”

Not all concurrent collections fail in the same way: concurrent implementations have different contracts. Yet even a “thread-safe collection” **does not necessarily** provide a transactional snapshot across multiple elements or multiple data structures.

### 3.3. Object Identity Is Not a Guarantee

If the source is already a suitable unmodifiable collection, `copyOf` **may reuse the source object** instead of allocating a new one. Therefore, never use `==` or allocation counts to prove a snapshot was taken.

Verifying values, unmodifiable behavior, and **how the snapshot is captured under concurrency** is what matters.

## 4. Distinguishing Four Common Data Patterns

| Source / Output | Modifiable through published reference? | Observes later source changes? | Automatically guarantees atomic snapshot while source changes? |
| --- | --- | --- | --- |
| `List.copyOf(source)` from a stable source | No | No for structural edits / element replacements | No contention needed if source is genuinely stable |
| `List.copyOf(source)` while source is mutated without synchronization | Successfully created result is unmodifiable | No for structural edits after completion | **Not guaranteed** |
| `Collections.unmodifiableList(source)` | Not through the view | **Yes**, because it is a read-only view | **No**; view does not freeze the source |
| `Collections.synchronizedList(source)` | Yes, if using wrapper API | Yes, because the wrapper is the access path to source | Locks individual operations per wrapper contract; **does not lock a multi-step sequence automatically** |
| `CopyOnWriteArrayList` | Yes; write methods create a new backing version | Yes when querying current list; old iterators keep their own snapshot | Iterators have snapshot per contract; does not automatically provide a transaction across multiple collections |
| `ConcurrentHashMap` | Yes | Yes | Iterators/views observe concurrent updates under *weakly consistent* policy; **not a whole-map atomic snapshot** |
| `AtomicReference<ImmutableState>` | Swaps whole-state reference via atomic API | New readers can receive new version | Reading one reference for **a prepared immutable state** gives a consistent snapshot of that version, provided state construction was properly protected |

“Read-only” only describes mutability through an interface; “atomic snapshot” refers to **consistency at a boundary reading multiple values**.

## 5. Approach 1 — One Shared Lock for Every Writer and Snapshot Operation

This is an easy-to-explain solution when state uses a mutable `ArrayList`/`HashMap` managed inside a single component.

~~~java
private static final Object LOCK = new Object();
private static final List<String> SHARED = new ArrayList<>();

static void addItem(String value) {
    synchronized (LOCK) {
        SHARED.add(value);
    }
}

static List<String> snapshot() {
    synchronized (LOCK) {
        return List.copyOf(SHARED);
    }
}
~~~

These are illustrative members to place inside the same class, importing `List` and `ArrayList`.

**Condition for this solution to work:** **every** path mutating the source (adding, removing, replacing elements, clearing, updating a group of values, etc.) must obey **the exact same lock**. If any writer mutates `SHARED` outside `synchronized(LOCK)`, the required guarantee is lost.

While a reader thread holds `LOCK`, no writer sharing that lock may modify the source while `List.copyOf` reads the data. The captured snapshot is a state **consistent under the component's synchronization protocol**.

### 5.1. Why Keep the Critical Section Short?

~~~java
List<String> stable;
synchronized (LOCK) {
    stable = List.copyOf(SHARED);
}
// Parse, format, send over network, or do long work OUTSIDE the lock if possible.
process(stable);
~~~

Only lock what is needed to capture data consistently. Do not hold the lock during network API calls, heavy string processing, or unrelated I/O; that blocks writers waiting on the lock. Copying can take `O(n)` time for a large list, so the trade-off between data size and writer wait time must be evaluated.

**Do not copy first and lock afterward:**

~~~java
// Wrong goal: reading the source already happened before lock protection.
var candidate = List.copyOf(SHARED);
synchronized (LOCK) {
    return candidate;
}
~~~

The lock in this example arrives too late. If a consistent snapshot is needed, **reading contents from the source** must be protected.

### 5.2. When Using Multiple Related Collections

Suppose a configuration has `products` and `prices`, and they must share a consistent version.

~~~java
synchronized (LOCK) {
    var productsCopy = List.copyOf(products);
    var pricesCopy = Map.copyOf(prices);
    // Create a snapshot object containing both.
}
~~~

If writers update `products` and `prices` under the same lock, readers can capture **both copies inside the same critical section**. Conversely, copying `products`, releasing the lock, and then copying `prices` can yield two mismatched versions.

For sources residing in databases or separate services, a Java monitor cannot replace **transactions/consistent reads** at the storage layer. Choose a consistency strategy aligned with system boundaries.

## 6. Complete Java 17+ Program: Locked Snapshot, New Publication, and COW Iterator

The following program is designed to have **deterministic output**, rather than creating a random race to see whether `ConcurrentModificationException` is thrown. It demonstrates:

1. `List.copyOf` when protected by one shared lock across writer and reader.
2. `Collections.unmodifiableList` is only a view, so it reflects the source after the writer changes it.
3. `AtomicReference` publishing a reference to a new unmodifiable snapshot.
4. A `CopyOnWriteArrayList` iterator created before an addition retains a snapshot as of iterator creation time.
5. `List.copyOf` is a **shallow** copy with respect to element objects.

~~~java
// File: ConcurrentReadOnlySnapshotDemo.java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicReference;

public class ConcurrentReadOnlySnapshotDemo {
    private static final Object LOCK = new Object();
    private static final ArrayList<String> SHARED =
            new ArrayList<>(List.of("A", "B"));

    static List<String> lockedSnapshot() {
        synchronized (LOCK) {
            return List.copyOf(SHARED);
        }
    }

    static void changeSource() {
        synchronized (LOCK) {
            SHARED.add("C");
        }
    }

    static final class MutableBox {
        String text;
        MutableBox(String text) {
            this.text = text;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        var oldSnapshot = lockedSnapshot();
        var liveView = Collections.unmodifiableList(SHARED);

        var gate = new CountDownLatch(1);
        var writer = new Thread(() -> {
            try {
                gate.await();
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                return;
            }
            changeSource();
        });
        writer.start();
        gate.countDown();
        writer.join();

        System.out.println("old snapshot = " + oldSnapshot);
        System.out.println("new snapshot = " + lockedSnapshot());
        System.out.println("read-only view = " + liveView);

        var published = new AtomicReference<>(
                List.copyOf(List.of("READ")));
        var heldSnapshot = published.get();
        published.updateAndGet(previous -> {
            var copy = new ArrayList<>(previous);
            copy.add("WRITE");
            return List.copyOf(copy);
        });

        System.out.println("held published = " + heldSnapshot);
        System.out.println("current published = " + published.get());

        var cow = new CopyOnWriteArrayList<>(List.of("X", "Y"));
        var iter = cow.iterator();
        cow.add("Z");
        var seen = new ArrayList<String>();
        iter.forEachRemaining(seen::add);
        System.out.println("COW iterator snapshot = " + seen);
        System.out.println("COW latest = " + cow);

        var box = new MutableBox("before");
        var shallow = List.copyOf(List.of(box));
        box.text = "after";
        System.out.println("shallow element = " + shallow.get(0).text);
    }
}
~~~

Run with JDK 17+:

~~~bash
javac --release 17 ConcurrentReadOnlySnapshotDemo.java
java ConcurrentReadOnlySnapshotDemo
~~~

Verified stdout:

~~~text
old snapshot = [A, B]
new snapshot = [A, B, C]
read-only view = [A, B, C]
held published = [READ]
current published = [READ, WRITE]
COW iterator snapshot = [X, Y]
COW latest = [X, Y, Z]
shallow element = after
~~~

### Explanation

- `oldSnapshot` was created before the writer added `C`; it does not change when the writer finishes. After `writer.join()`, `lockedSnapshot()` retrieves the new version `[A, B, C]`.
- `CountDownLatch` coordinates when the writer starts; `join` ensures `main` prints only after the writer finishes. **Snapshot consistency is provided by the shared lock**, not by `join` alone.
- `liveView` was created from `Collections.unmodifiableList(SHARED)` but is not a copy: after the writer alters the source and `main` waits via `join`, the view displays `C`.
- `published.get()` returns a reference to the unmodifiable list `[READ]` at that moment. `updateAndGet` creates **a new list** `[READ, WRITE]` and updates the reference; `heldSnapshot` still holds `[READ]`.
- The `CopyOnWriteArrayList` iterator was created when the list was `[X, Y]`. After `cow.add("Z")`, the old iterator still traverses `[X, Y]`, while querying the current list sees `[X, Y, Z]`.
- `MutableBox` shows that an unmodifiable collection does not imply immutable component objects. Mutating `box.text` affects the value read through `shallow`.

This program demonstrates **proper coordination patterns**; it intentionally does not perform unsynchronized access to trigger random runtime failures.

## 7. Why a Read-Only View Is Not Enough to Protect Changing Data

A wrapper:

~~~java
var source = new ArrayList<>(List.of("A", "B"));
var readOnlyView = Collections.unmodifiableList(source);
~~~

blocks:

~~~java
// readOnlyView.add("C");    // UnsupportedOperationException
// readOnlyView.remove("A"); // UnsupportedOperationException
~~~

Yet **does not block**:

~~~java
source.add("C");
// readOnlyView now observes a list containing C.
~~~

In a multi-threaded environment, merely handing an unmodifiable wrapper to consumers **does not automatically synchronize** a writer mutating the backing list with a reader traversing the wrapper. If the backing list is an ordinary mutable `ArrayList`, a synchronization protocol is still required under concurrent access.

An unmodifiable wrapper is **a contract forbidding modification through that interface**, not a copy, not a mutex, and not isolation.

To make a stable copy, you can use:

~~~java
List<String> snapshot;
synchronized (LOCK) {
    snapshot = List.copyOf(source);
}
~~~

provided **every writer** also locks on `LOCK`. Do not keep mutable references to `source` that create bypass paths outside the protocol.

## 8. `Collections.synchronizedList`: Per-Call Synchronization Is Not Enough for Compound Operations

You can use:

~~~java
List<String> shared =
        Collections.synchronizedList(new ArrayList<>());
~~~

This wrapper provides synchronization on list methods via a monitor per its contract. However, when an operation needs to traverse a sequence of elements or keep multiple steps within one logical transaction, **external synchronization on the same monitor** is needed:

~~~java
List<String> snapshot;
synchronized (shared) {
    snapshot = List.copyOf(shared);
}
~~~

When writers mutate only through `shared.add(...)`, `shared.remove(...)`, etc., or synchronize on `synchronized(shared)`, capturing the whole snapshot inside the critical section is protected.

If you still hold a variable referencing the underlying `ArrayList` and write directly through it, bypassing the wrapper/shared lock, `synchronizedList`'s synchronization is **bypassed**.

### Iteration Must Also Be Guarded Per Contract

With `Collections.synchronizedList`, when using an iterator, stream, or spliterator, the API documentation requires manual synchronization during traversal:

~~~java
synchronized (shared) {
    for (var item : shared) {
        process(item);
    }
}
~~~

The illustrative code assumes `process` exists. For long-running work, you can **copy under the lock** and iterate over the copy outside the lock:

~~~java
List<String> stable;
synchronized (shared) {
    stable = List.copyOf(shared);
}
for (var item : stable) {
    process(item);
}
~~~

Advantage: writers are not blocked for the entire duration of `process`. Trade-off: readers process **an older version** if writers update after copying, and copying costs time/memory. This is a data-model choice, not a collection bug.

## 9. `ConcurrentHashMap` and Concurrent Collections: Thread-Safe Does Not Always Mean Atomic Snapshot

`ConcurrentHashMap` supports concurrent access and updates, yet iterators/spliterators of views such as `keySet()` are described as **weakly consistent**: they may reflect some updates occurring during iteration and do not provide a transactional snapshot of the entire map.

~~~java
var current = new ConcurrentHashMap<String, Integer>();
current.put("A", 1);
current.put("B", 2);

var keys = current.keySet(); // View over a changing map.
var copiedKeys = Set.copyOf(keys);
~~~

This is an illustrative snippet importing `ConcurrentHashMap` and `Set`. If writers alter the map during copying, **you cannot claim** `copiedKeys` represents an exact atomic version of the entire map.

Once `copiedKeys` is successfully created, it is unmodifiable and does not automatically add/remove elements for **subsequent** map updates. Yet the state **collected before copying finished** still depends on the source's observation semantics.

Similarly, `Map.copyOf(concurrentMap)` yields an unmodifiable result if it succeeds, yet does not become an atomic read transaction merely from the name `copyOf`.

### Example Scenario with Two Related Values

A map stores `"used"` and `"limit"`. Writers update both under a rule. If a reader copies while writers execute individual updates, the reader may observe a pair of values that never corresponded to **one complete business state**, even though each `put` call is thread-safe.

If **two values must update together as one unit**, store them in an immutable object and swap the entire object via an atomic reference, or use a lock/transaction with shared scope. `ConcurrentHashMap` does not automatically turn a sequence of multiple updates into a transaction.

### Do Not Use the Absence of `ConcurrentModificationException` as Proof

A concurrent iterator may be designed **not to be fail-fast**; that does not mean it read a consistent snapshot. Conversely, an ordinary collection's iterator may sometimes fail to detect concurrent modification; that does not prove the operation is safe either.

**Having the right consistency contract matters more than whether an exception appears in a single run.**

## 10. `CopyOnWriteArrayList`: Snapshot Iterators, Suited for Read-Heavy/Write-Rarely Workloads

`CopyOnWriteArrayList` uses a strategy that allocates a new backing array on structural/element-mutating operations. Its iterator has a **fixed snapshot of the array at the time the iterator was created** and does not reflect later edits.

~~~java
var cow = new CopyOnWriteArrayList<>(List.of("A", "B"));
var iterator = cow.iterator();

cow.add("C");

// iterator still traverses A, B.
// cow currently holds A, B, C.
~~~

This is a **specific guarantee of `CopyOnWriteArrayList`'s iterator**, not a general guarantee for every iterator of every collection.

Consequences:

- Repeated reads/iterations while writes are rare can work nicely.
- Every write incurs the cost of copying the backing array, so large datasets with frequent updates can consume significant CPU/memory.
- Snapshot iterators do not support `remove`/`set`/`add`.
- Iterators created at different times can observe different data; for a single consistent processing pass, use **one captured iterator/snapshot** throughout that pass.
- Snapshot iterators do not prevent **mutable element objects** from changing, nor do they create an atomic snapshot across multiple distinct data sources.

When an unmodifiable list must be sent out of a component, `List.copyOf` can still be used under a **clear state constraint**. There is no need to turn every `ArrayList` into a `CopyOnWriteArrayList`: measure read/write ratios and consistency needs first.

## 11. Approach 2 — Build Immutable State, Then Publish One New Reference

Instead of sharing one mutable collection across threads, another model is:

1. Prepare a new state object.
2. Inside that object, make unmodifiable copies for its collections.
3. Only after completion, **publish one reference** to the new state via a safe mechanism.
4. Readers read the reference **once** and use that state throughout an operation.

Configuration example:

~~~java
record AppSnapshot(
        long revision,
        List<String> productCodes,
        Map<String, Integer> limits
) {
    AppSnapshot {
        productCodes = List.copyOf(productCodes);
        limits = Map.copyOf(limits);
    }
}
~~~

This is a Java 17+ illustrative snippet requiring imports for `java.util.List` and `java.util.Map`. The `record`'s compact constructor creates unmodifiable copies from the parameters. **Condition**: the two parameters must represent data that is **already consistent at construction time**; if they were read from two changing mutable collections without locking, the constructor itself cannot solve capturing two sources atomically.

Suppose `AppSnapshot` is constructed properly:

~~~java
var published = new AtomicReference<>(
    new AppSnapshot(1, List.of("A"), Map.of("max", 10))
);

// When the new version is ready:
var newer = new AppSnapshot(
    2, List.of("A", "B"), Map.of("max", 20));

published.set(newer);

// Inside a request:
var snapshot = published.get();
var revision = snapshot.revision();
var products = snapshot.productCodes();
var limit = snapshot.limits().get("max");
~~~

Benefit: readers use one fixed `snapshot` object, rather than calling `published.get()` repeatedly across lines—which could mix `revision` from an old version with `limits` from a new version.

**Do not do the following when cross-field consistency is needed:**

~~~java
var revision = published.get().revision();
var products = published.get().productCodes();
var limits = published.get().limits();
~~~

Each `get()` call can observe a different version reference because a writer may publish a new snapshot between reads.

### 11.1. `AtomicReference.updateAndGet` and Update Operations

`AtomicReference.updateAndGet` can be used to derive the next state via a transformation function:

~~~java
published.updateAndGet(previous -> {
    var newProducts = new ArrayList<>(previous.productCodes());
    newProducts.add("C");
    return new AppSnapshot(
        previous.revision() + 1,
        newProducts,
        previous.limits()
    );
});
~~~

The update function should **have no external side effects**: under contention among multiple writers, `updateAndGet` may re-invoke the function to retry CAS. Do not send emails, write to a DB, or charge money inside the update lambda assuming it only runs once.

If a change must stay synchronized with a database, queue, external cache, or out-of-memory transaction, `AtomicReference` only solves **the reference inside the Java process**, not distributed transactions.

### 11.2. `volatile` Can Also Publish a New Reference

If the update strategy is simple enough, a field:

~~~java
private volatile AppSnapshot currentSnapshot;
~~~

can be used to publish a new state reference and let readers receive the proper value per Java Memory Model visibility rules. However, `volatile` itself **does not** turn multiple read-modify-write steps into a lost-update-free transaction. If multiple writers compute `next = f(current)`, use appropriate locking or CAS.

**Do not confuse:**
- `volatile List<String> current` does not make the inner list thread-safe if writers still call `current.add(...)`.
- `AtomicReference<List<String>>` does not automatically make the inner list immutable; you must **publish a frozen list** and never mutate it afterward.
- An atomic reference provides atomicity only at the level of that reference; it does not replace consistent update mechanisms for external systems.

## 12. Shallow Immutability: List Snapshot Is Stable, Yet Elements Can Change

Suppose:

~~~java
var item = new StringBuilder("A");
var snapshot = List.copyOf(List.of(item));
item.append("B");

System.out.println(snapshot.get(0)); // AB
~~~

`snapshot` forbids `add`/`remove`, yet the `StringBuilder` element is a mutable object kept via **the exact same reference**. Editing `item` affects the value observed through `snapshot`.

In a multi-threaded application, if fields inside `item` continue to be mutated without synchronization, readers can hit **element-level data races** even though the enclosing list is unmodifiable.

For snapshots needing deep consistency, prefer:

- `String`, enums, and suitable immutable value objects.
- Records with immutable components; if a record holds mutable collections, make defensive copies in the constructor.
- Intentionally copying mutable element objects before publication under the same synchronization strategy as the source.
- Never returning a mutable reference that writers continue modifying.

Also note that `Set.copyOf` with mutable elements participating in `equals`/`hashCode` can cause lookup failures if hashes change later. `Map.copyOf` does not guarantee immutable value objects. “Unmodifiable” refers only to collection structure, not the entire object graph.

## 13. Consistency Has Multiple Levels

Not every program requires an atomic snapshot. Classify requirements before picking an implementation.

| Requirement | Example | Usually Suitable Mechanism |
| --- | --- | --- |
| Only block callers from modifying structure | Returning product category codes from stably prepared data | `List.copyOf`/`Set.copyOf`/`Map.copyOf` |
| Acceptable to observe updates over time | Read-only view for status monitoring | View with clear contract and proper synchronization |
| Snapshot of **one** mutable collection managed by multiple writers | Component parameter list | Same lock when writers mutate and readers copy |
| Iterate a list without writer changes after iterator creation | Read-mostly listener registry | `CopyOnWriteArrayList` or published unmodifiable snapshot |
| Multiple data pieces must belong to the same version | Config with feature flags + quotas | Capture under one lock/transaction, store immutable aggregate |
| Publish state versions to multiple readers | Runtime config / validated policies | `AtomicReference<ImmutableState>` or `volatile` for publication |
| Data comes from a DB and needs transactional consistency | Orders + inventory tables | Database transaction/consistent read, not just Java collection locks |

The best strategy depends on workload. One clear lock is often easier to audit than clever concurrency tricks. `CopyOnWriteArrayList` makes sense for small, read-mostly/write-rarely lists; it makes poor sense for thousands of writes per second on a large list. Atomic immutable-state typically lowers reader contention at the cost of writers building new state and managing publication, versioning, and invalidation.

## 14. Common Mistakes and Misconceptions

| Misconception | What to Understand |
| --- | --- |
| “`List.copyOf` always captures an atomic instant even while the source changes.” | No such general guarantee exists; source/capture must be protected. |
| “No `ConcurrentModificationException` means the snapshot is consistent.” | False. Fail-fast is best-effort detection in many collections, not proof of consistency. |
| “Throwing `ConcurrentModificationException` means `copyOf` is definitely not thread-safe.” | The exception reflects access violating contract; not all concurrent collections behave identically. |
| “An unmodifiable view is a snapshot.” | `Collections.unmodifiableList` still sees changes in the backing list. |
| “`Collections.synchronizedList` automatically locks external `for`/iterator loops.” | Traversal must synchronize per wrapper contract; multi-step operations need a shared lock. |
| “`ConcurrentHashMap` yields an atomic snapshot of the whole map.” | Not by default; iterators/views are weakly consistent. |
| “`CopyOnWriteArrayList` iterators always see the latest edits.” | Iterators fix a snapshot at creation time; a new iterator is needed to see later updates. |
| “`AtomicReference` makes each list element thread-safe.” | It publishes/swaps the reference; the list and elements still need their own contracts. |
| “Calling `AtomicReference.get()` multiple times always reads the same version.” | No; a writer can update between `get()` calls. |
| “Holding the lock while printing/reading network is fine since data must be consistent.” | Usually better to copy briefly under the lock and process outside the lock to avoid blocking writers. |
| “`copyOf` creates a deep copy.” | No; mutable elements still share references. |
| “`join()` replaces synchronization for every snapshot.” | `join` only waits for thread completion and sets corresponding memory edges; it does not guard concurrent operations with other writers. |
| “An old snapshot automatically learns the new state.” | No; to get fresh data, capture/publish a new version. |
| “Records are always deeply immutable.” | No; records with mutable components can still be altered without defensive copying. |

## 15. More Reliable Concurrency Testing

Race conditions often depend on timing, schedulers, and hardware. A test passing 1,000 times without errors **is not proof** that unsynchronized access is safe.

A good test should verify **designed guarantees** rather than hoping to trigger random failures:

1. **Old version preserved:** create a snapshot before a coordinated update, then verify the old snapshot lacks the added element.
2. **New version after update:** use `CountDownLatch` or `Thread.join` to confirm writer completion, then capture under the same lock and check new data.
3. **Atomic publication:** reader obtains a single immutable-state object; verify fields belonging to one revision are published together.
4. **Mutators blocked:** assert `UnsupportedOperationException` when calling `add`/`remove` on `copyOf` results.
5. **Bad inputs:** verify null collections/null elements are rejected per contract.
6. **Do not hold locks too long:** measure snapshot-creation latency on realistic workloads to assess writer impact.
7. **Multi-writer analysis:** verify no lost updates from non-atomic read-modify-write. With `AtomicReference.updateAndGet`, ensure the transformation function is safe if re-invoked.
8. **Multi-part data:** test cross-field invariants, e.g., `revision` vs. configuration contents, or limits not being less than used counts.

`CountDownLatch`, `CyclicBarrier`, or `Phaser` help schedule deterministic test steps, yet **do not fix** an unsynchronized algorithm. They simply make event order clearer in tests. For deep analysis, specialized data-race detectors/stress tools can help, yet you must still start from contracts and correctness.

## 16. Practice Exercises with Answers

### Question 1 — Copying Before Modifying the Source

~~~java
var source = new ArrayList<>(List.of("A", "B"));
var old = List.copyOf(source);
source.add("C");
~~~

**Question:** Does `old` contain `C`?

**Answer:** No. Here the source modification occurs **after** `copyOf` finishes, so `old` remains `[A, B]`.

### Question 2 — Calling Copy While a Writer Is Mutating

An `ArrayList` is shared by two threads: a writer repeatedly calls `add` while a reader calls `List.copyOf` with no synchronization.

**Answer:** You must assume neither a consistent snapshot nor that `ConcurrentModificationException` will always be thrown. Design a shared lock, stable source, or switch to an immutable-state publication model.

### Question 3 — Read-Only Wrapper

~~~java
var base = new ArrayList<>(List.of(1, 2));
var view = Collections.unmodifiableList(base);
base.add(3);
~~~

**Question:** Can `view` see `3`?

**Answer:** Yes. The wrapper is not a snapshot; it observes the backing list. In this sequential example `view` displays `[1, 2, 3]`. Under concurrent access, reads of the view must be synchronized appropriately.

### Question 4 — Which Lock Matters?

~~~java
var copy = List.copyOf(shared);
synchronized (LOCK) {
    publish(copy);
}
~~~

**Question:** Does the snippet above protect capturing the snapshot?

**Answer:** No. `copyOf` runs **before** the lock. To synchronize capture, hold the same lock during copying and ensure every writer uses that lock.

### Question 5 — Multiple References to Different Versions

~~~java
var revision = published.get().revision();
var flags = published.get().flags();
~~~

**Question:** Do both values always belong to the same version?

**Answer:** No. A writer may call `published.set(next)` between the two `get()` calls. Read `var snapshot = published.get();` **once**, then read `snapshot.revision()` and `snapshot.flags()`.

### Question 6 — CopyOnWrite Iterator

~~~java
var cow = new CopyOnWriteArrayList<>(List.of("A", "B"));
var it = cow.iterator();
cow.add("C");
~~~

**Question:** Will `it` also traverse `C`?

**Answer:** No. Iterators of `CopyOnWriteArrayList` are snapshot iterators reflecting the state at creation time. A new iterator or querying the current list will see `C`.

### Question 7 — ConcurrentHashMap

An application uses `ConcurrentHashMap` and calls `Map.copyOf(map)` while another thread updates multiple keys. Should the result be called a “transactionally consistent snapshot”?

**Answer:** No. Concurrent collections ensure their own thread-safety properties, not multi-key transactions. When a uniform version is needed, use an atomic immutable aggregate, a coordination protocol, or a source with transactional snapshot semantics.

### Question 8 — Shallow Snapshot

~~~java
var box = new StringBuilder("A");
var snapshot = List.copyOf(List.of(box));
box.append("B");
~~~

**Question:** Does the element value via `snapshot.get(0)` change?

**Answer:** Yes; it still points to the `StringBuilder` object mutated to `AB`. `copyOf` does not create a deep copy.

### Question 9 — Synchronized Wrapper

~~~java
var shared = Collections.synchronizedList(
    new ArrayList<>(List.of("A", "B"))
);
~~~

**Question:** When an iteration or snapshot must observe a stable list, what should you do?

**Answer:** Wrap the iteration/copy in `synchronized(shared)` and ensure writers only operate through the wrapper or under the same monitor. Do not mutate an underlying `ArrayList` reference exposed outside the wrapper.

### Question 10 — When Is a Strictly Consistent Snapshot Unnecessary?

A statistics module serving a near-real-time chart tolerates seeing a few updates delayed. The data is not used for accounting, quotas, or authorization.

**Answer:** Depending on the contract, a concurrent structure and weakly consistent results may be chosen to reduce contention. However, **explicitly document the accepted consistency level** rather than claiming it is a transactional snapshot. For quotas, authorization, and data with strict invariants, stronger constraints are usually needed.

## 17. Code Review Checklist

- [ ] **Can the source be concurrently modified?** List every writer, including mutation paths via aliases, sublists, iterators, and element object fields.
- [ ] **Is there a snapshot consistency requirement?** Specify the version to observe or acceptable staleness/skew.
- [ ] **Is locking uniform?** If using a monitor, do all writers and readers obey the same lock across the entire operation?
- [ ] **Multiple related collections?** Are they captured under one shared synchronization protocol or transaction?
- [ ] **Is the source a concurrent collection?** Have iterator/consistency policies been read accurately rather than assuming it is an atomic snapshot?
- [ ] **Using `Collections.unmodifiable*`?** Is it clearly understood to be a view, not a snapshot?
- [ ] **Is data safely published?** Using `AtomicReference`, `volatile`, or appropriate happens-before mechanisms?
- [ ] **Do readers take a single revision?** Reading the reference once for the whole operation rather than repeatedly calling `get`?
- [ ] **Are elements mutable?** Are deep copies/immutable values and separate synchronization needed?
- [ ] **Are concurrency cases tested with deterministic schedules?** Avoid tests relying on random exceptions.
- [ ] **Has snapshot cost been evaluated?** Consider copy time, memory, contention, and update frequency.
- [ ] **Is an old copy distinguished from current state?** If fresh data is needed, is there a mechanism to publish/rebuild snapshots?

## 18. Current Applicable Official Java Documentation

- [Java SE API — `List.copyOf` and Unmodifiable Lists](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): unmodifiable list guarantees, structural snapshots, null prohibition, and limits on mutable elements.
- [Java SE API — `Set.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html): similar behavior for unique set elements.
- [Java SE API — `Map.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): source map effects and resulting unmodifiable map.
- [Java SE API — `Collections.synchronizedList` and `unmodifiableList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): synchronized wrappers, locking requirement during iteration, and read-only views.
- [Java SE API — `ArrayList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayList.html): not synchronized by default; fail-fast iterators are not a correctness guarantee.
- [Java SE API — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): weakly consistent traversal policy and concurrent access.
- [Java SE API — `CopyOnWriteArrayList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): snapshot iterators and copy-on-write characteristics.
- [Java SE API — `AtomicReference`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): atomic reference publication and replacement, `updateAndGet`.
- [Java SE API — `CountDownLatch`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): thread coordination in tests.
- [Java Language Specification, §17 — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): Java Memory Model, happens-before, and synchronization in multi-threaded programs.
- [JEP 269 — Convenience Factory Methods for Collections](https://openjdk.org/jeps/269): background on modern unmodifiable factories; `copyOf` was added in Java 10 and continues in current JDKs.

**Takeaway:** `copyOf` is a solid tool for building an **unmodifiable collection** from already-valid data, yet **it does not replace synchronization when capturing a source under modification**. For a consistent snapshot, guard reading the source with the exact protocol writers use, or build immutable state and publish a complete version reference. For critical data, inspect the atomicity of **capture**, the safety of **publication**, and the **shallow immutability** limits of elements.
