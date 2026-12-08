# Pattern Recognition and Reusing Solutions for Similar Problems

In computational thinking, **pattern recognition** is the ability to spot meaningful commonalities across multiple problems, datasets, or sequences of operations. When that commonality is clear enough, we can **reuse a well-understood solution** instead of building everything from scratch. What gets reused is the *logical structure of the solution*, not necessarily the exact same code or an identical solution down to every detail.

For example, a learning platform wants to count visits per lesson; a store wants to count orders by status; a server wants to count errors by HTTP status code. Three different business domains, yet all share the same pattern: **iterate over each record → extract a grouping key → increment the corresponding counter**. Recognizing this pattern lets us share the same mental model, data structures, and tests.

This lesson belongs to the **Computational Thinking** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** course. Pattern recognition connects computational thinking to data representation, logic, algorithms, data structures, and complexity; it also helps explain why certain solutions recur across applications, operating systems, networks, and databases.

## 1. Learning Outcomes

After this lesson, you can:

- Distinguish surface similarity from similarity in **problem structure**.
- Describe a pattern by its inputs, outputs, invariants to maintain, applicability conditions, and complexity.
- Map a new problem onto familiar patterns such as **counting by key**, **searching on a monotonic condition**, or **graph traversal**.
- Reuse solutions in the form of algorithms, functions, data structures, or testing procedures, while identifying which parts need adjustment.
- Find counterexamples to detect cases where applying a pattern would be wrong.

## 2. What Is a Pattern in a Problem?

A **pattern** is a recurring structure, relationship, or regularity that is stable enough to be predicted, processed, or solved using the same underlying principle.

Patterns can be recognized at multiple levels:

| Observation Level | Recognition Question | Example |
|---|---|---|
| Data pattern | Which records share a shape or attributes? | Network logs all contain timestamp, status code, and source address. |
| Operation pattern | Which steps repeat for each element? | Read record, extract key, update total. |
| Relationship pattern | How are objects connected structurally? | Network nodes and links form a graph. |
| Condition pattern | Is there a rule that eliminates many possibilities at once? | If one capacity level suffices, every larger capacity also suffices. |

**Surface similarity is not enough to share an algorithm.** Two problems may both involve a “list of numbers,” yet one asks for the maximum value while the other asks for the maximum contiguous subarray sum. They share the input data type, but their goals, intermediate states, and solution strategies can be completely different.

Conversely, different business domains can still share the same pattern:

- Finding how many times each word appears in a document.
- Finding how many products belong to each category.
- Finding how many times each error code appears in system logs.

All of them are **frequency-by-key counting** problems.

### 2.1. Signs of a useful pattern match

A commonality is usually worth considering when:

1. It can be described with the same **input types and output requirements** after stripping away business-specific details.
2. The same **invariant** or update rule makes the solution correct.
3. The **key assumptions** match, such as sorted data, non-negative weights, or undirected connections.
4. The solution has an acceptable **computational cost** in both contexts.

An *invariant* is a property maintained throughout the execution of an algorithm. For example, when counting events, after processing a prefix of the data, the counter for each key must equal the number of times that key appeared in that prefix. That is why logic matters far more than matching variable names or UI screens.

## 3. From a Concrete Problem to a Reusable Pattern

A pragmatic approach is to rewrite each problem using the same frame:

| Component | Question to Answer |
|---|---|
| Input | What objects are present? Are they sorted, or can they be missing or duplicated? |
| Output | Should we return a count, a list, a boolean decision, or an optimal choice? |
| Core relationship | Do we need to count, compare, group, find a path, or choose an option? |
| Constraints | What are the limits on element count, value range, memory, time, and processing order? |
| Invariant / correctness condition | Throughout the solution, what property must always hold? |
| Edge cases | What happens on empty input, duplicates, a single element, or very large data? |

Take an example:

> “Count errors by HTTP code in a day.”

This can be abstracted to:

> “Given a sequence of records, extract a key from each record and compute the frequency of each key.”

When “HTTP code” is replaced by “lesson type” or “order status,” **the pattern remains intact**—only the key extractor and the meaning of the result change. Moving from a specific description to this general structure is **abstraction**; recognizing that multiple situations share that structure is **pattern recognition**. The two skills complement each other, though they are not identical.

## 4. Example 1: Reusing the Count-by-Key Pattern

