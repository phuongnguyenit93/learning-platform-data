# Selecting Top-k Using a Bounded-Size Heap

> **Topic:** Computer Science Algorithms → Selection and Order.  
> **Goal:** Use a heap holding at most `k` elements to select the `k` largest or smallest values from a sequence or data stream; prove correctness via invariants; analyze `O(n log(k+1))` time and `O(k)` space; handle duplicate values, tied scores, the `k=0` boundary, querying the k-th element, and choosing among a heap, full sort, and quickselect.

## 1. What Is the Top-k Problem?

Given a sequence of `n` elements and an integer `k`, we need to select **the exact k best elements** under a defined order:

- **Top-k largest:** select the `k` largest values; for example, the top 3 of `[5,1,9,4,7,2,8]` are `[9,8,7]` when output in descending order.
- **Top-k smallest:** select the `k` smallest values; on the same sequence, `[1,2,4]` in ascending order.
- **Top-k records:** select by fields such as score or timestamp, possibly adding a secondary rule to break ties.
- **k-th largest element:** only need to know the rank threshold at position `k` in descending order, without necessarily outputting all `k` elements.

In this lesson, **duplicate values are counted by occurrence**, unless the problem asks for "`k` *distinct* values." For example, with `[9,9,7,4]`, the standard top 2 is `[9,9]` and the 2nd largest element is `9`; whereas if **distinct** is required, the two largest values are `[9,7]`. These two problems have different specifications.

For static array inputs, the Java examples below adopt the contract **`0 <= k <= n`**. If `k=0`, the result is empty; if `k=n`, select all elements; if `k>n` or `k<0`, report an input error. For a data stream whose final element count is unknown, a top-k tracker can hold *at most k* elements until enough data arrives; an interim result with fewer than k elements is valid.

### 1.1. Selecting Top-k vs. Full Sorting

If only a few best elements are needed, **knowing the order among all remaining elements is unnecessary**. There are three distinct output forms:

1. **Top-k set/multiset, order not needed:** only select the best elements in any output order.
2. **Sorted top-k list:** after selecting, sort those `k` elements separately.
3. **k-th threshold:** only need the single element at rank `k`, i.e., the "worst" element among the best k.

A bounded-size heap suits all three, but the cost of **outputting a sorted list** and the cost of **selection** must be accounted for separately. A Java `PriorityQueue` does not automatically yield elements from best to worst when iterated with `for-each`.

## 2. Why Use a Heap Oriented "Opposite" to the Target?

A heap is a nearly complete binary tree commonly implemented using an array:

- **Min-heap:** the smallest element sits at the root and can be inspected via `peek()`.
- **Max-heap:** the largest element sits at the root.

In Java 17, `java.util.PriorityQueue` defaults to a **min-heap** under natural ordering. Pass `Comparator.reverseOrder()` to the constructor to get **max-heap** behavior for integers.

Rule for a **heap of maximum size k**:

- To keep the **k largest elements**, use a **min-heap**. The root is the **smallest element currently kept** — the easiest one to evict.
- To keep the **k smallest elements**, use a **max-heap**. The root is the **largest element currently kept** — also the easiest one to evict.

This is a common point of confusion: we do not place the best element at the root, but rather the **worst element among the selected group** at the root. That way, when a new element arrives, comparing against the root alone determines whether it deserves to replace it.

### 2.1. Top-k Largest: Min-Heap Procedure

For each arriving value `x`:

1. If `k=0`, keep no elements.
2. If the heap currently has fewer than `k` elements, add `x` to the heap.
3. If the heap already has `k` elements, read `threshold = heap.peek()` (the **smallest** value currently kept):
   - `x > threshold`: remove the smallest element via `poll()` and add `x` via `offer()`.
   - `x <= threshold`: skip `x` because it cannot improve the group of `k` largest values.

When values are equal, skipping a new element equal to the threshold **does not corrupt the top-k value multiset**: both choices contain the same value. However, if elements are **distinct records sharing the same key**, a clear tie-breaking rule is needed to decide which record is kept; Section 6 addresses this.

**Pseudocode:**

```text
topKLargest(values, k):
    H = empty min-heap
    for each x in values:
        if k == 0:
            continue
        if size(H) < k:
            offer(H, x)
        else if x > peek(H):
            poll(H)       // Evict the smallest value currently kept
            offer(H, x)
    return H             // H contains the exact top-k, not yet in output order
```

If a descending result is needed, extract the heap's elements and sort them separately; **do not** assume `for-each` over `PriorityQueue` gives sorted output.

### 2.2. Step-by-Step Trace

With `values = [5,1,9,4,7,2,8]`, `k=3`:

