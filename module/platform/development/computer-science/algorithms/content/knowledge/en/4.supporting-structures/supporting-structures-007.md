# Heaps and Priority Queues for Selecting the Best Element

Many algorithms repeatedly need to answer one question: **"Among the current candidates, which element is best according to a defined criterion?"** Examples include handling the most urgent task, picking the earliest-finishing interval, selecting the vertex with the smallest tentative distance, or pulling the smallest element across multiple sorted sequences.

One approach is scanning all candidates every time to find the best element. Although simple, this becomes slow when "add candidate" and "extract best candidate" happen repeatedly. A **priority queue** defines the required operations; a **heap** is a very common implementation supporting those operations efficiently.

The key is defining **what "best" means**, preserving priority order as data changes, and proving that always picking the highest-priority element is actually valid for the overall algorithm.

## 1. Distinguishing priority queues and heaps

### 1.1. A priority queue is an abstract operational interface

A regular (FIFO) queue extracts whichever element entered first. A priority queue extracts the leading element according to a **priority relation** defined by the problem, regardless of whether it was added earlier or later.

Core operations:

- **`insert` / `offer`:** add a candidate along with its priority key.
- **`peek` / `find-min` or `find-max`:** inspect the best candidate without removing it.
- **`extract-min` / `extract-max`, `poll`:** retrieve and remove the best candidate.
- **`isEmpty` / `size`:** check how many candidates are present.

Depending on the application, you may also need arbitrary element removal, priority updates, or lookup by identity; these operations **are not supported efficiently by every priority queue implementation**.

"Higher priority" does not automatically mean a larger number:
- Patients with the **highest urgency** may be treated first (max-priority).
- Paths with the **smallest tentative distance** are explored first (min-priority).
- Jobs with the **earliest deadline** come first.
- When two keys tie, the problem may require a secondary rule such as "earlier arrival first."

To use the structure properly, specify the **key**, **comparison direction**, and **tie-breaking rule**.

### 1.2. A heap is a storage structure with an invariant

A **binary heap** is a **complete binary tree** (filled level by level from left to right), typically stored in an array. It maintains a local heap property:

- **Min-heap:** every parent's key is **less than or equal to** its children's keys.
- **Max-heap:** every parent's key is **greater than or equal to** its children's keys.

From this invariant, **the root is the best element**, while the remaining elements **are not fully sorted**. For instance, a valid min-heap array can be `[1, 2, 6, 7]`: it satisfies the heap invariant even though sibling branches carry no global ascending guarantee.

With 0-based array indexing:
- Parent of `i > 0`: `parent(i) = (i - 1) / 2` (integer division).
- Left child: `left(i) = 2 * i + 1`.
- Right child: `right(i) = 2 * i + 2`.
- A child exists only if its index is less than `n`.

No explicit left/right pointers are needed per node; the complete-tree shape maps seamlessly onto contiguous indices, saving pointer overhead.

## 2. Why do heaps select the best element quickly?

Suppose there are `n` candidates:

| Candidate storage | Insert element | Peek best element | Extract and delete best |
| --- | ---: | ---: | ---: |
| Unsorted array/list | `O(1)` at tail (amortized for dynamic array) | `O(n)` | `O(n)` to find (and delete suitably) |
| Always-sorted array/list | `O(n)` if shifting elements | `O(1)` at appropriate end | `O(1)` if removing from the end needing no shifts |
| Binary heap | `O(log n)` | `O(1)` | `O(log n)` |

The table reflects asymptotic costs under matching data layouts. Deleting from the **front** of an `ArrayList` shifts in `O(n)`, whereas keeping the best element at the **back** of a sorted array allows `O(1)` tail removal. Representation and extraction end must align.

A heap uses **`O(n)`** memory for `n` elements. Building a heap from an existing array by sifting down from non-leaf nodes up to the root (**bottom-up heapify**) takes **`O(n)`**, even though inserting elements one by one via `offer` into an empty heap can take `O(n log n)`.

