# Role of counterexamples when testing an argument

## Learning objectives

After this lesson, you will be able to:

- Explain why a single valid counterexample is sufficient to refute a universal proposition.
- Distinguish a counterexample for algorithm correctness from an ordinary test case.
- Verify a counterexample against the specification's input domain, precondition, and postcondition.
- Use boundary cases and small inputs to uncover bugs in loops, indices, and inductive arguments.
- Minimize a failing input to locate the root cause.
- Recognize when a single instance is not enough to refute asymptotic, average-case, or probabilistic guarantees.
- Combine counterexamples with proofs and testing to evaluate algorithms systematically.

## 1. What is a counterexample?

An algorithmic argument often contains claims such as:

- The algorithm returns the correct result for every valid input.
- The loop always terminates in at most \(n\) steps.
- Two expressions always have the same value.
- An operation always takes constant time.
- An algorithm has \(O(n\log n)\) running time on every input of size \(n\).

A **counterexample** is a concrete case that satisfies the assumptions of a claim yet makes the conclusion of the claim false. Just one such case suffices to refute a proposition of the form “for all cases”.

For example, the proposition “every odd integer is prime” is refuted by the number 9: 9 is odd yet not prime. There is no need to list all odd numbers to prove the proposition false.

In algorithm analysis, counterexamples play an analogous role. If we claim a sorting algorithm is correct for every integer sequence, finding a single valid sequence on which the algorithm returns a non-ascending result or loses an element suffices to refute that claim.

Counterexamples help us:

1. Uncover omitted assumptions.
2. Find bugs in the algorithm or in the proof.
3. Distinguish what is always true from what holds only in some cases.
4. Identify the actual scope of applicability of a method.
5. Build test suites focused on failure-prone situations.

A counterexample does not automatically show how to fix a bug. It only shows that the current argument is insufficient or the conclusion is wrong. After finding a counterexample, we still need to analyze the cause and either fix the algorithm or narrow the statement.

## 2. Why is one case enough to refute a universal proposition?

Consider a proposition of the form

\[
\forall x\in D,\quad P(x),
\]

meaning property \(P\) is claimed to hold for every element in domain \(D\).

To refute this proposition, we only need to find \(x_0\) such that

\[
x_0\in D
\qquad\text{and}\qquad
P(x_0)=\text{false}.
\]

Then \(x_0\) is a counterexample.

The condition \(x_0\in D\) is crucial. A case lying outside the stipulated input domain cannot refute a guarantee that applies only within that domain.

### Example involving preconditions

Suppose the specification of binary search requires the array to be sorted in ascending order. The correct proposition to check is:

> For every ascending array and every target value, the algorithm returns a valid position if the value appears, and reports not found if the value does not appear.

An unsorted array does not satisfy the precondition. Therefore, feeding an unsorted array and observing the algorithm fail only proves that the algorithm does not fit a broader input domain. It does not refute the specification, which only requires handling sorted arrays.

Conversely, if a binary search implementation fails on a valid ascending array, we have a genuine counterexample to the correctness claim.

### Counterexamples and existential propositions

Not every statement can be refuted by a single isolated case.

- Universal proposition: “Every valid input is processed correctly.” One counterexample refutes the proposition.
- Existential proposition: “There exists at least one input causing the algorithm to return 0.” Another input returning 1 does not refute this proposition.
- Negated universal proposition: “No input satisfies property \(P\).” To refute it, we only need to find one input satisfying \(P\).

Before looking for a counterexample, identify the exact quantifier in the statement: “every”, “some”, “there exists”, “always”, “may”, or “with probability at least”.

## 3. Counterexamples in specification and correctness

An algorithm is considered correct when it meets the specification over the entire stipulated input domain. A specification can be described by:

- **Precondition** \(Pre(x)\): condition the input must satisfy.
- **Algorithm** \(A\): procedure processing the input.
- **Postcondition** \(Post(x,A(x))\): condition the result must satisfy.

A correctness claim has the form

\[
\forall x,\quad
Pre(x)\Rightarrow Post(x,A(x)).
\]

A counterexample to correctness is an input \(x_0\) such that:

\[
Pre(x_0)=\text{true}
\quad\text{but}\quad
Post(x_0,A(x_0))=\text{false}.
\]

An incorrect result is one form of failure. An algorithm can also fail by not terminating when the specification requires termination, or by violating another stipulated safety condition.

### Example: summation loop missing the last element

We want to compute the sum of integers from 1 to \(n\):

\[
S(n)=1+2+\cdots+n=\frac{n(n+1)}{2},
\qquad n\geq 1.
\]

An incorrect implementation might be written as:

~~~text
SUM-INCORRECT(n):
    total = 0
    for i = 1 to n - 1:
        total = total + i
    return total
~~~

The loop stops at \(n-1\), so the actual result is

