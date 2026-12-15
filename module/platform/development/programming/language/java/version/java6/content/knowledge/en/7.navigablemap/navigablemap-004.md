# firstEntry, lastEntry, and Poll Operations in NavigableMap

## 1. Peek at an Endpoint or Remove It from the Map?

Suppose a `NavigableMap<Integer, String>` holds jobs keyed by priority:

```text
10 -> urgent
20 -> index
30 -> archive
```

In this example, a smaller numeric key means higher priority. We have two distinct needs:

- **View** the highest-priority job while keeping it in the map.
- **Retrieve and remove** that job to process it.

`firstEntry()` and `lastEntry()` serve to view the two endpoints. `pollFirstEntry()` and `pollLastEntry()` retrieve the mapping at an endpoint and then remove it.

| Method | Selected mapping | Removes from map? | When map is empty |
| --- | --- | --- | --- |
| `firstEntry()` | First mapping in key order | No | `null` |
| `lastEntry()` | Last mapping in key order | No | `null` |
| `pollFirstEntry()` | First mapping in key order | Yes | `null` |
| `pollLastEntry()` | Last mapping in key order | Yes | `null` |

All four return `Map.Entry<K, V>`, containing both key and value. This is the current contract of [NavigableMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableMap.html).

The examples below run on Java 17 or later and use `TreeMap` as the concrete implementation.

## 2. "First" and "Last" Are Determined by Key Order

### 2.1. Not Insertion Order

With a `TreeMap` ordered by ascending numeric keys, inserting 30, 10, 20 in sequence still produces the order `[10, 20, 30]`.

```text
firstEntry() -> 10=urgent
lastEntry()  -> 30=archive
```

`firstEntry` does not mean "the earliest inserted mapping". `lastEntry` does not mean "the most recently updated mapping". The values `urgent`, `index`, and `archive` also do not participate in determining the endpoints.

If V holds the priority while K is merely an unrelated job ID, `firstEntry()` will select by ID. To use endpoint operations for priority-based processing, the key must represent the desired priority rule.

### 2.2. A Comparator Can Swap the Two Endpoints

A map using `Comparator.reverseOrder()` has descending numeric key order. Then the first mapping has the numerically largest key, while the last mapping has the numerically smallest key.

General rule: first is the least position **according to the map's comparator**, not necessarily by natural numeric value.

Do not mutate fields involved in comparison of a key currently inside a `TreeMap`. The tree does not automatically relocate keys after an object changes, so both searching and endpoint selection can lose valid meaning. Prefer immutable keys.

## 3. Viewing a Mapping: Data Remains in the Map

### 3.1. firstEntry and lastEntry Do Not Reduce Size

Calling them multiple times on an unchanged map continues to return the same endpoint mapping:

```text
Initial map: {10=urgent, 20=index, 30=archive}

firstEntry() -> 10=urgent
firstEntry() -> 10=urgent

Map still has 3 mappings.
```

This is suitable for displaying the next job, checking a condition before deciding, or reading the current key span.

However, if you write a loop calling `firstEntry()` without removing or modifying data, the loop can process the same mapping forever. The method does not store traversal position and does not automatically advance to the next element.

### 3.2. Difference from firstKey and lastKey When Empty

`firstKey()` and `lastKey()` return only the key, and on an empty map they throw `NoSuchElementException`.

`firstEntry()` and `lastEntry()` return null on an empty map. Therefore, when you need the data as well and want to handle the empty state with a conditional branch, the Entry form is often more convenient to express.

Do not write:

```java
// Illustrative snippet of a bug if jobs can be empty.
String value = jobs.firstEntry().getValue();
```

Hold the result and check it:

```java
// Illustrative snippet; jobs has type NavigableMap<Integer, String>.
Map.Entry<Integer, String> next = jobs.firstEntry();
if (next == null) {
    System.out.println("Khong con cong viec");
} else {
    System.out.println(next.getKey() + ": " + next.getValue());
}
```

### 3.3. Null Entry Differs from Null Value

`TreeMap` allows the value V to be null. Thus:

- `entry == null`: no mapping at the endpoint because the map is empty.
- `entry != null` but `entry.getValue() == null`: a mapping exists, its value just happens to be null.

Do not use `getValue() != null` as the sole condition to detect whether a mapping remains. Null keys are a separate policy of key ordering; this article does not use null keys, and `TreeMap` with natural ordering does not accept them.

## 4. Poll: Returning the Result and Removing the Mapping

### 4.1. State Transitions of the Map