Why is bottom-up heapify `O(n)`? Most nodes sit near the leaves and move down very few levels; only a tiny fraction near the root can travel many levels. Summing height-bounded work across all nodes yields linear total time, not "`n` nodes × `log n`" in this case.

### 2.1. Inserting an element: sift up

Append the new element at the end of the array to preserve the complete-tree shape. If it outranks its parent under the priority relation, swap with the parent and continue upward. Stop when no violation remains or the root is reached.

Min-heap example with keys `7, 2, 6, 1`:
1. Add `7` → `[7]`.
2. Add `2` → `[2, 7]` (`2` swaps with `7`).
3. Add `6` → `[2, 7, 6]`.
4. Add `1` → initially `[2, 7, 6, 1]`, sifts up past `7` then `2` → `[1, 2, 6, 7]`.

Each sift-up traverses at most tree height `O(log n)`.

### 2.2. Extracting the best element: sift down

The root is returned. Move the last array element to the root, shrink heap size, and compare against both children. If order is violated, swap with the **higher-priority child** and continue downward.

Starting from `[1, 2, 6, 7]`:
1. Extract `1`; move `7` temporarily to the root: `[7, 2, 6]`.
2. Between children `2` and `6`, `2` has higher priority; swap `7` and `2` → `[2, 7, 6]`.
3. The heap invariant is restored; the next best element is `2`.

If the heap has one element, extracting it leaves the heap empty with no swaps needed. With duplicate values, the invariant uses `≤` or `≥`, allowing multiple valid layouts; a heap **does not automatically preserve insertion order among equal-priority items**.

## 3. Choosing the right comparison key and tie-breaking rule

For an "urgent task scheduling" problem, clarify:
- Does a smaller or larger priority number get picked first?
- On ties, is the earlier-arriving task or smaller ID picked first?
- Can priority change after a task enters the queue?
- Is there a max wait threshold to prevent starvation of lower-priority tasks?

For example, given tasks `(name, priority, arrival)` where **smaller numbers mean higher priority** and ties go to the **earlier arrival**, compare by:
1. `priority` ascending.
2. `arrival` ascending to break ties.

When writing Java comparators, use `Comparator.comparingInt`, `Integer.compare`, or `Long.compare`; avoid `return a.priority - b.priority` because subtraction can **overflow `int`** and flip the comparison sign.

**Crucial distinction:** Java's `PriorityQueue` is a heap-based priority queue. It extracts the leading element according to the comparator, but **does not guarantee FIFO when the comparator considers two elements equal**. If deterministic stability is needed, add arrival order as a secondary key, ensuring that field is unique or consistently managed when total determinism is required.

A comparator for `PriorityQueue` must define a consistent order: antisymmetric, transitive, and stable for keys currently in the heap. Mutating a compared field **after insertion** breaks the heap invariant without re-sorting it.

## 4. Complete Java 17 example: priority scheduling and merging `k` sequences

The program demonstrates **two use cases**:

1. Scheduling by smallest priority number, using arrival time as a tie-breaker.
2. Merging multiple **ascending sorted arrays** into one ascending list using a min-heap. At any moment, the heap holds only the **first unconsumed element** of each non-empty array.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;
import java.util.StringJoiner;

public class HeapPriorityQueueDemo {
    record Job(String name, int priority, int arrival) {}

    record Cursor(int value, int source, int index) {}

    static List<Integer> mergeSorted(int[][] arrays) {
        PriorityQueue<Cursor> heap = new PriorityQueue<>(
            Comparator.comparingInt(Cursor::value)
                .thenComparingInt(Cursor::source)
                .thenComparingInt(Cursor::index)
        );

        for (int source = 0; source < arrays.length; source++) {
            if (arrays[source].length > 0) {
                heap.offer(new Cursor(arrays[source][0], source, 0));
            }
        }

        List<Integer> merged = new ArrayList<>();

        while (!heap.isEmpty()) {
            Cursor best = heap.poll();
            merged.add(best.value());

            int nextIndex = best.index() + 1;
            int source = best.source();

            if (nextIndex < arrays[source].length) {
                heap.offer(
                    new Cursor(arrays[source][nextIndex], source, nextIndex)
                );
            }
        }

        return merged;
    }

