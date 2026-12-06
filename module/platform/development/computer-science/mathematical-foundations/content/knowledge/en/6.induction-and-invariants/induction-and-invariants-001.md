# Principle of mathematical induction and index sets

Mathematical induction is a method for proving that a statement holds for every index in an integer domain with suitable structure. This method is commonly used to prove summation formulas, properties of sequences, loop bounds, and algorithm correctness. To apply it properly, it is necessary to clearly identify the **index set** that the statement refers to, the starting point of that set, and which indices the inductive transition step can reach.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, induction is a tool for reasoning about discrete structures and iterative behavior. An inductive proof does not consist only of a base step and an inductive step; it must also prove truth over the entire required index domain, including starting points and boundary cases.

## 1. Index-dependent statements

An induction problem usually requires proving that a statement \(P(n)\) holds for every \(n\) in an index set. For example:

- \(P(n)\): the sum \(1+2+\cdots+n\) equals \(n(n+1)/2\).
- \(P(n)\): a recursively defined sequence satisfies a closed-form formula.
- \(P(n)\): an algorithm correctly processes an array of \(n\) elements.
- \(P(n)\): a loop has maintained an invariant after \(n\) iterations.

It is important to state the domain of \(n\) explicitly. The following two statements have different starting points:

\[
P(n)\text{ holds for all }n\in\mathbb{N},\quad \mathbb{N}=\{0,1,2,\ldots\}
\]

and:

\[
P(n)\text{ holds for all }n\in\mathbb{Z},\ n\ge1
\]

Some texts define \(\mathbb{N}\) starting at 1, while others include 0. Because conventions can differ, state the index set explicitly instead of merely writing "for all natural numbers".

For example, the formula:

\[
1+2+\cdots+n=\frac{n(n+1)}{2}
\]

can be stated for \(n\ge1\). If the empty sum is extended to equal 0, it can also be stated for \(n\ge0\), where the sum from 1 to 0 is understood as 0. The choice of domain determines which base case must be proved.

## 2. Basic principle of mathematical induction

Let \(n_0\in\mathbb{Z}\). If both of the following conditions hold:

1. **Base case:** \(P(n_0)\) is true.
2. **Inductive step:** for every integer \(k\ge n_0\), if \(P(k)\) is true then \(P(k+1)\) is also true.

then:

\[
P(n)\text{ holds for all }n\in\mathbb{Z},\ n\ge n_0.
\]

The second condition can be written in the form:

\[
\forall k\ge n_0,\quad P(k)\rightarrow P(k+1)
\]

The index set proved is:

\[
S=\{n_0,n_0+1,n_0+2,\ldots\}
\]

The base case establishes the statement at the first element. The inductive step ensures that truth is transmitted from one index to the next. Combining both conditions yields \(P(n_0)\), \(P(n_0+1)\), \(P(n_0+2)\), and so on for every index in \(S\).

### 2.1. Why must both parts be proved?

If only the inductive step is proved, we have only shown that truth is transmitted from \(k\) to \(k+1\). We do not yet know that there is a true starting point to initiate that transmission process.

If only the base case is proved, we only know the statement holds at a single index. That does not guarantee the statement holds at subsequent indices.

For example, consider the false statement \(P(n)\): "\(n\) is an even number" for all \(n\ge0\). The base case \(P(0)\) is true, but the step \(P(k)\rightarrow P(k+1)\) is false: from \(k\) being even, it does not follow that \(k+1\) is even. Therefore, the principle of induction cannot be applied to conclude that all non-negative integers are even.

Another example shows that the inductive step can be true while the base case is false. Let \(P(n)\) be "\(n+1=0\)" over the non-negative integers. For every \(k\ge0\), \(P(k)\) is false, so the implication \(P(k)\rightarrow P(k+1)\) is vacuously true because the antecedent is false. However, the base case \(P(0)\) is also false. Thus, a valid inductive step without a true base case still fails to prove the statement for the index domain.

## 3. How to structure an inductive proof

An inductive proof should be presented in the following sequence:

1. State \(P(n)\) and the index set \(S\).
2. Prove the base case at the first index.
3. Assume \(P(k)\) holds for an arbitrary index in the allowed domain.
4. From the inductive hypothesis, deduce \(P(k+1)\).
5. Conclude that \(P(n)\) holds for every index in \(S\).

Assuming \(P(k)\) holds in the inductive step does not mean we have assumed the conclusion to be proved for all \(n\). We only temporarily assume the statement holds at an arbitrary index \(k\), and then prove it implies the next case. This is a conditional step of reasoning, not circular reasoning.

In proving the inductive step, one must use the exact hypothesis \(P(k)\), along with definitions and already-known results. One must not arbitrarily use \(P(k+1)\) when that is precisely the goal of the step being proved.

