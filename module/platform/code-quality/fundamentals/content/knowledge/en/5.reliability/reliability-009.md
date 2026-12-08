# Handling Concurrency via Invariants and State Ownership

In the `CODE_QUALITY_FUNDAMENTALS` module, code quality is evaluated through the properties that determine whether software is **reliable, understandable, and easy to change**. In the **Reliability** chapter, concurrency is a central challenge: a program can work properly under a single thread of execution yet produce wrong results when multiple requests access and modify the same state.

Instead of starting with "should I use `synchronized`, `volatile`, or `AtomicInteger`?", start with two foundational questions:

1. **Which invariants must always hold?** For example: warehouse stock must never be negative; an order must never be charged successfully twice; total balance before and after a transfer must be conserved.
2. **Who owns the right to change state?** An object with its own lock, a single worker thread, a database transaction, or an authoritative service? Through what mechanism is that right enforced?

Answering both questions clearly guides the choice of synchronization mechanism, narrows where contention reasoning is needed, and enables meaningful tests.

After this lesson, learners will be able to distinguish race conditions, atomicity, and visibility; specify invariants and shared-state scopes; apply state-ownership strategies in Java; recognize the limits of single-process locks versus database transactions; and propose verification, monitoring, and troubleshooting approaches for concurrency bugs.

## 1. How Does Concurrency Threaten Reliability?

**Concurrency** means multiple tasks have overlapping execution windows and can interleave steps, even when a single CPU runs one step at a time. **Parallelism** means steps literally execute simultaneously across multiple processing units. Concurrency bugs can occur in both cases.

For example, only one unit remains in stock. Two requests, A and B, both try to buy it:

| Step | Request A | Request B | Observed stock |
| --- | --- | --- | --- |
| 1 | Reads remaining stock as 1 | | 1 |
| 2 | | Reads remaining stock as 1 | 1 |
| 3 | Checks `1 >= 1`, allows order | | 1 |
| 4 | | Checks `1 >= 1`, allows order | 1 |
| 5 | Writes new stock as 0 | | 0 |
| 6 | | Writes new stock as 0 | 0 |

In the end, the system reports **two successful orders for a single item**. Because the final stored value is 0, a naive "stock is non-negative" check can miss the bug. A complete invariant must relate confirmed allocations to supply: **never confirm more units than can actually be allocated**.

This is a **race condition**: business outcomes depend on the interleaving order of operations on shared state. A common pattern is *check-then-act*: checking a condition and updating afterward, while the condition can change in between.

Other common failure modes:

- **Lost update:** two tasks compute new values from the same old value; the later write overwrites the earlier update.
- **Inconsistent reads:** a task reads fields of an object at different moments, observing a combination that was never a valid state.
- **Visibility issues:** one thread updates a value without synchronization guaranteeing another thread sees the update on time.
- **Deadlock:** two tasks wait for locks held by each other, leaving neither able to proceed.
- **Starvation or contention bottlenecks:** a task is delayed too long due to lock contention, queues, or other tasks.

Not every multi-threaded scenario is buggy: **immutable** data, unshared local variables, and read-only tasks over safely published data are much easier to reason about. Trouble arises when multiple tasks access **mutable shared state**, especially with at least one writer and insufficient coordination.

## 2. Design Starts with Invariants

An **invariant** is a condition that must hold at specified observable points in the system contract. Intermediate steps inside a locked critical section do not necessarily satisfy every condition at every instruction, provided invalid intermediate states are never exposed externally and the condition is restored before the atomic operation completes.

Inventory examples:

- `initialStock >= 0`.
- `requestedQuantity > 0` for any valid order request.
- `available >= 0` after every successful or failed reservation.
- Each successful reservation decreases stock by exactly `requestedQuantity` and never confirms more units than allocatable.
- Each request has a deterministic outcome—succeeded or failed—never both simultaneously.

Transfer examples:

- Each account balance stays non-negative unless overdraft is permitted.
- Debits from the source must match credits to the destination, or an explicit transaction state must be recorded.
- Resending the same transfer request must not automatically create a second transfer.

**Invariants belong to the domain, not Java syntax.** `synchronized` coordinates threads within a scope, yet does not tell you which condition to protect. Conversely, explicit invariants tell you which operations must execute together.

| State to protect | Invariant | Potential authority | Atomic boundary to consider |
| --- | --- | --- | --- |
| Stock in one Java object | Never sell beyond available supply | `Inventory` object | Check and deduct stock inside same synchronized region |
| Task queue of one session | Each event mutates state once per rules | Session-owning thread | Process one event sequentially |
| Stock across multiple service replicas | Never allocate the same unit twice | Database transaction or coordination mechanism | Conditional update, verify affected row count |
| Multi-step / multi-service transaction | Never record the same request twice | Durable transaction state and request key | Persistent deduplication, explicit transitional states |

Important note: **state ownership is a design responsibility**. Java does not automatically stop another object from holding a reference to a mutable structure. Enforcing ownership requires hiding data, never leaking mutable references, and exposing only valid operations.

## 3. Identifying Sharing Boundaries and Ownership

Before picking a synchronization tool, trace how data flows:

1. Where is state created, how long does it live, and which threads/tasks can modify it?
2. Which operations are read-only; which must read, check, and update as **a single decision**?
3. Does state leak externally via references, callbacks, caches, ORM entities, or `static` fields?
4. Do multiple processes, pods, or services write to the same data source?
5. Who maintains invariants during retries, timeouts, crashes, or rolling deployments?

Simple mental flowchart:

```mermaid
flowchart TD
    A["Identify business invariants"] --> B["List data and write operations"]
    B --> C{"Shared mutable state?"}
    C -->|No| D["Prefer immutable data / local state"]
    C -->|Yes| E{"How many writers?"}
    E -->|Single owner| F["Route operations through owner's thread / queue"]
    E -->|Multiple threads in one JVM| G["Appropriate lock or atomic structure"]
    E -->|Multiple processes / services| H["DB transactions / durable coordination"]
    F --> I["Test invariants and boundaries"]
    G --> I
    H --> I
    D --> I
```

There are typically four approaches:

- **Share no mutable state:** use immutable values, copy needed data, and pass results rather than sharing mutation rights.
- **Single ownership:** send all mutations to one thread or *actor* responsible for a slice of state.
- **Synchronize access:** if multiple threads must enter the same object, guard **the entire invariant-preserving operation** with locks or atomics.
- **Delegate to shared storage:** if multiple app instances participate, enforce invariants via conditional updates, constraints, transactions, or coordination protocols at the data store.

No single approach fits all cases. Pick the simplest mechanism that protects **every invariant across the entire contention scope**.

## 4. Java Example: Stock Check and Update Must Be One Operation

### 4.1. Approach with a race condition

```java
final class UnsafeInventory {
    private int available = 1;

    boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (available < quantity) {
            return false;
        }
        available -= quantity;
        return true;
    }
}
```

Suppose two threads call `reserve(1)` concurrently. Both can observe `available == 1` and return `true`. `available -= quantity` is a read–compute–write sequence; declaring `int` does not make the sequence atomic.

Adding `volatile` to `available` **does not fix** this check-then-act race either. `volatile` provides visibility and ordering guarantees under the Java Memory Model, yet does not merge checking and updating into an atomic decision.

### 4.2. Protecting the invariant with one lock

```java
final class Inventory {
    private int available;

    Inventory(int initialStock) {
        if (initialStock < 0) {
            throw new IllegalArgumentException("initialStock must be >= 0");
        }
        this.available = initialStock;
    }

    public synchronized boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (available < quantity) {
            return false;
        }
        available -= quantity;
        return true;
    }

    public synchronized int remaining() {
        return available;
    }
}
```

