# Loop invariants: initialization, maintenance, and termination

When proving that an algorithm with a loop is correct, we need to explain why iterations do not lose necessary information and why the final state yields the required result. A **loop invariant** is the tool for making that argument. It is a proposition about the program's state that always holds at a designated point in each iteration.

The classic proof method consists of three steps: **initialization**, **maintenance**, and **termination**. Initialization confirms that the proposition holds before the first iteration; maintenance proves that each iteration preserves the proposition; termination combines the proposition with the stopping condition to deduce the postcondition. One must distinguish the termination step in an invariant proof from proving that the loop actually halts: to prove that the program always terminates, we also need a termination argument, usually using a strictly decreasing variant quantity.

This lesson belongs to the module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, where learners analyze the correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The broader scope also combines lower bounds, computational hardness, parallel algorithms, I/O costs, and empirical measurement to evaluate solutions by input scale. In this lesson, we focus on a foundation of correctness proofs: constructing an invariant from the specification, proving each obligation, applying it to summation and search, and recognizing common mistakes.

## 1. What is a loop invariant?

A loop invariant is a logical proposition about the variables and data of a program, chosen so that it holds at a fixed point in the loop construct and continues to hold in subsequent iterations.

The fixed point is commonly chosen as the **start of each iteration**, right before checking the condition or right after the condition is confirmed true. One may also choose the end of the iteration, provided the point is clearly defined and used consistently across all three proof steps.

For example, consider the pseudocode:

~~~text
i = 0
while i < n:
    process(A[i])
    i = i + 1
~~~

A suitable invariant at the start of each iteration is:

- `0 ≤ i ≤ n`;
- every element with index smaller than `i` has been processed.

This proposition expresses more information than “i increases”. It links the control state to the completed portion of the work. When the loop stops, condition `i < n` is false; combined with `i ≤ n`, we deduce `i = n`. Because every element with index smaller than `i` has been processed, all `n` elements have been processed.

A good invariant usually connects three things:

1. The current state of variables.
2. The portion of data or work already processed.
3. The portion of data or work remaining.

An invariant does not have to be a named variable in the program. It is a proposition stated and proved by the analyst.

## 2. Three steps of an invariant proof

Suppose a loop has the form:

~~~text
while B:
    S
~~~

Where `B` is the loop condition and `S` is the loop body. We choose a proposition `I` as the invariant at the start of each iteration.

### 2.1. Initialization

Prove that `I` holds before the first iteration.

At this point, the program has just performed variable initialization. We substitute the initial values into proposition `I` and check whether the proposition holds.

For example, with:

~~~text
i = 0
count = 0
while i < n:
    count = count + 1
    i = i + 1
~~~

The proposition “`count = i` and `0 ≤ i ≤ n`” holds right before the first iteration if `n ≥ 0`, since `count = 0`, `i = 0`.

If the proposition does not hold in the initial state, it cannot be an invariant for the chosen checkpoint. One must adjust the proposition, change the checkpoint, or review the algorithm's initialization.

### 2.2. Maintenance

Prove that if `I` holds at the start of an iteration and condition `B` holds, then after executing body `S`, `I` still holds at the start of the next iteration.

The proof obligation can be written as:

\[
I \land B \land \text{loop body executes}
\quad\Longrightarrow\quad
I'
\]

Where `I'` is proposition `I` after the variables are updated. When proving, one must follow the exact execution order of statements and pay attention to the old and new values of each variable.

For example, with the counting loop above, assume at the start of the current iteration `count = i` and `i < n`. The loop body increments both `count` and `i` by 1. After the update:

\[
count' = count + 1 = i + 1 = i'.
\]

Hence `count' = i'`. Also since `i < n` and `i` is an integer, `i' = i + 1 ≤ n`; the lower bound still holds. The invariant is maintained.

There is no need to prove that every variable keeps the same value. An invariant usually allows the state to change, as long as the stated relationship among variables still holds.

### 2.3. Termination condition

In the three-step presentation of an invariant proof, “termination” means: **if the loop has stopped, the invariant combined with the stopping condition must be sufficient to deduce the postcondition to be proved**.