## 4. Complete example: formula for the sum of the first positive integers

**Proposition.** For every integer \(n\ge1\):

\[
1+2+\cdots+n=\frac{n(n+1)}{2}
\]

Let:

\[
P(n):\quad \sum_{i=1}^{n}i=\frac{n(n+1)}{2}
\]

**Base case.** For \(n=1\):

\[
\sum_{i=1}^{1}i=1
\]

and:

\[
\frac{1(1+1)}{2}=1
\]

Both sides are equal, so \(P(1)\) is true.

**Inductive step.** Assume \(P(k)\) is true for an arbitrary integer \(k\ge1\), that is:

\[
\sum_{i=1}^{k}i=\frac{k(k+1)}{2}
\]

We need to prove \(P(k+1)\):

\[
\begin{aligned}
\sum_{i=1}^{k+1}i
&=\sum_{i=1}^{k}i+(k+1)\\
&=\frac{k(k+1)}{2}+(k+1)\\
&=\frac{(k+1)(k+2)}{2}
\end{aligned}
\]

This is precisely the formula to be proved when substituting \(n=k+1\). Therefore \(P(k)\rightarrow P(k+1)\) holds for every \(k\ge1\).

By the principle of induction, the formula holds for every integer \(n\ge1\).

**Points to check in the example:**

- The index set is \(\{1,2,3,\ldots\}\), so the base case is \(n=1\).
- The inductive hypothesis is written accurately for \(k\).
- When moving to \(k+1\), the new sum must add exactly one term, \(k+1\).
- The final expression must match the original formula at \(n=k+1\).

If the empty sum is defined as 0 and we want the domain to start from \(n=0\), we can use the base case \(P(0)\). Then the inductive step must be proved for every \(k\ge0\). Both approaches are valid as long as the statement and proof use the same domain.

## 5. Induction on a finite index interval

Induction also applies to a finite segment:

\[
S=\{a,a+1,\ldots,b\}
\]

with \(a\le b\). To prove \(P(n)\) holds for every \(n\in S\), we need:

1. Prove \(P(a)\).
2. Prove \(P(k)\rightarrow P(k+1)\) for every \(k\) satisfying \(a\le k<b\).

There is no need to prove the transition step at \(k=b\), because \(b+1\) lies outside the index set under consideration.

For example, to prove a property holds for every array length from 0 to 100, we prove the base case at 0 and the transition step from \(k\) to \(k+1\) for \(0\le k<100\). Stating the upper bound explicitly avoids having to prove a case outside the requirement.

If \(a=b\), the index set has only one element. Then only \(P(a)\) needs to be proved; there is no transition step to perform.

## 6. When the index set does not start at 0 or 1

The principle of induction does not require the starting point to be 0 or 1. If the problem asks for \(P(n)\) to hold for every \(n\ge n_0\), we choose the base case right at \(n_0\).

For example, consider the inequality:

\[
2^n\ge n+1
\]

for \(n\ge0\).

- Base case \(n=0\): \(2^0=1\ge1\).
- Assume \(2^k\ge k+1\) for \(k\ge0\).
- Then:

\[
2^{k+1}=2\cdot2^k
\ge2(k+1)
\ge k+2
\]

because \(k\ge0\).

Thus the inequality holds for every \(n\ge0\).

If the problem only requires \(n\ge3\), we can choose the base case \(n=3\) and prove the transition step for \(k\ge3\). There is no need to prove the cases 0, 1, or 2 if they lie outside the required domain and are not used in the argument.

## 7. Step sizes larger than one unit

Not every proof transmits a property from \(k\) to \(k+1\). One may encounter a step size:

\[
P(k)\rightarrow P(k+d)
\]

with \(d>1\). With only this jump, a single base case usually covers only one residue class modulo \(d\).

For example, if one proves:

\[
P(k)\rightarrow P(k+2)
\]

then from \(P(0)\) one deduces \(P(2),P(4),P(6),\ldots\), i.e., the even indices. One cannot deduce \(P(1),P(3),P(5),\ldots\) without a base case for the odd index class.

To prove \(P(n)\) for all \(n\ge0\) using step size 2, two base cases can be used:

- \(P(0)\) to cover the even indices.
- \(P(1)\) to cover the odd indices.

Then prove the transition step \(P(k)\rightarrow P(k+2)\) for all \(k\ge0\). The two index sequences starting from 0 and 1 cover all non-negative integers.

In general, with step size \(d\), to cover all integers \(n\ge n_0\), one usually needs to prove the base cases:

\[
P(n_0),P(n_0+1),\ldots,P(n_0+d-1)
\]

and the transition step \(P(k)\rightarrow P(k+d)\) for all \(k\ge n_0\). Each base case covers a different residue class modulo \(d\).

