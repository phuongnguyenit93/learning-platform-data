# Immutable Values and Controlled Mutation

## 1. Lesson Objectives

In the **Data and State** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we examine how to represent data so readers know **which values are guaranteed not to change**, **who is allowed to change state**, and **which rules every change must obey**.

The module focuses on understanding the properties that determine whether source code is **reliable, understandable, and easy to change**. Immutable values limit unintended side effects; controlled mutation mechanisms protect business rules, especially when multiple parts of the code access state together.

After this lesson, you can:

- Distinguish an **immutable value** from **mutable state**.
- Explain why `final`, `record`, or an unmodifiable collection does not automatically guarantee that the entire object graph is immutable.
- Design a clear state transition: take the old state and a valid request, and produce a new state without mutating the old value.
- Recognize the risk of lost updates when two threads modify state concurrently, and understand the role of atomic updates.
- Choose between immutable snapshots, updates through an encapsulating object, and data transactions according to problem scale.

## 2. Where Do Value and State Differ?

A **value** describes a set of data at a point in time. For example: a price of 120,000 VND, a confirmed shipping address, or a snapshot of inventory counts at 10:00. Two values with identical contents can typically be used interchangeably when only that content matters.

**State** is the current information of an object or system at a point in time and can change across a sequence of actions. For instance, the sellable quantity of a product changes when an order reserves stock, cancels, or restocks.

**Immutability** means that once a value is created, the contents observable through its contract cannot be changed. To reflect new data, the program creates **another value**. This does not mean the whole application is stateless: a variable or storage slot can still switch from referencing **snapshot A** to **snapshot B**.

**Controlled mutation** means state updates take place at a responsible boundary, through well-defined actions that check preconditions and do not allow callers to alter internal data directly.

Examples:

| Representation | What readers need to know | Common risk |
| --- | --- | --- |
| Shared `Map<String, Integer>` where anyone can call `put` | Anywhere in the code can alter stock | A single change can break rules and be hard to trace. |
| Immutable snapshot + `reserve` returning a new snapshot | A transformation with clear inputs/outputs | If multiple threads swap the current snapshot non-atomically, updates are still lost. |
| State-managing object exposing only `reserve` | Changes must go through a business contract | The method itself still needs concurrency handling and invariant protection. |
| Database with transactions and conditional checks | Multiple processes can coordinate over durable data | Requires designing locks, versions, transactions, and conflict handling. |

Key takeaway: **immutable values stabilize what we read; update mechanisms govern how current state is replaced safely**.

## 3. Misconceptions About `final`, `record`, and Collections

Java offers several tools that support immutability, each with different guarantees.

### 3.1. `final` Only Prevents Reassigning the Variable Reference

```java
final java.util.List<String> items = new java.util.ArrayList<>();
items.add("SKU-A"); // Valid: the List contents still change.
// items = new java.util.ArrayList<>(); // Invalid: reassigning the reference.
```

The variable `items` cannot point to a different list, but the `ArrayList` object itself can still be modified. Marking a field holding a `Map` or `List` as `final` also does not make the elements inside immutable.

### 3.2. `record` Does Not Automatically Provide Deep Immutability

```java
record UnsafeSnapshot(java.util.List<String> skus) {}

var source = new java.util.ArrayList<String>();
source.add("SKU-A");
var snapshot = new UnsafeSnapshot(source);
source.add("SKU-B");

System.out.println(snapshot.skus()); // [SKU-A, SKU-B]
```

The component field of a `record` is `final`, but the value it points to is a mutable list. Callers can also retrieve `snapshot.skus()` and mutate it directly if the list allows it.

### 3.3. Defensive Copying When Creating a Snapshot

```java
import java.util.List;
import java.util.Objects;

public record SkuSnapshot(List<String> skus) {
    public SkuSnapshot {
        Objects.requireNonNull(skus, "skus");
        skus = List.copyOf(skus);
    }
}
```

`List.copyOf` produces a collection whose contents cannot be altered via the collection API and isolates the snapshot from a source `ArrayList` that might be modified later. It rejects `null` elements, which fits when the contract forbids null SKUs.

However, this is a **shallow copy**: if elements are mutable objects, the contents of an element itself can still be modified through another reference. In this example, `String` is immutable, so a list of `String` can be treated as a safe value snapshot within the described scope.

