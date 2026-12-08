# Monotonic Stacks and Ordering Invariants

Given a sequence of daily temperatures, the question "how many days must you wait for a warmer day?" can be solved by scanning forward for each day. However, that direct approach can compare nearly `n²` pairs of elements. A **monotonic stack** exploits an ordering invariant to find the nearest greater or smaller elements in **`O(n)` time**, even though a single loop iteration may execute many `pop` calls.

This lesson is part of the **Stacks** chapter of **COMPUTER_SCIENCE_DATA_STRUCTURES**. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, emphasizing invariants, operations, and time/space complexity for choosing the right structure. Here, the key is not memorizing a snippet with a `while` loop, but understanding **why the stack is kept ordered**, when elements can be discarded, and which results are guaranteed.

After this lesson, you will be able to:

- Distinguish a standard LIFO stack from a stack with a **monotonic invariant**.
- Choose the right increasing/decreasing stack and comparison operator (`<`, `<=`, `>`, `>=`) for each requirement.
- Prove the correctness of algorithms finding the **nearest greater/smaller** element to the left or right.
- Explain via **amortized analysis** why total `push` and `pop` operations are `O(n)`.
- Implement Python algorithms for *next greater element*, *previous smaller element*, daily temperatures, and largest rectangle in a histogram.
- Handle equal elements, empty arrays, elements with no answer, and memory/ordering constraints.

## 1. Reviewing Stacks and the "Monotonic" Idea

A **stack** is a LIFO (*last in, first out*) data type: the last element pushed is popped first. Basic operations are:

- `push(x)`: add `x` to the top.
- `pop()`: remove and return the top element.
- `top()/peek()`: read the top without removing it.
- `empty()`: check whether empty.

An ordinary stack **imposes no order** on its values. A **monotonic stack** uses conditional `pop` operations to always keep values satisfying a specific ordering relation from **bottom** to **top**.

| Invariant kind | Value sequence from bottom to top | Condition |
| --- | --- | --- |
| **Non-decreasing** | `[1,2,2,5]` | `s[0] <= s[1] <= ...` |
| **Strictly increasing** | `[1,2,5]` | `s[0] < s[1] < ...` |
| **Non-increasing** | `[7,5,5,2]` | `s[0] >= s[1] >= ...` |
| **Strictly decreasing** | `[7,5,2]` | `s[0] > s[1] > ...` |

The labels "increasing stack" or "decreasing stack" are sometimes used loosely for both strict and non-strict variants. **Never infer duplicate handling from the name alone**; explicitly write down the invariant and `pop` condition.

### 1.1. Why Can We Discard Elements from the Stack?

The stack does not need to keep all elements read so far. It keeps only **candidates that remain useful** for the question being solved.

For instance, when finding the nearest greater element to the right, we scan left to right. An element that has not yet found a greater element stays on the stack. When a current value larger than it arrives, we can finalize that element's answer and `pop` it. Because we scan in order, no intermediate element between those two positions was skipped unexamined.

**The monotonic invariant is a consequence of the candidate-eviction rule**, not a requirement that the input be sorted. The input array can be completely unsorted, yet we still maintain an ordered stack of candidates.

### 1.2. Should You Store Values or Indices?

Usually you should store **indices** `i` rather than just values `A[i]`:

- You know both the value `A[i]` and the element's position.
- You can compute distances, such as `i - j` days or next positions.
- You can distinguish elements with **equal values** at different positions.
- You can record the answer for the exact unresolved index.

For example, two `5`s at indices `2` and `7` may have different next greater elements. Storing only the number `5` makes it hard to tell those two pending requests apart.

In the code below, `stack` holds **increasing indices from bottom to top** because we scan left to right. The monotonic invariant applies to the **values at those indices**, not to the index numbers themselves.

## 2. Base Problem: Nearest Greater Element to the Right

Given array `A[0..n-1]`, for each `i`, find the smallest index `j` such that:

```text
j > i  and  A[j] > A[i]
```

If none exists, return `-1`. This problem is commonly called *next greater element* (**NGE**); "greater" here means **strictly greater**, not greater than or equal to.

Example:

```text
Index:            0   1   2   3   4
A:               [2,  1,  2,  4,  3]

Next greater idx: [3,  2,  3, -1, -1]
Next greater val: [4,  2,  4,  —,  —]
```

Notice the `2` at index `0` **cannot** pick the `2` at index `2` as its answer because the values are equal. The nearest greater element for `A[0]` is `4` at index `3`.

