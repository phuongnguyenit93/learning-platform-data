# Top-K, K-Way Merge, and Task Scheduling Applications

Heaps and **priority queues** are very useful whenever a program must repeatedly select a best element by some criterion: highest score, earliest timestamp, lowest cost, or highest urgency. Three classic applications are **top-k** (retaining the k best elements), **merging multiple sorted sequences** (always picking the next smallest element), and **task scheduling** (choosing the next job from a ready queue).

This lesson belongs to the **Heaps and Priority Queues** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will build each application from heap invariants, implement it in Python, analyze time/space complexity, and handle ties and priority updates. The common thread is that a heap keeps the highest-priority element at the root, so each selection takes O(1) to inspect and O(log k) or O(log n) to extract and restore the heap.

## 1. Why Are Heaps Well Suited for Best-Element Selection Problems?

A min-heap keeps the smallest element at the root; a max-heap keeps the largest element at the root. We do not need to sort the entire dataset when the goal is merely extracting a few top elements or repeatedly picking the next element.

| Problem | Element to Extract | Suitable Heap |
| --- | --- | --- |
| Top-k highest scores | Largest score | Min-heap of at most k elements |
| Top-k lowest costs | Smallest cost | Max-heap of at most k elements |
| Merge k ascending sequences | Next smallest element | Min-heap holding head of each sequence |
| Schedule by deadline | Earliest deadline | Min-heap keyed by deadline |
| Schedule by priority level | Highest priority level | Heap keyed by priority key |
| Event simulation | Earliest timestamp | Min-heap keyed by timestamp |

Different applications can use the same structure with different **priority keys**. A heap only guarantees that the element with the best priority key sits at the root; the business meaning of keys, tie-handling rules, and fairness policies are decided by the application.

## 2. What Is the Top-K Problem?

Given n elements and an integer k, we want the **k best elements** under a ranking criterion without necessarily sorting all n elements.

Examples:

- Top 10 highest-revenue products.
- Top 5 most frequent errors in logs.
- Top 20 highest-relevance search results.
- Top 100 largest transactions in a data stream.

Before choosing an algorithm, clarify:

1. Do we want the **k largest** or k smallest elements?
2. If multiple elements tie at the k-th boundary, should all tied elements be returned or strictly k elements?
3. Does the final output need to be sorted?
4. Is all data already in memory or arriving continuously as a stream?
5. Do we need original objects or only references to elements?

These questions determine heap choice, tie-breaking rules, and memory usage.

## 3. Top-K Largest Elements Using a Size-k Min-Heap

To retain the k largest elements, use a **min-heap of at most k elements**. The root is the smallest element in the current top-k group—the weakest threshold currently retained.

Procedure:

1. Read each value x.
2. If the heap has fewer than k elements, push x.
3. If the heap already has k elements and x is not greater than the root, skip x.
4. If x is greater than the root, replace the root with x and sift down.

~~~text
Find top-3 largest from:
[8, 2, 10, 4, 12, 7]

Read 8, 2, 10:
min-heap holds [2, 8, 10]
root = 2 (smallest threshold in top-3)

Read 4:
4 > 2 -> replace root
heap holds [4, 8, 10]

Read 12:
12 > 4 -> replace root
heap holds [8, 12, 10]

Read 7:
7 not > 8 -> skip

Top-3: 8, 10, 12
~~~

The heap holds at most k elements, so auxiliary space is O(k) even when n is huge.

## 4. Implementing Top-K Largest in Python

Python's `heapq` module provides a min-heap. We use `heappush` to insert and `heapreplace` to replace the root:

~~~python
import heapq


def top_k_largest(values, k):
    if k <= 0:
        return []

    heap = []
    for value in values:
        if len(heap) < k:
            heapq.heappush(heap, value)
        elif value > heap[0]:
            heapq.heapreplace(heap, value)

    return sorted(heap, reverse=True)


assert top_k_largest([8, 2, 10, 4, 12, 7], 3) == [12, 10, 8]
assert top_k_largest([5, 1, 9], 5) == [9, 5, 1]
assert top_k_largest([5, 1, 9], 0) == []
~~~

**Why compare against `heap[0]`?** The root is the smallest among the k retained candidates. If x does not exceed the root, there are already k elements greater than or equal to x; x cannot enter the top-k. If x exceeds the root, x must replace the weakest retained element.