| New value | Decision | Three kept values (written ascending for clarity) | `peek()` |
|---|---|---|---:|
| `5` | Heap not full → add | `[5]` | 5 |
| `1` | Heap not full → add | `[1,5]` | 1 |
| `9` | Heap not full → add | `[1,5,9]` | 1 |
| `4` | `4>1` → replace 1 with 4 | `[4,5,9]` | 4 |
| `7` | `7>4` → replace 4 with 7 | `[5,7,9]` | 5 |
| `2` | `2<=5` → skip | `[5,7,9]` | 5 |
| `8` | `8>5` → replace 5 with 8 | `[7,8,9]` | 7 |

Finally, the exact group is `{7,8,9}`. If descending output is required, return `[9,8,7]`. The rows in the table **merely display kept elements in ascending order for readability**, not the internal storage order in the heap array.

Observe two properties:

- The heap **never exceeds `k` elements**, regardless of how long the stream is.
- Once the heap is full, **the `peek()` threshold is non-decreasing** over time when finding top-k largest: the root is replaced only when a larger value is found. This justifies skipping values below or equal to the threshold.

## 3. Java 17: Top-k Largest with Negative Numbers and Duplicates

Save as **TopKLargestDemo.java**:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public class TopKLargestDemo {
    static List<Integer> topKLargest(int[] values, int k) {
        Objects.requireNonNull(values, "values");

        if (k < 0 || k > values.length) {
            throw new IllegalArgumentException("Expected 0 <= k <= n");
        }
        if (k == 0) {
            return List.of();
        }

        // Min-heap: smallest element in the top-k group is at the root.
        PriorityQueue<Integer> heap = new PriorityQueue<>();

        for (int value : values) {
            if (heap.size() < k) {
                heap.offer(value);
            } else if (value > heap.peek()) {
                heap.poll();
                heap.offer(value);
            }
        }

        // Iterating PriorityQueue is NOT guaranteed to be sorted.
        List<Integer> result = new ArrayList<>(heap);
        result.sort(Comparator.reverseOrder());
        return result;
    }

    public static void main(String[] args) {
        int[] values = {4, 1, 9, 2, 8, 9, 3, 6};
        System.out.println("Top 4: " + topKLargest(values, 4));

        int[] mixed = {-4, -1, -7, -1, 3};
        System.out.println("Top 3: " + topKLargest(mixed, 3));
        System.out.println("Top 0: " + topKLargest(values, 0));
    }
}
```

Compile and run from the directory containing the file:

```bash
javac -encoding UTF-8 TopKLargestDemo.java
java TopKLargestDemo
```

Stdout:

```text
Top 4: [9, 9, 8, 6]
Top 3: [3, -1, -1]
Top 0: []
```

**Properties to understand:**

- `[9,9]` and `[-1,-1]` both preserve the **multiplicities** of selected values.
- The source array is **not modified**.
- For `k=0`, the method returns empty immediately without allocating a heap or reading elements.
- During selection, the heap holds at most `k` integers; sorting the final result creates a list of size `k` and takes extra time.
- `Objects.requireNonNull` rejects `null` arrays. A value `k>n` is explicitly rejected instead of silently returning fewer than k elements.
- Java boxes `int` into `Integer` in `PriorityQueue<Integer>`; object allocation and memory overhead matter in practice when processing very large streams.

### 3.1. Why Is `peek()` the k-th Largest Element?

Once at least `k` elements have been processed, the heap holds the exact **k largest elements in the prefix seen so far**, counting occurrences. Within that group, the smallest element is the **k-th largest value** of the prefix.

For example, the top 4 from `[4,1,9,2,8,9,3,6]` is `[9,9,8,6]`; the min-heap root is `6`, which is the fourth largest value.

If **only the k-th largest value is needed**, you can return `heap.peek()` after processing the entire array without sorting the result list; that eliminates the `O(k log k)` output sort. This requires `1 <= k <= n`. When `k=0`, the "0-th element" has no meaning.

### 3.2. Standalone Code for Finding k-th Largest

Save as **KthLargestDemo.java**:

```java
import java.util.PriorityQueue;

public class KthLargestDemo {
    static int kthLargest(int[] values, int k) {
        if (values == null || k < 1 || k > values.length) {
            throw new IllegalArgumentException("Expected 1 <= k <= n");
        }

        PriorityQueue<Integer> heap = new PriorityQueue<>();

        for (int value : values) {
            if (heap.size() < k) {
                heap.offer(value);
            } else if (value > heap.peek()) {
                heap.poll();
                heap.offer(value);
            }
        }
        return heap.peek();
    }

