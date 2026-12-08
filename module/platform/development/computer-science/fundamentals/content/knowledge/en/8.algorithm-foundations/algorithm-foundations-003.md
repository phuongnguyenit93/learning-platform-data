# Pseudocode, Flowcharts, and Trace Tables

When hearing the requirement "find the first position of an element in a list," learners may start writing code immediately. However, before choosing a programming language, it is necessary to clarify **where to start, which conditions to check, which variables to update, how long to loop, and what result to return**. Three foundational tools help answer these questions: **pseudocode**, **flowcharts**, and **trace tables**.

These three tools describe the same algorithm from complementary perspectives: pseudocode emphasizes **the processing steps**, flowcharts emphasize **control paths**, and trace tables emphasize **state values at each step for a specific input**. They serve as the bridge between computational thinking, logic, algorithms, data structures, and writing programs that run on real computers.

## Learning Objectives

After this lesson, you will be able to:

1. Write a problem specification with clear **inputs, outputs, validity conditions, and indexing conventions** before describing an algorithm.
2. Write readable and verifiable pseudocode, distinguishing **assignment**, **comparison**, **branching**, **looping**, and **returning results**.
3. Draw a flowchart with a start point, Yes/No branches, loops, and end points matching the pseudocode.
4. Construct a trace table showing variable values, condition outcomes, chosen branches, and return values.
5. Use loop invariants, edge cases, and termination arguments to check correctness.
6. Translate an algorithm between pseudocode, flowcharts, and Python while understanding the limits of test-running only a few cases.

## 1. Three Complementary Representations

Suppose a learning application stores a list of lesson codes. When the user selects code `"BH07"`, the program must find the **first occurrence position** of that code in the list.

| Representation | Question It Helps Answer | Typical Artifact |
| --- | --- | --- |
| **Pseudocode** | What operations must the algorithm perform, and in what order? | Structured statements, relatively language-independent |
| **Flowchart** | From a step, which step does the program move to? How do conditions create branches? | Action boxes, decision diamonds, arrows |
| **Trace table** | For a specific input, how do variables and conditions change? | Table of steps, states, and observed outputs |

The same algorithm can be read from three angles:

```mermaid
flowchart TD
    A["Problem specification: Input, Output, conditions"] --> B["Pseudocode: order of operations"]
    A --> C["Flowchart: branches and loops"]
    B --> D["Trace table with specific input"]
    C --> D
    D --> E["Verify results and find bugs"]
    E -. "Adjust if wrong" .-> A
```

**No single representation completely replaces the other two.** A neatly drawn flowchart can still contain a wrong condition; a trace table that passes on one dataset does not prove the algorithm is correct on all inputs.

### Distinguishing Algorithm from Implementation

- **Algorithm** is a solution method consisting of steps defined clearly enough to be carried out.
- **Pseudocode** is a way of describing an algorithm using notation and language accessible to human readers.
- **Program** is an implementation in a specific language and environment, bound by syntax, data types, and actual runtime mechanisms.
- **Trace table** simulates **a single execution** on chosen input data.

We can swap Python for JavaScript or Java while preserving the core algorithm. Yet when implementing, conventions such as 0-based indexing, comparison operators, numeric limits, and error reporting must be re-checked.

## 2. Specify Before Drawing or Writing

The problem statement must be specified precisely enough that all three representations answer **the exact same question**.

**Running example:** find the first position equal to `x` in list `A`.

| Component | Specification |
| --- | --- |
| **Input** | List `A` of `n` elements comparable for equality with `x`, and target value `x` |
| **Output** | Smallest index `i` such that `A[i] = x`; if absent, return `-1` |
| **Index convention** | Starts at `0`; valid positions are `0, 1, …, n-1` |
| **Special conditions** | Empty list returns `-1`; duplicate values take the first position |
| **Valid input** | List and `x` already have representations supporting equality comparison |
| **Scope** | Do not modify list while scanning; do not assume the list is sorted |

Example:

```text
A = [4, 9, 2, 9]
x = 9

Result: 1
```

Although `9` appears at indices `1` and `3`, the requirement is **first**, so `1` is returned. If `x = 7`, the result is `-1`. If `A = []`, the result is also `-1`.