If the index set originally consists only of multiples of \(d\), such as \(S=\{0,d,2d,\ldots\}\), only one base case and a corresponding transition step on that set itself are needed. One can set \(m=n/d\) and induct on \(m\).

## 8. Strong induction

In basic induction, the transition step only assumes \(P(k)\) to prove \(P(k+1)\). In **strong induction**, we are allowed to assume all previous cases are true.

Given the index domain \(n\ge n_0\), a commonly used form of strong induction requires:

1. Prove the necessary base cases. If the indices from \(n_0\) to \(n_0+r-1\) have been proved, this is a base block of \(r\) cases.
2. For each \(k\ge n_0+r-1\), assume \(P(j)\) holds for every \(j\) from \(n_0\) to \(k\), and then prove \(P(k+1)\).

Then \(P(n)\) holds for every \(n\ge n_0\).

The form of the strong inductive hypothesis is:

\[
P(n_0)\land P(n_0+1)\land\cdots\land P(k)
\]

in order to prove \(P(k+1)\).

Strong induction is useful when the current case depends on multiple smaller indices, not just the immediately preceding one. For example, a recursive algorithm may solve a problem of size \(n\) by calling subproblems of size \(n-2\), \(n-3\), or smaller.

### 8.1. Example: representing integers from 12 onward using 4 and 5

**Proposition.** Every integer \(n\ge12\) can be written in the form:

\[
n=4a+5b
\]

where \(a,b\) are non-negative integers.

**Base case.** We check the first four values:

\[
\begin{aligned}
12&=4\cdot3+5\cdot0\\
13&=4\cdot2+5\cdot1\\
14&=4\cdot1+5\cdot2\\
15&=4\cdot0+5\cdot3
\end{aligned}
\]

All four numbers have the required representation.

**Strong inductive step.** Assume that for some \(k\ge15\), every integer \(j\) satisfying \(12\le j\le k\) has a representation of the form \(4a+5b\). We need to prove \(k+1\) also has a representation.

Since \(k\ge15\), we have:

\[
12\le k-3\le k
\]

By the strong inductive hypothesis, there exist \(a,b\ge0\) such that:

\[
k-3=4a+5b
\]

Therefore:

\[
k+1=(k-3)+4=4(a+1)+5b
\]

Since \(a+1\) and \(b\) are still non-negative integers, \(k+1\) has the desired representation.

By strong induction, the proposition holds for every integer \(n\ge12\).

This example requires four base cases because the construction uses \(k-3\). If we started only with \(P(12)\), the proof step would not have sufficient grounds for indices 13, 14, and 15.

## 9. Index sets and recurrence forms of sequences

When a sequence is defined by a recurrence, the number of initial values depends on how many previous terms are used to determine the next term.

For example, the Fibonacci sequence is defined by:

\[
F_0=0,\qquad F_1=1
\]

and:

\[
F_{n+2}=F_{n+1}+F_n,\quad n\ge0
\]

To prove a property \(P(n)\) for every term, one usually needs two base cases \(P(0)\), \(P(1)\), and then an inductive step from two consecutive indices to prove \(P(n+2)\). A single base case is insufficient because the recurrence formula requires two previous values.

In general, if a recurrence of order \(r\) depends on the \(r\) immediately preceding consecutive values, one typically must provide \(r\) initial values and prove the inductive step starting from an index large enough so that every referenced index lies in the already-established domain. If the recurrence skips some indices, one must additionally check the residue classes that the rule generates; the number of initial values cannot simply be inferred from the terms appearing in the formula.

This is why one must read the indices in a recurrence formula carefully before choosing the base cases. The number of base cases is not always equal to one.

## 10. Index sets of negative integers or all integers

Basic mathematical induction is stated on an increasing sequence of indices starting from \(n_0\). If a problem asks to prove a statement for negative integers, one can change variables to reduce it to non-negative integers.

For example, to prove a property \(P(n)\) holds for all \(n\le0\), set \(m=-n\). Then \(m\ge0\), and we prove the corresponding statement \(P(-m)\) by induction on \(m\).

If a proof is needed for all integers \(n\in\mathbb{Z}\), one way to organize it is:

- Prove \(P(0)\).
- Prove the forward step: for all \(k\ge0\), \(P(k)\rightarrow P(k+1)\).
- Prove the backward step: for all \(k\le0\), \(P(k)\rightarrow P(k-1)\).

Then the forward step covers the non-negative integers and the backward step covers the non-positive integers. This approach needs two directions of reasoning because a forward step from 0 cannot by itself cover negative indices.

One should not mechanically apply the principle of induction on \(\mathbb{N}\) to all of \(\mathbb{Z}\) without specifying how to traverse the negative indices.

## 11. Principle of induction and the well-ordering property

One foundation of induction is the well-ordering property of the non-negative integers: every nonempty subset of \(\mathbb{N}\) has a least element.

