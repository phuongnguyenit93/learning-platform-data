# Partial correctness and total correctness

An algorithm is useful only when it produces a result that satisfies the problem's requirements. However, a program can return correct results on some inputs while never terminating on other inputs. Therefore, when proving correctness, two separate questions must be answered: **if the algorithm terminates, is the result correct**, and **is the algorithm guaranteed to terminate on all valid inputs**.

These two questions correspond to partial correctness and total correctness. They are the foundation for analyzing the correctness, time, and memory of algorithms. A finite time bound requires that the algorithm terminates on the input domain under consideration.

After the lesson, learners will be able to:

- Write preconditions and postconditions for an algorithm.
- Interpret Hoare triples and the definition of partial correctness.
- Explain why partial correctness does not guarantee that an algorithm terminates.
- Prove total correctness by combining partial correctness with a termination proof.
- Use loop invariants and variant functions to prove that a loop is correct and terminates.
- Distinguish correctness proofs from performance analysis.

## 1. Problem specification: preconditions and postconditions

Before proving an algorithm, it is necessary to describe precisely which inputs are considered valid and which results are considered correct. A specification is usually written using two logical propositions:

- **Precondition** \(P\): what must be true before the algorithm begins. It defines the valid input domain and the assumptions that the algorithm is allowed to use.
- **Postcondition** \(Q\): what must be true after the algorithm terminates normally. It describes properties of the result, not necessarily specifying how to compute the result.

For example, for an algorithm finding the greatest common divisor of two integers, the precondition may state that the two inputs are not both 0. The postcondition requires the result to be a positive integer dividing both inputs and divisible by every common divisor of them. This specification clearly states what must be achieved without depending on whether the algorithm uses remainder division, factorization, or another method.

A good specification needs to avoid ambiguity. If an algorithm sorts an array, the postcondition does not merely say the array has changed; it must assert that the resulting array has non-decreasing order and contains the exact original elements, including the number of occurrences of each element. If only sorted order were required, an algorithm could delete all data and return an empty array and still satisfy that overly weak wording.

For a program fragment \(C\), the Hoare triple notation:

\[
\{P\}\ C\ \{Q\}
\]

is read as: if the initial state satisfies \(P\), then when \(C\) terminates normally, the final state satisfies \(Q\). Under the standard interpretation of Hoare triples used for **partial correctness**, this notation does not by itself assert that \(C\) will terminate.

## 2. Partial correctness

A program \(C\) is **partially correct** with respect to precondition \(P\) and postcondition \(Q\) when it satisfies the following proposition:

\[
\forall s,\quad P(s)\land \operatorname{Terminates}(C,s)
\Rightarrow Q(\operatorname{FinalState}(C,s))
\]

In words: for every valid input state, if the program terminates normally then the final state satisfies the postcondition. This proposition focuses on the quality of results from runs that have terminated.

For example, suppose a program takes a non-negative integer \(n\), computes the sum of numbers from 1 to \(n\), and returns the variable **sum**. We want to prove that when the program terminates:

\[
\text{sum}=\frac{n(n+1)}{2}
\]

If we have proved this relation for all terminating runs, we have proved partial correctness. Yet that result alone does not prove the program's loop will stop. A program might keep a counter unchanged forever; in that case there is no final state to check the postcondition.

A common source of confusion is that a program that never terminates can be partially correct in the logical sense above: the condition “if the program terminates” never occurs, so no final state arises that violates \(Q\). This is a property of the definition, not a claim that such a program is useful.

For instance, consider the program:

~~~text
while true:
    do_nothing()
~~~

For any postcondition, this program satisfies partial correctness under the interpretation above because no run terminates normally. It does not satisfy the practical requirement of an algorithm that must return a result, because it never completes the work.

Therefore, when proving only a Hoare triple under partial correctness semantics, one must not automatically infer that the program surely stops.

## 3. Total correctness

A program is **totally correct** with respect to \(P\) and \(Q\) when it simultaneously satisfies two requirements:

1. The program terminates normally for every input state satisfying \(P\).
2. Every resulting final state satisfies \(Q\).

This can be expressed concisely:

\[
\text{Total correctness}
=
\text{Partial correctness}
+
\text{Termination on all valid inputs}
\]

Therefore, proving total correctness is usually divided into two parts for easier verification. The first part proves that if the program terminates then the result is correct. The second part proves that the program cannot run indefinitely on the specified input domain.

For example, a sorting algorithm must terminate in finitely many steps and return a permutation of the input in non-decreasing order. Proving that if it terminates the array is sorted solves only half of the requirement. If the algorithm can loop infinitely when encountering two equal elements, it is not totally correct even though every returned result is right.

