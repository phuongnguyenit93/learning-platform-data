# Merging Multiple Sorted Sequences with a Priority Queue

## 1. Problem and Input Contract

Given k sequences already sorted in **non-decreasing** order (ascending, duplicates allowed). The i-th sequence has n_i elements; the total number of elements is:

\[
N=\sum_{i=0}^{k-1}n_i.
\]

Requirement: produce a single result sequence containing **all N elements exactly**, including duplicate values, in non-decreasing order. Input sequences may be empty. Do not assume sequences have equal length; nor assume sequences are sorted unless the input contract guarantees it.

Example:

~~~text
S0 = [ 1, 4, 4, 9 ]
S1 = [ -2, 4, 10 ]
S2 = [ 1, 3, 4 ]
S3 = [ ]                  (empty sequence)

Result = [ -2, 1, 1, 3, 4, 4, 4, 4, 9, 10 ]
~~~

This is the **k-way merge** problem. When k=2, two pointers can merge in O(n_0+n_1). When k is large, use a **priority queue**, implemented with a **min-heap**, to always extract the smallest element among the **unprocessed heads of the sequences**.

Common applications: merging multiple time-sorted log files, combining key-sorted results from multiple servers, merging event lists by timestamp, combining sorted runs in external merge sort, or aggregating multi-stream query results.

**Lesson scope:** source sequences are sorted non-decreasing under the same ordering; examples use int values. For records, define one consistent comparator across all sources and the merge heap.

## 2. Why Only Consider the Head Element of Each Sequence?

Suppose S_i is sorted ascending and we have already consumed its first p_i elements. The smallest **remaining** element in S_i is S_i[p_i], provided p_i has not exceeded the sequence's length.

Therefore, the **smallest element across all unprocessed data** must lie in the set of remaining heads of non-exhausted sequences. There is no need to place every element into the heap; at most one element per sequence suffices.

We store a **heap node** with three pieces of information:
- **value**: the value used for comparison.
- **source**: the index of the source sequence, to know where to fetch the next element.
- **index**: the element's position within that source sequence, to identify the exact next element.

There are k sequences, yet only m≤k non-empty sequences contribute an element to the heap. During merging, the heap size never exceeds m.

A **smallest-first (min-heap)** PriorityQueue supports:
- **peek**: inspect the top of the heap without removing it; O(1).
- **poll/remove**: remove and return the smallest element; O(log(m+1)) within heap size bound m.
- **offer/add**: insert a new element; O(log(m+1)).

A heap does not keep all elements in ascending order when scanning its backing array directly: **only the heap top is guaranteed to have minimum priority**. Never iterate internally over a PriorityQueue expecting a sorted sequence!

## 3. One-Head-Per-Sequence Heap Algorithm

### Initialization

For each sequence S_i:
1. If S_i is non-empty, insert node (S_i[0], i, 0) into the min-heap.
2. If S_i is empty, insert nothing into the heap.

After this step, the heap holds **exactly one unprocessed head** from each non-empty sequence.

### Loop Until the Heap Is Empty

1. Remove the smallest node (x, i, p) from the heap.
2. Append x to the result sequence (and optionally retain i,p if origin tracking is needed).
3. If p+1 is still within S_i, insert node (S_i[p+1], i, p+1) into the heap.
4. Repeat.

Do not pull elements from other sequences in step 3. Only the sequence whose head was just removed needs to **supply its next head**. All other sequences still have their proper head nodes in the heap.

Pseudocode:

~~~text
heap = empty min-priority-queue ordered by value
for source = 0 .. k-1:
    if source sequence is nonempty:
        heap.offer((sequence[source][0], source, 0))

result = []
while heap is not empty:
    (value, source, index) = heap.poll()
    result.append(value)
    nextIndex = index + 1

    if nextIndex < sequence[source].length:
        heap.offer(
            (sequence[source][nextIndex], source, nextIndex)
        )

return result
~~~

**Key invariant:** before each iteration, for every sequence that still has unoutput elements, the heap contains **exact one node**, representing the first unoutput element of that sequence; it contains no nodes for exhausted sequences. Removing one node and inserting the next element from that same source preserves this invariant.

## 4. Detailed Example with Duplicates and an Empty Sequence

Consider four sources:

~~~text
S0 = [1, 4, 4, 9]
S1 = [-2, 4, 10]
S2 = [1, 3, 4]
S3 = []
~~~

