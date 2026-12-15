# Range queries during concurrent updates

## 1. A more important question than "will iterating fail?"

Suppose multiple threads store records by key while another thread reads keys in the range `[20,50)`.

There are two very different requirements:

- Displaying near-current data, accepting that records are observed at different points in time during traversal.
- Computing a result based on the entire range at a single consistent state.

`ConcurrentSkipListMap` supports concurrent operations on an ordered map. However, safety during concurrent access does not automatically turn a multi-record read pass into an atomic snapshot of the entire range.

Before writing the query, determine: **what is the key range -> what can threads modify -> what consistency level does the result need -> what verification fits that contract**. This lesson uses current APIs, with Java 17 or later examples.

## 2. Range views remain attached to the original map

Illustrative example inside a method:

```java
ConcurrentNavigableMap<Integer, String> map =
        new ConcurrentSkipListMap<>();
ConcurrentNavigableMap<Integer, String> range =
        map.subMap(20, true, 50, false);
```

Both types need to be imported from `java.util.concurrent`. `range` is a view accepting keys `20 <= k < 50`, under natural ordering.

When the original map changes:

- Adding key 25 may make that key appear in range.
- Replacing the value at key 40 changes the current mapping of that key.
- Removing key 30 removes that mapping from the underlying data.
- Key 50 is always excluded from range because the upper-bound inclusive flag is false.

The result of `subMap` on `ConcurrentNavigableMap` continues to carry the concurrent navigable map contract. It is not a separate map copied at call time. See [ConcurrentNavigableMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentNavigableMap.html).

Range bounds and data state are two separate matters: the bounds remain `[20,50)`, while the set of mappings inside can change throughout the time the view is used.

## 3. What does a weakly consistent iterator mean in this problem?

The iterator of `ConcurrentSkipListMap` and its views is **weakly consistent**. You can traverse while other threads update; you must not assume the whole result corresponds to a single point in time.

A single read pass may combine:

- An Entry retrieved before its value was updated.
- A mapping seen at a later step.
- Some of the changes occurring while the traversal exists.

Do not assign a single specific result list to all interleavings. Nor should you use "no ConcurrentModificationException" as proof that a complete snapshot was read.

The [ConcurrentSkipListMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html) documentation specifies that iterators are weakly consistent, Entries are snapshots of individual mappings when created, and bulk operations are not guaranteed to be atomic.

With stable keys and comparators, traversal order and view bounds must still be respected. Requiring a whole-range snapshot is an additional guarantee, not synonymous with those properties.

## 4. An interleaving schedule to think through before running

Start with:

```text
map   = {10=A, 20=B, 30=C, 40=D, 50=E}
range = [20,50)
```

Operation schedule of the example:

```text
Reader thread              Writer thread
-------------              -------------
Create iterator
Read first Entry: 20=B
                           Change 20 to B2
                           Add 25=X
                           Remove 30
                           Change 40 to D2
                           Change 50 to E2
Read remaining entries
Re-read range after update
```

The first Entry received is still `20=B`, whereas the current mapping in the map is `20=B2`. This alone is reason enough not to call the observed list "all of the latest data".

For the remaining elements, do not hardcode an expected answer saying the iterator must necessarily see the exact final set. A reasonable check is verifying bounds/ordering under the structure used and checking the final state after waiting for the writer to finish.

## 5. Java program with controlled interleaving

The example uses `CountDownLatch` to open the gate for the writer thread and `FutureTask.get()` to wait for task completion while propagating any task error to the main thread.

Do not use sleep durations to guess that a thread "must have finished". `CountDownLatch` is a synchronization mechanism with a defined gate point; the documentation describes the memory visibility effects of `countDown/await`: [CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html).

Save file `ConcurrentRangeDemo.java`:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.FutureTask;