    public static void main(String[] args) {
        int[] values = {5, 2, 9, 1, 9, 3};
        System.out.println("3rd largest: " + kthLargest(values, 3));
        System.out.println("1st largest: " + kthLargest(values, 1));
        System.out.println("6th largest: " + kthLargest(values, 6));
    }
}
```

Run:

```bash
javac -encoding UTF-8 KthLargestDemo.java
java KthLargestDemo
```

Stdout:

```text
3rd largest: 5
1st largest: 9
6th largest: 1
```

**Note:** this is the **k-th largest value counting duplicates**. With `[9,9,5]`, the 2nd largest element is `9`, not `5`. If the problem asks for the k-th largest **distinct** element, change the specification and duplicate handling.

## 4. Proving Correctness via Invariant

We must prove not only that the heap has size `k`, but also that **the remaining elements are indeed the k largest values**.

Let `S_t` be the **multiset** of the first `t` input elements and `H_t` be the multiset of heap elements after reading `t` elements. Statement:

> After `t` elements, `H_t` contains the exact `min(t,k)` largest values of `S_t`, counting multiplicities; if ties occur at the boundary, copies with the same value are treated as equivalent in key.

### 4.1. Base Case

For `t=0`, both `S_0` and the heap are empty, so the statement holds. If `k=0`, the heap is always empty, matching the top-0 definition.

### 4.2. While the Heap Is Not Full

If `t<k`, the heap holds all `t` values read so far. The new value `x` is added, so the heap holds all `t+1` initial elements; that is `min(t+1,k)=t+1` largest values that can be kept.

### 4.3. When the Heap Is Full

Assume the heap holds the exact top-k of `S_t`, and `r=peek(H_t)` is the smallest value in the group.

- If **`x<=r`**, `S_t ∪ {x}` already has at least `k` elements greater than or equal to `r`, so `x` cannot improve the top-k **values**. Keeping the heap unchanged still yields the right multiset of k largest values. If `x=r`, the **identity** of the boundary copy could differ, yet the value multiset does not change.
- If **`x>r`**, the new element `x` is better than the worst element currently kept. Replacing **one** copy of `r` with `x` produces the exact top-k of `S_t ∪ {x}`: all other elements in the heap were already no worse than `r`, while previously evicted elements were no larger than the old threshold. Thus no previously evicted element ever needs to be brought back.

The statement is preserved at every step. After `n` elements, the heap contains the exact top-k of the whole input. **The final sorting step only changes order**, neither adding nor losing elements.

### 4.4. Termination

The `for` loop reads each element exactly once. Every `offer`, `poll`, and `peek` on a finite heap terminates. Heap memory never exceeds `k`; sifting up/down traverses height `O(log(k+1))`. Hence the algorithm terminates for every finite valid array.

**Lesson on invariants:** the min-heap structure itself only guarantees the root is the smallest element **inside the heap**, not that the heap is the top-k of **all input**. To prove selection is correct, you must add the invariant on the k largest seen elements and explain both `x<=r` and `x>r` cases.

## 5. Top-k Smallest: Reversing the Heap Direction

When keeping the **k smallest values**, the easiest element to evict from the group is the **largest**. Use a **size-k max-heap**:

- If the heap is not full, add the new element.
- If full and `x < heap.peek()`, evict the **largest** value in the group and add `x`.
- If `x >= heap.peek()`, skip.
- To return an ascending list, sort the `k` kept elements separately.

Save as **TopKSmallestDemo.java**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public class TopKSmallestDemo {
    static List<Integer> topKSmallest(int[] values, int k) {
        Objects.requireNonNull(values, "values");
        if (k < 0 || k > values.length) {
            throw new IllegalArgumentException("Expected 0 <= k <= n");
        }

        // Max-heap: root is the LARGEST element currently kept.
        PriorityQueue<Integer> heap =
                new PriorityQueue<>(Comparator.reverseOrder());

        for (int value : values) {
            if (heap.size() < k) {
                heap.offer(value);
            } else if (k > 0 && value < heap.peek()) {
                heap.poll();
                heap.offer(value);
            }
        }

        List<Integer> result = new ArrayList<>(heap);
        Collections.sort(result);
        return result;
    }

    public static void main(String[] args) {
        int[] values = {7, -3, 2, 2, 10, 0, -3, 9};

        System.out.println("Smallest 3: " + topKSmallest(values, 3));
        System.out.println("Smallest 1: " + topKSmallest(values, 1));
        System.out.println("Smallest 0: " + topKSmallest(values, 0));
    }
}
```

Run:

```bash
javac -encoding UTF-8 TopKSmallestDemo.java
java TopKSmallestDemo
```

Stdout:

```text
Smallest 3: [-3, -3, 0]
Smallest 1: [-3]
Smallest 0: []
```

The `k > 0` check in the comparison branch avoids calling `peek()` on an empty heap when `k=0`. This is an alternative style to the **early return** in the top-k largest example.

