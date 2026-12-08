# What Is an Algorithm and What Information Must Be Described

When a learning platform needs to look up a lesson by code, order courses, or check enrollment eligibility, the first question should not be “should we write this in Python or Java?”. A more important question is: **what result does the problem require, what is the input data, and what method transforms the input into the correct result?**

An **algorithm** is a computational method consisting of steps described clearly enough to be executed according to a rule, in order to solve a well-defined class of problems. In the familiar case of an algorithm solving a finite problem, the method must specify **inputs, outputs, processing steps, termination conditions, and why the result satisfies the requirements**.

An algorithm is not necessarily tied to a specific programming language. The same search method can be written in Python, JavaScript, C, or described in pseudocode. Conversely, source code may run without errors and still not be a correct solution to the problem being posed.

This lesson answers two foundational questions:

1. **When is a procedure considered a meaningful algorithm?**
2. **To enable others to understand, verify, implement, and evaluate an algorithm, what information must be described?**

## 1. From a Real-World Requirement to a Computational Method

Consider the requirement:

> “When a learner enters a lesson code, find the corresponding lesson in the list and return its position.”

The requirement seems simple, yet it still has many ambiguities:

- Is the list **sorted**?
- Can a code appear **multiple times**? If so, which position should be returned?
- Are positions indexed starting from **0 or 1**?
- What should be returned if the code is not found?
- Can the list be **empty**?
- Is the code an integer, a character string, or an identifier with its own normalization rules?
- Does the problem run on a few dozen or millions of records?

If two people give different answers, they may write two syntactically valid programs that produce **different results on the same data**. Therefore, before presenting an algorithm, we must clarify the **problem specification**.

An overview:

~~~text
Real-world need
      |
      v
Specification: inputs, outputs, correctness conditions, constraints
      |
      v
Algorithm design: steps and data organization
      |
      v
Proof/reasoning: correct? terminates? what cost?
      |
      v
Implementation in a specific language, library, and system
      |
      v
Testing, benchmarking, and observing real-world results
~~~

These steps can iterate: when measurements show it is too slow, we change the data structure or algorithm; when an unclear edge case is discovered, we revisit the specification.

## 2. Fundamental Characteristics of an Algorithm

In introductory texts, an algorithm is commonly identified through **input, output, definiteness of steps, effectiveness, and finiteness**. These criteria must be understood within their proper scope:

| Characteristic | Check Question | Example |
| --- | --- | --- |
| **Input** | What data does the algorithm receive, and from what domain? | A list of codes and the target code to find. |
| **Output** | What is the specified result or effect? | The first index of the code; or a not-found indicator. |
| **Clear execution steps** | At each state, is it known what operation must be performed? | Compare the middle element with the target, then narrow the interval. |
| **Effectiveness/feasibility of operations** | Can the basic steps be carried out in the chosen computational model? | Read an element by index, compare, add, or assign a variable. |
| **Termination for finite problems** | For every valid input, does it finish in finitely many steps? | The search interval shrinks until it is empty. |
| **Correctness** | If it finishes, does the answer satisfy the specification? | Returns the exact first position or the not-found value. |

### 2.1. “Definiteness” Does Not Necessarily Mean Avoiding Randomness

A clearly described step can be “draw a random value according to a specified distribution.” A **randomized algorithm** is still an algorithm, even though its result or step count may differ across runs. When describing this type of algorithm, one must state **the source of randomness, the distribution, and the kind of guarantee** (for example, error probability or expected time).

Therefore, we should distinguish:

- **Unambiguous step description**: the execution rule is well-defined.
- **Deterministic algorithm**: given the same input and initial state, the steps and result are identical within the model.
- **Randomized algorithm**: some choices depend on random outcomes according to stated rules.

### 2.2. Finite Algorithms and Continuously Running Systems

For problems of the form “receive a finite list, return an answer,” we typically require **termination on every valid input**. However, a network event processor or web service may intentionally run continuously:

~~~text
while service_is_running:
    event = receive_next_event()
    handle(event)
~~~

This is a **service control loop** that may run as long as operations require, not an algorithm solving a single query that must halt the entire service. To analyze it accurately, we can specify **how each individual event is handled**, progress guarantees, and separate service shutdown conditions.

One should not mechanically use the “must terminate” criterion to reject every stream-processing routine or interactive system.

### 2.3. An Algorithm Differs from a Formula and a List of Heuristics

A **formula** such as \(S=n(n+1)/2\) describes a relationship between values. We can design an algorithm to compute \(S\) using that formula or by accumulating each number one by one. Both can be correct, yet they differ in cost.

A **heuristic/rule of thumb** such as “prioritize shorter courses first” can be implemented as a clear algorithm, but it does not automatically guarantee producing the optimal learning path under every criterion. To evaluate it, we must know the **optimization objective** and what guarantees do or do not hold.

A vague set of instructions like “find the data in the fastest way” is not yet an algorithm description: it does not say what steps to take, what “fast” means, or how to verify it.

## 3. Problem and Algorithm Are Two Different Objects

A **problem** describes the desired relationship between input and output. An **algorithm** describes one concrete way to produce that output.