Specification prevents open questions such as "first position or any position?", "0-based or 1-based?", and "what to return when not found?".

## 3. Pseudocode: Describing Operations Independent of Specific Syntax

**Pseudocode** uses readable constructs such as `IF`, `WHILE`, `FOR`, and `RETURN` to clarify how the algorithm works. It is **not a programming language with a single syntax standard**; different sources may use different symbols. What matters is **consistency and lack of ambiguity**.

### 3.1. Conventions Used in This Lesson

| Pseudocode Notation | Meaning | Notes |
| --- | --- | --- |
| `a ← 5` | Assign value 5 to variable `a` | Not the mathematical equation `a = 5` |
| `a = b` | Compare whether `a` and `b` are equal | In many programming languages, comparison is written `==` |
| `a < b`, `a ≥ b` | Relational comparisons | Must clearly distinguish inclusive/exclusive bounds |
| `IF ... THEN ... ELSE` | Choose one branch | Only the branch whose condition matches is executed |
| `WHILE condition DO` | Loop while condition holds | Condition is checked before each iteration |
| `FOR each ...` | Iterate over elements/indices | Must clarify start, end, and step |
| `RETURN value` | End current operation and return value | Steps after `RETURN` in the same call are not executed |
| `length(A)` | Number of elements in list | Can be 0 |

Choose meaningful variable names such as `position`, `total`, `found` rather than arbitrary single letters, except where short notation aids explaining an operation that has already been annotated.

### 3.2. Linear Search Pseudocode

```text
ALGORITHM FindFirstPosition(A, x)
    n ← length(A)
    i ← 0

    WHILE i < n DO
        IF A[i] = x THEN
            RETURN i
        END IF

        i ← i + 1
    END WHILE

    RETURN -1
END
```

This algorithm is called **linear search**: scan sequentially from the start of the list, returning immediately upon encountering the target value.

Key points:

1. `i ← 0` starts at the first position.
2. `i < n` ensures only indices `0` through `n-1` are accessed.
3. `RETURN i` immediately upon seeing a value equal to `x` ensures the result is the **first occurrence position**.
4. `i ← i + 1` ensures the program advances to the next position when not yet found.
5. `RETURN -1` runs only if the entire list has been scanned without a matching element.

There is no need to sort `A` or read files. Concerns like receiving data from UI, HTTP, or databases belong to other layers of the program.

### 3.3. Ambiguous Pseudocode Is Dangerous

For example, describing it as "scan elements and return position if like `x`" fails to clarify how empty lists are handled, the result when not found, or stopping at the first match.

A common mistake:

```text
i ← 0
WHILE i ≤ n DO
    IF A[i] = x THEN RETURN i
    i ← i + 1
END WHILE
```

If a list has `n` elements indexed from 0, index `n` is **out of bounds**. The correct condition must be `i < n`. This is an *off-by-one* error—off by one unit at the boundary—which can cause invalid memory access or an index error.

## 4. Flowcharts: Turning Statements into Control Paths

A **flowchart** represents steps and transitions between them. It is especially useful when there are multiple decisions, error branches, or loops that we want to see visually.

### 4.1. Common Symbol Conventions

| Shape | Common Role | Example |
| --- | --- | --- |
| Oval / rounded pill | Start or End | "Start", "End" |
| Rectangle | Processing operation | `i ← i + 1` |
| Diamond | Conditional decision | `i < n?` |
| Parallelogram | Data input or output | Input `A, x`; output result |
| Arrow | Step transition order | From "Check condition" to "Update" |
| "Yes/No" label | Outcome of Boolean condition | "Yes" when `A[i] = x` |

When using Mermaid or diagram tools, shapes may vary slightly. The most important meaning is that **every branch has a clear condition and leads to the right operation**.

### 4.2. Flowchart for Linear Search

```mermaid
flowchart TD
    S([Start]) --> I["Receive A, x; n ← length(A); i ← 0"]
    I --> W{"i < n?"}
    W -- "Yes" --> C{"A[i] = x?"}
    C -- "Yes" --> R["Return i"]
    C -- "No" --> U["i ← i + 1"]
    U --> W
    W -- "No" --> N["Return -1"]
    R --> E([End])
    N --> E
```

