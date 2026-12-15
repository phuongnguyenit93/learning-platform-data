# Conceptual skip list and operation costs

## 1. The problem: ordered data that still needs insertions and deletions

Suppose an application stores ascending keys and frequently asks:

- Does key 65 exist?
- What is the closest key below or above 65?
- Where are the keys within a range?
- How do we insert a new key while maintaining order?

A sorted linked list preserves order, but when searching for a distant key, it may have to traverse many nodes. A balanced search tree is one approach. A **skip list** solves this by adding multiple layers of paths to skip intermediate segments.

In modern Java, `ConcurrentSkipListMap` and `ConcurrentSkipListSet` are ordered structures that support concurrent access. To understand their costs, we first need to understand the skip list model, and then distinguish the theoretical model from the contract of specific Java classes.

## 2. One complete list, plus sparser index layers

At the bottom layer, all keys appear in order. Higher layers contain only a subset of keys, creating links that jump farther ahead.

Constructed example for explanation:

```text
Layer 2: HEAD -----------------> 40 -----------------> 80 -> END
Layer 1: HEAD ------> 20 ------> 40 ------> 60 ------> 80 -> END
Layer 0: HEAD -> 10 -> 20 -> 30 -> 40 -> 50 -> 60 -> 70 -> 80 -> 90 -> END
```

Every layer maintains the same ordering relation. Higher layers do not contain new business keys; they assist in finding paths to positions in lower layers.

You can think of the bottom layer as a road passing every house, and higher layers as express segments passing fewer stops. When a long jump would overshoot the target, we drop down to a more detailed layer.

This is a valid conceptual illustration, not a fixed shape that every skip list or every JDK instance must produce. William Pugh's original paper presents the skip list as a list structure with links skipping over intermediate nodes: [Skip Lists: A Probabilistic Alternative to Balanced Trees](https://epaperpress.com/sortsearch/download/skiplist.pdf).

## 3. Finding a key by moving forward then dropping down

Finding the position of 65 in the diagram:

1. Start at HEAD on the highest layer.
2. Move to 40. Moving next to 80 would overshoot 65, so stop moving forward.
3. Drop down to layer 1 from position 40, move to 60. The next link to 80 still overshoots the target.
4. Drop down to layer 0 from 60. The next key is 70, so there is no exact key 65.
5. The two neighbors are 60 below and 70 above.

There is no need to return to HEAD after each drop down a layer. The position reached in the upper layer provides a starting point close to the target for the lower layer.

The core of the search is maintaining an invariant: never move past the target position under the current ordering. Upon reaching the bottom layer, the stopping position and the next node determine whether the exact key exists or only neighboring keys do.

For non-integer keys, "before/after" steps are based on comparison. Skip lists do not inherently have a notion of arithmetic distance between objects.

## 4. Why is there randomness in the structure?

In the standard probabilistic skip list model, a node is always present at the bottom layer. Whether the node is promoted to the next layer is chosen randomly with a fixed probability.

Illustrative example with a promotion probability of 1/2 per layer:

```text
Expected number of nodes present:
Layer 0: n
Layer 1: n/2
Layer 2: n/4
Layer 3: n/8
...
```

This is an expected count, not a rule that "every even node must move up a layer". The data of each construction may take different shapes while still preserving order and returning accurate query results.

From the model above, two ideas can be deduced:

- Density decreases exponentially, so the number of useful layers grows logarithmically with n.
- The expected total number of node appearances across all layers is `n + n/2 + n/4 + ...`, which is on the order of O(n).

In the basic representation using forward links per node, the expected number of links per node with probability 1/2 is `1 + 1/2 + 1/4 + ... = 2`. This is a calculation for the illustrative model, not a guarantee that an actual Java object occupies only two references.

Implementations may use different probabilities, layer limits, and node organizations. Do not use the constants of the example to predict the exact byte count of a map in the JVM.

## 5. Insertion and deletion at the conceptual level

### Inserting a new key

To insert 65:

1. Search for the insertion position in order, while recording the predecessor nodes at the necessary layers.
2. Choose the height of the new node according to the structure's rule.
3. Link the new node into the bottom layer between 60 and 70.
4. If the node appears in higher layers, update the corresponding links in those layers.

### Deleting a key

Locate the key and the links pointing to it, then relink past it to the next node to remove it from the active structure.

Finding the position is a major part of the cost. One should not say "inserting into a linked list is O(1), so skip list put is also O(1)" when the insertion position is not yet known.

