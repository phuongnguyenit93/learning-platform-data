# Partial correctness vs. total correctness

A program may always produce the right result whenever it terminates, yet still run forever on some inputs. When evaluating correctness, we must distinguish two questions: if the program terminates, does the result satisfy the specification, and is the program guaranteed to terminate for all valid inputs?

These two questions correspond to **partial correctness** and **total correctness**. Partial correctness focuses on the relation between the input state and output state of terminating executions. Total correctness additionally requires that the program must terminate. Therefore, total correctness encompasses both partial correctness and termination.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, this distinction connects logic, proofs, induction, and invariants to algorithm verification. Loop invariants help prove the result is preserved across each iteration; a decreasing quantity (variant) helps prove the loop cannot run infinitely.

## Learning objectives

After the lesson, learners will be able to:

- State precisely the meaning of partial correctness and total correctness.
- Explain why a non-terminating program can still be partially correct in the logical sense.
- Read and interpret Hoare triples with preconditions and postconditions.
- Establish loop invariants to prove partial correctness.
- Prove an invariant is initialized, preserved, and strong enough to deduce the postcondition when the loop terminates.
- Use a strictly decreasing non-negative integer quantity to prove termination.
- Combine an invariant proof and a termination proof to achieve total correctness.
- Identify assumptions about input domain, arithmetic, and program behavior that affect the proof conclusion.

## 1. Two aspects of correctness

Suppose a program C receives an input satisfying condition P and must produce a result satisfying condition Q. P is called the **precondition**, and Q is the **postcondition**.

For example, for a function computing integer square root via a search algorithm, the precondition may require the input to be a non-negative integer; the postcondition may describe the result as the largest integer r such that \(r^2\leq n\).

When verifying a program, two separate properties must be considered:

- **Partial correctness:** if the program starts in a state satisfying P and terminates, the final state must satisfy Q.
- **Termination:** for every input state satisfying P, the program must terminate after finitely many steps.

When both properties hold, the program is **totally correct** with respect to P and Q.

### 1.1. Partial correctness does not mean being correct only on part of the inputs

The name "partial correctness" can be misleading. It does not mean the program only has to be correct for a few selected inputs. Under a given specification, partial correctness still applies to every initial state satisfying precondition P. The difference is that it only constrains the results of executions that terminate.

If an execution never terminates, it does not produce a final state to violate postcondition Q. Thus, a program can be partially correct even if there are inputs causing it to run infinitely.

### 1.2. Total correctness

Total correctness requires two things simultaneously:

1. Every execution starting from a state satisfying P terminates.
2. Each resulting final state satisfies Q.

For a deterministic program, this can be understood as: the program always terminates and the result is always right for all valid inputs. For a non-deterministic program, the termination requirement must apply to every permitted execution branch.

We have the relation:

\[
\text{Total correctness}
=
\text{Partial correctness}
\land
\text{Termination}
\]

Therefore, proving the result is right after termination is still not enough to conclude the program is totally correct.

## 2. Hoare triples: how to state a correctness requirement

Hoare logic represents a program requirement by a triple:

\[
\{P\}\ C\ \{Q\}
\]

Where:

- P is the precondition on the state before running C.
- C is the statement or program to be verified.
- Q is the postcondition required to hold after C terminates.

For **partial correctness**, the Hoare triple is understood as follows:

> For every initial state satisfying P, if C terminates then the final state satisfies Q.

For **total correctness**, the triple also asserts that C certainly terminates for every initial state satisfying P, and the final state satisfies Q.

Some texts use different notation or conventions to distinguish partial correctness triples from total correctness triples. Even when notation varies, one must read the semantics carefully: does the triple require termination or only the postcondition upon termination?

### 2.1. Simple example

Consider the program:

~~~text
x := x + 1
~~~

We can state:

\[
\{x=4\}\ x:=x+1\ \{x=5\}
\]

The program executes one assignment and terminates. From precondition x = 4, after the assignment we have x = 5. Because the program has no loops or non-terminating calls, both partial correctness and termination are proved; therefore the program is totally correct with respect to this specification.

If we change the postcondition to x = 6, the triple is false because the program terminates with x = 5. A terminating program is not necessarily right; termination and partial correctness are two distinct obligations.

### 2.2. Non-terminating program

Consider the program:

~~~text
while true:
    skip
~~~

The loop does not change the state and the condition is always true, so it does not terminate. Under the partial correctness interpretation, the statement "if the program terminates then Q holds" is not violated because no execution terminates.

Therefore, logically, the partial correctness triple:

\[
\{true\}\ \texttt{while true: skip}\ \{false\}
\]

is satisfied in the sense of partial correctness: there is no counterexample final state. However, the triple is not totally correct because the program does not terminate.

This example shows why one cannot use a postcondition proof alone to conclude a program is complete. An independent argument for termination is also needed.

## 3. Loop invariants and partial correctness proofs

For loops, we usually cannot compute the final state directly without knowing how many times the loop runs. Instead, we find a property that always holds at the start of each condition check. That property is called a **loop invariant**.

An invariant I is used to prove that the loop maintains a useful relationship among variables. To prove partial correctness for the loop:

~~~text
while B:
    C
~~~

we usually prove three obligations:

1. **Initialization:** precondition P ensures I holds before the first iteration.
2. **Preservation:** if I holds and condition B holds, after executing loop body C, I still holds.
3. **Reaching the postcondition:** when I holds and B is false, postcondition Q is deduced.

The obligations can be written in logical form:

\[
P\rightarrow I
\]

\[
\{I\land B\}\ C\ \{I\}
\]

\[
I\land\neg B\rightarrow Q
\]

These three obligations prove that if the loop terminates then the final state satisfies Q. They do not yet prove the loop will terminate.

### 3.1. Why are all three obligations needed?

**If initialization is missing:** I might be false from the start, so there is no basis for using the invariant in subsequent iterations.

**If preservation is missing:** I might hold before the loop yet be broken after one execution of the loop body. Then one cannot deduce I holds at the time of exiting the loop.

**If the condition implying the postcondition is missing:** I might always hold yet not contain enough information to prove the required result.

A good invariant is simultaneously easy to prove at initialization, preserved, and strong enough to combine with the exit condition and deduce Q.

### 3.2. Connection to mathematical induction

An invariant proof has a structure similar to induction:

- Initialization corresponds to the base case of induction: I holds before the first iteration.
- Preservation corresponds to the inductive step: if I holds at one iteration then it still holds at the next iteration.
- From that, I holds at every reachable condition check.

The difference is that the tracked object is the program state, consisting of variables and relations among them, rather than just a statement about a natural number n. This is why loop invariants are an important application of inductive thinking in computer science.

## 4. Proving partial correctness via a summation example

Consider the program computing the sum of integers from 1 to n, for non-negative n:

~~~text
sumTo(n):
    i := 0
    s := 0
    while i < n:
        i := i + 1
        s := s + i
    return s
~~~

We want to prove the program satisfies the specification:

\[
P:\ n\in\mathbb Z\land n\geq0
\]

\[
Q:\ s=\frac{n(n+1)}{2}
\]

We choose the invariant:

\[
I:\quad 0\leq i\leq n
\quad\land\quad
s=\frac{i(i+1)}{2}
\]

Meaning of I: after each number of iterations, variable i indicates the last number added to the sum; s is the sum from 1 to i.

### 4.1. Invariant initialization

Before entering the loop, the program assigns:

\[
i=0,\qquad s=0
\]

From precondition \(n\geq0\), we have:

\[
0\leq i=0\leq n
\]

and:

\[
s=0=\frac{0(0+1)}{2}
\]

Thus, invariant I holds before the first condition check.

### 4.2. Invariant preservation

Assume I holds at the start of an iteration and the loop condition \(i<n\) holds.

The loop body executes:

~~~text
i := i + 1
s := s + i
~~~

Let the old value of i be i and the new value be \(i'=i+1\). By the old invariant:

\[
s=\frac{i(i+1)}{2}
\]

After incrementing i, the program adds the new value \(i+1\) to s:

\[
s'=s+(i+1)
\]

Substitute the expression for s:

\[
\begin{aligned}
s'
&=\frac{i(i+1)}{2}+(i+1)\\
&=\frac{i(i+1)+2(i+1)}{2}\\
&=\frac{(i+1)(i+2)}{2}\\
&=\frac{i'(i'+1)}{2}
\end{aligned}
\]

