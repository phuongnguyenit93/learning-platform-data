# Structure of a proof and proof obligations

A mathematical proof is a chain of justified reasoning showing that the conclusion to be proved truly follows from the stated hypotheses. For a proof to be complete, the writer must make clear the objects under consideration, the applicability conditions, the conclusion to be reached, and the reason for each reasoning step. Each condition or intermediate conclusion that we must establish is called a **proof obligation**.

In computer science, this way of organizing proofs helps verify the correctness of algorithms, data structures, and software specifications. Instead of merely saying that a program "looks right," we decompose the requirement into small propositions, identify the evidence needed for each proposition, and check whether every obligation has been fulfilled.

## 1. Theorems, hypotheses, and conclusions

A statement to be proved usually has the form:

\[
H_1 \land H_2 \land \cdots \land H_n \rightarrow C
\]

Where:

- \(H_1,\ldots,H_n\) are the hypotheses, i.e., the statements permitted to be used in the proof.
- \(C\) is the conclusion, i.e., what must be deduced.
- The arrow \(\rightarrow\) expresses that whenever all hypotheses are true, the conclusion must be true.

For example, the statement:

> The sum of two even integers is an even integer.

Can be written:

\[
\forall a,b\in\mathbb{Z}\;
((Even(a)\land Even(b))\rightarrow Even(a+b))
\]

To prove this statement, we need to use the definition of an even integer and show that the result \(a+b\) also has the form of twice an integer.

A structured proof usually makes the following components clear:

1. **Scope:** which domain the objects belong to, such as integers, real numbers, finite sets, or graphs.
2. **Hypotheses:** what is given or allowed to be assumed.
3. **Goal:** the exact proposition that needs to be proved.
4. **Argument:** the definitions, known theorems, and inference rules used to go from the hypotheses to the goal.
5. **Conclusion:** confirmation that the goal has been proved within the exact scope of the hypotheses.

If the scope or hypotheses are missing, a statement may be interpreted more broadly than what we actually proved. If the goal is not stated clearly, it is difficult for the reader to determine whether the proof is complete.

## 2. Standard structure of a proof

A proof can be presented according to the template:

**Proposition to be proved.** Write the full statement, including quantifiers, domain, and conditions.

**Proof.**

- Assume the conditions in the hypotheses are true.
- State the relevant definitions or known results.
- Construct a chain of reasoning in which every step is justified.
- Deduce the conclusion to be proved.
- End by confirming that the proposition has been proved.

General example:

\[
\text{Hypotheses }H_1,\ldots,H_n
\quad\Longrightarrow\quad
\text{Conclusion }C
\]

A proof does not necessarily have to list every minor algebraic manipulation, but it must provide enough reasons for the reader to check the validity of the argument. The phrase "obviously" cannot replace reasoning if that step contains an important or potentially debatable idea.

### 2.1. Distinguishing what is assumed from what must be proved

When proving an implication \(P\rightarrow Q\), a common approach is to assume \(P\) is true and then prove \(Q\). We must not place \(Q\) in the list of hypotheses, because doing so makes the argument circular.

For example, to prove "if \(n\) is divisible by 4, then \(n\) is even":

- Hypotheses: \(n\in\mathbb{Z}\) and \(4\mid n\).
- Goal: prove \(2\mid n\).
- By the definition of divisibility, there exists \(k\in\mathbb{Z}\) such that \(n=4k\).
- It follows that \(n=2(2k)\), where \(2k\in\mathbb{Z}\).
- Therefore \(2\mid n\), i.e., \(n\) is even.

The conclusion is deduced from the hypotheses and the definition; it must not be used as something already known.

## 3. What is a proof obligation?

A **proof obligation** is a local goal that must be established in order to complete the larger proof. Each obligation can be viewed as a specific question:

- Does the object belong to the required domain?
- Is the expression well-defined?
- Are the input conditions sufficient to apply the theorem?
- Does the intermediate result satisfy the necessary property?
- Do the cases considered cover the entire domain?
- Does the final conclusion truly follow from the preceding steps?

A complex proof is often divided into many small obligations. We fulfill each obligation using definitions, lemmas, theorems, algebraic manipulations, or suitable reasoning.