`heapreplace` always replaces the root and restores the heap. Call it only after verifying the new element beats the root. Calling it unconditionally could let an inferior element evict a strong candidate.

The function returns the result sorted descending, adding O(k log k) time at the final step. If an unordered set of k candidates suffices, return the heap directly; note that a heap array is not a sorted sequence.

## 5. Top-K Smallest Elements Using a Size-k Max-Heap

To retain the k smallest elements, we need the **largest element among those currently kept** to decide whether to replace it. Hence use a max-heap of size k.

Python `heapq` is a min-heap; for integers or floats we can negate values:

~~~python
import heapq


def top_k_smallest(values, k):
    if k <= 0:
        return []

    heap = []
    for value in values:
        item = -value
        if len(heap) < k:
            heapq.heappush(heap, item)
        elif item > heap[0]:
            # -value > root means value is smaller than
            # the largest retained element.
            heapq.heapreplace(heap, item)

    return sorted((-item for item in heap))


assert top_k_smallest([8, 2, 10, 4, 12, 7], 3) == [2, 4, 7]
~~~

Here the root of the negated-number heap corresponds to the largest original value. If a new element is smaller than that threshold, its negated value exceeds the root and replaces it.

For arbitrary objects, do not assume negation is valid. Use a reverse-ordering wrapper class, an appropriate comparator, or a library function accepting `key` such as `heapq.nsmallest`.

## 6. Top-K by Ranking Score and Handling Ties

In real applications, elements may be objects while the ranking criterion is a field such as `score`, `revenue`, or `frequency`. We can store tuples **(score, sequence, item)**:

- `score` is the ranking score; higher score is better.
- `sequence` records appearance order; earlier items win when scores tie.
- `item` is the original data.

In a min-heap, the root is the weakest candidate: lowest score; on tied scores, a later item with a larger sequence is treated as weaker if `-sequence` is placed in the key.

~~~python
import heapq


def top_k_by_score(items, k, score_of):
    if k <= 0:
        return []

    heap = []
    for sequence, item in enumerate(items):
        score = score_of(item)
        entry = (score, -sequence, item)

        if len(heap) < k:
            heapq.heappush(heap, entry)
        elif entry[:2] > heap[0][:2]:
            heapq.heapreplace(heap, entry)

    # Descending score; on equal scores, earlier sequence comes first.
    best_first = sorted(heap, key=lambda e: (e[0], e[1]), reverse=True)
    return [item for _, _, item in best_first]


products = [
    {"name": "A", "score": 90},
    {"name": "B", "score": 95},
    {"name": "C", "score": 95},
    {"name": "D", "score": 80},
]

result = top_k_by_score(products, 2, lambda item: item["score"])
assert [item["name"] for item in result] == ["B", "C"]
~~~

In this example, the unique `sequence` prevents Python from comparing two dictionaries when scores tie. `-sequence` gives later arrivals a smaller secondary key, placing them closer to the root so they get evicted before earlier tied arrivals.

If the requirement is to return **every element tied at the k-th rank**, output length can exceed k. Then determine the k-th threshold score and re-scan the data to collect all items meeting that threshold; a heap capped at k elements cannot retain evicted tied items on its own.

## 7. Top-K on Continuous Data Streams

Suppose data arrives from a large file, log, or stream that we do not want to hold entirely in RAM. A bounded heap needs only O(k) memory:

~~~text
Stream:
x1 -> x2 -> x3 -> ... -> xn
       |
       v
  min-heap of at most k elements
       |
       v
  current top-k
~~~

After each element:

- If the heap has fewer than k items, push it.
- If the heap is full, compare against the root.
- Replace the root when the new element is better.

At all times, the heap holds the k largest elements seen so far (or all elements if fewer than k have been seen). This is a strong invariant: after reading i elements, the heap holds the top `min(i,k)` elements of the read prefix.

### Invariant Proof

**Base case:** before reading any elements, the heap is empty; that is the top-0 of an empty prefix.

**Inductive step:** assume the heap holds the exact top-k of the first i elements. When reading x:

- If the heap has fewer than k elements, every read element is retained.
- If the heap already has k elements and x does not exceed the root, k retained elements are greater than or equal to x; discarding x preserves the top-k.
- If x exceeds the root, the root was the weakest element in the old top-k. Replacing the root with x yields the exact new top-k.

Thus the invariant holds after every element.

## 8. Top-K Complexity

For n elements and k > 0:

| Approach | Time | Auxiliary Space | When Appropriate |
| --- | --- | --- | --- |
| Full sort | O(n log n) | O(n) if copying | Need the entire sequence sorted |
| Bounded heap | O(n log k + k log k) if sorted output needed | O(k) | k small relative to n, streaming data |
| Bounded heap, unsorted output | O(n log k) | O(k) | Only need the top-k set |
| Quickselect then sort k items | Expected O(n + k log k), worst-case implementation-dependent | Can be O(1) extra if in-place | Data already in RAM, need strong average speed |

As k approaches n, the heap's advantage shrinks; full sorting can be simpler. When k is tiny and n is huge, a bounded heap saves memory and avoids sorting elements certain to be discarded.

For k = 1, top-k simply tracks a single best value in O(n) time and O(1) space. For k = 0 or negative k, the sample API returns an empty list.

## 9. What Is Merging Multiple Sorted Sequences?

Given k ascending sequences:

~~~text
A = [1, 4, 9]
B = [2, 3, 10]
C = [0, 5, 8, 11]
~~~

We want to produce one ascending sequence containing all elements:

~~~text
[0, 1, 2, 3, 4, 5, 8, 9, 10, 11]
~~~

This operation is called **k-way merge**. The naive approach concatenates all sequences and sorts, taking O(N log N) where N is total elements. However, each sequence is already sorted; we only need **the next smallest element among the k sequence heads**.

A min-heap answers that directly: each sequence contributes at most one pending element. The heap root is the smallest element across the current heads.

## 10. K-Way Merge Algorithm with a Min-Heap

Procedure:

1. Push the first element of each non-empty sequence into a min-heap.
2. Pop the smallest root and append it to the output.
3. Fetch the next element from the same sequence that supplied that root.
4. If that sequence still has elements, push the new element into the heap.
5. Repeat until the heap is empty.

~~~text
A = [1, 4, 9]
B = [2, 3, 10]
C = [0, 5, 8, 11]

Initial heap: [0(C), 1(A), 2(B)]

Pop 0(C), push 5(C)
Pop 1(A), push 4(A)
Pop 2(B), push 3(B)
Pop 3(B), push 10(B)
Pop 4(A), push 9(A)
...
~~~

The heap does not hold every element—only **the current head of each non-exhausted sequence**. After each pop, we push at most one replacement element from the chosen source.

## 11. Implementing K-Way Merge for Ascending Arrays

Each heap entry holds:

- Element value.
- Source (sequence) index.
- Position index within that sequence.

The source index serves as a stable tie-breaker when values match; the position index indicates which element to read next.

~~~python
import heapq


def merge_sorted_arrays(arrays):
    heap = []

    # Push the head of each non-empty sequence into the heap.
    for source, values in enumerate(arrays):
        if values:
            heap.append((values[0], source, 0))

    heapq.heapify(heap)

    merged = []
    while heap:
        value, source, index = heapq.heappop(heap)
        merged.append(value)

        next_index = index + 1
        if next_index < len(arrays[source]):
            next_value = arrays[source][next_index]
            heapq.heappush(
                heap, (next_value, source, next_index)
            )

    return merged


arrays = [
    [1, 4, 9],
    [2, 3, 10],
    [0, 5, 8, 11],
    [],
]

assert merge_sorted_arrays(arrays) == [
    0, 1, 2, 3, 4, 5, 8, 9, 10, 11
]
~~~

With at most one entry per source in the heap at a time, the tuple `(value, source, index)` has deterministic comparison even when values tie. Empty sequences are skipped. If elements are not directly comparable, place a comparable sort key in the tuple instead of using raw objects.

## 12. Merging Multiple Iterators or Streams

Sequences need not reside in lists. We can merge iterators, files, or sequential-read streams:

~~~python
import heapq