Initially the heap holds S0[0]=1, S1[0]=-2, and S2[0]=1. S3 has no node because it is empty. To illustrate **deterministic ordering among equal-value elements**, prefer:
1. value ascending.
2. On equal value, source ascending.
3. If still tied, index ascending.

| Extraction step | Extracted element | Added node from same source | Result after step |
|---|---|---|---|
| 1 | -2 from S1[0] | 4 from S1[1] | [-2] |
| 2 | 1 from S0[0] | 4 from S0[1] | [-2,1] |
| 3 | 1 from S2[0] | 3 from S2[1] | [-2,1,1] |
| 4 | 3 from S2[1] | 4 from S2[2] | [-2,1,1,3] |
| 5 | 4 from S0[1] | 4 from S0[2] | [-2,1,1,3,4] |
| 6 | 4 from S0[2] | 9 from S0[3] | [-2,1,1,3,4,4] |
| 7 | 4 from S1[1] | 10 from S1[2] | [-2,1,1,3,4,4,4] |
| 8 | 4 from S2[2] | None left | [-2,1,1,3,4,4,4,4] |
| 9 | 9 from S0[3] | None left | [-2,1,1,3,4,4,4,4,9] |
| 10 | 10 from S1[2] | None left | [-2,1,1,3,4,4,4,4,9,10] |

The value `4` appears **four times** in the result: two from S0, one from S1, and one from S2. No step automatically deduplicates.

When comparing solely by value, nodes with equal values can be returned by the heap in unspecified order: Java's PriorityQueue **does not guarantee stability** for equal-priority elements. If an application needs reproducible ordering across sources or must preserve order among equal-key records, define and use **secondary keys** such as source/index. The value–source–index policy above creates a clear order; on equal values, the source sequence with the smaller index wins. This is not a universal mandatory rule of k-way merge; it is a **tie-breaking choice**.

## 5. Proof of Correctness

We must prove two things: every step outputs the smallest remaining element, and in the end no element is missing or duplicated.

### 5.1. Minimality at Every Step

Assume each source sequence is sorted non-decreasing. At any moment, let h_i be the **unprocessed head** of sequence i. Every remaining element in sequence i is **≥ h_i**. Thus the smallest element in the union of all unprocessed elements must be one of the h_i.

By the invariant, the min-heap contains precisely the currently existing h_i. The node returned by poll has the smallest value among the h_i; therefore the emitted value is **globally minimal** among the unprocessed portion.

Emitting the smallest element repeatedly produces a non-decreasing result sequence. If multiple elements share the same value, the secondary-key comparator only orders equal elements, never violating value order.

### 5.2. No Lost or Spurious Elements

Initially, each non-empty sequence contributes its index-0 element. When index p of a source is emitted, the algorithm inserts index p+1 if and only if it exists. Hence, within each source, indices are emitted sequentially **0,1,...,n_i−1**, each index exactly once.

Each removal decreases the number of unemitted elements by exactly 1. After N total extractions, all sources are exhausted, the heap is empty, and the result contains the exact N initial elements (including equal-value copies).

From both arguments, the algorithm returns the exact sorted merge of all k sequences.

### Preconditions of the Proof

- Every source must **already be sorted under the same comparator**.
- The comparator must define a consistent total order. A non-transitive comparator or one that changes mid-merge can corrupt the output.
- If a source mutates data while the heap holds a representative node, the head invariant may break. For mutable data, design explicit synchronization or snapshotting.

## 6. Java 17+: Standalone Program

The program uses **java.util.PriorityQueue** (a min-heap via Comparator). Each node stores value, source, and index as a record. The merge function returns origins as well so the tie-breaking rule is visible; if only values are needed, extract the value field from the result.

**Data contract:** the outer array must not be null; each subarray must not be null; each subarray must be sorted non-decreasing. Empty subarrays are valid, including all being empty. The example validates sortedness before merging to avoid silently producing wrong output.

Save file **KWayPriorityQueueMergeDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public final class KWayPriorityQueueMergeDemo {
    private KWayPriorityQueueMergeDemo() {
    }

    record Entry(int value, int source, int index) {
    }

    public static List<Entry> merge(int[][] sequences) {
        if (sequences == null) {
            throw new IllegalArgumentException("Sequences must not be null");
        }

        long total = 0;
        for (int source = 0; source < sequences.length; source++) {
            int[] current = sequences[source];
            if (current == null) {
                throw new IllegalArgumentException(
                        "Null sequence at " + source);
            }

            for (int i = 1; i < current.length; i++) {
                if (current[i] < current[i - 1]) {
                    throw new IllegalArgumentException(
                            "Unsorted sequence at " + source);
                }
            }

            total += current.length;
            if (total > Integer.MAX_VALUE) {
                throw new IllegalArgumentException(
                        "Result too large for an in-memory Java list");
            }
        }

        // Do not subtract two ints to compare: can overflow.
        // Secondary keys ensure deterministic order on equal values.
        Comparator<Entry> order =
                Comparator.comparingInt(Entry::value)
                        .thenComparingInt(Entry::source)
                        .thenComparingInt(Entry::index);
        PriorityQueue<Entry> heap = new PriorityQueue<>(order);

        // Insert only the head of each non-empty sequence into the heap.
        for (int source = 0; source < sequences.length; source++) {
            if (sequences[source].length > 0) {
                heap.offer(new Entry(sequences[source][0], source, 0));
            }
        }

        List<Entry> result = new ArrayList<>((int) total);
        while (!heap.isEmpty()) {
            Entry smallest = heap.remove();
            result.add(smallest);

            int nextIndex = smallest.index() + 1;
            int source = smallest.source();
            if (nextIndex < sequences[source].length) {
                heap.offer(new Entry(
                        sequences[source][nextIndex], source, nextIndex));
            }
        }
        return result;
    }

    private static List<Integer> values(List<Entry> entries) {
        return entries.stream().map(Entry::value).toList();
    }

    private static List<String> origins(List<Entry> entries) {
        return entries.stream()
                .map(e -> e.value() + "@S" + e.source()
                        + "[" + e.index() + "]")
                .toList();
    }

    public static void main(String[] args) {
        int[][] sources = {
            {1, 4, 4, 9},
            {-2, 4, 10},
            {1, 3, 4},
            {}
        };

        List<Entry> merged = merge(sources);
        System.out.println("Values: " + values(merged));
        System.out.println("Origins: " + origins(merged));

        System.out.println("All empty: "
                + values(merge(new int[][] {{}, {}})));
        System.out.println("One source: "
                + values(merge(new int[][] {{-5, -5, 8}})));

        try {
            merge(new int[][] {{3, 1}});
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid input: " + ex.getMessage());
        }
    }
}
~~~

Commands to run with JDK 17 or higher:

~~~bash
javac KWayPriorityQueueMergeDemo.java
java KWayPriorityQueueMergeDemo
~~~

Stdout:

~~~text
Values: [-2, 1, 1, 3, 4, 4, 4, 4, 9, 10]
Origins: [-2@S1[0], 1@S0[0], 1@S2[0], 3@S2[1], 4@S0[1], 4@S0[2], 4@S1[1], 4@S2[2], 9@S0[3], 10@S1[2]]
All empty: []
One source: [-5, -5, 8]
Invalid input: Unsorted sequence at 0
~~~

Reading the code:
- **Input validated up front:** null arrays and unsorted sequences are rejected per contract; non-decreasing allows equal elements.
- **Heap holds at most one Entry per source:** upon extraction, add the next element from that exact source.
- **Comparator.comparingInt / thenComparingInt** safely compares even Integer.MIN_VALUE and Integer.MAX_VALUE; never subtract two ints as a key.
- **Origins** shows the four copies of value 4 indeed come from different positions. source and index are never lost during merging.
- **Empty** is handled by the initialization check; if all sequences are empty or k=0, the heap is empty and the result is an empty list.
- **Single source:** result matches the source sequence, needing no special case.
- The result list stores N Entry records, so it uses O(N) space. If merely writing sorted values to a file/stream, emit each value upon poll to avoid retaining the full result.

Note: input validity is checked once at the start of the method. If another thread mutates source arrays while merge is running, the result may be incorrect; the example treats data as **immutable** throughout the merge.

## 7. Complexity Analysis

Let k be the number of sequences, m≤k the number of non-empty sequences, and N the total element count.

**Initialization:**
- Scan k sources and push the first element of each non-empty source onto the heap.
- If **verifying sortedness** of every sequence as in the Java code, validation scans N elements: O(N+k).
- Inserting at most m initial nodes via offer takes O(m log(m+1)); this fits inside total cost when N≥m.

