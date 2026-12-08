# Step Definiteness, Effective Execution, and Termination Conditions

An instruction such as “repeat until a result is obtained” sounds like an algorithm, yet it does not state **what counts as an acceptable result**, **what to do on each pass**, or **whether it is guaranteed to stop**. Similarly, “find the required element as fast as possible” expresses a wish rather than describing a procedure a computer can execute and verify.

To turn an idea into an algorithm, we must focus on three complementary properties:

1. **Step definiteness:** at each state, the instructions clearly specify the operation to perform and how to determine the next step.
2. **Step effectiveness (executability):** operations are concrete enough to be carried out in finite time under the chosen computational model; afterwards, one must evaluate **efficiency in time, memory, and resources**.
3. **Termination condition:** the procedure must have a way to conclude and, for problems requiring a total algorithm, must finish in finitely many steps on every valid input.

This is a lesson in the **Algorithm Foundations** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** course. These properties connect computational thinking, information representation, and logic with algorithm design, data structures, and complexity analysis; they also form the basis for understanding how programs operate in operating systems, networks, databases, and real-world applications.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish between a goal description, an algorithm in pseudocode, and an executable program.
- Analyze whether an algorithm step is **well-defined, feasible, and sufficiently concrete**.
- Explain the differences among definiteness, randomized algorithms, input effects, and environment effects.
- Identify **preconditions**, **postconditions**, **loop invariants**, and **decreasing quantities** used to prove termination.
- Prove correctness and termination for linear search, binary search, and Euclid's algorithm.
- Recognize non-progressing loops, off-by-one errors, operations that may block indefinitely, and issues caused by out-of-domain data.
- Distinguish **feasibility (effectiveness)** from **efficiency** and compare time and memory costs by input size.
- Understand why continuously running server programs or randomized algorithms do not necessarily violate algorithm design principles.

## 2. What Must an Algorithm Describe?

An **algorithm** is a procedure described clearly enough to carry out computations or data transformations to solve a class of problems. The description must tie together **inputs**, **outputs**, **intermediate states**, **transformations**, and **a stopping point or result-producing rule**.

Example requirement:

> Given an integer sequence `a` and an integer `x`. Find the first position equal to `x`; if none exists, return `-1`.

A linear search algorithm can be described in pseudocode:

~~~text
LINEAR_SEARCH_FIRST(a, x)
    for i = 0, 1, ..., len(a) - 1:
        if a[i] == x:
            return i
    return -1
~~~

This procedure clearly answers “which element is checked first?”, “how is it compared?”, “when does it stop?”, and “what is returned when not found?”. It also implicitly specifies that array indices start at 0 and each iteration inspects exactly one position.

Conversely, the instruction:

~~~text
Repeat several times.
If a suitable element is found, return the result.
~~~

is not concrete enough: it does not say in what order elements are scanned, what condition checks “suitable,” when it stops if not found, or whether elements could be skipped.

### 2.1. Specification and Algorithm Are Different

| Component | Question to Answer | Example |
|---|---|---|
| Problem specification | What counts as a correct result? | Return the **first** index equal to `x` or `-1` |
| Algorithm | By what steps is that result computed? | Scan left to right, comparing each element |
| Implementation | Which specific variables, types, statements, and APIs are used? | Python function using `enumerate`, `return` |
| Correctness proof | Why does every returned result satisfy the specification? | No element before the returned index equals `x` |
| Termination proof | Why won't it scan forever on valid input? | Index increases and is always less than length before each step |
| Cost analysis | How many operations and how much memory does it take? | `O(n)` time, `O(1)` auxiliary space |

One specification can be implemented by multiple algorithms. A correct algorithm is not necessarily speed-optimal, while a very fast program can still violate the specification.

### 2.2. Valid Domain Is the First Condition

The statement “the algorithm terminates for all inputs” requires clarifying **all inputs from which domain**.

For `LINEAR_SEARCH_FIRST`, we can choose:

- `a` is a finite sequence of integers, possibly empty.
- `x` is an integer.
- Element access and equality comparison can complete under the execution model considered.

With fixed-width integer types in specific languages, overflow must be considered; with arbitrary-precision integers, operation costs may depend on representation length. These constraints determine the scope of the analysis and must not be overlooked.

## 3. Step Definiteness

### 3.1. A Step Must Have a Concrete Meaning

An algorithm description has **step-by-step definiteness** when, from the current state and specified data/inputs, it is clear what operation must be performed according to a rule. For example:

~~~text
If a[i] < x then set left = i + 1.
Otherwise set right = i.
~~~

This instruction specifies the condition and two cases clearly, provided `a[i]` and `x` have a well-defined comparison order.

Meanwhile:

~~~text
If the element under consideration is close enough to x, handle appropriately.
~~~

is ambiguous because “close enough” lacks a comparison threshold and “handle appropriately” lacks concrete operations. To use it in a floating-point algorithm, one may need to specify tolerance, units, `NaN` handling rules, and boundary values.

**Definiteness here refers to the semantics of the instructions.** An algorithm can receive different inputs and therefore produce different results, without making each step ambiguous.

### 3.2. State Model

We can picture an algorithm as a sequence of states:

\[
s_0\longrightarrow s_1\longrightarrow s_2\longrightarrow\cdots
\]

Each state holds the necessary information, such as the current instruction pointer, variable values, and data in memory.

For a **deterministic** algorithm in a specified environment, the state transition can be modeled as:

\[
T:S\rightarrow S\cup\{\text{HALT}\}.
\]

Given state `s` and rule `T`, the next step is determined. An algorithm does not need to “have the same answer for all data”; what matters is that each run with **the same input and the same specified influencing conditions** proceeds according to the given rules.

For real programs, state may also include external data such as timestamps, network responses, random number generators, or thread scheduling. If these are not fixed, two runs appearing to have “the same input” may exhibit different progressions.

### 3.3. Definiteness Does Not Mean Branchless

`if/else` statements and loops remain completely definite if their conditions and branches have clear meanings.

~~~python
def abs_int(x: int) -> int:
    if x < 0:
        return -x
    return x
~~~

For a specific integer `x`, the program selects exactly one branch. It is **deterministic** under the assumed integer model, even though the selected branch varies across inputs.