If only the **k-th smallest element** is needed, once the heap has k elements `heap.peek()` is the largest value **among the k smallest values**, i.e., the k-th smallest element. The inductive proof mirrors top-k largest, simply reversing the inequalities and the heap type.

## 6. Top-k Records When Scores Tie

With `int[]`, equal values have no separate identity. With real-world data — players, transactions, search results, events — **two records with the same score are not necessarily freely interchangeable**.

Suppose the problem requires:

1. **Higher score is better**.
2. On tied scores, **earlier arrival is better**.
3. Output sorted by score descending, then arrival time ascending.

We need a **total, consistent ordering** to identify which record is "worst" at the heap root.

Let `arrival` be a strictly increasing, unique arrival index. In a **min-heap of the k best records**, the comparator puts **worse first**:

- Smaller `score` comes first;
- When `score` is equal, **larger** `arrival` (arrived later) comes first.

When a new record arrives, replace the root only if the comparator indicates the new record is **better** than the root. If completely equivalent under the ordering rule, keep the old record to avoid pointless updates.

### 6.1. Java 17: Deterministic Choice at the Tie Boundary

Save as **TopKRecordsDemo.java**:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public class TopKRecordsDemo {
    record Item(String id, int score, int arrival) {
        @Override
        public String toString() {
            return id + ":" + score;
        }
    }

    static List<Item> topK(Item[] items, int k) {
        Objects.requireNonNull(items, "items");
        if (k < 0 || k > items.length) {
            throw new IllegalArgumentException("Expected 0 <= k <= n");
        }
        if (k == 0) {
            return List.of();
        }

        // Worst first: lower score; on tie, later arrival.
        Comparator<Item> worstFirst = (a, b) -> {
            int cmp = Integer.compare(a.score(), b.score());
            if (cmp != 0) {
                return cmp;
            }
            return Integer.compare(b.arrival(), a.arrival());
        };

        PriorityQueue<Item> heap = new PriorityQueue<>(worstFirst);
        for (Item item : items) {
            Objects.requireNonNull(item, "item");
            if (heap.size() < k) {
                heap.offer(item);
            } else if (worstFirst.compare(item, heap.peek()) > 0) {
                heap.poll();
                heap.offer(item);
            }
        }

        List<Item> result = new ArrayList<>(heap);
        result.sort(worstFirst.reversed()); // Score desc; earlier arrival first.
        return result;
    }

    public static void main(String[] args) {
        Item[] events = {
            new Item("A", 90, 0),
            new Item("B", 95, 1),
            new Item("C", 90, 2),
            new Item("D", 95, 3),
            new Item("E", 88, 4)
        };
        System.out.println("Top 3: " + topK(events, 3));

        Item[] ties = {
            new Item("A", 10, 0),
            new Item("B", 10, 1),
            new Item("C", 10, 2)
        };
        System.out.println("Top 2 ties: " + topK(ties, 2));
    }
}
```

Run:

```bash
javac -encoding UTF-8 TopKRecordsDemo.java
java TopKRecordsDemo
```

Stdout:

```text
Top 3: [B:95, D:95, A:90]
Top 2 ties: [A:10, B:10]
```

**Why is A kept instead of C in the first top 3?** Both records have score `90`, but A arrived at `0`, earlier than C at `2`. Under the tie rule, A is better than C. In the second example, the top 2 all have score `10`, so the two earliest arrivals A and B are chosen.

**Preconditions of the code:** `arrival` must accurately reflect arrival order and be **unique** per record; the list must not contain `null`. If users can alter `arrival` or timestamps can collide, add a final tie-breaker key (unique ID) to form a deterministic order. The comparator uses `Integer.compare`, not `a.score()-b.score()`, because subtraction can overflow at `Integer.MIN_VALUE` or `Integer.MAX_VALUE`.

**Subtle point:** "stable" in **full sorting** means not inverting equal-key elements. In **top-k selection**, you must first clearly define **who gets picked when tied right at the k boundary**; merely requiring a stable output sort does not determine which record was evicted. The earlier-arrival-first rule makes selection deterministic.

### 6.2. When the Problem Asks to "Take Everyone Tied at the Threshold"

Not every problem requires **exactly k records**. If asked for "all records with score **at least equal to** the k-th rank score," the result count can **exceed k** when multiple entries tie at the threshold.

A heap holding only k records suffices to **find the score threshold**, but returning **all** threshold-tied records requires a way to retain/replay source data or keep extra equal-threshold records. On a single-pass stream, needing to output all tied records can force memory usage beyond `O(k)`, or require a second pass. Never claim a fixed-k-element algorithm solves the "include all threshold ties" variant by itself.

## 7. Streaming Top-k: No Need to Retain the Entire Stream

For event logs, transactions, sensors, or scores arriving over time, `n` is often unknown beforehand and storing everything is undesirable. A size-k min-heap can update **as soon as each value arrives**.

Operating characteristics:

- Heap memory stays `O(k)` even after reading millions of elements.
- Each new value only needs `peek`, `poll`, `offer`, without re-sorting the entire history.
- After reading `t` elements, the tracker holds the `min(t,k)` largest values seen so far.
- Before reading at least k items, `peek()` is merely the smallest value **seen so far**, and cannot yet be called the "k-th largest element" of the stream.
- Whenever a **sorted list** must be displayed, create a snapshot and sort the k elements separately. Doing this after **every offer** can make output cost huge; take snapshots only when needed.

### 7.1. Java 17: Incrementally Updated Tracker

Save as **TopKStreamingDemo.java**:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class TopKStreamingDemo {
    static final class TopKTracker {
        private final int limit;
        private final PriorityQueue<Integer> heap =
                new PriorityQueue<>();

        TopKTracker(int limit) {
            if (limit < 0) {
                throw new IllegalArgumentException("Negative limit");
            }
            this.limit = limit;
        }

        void offer(int value) {
            if (limit == 0) {
                return;
            }
            if (heap.size() < limit) {
                heap.offer(value);
            } else if (value > heap.peek()) {
                heap.poll();
                heap.offer(value);
            }
        }

        List<Integer> snapshotDescending() {
            List<Integer> result = new ArrayList<>(heap);
            result.sort(Comparator.reverseOrder());
            return result;
        }
    }

    public static void main(String[] args) {
        TopKTracker tracker = new TopKTracker(3);

        for (int value : new int[]{5, 1, 7}) {
            tracker.offer(value);
        }
        System.out.println("After 3: " + tracker.snapshotDescending());

        for (int value : new int[]{4, 9, -2}) {
            tracker.offer(value);
        }
        System.out.println("After 6: " + tracker.snapshotDescending());

        TopKTracker empty = new TopKTracker(0);
        empty.offer(99);
        System.out.println("Limit 0: " + empty.snapshotDescending());
    }
}
```