Here, `reserve` and `remaining` synchronize on **the same `Inventory` instance**. Only one thread executes the guarded section on that instance at a time; each reservation decision checks and updates state under the same lock. Locking also establishes the *happens-before* relationship between release and subsequent acquisition of **the same lock**, ensuring later readers see prior writes published under that lock.

Rules to uphold:

- `available` is `private`; never expose another write path bypassing the lock.
- Every read needing consistency, including `remaining`, obeys the same synchronization discipline.
- Stock checking and stock deduction are not split into two independent public methods called sequentially from outside.
- Avoid network calls, slow synchronous logging, or untrusted callbacks while holding locks whenever possible; these extend contention and risk lock cycles.
- If other fields participate in the invariant, guarding `available` alone may not suffice.

This solution protects one `Inventory` object within **a single JVM**. If two application instances hold separate `Inventory` objects representing the same database product, this Java lock cannot coordinate global allocation.

### 4.3. When state is a single atomic variable

When the invariant depends on **a single counter** and each request conditionally decrements stock, `AtomicInteger` can fit:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicInventory {
    private final AtomicInteger available;

    AtomicInventory(int initialStock) {
        if (initialStock < 0) {
            throw new IllegalArgumentException("negative stock");
        }
        available = new AtomicInteger(initialStock);
    }

    boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        int before = available.getAndUpdate(current ->
                current >= quantity ? current - quantity : current);
        return before >= quantity;
    }

    int remaining() {
        return available.get();
    }
}
```

The update function runs via compare-and-set atomics and may be re-evaluated under contention; therefore the lambda must have **no side effects** like business logging, API calls, or event emission. `getAndUpdate` returns the value prior to the successful update, telling the caller whether allocation succeeded.

`AtomicInteger` cannot enforce invariants spanning **multiple variables** (such as simultaneously decrementing `available`, incrementing `reserved`, and inserting an order record). That needs a wider atomic boundary.

Nor does `ConcurrentHashMap` automatically make every "`get` then `put`" sequence atomic; use operations like `compute`, `merge`, or external synchronization aligned with invariants. `LongAdder` works well for multi-threaded statistics, yet is unsuited as a source of truth for exact allocation caps.

## 5. Single-Writer Ownership for State Mutation

Another option is **single-writer ownership**: only one thread executes operations that mutate a group of state, while other threads submit requests via a queue. Operations then execute sequentially at the ownership boundary.

Example of a simple component managing stock on a dedicated thread:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

final class InventoryWorker implements AutoCloseable {
    private final ExecutorService owner =
            Executors.newSingleThreadExecutor();
    private int available;

    InventoryWorker(int initialStock) {
        if (initialStock < 0) {
            throw new IllegalArgumentException("negative stock");
        }
        this.available = initialStock;
    }

    Future<Boolean> reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        return owner.submit(() -> {
            if (available < quantity) {
                return false;
            }
            available -= quantity;
            return true;
        });
    }

    Future<Integer> remaining() {
        return owner.submit(() -> available);
    }

    @Override
    public void close() {
        owner.shutdown();
    }
}
```

In this example, after construction, **every read/write of `available` runs inside tasks submitted to `owner`**; calling threads receive a `Future` for the result. Thus no extra lock is needed around `available` within this design. `Future.get()` lets callers wait for results, with appropriate handling for interruption, timeouts, or task errors.

Constraints to maintain:

- Do not add a getter reading `available` directly from arbitrary threads, as that breaks ownership discipline.
- Do not return references to mutable collections owned by the actor. Return copies or immutable values.
- Do not perform long I/O directly on the owner thread if queue latency matters; split tasks and post results back.
- Manage lifecycle and queue depth. `newSingleThreadExecutor` defaults to an unbounded queue; production systems may need bounded queues, rejection policies, or backpressure.
- Creating multiple `InventoryWorker` instances for the same SKU splits single ownership. Route identical SKUs to the same owner, or coordinate in a shared data store.

This is the idea behind the actor model or *event loop*: rather than letting many callers mutate shared data directly, send messages to the owner responsible for that data. In return, plan carefully for ordering, queueing, load capacity, state recovery, and fault handling.

