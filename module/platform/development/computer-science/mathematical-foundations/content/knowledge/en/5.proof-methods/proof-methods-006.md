# Proof by cases

Many mathematical propositions are true because every object in the domain under consideration falls into one of several situations that can be analyzed separately. An integer is even or odd; a real number is non-negative or negative; two values have a greater-than, less-than, or equal-to relationship. When each situation is simple enough to reason about, we can prove the conclusion in each situation and then combine the results.

That method is called **proof by cases**. We begin by identifying the possible cases, proving the conclusion in each case, and showing that the cases cover the entire domain under consideration. This method is especially useful when a problem has a natural branching structure, such as parity, sign of a number, remainder upon division, or conditional branches in a program.

In the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, proof by cases trains the ability to reason about correctness. It provides a way to prove that an algorithm or expression handles every group of inputs properly, including boundary values.

## Learning objectives

After the lesson, the learner can:

- Explain the logical principle behind proof by cases.
- Choose cases suited to the domain and hypotheses of a proposition.
- Check the exhaustiveness of cases and distinguish exhaustiveness from mutual exclusivity.
- Write a structured proof: state the cases, prove each case, and combine the results.
- Apply proof by cases to parity, sign of a number, remainders, and order relations.
- Use proof by cases to prove the correctness of programs with conditional branches.
- Identify common mistakes such as missing cases, using unproved hypotheses, or drawing conclusions beyond the examined scope.

## 1. Principle of proof by cases

Suppose we need to prove a proposition Q. We know that at least one of the propositions \(C_1,C_2,\ldots,C_k\) must be true. If we prove Q is true in each case, that is:

\[
C_1\rightarrow Q,\quad
C_2\rightarrow Q,\quad\ldots,\quad
C_k\rightarrow Q
\]

then Q is true. The reason is that every possibility leads to the same conclusion.

The reasoning can be expressed by the formula:

\[
(C_1\lor C_2\lor\cdots\lor C_k)
\land
\bigwedge_{i=1}^{k}(C_i\rightarrow Q)
\;\rightarrow\; Q
\]

The crucial condition is that \(C_1\lor C_2\lor\cdots\lor C_k\) must cover every situation permitted by the problem. If there is a case not belonging to any \(C_i\), the argument has not proved Q for that case.

### 1.1. Partitioning the domain into cases

For a proposition of the form \(\forall x\in D,\;P(x)\), we can split the domain D into groups \(D_1,D_2,\ldots,D_k\). If:

\[
D=D_1\cup D_2\cup\cdots\cup D_k
\]

and we prove P(x) is true for all x in each group \(D_i\), then P(x) is true on all of D.

For example, the set of integers can be split into two groups:

\[
D_{\text{even}}=\{2k\mid k\in\mathbb Z\}
\]

\[
D_{\text{odd}}=\{2k+1\mid k\in\mathbb Z\}
\]

Every integer belongs to one of the two groups. Therefore, when proving a property true for all integers, we can prove it separately for even integers and odd integers.

### 1.2. Exhaustive and mutually exclusive

Two properties are commonly examined when splitting into cases:

- **Exhaustive:** every object or situation within the scope to be proved belongs to at least one case.
- **Mutually exclusive:** no object simultaneously belongs to two different cases.

A collection of cases that are both exhaustive and pairwise mutually exclusive forms a **partition** of the domain. This is an easy-to-check split and is usually preferred.

However, mutual exclusivity is not always mandatory. If the cases overlap yet still cover the entire domain, and we prove the conclusion in each case, the conclusion remains valid. When cases overlap, one must avoid double-counting if counting quantities, but overlap by itself does not invalidate a logical proof.

For example, to prove that a real number x satisfies \(x^2\geq 0\), we can use two cases \(x\geq 0\) and \(x\leq 0\). The two cases both contain x = 0, so they are not mutually exclusive; they are still exhaustive and the conclusion is proved in both cases.

### 1.3. Proof structure

A proof by cases usually has the structure:

1. State the domain and hypotheses of the proposition.
2. Point out the possible cases and why they cover the domain.
3. Record clearly the additional hypothesis of each case.
4. Prove the conclusion in each case using definitions or known results.
5. Combine the cases to conclude the proposition holds on the entire domain.

Reasoning diagram:

~~~mermaid
flowchart TD
    A["Mệnh đề cần chứng minh"] --> B["Chọn các trường hợp"]
    B --> C{"Các trường hợp đã bao phủ miền?"}
    C -- "Chưa" --> D["Bổ sung hoặc điều chỉnh trường hợp"]
    D --> B
    C -- "Rồi" --> E["Chứng minh trường hợp 1"]
    C -- "Rồi" --> F["Chứng minh trường hợp 2"]
    C -- "Rồi" --> G["Chứng minh các trường hợp còn lại"]
    E --> H["Mỗi trường hợp đều dẫn đến kết luận"]
    F --> H
    G --> H
    H --> I["Kết luận mệnh đề đúng"]
~~~

It is not necessary to write pages for each case. For a simple problem, each case may require only one or two manipulations. What matters is that the reader recognizes the hypothesis of the case under consideration and sees how the conclusion is deduced.

## 2. Choosing how to split into cases

There is no single split for every problem. We choose a splitting criterion so that:

- The cases cover the exact domain under consideration.
- In each case, the additional hypothesis helps simplify expressions or relations.
- The number of cases is small enough for clear reasoning.
- Each case can be proved using definitions or known results.

Some common criteria:

| Criterion | Commonly used cases | Application examples |
|---|---|---|
| Parity | n even, n odd | Divisibility by 2 proofs |
| Sign of a number | x negative, x equals 0, x positive | Absolute value, inequalities |
| Order relation | a greater than b, equal to b, less than b | min/max functions, sorting |
| Remainder modulo m | 0, 1, ..., m−1 | Divisibility proofs |
| Boundary values | empty, single-element, multi-element | Data structures and algorithms |
| Conditional branches | condition true, condition false | Proving programs with if/else |

### 2.1. Splitting by definition

When a concept has a definition consisting of several possibilities, use that very definition to split into cases.

For example, an integer n is called even if there exists \(k\in\mathbb Z\) such that \(n=2k\); it is called odd if there exists \(k\in\mathbb Z\) such that \(n=2k+1\). Being even or odd gives a natural partition of the set of integers.

Similarly, for a real number x, the definition of sign gives three cases:

\[
x<0,\qquad x=0,\qquad x>0
\]

These three cases are pairwise mutually exclusive and cover all real numbers.

### 2.2. Splitting by remainder

For an integer n and a positive integer m, Euclidean division states that there exist unique integers q and r such that:

\[
n=mq+r,\qquad 0\leq r<m
\]

Therefore, every integer has exactly one remainder belonging to the set:

\[
\{0,1,2,\ldots,m-1\}
\]

We can split the proof into m cases by remainder. For instance, when m = 3, an integer has the form \(3k\), \(3k+1\), or \(3k+2\). This split is useful when the proposition involves divisibility by 3 or the remainder of an expression.

### 2.3. Splitting by program conditions

An if/else statement creates two branches:

- The tested condition is true.
- The tested condition is false.

If the condition is A, the two cases \(A\) and \(\neg A\) are always exhaustive and mutually exclusive in classical logic. Therefore, to prove a program with two branches, we usually prove each branch separately under its corresponding hypothesis.

If the program has multiple else if branches, the order of checks must be considered. The actual branches are not merely the conditions written individually; the second branch also implicitly assumes all preceding conditions are false. A later section will illustrate this in a correctness proof.

## 3. Example 1: The product of two consecutive integers is always even

**Proposition.** For every integer n, the product \(n(n+1)\) is even.

**Proof.** Since n is an integer, either n is even or n is odd. We consider two cases.

**Case 1: n is even.**