For an exact search requirement:

- **Problem:** receive a collection of elements and a target; answer whether the target appears, or which position satisfies an agreed-upon rule.
- **Algorithm A:** scan sequentially element by element.
- **Algorithm B:** binary search on a sorted array.
- **Algorithm C:** look up in a prebuilt hash table.

All three methods can satisfy a similar specification while having different **preconditions, data structures, and costs**. If the list is unsorted, binary search cannot be applied directly and still guarantee correctness.

### 3.1. Mandatory Requirements and Design Choices

| Statement | Which Class? | Meaning |
| --- | --- | --- |
| “Must never return a wrong position.” | Correctness requirement | Every valid algorithm must satisfy this. |
| “If codes duplicate, return the first position.” | Output rule | Determines the unique result to return. |
| “Input data is sorted in non-decreasing order.” | Precondition or input constraint | Enables certain approaches such as binary search. |
| “Use binary search.” | Algorithm choice | An option, unless explicitly mandated separately. |
| “Use a Python `list` array.” | Representation/implementation choice | Can be changed if requirements and cost assumptions hold. |
| “Meet a measured latency threshold under a specified load.” | Quality requirement if agreed upon | Must be tested under the corresponding measurement conditions. |

Putting a **design choice** into the specification as if it were a requirement can obscure better solutions. Conversely, changing an **output rule** without updating the specification causes tests and implementation to diverge.

## 4. What Information Must Be Described for an Algorithm?

A description useful for learners, programmers, and testers typically includes the following groups of information:

| Information Group | Minimum Content to Clarify |
| --- | --- |
| **1. Name and objective** | What problem does the algorithm solve; what is its scope? |
| **2. Input** | Quantity, data types, structure, value domain, ordering, whether data can be empty/duplicated? |
| **3. Output** | Type, meaning, index/unit conventions, result when no solution exists? |
| **4. Preconditions and constraints** | What assumptions must hold before starting, size limits, and computational environment? |
| **5. Processing steps** | Pseudocode or state-transition rules, loops/recursion, data structures used? |
| **6. Correctness** | Postconditions, invariants, proof or argument for why every step preserves the requirements? |
| **7. Termination** | Progress measure or reason why the step count is finite? |
| **8. Complexity** | Time and space in terms of input size; best/worst/average case if relevant? |
| **9. Edge/error cases** | Empty input, duplicates, out-of-domain values, not found, overflow, I/O errors; how are they handled? |
| **10. Examples and verification** | Sample data, execution traces, tests, properties to check, and limits of the evidence. |

For a simple exercise, several items can be presented concisely. For an algorithm used as a library or critical system component, the information must be more thorough, including **specification version, supported limits, design decisions, and performance measurement methodology**.

### 4.1. Input Must Describe the Value Domain

Writing “input a list” is usually insufficient. We must clarify:

- Does the list contain integers, floating-point numbers, or strings?
- Are there maximum/minimum value bounds?
- Can it contain duplicate elements?
- If the algorithm requires an ordering, is the ordering **strictly increasing** or **non-decreasing**?
- Is an empty list allowed, or can the data be mutated during processing?

For example, comparing **floating-point numbers with `NaN`** does not always obey a standard ordering relation. Binary search requires a consistent comparison relation; invalid data must be excluded or a specific ordering rule must be stated.

### 4.2. Output Must Have an Unambiguous Meaning

For the code-lookup problem, the following outputs are **different**:

- `True/False` indicating whether it exists.
- The index of **any** occurrence.
- The **first** index among occurrences.
- All matching indices.
- The full lesson record, or a business error.

If returning an index, one must state whether it is **0-based or 1-based**. If not found, do we use \(-1\), `None`, a result object, or an exception? If the output is a list, we must specify its **ordering** and whether duplicate elements are allowed.

A phrase like “return the right position” is too vague to write strong tests.

### 4.3. Preconditions Differ from Input Validation Steps

A **precondition** is something that must be true for the algorithm's guarantees to apply. For example:

> “The sequence is sorted in non-decreasing order under the same comparison rule used by the algorithm.”

This does not mean the function is required to **sort** the sequence itself or **check the entire sequence** for sortedness. One can choose to:

1. Document the precondition and leave responsibility to the caller.
2. Check the precondition at the public interface and return an error if violated.
3. Replace the algorithm with one that does not require that precondition.

Each option has different costs and behaviors. If sortedness is checked by scanning the entire sequence, the validation step alone can take \(O(n)\), even though the subsequent search algorithm is \(O(\log n)\).

## 5. Running Example: Finding the First Position of a Lesson Code

We will fully describe and verify **one** algorithm, then use it as a template for other problems.

### 5.1. Testable Problem Statement

**Name:** `FIND_FIRST` — find the first position of a value in a sorted sequence.

**Input:**

- A finite sequence \(A=[a_0,a_1,\ldots,a_{n-1}]\), with \(n\ge0\).
- Values are integers and \(a_i\le a_{i+1}\) for all \(0\le i<n-1\).
- Target value \(x\) is an integer.
- The sequence is not modified while the algorithm runs.

