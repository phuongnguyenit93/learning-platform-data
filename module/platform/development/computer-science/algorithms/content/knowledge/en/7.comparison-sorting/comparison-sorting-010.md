# Heapsort and Element Selection via Heap

## 1. The Problem and Role of a Heap

When processing a collection of elements, two closely related yet distinct needs often arise:

1. **Full sorting:** arranging `n` elements in ascending or descending order.
2. **Order-based selection:** finding the k-th smallest/largest element, keeping the top-k largest elements, or repeatedly extracting the highest-priority element.

A **heap** is a data structure that provides fast access to an extremum without keeping the entire collection sorted. From the same heap concept, we get:

- **Heapsort:** build a max-heap on the array and repeatedly move the largest element to the end to sort ascending; worst-case complexity O(n log n), auxiliary memory O(1) with an in-place implementation.
- **Heap-based selection:** maintain a min-heap of size `k` to find the k-th largest or top-k largest elements without sorting all `n` elements; typically O(n log(k+1)) time and O(k) space.
- **Extracting k largest elements from a max-heap:** build the heap in O(n), then extract the maximum `k` times in O(k log n); useful when operating directly on a mutable array.

Key distinction: **a heap is not a sorted array**. It guarantees only the parent–child relation, not any ordering among siblings or elements at the same level.

## 2. Binary Heap: Structure and Invariant

A binary heap is a **complete binary tree**: every level except possibly the last is completely filled, and nodes on the last level are filled from left to right. This allows storing nodes contiguously in an array without node objects or pointers.

With 0-based array indexing, a node at index `i` has:

~~~text
parent(i) = (i - 1) / 2          (i > 0)
left(i)   = 2 * i + 1
right(i)  = 2 * i + 2
~~~

Child indices are valid only if strictly less than the active heap size.

A **max-heap** maintains the invariant `a[parent] ≥ a[child]` for every parent–child edge; hence the largest element sits at `a[0]`. A **min-heap** uses the opposite direction, `parent ≤ child`, placing the smallest element at the root. Both invariants allow duplicate values.

For example, `[9, 7, 8, 2, 4, 5]` is a max-heap:

~~~text
            9
          /   \
         7     8
        / \   /
       2   4 5
~~~

However, `[9, 7, 8, 2, 4, 5]` is **not** ascending or descending. The second array element is not necessarily the second largest: the root's two children can appear in any order relative to each other. Only when the root is removed and the heap property is restored does the new root become the maximum of the remaining elements.

### Core Operations

| Operation | Meaning | Cost for Heap of `n` Elements |
| --- | --- | --- |
| peek | View extremum at root without removing | O(1) |
| offer/insert | Append node at end and sift-up | O(log n) |
| poll/extract | Remove root, move last element to root, then sift-down | O(log n) |
| sift-down | Restore heap property when a subtree's root may violate it | O(log n) |
| bottom-up build heap | Turn an arbitrary array into a heap | O(n) |
| search arbitrary value | Cannot exploit global order | O(n) in the general case |

Logarithmic cost comes from the O(log n) height of a complete tree. Reading only the extremum in O(1) differs fundamentally from searching for an arbitrary key, which a heap does not speed up.

## 3. Two Adjustment Operations: Sift-Up and Sift-Down

### Sift-Up on Insertion

To insert `x` into a dynamic heap, append `x` at the last slot. If it violates its parent's relation, swap with the parent; repeat until valid or reaching the root.

- Min-heap: sift up while `x` is smaller than its parent.
- Max-heap: sift up while `x` is larger than its parent.
- If `x` travels the full height of the heap, it takes O(log n) comparisons/swaps.

For max-heap `[9, 7, 8, 2, 4, 5]`, appending 10 gives `[9, 7, 8, 2, 4, 5, 10]`. Comparing 10 with parent 8 swaps to `[9, 7, 10, 2, 4, 5, 8]`; swapping with 9 yields `[10, 7, 9, 2, 4, 5, 8]`, a valid max-heap.

### Sift-Down on Extraction or Heap Construction

If a subtree's root may be smaller than a child (for a max-heap), pick **the larger child** and swap with the root if needed. Then repeat at the new position. Choosing the larger child is mandatory: picking the smaller child could leave the root smaller than the other child, breaking the max-heap invariant.