By the definition of an even number, there exists \(k\in\mathbb Z\) such that \(n=2k\). Then:

\[
n(n+1)=2k(2k+1)=2\bigl(k(2k+1)\bigr)
\]

Since \(k(2k+1)\) is an integer, the product n(n+1) has the form 2 times an integer, so it is even.

**Case 2: n is odd.**

By the definition of an odd number, there exists \(k\in\mathbb Z\) such that \(n=2k+1\). Then:

\[
\begin{aligned}
n(n+1)
&=(2k+1)(2k+2)\\
&=2(2k+1)(k+1)
\end{aligned}
\]

Since \((2k+1)(k+1)\) is an integer, the product n(n+1) is even.

The two cases even and odd cover all integers. In both cases, the conclusion holds. Therefore, for every integer n, \(n(n+1)\) is even. \(\square\)

**Point to note:** we do not need to test each integer individually. Splitting by parity groups infinitely many integers into two groups, and one general argument handles each group in full.

## 4. Example 2: The square of an integer leaves remainder 0 or 1 when divided by 4

**Proposition.** For every integer n:

\[
n^2\equiv 0\pmod 4
\quad\text{or}\quad
n^2\equiv 1\pmod 4
\]

**Proof.** Every integer n is even or odd.

**Case 1: n is even.**

Write \(n=2k\), with \(k\in\mathbb Z\). Then:

\[
n^2=(2k)^2=4k^2
\]

Therefore, \(n^2\) is divisible by 4 and leaves remainder 0.

**Case 2: n is odd.**

Write \(n=2k+1\), with \(k\in\mathbb Z\). Then:

\[
\begin{aligned}
n^2&=(2k+1)^2\\
&=4k^2+4k+1\\
&=4(k^2+k)+1
\end{aligned}
\]

Therefore, \(n^2\) leaves remainder 1 when divided by 4.

The two cases cover all integers, so the proposition is proved. \(\square\)

This example illustrates choosing cases by modulo. If a problem asks for the remainder when divided by m, consider representing n as \(mq+r\) for each valid value of r. Doing so may produce more cases than parity splitting, but each case still has a clear algebraic structure.

## 5. Example 3: Absolute value is always non-negative

**Proposition.** For every real number x:

\[
|x|\geq 0
\]

By definition:

\[
|x|=
\begin{cases}
x & \text{if } x\geq 0,\\
-x & \text{if } x<0.
\end{cases}
\]

**Proof by cases.**

**Case 1: \(x\geq 0\).**

By the definition of absolute value, \(|x|=x\). By the hypothesis of this case, \(x\geq 0\), so \(|x|\geq 0\).

**Case 2: \(x<0\).**

By definition, \(|x|=-x\). From \(x<0\), multiplying both sides by -1 and reversing the inequality gives \(-x>0\). Thus \(|x|>0\), so \(|x|\geq 0\).

The two cases \(x\geq0\) and \(x<0\) are exhaustive, disjoint, and cover the set of real numbers. Thus the absolute value of every real number is non-negative. \(\square\)

In this example, the first case includes x = 0. If we split into x positive, x equal to 0, and x negative, we still have a valid proof, though with one extra case. Choose a split that is just enough to make the argument clear.

## 6. Example 4: Proving a function finding the larger value satisfies its specification

Proof by cases is not only used for arithmetic proofs. It is also a natural way to prove the correctness of programs with conditional branches.

Consider a function that returns the larger of two values a and b:

~~~text
function max(a, b):
    if a >= b:
        return a
    else:
        return b
~~~

We want to prove that the result r satisfies the specification:

\[
r\geq a\quad\land\quad r\geq b
\]

and:

\[
r=a\quad\lor\quad r=b
\]

In other words, the result is no smaller than either input and must equal one of the two values.

**Proof.** Because two values a and b are comparable in the number set under consideration, one of the two conditions \(a\geq b\) or \(a<b\) must hold. These two cases are mutually exclusive and cover every pair a, b.

**Case 1: \(a\geq b\).**

