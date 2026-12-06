# Common mistakes in base cases and inductive hypotheses

Mathematical induction proofs usually have a short structure: prove the statement holds at the first step, then prove that whenever the statement holds at one index it also holds at the next index. However, a proof can be wrong even if its form looks very much like standard induction. The cause usually lies in choosing the wrong index domain, missing the base case, making the inductive hypothesis too weak, using the inductive step outside the proved range, or performing invalid algebraic transformations.

These mistakes have direct consequences in computer science. Proving correctness of recursive algorithms, proving recurrence formulas, analyzing tree structures, and establishing loop invariants all require accurately identifying the initial state and state-transition relation. A discrepancy in the base step can invalidate the entire argument; an insufficiently strong hypothesis can make it impossible to complete the inductive step.

The lesson belongs to the Induction and Invariants chapter of COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS. The goal is to train the ability to diagnose and fix a proof, while distinguishing ordinary induction, strong induction, structural induction, and loop invariants.

## Learning objectives

After the lesson, learners will be able to:

- Accurately identify the index domain over which a statement needs to be proved.
- Choose base cases matching the domain and recurrence formula.
- Recognize cases that require multiple base cases.
- Distinguish a true yet too-weak inductive hypothesis from a sufficiently strong hypothesis.
- Choose ordinary induction, strong induction, or structural induction appropriately for the situation.
- Detect jumps that only prove one index class or one residue modulo a number.
- Avoid circular reasoning and non-equivalent algebraic transformations.
- Establish loop invariants at the right point of checking.
- Fix invalid proofs by adjusting the domain, base cases, or hypothesis.
- Self-check the completeness of an inductive proof.

## 1. Standard structure of an inductive proof

### 1.1. Statement and index domain

Suppose we need to prove a statement \(P(n)\) holds for all integers \(n\geq n_0\). An inductive proof usually has two parts:

**Base step:** prove:

\[
P(n_0)
\]

**Inductive step:** for any integer k satisfying \(k\geq n_0\), prove:

\[
P(k)\Longrightarrow P(k+1)
\]

Combining both parts, deduce \(P(n)\) holds for all \(n\geq n_0\).

The condition \(k\geq n_0\) in the inductive step is essential. We must not use the formula or hypothesis at indices where they have not been defined or proved yet.

### 1.2. The statement to be proved must be written clearly

Before starting, determine:

- What does \(P(n)\) say?
- Which set does n belong to: natural numbers, integers, positive numbers, or another ordered set?
- Is the starting index \(0\), \(1\), \(2\), or another value?
- Does the statement hold for all n in the domain or only for n in one class, such as even numbers?

Do not begin with "we use induction" before identifying the domain. A proof may hold for \(n\geq3\) yet fail to prove the conclusion for \(n\geq1\).

### 1.3. Model example: sum of the first natural numbers

Prove:

\[
1+2+\cdots+n=\frac{n(n+1)}2
\quad\text{for all }n\geq1.
\]

Let \(P(n)\) be the equality above.

**Base step:** for n = 1:

\[
1=\frac{1(1+1)}2=1
\]

Thus \(P(1)\) is true.

**Inductive step:** assume \(P(k)\) is true:

\[
1+2+\cdots+k=\frac{k(k+1)}2
\]

Then:

\[
\begin{aligned}
1+2+\cdots+k+(k+1)
&=\frac{k(k+1)}2+(k+1)\\
&=\frac{(k+1)(k+2)}2
\end{aligned}
\]

This is precisely \(P(k+1)\). It follows that the formula holds for all \(n\geq1\).

This example illustrates all three elements: a clear statement, a base case matching the starting index, and an inductive step using the exact hypothesis \(P(k)\).

## 2. Mistake of choosing the wrong index domain

### 2.1. Using a base step that does not match the domain

If the problem asks to prove \(P(n)\) for all \(n\geq2\), checking only \(P(1)\) does not prove the statement at the starting point of the domain. Conversely, if the domain starts from n = 0, checking \(P(1)\) and then applying the step \(P(k)\Rightarrow P(k+1)\) for \(k\geq1\) skips \(P(0)\).

Rule: the base step must cover the exact first point required by the conclusion. If there are multiple starting points, all of them must be checked.

### 2.2. Statement holding only from a threshold onward

Consider the statement:

\[
P(n):\quad 2^n>n^2
\]