public class ConcurrentRangeDemo {
    public static void main(String[] args) throws Exception {
        ConcurrentNavigableMap<Integer, String> map =
                new ConcurrentSkipListMap<>();
        map.put(10, "A");
        map.put(20, "B");
        map.put(30, "C");
        map.put(40, "D");
        map.put(50, "E");

        ConcurrentNavigableMap<Integer, String> range =
                map.subMap(20, true, 50, false);
        Iterator<Map.Entry<Integer, String>> iterator =
                range.entrySet().iterator();
        List<Map.Entry<Integer, String>> observed = new ArrayList<>();
        observed.add(iterator.next());

        CountDownLatch startUpdate = new CountDownLatch(1);
        FutureTask<Void> update = new FutureTask<>(() -> {
            startUpdate.await();
            map.put(20, "B2");
            map.put(25, "X");
            map.remove(30);
            map.put(40, "D2");
            map.put(50, "E2");
            return null;
        });

        Thread writer = new Thread(update, "range-updater");
        writer.start();
        startUpdate.countDown();
        update.get();

        while (iterator.hasNext()) {
            observed.add(iterator.next());
        }
        writer.join();

        boolean withinBounds = true;
        boolean ordered = true;
        Integer previous = null;
        for (Map.Entry<Integer, String> entry : observed) {
            int key = entry.getKey();
            withinBounds &= key >= 20 && key < 50;
            if (previous != null && previous >= key) {
                ordered = false;
            }
            previous = key;
        }

        if (!withinBounds || !ordered) {
            throw new AssertionError("Invalid range traversal");
        }

        NavigableMap<Integer, String> stableCopy =
                new TreeMap<>(range);

        System.out.println("first.observed=" + observed.get(0));
        System.out.println("within.bounds=" + withinBounds);
        System.out.println("ordered=" + ordered);
        System.out.println("final.range=" + range);
        System.out.println("stable.copy=" + stableCopy);
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac --release 17 ConcurrentRangeDemo.java
java ConcurrentRangeDemo
```

Stdout lines whose results are determined by the synchronization schedule in the example:

```text
first.observed=20=B
within.bounds=true
ordered=true
final.range={20=B2, 25=X, 40=D2}
stable.copy={20=B2, 25=X, 40=D2}
```

The program does not hardcode the entire `observed` list as expected output. You can add a print call for that list to observe the behavior of your JDK, but do not elevate an observed result into a promise for every run or version.

Points to cross-check:

1. No writer runs before reading the first Entry, so `first.observed` is deterministically `20=B`.
2. The update task runs while the iterator has been created but has not finished traversing.
3. After `update.get()`, the task has completed; no other writer exists in the program.
4. Values in `final.range` are therefore deterministic; key 50 is outside the range.
5. The copy is created after the writer stops, so it is taken from a source that is no longer changing in this example.

## 6. Copying the structure does not necessarily produce an atomic snapshot

The following snippet creates a separate map:

```java
NavigableMap<Integer, String> copy = new TreeMap<>(range);
```

However, if the source is still being modified, the constructor's process of reading the source may observe mappings at different steps. Once created, `copy` does not change along with the source structure; that does not prove its contents match an exact prior atomic state.

We need to distinguish:

| Property | Obtained solely by copying? |
| --- | --- |
| Resulting map has its own structure | Yes |
| Modifying source structure after copying does not automatically modify the result | Yes |
| Entire result comes from a single point in time while source is updating | Not automatically guaranteed |
| Value objects are deep-copied | No |

In the program, the source has no more writers before copying, so the issue is controlled by the synchronization schedule. In a real application, you must identify which mechanism protects that condition.

Wrapping the result in an unmodifiable wrapper also only restricts edits through the wrapper; it does not retroactively add point-in-time consistency to the preceding data collection.

## 7. Choosing consistency level according to the task

### When near-current observation is sufficient

For example, monitoring dashboards or operational screens may accept content read over a short time window. Views and iterators can be used directly, provided the product does not present the result as an absolute snapshot.

If summing from collected Entries, that sum is consistent with the collected list itself. It is not necessarily the map's sum at a single definite point in time.

### When a consistent state of the entire range is required

Appropriate additional mechanisms must be present, such as:

- An application-level lock obeyed by all writers and the copy-taking step.
- Pausing writers at a checkpoint and then collecting data.
- Publishing immutable data versions and having a read pass hold onto a single version.

Do not wrap only the reader thread in `synchronized(map)` and assume internal operations of `ConcurrentSkipListMap` will automatically use that same lock. An application-level protection mechanism only works when all relevant update paths follow it.

If business logic needs atomic updates across multiple keys, that requirement must also be solved separately. Multiple consecutive `put/remove` calls do not automatically become a transaction.

## 8. Multi-step queries and pagination are also affected

A sequence such as `range.size()` followed by traversing to compute a sum is not an atomic read. The size and the traversed data may belong to different states.

Similarly, `containsKey(k)` then `get(k)` may encounter the key being removed between the two calls. Whenever possible, use a single appropriate read result instead of checking and assuming state has not changed; this still does not turn multiple keys into a shared snapshot.

For pagination by the last-read key:

- New records added before the cursor may not appear on later pages.
- Deleted records may no longer exist when the next page is fetched.
- Pages may reflect multiple points in time.

If a consistent read session across multiple pages is needed, the query must be tied to a suitable versioning or snapshot mechanism. Stable key ordering alone is not enough to guarantee the whole session read every record exactly once at the same state.

## 9. Testing what aligns with the contract

A concurrency test should check:

- Keys read do not exceed bounds and selected flags.
- Read order matches the comparator.
- Errors from the updater thread are propagated to the test.
- Final result after the completion wait point matches known updates.
- Additional application guarantees, if any, are tested independently.

Avoid tests requiring a live iterator to return the exact entire final set. That imposes a stronger guarantee than the weakly consistent contract.

Use latches, futures, or synchronization mechanisms with clear milestones instead of sleeping for some milliseconds and guessing the execution schedule. Consistency and synchronization rules for this class family are described in [java.util.concurrent](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html).

One successful run only illustrates the controlled schedule. It does not prove all possible interleavings have been tested.

## 10. Self-check

1. Why can a `subMap` created before a writer runs still see mappings added afterward?
2. Does the absence of ConcurrentModificationException mean having a whole-range snapshot?
3. Why is `new TreeMap<>(range)` while writers are still active not enough to guarantee an atomic state?
4. In the example, what condition makes `final.range` have a deterministic result?
5. If a consistent multi-page data export is needed, what must be solved besides the key cursor?

Guidance: (1) it is a view backed by the original data; (2) no; (3) reading from the source happens over multiple steps; (4) waiting for the update task to complete and having no other writers; (5) a mechanism to hold the same version or snapshot per business requirements.

Concurrent range queries must distinguish three guarantees: right bounds, right order, and consistency at a single point in time. Choose the reading mechanism according to the exact guarantee the task actually needs.
