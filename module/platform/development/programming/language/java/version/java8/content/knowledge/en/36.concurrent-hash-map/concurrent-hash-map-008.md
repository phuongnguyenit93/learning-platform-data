# Distinguishing Per-Operation Atomicity from Multi-Key Transactions in ConcurrentHashMap (Java 8)

A system has two accounts, A and B, each with a balance of **100**. A user transfers **30** from A to B. A developer uses `ConcurrentHashMap<String,Integer>` and writes two operations:

```java
balances.computeIfPresent("A", (key, value) -> value - 30);
balances.computeIfPresent("B", (key, value) -> value + 30);
```

Each `computeIfPresent` operation above is **atomic with respect to updating its affected key**. However, **the two operations together do not form an atomic transaction**. After A is debited 30 and before B is credited 30, another thread can observe `A=70, B=100, total=170`, whereas the total before and after the transfer should always be **200**. If the program stops or throws an error after the first step, the transfer is also left half-done.

That is the boundary you must understand when using `ConcurrentHashMap`:

> **Atomicity for a single operation/key does not automatically create atomicity, consistency, or rollback capability for a sequence of changes across multiple keys.**

This lesson thoroughly explains the mechanism, limitations, real race examples, multi-key synchronization approaches, business invariants, value immutability, CAS strategies, consistent snapshot reads, and when database transactions are mandatory. All standalone programs in this lesson **compile at Java 8 level and have been run with stdout verified**. Every chosen API remains in active use; no legacy tricks or features exclusive to newer Java versions are required.

## 1. Properly understanding three concepts: thread-safe, atomic, and transaction

These three terms are often conflated, yet they address three distinct requirements.

| Concept | Core question | Example |
| --- | --- | --- |
| **Thread-safe collection** | Can threads call collection methods concurrently without corrupting internal structures? | Multiple threads reading/writing one `ConcurrentHashMap` |
| **Atomic operation** | Is a given update observed as a single unit, without interleaving within its guaranteed update logic? | `merge("count",1,Integer::sum)` updating one key |
| **Multi-key transaction** | Are multiple changes treated as a single unit with cross-key invariants, rollback, isolation, and possibly durability per contract? | Transferring money from A to B so no valid observer sees a half-finished state |

**`ConcurrentHashMap`** is a map supporting concurrent access and offering atomic update operations within the scope defined by its API documentation. It **does not automatically turn** a sequence of `get`, `put`, `compute`, and `remove` calls into a transaction.

The word "atomic" must be tied to a **specific scope**. Saying "this system uses `ConcurrentHashMap`, so everything is atomic" is an overbroad statement.

### Business invariant example

A ledger has only two balances to maintain:

```text
balance[A] >= 0
balance[B] >= 0
balance[A] + balance[B] = 200
```

A transfer `A -> B` of amount 30 must uphold those conditions per system policy. Using two separate atomic per-key updates is insufficient to uphold the sum invariant **at every observable instant**.

In real systems, the initial total may differ from 200, and policies are needed for negative balances, fees, limits, currencies, precision, and external accounts. This example intentionally uses two small integers to isolate the concurrency problem.

## 2. What does ConcurrentHashMap guarantee?

`ConcurrentHashMap<K,V>` is designed for concurrent access with useful properties:

- Access methods such as `get` and `put` are safe across threads per the map contract.
- `putIfAbsent` is an atomic conditional operation for one mapping.
- `replace(key, oldValue, newValue)` supports conditional updates on one mapping.
- `remove(key, value)` supports conditional removal.
- `computeIfAbsent`, `computeIfPresent`, `compute`, and `merge` compute and update a single mapping per the call's atomic contract.
- Iterators and views such as `entrySet()` are generally **weakly consistent** while the map changes, not turning multi-entry loops into transactional snapshots.
- The map forbids `null` keys and values; never implicitly treat `null` as an "uninitialized balance."

The crux: **each guarantee applies only at method scope**. When executing:

```java
map.compute("A", (k, old) -> newA);
map.compute("B", (k, old) -> newB);
```

those remain **two separate completions**, with no "commit A and B simultaneously" API implied by `ConcurrentHashMap`.

### Can we say "ConcurrentHashMap makes everything atomic on a single key"?

Be more precise: operations **documented as atomic**, such as `compute`, `merge`, and conditional updates, carry specific guarantees for the target mapping. However, **chaining multiple calls**, even on the same key, does not make the sequence atomic:

```java
Integer old = map.get("count");
map.put("count", old + 1);
```

Both `get` and `put` may be safe individually, yet the **composite read–modify–write** across two calls is not atomic. Two threads can read the same old value and overwrite each other's results.

## 3. Lost update: two thread-safe calls do not make an atomic increment

Suppose `count=0`, and two threads run:

```text
Thread A                    Thread B
--------                    --------
get("count") -> 0
                            get("count") -> 0
put("count", 1)
                            put("count", 1)

Final result: 1, whereas two increments expected 2.
```

This does not prove `ConcurrentHashMap.put` is unsafe. It proves **reading and writing in two separate calls does not protect the application's conditional calculation**.

For per-key counters, use:

```java
map.merge("count", 1, Integer::sum);
```

or:

```java
map.compute("count", (k, old) -> old == null ? 1 : old + 1);
```

These operations combine computation and updating **for the target key's mapping**. Even so, they do not create a transaction across **two different keys**.

### Appropriate cases for single-key atomicity

- Counting events by type, one key per type.
- Lazily initializing cached values via `computeIfAbsent`.
- Transitioning a single state machine via `replace(old,new)`.
- Summing counts or totals for one key via `merge`.
- Updating a single immutable aggregate stored in **one mapping**, where the design permits.

Never twist "single-key atomic" into advice to cram complex workflows into a `compute` callback. Callbacks can hold related locks/nodes long enough to block concurrent updates; keep them short, free of blocking I/O, and free of recursive updates to other keys in the same map.

## 4. Java 8 Example 1 — get/put loses updates, merge gives the exact result

File **`SingleKeyAtomicityDemo.java`** creates a controlled race with `CountDownLatch`. Two threads deliberately read the same value before being allowed to write, reproducing a lost update regardless of CPU speed. Then four threads use `merge` to increment the same key repeatedly.

```java
import java.util.concurrent.*;

public class SingleKeyAtomicityDemo {
    static void check(boolean yes, String label) {
        if (!yes) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        ConcurrentHashMap<String, Integer> unsafe =
            new ConcurrentHashMap<>();
        unsafe.put("count", 0);

        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch resume = new CountDownLatch(1);

        Runnable readThenPut = () -> {
            int oldValue = unsafe.get("count");
            bothRead.countDown();

            try {
                resume.await();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new AssertionError(ex);
            }

            unsafe.put("count", oldValue + 1);
        };

        Thread first = new Thread(readThenPut, "lost-update-a");
        Thread second = new Thread(readThenPut, "lost-update-b");
        first.start();
        second.start();

        bothRead.await();
        resume.countDown();
        first.join();
        second.join();

        check(unsafe.get("count") == 1,
              "lost update reproduced");

        ConcurrentHashMap<String, Integer> safe =
            new ConcurrentHashMap<>();
        safe.put("count", 0);

        Thread[] workers = new Thread[4];
        for (int i = 0; i < workers.length; i++) {
            workers[i] = new Thread(() -> {
                for (int j = 0; j < 1000; j++) {
                    safe.merge("count", 1, Integer::sum);
                }
            }, "atomic-" + i);
            workers[i].start();
        }

        for (Thread worker : workers) worker.join();
        check(safe.get("count") == 4000,
              "atomic merge total");

        System.out.println("getThenPut=" + unsafe.get("count"));
        System.out.println("mergeResult=" + safe.get("count"));
        System.out.println("PASS");
    }
}
```

