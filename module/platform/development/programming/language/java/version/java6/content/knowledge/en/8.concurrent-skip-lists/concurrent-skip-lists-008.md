# Atomic single operations and non-atomic multi-step sequences

## 1. What does Concurrent protect?

`ConcurrentSkipListMap` and `ConcurrentSkipListSet` allow multiple threads to operate safely on an ordered structure. However, that does not mean every piece of code using them is an uninterruptible unit.

It is necessary to distinguish:

- **Operations with an atomic contract:** a specific condition and update executed by the structure as one logical operation.
- **Multi-call sequences assembled by the application:** between calls, other threads can change the data.
- **Business invariants:** conditions that must hold over one or more keys, which may require dedicated coordination mechanisms.

"Atomic" does not necessarily mean a single CPU instruction. From the perspective of concurrent callers, an operation guaranteed to be atomic has the effect of occurring at a single point between invocation and return, even if the implementation has multiple steps or internal retries.

Nor should you assume every method with a single name is atomic: bulk operations like putAll or clear have different contracts. This lesson focuses on choosing the right operation boundaries with current APIs, using Java 17 or later examples.

## 2. Check-then-act bugs

### 2.1. Each call is safe, yet the overall intent is still broken

Suppose we want only one worker to create a mapping:

```java
// Illustrative buggy pattern when multiple threads run concurrently.
if (!map.containsKey(key)) {
    map.put(key, value);
    markAsCreator();
}
```

A valid interleaving:

| Step | Worker A | Worker B |
| --- | --- | --- |
| 1 | containsKey returns false | |
| 2 | | containsKey returns false |
| 3 | puts A's value | |
| 4 | | puts B's value |
| 5 | Records itself as creator | |
| 6 | | Also records itself as creator |

The map still has exactly one mapping at that key. The structure is not corrupted. Yet both workers believe they just created it anew, and one side's value may have overwritten the other's.

This is a **check-then-act** bug. It cannot be fixed simply by swapping an ordinary map for a concurrent map while keeping the same sequence.

### 2.2. Combining the intent with putIfAbsent

```java
// Illustrative snippet with ConcurrentSkipListMap forbidding null values.
String previous = map.putIfAbsent(key, value);
if (previous == null) {
    markAsCreator();
}
```

`putIfAbsent` checks presence and sets the value as a combined atomic operation. Since ConcurrentSkipListMap does not hold null values, a null previous distinguishes the case where this call just installed the mapping.

The contracts of combined operations are described in [ConcurrentMap API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentMap.html).

Note: the expression creating value may already be evaluated before calling putIfAbsent. Two threads may construct two temporary objects even though only one value is stored. If constructing value has external side effects, do not confuse "one mapping was installed" with "the preparation step ran only once".

## 3. Read-then-write bugs causing lost updates

A counter is currently 0. Two workers increment it concurrently:

```java
// Illustrative buggy pattern.
int previous = counts.get("x");
counts.put("x", previous + 1);
```

Execution schedule:

```text
A reads 0
B reads 0
A writes 1
B writes 1
Final result: 1, even though there were two increments.
```

Each get and put executes safely on the concurrent map. The calculation "new value based on the current old value" was not protected as a unit.

A correct expression for the example:

```java
// Illustrative snippet.
counts.merge("x", 1, Integer::sum);
```

When the key is absent, it sets 1; when present, it uses the map's update mechanism to combine the current value with 1. With two valid increments on the example data, the result is 2.

Arithmetic still has its own contract. Integer can overflow if the counter exceeds int range; atomicity does not turn int into an unbounded integer or catch every business error.

### 3.1. The remapping function may be retried

Do not infer that the function passed to `compute`, `computeIfAbsent`, `computeIfPresent`, or `merge` on ConcurrentSkipListMap runs only once. The class does not guarantee that applying the compute function occurs once atomically.

Therefore, the function should compute the new value from inputs and contain no external side effects requiring exactly-once execution. For instance, using an addition function is appropriate; sending notifications or charging fees right inside the compute function is a different problem from updating a mapping.

You must distinguish **an update accepted into the map** from **how many times the function is called to compute an update candidate**. Detailed contracts belong to each method in [ConcurrentSkipListMap API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html).