With the initial map:

```text
{10=urgent, 20=index, 30=archive}
```

Calling:

```text
pollFirstEntry() -> 10=urgent
Map afterward    -> {20=index, 30=archive}

pollLastEntry()  -> 30=archive
Map afterward    -> {20=index}
```

Each non-null poll removes exactly one mapping at the corresponding end. If there is only one mapping, first and last point to that same mapping; polling from either end leaves the map empty.

The returned result still retains the key and value of the retrieved mapping, even though that mapping is no longer in the map.

### 4.2. Poll Does Not Wait for Data

When the map is empty, poll returns null; it does not wait for a producer to add a job. This is not a blocking queue's waiting take operation.

On an unmodifiable map or view, removal operations may be unsupported and throw `UnsupportedOperationException`. You must know the mutability of the concrete object, not just look at the `NavigableMap` interface type.

### 4.3. Processing Until Empty

In a single thread owning the map, you can drain from the smallest end one by one:

```java
// Illustrative snippet; jobs has type NavigableMap<Integer, String>.
Map.Entry<Integer, String> job;
while ((job = jobs.pollFirstEntry()) != null) {
    System.out.println(job.getKey() + ": " + job.getValue());
}
```

Loop invariant: each time the loop body runs, one mapping has been removed from the map; with finite data and no new additions, the number of mappings decreases toward 0.

This approach **consumes data**. If you only want to print a report or iterate without deleting, loop over `entrySet()`.

There is no need to add an `isEmpty()` check before each poll just to know whether a result exists. Checking the return value directly reflects the retrieval that was performed. However, that does not turn `TreeMap` into a thread-safe structure when multiple threads modify it concurrently.

### 4.4. Removing Before Processing Has Business Consequences

In the loop above, `job` has already been removed **before** the processing step inside completes. If the processing step throws an error, the job does not automatically return to the map.

Therefore, the example is suited for understanding in-memory state transitions; it does not by itself provide a durable queue, completion acknowledgment, or retry mechanism. If the requirement is never to lose a job when processing fails, you must design an in-progress state, a recovery strategy, or an appropriate storage/queue mechanism.

Likewise, poll returning a job does not mean an external side effect such as writing a file or calling a service will automatically succeed exactly once.

## 5. Returned Entries Are Snapshots, Not Update Handles

### 5.1. Replacing a Mapping Does Not Change an Old Entry

Suppose:

```text
saved = firstEntry() -> 10=urgent
put(10, "urgent-updated")
```

The held entry still represents `10=urgent`, while a new `firstEntry()` call returns `10=urgent-updated`.

Entries returned from the methods studied here represent the mapping at the time of the call. On `TreeMap`, they do not support `setValue`. To replace the current value, perform an appropriate map operation such as `put`, rather than calling `setValue` on the old entry. This characteristic is noted in the [TreeMap API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html).

Entries obtained via another API do not necessarily share the same contract; do not generalize that every `Map.Entry` in Java is unmodifiable.

### 5.2. A Shallow Snapshot Does Not Freeze the Value Object

If V is `String`, it is immutable, so the old-entry example is easy to see. If V is `StringBuilder`:

```text
Map holds: 1 -> a StringBuilder with content "a"
saved = firstEntry()
Mutate that same StringBuilder with append("b")
saved.getValue() observes "ab"
```

The entry does not allow replacing the value reference via `setValue`, but the reference it holds may still point to a mutable object.

Distinguish:

- `map.put(key, newValue)`: replaces the reference in the current mapping.
- Mutating the shared object V itself: all references pointing to it can observe the change.

To obtain an immutable snapshot of the data, V must be designed as immutable or the data must be copied deeply enough as needed.

## 6. Effects When Using a Reversed or Bounded View

### 6.1. descendingMap Swaps First and Last

Backing map:

```text
{1=one, 2=two, 3=three}
```

The `descendingMap()` view has order:

```text
{3=three, 2=two, 1=one}
```

Therefore:

| Operation on reversed view | Result | Effect on backing map |
| --- | --- | --- |
| `firstEntry()` | `3=three` | Does not modify |
| `lastEntry()` | `1=one` | Does not modify |
| `pollFirstEntry()` | Retrieves `3=three` | Removes the largest key of the backing map |
| `pollLastEntry()` | Retrieves `1=one` | Removes the smallest key of the backing map |

The reversed view is backed by the same data. It is not a separate copied map that you can freely consume while leaving the backing map untouched.

### 6.2. subMap Only Examines and Removes Within the Visible Range