    public static void main(String[] args) {
        PriorityQueue<Job> jobs = new PriorityQueue<>(
            Comparator.comparingInt(Job::priority)
                .thenComparingInt(Job::arrival)
        );

        jobs.offer(new Job("A", 3, 0));
        jobs.offer(new Job("B", 1, 1));
        jobs.offer(new Job("C", 1, 2));
        jobs.offer(new Job("D", 2, 3));

        StringJoiner order = new StringJoiner(", ");
        while (!jobs.isEmpty()) {
            order.add(jobs.poll().name());
        }
        System.out.println("job order: " + order);

        int[][] arrays = {
            {1, 4, 4},
            {2, 5},
            {},
            {1, 3, 6}
        };

        System.out.println("merged: " + mergeSorted(arrays));
    }
}
~~~

Save as **HeapPriorityQueueDemo.java** and run with **JDK 17+**:

~~~bash
javac HeapPriorityQueueDemo.java
java HeapPriorityQueueDemo
~~~

Exact output:

~~~text
job order: B, C, D, A
merged: [1, 1, 2, 3, 4, 4, 5, 6]
~~~

**Explaining the scheduling part.** Both `B` and `C` have `priority = 1`; `B` arrived earlier so it is selected before `C`. Next comes `D` (`2`), then `A` (`3`). Successive `poll()` calls follow priority, **not `offer` insertion order**.

**Explaining the merge part.** Initial candidates are `1` (array 0), `2` (array 1), and `1` (array 3). After polling `1` from array 0, the next element `4` from array 0 enters the heap. After polling `1` from array 3, `3` from array 3 enters the heap. Empty arrays contribute no candidate. The output preserves **two `1`s and two `4`s** because merging sequences preserves multiplicity.

`Arrays` is imported in the example without being used; removing that import does not affect the result. Both `record` types use immutable components after creation, preventing accidental mutation of priority keys inside the heap.

## 5. Why is merging `k` sequences with a heap correct?

Suppose there are `k` sequences, **each sorted in non-decreasing order**, with `N` elements total. The algorithm maintains the invariant:

> For every sequence with remaining unconsumed elements, the heap holds **exactly the first unconsumed element** of that sequence; each such sequence has exactly one entry in the heap.

**Initialization:** inserting the head of every non-empty sequence establishes the invariant.

**Maintenance:** because each sequence is sorted, its first unconsumed element is the smallest remaining element in that sequence. The global minimum across **all** remaining elements must be among those sequence heads, and therefore resides in the heap. `poll()` extracts that global minimum; inserting the next element from that same sequence restores the invariant.

**Termination:** each iteration appends one element to the result, so after `N` iterations no elements remain and the heap is empty. The output sequence is non-decreasing and contains all input elements, duplicates included.

**Complexity:** scanning `k` sequences to seed initial heads takes `O(k)` checks; at most `k` candidates coexist in the heap at any time. Every element is offered and polled at most once, with each heap operation taking `O(log(k + 1))`. Total time is **`O(k + N log(k + 1))`**; the heap uses **`O(k)`** auxiliary space, aside from the `O(N)` output list. Compare this with scanning all `k` heads on each step: when all `k` arrays still have items, each step costs `O(k)`, totaling `O(Nk)` worst-case.

**Assumptions that must not be overlooked:** if any sequence is unsorted, its unconsumed head need not be its minimum, so keeping only heads breaks correctness. The heap works here because of the **problem and head-cursor invariant**, not because a heap somehow sorts unsorted source sequences.

## 6. Using heaps in other algorithms

### 6.1. Selecting the `k` largest values in a data stream