### 2.1. Direct Approach and Cost Issue

The straightforward way is, for each `i`, to try `j=i+1,i+2,...` until `A[j]>A[i]`.

```python
def next_greater_bruteforce(a: list[int]) -> list[int]:
    n = len(a)
    result = [-1] * n
    for i in range(n):
        for j in range(i + 1, n):
            if a[j] > a[i]:
                result[i] = j
                break
    return result
```

For a decreasing sequence `[5,4,3,2,1]`, many elements scan the entire remaining tail. Total comparisons reach `Θ(n²)`. We need a way to **share search work across positions** rather than rescanning pairs repeatedly.

## 3. Building a Value-Decreasing Stack

Scan `i` from left to right. The stack stores indices **still awaiting an answer**, such that values `A[index]` from bottom to top are **non-increasing**.

**Rule for processing `A[i]`:**

1. While the stack is non-empty and `A[stack[-1]] < A[i]`, the top element has just met its first greater element: set its answer to `i` and `pop`.
2. Once no top element is smaller than `A[i]`, `push(i)`.
3. After scanning the array, any indices remaining on the stack have no greater element to their right and keep `-1`.

### 3.1. Step-by-Step Trace

For `A=[2,1,2,4,3]`, the stack below is written as **value@index** from bottom to top:

| Element read | Popped top | Answer just resolved | Stack after step |
| --- | --- | --- | --- |
| `2@0` | None | None yet | `[2@0]` |
| `1@1` | None | None yet | `[2@0,1@1]` |
| `2@2` | `1@1` | `answer[1]=2` | `[2@0,2@2]` |
| `4@3` | `2@2`, then `2@0` | `answer[2]=3`, `answer[0]=3` | `[4@3]` |
| `3@4` | None | None yet | `[4@3,3@4]` |
| End | — | `answer[3]=answer[4]=-1` | — |

At `i=2`, the two `2`s are equal, so `2@0` is **not popped**: we use `<`, not `<=`. At `i=3`, `4` is greater than both `2`s, resolving both immediately.

### 3.2. Python Implementation

```python
def next_greater_indices(a: list[int]) -> list[int]:
    """Index of nearest element > A[i] to the right; -1 if none."""
    result = [-1] * len(a)
    stack: list[int] = []  # Unresolved indices; non-increasing values.

    for i, value in enumerate(a):
        while stack and a[stack[-1]] < value:
            j = stack.pop()
            result[j] = i
        stack.append(i)

    return result


data = [2, 1, 2, 4, 3]
indices = next_greater_indices(data)
assert indices == [3, 2, 3, -1, -1]
assert [data[j] if j != -1 else None for j in indices] == [
    4, 2, 4, None, None
]
assert next_greater_indices([]) == []
assert next_greater_indices([5, 5, 5]) == [-1, -1, -1]
```

**Output specification:** the function returns **indices** instead of values. Returning `-1` is a sentinel convention; even if `-1` is allowed in the input data, returning indices stays unambiguous because valid indices are always non-negative.

## 4. Ordering Invariant and Proof of Correctness

Do not merely memorize "pop when you see a larger value." You must explain why that always finds the **nearest** element.

### 4.1. Prefix Invariant

After processing `A[0..i-1]`, the stack contains all indices `j < i` that **have no strictly greater element in `(j,i)`**. Indices on the stack increase from bottom to top, and their values are **non-increasing**:

```text
Indices on stack:  j0 < j1 < ... < jt
Values at indices: A[j0] >= A[j1] >= ... >= A[jt]
```

The invariant has two independent parts:

1. **Unresolved property:** elements currently on the stack still have no answer in the scanned prefix.
2. **Monotonic order:** values from bottom to top are non-increasing.

Keeping order alone while forgetting the "unresolved candidate" meaning is not enough to prove the discovered element is nearest.

### 4.2. Initialization

Before reading the first element, the stack is empty. No candidate has been skipped, and the monotonic relation holds vacuously.

### 4.3. Maintenance When Seeing `A[i]`

If `A[i]` exceeds the value at top `j`, we know:

- `i > j`, because we scan left to right.
- `A[i] > A[j]`, matching the search condition.
- Between the push of `j` and just before step `i`, `j` was never popped. Had any element greater than `A[j]` appeared in between, `j` would have been popped when that element was processed. Hence **no position strictly between `j` and `i` satisfies the condition**.