### Immutable data reduces synchronization needs

When a task only needs a snapshot, pass immutable values between threads instead of sharing mutable objects. Java 17 example:

```java
import java.math.BigDecimal;

record PriceQuote(String sku, BigDecimal unitPrice, int quantity) {
    PriceQuote {
        if (sku == null || sku.isBlank() || unitPrice == null
                || quantity <= 0) {
            throw new IllegalArgumentException("invalid price quote");
        }
    }
}
```

A `record` has `final` fields yet is **only shallowly immutable**: if a field holds a mutable list or mutable object, anyone holding that reference can still mutate its contents. For collections, use unmodifiable copies like `List.copyOf` at boundaries when elements are also suitably immutable.

## 6. Understanding Atomicity, Visibility, and Ordering in Java

The Java Memory Model defines legal outcomes when threads share memory. Distinguish these three questions:

| Question | Meaning | Example |
| --- | --- | --- |
| **Atomicity** | Are multiple steps observed as one indivisible operation across the protected boundary? | Checking sufficient stock and deducting stock must be one decision. |
| **Visibility** | Are writes by one thread guaranteed to be visible to another under defined synchronization? | A reader thread sees prior writes after acquiring the same lock. |
| **Ordering** | Which actions are guaranteed to happen before others as observed across threads? | Publishing data before signaling the consumer thread. |

The **happens-before** relation provides the basis for reasoning about ordering and visibility. For example, releasing a monitor happens before a subsequent acquisition of that same monitor; writing a `volatile` field happens before a subsequent read of that same `volatile` field; synchronizers in `java.util.concurrent` define their own publication and handoff rules.

Common misconceptions:

- **`volatile int count` with `count++`:** threads observe writes better, yet `count++` still does read, increment, write; updates can be lost.
- **`final List<Item> items`:** the `items` reference cannot be reassigned after construction, yet elements or list contents can still change if unguarded.
- **"Only one person uses this data":** insufficient if a background job, listener, callback, or another request also holds a reference.
- **"The write method is `synchronized`":** insufficient if readers, alternate write paths, or a check-then-use sequence needing synchronization skip the lock.
- **"Ran it many times and it passed":** race conditions depend on scheduling; hard to reproduce does not mean absent.
- **"Adding `Thread.sleep()` fixes synchronization":** sleeping only delays execution; it establishes neither ordering contracts nor ownership.

When explicit locking via `ReentrantLock` is needed, always unlock in `finally`:

```java
lock.lock();
try {
    // Check and update all state belonging to the invariant.
} finally {
    lock.unlock();
}
```

If multiple locks must be acquired, enforce a consistent **lock ordering** using unique, stable identifiers to reduce deadlock risk. For instance, always lock the smaller account ID before the larger account ID. Handle equal-ID cases or inconsistent orders explicitly. Add timeouts to blocking operations where appropriate, and never treat a timeout as proof the transaction **did not execute**; the remote side may have completed.

## 7. Multiple JVMs or Services: Place Invariants at Shared Storage

In multi-instance deployments, Java locks protect only each instance's local memory. To prevent overselling globally, invariants usually must be checked at the shared data source.

With a relational database, use a **conditional update** (named parameter syntax is illustrative):

```sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
```

After validating `quantity > 0`, inspect the updated row count:

- **1 row:** valid stock deduction was recorded within the transaction.
- **0 rows:** SKU not found, insufficient stock, or condition no longer held; distinguish causes if required by business rules.

Checking the condition and updating in the same statement avoids a "read-then-write" race for **one inventory row**, backed by database atomicity. Verify your DBMS and transaction settings actually uphold these guarantees, and handle errors, deadlocks, and bounded retries.