For max-heap `[10, 7, 9, 2, 4, 5, 8]`, extract 10 and move 8 to the root: `[8, 7, 9, 2, 4, 5]`. Compare root 8 with children 7 and 9, swap with 9: `[9, 7, 8, 2, 4, 5]`, restoring the max-heap.

### Precondition for Sift-Down

Sift-down works when **the subtrees below the inspected node are already valid heaps**. It fixes a potentially misplaced root while the rest of each subtree is already valid; this underpins bottom-up heap construction.

In a 0-based array, nodes from `n/2` to `n-1` are leaves, trivially satisfying the heap property. We only process internal parent nodes in order:

~~~text
for i = floor(n / 2) - 1 down to 0:
    siftDown(a, i, n)
~~~

Each step restores the heap at a subtree after both subtrees below it have already been built. Finishing at `i=0` turns the entire array into a max-heap.

## 4. Why Is Bottom-Up Build-Heap O(n) Instead of O(n log n)?

Each individual sift-down takes at most O(log n), yet not every node travels many levels:

- Roughly half of the nodes are **leaves**, needing zero moves.
- Roughly a quarter sit one level above leaves, moving at most about one level.
- Only very few nodes near the root can travel O(log n) levels.

Grouping by height `h`, total work is roughly:

~~~text
O(n * (1/2^1 * 0 + 1/2^2 * 1 + 1/2^3 * 2 + ...))
= O(n * sum(h / 2^h))
= O(n)
~~~

The series in `h` converges to a constant, so building a heap bottom-up via sift-down takes **O(n)**. Conversely, building a heap by inserting elements one by one can take O(n log n).

This distinction matters when analyzing heapsort: the full process is **O(n) to build the heap + O(n log n) to extract extrema**, not O(n log n) for the bottom-up build phase itself.

Example with `[4, 1, 7, 3, 8, 5]`, `n=6`:

~~~text
Initial:           [4, 1, 7, 3, 8, 5]
siftDown at i=2:   [4, 1, 7, 3, 8, 5]   (7 >= 5)
siftDown at i=1:   [4, 8, 7, 3, 1, 5]   (1 swapped with 8)
siftDown at i=0:   [8, 4, 7, 3, 1, 5]   (4 swapped with 8)
~~~

The final array is a max-heap: 8 at the root, children 4 and 7, and all children no greater than their respective parents.

## 5. Ascending Heapsort: Step-by-Step and Invariant

Ascending heapsort uses a **max-heap**. Using a min-heap and moving the minimum to the end with the same procedure produces descending order.

Procedure:

1. Build a max-heap over all `n` elements in O(n).
2. Swap `a[0]` (heap maximum) with `a[end]`, the last element of the active heap region.
3. Shrink the heap size to `end`: `a[end]` is now in its final sorted position.
4. Sift-down from the root within `[0,end)` to restore the max-heap.
5. Repeat until the heap region has only one element left.

Pseudocode:

~~~text
heapSort(a):
    n = length(a)
    for i = floor(n/2) - 1 down to 0:
        siftDownMax(a, i, n)

    for end = n - 1 down to 1:
        swap(a[0], a[end])
        siftDownMax(a, 0, end)
~~~

In the second loop, **`end` is the index of the element just placed at the back**, and the new heap size is `end`; touch only indices `0..end-1`. Never keep sifting down across all `n` elements or you will corrupt the sorted suffix.

### Invariant of the Extraction Phase

At the start of each iteration, the array is split into two segments:

- **Prefix `[0,end]`** (closed range before swapping) is a max-heap.
- **Suffix `(end,n)`** is sorted ascending and holds the extracted largest elements; every suffix element is no smaller than any element remaining in the heap.

Swapping moves the prefix's largest element to `end`, putting it at its right spot in the final suffix. After shrinking the heap, sift-down restores the invariant inside the prefix; the suffix stays untouched. After `n-1` passes, the entire array is ascending.

### Complexity Analysis

- Build max-heap: O(n).
- `n-1` extractions; each performs an O(1) swap and an O(log n) sift-down.
- Total time: **O(n log n) in the worst case** for sufficiently large `n`; the heap structure is insensitive to whether input was already sorted or not.
- Auxiliary memory: **O(1)** when mutating the input array with iterative sift-down, as in the example below. If cloning the array to preserve original data, the copy takes O(n), so the caller's overall operation is no longer O(1).
- Stability: **unstable**. Equal-key elements can change relative arrival order via long-distance swaps.