This statement does not hold for all \(n\geq1\): at n = 2, we have \(4=4\); at n = 3, \(8<9\); at n = 4, \(16=16\). The statement also happens to hold at n = 1, yet n = 5 is the threshold from which onward it holds for every index.

To prove the conclusion holds for all \(n\geq5\), choose base case \(P(5)\):

\[
2^5=32>25=5^2
\]

Assume \(P(k)\) holds for \(k\geq5\), i.e., \(2^k>k^2\). Then:

\[
2^{k+1}=2\cdot2^k>2k^2
\]

Since:

\[
2k^2-(k+1)^2=k^2-2k-1>0
\quad\text{for }k\geq5,
\]

we have \(2^{k+1}>(k+1)^2\). The inductive step is complete.

If the statement "for all \(n\geq1\)" is kept unchanged, one cannot fix the proof by choosing base case n = 5; one must either revise the conclusion or find a different true statement.

### 2.3. Confusing whether natural numbers start at 0 or 1

Some texts define:

\[
\mathbb N=\{0,1,2,\ldots\}
\]

while other texts use \(\mathbb N=\{1,2,3,\ldots\}\). Therefore, write the specific domain explicitly rather than relying on the symbol \(\mathbb N\) when the starting index affects the proof.

For a recurrence sequence \(a_0=1\), the natural base case is n = 0. If the problem uses the sequence \(a_1=1\), the base case is n = 1. One cannot arbitrarily switch conventions mid-proof.

### 2.4. Mistake of using a formula outside its domain of definition

Suppose \(a_n\) is defined only for \(n\geq1\). When writing an inductive step containing \(a_{k-1}\), we must ensure \(k-1\geq1\), i.e., \(k\geq2\). If the base step is only \(P(1)\), the transition step may not be valid at k = 1.

Check every index appearing in the recurrence formula, not only the index of \(P(k)\).

## 3. Mistake of omitting the base step or lacking necessary base cases

### 3.1. Writing only the inductive step

The statement:

\[
P(n):\quad n^2+n+41\text{ is prime}
\]

does not hold for all positive integers n. For instance, at n = 40:

\[
40^2+40+41=1681=41^2
\]

Writing only a transformation from \(P(k)\) to \(P(k+1)\), even if that transformation is valid, proves nothing at all without a verified starting case.

Logically, the implication rule:

\[
P(k)\Rightarrow P(k+1)
\]

allows transmitting truth from a known point. If no point has been proved true yet, there is no starting point to transmit from.

### 3.2. Insufficient base steps for multi-step recurrences

Consider the Fibonacci sequence:

\[
F_0=0,\qquad F_1=1,\qquad
F_n=F_{n-1}+F_{n-2}\quad(n\geq2)
\]

To prove a property of every \(F_n\), the inductive step uses two preceding terms. Therefore, two base steps \(P(0)\) and \(P(1)\) are normally required.

If only \(P(0)\) is checked, one cannot deduce \(P(1)\) using the recurrence formula, which applies only from n = 2. If \(P(1)\) is omitted, the chain of reasoning breaks.

### 3.3. How many base steps are needed?

If the inductive step wants to prove \(P(k+1)\) by using:

\[
P(k),P(k-1),\ldots,P(k-r+1),
\]

then r consecutive base cases are usually needed to start the induction.

For example, the recurrence:

\[
a_n=2a_{n-1}+a_{n-3}
\]

depends on indices at distances 1 and 3 from n. When building an inductive proof, one must check initial cases so that the first step using the recurrence references only cases already established.

One should not mechanically pick exactly three base cases just upon seeing \(a_{n-3}\) in every problem. The number of required base cases depends on the domain where the recurrence applies and how the inductive step is written; identify the smallest index where the formula is allowed to be used.

### 3.4. True base cases unrelated to the inductive step

A proof might check \(P(1)\), and then prove \(P(k)\Rightarrow P(k+2)\). These two parts do not prove \(P(2)\), \(P(4)\), and may only transmit along odd indices.

To prove for all positive integers, one must ensure the transition steps cover the entire domain, such as using two base cases \(P(1),P(2)\) with step \(P(k)\Rightarrow P(k+2)\), or using a unit step \(P(k)\Rightarrow P(k+1)\).

## 4. Mistake of choosing an inductive hypothesis that is too weak

### 4.1. A true hypothesis may not be enough to use