**Output:** the smallest index \(i\) such that \(a_i=x\); if none exists, return \(-1\). Indices start at **0**.

We can express the postcondition in logic:

\[
r=-1\ \Longleftrightarrow\ \forall i\in\{0,\ldots,n-1\}:a_i\ne x.
\]

When \(r\ne-1\), it must hold that:

\[
0\le r<n,\quad a_r=x,\quad
\forall j<r:\ a_j\ne x.
\]

The condition that “\(r\) is the **smallest**” is crucial: if a code has multiple records, returning an arbitrary matching position can violate the specification even though the code was found.

### 5.2. Design Thinking

If the sequence is sorted, after comparing against the middle element:

- If the middle element is **less than** \(x\), every element to the left and at the middle is also less than \(x\); that entire part can be discarded.
- If the middle element is **greater than or equal to** \(x\), the first index may lie at the middle or to the left; the middle position must not be discarded.

To handle duplicate data correctly, we find the **left boundary** of elements greater than or equal to the target, and then check whether it actually equals \(x\).

### 5.3. Pseudocode

Using a **half-open** interval \([lo,hi)\), meaning inclusive of \(lo\) and exclusive of \(hi\):

~~~text
FIND_FIRST(A, x):
    lo <- 0
    hi <- length(A)

    while lo < hi:
        mid <- lo + floor((hi - lo) / 2)

        if A[mid] < x:
            lo <- mid + 1
        else:
            hi <- mid

    if lo < length(A) and A[lo] = x:
        return lo
    return -1
~~~

Here, the arrow `<-` denotes assignment, and `=` in the final condition denotes **equality comparison** by pseudocode convention. Pseudocode describes the idea independently of a specific language's syntax.

### 5.4. Reference Implementation in Python

~~~python
def find_first(sorted_ids: list[int], target: int) -> int:
    """Return the first index equal to target, or -1 if absent.

    Precondition: sorted_ids is an integer sequence sorted in
    non-decreasing order and is not mutated while the function runs.
    """
    lo, hi = 0, len(sorted_ids)

    while lo < hi:
        mid = lo + (hi - lo) // 2

        if sorted_ids[mid] < target:
            lo = mid + 1
        else:
            hi = mid

    if lo < len(sorted_ids) and sorted_ids[lo] == target:
        return lo
    return -1


assert find_first([], 7) == -1
assert find_first([2], 2) == 0
assert find_first([2, 4, 4, 7, 11], 4) == 1
assert find_first([2, 4, 4, 7, 11], 6) == -1
assert find_first([2, 4, 4, 7, 11], 11) == 4
~~~

The function uses a **loop**, three index variables, and does not copy the array. It **assumes** valid input rather than checking sortedness; this is an interface choice that must be clearly stated.

## 6. Execution Trace: Step-by-Step Description with Concrete Data

An execution trace helps readers inspect how variables change over time. Given:

~~~text
A = [2, 4, 4, 7, 11]
x = 4
~~~

We have \(n=5\). Sequence of steps:

| Step | \(lo\) before step | \(hi\) before step | \(mid\) | \(A[mid]\) | Decision |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 5 | 2 | 4 | \(4\ge4\), set \(hi=2\). |
| 2 | 0 | 2 | 1 | 4 | \(4\ge4\), set \(hi=1\). |
| 3 | 0 | 1 | 0 | 2 | \(2<4\), set \(lo=1\). |
| End | 1 | 1 | — | — | \(A[1]=4\), return **1**. |

For \(x=6\), the algorithm stops at \(lo=3\), which is the position of the first value **greater than or equal to 6** (the value 7). Since \(A[3]\ne6\), the result is \(-1\), not 3.

For an empty list, \(lo=hi=0\), the loop does not execute, and the function returns \(-1\). If \(x\) is greater than every element, \(lo\) can equal \(n\); the condition `lo < len(A)` protects against out-of-bounds access.

An execution trace **is not a general proof**: it describes a few concrete cases, whereas a proof must cover all valid inputs.

## 7. Proving Correctness Using Invariants

To explain why the algorithm always finds the exact first position, we use a **loop invariant**:

1. \(0\le lo\le hi\le n\).
2. Every element before \(lo\) is **less than** \(x\).
3. Every element from \(hi\) onward is **greater than or equal to** \(x\).

Idea: the interval \([lo,hi)\) contains positions that are **not yet classified**. Elements outside have already been classified on the two sides of the boundary.

### 7.1. Initialization

Initially \(lo=0,\ hi=n\). The index bounds hold. The region before 0 and the region from \(n\) onward are both empty, so the remaining two claims hold vacuously. The invariant holds before the first iteration.

### 7.2. Maintenance

Assume the invariant holds and \(lo<hi\).

**Case \(A[mid]<x\):** because the sequence is sorted in non-decreasing order, all elements at positions from \(lo\) to \(mid\) are less than \(x\). Therefore, we can set \(lo=mid+1\). The region known to be less than \(x\) is extended; the other conditions are preserved.

**Case \(A[mid]\ge x\):** because the sequence is non-decreasing, all elements from \(mid\) to \(hi-1\) are greater than or equal to \(x\). We can set \(hi=mid\) without missing the first index of an element satisfying the condition. The invariant is preserved.

