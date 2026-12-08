# Inputs, Outputs, Intermediate State, and Invariants

> **Chapter:** Algorithm Foundations  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS — building a foundation in computer science through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting to how programs operate across operating systems, networks, databases, and real-world problems.

A piece of code can yield correct results on a few examples yet still fail on empty data, duplicate elements, or values near boundaries. To understand *why* an algorithm is correct, we must look deeper than the input and final result: **after each step, what information is the program holding, and what property is still guaranteed to be true?**

The four concepts **input, output, intermediate state, and invariant** form that mental framework. The input defines the concrete problem instance; the output defines the goal; the intermediate state records progress; the invariant describes a property maintained at specific points during execution. Combined with reasoning about **progress and termination**, they provide a systematic way to construct and verify algorithms.

After this lesson, you will be able to:

1. Clearly write the input domain, output, preconditions, and postconditions of an algorithm.
2. Identify the variables forming the state and trace state across iterations.
3. State a sufficiently strong loop invariant, checking it at initialization, updates, and termination.
4. Distinguish **invariant**, **termination condition**, **postcondition**, and **progress measure**.
5. Prove correctness of summation and insertion-position binary search algorithms.
6. Detect off-by-one bugs, data loss, wrong branch conditions, and violated input assumptions.
7. Relate invariants to data structures, concurrent programs, databases, and request-processing systems.

## 1. Four Components of an Algorithm

Consider the problem of summing integers in a list:

~~~text
Input:   [4, -1, 7]
Output:  10
~~~

Looking only at those two lines does not reveal how the program computes the answer. A left-to-right scanning algorithm can maintain two variables: **the current position being examined** and **the sum of elements processed so far**.

~~~text
Input
  [4, -1, 7]
      │
      ▼
State (i=0, total=0)
      │ inspect 4
      ▼
State (i=1, total=4)
      │ inspect -1
      ▼
State (i=2, total=3)
      │ inspect 7
      ▼
State (i=3, total=10)
      │
      ▼
Output 10
~~~

| Component | Which Question Does It Answer? | In the Example |
|---|---|---|
| **Input** | What data does the algorithm receive? | Integer list `items` |
| **Output** | What result must the algorithm return? | Sum of all elements |
| **Intermediate state** | At the current step, what do we know or have processed? | Pair `(i, total)` |
| **Invariant** | What property must hold at chosen processing checkpoints? | `total` equals the sum of `items[0:i]` |

An invariant is an **assertion about state**, not a separate data variable. The variable `total` may continually change; what remains invariant is the **relationship** between `total` and the portion of data processed so far.

## 2. Input: Data and Assumptions Must Be Stated Clearly

**Input** is the data received by one execution of an algorithm. For an algorithm to be well-defined, we usually need to specify:

- **Quantity and data types:** a single integer, two floats, an array of numbers, a graph, or a character string?
- **Value domain:** are negative numbers, zero, empty arrays, or duplicate elements allowed?
- **Relationships among fields:** is the sequence already sorted; must start date precede end date?
- **Representation conventions:** 0-based or 1-based indexing, byte or character units, signed or unsigned numbers?
- **Mutability:** does the algorithm only read the input, or is it allowed to modify it in place?

For the summation problem, a simple specification could be:

> Receive a finite list of **integers**; the list may be empty and contain negative numbers. Return the mathematical sum of all elements without modifying the input list.

This example has concrete consequences: the sum of an empty list is **0**; for `[4, -1, 7]`, the sum is **10**, not 12; one must not assume "the sum increases after every step," because encountering a negative number can decrease the sum.

### 2.1. Precondition

A **precondition** is what is assumed true before the algorithm starts. In program logic, it is commonly denoted \(P\).

For example, with binary search, a precondition may be:

\[
P:\quad \text{sequence }a[0..n-1]\text{ is sorted in non-decreasing order}.
\]

If the input is `[8, 1, 5]`, the precondition is not satisfied. An incorrect result when running binary search on this sequence does not automatically refute the algorithm's correctness **on the valid input domain**.

A real program may **validate and reject** invalid input or **require the caller to guarantee** the precondition. Error behavior must be defined in the program/API contract; one must not assume every algorithm has to verify all assumptions on its own.

### 2.2. Input Is Not Necessarily an Immutable Object

In single-threaded examples, we typically assume input **does not change during computation**. In real systems, data may live in shared memory, a file being written, or a database record being updated. In that case, stating an invariant based on "the initial sequence" only makes sense if the program has:

- A **consistent copy/snapshot**;
- A **synchronization** mechanism;
- Or a specification permitting mutation that explains clearly which state is observed.

This is why we must distinguish sequential algorithm models from operating conditions of concurrent or distributed programs.