With map `{1=one, 2=two, 3=three, 4=four}`, create:

```java
// Illustrative snippet.
NavigableMap<Integer, String> window =
        ranged.subMap(2, true, 4, false);
```

`window` contains `{2=two, 3=three}`. First is 2, last is 3. `window.pollLastEntry()` retrieves and removes key 3 from the backing map; keys 1 and 4 are not taken because they lie outside the window.

A view can be empty while the backing map is non-empty. Then `firstEntry`, `lastEntry`, and the poll methods on the view return null. Null must be interpreted relative to the **scope being operated on**, not necessarily the entire backing map.

## 7. Complete Program

Save as **NavigableMapEnds.java**. The program separately demonstrates peeking, polling, empty state, reversed view, window view, and shallow value snapshots.

```java
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;

public class NavigableMapEnds {
    public static void main(String[] args) {
        NavigableMap<Integer, String> jobs = new TreeMap<>();
        jobs.put(30, "archive");
        jobs.put(10, "urgent");
        jobs.put(20, "index");
        Map.Entry<Integer, String> saved = jobs.firstEntry();
        System.out.println("First: " + saved);
        System.out.println("Last: " + jobs.lastEntry());
        System.out.println("Size after peek: " + jobs.size());

        jobs.put(10, "urgent-updated");
        System.out.println("Saved entry: " + saved);
        System.out.println("Current first: " + jobs.firstEntry());
        try {
            saved.setValue("changed");
        } catch (UnsupportedOperationException ex) {
            System.out.println("Saved entry is not a write handle");
        }

        System.out.println("Poll first: " + jobs.pollFirstEntry());
        System.out.println("After poll first: " + jobs);
        System.out.println("Poll last: " + jobs.pollLastEntry());
        System.out.println("After poll last: " + jobs);

        Map.Entry<Integer, String> job;
        while ((job = jobs.pollFirstEntry()) != null) {
            System.out.println("Process: " + job);
        }
        System.out.println("Empty firstEntry: " + jobs.firstEntry());
        System.out.println("Empty lastEntry: " + jobs.lastEntry());
        System.out.println("Empty pollFirstEntry: " + jobs.pollFirstEntry());
        System.out.println("Empty pollLastEntry: " + jobs.pollLastEntry());
        try {
            jobs.firstKey();
        } catch (java.util.NoSuchElementException ex) {
            System.out.println("Empty firstKey throws");
        }

        NavigableMap<Integer, String> base = new TreeMap<>();
        base.put(1, "one");
        base.put(2, "two");
        base.put(3, "three");
        NavigableMap<Integer, String> reverse = base.descendingMap();
        System.out.println("Reverse first/last: " +
                reverse.firstEntry() + "/" + reverse.lastEntry());
        System.out.println("Reverse poll first: " + reverse.pollFirstEntry());
        System.out.println("Reverse poll last: " + reverse.pollLastEntry());
        System.out.println("Base after reverse polls: " + base);

        NavigableMap<Integer, String> ranged = new TreeMap<>();
        ranged.put(1, "one");
        ranged.put(2, "two");
        ranged.put(3, "three");
        ranged.put(4, "four");
        NavigableMap<Integer, String> window =
                ranged.subMap(2, true, 4, false);
        System.out.println("Window first/last: " +
                window.firstEntry() + "/" + window.lastEntry());
        System.out.println("Window poll last: " + window.pollLastEntry());
        System.out.println("Base after window poll: " + ranged);

        NavigableMap<Integer, StringBuilder> mutableValues = new TreeMap<>();
        mutableValues.put(1, new StringBuilder("a"));
        Map.Entry<Integer, StringBuilder> shallow =
                mutableValues.firstEntry();
        mutableValues.get(1).append("b");
        System.out.println("Shallow snapshot value: " + shallow.getValue());
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 NavigableMapEnds.java
java NavigableMapEnds
```

Expected output:

```text
First: 10=urgent
Last: 30=archive
Size after peek: 3
Saved entry: 10=urgent
Current first: 10=urgent-updated
Saved entry is not a write handle
Poll first: 10=urgent-updated
After poll first: {20=index, 30=archive}
Poll last: 30=archive
After poll last: {20=index}
Process: 20=index
Empty firstEntry: null
Empty lastEntry: null
Empty pollFirstEntry: null
Empty pollLastEntry: null
Empty firstKey throws
Reverse first/last: 3=three/1=one
Reverse poll first: 3=three
Reverse poll last: 1=one
Base after reverse polls: {2=two}
Window first/last: 2=two/3=three
Window poll last: 3=three
Base after window poll: {1=one, 2=two, 4=four}
Shallow snapshot value: ab
```