For example, to prove that a function \(f:A\rightarrow B\) is a bijection, two independent obligations must be fulfilled:

1. **Injectivity:** if \(f(x_1)=f(x_2)\) then \(x_1=x_2\).
2. **Surjectivity:** for every \(y\in B\), there exists \(x\in A\) such that \(f(x)=y\).

Proving injectivity alone is not enough to conclude bijectivity; proving surjectivity alone is also not enough. Both obligations must be fulfilled.

### 3.1. Decomposing a goal into sub-obligations

Suppose we need to prove:

\[
A\land B\rightarrow C\land D
\]

The proof can be organized into two obligations:

- From \(A\) and \(B\), prove \(C\).
- From \(A\) and \(B\), prove \(D\).

When both obligations are fulfilled, we have \(C\land D\), so the original conclusion is proved.

Similarly, to prove:

\[
A\rightarrow(B\land C)
\]

we must prove \(B\) and \(C\) separately under the hypothesis \(A\).

For a disjunctive conclusion:

\[
A\rightarrow(B\lor C)
\]

we need to prove that at least one of the two propositions \(B\) or \(C\) is true. This can be done by directly proving one side, or by analyzing cases to show that in every case at least one side is true.

### 3.2. Obligation tracking table

In a multi-step proof, a tracking table helps avoid omissions:

| Obligation | Required evidence | Status |
|---|---|---|
| Identify variable domains | State clearly which sets the variables belong to | Incomplete |
| Establish input conditions | Prove the hypotheses apply | Incomplete |
| Prove intermediate properties | Reason from definitions or lemmas | Incomplete |
| Deduce the conclusion | Connect intermediate results to the goal | Incomplete |

This is a table template at the starting point; when applying it, update the status once concrete evidence has been obtained for each obligation. Having an obligation "look right" or checking it with a few examples does not replace a general proof.

## 4. Common obligations in mathematical proofs

Depending on the type of proposition, the obligations that must be fulfilled will differ.

### 4.1. Domain and validity obligations

Before manipulating an expression, ensure that the expression is meaningful in the domain under consideration.

For example, when proving:

\[
\frac{x^2-1}{x-1}=x+1
\]

we must state the condition \(x\ne1\), because the left-hand side is undefined at \(x=1\). The factorization:

\[
x^2-1=(x-1)(x+1)
\]

allows canceling \(x-1\) only when \(x-1\ne0\). If this condition is omitted, the proof uses an invalid transformation at a point in the original domain.

In computer science, similar obligations appear when checking whether an array index is valid, whether a divisor is nonzero, whether a reference exists, or whether a function is called with inputs of the right type.

### 4.2. Existence obligations

To prove that an object exists, we must provide a concrete object or an argument guaranteeing that at least one object satisfies the condition.

For example, the proposition:

\[
\exists x\in\mathbb{Z}\;(x^2=9)
\]

is proved by choosing \(x=3\). We check that \(3\in\mathbb{Z}\) and \(3^2=9\), so the chosen object satisfies the requirement.

Merely stating "there is such a number" without indicating the object or the reason for its existence does not fulfill the obligation.

### 4.3. Uniqueness obligations

To prove that an object exists uniquely, the notation \(\exists!x\) is often used. Both parts must be proved:

1. **Existence:** there is at least one object satisfying the condition.
2. **Uniqueness:** any two objects satisfying the condition are equal.

For example, the equation \(x+5=8\) has a unique solution in \(\mathbb{Z}\). Existence holds because \(x=3\) satisfies it. Uniqueness holds because if \(x+5=8\) and \(y+5=8\), then \(x=3=y\), hence \(x=y\).

Finding one solution only proves existence; it does not prove that there is no other solution.

### 4.4. Case coverage obligations

When proving by case analysis, we must ensure every possibility is considered. If the cases do not cover the entire domain, the proof may miss an input.

For example, for an integer \(n\), every integer falls into one of two cases:

- \(n\) is even.
- \(n\) is odd.

These two cases cover all of \(\mathbb{Z}\) and do not overlap. Therefore, if a proposition is proved true in both cases, we can conclude it holds for all integers.

When analyzing cases, check:

- **Exhaustiveness:** every element in the domain belongs to at least one case.
- **Consistency:** each case is handled according to its own hypotheses.
- **Conclusion:** all cases lead to the common goal.

Cases do not always have to be disjoint, but they must cover the domain and the reasoning in each case must be valid.

## 5. Complete example: proving the sum of two even integers is even

**Proposition.** For all \(a,b\in\mathbb{Z}\), if \(a\) and \(b\) are both even, then \(a+b\) is even.

**Proof.**

Assume \(a,b\in\mathbb{Z}\) and \(a,b\) are both even.

By the definition of an even integer, there exist \(m,n\in\mathbb{Z}\) such that:

\[
a=2m,\qquad b=2n
\]

Then:

\[
a+b=2m+2n=2(m+n)
\]

Since \(m,n\in\mathbb{Z}\) and the integers are closed under addition, \(m+n\in\mathbb{Z}\). Let \(k=m+n\); then \(k\in\mathbb{Z}\) and:

\[
a+b=2k
\]

By the definition of an even integer, \(a+b\) is even. The proposition is proved.

**Obligations fulfilled:**

| Obligation | How it was fulfilled |
|---|---|
| Identify the domain | \(a,b,m,n,k\) all belong to \(\mathbb{Z}\) |
| Convert hypotheses into definitional form | Write \(a=2m\), \(b=2n\) |
| Algebraic manipulation | Rewrite the sum as \(2(m+n)\) |
| Check the domain of the coefficient | Use closure of \(\mathbb{Z}\) under addition |
| Match the conclusion | There exists \(k\in\mathbb{Z}\) such that \(a+b=2k\) |

This example shows that even a short proof needs sufficient justification. If we omit that \(m+n\) is an integer, we have not completed the check against the definition of an even integer.

## 6. Obligations in common proof methods

Different proof methods organize obligations differently. Choosing an appropriate method helps clarify the goal and reduce unnecessary reasoning steps.

### 6.1. Direct proof

To prove \(P\rightarrow Q\), assume \(P\) is true and deduce \(Q\) using definitions or known results.

Main obligations:

1. State the hypothesis \(P\) accurately.
2. Use only valid hypotheses and results.
3. Deduce \(Q\) accurately.

For example, if \(a,b\) are integers and \(a\mid b\), we need to use the definition of divisibility: there exists \(k\in\mathbb{Z}\) such that \(b=ak\). From there, further properties can be deduced.

### 6.2. Proof by contrapositive

The proposition \(P\rightarrow Q\) is logically equivalent to its contrapositive \(\neg Q\rightarrow\neg P\). Therefore, we can prove the contrapositive if that approach is more convenient.

The obligations are:

1. Determine accurately the negation of the conclusion \(Q\).
2. Assume \(\neg Q\).
3. Deduce \(\neg P\).

For example, to prove "if \(n^2\) is even then \(n\) is even" for \(n\in\mathbb{Z}\), we can prove the contrapositive: if \(n\) is odd then \(n^2\) is odd. Writing \(n=2k+1\), we get:

\[
n^2=(2k+1)^2=2(2k^2+2k)+1
\]

Thus \(n^2\) is odd. Therefore, if \(n^2\) is even then \(n\) cannot be odd, i.e., \(n\) is even.

### 6.3. Proof by contradiction

To prove \(Q\), we assume \(\neg Q\) along with the hypotheses and derive a contradiction.

Main obligations:

1. Write the negation of the conclusion correctly.
2. Combine that negation with the hypotheses.
3. Point out a genuine contradiction, such as \(A\land\neg A\), or a violation of an established theorem.
4. Conclude that the negated assumption is false, so \(Q\) is true.

One cannot end with the sentence "this is absurd" without clearly stating where the contradiction lies.

### 6.4. Proof by cases

We divide the domain into cases and prove the conclusion in each case.

The main obligation is to prove that the cases cover the entire domain. For example, to prove \(|n|=n\) when \(n\ge0\) and \(|n|=-n\) when \(n<0\), the two conditions \(n\ge0\) and \(n<0\) cover all real numbers and cannot hold simultaneously.

### 6.5. Proof of existence and uniqueness