## 3. Output: A Correct Result Must Be Described Precisely

**Output** is the observable value or state when the work completes. An algorithm returning an integer, a sorted list, a found position, or updating a data structure in place can all have an **output contract**.

In the summation problem, the postcondition is:

\[
Q:\quad \text{result}=\sum_{k=0}^{n-1}a_k,
\]

where \(n\) is the number of input elements, and the empty sum is defined as 0.

In a search problem, saying "return the index" is not enough. We must know:

- Is indexing 0-based or 1-based?
- If not found, return \(-1\), `None`, or the insertion position?
- If there are multiple equal elements, return the **first**, **last**, or **any** position?
- Is the function allowed to change the order of the input data?

For example, a search function might legitimately return **any position** containing the target value; a test forcing it to return the **first position** would be wrong if the contract did not promise that.

### 3.1. A Postcondition Is Not a Loop Invariant

At the first step of summation, `total=0` is not yet the sum of all of `[4,-1,7]`. A **postcondition** only needs to hold **when the algorithm terminates successfully**. An invariant, by contrast, is a property maintained **while the algorithm is executing**, typically at the start/end of each loop iteration.

The two concepts combine as follows:

~~~text
Precondition P
       │
Initialize state
       │
       ▼
   Invariant I  ◄──────┐
       │               │
       ├─ loop condition true
       │               │
       ▼               │
  Update state ────────┘
       │
       └─ loop condition false
               │
               ▼
    I + termination condition
               │
               ▼
       Postcondition Q
~~~

This diagram illustrates a **loop** structure, not a rule requiring every algorithm to contain a `while` loop in code.

## 4. Intermediate State: "Where Are We in the Solution?"

**State** is the set of information sufficient to determine the next step in the model under consideration. It can include local variables, indices, unprocessed elements, stacks, temporary result tables, or environment state.

A general representation:

\[
S_{t+1}=F(S_t,I),
\]

where \(S_t\) is the state at step \(t\), \(I\) is the assumed fixed input, and \(F\) is the state transition rule. The output can be computed from the final state \(S_T\).

For the summation algorithm, we only need:

\[
S_i=(i,\text{total}).
\]

Given `items`, `i`, and `total`, we can determine the next step: if \(i<n\), add `items[i]` then increment `i`; if \(i=n\), return `total`.

### 4.1. Tracing State with a Table

For `items = [4, -1, 7]`, at the **start of each iteration**:

| Step | `i` | Processed prefix `items[0:i]` | `total` | Remaining part |
|---:|---:|---|---:|---|
| Init | 0 | `[]` | 0 | `[4, -1, 7]` |
| After element 4 | 1 | `[4]` | 4 | `[-1, 7]` |
| After element -1 | 2 | `[4, -1]` | 3 | `[7]` |
| After element 7 | 3 | `[4, -1, 7]` | 10 | `[]` |

Each row represents a **consistent state checkpoint**. Recording not just variable values—adding **processed** and **remaining** columns helps visualize the meaning of `i`.

### 4.2. Which State Needs Tracking?

Not all variables play the same role:

| Information Category | Example | Role |
|---|---|---|
| Input data | `items` | Supplies the specific problem instance |
| Position / progress | `i`, `left`, `right` | Tracks which part has been examined |
| Intermediate result | `total`, `best` | Stores accumulated information |
| Pending data | Stack, queue, candidate set | Tracks remaining work |
| Environment state | Network connection, transaction, clock | Affects behavior of real programs |

Include in the model only the components needed to **explain state transitions and prove correctness**. When analyzing performance or concurrency, the model may need to be expanded.

## 5. Invariant: A Property That Holds Even as State Changes

An **invariant** is a logical statement about state required to hold at **each defined checkpoint** during execution. For loops, the most common checkpoint is **right before each evaluation of the loop condition**, including right after initialization and just as the loop is about to exit.

In the summation algorithm:

\[
\boxed{I(i,\text{total}):\
0\le i\le n\quad\land\quad
\text{total}=\sum_{k=0}^{i-1}a_k.}
\]

This statement has two parts:

1. `i` always stays within the valid range from 0 to `n`.
2. `total` always equals the sum of **the first `i` elements**.

We do not claim `total` **stays constant**. It takes values 0, 4, 3, 10 in turn. The relationship **"equals the sum of the examined prefix"** is what remains invariant.

### 5.1. An Invariant Must Be Stated Precisely Enough

Saying "`total` is some sum" is too weak because almost any value can be described as a sum. Saying "`total` always equals the sum of the entire sequence" is too strong and **is false immediately upon initialization** if the input has a nonzero sum.

A useful invariant sits between these two extremes:

- **True in the initial state**.
- **Preserved across each iteration**.
- **Combined with the stopping condition, strong enough to imply the result to be proved**.

This is how to choose an invariant that genuinely drives a proof, rather than merely labeling what is being observed.

### 5.2. "Always True" at Which Checkpoint?

Suppose the loop body executes:

~~~python
total += items[i]
i += 1
~~~

After the first statement yet **before** the second, `total` already includes the new element `items[i]` while `i` has not yet incremented. At that instant `total == sum(items[:i])` **can be temporarily false**. This does not break the proof: we state the invariant at the **start and end of each complete iteration**, when both update statements have executed.

When speaking of system-level invariants (such as non-negative balance at transaction commit time), one must clearly state **observation boundaries**. Uncommitted intermediate steps must not be exposed externally.

## 6. Proving a Loop Invariant in Three Steps

For an invariant \(I\), we prove:

1. **Initialization:** \(I\) holds before the first loop iteration.
2. **Maintenance:** if \(I\) holds at the start of an iteration and the loop condition permits running, then \(I\) still holds at the start of the next iteration.
3. **Termination:** when the loop stops, \(I\) together with the stopping condition implies postcondition \(Q\).

These three steps prove **partial correctness**: **if the algorithm terminates**, the result is correct. To prove **total correctness**, we must also prove **the algorithm actually terminates** on every valid input.

### 6.1. Defining the Summation Program

~~~python
def sum_items(items: list[int]) -> int:
    """Return the sum of integers in items; do not mutate items."""
    i = 0
    total = 0
    n = len(items)

    while i < n:
        total += items[i]
        i += 1

    return total


assert sum_items([]) == 0
assert sum_items([4, -1, 7]) == 10
assert sum_items([-5, -2]) == -7
assert sum_items([0, 0, 0]) == 0
~~~

The code above assumes `items` is a finite list of integers not mutated externally during the call. Those `assert` lines merely **illustrate test cases**; by themselves they are not a proof for all inputs.

### 6.2. Step 1 — Initialization

Initially `i=0`, `total=0`. The sum of **the first 0 elements** is the empty sum, equal to 0:

\[
\sum_{k=0}^{-1} a_k=0.
\]

Hence `total` equals the sum of the processed portion and \(0\le i\le n\). The invariant holds.

### 6.3. Step 2 — Maintenance

Assume at the start of an iteration we have:

\[
\text{total}=\sum_{k=0}^{i-1}a_k
\quad\text{and}\quad i<n.
\]