Total correctness is always tied to the precondition. An algorithm may be proved totally correct when \(n\geq 0\), yet have no such guarantee if \(n<0\) is allowed. Inputs outside domain \(P\) are outside the specification's scope of commitment.

## 4. Loop invariants and proving partial correctness

For algorithms with loops, a **loop invariant** is a proposition \(I\) maintained true at designated points in each iteration. Usually, we choose \(I\) so that it describes the relationship between the original data, the current state, and the result being constructed.

To prove an invariant, three steps are needed:

1. **Initialization:** prove the invariant holds before the first loop condition check.
2. **Maintenance:** assume the invariant holds at the start of an iteration; prove that if the loop condition holds and the loop body executes, the invariant still holds at the start of the next iteration.
3. **Termination and deriving the postcondition:** when the loop condition is false, combine the invariant with the stopping condition to deduce the postcondition to be proved.

If \(B\) is the loop continuation condition, the proof obligations are often written:

\[
P\Rightarrow I
\]

\[
\{I\land B\}\ \text{loop body}\ \{I\}
\]

\[
I\land\neg B\Rightarrow Q
\]

The second line is a Hoare triple for the loop body in the sense of partial correctness: if the invariant and loop condition hold before executing the body, then if the body terminates, the invariant still holds. When reasoning directly, learners can prove the maintenance step by substituting the updated values into the invariant expression.

The invariant must hold at the exact agreed-upon point, usually at the start of each condition check. If it holds only after the loop body runs but not at the first check, it does not satisfy the initialization step. An invariant also needs to be strong enough that when combined with the stopping condition, the entire postcondition can be derived.

### Example: summing numbers from 1 to n

Consider the algorithm:

~~~text
SumToN(n):
    sum = 0
    i = 1
    while i <= n:
        sum = sum + i
        i = i + 1
    return sum
~~~

Specification:

- Precondition: \(n\) is an integer and \(n\geq 0\).
- Postcondition: **sum** equals \(1+2+\cdots+n\), i.e., \(n(n+1)/2\).

Choose the invariant at the start of each condition check:

\[
I:\quad
\text{sum}=\frac{(i-1)i}{2}
\quad\land\quad
1\leq i\leq n+1
\]

**Initialization.** Before the first check, **sum** equals 0 and \(i=1\). We have:

\[
0=\frac{(1-1)\cdot 1}{2}
\]

At the same time \(1\leq 1\leq n+1\) because \(n\geq 0\). The invariant holds.

**Maintenance.** Assume the invariant holds and the condition \(i\leq n\) still holds. The loop body adds \(i\) to **sum**, then increments \(i\) by 1. Let the new index value be \(i'=i+1\), and the new sum be \(\text{sum}'=\text{sum}+i\). From the old invariant:

\[
\text{sum}'=
\frac{(i-1)i}{2}+i
=\frac{i(i+1)}{2}
=\frac{(i'-1)i'}{2}
\]

The index bounds are also preserved because \(i\leq n\) before incrementing so \(i'=i+1\leq n+1\), and \(i'\geq 1\). The invariant holds at the start of the next check.

**Termination and postcondition.** When the loop stops, condition \(i\leq n\) is false, so \(i>n\). Combined with invariant \(i\leq n+1\) and \(i\) being an integer, we get \(i=n+1\). Substituting into the invariant:

\[
\text{sum}=\frac{((n+1)-1)(n+1)}{2}
=\frac{n(n+1)}{2}
\]

Thus if the program terminates, the returned result satisfies the postcondition. This is a proof of partial correctness.

## 5. Proving loop termination with a variant function

A loop invariant helps prove the result is correct, but by itself it does not prove the loop terminates. To prove termination, we usually construct a **variant function** (also called a ranking function) \(V\), satisfying:

- \(V\) takes values in a well-ordered set, usually the non-negative integers \(\mathbb{N}\).
- Each time the loop condition holds and the loop body executes, the value of \(V\) strictly decreases.

There cannot be an infinite strictly decreasing sequence in the set of non-negative integers. Therefore, the loop can execute only finitely many times.

For example, if \(V\) is initially 12 and decreases by at least 1 on each iteration, the number of iterations does not exceed 12. If \(V\) decreases by at least \(d\), where \(d\) is a positive integer, the number of iterations is bounded by \(\lceil V_0/d\rceil\), where \(V_0\) is the initial value.

A variable that appears to decrease is not necessarily a valid variant function. One must prove that it always stays in a domain without infinite descending chains, and actually decreases in every iteration. For example, a positive real quantity can decrease forever along the sequence \(1,\frac12,\frac14,\ldots\) without ever reaching 0. Merely proving “the value decreases” is insufficient if the value domain is not chosen appropriately.

A variant function can be:

- The number of remaining loop iterations.
- The distance between the current index and the bound.
- The number of unprocessed elements.
- The value of a non-negative integer variable decreasing across each recursive call.
- A quantity combining multiple state variables, if a single variable does not decrease consistently.

When proving with a variant function, it is necessary to state clearly the input condition guaranteeing that the initial value is valid. If the input allows negative values while the variant function must belong to \(\mathbb{N}\), the proof is incomplete.

## 6. Complete example: integer division by repeated subtraction

We compute the quotient and remainder of non-negative integer division without using direct division.

~~~text
DivideBySubtraction(a, b):
    q = 0
    r = a
    while r >= b:
        q = q + 1
        r = r - b
    return (q, r)
~~~

Specification:

- Precondition: \(a,b\) are integers, \(a\geq 0\), \(b>0\).
- Postcondition: \(a=qb+r\) and \(0\leq r<b\).

This postcondition uniquely determines quotient \(q\) and remainder \(r\) under Euclidean division. We assume integer operations in the pseudocode are executed accurately without overflow.

**Invariant proof.** Choose:

\[
I:\quad a=qb+r\quad\land\quad q\geq0\quad\land\quad r\geq 0
\]

At the start of the loop, \(q\) and \(r\) are non-negative integers.

- Initialization: \(q=0\), \(r=a\), so \(qb+r=0\cdot b+a=a\), and \(r\geq0\) by the precondition.
- Maintenance: if \(r\geq b\), update \(q'=q+1\), \(r'=r-b\). Then:

\[
q'b+r'=(q+1)b+(r-b)=qb+r=a
\]

Since \(r\geq b\), we also have \(r'=r-b\geq0\). The invariant is preserved.
- Upon termination: condition \(r\geq b\) is false, so \(r<b\). Combined with invariant \(r\geq0\) and \(a=qb+r\), we obtain the exact postcondition.

Thus, the algorithm is partially correct.

**Termination proof.** Choose variant function \(V=r\). By the invariant, \(r\) is a non-negative integer. Each time the loop runs, condition \(r\geq b\) holds and \(b\geq1\), hence:

\[
V'=r-b\leq r-1<V
\]

The variant function always belongs to \(\mathbb{N}\) and decreases by at least 1 after each iteration. Because it cannot decrease infinitely in \(\mathbb{N}\), the loop terminates. Combined with the partial correctness proof above, the algorithm is totally correct for the stated precondition.

**Connection to cost.** The variant function initially has value \(a\) and decreases by at least 1 each iteration, so the number of iterations does not exceed \(a\). In this algorithm, each iteration decreases by exactly \(b\), so the number of iterations equals \(\lfloor a/b\rfloor\). If each iteration is counted as one unit of work, the number of iterations is \(\Theta(a/b)\) when considering inputs with increasing \(a/b\). The termination proof shows the algorithm stops; iteration count analysis tells how much work it can take. The two results are related but do not replace each other.

## 7. Proving correctness and termination of recursion

For recursive algorithms, similar reasoning is applied across function calls.

To prove correctness, induction on problem size is commonly used:

1. **Base case:** prove that the call at the smallest size returns a result matching the specification.
2. **Inductive step:** assume calls on smaller subproblems return correct results; prove that the current call combines those results to produce a correct result.

To prove termination, one must ensure that each recursive call moves closer to a base case according to a quantity in a well-ordered set. For example, if the input is a non-negative integer \(n\), each recursive call must use a value smaller than \(n\), and eventually reach the base case.

Factorial example:

~~~text
Factorial(n):
    if n == 0:
        return 1
    return n * Factorial(n - 1)
~~~

With precondition \(n\in\mathbb{N}\), the postcondition is that the result equals \(n!\). Base case \(n=0\) returns 1, correct by definition \(0!=1\). For \(n>0\), assuming call Factorial(n - 1) returns \((n-1)!\), the current result is \(n\cdot(n-1)!=n!\). This is the inductive argument for partial correctness. The quantity \(V=n\) is a non-negative integer and decreases by 1 at each call, so the chain of calls must reach 0; the algorithm terminates. Therefore the algorithm is totally correct on domain \(n\in\mathbb{N}\).

In fixed-width integer implementations, factorial results can overflow the representable range. Then the mathematical postcondition no longer holds for all \(n\) in the natural numbers. One must narrow the precondition, use big integers, or explicitly specify overflow behavior. Proving an algorithm over mathematical integers does not automatically prove that the executing machine program has the same behavior.

## 8. Distinguishing correctness from performance

Total correctness and complexity answer different questions:

| Aspect | Question to answer | Common tools |
|---|---|---|
| Specification | What are valid inputs and desired results? | Preconditions, postconditions |
| Partial correctness | If it terminates, does the result satisfy the specification? | Hoare triples, invariants, induction |
| Termination | Do all runs on valid inputs stop? | Variant functions, well-ordering |
| Time complexity | How does the number of steps grow with input size? | Operation counting, recurrence relations, asymptotic notation |
| Space complexity | How much memory is needed during execution? | Auxiliary space counting, stack, data structures |

An algorithm can be totally correct yet too slow to use with real data. An algorithm can run very fast on many test datasets yet return wrong results on an edge case. Therefore, correctness must be proved or verified before using performance numbers to conclude that an algorithm is suitable.

A variant function sometimes also provides an upper bound on the number of iterations. However, it gives a time bound only when we also know the cost of each iteration. If a loop performs constant operations, an iteration count bound can be converted into a corresponding time bound. If each iteration processes a long string transformation, traverses a list, or calls a procedure with its own cost, that cost must also be included.

## 9. Common proof mistakes

- **Confusing partial correctness with total correctness.** Proving the postcondition at the final state does not prove the final state is guaranteed to occur.
- **Choosing an invariant that is too weak.** The invariant is true but lacks enough information to deduce the postcondition when the loop stops.
- **Skipping the initialization step.** A proposition may be true after the first iteration yet false at the state before the first check.
- **Proving maintenance without using the loop condition.** The loop body runs only when condition \(B\) is true; that assumption must be used in the argument.
- **Inferring the result from the stopping condition while forgetting the invariant.** The stopping condition usually only indicates that the loop does not continue; it must be combined with preserved information.
- **Merely saying the variant function decreases.** One must prove it belongs to a set with no infinite descending chains, such as the non-negative integers.
- **Using positive real numbers as a variant function without proving a discrete lower step.** A positive real sequence can decrease infinitely without touching 0.
- **Ignoring the input domain.** An invariant or variant function may hold only when inputs are non-negative, divisors are positive, or data structures satisfy a specific condition.
- **Ignoring overflow and representation errors.** Reasoning over mathematical integers may not hold for finite integer types of a programming language.

## 10. Process for proving total correctness

When analyzing an algorithm with loops or recursion, the following sequence can be used:

1. Write the precondition and postcondition using checkable propositions.
2. Identify the state to track, including relevant variables and data structures.
3. Choose an invariant expressing the relationship to be preserved.
4. Prove the invariant holds at the start and is maintained after each iteration step.
5. Combine the invariant with the stopping condition to deduce the postcondition.
6. Choose a variant function taking values in a well-ordered set.
7. Prove the variant function is non-negative and strictly decreases at each continuing step.
8. Combine the partial correctness proof and termination proof to conclude total correctness.

For recursion, replace the loop invariant steps with base case and inductive step proofs; use problem size or another quantity decreasing under a well-ordering to prove termination.

## 11. Self-practice exercises

**Exercise 1.** A program receives an integer \(n\), with precondition \(n\geq0\), sets \(i=0\), and loops while \(i<n\) with operation \(i=i+1\). Identify a variant function to prove the program terminates.

**Hint:** Choose \(V=n-i\). When the loop condition holds, \(i<n\) so \(V\) is a positive integer. After each iteration, \(i\) increases by 1 so \(V\) decreases by 1. When \(V=0\), the loop stops.

**Exercise 2.** An algorithm traverses an array and updates variable **best** so that **best** is always the minimum value among elements traversed so far. Propose a loop invariant that can be used to prove the result is the minimum element of the entire array upon termination.

**Hint:** At the start of each iteration, **best** equals the minimum value in the traversed prefix. Define the prefix precisely by the loop index, prove initialization holds for the first element, prove the update maintains minimality, and use the stopping condition to deduce that the whole array has been examined.

**Exercise 3.** A recursive program calls itself with parameter \(n-1\) when \(n>0\), and stops when \(n=0\). For \(n\in\mathbb{N}\), explain why the program terminates.

**Hint:** Choose variant function \(V=n\). When \(n>0\), the next call has parameter \(n-1\), which still belongs to \(\mathbb{N}\) and is strictly smaller. A sequence of non-negative integers cannot decrease infinitely, so calls will reach \(n=0\) and stop.

## Conclusion

Partial correctness guarantees that every terminating run from a valid input produces a result satisfying the postcondition. Total correctness adds the requirement that every run on that input domain must terminate. For loops, invariants help prove the result is preserved, while variant functions prove the process cannot continue infinitely. For recursion, induction proves the result and a quantity decreasing under a well-ordering proves termination. By separating these obligations, evaluating correctness and analyzing algorithm performance become clear and verifiable step by step.