Therefore, `i` is the **first** strictly greater element to the right of `j`. Setting `result[j]=i` is exact.

We keep popping while the top value is less than `A[i]`. Once the `while` loop stops, either the stack is empty or the top value is `>= A[i]`. Pushing `i` now preserves the non-increasing invariant from bottom to top.

### 4.4. Termination

After scanning the entire array, every index left on the stack never encountered a greater element afterward. No answer exists for it; `-1` is exact.

**Conclusion:** the algorithm returns the index of the nearest strictly greater element to the right for every element, including when duplicates exist.

## 5. Why Is Total Time Still `O(n)`?

The code has a `while` loop nested inside a `for` loop. Syntactically, beginners often jump to `O(n²)`. Yet here **no index can be popped multiple times**.

- Each index from `0` to `n-1` is **pushed exactly once**.
- Once an index is popped, it leaves the stack permanently and is **never pushed a second time**.
- Consequently, across the entire run there are at most `n` pushes and `n` pops.
- Failed comparisons that terminate the `while` loop also happen at most linearly in the number of `for` iterations; remaining basic operations are constant.

Thus total time is **`O(n)`**, even though one single element may pop up to `Θ(n)` indices.

### 5.1. Amortized Analysis via Potential Method

Define **potential** `Φ` as the number of elements currently on the stack. Consider processing one new value with `k` pops followed by one push:

```text
Actual cost:             O(k + 1)
Potential change:        ΔΦ = 1 - k
Amortized cost:          O(k + 1) + (1 - k) = O(1)
```

Written in minimal work units where each pop and push costs one unit, `actual = k+1` and `amortized = actual + ΔΦ = 2`. Across `n` elements, total amortized cost is `O(n)`, so total actual cost is also `O(n)`.

**Note:** `O(1)` **amortized per step** does not mean every step performs a constant amount of work. For example, on `[5,4,3,2,1,6]`, reading `6` at the end pops all five previous indices in one `while` loop; yet each index is still popped at most once over the entire pass.

### 5.2. Space

- The stack holds at most `n` indices, so auxiliary stack space is `O(n)`.
- The result array has length `n`: `O(n)` output space.
- Only a few loop variables need `O(1)` extra.

Do not describe this algorithm as `O(1)` space just because each stack `push/pop` is constant-time. On a non-increasing sequence, nothing is popped before the end, so the stack holds all `n` indices.

## 6. Increasing or Decreasing? Which Comparison Operator?

To find the nearest element to the right, we can **scan left to right and resolve popped indices**. Depending on the query, the pop condition changes:

| Answer sought on the right | Pop condition on seeing `x=A[i]` | Value invariant from bottom to top |
| --- | --- | --- |
| **Strictly greater** (`>`) | `A[stack[-1]] < x` | Non-increasing (`>=`) |
| **Greater or equal** (`>=`) | `A[stack[-1]] <= x` | Strictly decreasing (`>`) |
| **Strictly smaller** (`<`) | `A[stack[-1]] > x` | Non-decreasing (`<=`) |
| **Smaller or equal** (`<=`) | `A[stack[-1]] >= x` | Strictly increasing (`<`) |

On each pop, assign current index `i` as the answer for the popped index. Any index remaining at the end gets `-1`.

**Duplicates matter greatly.** For `A=[3,3,5]`:

- *Next strictly greater* for `A[0]` is index `2`, not `1`.
- *Next greater or equal* for `A[0]` is index `1`.

Changing a single equality sign in the `while` condition changes the problem's semantics.

### 6.1. Finding the Nearest Element to the Left

When finding the nearest element **to the left**, we still scan left to right, but use the stack differently:

1. Pop top elements that **cannot be an answer** for the current value.
2. The remaining top (if any) is the nearest position satisfying the condition.
3. Record the answer for **the current element**, then push the current index.

For example, to find the **previous strictly smaller** element, pop every top with value `>= A[i]`. The remaining stack is strictly increasing in value.

```python
def previous_smaller_indices(a: list[int]) -> list[int]:
    """Index of nearest A[j] < A[i] with j < i; -1 if none."""
    result = [-1] * len(a)
    stack: list[int] = []  # Values at indices are strictly increasing.

    for i, value in enumerate(a):
        while stack and a[stack[-1]] >= value:
            stack.pop()
        if stack:
            result[i] = stack[-1]
        stack.append(i)

    return result


assert previous_smaller_indices([4, 2, 2, 5, 1]) == [
    -1, -1, -1, 2, -1
]
assert previous_smaller_indices([1, 2, 3]) == [-1, 0, 1]
assert previous_smaller_indices([]) == []
```