### 7.3. Termination and Postcondition

When the loop terminates, \(lo=hi\), because the invariant always maintains \(lo\le hi\). Every element before this index is less than \(x\), and every element from here onward is greater than or equal to \(x\). Thus \(lo\) is the **first position with value \(\ge x\)**, or equal to \(n\) if no such position exists.

If \(lo<n\) and \(A[lo]=x\), that is the first occurrence position. If the condition does not hold, no element equals \(x\): elements before are all less than \(x\), and elements at or after are greater than \(x\) or do not exist. The function correctly returns \(-1\).

### 7.4. Proving Termination

Choose the progress measure:

\[
V=hi-lo.
\]

When the loop runs, \(V>0\). If we set \(lo=mid+1\), the left endpoint advances by at least one position. If we set \(hi=mid\), the right endpoint retreats by at least one position. In both branches, \(V\) **strictly decreases** while remaining non-negative.

One cannot strictly decrease forever in the set of non-negative integers. Therefore, the algorithm terminates after finitely many iterations.

**Total correctness** combines two arguments: *if it terminates, it returns the right answer* and *it is guaranteed to terminate on every valid input*. This is a stronger criterion than the algorithm running correctly on a few examples.

## 8. Complexity Analysis: Time and Space

The input size of the example is \(n\), the number of elements in the sequence. Each loop iteration performs a finite number of comparisons, index calculations, and assignments. Because the search interval narrows by roughly half on each iteration, the iteration count grows as:

\[
O(\log(n+1)).
\]

For \(n\ge1\), this is commonly written concisely as **\(O(\log n)\)**. The case \(n=0\) is handled in constant time. If comparisons and index accesses take \(O(1)\), worst-case time is \(O(\log(n+1))\).

The algorithm uses only the variables `lo`, `hi`, `mid`, and a few temporary values, so **auxiliary space** is \(O(1)\), excluding the memory already used to store the input sequence.

### 8.1. Complexity Is Not Milliseconds

The notation \(O(f(n))\) describes an **asymptotic upper bound** on the growth rate of cost when \(n\) is sufficiently large and under the chosen operation model. It does not directly dictate runtime on a specific machine.

For example, binary search may need around 20 narrowings to process a sequence of roughly one million elements. Yet accessing data in RAM, on disk, or over a network has vastly different costs. If comparing two long strings, the comparison itself may take time dependent on string length, rather than trivially being \(O(1)\).

### 8.2. Comparison with Alternative Approaches

| Approach | Precondition | Typical Lookup Time | Auxiliary Space for Operation | Considerations |
| --- | --- | --- | --- | --- |
| Linear scan | No sorting required | \(O(n)\) worst case | \(O(1)\) | Simple; suitable for small data or very few queries. |
| Binary search on array | Sequence sorted, efficient indexed access | \(O(\log n)\) worst case | \(O(1)\) if iterative | Maintaining order during updates can be costly. |
| Hash table lookup | Suitable keys and hash function | Average/expected often \(O(1)\) | Requires extra lookup structure | Worst case can be slower; does not naturally preserve order. |
| Indexed DB query | Appropriate index and query | Depends on query plan and I/O | Determined by the DBMS | Includes storage, network, buffer, and transaction costs. |

If a sequence is **unsorted** and searched only **once**, sorting beforehand (typically costing \(O(n\log n)\)) and then running binary search can be less reasonable than a \(O(n)\) sequential scan. If many searches are needed on rarely changing data, preprocessing costs can be **amortized** across many queries.

### 8.3. Distinguishing Types of Cost

- **Worst-case time:** cost bound across all valid inputs of the same size.
- **Best-case time:** minimum possible cost.
- **Average/expected time:** must state the input distribution or randomness source; one cannot assume all inputs are equally likely by default.
- **Auxiliary space:** additional storage during execution, not necessarily counting input/output data.
- **Preprocessing cost:** sorting, building an index, or building a hash table before queries.
- **System execution costs:** I/O, network transfer, cache, concurrency, buffers, allocation, and garbage collection.

A useful complexity description must state **what is being measured**, in terms of **which size variable(s)**, and under **which cost model**.

## 9. How to Present an Algorithm

There is no single best format for every reader. Multiple forms can be combined:

| Format | Suitable for Expressing | Limitations |
| --- | --- | --- |
| **Natural language** | Goal, core idea, preconditions, and rationale for choices | Can be ambiguous if described too broadly. |
| **Pseudocode** | Step order, conditions, loops, recursion independent of language | Must clearly note conventions for indexing, assignment, integer division, error handling. |
| **Flowchart** | Decision branches and main paths | Easily becomes unwieldy for large algorithms or complex data structures. |
| **State table** | Transition rules in protocols or finite-state machines | Not always natural for algorithms manipulating large data structures. |
| **Formulas/logical specs** | Correctness conditions, invariants, input–output relations | Does not directly show how to compute if an algorithm is missing. |
| **Reference source code** | Concrete implementation that can be run/tested | Tied to a specific language, libraries, and environment. |
| **Execution traces and examples** | Evolution of state variables on concrete inputs | Cannot prove general correctness. |