### 4.1. Solving a concrete problem

Suppose the input consists of event types from a learning platform:

```text
["view", "complete", "view", "start", "view", "complete"]
```

Desired output:

```text
{"view": 3, "complete": 2, "start": 1}
```

A straightforward solution iterates over the sequence once using a map (*dictionary/hash map*) from event key to occurrence count:

```python
def dem_theo_loai(su_kien: list[str]) -> dict[str, int]:
    dem: dict[str, int] = {}

    for loai in su_kien:
        dem[loai] = dem.get(loai, 0) + 1

    return dem


du_lieu = ["view", "complete", "view", "start", "view", "complete"]
print(dem_theo_loai(du_lieu))
# {'view': 3, 'complete': 2, 'start': 1}
```

After processing the first `i` elements, `dem[k]` equals the number of times key `k` appeared in those `i` elements. Each loop iteration increments exactly one counter, preserving the invariant. When the loop finishes, the result gives the frequencies for the entire dataset.

With `n` records and `k` distinct keys, the **average** time is `O(n)` when hash-table lookups and updates take `O(1)` average time; auxiliary memory is `O(k)`. This is not an `O(1)` guarantee for every individual operation across all hashing scenarios.

### 4.2. From a specific solution to a reusable tool

The next step is turning the **key extraction** rule into a function parameter:

```python
from collections.abc import Callable, Iterable
from typing import Hashable, TypeVar

T = TypeVar("T")


def dem_theo_khoa(
    ban_ghi: Iterable[T],
    lay_khoa: Callable[[T], Hashable],
) -> dict[Hashable, int]:
    ket_qua: dict[Hashable, int] = {}

    for muc in ban_ghi:
        khoa = lay_khoa(muc)
        ket_qua[khoa] = ket_qua.get(khoa, 0) + 1

    return ket_qua


don_hang = [
    {"id": 101, "status": "new"},
    {"id": 102, "status": "paid"},
    {"id": 103, "status": "new"},
]

print(dem_theo_khoa(don_hang, lambda don: don["status"]))
# {'new': 2, 'paid': 1}
```

By separating the stable part from the variable part, the function works for many record types. **Applicability condition:** the value returned by `lay_khoa` must be usable as a dictionary key (*hashable*, such as a string, number, or tuple of hashable elements).

Do not generalize prematurely. If there is only one use case, a simple function may be easier to read. When multiple situations genuinely share a pattern, abstraction reduces duplication on solid grounds.

### 4.3. “Almost identical” cases that require modifying the solution

- **Counting unique users:** you cannot simply increment a counter for every event; you must identify the user key and use a deduplication mechanism, typically a *set*.
- **Counting in 5-minute windows:** time must be incorporated into the grouping key or window state must be maintained.
- **Counting on data too large for RAM:** you may need streaming, partitioning, or pushing aggregation down to the database.
- **Multiple processes updating the same counter:** concurrent access must be handled; single-threaded algorithmic correctness does not automatically guarantee correctness when multiple threads update shared state.

The key point: **the “count by key” pattern remains useful, but changed constraints must not be ignored**.

## 5. Example 2: Recognizing Monotonicity to Find an Optimal Answer

Patterns do not lie only in loops—they can also lie in the **true/false relationship across candidate answers**.

### 5.1. The package delivery problem

There are packages with weights in order:

```text
[3, 2, 2, 4, 1, 4]
```

Each day, a truck carries a **contiguous** group of packages; the order cannot be changed. Find the **minimum capacity** needed to ship all packages in **at most 3 days**.

This is a minimum-value optimization problem. Testing every capacity sequentially works conceptually, but takes too long when the value range is wide.

Shift perspective: given a capacity `C`, we can check *whether all packages can be shipped in at most 3 days*. Call that check `du_suc_chua(C)`.

If capacity `C` suffices within 3 days, then any capacity `C' ≥ C` also suffices. The property “once true, all larger values are also true” is called **monotonicity of the feasibility condition**.

Thus the capacity range looks like:

```text
Not enough | Not enough | ... | Not enough | Enough | Enough | Enough | ...
                                               ^
                                       Minimum threshold
```

That is the signature of the **binary search on the answer** pattern.

### 5.2. Implementation