\[
0+1+\cdots+(n-1)
=\frac{n(n-1)}{2},
\]

not \(\frac{n(n+1)}{2}\).

Choose \(n=1\):

- Precondition \(n\geq 1\) is satisfied.
- The loop does not run.
- The algorithm returns 0.
- The specification requires returning 1.

Therefore, \(n=1\) is a valid counterexample. We do not need to try huge values to uncover an off-by-one error in the loop bound.

If the loop condition is fixed to run from 1 to \(n\), the result matches the formula. However, after fixing, other boundary cases still need to be proved or tested, such as whether the data type is large enough to hold the sum.

## 4. Using counterexamples to check inductive arguments

An inductive proof usually has two parts:

1. **Base case:** prove the proposition holds at the starting value.
2. **Inductive step:** assume the proposition holds at \(n\), and prove it holds at \(n+1\).

If the base case is omitted, the wrong starting domain is chosen, or the inductive step does not actually imply the next case, the conclusion can be wrong.

### An argument that looks plausible yet lacks a base case

Consider the proposition

\[
P(n):\quad
1+2+\cdots+n=\frac{n(n+1)}{2}.
\]

We can prove the inductive step:

Assume

\[
1+2+\cdots+n=\frac{n(n+1)}{2}.
\]

Then,

\[
\begin{aligned}
1+2+\cdots+n+(n+1)
&=\frac{n(n+1)}{2}+(n+1)\\
&=\frac{(n+1)(n+2)}{2}.
\end{aligned}
\]

This is the exact formula for \(P(n+1)\). Yet the inductive step alone does not prove the proposition holds for all \(n\). We still need a base case, such as \(P(1)\):

\[
1=\frac{1(1+1)}{2}=1.
\]

If someone only proves the transition from \(P(n)\) to \(P(n+1)\) without showing a first true case, the argument still lacks an essential part.

Counterexamples can help check the base case. If a formula is claimed for all integers \(n\), try the smallest values in the domain. If the proposition is only claimed for \(n\geq 1\), check \(n=1\); if for \(n\geq 0\), check \(n=0\).

### Do not confuse counterexamples with inductive proofs

A few small values giving right results do not prove a formula holds for all integers. Checking \(n=1,2,3,4\) only confirms four cases. An inductive proof is what establishes the proposition across the entire domain covered by the base case and inductive step.

Conversely, a single valid counterexample can refute a universal conclusion immediately. This asymmetry is why counterexamples are so useful when checking mathematical and algorithmic arguments.

## 5. Counterexamples for loop invariants and boundary conditions

A loop correctness proof usually relies on a **loop invariant**: a property true before the loop and maintained after each iteration. When the loop terminates, the invariant combined with the stopping condition must lead to the postcondition.

There are three questions to check:

- Does the invariant hold before the first iteration?
- If the invariant holds before an iteration, does it still hold after that iteration?
- When the loop stops, are the invariant and stopping condition enough to deduce the required result?

Counterexamples can expose bugs in each step.

### Example: binary search skipping the last element

Suppose an array is sorted in ascending order. An implementation uses two closed bounds \(lo\) and \(hi\), yet writes the loop condition incorrectly:

~~~text
BINARY-SEARCH-INCORRECT(A, target):
    lo = 0
    hi = length(A) - 1

    while lo < hi:
        mid = floor((lo + hi) / 2)

        if A[mid] < target:
            lo = mid + 1
        else if A[mid] > target:
            hi = mid - 1
        else:
            return mid

    return NOT_FOUND
~~~

When \(lo=hi\), there is still exact one position left unchecked. Yet condition \(lo<hi\) makes the loop terminate right then.

Consider the input:

~~~text
A = [1]
target = 1
~~~

The input is valid because the array is ascending. Initially \(lo=0\), \(hi=0\), so the loop does not run and the algorithm returns NOT_FOUND, even though the target value is in the array.

This is a small and valid counterexample. It reveals that the stopping condition fails to process the last candidate. With closed bounds, the condition usually must be \(lo\leq hi\), paired with appropriate bound updates. Another option is using a half-open interval \([lo,hi)\), in which case initialization, loop condition, and updates must all follow the same convention.

This example also shows that an indexing bug may not appear on all data. Single-element arrays, first element, last element, and absent values are usually good candidates for finding counterexamples.

## 6. How to find counterexamples systematically

One should not merely try random data and hope to hit a bug. A deliberate procedure is much more effective.

### Step 1: rewrite the claim precisely

Separate clearly:

- Input domain.
- Preconditions.
- Claimed result or property.
- Stopping condition.
- Resource guarantees, if any.

For example, instead of writing “binary search is always correct”, write: “For every ascending array of \(n\) elements and every value \(k\), the algorithm returns the index of an element equal to \(k\) if it exists, otherwise returning the not-found status.”