The lines after poll show that the data is actually removed. The `Size after peek` line proves that viewing the endpoints does not consume data. The last line proves that "an entry does not support setValue" does not mean "every referenced object is immutable".

## 8. When Is This Organization Useful?

### 8.1. Jobs by Priority Key or Deadline

If the key is a unique priority level or unique execution timestamp, the first entry of the map can represent the job to look at first. However, a map has only one value per equivalent key according to its comparator.

Two jobs with the same priority level do not automatically become two mappings. The second `put` can replace the value of the first. If all must be kept, an appropriate model is needed, such as a composite key consisting of priority and a distinguishing ID, or each priority level mapping to a group of jobs.

If FIFO ordering is needed among jobs with the same priority, the key or the inner structure of the group must express that rule. `TreeMap` does not automatically preserve arrival order across values overwritten on the same key.

### 8.2. Evicting Overly Old Data

If the key is an ascending timestamp, `firstEntry()` lets you inspect the oldest timestamp. Only when that timestamp exceeds the expiration condition do you decide to poll it. This problem requires distinguishing "peek to check" from "remove".

In a single-threaded environment owning the data, the two steps can be coordinated by application rules. With multiple threads modifying the data, the first mapping can change between peeking and polling; do not assume both steps pick the same job.

### 8.3. Order-Based Capacity Limit

A small store can add data and then evict the smallest or largest end when capacity is exceeded. However, that is an eviction policy by **key**, not automatically LRU or eviction by most recent use. To get LRU, the data must have a model that tracks accesses appropriately.

## 9. Cost and Operation Coordination

With a balanced-tree-based `TreeMap`, finding the endpoints and removing an endpoint cost O(log n) in the worst case. Repeatedly polling until n mappings are removed costs O(n log n). If the goal is merely to read everything in order, iterating with a tree iterator takes O(n) time and does not delete data.

`NavigableMap` is an interface and does not impose one internal structure or identical performance across all implementations. Comparator cost can also affect actual running time.

`TreeMap` does not synchronize multi-threaded access. A method named "get and remove" does not turn every `NavigableMap` implementation into a safe concurrent queue. If multiple parties access it, you need an appropriate structure and concurrency contract, or to guard the entire sequence of operations that must remain consistent.

Do not use `ConcurrentModificationException` as a coordination mechanism. Iterator fail-fast behavior serves best-effort bug detection; it does not prove that a poll or a processing sequence is safe.

## 10. Common Mistakes and Practice

| Mistake | Consequence or fix |
| --- | --- |
| Calling `pollFirstEntry` just to peek | Accidentally loses the mapping; use `firstEntry` |
| Calling `firstEntry` in a loop to consume | Loops over the same mapping forever |
| Reading `getValue` before null check | Errors when the map or view is empty |
| Treating a null value as an empty map | Check the entry itself |
| Thinking first is the earliest inserted element | Check the key comparator order |
| Treating an entry as an update handle | Update through the map per its contract |
| Treating an entry snapshot as a deep copy | Mutable V objects can still be shared |
| Polling on a view and thinking the backing map stays unchanged | Views share the same backing data |
| Using priority as the sole key for multiple jobs | One put can replace the previous job |
| Assuming polling means processing succeeded | Distinguish removing from memory from completing business work |

Self-check exercises:

1. Create map `{2=A, 5=B}`. Call first/last multiple times and check that size remains 2. After one `pollFirstEntry`, only key 5 should remain.
2. With a single-mapping map, call `pollLastEntry`, then call all four methods. After the first poll, every Entry result must be null.
3. Create a reversed view of `{1=A, 2=B, 3=C}` and poll the first entry of the view. The key removed from the backing map must be 3.
4. Create a window accepting `[2, 4)` on a map with keys 1, 2, 3, 4. Poll the window until empty; the backing map must still contain 1 and 4.
5. Save the first entry, replace the value at that key with `put`, then compare the old entry with the new entry. Separately try V as a mutable object and explain the difference.
6. Try inserting two jobs with the same priority key. Verify that data is replaced, then propose a composite key or a grouping approach to keep all jobs.

Before calling the endpoint methods, confirm the key ordering, the view scope, and whether you are only peeking or actually consuming data. Those are the three decisions that clarify the meaning of `firstEntry`, `lastEntry`, and poll operations.