Heapsort provides a strong worst-case time bound with no linear auxiliary array, yet in practice often suffers from poorer cache locality than some other sorts and performs many comparisons/swaps; **O(n log n)** does not guarantee it is always fastest for every `n`.

## 6. Selecting the k-th Largest Element via a Min-Heap of Size k

Given `n` values and an integer `k` with `1 ≤ k ≤ n`. If the whole sequence were sorted **descending**, the k-th largest element would sit at index `k-1`. Here, **duplicate values count according to multiplicity**, unless the problem specifies "k-th largest distinct."

Example sequence `[7, 1, 9, 3, 9, 2]`:

~~~text
Sorted descending: [9, 9, 7, 3, 2, 1]
k = 1: 9
k = 2: 9     (duplicates counted twice)
k = 3: 7
k = 4: 3
~~~

If only the k-th largest element is needed, sorting all `n` elements is unnecessary. Maintain a **min-heap of at most `k` elements**, representing the `k` largest values seen so far:

1. If the heap has fewer than `k` elements, insert `x`.
2. If the heap already has `k` elements and `x > heap.peek()`, remove the heap's smallest element and insert `x`.
3. If `x ≤ heap.peek()`, leave the heap unchanged.
4. Once all elements are scanned, **`heap.peek()` is the k-th largest value** (for `k≥1`).

Why use a **min-heap** to track the **largest** values? The root is the **smallest among the top-`k` largest elements chosen so far**, i.e., the weakest candidate to evict when a better candidate arrives. That eviction candidate is accessible in O(1).

### Selection Invariant

After inspecting `t` elements:

- If `t<k`, the heap contains the exact `t` elements seen.
- If `t≥k`, the multiset in the heap is the **`k` largest elements** among the `t` seen elements, counting duplicates.
- The root element is the smallest of those `k` selected elements.

When a new element `x` is no greater than the root, it cannot displace any member of the top-`k` group (since all heap elements are `≥` root). When `x` exceeds the root, evicting the root and inserting `x` preserves the exact `k` largest elements. The invariant holds after every step. After all `n` elements, the root is the k-th largest.

**Complexity:** `n` steps; each heap insertion or replacement takes O(log k) worst case, giving O(n log(k+1)) total; for `k=1`, this simplifies to tracking the max in O(n). Auxiliary space is O(k). Compared to full O(n log n) sorting, this pays off when `k` is much smaller than `n` or data arrives as a stream.

## 7. Retrieving Top-k Lists and Selection Variants

If you need **all `k` largest elements**, the same size-`k` min-heap works. However, `PriorityQueue` iteration order is **not ascending or descending**; to output results sorted descending, copy the `k` values into a list and sort in O(k log k).

- **Top-k largest, keeping duplicates:** min-heap of size `k`.
- **Top-k smallest, keeping duplicates:** max-heap of size `k`; evict the **largest** held element when seeing a smaller candidate.
- **k-th largest distinct element:** deduplicate first (e.g., `HashSet` or ordered set), then select over **distinct values**. Here `k` must be `≤` the count of distinct values.
- **Extracting k largest from a max-heap:** build-heap O(n), extract `k` times O(k log n), total O(n+k log n); typically mutates the array and suits small `k` when mutation is allowed.
- **Sort all then take k:** O(n log n) time; simple if the full sorted array is needed anyway.
- **Quickselect:** finds an order statistic in average O(n) time under suitable pivot selection, though basic versions have O(n²) worst case; if sorted top-k is needed, those `k` elements still need sorting. You cannot claim a heap is optimal for every `k`.

**Note on order and stability:** if two records share the same score yet carry IDs or arrival timestamps, top-k requirements may need an explicit tie-breaker. A heap comparing only by score will not preserve arrival order automatically; use a comparator on score plus a secondary key (such as initial sequence index) when deterministic results are required.

### When Is `k` Very Small or Very Large?

For `k=1`, a single O(n) scan with O(1) space finds the max; a heap is unnecessary unless requirements will grow. When `k` approaches `n`, a size-`k` heap holds nearly all data and performs many logarithmic operations; full sorting can be simpler. When `n` is huge and `k` is small, a size-`k` heap uses O(k) space and maintains candidates incrementally in a streaming pass.

