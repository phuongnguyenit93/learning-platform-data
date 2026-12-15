# Publishing Data and Required Synchronization Relationships in Read-Only Data Design (Java 10+)

## 1. Two Problems That Must Be Solved Together

A Java application often constructs a list, set, or map in one thread and then lets other threads **read** it. For example, a configuration-update thread builds a new access-permission list while many request-handling threads need to observe that list.

To design this properly, distinguish **two independent requirements**:

1. **Prevent readers from modifying the data structure:** use unmodifiable collections such as `List.copyOf`, `Set.copyOf`, `Map.copyOf` (available since Java 10), or build an appropriate immutable object type.
2. **Safely publish data across threads:** ensure reader threads observe a properly initialized version according to the *Java Memory Model* (JMM) rules, especially **happens-before** relationships.

**An unmodifiable collection does not automatically create a synchronization relationship between the publishing thread and reader threads.** Likewise, declaring a reference `volatile` **does not automatically make the referenced objects immutable**.

A simple, effective pattern for **read-heavy, write-rarely** workloads is: build data independently → create an unmodifiable snapshot → publish **a single reference** via `volatile` or `AtomicReference` → readers read the reference and use only that snapshot.

## 2. Terminology: Unmodifiable, Snapshot, Publication, and Happens-Before

### Unmodifiable Data

~~~java
var source = new java.util.ArrayList<>(
        java.util.List.of("READ", "WRITE"));

var snapshot = java.util.List.copyOf(source);

// snapshot.add("ADMIN"); // Throws UnsupportedOperationException if executed.
~~~

`List.copyOf` returns a `List` that disallows adding, removing, or replacing elements directly. If the source is a mutable collection, structural changes after copying do not affect `snapshot`:

~~~java
source.add("ADMIN");

System.out.println(source);   // [READ, WRITE, ADMIN]
System.out.println(snapshot); // [READ, WRITE]
~~~

*This is an illustrative snippet inside a method.* The snapshot **does not reflect subsequent structural changes** of the source, yet it remains a **shallow copy**: if elements have mutable state, they can still be altered from elsewhere.

### Publication

Publication means making **a reference to an object** accessible from where it was created to other code, such as assigning it to a shared field so threads can read it. The question is not only “does another thread see the reference?”, but also “when it sees the reference, is it guaranteed to see the initialized values of that object and related data?”

### Happens-Before

`happens-before` is the ordering/visibility relationship in the JMM. When action A **happens-before** action B, memory effects of A are guaranteed to be visible at B according to JMM rules. The relation is built from **program order within a single thread** and **synchronizes-with** edges across threads.

Commonly used edges:

| Mechanism | Key Synchronization Relationship |
| --- | --- |
| `volatile` | A write to a `volatile` variable **happens-before** subsequent reads of that same variable in synchronization order |
| `synchronized` | Unlocking a monitor **happens-before** a subsequent lock on **the same monitor** |
| `Thread.start()` | A call to `start()` **happens-before** actions in the started thread |
| `Thread.join()` | Actions of the terminating thread **happens-before** another thread successfully returns from `join()` |
| `AtomicReference` | `get`/`set` and appropriate atomic update operations carry memory semantics specified by the API and `VarHandle` |
| `final` fields | Provide special initialization guarantees when the constructor completes properly and `this` does not escape during construction |

**Crucial point:** you do not need every kind of synchronization at once. Pick one clear publication protocol and ensure both writers and readers adhere to it.

## 3. Publishing Snapshots with `volatile`

If each update **replaces the entire** published list, `volatile` is a clear way to ensure visibility.

~~~java
import java.util.List;

public final class PermissionStore {
    private volatile List<String> current = List.of();

    public void publish(List<String> stableInput) {
        var next = List.copyOf(stableInput);
        current = next; // volatile write: publish after copying finishes.
    }

    public List<String> snapshot() {
        return current; // volatile read: obtain a published snapshot.
    }
}
~~~

This is **a standalone class** without `main`. The parameter name `stableInput` indicates the source can be safely read while `copyOf` runs; if another thread is mutating the source concurrently, the copy operation must be protected separately (section 9).

### Step-by-Step Happens-Before Explanation

Publishing thread:

1. Prepares data and ensures elements are valid.
2. Calls `List.copyOf(stableInput)` to build an unmodifiable `next`.
3. Assigns `current = next` — a **volatile write**.

Reader thread:

1. Grabs `List<String> local = current` — a **volatile read**.
2. Uses `local` to iterate or look up values; never mutates it.

If the `volatile` read follows the write in synchronization order and observes the published version, writes occurring before the `volatile write` are ordered in a `happens-before` chain to the reader thread's actions. Thus, it is not merely “getting lucky seeing the reference”: publication carries the proper memory guarantee.

**Do not equate `volatile` with “every reader instantaneously sees the new version within a fixed deadline.”** It establishes JMM visibility/ordering, not a specific scheduling or progress guarantee for individual threads.

### Reading the Reference Once per Logical Operation

~~~java
public void handle(PermissionStore store) {
    List<String> local = store.snapshot();
    int count = local.size();
    boolean canWrite = local.contains("WRITE");

    System.out.println(count + ":" + canWrite);
}
~~~

This is an **illustrative method** placed in another class. Each call to `snapshot()` may observe a different version if another thread is publishing. Therefore, when reads must be consistent **within the same operation**, capture **one local reference** and use it throughout.

Reading from the same `local` does not alter snapshot structure. This is why the **immutable snapshot + volatile reference** pattern fits read-heavy systems well.

## 4. `final` and Object Initialization Guarantees

`final` fields carry a different meaning from `volatile`:

~~~java
import java.util.List;

public final class Catalog {
    private final List<String> codes;

    public Catalog(List<String> input) {
        codes = List.copyOf(input);
    }

    public List<String> codes() {
        return codes;
    }
}
~~~

This is a complete example class without `main`. The constructor creates a snapshot and assigns it to a `final` field. According to JLS §17.5, once the constructor finishes, **final-field semantics** provide special guarantees for values initialized via `final` fields, provided the object is properly constructed—specifically **without letting `this` escape before the constructor completes**.

This is helpful when creating an object **whose state does not change after construction**.

However:

- `final List<String> codes` only prevents **reassigning the `codes` field reference**; it does not make an `ArrayList` unmodifiable. Here `List.copyOf` handles the structural aspect.
- `final` does not automatically protect mutable state inside elements, nor ensure safety for mutations happening **after the constructor**.
- If the same component must **publish multiple new versions over time**, a `final` field cannot be swapped for another version; use a holder with `volatile`/`AtomicReference` or synchronize on mutable state.
- Do not invoke callbacks, register the object in shared locations, start threads using `this`, or store `this` in a shared structure **inside the constructor** if doing so allows another thread to observe the half-constructed object.

`final` can be viewed as a solid foundation for **a single fully constructed state version**. When publishing a composite object containing both `final` fields and external data, an explicit publication mechanism should still be used if correctness depends on multiple states.

## 5. Publishing Multiple Fields Together via One Snapshot Object

Suppose a system needs to publish **the same version** of `version` and `tags`. Using two independent `volatile` fields **does not guarantee** readers see a matching pair from the same version:

~~~java
// Unsuitable design when version and tags must stay logically synchronized:
private volatile int version;
private volatile java.util.List<String> tags = java.util.List.of();

// A writer can assign version then tags.
// A reader can see the new version with old tags (or vice versa).
~~~

Both volatile reads/writes obey visibility rules, yet **they do not merge two fields into one joint atomic read/write**.

The solution is to wrap the data in a complete **snapshot object**, then publish **one reference**:

~~~java
import java.util.List;

final class ConfigSnapshot {
    final int version;
    final List<String> tags;

    ConfigSnapshot(int version, List<String> tags) {
        this.version = version;
        this.tags = List.copyOf(tags);
    }
}

final class ConfigService {
    private volatile ConfigSnapshot state =
            new ConfigSnapshot(0, List.of());

    void publish(int version, List<String> stableInput) {
        var next = new ConfigSnapshot(version, stableInput);
        state = next;
    }

    ConfigSnapshot current() {
        return state;
    }
}
~~~

These are **two package-private classes** that can be placed in the same file or separate files; no `main`. Reader:

~~~java
var snapshot = service.current(); // service is assumed to be an initialized ConfigService
int version = snapshot.version;
List<String> tags = snapshot.tags;
~~~