Defined paths:

- When `i < n` is true, element `A[i]` exists under the assumption that the list size does not change during traversal.
- If `A[i] = x` is true, return `i` and **do not continue looping**.
- If unequal to `x`, increment `i` and return to **check the loop condition**.
- If `i < n` is false, all positions have been examined without a result, so return `-1`.

### 4.3. Checking a Flowchart Before Using It

Trace every path:

1. **Success branch:** does it reach a valid `RETURN` step?
2. **Failure branch:** after scanning everything, is there a step returning a result?
3. **Loop branch:** is a variable updated so that the condition changes?
4. **Empty case:** does `n = 0` go directly to `RETURN -1`?
5. **Index safety:** can any path access `A[i]` when `i ≥ n`?

A flowchart with dozens of branches can become hard to read. In that case, extract sub-operations into clearly named blocks, each with an input/output contract, rather than cramming every statement of an entire system onto one page.

## 5. Trace Tables: Seeing the State of a Single Run

**Execution tracing** (or a *dry run* when simulating by hand) means stepping through the algorithm on known data and recording **variable values, conditions, and actions**.

A trace table does not merely record the final answer. It shows **why** the program reached that answer, helping catch bugs in variable updates, branching, and termination conditions.

### 5.1. Tracing the Found Case

Given:

```text
A = [4, 9, 2, 9]
x = 9
n = 4
```

Record one row per **element inspection**, adding a post-loop row if needed:

| Check | `i` before check | `i < n` | `A[i]` | `A[i] = 9` | Action |
| ---: | ---: | --- | ---: | --- | --- |
| 1 | 0 | True | 4 | False | `i ← 1` |
| 2 | 1 | True | 9 | True | `RETURN 1` |

The result is **`1`**. The element at position `3` is **not read** during this run: the program already stopped at the first matching position. If a table added another check at position 3, it would not accurately reflect the pseudocode.

A more detailed statement-by-statement table can be written as:

| Step | Statement/Condition | Observed Values After Step |
| ---: | --- | --- |
| 0 | `n ← length(A); i ← 0` | `n = 4, i = 0` |
| 1 | Check `i < n` | `0 < 4` → True |
| 2 | Check `A[i] = x` | `4 = 9` → False |
| 3 | `i ← i + 1` | `i = 1` |
| 4 | Check `i < n` | `1 < 4` → True |
| 5 | Check `A[i] = x` | `9 = 9` → True |
| 6 | `RETURN i` | Return `1`; stop |

Both table styles are valid. The per-iteration table is **more compact**, while the per-statement table is **more detailed** when pinpointing a specific defect.

### 5.2. Tracing the Not-Found Case

Keep `A = [4, 9, 2, 9]`, change to `x = 7`:

| Check | `i` before check | `i < 4` | `A[i]` | `A[i] = 7` | Action |
| ---: | ---: | --- | ---: | --- | --- |
| 1 | 0 | True | 4 | False | `i ← 1` |
| 2 | 1 | True | 9 | False | `i ← 2` |
| 3 | 2 | True | 2 | False | `i ← 3` |
| 4 | 3 | True | 9 | False | `i ← 4` |
| After loop | 4 | False (`4 < 4`) | Not read | Not checked | `RETURN -1` |

When `i = 4`, the algorithm **checks the loop condition and exits**; it does not read `A[4]`. Recording this accurately helps avoid a very common mistake when tracing by hand.

### 5.3. Edge Case: Empty List

```text
A = []
x = 9
n = 0
i = 0

Check i < n: 0 < 0 → False.
Do not access A[0].
Return -1.
```

A table can conclude after initialization and a single condition check. Do not "invent" a dummy element just to fill extra rows.

### 5.4. Principles for Accurate Trace Tables

- Record the **initial inputs** and initial values clearly.
- Define whether each row corresponds to **one statement**, **one iteration**, or **one function call**; do not change conventions mid-table.
- Distinguish **value before** from **value after** an update, especially for `i ← i + 1`.
- Write condition outcomes as **True/False**, and trace only the branch the algorithm actually takes.
- Record when **RETURN/BREAK** happens; do not continue tracing as if the function were still running.
- For loops, always include the check where the condition becomes **False**.
- For unassigned variables, write "uninitialized" instead of filling in 0 arbitrarily.