The clearer the claim, the clearer the condition for a case to become a counterexample.

### Step 2: identify fragile spots

Focus on places where arguments often rely on implicit assumptions:

- Minimum and maximum values of the domain.
- Empty or single-element arrays.
- Duplicate values.
- Already ascending, descending, or nearly ordered data.
- Elements at the start, middle, or end.
- Rarely executed conditional branches.
- First and last iterations.
- Case where the algorithm finds no result.
- Large values risking overflow or exceeding data type limits.

These are input classes likely to expose boundary bugs, branch bugs, and wrong assumptions.

### Step 3: try small inputs first

Small inputs allow computing the expected result by hand and observing every execution step.

For example, when checking a sorting algorithm, one can try:

~~~text
[]
[7]
[2, 1]
[1, 2]
[2, 2]
[3, 1, 2]
~~~

These cases sequentially check empty sequence, single element, descending order, ascending order, duplicate elements, and mixed order. If the specification does not allow empty sequences, do not use that case as a counterexample; however, it can still be useful if testing behavior outside the supported domain.

### Step 4: trace step by step

When a case fails, record important state after each step:

- Index under examination.
- Variable values.
- Loop condition.
- Elements already processed.
- Data region that can still contain the answer.
- Intermediate and final results.

Recording state helps distinguish a bug in the algorithm from a mistake in how the expected result was calculated.

### Step 5: verify whether the counterexample is valid

A counterexample is valid only when it satisfies all assumptions of the claim being tested. Confirm:

1. The input belongs to the right domain.
2. Preconditions are satisfied.
3. Expected result is computed according to the specification.
4. Actual result genuinely violates the postcondition.
5. The discrepancy is not due to the test harness, input format, or result interpretation.

If an input is invalid, use it to test malformed-data handling if that is a separate requirement. Do not use it to refute a guarantee meant only for valid inputs.

### Step 6: minimize the counterexample

After finding a large failing input, try removing elements, reducing values, or simplifying the structure while preserving the failure. This process is commonly called minimization or shrinking the counterexample.

For example, a sorting bug discovered on a 1,000-element sequence may still occur on a sequence of just two elements. A small sequence helps reveal that the algorithm swaps in the wrong direction or skips an adjacent pair.

Smaller counterexamples usually have higher explanatory value because there is less noise. However, shrinking must preserve the input domain's conditions. One must not remove an essential element to the point where the input no longer represents the original failure scenario.

## 7. Counterexamples for complexity arguments

Counterexamples are not only for checking outputs. They also help verify claims about time and memory. However, worst-case, average-case, and asymptotic bounds must be distinguished.

### Refuting a worst-case bound claim

Suppose someone claims linear search has \(O(1)\) worst-case time on an array of \(n\) elements.

Consider the input family consisting of arrays of length \(n\) that do not contain the target value. The algorithm must check all \(n\) elements, thus performing \(n\) comparisons.

As \(n\) grows arbitrarily, the cost grows linearly. Therefore, this input family refutes the \(O(1)\) worst-case claim. One specific long array only shows a single case taking many steps; a family of arrays parameterized by \(n\) is what shows growth behavior incompatible with the claimed asymptotic bound.

### One slow case does not refute an average-case bound

Suppose an algorithm takes \(n^2\) operations on exact one special input, while taking \(n\) operations on all remaining inputs. If the input distribution is uniform over a set of \(2^n\) cases, the expectation can be bounded by

\[
\mathbb{E}[T(n)]
\leq n+\frac{n^2}{2^n}
=O(n).
\]

Hence, the existence of one slow case does not automatically refute an \(O(n)\) average-case guarantee. We must consider that case's probability and compute the expectation under the stated distribution.

If the real distribution puts high probability on that special case, the conclusion may differ. An average-case analysis is always tied to a specific input model.

### Refuting an asymptotic bound requires considering growing scale

The notation \(O(g(n))\) permits ignoring finitely many small-size cases. Thus, one small input running slower than an arbitrary threshold is insufficient to refute an asymptotic bound.

To refute the claim \(T(n)=O(g(n))\), we must show there do not exist constants \(c>0\) and \(n_0\) such that

\[
T(n)\leq c\,g(n)
\qquad\text{for all }n\geq n_0.
\]

A common way is to construct an input family \(x_n\) whose cost grows faster than \(g(n)\), meaning the ratio

\[
\frac{T_A(x_n)}{g(n)}
\]

is unbounded above as \(n\) grows.

### Counterexamples and randomized algorithms

If an algorithm is claimed to be always correct, an input together with a random outcome that causes it to return a wrong result refutes that absolute correctness guarantee.

However, for a Monte Carlo algorithm, the specification may allow error probability smaller than a threshold \(\delta\). One wrong run does not automatically refute this probabilistic claim; one must analyze error probability across runs and over the corresponding input domain.