**`Collections.unmodifiableList(original)` differs from `List.copyOf(original)`:** the former creates a *view* that forbids modification through the view, yet still reflects edits made via `original`. When an independent snapshot is required, choose copying or build a dedicated value type with clear data ownership.

## 4. Java 17 Example: Inventory Represented by an Immutable Snapshot

Suppose an application manages **available quantity to reserve for orders** by item code (`SKU`). Within this example's scope, the team defines the contract:

1. `availableBySku` holds known SKUs and **non-negative** integer quantities; SKU keys must not be blank.
2. Reservation requests require an SKU already in the catalog and `units > 0`.
3. Do not reserve more than the available quantity. A successful reservation reduces stock by exactly `units`.
4. Each **successful reservation** creates a new version with `version` incremented by one.
5. Old snapshots remain unchanged after creating a new snapshot. The initial version is decided by whoever initializes the state.

This example only models **reserving available quantity in memory**. It does not itself handle payment, reservation expiration, restocking, multi-node synchronization, or durable persistence.

### 4.1. A Value Carrying Invariants and State Transitions

```java
// InventoryState.java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public record InventoryState(
        long version, Map<String, Integer> availableBySku) {

    public InventoryState {
        if (version < 0) {
            throw new IllegalArgumentException("version must not be negative");
        }
        Objects.requireNonNull(availableBySku, "availableBySku");

        for (var entry : availableBySku.entrySet()) {
            String sku = Objects.requireNonNull(entry.getKey(), "sku");
            Integer available =
                    Objects.requireNonNull(entry.getValue(), "available");
            if (sku.isBlank() || available < 0) {
                throw new IllegalArgumentException("invalid inventory entry");
            }
        }
        availableBySku = Map.copyOf(availableBySku);
    }

    public InventoryState reserve(String sku, int units) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (units <= 0) {
            throw new IllegalArgumentException("units must be positive");
        }

        Integer available = availableBySku.get(sku);
        if (available == null) {
            throw new UnknownSku(sku);
        }
        if (available < units) {
            throw new InsufficientStock(sku);
        }

        Map<String, Integer> next = new HashMap<>(availableBySku);
        next.put(sku, available - units);
        return new InventoryState(Math.addExact(version, 1), next);
    }

    public static final class UnknownSku extends RuntimeException {
        public UnknownSku(String sku) {
            super("Unknown SKU: " + sku);
        }
    }

    public static final class InsufficientStock extends RuntimeException {
        public InsufficientStock(String sku) {
            super("Insufficient stock for SKU: " + sku);
        }
    }
}
```

Notable points:

- **Invariants at creation time:** the constructor checks the version and every entry, then copies the map with `Map.copyOf`. Callers cannot alter a snapshot's stock via `availableBySku().put(...)`.
- **Immutability of component values:** `String` keys and `Integer` quantities are immutable. If the map held mutable objects, copying the map alone would not be enough.
- **Named business intent:** `reserve` expresses the reservation action, rather than letting callers calculate and call `put` themselves.
- **Failures do not mutate state:** unknown SKUs or insufficient stock cause the method to throw an exception before constructing a new state; the old snapshot stays intact.
- **No mutation of the current object:** the operation builds a new `HashMap` and returns a separate `InventoryState`; `Math.addExact` prevents silent version overflow.
- **Behavior-controlling contract:** only allowed state transitions should become public methods. Returning a readable map does not mean callers are permitted to change the map.

Usage example:

```java
import java.util.Map;

var original = new InventoryState(
        0, Map.of("SKU-A", 5, "SKU-B", 2));
var afterReservation = original.reserve("SKU-A", 3);

System.out.println(original.availableBySku().get("SKU-A"));         // 5
System.out.println(afterReservation.availableBySku().get("SKU-A"));  // 2
System.out.println(original.version());                             // 0
System.out.println(afterReservation.version());                      // 1
```

We can compare the two snapshots to see which action changed the data. There is no need to worry that a reference to `original` will unexpectedly see new values when other code changes `afterReservation`.

### 4.2. Correctness of State Transitions

A transformation like `reserve` takes **the old state** and **the command to execute**, then returns a new state or reports an error. Within the scope of this example, it is a function with **no side effects on external data**, making invariants easy to verify:

| Case | Expected outcome |
| --- | --- |
| `reserve("SKU-A", 3)` with stock 5 | New snapshot has 2 units, version increments by one. |
| `reserve("SKU-A", 5)` with stock 5 | New snapshot has 0 units; allowed because it does not exceed stock. |
| `reserve("SKU-A", 6)` with stock 5 | Reports insufficient stock, old snapshot is untouched. |
| `reserve("SKU-C", 1)` with unknown SKU | Reports unknown SKU per the contract. |
| `reserve("SKU-A", 0)` | Reports invalid request. |
| Modifying data in the map used to construct a snapshot | Does not alter the already created snapshot. |

Immutability does not by itself guarantee **correct business rules**. If the program subtracts the wrong quantity, producing an incorrect new snapshot is still a bug. Immutable values make discrepancies easier to locate and reproduce, but tests and specifications remain essential.

## 5. Replacing the Current Snapshot: Controlling Concurrent Updates

So far, each `InventoryState` is immutable. However, the application still has to determine **which snapshot is currently active**.

A dangerous pattern when multiple threads are present is:

```java
InventoryState before = current.get();
InventoryState after = before.reserve("SKU-A", 1);
current.set(after); // Unsafe when another thread also updates.
```

Suppose initially only **1** unit remains. Two threads can both read version 0 of the snapshot, both create snapshots with 0 stock, and each call `set` in turn. Both report that they reserved stock successfully, even though the system only had one unit. This is a **lost update** bug. Having immutable snapshots does not stop two threads from basing their work on the same stale snapshot.

To swap snapshots in a controlled way within **a single Java process**, you can use `AtomicReference` with **compare-and-set (CAS)**:

```java
// InMemoryInventory.java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class InMemoryInventory {
    private final AtomicReference<InventoryState> current;

    public InMemoryInventory(InventoryState initialState) {
        this.current = new AtomicReference<>(
                Objects.requireNonNull(initialState, "initialState"));
    }

    public InventoryState snapshot() {
        return current.get();
    }

    public InventoryState reserve(String sku, int units) {
        while (true) {
            InventoryState before = current.get();
            InventoryState after = before.reserve(sku, units);
            if (current.compareAndSet(before, after)) {
                return after;
            }
            // Another update intervened: read the new state and recompute.
        }
    }
}
```

When CAS succeeds, the current reference is replaced with the new snapshot as **an atomic operation**. If another thread changed the state after our read, CAS fails and the loop re-reads the new state and **re-checks the reservation condition**.

With 1 unit remaining, only one thread can succeed in updating from version 0. The other thread retries against version 1, sees stock equal to 0, and receives `InsufficientStock`. This outcome matches the rule against overselling available stock.

```mermaid
flowchart TD
    A[Receive reserve command] --> B[Read current snapshot]
    B --> C{Sufficient stock and valid?}
    C -->|No| D[Return business error]
    C -->|Yes| E[Create new snapshot]
    E --> F{CAS succeeded?}
    F -->|Yes| G[Record successful update]
    F -->|No, conflict| B
```

**Note on side effects:** a function retried inside a CAS loop must remain pure with respect to the update. Do not send emails, charge money, or emit business events inside `InventoryState.reserve`, because if CAS fails, the computation may execute multiple times. Related side effects require a separate consistency design, such as recording events within a data transaction or using an outbox in systems with durable storage.

**Limitations of this example:** `AtomicReference` only coordinates threads sharing the exact same `InMemoryInventory` object in one JVM. It does not persist data when the process stops, synchronize across instances, or resolve concurrent reservations across multiple services. A CAS loop can also incur recomputation cost under high contention, especially when each edit copies the entire map.

## 6. Testing Immutability and Updates

You need to test both properties: **old snapshots cannot be modified** and **replacing current state obeys the rules**.

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

class InventoryStateTest {
    @Test
    void snapshotDefensivelyCopiesInputMap() {
        Map<String, Integer> input = new HashMap<>();
        input.put("SKU-A", 5);
        var snapshot = new InventoryState(0, input);

        input.put("SKU-A", 99);
        assertEquals(Integer.valueOf(5),
                snapshot.availableBySku().get("SKU-A"));
        assertThrows(UnsupportedOperationException.class,
                () -> snapshot.availableBySku().put("SKU-A", 7));
    }

    @Test
    void reserveProducesANewValueWithoutChangingTheOldOne() {
        var before = new InventoryState(0, Map.of("SKU-A", 5));
        var after = before.reserve("SKU-A", 3);

        assertNotSame(before, after);
        assertEquals(Integer.valueOf(5),
                before.availableBySku().get("SKU-A"));
        assertEquals(Integer.valueOf(2),
                after.availableBySku().get("SKU-A"));
        assertEquals(0L, before.version());
        assertEquals(1L, after.version());
    }

