# Updating by Creating New Values and Preserving Old Snapshots

In **Data Oriented Programming (DOP)**, one way to reduce shared mutable state is to structure a processing operation as a function that takes old data and returns **new data**. The old value is not mutated in place, so anything still holding it can continue reading the same contents as before the update.

This technique is useful when you need before/after comparisons, undo, concurrent processing, history tracking, and program testing. However, **creating a new object does not automatically guarantee the old snapshot is immutable**: if the new and old objects share a mutable list or child object, future updates can still alter data that was supposedly captured.

This lesson belongs to the **Immutability** chapter, covering how to produce new values, protect old snapshots, distinguish copying from structural sharing, and weigh memory costs, batch processing, ECS, and SIMD in data-oriented systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how reassigning a reference differs from modifying the referenced object itself.
2. Implement `oldState -> newState` updates without mutating `oldState`.
3. Know when Java `record`, `final`, `List.copyOf`, or `Set.copyOf` are enough to keep snapshots stable, and when they are not.
4. Distinguish **shallow copy**, **deep copy**, **copy-on-write**, and **structural sharing**.
5. Design version history, undo, snapshot publication under concurrency, and controls on history retention costs.
6. Choose appropriate times to use local mutation, batch updates, or persistent structures instead of repeatedly copying the entire dataset.

## 2. From In-Place Mutation to Producing New Values

Suppose learner `U01` completed lesson `intro`, and later completed `arrays` as well.

**In-place update:**

~~~text
state = { learnerId: U01, lessons: [intro] }
oldView ------+
              |
current ------+----> same mutable object

current.lessons.add(arrays)

oldView and current may both see [intro, arrays].
~~~

**Immutable update:**

~~~text
v0 = Progress(U01, {intro}, version=0)
        |
        | complete(arrays)
        v
v1 = Progress(U01, {intro, arrays}, version=1)

history[0] ------> v0  (still has only intro)
latest     ------> v1  (has intro, arrays)
~~~

What changes is the **`latest` reference**, which is reassigned to point to the new value `v1`; the contents of `v0` are not modified. If a history viewer still holds `v0`, it can inspect the exact initial version.

A common formulation is:

~~~text
newState = update(oldState, command)
~~~

A reliable update function should:

- Read the old state, validate the command, and construct the new state.
- Not modify objects or collections owned by the old state.
- Not produce observable changes through shared references.
- Specify clearly what happens when a command is repeated or makes no content change.
- Return a clear result, letting the caller decide when to publish the new value.

**Note:** immutability does not mean every variable must be declared `final`. You can reassign a `current` variable from `v0` to `v1` while both values remain immutable. Likewise, mutable temporary variables inside a function can be acceptable as long as they are not exposed outside.

## 3. Old Snapshots Are Only Reliable When Inner Components Are Safe Too

These concepts must be distinguished:

| Term | What is protected | Limitations |
| --- | --- | --- |
| `final` / Java `record` field | The field cannot be reassigned after construction | The referenced object can still be mutable |
| Unmodifiable collection | Prohibits mutating operations via that collection's API | May be a view of a mutable source or contain mutable elements |
| Shallow copy | A new container is created | Inner elements may still share references |
| Deep copy | Copies components needing isolation across inner layers | Consumes resources; requires determining the exact copy scope |
| Immutable value | Observable state does not change after creation | Must guarantee all relevant access paths |
| Snapshot | A value at a point in time kept for later inspection | Does not persist forever unless references or durable storage are kept |

### 3.1. Pitfall with a record holding a mutable list

~~~java
import java.util.ArrayList;
import java.util.List;

record BadSnapshot(List<String> lessons) {}

var source = new ArrayList<>(List.of("intro"));
var before = new BadSnapshot(source);

source.add("arrays");
System.out.println(before.lessons()); // [intro, arrays]
~~~

`record` keeps the `lessons` field `final`, yet both `source` and `before.lessons()` point to the same `ArrayList`. No copy was created. The value `before` changed observably even though the field itself was never reassigned.