Similarly, one run exceeding a time threshold does not refute a high-probability guarantee if the claim allows a small fraction of runs to exceed the threshold. Check the exact probabilistic quantifier in the statement.

## 8. Counterexamples, testing, and proofs complement one another

These three activities play different roles:

| Activity | Goal | Conclusion that can be drawn |
|---|---|---|
| Testing | Run the program on a set of inputs | Can detect bugs on the executed cases |
| Finding counterexamples | Find a case making a claim false | Refutes a universal claim if the counterexample is valid |
| Proof | Reason across the entire stipulated domain | Establishes correctness or guarantees under assumptions |

Testing can find counterexamples, yet does not guarantee finding every bug. A program passing millions of cases can still fail on a rare input.

Proofs also need careful checking. A proof may contain hidden assumptions, invalid deduction steps, or prove only for a smaller domain than claimed. Counterexamples are a useful sanity check for uncovering such flaws.

A practical workflow often repeats:

1. State the specification and the argument to verify.
2. Search for edge cases or inputs with special structure.
3. Use counterexamples to refute or refine flawed claims.
4. Fix the algorithm or adjust the claim's scope of applicability.
5. Construct a proof for the fixed version.
6. Turn counterexamples into regression test cases to prevent the bug from returning.

Counterexamples should be stored alongside a brief description of the failure-inducing conditions. That way, future maintainers and reviewers understand the exact situation in which the bug occurred.

## 9. Common mistakes when using counterexamples

- **Using out-of-domain inputs:** cases violating preconditions do not refute guarantees within the valid domain.
- **Confusing a passing case with a proof:** many successful examples do not prove a proposition holds for all inputs.
- **Ignoring quantifiers:** a single instance can refute a universal proposition yet cannot refute an existential proposition.
- **Confusing worst-case counterexamples with average-case counterexamples:** one very slow input is not enough to determine expectation under a distribution.
- **Using finite inputs to misjudge asymptotics:** \(O\), \(\Omega\), \(\Theta\) bounds describe behavior when size is sufficiently large.
- **Not checking expected results:** sometimes the test suite or test author is the faulty part.
- **Not minimizing failing cases:** overly large inputs can obscure the real root cause.
- **Fixing for only a single case:** a patch may make the encountered example pass while still violating the specification at another edge case.

## 10. Short checklist for evaluating an argument

When asked to review a statement about algorithm correctness or cost, ask yourself:

1. What exactly is the statement claiming?
2. What are the input domain and preconditions?
3. Is the conclusion universal, existential, average-case, or probabilistic?
4. What smallest case could expose a bug?
5. If there is a counterexample, does it truly belong to the domain under consideration?
6. For asymptotic claims, can an input family parameterized by size be constructed?
7. For average-case or probabilistic claims, what are the distribution and probability threshold?
8. After fixing, what needs to be proved and which test cases should be saved?

Answering these questions helps avoid wrongly rejecting a valid argument or accepting an unproved one.

## 11. Self-check

### Question 1

An algorithm is claimed to be correct for every ascending array. You find a descending array that causes the algorithm to return a wrong result. Is this a valid counterexample?

**Answer:** No, if the precondition requires an ascending array. A descending array lies outside the guaranteed input domain. It only refutes a broader claim that the algorithm handles all arrays.

### Question 2

A loop is supposed to compute the sum from 1 to \(n\), yet actually skips element \(n\). Give a small counterexample.

**Answer:** Choose \(n=1\). The specification requires result 1, yet the loop from 1 to \(n-1\) does not run and returns 0.

### Question 3

An algorithm has one input of size \(n\) that makes it run \(n^2\) steps. Is that enough to refute an \(O(n)\) average-case time claim?

**Answer:** No. We need to know that input's probability under the distribution being considered and the cost of the remaining inputs. One very slow case may have very small probability so the expectation remains \(O(n)\).

### Question 4

Why does verifying a formula for the first 100 values not prove the formula holds for all positive integers?

**Answer:** 100 cases are only a finite set. A counterexample can appear at a larger value. A universal conclusion requires a proof covering the entire domain, such as an inductive proof if appropriate.

### Question 5

After finding a counterexample on a 500-element array, why should we try shrinking the array?

**Answer:** Shrinking removes irrelevant factors and clarifies the minimal condition causing failure. Small inputs are usually easier to trace, explain, and save as regression test cases.

## Conclusion

A counterexample is a concise and powerful tool for testing arguments: one valid case making the conclusion false suffices to refute a universal proposition. To use it properly, clarify the input domain, preconditions, postconditions, and quantifiers of the statement. For asymptotic, average-case, or probabilistic guarantees, verify the assumed scale and distribution; an isolated case is not always enough. Combining counterexample search, input minimization, testing, and proof helps evaluate both correctness and cost of an algorithm more rigorously.