In the inductive step, we are allowed to assume the statement \(P(k)\) is true. However, there are problems where the content of \(P(k)\) does not provide enough information to deduce \(P(k+1)\).

This is not necessarily evidence that the statement is false. It may be necessary to replace the statement with a stronger statement containing enough information for the transition step to work.

### 4.2. Example: representing numbers using 3- and 5-cent stamps

Consider the statement:

\[
P(n):\quad n=3a+5b
\]

with \(a,b\) non-negative integers. We want to prove every \(n\geq8\) can be represented this way.

Base cases:

\[
\begin{aligned}
8&=3+5\\
9&=3+3+3\\
10&=5+5
\end{aligned}
\]

A weak inductive hypothesis often leads to a dead end: knowing n can be represented allows adding 3 to represent \(n+3\), yet that does not directly yield a representation of \(n+1\).

### 4.3. Fixing with strong induction

Assume every integer from 8 to k can be represented, with \(k\geq10\). Consider \(k+1\):

\[
(k+1)=3+(k-2)
\]

Since \(8\leq k-2\leq k\), by the strong inductive hypothesis, \(k-2\) can be represented in the form \(3a+5b\). Adding one 3-stamp, \(k+1\) can also be represented.

Combining the three base cases 8, 9, 10, it follows that every \(n\geq8\) can be represented.

### 4.4. Fixing by strengthening the statement

Another way is using ordinary induction while setting:

\[
Q(n):\quad P(n)\land P(n+1)\land P(n+2)
\]

In the base step, prove \(Q(8)\) using the three equalities above.

Assume \(Q(k)\) holds. Then \(P(k)\), \(P(k+1)\), \(P(k+2)\) are known. From the representation of k, add a 3-stamp to get a representation of \(k+3\). Thus:

\[
P(k+1),\quad P(k+2),\quad P(k+3)
\]

all hold, meaning \(Q(k+1)\) holds.

Both fixes make clear what was missing: to reach the next index, information about several previous indices or a block of consecutive cases is needed.

## 5. Mistake of misusing ordinary induction and strong induction

### 5.1. Ordinary induction

Ordinary induction uses the hypothesis:

\[
P(k)
\]

to prove \(P(k+1)\). It is suitable when the state at the next step only needs the property at the immediately preceding step.

### 5.2. Strong induction

Strong induction allows assuming:

\[
P(n_0),P(n_0+1),\ldots,P(k)
\]

are all true, and using one or more of those cases to prove \(P(k+1)\).

It is especially useful when an object is decomposed into smaller objects that do not necessarily have size equal to k.

### 5.3. Example: every integer greater than 1 has a prime factorization

Prove every integer \(n\geq2\) can be written as a product of prime numbers.

**Base case:** n = 2 is prime, so it already has a factorization.

**Strong inductive step:** assume every integer from 2 to k has a prime factorization. Consider \(k+1\):

- If \(k+1\) is prime, it is already a product of one prime factor.
- If \(k+1\) is composite, there exist a, b such that:

\[
k+1=ab,\qquad 2\leq a,b\leq k
\]

By the strong inductive hypothesis, both a and b have prime factorizations. Combining both factorizations gives a prime factorization of \(k+1\).

Thus the conclusion holds for all \(n\geq2\).

### 5.4. When is strong induction not needed?

Strong induction is not automatically better than ordinary induction. If the next step depends only on \(P(k)\), ordinary induction is concise and sufficient. The two forms of induction are equivalent in logical strength over non-negative integers, yet the presentation matching the dependency structure of the problem may differ.

A common mistake is forcing ordinary induction when a result at an earlier index is needed, and then silently using cases that were not assumed. Explicitly state which hypothesis is being used.

## 6. Mistake of an inductive step failing to cover the entire domain

### 6.1. Two-unit jump

Suppose we have proved:

\[
P(k)\Longrightarrow P(k+2)
\]

and checked \(P(1)\). Then we only deduce:

\[
P(1),P(3),P(5),P(7),\ldots
\]

There is no conclusion about the even indices. To prove for all positive integers, one must add \(P(2)\) as a base case and use the two-unit jump, or use a one-unit inductive step.

This is a coverage error: each individual transition step may be completely valid yet the chain of steps does not pass through every element in the domain.

### 6.2. Modular jump