Because \(i<n\) and i, n are integers, we have \(i+1\leq n\). Also from the old invariant \(i\geq0\), it follows that \(i'=i+1\geq1\). Therefore:

\[
0\leq i'\leq n
\]

We have proved both components of the invariant still hold after the loop body. Thus, I is preserved.

### 4.3. Deducing the postcondition when the loop terminates

The loop terminates when the condition \(i<n\) is false, that is:

\[
i\geq n
\]

At that point, the invariant still holds and tells us \(i\leq n\). Combining the two inequalities:

\[
i=n
\]

Substituting i = n into the second component of the invariant:

\[
s=\frac{i(i+1)}{2}
=\frac{n(n+1)}{2}
\]

This is precisely postcondition Q. Because the invariant is initialized, preserved, and upon exiting the loop implies Q, the program is **partially correct** with respect to the precondition that n is a non-negative integer and the postcondition \(s=\frac{n(n+1)}{2}\).

This argument has an inductive form: the initial state satisfies I; each iteration preserves I; therefore every state reachable at the start of the loop satisfies I. When an exit state occurs, I combined with the exit condition yields the result to be proved.

## 5. Proving termination using a decreasing quantity

Proving an invariant does not automatically ensure the loop stops. To prove termination, we usually choose a **variant** (ranking function): a value computed from the program state that strictly decreases after each iteration.

A useful variant usually satisfies three conditions:

1. Well-defined at the start of each iteration.
2. Belongs to a well-ordered set, such as the non-negative integers.
3. Strictly decreases after each executed iteration.

There does not exist an infinite sequence of non-negative integers strictly decreasing forever. Therefore, if every iteration decreases the variant and the variant stays non-negative, the loop must terminate.

### 5.1. Variant for the summation loop

For the summation program above, choose:

\[
V=n-i
\]

At the start of the loop, the invariant tells us \(i\leq n\), so:

\[
V=n-i\geq0
\]

If the loop condition \(i<n\) holds then:

\[
V=n-i>0
\]

After one iteration, i increases to \(i'=i+1\). The new variant value is:

\[
V'=n-i'=n-(i+1)=V-1
\]

Thus, each iteration decreases V by exactly 1 and V is always a non-negative integer. V cannot decrease infinitely. When V equals 0, we have i = n and the loop condition is false. Therefore, the loop terminates after exactly n iterations.

The loop body consists only of two assignments, each completing in finitely many steps under the program model under consideration. Combining this with the strictly decreasing variant, we prove the loop terminates.

### 5.2. From partial correctness to total correctness

We now have two results:

- The invariant proves that if the loop terminates then \(s=\frac{n(n+1)}{2}\).
- The variant \(V=n-i\) proves the loop terminates for every input n satisfying \(n\geq0\).

Therefore, the program both terminates and produces the right result. The program is **totally correct** with respect to the stated specification.

This example shows how the two types of proofs complement each other. The invariant answers "is the result right?", while the variant answers "does the program stop?".

## 6. Choosing an appropriate invariant and variant

Invariants and variants have different goals, even though they are sometimes built from the same program variables.

| Tool | Goal | Question to answer |
|---|---|---|
| Loop invariant | Partial correctness | Which property always holds and helps deduce the postcondition? |
| Variant | Termination | Which quantity strictly decreases and cannot decrease forever? |

### 6.1. The invariant must be strong enough

An invariant saying only "i is an integer" may hold at every iteration yet is usually not enough to deduce the required sum. A good invariant must contain information tying the current state to the desired result.

In the summation example, the relation:

\[
s=\frac{i(i+1)}{2}
\]

is the core part because it relates the accumulator variable s to the number of processed elements i. The condition \(0\leq i\leq n\) helps prove the loop bounds and deduce i = n upon exit.

If the invariant is too weak, we might prove it yet fail to deduce Q. If the invariant is too strong, it might fail at initialization or fail to be preserved. It must be tuned to be just strong enough for all three obligations.

### 6.2. The variant must decrease under a well-order

A quantity that merely "usually seems to get smaller" is insufficient. We must prove strict decrease on every iteration and that it cannot decrease infinitely in the chosen value domain.

Commonly used examples:

- Number of remaining iterations.
- Distance between the current index and the bound.
- Size of the unprocessed data portion.
- Number of elements not yet removed from a finite set.
- A tuple of non-negative integers ordered lexicographically, if a single scalar measure is insufficient.

If the variant is a positive real number, the "strictly decreasing" condition alone does not guarantee termination. For instance, the sequence \(1,\frac12,\frac14,\ldots\) decreases forever without reaching 0. Using non-negative integers or a well-ordered set eliminates this kind of infinite descent.

### 6.3. A variant does not replace an invariant

A loop can decrease a variant and terminate yet still return the wrong result. Conversely, a loop with a strong invariant can maintain the right data relationship yet never terminate. The two obligations must be proved separately.

## 7. Contrast example: partially correct yet not totally correct

Consider the program:

~~~text
searchForever(target):
    i := 0
    while true:
        if i == target:
            return i
        i := i + 1
~~~

If target is a non-negative integer, the program will increment i from 0 until i equals target and then return target. However, if target is a negative integer, the condition \(i=target\) is never true because i starts at 0 and only increases.

We can state the specification:

- Precondition P: target is a non-negative integer.
- Postcondition Q: the result equals target.

With this precondition, we can prove the program is partially correct: if the program terminates, it only terminates at the branch \(i=target\), so the returned result equals target. To prove termination, first observe the invariant \(0\leq i\leq target\) holds at initialization because i = 0 and target is non-negative. If the program has not returned yet, we have \(i\ne target\); combining with \(i\leq target\) and integrality of i, target gives \(i<target\). After incrementing i, the invariant still holds.

To prove total correctness, choose the variant:

\[
V=target-i
\]

At the start of each iteration, the invariant tells us \(0\leq i\leq target\), so V is a non-negative integer. If \(i=target\), the program returns immediately. If the program continues, we have \(i<target\), so V is positive; incrementing i decreases V by 1. V cannot decrease forever, so the program must reach the return branch when i = target.

If the condition that target is non-negative is dropped from the precondition, the termination argument no longer holds. For negative target, the program runs infinitely. This emphasizes that total correctness is always considered relative to the valid input domain stated in P.

## 8. Assumptions that must be stated when proving

A program proof always relies on a computation model and an input domain. If the assumptions are not stated, the conclusion may not apply to the actual program.

### 8.1. Input domain

The precondition must accurately describe the allowed inputs. For example, the summation example requires \(n\geq0\) and n to be an integer. If n could be negative, the loop while i < n would not run and the postcondition summing from 1 to n would need to be redefined.

### 8.2. Overflow-free arithmetic

The transformations in the summation example assume arithmetic over mathematical integers or a numeric type wide enough not to overflow. In programming languages using fixed-width integers, addition can overflow and break the invariant. When verifying actual programs, one must prove values always stay within the representable domain or clearly specify overflow semantics.

### 8.3. Termination of the loop body

A variant helps prove a loop terminates only if each execution of the loop body also completes in finite time. If the loop body calls a function that can run infinitely, the outer variant decreasing does not by itself prove the entire program terminates.

For programs with nested loops or recursive calls, it may be necessary to prove termination for each part or construct an appropriate combined variant.

### 8.4. Execution environment

Proofs usually assume the program runs according to the described semantics: statements execute in order, assignments and comparisons behave deterministically, and there are no hardware faults or out-of-model effects. For concurrent, distributed, or I/O-dependent systems, one must additionally model execution schedules, failures, timeouts, and environment states that can affect the result.

## 9. Common misconceptions

**Thinking partial correctness means correct on part of the inputs.** Partial correctness still applies to every input satisfying the precondition; it only omits the termination requirement.

**Thinking having a postcondition is enough.** A postcondition only constrains the final state of terminating executions. To conclude total correctness, one must prove the program always terminates.

**Thinking a loop with an invariant is guaranteed to terminate.** An invariant describes a property preserved across iterations. It does not by itself prove the number of iterations is finite.

**Using a decreasing quantity that is not bounded below.** An integer can decrease forever if allowed to go infinitely negative. A variant needs to belong to a set with no infinite strictly decreasing chains, usually non-negative integers.

**Proving the variant decreases on only some iterations.** One must prove it decreases on every executed iteration, under the loop's hypotheses.

**Failing to check the exit condition.** Even if the invariant always holds, if combining I with the false loop condition does not imply Q then the partial correctness proof is incomplete.

**Choosing an invariant unrelated to the result.** A property that is true yet not strong enough will not help deduce the postcondition. The invariant needs to capture the relation between processed data and accumulated result.

**Ignoring the precondition.** An algorithm may be totally correct on non-negative inputs yet fail to terminate on negative inputs. State clearly the domain to which the proof applies.

**Ignoring overflow or environment behavior.** A proof on mathematical integers does not automatically guarantee a program using finite numeric types has the same behavior.

## 10. Procedure for proving total correctness of a loop

When verifying a loop, one can proceed in the following sequence:

1. **Write the specification.** Identify precondition P and postcondition Q.
2. **Choose invariant I.** Find the relation between variables and the processed part of the result.
3. **Prove initialization.** From P and assignments before the loop, deduce I holds.
4. **Prove preservation.** Assume I and loop condition B hold, prove the loop body moves the state to a state still satisfying I.
5. **Prove postcondition.** From I and \(\neg B\), deduce Q.
6. **Choose variant V.** Identify the quantity that decreases with each iteration.
7. **Prove value domain.** V belongs to a well-ordered set, e.g., non-negative integers, at every loop header.
8. **Prove strict decrease.** If B holds and the loop body terminates, the new variant is smaller than the old variant.
9. **Verify loop body terminates.** Ensure each iteration can complete and is not blocked by a non-terminating call or operation.
10. **Combine results.** The obligations for I prove partial correctness; the obligations for V prove termination; combining them yields total correctness.

Overview diagram:

~~~mermaid
flowchart TD
    A["Tiền điều kiện P"] --> B["Chứng minh khởi tạo bất biến I"]
    B --> C["Chứng minh I được bảo toàn"]
    C --> D["Khi thoát: I và điều kiện sai suy ra Q"]
    D --> E["Đã chứng minh đúng bộ phận"]
    E --> F["Chọn variant V"]
    F --> G["V luôn thuộc miền có thứ tự tốt"]
    G --> H["Mỗi vòng lặp làm V giảm nghiêm ngặt"]
    H --> I["Thân vòng lặp luôn kết thúc"]
    I --> J["Đã chứng minh kết thúc"]
    J --> K["Đúng toàn phần"]
~~~

## 11. Self-check exercises

### Exercise 1: Distinguishing the two concepts

A program always terminates and every time it terminates it returns a result satisfying the postcondition. Which property does the program have?

**Answer:** The program is partially correct and terminates, so it is totally correct with respect to the stated precondition.

### Exercise 2: Infinite loop

Consider the program while true: skip. Why can a Hoare triple with postcondition false still be partially correct yet not totally correct?

**Answer:** Partial correctness only requires every terminating execution to satisfy the postcondition. The program has no terminating executions, so there is no final state violating false. However, it does not satisfy the termination requirement of total correctness.

### Exercise 3: Finding the invariant

For the program summing from 1 to n in the lesson, explain the meaning of:

\[
0\leq i\leq n
\quad\land\quad
s=\frac{i(i+1)}{2}
\]

**Answer:** i is the last number added to the sum; s equals the sum of numbers from 1 to i. The bounds on i indicate the program has not exceeded n and help deduce i = n when the loop exits.

### Exercise 4: Finding a variant

In a loop checking i < n and then incrementing i by 1, with n a non-negative integer and i starting from 0, choose a variant.

**Answer:** Choose \(V=n-i\). When the condition holds, V is a positive integer; after each iteration V decreases by 1; V is non-negative at the start of the loop. Therefore the loop terminates.

### Exercise 5: Detecting a missing hypothesis

For the program incrementing i from 0 until i equals target, why can termination not be proved if target is an arbitrary integer?

**Answer:** If target is negative, i starts from 0 and only increases so it can never equal target. The loop condition always continues. The precondition \(target\geq0\) is needed to argue that the variant \(target-i\) has non-negative values and decreases to 0.

## Conclusion

Partial correctness guarantees the postcondition holds if the program terminates; total correctness additionally requires the program to terminate for every input satisfying the precondition. Loop invariants provide inductive arguments to prove data relationships are kept and the postcondition is deduced upon exit. Variants provide termination arguments by strictly decreasing in a domain that does not allow infinite descent. When combining both tools and explicitly stating assumptions on input, arithmetic, and execution environment, we have the basis to prove a loop both produces the right result and completes.
