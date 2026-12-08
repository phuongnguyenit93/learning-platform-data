# Ordered Search Trees and Range Queries

A search data structure often needs to answer more than "does key `x` exist?". For example, a system may need to find the closest price within budget, fetch all events between date `a` and date `b`, count how many records have scores in an interval, or select the `k`-th smallest element.

An **ordered search tree** organizes keys under an ordering relation to support these queries. This lesson focuses on ordered binary search trees, self-balancing variants, range queries, and how to apply them in Java 17.

## 1. Why do we need ordered structures?

With a hash table, exact-key lookup is usually fast, yet ordinary hash tables do not keep keys sorted. Queries like "smallest key greater than or equal to 25" or "all keys in `[20, 50]`" cannot rely on native hash table ordering.

With a sorted array, binary search can locate both endpoints and scan elements in the range very efficiently. However, inserting or deleting an element in the middle of an array typically requires shifting `O(n)` elements.

Ordered search trees target scenarios where **data mutates while still requiring key lookups, ordered neighbors, and value-range scans**. If the tree stays balanced, core locating operations finish in `O(log n)`.

## 2. The ordering invariant of a binary search tree

For a node with key **`k`**, a binary search tree (BST) maintains the invariant:

- All keys in the left subtree are **strictly less than `k`**.
- All keys in the right subtree are **strictly greater than `k`**.
- Both subtrees satisfy the exact same invariant recursively.

This convention assumes each node holds a **distinct key**. If the dataset has duplicate keys, one approach stores a **`frequency`** (occurrence count) on the node. Another design attaches a list of records to each key. Make this convention explicit because it determines how counts and `k`-th order selections behave.

For example, distinct keys `1, 3, 4, 6, 7, 8, 10` can form the tree:

~~~text
          6
        /   \
       3     8
      / \   / \
     1   4 7  10
~~~

An **in-order traversal** (`left → node → right`) yields the keys in ascending order: **`1, 3, 4, 6, 7, 8, 10`**.

Tree shape is not unique: many distinct tree shapes can represent the same key set. What matters is the ordering invariant, not a fixed placement of specific nodes.

**Not every BST is self-balancing.** Inserting `1, 2, 3, 4, 5` sequentially into a plain BST without rebalancing creates a degenerate chain of height `n`. Search, insertion, and deletion then degrade to `O(n)` worst-case.

Self-balancing structures such as **AVL trees** and **red-black trees** maintain `O(log n)` height via balance rules and rotations. In Java, **`TreeMap`** is implemented using a red-black tree, and **`TreeSet`** is backed by a `TreeMap`.

## 3. Ordered search operations

Suppose the current set of distinct keys is **`{1, 3, 4, 6, 7, 8, 10, 13, 14}`**.

| Operation | Meaning | Example with `x = 6` |
| --- | --- | --- |
| **`contains(x)`** | Is there a key equal to `x`? | `true` |
| **`lower(x)`** | Greatest key **strictly less than `x`** | `4` |
| **`floor(x)`** | Greatest key **less than or equal to `x`** | `6` |
| **`ceiling(x)`** | Least key **greater than or equal to `x`** | `6` |
| **`higher(x)`** | Least key **strictly greater than `x`** | `7` |
| **`first / last`** | Minimum / maximum key | `1` / `14` |
| **`successor / predecessor`** | Next / previous key in order | Equivalent to `higher` / `lower` for distinct keys |

The distinction between **strictly less** and **less than or equal** is critical. For `x = 5`, **`floor(5) = 4`** and **`ceiling(5) = 6`**; for `x = 6`, **`lower(6) = 4`** whereas **`floor(6) = 6`**.

If no key satisfies the condition, Java `TreeMap`'s navigation methods **`lowerKey`**, **`floorKey`**, **`ceilingKey`**, and **`higherKey`** return **`null`**. Applications can use `null` to represent "does not exist," but must check for it before unboxing to a primitive integer.

### Lower bound and upper bound

In sorted-array algorithms, the **lower bound of `x`** is usually the first position with element `≥ x`; the **upper bound of `x`** is the first position with element `> x`. In an ordered tree, the corresponding keys are **`ceiling(x)`** and **`higher(x)`** when they exist.