### 9.1. How Precise Must Pseudocode Be?

Pseudocode need not compile, but **true/false** decision points must be clear:

- `while lo < hi` or `while lo <= hi`?
- Is the interval `[lo, hi)` or `[lo, hi]`?
- Does `mid` round down, round up, or take a floating-point value?
- Is the middle position included in the remaining search interval?
- When multiple values are equal, which one is returned?

For instance, if in finding the **first** position we used `A[mid] <= x` in the branch that increases `lo`, the machine would skip elements **equal** to the target and might return their last position instead. Changing a single comparison operator can break the specification.

### 9.2. Minimal Flowchart of the Example

~~~text
Start
   |
   v
lo=0, hi=n
   |
   v
lo < hi ? ------ No -------> (lo<n and A[lo]=x?)
   |                                   | Yes      | No
  Yes                                  v          v
   |                                  lo          -1
   v
mid=lo+(hi-lo)//2
   |
   v
A[mid] < x ?
  | Yes                | No
  v                    v
lo=mid+1              hi=mid
  |                    |
  +---------+----------+
            |
            +----> go back to check lo < hi
~~~

A flowchart is suitable for viewing control structure; prose about preconditions and invariants is still necessary to **understand why** the algorithm is correct.

## 10. Algorithms, Data Structures, and Information Representation

An algorithm does not exist in complete isolation from how data is organized. A solution must analyze **what costs operations on the data incur**.

### 10.1. Arrays, Linked Lists, and Indexes

The binary search above assumes efficient access to `A[mid]`. With an **array**, accessing an element by index is typically modeled as \(O(1)\). With a **singly linked list**, reaching the middle element may require traversing many nodes, so the cost and algorithm organization differ.

On the other hand, in a database, the query:

~~~sql
SELECT id, title
FROM lessons
WHERE code = :requested_code;
~~~

describes **the result to retrieve**. The query optimizer decides the execution strategy, which may use an index or a table scan. The parameter syntax in the example is illustrative and depends on the actual driver/DBMS.

This does not mean SQL “is binary search.” It shows that a lookup specification can be implemented by **multiple algorithms and storage structures** at lower layers.

### 10.2. Data Types and Representation Limits

In mathematics, integers can grow without bound. In programs, many integer types have fixed width and risk **overflow**. The midpoint expression:

\[
mid=\left\lfloor\frac{lo+hi}{2}\right\rfloor
\]

can suffer from overflow when adding `lo+hi` in some integer types. The form:

\[
mid=lo+\left\lfloor\frac{hi-lo}{2}\right\rfloor
\]

reduces that risk when `0 <= lo <= hi` and the arithmetic stays within an appropriate numeric type range. In Python, standard integers have arbitrary precision, yet writing it this way still reflects a useful engineering practice.

For string codes, comparison rules must be specified: case-sensitive or case-insensitive? Unicode normalization? Two visually identical strings can have **different character representations**. If the application and database use two different ordering rules, the “sorted” precondition may no longer hold for the algorithm.

### 10.3. Main Memory and External Storage

The theoretical \(O(\log n)\) counts interval narrowings in an array-access model. If data resides on disk, accessing a page has a very different cost from accessing RAM. Structures such as **B-trees/B+trees** are widely used in storage systems because they organize data by blocks/pages, reducing external memory accesses in many situations.

Algorithm optimization must align with a **cost model that matches where the data actually lives**.

## 11. An Algorithm Correct on Paper Can Still Fail in Practice

Algorithm proofs typically rely on assumptions: valid input, exact operations per the model, data not unexpectedly mutated, and each step executed faithfully.

In real programs, we must also consider:

| Situation | Impact | Information to Record in Description |
| --- | --- | --- |
| Unsorted data | Binary search can return wrong results | Ordering precondition and how violations are checked/handled. |
| Sequence has duplicates | Returning an arbitrary index may violate requirements | Rule for choosing first/last position. |
| Data mutates during search | Invariant may no longer hold | Stability/snapshot or synchronization requirements. |
| Inconsistent comparison | Half-interval elimination rule becomes invalid | Ordering relation, `NaN` handling, code normalization. |
| Numeric type limits | Overflow or index error | Value domain and safe computation method. |
| Data fetched over network | Network errors, timeouts, stale results | Error policy, retry, consistency, and latency. |
| Concurrent access requirements | State may change between read and write | Transactions, locks, snapshots, or atomic conditions. |

Another example: checking “the class still has seats” and then decrementing the seat count in **two separate operations** does not guarantee the class will not be overbooked when multiple requests arrive concurrently. The checking algorithm may be correct for a single isolated request, but the **system specification** also requires appropriate transactional/synchronization mechanisms.

Therefore, we must distinguish:

- **Correctness of the algorithm in the abstract model.**
- **Correctness of the implementation against that model.**
- **Correctness of the entire system under real faults, load, and interactions.**

## 12. Second Example: Ordering Lessons by Prerequisites

This problem shows that when describing an algorithm, beyond inputs/outputs we must clarify **data structures, multiple valid results, and cases with no solution**.