Run on JDK 8:

```bash
javac -encoding UTF-8 SingleKeyAtomicityDemo.java
java SingleKeyAtomicityDemo
```

When using a newer JDK and verifying only Java 8 APIs are used:

```bash
javac --release 8 -encoding UTF-8 SingleKeyAtomicityDemo.java
java SingleKeyAtomicityDemo
```

**Verified stdout:**

```text
getThenPut=1
mergeResult=4000
PASS
```

**Explanation:**

1. Both threads in the first test read 0, so both write 1. The map is not corrupted; **the double-increment semantics lost one update**.
2. In the second test, each `merge("count",1,Integer::sum)` is an atomic update for that key. Four threads × 1,000 updates yield **4,000**.
3. All workers are `join()`ed before reading the final result, so we do not read mid-computation.
4. The example uses `CountDownLatch` rather than `Thread.sleep` to force deterministic interleaving.
5. This merge's atomicity **does not extend** to updating another key in the next statement.

## 5. Two-key transfer: individual atomic computes still expose intermediate state

Stepping up to the next level:

```java
ConcurrentHashMap<String,Integer> balances =
    new ConcurrentHashMap<>();
balances.put("A", 100);
balances.put("B", 100);

// A transfer of 30 units:
balances.computeIfPresent("A", (k, v) -> v - 30);
balances.computeIfPresent("B", (k, v) -> v + 30);
```

Both calls are valid update mechanisms for their individual keys. Yet between them:

```text
Before:          A=100, B=100, total=200
After debit A:   A= 70, B=100, total=170  <-- observer can see this
After credit B:  A= 70, B=130, total=200
```

Someone reading A then B can see total 170. A process crash between the two steps can leave in-memory data half-finished; after restart, without durable storage, all state can even be lost.

**Technical warning:** seeing `170` in the example is not a rare bug caused by `ConcurrentHashMap` "missing a memory barrier." At the instant between the two calls, **that is the real state of the two mappings**. No transaction promised to hide that state from readers.

### Atomicity is a property of an operation, not of a business story

A logical money transfer includes at least:

1. Checking the source account exists.
2. Verifying sufficient funds.
3. Debiting the source balance.
4. Crediting the destination balance.
5. Recording the transaction, status/ID, preventing duplicate execution.
6. Publishing the result per application contract.

If these steps touch multiple keys or multiple systems, you cannot guarantee the whole transaction merely by switching `put` to `compute` per key.

## 6. Java 8 Example 2 — observing a half-completed transfer

File **`TwoKeyTransferGapDemo.java`** deliberately pauses between the two operations, using latches so the reader thread observes the exact mid-transfer state.

```java
import java.util.concurrent.*;

public class TwoKeyTransferGapDemo {
    static void check(boolean yes, String label) {
        if (!yes) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        ConcurrentHashMap<String, Integer> balances =
            new ConcurrentHashMap<>();
        balances.put("A", 100);
        balances.put("B", 100);

        CountDownLatch debited = new CountDownLatch(1);
        CountDownLatch allowCredit = new CountDownLatch(1);

        Thread transfer = new Thread(() -> {
            balances.computeIfPresent(
                "A", (key, current) -> current - 30);
            debited.countDown();

            try {
                allowCredit.await();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new AssertionError(ex);
            }

            balances.computeIfPresent(
                "B", (key, current) -> current + 30);
        }, "transfer");

        transfer.start();
        debited.await();

        int middleA = balances.get("A");
        int middleB = balances.get("B");
        int middleSum = middleA + middleB;

        check(middleA == 70 && middleB == 100
              && middleSum == 170,
              "partial transfer visible");

        allowCredit.countDown();
        transfer.join();

        int finalA = balances.get("A");
        int finalB = balances.get("B");
        int finalSum = finalA + finalB;

        check(finalA == 70 && finalB == 130
              && finalSum == 200,
              "final sum restored");

        System.out.println("midA=" + middleA);
        System.out.println("midB=" + middleB);
        System.out.println("midTotal=" + middleSum);
        System.out.println("finalA=" + finalA);
        System.out.println("finalB=" + finalB);
        System.out.println("finalTotal=" + finalSum);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 TwoKeyTransferGapDemo.java
java TwoKeyTransferGapDemo
```

**Verified stdout:**

```text
midA=70
midB=100
midTotal=170
finalA=70
finalB=130
finalTotal=200
PASS
```

Key takeaway: `midTotal=170` did not come from an unsafe thread or corrupted read. Both `get` calls accurately returned the mappings present at read time. The issue is **a transaction needing two keys without a mechanism protecting both keys as a single unit**.

**Another risk:** if code throws an exception after debiting A and before crediting B, the invariant is not restored automatically. Seeing the final sum match in a happy-path run does not prove the transfer stays consistent under failures/crashes.

## 7. Why doesn't nesting both computes inside compute(A) solve it?

A common idea:

```java
// Not a multi-key transaction strategy.
balances.compute("A", (key, current) -> {
    balances.merge("B", 30, Integer::sum);
    return current - 30;
});
```

**Do not use this as a solution.** `compute("A")` only commits to updating mapping A atomically per the API scope; a `merge("B")` inside its callback does not become a joint commit with A. Ordering can temporarily break the invariant, the callback can fail after updating B, and recursive/cross-key map updates inside a mapping function can cause locking problems or be rejected by the API.

The Javadoc for `ConcurrentHashMap.compute`/`computeIfAbsent`/`computeIfPresent` advises that mapping functions be **short and simple**, without attempting to update other mappings of the same map while the callback executes. This is not the place for I/O, remote transactions, or ad-hoc multi-key coordination.

A single statement in **Java source code** does not equal a transaction. Conversely, a `synchronized` block containing multiple statements can establish a valid critical section if **all participating threads** respect the same lock and the contract does not demand durability.

## 8. Approach A — one shared monitor/lock for the entire in-memory ledger

For small state, a ledger object can own the map and a shared lock:

```java
synchronized void transfer(...) {
    // Validate, debit A, credit B under the same monitor.
}

synchronized Snapshot snapshot() {
    // Read both A and B under the same monitor.
}
```

Advantages:

- Easy to understand and prove invariants.
- Transfers and readers using **the same monitor** never interleave mid-step.
- Can validate completely **before mutation**.
- Fits a single small process/instance with low contention.

Limitations:

- Transfers wait on each other: the lock can become a bottleneck.
- If other code holds a reference to the map and reads directly **without acquiring the lock**, it can still see intermediate states.
- The lock only protects **within the same JVM/process**. It does not synchronize with other servers holding separate maps.
- On process crash, `synchronized` provides no durability or disk/database rollback.
- In production code, never hold locks across I/O or uncontrolled callbacks, as other threads can stall.

**Crucial point:** the right solution is not just "lock writers." Readers needing a consistent snapshot must also **follow the same synchronization protocol**, or receive an immutable aggregate published atomically.

## 9. Java 8 Example 3 — synchronized transfer and consistent snapshot

File **`SynchronizedLedgerDemo.java`** contains a ledger with a private map where every transfer and snapshot acquires the same object monitor. Two threads run 1,000 transfers in opposite directions; the insufficient-funds branch is also tested.

```java
import java.util.concurrent.*;

public class SynchronizedLedgerDemo {
    static final class Ledger {
        private final ConcurrentHashMap<String, Integer> balances =
            new ConcurrentHashMap<>();

        Ledger() {
            balances.put("A", 2000);
            balances.put("B", 2000);
        }

        synchronized void transfer(String from,
                                   String to, int amount) {
            if (amount <= 0)
                throw new IllegalArgumentException("amount");

            Integer oldFrom = balances.get(from);
            Integer oldTo = balances.get(to);
            if (oldFrom == null || oldTo == null)
                throw new IllegalArgumentException("unknown account");

            if (from.equals(to)) return;
            if (oldFrom < amount)
                throw new IllegalStateException("insufficient funds");

            balances.put(from, oldFrom - amount);
            balances.put(to, oldTo + amount);
        }

        synchronized String snapshot() {
            return "A=" + balances.get("A")
                   + ",B=" + balances.get("B");
        }

        synchronized int sum() {
            return balances.get("A") + balances.get("B");
        }
    }

    static void check(boolean yes, String label) {
        if (!yes) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        Ledger ledger = new Ledger();

        Thread ab = new Thread(() -> {
            for (int i = 0; i < 1000; i++)
                ledger.transfer("A", "B", 1);
        }, "A-to-B");

        Thread ba = new Thread(() -> {
            for (int i = 0; i < 1000; i++)
                ledger.transfer("B", "A", 1);
        }, "B-to-A");

        ab.start();
        ba.start();
        ab.join();
        ba.join();

        check(ledger.sum() == 4000,
              "invariant total");
        check("A=2000,B=2000".equals(ledger.snapshot()),
              "two-way transfers");

        boolean rejected = false;
        try {
            ledger.transfer("A", "B", 3000);
        } catch (IllegalStateException ex) {
            rejected = true;
        }
        check(rejected && ledger.sum() == 4000,
              "failed validation makes no change");

        System.out.println("snapshot=" + ledger.snapshot());
        System.out.println("total=" + ledger.sum());
        System.out.println("insufficientRejected=" + rejected);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 SynchronizedLedgerDemo.java
java SynchronizedLedgerDemo
```

**Verified stdout:**

```text
snapshot=A=2000,B=2000
total=4000
insufficientRejected=true
PASS
```

**Why is this program better than the buggy example?**

- All operations touching both mappings execute **under the same monitor**.
- `snapshot()` and `sum()` also acquire the monitor, preventing reads mid-transfer.
- Sufficient-funds validation runs **before debiting/crediting**. Trying to transfer 3,000 from A when only 2,000 is available is rejected and the total stays 4,000.
- Other threads must go through `Ledger`'s API; the map is kept **private**. If you expose the map via a getter or let code read directly, the snapshot-protection protocol can be bypassed.
- The example uses `int` for brevity; real financial systems should not arbitrarily use binary floating point or an `int` without overflow checks. Consider integer minor units with overflow validation, or `BigDecimal` when the domain requires it.

**Design observation:** in this demo, because every access is guarded by one shared monitor, `ConcurrentHashMap` itself is not strictly required to protect the critical section: a properly encapsulated `HashMap` would also work. Using `ConcurrentHashMap` does not replace the monitor, and the monitor does not add durability.

## 10. Approach B — locking involved accounts in a consistent order

When many transfers happen between independent pairs of accounts, a single global lock can hurt throughput. An alternative is **per-account locking**:

1. Identify both participating accounts.
2. Acquire locks for both in a **fixed global order** (e.g., sorted by account ID).
3. Validate balances/conditions.
4. Update both mappings inside the critical section.
5. Release locks in reverse order, even if an exception occurs.
6. Any reader needing a snapshot of both accounts must also acquire **both locks in the same order**.

**Why must locks be ordered?**

```text
Without a consistent order:

Thread 1: holds lock A -> waits for lock B
Thread 2: holds lock B -> waits for lock A

=> deadlock.
```

When every transfer acquires A before B (or smaller key before larger key), that circular wait between two locks cannot occur.

### Limitations of per-key locking

- Lock lifecycle management: if accounts are created/deleted, creating and reclaiming locks must be safe so a lock isn't swapped while another thread uses the old one.
- Snapshots across more than two accounts require the same protocol acquiring all relevant keys' locks in a consistent order.
- Can bottleneck if many transfers hit one hot account.
- Does not support cross-JVM or database transactions; protects in-process memory only.
- Never run I/O or uncontrolled callbacks while holding multiple locks.
- If an exception occurs between two mutations inside the critical section, lock-obeying readers won't see intermediate states, yet **data may be left half-mutated when locks unlock due to the exception**. Hence validate upfront, keep mutations short, minimize throwable steps, and design recovery/rollback if any step can fail.

**Important:** locks prevent other threads from interleaving; they are not a rollback mechanism. Saying "we locked both so it is ACID" is inaccurate.

## 11. Java 8 Example 4 — two fixed locks, always acquiring A before B

To keep the code easy to test, **`OrderedAccountLocksDemo.java` supports only the two accounts A and B**. `withBothLocks` always locks A then B regardless of whether the transfer direction is A→B or B→A. Multi-account applications must generalize the protocol by sorting account IDs and managing a stable lock registry.