Induction can be understood through a proof by contradiction based on this property. Suppose \(P(n_0)\) is true and the inductive step is valid, yet there exists an index \(n\ge n_0\) for which \(P(n)\) is false. Consider the set of false indices:

\[
B=\{n\ge n_0\mid P(n)\text{ is false}\}
\]

The set \(\{n-n_0\mid n\in B\}\) is a nonempty subset of \(\mathbb{N}\), so it has a least element; hence \(B\) has a least element \(m\). Since \(P(n_0)\) is true, \(m>n_0\). Because \(m\) is the smallest false element, \(P(m-1)\) must be true. The inductive step implies \(P(m)\) is true, contradicting \(m\in B\). Therefore no false index exists.

This argument explains why checking the base case and the successor step suffices to prove truth over the entire consecutive sequence of indices. If the index set lacks an appropriate order structure or the transition step does not cover it, the least-false-element argument may not apply.

## 12. Induction on structures and non-numeric objects

The idea of induction does not apply only to integers. For a recursively constructed structure, we can prove a property according to the way the structure is generated. This method is called **structural induction**.

For example, a binary tree can be defined recursively:

- The empty tree is a tree.
- If \(L\) and \(R\) are two trees, then a new node combined with \(L\) and \(R\) forms a tree.

To prove a property for all binary trees:

1. Prove the property holds for the empty tree or the defined base structures.
2. Assume the property holds for the two subtrees \(L\) and \(R\).
3. Prove the property holds for the new tree formed from a node together with those two subtrees.

This is the version of induction following how the structure is generated. The index set here is the set of trees generated by the recursive rules, not a consecutive segment of integers. The base obligations and construction step must match the structural definition itself.

## 13. Common mistakes when choosing index sets and base cases

1. **Omitting the starting point:** writing "for all \(n\)" without specifying whether \(n\) belongs to \(\mathbb{N}\), \(\mathbb{Z}\), or a finite segment.
2. **Choosing the wrong base case:** proving at \(n=1\) when the required domain starts at \(n=0\), or vice versa.
3. **Missing base cases for a jump:** using the step \(k\rightarrow k+2\) while proving only one initial value.
4. **Inductive step on the wrong domain:** proving for a few specific \(k\) instead of all \(k\) in the required domain.
5. **Using the goal in the inductive step:** assuming \(P(k+1)\) to prove \(P(k+1)\), making the argument circular.
6. **Ignoring recurrence indices:** a sequence depends on two or more previous values, yet only one base case is provided.
7. **Using forward induction for a negative domain:** having no argument covering indices smaller than the starting point.
8. **Forgetting the upper bound in a finite segment:** trying to prove a transition step outside the domain or omitting a final case.
9. **Confusing checking many examples with a proof:** true initial values do not replace the inductive step.

## 14. Procedure for selecting and checking the induction domain

Before writing a proof, carry out the following steps:

1. **Write the exact index set:** for example \(n\ge0\), \(n\ge1\), \(a\le n\le b\), multiples of 3, or all integers.
2. **Identify how indices connect:** whether the transition step is \(+1\), \(+d\), depends on multiple previous indices, or follows structural generation rules.
3. **Choose enough base cases:** one base case for a \(+1\) step; multiple base cases if a jump or recurrence requires them.
4. **State the inductive hypothesis:** assume only the cases allowed by the method, such as \(P(k)\) or all \(P(j)\) from the start of the domain up to \(k\).
5. **Prove the transition step on the right domain:** state the bounds of \(k\) clearly, ensuring all used indices are valid.
6. **Check against the conclusion domain:** verify that the base cases and index classes generated by the transition step cover the entire set to be proved.
7. **State the conclusion accurately:** restate the proposition and the index domain that has been proved.

A quick checklist:

| Question | What to verify |
|---|---|
| What is the index set? | The domain is stated explicitly, including bounds and starting convention |
| Are the base cases right? | Every required base index has been checked |
| Is the inductive step valid? | The hypothesis at prior index(es) implies the goal at the next index |
| Does the step cover the domain? | No residue class or start/end index is missed |
| How many initial values does a recurrence need? | The number of base cases matches the dependent terms |
| Does the conclusion match the scope? | Do not claim wider than the domain that was proved |

## Conclusion

The principle of mathematical induction proves a statement over an index sequence starting at \(n_0\) by establishing the base case and proving the transition step for all valid indices. The index set determines the starting point, upper bound, number of base cases, and the form of the inductive step to use.

With a step size greater than one, one must ensure every index class is covered. With a recurrence depending on multiple previous values, enough base cases are needed or strong induction should be used. With negative integers or recursive structures, one must choose an induction scheme matching the domain and object-generation rules. Identifying the domain properly before proving helps prevent missing cases and yields reliable arguments for formulas, sequences, and algorithms.