Given `n` numbers, maintain the **`k` largest elements**, where `k` is much smaller than `n`. Use a **min-heap of at most `k` elements**:
1. For each number `x`, if the heap has fewer than `k` elements, insert `x`.
2. Once the heap has `k` elements, compare `x` against the smallest element at the root.
3. If `x` is greater than the root, poll the root and offer `x`; otherwise discard `x`.
4. At the end, the heap holds the `k` largest values (including duplicates if keeping `k` input positions), though iterating the heap is not guaranteed to be sorted.

**Rationale:** every evicted element is no better than the smallest of the `k` elements kept at the time of eviction. Future elements can only raise or keep that threshold. For `1 ≤ k ≤ n`, time is **`O(n log(k + 1))`**, and auxiliary space is **`O(k)`**. When `k = 0`, the result is empty and `peek()` must never be called on an empty heap. With equal values, clarify whether the problem tracks *values* or *identifiable records* so an appropriate secondary key can be added.

If you repeatedly need the **single largest element across all candidates**, a **max-heap** (Java: `new PriorityQueue<Integer>(Comparator.reverseOrder())`) is appropriate. Yet to keep the `k` largest values, a **min-heap of size `k`** keeps "the weakest element in the kept group" at the root for fast eviction.

### 6.2. Dijkstra: picking the vertex with the smallest tentative distance

In Dijkstra's algorithm, each step selects the state with the **smallest tentative distance**. A min-heap holds `(distance, vertex)` pairs. Whenever a shorter path to a vertex is discovered, a new pair is added to the heap.

An important Java `PriorityQueue` detail: it **does not provide a direct decrease-key operation** for items already inside the heap. The standard implementation uses **lazy deletion**:
- Whenever a better distance to `v` is found, offer `(newDistance, v)`.
- When polling `(distance, v)`, if `distance` differs from the current `dist[v]`, discard the stale entry.
- Only relax outgoing edges of `v` when popping a still-valid entry.

Non-negative edge weights are a critical precondition for Dijkstra's greedy selection proof. A heap only speeds up candidate extraction; it **does not make Dijkstra valid on graphs with negative-weight edges**. Because stale entries remain in the heap, heap size can reach `O(E)`, giving a standard time bound of **`O((V + E) log(V + E))`** for `V` vertices and `E` edges, plus heap entry storage; exact implementation and update patterns affect tight bounds.

### 6.3. Event queues and scheduling

In event-driven simulation, each event has a timestamp. A min-heap ordered by timestamp always returns the earliest event. Handling an event may schedule new events into the heap. If multiple events share a timestamp, a secondary key like creation sequence or event ID ensures deterministic ordering.

In scheduling, "highest priority" may combine urgency, deadline, or slack. However, greedily picking the highest-priority item **does not automatically optimize** throughput, average lateness, or fairness. Proving a scheduling policy optimal requires checking the objective function and problem assumptions, not merely deploying a priority queue.

## 7. Java `PriorityQueue`: critical behaviors to remember

`java.util.PriorityQueue<E>` implements a **min-heap** by default using natural element ordering or a `Comparator` passed to the constructor.

| Java operation | Meaning | Typical cost |
| --- | --- | --- |
| `offer(x)` | Insert `x` into heap | `O(log n)` |
| `peek()` | View highest-priority element without removal | `O(1)` |
| `poll()` | Retrieve and remove highest-priority element | `O(log n)` |
| `size()`, `isEmpty()` | Check element count | `O(1)` |
| `contains(x)` | Search for arbitrary element via `equals` | `O(n)` |
| `remove(x)` | Find and delete arbitrary element | `O(n)` to find, then restore heap |
| Iterating via iterator | Traverse current elements | **No priority order guaranteed** |

`offer` and `poll` scale with heap height, not total element count `n`. Avoid thinking every `PriorityQueue` method is `O(log n)`: checking membership or deleting an arbitrary value requires linear scanning.