A learning platform has the relationships:

~~~text
Variables -> Functions
Functions -> Recursion
Logic     -> Recursion
~~~

An arrow \(A\to B\) means **A must be learned before B**. We need to order the lessons so that all prerequisites are satisfied.

### 12.1. Specification

**Input:** a finite directed graph \(G=(V,E)\), where \(V\) is the set of lessons and an edge \((u,v)\) means \(u\) must come before \(v\).

**Output:** a sequence containing each lesson exactly once such that for every \((u,v)\in E\), the position of \(u\) is smaller than the position of \(v\). If the graph has a cycle, return the status **cannot establish ordering**.

**Preconditions:** unambiguous lesson identifiers, valid edge relations, finite graph. Do not assume the graph is already acyclic.

**Special note:** **multiple valid orderings** may exist. In the example, “Variables, Functions, Logic, Recursion” and “Logic, Variables, Functions, Recursion” are both valid. If the system wants the same input to always produce the same order, a **tie-breaking rule** must be added.

### 12.2. Kahn's Algorithm Idea

For each vertex, compute its **in-degree** (number of incoming prerequisite edges). An unprocessed lesson with in-degree 0 has no incomplete prerequisites left, so it can be placed into the result.

~~~text
TOPOLOGICAL_ORDER(V, E):
    compute indegree[v] for each v in V
    ready <- vertices with indegree = 0
    result <- empty list

    while ready is not empty:
        remove a vertex u from ready
        append u to result
        for each edge u -> v:
            decrement indegree[v] by 1
            if indegree[v] = 0:
                add v to ready

    if length(result) < |V|:
        return "CYCLE"
    return result
~~~

### 12.3. Why Is the Algorithm Correct?

- Each vertex is added to the result only when it has no incoming edges from **unprocessed vertices**. Hence, all prerequisite lessons already precede it.
- Upon removing a vertex, the algorithm decrements the in-degree of exactly its dependent vertices. Each edge is inspected when its source vertex is processed.
- If all \(|V|\) vertices are processed, the resulting sequence contains every lesson once and satisfies all edges.
- If vertices remain with none having in-degree 0, the remaining graph contains a cycle (for a finite graph); the entire graph cannot be topologically ordered.

When storing the graph as an **adjacency list** and managing `ready` with a queue, typical time is \(O(|V|+|E|)\), since each vertex is added/removed once and each edge is processed once. Auxiliary space for in-degrees, the queue, and the result is \(O(|V|)\), **excluding** the input structure which stores \(O(|V|+|E|)\) information.

If a priority queue is used to always pick the lesson with the smallest code, the cost can increase due to heap operations. That is a trade-off between the **output rule** and **performance**.

### 12.4. Lessons Learned from the Graph Example

Describing it as “arrange the lessons sensibly” is insufficient. We must precisely define **prerequisite relations**, **graph representation**, **criteria for a valid result**, **how cycles are reported**, **possibility of multiple answers**, and **complexity in terms of both vertices and edges**.

A good algorithm begins with a **specification clear enough to be verified**.

## 13. Testing, Proving, and Evaluating Algorithms

A complete description often requires both **mathematical reasoning** and **empirical evidence**. They address different questions.

### 13.1. Case-Class Testing

For `FIND_FIRST`, at a minimum we should test:

| Case Group | Data | Result |
| --- | --- | --- |
| Empty list | `[]`, find `7` | `-1` |
| Single matching element | `[7]`, find `7` | `0` |
| Single non-matching element | `[7]`, find `4` | `-1` |
| Target at start | `[2,4,7]`, find `2` | `0` |
| Target at end | `[2,4,7]`, find `7` | `2` |
| Multiple duplicate values | `[2,4,4,4,7]`, find `4` | `1` |
| Smaller than all elements | `[2,4,7]`, find `1` | `-1` |
| Greater than all elements | `[2,4,7]`, find `9` | `-1` |
| Absent but within range | `[2,4,7]`, find `5` | `-1` |

These cases check **boundary behavior and output rules**. They do not prove the function is correct for every sorted list.

### 13.2. Testing Against a Reference Algorithm

A practical approach is to use an easily verifiable **sequential scan** as a reference solution, then compare binary search results across many sorted sequences.

~~~python
def first_linear(values, target):
    for index, value in enumerate(values):
        if value == target:
            return index
    return -1


sample_arrays = [
    [],
    [1],
    [1, 1, 1],
    [1, 3, 3, 5],
    [-5, -2, 0, 7, 12],
]

for values in sample_arrays:
    for target in (-6, -2, 0, 1, 2, 3, 5, 7, 13):
        assert find_first(values, target) == first_linear(values, target)
~~~

This is commonly called **differential testing**. It is useful because two algorithms employ different approaches. However, if the reference solution is wrong or both approaches share the same bug, differential testing can still miss defects.

### 13.3. Property-Based Testing and Proofs

Some correctness properties of `FIND_FIRST`, when preconditions hold:

- If the function returns \(r\ge0\), we must have \(A[r]=x\).
- No position before \(r\) contains \(x\).
- If the function returns \(-1\), no element equals \(x\).