## 6. From Pseudocode to Python and Comparing Three Representations

A corresponding implementation:

```python
def tim_vi_tri_dau_tien(a: list[int], x: int) -> int:
    """Return the first occurrence position of x, or -1 if absent."""
    n = len(a)
    i = 0

    while i < n:
        if a[i] == x:
            return i
        i += 1

    return -1


print(tim_vi_tri_dau_tien([4, 9, 2, 9], 9))  # 1
print(tim_vi_tri_dau_tien([4, 9, 2, 9], 7))  # -1
print(tim_vi_tri_dau_tien([], 9))            # -1
```

| Pseudocode | Python | Meaning |
| --- | --- | --- |
| `n ← length(A)` | `n = len(a)` | Record element count |
| `i ← 0` | `i = 0` | Initialize index |
| `WHILE i < n DO` | `while i < n:` | Check condition before each iteration |
| `IF A[i] = x THEN` | `if a[i] == x:` | Equality comparison |
| `RETURN i` | `return i` | Return position and exit function |
| `i ← i + 1` | `i += 1` | Increment index |
| `RETURN -1` | `return -1` | Indicate not found |

Type hints `list[int]` and `int` help readers understand intended usage, yet **Python does not enforce types at runtime merely because type hints are present**. If input arrives from JSON, files, or APIs, the interface layer must still validate format, types, and sizes before calling the algorithm per the application's contract.

### Another Implementation That Can Give the Same Result

```python
def tim_dau_tien_bang_for(a: list[int], x: int) -> int:
    for i, gia_tri in enumerate(a):
        if gia_tri == x:
            return i
    return -1
```

This code uses `for` and `enumerate` instead of manually managing `i` with `while`. Both implementations produce the same result for lists comparable as required. When constructing a trace table, follow the **actual statements of each version**, because intermediate variables and update timings are not completely identical.

## 7. Using Loop Invariants to Go Beyond "It Worked on a Test"

Trace tables on a few inputs help catch bugs, yet do not prove the algorithm is correct on **all valid lists**. To reason generally, we seek a **loop invariant**: an assertion that must hold at an agreed point in every iteration.

For linear search, before each evaluation of `i < n`, the invariant is:

> **Every position from `0` to `i-1` has already been checked and does not contain `x`.**

### 7.1. Three-Step Proof

**Initialization:** `i = 0` so the index range `[0, i)` is empty. The statement "every element in that range differs from `x`" holds vacuously.

**Maintenance:** if the loop continues, `i < n`. If `A[i] = x`, the function immediately returns index `i`; by the invariant, no position smaller than `i` contains `x`, so this is the first result. If `A[i] ≠ x`, the current position is also ruled out; upon incrementing `i` by 1, all positions before the new index still differ from `x`. The invariant is preserved.

**Termination:** if the loop exits because `i ≥ n`, since in this algorithm `i` starts at 0 and increments by 1 whenever it has not returned, we get `i = n`. The invariant tells us all positions `0` through `n-1` differ from `x`; thus returning `-1` is correct.

### 7.2. Why Is the Loop Guaranteed to Terminate?

Each time no match is found, `i` increases by exactly 1, while `n` is finite and constant. The number of unexamined positions, `n - i`, is a non-negative integer at the start of every active iteration and **decreases by 1** when continuing without returning. Therefore the loop cannot continue indefinitely.

Combining **invariant + termination argument** shows that the algorithm returns the right answer and terminates on every input within the defined scope.

### 7.3. Complexity

For a list of length `n`:

- **Best case:** `O(1)` time when the first element matches; only one main comparison is needed.
- **Worst case:** `O(n)` time when no element matches or only the last matches.
- **Auxiliary space:** `O(1)` because only `n` and `i` are needed, without creating an auxiliary list proportional to `n`.

These statements use a model treating element access and comparison as constant cost. If elements are huge objects or comparisons are expensive, that cost must be included. If we **store every row of a trace table** in memory for debugging, logging overhead could be `O(n)`, yet that is the cost of the observation tool, not the auxiliary space of the non-logging version of the algorithm.