### 3.4. Randomized and Non-Deterministic Algorithms

One should not equate “definite instructions” with “cannot use randomness.”

~~~python
import random

def chon_mot_phan_tu(items: list[int], rng: random.Random) -> int:
    if not items:
        raise ValueError("List must not be empty")
    index = rng.randrange(len(items))
    return items[index]
~~~

Every step is stated clearly: check the list, draw an index from the random generator, return the corresponding element. **The result may vary** depending on generator state, yet this is still a concrete procedure. When analyzing a randomized algorithm, one must specify the choice distribution, correctness conditions, and termination guarantees.

**Non-deterministic** algorithms in computation theory allow modeling multiple possible next steps from a state, with their own acceptance semantics; this concept is not merely “unclearly written code.” In operating systems, multithreading, and networking, event ordering may also vary with scheduling, yet the rule for handling each event remains precisely specified.

## 4. Effectiveness and Efficiency

### 4.1. “Atomic” Steps Must Be Concrete Enough to Execute

An algorithm cannot use an instruction such as “perform a miracle to find the best solution” as a primitive step. A step must have a clear implementation in the computational model and finish in finite time when invoked on suitable inputs.

Steps commonly treated as primitive in algorithm descriptions:

- Assigning a value to a variable.
- Comparing two validly represented values.
- Performing an arithmetic operation according to the chosen type.
- Accessing an array element with a valid index.
- Branching based on a well-defined condition.
- Calling a subroutine whose **contract**, termination, and cost have been clarified.

This does not mean **every step takes exactly one unit of time on real hardware**. Adding two multi-thousand-bit integers is more expensive than adding two machine words; accessing disk, network, or a database is more expensive than accessing a variable in memory.

### 4.2. A Simple-Looking Step May Hide a Huge Problem

For example:

~~~text
Step 1: Find the best option among all options.
Step 2: Return that option.
~~~

This is not yet a useful algorithm if “find the best option” is the entire problem to be solved. To treat it as a subroutine call, we must show that the subroutine is executable, returns the correct result, and has a termination condition.

Similarly, “wait until a network response arrives” can cause **infinite waiting** if the remote peer disconnects. If the task requires finishing in finite time, a timeout or a reliable assumption about response arrival is needed.

### 4.3. Feasible Does Not Mean Efficient

Suppose there are `n` elements and we need to check whether any element equals `x`.

An algorithm that tries **every permutation of the sequence** and checks each element could eventually answer, yet it does far more work than necessary. Linear scanning is much simpler.

Two levels of evaluation must be kept separate:

| Property | Question | Measure |
|---|---|---|
| Effectiveness | Can each step be carried out as a concrete computation? | Operations, computational model, preconditions |
| Finiteness / termination | Does the procedure finish on the required input domain? | Proof, decreasing quantity, termination condition |
| Correctness | Does the result upon termination satisfy the specification? | Invariant, postcondition, verification |
| Efficiency | How does cost grow as input becomes large? | Time, memory, I/O, complexity |

In some textbooks, “effectiveness” is used broadly to mean “each operation can be executed finitely”; in software engineering, “efficiency” usually implies **low resource cost**. When discussing algorithms, clarify whether you mean **computational feasibility**, **termination**, or **performance**.

### 4.4. The Cost Model Must Be Stated Explicitly

In a simple RAM model, certain machine-word operations can be counted as `O(1)`. However, when working with big integers, long strings, on-disk data, SQL queries, or distributed machines, actual costs can differ substantially.

For example:

- Reading an array element by index can be `O(1)` in a random-access model.
- Sequential search in an `n`-element sequence takes at most `O(n)` comparisons.
- Binary search on a **sorted** sequence can use `O(\log(n+1))` comparisons.
- If sorting is required before searching, the sorting or indexing cost must be included.
- A database query may incur I/O, network transfer, locking, and query-planning costs beyond pure computation.

The notations `O`, `Θ`, and `Ω` express **asymptotic growth rates** under a cost model, not runtime in milliseconds, and do not by themselves state exact operation counts on small inputs.

## 5. Termination Conditions: Finishing Is a Property to Prove

An algorithm solving a bounded problem must know when to **stop and return a result** or report an error per its contract. Having a `while`, `for`, or `return` statement in code is not enough to guarantee that.

Example:

~~~python
def dem_nguoc(n: int) -> None:
    while n != 0:
        print(n)
        n -= 1
~~~

With `n=3`, the program prints 3, 2, 1 and stops. But with `n=-1`, the variable passes through -1, -2, -3, ... and never equals 0 in the unbounded integer model. **The algorithm only has a termination guarantee if the input domain is properly specified**, such as `n ≥ 0`.

If the input domain must include all integers, the rule can be fixed:

~~~python
def dem_nguoc_khong_am(n: int) -> None:
    while n > 0:
        print(n)
        n -= 1
~~~

This function terminates for every integer `n`; however, **behavior for negative numbers has changed** (does nothing). If business logic forbids negative numbers, validate and reject them rather than silently ignoring them.

### 5.1. Three Elements of a Loop Proof

For a loop, we can reason via three components:

1. **Invariant** (*loop invariant*): a property that holds before the first iteration, continues to hold after each iteration, and helps deduce the postcondition upon termination.
2. **Continuation/termination condition**: determines when the loop still has work and when it exits.
3. **Decreasing quantity** (*ranking function* or *loop variant*): a measure belonging to a **well-founded** set (having no infinite strictly decreasing chains) that strictly decreases on each iteration while the loop condition holds.

For example, if a non-negative integer \(V\) satisfies:

\[
V_0\ge0,\qquad
V_{k+1}<V_k,\qquad
V_k\in\mathbb{N},
\]

then there cannot be infinitely many consecutive iterations, because there is no infinite strictly decreasing sequence of non-negative integers. For the loop `while n > 0` with `n -= 1`, we can choose \(V=n\) right before each iteration.

**Note:** Decreasing toward 0 over continuous real numbers does not by itself prove termination. The sequence \(1,\tfrac12,\tfrac14,\ldots\) decreases forever without reaching 0 in exact real arithmetic. Proving termination requires a threshold, a bounded iteration count, or a decreasing quantity on a well-founded set.

