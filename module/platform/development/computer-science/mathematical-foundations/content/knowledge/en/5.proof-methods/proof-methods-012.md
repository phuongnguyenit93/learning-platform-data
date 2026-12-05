# Testing examples vs. general mathematical proofs

When encountering a mathematical claim, we often try substituting a few concrete values to see whether the claim appears true. This practice is useful for discovering patterns and detecting errors, yet many true examples are still insufficient to prove an assertion applying to every case. To obtain a general conclusion, an argument covering the entire domain under consideration is needed.

In mathematical foundations for computer science, this distinction is very important. Testing a program on many inputs can detect bugs, whereas proving correctness requires explaining why the program meets its specification for all valid inputs. This lesson presents the role and limits of testing examples, how to use counterexamples, when exhaustive checking is possible, and how to construct general proofs.

## 1. Concrete examples and general assertions

A **concrete example** is a case selected from the domain under consideration. We replace variables with concrete values and check whether the condition or conclusion holds in that case.

A **general assertion** speaks about all elements in the stated domain. For instance:

\[
\forall n\in\mathbb{Z},\quad n^2+n\text{ is even}
\]

This statement requires evenness to hold for every integer \(n\), not merely for some tested values.

If we test \(n=1,2,3,4\), we get:

| \(n\) | \(n^2+n\) | Result |
|---:|---:|---|
| 1 | 2 | Even |
| 2 | 6 | Even |
| 3 | 12 | Even |
| 4 | 20 | Even |

The results match the claim and help us conjecture that the pattern may hold. However, they only confirm four cases. Infinitely many other integers remain unexamined.

A **general proof** must show why the conclusion holds for an arbitrary element in the domain under consideration. One must not rely on having tested many values and then infer that all remaining values also share the same property.

## 2. What can testing examples tell us?

Trying examples has many benefits:

- Helps understand the meaning of a statement through easy-to-compute cases.
- Helps detect calculation errors or misunderstandings of the problem statement.
- Suggests patterns, structure, or a proof approach.
- Helps find boundary cases such as 0, 1, negative numbers, maximum values, or the empty set.
- Helps find counterexamples to disprove a general assertion.

However, one must distinguish **supporting evidence** from **proof**. A finite set of examples can increase our confidence in a conjecture, yet does not rule out every untested case.

### True examples cannot prove a universal proposition

Consider the claim:

\[
n^2+n+11\text{ is prime for all }n\in\mathbb{Z}_{>0}
\]

Test the first values:

| \(n\) | \(n^2+n+11\) | Result |
|---:|---:|---|
| 1 | 13 | Prime |
| 2 | 17 | Prime |
| 3 | 23 | Prime |
| 4 | 31 | Prime |
| 5 | 41 | Prime |
| 6 | 53 | Prime |
| 7 | 67 | Prime |
| 8 | 83 | Prime |
| 9 | 101 | Prime |

The first nine cases are all true, yet the claim is still false. For \(n=10\):

\[
10^2+10+11=121=11^2
\]

The result is composite. Just this single case suffices to disprove the assertion "for all positive integers \(n\)".

The example shows that a long streak of true cases can still be broken by an unchecked value.

## 3. Counterexamples and the role of quantifiers

A **counterexample** is a case belonging to the domain under consideration that makes the assertion under test false.

For a universal proposition:

\[
\forall x\in A,\quad P(x)
\]

simply finding one \(a\in A\) such that \(P(a)\) is false suffices to conclude the universal proposition is false.

For example, to disprove "every prime number is odd", we choose the number 2. The number 2 is prime yet not odd, so 2 is a counterexample.

The roles of examples and counterexamples depend on the quantifier:

| Statement form | To prove | To disprove |
|---|---|---|
| \(\forall x\in A,\ P(x)\) | Prove \(P(x)\) holds for arbitrary \(x\) in \(A\) | Find one \(a\in A\) such that \(P(a)\) is false |
| \(\exists x\in A,\ P(x)\) | Provide one element \(a\in A\) satisfying \(P(a)\) | Prove every \(x\in A\) fails to satisfy \(P(x)\) |

Therefore:

- One satisfying example can prove an existential assertion.
- One counterexample can disprove a universal assertion.
- Many satisfying examples are still not enough to prove a universal assertion over an infinite domain.

When finding a counterexample, one must check whether it truly belongs to the domain under consideration. A value outside the domain cannot disprove the statement.

## 4. From observation to general proof

Examples can help form a conjecture. Afterward, we must move from observing several cases to reasoning for an arbitrary variable.

Consider the assertion:

\[
\forall n\in\mathbb{Z},\quad n^2+n\text{ is even}
\]

We can prove it as follows.

**Method 1: Using two consecutive integers**

We factor:

\[
n^2+n=n(n+1)
\]

Two consecutive integers \(n\) and \(n+1\) always include one even number. Their product is therefore divisible by 2. It follows that \(n^2+n\) is even for every integer \(n\).

**Method 2: Considering the two cases even and odd**

For every integer \(n\), exactly one of two cases holds:

- If \(n\) is even then there exists \(k\in\mathbb{Z}\) such that \(n=2k\). Then:

  \[
  n^2+n=4k^2+2k=2(2k^2+k)
  \]

  so the expression is even.

- If \(n\) is odd then there exists \(k\in\mathbb{Z}\) such that \(n=2k+1\). Then:

  \[
  n^2+n=(2k+1)^2+(2k+1)
  =2(2k^2+3k+1)
  \]

  so the expression is also even.

The two cases cover all integers, because every integer is even or odd. Therefore the assertion is proved.

The decisive point is not the number of examples tested, but that the argument covers every possibility in the domain under consideration.

## 5. Ways to construct a general proof

Depending on the structure of the assertion, we can choose an appropriate proof method.

### Direct proof

For a statement of the form \(P\Rightarrow Q\), assume \(P\) is true and use definitions, properties, or known results to deduce \(Q\).

Example: if \(a\) and \(b\) are even then there exist \(m,n\in\mathbb{Z}\) such that \(a=2m\), \(b=2n\). Then:

\[
a+b=2m+2n=2(m+n)
\]

Since \(m+n\) is an integer, \(a+b\) is even.

### Proof by cases

Split the domain under consideration into exhaustive cases and handle each case. For instance, an integer is even or odd; a real number is non-negative or negative.

This method is complete only when the cases do not omit any possibility. If two cases can overlap, it can still be used, provided each case is proved and their union covers the domain under consideration.

### Proof by contrapositive

To prove \(P\Rightarrow Q\), we can prove the equivalent proposition:

\[
\neg Q\Rightarrow\neg P
\]

For example, to prove that if \(n^2\) is odd then \(n\) is odd, we prove the contrapositive: if \(n\) is even then \(n^2\) is even. Set \(n=2k\); we get \(n^2=4k^2=2(2k^2)\), so \(n^2\) is even. Hence the contrapositive holds and the original statement holds.

### Proof by contradiction

We assume what needs to be proved is false, then derive a contradiction with a hypothesis or a known result.

Example: prove there is no greatest integer. Assume there exists a greatest integer \(m\). Yet \(m+1\) is also an integer and \(m+1>m\), contradicting the assumption that \(m\) is greatest. Thus there is no greatest integer.

### Proof by mathematical induction

Induction is often used for statements depending on a natural number \(n\). To prove \(P(n)\) holds for all \(n\ge n_0\), we:

1. Prove the base case \(P(n_0)\) holds.
2. Assume \(P(k)\) holds for some \(k\ge n_0\).
3. From the inductive hypothesis, prove \(P(k+1)\) holds.
4. Conclude \(P(n)\) holds for all \(n\ge n_0\).

Induction is a general proof based on a base case and a transition step. It differs from checking \(P(n_0),P(n_0+1),P(n_0+2),\ldots\) one by one without an argument connecting one case to the next.

## 6. When can exhaustive checking be a proof?

Not all checking by computer is merely trying examples. If the domain under consideration is finite and we check every element in the domain completely, the result can prove the statement on that very finite domain.

For example, to verify a classification function is correct for all 2-bit inputs, we can list all four inputs:

\[
\{00,01,10,11\}
\]

If each case is evaluated accurately against the specification and no input is omitted, we have checked the entire domain.

One must distinguish:

- **Sampling:** checking a subset of cases in the domain; does not prove correctness for the entire domain.
- **Exhaustive checking:** checking every case belonging to a specified finite domain; can prove correctness on that domain.
- **General proof:** reasoning for every element of the domain, even when the domain is infinite.

In practice, a finite domain may be too large to check exhaustively. A program with many input variables, each having millions of values, produces a huge case space. In that situation, one must combine analysis, proofs, and suitable checking tools.

If only inputs of size at most \(k\) are checked exhaustively, the result applies only to that bounded domain. One cannot automatically generalize to all larger sizes.

## 7. Software testing and correctness proofs

In software development, testing and proof play complementary roles.

### Testing with many inputs

A test suite may contain:

- Normal cases.
- Boundary cases such as empty arrays, single elements, negative values, or maximum values.
- Exceptional cases or invalid data.
- Random or automatically generated cases.