## 8. Second Example: Euclid's Algorithm for Greatest Common Divisor

To see how the three representations help with loops that **transform multiple variables**, consider Euclid's algorithm computing the **greatest common divisor (GCD)**.

**Specification:** receive two non-negative integers `a` and `b`, not both 0. Return `gcd(a,b)`, the largest positive integer dividing both. By convention `gcd(a,0) = a` when `a > 0`.

### 8.1. Pseudocode

```text
ALGORITHM GCD(a, b)
    REQUIRE: a, b are non-negative integers and a + b > 0

    WHILE b ≠ 0 DO
        r ← a MOD b
        a ← b
        b ← r
    END WHILE

    RETURN a
END
```

`a MOD b` is the remainder when dividing `a` by `b`; this operation may only be used when `b > 0`, which holds in the loop body because inputs are non-negative and `b ≠ 0`.

**Assignment order is crucial.** `r` must be computed before changing `a`. If we assigned `a ← b` first and then computed `a MOD b`, we would be dividing `b` by itself, breaking the algorithm.

### 8.2. Flowchart

```mermaid
flowchart TD
    S([Start]) --> V["Receive valid a, b"]
    V --> D{"b ≠ 0?"}
    D -- "Yes" --> R["r ← a MOD b"]
    R --> A["a ← b"]
    A --> B["b ← r"]
    B --> D
    D -- "No" --> O["Return a"]
    O --> E([End])
```

Note that the flowchart **assumes inputs have already been validated** per specification. If designing an application accepting user-entered strings, the overall flowchart must include type and domain error-handling branches before the computation step.

### 8.3. Trace Table for `a = 48, b = 18`

| Pass | `a` before pass | `b` before pass | `b ≠ 0` | `r = a MOD b` | `a, b` after update |
| ---: | ---: | ---: | --- | ---: | --- |
| 1 | 48 | 18 | True | 12 | `(18, 12)` |
| 2 | 18 | 12 | True | 6 | `(12, 6)` |
| 3 | 12 | 6 | True | 0 | `(6, 0)` |
| End | 6 | 0 | False | Not computed | `RETURN 6` |

We obtain `gcd(48,18) = 6`. The table reflects that `a` **does not stay 48** but changes on each pass; on the final pass `b = 0` so **modulo division is not executed**.

### 8.4. Python Implementation and Correctness Reasoning

```python
def ucln(a: int, b: int) -> int:
    if type(a) is not int or type(b) is not int:
        raise TypeError("a and b must be integers")
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Need non-negative a, b not both 0")

    while b != 0:
        r = a % b
        a = b
        b = r
    return a


print(ucln(48, 18))  # 6
print(ucln(12, 0))   # 12
print(ucln(0, 7))    # 7
```

**Invariant:** the value `gcd(a,b)` is unchanged across iterations, because for `b > 0` and `r = a MOD b`:

$$
\gcd(a,b)=\gcd(b,r).
$$

After each pass, `b` becomes remainder `r` satisfying `0 ≤ r < b`, so `b` strictly decreases while positive. Therefore the loop terminates; when `b = 0`, `gcd(a,0)=a` (with `a>0`), which is the answer.

The key takeaway from this example is that **the trace table** helps verify update order while **the invariant** explains why transforming `(a,b)` still preserves the quantity being computed.

## 9. Third Example: Accumulator Variable and Conditional Branch Inside a Loop

Consider the problem of summing **positive numbers** in an integer list. Any number equal to 0 or negative **must not be added**.

### 9.1. Pseudocode

```text
ALGORITHM SumPositiveNumbers(A)
    sum ← 0
    FOR each value in A DO
        IF value > 0 THEN
            sum ← sum + value
        END IF
    END FOR
    RETURN sum
END
```

### 9.2. Flowchart

```mermaid
flowchart TD
    S([Start]) --> I["sum ← 0; i ← 0; n ← length(A)"]
    I --> W{"i < n?"}
    W -- "Yes" --> C{"A[i] > 0?"}
    C -- "Yes" --> P["sum ← sum + A[i]"]
    C -- "No" --> U["i ← i + 1"]
    P --> U
    U --> W
    W -- "No" --> R["Return sum"]
    R --> E([End])
```