Here both `version` and `tags` come from **the exact same snapshot object**. Mixing fields from two versions cannot happen merely because the publisher is swapping the reference.

The snapshot object does not have to be a `record`; the example uses a `final` class for Java 10+ compatibility. In Java 17+ code, `record` is also a good choice, as long as collection components remain defensively copied and contractually immutable.

## 6. `synchronized`: Protecting Both Construction and Publication

A mutable source may be updated by multiple threads. In that case, **having `volatile` only on the snapshot variable is not enough**, because access to the source data and deciding which updates are valid must also be protected.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class LockedCatalog {
    private final Object lock = new Object();
    private final List<String> draft = new ArrayList<>();
    private volatile List<String> published = List.of();

    public void add(String value) {
        synchronized (lock) {
            draft.add(Objects.requireNonNull(value));
            published = List.copyOf(draft);
        }
    }

    public List<String> snapshot() {
        return published;
    }
}
~~~

This is a standalone class without `main`.

Roles of the two mechanisms:

- **`synchronized(lock)` on the write side:** threads calling `add` neither mutate `draft` concurrently nor copy the source while another thread is updating it. Each unlock of `lock` has a synchronization relation with subsequent locks on the same monitor.
- **`volatile published`:** once the writer completes the snapshot and assigns the reference, read-only threads calling `snapshot()` obtain the complete version without **locking `draft`**.
- **`List.copyOf(draft)`:** the published object prevents readers from arbitrarily adding, removing, or replacing elements.

**A locking protocol only holds if every modifier of `draft` uses the exact same lock.** If a `draft` reference leaks out and someone mutates it without locking, the guarantee is broken.

Do not use `synchronized(published)` to lock on a `List.copyOf` result: factory-created collections are **value-based** and unsuitable as reliable synchronization locks. Use a dedicated, stable lock object such as `new Object()`.

Another option is to guard **both reads and writes of mutable state** with the same monitor; however, once an unmodifiable snapshot is published via `volatile`, readers normally do not need to hold a lock just to traverse their snapshot.

## 7. Multiple Writers: `volatile` Cannot Replace Atomic Read–Modify–Write

The following pattern looks simple yet **can lose updates** if two threads call it concurrently:

~~~java
private volatile java.util.List<String> snapshot =
        java.util.List.of();

// Illustrative code: NOT enough to preserve two concurrent updates.
void addUnsafe(String item) {
    var next = new java.util.ArrayList<>(snapshot);
    next.add(item);
    snapshot = java.util.List.copyOf(next);
}
~~~

Both writers may read **the same old version**, each add a different element locally, and both write to the `volatile` field. The last write causes the other version not to be retained: **lost update**.

`volatile` guarantees visibility for reading/writing a single reference; it **does not turn read → copy → add → write into an atomic transaction**.

### `AtomicReference.updateAndGet`

When multiple writers must update on top of the previous snapshot, `AtomicReference<List<T>>` can be used:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

public final class AtomicCatalog {
    private final AtomicReference<List<String>> snapshot =
            new AtomicReference<>(List.of());

    public void add(String item) {
        snapshot.updateAndGet(previous -> {
            var next = new ArrayList<>(previous);
            next.add(item);
            return List.copyOf(next);
        });
    }

    public List<String> snapshot() {
        return snapshot.get();
    }
}
~~~

This is a standalone class without `main`.

`updateAndGet` applies an atomic update via compare-and-set. If another writer replaced the snapshot during computation, the update function can be **re-invoked** against the new state. Two concurrent calls adding `"X"` and `"Y"` will not lose one simply by reading the same old state, provided the update function runs properly and completes.

**Extremely important condition:** the lambda passed to `updateAndGet` must **have no external side effects**. It can be invoked multiple times under contention. Creating a local `ArrayList` and returning a new snapshot is appropriate; calling a payment API, sending emails, updating a database, or incrementing an external counter **inside the lambda** is a design flaw because side effects can repeat.

If there is only **a single writer** replacing whole versions sequentially, `volatile` may already suffice. If **multiple writers must update based on the current version**, use a shared lock or an appropriate atomic mechanism.

## 8. `Thread.start`, `join`, and High-Level Synchronization Tools