### 5.2. Partial Correctness and Total Correctness

Two standard commitment levels in program verification theory:

- **Partial correctness:** **if** the program terminates, the result satisfies the postcondition when the precondition holds.
- **Total correctness:** partial correctness **and** guarantee that the program terminates for all inputs satisfying the precondition.

Hoare triples can express the contract:

\[
\{P\}\ C\ \{Q\},
\]

where \(P\) is the precondition, \(C\) is the program fragment, and \(Q\) is the postcondition. Under the standard Hoare interpretation, this triple states **partial correctness**; proving total correctness requires an additional termination argument.

Example:

~~~text
PRE:  n is a non-negative integer
BODY: while n > 0: n = n - 1
POST: n == 0
~~~

**Correctness argument:** the invariant `n ≥ 0` is preserved throughout the loop; upon exit `n ≤ 0`, so combining with the invariant yields `n = 0`.

**Termination argument:** while looping, `n > 0` and each iteration decreases `n` by exactly 1; therefore it cannot loop infinitely.

### 5.3. Having a Termination Condition Yet Failing to Reach It

Consider:

~~~python
while left < right:
    mid = (left + right) // 2
    if a[mid] < x:
        left = mid          # May fail to increase left
    else:
        right = mid
~~~

With `a=[1,3]`, `x=2`, and initially `left=0, right=2`, after the first step `right=1`. On the next pass, `mid=0` and the branch `left=mid` keeps `left=0, right=1` **forever**. The condition `left < right` can remain true infinitely.

We must fix it to `left = mid + 1` when `a[mid] < x`. A termination proof must verify **the decreasing quantity across every branch that can be taken**, not just one branch.

### 5.4. Normal Termination vs. Error Termination

Not every termination is a successful completion:

- **Success:** a result is found and returned per the postcondition.
- **No solution:** returns a conventional sentinel such as `-1` or an empty result when that is a valid answer.
- **Invalid data:** rejects with a validation error or exception as specified.
- **Resource exhaustion or cancellation:** may end due to timeout, memory limit, or user cancellation.

When proving a total algorithm, state clearly which termination modes are guaranteed. A **timeout** mechanism helps a system regain control within a finite time under certain assumptions, yet it **does not prove that the underlying algorithm always finds an answer**. Mid-flight cancellation may also require returning an error and rolling back resources.

## 6. Example 1: Linear Search and Proving the Three Properties

### 6.1. Specification and Code

**Problem:** Given a finite sequence `a` of length `n` and a value `x` comparable for equality with elements of the sequence. Return the first index `i` such that `a[i] == x`; if absent, return `-1`.

~~~python
def tim_dau_tien(a: list[int], x: int) -> int:
    for i in range(len(a)):
        if a[i] == x:
            return i
    return -1


print(tim_dau_tien([5, 2, 5, 9], 5))   # 0
print(tim_dau_tien([5, 2, 5, 9], 7))   # -1
print(tim_dau_tien([], 7))            # -1
~~~

In this example, we assume each integer comparison and list access completes under the execution model.

### 6.2. Clear, Executable Steps

- Index inspection order is `0, 1, ..., n-1`.
- Match condition is `a[i] == x`.
- If matched, return `i` immediately; if finished scanning, return `-1`.
- With a finite list and in-bounds indices, each operation is well-defined and executable.

These decisions eliminate ambiguities like “return an approximate element” or “keep searching if needed.”

### 6.3. Invariant and Postcondition

Before checking element `a[i]`, the invariant is:

\[
\forall j\in\{0,1,\ldots,i-1\},\quad a[j]\ne x.
\]

**Initialization:** when `i=0`, the examined index range is empty, so the invariant holds.

**Preservation:** if `a[i] != x`, that element does not match; advancing to `i+1`, all elements before the new position still differ from `x`.

**When found:** if `a[i] == x`, the invariant guarantees no index smaller than `i` contains `x`; thus `i` is the first position.

**When sequence ends:** all elements have been checked without a match; the postcondition for `-1` is satisfied.

### 6.4. Termination Condition and Cost

For an equivalent `while` loop version, we can use index variable `i` and decreasing quantity:

\[
V=n-i.
\]

On each continuing iteration `i < n`, so `V > 0`; if it does not return early, `i` increases by 1, decreasing `V` by 1. Thus the algorithm finishes after at most `n` checks.

**Cost:** worst-case time `Θ(n)` for `n > 0`, auxiliary space `O(1)`. If the target element is at the start, only one comparison is needed. **Efficiency** here depends on element position and sequence size; **termination** is proved independently of whether the element appears.

## 7. Example 2: Binary Search with a Half-Open Interval

### 7.1. Precondition

Given an integer sequence `a` sorted in **non-decreasing** order:

\[
a_0\le a_1\le\cdots\le a_{n-1}.
\]

We need the first position containing `x`, or `-1` when absent. The sorted condition is a critical **precondition**: if omitted, discarding half the interval at each step can fail.

### 7.2. Code with Progress in Every Branch

~~~python
def tim_nhi_phan_dau_tien(a: list[int], x: int) -> int:
    # Precondition: a is sorted in non-decreasing order.
    left, right = 0, len(a)      # Half-open interval [left, right)

    while left < right:
        mid = (left + right) // 2

        if a[mid] < x:
            left = mid + 1
        else:
            right = mid

    if left < len(a) and a[left] == x:
        return left
    return -1


print(tim_nhi_phan_dau_tien([1, 1, 3, 5], 1))  # 0
print(tim_nhi_phan_dau_tien([1, 1, 3, 5], 2))  # -1
print(tim_nhi_phan_dau_tien([], 9))            # -1
~~~

**Points to note:** `right=len(a)` and the search interval is **half-open** `[left, right)`. When `a[mid] >= x` occurs, we set `right=mid` because `mid` itself might be the first index sought; the other branch uses `left=mid+1` because every element up through `mid` is too small.

### 7.3. Lower-Bound Position Invariant

During the search, two properties are maintained:

\[
\forall i<left:\quad a[i]<x,
\]

\[
\forall i\ge right,\ i<n:\quad a[i]\ge x.
\]