## 4. Conditional operations on a single key

| Intent | Typically suitable API | Combined condition |
| --- | --- | --- |
| Create if absent | putIfAbsent(k, v) | Presence + put |
| Replace when key still exists | replace(k, next) | Presence + replace |
| Replace when value still equals expected | replace(k, expected, next) | Value comparison + replace |
| Remove when value still equals expected | remove(k, expected) | Value comparison + remove |
| Combine current value with new input | merge(k, v, function) | Compute/update per contract |
| Retrieve and remove one ordered end | pollFirstEntry/pollLastEntry | Pick an end + get/remove |

### 4.1. Do not mistakenly delete a newer value using a stale observation

Suppose a reader obtains entry `10=old`. Then a writer updates the mapping to `10=new`.

If the reader calls `remove(10)`, it may delete the new mapping. If the intent is "remove only if it is still the value I saw", use:

```java
// Illustrative snippet.
boolean removed = map.remove(saved.getKey(), saved.getValue());
```

With state `10=new`, expected is old, so the operation returns false and preserves new.

The condition uses value equality, not requiring the same object identity. It also does not record history: if the value changed and then returned to a value equal to expected, the current check can still succeed. When business logic needs to detect every change, a version or another protocol is needed.

### 4.2. Condition at a key does not mean condition over global ordering

Suppose a reader calls `floorEntry(12)` and receives key 10. Then another thread inserts key 11. At that point, key 10 may still hold the same old value, yet it is no longer the floor of 12.

A replace/remove with expectedValue at key 10 does not re-check whether key 10 is still the floor candidate. These are two different conditions:

```text
Does the mapping at key 10 still have the old value?
Is key 10 still the right candidate under the entire current ordering?
```

If you must select and update according to such an ordering invariant, you must design a coordination boundary covering the selection condition as well.

### 4.3. Set also has a return value to use directly

With ConcurrentSkipListSet, avoid `contains(x)` then `add(x)` just to tell who added a new item. Use the boolean from add directly:

```java
// Illustrative snippet.
if (set.add(id)) {
    // This call added id.
}
```

This does not turn an external side effect inside the if body into part of the add operation. If that effect fails, the added element does not automatically roll back to the prior state. The set's contract is stated in [ConcurrentSkipListSet API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListSet.html).

## 5. Multi-key invariants require different mechanisms

### 5.1. Capacity limits are conditions over the entire dataset

Requirement: the map must have at most one reservation.

```java
// Illustrative buggy pattern when multiple threads reserve different keys.
if (reservations.size() < 1) {
    reservations.put(id, "reserved");
}
```

Two threads can both see size equal to 0, then add two different keys. The final map has size 2.

Even an exact size at read time does not close the gap between checking and adding. `putIfAbsent` per id is also not enough: two different ids can both be reserved successfully, while the invariant is a total limit.

### 5.2. Coordinating the entire condition and update

In a small example, use a shared application lock:

```java
// Illustrative snippet: every party modifying reservations must obey this gate.
synchronized (gate) {
    if (reservations.size() < 1) {
        reservations.put(id, "reserved");
    }
}
```

The scope needing protection is both the check and the write. Wrapping only the put still leaves the race because two threads could have checked beforehand.

Every update path related to the invariant must participate in the same protocol. ConcurrentSkipListMap does not automatically obey an application-created gate; a writer bypassing the gate can still break the limit.

If a reader needs to observe multiple keys as a consistent state, that reader must also participate in an appropriate coordination scheme. Locking only writers does not automatically make external read sequences into snapshots.

For other problems, you may choose a single data-owning thread, a resource coordinator, or an immutable state model published by version. You do not have to use the same strategy everywhere, but you must explicitly identify which component protects the invariant.

### 5.3. Be careful with locks and waiting

Do not hold gate and wait on a barrier that the other thread must acquire gate to reach; doing so can cause deadlock.

In the program below, the two threads wait for each other **before entering synchronized**, and then sequentially check and reserve inside the protected region. The barrier serves only the scheduling experiment, not the business capacity requirement.

## 6. Complete program creating controlled races