We can generate many sorted sequences and automatically check these properties. This is **property-based testing**: testing a general property across many inputs.

The **proof** in Section 7 goes further: it explains why the properties are guaranteed **for every sequence satisfying the assumptions in the model**, not just those generated. In a real product, testing also verifies that the implemented code, data, libraries, and environment truly fit those assumptions.

### 13.4. Empirical Evaluation Requires Measurement Conditions

If performance is a goal, one must publish:

- Input scale and distribution, hit/miss ratio.
- Machine type, runtime environment, runtime version, and storage structure.
- Sampling methodology, number of runs, and how warmup costs are excluded if applicable.
- Metrics measured: time, peak RAM, I/O, network round trips, or end-to-end latency.

A report stating “algorithm B is 10x faster” **is not meaningful enough** without knowing the dataset and measurement conditions. Big-\(O\) analysis and empirical measurements complement each other; they do not replace one another.

## 14. Reusable Algorithm Documentation Template

The template below is suitable for writing documentation, preparing presentations, or reviewing a design before coding:

~~~text
ALGORITHM NAME / CODE:
  ...

OBJECTIVE AND SCOPE:
  What specific problem is solved?
  What is out of scope?

INPUT:
  Types, structures, sizes, and value domains?
  Can it be empty, duplicated, or missing data?

OUTPUT:
  Type, units, selection rule if multiple answers exist?
  What is returned if there is no solution?

PRECONDITIONS:
  Must data be sorted, immutable, valid?
  What environment and operations are assumed?

IDEA:
  How is the problem broken down or what information is preserved?
  Why is this strategy suitable?

DATA STRUCTURES:
  Array, set, hash table, tree, queue, graph...?
  Required operations and expected costs?

STEPS / PSEUDOCODE:
  ...

CORRECTNESS PROOF:
  Invariant or inductive hypothesis?
  Base case, maintenance step, and postcondition?

TERMINATION:
  Which progress measure strictly decreases?
  Do all branches reach a base case/termination point?

COMPLEXITY:
  What do n, m, V, E... denote?
  Best/worst/average time (if needed)?
  Auxiliary space, preprocessing, I/O cost?

INVALID INPUT / ERRORS:
  Reject, raise error, or preconditions guaranteed by caller?
  Overflow, connection loss, concurrent data mutation?

EXAMPLES AND TESTING:
  Execution trace, edge cases, counterexamples?
  Test properties and expected results?

TRADE-OFFS / ALTERNATIVES:
  What other algorithms could be used?
  When should we switch approaches?
~~~

Not every introductory exercise needs a document as long as this template. Yet before considering an approach **clear enough to implement and verify**, one must at least know **the problem, inputs/outputs, execution steps, correctness, termination, and appropriate costs**.

## 15. Common Pitfalls in Describing and Designing Algorithms

| Pitfall | Example | Consequence | Fix |
| --- | --- | --- | --- |
| **Describing with slogans** | “Find the optimal solution very fast.” | No concrete steps or evaluation criteria. | Define objective, constraints, and concrete operations. |
| **Ignoring preconditions** | Binary search on an arbitrary sequence. | Cannot prove correctness; may return wrong answers. | Document sorting requirement or use another method. |
| **Ambiguous output** | “Return the position of duplicate values.” | Different implementations return different indices. | Specify first/last/any. |
| **Not handling empty input** | Accessing `A[0]` when \(n=0\). | Memory access error or exception. | Check base case and postconditions. |
| **No progress** | Loop does not change `lo`, `hi` in one branch. | May loop infinitely. | Choose a strictly decreasing measure. |
| **Confusing testing with proof** | “Tested 100 examples so it's always right.” | Does not cover all inputs. | State invariants, induction, general argument. |
| **Writing only Big-O** | “The algorithm is \(O(n)\).” | Unclear what \(n\) is, or whether measuring time or RAM. | Define variables and cost model. |
| **Omitting preprocessing cost** | “Hash table lookup is \(O(1)\), so the whole problem is \(O(1)\).” | Ignores cost of building and storing the table. | Separate setup step from per-query cost. |
| **Mismatch between math and machine types** | Adding two integers without considering overflow. | Breaks proof assumptions. | Specify numeric domain/type and handle overflow. |
| **Ignoring concurrency** | Checking then updating shared data non-atomically. | Race conditions, invariant violations. | Extend specification to transactions and system state. |
| **Code replacing specification** | “The function was written that way, so that's the rule.” | No independent criterion to detect bugs. | Write the contract first; treat code as an implementation. |

### 15.1. Do Not Optimize an Undefined Requirement

For finding a code among 30 elements, a sequential scan can be good enough and easy to verify. Prematurely modeling it as a distributed multi-service system may incur operational costs far exceeding the benefits gained.

A “good” algorithm does not merely have an appealing \(O(\cdot)\) function. It must be **correct with respect to requirements**, **clear to maintainers**, **appropriate for the data and environment**, and **achieve acceptable cost**.

## 16. Practice Exercises with Analytical Solutions

### Exercise 1 — Distinguishing Specification from Algorithm