For a conclusion of "unique existence," separate the existence obligation from the uniqueness obligation as presented. One must not use a uniqueness argument as a substitute for finding or proving that an object exists.

### 6.6. Proof by induction

To prove that a proposition \(P(n)\) is true for all integers \(n\ge n_0\), mathematical induction usually requires:

1. **Base case:** prove \(P(n_0)\) is true.
2. **Inductive step:** assume \(P(k)\) is true for some \(k\ge n_0\), then prove \(P(k+1)\) is true.
3. **Conclusion:** by the principle of induction, \(P(n)\) is true for all \(n\ge n_0\).

Without the base case, the chain of reasoning has no starting point. If only the base case is checked without proving the inductive step, we have only checked a single case rather than proving the entire sequence.

## 7. Proof obligations for algorithm correctness

In computer science, an algorithm is often described by inputs, outputs, preconditions, and postconditions. One representation is a Hoare triple:

\[
\{P\}\;C\;\{Q\}
\]

Where:

- \(P\) is the precondition: what must be true before command or program \(C\) runs.
- \(C\) is the program or code segment.
- \(Q\) is the postcondition: what must be true when \(C\) terminates normally.

To prove this triple in the sense of partial correctness, it is necessary to show that if \(P\) is true and \(C\) terminates normally, then \(Q\) is true. That does not by itself prove that the program is guaranteed to terminate.

### 7.1. Example: summing the numbers from 1 to n

Consider the algorithm:

~~~text
sum = 0
i = 1
while i <= n:
    sum = sum + i
    i = i + 1
return sum
~~~

Suppose the precondition is \(n\in\mathbb{Z}\) and \(n\ge0\). The desired postcondition is:

\[
sum=\frac{n(n+1)}{2}
\]

We can use the loop invariant:

\[
I:\quad sum=\frac{(i-1)i}{2}
\quad\land\quad 1\le i\le n+1
\quad\land\quad i\in\mathbb{Z}
\]

The invariant describes the relationship that must be maintained after each iteration. To prove the algorithm correct, the following obligations must be fulfilled:

**Obligation 1 — Initialization.** Before the first check, \(sum=0\) and \(i=1\). Since \(1\in\mathbb{Z}\), the integer type condition for \(i\) holds. Then:

\[
\frac{(1-1)\cdot1}{2}=0=sum
\]

and \(1\le i\le n+1\) since \(n\ge0\). Therefore the invariant holds initially.

**Obligation 2 — Maintenance.** Assume the invariant holds and the loop condition \(i\le n\) holds. After the loop body:

\[
sum'=sum+i
=\frac{(i-1)i}{2}+i
=\frac{i(i+1)}{2}
\]

At the same time \(i'=i+1\). Therefore:

\[
sum'=\frac{(i'-1)i'}{2}
\]

The condition \(1\le i'\le n+1\) is also maintained because \(1\le i\le n\); moreover, \(i'=i+1\in\mathbb{Z}\). The invariant still holds after the iteration.

**Obligation 3 — Deducing the postcondition.** When the loop terminates, the condition \(i\le n\) is false, i.e., \(i>n\). Combined with the invariant \(i\le n+1\), we have \(i=n+1\). Substituting into the invariant:

\[
sum=\frac{(n+1-1)(n+1)}{2}
=\frac{n(n+1)}{2}
\]

The postcondition is satisfied.

**Obligation 4 — Termination.** While the loop condition \(i\le n\) still holds, consider the quantity \(V=n-i+1\). From \(i\le n\), we have \(V\ge1\); since \(n,i\) are integers, \(V\) is a positive integer. Each iteration increases \(i\) by 1, so \(V\) decreases by exactly 1. A positive integer cannot decrease forever while remaining positive, so the loop must terminate. When the condition no longer holds, the postcondition deduction obligation above applies.

This example shows that proving algorithm correctness requires more than checking the result on a single input. We must prove that the invariant is established, preserved, sufficient to deduce the postcondition, and that the algorithm terminates.

### 7.2. Partial correctness and total correctness

Two goals must be distinguished:

- **Partial correctness:** if the program terminates normally when the precondition holds, the postcondition will hold.
- **Total correctness:** the program is partially correct and is guaranteed to terminate on all inputs satisfying the precondition.