Do not confuse **upper bound** meaning "first element `> x`" with the **upper endpoint of a query range**, which may be closed or open. Always clarify using explicit comparison operators.

## 4. Range queries

A range query specifies two bounds **`a, b`** and returns keys or records whose keys lie inside the interval:

- **`[a, b]`**: `a ≤ key ≤ b`, closed on both ends.
- **`[a, b)`**: `a ≤ key < b`, closed left, open right.
- **`(a, b]`**: `a < key ≤ b`, open left, closed right.
- **`(a, b)`**: `a < key < b`, open on both ends.

In programming, open/closed boundaries are part of the output specification. Given keys **`1, 3, 4, 6, 7, 8, 10, 13, 14`**:

- **`[4, 10]`** returns **`4, 6, 7, 8, 10`**.
- **`[4, 10)`** returns **`4, 6, 7, 8`**.
- **`(4, 10)`** returns **`6, 7, 8`**.

If `a > b`, the interval is mathematically empty. When calling Java's **`subMap`**, never pass inverted bounds unchecked, as the API can throw **`IllegalArgumentException`**.

### How a BST prunes irrelevant branches

To list keys in **`[a, b]`**, at a node with key `k`:

1. Recurse into the left subtree only if **`k > a`**, because all keys in the left subtree are smaller than `k`.
2. Emit `k` if **`a ≤ k ≤ b`**.
3. Recurse into the right subtree only if **`k < b`**, because all keys in the right subtree are larger than `k`.

Preserve **`left → node → right`** order so results emerge sorted. If a node stores a single key with a `frequency`, decide whether to emit the key **once** or emit one record **per occurrence**.

~~~text
range(node, a, b):
    if node == null:
        return
    if node.key > a:
        range(node.left, a, b)
    if a <= node.key and node.key <= b:
        emit(node.key)
    if node.key < b:
        range(node.right, a, b)
~~~

This pseudocode assumes **no duplicate keys across separate nodes**. Under other conventions, pruning conditions may need adjustment.

In a balanced tree with **`m` distinct keys**, locating the start of the range and emitting **`r` consecutive keys** runs in **`O(log m + r)`** time. Printing all `r` results inherently requires `Ω(r)` operations. On an unbalanced BST, height `h` can reach `m`; a general bound for range enumeration on an ordered tree with effective pruning is **`O(h + r)`**.

## 5. Handling duplicate keys: record count vs. key count

Consider 10 numbers: **`[8, 3, 10, 1, 6, 14, 4, 7, 13, 6]`**. Value **`6` appears twice**. Mapping each key in a `TreeMap` to its occurrence count gives:

| Key | 1 | 3 | 4 | 6 | 7 | 8 | 10 | 13 | 14 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Frequency | 1 | 1 | 1 | 2 | 1 | 1 | 1 | 1 | 1 |

Within **`[4, 10]`**:

- **Distinct key count** is **`5`**: `4, 6, 7, 8, 10`.
- **Total record/occurrence count** is **`6`**: `1 + 2 + 1 + 1 + 1`.
- **Number of elements `≤ 6` (counting duplicates)** is **`5`**: `1 + 1 + 1 + 2`.
- The **6th element** of the multiset in ascending order (1-indexed) is **`7`**.

This highlights two frequently confused quantities:

- **Distinct count**: number of unique keys.
- **Total count**: sum of frequencies across keys.

When managing multiple records with identical prices, dates, or scores, picking the wrong count breaks correctness even if tree operations themselves are bug-free.

## 6. Java 17+: `TreeMap`, navigation, and range views

**`TreeMap<K, V>`** keeps keys sorted by natural **`Comparable`** order or a supplied **`Comparator`**. **`NavigableMap`** exposes navigation methods and range views.

The complete example below tracks integer frequencies. Since the input has duplicates, it stores occurrence counts in the value instead of trying to insert duplicate keys.

~~~java
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;