The flowchart uses a variable `i` to express `FOR each value` as index-based iteration. This does not change the set of processed elements if the list is stable and traversed in the proper order.

### 9.3. Trace Table for `A = [3, -2, 0, 5]`

| Pass | `i` | `A[i]` | `A[i] > 0` | `sum` before | `sum` after |
| ---: | ---: | ---: | --- | ---: | ---: |
| Init | 0 | — | — | — | 0 |
| 1 | 0 | 3 | True | 0 | 3 |
| 2 | 1 | -2 | False | 3 | 3 |
| 3 | 2 | 0 | False | 3 | 3 |
| 4 | 3 | 5 | True | 3 | 8 |
| End | 4 | Not read | `i < 4` false | 8 | `RETURN 8` |

Tracing makes clear that `sum` **does not change** when encountering negative numbers or 0. If a learner confuses `sum ← value` with `sum ← sum + value`, the table will reveal that the sum is overwritten on every iteration.

**Suggested invariant:** before the iteration with index `i`, `sum` equals the sum of **the positive values in the prefix `A[0:i]`**. When a positive element is added, the invariant is maintained; when a non-positive element is skipped, the invariant is also maintained. After scanning everything, `sum` is the answer.

## 10. Choosing the Granularity of a Trace Table

Not every algorithm requires a table with one row per machine instruction. Choose **observation points** appropriate for what you want to check.

| Algorithm Type | What to Track | Bugs Commonly Caught |
| --- | --- | --- |
| Linear search | Index, inspected element, comparison result | Skipping first/last element, continuing after `return` |
| Euclid's algorithm | Two variables `a,b`, remainder `r` | Wrong assignment order, division by 0 |
| Summation algorithm | Sum before/after, element-selection condition | Overwriting accumulator, adding wrong values |
| Binary search | `left`, `right`, `mid`, chosen branch | Wrong boundary shift, non-progressing loop |
| Sorting algorithm | Outer/inner loop indices, swapped elements | Swapping wrong indices, out-of-bounds |
| Recursive function | Parameters per call, base case, return value | Missing base case, wrong return-combination order |

### 10.1. An Example of Tracing Recursion

Factorial function for a non-negative integer:

```python
def giai_thua(n: int) -> int:
    if n == 0:
        return 1
    return n * giai_thua(n - 1)
```

For `giai_thua(3)`, calls go deeper and then return upward:

```text
Call giai_thua(3)
  Call giai_thua(2)
    Call giai_thua(1)
      Call giai_thua(0) → 1
    Return 1 × 1 = 1
  Return 2 × 1 = 2
Return 3 × 2 = 6
```

A trace table for recursion can include columns for **stack depth**, **parameter n**, and **pending return value**. Do not fill in a return value before the child call **has completed**. In real systems, input domain and recursion depth limits must be checked; the example above assumes `n` is a non-negative integer.

### 10.2. Tracing Is Not Performance Measurement

A table with `n` rows does not directly tell how many milliseconds a program takes. The table describes **logical steps**. Measuring real time also involves CPU, compiler/interpreter, data structures, cache, OS, and I/O. Adding logging statements at every step can even slow the program down.

**Complexity analysis** uses operation counts in terms of input size and a cost model, whereas **tracing** describes a single concrete instance. The two verification methods complement each other.

## 11. Common Mistakes When Writing, Drawing, and Tracing

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Confusing assignment and comparison | Writing `i = i + 1` without clarifying it means assignment | Use `i ← i + 1` in pseudocode |
| Wrong loop boundary | Reading `A[n]` or skipping `A[n-1]` | With 0-based indexing, use `0 ≤ i < n` |
| Not updating loop variable | Condition stays true forever, infinite loop | Identify the variable driving loop progress |
| Forgetting empty case | Accessing first element when list has none | Check `n = 0` before reading `A[0]` |
| Unlabeled flowchart branches | Unclear where "Yes/No" goes | Label every decision branch |
| Drawing flow continuing after `RETURN` | Table records impossible steps | Stop tracing at `RETURN` |
| Recording post-update value in "before" column | Table yields wrong numbers despite right pseudocode | Define observation timing for each column |
| Confusing `BREAK` with `RETURN` | Exiting a loop mistaken for exiting the function | Clearly specify the scope of each statement |
| Ignoring invalid inputs | Treating data errors like "not found" | Define input contract and separate error handling |
| Treating a few passing runs as proof | Algorithm may fail at boundaries or another scale | Use invariants, termination arguments, and testing |