In general, if the inductive step only moves from k to \(k+r\), the indices can be partitioned into r congruence classes modulo r. At least one base case is needed for each class we want to prove, or an additional argument connecting the classes.

For example, the step \(P(k)\Rightarrow P(k+3)\) does not automatically prove cases with remainders 0, 1, and 2 modulo 3 at the same time.

### 6.3. Inductive step having a stronger starting condition than the base case

Sometimes a transformation holds only for \(k\geq2\), yet we write it as if it held for all \(k\geq1\). Then base case \(P(1)\) is insufficient to start the first step. One must:

- Separately prove case \(P(2)\), then apply the transition step from k = 2; or
- Find another transition step valid right from k = 1.

Never skip the first case merely because the formula looks true at large indices.

## 7. Mistake of circularly using the inductive hypothesis

### 7.1. Using what is to be proved as a hypothesis

In the inductive step, we may only assume \(P(k)\) or statements already in the strong inductive hypothesis. One must not directly assume \(P(k+1)\), a result equivalent to it, or a larger unproved case.

A self-check is to label each line:

- Which line is the inductive hypothesis?
- Which line is a definition or already-known result?
- Which line needs to be deduced?

If the conclusion \(P(k+1)\) already appears among the premises, the argument is circular.

### 7.2. Example: the common-element two-group argument

A famous false argument claims that in any group of horses, all horses have the same color:

1. \(P(n)\): in every group of n horses, all horses have the same color.
2. \(P(1)\) is true because a group has only one horse.
3. Assume \(P(k)\) holds for every group of k horses.
4. Consider a group of k+1 horses. The group of the first k horses has the same color by the hypothesis; the group of the last k horses also has the same color by the hypothesis. If the two groups have a common element, their colors must match, so all k+1 horses have the same color.

The flaw lies in step 4 when k = 1. The first group contains only the first horse, and the last group contains only the second horse; the two groups have no common element. Therefore one cannot link the colors of the two horses. The inductive step fails to prove \(P(2)\), so the entire argument fails.

For larger k, the intersection may be nonempty, but induction requires the transition step to hold at every k in the domain, especially the very first step after the base case.

### 7.3. Assuming an unproved case

In strong induction, if one wants to use \(P(k-2)\) to prove \(P(k+1)\), one must ensure:

\[
k-2\geq n_0
\]

and \(P(k-2)\) lies in the assumed range. If \(k-2<n_0\), we are using an unproved case. Increase the number of base cases or adjust the starting threshold of the inductive step.

## 8. Algebraic transformation mistakes in the inductive step

### 8.1. Dividing by an expression that can equal 0

A common transformation is dividing both sides by an expression. Division is valid only when that expression has been proved nonzero across the entire domain under consideration.

For example, from \(a=b\) follows:

\[
a^2=ab
\]

Subtract \(b^2\):

\[
(a-b)(a+b)=b(a-b)
\]

If we divide both sides by \(a-b\), we obtain \(a+b=b\), i.e., a = 0. Yet initially \(a=b\), so \(a-b=0\); the division divided by 0 and is invalid.

In inductive proofs, this error can occur when dividing by k, \(k-1\), \(P(k)\), or an index-dependent expression. One must check the nonzero condition before dividing.

### 8.2. Simplifying and losing cases

When squaring both sides, taking square roots, multiplying by an expression of unknown sign, or clearing denominators, one can introduce or lose solutions. A transformation is equivalent only if its conditions are guaranteed.

For example:

\[
x^2=4
\]

has two solutions \(x=2\) and \(x=-2\), not only \(x=2\). Taking a square root while forgetting the \(\pm\) sign can cause a proof to miss cases.

### 8.3. Using an unproved formula

In the inductive step, do not cite the very formula being proved as an intermediate transformation. When using an identity, inequality, or recurrence formula, explicitly state that it has already been proved or is a valid hypothesis.

### 8.4. Checking algebra by back-substitution

After transforming, one can:

- Expand both sides to check the equality.
- Substitute a small valid value of k to detect sign errors or off-by-one index shifts.
- Check nonzero denominator conditions.
- Check boundary cases where the transformation might lose validity.

Numeric checks do not replace a proof, yet they often catch calculation errors quickly.

## 9. Mistake of choosing the wrong statement to prove

### 9.1. Statement does not carry enough information

Sometimes the conclusion is true yet \(P(n)\) is chosen too narrowly. The inductive step needs an extra piece of information that the current statement does not preserve.