public class OrderedRangeQueryDemo {
    public static void main(String[] args) {
        int[] input = {8, 3, 10, 1, 6, 14, 4, 7, 13, 6};
        NavigableMap<Integer, Integer> frequency = new TreeMap<>();

        for (int x : input) {
            frequency.merge(x, 1, Integer::sum);
        }

        System.out.println("Tan suat: " + frequency);
        System.out.println("floor(5): " + frequency.floorKey(5));
        System.out.println("ceiling(5): " + frequency.ceilingKey(5));
        System.out.println("lower(6): " + frequency.lowerKey(6));
        System.out.println("higher(6): " + frequency.higherKey(6));

        NavigableMap<Integer, Integer> inclusive =
                frequency.subMap(4, true, 10, true);
        NavigableMap<Integer, Integer> halfOpen =
                frequency.subMap(4, true, 10, false);

        System.out.println("Khoa [4,10]: " + inclusive.navigableKeySet());
        System.out.println("Khoa [4,10): " + halfOpen.navigableKeySet());
        System.out.println("So khoa [4,10]: " + inclusive.size());
        System.out.println("So phan tu [4,10]: "
                + countInclusive(frequency, 4, 10));
        System.out.println("So phan tu <= 6: "
                + countAtMost(frequency, 6));
        System.out.println("Phan tu thu 6: "
                + selectByFrequency(frequency, 6));

        // Remove exactly one occurrence of key 6.
        frequency.computeIfPresent(6,
                (key, count) -> count == 1 ? null : count - 1);
        System.out.println("Tan suat cua 6 sau xoa: " + frequency.get(6));
    }

    private static long countInclusive(
            NavigableMap<Integer, Integer> frequency, int low, int high) {
        if (low > high) {
            return 0L;
        }

        long total = 0L;
        for (int count : frequency.subMap(low, true, high, true).values()) {
            total += count;
        }
        return total;
    }

    private static long countAtMost(
            NavigableMap<Integer, Integer> frequency, int upper) {
        long total = 0L;
        for (int count : frequency.headMap(upper, true).values()) {
            total += count;
        }
        return total;
    }

    // k is 1-based, counting duplicate key occurrences.
    // Returns null if k exceeds total element count.
    private static Integer selectByFrequency(
            NavigableMap<Integer, Integer> frequency, long k) {
        if (k <= 0) {
            throw new IllegalArgumentException("k phai duong");
        }

        for (Map.Entry<Integer, Integer> entry : frequency.entrySet()) {
            k -= entry.getValue();
            if (k <= 0) {
                return entry.getKey();
            }
        }
        return null;
    }
}
~~~

Save as **OrderedRangeQueryDemo.java** and run on JDK 17 or newer:

~~~bash
javac OrderedRangeQueryDemo.java
java OrderedRangeQueryDemo
~~~

Exact output for the data above:

~~~text
Tan suat: {1=1, 3=1, 4=1, 6=2, 7=1, 8=1, 10=1, 13=1, 14=1}
floor(5): 4
ceiling(5): 6
lower(6): 4
higher(6): 7
Khoa [4,10]: [4, 6, 7, 8, 10]
Khoa [4,10): [4, 6, 7, 8]
So khoa [4,10]: 5
So phan tu [4,10]: 6
So phan tu <= 6: 5
Phan tu thu 6: 7
Tan suat cua 6 sau xoa: 1
~~~

Explanation:

- **`merge`** increments the frequency for an existing key or sets `1` for a new key.
- **`floorKey`/`ceilingKey`/`lowerKey`/`higherKey`** return keys matching the ordering conditions defined earlier.
- **`subMap(4, true, 10, true)`** selects `[4, 10]`, while **`subMap(4, true, 10, false)`** selects `[4, 10)`. The two boolean flags indicate whether each endpoint is **inclusive** or **exclusive**.
- **`inclusive.size()`** returns the number of **distinct keys** in the view. To count total records, **`countInclusive`** must sum the frequencies.
- **`headMap(6, true)`** yields keys `≤ 6`. **`countAtMost`** sums frequencies over that view.
- **`selectByFrequency`** iterates keys in ascending order, subtracting frequencies until reaching `k`. This is an easy-to-follow illustration, **not** an `O(log m)` order-statistic structure.
- **`computeIfPresent`** decrements the frequency of `6` from `2` to `1`. When frequency drops to `0`, the lambda returns `null` to delete the entry altogether, keeping only positive-count keys in the map.