    @Test
    void insufficientStockDoesNotMutateTheSnapshot() {
        var before = new InventoryState(0, Map.of("SKU-A", 1));

        assertThrows(InventoryState.InsufficientStock.class,
                () -> before.reserve("SKU-A", 2));
        assertEquals(Integer.valueOf(1),
                before.availableBySku().get("SKU-A"));
        assertEquals(0L, before.version());
    }
}
```

A two-thread coordination test can verify that only one reservation succeeds when only one unit remains:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;

class InMemoryInventoryTest {
    @Test
    void concurrentReservationsDoNotOversellOneUnit() throws Exception {
        var store = new InMemoryInventory(
                new InventoryState(0, Map.of("SKU-A", 1)));
        var start = new CountDownLatch(1);
        var pool = Executors.newFixedThreadPool(2);

        Callable<Boolean> attempt = () -> {
            start.await();
            try {
                store.reserve("SKU-A", 1);
                return true;
            } catch (InventoryState.InsufficientStock e) {
                return false;
            }
        };

        try {
            Future<Boolean> first = pool.submit(attempt);
            Future<Boolean> second = pool.submit(attempt);
            start.countDown();

            int successes = (first.get() ? 1 : 0)
                    + (second.get() ? 1 : 0);
            assertEquals(1, successes);
            assertEquals(Integer.valueOf(0),
                    store.snapshot().availableBySku().get("SKU-A"));
            assertEquals(1L, store.snapshot().version());
        } finally {
            pool.shutdownNow();
        }
    }
}
```

A multithreaded test is a **useful verification signal**, but it does not replace atomicity analysis or load testing, because thread scheduling is non-deterministic. You should add cases where two threads reserve different quantities, consecutive updates, invalid inputs, non-existent SKUs, and version overflow (if the system can run up to that limit).

In real designs, you also need to test the storage layer and transaction paths, since a test suite on `InMemoryInventory` does not prove correctness of a distributed system.

## 7. When Data Lives in a Database or Across Multiple Processes

When an application runs on multiple JVMs, each instance has its own `AtomicReference`. Updating on one machine does not ensure other machines see the change. For inventory that must be durable, the **database** is usually where updates are coordinated.

One implementation approach is a conditional subtraction inside a database transaction. Illustrative SQL example, assuming a table with columns `sku`, `available`, and `version`:

```sql
UPDATE inventory
SET available = available - :units,
    version = version + 1
WHERE sku = :sku
  AND available >= :units
  AND version = :expected_version;
```

Before executing, the application must validate `:units > 0` and the input contract. When **one row** is updated, the reservation succeeded for that SKU under the query conditions. When **zero rows** are updated, either the SKU does not exist, stock is insufficient, or the previously read version is stale: the caller must handle it or re-read state to classify the exact reason, and decide whether to retry or return an error.

The condition `available >= :units` prevents negative numbers at update time, while `version = :expected_version` is a form of **optimistic concurrency control**. Atomicity depends on the database, transactions, and real constraints. For an order containing multiple SKUs, if you must reserve **all or nothing**, you need transaction boundaries spanning multiple rows or another consistency mechanism; a single `UPDATE` statement does not solve the entire business flow.

Even when using a database, **immutable values** at the application layer remain useful: read results are clearly described, cannot be silently altered by another component, and calculation rules can be tested independently of I/O.

## 8. Immutability Does Not Mean Copying Everything on Every Change

Immutable values generally aid readability and testing, but they come with costs:

| Option | Strengths | Costs or limitations |
| --- | --- | --- |
| Immutable snapshot + creating copies | Easy before/after comparison; fewer unintended changes; safe to pass between components | Can allocate and copy substantial data on each update. |
| Encapsulated mutable object updated via methods | Avoids copying the whole structure per edit; can uphold invariants at a boundary | Must control references, concurrency, transactions, and observation timing. |
| Persistent / structural-sharing data structures | Can share most structure across versions | Library complexity, memory, and specific performance need evaluation. |
| Database transactions | Coordinates durable updates across multiple processes | I/O, locks or contention, latency, and database operations. |

In the example, `new HashMap<>(availableBySku)` incurs **O(n)** time and extra memory proportional to the number of SKUs, even when changing only one entry. `Map.copyOf` in the constructor may make yet another copy. This approach fits **demonstration and managing small datasets**, but may not suit a large warehouse changing continuously. Measure and select an appropriate storage model rather than applying deep immutability mechanically.