Run:

```bash
javac -encoding UTF-8 TopKStreamingDemo.java
java TopKStreamingDemo
```

Stdout:

```text
After 3: [7, 5, 1]
After 6: [9, 7, 5]
Limit 0: []
```

**Meaning:** before processing `4,9,-2`, the top 3 was `[7,5,1]`. `4` replaced `1`, `9` replaced `4`, and `-2` was skipped. The final result accurately keeps `[9,7,5]` without storing all six numbers.

**Limitation:** this tracker handles **append-only streams**; it does not automatically support deleting historical elements or **sliding windows**. When a large value expires from a window, a previously skipped value may need to re-enter; a standard top-k heap no longer retains it. Top-k over a sliding window requires a different design (e.g., multisets/tree structures and expiration tracking).

**Concurrency note:** `PriorityQueue` is not designed for concurrent modification across threads without synchronization. If multiple threads call `offer` or `snapshotDescending`, guard the state with a lock or process events on a single owning thread; do not assume thread safety from using a standard Java class.

## 8. Complexity Analysis and Practical Cost

Let `n` be total input elements and `k` be the heap bound (`0<=k<=n` for static arrays).

### 8.1. Cost of Maintaining the Heap

The heap holds **at most k** elements:

- `peek()` reads the root in `O(1)`.
- `offer()`/`poll()` have worst-case bound `O(log(k+1))` for heap size not exceeding k.
- Each new element is examined once; when replacement is needed, there is at most one `poll` and one `offer`.

Thus maintaining top-k costs **`O(n log(k+1))`** for `k>=1`, which for `k=1` becomes `O(n)` since log 2 is constant. The `k=0` case returns immediately: `O(1)` time after parameter validation. If extra input validation passes exist, add their cost.

Working memory is **`O(k)`** for the heap, excluding the source array. With `PriorityQueue<Integer>`, besides `k` references there are boxed `Integer` objects; Big-O remains `O(k)`, though memory/allocation constants are worth considering.

### 8.2. If an Ordered Top-k List Is Needed

Copying the heap and sorting `k` elements takes **`O(k log(k+1))` time** and **`O(k)` output space**. Total:

`O(n log(k+1) + k log(k+1))`.

When `k<=n`, this bound is commonly simplified to `O(n log(k+1))`; keeping the two terms separate clarifies cost when snapshots are taken repeatedly. If **only the k-th largest value** is needed, skip the output sort and read `peek()` after the final pass in `O(1)`.

### 8.3. Edge Cases