The if condition is true, so the program returns \(r=a\). From \(a\geq b\), we have:

\[
r=a\geq b,\qquad r=a\geq a
\]

The result equals one of the two inputs and is no smaller than the remaining input. The specification is satisfied.

**Case 2: \(a<b\).**

The if condition is false, so the program enters the else branch and returns \(r=b\). From \(a<b\), we have:

\[
r=b>a,\qquad r=b\geq b
\]

The result equals one of the two inputs and is no smaller than the remaining input. The specification is also satisfied.

The two cases cover all comparison possibilities between a and b. Since each branch returns a value satisfying the specification, the function returns the maximum of the two inputs. \(\square\)

**Where is the equality case handled?** If \(a=b\), the condition \(a\geq b\) is true, so the program returns a. Because a equals b, the result is still the maximum value. There is no need to add a separate branch for the equality case.

This example shows that a program proof needs to connect three components: the branch condition, the action in the branch, and the output specification. Merely saying "if the condition is true then return a" is not enough; we must use the branch's hypothesis to prove that the result satisfies the specification.

## 7. Proofs with many cases

When a variable has multiple possibilities, we can create three or more cases. For instance, to analyze the sign of a real number x, use:

\[
x<0,\qquad x=0,\qquad x>0
\]

To analyze the remainder when divided by 5, use:

\[
n=5q+r,\qquad r\in\{0,1,2,3,4\}
\]

Where q is an integer. These five cases are exhaustive and pairwise mutually exclusive by the Euclidean division theorem.

### 7.1. Example with three cases

**Proposition.** For every real number x, we have:

\[
x^2+1>0
\]

We split into three cases according to the sign of x.

- If \(x<0\), then \(x^2\geq0\), so \(x^2+1\geq1>0\).
- If \(x=0\), then \(x^2+1=1>0\).
- If \(x>0\), then \(x^2\geq0\), so \(x^2+1\geq1>0\).

The three cases cover all real numbers. In each case, the expression is positive, so the proposition holds for all x. \(\square\)

In this example, we could also prove it more shortly using the property \(x^2\geq0\). Proof by cases is still a valid method, though not always the shortest way. Use it when splitting helps clarify hypotheses or handle different branches.

### 7.2. Each case does not need the same style of reasoning

One case may use algebraic manipulation, another may use a definition, and the remaining case may use a previously proved result. What must stay uniform is that the final conclusion is the same.

For example, when proving a condition about a data structure, the empty-list case may be handled from the definition; the single-element list case may be deduced directly; the multi-element case may use induction or properties of the operation. Splitting into cases organizes the proof, while the technique inside each case can differ.

## 8. Proof by cases in algorithm proofs

An algorithm often has processing branches based on input values or the current state. To prove the algorithm correct, we can split the input domain according to the conditions the program checks.

### 8.1. if/else conditions

For the code segment:

~~~text
if condition:
    branch_A
else:
    branch_B
~~~

We prove:

- If condition is true, branch_A produces a state or result satisfying the requirement.
- If condition is false, branch_B produces a state or result satisfying the requirement.

The two true/false cases of a Boolean condition cover all possibilities. This structure corresponds directly to proof by cases.

### 8.2. if/else if chains

Consider:

~~~text
if x < 0:
    result = "negative"
else if x == 0:
    result = "zero"
else:
    result = "positive"
~~~

The actual branches correspond to:

1. \(x<0\).
2. \(x\geq0\land x=0\), equivalent to \(x=0\).
3. \(x\geq0\land x\ne0\), equivalent to \(x>0\).

The second branch is checked after the first branch fails. The last branch is executed only if both preceding conditions are false. Therefore, when proving, one must use the actual effective condition of each branch, not just look solely at the condition expression written after the else if keyword.

The final three branches are mutually exclusive and cover the set of real numbers. If one drops the condition \(x\geq0\) when interpreting the second branch or fails to deduce \(x>0\) in the last branch, an important part of the argument may be missed.