### Distinguishing `RETURN`, `BREAK`, and `CONTINUE`

- `RETURN` ends the **current function call** and returns a value (or nothing, depending on language).
- `BREAK` typically exits the **nearest enclosing loop**, then continues with statements after the loop.
- `CONTINUE` skips the rest of the **current loop iteration** and moves to the next iteration per language rules.

When translating pseudocode to a flowchart, these three statements create **three distinct paths**. For example, linear search uses `RETURN i`, because the goal is to terminate the entire search immediately upon finding the first matching position.

## 12. How to Self-Check Consistency Across the Three Representations

An effective cross-checking workflow:

**Step 1 — Check the contract.** Pseudocode, flowchart, and table use the same list, search value, base index, output condition, and error reporting.

**Step 2 — Map block by block.** Every assignment, condition, and return step in pseudocode has a corresponding path in the flowchart. Do not invent extra branches or drop conditions.

**Step 3 — Step through states.** Starting from initial values, follow the flowchart. At each branch, use **the variable values at that moment** to decide Yes/No. Record the data in the table.

**Step 4 — Test edge cases.** At a minimum include empty input, element at start, element at end, multiple duplicates, and not found.

**Step 5 — Check termination.** Do all valid execution paths terminate? Is there a progress-measuring variable or other condition ensuring no infinite loop?

**Step 6 — Reason about correctness.** Identify the invariant, prove initialization–maintenance–termination; compare against the first-position requirement.

### Suggested Self-Check Test Suite

| Input `A` | `x` | Expected Result | Case Tested |
| --- | ---: | ---: | --- |
| `[]` | 7 | -1 | Empty list |
| `[7]` | 7 | 0 | Single matching element |
| `[5]` | 7 | -1 | Single non-matching element |
| `[7, 1, 2]` | 7 | 0 | Match at start |
| `[4, 6, 7]` | 7 | 2 | Match at end |
| `[4, 7, 2, 7]` | 7 | 1 | Multiple duplicates, take first |
| `[4, 9, 2, 9]` | 7 | -1 | Not found in longer list |

These cases **increase confidence** in the pseudocode and implementation, yet do not replace general reasoning over all inputs.

## 13. Applications in Real Programs and Systems

### 13.1. APIs and Business Rules

Suppose a service checks whether a learner is eligible to enroll in a course module. Pseudocode can separate:

```text
Receive enrollment request
Validate learner ID and class ID format
Read required state from database
IF learner already enrolled THEN return "duplicate enrollment"
IF prerequisites not met THEN return "missing prerequisites"
IF class has no remaining seats THEN return "class full"
Create enrollment using appropriate transaction mechanism
Return success result
```

A flowchart helps check **the order of error branches** and whether every path produces a response. A trace table helps reproduce a specific request given known state data.

However, when **multiple requests run concurrently**, a trace table for a single request cannot catch all race-condition bugs. We must also model **operation interleaving**, shared state, and transactional/atomic mechanisms so the class is not overbooked. This is where algorithmic thinking connects with databases, operating systems, and networking.

### 13.2. Debugging Programs

When results are wrong, we can set **breakpoints** or log key variables, then compare against the expected trace table. For linear search:

- Is `i` within valid bounds?
- Does the comparison condition use the right value `x`?
- Is `i` incremented when comparison is false?
- Does the program stop immediately upon finding the first position?

When handling sensitive data, logging must obey data-protection rules; there is no need to log an entire list or personal information if only indices and condition outcomes are needed to reproduce the bug.

### 13.3. From Flowcharts to Automation