| Case | Behavior | Cost |
|---|---|---|
| `k=0` | Return empty / keep nothing | `O(1)` if early return |
| `k=1` | Keep only max or min seen | `O(n)` time, `O(1)` space |
| `1<k<<n` | Small heap, many elements skipped | Good choice for huge data |
| `k=n` | Keep all elements | `O(n)` heap space; `O(n log n)` via element-by-element insertion |
| `k>n` | Example array API errors | Other specs may define "up to k" |
| Many equal keys | Must clarify duplicate counting and tie rules | Different copy of equal value may be kept |

`PriorityQueue` grows its backing array as items are `offer`ed, yet the retained count is bounded by k. If a stream runs indefinitely, cumulative time grows with events, while only **state memory** stays bounded.

### 8.4. When k Is Very Small or Very Large

- `k=1`: a single `best` variable suffices without creating a heap; compare each element against `best`.
- `k` orders of magnitude smaller than `n`: a bounded heap avoids a full sort and benefits streaming.
- `k≈n`: space nears `O(n)` and time `O(n log n)`; full sorting can be simpler or have better constants.
- `k` too large for RAM: a heap works no magic; `O(k)` may still exceed RAM. Out-of-core selection or multi-pass techniques may be needed depending on constraints.

## 9. Comparing Top-k Heap with Sort and Quickselect

| Method | How top-k is obtained | Typical time | Memory / suitability |
|---|---|---|---|
| **Full sort** | Sort all `n`, take first/last `k` | `O(n log n)` with suitable comparison sort | Simple, sorted result already available |
| **Bounded-k heap** | Keep k best while scanning | `O(n log(k+1))`, plus sort k if needed | **`O(k)`**, supports streaming |
| **Quickselect / partition** | Find rank-k boundary, split groups | Expected `O(n)` with random pivot/suitable distribution; simple versions can be `O(n²)` worst-case | Typically in-place on array; not online like heap |
| **Heapify all n** | Extract k largest from max-heap | Heapify `O(n)` + k extractions `O(k log n)` | Requires holding/mutating n elements |
| **Counting / key distribution** | Count directly over small key domain | Depends on domain size `K` | Good when key domain is small and known |

**Distinguish operations:** quickselect usually only guarantees **partitioning** so the top-k group sits on the right side, **not yet ordered inside the group**. If ordered top-k output is required, sorting the `k` selected elements adds `O(k log k)` in the comparison model.

If only the k-th threshold is needed and the whole array is already in memory, quickselect can beat a heap when its assumptions and cost model are acceptable. If a data stream is too large to hold, a bounded-k heap has a clear structural advantage: **single-pass processing, O(k) working space**.

**Do not confuse with k-way merge:** merging `k` sorted sequences also uses a size-k heap, where each heap entry is the **head of one source**, used to pick the next smallest across **multiple sources**; this lesson uses a heap to **retain the k best candidates** among elements seen so far. Same data structure, different invariants and meaning of k.

## 10. Variants and Input Rules

### 10.1. "Top k Elements" vs. "Top k Distinct Values"

Example `[10,10,8,7]`:

```text
Top 2 by occurrence:   [10,10]
Top 2 distinct:        [10,8]
2nd largest value:     10
2nd largest distinct:  8
```

For **distinct** top-k, avoid storing two copies of the same value. You can pair a heap with a set of currently selected values; if full-data statistics or frequencies are needed, another tracking structure is required. Re-prove the invariant over the **set of distinct values**, rather than copying a multiset proof when multiplicities are no longer counted.

A `HashSet` recording **every distinct value ever seen** can use `O(u)` space for `u` distinct input values, no longer `O(k)` just because the heap is bounded by k. If keeping a set synced only with values **currently in the heap**, update the set accurately on `poll()` and `offer()` and check duplicates before inserting.

### 10.2. Top-k by Composite Score

If "better" is defined across multiple fields such as `(score DESC, timestamp ASC, id ASC)`, write **one consistent comparator** matching that priority order. The heap needs the reverse comparator, putting the **worst** candidate at the root; when outputting, reverse the order.

For floating-point scores, specify handling of `NaN`, `Infinity`, negative zero, and positive zero; use a standard comparator like `Double.compare` with clear business policy instead of subtracting floats and casting to `int`.

### 10.3. Top-k by Distance Metric

"k closest points to the origin" problems typically use a **max-heap** holding the k smallest distances, but be careful computing `x*x + y*y`: in `int`, squaring can overflow. If coordinates fit, cast to `long` before multiplying (`(long)x*x`); if values exceed `long`, use appropriate numeric types/comparisons. Square roots are usually unnecessary because comparing squared distances preserves non-negative distance order.

### 10.4. Top-k by Frequency

For "k most frequent values," **count frequencies first** using `Map<Value,Integer>` and then select the k `(value,count)` pairs with highest counts using a min-heap. Total algorithm space can be `O(u+k)` for `u` distinct values, not `O(k)` if the counting map stores all `u` frequencies. Heavy hitters on massive streams use different approximate algorithms and bounds; do not label approximate output exact top-k without guarantees.