**In the loop:** there are exactly N polls. After each poll, **at most one offer** inserts the next element. Since the heap has at most m elements, each operation costs O(log(m+1)); total is O(N log(m+1)).

**Total time** including source validation:

\[
O(k+N\log(k+1)).
\]

Writing **O(N log k)** is widely accepted when k≥2 and non-empty sequences are considered, but the form with \(k+1\) and additive k is clearer at boundaries k=0, k=1, or when many empty sequences exist. Do not claim O(N) regardless of k if the number of sequences is large and managing sequence heads still matters.

**Auxiliary space of the merge algorithm:**
- Heap retains at most m≤k Entry items: **O(k)**.
- If storing output in `List<Entry>`, **O(N)** extra space is needed for the result list/objects; total O(k+N).
- If all sources are sorted iterators/streams and elements are emitted immediately, only O(k) head nodes stay in the heap, **excluding source and sink I/O buffers**. This is why k-way merge is useful for huge on-disk datasets.

In Java, PriorityQueue also has node/object allocation overhead, reference memory, and backing-array growth; such constants do not appear in Big-O notation yet affect real performance.

## 8. Comparing Merge Strategies

| Approach | Idea | Typical time | Trade-off |
|---|---|---|---|
| Scan remaining heads | Find minimum each time by scanning k pointers | O(Nk) | Simple, reasonable when k is very small |
| Dump all into array and sort | Concatenate all N elements, sort | O(N log N) | Does not leverage pre-sorted sources; must hold everything |
| Merge sequences one by one into accumulator | Merge two, then merge with next | Can be O(Nk) | Accumulated result gets rescanned repeatedly; depends on size distribution |
| Balanced tree merge | Pairwise merge, then merge results level by level | O(N log(k+1)) | Can be advantageous for array batches |
| Min-heap keeping one head per source | Pop smallest head, replenish from that source | O(k+N log(k+1)) | Convenient for iterators and streaming; O(k) heap |

Linearly scanning k heads is not always "wrong"; for k=2, a simple two-pointer merge is efficient and needs no heap. The heap's advantage becomes clear as **k grows** and comparing all heads per output item becomes wasteful.

Also, if sources reside across machines or files, I/O time and latency to fetch the next element can dominate runtime; do not confuse heap CPU complexity with end-to-end system time.

## 9. Merging Multi-Key Records, Duplicates, and Stability

For records, such as (timestamp, source, sequenceNumber, payload), the heap should hold **the record and source info**. The comparator must use the exact keys by which each source sequence was already sorted.

One composite-key design:
1. timestamp ascending;
2. if timestamp ties, source ascending;
3. if still tied, sequenceNumber ascending.

When sources are sorted by timestamp and sequenceNumber, merging by timestamp–source–sequenceNumber stays non-decreasing by timestamp. However, if the output must have **global order by timestamp then sequenceNumber** ignoring source, every source sequence must already be consistently sorted by those two keys; you cannot arbitrarily add a secondary key to the comparator and assume every source already obeys the new order.

**"Stable" has multiple senses to clarify:**
- Within one source, the algorithm always outputs indices in order, preserving the order of equal-key records from that source.
- Across sources, "original order" is not obvious if sequences are independent streams. Tie-breaking by source/index enforces a deterministic order, which is a **business policy**, not a general requirement of merging.
- Java PriorityQueue does not guarantee FIFO order among Entries whose comparator returns 0. If a specific order is needed, include a secondary key in the comparator or store a deterministic global sequence number.
- Never replace comparison with integer subtraction if overflow is possible; use Integer.compare, Long.compare, or Comparator.comparingInt/comparingLong.

**Do not deduplicate:** if multiple sources contain a value, all copies must appear. "Merge and deduplicate" differs from standard k-way merge; if distinct values are needed, skip values equal to the last emitted value upon extraction, though output count is no longer N and the specification must be adjusted.

## 10. Scaling to Big Data and Iterators

If each source is **an iterator yielding elements in order**, you do not need to read all data into memory to start:
1. Initialize the heap with the first element from each non-empty iterator.
2. Pop the smallest element; emit it directly to the sink.
3. Request a new element **only from the iterator of the popped element**; keep the source identifier to know which iterator to advance.
4. When an iterator is exhausted, insert no more nodes.