Flowcharts are also useful for multi-step workflows: order processing, data pipelines, installers, or test scenarios. However, a **business process diagram** may depict coordination among people, services, and data stores, whereas an **algorithm flowchart** typically describes the processing logic of a specific computation. Scope must be stated clearly before sharing notation.

## 14. Self-Practice Exercises

### Exercise 1 — Writing Pseudocode from Requirements

Given an integer list `A`. Write pseudocode returning **the count of even elements** in the list. For `A = [2, 5, 8, 8, 3]`, construct a trace table showing index, inspected value, and counter after each pass.

**Hint:** start with `count ← 0`; iterate over each element; if `A[i] MOD 2 = 0`, increment `count`. Values after each iteration are `1, 1, 2, 3, 3`; final result is **3**. Empty list returns 0.

### Exercise 2 — Finding a Flowchart Error

A linear-search flowchart initializes `i = 0` and checks `i ≤ length(A)` before reading `A[i]`. Point out the error, redraw the correct condition, and trace it with an empty list.

**Reference answer:** must check `i < length(A)`. With an empty list, `0 < 0` is false so it goes straight to `RETURN -1` without accessing `A[0]`.

### Exercise 3 — Trace Table for Euclid's Algorithm

Apply Euclid's algorithm to compute `gcd(84,30)`. Record each pass with columns `a`, `b`, `r`, and updated pair.

**Reference answer:**

```text
(84,30): r = 24  → (30,24)
(30,24): r = 6   → (24,6)
(24,6):  r = 0   → (6,0)
Return 6.
```

### Exercise 4 — Yes/No Branching

Write pseudocode checking an integer score from 0 to 100: if `score ≥ 50` return `"Pass"`, otherwise return `"Fail"`. Draw a flowchart with one decision diamond; build a table for scores `49`, `50`, and `51`.

**Hint:** only one main comparison. `49` takes the No branch; `50` and `51` take the Yes branch. At the threshold, `≥` differs from `>`.

### Exercise 5 — Proof by Invariant

For the sum-of-positives algorithm in Section 9, state the loop invariant and prove initialization, maintenance, and termination. What happens with the list `[-2, 0, -4]`?

**Hint:** variable `sum` always equals the sum of positive numbers examined so far. Because there are no positive numbers, `sum` stays 0 and the function returns **0**.

### Exercise 6 — Comparing Two Implementations

Rewrite linear search using `FOR` instead of `WHILE`. Do both versions return the same result if `A = [4, 9, 2, 9]` and `x = 9`? Point out the correspondence between index variables of the two versions.

**Hint:** both must return `1`; `FOR` manages iteration order automatically, while `WHILE` updates `i` explicitly. If the `FOR` version keeps running and overwrites the result upon seeing `9` at index 3, it has **changed the specification** from "first" to "last."

### Exercise 7 — Tracing a Recursive Function

Draw the call/return diagram for `giai_thua(4)` and count the number of function calls, including the base call `giai_thua(0)`.

**Answer:** there are **5** calls with `n = 4,3,2,1,0`; the result is `4! = 24`. If you only record four multiplications and forget the base call, the table does not describe the entire computation process.

## 15. Checklist Before Finalizing an Algorithm

1. **Specification:** are inputs, outputs, error cases, indexing, and correctness criteria clear?
2. **Pseudocode:** do assignment, comparison, conditional, loop, and return statements use consistent notation?
3. **Flowchart:** is every decision branch labeled, does every loop return to the right check, and do all valid paths terminate?
4. **Trace table:** have you chosen inputs, per-row rules, update timing, and recorded only the branch actually taken?
5. **Edge cases:** have you tested empty, single-element, start/end, duplicates, and not-found?
6. **Correctness:** is there a suitable invariant and reasoning when the loop ends?
7. **Complexity:** have algorithm costs been separated from logging, I/O, and runtime environment costs?
8. **Translating to code:** are comparisons, data types, bounds, and error cases implemented according to contract?

**Remember:** **pseudocode** expresses *what the algorithm does and in what order*; a **flowchart** expresses *control paths through branches and loops*; a **trace table** expresses *how values actually change on a specific input*. Combining them with specifications, edge-case testing, and loop invariants turns a problem-solving idea into a verifiable and explainable program.