For example, to prove a sorting algorithm always returns a non-decreasing sequence, proving only "the last element is the largest element" may be insufficient to deduce orderedness of the entire prefix. A stronger statement could be:

> After processing i elements, the prefix of length i is sorted and contains the exact multiset of processed elements.

This statement stores both pieces of information needed for the next step: order and data preservation.

### 9.2. Strengthening the statement in a controlled way

A useful strategy:

1. Write clearly what needs to be proved at \(k+1\).
2. List the facts needed to deduce the conclusion.
3. Check whether hypothesis \(P(k)\) supplies all of those facts.
4. If anything is missing, add that information into \(P(k)\).
5. Prove the new statement holds at the base case.
6. Prove the new statement implies itself at the next step.
7. Finally deduce the original conclusion from the stronger statement.

One must not arbitrarily add a condition that is false at the base case or not preserved across the inductive step. The stronger statement must still hold over the entire domain.

### 9.3. Distinguishing "stronger" and "easier to prove"

A stronger statement carries more information, yet sometimes is easier to prove because it fits the recurrence structure. A weaker statement can be harder to use because it does not supply enough premises.

For example, with sequences, stating "every term is non-negative" may be too weak to prove a growth bound. A stronger statement may be needed, such as:

\[
0\leq a_n\leq C r^n
\]

so that the inductive step can directly control the growth rate.

## 10. Structural induction and omitting construction cases

### 10.1. When objects are not indexed by natural numbers

Not every induction problem progresses along n = 0, 1, 2, ... Objects like lists, trees, syntax expressions, and logical formulas are built by recursive rules. Then we use **structural induction**.

A recursive definition usually has:

- Base objects.
- Rules creating new objects from already-existing objects.

A structural induction proof must prove the statement holds for every base object and is preserved across every construction rule.

### 10.2. Example: property of lists

Lists of integers are built from:

- The empty list.
- If L is a list and x is an integer, then the list with head x and tail L is also a list.

To prove every list L has a non-negative number of elements, we need:

**Base case:** the empty list has length 0, so \(0\geq0\).

**Structural step:** assume the length of L is non-negative. When adding an element:

\[
|\operatorname{cons}(x,L)|=1+|L|\geq1
\]

Hence the length remains non-negative.

If the list definition also has another construction rule, the proof must cover that rule. Omitting a constructor means failing to prove for all objects.

### 10.3. Example: leaves and internal nodes of a full binary tree

A full binary tree can be defined recursively:

- A leaf is a full binary tree.
- If T1 and T2 are full binary trees, create an internal node having T1 and T2 as its two subtrees.

Let L(T) be the number of leaves and I(T) be the number of internal nodes. We prove:

\[
L(T)=I(T)+1
\]

**Base case:** if T is just a leaf:

\[
L(T)=1,\qquad I(T)=0
\]

The equality holds.

**Structural step:** assume the property holds for T1 and T2. Create tree T with a new internal node and those two subtrees:

\[
\begin{aligned}
L(T)&=L(T_1)+L(T_2)\\
&=(I(T_1)+1)+(I(T_2)+1)\\
&=I(T_1)+I(T_2)+2\\
&=I(T)+1
\end{aligned}
\]

Thus the property holds for all full binary trees.

### 10.4. Common mistakes

- Proving only the leaf case while forgetting the internal node creation step.
- Arbitrarily adding a condition that both subtrees must have the same size even though the definition does not require it.
- Assuming the property for subtrees yet failing to prove it is preserved when combining.
- Using induction on the number of nodes without showing how every larger tree is built from a smaller tree.

Stick strictly to the recursive definition of the structure; do not add or omit construction rules.

## 11. Loop invariants: base step and maintenance step

### 11.1. An invariant is a statement indexed by iteration count

A **loop invariant** is a statement that always holds at a designated point during loop execution. We can view the iteration count i as an index and prove the invariant by induction:

- **Initialization:** the invariant holds before the first iteration.
- **Maintenance:** if the invariant holds before an iteration and the loop body executes validly, the invariant still holds at the next check.
- **Termination:** when the loop stops, combine the invariant with the stopping condition to deduce the result to be proved.

These three parts correspond to the base case, inductive step, and using the statement at the final state.

### 11.2. Example: computing the sum from 1 to n

Consider the algorithm:

~~~text
sum = 0
i = 1
while i <= n:
    sum = sum + i
    i = i + 1
return sum
~~~

Assume n is a non-negative integer.

Choose the invariant at **the start of each check of the while condition**:

\[
\boxed{
sum=\frac{(i-1)i}{2}
}
\]

**Initialization:** before the first check, \(i=1\), \(sum=0\):

\[
0=\frac{(1-1)\cdot1}{2}
\]

The invariant holds.

**Maintenance:** assume before an iteration, the invariant holds and \(i\leq n\). After adding i to sum:

\[
sum_{\mathrm{new}}
=\frac{(i-1)i}{2}+i
=\frac{i(i+1)}2
\]

After incrementing i by 1, the new index is \(i_{\mathrm{new}}=i+1\). Therefore:

\[
sum_{\mathrm{new}}
=\frac{(i_{\mathrm{new}}-1)i_{\mathrm{new}}}{2}
\]

The invariant still holds at the start of the next check.

**Termination:** the loop stops when \(i=n+1\). Substituting into the invariant:

\[
sum=\frac{n(n+1)}2
\]

Thus the algorithm returns the required sum.

### 11.3. Timing mismatch mistake

If you choose an invariant at the start of the loop yet write a formula valid for the end of the loop, the initialization step may fail. Explicitly state whether the statement applies:

- Before checking the condition.
- After checking the condition yet before the loop body.
- After executing the loop body.

These three points have different variable states. Switching among them without updating indices often causes off-by-one errors.

### 11.4. Invariant too weak

Suppose you prove only that sum is non-negative in a loop summing positive numbers. That invariant is true, yet when the loop terminates, it is insufficient to deduce:

\[
sum=1+2+\cdots+n
\]

A useful invariant must be strong enough to prove correctness when combined with the stopping condition. It may be necessary to include both the summation formula and information about processed elements.

### 11.5. Invariant does not guarantee loop termination

Proving an invariant holds does not prove the algorithm stops. One needs an additional variant quantity such as the number of unprocessed elements, always non-negative and strictly decreasing across each iteration. When that quantity is a non-negative integer, it cannot decrease forever.

## 12. Procedure for diagnosing and fixing a proof

When reading an inductive proof, check in order:

1. **Statement:** is the statement \(P(n)\) well-defined and sufficiently precise?
2. **Domain:** where does index n run from, which set does it belong to, and what bounds exist?
3. **Base case:** has the exact first point been checked?
4. **Number of base cases:** does the recurrence or transition step need multiple initial cases?
5. **Transition step:** is \(P(k)\Rightarrow P(k+1)\) proved accurately over the entire required domain?
6. **Hypothesis:** does every used statement truly lie inside the inductive hypothesis?
7. **Indices:** do indices k−1, k−2, or k+r lie within the already-proved domain?
8. **Algebra:** is there division by 0, simplification losing cases, or using a one-way transformation as if it were an equivalence?
9. **Strength:** does the hypothesis carry enough information to complete the inductive step?
10. **Coverage:** does the transition step reach every index, or only one congruence class?
11. **Conclusion:** do the base cases and transition steps truly cover the entire stated domain?

If the proof fails, fix the exact root cause. It may require changing the starting threshold, adding base cases, strengthening the statement, using strong induction, or rewriting the timing of the invariant.

## 13. Summary table of mistakes and fixes

| Mistake | Symptom | How to fix |
|---|---|---|
| Wrong index domain | Base case does not match starting point | State the domain clearly and pick the right base case |
| Missing base case | Only the inductive step is present | Prove the starting case |
| Missing multiple base cases | Recurrence uses multiple prior terms | Add the cases needed to start |
| Hypothesis too weak | Cannot deduce the next step | Strengthen the statement or use strong induction |
| Non-covering jump | Only traverses one congruence class | Add base cases for the classes or change the transition step |
| Using out-of-domain indices | Unproved \(P(k-r)\) appears | Adjust threshold or add base cases |
| Circular reasoning | Assuming what needs to be proved | Separate hypothesis and conclusion clearly |
| Division by 0 | Denominator may equal 0 | Prove denominator is nonzero or split cases |
| Omitting constructor | Missing object construction case | Prove for every structural rule |
| Misaligned invariant timing | Initialization or maintenance off by one step | State the checking point explicitly |
| Invariant too weak | Does not deduce result at termination | Add information needed for the postcondition |
| Unproved termination | Only an invariant is present | Use a strictly decreasing quantity to prove termination |