```python
def so_ngay_can(trong_luong: list[int], suc_chua: int) -> int:
    ngay = 1
    tai_hien_tai = 0

    for kien in trong_luong:
        if kien > suc_chua:
            raise ValueError("Capacity cannot be smaller than a single package weight")

        if tai_hien_tai + kien <= suc_chua:
            tai_hien_tai += kien
        else:
            ngay += 1
            tai_hien_tai = kien

    return ngay


def suc_chua_nho_nhat(trong_luong: list[int], gioi_han_ngay: int) -> int:
    if not trong_luong or gioi_han_ngay < 1:
        raise ValueError("Need packages and a valid day limit")
    if any(kien < 0 for kien in trong_luong):
        raise ValueError("Weights must be non-negative")

    trai = max(trong_luong)
    phai = sum(trong_luong)

    while trai < phai:
        giua = (trai + phai) // 2

        if so_ngay_can(trong_luong, giua) <= gioi_han_ngay:
            phai = giua
        else:
            trai = giua + 1

    return trai


print(suc_chua_nho_nhat([3, 2, 2, 4, 1, 4], 3))
# 6
```

- **Lower bound:** capacity must be at least the weight of the heaviest package.
- **Upper bound:** total weight is always enough to carry everything in one day.
- **Feasibility check:** greedily load consecutive packages until the next package exceeds capacity, then move to a new day. With non-negative weights, this uses the fewest days for a fixed capacity.
- **Search invariant:** the smallest feasible threshold always lies in `[trai, phai]`. If `giua` is enough, keep the left half; if not, discard all values less than or equal to `giua`.

The result is `6`: packages can be split into `[3, 2]`, `[2, 4]`, and `[1, 4]`. With capacity `5`, at least 4 days are needed.

With `n` packages, each check takes `O(n)`; the number of checks grows logarithmically with the size of the search range. Total time is `O(n log(S − M + 2))`, where `S` is total weight and `M` is maximum weight; this expression also covers the case where the search range has only a single value. Extra memory for checking/searching is `O(1)` beyond input data.

### 5.3. Recognizing the pattern in another problem

Suppose a service needs to determine the **minimum number of servers** to handle traffic within a target latency. The same pattern may appear if we can formulate the condition:

> “With `k` servers, does the system meet the target latency?”

To reuse binary search, we must **prove or establish** that when `k` servers meet the target, `k + 1` servers also meet it under the model being analyzed. In real systems, adding servers can sometimes introduce coordination overhead or new bottlenecks; therefore monotonicity cannot simply be assumed from the delivery example.

**Lesson:** do not reach for binary search just because the output is a number. Identify and verify the monotonic rule first.

## 6. Example 3: Same Graph Structure, Different Object Names

Consider three scenarios:

1. Find the fewest steps from classroom A to classroom B through doors.
2. Find the fewest hops for a packet to travel from a source router to a destination router.
3. Find the fewest intermediate connections between two people in a network.

If objects are modeled as **vertices** and navigable connections as **edges**, all three problems reduce to **shortest path by number of edges** on an unweighted graph.

Under those conditions, **breadth-first search (BFS)** is an appropriate solution pattern:

```python
from collections import deque


def so_buoc_ngan_nhat(do_thi: dict[str, list[str]],
                      bat_dau: str, dich: str) -> int | None:
    hang_doi = deque([(bat_dau, 0)])
    da_tham = {bat_dau}

    while hang_doi:
        dinh, so_buoc = hang_doi.popleft()

        if dinh == dich:
            return so_buoc

        for ke in do_thi.get(dinh, []):
            if ke not in da_tham:
                da_tham.add(ke)
                hang_doi.append((ke, so_buoc + 1))

    return None
```

BFS explores vertices at distance 0, then 1, then 2 edges, and so on. Therefore, the first time it reaches the destination, the step count obtained is minimal in an unweighted graph. Time is `O(V + E)` and memory is `O(V)` with an adjacency list, where `V` is the number of vertices and `E` is the number of edges.

**Condition to revisit:** if each link has a different latency and the goal is minimum total latency, counting edges is no longer equivalent to optimizing cost. With non-negative weights, Dijkstra may be needed instead of BFS; with negative weights, other methods and negative-cycle conditions must be considered. We still recognize the “shortest path” pattern, but algorithm selection must follow edge properties.

## 7. Common Algorithmic Patterns

The table below provides **hypotheses to consider**, not an automatic formula that dictates the solution.