In `A=[4,2,2,5,1]`, index `3` has value `5`, and its nearest smaller element to the left is `2` at index `2`. The two consecutive `2`s do not conflate "strictly smaller" with "smaller or equal".

### 6.2. Quick Reference Table for Left-Side Queries

| Needed on the left | Pop tops with value | Remaining top is |
| --- | --- | --- |
| Strictly greater (`>`) | `<= A[i]` | Nearest element `> A[i]` |
| Greater or equal (`>=`) | `< A[i]` | Nearest element `>= A[i]` |
| Strictly smaller (`<`) | `>= A[i]` | Nearest element `< A[i]` |
| Smaller or equal (`<=`) | `> A[i]` | Nearest element `<= A[i]` |

In this pattern, the remaining top after popping answers `i`; we do not assign `i` to popped indices as in *next greater*. These are **two closely related templates that answer at different moments**.

### 6.3. Scanning Right to Left

You can also solve "next element to the right" by scanning **right to left** and inspecting the remaining stack top. For example, finding the **first strictly smaller element to the right**:

```python
def next_smaller_from_right(a: list[int]) -> list[int]:
    result = [-1] * len(a)
    stack: list[int] = []

    for i in range(len(a) - 1, -1, -1):
        while stack and a[stack[-1]] >= a[i]:
            stack.pop()
        if stack:
            result[i] = stack[-1]
        stack.append(i)

    return result


assert next_smaller_from_right([4, 2, 2, 5, 1]) == [
    1, 4, 4, 4, -1
]
```

Both scan directions achieve `O(n)`, yet the **invariant and meaning of pop** must be established for the specific direction used. Never mechanically copy a pop condition into the opposite direction without checking its proof.

## 7. Application 1: Days Until a Warmer Temperature

Given array `temperatures`, each index `i` needs the number of days until the first `j>i` with `temperatures[j] > temperatures[i]`. If no such day exists, return `0`.

Example:

```text
Temperatures:   [73, 74, 75, 71, 69, 72, 76, 73]
Days to wait:   [ 1,  1,  4,  2,  1,  1,  0,  0]
```

We use the exact NGE algorithm from section 3, simply changing the output from **index** to **distance** `i-j`.

```python
def daily_temperatures(temperatures: list[int]) -> list[int]:
    wait = [0] * len(temperatures)
    stack: list[int] = []  # Indices without a warmer day yet.

    for i, current in enumerate(temperatures):
        while stack and temperatures[stack[-1]] < current:
            previous_day = stack.pop()
            wait[previous_day] = i - previous_day
        stack.append(i)

    return wait


assert daily_temperatures([73, 74, 75, 71, 69, 72, 76, 73]) == [
    1, 1, 4, 2, 1, 1, 0, 0
]
assert daily_temperatures([70, 70, 70]) == [0, 0, 0]
assert daily_temperatures([]) == []
```

Because `<` is used, an **equally warm** day does not qualify. Each index is pushed/popped at most once, giving `O(n)` time and `O(n)` auxiliary space.

### 7.1. Connection to the Stock Span Problem

*Stock span* asks for the number of consecutive days backward from day `i` where the stock price is **no greater than** today's price. To find the left boundary, pop days with price `<= price[i]`; the remaining top is the **nearest day with a strictly greater price**. Then:

```text
span[i] = i - previous_strictly_greater_index
If no prior greater day exists: previous_index = -1
```

```python
def stock_span(prices: list[int]) -> list[int]:
    result: list[int] = []
    stack: list[int] = []  # Prices at indices are strictly decreasing.

    for i, price in enumerate(prices):
        while stack and prices[stack[-1]] <= price:
            stack.pop()
        previous_greater = stack[-1] if stack else -1
        result.append(i - previous_greater)
        stack.append(i)

    return result


assert stock_span([100, 80, 60, 70, 60, 75, 85]) == [
    1, 1, 1, 2, 1, 4, 6
]
assert stock_span([5, 5, 5]) == [1, 2, 3]
```

Equal prices again show why `<=` is intentional: days with the same price **count toward the span**, so they must be popped when searching for the strictly greater boundary.

## 8. Application 2: Largest Rectangle Area in a Histogram