A mutable object can still be **high quality** if it does not expose mutable collections, allows only business-meaningful methods, protects invariants, and handles concurrency appropriately. For example, an aggregate inside a transaction can modify an internal field, then publish only the valid result after commit. **What needs control is the permission and rules for mutation**, not banning every assignment.

## 9. Common Design Mistakes

**Returning a mutable collection directly from a getter.** Callers can call `put` or `remove` without going through rule checks. Return a readable snapshot, an appropriate copy, or a responsible mutation API.

**Assuming `final` or `record` guarantees deep immutability.** If an inner component is `List<MutableProduct>`, others can still modify each `MutableProduct`. Use immutable component values or controlled deep copies when the contract requires it.

**Using a stale snapshot to overwrite newer state.** Reading and calling `set` without conflict detection can lose updates. Use atomic updates or proper transactions where the true state lives.

**Running side effects inside a retryable update.** CAS loops, retry callbacks, or message redeliveries can invoke logic multiple times. Do not automatically send two emails, charge twice, or emit two events just because a function was retried.

**Allowing invalid state to exist and hoping the caller fixes it later.** For example, putting negative quantities into a map and checking them only in another controller. Place invariants at the boundary where state is created or updated, right where enough context exists to validate.

**Unnecessarily deep-copying every object.** This can increase CPU and GC overhead, especially with large structures; weigh actual cost and data ownership.

**Confusing immutability with distributed consistency.** Each JVM holding its own immutable record can still have different stock levels. Identify the authoritative source of state and the cross-process update mechanism.

## 10. How to Review Data and State Changes

When reading code that manages state, check in order:

1. **Which data are values, and which are current state?** Who owns it, who can read it, and who is allowed to update it?
2. **What are the invariants?** For example, non-negative stock, valid SKUs, version increments on success, old data unmodified.
3. **Where is the official update path?** Can callers modify map contents via getters or keep mutable references?
4. **If an operation fails, does the state remain intact?** Is there any case of half-updating before throwing an exception?
5. **What if two requests arrive concurrently?** Can updates be lost, stock double-reserved, or newer versions overwritten by stale data?
6. **If the process stops or multiple servers run, is state maintained accurately?** In-memory immutability is not enough to answer this question.
7. **What is the price paid for immutability?** Do copy counts, allocations, complexity, and scale limits fit the requirements?
8. **Can edge cases and failures be tested and observed?** Check invalid inputs, update conflicts, and failure paths.

This approach keeps code **reliable** because invariants are protected; **understandable** because changes have clear boundaries and names; and **easy to change** because rules are not scattered across callers.

## 11. Self-Check Questions

**Question 1.** Is a `private final List<OrderLine> lines` field immutable if `OrderLine` has setters and the constructor only calls `List.copyOf(lines)`?

**Question 2.** Two threads both receive an immutable `InventoryState` with stock equal to 1, and both create a new state with stock 0. Why can both threads still report success if the code uses `current.set(after)`?

**Question 3.** Why does returning a new state via `reserve` make testing the "insufficient stock" case easier than letting callers `put` directly into a map?

**Question 4.** When the application runs on two servers, does `AtomicReference` guarantee not double-reserving one unit of stock? What additional boundary is needed?

**Question 5.** For a warehouse with millions of SKUs updated continuously, why might recreating the entire `HashMap` after every reservation be unsuitable?

**Answer hints:** (1) Not deeply immutable: the `OrderLine` objects can be mutated from elsewhere. (2) Snapshot immutability does not make replacing the reference conditionally atomic; `set` lacks conflict checking. (3) Rules and failure paths are centralized; the old snapshot stays intact for comparison. (4) No; an authoritative storage source and concurrency-safe updates across processes are needed, usually via database transactions/conditional updates. (5) The O(n) copying cost, allocations, and GC pressure can be large; measure and choose another structure or update approach.

## 12. Key Takeaways

**Immutable values keep what has been observed from changing unexpectedly; controlled mutation ensures current state transitions only to valid values.** In Java, `final`, `record`, and unmodifiable collections are helpful tools, but you must also consider component objects, data ownership, and concurrency boundaries. A testable state-transition function cannot replace atomic updates or transactions when multiple parties mutate shared data. Choose mechanisms suited to scale and requirements so code stays **reliable, understandable, and safe to change**.
