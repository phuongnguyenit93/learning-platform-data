# Weakly consistent iterators while data is changing

## 1. The problem: traversing without stopping all writers

A service may simultaneously update an index and traverse it to display status. If you use a non-concurrent structure and modify it arbitrarily while iterating, the program can behave incorrectly or fail with a modification-detection error.

`ConcurrentSkipListMap` and `ConcurrentSkipListSet` allow concurrent access, where iterators follow a **weakly consistent** policy.

Practical meaning: an iterator can still make progress while the structure changes, but a traversal is not by default a snapshot of all data at a single point in time.

It is necessary to distinguish:

- **Structural safety:** concurrent add/remove/read does not corrupt the structure under the class contract.
- **Traversal order:** the skip list remains ordered based on the comparator.
- **Consistency of the overall result:** observed elements may reflect different points in time.

The first and second properties do not automatically create the third. This lesson uses current APIs and Java 17 or later examples.

## 2. The contract to remember

A weakly consistent iterator allows traversal to proceed concurrently with other operations. It does not throw `ConcurrentModificationException` merely because the structure is concurrently modified. Changes occurring after iterator creation may be reflected, but there is no guarantee that every change must appear in the same traversal pass.

This is the policy described in [java.util.concurrent](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html), and published for both [ConcurrentSkipListMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html) and [ConcurrentSkipListSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListSet.html).

### 2.1. Weakly consistent does not mean unboundedly random

The iterator must not arbitrarily invent elements that never existed or violate the ordering contract. However, the caller must not simultaneously demand that it behave like:

- A frozen copy at the moment the iterator was created.
- A stream emitting every add/remove event over time.
- An atomic read of the entire structure.

Without concurrent writes and when data is unchanging, the iterator traverses normally. The word "weakly" describes how it coordinates with concurrent changes, not that a stable set returns arbitrary data.

### 2.2. Comparing three expectation models

| Policy | When underlying data changes | What must not be inferred |
| --- | --- | --- |
| Fail-fast of an ordinary structure | May detect and throw concurrent modification error on a best-effort basis | Not a locking mechanism or proof of a safe program |
| Snapshot iterator of a structure with a snapshot contract | Traverses data determined under the snapshot contract | Does not mean deep copying every object |
| Weakly consistent iterator of a concurrent skip list | Allows continued traversal, may reflect partial changes | Not a full snapshot at a single point in time |

Do not call the third type "fail-safe" and attribute all snapshot properties to it. The accurate term to use here is weakly consistent.

## 3. A change schedule and what can be observed

Suppose a set initially has `[0, 10, 20]` and the reader begins traversing. After the reader has taken 0, the writer performs:

```text
remove(10)
add(5)
add(15)
```

When the writer finishes, the current set is `[0, 5, 15, 20]`. However, the previously created iterator has no obligation to turn its result list into this exact new version.

Nor should you pin the old iterator's result to `[0, 10, 20]` just because that was the initial data. Changes after creation are part of the observation policy.

An appropriate way to verify in this experiment:

- The iterator completes without fail-fast errors caused by supported updates.
- Elements are returned in the ascending order in use.
- Observed keys belong to valid data of the experiment.
- After waiting for the writer to finish and with no writers remaining, a **new iterator** sees the stable final data.

You should not assert "must definitely see 5" or "must definitely not see 10" on the old iterator if that is not guaranteed by a specific contract. One JDK producing the same result across many runs does not turn that observed detail into a contract you can rely on.

## 4. Program with time coordination, not relying on sleep

The example uses two `CountDownLatch` instances:

1. Reader creates the iterator and retrieves the first element.
2. Reader signals `firstRead`.
3. Writer waits for that signal, then removes/adds data.
4. Writer signals `changed`.
5. Reader continues the previously created iterator.

This guarantees changes happen **during the lifetime of the traversal**. No need to guess how long to `Thread.sleep` for the two threads to run as intended.