A histogram consists of bars of width `1` and non-negative heights `heights[i]`. Find the largest area of a contiguous rectangle fitting beneath the bars.

Example:

```text
Index:     0  1  2  3  4  5
Height:    2  1  5  6  2  3
                    ┌─┐
                ┌─┐ │ │
                │ │ │ │
        ┌─┐     │ │ │ │ ┌─┐
        │ │ ┌─┐ │ │ │ │ │ │
        └─┴─┴─┴─┴─┴─┴─┴─┴─┴─┘

Rectangle of height 5, width 2 (bars 2 and 3) has area 10.
```

Idea: each bar `j` has height `h=heights[j]`. Find the widest span containing `j` where every bar is **at least `h`** tall. Both boundaries are blocked by bars **strictly shorter** than `h`.

### 8.1. Increasing Stack and When the Right Boundary Is Found

Maintain a stack of indices with **non-decreasing** heights. When encountering a current bar shorter than the top bar's height, the top bar `j` cannot extend rightward past current position `i`; thus `i` is the **first right boundary strictly shorter** than `heights[j]` during the scan.

After popping `j`:

- `height = heights[j]`.
- `right = i` is the index of the shorter bar being inspected.
- `left = stack[-1]` if the stack is non-empty, or `-1` if empty.
- Usable width is `right - left - 1`.
- Candidate area is `height * (right - left - 1)`.

For bars of equal height, using strict `>` for popping can leave a remaining top equal to `height` (not always a strictly shorter bar). In that case, the span computed for an earlier equal bar might not be the **fullest width** for that height; however, a later equal-height bar popped afterward will cover the entire span, so the **maximum area** remains exact. If you need exact strict boundaries per individual position, pick and prove a consistent tie-breaking rule.

### 8.2. Python Code and Sentinel Element

```python
def largest_rectangle_area(heights: list[int]) -> int:
    """Histogram with width-1 bars; heights must be non-negative."""
    if any(h < 0 for h in heights):
        raise ValueError("Heights must be non-negative")

    stack: list[int] = []  # Non-decreasing heights at indices.
    best = 0
    n = len(heights)

    for i in range(n + 1):
        current = heights[i] if i < n else -1

        # -1 at the final step is less than all non-negative heights,
        # forcing all remaining indices to pop.
        while stack and heights[stack[-1]] > current:
            height = heights[stack.pop()]
            left = stack[-1] if stack else -1
            width = i - left - 1
            best = max(best, height * width)

        if i < n:
            stack.append(i)

    return best


assert largest_rectangle_area([2, 1, 5, 6, 2, 3]) == 10
assert largest_rectangle_area([]) == 0
assert largest_rectangle_area([5]) == 5
assert largest_rectangle_area([2, 2]) == 4
assert largest_rectangle_area([0, 0, 0]) == 0
```

We do not **mutate** the real input array by appending `-1`. It acts purely as a sentinel value at `i=n` to flush the stack, including bars of height `0`. It cleanly handles bars that still lacked a right boundary at the end.

Each bar index is pushed at most once and popped at most once. The entire algorithm takes `O(n)` time and `O(n)` worst-case auxiliary stack space.

### 8.3. Trace of Largest Area Calculation

For `[2,1,5,6,2,3]`:

- At `i=1`, seeing height `1`: pop height-`2` bar at `j=0`, width `1`, area `2`.
- At `i=4`, seeing height `2`: pop height-`6` bar at `j=3`, width `1`, area `6`.
- Still at `i=4`, pop height-`5` bar at `j=2`. Remaining top is index `1` with height `1`; width `4-1-1=2`, area `5*2=10`.
- Remaining pops yield no area larger than `10`.

When designing "two-boundary" algorithms, verify whether **the left/right boundary bars lie inside the rectangle**. The two shorter blocking bars are excluded from width, which is why the formula subtracts `1`.

## 9. Duplicate Elements and Per-Element Contribution Problems

For nearest-element problems, the equality rule decides whether an equal element counts as an answer. In contribution-counting problems such as **sum of subarray minimums**, the equality rule also decides **which subarray gets assigned to which index**, preventing double counting.

Suppose each position `i` has value `A[i]`. To count subarrays where `A[i]` is chosen as the designated minimum, one valid rule is:

- Left boundary `P[i]`: nearest position **strictly less** than `A[i]`.
- Right boundary `N[i]`: nearest position **less than or equal** to `A[i]`.