The program uses two workers and `CyclicBarrier(2)` to force both to read/check before executing the write step in the buggy patterns. That way, lost-update and capacity-overflow bugs do not depend on whether a test run happens to "get lucky" with interleaving.

The correct patterns use combined APIs or a shared lock. Main prints only after `Future.get()` completes for both relevant tasks.

Save as **AtomicStepsDemo.java**:

```java
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicStepsDemo {
    @FunctionalInterface
    interface Worker {
        void run(int id) throws Exception;
    }

    static void runTwo(ExecutorService pool, Worker worker) throws Exception {
        Future<Void> first = pool.submit(() -> {
            worker.run(1);
            return null;
        });
        Future<Void> second = pool.submit(() -> {
            worker.run(2);
            return null;
        });
        first.get();
        second.get();
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            var badCreate = new ConcurrentSkipListMap<Integer, String>();
            var badOwners = new AtomicInteger();
            var bothChecked = new CyclicBarrier(2);
            runTwo(pool, id -> {
                boolean missing = !badCreate.containsKey(7);
                bothChecked.await();
                if (missing) {
                    badCreate.put(7, "worker-" + id);
                    badOwners.incrementAndGet();
                }
            });
            System.out.println("Check-then-put owners/size: " +
                    badOwners.get() + "/" + badCreate.size());

            var goodCreate = new ConcurrentSkipListMap<Integer, String>();
            var goodOwners = new AtomicInteger();
            var startCreate = new CyclicBarrier(2);
            runTwo(pool, id -> {
                startCreate.await();
                if (goodCreate.putIfAbsent(7, "worker-" + id) == null) {
                    goodOwners.incrementAndGet();
                }
            });
            System.out.println("PutIfAbsent owners/size: " +
                    goodOwners.get() + "/" + goodCreate.size());

            var badCount = new ConcurrentSkipListMap<String, Integer>();
            badCount.put("x", 0);
            var bothRead = new CyclicBarrier(2);
            runTwo(pool, id -> {
                int previous = badCount.get("x");
                bothRead.await();
                badCount.put("x", previous + 1);
            });
            System.out.println("Get-then-put count: " + badCount.get("x"));

            var goodCount = new ConcurrentSkipListMap<String, Integer>();
            goodCount.put("x", 0);
            var startIncrement = new CyclicBarrier(2);
            runTwo(pool, id -> {
                startIncrement.await();
                goodCount.merge("x", 1, Integer::sum);
            });
            System.out.println("Merge count: " + goodCount.get("x"));

            var badCapacity = new ConcurrentSkipListMap<Integer, String>();
            var bothHaveRoom = new CyclicBarrier(2);
            runTwo(pool, id -> {
                boolean hasRoom = badCapacity.size() < 1;
                bothHaveRoom.await();
                if (hasRoom) badCapacity.put(id, "reserved");
            });
            System.out.println("Uncoordinated capacity: " + badCapacity.size());

            var goodCapacity = new ConcurrentSkipListMap<Integer, String>();
            Object gate = new Object();
            var startReserve = new CyclicBarrier(2);
            runTwo(pool, id -> {
                startReserve.await();
                synchronized (gate) {
                    if (goodCapacity.size() < 1) {
                        goodCapacity.put(id, "reserved");
                    }
                }
            });
            System.out.println("Coordinated capacity: " + goodCapacity.size());

            var versions = new ConcurrentSkipListMap<Integer, String>();
            versions.put(10, "old");
            var saved = versions.floorEntry(12);
            versions.put(10, "new");
            System.out.println("Remove stale value: " +
                    versions.remove(saved.getKey(), saved.getValue()));
            System.out.println("Current value: " + versions.get(10));
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 AtomicStepsDemo.java
java AtomicStepsDemo
```

Expected output:

```text
Check-then-put owners/size: 2/1
PutIfAbsent owners/size: 1/1
Get-then-put count: 1
Merge count: 2
Uncoordinated capacity: 2
Coordinated capacity: 1
Remove stale value: false
Current value: new
```

### 6.1. Reading results by intent

- `2/1`: the map holds only one mapping, yet both workers ran the branch claiming new creation.
- `1/1`: putIfAbsent's return value lets exactly one worker claim the successful install.
- `1` vs `2`: get then put loses an increment; merge preserves both increments.
- Capacity 2 vs 1: protecting a single key does not replace protecting a total condition.
- Remove false and value new: conditional removal does not delete a value that was already replaced.