| Clue in the Problem Statement | Potentially Suitable Pattern | Conditions to Check |
|---|---|---|
| Need to group statistics by category or detect duplicate keys | Hash table / set | Key definition, equality rule, memory cost |
| Need to search in sorted data | Binary search | Ordering guaranteed, how duplicates are handled |
| Need to find the first threshold satisfying a condition | Binary search on the answer | True/false condition is **monotonic** |
| Need to inspect contiguous segments while expanding/shrinking | *Sliding window* | Can the metric update as bounds move? Are non-negative numbers assumed? |
| Need to coordinate both ends of a sequence | *Two pointers* | Is data sorted or is there a rule eliminating choices? |
| Need the fewest steps between states | BFS | Does every transition have equal cost? |
| Need to explore all connected components | DFS or BFS | Edge definition, directionality, visited tracking |
| Optimization problem with overlapping subproblems | Dynamic programming | Correct state, transitions, and subproblem structure |
| Data has a hierarchical parent–child structure | Tree traversal / recursion | Base case, depth, risk of infinite loops if cycles exist |

One solution can combine multiple patterns. For instance, access-log analysis can **group by user**, **sort by time**, and then use **two pointers** to count accesses within a moving time window. Decomposing into smaller parts makes it easier to identify individual patterns and combine them deliberately.

## 8. Reusing Solutions in Real Systems

Pattern recognition is also valuable outside algorithmic exercises.

### 8.1. Operating systems: many tasks waiting to be served

Tasks such as request handling, job scheduling, or queue dispatching all share **units of work** waiting for resources. We can start from a queue pattern:

- New work is added to a waiting structure.
- A scheduler picks work according to a policy.
- The work is processed and state is updated.

However, FIFO, priority queues, and time-slicing schedulers are not equivalent. The shared pattern identifies the **state structure**, while goals such as fairness, latency, or priority determine the specific policy.

### 8.2. Networks: recognizing state and controlled retries

When sending messages over a network, we encounter the pattern **send request → wait for acknowledgment → handle timeout → retry**. This pattern involves timeouts and retries.

However, “retrying” does not guarantee an action executes only once. If the receiver already processed the request but the response was lost, the sender may repeat the request. To reuse the pattern safely in operations like payments or order creation, **idempotency keys** and duplicate-request detection rules may be needed.

### 8.3. Databases: filter, group, aggregate

The count-by-key pattern from Section 4 can be expressed as a query:

```sql
SELECT status, COUNT(*) AS so_luong
FROM orders
GROUP BY status;
```

Logically, this is still grouping records by `status` and counting each group. Yet databases bring details to examine such as `NULL` values, indexes, table size, and execution plans. Reusing the **idea** does not mean cost or edge behavior will match an in-memory dictionary identically.

These three contexts illustrate the same mindset: find the stable part of the processing structure, then choose mechanisms matching system constraints.

## 9. A Workflow for Recognizing and Reusing Patterns

When facing a new problem, go step by step:

1. **Define the exact goal.** Write down inputs, outputs, and correctness criteria. “Fastest” could mean fewest steps, least time, or least resources; these goals differ.
2. **Create a few small examples.** Include typical cases and edge cases: empty, duplicate, sorted, out of order, or large values.
3. **Look for repeated actions or relationships.** Are we counting by key, narrowing an interval, traversing connections, or caching subproblem results?
4. **State the pattern abstractly.** For example: “Find the smallest integer where a monotonic predicate switches to true.”
5. **Check assumptions.** Verify order, value domain, weights, monotonicity, memory limits, and concurrency environment.
6. **Explain why the solution works.** Use invariants, proof by contradiction, or case analysis. If you cannot explain it, do not reuse blindly.
7. **Adapt the specific parts.** You may swap the key extractor, neighbor generator, validity check, or result reconstruction while keeping the core intact.
8. **Test with counterexamples.** Search for inputs that break assumptions; compare against a simple brute-force solution on small datasets when possible.
9. **Evaluate cost.** Check whether `n`, value range, and memory make the solution viable; benchmark when needed.

The workflow can be illustrated as a decision chain:

```text
New problem
    ↓
Describe inputs / outputs / constraints
    ↓
Recognize a structure like a known problem?
    ├─ Not yet → Decompose, try small examples, look for recurring relationships
    └─ Yes
         ↓
    Do the core assumptions still hold?
         ├─ No → Adapt the pattern or choose a different algorithm
         └─ Yes
              ↓
         Apply + verify correctness
              ↓
         Test edge cases + evaluate complexity
```