API details:
- When empty, `peek()` and `poll()` return **`null`**; the zero-argument `element()` and `remove()` throw `NoSuchElementException`.
- `PriorityQueue` **disallows `null` elements**. Without a comparator, elements must be mutually comparable via natural ordering.
- `PriorityQueue` is not thread-safe for concurrent access without external coordination; for multi-threaded priority queues, pick an appropriate concurrent structure and understand its semantics.
- Iterating with `iterator` or `for-each` **does not match `poll()` order**. To extract all elements in priority order, `poll()` repeatedly (mutating the queue) or copy and `poll()` the copy.
- Mutating a compared field on an object **already in the heap** does not re-heapify it. Prefer immutable keys; if priority changes, use a structure supporting key updates or insert a new entry and invalidate stale ones explicitly.

### Comparator and integer pitfalls

A comparator written as `(a, b) -> a.score() - b.score()` can overflow `int`. For instance, `Integer.MAX_VALUE - (-1)` wraps around and produces the wrong sign. Use `Comparator.comparingInt(Item::score)` or `Integer.compare(a.score(), b.score())`.

Calling `.reversed()` on a multi-key comparator can accidentally reverse tie-breakers too. If you want **highest score first, then earliest arrival on ties**, write:

~~~java
Comparator<Job> higherPriorityFirst =
    Comparator.comparingInt(Job::priority)
        .reversed()
        .thenComparingInt(Job::arrival);
~~~

This is an **illustrative snippet** referencing the `Job` record declared in the full program above, not a standalone program. Here `.reversed()` reverses only the `priority` key before chaining `arrival` ascending. This priority direction is the **opposite** of the main runnable example (where smaller numbers had higher priority); either convention is valid as long as it matches the specification.

## 8. When is a heap the right choice?

Examine the exact sequence of operations required:

| Dominant need | Representation to consider | Reason |
| --- | --- | --- |
| Repeatedly add candidates and extract best | Heap / priority queue | Balanced `O(log n)` insert and extract |
| Find min/max just once | Single linear scan | `O(n)`, no heap construction needed |
| Need full sorted output with rare updates | Sort array/list | Easy sequential traversal; typically `O(n log n)` |
| Maintain `k` largest elements with small `k` | Min-heap of size `k` | `O(n log(k + 1))`, `O(k)` space |
| Frequent arbitrary key lookups and deletions | `TreeMap`, indexed structure, or heap + index map | Standard heap is poor at arbitrary key lookup |
| Extract elements strictly in arrival order | FIFO queue | Arrival order itself is the rule |
| Priorities change continuously | Indexed heap with decrease-key or lazy entries | Standard heap does not auto-reposition mutated keys |

Comparisons should include **build cost**, operation counts, peak size, space complexity, and tie-breaking semantics. Simply seeing the word "best" in a problem does not validate a greedy heap approach; distinguish **picking the current best candidate** from **proving global optimality**.

## 9. Edge cases and testing strategies

1. **Empty heap:** before calling `poll()`, ensure the algorithm checks emptiness. On empty, `poll()` returns `null`; never dereference it.
2. **Single element:** `peek()` returns that element, `poll()` returns it and leaves the heap empty.
3. **Many tied priorities:** ensure the selected priority is correct; if stable order is required, include a consistent tie-breaker key.
4. **Negative and extreme values:** min-heaps handle negative numbers naturally; subtraction-based comparators risk overflow.
5. **Interleaved insertions and extractions:** expose sift-up/sift-down bugs far better than insert-all-then-poll-all tests.
6. **Empty source arrays in `k`-way merge:** skip empty sources when seeding the heap; return empty if all sources are empty.
7. **Duplicates in top-`k` / merge:** should duplicate occurrences be preserved or deduplicated? `PriorityQueue` allows duplicates; do not switch to a `Set` if multiplicity matters.
8. **Priority changes after insertion:** either remove and re-insert cleanly under protocol or use lazy entries discarding stale records.
9. **`k` much smaller than `n`:** bounding heap size to `k` saves substantial memory over storing all `n` candidates.
10. **Algorithms needing arbitrary element positions:** do not assume a binary heap supports `O(log n)` arbitrary search.