def merge_sorted_iterables(iterables):
    iterators = [iter(source) for source in iterables]
    heap = []

    for source_id, iterator in enumerate(iterators):
        try:
            first = next(iterator)
        except StopIteration:
            continue
        heap.append((first, source_id, iterator))

    heapq.heapify(heap)

    while heap:
        value, source_id, iterator = heapq.heappop(heap)
        yield value

        try:
            following = next(iterator)
        except StopIteration:
            continue

        heapq.heappush(heap, (following, source_id, iterator))


sources = [
    iter([1, 4, 9]),
    iter([2, 3, 10]),
    iter([0, 5, 8, 11]),
]

assert list(merge_sorted_iterables(sources)) == [
    0, 1, 2, 3, 4, 5, 8, 9, 10, 11
]
~~~

Each iterator has at most one element in the heap. Because `source_id` differs across sources, tuples never compare iterators when values tie. The generator yields one element at a time without materializing all N outputs in memory.

**Input precondition:** each source must be sorted ascending under the same comparison rule. If any source yields decreasing values, the merged output is no longer guaranteed to be sorted.

## 13. Proof That K-Way Merge Produces Correct Output

Before every pop:

1. The heap holds the smallest **not-yet-emitted** element of each non-exhausted source.
2. All unemitted elements of a source are greater than or equal to that source's current head because the source is ascending.
3. The heap root is the smallest among all source heads.

Therefore the root is no greater than any unemitted element from any source. It is the global next smallest element across the union of sequences.

After emitting the root, we advance to the next element from that exact source. All other source heads stay unchanged; the heap invariant is restored via push. Thus the correctness invariant holds for the next iteration.

Repeating until no source has elements remaining emits every element exactly once in non-decreasing order.

## 14. Complexity of K-Way Merge

Let:

- `k` be the number of sources (sequences).
- `N` be the total number of elements across all sources.

| Step | Cost |
| --- | --- |
| Read source heads and build initial heap | O(k) head reads + O(k) heapify |
| Extract one smallest element | O(log k) |
| Push next element from chosen source | O(log k) |
| Merge N elements | O(N log k) |
| Heap memory | O(k) |
| Output list memory | Additional O(N) |

When using a generator, the algorithm's auxiliary space is O(k), excluding internal buffers per source. If materializing an output list, total space is O(N + k).

When `k = 1`, no heap is needed: stream the single source directly in O(N). The `O(N log k)` formula is standard for `k ≥ 2`; a generally safe notation is `O(N log(k + 1))`.

**Compared with concatenate-and-sort:** concatenating everything and sorting costs O(N log N), whereas k-way merge exploits existing order to run in O(N log k). When `k` is much smaller than `N`, savings are substantial.

## 15. Task Scheduling with a Priority Queue

A **scheduler** must choose the next task among those ready to execute. Each task may carry:

- Arrival time.
- Priority.
- Duration.
- Deadline.
- ID or payload data.

A heap does not decide scheduling policy itself. It only retrieves the task with the **smallest or largest priority key** quickly. The application must define clearly:

- Does a smaller or larger number mean higher priority?
- When two tasks share priority, which runs first?
- Can a running task be preempted when a higher-priority task arrives?
- How are canceled or re-prioritized tasks handled?

The example below uses **smaller priority selected first**, breaking ties by earlier arrival.

## 16. Non-Preemptive Scheduling

Under a **non-preemptive** policy, once a task begins running, it runs for its full duration. Tasks arriving while the CPU is busy wait until the next selection point.

~~~python
import heapq


def schedule_non_preemptive(tasks):
    """
    tasks: iterable of (arrival, priority, duration, task_id) tuples
    smaller priority is selected first.
    on equal priority, earlier-arriving task is selected first.
    """
    arrivals = sorted(tasks, key=lambda task: task[0])
    ready = []
    schedule = []

    i = 0
    now = 0
    sequence = 0

    while i < len(arrivals) or ready:
        if not ready and i < len(arrivals) and now < arrivals[i][0]:
            now = arrivals[i][0]

        # Move all arrived tasks into the ready queue.
        while i < len(arrivals) and arrivals[i][0] <= now:
            arrival, priority, duration, task_id = arrivals[i]
            heapq.heappush(
                ready, (priority, sequence, duration, task_id)
            )
            sequence += 1
            i += 1

        priority, order, duration, task_id = heapq.heappop(ready)
        start = now
        finish = start + duration
        schedule.append({
            "task_id": task_id,
            "priority": priority,
            "start": start,
            "finish": finish,
        })
        now = finish

    return schedule