The loop body adds `a[i]` to `total`, then increments the index to \(i'=i+1\). The new sum is:

\[
\begin{aligned}
\text{total}'
&=\text{total}+a_i\\
&=\sum_{k=0}^{i-1}a_k+a_i\\
&=\sum_{k=0}^{i}a_k
=\sum_{k=0}^{i'-1}a_k.
\end{aligned}
\]

Since \(i<n\), after incrementing we have \(0\le i'\le n\). Thus both parts of the invariant are maintained.

### 6.4. Step 3 — Deducing the Result Upon Termination

The loop condition is \(i<n\). When the loop stops, we have \(i\ge n\). Simultaneously, the invariant gives \(i\le n\), so **\(i=n\)**. Substituting into the invariant formula:

\[
\text{total}=\sum_{k=0}^{n-1}a_k.
\]

This is precisely the postcondition. Because the function returns `total`, it returns the required sum.

### 6.5. Proving Termination with a Decreasing Quantity

Choose the **progress measure** (*loop variant*, *ranking function*):

\[
V=n-i.
\]

At the start of each iteration when the loop condition holds, \(V\) is a **positive integer**. Each iteration increases `i` by exactly 1 so \(V\) decreases by exactly 1. A non-negative integer cannot decrease forever while remaining non-negative; eventually the loop must stop.

This argument also highlights a common bug: if the statement `i += 1` is forgotten, \(V\) fails to decrease and the algorithm can loop infinitely.

## 7. Invariant Differs from Stopping Condition and Progress Measure

| Concept | Example in `sum_items` | Function |
|---|---|---|
| **Precondition** | `items` is a finite, immutable integer sequence | Defines applicable inputs |
| **Invariant** | `total == sum(items[:i])` and \(0\le i\le n\) | Describes what holds throughout the loop |
| **Continuation condition** | `i < n` | Decides whether to run another iteration |
| **Stopping condition** | `i >= n` | Indicates the loop is complete |
| **Decreasing quantity** | \(n-i\) | Proves progress toward termination |
| **Postcondition** | Return the sum of the entire list | Defines what the final result must satisfy |

**An invariant does not by itself prove termination.** For example, a loop might always keep `total=0` yet run forever without incrementing `i`. Conversely, a loop guaranteed to stop does not necessarily return the right answer.

### 7.1. Introductory Hoare Notation

A concise way to write correctness conditions is:

\[
\{P\}\ C\ \{Q\},
\]

where \(P\) is the precondition, \(C\) is the program fragment, and \(Q\) is the postcondition. Under the **partial correctness** interpretation, this triple states: if \(P\) holds before running \(C\), then **if \(C\) terminates normally**, \(Q\) holds afterward. To assert the algorithm **always completes**, a termination argument must be added.

For the loop `while B: body`, the intuitive rule is:

\[
\{I\land B\}\ \text{body}\ \{I\}
\quad\Longrightarrow\quad
\{I\}\ \text{while }B:\text{ body}\ \{I\land\neg B\}.
\]

This notation helps us see why the invariant must be preserved after each iteration and why **the negation of the loop condition** is used to draw conclusions at termination.

## 8. Deeper Example: Finding Insertion Position via Binary Search

Summation gives a simple invariant. To see how invariants guide **eliminating candidates** without missing the answer, let us use the *lower bound* problem.

### 8.1. Problem Specification

**Input:** a sequence `a` of \(n\) integers, **sorted in non-decreasing order**, and an integer `target`.

**Output:** the first position \(p\) such that `a[p] >= target`. If all elements are less than `target`, return \(p=n\). If the sequence is empty, return 0.

The specification is equivalent to two statements:

\[
\begin{aligned}
&0\le p\le n,\\
&\forall k<p:\ a_k<\text{target},\\
&\forall k\ge p,\ k<n:\ a_k\ge\text{target}.
\end{aligned}
\]

**Crucial point:** the result is the **order-preserving insertion position**, not necessarily the position of an element equal to `target`. For `[1,3,3,3,8]` and `target=4`, the result must be **4**, even though 4 is not in the sequence.

### 8.2. State and Invariant

Use a **half-open** candidate interval `[left, right)`:

- `left` is the first index that could still be the insertion position;
- `right` is the boundary right after the last index still needing consideration;
- The width of the undecided interval is `right-left`.

Invariant:

\[
\boxed{
\begin{aligned}
&0\le left\le right\le n,\\
&\forall k<left:\ a_k<target,\\
&\forall k\ge right,\ k<n:\ a_k\ge target.
\end{aligned}
}
\]

Interpretation: **every element on the left has been proved smaller than the target; every element on the right has been proved greater than or equal to the target**. The region `[left,right)` is the **undecided** portion.

~~~text
0              left                right              n
|------ < target ------|--- unknown ---|--- >= target ---|
                     [left, right)
~~~

### 8.3. Python Code Using a Half-Open Interval

~~~python
def lower_bound(a: list[int], target: int) -> int:
    """First position i with a[i] >= target, or len(a).

    Precondition: a is sorted non-decreasingly and unchanged during search.
    """
    left, right = 0, len(a)

    while left < right:
        mid = left + (right - left) // 2
        if a[mid] < target:
            left = mid + 1
        else:
            right = mid

    return left


assert lower_bound([], 3) == 0
assert lower_bound([1, 3, 3, 3, 8], 3) == 1
assert lower_bound([1, 3, 3, 3, 8], 4) == 4
assert lower_bound([1, 3, 3, 3, 8], 9) == 5
assert lower_bound([1, 3, 3, 3, 8], -1) == 0
~~~

Writing `left + (right-left)//2` avoids overflow risk when directly adding two indices in some languages using fixed-width integers. For standard Python integers, overflow from index addition like that is not an equivalent issue, yet the formula remains clear.

### 8.4. Tracing the Duplicate-Elements Case

For `a=[1,3,3,3,8]`, `target=3`:

| Pass | `left` before | `right` before | `mid` | `a[mid]` | Branch taken | Remaining interval |
|---:|---:|---:|---:|---:|---|---|
| 1 | 0 | 5 | 2 | 3 | `right=mid` | `[0,2)` |
| 2 | 0 | 2 | 1 | 3 | `right=mid` | `[0,1)` |
| 3 | 0 | 1 | 0 | 1 | `left=mid+1` | `[1,1)` |

The two boundaries meet at **1**, so the result is 1. If we only wanted **any** position containing 3, there are binary search variants returning 2 or 3; yet *lower bound* has the contract of **first position satisfying `>=`**, so it must return 1.

### 8.5. Proving the Invariant

**Initialization:** `left=0`, `right=n`. Both regions outside the candidate interval are empty. Every `forall` statement over an empty set is true; meanwhile \(0\le0\le n\le n\). The invariant holds.

**Maintenance — branch `a[mid] < target`:** since the sequence is sorted non-decreasingly, every position `k <= mid` has `a[k] <= a[mid] < target`. None of them can be the first position with value `>= target`. We set `left=mid+1`; the newly excluded left part satisfies the invariant property. The right boundary stays fixed.

**Maintenance — branch `a[mid] >= target`:** since the sequence is sorted non-decreasingly, every position `k >= mid` has `a[k] >= a[mid] >= target`. Setting `right=mid`, the newly excluded right part satisfies the invariant property. The left boundary stays fixed.

**Termination:** the loop stops when `left >= right`. The invariant always has `left <= right`, so upon termination `left=right=p`. All elements before \(p\) are less than target, and all elements from \(p\) onward are greater than or equal to target. **\(p\) is indeed the first position** to return.

### 8.6. Proving Termination and Cost

Choose the decreasing quantity:

\[
V=right-left.
\]

If `left < right`, `mid` always belongs to `[left,right)`. In the first branch, `left` increases by at least 1; in the second branch, `right` decreases by at least 1. Hence \(V\) is a non-negative integer **strictly decreasing each iteration**, and the loop must stop.

Candidate interval width becomes at most roughly **half** after each check. For sufficiently large inputs, the number of checks grows as \(\Theta(\log n)\) for hardest search cases; expressed as a uniform upper bound for all \(n\ge0\), we get \(O(\log(n+1))\) comparisons under an array-access, constant-cost integer-comparison model. The algorithm uses \(O(1)\) **auxiliary space** excluding the input sequence.

One must not infer that the function works when the sequence is **unsorted**; the sorting assumption is the very basis for discarding an entire half of the interval.

## 9. From Invariants to Testing and Bug Detection

A test usually verifies the **final** result, while an invariant allows inspecting **intermediate states**. Both complement each other.

### 9.1. Using Assertions to Observe During Development

Example checking the invariant of the summation function after each loop pass:

~~~python
def sum_items_checked(items: list[int]) -> int:
    i = 0
    total = 0
    n = len(items)

    while i < n:
        assert 0 <= i <= n
        assert total == sum(items[:i])

        total += items[i]
        i += 1

        assert 0 <= i <= n
        assert total == sum(items[:i])

    return total
~~~

The `assert` statements above illustrate **places to check invariants**. They **are not proofs**, as they only run for actually tested inputs. In particular:

- Python can strip `assert` statements when run under optimization mode `-O`; hence **do not use `assert` in place of mandatory production input validation**.
- `sum(items[:i])` creates a slice and re-sums the prefix; if checked on every iteration, **the complexity of the debug version increases** relative to the regular summation function.
- In programs with shared state, checks may need synchronization to avoid reading components at inconsistent instants.

### 9.2. Specification-Based Testing Instead of Random Guessing

For `sum_items`, test:

| Case | Input | Expected Output | Objective |
|---|---|---:|---|
| Empty | `[]` | 0 | Empty sum convention |
| Single element | `[9]` | 9 | Boundary `n = 1` |
| Negative numbers | `[4,-1,7]` | 10 | Do not assume sum only increases |
| All zeros | `[0,0,0]` | 0 | Addition step does not change sum |
| Canceling out | `[8,-8]` | 0 | Intermediate state differs from final output |

For `lower_bound`, test empty sequence, single element, target smaller than all, greater than all, between two values, and **duplicate** elements.

Checking **correct outputs** on examples is only finite empirical evidence. A valid invariant proof, plus termination, yields a general conclusion **within the precondition domain**.

### 9.3. When Finding a Bug, Trace the First Step That Breaks the Invariant

Suppose someone mistakenly writes:

~~~python
def wrong_sum(items):
    i = 0
    total = 0
    while i < len(items):
        i += 1
        total += items[i]  # Bug: incremented i before accessing.
    return total
~~~

With `items=[4,-1,7]`, the first iteration accesses `items[1]` instead of `items[0]`, so the invariant "`total` is the sum of the first `i` elements" **fails right after the first pass**. On the last pass it can also access `items[3]` out of bounds and raise `IndexError`.

Fix by **reading `items[i]` first, then incrementing `i`**, as in Section 6's algorithm. The invariant does not merely show the function is wrong; it pinpoints **the very first invalid state transition**.

## 10. Common Invariant Patterns When Studying Algorithms

Each algorithm has its own way of partitioning data into **processed**, **under consideration**, and **unprocessed** parts. Look for a characteristic relation rather than forcing one invariant onto every problem.

| Algorithm Pattern | State to Track | A Useful Invariant |
|---|---|---|
| Summation | `i, total` | `total` equals sum of first `i` elements |
| Finding maximum | `i, best` | `best` is largest among first `i` examined elements |
| Binary search | `left, right` | Candidates outside interval were excluded for valid reasons |
| Insertion sort | `i`, prefix slice | Prefix `a[0:i]` is sorted and keeps exact elements originally in prefix |
| Graph traversal | Visited set, queue/stack | Processed vertices follow rules and pending data has defined meaning |
| Two pointers | `left, right` | Regions excluded at both ends do not contain the answer sought |
| Transaction processing | Transaction state, committed data | Integrity constraints hold at commit boundaries |

Statements in this table are **starting templates**. To use as an actual proof, exact conditions for the specific algorithm must be written.

### 10.1. Finding the Maximum Value Example

For a **non-empty list** `a` of length \(n\):

~~~python
def maximum(a: list[int]) -> int:
    if not a:
        raise ValueError("requires a nonempty list")

    best = a[0]
    i = 1
    while i < len(a):
        if a[i] > best:
            best = a[i]
        i += 1
    return best
~~~

Invariant at loop start:

\[
1\le i\le n
\quad\land\quad
\text{best}=\max(a_0,\ldots,a_{i-1}).
\]

Initialized with `i=1`, `best=a[0]`, so it holds for the one-element prefix. Each step compares one more `a[i]`, keeping the maximum of the new prefix. When `i=n`, the result is the maximum of the entire sequence.

**Note:** this invariant is unsuitable for an empty sequence because `a[0]` does not exist. One must **change the precondition or design a separate outcome for empty sequences**, rather than continuing a proof on an invalid state.

### 10.2. Insertion Sort Example

In insertion sort, before inserting element `i`, we want to preserve:

> The prefix `a[0:i]` is sorted **and contains the exact elements of the original prefix**, including multiplicities.

Requiring only "the prefix is sorted" is **too weak**: code could overwrite all elements with 0 and the prefix would still be ordered, yet data would be lost. Correctness of sorting requires **both ordering and preservation of the multiset of elements**.

This example shows that a good invariant often has **multiple clauses**, each securing one part of the postcondition.

## 11. State in Data Structures and Real Systems

The concept of invariants is not confined to `while` loops. It helps verify **every state transition** of a data structure, service, or system.

### 11.1. Data Structure Invariants

Some examples:

- **Stack:** if `size` counts elements, `size == len(elements)` must hold at appropriate observation checkpoints.
- **Circular queue:** read/write indices must stay within buffer bounds; rules identifying **empty** and **full** must be compatible with how `size` is managed.
- **Binary search tree:** under a specific convention for duplicate keys, all keys in the left subtree are smaller than (or less than or equal to, per rule) the node's key, and keys in the right subtree are larger than (or equal to, per rule).
- **Hash table:** every stored key must remain findable via the exact probing/collision-resolution mechanism used upon insertion.

These structures can have multiple implementations. An invariant must describe **the conventions of the concrete implementation**, rather than imposing an incompatible condition.

### 11.2. Databases: Invariants at Transaction Boundaries

Suppose a system transfers money between two accounts A and B, in a simplified scope with **no fees** and **no money created or destroyed**. Let balances before the transaction be `A0, B0`. A business invariant can be:

\[
A_{\text{after}}+B_{\text{after}}=A_0+B_0
\]

after the transfer transaction **is successfully committed**. If policy forbids negative balances, an extra condition requiring each balance to be non-negative is needed. While updating two records, a temporary step might debit A before crediting B; the system must use transactions and appropriate isolation so as **not to expose inconsistent state** to operations requiring consistency.

Keeping the formula true in one summation function **is not enough** to guarantee transactional safety: two concurrent transactions could still read stale values and overwrite each other without appropriate mechanisms.

### 11.3. Operating Systems and Concurrent Programs

In single-threaded programs, states \(S_0,S_1,\ldots\) proceed in a definite order. With multiple threads, operations can interleave. An invariant like `0 <= count <= capacity` for a buffer is guaranteed only if push/pop operations maintain that bound **under all permitted interleavings**.

If two threads both observe `count < capacity` and then both insert an item without synchronization, `count` can exceed capacity even though each thread **checked the condition itself**. Protecting the invariant requires mechanisms such as locks, atomic operations, or properly designed concurrent data structures.

### 11.4. Networking and Request Processing

A request-processing service may transition through states:

~~~text
RECEIVED → VALIDATED → COMMITTED → RESPONDED
                │
                └─────────────→ REJECTED
~~~

Example business invariant:

> If an order is in the `COMMITTED` state, the corresponding order record has been durably written per the transaction contract.

State after a timeout cannot be determined solely from the client **not receiving a response**: the request might never have been processed, or it may have committed while the reply packet was lost. To avoid creating duplicate orders on retry, systems can use **idempotency keys**, transaction-status checks, and appropriate coordination mechanisms.

Invariants help design meaningful states, yet **do not by themselves solve** distributed issues like network partitions, duplicate requests, stale info, or concurrent updates.

## 12. Common Reasoning Errors

| Error | Symptom | Fix |
|---|---|---|
| Stating only desired outcome | "Final result must be right" without explaining each step | Identify processed portion and an invariant attached to it |
| Invariant too weak | "Index is non-negative" without constraining intermediate result | Add relationships strong enough to deduce postcondition |
| Invariant too strong | "`total` is always sum of whole sequence" | Use sum of processed prefix |
| Skipping initialization proof | Invariant stated does not hold at step zero | Check empty case / initial prefix |
| Omitting a branch | Proving only the `a[mid]<target` branch | Check every branch that can occur |
| Forgetting termination | State variables could stay still forever | Find a non-negative integer decreasing each iteration |
| Off-by-one | Accessing element after incrementing `i` | Trace `n=0,1,2`; use half-open intervals clearly |
| Confusing invariant with constant value | Thinking `total` must stay unchanged | Express a **relationship** that always holds |
| Assuming sum only increases | Negative numbers cause sum to drop | Do not put false monotonicity into invariant |
| Dropping preconditions | Running binary search on unsorted sequence | Document and enforce sorting condition |
| Checking at wrong checkpoint | Invariant temporarily false between two valid assignments | Clearly specify loop start/end or transaction boundaries |
| Confusing testing with proof | Many passing runs treated as absolute guarantee | Use initialization–maintenance–termination and progress reasoning |

### 12.1. A Self-Questioning Checklist When Code Misbehaves

Instead of merely adding `print()` to every variable, ask in order:

1. **Does the input satisfy the preconditions?**
2. **Does the initial state satisfy the invariant?**
3. **Which step is the very first one that breaks the invariant?**
4. **Which branch relies on an unguaranteed assumption?**
5. **Do the invariant and stopping condition suffice to imply the output?**
6. **Is there a quantity proving the loop progresses toward termination?**

These questions shift debugging from **guessing the wrong line** to verifying **state-transition reasoning**.

## 13. Algorithm Design Workflow from Specification to Proof

For a new problem, the following template can be used:

| Step | Question | Artifact to Write |
|---|---|---|
| 1. Specification | Which inputs are valid? Which outputs are correct? | Precondition \(P\), postcondition \(Q\) |
| 2. Work partitioning | Which part is processed, which is not? | Indices, intervals, sets, or state to track |
| 3. Invariant | What property holds from the start and can be kept per step? | Clear assertion \(I(S)\) |
| 4. Initialization | How to pick initial state satisfying \(I\)? | Initial values and justification |
| 5. Update | Does each branch preserve \(I\) and move toward the goal? | State-transition rules |
| 6. Termination | Which quantity decreases or increases to a finite bound? | Variant / ranking function |
| 7. Output | Upon stopping, how does \(I\) imply \(Q\)? | Termination argument |
| 8. Verification | Empty, boundary, duplicates, negatives, large data? | Traces, test suite, benchmarks if needed |

An invariant may need **revision during design**. For instance, if one initially plans "every element outside `[left,right)` is smaller than target," the right-eliminating branch of binary search cannot preserve that assertion. The fix is to separate **left < target** and **right >= target**.

## 14. Applied Exercises

**Exercise 1 — Classifying Concepts.** For `sum_items([4,-1,7])`, state the input, output, state at `i=2`, and loop invariant. Why is `total=3` in this state not a bug?

**Exercise 2 — Proving Empty Sum.** Why does initializing `total=0` fit an empty sequence? What happens if initialized to `total=1` without changing the loop body?

**Exercise 3 — Tracing a Bug.** At which step does `wrong_sum` in Section 9 fail for `[4,-1,7]`? Fix it to avoid out-of-bounds access and preserve the invariant.

**Exercise 4 — Termination.** For `while i < n:` where the loop body does not increment `i`, can some invariant still be preserved? Why is total correctness not yet proved?

**Exercise 5 — Finding Maximum.** Write the invariant for `maximum`, identify its precondition, and count comparisons between two sequence elements for \(n\ge1\).

**Exercise 6 — Lower Bound with Duplicates.** For `a=[1,3,3,3,8]`, compute `lower_bound(a,3)`, `lower_bound(a,4)`, `lower_bound(a,9)` and explain why returning 4 does not mean value 4 was found.

**Exercise 7 — Proving Search Branch.** With sorted `a`, why does `a[mid] < target` permit discarding **all** indices `k <= mid`? What goes wrong if the array is unsorted?

**Exercise 8 — Too-Weak Invariant.** A student describes a sorting invariant as "the prefix of the array is sorted in ascending order," yet the prefix could have replaced all values with 0. What property is missing?

**Exercise 9 — Transactions and State.** For a transfer of 100 units from A to B, state an invariant on total balance at commit time and an additional condition preventing negative balances. Why must concurrent operations be considered?

**Exercise 10 — Designing a New Algorithm.** Given an integer list `a`, return the count of **positive** elements in the list. Write input, postcondition, state, invariant, decreasing quantity, and pseudocode or Python.

**Exercise 11 — Results vs. Performance.** A summation algorithm scanning `n` elements can be correct and terminate yet still be slow if data lies across a network. What did the invariant prove? What still needs measuring?

**Exercise 12 — Counterexample to Monotonicity.** Someone chooses the invariant "the running sum always increases with index `i`." Give a valid input refuting this claim and replace it with the right invariant.

### Hints and Solutions

1. Input `[4,-1,7]`, output **10**. At `i=2`, `[4,-1]` has been processed and `total=3`. Invariant is `total=sum(items[:i])`; 3 accurately equals the prefix sum, even though not yet the whole-sequence sum.
2. Empty sum equals **0** by the additive identity convention; `total=1` breaks the invariant immediately at initialization and the function returns a result larger by exactly 1.
3. On the very first iteration, `i` increments from 0 to 1 before reading, so `-1` is added instead of 4. Fix to `total += items[i]` then `i += 1`.
4. A sum relation could still be preserved if variables don't change, yet **the quantity \(n-i\) does not decrease**, so the loop may fail to terminate. Partial correctness does not guarantee termination.
5. Precondition: sequence is **non-empty** and elements are comparable. Invariant: `best` is the largest element of slice `a[0:i]` with \(1\le i\le n\). `maximum` in Section 10 compares `a[i]` and `best` **n−1** times.
6. Results are **1**, **4**, **5**, respectively. For target 4, position 4 holds value **8**; that is the insertion position for 4 to preserve order, not proof that 4 is present.
7. Since the sequence is non-decreasing, for all `k<=mid` we have `a[k]<=a[mid]<target`, so no position in that range satisfies `>=target`. If unsorted, this property cannot be deduced.
8. Missing **preservation of the original prefix's elements**, including multiplicities. Sorting must both order elements and neither lose nor add elements.
9. Example invariant: `A_after + B_after == A_before + B_before` on commit (in a no-fee model). Non-negativity condition: allow transfer only if available balance suffices, and perform check/update with appropriate synchronization or transaction isolation so two concurrent transactions cannot spend the same funds.
10. Example:

    ~~~python
    def count_positive(a: list[int]) -> int:
        i = 0
        count = 0
        n = len(a)
        while i < n:
            if a[i] > 0:
                count += 1
            i += 1
        return count
    ~~~

    Input: integer sequence, allowed to be empty. Output: count of elements greater than 0. Invariant: `0<=i<=n` and `count` equals the count of **positive elements in `a[0:i]`**. Decreasing quantity: \(n-i\).
11. The invariant and termination prove **the returned value is correct** within the valid domain. They do not tell actual response time: data access, network latency, I/O, memory, and system conditions still need measurement.
12. Choose `[5,-9]`: running sum is 5 then becomes −4, so it does not increase with `i`. The right invariant is **`total=sum(a[0:i])`**, which does not require monotonicity.

## 15. Checklist Before Trusting an Algorithm

- [ ] I have described **input type/domain**, empty case, and preconditions.
- [ ] I have written precisely **what the output must satisfy**, including duplicates and "not found" values.
- [ ] I have identified **state** and drawn/traced a few steps.
- [ ] The invariant states a **true relationship** between state and processed data.
- [ ] I can prove the invariant **holds at initialization**.
- [ ] I checked that **every update branch** preserves the invariant.
- [ ] I deduce the postcondition from **the invariant plus the stopping condition**.
- [ ] I identified a **progress measure** causing the algorithm to terminate.
- [ ] I checked edge cases, negative numbers, empty data, or duplicates as suited to the problem.
- [ ] I did not confuse **empirical evidence** with a **general proof**.
- [ ] When deploying to a real system, I also consider concurrent mutation, transactions, numeric types, I/O, and performance requirements.

**Core takeaway:** **input** defines the scope of the solution, **output** defines what must be achieved, **intermediate state** shows progress, and **invariants** connect all states via a provable property. With the three steps **initialization–maintenance–termination**, plus a **progress** proof, we have a rigorous method for designing and checking algorithms. That way of thinking remains valuable when algorithms are implemented into programs, run on operating systems, work over networks, or update databases.