### Key API behaviors to remember

**`subMap`, `headMap`, and `tailMap` return views backed by the original map**, not independent copies. Mutating the map through a view mutates the original map, and updates to the original map show up in the view if within bounds. When an independent snapshot is needed, construct **`new TreeMap<>(view)`**.

`TreeMap` key identity is determined by **comparison order**, not `hashCode`. If a `Comparator` treats two keys as equal (`compare == 0`), `TreeMap` treats them as the same key even if business logic considers them distinct. The `Comparator` must be consistent and stable; never mutate fields used for comparison while a key resides in the tree.

`TreeMap` does not store multiple entries for duplicate keys: calling **`put`** on an existing key **overwrites the old value**. Explicitly design frequencies or record lists whenever multiple occurrences must be retained.

## 7. Understanding exact query complexities

Let **`m`** be the number of distinct keys in the tree and **`r`** be the number of distinct keys actually returned in a range.

| Operation | Balanced `TreeMap` | Explanation |
| --- | --- | --- |
| Search, insert, delete a single key | `O(log m)` | Follows a root-to-node path bounded by tree height |
| `floor`, `ceiling`, `lower`, `higher` | `O(log m)` | Locates the nearest qualifying key |
| Locate range start then iterate `r` keys | `O(log m + r)` | Finds start bound, then steps to successive nodes |
| Count distinct keys in a range via loop | `O(log m + r)` | Every key inside the range is visited |
| Sum frequencies in a range as in the Java example | `O(log m + r)` | No subtree sums exist to skip entire subtrees |
| Select `k`-th element as in the Java example | `O(m)` | Scans entries from the start until frequency accumulates to `k` |
| `TreeMap` storage for `m` keys | `O(m)` | One entry per distinct key, excluding referenced value payloads |

**Note:** Operations like **`size()`** on a `NavigableMap` view must not be assumed to be `O(1)`. For frequent aggregate queries, verify the underlying data structure and whether it maintains aggregate metadata.

For an unbalanced BST, replace **`log m`** with tree height **`h`** when analyzing search operations; worst-case height can be **`h = m`**. An ordered tree without balancing does not guarantee logarithmic speed.

If keys are static, you can use a **sorted array** and two binary searches: **`lowerBound(a)`** and **`upperBound(b)`**. The element count in `[a, b]` is **`upperBound(b) - lowerBound(a)`**, including duplicates if each occurrence occupies a slot. Range counting then takes `O(log n)` without scanning every element. The trade-off is that array insertions/deletions generally cost `O(n)`.

## 8. Augmenting trees to answer range counts in `O(log n)`

If you have heavy workloads of **"how many elements fall in `[a, b]`?"** over frequently changing data, summing frequencies in a loop on every query is inefficient.

An **order-statistic tree** augments each node with:

- **`key`**: the node's key.
- **`frequency`**: occurrence count of this key, at least `1`.
- **`subtreeCount`**: total occurrences across all keys in the subtree rooted at this node.

The augmentation invariant is:

**`subtreeCount(node) = subtreeCount(left) + frequency(node) + subtreeCount(right)`**,

where `subtreeCount(null) = 0`.

This allows skipping entire subtrees using precomputed totals. For instance, to count **elements with `key < x`**, start at the root:

1. If **`x ≤ node.key`**, move left; neither the current node nor its right subtree can be small enough.
2. If **`x > node.key`**, add **`subtreeCount(node.left) + frequency(node)`** and move right.
3. Upon hitting `null`, the accumulated sum is **`countLessThan(x)`**.

To compute **`countLessOrEqual(x)`**, change the left-branch condition to **`x < node.key`**; otherwise add the left subtree count and current node's frequency.

Consequently, for **`a ≤ b`**:

**`countInRange(a, b) = countLessOrEqual(b) - countLessThan(a)`**.