A loop can preserve an invariant very well yet run forever without stopping. Therefore, proving an invariant does not automatically fulfill the termination obligation. To prove termination, one usually needs a quantity that strictly decreases on each iteration and cannot decrease infinitely in the domain under consideration, such as the non-negative integers.

## 8. Checking the validity of a chain of reasoning

A complete proof does not just have true hypotheses and a true conclusion; the steps connecting them must also be valid.

For each step, ask yourself:

- Which definition does this step rely on?
- Is a theorem being used whose applicability conditions have not yet been satisfied?
- Does the transformation preserve equivalence or only imply one direction?
- Is there division by an expression that could equal 0?
- Is a free variable being replaced by a value without checking the domain or scope?
- Is the statement to be proved being used as a hypothesis?

For example, deducing \(x=y\) from \(x^2=y^2\) is invalid in the real numbers, because \(x=-y\) can also occur. The correct conclusion must be:

\[
x^2=y^2\Rightarrow (x=y\lor x=-y)
\]

Only if the problem adds the hypothesis \(x,y\ge0\) can we deduce \(x=y\).

Another mistake is inferring \(B\rightarrow A\) from \(A\rightarrow B\). These two propositions are not equivalent in general. To prove the converse, a separate argument is required.

## 9. Common mistakes when structuring a proof

1. **Unclear goal:** the statement omits the domain, quantifiers, or conditions so the reader does not know the scope of the conclusion.
2. **Omitting hypotheses:** using a property that the object is not guaranteed to have.
3. **Repeating the conclusion:** using what needs to be proved as a hypothesis or intermediate step without independent justification.
4. **Skipping important steps:** omitting conditions such as a nonzero denominator, closure of the domain, or existence of an object.
5. **Proving one direction while concluding both directions:** proving only \(P\rightarrow Q\) and then declaring \(P\leftrightarrow Q\).
6. **Incomplete case analysis:** omitting part of the domain or a boundary case.
7. **Proving existence while concluding uniqueness:** giving one solution without ruling out other solutions.
8. **Confusing testing with proof:** many true examples do not guarantee that a proposition holds for all inputs.
9. **Omitting algorithm termination:** proving the postcondition conditional on termination without proving that the program will terminate.

## 10. Process for writing a checkable proof

When starting a proof, you can use the following process:

1. **Write the proposition accurately:** state quantifiers, domain, and conditions.
2. **Separate hypotheses and conclusion:** mark what is allowed to be used and what must be proved.
3. **Decompose the conclusion:** if the conclusion is a conjunction, bijection, unique existence, or algorithm correctness, split it into the corresponding obligations.
4. **Choose a method:** direct, contrapositive, contradiction, case analysis, induction, or loop invariant.
5. **Record the justification for each step:** definition, axiom, theorem, lemma, or previously proved result.
6. **Check domains and applicability conditions:** especially for division, roots, quantifiers, indices, and equivalence transformations.
7. **Cross-check obligations:** confirm that all sub-goals have been proved.
8. **Conclude within the right scope:** state the conclusion according to the original quantifiers and hypotheses.

A short checklist can be used before finishing:

| Check question | Satisfied when |
|---|---|
| Is the proposition clear? | Domain, hypotheses, and conclusion are present |
| Is each step justified? | No arbitrary inference steps |
| Are the cases exhaustive? | No part of the input domain is missed |
| Are all sub-obligations done? | Every sub-goal has evidence |
| Are any applicability conditions forgotten? | All transformations are valid |
| If it is an algorithm, is termination proved? | A separate termination argument is given when needed |

## Conclusion

A structured proof begins with a clear statement of domain, hypotheses, and conclusion; the subsequent argument connects the given facts to the goal via justified steps. Proof obligations are the sub-goals that must be fulfilled to ensure no important part is overlooked, such as validity, existence, uniqueness, case coverage, correctness, and termination.

In computer science, obligation-decomposition thinking helps prove specifications and algorithms systematically. When you clearly know what has been assumed, what remains to be proved, and what evidence satisfies each goal, you can evaluate solutions more accurately and detect gaps in reasoning.