When the loop `while B` stops, condition `B` is false, meaning `¬B` is true. We have:

\[
I \land \neg B \quad\Longrightarrow\quad Q,
\]

where `Q` is the postcondition of the algorithm.

For example, if the invariant states that every element before index `i` has been processed and `0 ≤ i ≤ n`, and the loop condition is `i < n`, then when the loop stops we have `i ≥ n`. The two relations `i ≤ n` and `i ≥ n` yield `i = n`. Thus, every element from `0` to `n - 1` has been processed.

This step only reasons about the state when the loop stops. It does not by itself prove that the loop surely stops after finitely many iterations. We need a separate termination argument, presented in Section 4.

## 3. How to construct a useful invariant

The hardest part is usually not checking the three steps, but finding a strong enough proposition. One can start from the postcondition and ask: “In the middle of the process, what part of the final result is already true?”

A practical procedure:

1. **Write the postcondition first.** State precisely what must hold when the algorithm finishes.
2. **Identify the processed part.** For example, a prefix of the array, a segment of the sequence, a number of chosen elements, or a partial sum.
3. **Express the relationship with the current state.** Use indices, counters, temporary sums, element sets, or data structures to describe the processed part.
4. **Check the initial state.** The invariant must hold immediately after initialization.
5. **Check a general iteration.** Assume the invariant holds and the loop condition holds; after the loop body, does the proposition still hold?
6. **Check upon stopping.** Is combining the invariant with the negated loop condition enough to deduce the postcondition?
7. **Add value domains and boundary conditions.** Pay attention to empty input, single element, start/end indices, and early return cases.

An invariant that is too weak may hold on every iteration yet be insufficient to prove the result. For example, the proposition “`i` is non-negative” can be maintained, yet upon termination it does not tell which elements were processed. The invariant needs to capture meaningful progress toward the postcondition.

Conversely, there is no need to put every detail of the program into the invariant. Only select the relations necessary to prove correctness.

## 4. Distinguishing invariant proofs from loop termination proofs

Two different questions need to be answered:

- **Partial correctness:** if the loop terminates, does the result satisfy the postcondition?
- **Total correctness:** does the loop terminate for every valid input, and does the result upon termination satisfy the postcondition?

The three steps—initialization, maintenance, and reasoning at termination—prove partial correctness. For total correctness, one must also prove that the loop terminates.

A common approach is using a **variant** (or loop variant). This is a quantity that:

- Takes values in a well-ordered set, usually the non-negative integers.
- Is defined at each iteration.
- Strictly decreases after each iteration.
- Cannot decrease infinitely in that value set.

Example:

~~~text
i = n
while i > 0:
    i = i - 1
~~~

We can choose `i` as the variant. Each iteration starts when `i > 0`, so `i` is a positive integer. After the loop body, `i` decreases by 1 and remains non-negative. There is no infinite strictly decreasing sequence of non-negative integers, so the loop must stop.

For a halving loop:

~~~text
m = n
while m > 1:
    m = floor(m / 2)
~~~

If `m` is a positive integer, each iteration strictly decreases `m` when `m > 1`, and `m` is non-negative. The loop stops after finitely many iterations. To prove the number of iterations is \(O(\log n)\), we further analyze the relation between `m` and the initial value; proving strict decrease alone does not give an iteration count bound.

An invariant and a variant can be used together in a single proof, yet they serve two distinct purposes: the invariant preserves information to prove the result; the variant proves the process does not run forever.

## 5. Complete example: summing from 1 to n

Consider the problem of computing:

\[
S = 1 + 2 + \cdots + n
\]

where `n` is a non-negative integer. We use the loop:

~~~text
SUM-TO-N(n):
    s = 0
    i = 1
    while i <= n:
        s = s + i
        i = i + 1
    return s
~~~

### 5.1. Specification

- Precondition: \(n \ge 0\), `n` is an integer.
- Postcondition: the program returns \(\sum_{k=1}^{n} k\), with the empty sum equaling 0 when `n = 0`.

We choose the invariant at the start of each iteration:

\[
\boxed{
1 \le i \le n+1
\quad\land\quad
s=\sum_{k=1}^{i-1}k
}
\]

Meaning: `i` is the next number to add, while `s` already holds the sum of numbers from 1 to `i - 1`.

### 5.2. Initialization

Before the first iteration, the program sets `s = 0` and `i = 1`.

We have:

\[
1 \le 1 \le n+1
\]

since \(n \ge 0\), and:

\[
s=0=\sum_{k=1}^{0}k.
\]

Thus the invariant holds before the first iteration, even when `n = 0`.

### 5.3. Maintenance

Assume the invariant holds at the start of an iteration and condition `i <= n` holds.

By the invariant:

\[
s=\sum_{k=1}^{i-1}k.
\]

The loop body performs two updates in order:

\[
s'=s+i
=\sum_{k=1}^{i-1}k+i
=\sum_{k=1}^{i}k,
\]

then:

\[
i'=i+1.
\]

Substituting \(i=i'-1\) into the expression for `s'`:

\[
s'=\sum_{k=1}^{i'-1}k.
\]

Since the iteration runs when `i <= n`, we have \(i'=i+1\le n+1\). Also \(i'\ge2\), so \(1\le i'\le n+1\).

Therefore the invariant holds at the start of the next iteration.

### 5.4. Deriving the postcondition when the loop stops

The loop stops when condition `i <= n` is false, i.e., \(i>n\). The invariant still gives \(i\le n+1\). Because `i` and `n` are integers:

\[
i=n+1.
\]

Substituting into the sum part of the invariant:

\[
s=\sum_{k=1}^{i-1}k
=\sum_{k=1}^{n}k.
\]

This is precisely the postcondition. When `n = 0`, the loop does not run, `i = 1 = n + 1` and `s = 0`, so the empty-sum case is also correct.

### 5.5. Proving the loop stops

Choose the variant:

\[
V=n-i+1.
\]

At the start of an iteration, condition `i <= n` gives \(V\ge1\). After the loop body, `i` increases by 1 so:

\[
V'=n-(i+1)+1=V-1.
\]

The variant is a non-negative integer while the loop is running and decreases by 1 after each iteration. Therefore the loop stops after finitely many iterations.

### 5.6. Cost analysis

The loop executes exact `n` iterations when `n > 0`, and 0 iterations when `n = 0`. Each iteration takes a constant number of operations, so the time is \(\Theta(n+1)\), usually written \(\Theta(n)\) as `n` grows. The algorithm only uses a few auxiliary variables, so auxiliary memory is \(\Theta(1)\).

This example shows that a complete proof can consist of three separate parts: proving the invariant, using the invariant to deduce the postcondition, and proving termination.

## 6. Example: linear search

Given array `A` of `n` elements and target value `x`. The algorithm returns the first position containing `x`, or `-1` if absent:

~~~text
LINEAR-SEARCH(A, x):
    i = 0
    while i < n:
        if A[i] == x:
            return i
        i = i + 1
    return -1
~~~

Choose the invariant at the start of each iteration:

\[
0\le i\le n
\quad\land\quad
\forall j,\ 0\le j<i \Rightarrow A[j]\ne x.
\]

The proposition states that every position before `i` has been checked and does not contain `x`.

**Initialization:** before the first iteration, `i = 0`. No index satisfies \(0\le j<0\), so the proposition about the checked prefix holds vacuously; also \(0\le i\le n\).

**Maintenance:** assume the invariant holds and `i < n`. If `A[i] == x`, the program returns `i`; because every position before `i` does not contain `x`, this is the first position. If `A[i] != x`, the program increments `i` by 1. Then every position smaller than the new index has been checked and differs from `x`, so the invariant is maintained.

**Termination:** if the loop finishes normally, condition `i < n` is false. Combined with `i <= n` in the invariant, we get `i = n`. The prefix proposition indicates that every element from `0` to `n - 1` differs from `x`; thus returning `-1` is correct.

**Halting:** a variant can be chosen as `n - i`. While the loop runs, this quantity is a positive integer; each non-returning iteration reduces it by 1. Therefore the loop stops or returns a result early.

Note that the early-return branch must also be proved correct. One cannot only prove the case where the loop runs to the end while neglecting the return path inside the loop body.

## 7. Advanced example: invariant of binary search

Binary search illustrates how an invariant can describe the remaining candidate region. Assume array `A` is sorted in non-decreasing order and we want to find the position of `x`.

Use the half-open index interval `[lo, hi)`, meaning `lo` is included while `hi` is excluded:

~~~text
BINARY-SEARCH(A, x):
    lo = 0
    hi = length(A)
    while lo < hi:
        mid = floor((lo + hi) / 2)
        if A[mid] < x:
            lo = mid + 1
        else:
            hi = mid
    if lo < length(A) and A[lo] == x:
        return lo
    return -1
~~~

A strong invariant, suited to the goal of finding the first position with value at least `x`, is:

- Every index `j < lo` has `A[j] < x`.
- Every index `j >= hi` has `A[j] >= x`.
- \(0\le lo\le hi\le n\).

**Initialization:** `lo = 0`, `hi = n`. Both known regions on either side are empty, so the propositions about them hold; the index bounds also hold.

**Maintenance:** assume `lo < hi`, choose `mid` in the interval `[lo, hi)`. Because the array is sorted:

- If `A[mid] < x`, every element at index at most `mid` is also less than `x`. We can set `lo = mid + 1`, and the new left region still satisfies the invariant.
- If `A[mid] >= x`, every element at index at least `mid` is at least `x`. We can set `hi = mid`, and the new right region still satisfies the invariant.

In both cases, the interval `[lo, hi)` shrinks.

**Termination:** when `lo < hi` is false, we have `lo = hi`. Combining the propositions on both sides, `lo` is the first position from which elements are at least `x`, if such a position exists. Checking `A[lo] == x` determines whether an element equals `x`. If so, `lo` is the first position; if not, `x` does not appear.

**Halting:** choose the interval length `hi - lo` as the variant. It is a non-negative integer and strictly decreases on every iteration when `lo < hi`. Hence the loop stops.

This example shows that an invariant needs to reflect the algorithm's exact structure. Merely stating “`lo` and `hi` lie in the array” does not allow proving that the result is the first position or proving that `x` does not exist.

## 8. Invariants in other loop forms

### 8.1. `for` loops

A `for` loop can usually be converted into an equivalent `while` loop to apply the same proof method. For example:

~~~text
for i = 0 to n - 1:
    body(i)
~~~

can be understood as initializing `i`, checking the condition, executing the body, and updating `i`. The invariant is usually stated at the start of each condition check. One must determine the exact upper-bound semantics of the loop in the language being used: some languages include the final bound, while other constructs exclude the final bound.

### 8.2. Nested loops

For nested loops, one can prove an invariant for the inner loop under the assumption that the outer loop's state is fixed. Then prove that the inner loop completes one unit of work for the outer loop, and use the outer loop's invariant to track overall progress.

For example, when iterating over all index pairs `(i, j)` with `i < j`, the outer loop invariant can state that all pairs belonging to rows before `i` have been examined. The inner loop invariant describes the pairs examined in the current row. Separating the two levels avoids an overly long and hard-to-verify proposition.

### 8.3. Loops with multiple branches

If the loop body has multiple conditional branches, maintenance must be proved for every possible branch. The proof structure is typically:

- Assume the invariant and loop condition hold.
- Analyze the first branch, proving the invariant after the branch still holds.
- Analyze the second branch and remaining branches similarly.
- Conclude the invariant is maintained in all cases.

If a branch returns or raises an error, that behavior must be separately proved consistent with the specification.

## 9. Common proof mistakes

### 9.1. Choosing a true but overly weak proposition

The proposition “index `i` is non-negative” may hold throughout the loop, yet does not indicate which elements have been processed. Upon termination, it is insufficient to deduce the result. Add the relationship between `i` and the completed data portion.

### 9.2. Not specifying when the invariant is evaluated

A proposition may hold at the end of the loop body yet fail at the start of the first iteration. If the checkpoint is moved without adjusting initialization and maintenance, the proof will have a gap. Always state explicitly whether the invariant is evaluated at the start of the iteration, end of the iteration, or at a specific point.

### 9.3. Using the loop condition instead of an invariant

Condition `i < n` only says the loop is still allowed to run. It does not say what work has been completed. The loop condition and the invariant are two different propositions, even though both may appear in the reasoning.

### 9.4. Omitting boundary cases

Check `n = 0`, `n = 1`, empty arrays, first or last elements, and the not-found case. A proof that only holds when `n > 0` cannot be automatically applied to `n = 0`.

### 9.5. Confusing maintenance with termination

Proving that an invariant is maintained does not mean the loop will stop. For instance, an infinitely incrementing loop can still maintain `i >= 0`. A variant or another argument is required to prove termination.

### 9.6. Proving the normal path while forgetting early returns

When the loop body has `return`, `break`, exceptions, or multiple exit paths, each exit path must be checked against the postcondition. Considering only the case where the loop condition becomes false is insufficient.

### 9.7. Ignoring overflow or value ranges

An update may be right over mathematical integers yet wrong over bounded numeric types. When an index, sum, or product can exceed the representable range, data type limits must be placed in the precondition or a safe implementation must be chosen.

## 10. Template for presenting a proof

When writing solutions or technical documents, the following structure can be used:

**Specification**

- Precondition: ...
- Postcondition: ...

**Invariant at the start of each iteration**

\[
I:\quad \text{proposition describing the state and the completed work.}
\]

**Initialization:** Substitute the initial state into `I`; prove `I` holds.

**Maintenance:** Assume `I` holds and the loop condition holds. Examine each statement in the loop body; prove the new state still satisfies `I`.

**Termination:** When the loop stops, the loop condition is false. Combine with `I` to deduce the postcondition.

**Halting:** Choose a variant taking values in a well-ordered set; prove it strictly decreases after each iteration and cannot decrease infinitely.

**Conclusion:** The algorithm stops and returns a result satisfying the specification for every valid input.

This template allows the reader to verify each proof obligation. Merely writing “clearly the loop is correct” gives the reader no way to know which invariant was used, which step preserves it, or how the stopping condition yields the result.

## 11. Self-check exercises

1. For a loop incrementing `i` from 0 to `n`, what invariant can describe that exactly the first `i` elements have been processed?
2. In the algorithm summing from 1 to `n`, why must the invariant relate both `s` and `i`?
3. If a proposition holds before the first iteration and is maintained after each iteration, does that automatically prove the loop terminates? Why?
4. For linear search, state the invariant at the start of an iteration and explain why returning `-1` when `i = n` is valid.
5. In binary search using the half-open interval `[lo, hi)`, what variant proves the loop stops?
6. If a loop has two different update branches, what must be done to prove the invariant is maintained?

**Suggested answers**

1. We can use the proposition `0 ≤ i ≤ n` and “every element with index smaller than `i` has been processed”.
2. `i` indicates the next element to add; `s` must equal the sum of elements visited so far. Just one of the two variables is not enough to describe both progress and result value.
3. No. That proves partial correctness; the loop could still run infinitely. Termination must be proved separately.
4. Every element at a position smaller than `i` differs from `x`, and `0 ≤ i ≤ n`. When `i = n`, the entire array has been checked and no element equals `x`.
5. The interval length `hi - lo`; it is a non-negative integer and strictly decreases on each iteration.
6. Analyze each possible branch and prove that after each branch, the new state still satisfies the invariant.

## 12. Key takeaways

A loop invariant is the bridge between intermediate states and the final result. A good proof states clearly when the invariant is evaluated, proves it holds at initialization, is preserved across every iteration, and is strong enough to deduce the postcondition when the loop condition becomes false. To prove that the algorithm always finishes, add a termination argument, usually via a strictly decreasing variant.

When analyzing an algorithm, start from what must be proved at the output and work backward to find the proposition describing progress. This approach turns checking loops from guesswork into a step-by-step verifiable argument.