This formula avoids computing **`b + 1`**, preventing integer overflow when `b` is the maximum integer value.

### Selecting the `k`-th element (`select`)

Given **1-based `k`**, at the current node let `L = subtreeCount(left)`:

- If **`k ≤ L`**, descend left.
- If **`L < k ≤ L + frequency`**, return the current key.
- If **`k > L + frequency`**, descend right with **`new k = k - L - frequency`**.

On a balanced tree with properly maintained metadata, **`rank`, `countInRange`, and `select`** all run in `O(log m)`. This is a major advantage over linearly scanning `TreeMap` entries in the earlier demo.

### Updating metadata when the tree changes

When inserting/deleting a key or updating `frequency`, update `subtreeCount` along the path back up to the root. If the tree rebalances via rotations, **metadata on nodes involved in the rotation must also be recomputed from their new children**; updating left/right pointers while forgetting metadata corrupts every rank/select query.

During a rotation, recompute the node that moved **down** first, then recompute the node now at the **top**, since the parent's sum depends on its children.

**Java `TreeMap` does not expose `O(log m)` `rank`/`select` or `subtreeCount`.** To compute ranks rapidly on dynamic data, you must implement an augmented balanced tree yourself, use a suitable library, or pick an alternative structure supporting the needed aggregation.

## 9. Range queries for sums, minimums, and maximums

Not all range queries merely list keys. Examples include:

- **`rangeCount(a, b)`**: count records with keys in `[a, b]`.
- **`rangeSum(a, b)`**: sum values associated with keys in `[a, b]`.
- **`rangeMin / rangeMax(a, b)`**: find the minimum/maximum value within the key range.
- **`rangeReport(a, b)`**: emit all records in the range.
- **`nearest(x)`**: find the key closest to `x` under a given distance metric.

BST nodes can be augmented with corresponding metadata. For example, if each occurrence at key `k` contributes weight `w(k)`, store:

**`subtreeWeight = weight(left) + frequency × w(key) + weight(right)`**.

Range sum queries then become **`prefixSum(≤ b) - prefixSum(< a)`**, just like counting. Even if weights can be negative, prefix subtraction stays valid; however, any pruning algorithm relying on monotonic sums will no longer hold.

For **`min`/`max`** or associative aggregations, metadata and update rules must match the query semantics. You cannot infer sums, mins, maxes, or ranks from key order alone unless the tree stores and updates the corresponding aggregate information.

## 10. Choosing the right data structure for the problem

| Context | Appropriate structure | Primary reason |
| --- | --- | --- |
| Keys mutate; need predecessor/successor and range listing | **`TreeMap` / `TreeSet`**, AVL, red-black tree | Maintains order alongside `O(log m)` searches |
| Multiple records can share the same key | **`TreeMap<key, frequency/list>`** or multiset design | Clarifies the distinction between "a key" and "a record" |
| Need fast range counts and `k`-th selection under updates | **Order-statistic tree** | Uses `subtreeCount`, `rank`, and `select` |
| Mostly static data, only range lookups needed | **Sorted array + binary search** | `O(log n)` range count, cache-friendly sequential scan |
| Integer indices in bounded domain; point updates and prefix sums | **Fenwick tree (Binary Indexed Tree)** | `O(log U)` updates and prefix sums over index domain size `U` |
| Frequent sum/min/max queries over index ranges | **Segment tree** | Aggregates segment data; queries and updates typically `O(log U)` |
| Find all intervals `[start, end]` overlapping a query interval | **Interval tree** or specialized interval structure | Data consists of **intervals**, not mere point keys |
| Very large disk-resident datasets; sequential range scans | **B-tree / B+ tree** | Designed for block I/O and data locality |

**Fenwick trees and segment trees** normally index positions `1..U` or `0..U-1`. When keys are sparse values like `100, 1000000, 500000000`, **coordinate compression** can map keys onto compact indices. If new keys arrive continuously online, evaluate the cost of updating the mapping or pick a dynamic tree.