In other words, all elements before `left` are definitely too small, and all elements from `right` onward are definitely not less than `x`. The first position with value \(\ge x\), if any, lies within `[left, right]` when considering insertion position; the algorithm narrows the undecided interval `[left, right)`.

At the end, `left == right` and that position is the **lower bound**: the first index with an element \(\ge x\), or `n` if no such element exists. Checking `a[left] == x` then determines whether the target was truly found.

### 7.4. Proving Termination

Choose the decreasing quantity:

\[
V=right-left\in\mathbb{N}.
\]

When the loop continues, `left < right` and:

\[
left\le mid<right.
\]

- If `a[mid] < x`, we set `left' = mid+1 > left`, decreasing `V`.
- If `a[mid] >= x`, we set `right' = mid < right`, also decreasing `V`.

The bounds always stay within `0 ≤ left ≤ right ≤ n`. Thus `V` is non-negative and strictly decreases on every pass, so the loop must terminate.

Each iteration eliminates roughly half the candidates; core time is `O(log(n+1))`, auxiliary space `O(1)`. If every call must also validate sortedness by scanning the entire sequence, **total time including validation** is `O(n)`. Whether to re-check or trust the input contract must be stated explicitly at the caller boundary.

### 7.5. Three Mistakes That Easily Break Correctness or Termination

| Mistake | Consequence |
|---|---|
| Using `left=mid` in the left-half elimination branch | Interval length may fail to shrink; infinite loop |
| Confusing `[left,right)` with `[left,right]` | Easy out-of-bounds access, missed elements, or wrong boundary updates |
| Assuming sortedness without enforcing the precondition | Algorithm may return wrong answers even though it terminates |

**Lesson:** correctness, termination, and efficiency must each be verified separately, even though they sometimes share invariants and `right-left` for reasoning.

## 8. Example 3: Euclid's Algorithm and Provable Termination

Euclid's algorithm computes the **greatest common divisor** (GCD) of two integers. It is a clear example of how a transformation simultaneously preserves the answer and shrinks a progress measure.

### 8.1. Input Domain and Output

Choose the precondition:

\[
a,b\in\mathbb{Z},\qquad a\ge0,\ b\ge0,\ a+b>0.
\]

This permits one number to be 0 while excluding `(0,0)`, since under this specification we accept only pairs with at least one positive number. The output is the largest positive integer dividing both `a` and `b`.

### 8.2. Implementation Code

~~~python
def uoc_chung_lon_nhat(a: int, b: int) -> int:
    if type(a) is not int or type(b) is not int:
        raise TypeError("a, b must be integers")
    if a < 0 or b < 0 or a + b == 0:
        raise ValueError("a, b must be non-negative and not both 0")

    while b != 0:
        a, b = b, a % b

    return a


print(uoc_chung_lon_nhat(252, 105))  # 21
print(uoc_chung_lon_nhat(0, 15))     # 15
~~~

State sequence for `(252, 105)`:

| Pass | `a` before loop | `b` before loop | `a % b` | Pair after update |
|---:|---:|---:|---:|---|
| 1 | 252 | 105 | 42 | (105, 42) |
| 2 | 105 | 42 | 21 | (42, 21) |
| 3 | 42 | 21 | 0 | (21, 0) |

When `b=0`, the loop terminates and the algorithm returns `21`.

### 8.3. Correctness Invariant

The key arithmetic property is:

\[
\gcd(a,b)=\gcd(b,a\bmod b),\qquad b>0.
\]

Because every common divisor of `a` and `b` is also a divisor of `a-kb`, the set of common divisors does not change when replacing `a` with the remainder of dividing by `b`. Hence each update preserves the GCD of the original pair.

When `b=0` and `a>0`, we have:

\[
\gcd(a,0)=a.
\]

Thus the returned value is the desired GCD.

### 8.4. Decreasing Quantity and Termination

When `b>0` and `a,b` are non-negative, the remainder `r=a%b` satisfies:

\[
0\le r<b.
\]

Each iteration updates `b'=r`. Choose the **decreasing quantity** `V=b`, a non-negative integer. If the loop continues, then `b>0`, and after the pass `b'<b`. There is no infinite strictly decreasing sequence of non-negative integers, so the algorithm definitely terminates.

The strength of this proof is that **we do not need to know the exact iteration count**: we only need a decreasing measure on a well-founded set.

### 8.5. Computational Efficiency

In a model treating modulo division on machine integers as one basic operation, Euclid's algorithm takes `O(log(min(a,b)+1))` iterations for `a,b>0` and uses `O(1)` auxiliary storage cells. If one operand is 0, it stops immediately or after one pass, depending on input order.

For integers with thousands of bits, modulo division does **not** actually have constant cost; when analyzing by **number of input bits**, big-integer arithmetic cost must be factored in. The conclusion “Euclid is efficient” holds in many applications, though the exact precision of the analysis depends on the chosen cost model.

## 9. Recursion: Base Cases and Depth Must Make Progress

In a **recursive** algorithm, a procedure calls itself or calls another procedure leading back to itself. Termination does not lie only in loops; we must check whether **recursive calls** progress toward a base case.

### 9.1. Factorial Example

For a non-negative integer \(n\):

\[
n!=
\begin{cases}
1,&n=0,\\
n(n-1)!,&n>0.
\end{cases}
\]