### 10.5. Top-k over Time / Sliding Window

If a problem says "top-k in the **last 10 minutes**" or "top-k of the **latest w elements**," state must track expirations. A bounded-k heap keeping only the best elements **from the start of the stream** is insufficient if the largest element expires and a previously discarded element becomes relevant. You need a structure tracking all active window elements, deletion/lazy deletion, or balanced structures managing two groups. Space can then depend on `w`, not just k.

## 11. Common Mistakes When Using `PriorityQueue`

### Mistake 1: Using a max-heap to keep top-k largest

A max-heap of k elements keeps the **largest** at the root. Evicting the root when exceeding k removes the best element, producing the wrong set. **Top-k largest needs a min-heap** to evict the **smallest** in the group.

### Mistake 2: Not bounding the size

If you `offer` all n elements and then `poll` k elements, the heap grows to `O(n)` and loses the `O(k)` space advantage. This may yield the right answer in some variants, yet **fails** the bounded-heap requirement.

### Mistake 3: Assuming `PriorityQueue` is completely sorted

A heap only guarantees the highest-priority element at `peek()`/`poll()`. Iterators, `toArray()`, and `new ArrayList<>(heap)` have **no guaranteed sorted order**. For a descending/ascending list, sort a copy or `poll` repeatedly in the appropriate order.

### Mistake 4: Missing a tie-breaking policy at the threshold

With plain numbers, keeping any copy yields the same value multiset. With records, picking different identities at the k boundary makes results vary across runs. Use secondary keys like `arrival` or unique ID for a deterministic comparator.

### Mistake 5: Not checking `k=0`

If the heap is empty, `peek()` returns `null`, and unboxing to compare with `int` throws `NullPointerException`. Return empty early or guard with `k>0` before reading the root.

### Mistake 6: Not defining `k>n` or `k<0`

An API may throw, take at most available elements, or wait until the stream reaches k; each can be valid for different problems. Make the **contract explicit** rather than guessing silently.

### Mistake 7: Comparing via subtraction

Do not write `return a.score()-b.score()` to compare arbitrary `int` values, as overflow can break transitivity. Use `Integer.compare`, `Comparator.comparingInt`, or `Comparator.reverseOrder()`.

### Mistake 8: Confusing output order with internal priority order

A top-k largest min-heap has the **k-th largest** element at its root, not the 1st largest. To print top-k descending, sort a copy first; repeatedly `poll`ing a min-heap yields elements from smallest to largest within the selected group.

### Mistake 9: Misstating space because of output sorting

Heap state holds `O(k)` elements, while `snapshot` allocates an `O(k)` list and sorts in `O(k log k)`. Saving all snapshots over time can grow total memory well past `O(k)`.

### Mistake 10: Treating a bounded heap as an arbitrary-deletion structure

`PriorityQueue.remove(Object)` does not remove an arbitrary element in the same complexity as `poll()`; in Java finding the element to remove can take linear time in heap size. For sliding windows or mutable scores, use proper indexing or lazy deletion.

### Mistake 11: Using a comparator whose keys mutate over time

A heap relies on consistent ordering. If an object's `score` mutates after insertion, the heap invariant can break because `PriorityQueue` does not re-heapify automatically. Remove, update, and re-insert properly, or store immutable records/keys.

### Mistake 12: Confusing exact and approximate problems

"Top-k" ordinarily means exact over the entire input. If using streaming sketches/estimates (such as heavy hitters), state error bounds and guarantees explicitly. Do not label approximate results as exact without proof.

## 12. Purposeful Testing

| Sequence | k | Sorted top-k largest | Purpose |
|---|---:|---|---|
| `[7,2,9,4,9,1,6]` | 3 | `[9,9,7]` | Keep duplicates; k-th largest threshold is 7 |
| `[5]` | 1 | `[5]` | Single element |
| `[5]` | 0 | `[]` | Must not call `peek()` on empty heap |
| `[-9,-1,-5]` | 2 | `[-1,-5]` | All negative numbers |
| `[3,3,3,3]` | 2 | `[3,3]` | All equal |
| `[1,2,3,4]` | 4 | `[4,3,2,1]` | `k=n`, no dropped elements |
| `[]` | 0 | `[]` | Empty input |
| `[1,2]` | 3 | Error per static API | Invalid `k>n` |

For **top-k smallest**, cross-check against sorting the whole input ascending and taking the first `k` values. For **top-k largest**, compare against sorting descending and taking the first k elements. This is a solid **test oracle** for small and random inputs, even though not optimal for large inputs.

Also check:

- Data with many values equal to the threshold.
- Sizes `k=1`, `k=n`, `k=0`, and empty input.
- `Integer.MIN_VALUE` and `Integer.MAX_VALUE` when comparators use integers.
- Records tied on score with different arrival orders, verifying the right **identities are retained**.
- Ensuring the heap never holds more than k elements.
- Comparing **multiset** results: frequencies of each value in top-k must match sorting and taking k elements.

## 13. Practice Exercises with Answers

### Exercise 1 — Tracing a Min-Heap

Given `a=[10,3,8,12,1,9,6]`, `k=3`. After each element, write the top-3 group kept and the threshold.

**Sample answer (group written ascending):**

```text
10  -> [10]       threshold 10
3   -> [3,10]     threshold 3
8   -> [3,8,10]   threshold 3
12  -> [8,10,12]  threshold 8
1   -> [8,10,12]  threshold 8
9   -> [9,10,12]  threshold 9
6   -> [9,10,12]  threshold 9
```

Final top-3 in descending order is `[12,10,9]`.

### Exercise 2 — Choosing the Right Heap Type

To retain the 5 **smallest values** of a stream millions of numbers long, which heap puts the fastest-to-evict element at the root?

**Answer:** a size-5 **max-heap**. The root is the **largest among the 5 smallest kept values**; replace only if a new value is smaller than the root.

### Exercise 3 — k-th Value and Duplicates

Sequence `[8,8,8,5,3]`, `k=3`. What is the 3rd largest value? What are the 3 largest distinct values?

**Answer:** 3rd largest by occurrence is `8`; the 3 largest **distinct** values are `[8,5,3]`. The two requirements cannot share an unchanged specification.

### Exercise 4 — Record Tie-Breaking Rule

Three records share score `90`: `(A,arrival=1)`, `(B,arrival=2)`, `(C,arrival=3)`. If `k=2` and ties favor earlier arrivals, who is selected?

**Answer:** A and B. The heap comparator puts **B or C (depending on the kept pair)** at the root by larger `arrival`; when C arrives, C is worse than B so it cannot replace it. After sorting output, order is A then B.

### Exercise 5 — Resource Analysis

Given `n=10^7`, `k=20`, needing only the 20 largest values on a stream.

**Answer:** a min-heap holding at most 20 values processes in `O(n log(21))` heap operations and `O(20)` state space, instead of holding all `10^7` values in RAM just to sort. If descending top-20 output is required, sorting 20 values is negligible compared to reading the stream.

### Exercise 6 — Sliding Window

Find the top-2 values among the **latest three elements**. Why is an append-only top-k heap as shown above insufficient?

**Answer:** when a large value expires from the window, previously skipped values **still inside the window** may need to enter the top-2. The heap only saves the two best values of all history, not enough window candidates to recover.

### Exercise 7 — Comparing Quickselect and Heap

A large array already fits entirely in RAM, and we need the k-th largest threshold **once**, without keeping a top-k list for ongoing queries. Why is quickselect worth considering?

**Answer:** quickselect has expected `O(n)` time with proper pivot selection and can partition in-place in the array; top-k heap takes `O(n log(k+1))` and holds `O(k)` elements. In return, quickselect is not directly a **streaming** algorithm, may mutate the array, and a naive implementation has an `O(n²)` worst case.

## 14. Implementation Checklist

Before writing top-k code, determine:

1. **What does "best" mean?** Largest, smallest, multi-field score, or distance?
2. **Are duplicates counted?** k values by occurrence or k distinct values?
3. **How are ties at the k boundary handled?** Any record, earlier arrival, smaller ID, or all records at the threshold?
4. **Does the output need to be ordered?** Only k-th or a sorted list? A heap does not yield sorted iteration by itself.
5. **Where does the data live?** Static array, single-pass stream, or sliding window with deletions?
6. **Is k valid?** Handle `k=0`, `k=1`, `k=n`, `k>n`, `n=0` per contract.
7. **Which heap?** Top-k largest → min-heap; top-k smallest → max-heap.
8. **Is the comparator safe?** Avoid overflowing integer subtraction; enforce consistent ordering, with keys inside the heap never silently mutated.
9. **Memory and time bounds?** Use an `O(k)` heap to avoid storing the full stream; add output sorting cost if applicable.
10. **Is the invariant proven?** After each prefix, the heap holds the exact `min(k,t)` best elements seen so far; the root is the worst in the group; replace only when a new candidate is better.

**Takeaway:** a **bounded-size heap** does not sort every element. It retains **the exact k best candidates seen so far**, placing the **worst candidate in the group** at the root for fast eviction whenever a better element arrives. This is especially effective when **k is small, n is large, or data arrives incrementally**. Applying it properly requires specifying **order, duplicates, tie-breaking at the k boundary**, and separating **selection** work from **output sorting** work.