## 8. Java 17+: Standalone Heapsort and Top-k Selection

The example uses an **`int[]` array** for in-place max-heap heapsort, and `PriorityQueue<Integer>` as a min-heap to select the `k` largest values. The array passed to `heapSort` is sorted in-place; the two selection functions **do not mutate** the input array.

Save as **`HeapSortSelectionDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class HeapSortSelectionDemo {

    // a[0..size-1] is the active heap region.
    // Both subtrees of root already satisfy the max-heap property.
    private static void siftDownMax(int[] a, int root, int size) {
        while (root < size / 2) {
            int child = 2 * root + 1; // Left child is guaranteed to exist.
            if (child + 1 < size && a[child + 1] > a[child]) {
                child++;               // Pick the larger child.
            }
            if (a[root] >= a[child]) {
                break;
            }
            swap(a, root, child);
            root = child;
        }
    }

    private static void swap(int[] a, int i, int j) {
        int temp = a[i];
        a[i] = a[j];
        a[j] = temp;
    }

    public static void heapSort(int[] a) {
        if (a == null) {
            throw new IllegalArgumentException("array must not be null");
        }

        int n = a.length;
        for (int i = n / 2 - 1; i >= 0; i--) {
            siftDownMax(a, i, n);
        }

        for (int end = n - 1; end > 0; end--) {
            swap(a, 0, end);
            siftDownMax(a, 0, end);
        }
    }

    // Call with 1 <= k <= a.length. Keeps the k largest values.
    private static PriorityQueue<Integer> largestKHeap(int[] a, int k) {
        PriorityQueue<Integer> minHeap = new PriorityQueue<>();

        for (int value : a) {
            if (minHeap.size() < k) {
                minHeap.offer(value);
            } else if (value > minHeap.peek()) {
                minHeap.poll();
                minHeap.offer(value);
            }
        }
        return minHeap;
    }

    public static int kthLargest(int[] a, int k) {
        if (a == null) {
            throw new IllegalArgumentException("array must not be null");
        }
        if (k < 1 || k > a.length) {
            throw new IllegalArgumentException("k must be in [1, length]");
        }
        return largestKHeap(a, k).peek();
    }

    public static List<Integer> topKLargestSorted(int[] a, int k) {
        if (a == null) {
            throw new IllegalArgumentException("array must not be null");
        }
        if (k < 0 || k > a.length) {
            throw new IllegalArgumentException("k must be in [0, length]");
        }
        if (k == 0) {
            return List.of();
        }

        List<Integer> result = new ArrayList<>(largestKHeap(a, k));
        result.sort(Comparator.reverseOrder());
        return result;
    }

    public static void main(String[] args) {
        int[] original = {7, 1, 9, 3, 9, 2};
        int[] sorted = original.clone();
        heapSort(sorted);

        System.out.println("sorted = " + Arrays.toString(sorted));
        System.out.println("original = " + Arrays.toString(original));
        System.out.println("third largest = " + kthLargest(original, 3));
        System.out.println("top 4 = " + topKLargestSorted(original, 4));
        System.out.println("top 0 = " + topKLargestSorted(original, 0));

        int[] negatives = {-5, -1, -8, -1};
        heapSort(negatives);
        System.out.println("negative sorted = " + Arrays.toString(negatives));

        try {
            kthLargest(original, 0);
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid k = " + ex.getMessage());
        }
    }
}
~~~

Compile and run with JDK 17 or later from the directory containing the file:

~~~bash
javac HeapSortSelectionDemo.java
java HeapSortSelectionDemo
~~~

**Exact stdout:**

```text
sorted = [1, 2, 3, 7, 9, 9]
original = [7, 1, 9, 3, 9, 2]
third largest = 7
top 4 = [9, 9, 7, 3]
top 0 = []
negative sorted = [-8, -5, -1, -1]
invalid k = k must be in [1, length]
```

### Correctness Analysis of the Implementation

- The `while` loop in `siftDownMax` executes only while `root` still has a left child. Testing `root < size / 2` is equivalent to `2*root+1 < size` for non-negative `size`, avoiding computing child indices when none exist; within this range, multiplication cannot overflow `int`.
- We compare both children and pick the larger one; if `a[root] ≥` larger child, the max-heap property at `root` already holds. Otherwise, swap and continue down the subtree that received the smaller element.
- The heap-build loop starts from the last parent `n/2-1`, turning all subtrees into max-heaps bottom-up. It handles `n=0` or `n=1` validly because `i` starts negative and skips the loop.
- The heapsort loop always moves the current prefix's maximum to `end` and shrinks the heap size, leaving the suffix untouched. Result is ascending, including negatives and duplicates.
- In `largestKHeap`, `minHeap.peek()` is the smallest value among current top-`k` candidates. It is called only when `k≥1`; `topKLargestSorted(k=0)` returns an empty list immediately, avoiding `peek` on an empty heap.
- Both `kthLargest` and `topKLargestSorted` count duplicate values by multiplicity. For `original`, the two `9`s lead the ranking, so the third largest is `7`; top-4 is `[9,9,7,3]`.
- `Comparator.reverseOrder()` uses valid comparison for `Integer`. If writing a custom integer comparator, use `Integer.compare(b,a)` instead of `b-a` to prevent overflow.

### Complexity of Each Function

| Function | Time | Auxiliary Space | Mutates Input Array? |
| --- | --- | --- | --- |
| `heapSort(a)` | O(n log n) | O(1) | Yes |
| `kthLargest(a,k)` | O(n log(k+1)) | O(k) | No |
| `topKLargestSorted(a,k)` | O(n log(k+1) + k log k) for `k≥1` | O(k) | No |

`main` uses `original.clone()`, incurring an O(n) copy just to print the original array intact. That is a cost of preserving the caller's source data, **not** internal auxiliary space of heapsort on a provided array.

## 9. Edge Cases and Input Contracts

| Case | Heapsort | Finding `kthLargest` / top-k |
| --- | --- | --- |
| Null array | Reject; e.g., throw `IllegalArgumentException` | Reject similarly |
| Empty array | Sorts into a valid empty array | `kthLargest` has no valid `k`; top-k with `k=0` gives `[]` |
| Single element | No swaps needed | `kthLargest(a,1)` returns that element |
| Negative numbers | Normal integer comparisons; still works | Min-heap/top-k still works |
| Duplicate elements | Preserves exact multiplicities | `kthLargest` counts by sorted position, does not deduplicate |
| `k=0` | Not applicable | `kthLargest` errors; `topKLargestSorted` returns `[]` |
| `k>n` or `k<0` | Not applicable | Input error |
| All values equal | Value output is right, yet ID order is unstable | k-th returns that value; for ID order, set a comparator |
| `Integer.MIN_VALUE`/`MAX_VALUE` | No addition/subtraction used for comparisons | Use direct comparison/`Integer.compare`; avoid `b-a` comparators |
| Must not mutate input | Clone first and heapsort the clone | Both heap selection functions here already leave the array untouched |

**Stability:** for `(score,id)` records, if two scores match and original `id` order must be preserved, standard heapsort does not preserve it. Stability does not matter for value-only `int[]`, yet matters when sorting records. Choose a stable algorithm or add an original-index tie-breaker rule if required by business logic.

**Determinism:** `PriorityQueue` does not guarantee ordered iteration, so `topKLargestSorted` must sort its output list. If arrival order must be preserved on priority ties, store a sequence number and compare by secondary key.

## 10. Comparison with Other Strategies

| Need | Common Choice | Reason / Trade-off |
| --- | --- | --- |
| Full sort with O(n log n) worst-case and O(1) aux | In-place heapsort | Unstable, locality may be poorer |
| Full sort in stable order | Merge sort or type-appropriate stable sort | Usually needs extra memory |
| Only the k-th largest when `k` is very small | Min-heap of size `k` | O(n log(k+1)), O(k) space |
| Top-k from a streaming source | Min-heap of size `k` | No need to store all `n` values |
| Top-k largest from a mutable array | Build max-heap then extract `k` times | O(n+k log n); can use the array itself as the heap |
| One rank in an array without sorting all | Quickselect | Linear expected time with good pivots; basic worst case can be O(n²) |
| Full sorted order plus many rank queries | Sort once | O(n log n) then O(1) indexed lookup |
| Single max/min needed once | Linear scan | O(n) time, O(1) space, no heap needed |

Choose structures based on actual operations: a heap shines when repeatedly extracting extrema or maintaining a priority set; if only accessing index `i`, a plain array suffices. For looking up an arbitrary key, a heap does not provide fast lookup like a `HashMap`.

### What Does a Binary Heap Guarantee and Not Guarantee?

- **Does:** root is min/max per comparison rule; insert and root extraction are O(log n); build from array is O(n).
- **Does not:** whole array sorted; siblings ordered; arbitrary value search in O(log n); `PriorityQueue` iteration yielding sorted order; automatic stability on duplicate keys.
- **In Java:** `PriorityQueue` defaults to a min-heap under natural ordering. To extract largest first, pass `PriorityQueue<>(Comparator.reverseOrder())`. Never treat `PriorityQueue` as tracking references whose keys mutate arbitrarily while inside the heap; mutating keys without re-heapifying corrupts priority order.

## 11. Testing by Invariants and Properties

Do not check only the outputs of a few examples. Verify algorithmic properties:

1. **After build-heap:** for all `i>0`, `a[(i-1)/2] ≥ a[i]` in a max-heap.
2. **After each heapsort step:** the suffix is sorted ascending; every suffix element is no smaller than any element remaining in the heap.
3. **After heapsort:** `a[i]≤a[i+1]` for all valid `i`; the count of each value matches the original array.
4. **After processing `t` elements in top-k heap:** the heap holds `min(k,t)` elements and contains the exact largest elements of the prefix, counting duplicates.
5. **Kth largest:** sorting a full clone descending as an oracle must match the k-th element for `1≤k≤n`.
6. **Top-k:** list has `k` elements, sorted descending, matching the multiset of the first `k` values of the descending oracle.
7. **Non-mutation:** selection methods preserve input elements; `heapSort` must be called on a clone when preservation is required.

Minimum test suite:

| Data | What to Check |
| --- | --- |
| `[]` | `heapSort` succeeds, `topK(0)=[]`, `kthLargest` has no valid `k` |
| `[5]` | `sorted=[5]`, `kthLargest(1)=5` |
| `[-8,-3,-10]` | `sorted=[-10,-8,-3]`, `kthLargest(2)=-8` |
| `[4,4,4]` | `topK(2)=[4,4]` and k-th does not drop duplicates |
| `[7,1,9,3,9,2]` | `sorted=[1,2,3,7,9,9]`, third largest=`7` |
| `[Integer.MIN_VALUE, Integer.MAX_VALUE]` | Comparisons stay valid, no comparator overflow |
| Pre-sorted / reversed sequences | Heapsort stays correct, still O(n log n) worst case |
| `k=n` | `kthLargest` returns min, top-k holds all `n` values descending |
| `k=0, k<0, k>n` | Behavior matches each API's contract |

**Common pitfalls:** confusing min-heap with max-heap, picking the wrong child during sift-down, heapifying into the sorted suffix, building a heap via `n` insertions while claiming O(n) build time, forgetting duplicates, treating `peek` as the k-th largest before the heap reaches `k` items, treating `PriorityQueue` iteration as sorted output, and counting top-k cost while forgetting the O(k log k) sort of the `k` output items.

## 12. Practice Exercises

1. Manually build a max-heap from `[4,1,7,3,8,5]` in order `i=floor(n/2)-1,...,0`, then trace **two** maximum extractions. At each step mark the heap region and the sorted suffix.
2. Write descending heapsort using a min-heap. Explain how swapping the minimum to the end produces descending order.
3. Given `[6,1,5,6,2,7,3]`, find the 4th largest and top-4 largest using a min-heap of size 4; record the heap state after every element.
4. For top-k **smallest**, adapt the strategy to a max-heap of size `k`. Prove why evicting the largest value in the current set is valid.
5. Implement **k-th distinct** largest query: explain why `[9,9,7]` has 2nd largest equal to 9 yet 2nd largest distinct equal to 7.
6. Compare the costs of (a) full heapsort, (b) size-`k` min-heap, and (c) build max-heap then `k` extractions, for `n=1,000,000` and `k=20`; also note whether source data can be mutated.
7. Design top-k records by score, breaking ties by smaller ID; state the comparator and verify that output order never depends on heap iteration order.

**Remember:** to sort ascending with heapsort, build a **max-heap** and move the maximum to the end of the unsorted region. To select the `k` **largest** values without sorting everything, keep a **min-heap of size `k`** so the smallest candidate can be evicted easily. Both rest on one simple heap invariant while serving different operations and trade-offs.