Then the number of subarrays assigned to `i` is:

```text
(i - P[i]) * (N[i] - i)
```

If no left boundary exists, `P[i]=-1`; if no right boundary exists, `N[i]=n`.

For example, `A=[2,2]` has three non-empty subarrays: `[2]` at index 0, `[2]` at index 1, and `[2,2]`. Under this rule, index `0` contributes `1` subarray and index `1` contributes `2` subarrays. Total is `3`, without double-counting `[2,2]`.

**The symmetric rule is equally valid:** left boundary "less than or equal", right boundary "strictly less". What you must not do is use the **same strict rule** on both sides and assume duplicates won't cause double-counting or missed subarrays.

This example shows that ordering invariants must match the **problem specification**, not just the phrase "increasing stack".

## 10. When to Use a Monotonic Stack, and When Not To

A monotonic stack excels when a problem exhibits all three traits:

1. Data has a fixed **positional order**, typically a sequence or event stream.
2. You need the **nearest** element satisfying `<`, `<=`, `>`, or `>=`, or the boundaries of a span where an element is an extremum.
3. A candidate can be **permanently discarded** upon seeing an element that renders it obsolete, enabling LIFO `pop`.

### 10.1. Comparison with Other Structures

| Requirement | Structure to consider | Why |
| --- | --- | --- |
| **Nearest** greater/smaller element to left/right in a sequence | Monotonic stack | Candidate-eviction invariant yields `O(n)` across the whole array |
| Maximum **in a sliding window** of size `k` | **Monotonic deque**, not a plain stack | Must evict expired items from the front and weaker candidates from the back |
| Retrieve highest-priority item from a dynamically updated set | Heap/priority queue | Inserts and extracts extremum by priority, not positional proximity |
| Look up an item by arbitrary key | Hash table or search tree | Monotonic stack does not support fast arbitrary lookup |
| Support arbitrary range queries and point updates | Segment tree or range structure | Stacks suit single sequential passes better than arbitrary dynamic updates |

**A monotonic stack and a monotonic deque are not the same.** A monotonic deque for sliding-window maximum usually stores indices in decreasing value order to read the max, while also removing **expired indices from the front of the deque**. A stack can only remove from the top, so it cannot handle front expiration by itself.

### 10.2. Streaming Data

For left-to-right *next greater*, elements can be processed as they arrive and answers emitted for popped candidates. However, candidates still on the stack must wait for the future; you cannot tell whether they will have a greater element until the stream ends or an observation horizon is reached.

For long or unbounded streams, unresolved candidates can accumulate; total work for an `n`-element prefix stays linear, yet candidate memory can reach `O(n)`. If earlier positions are mutated mid-stream, invariants built on the scanned prefix can break, requiring recomputation or another structure.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Not clarifying whether "greater" allows equality | Wrong answer on duplicates | Specify `>` vs `>=` and choose the matching pop sign |
| Forgetting the stack stores **indices**, thinking it stores values | Bugs when assigning answers/distances | Always document what stack entries represent |
| Scanning left to right yet assigning answers to `i` on pop | Confuses *next* with *previous* algorithms | For next: assign to the **popped** index; for previous: query the **remaining top** |
| Setting `answer[j]=i` when `A[i]` only equals `A[j]` in strictly greater | Picks the wrong nearest element | Use `<` to pop in strict NGE |
| Concluding `O(n²)` because `while` is inside `for` | Misjudges complexity | Count total pushes/pops: each index at most once |
| Forgetting indices left on the stack | Misses elements with no answer | Initialize result to `-1` or `0` per specification |
| Reading `stack[-1]` without checking non-empty | Out-of-bounds access error | Guard with `while stack` or `if stack` |
| Using values to distinguish duplicate elements | Loses original positions and distances | Store indices or `(index, value)` pairs |
| Using an inconsistent boundary formula in histogram | Off-by-one width errors | Define boundaries clearly as blocking bars excluded from area |
| Using the same strict operator on both boundaries in contribution counting | Double-counts or drops subarrays | Make one boundary strict and the other non-strict |
| Using a stack for sliding-window maximum without front eviction | Retains out-of-window indices | Use a monotonic deque |
| Assuming one pop step is at most `O(1)` | Misjudges per-item latency | Distinguish **per-step worst-case** from **amortized** cost |

### 11.1. Essential Test Cases