Test cases help detect bugs along the executed paths. Property-based testing can also generate many inputs and check general properties of the output. However, if it does not cover the entire domain or lacks a proof for the remaining cases, it still does not prove the program is correct for all inputs.

### Specification-based proof

Suppose we need to prove a function finding the maximum element in a nonempty array. The specification for result \(m\) is:

\[
\exists i,\ 0\le i<|A|\land m=A[i]
\]

and:

\[
\forall j,\ 0\le j<|A|\Rightarrow A[j]\le m
\]

Testing a few arrays can show the function returns the right result in those cases. A proof must explain that for every valid array, the algorithm always selects an element of the array and never skips any element with a larger value than the result.

For array-scanning algorithms, we often use a loop invariant: after processing the first \(i\) elements, the variable stores the maximum value of the processed segment. We prove the invariant holds before the loop, is preserved after each iteration, and when the loop terminates it implies the postcondition.

### Formal checking tools

Some tools can explore states or check formulas over a finite model. Exhaustive results are valid for the model, bounds, and assumptions fed into them. That scope must be stated clearly; a finite model-checking result does not automatically prove every behavior of the real system.

## 8. Process from conjecture to conclusion

When needing to evaluate a claim, one can follow this sequence:

1. **Read the domain and quantifiers accurately.** Identify whether the statement speaks about all elements, existence of one element, or a finite set.
2. **Try several small examples.** Use easy-to-compute values to understand the structure and check your interpretation.
3. **Try boundary cases.** Examine 0, 1, negative numbers, extremal values, or empty cases if they belong to the domain under consideration.
4. **Search for a counterexample if doubtful.** One valid case making the statement false suffices to disprove a universal proposition.
5. **Look for general structure.** Use definitions, algebraic analysis, case splitting, or an invariant to explain why the pattern holds.
6. **Choose a proof method.** Use direct proof, contrapositive, contradiction, induction, or exhaustive checking if the domain is finite and completely checked.
7. **Check the scope of the conclusion.** Ensure the conclusion applies only to the exact domain and conditions proved.

Examples should be used to explore and check reasoning, whereas the proof must explain why every case in the domain under consideration is covered.

## 9. Common confusions

- **Seeing many true examples and concluding true for all:** finite examples do not cover an infinite domain.
- **Omitting the domain:** a counterexample is valid only when it belongs to the domain the statement refers to.
- **Confusing an example with a counterexample:** an example satisfying a proposition does not disprove a universal proposition; a counterexample must make the proposition false.
- **Forgetting the existential quantifier:** one concrete witness can suffice to prove an existential statement.
- **Calling sampling exhaustive:** only checking every case in a bounded domain is exhaustive on that domain.
- **Confusing induction with sequential testing:** induction has a step proving the transition from \(k\) to \(k+1\), not merely checking the initial values.
- **Assuming testing with no errors means no errors exist:** testing speaks only about the inputs and paths that were executed.
- **Generalizing beyond hypotheses:** a proof on integers does not automatically prove the same statement on real numbers.

## 10. Self-check

**Exercise 1.** Tested \(n=1,2,3,4,5\) and observed \(n^2+n\) is always even. Does that prove the expression is even for all integers?

No. Five cases are only examples. To prove generally, write \(n^2+n=n(n+1)\) and note that two consecutive integers always include one even number.

**Exercise 2.** Disprove the claim "every prime number is odd".

Choose \(2\). The number 2 is prime yet even, so this is a counterexample.

**Exercise 3.** To prove "there exists an integer \(n\) such that \(n^2=16\)", is it necessary to check every integer?

No. It suffices to provide one witness, such as \(n=4\), and verify \(4^2=16\).

**Exercise 4.** A program is tested on all 8-bit inputs. Does that result prove the program is correct on bit strings of arbitrary length?

No. Exhaustive checking covers only strings of exactly 8 bits. Strings of other lengths lie outside the checked domain.

**Exercise 5.** State the difference between checking the values \(P(1),P(2),\ldots,P(100)\) and proving \(P(n)\) by induction for all \(n\ge 1\).

Checking 100 values confirms only 100 cases. An inductive proof confirms the base case \(P(1)\) and proves that for every \(k\ge1\), \(P(k)\Rightarrow P(k+1)\); from there it concludes \(P(n)\) holds for all integers \(n\ge1\).

Knowing how to distinguish observation, testing, exhaustive checking, and proof helps us accurately evaluate the strength of evidence. In mathematics as well as computer science, a general conclusion needs to be backed by an argument covering the domain under consideration or by complete checking of a specified finite domain.