## 14. Self-check exercises

### Exercise 1: Choosing the starting domain

To prove \(P(n)\) holds for all \(n\geq4\), what is usually the minimal base step of induction?

**Answer:** Prove \(P(4)\), then prove \(P(k)\Rightarrow P(k+1)\) for all \(k\geq4\).

### Exercise 2: Two-step recurrence

A sequence is defined by \(a_0=2\), \(a_1=3\), and \(a_n=a_{n-1}+a_{n-2}\) for \(n\geq2\). When proving a property of every term, why must both \(P(0)\) and \(P(1)\) usually be checked?

**Answer:** Because the recurrence step uses two preceding terms. To start at n = 2, both initial cases must be established.

### Exercise 3: Detecting a jump

We have \(P(1)\) and prove \(P(k)\Rightarrow P(k+2)\). Can we conclude P(n) holds for all positive n?

**Answer:** No. Only odd indices are covered. One must add a base case for the even class or replace it with a one-unit transition step.

### Exercise 4: Weak inductive hypothesis

For the 3- and 5-stamp problem, why does "k can be represented" not directly imply "k+1 can be represented" by adding one stamp?

**Answer:** Adding a stamp only increases the sum by 3 or 5, not by 1. One must use strong induction to consider \(k-2\), or strengthen the statement to say three consecutive numbers can all be represented.

### Exercise 5: Choosing strong induction

In the proof that every integer \(n\geq2\) can be factored into a product of prime numbers, why is strong induction suitable?

**Answer:** A composite number \(k+1\) can factor into \(ab\) where a and b are numbers smaller than \(k+1\), not necessarily equal to k. Strong induction allows using the property of all smaller numbers.

### Exercise 6: Finding the intersection flaw

A proof claims that the two groups \(\{a_1,\ldots,a_k\}\) and \(\{a_2,\ldots,a_{k+1}\}\) always have a common element. Does this hold at k = 1?

**Answer:** No. When k = 1, the two groups are \(\{a_1\}\) and \(\{a_2\}\), which are disjoint. The inductive step fails right at the first step.

### Exercise 7: Dividing by an expression

In a proof, we divide both sides by \(k-1\). What must be checked?

**Answer:** One must prove \(k-1\ne0\) across the entire domain of the inductive step. If k = 1 is allowed, one must split cases or adjust the threshold.

### Exercise 8: Structural induction

A tree data type has two construction rules: a leaf tree and an internal node combining two subtrees. Is proving the property for leaf trees while skipping internal nodes sufficient?

**Answer:** Not yet. One must prove the property is preserved when applying the rule that combines two subtrees.

### Exercise 9: Summation invariant

For the loop adding i from 1 to n, at what point is the invariant \(sum=i(i-1)/2\) stated?

**Answer:** At the start of each check of the while condition, before executing the loop body.

### Exercise 10: Invariants and termination

If a loop invariant has been proved to hold at every iteration, can we conclude the algorithm surely stops?

**Answer:** No. One must additionally prove the termination condition, usually by a non-negative quantity that strictly decreases across each iteration.

### Exercise 11: Fixing a false statement

The statement \(2^n>n^2\) is required to hold for all \(n\geq1\). Can we prove only from n = 5 and then conclude for the entire domain?

**Answer:** No. The statement is false at n = 3 and n = 4. One can revise the conclusion to hold for all \(n\geq5\), then prove base case n = 5 and the inductive step.

### Exercise 12: Strengthening the statement

When the inductive hypothesis is insufficient to prove the next step, what should be done?

**Answer:** Identify the missing information, construct a stronger yet still true statement, prove the base case for the new statement, and prove it is preserved through the inductive step.

## Conclusion

A valid inductive proof must match across index domain, base step, and transition relation. A missing or wrong base case leaves the reasoning chain without a starting point; a too-weak hypothesis leaves the transition step without enough data; an unsuitable jump may cover only part of the domain. Algebraic errors, circular reasoning, and omitting structural construction rules also invalidate proofs. When proving algorithms, the invariant must hold at initialization, be maintained across each iteration, and be strong enough to combine with the stopping condition to deduce the postcondition. Explicitly writing the statement, domain, hypothesis, and every index is the most reliable way to detect and fix these mistakes.