```java
import java.util.concurrent.*;
import java.util.concurrent.locks.*;

public class OrderedAccountLocksDemo {
    static final class Ledger {
        private final ConcurrentHashMap<String, Integer> balances =
            new ConcurrentHashMap<>();
        private final ConcurrentHashMap<String, ReentrantLock> locks =
            new ConcurrentHashMap<>();

        Ledger() {
            balances.put("A", 1000);
            balances.put("B", 1000);
            locks.put("A", new ReentrantLock());
            locks.put("B", new ReentrantLock());
        }

        private void withBothLocks(Runnable action) {
            ReentrantLock left = locks.get("A");
            ReentrantLock right = locks.get("B");

            left.lock();
            try {
                right.lock();
                try {
                    action.run();
                } finally {
                    right.unlock();
                }
            } finally {
                left.unlock();
            }
        }

        void transfer(String from, String to, int amount) {
            if (amount <= 0 || !balances.containsKey(from)
                    || !balances.containsKey(to))
                throw new IllegalArgumentException("arguments");

            if (from.equals(to)) return;

            withBothLocks(() -> {
                int current = balances.get(from);
                if (current < amount)
                    throw new IllegalStateException("insufficient funds");

                balances.put(from, current - amount);
                balances.put(to, balances.get(to) + amount);
            });
        }

        int[] snapshot() {
            int[] result = new int[2];
            withBothLocks(() -> {
                result[0] = balances.get("A");
                result[1] = balances.get("B");
            });
            return result;
        }
    }

    static void check(boolean yes, String label) {
        if (!yes) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        Ledger ledger = new Ledger();

        Thread ab = new Thread(() -> {
            for (int i = 0; i < 500; i++)
                ledger.transfer("A", "B", 1);
        }, "A-to-B");

        Thread ba = new Thread(() -> {
            for (int i = 0; i < 500; i++)
                ledger.transfer("B", "A", 1);
        }, "B-to-A");

        ab.start();
        ba.start();
        ab.join();
        ba.join();

        int[] result = ledger.snapshot();
        check(result[0] == 1000 && result[1] == 1000,
              "two-key transfer with both locks");

        System.out.println("A=" + result[0]);
        System.out.println("B=" + result[1]);
        System.out.println("total=" + (result[0] + result[1]));
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 OrderedAccountLocksDemo.java
java OrderedAccountLocksDemo
```

**Verified stdout:**

```text
A=1000
B=1000
total=2000
PASS
```

**Practical points:**

- There are two `ReentrantLock` objects, acquired **in the same order A then B** across every transfer and snapshot path.
- Locks are released in `finally`, even if the action throws an exception.
- `snapshot()` reads both values inside the same critical section. It is not two free `get` calls outside.
- Both threads execute 500 opposing transfers. Because initial balances are large enough, scheduling order does not trigger insufficient funds.
- This is a model **illustrating two-lock coordination within one JVM**, not a production multi-account ledger library: it lacks persistence, transaction logs, timeouts, idempotency, overflow guards, and dynamic account creation/removal rules.
- Checking `containsKey` outside the lock in this example is safe only because the **set of two accounts is fixed** with no removal operation. With a dynamic account set, existence checks must belong to the synchronization protocol.

## 12. Approach C — folding multi-field invariants into one immutable value under one key

If you have a small aggregate that must always stay consistent and belongs to **one logical owner**, you can store both balances **inside one immutable value**:

```java
final class Pair {
    final int a;
    final int b;

    Pair(int a, int b) {
        this.a = a;
        this.b = b;
    }
}
```

The map holds a single mapping containing the whole aggregate:

```java
ConcurrentHashMap<String, Pair> map = new ConcurrentHashMap<>();
map.put("ledger", new Pair(100, 100));
```

When updating the pair:

```java
map.compute("ledger", (key, oldPair) ->
    new Pair(oldPair.a - 30, oldPair.b + 30));
```

From the perspective of a reader calling `map.get("ledger")`, it receives a reference to **one complete `Pair`**: either the previous version or the next version. Because the fields are `final` and the object is immutable, a reader never sees "new a, old b" **within the same `Pair` version**.

### Is this a multi-key transaction?

**No.** We **changed the data model** to turn an invariant spanning two map keys into **one value bound to one map key**. Consequently, we can leverage atomic `compute` on a single mapping. This is a reasonable solution when the aggregate is small and can be updated wholly in memory.

Trade-offs:

- Increases contention on one hot key.
- Every mutation allocates a new object; if the aggregate is large, copy/GC costs can be high.
- Difficult to sustain very frequent independent updates to parts of the aggregate.
- Does not commit automatically to databases or message brokers.
- Unsuitable if data must be split across independent nodes without a distributed consistency protocol.

**Never use a mutable value expecting `ConcurrentHashMap` to protect its fields automatically.** The map protects the mapping; it does not automatically make objects stored inside the map thread-safe.

## 13. Java 8 Example 5 — immutable aggregate, one key, multiple threads

File **`ImmutableAggregateDemo.java`** puts both balances inside an immutable `Pair`, uses `compute` to update under one key, and preserves the sum invariant. Two threads transfer A→B and two transfer B→A; each runs 500 times.

```java
import java.util.concurrent.*;

public class ImmutableAggregateDemo {
    static final class Pair {
        final int a;
        final int b;

        Pair(int a, int b) {
            this.a = a;
            this.b = b;
        }
    }

    static void check(boolean yes, String label) {
        if (!yes) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        ConcurrentHashMap<String, Pair> map =
            new ConcurrentHashMap<>();

        Pair original = new Pair(1000, 1000);
        map.put("ledger", original);

        Thread[] threads = new Thread[4];

        for (int i = 0; i < threads.length; i++) {
            final boolean ab = (i % 2 == 0);

            threads[i] = new Thread(() -> {
                for (int j = 0; j < 500; j++) {
                    map.compute("ledger", (key, oldPair) -> {
                        if (ab) {
                            if (oldPair.a < 1)
                                throw new IllegalStateException("A empty");
                            return new Pair(
                                oldPair.a - 1, oldPair.b + 1);
                        }

                        if (oldPair.b < 1)
                            throw new IllegalStateException("B empty");
                        return new Pair(
                            oldPair.a + 1, oldPair.b - 1);
                    });
                }
            }, "aggregate-" + i);

            threads[i].start();
        }

        for (Thread worker : threads) worker.join();

        Pair actual = map.get("ledger");
        check(actual.a == 1000 && actual.b == 1000,
              "aggregate result");
        check(actual.a + actual.b == 2000,
              "aggregate invariant");
        check(original.a == 1000 && original.b == 1000,
              "original immutable snapshot");

        System.out.println("finalA=" + actual.a);
        System.out.println("finalB=" + actual.b);
        System.out.println("finalTotal=" + (actual.a + actual.b));
        System.out.println("originalA=" + original.a);
        System.out.println("originalB=" + original.b);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 ImmutableAggregateDemo.java
java ImmutableAggregateDemo
```

**Verified stdout:**

```text
finalA=1000
finalB=1000
finalTotal=2000
originalA=1000
originalB=1000
PASS
```

**Why is the invariant preserved?**

- Each `compute("ledger", ...)` takes the current `Pair` and creates **a new `Pair`** preserving the sum.
- Publishing the new `Pair` occurs inside the atomic update **on the single key `"ledger"`**.
- Readers retrieving `Pair` with a single `get` see a consistent pair snapshot, never reading `a`/`b` from two separate mappings.
- The original `Pair` stays `1000/1000` because it is immutable, proving a previously published snapshot is never mutated in place.
- `final` fields also support safe publication when the object is properly constructed and published through the map's thread-safe mechanism.

**Design limit:** the example assumes all changes to A/B pass through a single `Pair` in the map and no external system must commit together. If two distinct SQL rows must be updated together, single-key `compute` in the JVM cannot replace a database transaction.

## 14. Approach D — AtomicReference and CAS for the entire immutable state

Another way to publish **the entire state** as one immutable object is:

```java
AtomicReference<State> ref =
    new AtomicReference<>(new State(100, 100));
```

On transfer, use a compare-and-set loop:

1. Read the current `State` version.
2. Validate invariants.
3. Construct a new `State`.
4. Use `compareAndSet(before, after)` to replace **one reference atomically**.
5. If a competing update changed `ref`, re-read and recompute from the new state.

This is **optimistic concurrency** for an in-memory aggregate. It does not involve two mapping keys needing independent commits; instead it updates **a single reference to a snapshot of the whole state**.

### What does CAS guarantee and what does it not guarantee?

It ensures readers calling `ref.get()` see a fully published `State`, provided `State` is immutable and every mutation goes through the same `AtomicReference`. CAS fails when another thread changed `ref`, requiring a retry.

However, CAS does **not**:

- Commit a transaction across multiple database rows.
- Guarantee durability across process crashes.
- Simultaneously update caches on other servers or external systems.
- Permit callbacks with non-idempotent side effects inside the loop without dedicated design: the callback may be recomputed multiple times.
- Eliminate the need to handle contention, starvation, overflow, or domain validation.

### Never execute side effects before CAS succeeds

The following is a design error if sending real emails/payments each time a new state is computed:

```java
// Do not do this inside a retry loop:
for (;;) {
    State before = ref.get();
    sendPayment(); // Side effect may happen multiple times!
    State after = new State(...);
    if (ref.compareAndSet(before, after)) break;
}
```

A CAS loop can retry multiple times. Place only **pure computation** and new object allocation inside the loop. External side effects need their own commit/transaction/outbox workflow after the domain state is accepted.

## 15. Java 8 Example 6 — AtomicReference + immutable State + compareAndSet

File **`AtomicReferenceLedgerDemo.java`** protects both balances together inside an immutable `State`. Two threads transfer in opposite directions; CAS ensures each transfer is published as **a single state version**.

```java
import java.util.concurrent.atomic.*;

public class AtomicReferenceLedgerDemo {
    static final class State {
        final int a;
        final int b;

        State(int a, int b) {
            this.a = a;
            this.b = b;
        }
    }

    static final class Ledger {
        private final AtomicReference<State> ref =
            new AtomicReference<>(new State(5000, 5000));

        void transfer(boolean aToB, int amount) {
            if (amount <= 0)
                throw new IllegalArgumentException("amount");

            for (;;) {
                State before = ref.get();
                int from = aToB ? before.a : before.b;

                if (from < amount)
                    throw new IllegalStateException("insufficient funds");

                State after = aToB
                    ? new State(
                        before.a - amount, before.b + amount)
                    : new State(
                        before.a + amount, before.b - amount);

                if (ref.compareAndSet(before, after)) return;
            }
        }

        State snapshot() {
            return ref.get();
        }
    }

    static void check(boolean yes, String label) {
        if (!yes) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        Ledger ledger = new Ledger();

        Thread ab = new Thread(() -> {
            for (int i = 0; i < 1000; i++)
                ledger.transfer(true, 1);
        }, "A-to-B");

        Thread ba = new Thread(() -> {
            for (int i = 0; i < 1000; i++)
                ledger.transfer(false, 1);
        }, "B-to-A");

        ab.start();
        ba.start();
        ab.join();
        ba.join();

        State result = ledger.snapshot();
        check(result.a == 5000 && result.b == 5000,
              "equal transfers");
        check(result.a + result.b == 10000,
              "sum invariant");

        System.out.println("A=" + result.a);
        System.out.println("B=" + result.b);
        System.out.println("total=" + (result.a + result.b));
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 AtomicReferenceLedgerDemo.java
java AtomicReferenceLedgerDemo
```

**Verified stdout:**

```text
A=5000
B=5000
total=10000
PASS
```

**Explanation:**

- Each `State` has two `final` fields and is never mutated after publication.
- CAS replaces **one reference** only when the state has not been changed by another thread. If CAS fails, the loop re-reads and recomputes from the newer state.
- Two threads concurrently updating the same state do not lose updates because only a version matching `before` is accepted.
- Reader `snapshot()` fetches **one `State`** and reads both fields from that same snapshot.
- If other operations modify data **outside `ref`**, broader system invariants are not automatically preserved.
- The demo models in-process state only, not durable or multi-service transactions.

## 16. Why can a mutable object inside ConcurrentHashMap still be unsafe?

Suppose:

```java
// Not a standalone program.
final class MutablePair {
    volatile int a;
    volatile int b;
}

ConcurrentHashMap<String, MutablePair> map = new ConcurrentHashMap<>();
map.put("ledger", new MutablePair());

// Suppose one thread updates:
MutablePair pair = map.get("ledger");
pair.a = 70;
pair.b = 130;
```

`ConcurrentHashMap` protects **storing/retrieving the reference** to `MutablePair`, yet mutating two fields on that object **does not form a transaction**. Even with `volatile` on each field, two separate assignments can still be observed interleaved by a reader.

With `ArrayList`, `HashMap`, or mutable objects as values, there is also the stored object's own thread-safety: a thread-safe map **does not automatically make every value collection thread-safe**.

Solutions depending on domain:

- Replace the value with an immutable snapshot and swap references via `compute` or CAS.
- Synchronize consistently around both mutations and reads.
- Use a collection/value with suitable concurrency semantics **when the invariant stays within that scope**.
- When transactions across multiple records outside the JVM are needed, use a transactional datastore.

### Per-key counters: is LongAdder a multi-key transaction?

No. `LongAdder` is useful for high-contention counters; it can pair with `ConcurrentHashMap<String,LongAdder>`, e.g., initializing values with `computeIfAbsent`. Yet summing across multiple `LongAdder`s or updating multiple keys still **does not become an atomic snapshot**. Moreover, `LongAdder.sum()` has statistics-oriented semantics and should not be treated as a linearizable snapshot read during competing updates.

Choosing telemetry counters differs from choosing structures holding **financial balances with cross-account invariants**.

## 17. Reading two keys with get is not reading a consistent snapshot

Even when transfers use a proper lock, a reader doing:

```java
int a = balances.get("A");
int b = balances.get("B");
return a + b;
```

**without acquiring the same lock** can still observe values from two different points in time. With multiple active transfers, the reader could even combine A from one version with B from another.

To get a consistent snapshot:

- With **one shared monitor**, readers must acquire the monitor before reading both.
- With **per-key locks**, readers must acquire **all relevant locks** in the same order.
- With **immutable aggregate + one key**, readers fetch the value once and read fields from that value.
- With **`AtomicReference<State>`**, readers fetch `ref` once and read one `State`.
- With a database, use **transactions and an appropriate isolation level** to read a snapshot per contract.

Looping over `map.entrySet()` does not "freeze" `ConcurrentHashMap`: its iterator is **weakly consistent**, potentially reflecting some updates during traversal without delivering a transactional snapshot. Bulk processing/aggregation while the map changes must likewise not be assumed transactional.

### Why is `new HashMap<>(concurrentMap)` not enough?