~~~text
source -------------+
                    |
                    v
             [mutable ArrayList]
                    ^
                    |
before.lessons -----+
        (final reference)
~~~

### 3.2. Unmodifiable view vs. independent snapshot

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

var source = new ArrayList<>(List.of("intro"));
var readOnlyView = Collections.unmodifiableList(source);
source.add("arrays");

System.out.println(readOnlyView); // [intro, arrays]
~~~

`Collections.unmodifiableList` disallows edits *through* `readOnlyView` but still sees updates to `source`. If you want to capture the list's contents at a point in time, consider:

~~~java
var copied = List.copyOf(source);
source.add("maps");

System.out.println(copied); // [intro, arrays]
~~~

`List.copyOf` creates an unmodifiable list with contents taken from the source at call time; depending on the source, the implementation may reuse an already-immutable object. With immutable `String` elements, this snapshot is content-stable. **With mutable elements, `List.copyOf` is still a shallow copy**.

### 3.3. Mutable elements break a snapshot even when the container is copied

~~~java
import java.util.List;

final class MutableNote {
    String text;
    MutableNote(String text) { this.text = text; }
}

record NotesSnapshot(List<MutableNote> notes) {
    NotesSnapshot { notes = List.copyOf(notes); }
}

var note = new MutableNote("Initial version");
var snapshot = new NotesSnapshot(List.of(note));

note.text = "Modified";
System.out.println(snapshot.notes().get(0).text); // Modified
~~~

To store a stable snapshot, you can map child data into a record containing only immutable components:

~~~java
record NoteValue(String text) {}
record SafeNotes(List<NoteValue> notes) {
    SafeNotes { notes = List.copyOf(notes); }
}

var safe = new SafeNotes(List.of(new NoteValue(note.text)));
note.text = "Further change";

// safe.notes().get(0).text() is still "Modified".
~~~

The mapping above **captured the string value** at the time `NoteValue` was constructed. If storing objects that contain arrays, mutable `Date`s, or nested collections, further care is still needed. There is no universal `copyOf` call that automatically turns every object graph into deeply immutable data.

## 4. Java 17: Complete Program Updating via New Snapshots

Let's represent progress with a `Progress` record:

- `learnerId`: non-empty learner ID.
- `completedLessonIds`: set of completed lesson IDs; no mutating API, elements are immutable `String`s.
- `version`: non-negative version, incremented only if state actually changes.

Here is a **standalone program that can be saved in `ProgressSnapshots.java` and run on Java 17+**:

~~~java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public final class ProgressSnapshots {
    private ProgressSnapshots() {}

    public record Progress(
            String learnerId,
            Set<String> completedLessonIds,
            long version
    ) {
        public Progress {
            learnerId = Objects.requireNonNull(
                    learnerId, "learnerId"
            ).strip();
            if (learnerId.isEmpty()) {
                throw new IllegalArgumentException("learnerId is empty");
            }

            completedLessonIds = Set.copyOf(
                    Objects.requireNonNull(
                            completedLessonIds, "completedLessonIds"
                    )
            );
            if (completedLessonIds.stream().anyMatch(String::isBlank)) {
                throw new IllegalArgumentException(
                        "Lesson ID must not be blank"
                );
            }
            if (version < 0) {
                throw new IllegalArgumentException("Negative version");
            }
        }
    }

    public static Progress complete(
            Progress current,
            String rawLessonId
    ) {
        Objects.requireNonNull(current, "current");

        String lessonId = Objects.requireNonNull(
                rawLessonId, "lessonId"
        ).strip();
        if (lessonId.isEmpty()) {
            throw new IllegalArgumentException("lessonId is empty");
        }

        // Repeated operation does not create a new version.
        if (current.completedLessonIds().contains(lessonId)) {
            return current;
        }

        // Mutable workspace stays strictly inside this method.
        Set<String> nextIds = new HashSet<>(
                current.completedLessonIds()
        );
        nextIds.add(lessonId);

        // Constructor encapsulates data into a new snapshot.
        return new Progress(
                current.learnerId(),
                nextIds,
                Math.addExact(current.version(), 1)
        );
    }

    public static void main(String[] args) {
        Progress v0 = new Progress("U01", Set.of("intro"), 0);
        Progress v1 = complete(v0, "arrays");
        Progress same = complete(v1, "arrays");

        System.out.println(
                v0.completedLessonIds().contains("arrays")
        ); // false

        System.out.println(
                v1.completedLessonIds().contains("arrays")
        ); // true

        System.out.println(v0.version()); // 0
        System.out.println(v1.version()); // 1
        System.out.println(same == v1);   // true
    }
}
~~~