Skip lists use probabilistic balancing instead of maintaining shape through rotations like some balanced trees. Analyses and extensions of the model are presented in [A Skip List Cookbook](https://drum.lib.umd.edu/items/56c44671-3973-46b6-9e52-f71dc95af178).

When multiple threads are involved, this link-splicing description is not enough to form a correct algorithm. Mechanisms are needed to coordinate updates and handle cases where another thread just modified the found position; that is the responsibility of the concurrent implementation.

## 6. Reading operation costs accurately

With n elements, under the usual probabilistic skip list model and an appropriate layer-selection strategy:

| Structural-level operation | Cost commonly used in analysis |
| --- | --- |
| Search for a key | O(log n) expected |
| Insert a key, including locating position | O(log n) expected |
| Delete a key, including locating position | O(log n) expected |
| Traverse the entire bottom layer | O(n) |
| Find start of a range then read k consecutive results | O(log n + k) expected in sequential model |
| Structural space | O(n) expected |

"Expected" refers to the distribution of random choices in the structure. It does not mean every operation takes exactly `log2(n)` steps or a fixed number of milliseconds.

A skip list can receive an unfavorable layer distribution. In the worst case, the search path can approach traversing a list and incur linear cost. Thus an expected guarantee is not the same as the worst-case guarantee of a strictly maintained balanced tree.

If n grows from around one thousand to around one million, the number of useful layers only increases logarithmically. But this is not a speed measurement: number of comparisons, memory locality, key size, and contention levels still affect real-world time.

The formula `O(log n + k)` also reminds us that retrieving many results must pay the cost of processing each result. Simply having a fast lookup structure does not turn exporting one million records into a constant-time operation.

## 7. Cost contract of concrete Java classes

The [ConcurrentSkipListMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html) documentation specifies expected average log(n) cost for `containsKey`, `get`, `put`, `remove`, and their variants. Insertion, deletion, update, and access operations support multiple threads executing concurrently.

That does not turn every method into O(log n):

- Searching for value V via `containsValue` does not have the same key-index advantage as `containsKey`.
- Traversing to process the entire map still has to process the observed mappings.
- Bulk operations must perform work across many elements.
- An expensive comparator makes each key comparison costlier.

For [ConcurrentSkipListSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListSet.html), `contains`, `add`, and `remove` have expected average log(n) cost. The documentation also notes that `size()` is not a constant-time operation, requires traversing elements, and may not reflect a consistent state if the set is being modified concurrently.

Do not infer the cost of a method solely from the class name containing "SkipList". Check the method contract and the JDK version actually used.

## 8. Java example: ordered data even though the layer structure is hidden

The program creates keys spaced 10 units apart to observe exact lookup, neighbor lookup, and range retrieval. There is no need to know which internal layer any key resides in.

Save file `SkipListConceptDemo.java`:

```java
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;

public class SkipListConceptDemo {
    public static void main(String[] args) {
        ConcurrentNavigableMap<Integer, String> map =
                new ConcurrentSkipListMap<>();

        for (int i = 0; i < 1000; i++) {
            map.put(i * 10, "v" + i);
        }

        System.out.println("first=" + map.firstKey());
        System.out.println("last=" + map.lastKey());
        System.out.println("get.5050=" + map.get(5050));
        System.out.println("floor.5055=" + map.floorEntry(5055));
        System.out.println("ceiling.5055=" + map.ceilingEntry(5055));
        System.out.println("range="
                + map.subMap(5050, true, 5080, false).keySet());
        System.out.println("putIfAbsent.existing="
                + map.putIfAbsent(5050, "replacement"));
        System.out.println("remove.5050=" + map.remove(5050));
        System.out.println("get.after.remove=" + map.get(5050));
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac --release 17 SkipListConceptDemo.java
java SkipListConceptDemo
```

Stdout:

```text
first=0
last=9990
get.5050=v505
floor.5055=5050=v505
ceiling.5055=5060=v506
range=[5050, 5060, 5070]
putIfAbsent.existing=v505
remove.5050=v505
get.after.remove=null
```

The results depend on the data and the ordering contract, not on the random shape of the layers. Two runs may organize the internal index differently and still produce the same stdout.

In the example, no other thread modifies the data, so the output is deterministic as shown above. The program helps observe the API, and is not yet a performance measurement or a verification of all concurrency scenarios.

## 9. Cost under contention and during traversal

A concurrent implementation must handle the fact that a newly found position may change before the update occurs. Verification steps or retries can make actual latency vary when multiple threads operate on nearby key regions.

Therefore, do not use O(log n) notation to promise that:

- All threads always complete in the same amount of time.
- Increasing the number of threads gives linear speedup.
- A sequence of multiple operations automatically becomes an atomic transaction.
- Traversal always receives all data at an exact single point in time.

Iterators of concurrent skip list classes in Java are weakly consistent (`weakly consistent`): they should not be interpreted as an immutable snapshot of the entire map. Bulk operations of `ConcurrentSkipListMap` are also not guaranteed to be atomic as a unit. The class documentation also distinguishes ascending and descending traversal performance; do not assume both directions have the same cost.

These details belong to the usage contract. There is no need to manually intervene in the link layers to optimize the application.

## 10. Choosing a structure by requirements, not algorithm name

| Requirement | Direction to consider |
| --- | --- |
| Ordered, neighbor queries, single-threaded or already protected by an appropriate mechanism | `TreeMap` / `TreeSet` |
| Ordered and multiple threads concurrently accessing/updating | `ConcurrentSkipListMap` / `ConcurrentSkipListSet` |
| Key-based lookup, no ordering or ranges needed | Consider a hash structure suited to concurrency requirements |
| Mostly reading a fixed dataset | Consider pre-sorted data and an appropriate search method |

`TreeMap` provides log(n) guarantees for basic operations based on a red-black tree, but is not self-synchronizing. See [TreeMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html).

You cannot conclude one structure is always faster than another solely from having the same O(log n) order. When choosing for performance, measure the actual read/write ratio, key distribution, thread count, and data volume, while maintaining equivalent correctness conditions.

## 11. Self-check

1. Why can searching in an ordered linked list still require O(n)?
2. When a jump at a higher layer would overshoot the target, what does the algorithm do?
3. Why is the number n/2 at layer 1 an expectation rather than an exact rule?
4. Is inserting a node O(1) if the insertion position is not yet known?
5. Why does reading k results in a range still incur cost proportional to k?
6. Can one thread traversing while another thread writes be assumed to be a snapshot of the entire structure?

Guidance: (1) it still has to follow many links to reach the position; (2) drop down to a more detailed layer; (3) the node's level is chosen by a probabilistic rule; (4) no, there is still the cost of finding the position; (5) each result must be processed; (6) no, it must follow the iterator contract of the specific class.

Understanding skip lists means understanding how adding sparse paths enables fast expected position lookup, and then separately reading the cost and concurrency guarantees of the class being used.