Copying a mutating map can capture data from different moments during the copy. There is no contract stating the copy constructor turns concurrent updates into **a consistent state at one instant**.

If you want a snapshot, use a lock/versioning protocol or atomically published immutable data. Once a valid snapshot is created, you can wrap it in `Collections.unmodifiableMap` to stop callers from modifying the snapshot, yet **`unmodifiable` does not prove the snapshot capture itself was atomic**.

## 18. Common guarantee levels: atomicity, isolation, durability

For business applications, you must ask more than "is it thread-safe?".

| Property | Meaning | Automatically guaranteed by ConcurrentHashMap? |
| --- | --- | --- |
| Single-key operation atomic per API | Mapping update cannot interleave within operation scope | **Yes for corresponding atomic APIs** |
| Multi-key atomic commit | Either all changes apply, or none | **No** |
| Consistent snapshot read across multiple keys | Reader never sees a mix of versions | **Not by default** |
| Automatic rollback if step 2 fails | Restores pre-transaction state | **No** |
| Durability across process crash | Committed data survives restart | **No, memory only** |
| Transaction across multiple servers/nodes | Separate processes obey one commit | **No** |
| SQL-style isolation levels | Read committed / repeatable read / serializable | **No SQL transaction contract** |
| Transfer idempotency | Retries do not transfer twice | **No** |

**Even a correct critical section does not automatically provide full ACID.** It can protect in-memory atomicity/isolation for lock-abiding participants, without creating durability or distributed commits.

### What if genuine multi-key transactions are needed?

Prefer an appropriate data-storage architecture:

1. **A database transaction** when multiple rows/tables live in the same transactional datastore.
2. **Pessimistic row locking** or sufficiently strong isolation, plus full invariant validation before commit.
3. **Optimistic locking/version columns** with controlled retries when using compare-and-set in a database.
4. **Outbox/idempotency** when sending messages or triggering side effects outside a transaction.
5. **Saga/compensation** when operations span multiple services or datastores lacking shared transactions, with clearly defined semantics.
6. For state confined to **one JVM** without durability requirements, you can choose a monitor, ordered locks, or immutable aggregate/CAS as shown.

The right choice depends on load, account count, SLA, failure/crash requirements, scaling, storage engine, and invariant strictness.

## 19. Handling failures between two mutations

Even with a lock, the snippet:

```java
lock.lock();
try {
    debit();
    credit(); // May throw an exception.
} finally {
    lock.unlock();
}
```

does not automatically roll back `debit` if `credit` fails. It only prevents **lock-obeying** threads from observing the two calls interleaved while the lock is held.

To handle this:

- Perform **all validation before mutation** inside the lock.
- Keep the mutation path short and avoid I/O/remote calls after partially mutating state.
- Check for overflow: use `Math.addExact` or range-checked arithmetic before committing when using `long`/`int`.
- With immutable state, build the complete new instance **before publishing**; if constructors/validation throw, the old mapping/reference remains untouched.
- With databases, use transactions providing automatic rollback per contract.
- If a transaction spans multiple services, define **compensation and intermediate states** rather than pretending synchronous rollback works across independent systems.

### How does an immutable snapshot help when an exception occurs?

In `map.compute("ledger", callback)`, the callback builds a new immutable object before the map publishes it. If the callback **throws an exception**, per `ConcurrentHashMap.compute`'s contract, the existing mapping is untouched by that compute call. This makes preserving invariants within a single mapping much easier than mutating multiple separate mutable objects.

**Never place side effects inside the callback** such as sending email or writing to a database, because a failure during value computation does not undo external actions.

## 20. Business validation before commit and contention scenarios

Balance-transfer systems commonly have additional constraints:

- Source and destination accounts must exist and not be closed.
- Amount must be positive, free of overflow, in the same currency unit.
- Source balance must not go negative per policy.
- The sum of both balances stays constant unless fees/adjustments apply.
- A transaction ID must execute at most once.
- With concurrent transfers, two withdrawals must not spend the same initial balance twice.
- On retries, you must know whether the earlier attempt already committed.
- Readers displaying balances and history must consult a consistent data source.

A standalone check:

```java
if (map.get("A") >= amount) {
    map.computeIfPresent("A", (k,v) -> v - amount);
}
```

**is not atomic as a check-and-update**. Another transfer can withdraw funds between `get` and `computeIfPresent`, driving the balance negative. If the invariant involves only A, put the check inside **A's own `compute` callback**. If the invariant spans **A and B simultaneously**, use a two-key atomic protocol or aggregate state as demonstrated.

### Separating validation from mutation

When multiple conditions depend on keys, checking before acquiring locks and trusting conditions stayed unchanged is a TOCTOU bug (*time-of-check to time-of-use*). Validate conditions **inside the critical section**, or read versions and CAS/retry over immutable data.

When a transaction spans multiple keys, a thread-safe map does not replace a unit-of-work ensuring conditions are checked against **the exact same state version**.

## 21. Visibility and publication guarantees do not mean cross-key invariants

`ConcurrentHashMap` provides memory-consistency guarantees for its access/update operations. When one thread publishes a value properly, another thread can observe the initialized object per contract.

However:

- Good visibility of mapping A does not synchronize mapping B to the same logical version.
- Seeing a newer update in `get(A)` does not guarantee `get(B)` already reflects the next step.
- `volatile` on two separate fields does not create an atomic update across both.
- `synchronized` on an object only protects code acquiring that exact monitor.
- `ReentrantLock` on two accounts requires acquiring **both** when invariants relate both accounts.
- CAS on an `AtomicReference` protects only **one reference**; this is why we bundle the whole invariant into an immutable `State` before publishing.

The question to ask yourself is: **where is the linearization point of the entire operation the user cares about?** In the immutable `Pair` under one key example, the publication point is updating that mapping/reference. With two separate `compute` calls, **there is no single common commit point**.

## 22. Pitfalls of iteration and bulk operations

`ConcurrentHashMap.entrySet()` returns a view of mappings; its iterator does not fail-fast like some other collections, yet it **does not provide a transactional snapshot** while concurrent updates occur.

Example:

```java
// Illustrative snippet, map may be mutating concurrently.
int total = 0;
for (Integer balance : balances.values()) {
    total += balance;
}
```

This summation loop can read states from different instants. On a concurrently mutating table, such a sum may suit **approximate telemetry** but is unfit for proving financial invariants.

Methods like `forEach`, `search`, and `reduce` on `ConcurrentHashMap` support concurrent processing per API, yet do not "freeze" the dataset into a transactional snapshot. Likewise, `size`/`mappingCount` or statistics taken during concurrent modifications are not tools for proving multi-key transactions.

When consistent results are required:

1. Determine how strong a snapshot is needed.
2. Choose a synchronization protocol or immutable versioning.
3. Separate near-real-time reads from strongly consistent reads.
4. If using a DB, pick isolation matching reporting needs and verify driver/ORM behavior.

## 23. Common approaches and when to choose each