The JMM also provides straightforward relations:

- Actions of the calling thread before `thread.start()` **happens-before** actions inside the new thread.
- Actions inside a running thread **happens-before** another thread successfully returns from `thread.join()`.
- Constructs such as `CountDownLatch`, `BlockingQueue`, and classes in `java.util.concurrent` have their own synchronization contracts; use them according to their documentation.

Example:

~~~java
var config = java.util.List.copyOf(
        java.util.List.of("A", "B"));

Thread worker = new Thread(() ->
        System.out.println(config.size()));

worker.start();
worker.join(); // If placed inside a method that throws InterruptedException.
~~~

The snippet above illustrates code inside a method (not a standalone program). Calling `start()` after creating `config` creates a `happens-before` relationship from actions before `start()` to the worker thread. A successful `join()` tells the caller the worker thread has finished and establishes another `happens-before` edge back.

**Never use `Thread.sleep(...)` as a data-publication measure.** Waiting for a period of time does not create the required `happens-before` relationship. Likewise, a program “working 100 times” without synchronization does not prove it is valid under the JMM.

In the verification program in section 12, `join()` is used **for deterministic output**, not to prove that `volatile` only works with `join()`. `volatile` has its own memory guarantees independent of this test.

## 9. Risk of Mutating the Source While `copyOf` Is Running

A dangerous misconception: “Because `List.copyOf` creates a snapshot, it can definitely read an `ArrayList` safely while other threads are mutating it.”

**Incorrect.** `List.copyOf`, `Set.copyOf`, and `Map.copyOf` **do not automatically synchronize against concurrent mutations on an unprotected mutable source**.

~~~java
// UNSAFE if another thread modifies source concurrently without a lock.
var published = java.util.List.copyOf(source);
~~~

If thread A is copying `source` while thread B calls `add`, `remove`, or `set` on the source without a synchronization protocol, there is **no general guarantee of an atomic/consistent snapshot**. Depending on the collection and scheduling, you may observe unexpected data or hit exceptions; do not rely on a specific exception type to detect every race.

### Correct Approach When the Source Is Guarded by a Lock

~~~java
final Object sourceLock = new Object();
final java.util.List<String> source = new java.util.ArrayList<>();

// All writers must also use sourceLock.
void add(String value) {
    synchronized (sourceLock) {
        source.add(value);
    }
}

java.util.List<String> copyStable() {
    synchronized (sourceLock) {
        return java.util.List.copyOf(source);
    }
}
~~~

These are **two illustrative methods and two fields inside the same class**, not a full standalone program. Every place that modifies `source` must obey the same `sourceLock`, and the copy operation must hold the lock throughout reading the source.

Do not arbitrarily write `synchronized(source)` if writers are using a different lock. Monitor synchronization only works when using **the exact same lock object**.

### What If the Source Is Already an Immutable Snapshot?

If the source is already an unmodifiable collection with immutable elements, properly constructed and passed in, `copyOf` may not need to allocate a new physical copy. The API permits reusing a suitable instance. **Do not rely on `==` comparisons to infer copy behavior.**

## 10. Why `Collections.unmodifiableList` May Be Unsuitable for Publication

Consider:

~~~java
var draft = new java.util.ArrayList<>(
        java.util.List.of("A", "B"));

var view = java.util.Collections.unmodifiableList(draft);
var snapshot = java.util.List.copyOf(draft);

draft.add("C");

System.out.println(view);     // [A, B, C]
System.out.println(snapshot); // [A, B]
~~~

`Collections.unmodifiableList(draft)` creates a **view that blocks direct modification through the view reference**, yet still reflects changes to `draft`. If `draft` is modified concurrently while another thread iterates the view, race risks/iterator issues can still occur. “Unmodifiable” does not mean “thread-safe.”

Conversely, `List.copyOf(draft)` creates a **structurally** independent snapshot when the source is mutable; changing the source list after copying does not alter elements or positions in `snapshot`.

Both APIs remain used in modern Java. Choose by contract:

| Requirement | Approach |
| --- | --- |
| Structural snapshot detached from source after publication | `List.copyOf`/`Set.copyOf`/`Map.copyOf` |
| Readable view reflecting source updates made elsewhere | `Collections.unmodifiableList`/... with proper source synchronization |
| Map shared and continuously updated by multiple writers | Consider `ConcurrentHashMap` or appropriate locking; do not replace with `Map.copyOf` |
| Many readers, relatively infrequent whole-version updates | Immutable snapshot + `volatile`/`AtomicReference` |
| Multiple writers updating based on current version | `synchronized`/lock or `AtomicReference.updateAndGet` |

`ConcurrentHashMap` provides concurrent operations on a mutable map, which **differs** from the contract “readers see an unchanging whole-version snapshot.” Do not treat substituting one API for another as equivalent when consistency goals differ.

## 11. Shallow Copy and Safety When Elements Are Mutable

`List.copyOf` does not deep-copy objects held in the list. Example:

~~~java
var text = new StringBuilder("v1");
var snapshot = java.util.List.copyOf(
        java.util.List.of(text));

text.append("!");
System.out.println(snapshot.get(0)); // v1!
~~~

The output is `v1!` because `snapshot` and external code still hold **the exact same `StringBuilder` reference**. `snapshot.add(...)` is rejected, yet `text.append(...)` still mutates **the element object**.

**This matters in multi-threading:** if one thread reads `StringBuilder` while another mutates it without synchronization, a data race can still occur even though the outer `List` is unmodifiable and its reference is published via `volatile`.

Ways to address this:

- Prefer genuinely immutable elements such as `String`, immutable value classes, or properly designed structures.
- If elements are mutable, defensively copy each element into an immutable type before publishing, or apply full synchronization for internal state.
- For nested data, a single `List.copyOf(outerList)` **only protects the outer-level structure**. Mutable inner `List`s need their own snapshots for stable reads.
- With `Map.copyOf`, both **keys** and **values** can be mutable objects. It is especially dangerous if fields affecting a key's `equals/hashCode` are mutated after insertion into the map.

**Do not confuse three distinct properties:** “unmodifiable through the collection API,” “deeply immutable across the entire object graph,” and “safely published across threads” are three separate guarantees. A stable concurrent reading system may require all three.

## 12. Complete Java Program with Deterministic Output