**Contract analysis:**

1. The compact constructor normalizes the learner ID and checks invariants of a record.
2. `Set.copyOf` prevents callers from modifying the set through the accessor. Here elements are `String`s, with no mutable internal state.
3. `complete` takes the current `Progress` and does not call `add` on the old set. Mutation happens only on the temporary `nextIds`.
4. Completing an already-completed lesson returns the same snapshot: an **idempotent** operation under the rule "a learner completes a lesson once."
5. `Math.addExact` detects integer overflow instead of wrapping `version` around to negative or unexpectedly small values.
6. `version` is the **logical version of this Progress**; it is not by itself a global clock and does not by itself guarantee atomic updates across servers.

What the program **does not** yet check: whether the lesson exists in the repository, whether the learner has permission to take it, or whether completion order is valid. Those are constraints outside a single snapshot's scope and must be checked at a layer that has sufficient data.

### 4.1. Representing versions over time

~~~text
t0  v0: {intro}                  version=0
         |
         | complete(arrays)
         v
t1  v1: {intro, arrays}          version=1
         |
         | complete(maps)
         v
t2  v2: {intro, arrays, maps}    version=2
         |
         | complete(maps) again
         v
t3  v2: {intro, arrays, maps}    version=2
~~~

Values `v0` and `v1` can still be read if references to them are kept. The repeated operation at `t3` does not create another version because the resulting data is identical to `v2` under the chosen contract.

## 5. Full Copy, Copy-on-Write, and Structural Sharing

When updating only a single field in large data, copying the entire object graph can be very expensive. Techniques have different cost profiles:

- **Full copy:** copies the entire dataset or container, then modifies the copy. Easy to visualize, but cost grows with the size of the copied data.
- **Copy-on-write (COW):** defers or restricts copying until a write is needed. Implementation may copy the entire array, copy the affected region, or copy by pages.
- **Structural sharing:** the new snapshot reuses unchanged **immutable** branches; only new nodes along the path to the updated location are created.
- **Persistent data structure:** a structure where updates preserve old versions. Many efficient implementations use structural sharing.

### 5.1. Sharing immutable child objects

Suppose an order consists of multiple lines, each being a record with immutable fields:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

record OrderLine(String sku, int quantity, BigDecimal unitPrice) {
    OrderLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Negative unit price");
        }
    }
}

record Order(String orderId, List<OrderLine> lines) {
    Order {
        Objects.requireNonNull(orderId, "orderId");
        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
    }
}
~~~

A function changing one line's quantity builds a new list, while reusing unchanged `OrderLine` instances:

~~~java
// Place this static method inside a Java processing class.
static Order changeQuantity(Order before, String sku, int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be > 0");
    }

    var next = new java.util.ArrayList<OrderLine>();
    boolean found = false;

    for (OrderLine line : before.lines()) {
        if (line.sku().equals(sku)) {
            next.add(new OrderLine(
                    line.sku(), quantity, line.unitPrice()
            ));
            found = true;
        } else {
            next.add(line);
        }
    }
    if (!found) {
        throw new IllegalArgumentException("SKU does not exist");
    }
    return new Order(before.orderId(), next);
}
~~~

~~~text
Order v0:  list0 -> [Line A] [Line B]  [Line C]
                         |                |