~~~python
def giai_thua(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    if n == 0:
        return 1

    return n * giai_thua(n - 1)


print(giai_thua(5))  # 120
~~~

**Definiteness:** condition `n==0` picks the base branch, while `n>0` makes exactly one call `giai_thua(n-1)`.

**Correctness:** by induction on `n`. Case `n=0` returns 1 by definition. If `giai_thua(n-1)=(n-1)!`, the call with `n>0` returns `n*(n-1)!=n!`.

**Termination:** the quantity `V=n` is a non-negative integer decreasing by one on each recursive call when `n>0`, so it will reach `0`.

**Execution limitations:** Python has a recursion depth limit; for excessively large `n`, the function can raise `RecursionError` **before reaching the base case**. Proving termination in a mathematical model does not automatically guarantee success in an environment with finite memory and stack. For large inputs, using a loop is often more practical.

### 9.2. Having a Base Case Yet Recursion Makes No Progress

~~~python
def sai(n: int) -> int:
    if n == 0:
        return 0
    return 1 + sai(n)        # Recurses with same n: no progress
~~~

For `n>0`, the base case exists in code yet is never reached. In a stack-limited environment, the program may stop due to stack overflow; that is not successful termination per specification.

Fixing it to `sai(n-1)` only guarantees progress toward 0 if the domain `n>=0` has been defined. For negative numbers, calling `n-1` moves farther away from 0.

### 9.3. Multiple Parameters and Lexicographic Decreasing Measures

Not every algorithm has a single simple decreasing variable. One can use:

- The sum of remaining sizes, if always non-negative and decreasing.
- The number of unvisited vertices in a finite graph.
- The size of an unprocessed data structure.
- **A multi-component tuple** with **lexicographic order**, such as \((k,n)\), if it can be proved each step decreases under a relation with no infinite descending chains.

For graph traversal algorithms, a `visited` set prevents looping infinitely around cycles. If each vertex is queued/processed at most once in a finite graph, the number of unvisited vertices shrinks and the algorithm has a basis for termination. Conversely, a traversal that “visits an arbitrary neighbor” without marking can bounce between two vertices forever.

## 10. Wait Loops, External Environments, and Randomized Algorithms

### 10.1. Waiting on a Network Is Not Equivalent to a Constant-Time Operation

Example:

~~~text
Send request to another server.
Wait until a response is received.
Process the received data.
~~~

In real systems, a response might never arrive. If the specification requires “in all cases the system must return control,” a **wait limit** or defined cancellation mechanism is needed.

~~~python
# API pseudocode: "fetch" has a contract supporting timeout.
def tai_du_lieu(fetch, url: str):
    try:
        return fetch(url, timeout_seconds=5)
    except TimeoutError:
        return {"error": "TIMEOUT"}
~~~

**Assumption to verify:** calling `fetch` truly enforces the timeout across the entire operation per its published contract, and the runtime environment can handle timeouts. Simply passing `timeout_seconds=5` does not by itself prove every program stops after exactly 5 seconds; delays can stem from scheduling, DNS, connection setup, or how the library implements timeouts.

### 10.2. Intentionally Continuously Running Servers

A server may use:

~~~python
while True:
    request = await_next_request()
    handle(request)
~~~

If the product requires serving multiple requests until a shutdown signal arrives, an infinite loop **by design** does not mean all algorithms inside are wrong. We must identify which **unit of work** must terminate:

- An individual request must be processed or report an error within its contract.
- A background task can finish, be canceled, or transition to a waiting state.
- The server process lives until asked to stop.
- Resources (connections, memory, files) must be released when a task finishes or is canceled.

Therefore, “every algorithm must `return` after a fixed number of steps” is an oversimplification. Termination conditions must be tied to the **problem**, **input domain**, and **abstraction level** under analysis.

### 10.3. Randomized Algorithms: Certain Termination or Termination with Probability 1?

Consider an algorithm flipping a fair coin independently until the first heads appears. The number of flips \(N\) follows a geometric distribution:

\[
P(N=k)=2^{-k},\qquad k=1,2,\ldots
\]

and:

\[
E[N]=2.
\]

The algorithm terminates **with probability 1**, because:

\[
P(N>k)=2^{-k}\longrightarrow0\quad(k\to\infty).
\]

Yet there is no fixed flip count \(K\) guaranteeing every sequence of random outcomes finishes before \(K\). An infinite sequence of all tails remains a possible sequence in the model, even though it has probability 0 under the measure on infinite sequences. We must distinguish:

- **Terminates on all choice sequences.**
- **Almost-sure termination** (terminates with probability 1).
- **Finite expected step count.**
- **Guaranteed step bound across all runs.**

These four guarantees are not equivalent in every model. For instance, finite expected time implies probability-1 termination for a non-negative time variable in standard models; the converse does not necessarily hold for very heavy-tailed distributions.

### 10.4. Concurrent Scheduling and Fairness

In multi-process or multi-threaded algorithms, a wait loop may only terminate if **another thread gets scheduled and changes state**. Proving progress may require assuming *fair scheduling* or environmental conditions such as “messages are not lost permanently.”

A program using locks can suffer **deadlock**: each thread holds one resource and waits for the other thread's resource. Individual steps may be described precisely, yet the overall program fails to make progress. Thus, definiteness of individual statements **does not automatically guarantee** termination or deadlock avoidance in concurrent systems.

## 11. Evaluating the Three Properties on the Same Problem

Suppose a system has `n` records and needs to find a record by identifier. Several approaches exist:

1. **Linear scan:** inspect each record until found.
2. **Binary search:** applicable when records are sorted by key and index-accessible.
3. **Hash table lookup:** build an index from keys to records, then look up by key.
4. **Scan all permutations:** executable if `n` is small and finite, yet usually extraordinarily inefficient and pointless when just looking up a record.

If the problem requires finding the **first record in original order**, index organization and duplicate-key handling rules must also be specified; one cannot assume every solution yields the same result.

| Approach | Key Condition | Terminates on Valid Input? | Costs to Watch |
|---|---|---|---|
| Linear scan | Finite sequence, definite comparison | Yes, after at most `n` passes | `O(n)` time, `O(1)` auxiliary space |
| Binary search | Sorted sequence, random access | Yes, search interval shrinks | `O(log(n+1))` core time, `O(1)` auxiliary space |
| Hash table | Consistent hash function and equality rule | Yes with appropriate operations and collision policy | Lookup often expected `O(1)`, requires table space and worst-case care |
| Permutation scan | Finite number of cases | Yes if finite enumeration completes | Permutation count can be `n!`, grows very fast |

**Termination is not enough to choose an algorithm.** A solution may finish in finitely many steps yet take time far beyond acceptable limits. Conversely, a solution fast on sample inputs may still be wrong due to missing input conditions or non-termination on a rare branch.

### 11.1. Cost by Input Size or by Internal Step Count?

In complexity analysis, clearly state:

- **Input size measure**: number of elements `n`, number of edges `E`, bit-length of integers, string length…
- **Basic operation**: comparison, array access, machine-integer multiplication, disk read, network message…
- **Analyzed case**: worst, best, average over a distribution, expected for randomized algorithms, or amortized across multiple operations.
- **Resource**: CPU time, auxiliary space, I/O, latency, message count, energy…
- **Preprocessing**: cost of validating data, sorting, indexing, or initial data loading.

For example, with large integers, analyzing Euclid's algorithm by **number of modulo divisions** differs from analyzing total cost of handling numbers with millions of bits. For databases, `O(log n)` comparisons in an index structure do not mean a network query completes in corresponding time if transmission latency or lock contention exists.

### 11.2. How Does Growing Input Size Affect Cost?

The table below illustrates only **step counts by growth function**, not timing measurements on a specific machine:

| `n` | approx. `log₂(n)` | `n` | `n²` | `2ⁿ` |
|---:|---:|---:|---:|---:|
| 10 | 3.32 | 10 | 100 | 1,024 |
| 20 | 4.32 | 20 | 400 | 1,048,576 |
| 30 | 4.91 | 30 | 900 | 1,073,741,824 |

For `n=30`, an algorithm trying all subsets may examine roughly a billion cases, while linear scanning checks about 30 elements. Nevertheless, **the problem model must fit**: binary search cannot solve every subset-search problem. The table merely helps visualize why “finite and theoretically executable” differs from “feasible within practical limits.”

## 12. Process for Checking an Algorithm Before Implementation

When you have an algorithm idea, walk through the following process:

1. **Define the problem:** record valid inputs, outputs, no-result cases, and postconditions.
2. **State the state:** variables, data structures, index bounds, and environmental data that can affect execution.
3. **Write concrete steps:** every branch must have clear conditions; every operation must have an execution contract.
4. **Find an invariant:** what always holds after each processing step? The invariant links current state to the final goal.
5. **Identify termination points:** under what condition does the algorithm stop? Do all cases have an appropriate exit path?
6. **Propose a decreasing quantity:** can we pick remaining elements, interval width, unvisited vertices, or a well-founded parameter tuple?
7. **Check every branch:** if at least one looping branch fails to decrease the quantity, termination cannot yet be concluded.
8. **Prove the postcondition:** when the loop exits or returns early, why is the result correct?
9. **Analyze costs:** identify input size, step count, memory, and environmental costs.
10. **Test counterexamples:** test empty, single-element, all-equal, no-answer, large data, and rare branches.

The reasoning flow can be illustrated as:

~~~text
Problem specification
      |
      v
Define state, individual steps, and branches
      |
      v
Is every step meaningful and executable?
      | No -> clarify or replace with a contracted subroutine
      v Yes
Is the invariant preserved?
      | No -> fix transformation or condition
      v Yes
Does the quantity decrease on every loop pass?
      | No -> find counterexample or redesign
      v Yes
At termination, does the postcondition hold?
      | No -> fix return condition
      v Yes
Analyze time, memory, I/O, and boundary tests
~~~

**Note:** This workflow is a reasoning framework, not an automated algorithm capable of proving every program. For arbitrary programs, the **halting problem** has no general algorithm that decides accurately whether every program terminates on every input. Therefore, proofs rely on structure, bounded problem domains, subroutine specifications, static analysis, or targeted case checks.

## 13. Pitfalls That Prevent Progress or Termination

### 13.1. Counting Down in the Wrong Input Domain

~~~python
while n != 0:
    n -= 1
~~~

For `n<0` in an unbounded integer model, `n` moves away from 0. Fix this by specifying and validating the domain `n≥0`, or choosing an update condition/rule appropriate for negative numbers.

### 13.2. Updating a Boundary Without Eliminating Candidates

~~~python
mid = (left + right) // 2
left = mid               # left might not increase
~~~

When `right=left+1`, `mid=left`. If the loop condition still holds, the assignment above does not shrink the interval. One must check using **invariants** and **decreasing quantities**, not just glance at the assignment statement.

### 13.3. Floating-Point Equality as a Termination Condition

~~~python
x = 0.0
while x != 1.0:
    x += 0.1     # Not guaranteed to equal exactly 1.0 in binary64
~~~

Because `0.1` is not represented exactly in finite binary, repeated addition may overshoot 1 without **ever equaling exactly 1**, preventing the loop from reaching its termination condition. One should not rely on exact equality with an accumulated floating-point value without proof.

If the requirement is to **execute exactly 10 steps**:

~~~python
x = 0.0
for _ in range(10):
    x += 0.1
~~~

If the requirement is to **approach a threshold**, one can use `x < 1.0` with progress assumptions or combine a tolerance with an iteration limit. A difference-based stopping condition must specify rules for `NaN`, infinity, stagnation (value stops changing due to rounding), and maximum iterations if regaining control must be guaranteed.

### 13.4. Integer Overflow and Decreasing Quantities

A program using fixed-width integer types can overflow when adding indices or counters. Then “variable increases by 1” mathematically may no longer hold in machine arithmetic; the value can wrap to another range or raise an error depending on language and configuration.

For instance, `mid=(left+right)//2` can overflow when `left+right` is too large in a language with fixed-width integers. One way to avoid directly adding non-negative bounds is:

~~~text
mid = left + (right - left) // 2
~~~

One must still ensure `right-left` and other operations do not overflow, or choose an appropriate numeric type. A decreasing-quantity proof always rests on the **actual arithmetic of the implementation model**, not ideal algebra alone.

### 13.5. Graph Traversal Without Marking State

If a graph has an undirected edge `A—B`, an algorithm saying “at each vertex visit a neighbor” could walk `A→B→A→B→…` forever. For DFS/BFS on finite graphs, a `visited` set ensures a vertex is not processed infinitely many times; one must verify the exact **marking timing** to avoid enqueuing the same vertex repeatedly.

### 13.6. Calling Subroutines Without Guarantees

If a step is “wait for lock,” “read from network,” “wait for user input,” or “call external API,” ask:

- Can the subroutine wait forever?
- Are there timeouts, cancellations, bounded retries, or error responses?
- If retrying, does each attempt guarantee progress or only probabilistic success?
- If termination occurs on exception, are resources released?

One cannot prove the whole algorithm terminates merely by proving an outer loop decreases, if **an inner call may never return**.

### 13.7. Concurrent Data Mutation Mid-Execution

Suppose an algorithm captures `n=len(a)` at the start while another thread continually appends elements to the same structure. The rule “`n-i` elements remain unexamined” may no longer reflect the current data. One must specify that the algorithm operates on a **fixed snapshot**, lock the data, or adopt event-stream semantics whose termination conditions are defined separately.

A data structure mutating over time can also break an **invariant** even when operations on individual elements are completely well-defined.

## 14. Connections to Real Programs and Systems

### 14.1. Operating Systems: One Task Terminates While the Scheduler Continues

An operating system maintains many processes and threads. A **processing task** may terminate once its computation finishes, while the OS scheduler continues dispatching CPU to new tasks.

At the task level, specify:

- What inputs and validity conditions does the task receive?
- How long may it wait on files, locks, data, or external signals?
- When canceled, does it release resources?
- If it stops due to error, is the error outcome recorded consistently?
- Is there any risk of race conditions or circular waits causing deadlock?

A task summing elements of a finite list may have its addition count bounded by list length. Yet **real wall-clock time** can be substantially longer if the thread is preempted, the OS is overloaded, or memory is swapped to disk. Hence distinguish operation count, CPU time, and actual wait time.

### 14.2. Networking: Retries, Timeouts, and Progress Conditions

A data-fetching workflow may look like:

~~~text
for attempt = 1..MAX_ATTEMPTS:
    send request with specified timeout
    if valid response received: return data
    if retryable error encountered: continue
return retry-exhausted error
~~~

**Termination condition:** attempt count is bounded by `MAX_ATTEMPTS` and each network call must have a contract not to wait indefinitely. If **backoff** is used between attempts, sleep durations must also be finite and appropriately bounded.

**Correctness:** return success only if data passes validation, otherwise return a clear error. If the network request has side effects (creating orders, payments), retrying also needs duplicate handling such as an **idempotency key**; stopping on time does not by itself prevent creating two transactions.

**Efficiency:** increasing attempts can increase success probability, yet also consumes connections, server resources, and adds latency. Total cost and maximum duration must be weighed against product specifications.

### 14.3. Databases: Queries with Clear Execution Plans

A query such as:

~~~sql
SELECT user_id
FROM users
WHERE status = 'ACTIVE';
~~~

has a clear goal: return `user_id`s matching the condition. Yet efficiency depends on indexes, statistics, table size, memory, and the DBMS's chosen execution plan.

The executability of a query does not mean it answers quickly on a billion-row table. Meanwhile, tasks waiting on locks or resources can drag on; applications must decide wait timeouts, query cancellation, and error responses.

For **recursive queries**, check termination conditions. For instance, finding nodes reachable from a root in a graph with cycles: if expansion keeps re-adding previously seen nodes without control, a recursive query can generate infinitely many expansion steps in the model. Using a visited set, appropriate deduplication, or depth limits must match the specification, rather than placing an arbitrary cap and treating the result as complete.

### 14.4. Distributed Systems: Consistency, Progress, and Failure

In a distributed algorithm, “the next step” depends on received messages and states across multiple machines. A protocol may have completely clear local transition rules, yet progress still depends on the network, scheduling, or whether machines fail.

Distinguish:

- **Safety:** something bad **never happens**, e.g., two nodes are never simultaneously confirmed as the sole owner under the same contract condition.
- **Liveness:** something good **eventually happens**, e.g., a valid request is eventually processed under stated assumptions.

A procedure can preserve safety by waiting indefinitely when disconnected, yet fail liveness requirements. Conversely, allowing immediate processing without coordination can finish quickly yet violate consistency. Which guarantees are needed must be stated in the **protocol specification and environment assumptions**.

## 15. Practice Exercises with Guided Solutions

### Exercise 1 — Fixing Ambiguous Instructions

A student proposes:

~~~text
Find an approximate value in the array.
If not done searching, try again.
When reasonable, return it.
~~~

**Requirement:** Identify at least four unspecified aspects and rewrite into a well-defined procedure.

**Solution guide:** Must define what “approximate” means (exact equality, absolute error, or relative error), element inspection order, how state changes on retry, end-of-data condition, and return value when not found. For exact equality search on a finite sequence, one can choose: iterate index upward from 0, compare each element to target, return first matching index, return `-1` at end of sequence.

### Exercise 2 — Does Countdown Terminate?

Given:

~~~python
def countdown(n):
    while n != 0:
        n -= 1
    return n
~~~

**Requirement:** Does the function terminate for all integers? Choose a sufficient precondition and a decreasing quantity.

**Solution guide:** Does not terminate on negative integers in an unbounded integer model. Choose `n≥0`. When `n>0`, `V=n` is a non-negative integer decreasing by 1. After finitely many steps, `n=0`, and the function returns 0. In fixed-width integer types, separate overflow rules must be examined.

### Exercise 3 — Binary Search Counterexample

A version uses:

~~~python
while left < right:
    mid = (left + right) // 2
    if a[mid] < x:
        left = mid
    else:
        right = mid
~~~

**Requirement:** Give a concrete input that causes an infinite loop and fix the update statement.

**Solution guide:** With `a=[1,3]`, `x=2`, after the first pass `left=0,right=1`; then `mid=0` and the `left=mid` branch fails to shrink `right-left`. Fix to `left=mid+1`. After fixing, the half-open search interval strictly shrinks in both branches.

### Exercise 4 — Proving Euclid Terminates

Assume `a,b` are non-negative integers, `b>0`. Each pass uses the update:

\[
(a,b)\leftarrow(b,a\bmod b).
\]

**Requirement:** Identify the invariant and decreasing quantity.

**Solution guide:** The invariant is that `gcd(a,b)` remains unchanged on every pass. The decreasing quantity is `b`; the remainder satisfies `0≤a%b<b`, so `b` strictly decreases. When `b=0`, return `a`, which is the GCD of the initial pair.

### Exercise 5 — Recursion Without Progress

Given:

~~~python
def f(n):
    if n == 0:
        return 0
    return 1 + f(n)
~~~

**Requirement:** Why does the function have a base case yet fail to complete? How to fix it for the domain `n≥0`?

**Solution guide:** The call `f(n)` does not change the parameter, so it never approaches `0`. Replace with `f(n-1)`. Then `n` decreases on each call; case `n=0` terminates. In Python, the recursion depth limit still needs consideration.

### Exercise 6 — Proof by Invariant

Given sequence `a=[7,3,7,2]` and target `x=7`. The algorithm scans left to right and returns upon finding a match.

**Requirement:** Why must the result be `0`, not `2`? Write the invariant used.

**Solution guide:** Before inspecting index `i`, no index `j<i` contains `x` (had it been encountered, the algorithm would have already returned). At `i=0`, it returns immediately. The invariant guarantees the returned index is **first**; together with terminating after at most the sequence length, we have both correctness and termination.

### Exercise 7 — Efficiency or Termination?

Two algorithms correctly solve the same finite problem:

- A always uses at most \(3n+2\) operations.
- B uses roughly \(2^n\) operations.

**Requirement:** Can we conclude both terminate for each finite `n`? Which algorithm has better growth efficiency?

**Solution guide:** If every operation terminates finitely and the actual step counts match the descriptions above, both terminate for all finite `n`. A has linear complexity `O(n)`, B has exponential complexity `O(2^n)`; in asymptotic growth, A is far more efficient. From these figures alone, exact runtime at specific `n` cannot be deduced because per-operation constant costs are unknown.

### Exercise 8 — Termination of Two Nested Loops

Given non-negative integers `n,m`:

~~~python
i = 0
while i < n:
    j = 0
    while j < m:
        process(i, j)
        j += 1
    i += 1
~~~

**Requirement:** Show why the loop control terminates and the cost in a model where each `process` call takes constant time.

**Solution guide:** The inner loop has decreasing quantity `m-j`, decreasing to 0 for each `i`. The outer loop has decreasing quantity `n-i`, decreasing each time the inner loop finishes. The lexicographic pair `(n-i, m-j)` can also be used if control steps are modeled appropriately. There are exactly `n*m` calls to `process`, so processing cost is `Θ(nm)`, plus control overhead `O(n+1)`. When `m=0` there are no `process` calls, yet the outer loop still runs `n` iterations. Termination of the entire code also depends on **`process` returning**.

### Exercise 9 — Floating-Point Termination Condition

Given:

~~~python
x = 0.0
while x != 1.0:
    x += 0.1
~~~

**Requirement:** Why is this unreliable? Rewrite if the goal is simply to perform 10 addition steps.

**Solution guide:** `0.1` is not represented exactly in standard binary64; repeated addition does not necessarily produce a value exactly equal to `1.0`. Use `for _ in range(10): x += 0.1` if exactly ten steps are desired. If finding a point near a threshold is required, tolerance, stopping condition, and maximum iteration count must be defined per specification.

### Exercise 10 — Continuously Running Server

An application runs:

~~~text
while service_is_running:
    request = receive()
    handle(request)
~~~

**Requirement:** Can this immediately be called a “non-terminating algorithm” bug? At what level should it be analyzed?

**Solution guide:** Not necessarily. A server process can be designed to run until requested to stop. One must check the per-request contract: how `receive` waits, whether `handle` finishes or reports errors by deadline, and whether the shutdown mechanism works. Running a long-lived service differs from letting a single request fall into an infinite loop.

### Exercise 11 — Random Flips Until Success

Flip a fair coin independently until heads appears for the first time.

**Requirement:** Is there a fixed flip bound `K` guaranteeing all runs stop before `K`? What does “terminates with probability 1” mean?

**Solution guide:** No fixed `K` guarantees certainty: one can still observe `K` consecutive tails with probability \(2^{-K}>0\). However, the probability of not having terminated after `K` flips is \(2^{-K}\to0\) as `K\to\infty`; thus the algorithm terminates with probability 1. Probabilistic guarantees differ from a deterministic step bound for all outcome sequences.

### Exercise 12 — When Is Testing Enough and When Is Proof Needed?

A team runs one million test cases on binary search and all pass.

**Requirement:** Does that prove the algorithm terminates on **every** finite sorted sequence?

**Solution guide:** No. Testing can catch counterexamples yet covers only the executed inputs, not all sizes and values. Proving termination can use `V=right-left`: with a half-open interval and both correct updates, `V` is a non-negative integer strictly decreasing while looping. Boundary testing, randomized testing, and proofs complement each other.

## 16. Key Takeaways and Checklist

A reliable algorithm must answer all three questions:

- **What is the next step?** Each operation has exact conditions and meaning based on the data and state under consideration.
- **Is the step feasible and at what cost?** Operations have finite execution mechanisms; resource growth with input size is clearly analyzed.
- **Why does it terminate?** Every loop or recursive call must have provable progress, or system requirements must clearly define wait/cancellation mechanisms when progress depends on the environment.

Checklist when reading or writing an algorithm:

- [ ] Have the **valid input domain** and **postconditions** been clearly written?
- [ ] Are all steps, branches, comparisons, and updates **free of ambiguity**?
- [ ] Can each operation be executed in the computational model being used?
- [ ] Is there an **invariant** linking state to the correct result?
- [ ] Is there a defined **termination condition** and a **decreasing quantity** in every loop branch?
- [ ] For recursion, do all calls move closer to a **base case**?
- [ ] Have empty, single-element, duplicate, not-found, large-number, and invalid-data cases been checked?
- [ ] Do external operations have appropriate timeouts, cancellation, retries, or environmental assumptions?
- [ ] Do time and space costs include preprocessing and actual operations that must be counted?
- [ ] Have **termination**, **correctness**, and **efficiency** been distinguished?
- [ ] If randomness or multithreading is used, are assumptions about randomness and scheduling stated?
- [ ] If the program is long-running, has the **unit of work that must terminate** been identified?

Definiteness turns an idea into understandable, verifiable steps. Effectiveness ensures each step has a way to proceed; efficiency analysis tells whether the procedure fits resource constraints. Termination conditions and progress proofs ensure the algorithm **is capable of completing its committed work**. Together with specifications and correctness, these three perspectives form the foundation for designing algorithms and building software whose behavior is predictable, testable, and maintainable.