The program does not print the exact list returned by the old iterator, because that detail is not a result to pin down. It prints the verified properties and the final state after waiting for the tasks.

Save as **WeakIteratorDemo.java**:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.ConcurrentSkipListSet;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class WeakIteratorDemo {
    public static void main(String[] args) throws Exception {
        ConcurrentSkipListSet<Integer> values =
                new ConcurrentSkipListSet<>(List.of(0, 10, 20));
        CountDownLatch firstRead = new CountDownLatch(1);
        CountDownLatch changed = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        List<Integer> observed;
        try {
            Future<List<Integer>> reader = pool.submit(() -> {
                List<Integer> result = new ArrayList<>();
                Iterator<Integer> iterator = values.iterator();
                result.add(iterator.next());
                firstRead.countDown();
                changed.await();
                while (iterator.hasNext()) {
                    result.add(iterator.next());
                }
                return result;
            });
            Future<Void> writer = pool.submit(() -> {
                firstRead.await();
                try {
                    values.remove(10);
                    values.add(5);
                    values.add(15);
                } finally {
                    changed.countDown();
                }
                return null;
            });
            writer.get();
            observed = reader.get();
        } finally {
            pool.shutdownNow();
        }

        boolean ascending = true;
        for (int i = 1; i < observed.size(); i++) {
            ascending &= observed.get(i - 1) < observed.get(i);
        }
        Set<Integer> allowed = Set.of(0, 5, 10, 15, 20);
        boolean validKeys = observed.stream().allMatch(allowed::contains);
        if (!ascending || !validKeys) throw new AssertionError(observed);
        System.out.println("Traversal completed: true");
        System.out.println("Ascending order: " + ascending);
        System.out.println("Only valid keys: " + validKeys);
        System.out.println("Final set after join: " + values);
        System.out.println("Fresh traversal: " + new ArrayList<>(values));

        Iterator<Integer> removable = values.iterator();
        while (removable.hasNext()) {
            if (removable.next() == 15) removable.remove();
        }
        System.out.println("After iterator.remove: " + values);

        ConcurrentSkipListMap<Integer, String> map =
                new ConcurrentSkipListMap<>();
        map.put(1, "old");
        Map.Entry<Integer, String> entry =
                map.entrySet().iterator().next();
        map.put(1, "new");
        System.out.println("Saved entry value: " + entry.getValue());
        System.out.println("Current map value: " + map.get(1));
        try {
            entry.setValue("attempt");
        } catch (UnsupportedOperationException ex) {
            System.out.println("Entry setValue rejected");
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 WeakIteratorDemo.java
java WeakIteratorDemo
```

Expected output:

```text
Traversal completed: true
Ascending order: true
Only valid keys: true
Final set after join: [0, 5, 15, 20]
Fresh traversal: [0, 5, 15, 20]
After iterator.remove: [0, 5, 20]
Saved entry value: old
Current map value: new
Entry setValue rejected
```

### 4.1. Where do the guarantees come from?

`CountDownLatch` creates an ordering relationship between the steps of the two tasks. `Future.get()` ensures main checks data only after the corresponding task has completed and published its result.

These tools make the experiment easy to verify; they do not change the iterator contract into a snapshot. We still do not assert a fixed membership set for the old iterator.

The observed list is written only by reader before returning. Main reads it after Future.get, so no two threads concurrently mutate that ArrayList.

### 4.2. Why does the final state have a fixed result?

When `Final set after join` is printed, both reader and writer have finished. No writers remain. The writer operations were deterministic: remove 10, add 5 and 15.

`Fresh traversal` creates a new read pass after that point, so it must see `[0, 5, 15, 20]` in the experiment. This is a check of stabilized data after coordination, not proof that the old iterator saw the same snapshot.

## 5. The map also has two different snapshot levels

### 5.1. An individual Entry is a snapshot, while the overall iterator remains weakly consistent

ConcurrentSkipListMap returns `Map.Entry` instances that are snapshots of the mapping at the time they were created. These entries do not support `setValue`, including entries obtained from the entrySet iterator.

In the example:

```text
Entry received: 1=old
Map updated to: 1=new

entry.getValue() -> old
map.get(1)       -> new
```

That a single entry is a snapshot does not mean every entry in a traversal pass was captured at the same time. You can think of them as individual observations of mappings as the reader advances.

Therefore, you must not aggregate a traversal pass and claim "this is the entire map state at exact time t" without a dedicated mechanism guaranteeing that.

### 5.2. To modify a value, use the map API

Do not apply TreeMap iterator's `entry.setValue(...)` pattern to ConcurrentSkipListMap. Choose `put`, `replace`, `merge`, or an operation suited to the update condition.

If you want to remove only when the key still maps to the observed value, consider `remove(key, expectedValue)`. This condition checks the value at the key; it does not automatically guarantee the key is still the smallest, largest, or floor candidate for a bound.

The value snapshot is still a shallow copy. If V is an ArrayList being modified by multiple threads, the concurrent map does not automatically make all operations on that ArrayList safe.

## 6. Being traversable does not mean owning work

Suppose two workers traverse a work map simultaneously. Both can observe the same key and start processing it. Iterators do not partition elements among workers.

If you want one worker to claim a task, you need a claim operation with clear semantics, for example:

- Poll one end when the model allows taking/removing in order.
- Conditionally remove the observed mapping, processing only when the removal succeeds.
- Transition task state according to a dedicated protocol.

Even when claiming work without duplicates in the in-memory structure, you must still consider processing failures, re-queuing work, or process restarts if business logic requires them. An iterator pass provides no completion-acknowledgment mechanism.

Nor should you use an iterator as a continuous change-monitoring feed. An iterator can finish before a producer adds new data; it does not wait and does not emit events for subsequent updates.

## 7. Iterator.remove and changes from other sources

Iterators of both classes support the remove operation according to their contracts. In the program, removing 15 runs after all tasks have stopped, isolating the lifecycle of remove:

```java
// Illustrative snippet with ConcurrentSkipListSet<Integer> values.
Iterator<Integer> iterator = values.iterator();
while (iterator.hasNext()) {
    if (iterator.next() == 15) {
        iterator.remove();
    }
}
```

`remove` deletes the element most recently returned by next. Do not call it before next or twice in a row for the same next result.

Unlike TreeSet's fail-fast iterator, a concurrent skip list's iterator allows concurrent modifications supported by the class without stopping over a structural modification counter. But that does not create a transaction for the steps:

```text
read element -> business check -> remove -> external processing
```

If the removal condition depends on a map value that was read, do not assume a single iterator.remove re-checks all those conditions. Choose a conditional operation on the map when needed, and handle success/failure results.

An iterator not being fail-fast also does not permit arbitrarily mutating key objects or changing the comparator while the data is in use. Stable ordering remains a requirement of the structure.

## 8. Operations that look like snapshots but are not enough

### 8.1. Copying while the source is still changing

Expressions like:

```java
// Illustrative snippet: source is being updated by another thread.
List<Integer> copy = new ArrayList<>(source);
```

produce an independent list **after copying completes**, but reading the source is not inherently an atomic operation at a single point in time.

The copy can be used stably afterward, but the business meaning of the copied element set still depends on how the source was observed. "Independent after copying" and "atomically captured at a single point in time" are two different properties.

### 8.2. size and traversal are not the same read

Do not require `size()` before a loop to equal the exact number of elements traversed if writers are still active. The two observations may occur on different data states.

Similarly, `equals`, `toArray`, `putAll`, `clear`, or a `forEach` pass must not be assumed atomic across the entire structure. A bulk update may be seen partially by a reader.

### 8.3. synchronized only on the reader does not coordinate writers

A block like:

```java
// Illustrative snippet about coordination requirement, not automatic internal map locking.
synchronized (gate) {
    // Copy or traverse data.
}
```

creates a coordinated region only if all related writers also obey the same gate or an equivalent protocol. ConcurrentSkipListMap does not automatically check an application-defined gate lock.

If writers are still free to update outside the gate, the reader is only locking an object that writers do not use; a snapshot is not guaranteed.

## 9. When business logic requires a consistent global state

Choose according to requirements instead of forcing the iterator to do something outside its contract:

| Need | Appropriate mindset |
| --- | --- |
| Displaying live active status | A weakly consistent traversal is often acceptable if the UI expresses it appropriately |
| Waiting for tasks to finish then checking results | Use a coordination point and traverse after relevant writers are gone |
| Report must be consistent at a single point in time | Design a snapshot under an appropriate synchronization/versioning protocol |
| Read-mostly data, updated by version | Can publish a new immutable structure per version |
| Each task must be claimed by one worker | Use a claim/remove/state-transition operation, not just an iterator |
| Tracking all changes in chronological order | Needs an event/change-log mechanism, not traversing the current set |

There is no one-size-fits-all choice. Stronger consistency carries costs in locking, copying, versioning, or coordination; choose the exact level business logic requires.

If the data contains mutable objects, you must also control the state of those objects themselves. Capturing the map structure does not automatically capture consistent snapshots of internal fields in shared values.

## 10. Testing according to the contract

A good concurrency test should state clearly the property it is verifying:

1. **Control timing milestones:** use latches/barriers so updates happen at the intended stage; do not rely on sleep to guess execution schedules.
2. **Wait and collect errors:** Future.get or equivalent mechanism to know tasks finished and receive exceptions from background threads.
3. **Check ordering:** results must follow the comparator within the designed test conditions.
4. **Do not pin unguaranteed details:** avoid requiring every newly added key to appear in an old iterator.
5. **Separate final verification:** once writers stop, reconcile final data against the updates performed.
6. **Do not generalize from a single run:** "always saw the new key on this machine" does not replace the API contract.

If you need to observe an execution schedule, you can log observed in a separate experiment and treat it as data from that run. Do not copy an observed result as guaranteed stdout for every JDK.

## 11. Common mistakes and practice

| Mistake | Fix |
| --- | --- |
| No ConcurrentModificationException means the result is a snapshot | Distinguish traversability from whole-structure atomicity |
| Iterator must see all changes made after creation | Rely only on weak consistency guarantees |
| Iterator distributes work across multiple consumers | Use an appropriate work-claiming operation |
| Calling entry.setValue on ConcurrentSkipListMap | Update via map API |
| Copying a list and calling it an atomic snapshot | Control the source-reading phase if needed |
| Using size beforehand to confirm the number of elements to be seen | Observations may belong to different points in time |
| Locking only the reader with a separate gate | All writers must participate in the same protocol |
| Mutable values are automatically protected by the map | Design concurrency separately for values |
| Using sleep to ensure order between two threads | Use coordination tools with clear happens-before relationships |

Exercises:

1. Run the program multiple times while only asserting the properties it checks, without requiring a fixed observed list.
2. In an experimental copy, print observed and explain why a specific output does not establish a new guarantee for the iterator.
3. Remove the writer and traverse a stable set. The result must match all existing data in comparator order.
4. Create an entry iterator of ConcurrentSkipListMap, change the value in the map, then compare the retained entry with a fresh read. Verify setValue is unsupported.
5. Design a report that must be consistent across two keys. Specify how both writers and readers coordinate; do not just add synchronized on the read side.
6. Explain why two workers both running for-each can process the same task, then propose a claim operation with a verifiable outcome.

Weakly consistent iterators allow readers to keep working while data changes. To use the result correctly, you must clarify whether you need a flexible observation pass, a global snapshot, or exclusive processing rights for an element; those three needs require different contracts.