```python
assert next_greater_indices([]) == []
assert next_greater_indices([7]) == [-1]
assert next_greater_indices([1, 2, 3]) == [1, 2, -1]
assert next_greater_indices([3, 2, 1]) == [-1, -1, -1]
assert next_greater_indices([3, 3, 4]) == [2, 2, -1]
assert next_greater_indices([-4, -2, -3, 0]) == [1, 3, 3, -1]
assert previous_smaller_indices([2, 2, 1]) == [-1, -1, -1]
assert daily_temperatures([40]) == [0]
assert largest_rectangle_area([1, 2, 3, 4]) == 6
assert largest_rectangle_area([4, 3, 2, 1]) == 6
```

The last two histogram tests return `6` from a rectangle of height `2` width `3` or height `3` width `2`. Testing increasing, decreasing, equal, negative (for NGE), and empty inputs catches equality-sign bugs, missing sentinels, and boundary formula errors.

## 12. Practice Exercises

**Exercise 1 — NGE and stack trace.** For `A=[4,2,5,3,6]`, compute the index of the nearest strictly greater element to the right for each position. Write the stack from bottom to top after each step.

**Exercise 2 — Handling duplicates.** For `A=[2,2,3,2]`, find the result for (a) strictly greater to the right and (b) greater **or equal** to the right. How do the pop conditions differ?

**Exercise 3 — Previous smaller element.** Given `A=[5,1,4,4,2]`, find the index of the nearest strictly smaller element to the left. State the value invariant of the stack used.

**Exercise 4 — Amortized cost.** Consider `n` elements scanned through a monotonic stack. Prove there can be no more than `n` pops across the entire pass, even if a single `while` loop runs many times.

**Exercise 5 — Temperatures.** Given `T=[70,72,72,69,75]`, how many days must each day wait for a **strictly warmer** temperature?

**Exercise 6 — Histogram.** Given `H=[2,1,4,5,1,3,3]`, find the largest rectangle area and state which bars form that rectangle.

**Exercise 7 — Counting subarrays.** For `A=[2,2]`, use a strictly smaller left boundary and a less-than-or-equal right boundary to compute how many subarrays are assigned to each index. Why isn't `[2,2]` double-counted?

**Exercise 8 — Choosing a structure.** A system needs (a) the maximum value over the **most recent 60-minute window** and (b) the next higher event after each recorded event in a log. For each requirement, choose a monotonic stack or monotonic deque and explain why.

<details>
<summary>Answer Hints</summary>

1. Result `[2,2,4,4,-1]`. Stack: after `4@0` is `[0]`; after `2@1` is `[0,1]`; at `5@2` pop `1` and `0`, leaving `[2]`; after `3@3` is `[2,3]`; at `6@4` pop `3` and `2`, leaving `[4]`.
2. (a) Strict NGE: `[2,2,-1,-1]`, pop when top `<` current value. (b) Greater-or-equal NGE: `[1,2,-1,-1]`, pop when top `<=` current value.
3. `[-1,-1,1,1,1]`. After popping values `>=` current value, stack values are strictly increasing and the top (if any) is the nearest smaller element to the left.
4. Each index is pushed once; once popped, it is never pushed again. Hence total pops `<=n`. Combined with `n` pushes and linear loop checks, total time is `O(n)`.
5. `[1,3,2,1,0]`. The two equal `72` days do not count as warmer, so both wait until the `75` day.
6. Largest area is `8`, from the bars of heights `4` and `5` at indices `2` and `3`: a rectangle of height `4` and width `2`.
7. Index `0` gets `1` subarray; index `1` gets `2` subarrays. Total `3`; the tie-breaking rule assigns `[2,2]` to a single unique index.
8. (a) Monotonic deque because expired items must be evicted from the **front** of the window and weaker candidates from the **back**; (b) monotonic stack scanning left to right, resolving candidates when a higher event arrives.

</details>

## 13. Takeaways

**A monotonic stack is a stack with an ordering invariant maintained by popping candidates that are no longer viable.** It does not require sorted input. For nearest-element problems, determine upfront the **scan direction, comparison direction, whether equality is allowed, and who receives the answer on pop**.

Two arguments go hand in hand: **correctness** follows from the unresolved-candidate and ordering invariants; **efficiency** follows from each index being pushed and popped at most once, yielding `O(n)` time and `O(n)` auxiliary space. When finding left/right boundaries of histogram bars, stock spans, or subarray contributions, the same mental template applies—provided the pop condition and duplicate handling match the specification.