| Approach | Guarantee scope | Strengths | Limitations |
| --- | --- | --- | --- |
| Single-key `merge/compute` | One mapping | Simple, no lost updates per key | Does not span multiple keys |
| Shared monitor | One instance and all monitor-abiding participants | Easy to prove invariants | Contention, not durable |
| Ordered per-account locks | Multiple accounts in one JVM if all participants obey protocol | Allows independent account pairs to run concurrently in general designs | Hard lock lifecycle, deadlock risk if misordered |
| Immutable aggregate in one CHM key | One value holding entire invariant | Readers fetch a complete snapshot | Hot key, copy cost |
| `AtomicReference<State>` + CAS | One immutable state version | No blocking monitor for publication | CAS retries/contention, single process |
| Database transaction | Records within transactional scope | Atomic commit/rollback/durability per DB | I/O/lock/isolation cost, requires design |
| Distributed saga/outbox | Multiple services and side effects | Suits distributed workflows | Eventual consistency, compensation complexity |

**There is no "one right structure for every problem."** If you only count per-key views, `ConcurrentHashMap` + `merge`/`LongAdder` may be sensible. If you need real money transfers between accounts stored in a database, never rely solely on a local JVM lock or `ConcurrentHashMap`.

## 24. Concurrency and invariant test matrix

| Test case | Setup | Expectation |
| --- | --- | --- |
| Lost update `get`/`put` | Two threads both read 0 and both put 1 | Result can be 1, not 2 |
| Atomic single-key `merge` | Four threads, 1,000 merges each | Exact sum 4,000 |
| Unlocked two-key transfer | Pause between debit A and credit B | Observer sees intermediate sum 170 |
| After two-key transfer | Let credit B complete | Sum returns to 200 |
| Crash/exception after debit | Error before credit | Not auto-rolled back by CHM |
| Monitor transfer | Two threads run 1,000 opposing transfers | Invariant sum, exact final balances |
| Monitor reader | Snapshot acquires same lock | Does not interleave mid-transfer |
| Insufficient funds | Transfer exceeds balance | Rejected before any change |
| Ordered account locks | Two threads A↔B, always lock A then B | No deadlock in demo, exact total |
| Lock-using reader | Snapshot locks both A and B | Reads consistent pair |
| Lock-bypassing reader | Reads A/B directly | Can observe inconsistent states |
| Immutable `Pair` | Multiple threads compute one key | Sum preserved in every `Pair` |
| Old immutable object | Hold `Pair` reference pre-update | Old value never mutated |
| `AtomicReference` CAS | Two threads update `State` | No lost updates, atomic snapshot |
| CAS contention | `compareAndSet` fails, retries | Recomputes from newer `State` |
| Mutable value in CHM | Value has two mutable fields | Map does not protect cross-field mutation |
| Iterator under concurrent writes | Map continuously updated | Do not assume transactional snapshot |
| Failure inside `compute` callback | Callback throws before returning value | Target mapping stays unchanged |
| Exception in two-key update | Second mutation throws | Needs explicit rollback/recovery |
| Multiple map instances | Two JVMs with two independent maps | Lock in one JVM does not sync other node |
| DB transaction rollback | Second SQL step fails | Transaction rolls back per DB contract |
| Retry after timeout | Side effect with unknown outcome | Idempotency, no double commit |
| Multi-key stress | Concurrent transfers across many pairs | Total, non-negative, no deadlock |
| Livelock/starvation | Prolonged CAS retries | Measure contention, apply bounded policy |
| Integer overflow | Adding large balances | Validate/`Math.addExact`, no silent wraparound |

**Tests must check invariants, not merely "threw no exception."** A race can finish without throwing while leaving corrupted data. Use `CountDownLatch` to construct deliberate interleavings; run stress tests with many threads repeatedly to uncover other bugs. Never rely on one fast execution to conclude there are no races.

### QA of examples in this lesson

All six programs were compiled with `javac --release 8 -encoding UTF-8` on the test JDK and executed with `java`. Tests verified:

- Difference between `get+put` and `merge`.
- Intermediate state 170 and final state 200.
- Total invariant under monitor.
- Bidirectional transfers with two fixed locks.
- Immutable `Pair` via `compute`.
- Immutable `AtomicReference` `State` via CAS.

The demos are **educational models** with fixed balances and keys; do not copy them verbatim as a production financial transaction engine.

## 25. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `ConcurrentHashMap` turns all code into transactions | Exposes half-finished states | Identify atomicity scope |
| `get` then `put` to increment a counter | Lost update | `merge`/`compute` |
| Two separate `compute` calls to transfer A→B | Not atomic cross-key | Shared lock, per-key locks, aggregate/DB |
| Updating B inside `compute(A)` | No joint commit, recursion/deadlock risk | Do not mutate other keys inside mapping functions |
| Locking only writers while readers skip locks | Inconsistent snapshots | Synchronize both reads and writes |
| Exposing private map via getter while expecting invariants | Callers bypass protocol | Encapsulation |
| Locking A then B / B then A by transfer direction | Deadlock | Always acquire locks in a fixed order |
| Thinking locks provide rollback | Half-modified state remains on exception | Validate upfront, immutable publication/DB txn |
| Thinking `synchronized` suffices across multiple JVMs | Each process has its own monitor | Shared transactional store / distributed design |
| Storing mutable value object and mutating fields separately | Cross-field invariant observed half-updated | Immutable snapshot or locking |
| Reading two keys with two `get`s and treating as snapshot | Two different read instants | Snapshot protocol |
| Copying a mutating CHM and calling it atomic | Copy can mix versions | Locking / immutable version |
| Using `LongAdder.sum()` to audit financial totals mid-update | Not a transactional snapshot | Stronger-invariant model |
| CAS loop with I/O side effects | Retries repeat side effects | Pure computation inside CAS |
| Treating `compute` as a SQL transaction | Not durable, no DB rollback | Database transaction |
| Using plain `int` for large monetary amounts | Overflow, precision issues | `long` with checks / `BigDecimal` per domain |
| Retrying transfer without a transaction ID | Double-transfer | Idempotency key |
| Skipping account-existence checks inside locks | TOCTOU with dynamic accounts | Validate within synchronization protocol |
| Bulk iteration to prove strong invariants | Weakly consistent | Contract-appropriate snapshot |
| Treating `putAll` or `replaceAll` as multi-key commits | No whole-operation transaction guarantee | Locks / DB txn |
| Timing runs to infer thread safety | Races can be rare | Deterministic interleaving + stress tests |
| Blaming "`ConcurrentHashMap` is unsafe" | Wrong diagnosis | Distinguish operation atomicity from business invariants |

## 26. Practice exercises with answers

### Exercise 1 — single-key counter

**Prompt:** three threads increment a counter 1,000 times using `count=map.get(k); map.put(k,count+1)`. Is the result guaranteed to be 3,000?

**Answer:** no. The `get–put` sequence is not atomic and can lose updates. Use `merge(k,1,Integer::sum)` or `compute` on that mapping; do not add two-key transactions when only one key is involved.

### Exercise 2 — transfer from A to B

**Prompt:** A=100, B=100. Use two `computeIfPresent` calls to apply A-30 and B+30. Will every reader definitely see total 200?