If an invariant spans **multiple rows or tables**, a single conditional update may be insufficient. Example: "at least one doctor must always be on call" where each doctor is one row. Two transactions both seeing two doctors and each marking one off-duty can commit and violate the invariant under some isolation levels, even though each row updated cleanly. This is *write skew*. Redesign the contention point, apply appropriate locks, constraints, or stronger isolation levels (e.g., `SERIALIZABLE` where suited), and handle aborted/retried transactions.

### Do not confuse atomicity with duplicate-request protection

An atomic stock update does not stop **the same request from executing twice** when a client times out and retries, a broker redelivers a message, or a worker restarts.

Example: a client sends `reserve(order-123, 1)`; the server deducts stock and commits, yet the response is lost. The client retries. Without deduplication, the second call can deduct another unit.

A standard solution is a durably stored **idempotency key** paired with processing state and appropriate unique constraints. Inside the same transaction, the app checks/claims the request key and performs the business update so competing requests cannot both commit. On retry, the system returns the stored state or outcome rather than performing a fresh mutation.

When the operation must also publish events to other systems, consider *transactional outbox*: write the business update and outbound event record in the same transaction, then publish from the outbox. Consumers should still deduplicate; outbox mainly prevents "DB committed yet event never published," rather than automatically guaranteeing end-to-end exactly-once delivery.

### Defining ownership in distributed systems

A service may "own" a business rule while still needing clarity on the **source of truth** and write authority:

- If only one instance may write, use leader election/handoff and prevent stale owners from writing after losing authority (e.g., generation numbers or *fencing tokens* checked by storage).
- If multiple instances write concurrently, enforce invariants at the shared boundary (transactions, constraints, or coordination).
- If using caches to speed up reads, clarify whether cached values are reliable enough for allocation decisions. Asynchronously updated caches should rarely be the sole authority for stock allocation.

Time-leased distributed locks are not an automatic silver bullet: a lock holder can pause, the lease expires, and a new owner starts while the old owner has not stopped yet. For high-risk data, storage itself must still reject writes lacking valid authority.

## 8. Concurrency Tests Must Verify Invariants