Heap capacity stays at most k. Real systems may need read-ahead buffers per file, so actual memory is O(k) heap entries **plus I/O buffers**. With network streams, handle connection failures, paused sources, and out-of-order late arrivals; a one-head-per-stream min-heap **cannot guarantee** exact time order if a stream does not truly supply sorted output or has unannounced delayed events.

**External merge sort:** when RAM cannot hold all data to sort, split data into sorted runs on disk. K-way merge then reads one head per run to write a large sorted run. I/O complexity depends on run count, buffer sizes, and block read/write sizes; never deduce disk cost solely from O(N log k) heap operations.

**Infinite streams:** the algorithm can continuously emit the smallest output provided every source yields elements in order and every compared source has an available head. If one source might hold a smaller element delayed in transit, a guaranteed global order cannot be emitted without an appropriate watermark or bounded-lateness protocol.

## 11. Common Mistakes and Test Cases

1. **Pushing all elements onto the heap at once:** still can give the right output, yet heap grows to O(N), wasting the pre-sorted property of each source.
2. **Storing only value, losing source/index:** cannot tell which sequence to pull the next element from, unless an equivalent tracking mechanism is added.
3. **Forgetting to insert the next element after poll:** output contains only the initial heads, missing remaining data.
4. **Inserting the next element from every source:** breaks the one-head-per-source invariant and floods the heap with unnecessary elements.
5. **Unsorted source:** a small element hides behind a large element in the same source, unseen by the heap until too late; output becomes unsorted.
6. **Mistaking Java PriorityQueue for a sorted list:** only the heap top is guaranteed minimum priority.
7. **Believing the heap is stable on equal values:** Java does not guarantee order among comparator-0 elements; use an explicit secondary key.
8. **Writing comparators like (a,b) -> a.value-b.value:** integer subtraction can overflow and invert order; use comparingInt or Integer.compare.
9. **Mishandling empty sequences or k=0:** insert heads only for non-empty sources; an empty heap returns an empty result.
10. **Conflating heap space with result space:** heap is O(k), while a result List is O(N); streaming output avoids retaining the full result.
11. **Mutating sources mid-merge:** nodes already in the heap stop reflecting the updated order; require immutable sources or explicit synchronization.
12. **Wrong complexity at k=1 boundary:** writing O(N log k) yields log 1=0; use O(k+N log(k+1)) or treat the single-source case explicitly.

**Minimum test cases:**
- No sources (k=0), one empty source, all sources empty.
- Single sorted source, multiple sources of varying lengths, single-element sources.
- Negative, zero, positive; many duplicates both within and across sources.
- Sources containing all identical values; Integer.MIN_VALUE/Integer.MAX_VALUE.
- Unsorted source, null subarray, null outer array (if API contract rejects them).
- Randomly generate sequences, sort each with Arrays.sort, then merge; cross-check against concatenating all elements and calling Arrays.sort, verifying output size equals N.
- For record elements, separately verify internal order preservation per source and cross-source tie-breaking policy.

## 12. Self-Check

**Question 1.** Why do we insert the next element **from only one source** after each poll?

**Answer:** Only the source of the just-removed element lost its representative in the heap. All other sources still have exactly one unoutput head in the heap; inserting extra items from them would break the invariant.

**Question 2.** With k sorted sequences, why is the heap size at most k rather than N?

**Answer:** For each sequence with remaining data, only its first unoutput element can be the smallest element of that sequence; subsequent elements are guaranteed no smaller than the head.

**Question 3.** Why isn't O(N log k) the most accurate expression when k=0 or k=1?

**Answer:** log 0 is undefined, and log 1 equals 0 even though N elements must still be scanned and output. Writing O(k+N log(k+1)) avoids both edge cases; when k is large, the familiar O(N log k) remains useful.

**Question 4.** If two sources both contain value 7, will PriorityQueue always pull from the smaller-indexed source first?

**Answer:** No, if the comparator examines only value. To enforce that order, add source as a secondary key in the comparator, as shown in the Java program.

**Question 5.** Can a source containing [1,9,3] be used directly with this algorithm?

**Answer:** No, because the source is not sorted non-decreasing. Element 3 is hidden behind 9; when 3 should be emitted, the heap only sees 9 and can emit out of order. Sort the source first or use a different algorithm.

**Takeaway:** in k-way merge, a min-heap only needs to hold **one unoutput head per sequence**. Each step pops the smallest, writes the output, and **replenishes the new head from that exact source**. This invariant both proves correctness and yields O(k+N log(k+1)) time with an O(k) heap.