**Answer:** no. A reader can observe A=70, B=100, total=170 between the two operations. You need an atomic protocol across both accounts if the invariant must always hold in published views.

### Exercise 3 — unlocked reader

**Prompt:** writers use `synchronized transfer`, yet a reporting endpoint reads the map directly with two `get` calls. Are snapshots safe?

**Answer:** not yet. The reader does not share the same monitor and can still read between two mutations. Read through a locked snapshot API or use an atomically published immutable aggregate.

### Exercise 4 — locking in transfer direction

**Prompt:** thread A→B locks A then B; thread B→A locks B then A. What can happen?

**Answer:** deadlock when each thread holds one lock and waits for the other. Enforce a **consistent lock order** across all transfer directions and snapshots.

### Exercise 5 — immutable Pair

**Prompt:** store immutable `Pair(a,b)` under a single CHM key and update via `compute`. Can a reader fetching `Pair` once see new `a` and old `b` in the same `Pair`?

**Answer:** no if `Pair` is truly immutable and properly published, because the reader references one complete version. This is atomic **single-mapping aggregate replacement**, not a multi-key transaction.

### Exercise 6 — AtomicReference CAS

**Prompt:** two threads read the same prior `State` and create new `State` instances. If both call `compareAndSet` with the same `before` reference, can both succeed?

**Answer:** no. Only the CAS matching the currently published state succeeds; the other thread must read the newer state and retry. Avoid side effects inside the retry loop.

### Exercise 7 — compute callback updating another key

**Prompt:** to transfer money, put `map.merge("B",...)` inside `map.compute("A",...)`'s callback. Are both guaranteed to commit together?

**Answer:** no. `compute("A")`'s atomic scope does not expand to B. Callbacks also should not update other mappings of the same map; design proper locks/aggregates/transactions.

### Exercise 8 — ACID requirements

**Prompt:** two accounts live in two SQL rows; the application runs across multiple servers. Is a `synchronized` method on each server enough?

**Answer:** no. A monitor applies only within one JVM, guaranteeing neither cross-server locking nor database rollback/durability. Use database transactions and appropriate isolation.

### Exercise 9 — error after debiting

**Prompt:** A has been debited, then crediting B throws an exception while holding the lock. After `finally unlock`, does the data automatically roll back?

**Answer:** no. Locks prevent interleaving among lock-obeying participants, yet provide **no automatic rollback**. Compute everything upfront and publish immutable state, or use a transaction with real rollback.

### Exercise 10 — multi-key snapshot

**Prompt:** is `new HashMap<>(concurrentMap)` always an instantaneous consistent snapshot?

**Answer:** no when the source undergoes concurrent updates. Copying reads mappings at different instants. Protect snapshots via the chosen protocol.

### Exercise 11 — multiple services

**Prompt:** an update must write to a database and send a message to a queue. Does `map.compute` commit them together?

**Answer:** no. You need a transactional outbox or appropriate guarantee pattern, plus idempotency/compensation across independent systems. The map manages only in-process memory.

### Exercise 12 — LongAdder

**Prompt:** using `ConcurrentHashMap<String,LongAdder>` to count hits. Can it serve as a multi-account ledger guaranteed to have an exact total at every instant?

**Answer:** no. `LongAdder` suits contended statistics/counting, not multi-key transactional state or snapshots with financial invariants.

## 27. Self-check questions

**1. Do two consecutive atomic operations automatically form an atomic transaction?**  
No. Atomicity does not automatically span multiple calls.

**2. What does ConcurrentHashMap protect?**  
Thread-safe map operations and atomicity per each method's contract, not system-wide invariants automatically.

**3. Why can get followed by put lose increments?**  
Two threads can read the same old value and both write the same new value.

**4. What do merge/compute help with for a single key?**  
Combining update logic for one mapping under the API's atomic guarantee.

**5. Why is transferring A→B with two computes insufficient?**  
Between the two calls, a half-finished state can be visible or persist after a failure.

**6. What must you do to snapshot two keys under a monitor?**  
The reader must acquire the same monitor as writers while reading both.

**7. Why does per-key locking risk deadlock?**  
Two threads can acquire two locks in opposite orders and wait for each other.

**8. How does storing an immutable value under one CHM key help?**  
The entire aggregate invariant is published as one snapshot when the mapping updates.

**9. Does AtomicReference.compareAndSet persist to disk automatically?**  
No. It only updates an in-memory reference with CAS semantics.

**10. Should you place I/O inside a CAS retry loop?**  
No, because side effects may execute multiple times when CAS fails.

**11. Do locks automatically roll back when an exception occurs?**  
No.

**12. Does the entrySet iterator give a transactional snapshot?**  
No, it is weakly consistent during concurrent modifications.

**13. Does a mutable value become thread-safe merely by living inside ConcurrentHashMap?**  
No.

**14. When should you use database transactions?**  
When invariants and commits must span multiple records, survive crashes, or span multiple instances per datastore guarantees.

**15. How do you verify correctness beyond stress tests alone?**  
Besides stress tests, build controlled interleavings, assert invariants, test error/rollback paths, concurrent readers, and cross-process consistency where needed.

**16. Why must you specify the scope of "atomic"?**  
Because single-mapping atomicity, single-immutable-aggregate atomicity, and multi-record transactions offer different guarantees.

## Official Java SE 8 documentation

- [ConcurrentHashMap](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ConcurrentHashMap.html): thread safety, per-key atomic operations, `compute`/`merge`, weakly consistent iterators, bulk operations.
- [ConcurrentMap](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ConcurrentMap.html): conditional per-key update methods.
- [Map](https://docs.oracle.com/javase/8/docs/api/java/util/Map.html): Map contract and differences with concurrent implementations.
- [AtomicReference](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/atomic/AtomicReference.html): `get`, `set`, `compareAndSet`, and CAS mechanism.
- [ReentrantLock](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/locks/ReentrantLock.html): explicit lock, try/finally unlock, multi-lock coordination.
- [Lock](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/locks/Lock.html): locking principles and memory synchronization.
- [CountDownLatch](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CountDownLatch.html): constructing deterministic interleavings for concurrency tests.
- [LongAdder](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/atomic/LongAdder.html): contended counters, `sum` notes under concurrent updates.
- [Math](https://docs.oracle.com/javase/8/docs/api/java/lang/Math.html): overflow checks with `addExact` for integers.
- [Thread](https://docs.oracle.com/javase/8/docs/api/java/lang/Thread.html): starting and joining threads in demos.

**Remember:** `ConcurrentHashMap` provides safe reads/writes and conditional updates at **per-operation scope**, yet **has no multi-key transactions**. A transfer composed of two `compute` calls has a gap between updates that can expose inconsistent state. If invariants span multiple keys, use a shared lock or ordered locks obeyed by readers too, or remodel as an **immutable aggregate under one key** or **`AtomicReference<State>` + CAS** within a single JVM. When atomic multi-record commits, rollback, durability, or multiple services are required, choose a **transactional datastore / suitable distributed architecture** rather than expecting a thread-safe collection to do the job.