tasks = [
    (0, 2, 4, "A"),
    (1, 1, 2, "B"),
    (2, 1, 1, "C"),
]

result = schedule_non_preemptive(tasks)
assert [item["task_id"] for item in result] == ["A", "B", "C"]
~~~

Result explanation:

- At time 0, only A has arrived so A runs from 0 to 4.
- B and C arrive while A runs; when A finishes, both are in the ready queue.
- B and C share priority 1; B arrived first so B's sequence is smaller and B is picked first.

This models a single CPU and positive-duration tasks. Real schedulers must also handle multi-core CPUs, I/O waits, preemption, missed deadlines, failed tasks, and other states.

## 17. Two Queues: Future Events and Ready Tasks

When tasks arrive in the future, do not put all of them into the ready queue upfront. Two structures can be used:

- **Future events:** min-heap keyed by arrival time, telling which event arrives next.
- **Ready queue:** heap keyed by priority, selecting the best ready task.

~~~text
Future events (min-heap by timestamp)
             |
       arrival <= now
             v
Ready queue (heap by priority)
             |
       pop highest-priority task
             v
          CPU / worker
             |
          complete
~~~

When the ready queue is empty, the scheduler advances its clock to the next arrival time and moves arrived tasks into the ready queue. When the CPU finishes a task, the scheduler selects the best currently ready task.

The two heaps use different priority keys because they answer two different questions: **when does a task arrive** and **which ready task runs next**.

## 18. Priority Updates, Cancellation, and Preventing Starvation

### Priority Changing Over Time

A task's priority may increase after waiting long. This policy is called **aging** and reduces the risk of low-priority tasks suffering *starvation*.

Never mutate a priority field directly inside a queued heap entry. The heap does not automatically detect key changes, so invariants can break. Instead:

- Remove the old entry using a structure supporting position updates and re-insert; or
- Use **lazy invalidation**: increment the task's version and push a new entry; on pop, discard entries with outdated versions.

Lazy invalidation example:

~~~python
import heapq


class MutablePriorityQueue:
    def __init__(self):
        self.heap = []
        self.version = {}
        self.sequence = 0

    def put(self, task_id, priority):
        version = self.version.get(task_id, 0) + 1
        self.version[task_id] = version
        heapq.heappush(
            self.heap,
            (priority, self.sequence, task_id, version),
        )
        self.sequence += 1

    def cancel(self, task_id):
        # Invalidate all pending entries for task_id.
        self.version[task_id] = self.version.get(task_id, 0) + 1

    def pop(self):
        while self.heap:
            priority, order, task_id, version = heapq.heappop(self.heap)
            if self.version.get(task_id) == version:
                return task_id, priority
        raise IndexError("priority queue is empty")


queue = MutablePriorityQueue()
queue.put("job-A", 5)
queue.put("job-B", 3)
queue.put("job-A", 1)  # Update A; priority-5 entry is stale.
assert queue.pop() == ("job-A", 1)
assert queue.pop() == ("job-B", 3)
~~~

`put` handles both insertion and priority updates. `cancel` invalidates existing entries; if the task is re-added later, `put` issues a newer version. This is simple, yet the heap retains stale entries until popped; long-running systems need periodic **compaction/rebuild** if stale entries accumulate heavily.

### Aging Does Not Happen Automatically Just Because a Heap Is Used

If priority is defined from waiting time, e.g. `effective_priority = base_priority - aging_rate * waiting_time`, two tasks' relative order can change even without new insertions. A heap does not update positions automatically as time passes.

A scheduler with aging needs an explicit update policy, such as:

- Recompute priorities periodically and rebuild the heap.
- Update entries at scheduled checkpoints.
- Use per-priority queues and promote tasks across queues per time quantum.

**Never mutate comparison keys directly inside a heap entry.**

## 19. Comparing the Three Applications and Common Mistakes

| Application | What Does the Heap Hold? | Meaning of Each Pop | Primary Complexity |
| --- | --- | --- | --- |
| Top-k | At most k best candidates | Inspect/replace weakest candidate to evaluate new element | O(n log k), O(k) space |
| K-way merge | One current head from each source | Emit next global smallest element | O(N log k), O(k) space |
| Scheduler | Ready tasks | Pick ready task with best priority | O(log r) per enqueue/dequeue with r ready tasks |

### Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Using a max-heap for top-k largest without checking root | Can evict strong candidates by mistake | Keep a min-heap so root is the weakest item in top-k |
| Replacing top-k root unconditionally | Inferior element can displace a strong one | Replace only when candidate beats root |
| Assuming the heap array is sorted | Returns top-k in wrong order | Sort the k results separately if ordered output is required |
| Not defining a tie-break | Unstable results on equal priorities | Add sequence or secondary key |
| Merging k sequences by sorting all items together | Wastes pre-existing sorted order | Keep a heap of one head per source |
| Pushing every item from all sequences into the heap | Costs O(N) space | Keep at most one head per source |
| Forgetting to push next item from popped source | Drops elements | After popping a head, push the next item from that same source |
| Unsorted input source | K-way merge may emit out-of-order items | Enforce precondition that every source is sorted |
| Heap tuple falls through to payload comparison | `TypeError` when secondary keys match | Put unique `source_id`/`sequence` before payload |
| Putting unarrived tasks in ready queue | Scheduler may run tasks too early | Separate future events from ready queue |
| Mutating priority in place inside heap | Heap loses invariant | Remove/re-insert or use lazy invalidation |
| Lacking aging/fairness policy | Low-priority tasks can starve | Choose fairness policy and update priorities safely |
| Confusing priority scheduling with deadline scheduling | Picks wrong task per business rules | Define priority key explicitly |
| Expecting a heap to enforce task dependencies | Runs task before prerequisites finish | Admit tasks to ready queue only once dependencies clear |

**Task dependencies:** if B may run only after A, a heap does not enforce that dependency on its own. The system needs a dependency graph tracking unfinished prerequisites (indegree) and should push tasks into the ready queue only when their prerequisite count drops to 0. The heap selects only among eligible tasks.

## 20. Heap Selection Workflow and Self-Check Questions

When applying a heap to a problem:

1. **Identify the question to answer:** largest/smallest elements, next sequence head, or best ready task?
2. **Choose heap direction:** min-heap if smallest goes first; max-heap if largest goes first.
3. **Define the priority key:** score, value, timestamp, deadline, or priority.
4. **Define tie-breaking:** FIFO, source order, ID, or another stable rule.
5. **Bound heap size when possible:** top-k holds only k candidates; k-way merge holds at most k heads.
6. **Handle updates/cancellations:** never mutate comparison keys directly inside the heap.
7. **Define readiness conditions:** schedulers admit only arrived, dependency-satisfied tasks into the ready queue.
8. **Measure costs accurately:** total items `n`, candidates/sources `k`, ready tasks `r`, and output volume.

### Self-Check Questions

1. Why does top-k largest use a min-heap of size k?
2. What threshold does the root of a top-k heap represent?
3. When is a new element allowed to replace the root?
4. Why does a bounded heap need only O(k) memory when streaming n elements?
5. If all elements tied at the k-th boundary are needed, why may a size-k heap fall short?
6. How many elements from each source does k-way merge keep in the heap?
7. Why is the heap root in k-way merge always the global next smallest element?
8. Under what conditions does k-way merge take O(N log k) time and O(k) space?
9. Why is `source_id` needed in the heap tuple when values can collide?
10. Distinguish the future events queue from the ready queue in a scheduler.
11. How does non-preemptive differ from preemptive scheduling?
12. Why can mutating priority in place break the heap invariant?
13. How does lazy invalidation use versions to discard stale entries?
14. How does aging mitigate starvation, and why must the heap be updated when priorities change?
15. Why can't a heap automatically enforce prerequisites between tasks?

**Key Takeaways:** top-k largest uses a **min-heap of at most k elements** so the root is the weakest candidate and is replaced only when a better element arrives; k-way merge uses a **min-heap of at most one head per source**, popping the smallest item and pushing the next item from that same source; a scheduler uses a **priority-ordered ready queue** holding only ready tasks. All three exploit O(1) peek and O(log heap-size) push/pop, while requiring explicit rules for tie-breaking, updates/cancellations, and fairness. A heap picks the best element in the current set; application policy decides which elements belong in that set and what "best" means.