**Prompt:** How do the following two statements differ?

1. “Receive a list of integers and return the largest number; the list must contain at least one element.”
2. “Initialize the result with the first element; iterate over the remaining elements and update when a larger value is encountered.”

**Solution hint:** Statement (1) is a **problem specification** consisting of inputs and outputs; (2) is a **linear-scan algorithm idea**. To be more complete, one should address the empty list case (excluded by the precondition), how elements are accessed, and argue that the result variable is always the largest element of the examined prefix.

### Exercise 2 — Clarifying Inputs and Outputs

**Prompt:** What information is missing from “Search courses by name”?

**Solution hint:** We need to know whether it is exact or fuzzy search; case sensitivity, Vietnamese diacritics, Unicode normalization, result ordering, ranking criteria; maximum result count, pagination, not-found handling, and the scope of courses the user has permission to view. These factors can lead to different algorithms.

### Exercise 3 — Finding a Bug in Binary Search

**Prompt:** A programmer changes the condition `A[mid] < x` to `A[mid] <= x` in `FIND_FIRST`. Given `A=[2,4,4,7]` and `x=4`, what happens?

**Solution hint:** The loop will discard elements equal to 4 as well, stopping at the first position **greater than** 4 (index 3, value 7). The final check does not find 4 and returns \(-1\), violating the specification. We must keep the `<` comparison to find the **left boundary**.

### Exercise 4 — Cost Analysis with Preprocessing

**Prompt:** An unsorted list has \(n\) elements. If an algorithm sorts it in \(O(n\log n)\) time and then runs binary search in \(O(\log n)\), what is the time upper bound for a single lookup?

**Solution hint:** Sum the steps:

\[
O(n\log n)+O(\log n)=O(n\log n).
\]

If there is only one query, a sequential scan in \(O(n)\) may be more appropriate. When there are many queries and data rarely changes, the sorting cost can be amortized across multiple searches.

### Exercise 5 — Choosing an Invariant

**Prompt:** An iterative function computes the sum of a list of \(n\) integers. Propose a loop invariant.

**Solution hint:** After processing the first \(k\) elements, the variable `total` equals \(\sum_{i=0}^{k-1} A[i]\). Prove the base case \(k=0\) with the empty sum equal to 0; the update step adds \(A[k]\); termination at \(k=n\) gives the sum of the entire list. Assumptions about numeric representation and overflow should be examined if ported to a language with fixed-width integers.

### Exercise 6 — Correctness Differs from Termination

**Prompt:** A recursive function has the base case `if n == 0: return 0`, yet in the other branch calls `f(n + 1)` for \(n>0\). Why does it have a base case and still fail to terminate?

**Solution hint:** The calls \(n,n+1,n+2,\ldots\) move farther away from 0. Having a stopping point alone **is not enough**; there must be **progress** toward the stopping point. For a problem reducing \(n\) down to 0, one must call `f(n - 1)` or design another suitable measure.

### Exercise 7 — Choosing Parameters for Graph Algorithms

**Prompt:** A prerequisite-based lesson ordering algorithm has complexity \(O(|V|+|E|)\). What do \(V\) and \(E\) mean? Why not just write \(O(n)\)?

**Solution hint:** \(V\) is the number of lessons (vertices), and \(E\) is the number of prerequisite relations (edges). Two graphs with the same number of lessons but different numbers of relations can require different amounts of work. Separating the two variables expresses the **input structure** more clearly.

### Exercise 8 — Specification When Multiple Answers Are Valid

**Prompt:** In the diagram “Variables → Functions → Recursion” and “Logic → Recursion,” must the algorithm return the exact same learning order on every run?

**Solution hint:** No, if the specification only requires **all prerequisite relationships to be respected**. Multiple orders are valid. If the product needs a deterministic result, a **tie-breaking rule** such as picking the smallest lesson code first must be added, along with evaluating the cost of the priority-ordering mechanism.

## 17. Final Summary Checklist

Before calling a solution a “complete algorithm,” check:

~~~text
[ ] The problem and objective have been stated precisely.
[ ] Input domain, types, and data structures are clear.
[ ] Output, no-solution case, and selection rules are clear.
[ ] Preconditions and limits are documented separately.
[ ] Execution steps are clear enough to trace or implement.
[ ] There is a correctness argument based on postconditions/invariants.
[ ] There is a reason why all branches that must terminate actually terminate.
[ ] Time and space analysis is given in terms of input size.
[ ] Empty data, duplicates, boundaries, and invalid inputs are considered.
[ ] Examples, execution traces, and tests for key properties are provided.
[ ] Runtime environment assumptions are stated.
[ ] Alternatives can be compared and trade-offs explained.
~~~

**Key takeaway:** An algorithm is **a method of solving**, not the entire **problem statement**, nor is it identical to **source code**. A good algorithm description must clarify **input → steps → output**, while explaining **why it is correct, why it terminates, and what resources it consumes**. From a loop searching for a lesson code to an algorithm ordering a dependency graph, that mindset connects logic, mathematics, data structures, and complexity with operating systems, databases, networks, and the practical limits of real programs.