Concurrency tests should assert **final states and permissible outcomes**, rather than merely checking "no exception thrown." For the locked `Inventory`, JUnit 5 can launch two competing tasks from a synchronized start:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class InventoryConcurrencyTest {
    @Test
    void onlyOneOfTwoReservationsCanSucceed() throws Exception {
        Inventory inventory = new Inventory(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);

        Callable<Boolean> attempt = () -> {
            start.await();
            return inventory.reserve(1);
        };

        try {
            Future<Boolean> first = pool.submit(attempt);
            Future<Boolean> second = pool.submit(attempt);
            start.countDown();

            int successful = (first.get(10, TimeUnit.SECONDS) ? 1 : 0)
                    + (second.get(10, TimeUnit.SECONDS) ? 1 : 0);

            assertEquals(1, successful);
            assertEquals(0, inventory.remaining());
        } finally {
            pool.shutdownNow();
        }
    }
}
```

`CountDownLatch` helps both tasks start close together while `Future.get` awaits results; they do not force every possible interleaving. One passing test run does not prove zero races exist. Supplement with controlled stress tests, varying request counts, state-model checking, or specialized analysis tools when risk is high.

Invariants worth testing:

| Scenario | Outcome to verify |
| --- | --- |
| Two requests buying the last remaining item | At most one succeeds, stock never negative. |
| Multiple requests deducting 2 units from stock of 5 | Total confirmed units never exceed 5, not just checking final variable value. |
| Same idempotency key sent concurrently and retried | Only one business mutation confirmed; later calls receive consistent results. |
| One thread reads while another updates multiple fields | Never observes state combinations violating the public contract. |
| Timeout awaiting response from another system | Transaction status queried/reconciled before deciding whether to retry. |
| Worker stops, message redelivered | Confirmed operations are not lost and unintended side effects do not run twice. |

For complex problems, identify the **linearization point**: the instant an operation effectively takes place as one atomic step. For example, in locked `Inventory.reserve`, checking and deducting inside the lock serves as the atomic decision point for object state. In distributed systems, that point is typically the committed record/transaction enforced at the data store, not when the client receives the response.

## 9. When to Use Which Mechanism?

| Context | Typically appropriate approach | What to verify |
| --- | --- | --- |
| Read-only data after construction | Immutable values, safe publication | Are mutable objects nested inside? |
| Single counter in one JVM | `AtomicInteger` or equivalent atomic | Does the invariant truly depend on just one value? |
| Multiple coupled fields in one object | `synchronized` or `Lock` guarding entire operation | Do all read/write paths follow the same lock discipline? |
| Session state assignable to one thread | Single-owner thread and message queue | Is the queue bounded, with ordering and lifecycle control? |
| Multiple JVMs writing one table | Transactions, constraints, conditional updates | Are conflicts, retries, and isolation levels handled? |
| Request resent over network | Durable idempotency keys and state model | Are key storage and business results atomic? |
| Multiple services in one workflow | Explicit write authority, transitional states, reconciliation/compensation | What happens if one step succeeds and another fails? |

Trade-offs to weigh: coarse locks protect invariants easily yet raise contention; fine-grained locks increase concurrency yet risk missing cross-field invariants; single-writer threads simplify reasoning yet can bottleneck; stronger DB isolation raises conflicts and transaction retries. Base choices on **risk level, real load, acceptable latency, and invariant scope**.

## 10. Observing and Debugging Concurrency Failures in Production

Do not monitor throughput or thread counts alone. To see whether invariants hold, track business-aligned signals:

- Order rejections for out-of-stock, zero-row conditional updates, and order success rates.
- Duplicate requests, retries, deadlocks, or transaction conflicts; counts entering pending-reconciliation states.
- Queue depths, lock wait times, response wait times, timeouts, rejected tasks, and tail latencies.
- Discrepancies among stock counts, ordered quantities, and allocated units; alerts when invariant violations appear.

When investigating incidents, reconstruct the **event sequence by business identifier** (order ID, transaction ID, idempotency key) along with timestamps, service versions, and commit info. Avoid drawing conclusions solely from log arrival order across machines, since clocks and log flush timing can drift.

Practical code-review questions: "Which invariant is protected here? Who owns write authority? Where is the atomic boundary? Can any path bypass it? If the command runs twice or the response drops, what happens?"

## 11. Practice Exercises

**Exercise 1 — Spotting races:** Using `UnsafeInventory`, trace an interleaving where two `reserve(1)` calls both succeed when only 1 unit is available. Identify the check-then-act sequence and why `volatile` is insufficient.

**Exercise 2 — Preserving invariants:** Add a `release(int quantity)` method to `Inventory`. Specify input preconditions and invariants to protect. Ensure every update and query respects the same synchronization boundary; consider whether released quantity should be capped by previously reserved units.

**Exercise 3 — Choosing a strategy:** A system runs three JVMs, each accepting orders for the same SKU. Explain why `synchronized` inside each JVM is insufficient; design a conditional database update and how callers recognize a successful order.

**Exercise 4 — Retry and idempotency:** An order request committed yet the client lost the response. Design deduplication keys, stored response data, retry responses, and handling when two identical requests arrive simultaneously.

**Exercise 5 — Design trade-offs:** Compare three approaches: `synchronized`, a single state-owning worker, and DB transactions. State scope of validity, operational risks, test strategy, and what would make you switch approaches.

Self-evaluation criteria: the solution clearly states invariants; identifies proper owners and atomic boundaries; leaves no bypass paths; defines appropriate retry/crash policies; and includes tests verifying business outcomes under contention.

## Key Takeaways

Concurrency reliability is built from **explicit invariants** and **enforceable state ownership**. Synchronization tools merely implement those boundaries. Inside one JVM, prefer local or immutable state, single ownership, or locks/atomics guarding whole operations. Across multiple processes, place guarantees at the shared data store and build duplicate protection. Finally, tests and monitoring must prove business conditions hold even when tasks arrive concurrently, fail, or get resent.