## 10. Common Mistakes

**1. Confusing same data with same goal.** The same array of numbers can host a search, ranking, optimization, or counting problem; the data type name does not decide the algorithm.

**2. Applying a pattern without checking conditions.** Two pointers relying on order will fail on an unsorted sequence. BFS finds the fewest edges, not the minimum total cost on a graph with varying edge weights.

**3. Inferring a pattern from too few examples.** A rule that holds for the first 3 cases may not hold for all inputs. Actively look for inputs that refute your hypothesis.

**4. Abstracting away necessary information.** Keeping only “user ID” while dropping timestamps makes it impossible to distinguish one valid login from two sessions at different times if the domain requires it.

**5. Reusing code while forgetting system conditions.** Streaming, distributed, or concurrently updated data can alter correctness, synchronization needs, and storage costs.

**6. Optimizing before knowing what the problem actually needs.** A direct `O(n²)` solution is sometimes enough for a few dozen elements and easy to verify; a more complex solution is only worth choosing when input limits or operational requirements truly demand it.

## 11. Self-Check Practice Exercises

### Exercise 1 — View statistics

A service stores records `(user_id, lesson_id, time)`. Count the **number of distinct users** for each lesson.

**Question:** Can you use `dem_theo_khoa` from Section 4 unchanged? What must change?

<details>
<summary>Hints and solution approach</summary>

You cannot just count every record, because a single user can view the same lesson multiple times. For each `lesson_id`, maintain a set of seen `user_id` values, then take the set size. The pattern is still grouping by key, but the per-group aggregation changes from “increment counter” to “add to set.” With hash maps and sets, average time is linear in the number of records, and extra memory depends on the number of distinct user–lesson pairs.

</details>

### Exercise 2 — Choosing a traversal structure

There is a map of rooms where passing through each door takes one step. We need the fewest steps from room A to room B. Later the problem changes: each door has a different, non-negative traversal time.

**Question:** Which part of the pattern stays the same, and which part must change?

<details>
<summary>Hints and solution approach</summary>

Both can be modeled as graphs with rooms as vertices and doors as edges. The minimum-steps case suits BFS on an unweighted graph. When minimizing total time with non-negative edge costs, it is still a shortest-path problem, but typically uses Dijkstra. You must change how the next vertex is selected and how costs are updated.

</details>

### Exercise 3 — Recognizing monotonicity

Given a sequence of positive integers and a threshold `T`, find the minimum length of a contiguous subarray whose sum is at least `T`.

**Question:** Which pattern should be considered? Why does “positive integers” matter?

<details>
<summary>Hints and solution approach</summary>

A sliding window with two pointers is a good candidate. Expanding the right boundary does not decrease the sum; shrinking the left boundary does not increase it. This allows maintaining the window and finding the answer in `O(n)` time. If negative numbers are allowed, this property breaks, so simple window expansion/contraction can miss the answer; other methods must be considered.

</details>

### Exercise 4 — Finding a counterexample

A team proposes using binary search to find the “optimal number of employees” because “more people always finish the work faster.”

**Question:** Is that conclusion well-founded?

<details>
<summary>Hints and solution approach</summary>

Not yet. You must precisely define the objective function, value domain, and feasibility condition. In an idealized work-splitting model, more employees might never worsen completion time. However, coordination overhead, resource limits, or access contention can make actual time non-monotonic. Apply binary search only after proving the condition is monotonic in the model being used.

</details>

## 12. Core Takeaways

Good pattern recognition does not stop at “this problem looks like that one.” It answers four questions:

1. **Where is it similar?** — Which data structure, operation, relationship, or condition is repeating?
2. **Why is it reusable?** — Which invariants and assumptions keep the old solution valid?
3. **What must change?** — Data key, update rule, storage structure, stopping condition, or execution environment?
4. **How do we verify it?** — What counterexamples, edge cases, correctness arguments, and performance limits apply?

When you answer these four questions clearly, you gradually build a **problem-solving pattern library**: each new problem deepens your grasp of old patterns while adding conditions and exceptions you had not encountered before. This is an important bridge from computational thinking to algorithm design and real-world software engineering.