Save the file **`PublicationSnapshotDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

public final class PublicationSnapshotDemo {
    // A snapshot reference published to readers.
    private static volatile List<String> published = List.of();

    private static void publish(List<String> stableInput) {
        published = List.copyOf(stableInput);
    }

    private static List<String> readSnapshot() {
        return published;
    }

    private static void atomicAdd(
            AtomicReference<List<String>> reference, String item) {
        reference.updateAndGet(previous -> {
            var next = new ArrayList<>(previous);
            next.add(item);
            return List.copyOf(next);
        });
    }

    public static void main(String[] args) throws InterruptedException {
        var source = new ArrayList<>(List.of("A", "B"));

        publish(source);
        var first = readSnapshot();

        // Modify source after creating the first snapshot.
        source.add("C");

        System.out.println("first=" + first);
        System.out.println("source=" + source);

        // Writer publishes new version; join keeps test output deterministic.
        Thread updater = new Thread(() -> publish(source));
        updater.start();
        updater.join();

        var latest = readSnapshot();

        System.out.println("latest=" + latest);
        System.out.println("firstStill=" + first);

        try {
            latest.add("D");
        } catch (UnsupportedOperationException ex) {
            System.out.println("directUpdate=blocked");
        }

        // Multiple writers updating based on the published version.
        var atomic = new AtomicReference<List<String>>(List.of());

        Thread firstWriter = new Thread(
                () -> atomicAdd(atomic, "X"));
        Thread secondWriter = new Thread(
                () -> atomicAdd(atomic, "Y"));

        firstWriter.start();
        secondWriter.start();

        firstWriter.join();
        secondWriter.join();

        var both = atomic.get();

        // Order of X/Y does not depend on scheduling, yet both exist.
        System.out.println("atomicSize=" + both.size());
        System.out.println("atomicHasX=" + both.contains("X"));
        System.out.println("atomicHasY=" + both.contains("Y"));

        // Shallow copy: List structure is unmodifiable,
        // mutable element state can still change.
        var mutable = new StringBuilder("v1");
        var copy = List.copyOf(List.of(mutable));

        mutable.append("!");
        System.out.println("shallow=" + copy.get(0));
    }
}
~~~

Compile and run with **JDK 17+** (all syntax/APIs in the code have been supported since Java 10):

~~~bash
javac PublicationSnapshotDemo.java
java PublicationSnapshotDemo
~~~

**`stdout` verified on JDK 24:**

~~~text
first=[A, B]
source=[A, B, C]
latest=[A, B, C]
firstStill=[A, B]
directUpdate=blocked
atomicSize=2
atomicHasX=true
atomicHasY=true
shallow=v1!
~~~

The output is designed to be **schedule-independent**:

1. `first=[A, B]`: the old snapshot does not change even after `source` adds an element.
2. `latest=[A, B, C]`: the writer creates and publishes a version after the source updated; `join()` ensures `main` reads only after the writer finishes.
3. `directUpdate=blocked`: `List.copyOf` results disallow structural modification.
4. `atomicSize=2` and both `atomicHas...=true` lines: both additions via `AtomicReference.updateAndGet` are reflected. **`both` is not printed directly** because `X`/`Y` could appear in either order.
5. `shallow=v1!`: the snapshot list still observes changes to a shared `StringBuilder`.

**Do not treat a single successful run as complete proof under the JMM.** Correctness of publication mechanisms must rest on **specified happens-before relationships**, not test results alone. The program uses `join` for deterministic output, so the test itself does not isolate and measure `volatile`'s effect by itself.

## 13. Common Design Mistakes

### Mistake 1: Ordinary Field Holding a Snapshot and Expecting All Threads to See New Versions

~~~java
// Insufficient as a safe publication protocol if writer/reader
// lack an appropriate happens-before relationship.
private List<String> current = List.of();

void publish(List<String> stableInput) {
    current = List.copyOf(stableInput);
}
~~~

`List.copyOf` protects element structure, yet **does not automatically create happens-before** for writes/reads of the `current` field between two threads. If threads access the same field without a proper synchronization relationship, visibility issues/data races can occur.

**Fix:** if this is a version-replaced field with multiple concurrent readers, use `volatile`, `AtomicReference`, or a lock enforcing the right protocol.

### Mistake 2: Using `volatile` While Still Mutating the Referenced Collection

~~~java
private volatile List<String> current = new ArrayList<>();

// NOT safe for concurrent readers just because current is volatile:
// current.add("A");
~~~

`volatile` applies only to **reading/writing the `current` reference**; it does not make `add` operations on `ArrayList` concurrency-safe. If writers and readers access a mutable `ArrayList` directly, races can still happen.

**Fix:** build a new version and publish an unmodifiable snapshot, or use a concurrent collection/locking mechanism matching requirements.

### Mistake 3: Using Multiple `volatile` Fields for One Logical State

Two `volatile` fields can be observed at **two different versions**, even though each field is read properly.

**Fix:** bundle fields that must be consistent into **one snapshot object** and publish via a single reference; readers read the reference once.

### Mistake 4: Swapping Snapshots via `volatile` When Multiple Writers Edit Based on the Old Snapshot

The sequence `read current → build next → write current` is not an atomic transaction, so updates can be lost.

**Fix:** use `synchronized` with a shared lock or `AtomicReference.updateAndGet`/CAS where suitable. Lambdas for CAS must avoid side effects because they may retry.

### Mistake 5: Copying a Mutable Source While It Is Being Modified Without Synchronization

`copyOf` does not lock the source for you. A snapshot built while the source is concurrently mutated may not reflect a consistent state.

**Fix:** build on a thread-confined source, hold the same lock for both updates and copying, or use a dedicated snapshot mechanism.

### Mistake 6: Synchronizing on the `List.copyOf` Collection Itself

Objects from unmodifiable factories are value-based; do not use their identity for `synchronized`.

**Fix:** choose a stable monitor you own, such as `private final Object lock = new Object();`.

### Mistake 7: Mutable Elements Inside a Snapshot

Snapshots only copy structure; if mutable element objects continue to be mutated elsewhere, observed data can change and races can occur.

**Fix:** design immutable elements or defensively copy down to the necessary depth; if impossible, enforce synchronization on elements.

## 14. Synchronization Mechanism Selection Table

| Situation | Approach | Things to Remember |
| --- | --- | --- |
| Configuration object created once, all fields immutable | `final` fields + proper constructor, clear publication | Do not let `this` escape during constructor |
| Single writer periodically replacing whole snapshot | `volatile List<T>`/`volatile ConfigSnapshot` | Source must be stable during copy; keep snapshot unmodifiable |
| Multiple writers appending on top of current version | `AtomicReference.updateAndGet` or shared lock | Avoid side effects in lambdas that may retry |
| Multiple fields must agree on the same version | One snapshot object + one published reference | Read the reference once per operation |
| Mutable source with multiple writers | Consistent `synchronized`/`Lock` | Use the same mechanism when copying the source |
| Inner elements can be modified | Copy elements or synchronize separately | `List.copyOf` is not a deep copy |
| Need a continuously updated map | `ConcurrentHashMap` or suitable locking | Differs from an immutable map snapshot |
| Only want to restrict direct edits through a reference | Unmodifiable view, with synchronization protocol if source changes | View can reflect source updates |

## 15. Self-Check Questions

### Question 1: Is `List.copyOf` enough to publish safely to another thread?

**Answer:** Not by itself in every sharing model. It provides an unmodifiable list and a structural snapshot. **Passing the reference across threads** still requires a publication path with an appropriate `happens-before` relation (e.g., `volatile`/`AtomicReference`, same monitor, or start/join relations), aside from special initialization guarantees where applicable.

### Question 2: Does `volatile List<String> current` make `current.add("X")` safe?

**Answer:** No. `volatile` protects reads/writes of the **field reference**, not synchronizing mutations on the collection's mutable contents. Publish a new snapshot instead of mutating a shared collection directly, or use an appropriate concurrent structure/lock.

### Question 3: If two writers both execute `current = List.copyOf(next)`, can updates be lost?

**Answer:** Yes, if `next` is computed from an old `current` version and each writer performs a separate **read–modify–write** sequence. Use `AtomicReference.updateAndGet` or a shared lock to update atomically against the current state.

### Question 4: Is it safe to lock when copying a source if another writer does not use that lock?

**Answer:** No. `synchronized` creates mutual exclusion only when all parties share the same lock. An unlocked writer can still mutate the source while copying is in progress.

### Question 5: Why read `var local = published;` once?

**Answer:** If `published` is swapped for a new snapshot between multiple reads, code could mix data from different versions. Holding a local reference to an immutable snapshot object keeps the same operation reading a consistent version.

### Question 6: If a snapshot holds `StringBuilder`, is it truly deeply immutable?

**Answer:** No. `StringBuilder` remains mutable and can be shared; mutating that object still changes what is observed through the snapshot. Immutable element data or dedicated protection/copying is required.

## 16. Conclusion and Official Sources

- **Read-only data and safe publication are two distinct goals**: `List.copyOf` alone cannot replace `happens-before`, nor can `volatile` alone replace content immutability.
- For **read-heavy/write-rarely** models, building an **unmodifiable snapshot from a stable source** and publishing via `volatile` or `AtomicReference` is a clean design.
- **`final` fields** provide special initialization guarantees when the constructor does not let `this` escape; they do not make all reachable objects deeply immutable.
- **`synchronized`** guards source reads/writes with the same lock; `AtomicReference.updateAndGet` supports multi-writer atomic updates, though lambdas may retry.
- Readers should **capture one local snapshot reference** to avoid mixing versions within an operation.
- **`Thread.start` and `join` also establish happens-before relationships**, whereas `sleep` is no visibility guarantee.
- When a snapshot holds mutable elements or the source is mutated during copying, extra protection must be designed; **no copy API automatically eliminates all races**.

Official references (current knowledge):

- [Java Language Specification, §17.4.5 — Happens-before Order (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-17.html#jls-17.4.5)
- [Java Language Specification, §17.5 — final Field Semantics (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-17.html#jls-17.5)
- [Java SE 26 — List.copyOf, Unmodifiable Lists](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))
- [Java SE 26 — AtomicReference.updateAndGet](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html#updateAndGet(java.util.function.UnaryOperator))
- [Oracle — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/26/core/creating-immutable-lists-sets-and-maps.html)