A **key-in-`[a, b]` query** differs from an **overlapping-intervals query against `[a, b]`**. For example, suppose an event starts at `2` and ends at `9`. Querying events active at time `7` checks **`start ≤ 7 ≤ end`**; querying a `TreeMap` for `start` keys in `[7, 7]` misses that event. You must model intervals explicitly and pick an appropriate structure.

For 2D or higher-dimensional data—such as points `(x, y)` inside a rectangle—a tree ordered by `x` alone does not efficiently prune the `y` constraint. Multi-dimensional range trees, k-d trees, or spatial indices may be needed depending on the query mix.

## 11. Common pitfalls and how to avoid them

1. **Confusing plain BSTs with balanced BSTs.** Having the BST ordering property does not guarantee `O(log n)` height. When worst-case performance matters, use a self-balancing structure.
2. **Confusing key count with record count.** `TreeMap.size()` counts entries/keys, not summed frequencies.
3. **Getting open/closed bounds wrong.** Specify `[a, b]`, `[a, b)`, `(a, b]`, or `(a, b)` precisely. In Java, pass the right boolean flags to `subMap`.
4. **Inverted bounds.** When `low > high`, handle the empty interval per specification before invoking `subMap`.
5. **Assuming `TreeMap` counts ranges in `O(log n)`.** `TreeMap` does not expose `subtreeCount`; looping over a view scales with the number of keys traversed.
6. **Forgetting missing `floor`/`ceiling` results.** Navigation methods return `null` when no qualifying key exists.
7. **Treating views as copies.** Changes through `subMap`/`headMap`/`tailMap` affect the backing map; copy when data isolation is needed.
8. **Inconsistent comparators or mutated keys.** Unstable ordering leads to unpredictable lookups, missing keys, or unintended entry overwrites.
9. **Breaking metadata during tree rotations.** Order-statistic trees return wrong ranks if `subtreeCount` is not recomputed properly after inserts, deletes, and rotations.
10. **Integer overflow in sums.** Total frequencies or weights may require `long` or `BigInteger`. Avoid adding/subtracting `1` to extreme integer bounds just to convert closed intervals to open ones.
11. **Using point trees for interval data.** Overlap/stabbing queries must account for both start and end endpoints.
12. **Over-engineering the structure.** Without updates, a sorted array often suffices; if only membership is needed without ordering, a hash table is simpler.

## 12. Self-check questions

**Question 1.** Given keys `{2, 5, 8, 11}`, what are `floor(7)`, `ceiling(7)`, `lower(5)`, and `higher(8)`?  
**Answer:** `5`, `8`, `2`, `11`.

**Question 2.** Given `[2, 2, 3, 5, 5, 5]`, how many distinct keys and how many elements lie in `[2, 5)`?  
**Answer:** Two distinct keys `{2, 3}`; `3` elements when counting duplicate occurrences.

**Question 3.** You need to count elements in `[a, b]` across many insertions and deletions, wanting `O(log n)` per query. Is iterating `subMap` sufficient?  
**Answer:** No, if ranges can contain many keys. Use a balanced tree storing `subtreeCount` or an appropriate prefix-sum structure.

**Question 4.** Why can't finding all appointments overlapping `[14:00, 15:00]` simply query start-time keys inside `[14:00, 15:00]`?  
**Answer:** An appointment starting before `14:00` and ending after `14:00` still overlaps the query interval. You must check both endpoints or use an interval index.

**Question 5.** Given a static sorted array, what operations count elements in `[a, b]`?  
**Answer:** Find the first position `≥ a` and the first position `> b` via binary search, then subtract the two indices. This takes `O(log n)` on a sorted array.

## 13. Takeaway

**Ordered search trees** locate keys and ordered neighbors; **balanced trees** keep search paths short; **range queries** leverage ordering to prune irrelevant branches. When problems require **counting, aggregating, or ranking**, distinguish **key-scanning approaches** from **metadata-augmented structures** that skip entire subtrees. Clearly define what is being queried, open/closed boundaries, duplicate-key semantics, update frequency, and output size before choosing between `TreeMap`, order-statistic trees, sorted arrays, Fenwick trees, segment trees, or interval trees.