The program does not print which worker won because that identity is not guaranteed by the schedule. It prints only the logical outcomes controlled by each experiment.

AtomicInteger in the experiment counts how many workers entered a branch; the counter variable itself does not cause or fix the check-then-put bug.

## 7. A single call is not necessarily a whole transaction

Bulk operations may consist of multiple internal updates. For example, `putAll` into a map being read may be observed partially. `clear` is not a promise to freeze every reader and replace the whole state in one step.

Similarly:

- Skip list iterators are weakly consistent, not an atomic read of the entire map.
- Range views remain linked to the original data.
- A navigation entry is a snapshot of a mapping, not a lock on the mapping.
- `equals`, `toArray`, or an aggregation pass is not by default a consistent snapshot of changing data.

Do not count the number of method-call dots to deduce atomic scope. Read the method contract and identify the invariant the application requires.

## 8. Concurrent structures do not protect every mutable value

Suppose a value is an object with two fields that must change together. Placing that object into a concurrent map does not automatically make the sequence of modifying both fields atomic.

Common options:

- Create a new immutable value and replace the mapping with an appropriate operation.
- Synchronize usage of the value using a dedicated mechanism.
- Use a value type that has the required concurrency contract.
- Transfer update ownership to a single thread.

Locks used for the map must also be coordinated with where values are modified if an invariant spans both. Having an outer concurrent structure does not eliminate shared-object relationships inside.

Memory visibility also differs from atomicity: a thread seeing published data does not prevent another thread from interleaving between two business steps.

## 9. How to analyze before writing code

For each requirement, answer in order:

1. **What is the invariant?** E.g., "create only once", "every increment must count", "total must not exceed limit".
2. **Does it span one key or multiple keys?** Does the condition depend on ordering or a value outside the map?
3. **Is there a combined API matching the intent?** Use the result of putIfAbsent/add/replace/remove instead of check-then-act.
4. **Can a compute function be retried?** Keep compute functions free of side effects requiring exactly-once execution.
5. **If no API fits, who coordinates the whole sequence?** Identify a shared lock, owner, or versioning model.
6. **How will the result be verified?** Use controlled schedules and invariant checks, rather than just running many times and hoping.

Do not mechanically hold an overall lock around every get/put. An extra lock only makes sense when it protects an invariant larger than the operation scope already provided by the structure, and every relevant party obeys it.

## 10. Common mistakes and exercises

| Mistake | Fix |
| --- | --- |
| Map is concurrent so contains then put is enough | Use putIfAbsent |
| Get/put are both safe so incrementing is also safe | Use a combined update matching the intent |
| PutIfAbsent enforces a total limit across multiple keys | Protect the total condition with a separate protocol |
| Replace expected checks the change history too | It checks only the current condition; use version if history is needed |
| Removing by key after reading an old entry | Use remove with expected when newer values must be preserved |
| Compute/merge runs the function exactly once | Understand retry potential and separate external side effects |
| One bulk method equals a transaction | Read the specific atomicity contract |
| Locking only one side is enough | All relevant paths must participate |
| Using a barrier inside an exclusive lock region | Can cause deadlock when the other party cannot enter |

Exercises:

1. Keep the two workers in the buggy create-new pattern, explain why the map size is still 1 even though badOwners is 2.
2. Use three workers and a three-party barrier for get then put. If all workers read 0 before writing, the final result can still be 1; switching to merge must give 3.
3. Test replace with matching and mismatching expected values. Confirm the boolean reflects the condition at the key, not whether the key is still the floor of a bound.
4. With a limit of two slots and three workers, design a schedule causing all three to see room available. State the scope that must be protected so the result never exceeds 2.
5. Intentionally let one writer bypass gate in a separate test copy and explain why locking the remaining writers is not enough to protect the invariant.
6. Let the value be an immutable record containing two fields that must change together. Propose how to construct and replace the new value, and specify the expected condition or version to check.

A concurrent structure provides operations with specific contracts. The correctness of a business sequence depends on whether those atomic boundaries match the condition the application needs to protect.