A baseline test sequence for a priority queue:
- `offer(7)`, `offer(2)`, `offer(6)`, `offer(1)`; `peek()` must return `1`.
- Successive `poll()` calls must return `1, 2, 6, 7`.
- Insert `3` and `3`, poll twice to receive two `3`s; if items have IDs and tie-breaking rules, verify order by ID too.
- Calling `poll()` again when empty must return `null`.

For custom heap implementations, assert after **every operation**: size matches, tree shape is complete, and every parent/child pair satisfies the heap invariant. For Java `PriorityQueue`, compare `poll()` output against a small list sorted with the same comparator.

## 10. Common conceptual mistakes

- **Confusing a heap with a sorted array:** only the root is guaranteed to hold the top priority; branches are not globally sorted.
- **Confusing a priority queue with FIFO:** a later element can be extracted earlier if it has higher priority.
- **Leaving tie-breaking unspecified:** equal-key tasks may emerge in unexpected order.
- **Picking the wrong heap polarity (min vs. max):** keeping the `k` largest values uses a min-heap of size `k`, not blindly picking a max-heap just because the problem says "largest."
- **Forgetting stale entries when priorities update:** especially in shortest-path algorithms with `PriorityQueue`.
- **Believing arbitrary queries are `O(log n)`:** a binary heap optimizes root access, not value search.
- **Ignoring algorithm preconditions:** `k`-way merge requires sorted input sequences; standard Dijkstra requires non-negative weights.
- **Assuming greedy extraction implies global optimality:** using a heap does not replace greedy proofs, DP, or invariant proofs.
- **Iterating the heap expecting priority order:** use `poll()` to retrieve elements in priority order.
- **Over-optimizing prematurely:** finding a single global min/max once over `n` numbers is simpler with an `O(n)` scan than building a heap.

## 11. Practice exercises and reference answers

**Exercise 1.** Starting from an empty min-heap, insert `7, 2, 6, 1` in order. Write the array state after each insertion and after one `poll()`.

*Answer:* `[7]` → `[2, 7]` → `[2, 7, 6]` → `[1, 2, 6, 7]`; polling `1` restores the heap to `[2, 7, 6]`.

**Exercise 2.** Why does merging `k` sorted arrays only need one candidate per array in the min-heap instead of loading all `N` elements at once?

*Answer:* The first unconsumed element of each array is always that array's smallest remaining value. The global minimum must therefore be among the `k` current heads; keeping at most `k` entries and replenishing from the polled array suffices.

**Exercise 3.** One million numbers stream in one by one, and you must retain the `100` largest at all times. Should you keep a max-heap of all elements or a min-heap capped at `100` elements?

*Answer:* A min-heap capped at `100` elements. The root holds the smallest member of the top-`100` group; an incoming number replaces the root only when strictly better. Memory is `O(100)` and each update is `O(log 100)`. Clarify tie handling if record identities matter.

**Exercise 4.** If we want earlier arrivals first when priorities tie, is putting only `priority` in the comparator enough?

*Answer:* No. `PriorityQueue` does not guarantee FIFO when keys compare equal. Add `arrival` as a secondary key (and a tertiary unique key if total determinism is required).

**Exercise 5.** In Dijkstra, `dist[v] = 5`, while the heap still holds stale entry `(9, v)`. What should a lazy-entry implementation do when polling `(9, v)`?

*Answer:* Discard `(9, v)` because its distance no longer equals `dist[v]`. Process only states whose distance matches the current best known distance.

## Takeaway

A **priority queue** expresses the contract "extract the highest-priority candidate"; a **binary heap** implements it efficiently using the **parent-outranks-children** invariant. Heaps provide `O(1)` `peek`, `O(log n)` `offer`/`poll`, `O(n)` bottom-up build, and `O(n)` space. A correct solution hinges on choosing the right **priority key, tie-breaking rules, and candidate-maintenance conditions**, while proving that greedy selection matches the overall objective.