### 8.3. Boundary cases in algorithms

Some algorithms have different handling for:

- Empty data and nonempty data.
- Single-element arrays and multi-element arrays.
- Values inside the valid domain and outside the valid domain.
- Pointers or indices at the beginning, middle, and end of a structure.
- Graphs with no edges, one edge, or many edges.

It is not always necessary to create a separate case for each value. Split according to the conditions that change the behavior or the reasoning. For example, for an algorithm finding the maximum element in a nonempty array, the single-element array case is a simple base case; the multi-element case can rely on an invariant during traversal.

### 8.4. Case coverage and testing

Testing can use input groups similar to the cases in a proof: negative numbers, 0, positive numbers; empty arrays, single-element arrays, multi-element arrays; boundary values and interior values.

However, testing a few examples in each group does not replace a general proof. A program may run correctly on the selected cases yet still fail on an untested input. Proof by cases reasons over every element in each group, based on definitions and hypotheses, rather than merely observing a few execution outcomes.

## 9. How to check the exhaustiveness of cases

A proof can reason very accurately in each case yet still be incomplete if it misses part of the domain. Therefore, verifying exhaustiveness must be treated as a separate step.

Some checking methods:

**Using the definition of a partition.** If splitting by even/odd, prove or cite that every integer is even or odd and cannot be both even and odd.

**Using order relations.** For two real numbers a, b, exactly one of the three possibilities \(a<b\), \(a=b\), \(a>b\) occurs. If only the larger value needs to be chosen, the first two possibilities can be merged into \(a\leq b\) and the remaining case \(a>b\).

**Using Euclidean division.** For an integer n and positive m, the remainder r always belongs to \(\{0,\ldots,m-1\}\). This is the basis for splitting modulo m.

**Using negation.** To check whether the cases miss anything, try assuming there exists an object belonging to none of the cases. If that contradicts the hypotheses or the definition of the domain, the split is exhaustive.

**Checking boundary values.** If using conditions \(x<0\) and \(x>0\), ask where x = 0 is handled. If using \(i< n-1\) and \(i>n-1\), ask where \(i=n-1\) is handled. Boundary values often expose gaps in a partition.

## 10. Common mistakes

**Missing boundary cases.** Splitting real numbers into x negative and x positive omits x = 0. One must add the zero case or use one of the two conditions with equality included.

**Using cases that do not cover the hypotheses.** Considering only n even and n divisible by 3 does not cover all integers. These two conditions are not mutually exclusive possibilities and still omit many other values.

**Assuming cases must be mutually exclusive.** For proving a conclusion, exhaustiveness is the essential condition. Overlapping cases can still be used provided the conclusion is proved in every case.

**Proving one case and inferring all.** For example, checking n = 2 and seeing \(n(n+1)\) is even does not prove the proposition holds for all n. Each case must be proved generally using variables and definitions.

**Using a hypothesis from another case.** When considering \(x<0\), one cannot use \(x\geq0\). Record the current case hypothesis clearly before manipulating.

**Not explaining why the cases cover the domain.** A plausible-looking list of cases is not yet a complete proof. Justification from definitions, ordering, or theorems is needed.

**Confusing proof by cases with trial enumeration.** Listing several values only checks examples. A proof must handle every value belonging to each case.

**Splitting into too many unnecessary cases.** If a property can be proved directly, splitting into many groups can make the argument longer and increase the risk of error. Choose a splitting criterion that simplifies the proof.

**Not analyzing else if semantics properly.** A later branch is executed only when preceding branches were not taken. Ignoring cumulative negated conditions can make branch reasoning inaccurate.

## 11. Practical workflow

When encountering a proposition that can be proved by cases, follow these steps:

1. **Write clearly what must be proved.** Identify variables, domain, and the exact conclusion.
2. **Find the property that changes the reasoning.** Consider parity, sign, remainder, order relation, emptiness, or branch conditions.
3. **Define each case.** Write using inequalities, equalities, logical conditions, or algebraic representations.
4. **Check exhaustiveness.** Prove every valid object belongs to at least one case.
5. **Check mutual exclusivity if needed.** If a partition is desired, verify no object lies in two cases. If overlap exists, ensure the reasoning still handles it.
6. **Prove each case.** Use only the general hypotheses and the hypothesis of the current case.
7. **Combine results.** State clearly that because the cases cover the domain and the conclusion holds in each case, the proposition holds on the entire domain.
8. **Test counterexamples and boundary values.** This helps detect an incomplete split or a misapplied hypothesis.

A complete proof does not consist solely of algebraic manipulations. It must also show the reader why such a split is justified and why no unexamined situations remain.

## 12. Self-check exercises

### Exercise 1: Splitting by parity

Prove that for every integer n, \(n^2+n\) is even.

**Hint:** Consider two cases: n even and n odd. In each case, write n in the form \(2k\) or \(2k+1\).

**Brief answer:** If \(n=2k\), then \(n^2+n=2k(2k+1)\), which is even. If \(n=2k+1\), then \(n^2+n=(2k+1)(2k+2)=2(2k+1)(k+1)\), which is also even. The two cases cover all integers.

### Exercise 2: Splitting by sign

Prove that for every real number x, \(|x|=0\) if and only if \(x=0\).

**Hint:** Consider x negative, x equal to 0, and x positive by the definition of absolute value.

**Brief answer:** If x = 0 then \(|x|=0\). Conversely, if x < 0 then \(|x|=-x>0\); if x > 0 then \(|x|=x>0\). Therefore only the case x = 0 gives an absolute value equal to 0.

### Exercise 3: Splitting by remainder

Prove that the square of every integer divided by 3 can only leave remainder 0 or 1.

**Hint:** Write \(n=3k\), \(n=3k+1\), or \(n=3k+2\).

**Brief answer:** If n = 3k then \(n^2=9k^2\), remainder 0. If n = 3k+1 then \(n^2=9k^2+6k+1=3(3k^2+2k)+1\), remainder 1. If n = 3k+2 then \(n^2=9k^2+12k+4=3(3k^2+4k+1)+1\), remainder 1. The three cases cover all integers by the Euclidean division theorem.

### Exercise 4: Checking exhaustiveness

Someone wants to prove that every real number x satisfies \(x^2\geq x\), and splits into two cases: x negative and x positive. Point out the issues in the argument and determine whether the proposition holds for all real numbers.

**Answer:** The split into x negative and x positive is incomplete because it omits x = 0. One can use two cases \(x\leq0\) and \(x>0\), or three cases \(x<0\), x = 0, and \(x>0\). However, adding the missing case is still not enough to prove the proposition, because the proposition itself is false for all real numbers. For instance, for \(x=\frac12\), we have \(x^2=\frac14<\frac12=x\). In fact, \(x^2\geq x\) holds when \(x\leq0\) or \(x\geq1\), since \(x^2-x=x(x-1)\geq0\) in those two regions; it is false when \(0<x<1\). This example shows that one must check both the exhaustiveness of the cases and the truth of the conclusion in each case.

### Exercise 5: Proving program branches

Consider the function:

~~~text
function absoluteValue(x):
    if x >= 0:
        return x
    else:
        return -x
~~~

Prove that the function returns \(|x|\) for every real number x.

**Brief answer:** If \(x\geq0\), the function returns x, which matches the definition of absolute value. If \(x<0\), the function returns -x, which also matches the definition. The two true/false cases of the condition cover all real numbers, so the function returns \(|x|\).

## Conclusion

Proof by cases relies on a simple principle: if every possibility is covered and the conclusion holds in each possibility, the conclusion holds on the entire domain. To use this method accurately, choose an appropriate splitting criterion, verify exhaustiveness, state the hypothesis of each case, and combine the results clearly. From proving parity and remainder properties to verifying if/else branches, this method helps turn a general argument into smaller parts that can be checked and explained.