Order v1:  list1 -> [Line A] [Line B'] [Line C]
                         |                |
                    same immutable   same immutable
                    object           object
~~~

Unchanged lines are safely shared because `String`, `int`, and `BigDecimal` have suitable value semantics. **The outer list is still copied**, so this is not yet an optimal persistent collection for extremely large lists.

### 5.2. Structural sharing in persistent structures

Consider an immutable tree:

~~~text
Old snapshot:                 New snapshot:
       Root0                       Root1 (new)
       /   \                      /     \
      A     B                    A       B' (new)
     / \   / \                  / \      /  \
    C   D E   F                C   D    E    F' (new)
~~~

`A`, `C`, `D`, and `E` are shared. `Root0`, `B`, and `F` still serve the old version, while `Root1`, `B'`, and `F'` form the new version.

Persistent vector, trie, or HAMT libraries typically create a number of nodes related to the depth of the structure instead of copying all `n` elements. Actual complexity depends on the algorithm, branching factor, representation, element size, and runtime.

**Never share a mutable child object** and expect structural sharing to protect snapshots on its own. Sharing safety rests on the immutability of shared nodes and values.

## 6. Keeping Snapshot History and Undo

A created snapshot **does not stay saved forever automatically**. Once no references remain from the program and there is no durable storage copy, the runtime can reclaim it.

Simple in-RAM history:

~~~java
import java.util.ArrayList;
import java.util.Set;

var v0 = new ProgressSnapshots.Progress("U01", Set.of(), 0);

var history = new ArrayList<ProgressSnapshots.Progress>();
history.add(v0);

var v1 = ProgressSnapshots.complete(v0, "intro");
history.add(v1);

var v2 = ProgressSnapshots.complete(v1, "arrays");
history.add(v2);

System.out.println(history.get(0).completedLessonIds()); // []
System.out.println(history.get(1).completedLessonIds()); // [intro]

var viewedOldVersion = history.get(1);
System.out.println(viewedOldVersion.version()); // 1
~~~

The `history` list here is a **mutable container** with a clear owner, while the `Progress` instances stored inside are snapshots that are never mutated in place. That aligns with DOP: reducing shared mutable state where history must be read, rather than banning every modifiable structure.

**Two types of undo:**

1. **Navigate back to inspect:** change the display reference to `v1`. Does not necessarily record a new transaction.
2. **Audited undo:** create a **new version** carrying the desired contents (for instance `v3` having the same lesson set as `v1`), and record a new change. History still reflects the undo action, avoiding silently "rolling back" version numbers.

If the system needs recovery across restarts, keeping `history` only in RAM is insufficient; snapshots or an event log must be saved to durable storage.

### 6.1. Snapshots and event sourcing differ

| Concept | What is stored? | When suitable |
| --- | --- | --- |
| Snapshot | State at a point in time | Inspection, fast recovery, before/after comparison |
| Event log | Sequence of events that occurred | Auditing, replaying history, understanding why state changed |
| Event sourcing | Uses events as the source of truth to rebuild state | Domains requiring a decision audit trail and accepting extra operational cost |
| Snapshot in event sourcing | State computed as of an event checkpoint | Reduces the number of events that must be replayed |

**Do not equate** "using immutable records" with "having implemented event sourcing." You can have immutable snapshots without storing events at all, and you can also have event sourcing with internal mutable state during replay.

## 7. Batching Updates to Avoid Repeated Copying

Suppose there are `n` completed lessons and `k` new IDs to add. Calling `complete` from section 4 `k` times in a row can create a new set after **each** ID addition. As the set grows larger, cumulative copying cost can become high.

Instead, if the contract allows **one version for the entire batch**, accumulate all changes into a temporary `HashSet` and publish a single snapshot:

~~~java
// Can be added to the ProgressSnapshots class in section 4.
public static Progress completeBatch(
        Progress current,
        java.util.Collection<String> rawLessonIds
) {
    java.util.Objects.requireNonNull(current, "current");
    java.util.Objects.requireNonNull(rawLessonIds, "rawLessonIds");

    var nextIds = new java.util.HashSet<>(
            current.completedLessonIds()
    );

    for (String raw : rawLessonIds) {
        String id = java.util.Objects.requireNonNull(
                raw, "lessonId"
        ).strip();
        if (id.isEmpty()) {
            throw new IllegalArgumentException("lessonId is empty");
        }
        nextIds.add(id);
    }

    if (nextIds.equals(current.completedLessonIds())) {
        return current;
    }

    return new Progress(
            current.learnerId(),
            nextIds,
            Math.addExact(current.version(), 1)
    );
}
~~~

Advantages:

- Only one mutable working set is created for the whole batch.
- If any ID is invalid, the method throws an exception; the temporary set is never published, and the input snapshot remains intact.
- On success, the new `Progress` encapsulates a readable but unmodifiable completion set.
- Already-present IDs are ignored thanks to `Set` semantics.
- If the batch produces no change, the method returns `current` itself.

Something to align with the business domain: **a batch increments version once**, not once per ID. If individual events must each have their own version, timestamp, and audit record, logs or versioning must be represented at the event level.

In terms of cost, with expected hash lookup, copying a set of `n` elements and adding `k` IDs is usually favorable compared to repeatedly copying the entire set after each ID. Still, this remains **a full copy of the set once per batch**; for extremely large sets and tiny updates, a persistent structure may be worth considering.

## 8. Reading Snapshots and Publishing New Versions Across Threads

Immutable snapshots help readers keep a stable value: thread A can iterate over `v0` while thread B computes `v1`, as long as no shared mutable objects are exposed.

However, **data immutability does not mean atomic updating of a shared reference**. Two threads reading `v0` and computing new values can overwrite each other's results if they simply assign a variable without synchronization.

Within a Java process, `AtomicReference` can be used:

~~~java
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

var initial = new ProgressSnapshots.Progress(
        "U01", Set.of(), 0
);
var latest = new AtomicReference<>(initial);

var updated = latest.updateAndGet(
        state -> ProgressSnapshots.complete(state, "intro")
);

// Readers can keep this reference for as long as needed:
var stableView = latest.get();
System.out.println(stableView.completedLessonIds());
~~~

`AtomicReference.updateAndGet` performs the reference update atomically and may **re-invoke** the update function if contention occurs. Therefore, the update expression should be **pure with respect to its input data**—never send emails, write to a database, charge payments, or emit non-repeatable events inside the lambda.

The guarantees in the example apply only to one `AtomicReference` inside **a single JVM**. It does not by itself guarantee durable writes, atomic updates across multiple references, cross-table data integrity, or multi-server synchronization.

### 8.1. Optimistic concurrency when persisting to a database

When a client submits a command based on `version=7`, the system can write only if the version in the database is still 7:

~~~sql
-- Example using data-access library placeholders.
UPDATE learner_progress
SET completed_lesson_ids = :next_completed_ids,
    version = version + 1
WHERE learner_id = :learner_id
  AND version = :expected_version;
~~~

The application must check the **updated row count**: `1` means applied; `0` means the record was not found or the version changed. On conflict, it can return an error or reload the latest state and recompute the command per business policy.

The `:...` notation illustrates parameter-binding placeholders; prepared-statement syntax depends on the database engine and library. Never concatenate input strings directly into SQL.

When an operation spans multiple records, such as completion plus a summary table, changes requiring atomicity must use **appropriate transactions** and constraints at the authoritative data source. A `version` field inside a record does not replace those guarantees.

## 9. Memory and Time: No Single Strategy Is Optimal Everywhere

| Representation/update approach | Typical update cost | Advantages | Limitations |
| --- | --- | --- | --- |
| Mutate a mutable field directly | Can be `O(1)` | Few allocations; useful in a data region belonging exclusively to one task | Old snapshot is lost unless copied; sharing must be controlled |
| Copy entire `n`-element array/list | `O(n)` time and new memory | Simple to implement and test | High cost for a small change |
| Copy a `Map` with `n` keys | Usually `O(n)` to build copy | Immutable child data can be shared | High allocation cost when map is large |
| Persistent tree/trie | Usually copies a number of nodes proportional to depth, depending on structure | Preserves old versions and shares branches | Adds nodes, pointers, library complexity |
| Batch in mutable workspace then emit snapshot | Copies per batch, not per element | Balances immutability contract and speed | Requires managing ownership and publish timing |
| Store events only, rebuild state | Event write cost can be small | Preserves detailed action history | Reading/replay has cost; operational complexity |

These figures are directional: the same `O(n)` still has very different real costs due to allocation, GC, locality, boxing, and element size. Choosing the right structure requires measuring under real load.

### 9.1. Cost of retaining history

If each snapshot is a full copy of an `n`-element map and `k` versions are kept, memory for the copies alone can approach `O(n × k)`, not counting shared child elements. With persistent structures, only new nodes typically need allocation per version, yet old snapshots still keep the nodes they use alive, so memory still grows when retaining long histories.

Policies must specify:

- How many versions to keep in RAM and for how long?
- Are durable snapshots needed across restarts?
- Can state be recovered from canonical data or an event log instead of keeping every snapshot?
- Which snapshots are eligible to be dropped so GC can reclaim memory?
- Are personal data rules and retention limits affected when keeping many historical copies?

Retaining snapshots is a product and operational decision, not merely an implementation detail.

### 9.2. Measuring performance by usage pattern

A proper benchmark should specify:

1. `n` existing elements, `k` elements modified per operation or per batch.
2. Read/write ratio, snapshot creation frequency, and number of retained versions.
3. Full-record reads, random lookups by key, or sequential scans of one field.
4. Update time, total allocations, live memory, GC, and history recovery cost.
5. Correctness: old snapshots retain their contents; concurrent updates do not lose accepted data.

JMH can be used to measure small Java code segments and application profiling to observe allocations/GC. Do not conclude that records, `final`, or persistent collections are always faster simply because they reduce mutation.

## 10. Connection to AoS, SoA, ECS, Batching, and SIMD

DOP considers **data contracts** alongside **how data is traversed and laid out in memory**. Immutability is useful for exchange boundaries and history retention; high-performance compute regions may need different representations.

~~~text
JSON / message / event
       |
       v
Validate + normalize
       |
       v
Immutable input snapshot
       |
       v
Workspace owned exclusively by one batch/system
(numeric arrays or local mutable structure)
       |
       v
Verify invariants + publish result snapshot
       |
       +----> multiple readers
       +----> history if needed
~~~

**Array of Structures (AoS)** groups fields of the same entity together; **Structure of Arrays (SoA)** groups multiple values of the same field into one array. For example, a simulator might store `x[]`, `y[]`, `vx[]`, `vy[]` so the position-update system sequentially reads only the needed columns. However, `List<PointRecord>` in Java does not inherently lay out fields contiguously like an array of structs in systems languages.

**Entity–Component–System (ECS)** separates entities, component data, and system logic. An ECS snapshot can support replay or concurrent reading, though ECS is not immutable by default and does not require every component to be a record.

**SIMD** processes multiple homogeneous values with suitable instructions. Primitive arrays and sequential access patterns can create favorable conditions for vectorization, though they do not guarantee the JVM will always emit SIMD code. Choose organization based on measurements in the target environment.

When updating many millions of numeric values per frame, creating a new record for every element can cause heavy allocation overhead. A sensible design can use **mutable arrays owned exclusively by a system**, update in batches, and emit snapshots at boundaries where sharing is needed. If a snapshot merely references the same array that will continue being mutated, it is **not stable**; you must use copying, lifecycle-managed buffers, or an appropriate persistent representation.

## 11. Common Pitfalls

**1. Creating a new record and passing mutable child objects straight through.** Old and new snapshots can both be affected. Define copy boundaries and ownership.

**2. Using `Collections.unmodifiableList` as an independent snapshot.** The view can still reflect changes to the source. Use a detached copy when needed.

**3. Treating `final` as deep immutability.** `final` only protects the reference binding, not the state of the referenced object.

**4. Keeping only `latest` and assuming you have history.** If old versions are not retained, the application cannot inspect them in RAM on its own.

**5. Deep-copying everything.** Usually wasteful and can be wrong when objects are intended to be shared. Share values that are genuinely immutable.

**6. Keeping every snapshot forever.** History consumes RAM; appropriate retention or durable storage is required.

**7. Allowing side effects inside a CAS update function.** The function may be retried, causing duplicate messages or duplicate database writes.

**8. Using a version field but performing unconditional updates.** When multiple tasks write concurrently, a version number inside an object does not by itself prevent results from being overwritten.

**9. Copying a large set after every tiny operation.** Changes can be grouped into a batch or use persistent structures if contracts and measurements show a benefit.

## 12. Exercise: Shopping Cart History

**Context:** a system has `Cart(cartId, lines, version)` with `LineItem(productId, quantity)` lines. Customers increase/decrease quantities, inspect the last three states, and can undo.

**Requirements:**

1. Design `LineItem` and `Cart` records so that `quantity > 0`, `productId` is non-empty, and the line list cannot be modified through the API.
2. Write `setQuantity(Cart oldCart, String productId, int quantity)` returning a new Cart; if quantity is unchanged, return the old instance. Explicitly decide whether `quantity=0` is a removal request or an error.
3. Design a container retaining at most three snapshots; explain what happens when a fourth version arrives.
4. If `lines` contained mutable elements, why would `List.copyOf` in the constructor not be enough?
5. Handle two requests updating simultaneously from `version=7` in two browser sessions.
6. When a cart has `100,000` items and each batch modifies only `10` items, compare full cloning, batch copying, and persistent collections.

**Solution hints:**

- `LineItem` is a record containing only `String` and `int`, with a compact constructor checking invariants. `Cart` uses `List.copyOf` alongside other validated components.
- Create a new list, replace the modified element, and build a new Cart. If `quantity=0` is chosen as a removal command, handle idempotency when the item does not exist.
- A deque owned exclusively by a service can hold three snapshots, evicting the oldest when adding the fourth. If durability is needed, persist versions to a data store.
- `List.copyOf` only protects the list layer; it does not freeze nested mutable `LineItem` instances.
- Perform conditional writes using `expectedVersion` or an appropriate transaction; on conflict, reload state and resolve per policy.
- Measure allocation cost, GC, elements copied per operation, read speed, and RAM while retaining three snapshots; do not choose a structure on theory alone.

### Bonus challenge: batch status updates

Extend `ProgressSnapshots.completeBatch` to accept a list of operations including both `COMPLETE` and `REVOKE`. Clearly define whether a batch fails atomically when an invalid command appears, or allows partial processing. Test edge cases: repeated commands, reversing commands within the same batch, blank IDs, and whether `version` increments when the final result matches the initial state.

## 13. Self-Check Questions

1. Why does assigning `current = newState` not alter an immutable `oldState`?
2. Is a Java record holding an `ArrayList` a stable snapshot?
3. How does `List.copyOf` differ from `Collections.unmodifiableList` when source data continues to change?
4. When can child objects be shared between two versions?
5. How does copy-on-write differ from structural sharing?
6. How does keeping snapshots in RAM differ from writing durable history?
7. Why can grouping updates into a batch reduce the volume of copies created?
8. Why should the function passed to `AtomicReference.updateAndGet` have no side effects?
9. Why must checking `expectedVersion` occur inside the authoritative write operation?
10. With ECS and SoA numeric arrays, where should snapshot boundaries be placed to balance correctness and performance?

## 14. Summary

**Updating by creating new values** keeps the states before and after a change as separately observable values. **Old snapshots stay genuinely unchanged** only when all shared components are safe from mutation, and the system still retains references or historical storage when later inspection is needed.

In Data Oriented Programming, you can combine records, immutable collections, defensive copying, local batch mutation, persistent data structures, and version management to reduce shared mutable state. Choosing among full copies, structural sharing, and mutable workspaces should be grounded in **data contracts, ownership, read/write frequency, memory costs, and real performance measurements**.
