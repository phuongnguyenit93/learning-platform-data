# Disproving statements with counterexamples

In mathematics, a universal statement usually asserts that a property holds for every object in a specified domain. To disprove such a statement, we only need to find one object lying in the domain that does not satisfy the stated property. That object is called a **counterexample**.

A counterexample is a proof tool with special power: a single violating case suffices to refute a universal assertion, even if that assertion holds for very many other cases. However, a counterexample must satisfy the exact hypotheses and applicability domain of the statement. A case lying outside the scope or failing to satisfy the premise cannot be used to refute the conclusion.

This lesson belongs to the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. After the lesson, the learner can:

- Explain what a counterexample is and its role in mathematical proofs.
- Disprove universal statements using a concrete object violating the property.
- Find counterexamples for conditional statements by keeping the premise true and making the conclusion false.
- Distinguish how to disprove universal, existential, and uniqueness statements.
- Use counterexamples to analyze algorithms, specifications, data, and test results.

## 1. What is a counterexample?

Suppose a statement has the form:

\[
\forall x\in D,\ P(x).
\]

This statement asserts that property \(P(x)\) holds for every element \(x\) in domain \(D\).

An element \(a\) is a **counterexample** if:

\[
a\in D\qquad\text{and}\qquad P(a)=F.
\]

In other words, \(a\) belongs to the exact domain under consideration yet does not satisfy the asserted property. Once a counterexample is found, we can conclude:

\[
\neg\left(\forall x\in D,\ P(x)\right)
\]

or equivalently:

\[
\exists x\in D,\ \neg P(x).
\]

This is why one counterexample suffices to disprove a universal statement. The statement "every element has property \(P\)" fails as soon as there exists one element without that property.

### 1.1. Simple example

Consider the statement:

"Every prime number is an odd number."

The number 2 is a prime number yet is not odd. We have:

\[
2\in\mathbb{P},\qquad 2\text{ is even}.
\]

Therefore, the number 2 is a counterexample and the statement above is false.

Note that there are very many odd prime numbers such as 3, 5, 7, 11. Those examples do not make the statement true, because a single non-odd prime suffices to refute the word "every".

### 1.2. A counterexample must lie in the specified domain

Consider the statement:

"Every natural number is non-negative."

If the domain is \(D=\mathbb{N}=\{0,1,2,\ldots\}\), the statement is true. The value \(n=-1\) cannot be used as a counterexample, even though \(-1\) does not satisfy non-negativity, because \(-1\notin D\).

If the domain is replaced with the integers \(\mathbb{Z}\), the statement becomes:

\[
\forall n\in\mathbb{Z},\quad n\geq0.
\]

Now \(n=-1\) belongs to the domain and fails to satisfy the conclusion \(n\geq0\), so \(-1\) is a counterexample. The same property can be true or false depending on the domain stated in the statement.

This example emphasizes that finding a counterexample must rely on the actual mathematical domain and conditions, not merely trying a value that looks special.

## 2. Counterexamples for conditional statements

Many statements do not just say \(P(x)\) holds for all \(x\), but have the form:

\[
\forall x\in D,\quad A(x)\to B(x).
\]

This sentence says that for every object in the domain, if condition \(A(x)\) is true then conclusion \(B(x)\) is also true.

A counterexample must simultaneously satisfy:

\[
a\in D,\qquad A(a)=T,\qquad B(a)=F.
\]

If \(A(a)\) is false, then the implication \(A(a)\to B(a)\) remains true in classical logic regardless of whether \(B(a)\) is true or false. Therefore, an object that does not satisfy the premise cannot disprove a conditional statement.

### 2.1. Example: product equal to zero

Consider the statement:

"For all real numbers \(a,b\), if \(ab=0\) then \(a=0\)."

Symbolic form:

\[
\forall a,b\in\mathbb{R},\quad ab=0\to a=0.
\]

Choose:

\[
a=1,\qquad b=0.
\]

Then:

\[
ab=1\cdot0=0
\]

so the premise is true, yet \(a=0\) is false because \(a=1\). This is a valid counterexample.

The true property must be:

\[
\forall a,b\in\mathbb{R},\quad ab=0\to(a=0\lor b=0).
\]

This example shows that when disproving an implication, one must keep the condition before "if" true and make the conclusion after "then" false.

### 2.2. Example: square is even

Consider the statement:

"If the square of an integer is even, then that integer is odd."

Symbolic form:

\[
\forall n\in\mathbb{Z},\quad
2\mid n^2\to 2\nmid n.
\]

Choose \(n=2\):

\[
n^2=4
\]

is even, yet \(n=2\) is also even, not odd. The premise is true and the conclusion is false, so \(n=2\) is a counterexample.

A true statement close to the content above is: if the square of an integer is even, then that integer is also even.

## 3. Counterexamples across fields of mathematics

Counterexamples can appear in arithmetic, algebra, geometry, calculus, sets, and the study of functions. Each field has special kinds of objects that often help find violating cases.

### 3.1. Arithmetic: checking parity and divisibility

Consider the statement:

"The sum of two odd integers is always odd."

Choose two odd numbers 1 and 3:

\[
1+3=4.
\]

The result is even, so the statement is false.

One can use the definition of an odd number to determine the actual true property:

\[
a=2m+1,\qquad b=2n+1,\qquad m,n\in\mathbb{Z}.
\]

Then:

\[
a+b=2(m+n+1),
\]

so the sum is even. The counterexample refuted the initial assertion; the algebraic argument shows that the actual true property is that the sum of two odd numbers is always even.

### 3.2. Algebra: checking transformation rules

Consider the statement:

"If \(a^2=b^2\) then \(a=b\) for all real numbers \(a,b\)."

Choose:

\[
a=2,\qquad b=-2.
\]

We have:

\[
a^2=4=b^2
\]

yet \(a\ne b\). This is a counterexample.

The condition \(a^2=b^2\) only allows concluding:

\[
a=b\quad\text{or}\quad a=-b.
\]

When transforming equations or simplifying expressions, counterexamples help detect reasoning steps that dropped a solution case.

### 3.3. Geometry: checking assertions about all figures

Consider the statement:

"For every triangle, there are always at least two equal sides."

A triangle with side lengths 3, 4, and 5 is a valid triangle because:

\[
3+4>5,\qquad 3+5>4,\qquad 4+5>3.
\]

The three sides are different, so this triangle is scalene, not isosceles. It is a counterexample to the statement above.

When finding geometric counterexamples, check that the chosen figure actually exists and satisfies the conditions of the object. For instance, three arbitrary lengths may not form a triangle; they must satisfy the triangle inequality.

### 3.4. Calculus: distinguishing continuity and differentiability

Consider the statement:

"Every continuous function is differentiable at every point."

Consider the function:

\[
f(x)=|x|.
\]

This function is continuous at \(x=0\), because:

\[
\lim_{x\to0}|x|=0=f(0).
\]

Yet the derivative at 0 does not exist. The left-hand and right-hand derivatives are respectively:

\[
f'_-(0)=-1,\qquad f'_+(0)=1.
\]

The two values are not equal, so the derivative at 0 does not exist. Therefore, the function \(f(x)=|x|\) is a counterexample to the statement "every continuous function is differentiable".

### 3.5. Sets: checking inclusion relations

Consider the statement:

"If \(A\cap B=A\) then \(B\subseteq A\)."

Choose:

\[
A=\{1\},\qquad B=\{1,2\}.
\]

We have:

\[
A\cap B=\{1\}=A
\]

yet \(B\not\subseteq A\), because \(2\in B\) and \(2\notin A\). Therefore, this is a counterexample.

Note: the condition \(A\cap B=A\) actually tells us \(A\subseteq B\). To obtain \(B\subseteq A\), an appropriate condition is needed, such as \(A=B\).

### 3.6. Functions: checking injectivity

A function \(f:A\to B\) is injective if:

\[
\forall x_1,x_2\in A,\quad
f(x_1)=f(x_2)\to x_1=x_2.
\]

Consider the function \(f:\mathbb{Z}\to\mathbb{Z}\) defined by:

\[
f(x)=x^2.
\]

Choose \(x_1=2\), \(x_2=-2\). We have:

\[
f(2)=4=f(-2)
\]

yet \(2\ne-2\). Therefore, the squaring function on the set of integers is not injective.

A function may become injective when the domain is restricted. For example, \(f(x)=x^2\) is injective on the domain of non-negative real numbers. Thus, the domain of the function is an important part of the statement to be checked.

## 4. Disproving existential and uniqueness statements

Not every statement can be disproved by a single counterexample in the same way. One must identify the quantifier of the sentence before choosing a method.

### 4.1. Universal statements

A universal statement has the form:

\[
\forall x\in D,\ P(x).
\]

To disprove it, it suffices to find one element:

\[
\exists a\in D,\ \neg P(a).
\]

This is the direct case for using a counterexample.

### 4.2. Existential statements

An existential statement has the form:

\[
\exists x\in D,\ P(x).
\]

To prove this statement true, it suffices to present a **witness** \(a\in D\) satisfying \(P(a)\).

Conversely, one element not satisfying \(P\) cannot disprove an existential statement, because there might still be another element satisfying the property. To disprove an existential statement, one must prove:

\[
\forall x\in D,\ \neg P(x).
\]

For example, the statement "There exists an integer whose square equals 2" is false. Testing \(0\), \(1\), \(2\) is not enough to disprove it; one must prove no integer has square equal to 2.

### 4.3. Uniqueness statements

The statement "there is exactly one object satisfying \(P\)" has the form:

\[
\exists!x\in D,\ P(x).
\]

It comprises two conditions:

1. There exists at least one object satisfying \(P\).
2. No two different objects both satisfy \(P\).

To disprove uniqueness, it suffices to find two distinct objects \(a,b\) such that:

\[
a\ne b,\qquad P(a),\qquad P(b).
\]

For example, the statement "the equation \(x^2=1\) has exactly one real solution" is false, because both \(x=1\) and \(x=-1\) are solutions and the two solutions are different.

However, if the statement is false because there is no solution at all, disproving it must prove that no witness exists. Therefore, one must distinguish a counterexample to uniqueness from disproving existence.

## 5. Counterexamples and the applicability domain of a theorem

A counterexample is valid only when it belongs to the exact domain to which the statement refers. Many errors in proofs arise from ignoring domains, hypotheses, or boundary conditions.

### 5.1. Do not choose objects outside the domain

Consider the statement:

"For every natural number \(n\geq1\), \(n^2\geq n\)."

Choosing \(n=-1\) cannot disprove the statement, because \(-1\) does not belong to the domain of positive natural numbers.

To disprove it, one would have to find \(n\in\mathbb{N}\), \(n\geq1\), such that \(n^2<n\). No such number exists, so the statement is true.

### 5.2. Do not ignore the premise

Consider:

"For every integer \(n\), if \(n\) is divisible by 4 then \(n\) is even."

Choosing \(n=3\) is not a counterexample, because 3 is not divisible by 4. The premise is false so the implication remains true in this case.

To disprove it, one would have to find an integer divisible by 4 yet not even. No such number exists, so the statement is true.

### 5.3. Checking boundary conditions

Small values, 0, negative values, or values at domain boundaries often help detect missing conditions in statements.

For example, consider the statement:

"For every real number \(x\), \(x^2>x\)."

Choose \(x=0\):

\[
0^2=0
\]

so \(0>0\) is false. This is a counterexample. Choosing \(x=1\) also gives \(1>1\), which is false. A true statement needs to restrict the domain, such as \(x>1\) or \(x<0\) with the appropriate inequality.

One should not assume boundary values are exceptions that can be ignored. If the statement does not exclude them, they remain within the scope to be checked.

## 6. Process for finding a counterexample

When needing to disprove a statement, the following process can be applied to avoid trying values haphazardly.

### Step 1: Rewrite the statement accurately

Identify:

- The object domain \(D\).
- The hypotheses or input conditions.
- The property or conclusion required to hold.
- Whether the statement uses a universal, existential, or uniqueness quantifier.

Example:

\[
\forall n\in\mathbb{Z},\quad n^2>n.
\]

Here the domain is the integers, with no additional hypotheses.

### Step 2: Identify the condition for the statement to be false

For a universal statement \(\forall x\in D,P(x)\), find:

\[
x\in D,\qquad \neg P(x).
\]

For a conditional statement \(\forall x\in D(A(x)\to B(x))\), find:

\[
x\in D,\qquad A(x),\qquad \neg B(x).
\]

Writing the falsification condition helps focus on the exact case capable of disproving it.

### Step 3: Try simple cases

Some groups of values that are often useful:

- \(0\), \(1\), \(-1\).
- The smallest or largest allowed number.
- Even and odd numbers.
- Negative and positive numbers.
- Two equal or opposite values.
- The empty set, single-element set, or two-element set.
- Empty array, single-element array, duplicate elements, or reverse-sorted data.

These are search hints, not a guarantee that a counterexample always lies among small cases.

### Step 4: Compute and check each condition

When you have a candidate \(a\), confirm:

1. Does \(a\) belong to the domain?
2. Does \(a\) satisfy every hypothesis?
3. Is the property to be proved actually false at \(a\)?

If any condition fails, that candidate is not a counterexample.

### Step 5: Present the conclusion

A clear counterexample solution usually has the structure:

1. State the statement to be disproved.
2. Choose a concrete object.
3. Verify the object belongs to the domain and satisfies the hypotheses.
4. Compute the relevant values.
5. Point out that the conclusion is violated.
6. Conclude the general statement is false.

Example:

Consider the statement "For every integer \(n\), \(n^2>n\)". Choose \(n=1\), which belongs to the domain of integers. Then \(n^2=1\), so \(n^2>n\) becomes \(1>1\), which is false. Thus \(n=1\) is a counterexample and the given statement is false.

## 7. Counterexamples in computer science

In computer science, counterexamples help find inputs that cause an algorithm to fail, states that violate an invariant, or situations that fail to satisfy a specification.

### 7.1. Detecting omitted preconditions

Binary search requires the input array to be sorted. If the statement "binary search works properly on every array" is asserted without the sorting condition, we can disprove it with the array:

\[
A=[2,1],\qquad target=1.
\]

With a standard binary search implementation, the initial middle element is 2. Since \(2>1\), the algorithm discards the right half and may terminate without finding 1, even though this element is at the second position.

The input above is a counterexample to the statement without conditions. The correct specification must state the precondition that the array is sorted in non-decreasing order.

### 7.2. Detecting boundary-case bugs

Suppose an average-computing function is described as "returning the arithmetic mean of every list of numbers".

The empty list is a case to consider. The mean formula:

\[
\bar{x}=\frac{x_1+x_2+\cdots+x_n}{n}
\]

is undefined when \(n=0\). If the specification does not exclude empty lists or define how to handle them, the function cannot meet the requirement as written for every list.

This can be a counterexample to the universal specification "every list has a defined arithmetic mean", or a sign that the specification needs to add the input domain and handling for the empty case.

### 7.3. Counterexamples for loop invariants

A loop invariant is a property expected to hold at certain points during execution. If a reachable state makes the invariant false, that state is a counterexample to the invariant assertion.

For example, for an array-scanning algorithm, one might state:

"After processing the first \(i\) elements, the sum variable equals the sum of those exact \(i\) elements."

A counterexample can appear if the loop starts at the wrong index, double-counts the first element, or omits the last element. To prove an invariant, one must check that it holds before the loop, is preserved after each iteration, and suffices to deduce the result when the loop terminates.

### 7.4. Property-based testing

In property-based testing, the tester describes properties that should hold over an input domain and generates many inputs to search for violating cases.

For example, for a sorting function \(sort(A)\), one can test the properties:

- The result has the same number of elements as the input.
- The result contains the exact same elements as the input, including multiplicities.
- The result is sorted in non-decreasing order.

An input causing one of these properties to fail is an empirical counterexample for the function on the examined domain. Testing tools often try **shrinking** the counterexample to find a simpler input that still makes the property fail. Smaller inputs help developers understand the cause of the bug faster.

Testing can find counterexamples, yet finding no bugs after many runs does not automatically prove the property holds for all inputs. To have a general guarantee, a proof or suitable verification method is needed.

### 7.5. Distinguishing algorithm bugs from specification bugs

A case failing to meet a requirement can show that the algorithm is wrong, or it can show that the requirement misstated the applicability domain.

For example, binary search failing on an unsorted array does not prove the binary search algorithm is wrong relative to its standard specification, because the algorithm's precondition was violated. It only disproves the broader statement that the algorithm works properly on every array.

When analyzing a counterexample, identify whether you are checking:

- Correctness of the algorithm under stated preconditions.
- Completeness of the specification.
- Correctness of the implementation program.
- Or a property of the data or system state.

## 8. Counterexamples and other proof methods

Counterexamples are usually used to disprove assertions, whereas direct proof, contradiction, and induction are usually used to confirm assertions. They complement each other in the reasoning process.

| Goal | Suitable method | What must be shown |
|---|---|---|
| Disprove \(\forall x\,P(x)\) | Counterexample | One \(a\) such that \(\neg P(a)\) |
| Prove \(\exists x\,P(x)\) | Provide a witness | One \(a\) such that \(P(a)\) |
| Disprove \(A\to B\) | Conditional counterexample | \(A\) true and \(B\) false |
| Prove \(\forall x\,P(x)\) | General proof | \(P(a)\) for an arbitrary object in the domain |
| Prove non-existence | Proof of negated existence | \(\forall x\,\neg P(x)\) |

A counterexample does not replace a proof for true statements. If thousands of cases have been tried without finding a counterexample, we still do not have a general proof unless the finite domain has been exhaustively checked or a guaranteed argument exists.

Conversely, if a valid counterexample is found, there is no need to continue checking other cases to disprove the universal statement. Remaining cases may be helpful for exploring the true scope of the property, but they do not change the conclusion that the original statement is false.

## 9. Common mistakes when using counterexamples

**Choosing an object outside the domain.** A negative number cannot disprove a statement speaking only about positive natural numbers. Always check the domain before computing.

**Failing to satisfy the premise.** For if-then statements, a case making the premise false is not a counterexample. One must make the premise true and the conclusion false.

**Only giving true examples.** An example satisfying a property does not prove the property holds for all objects. To prove universally, general reasoning is required.

**Confusing a counterexample with an existential witness.** An element satisfying \(P\) proves \(\exists xP(x)\); it does not disprove it. An element not satisfying \(P\) is also insufficient to disprove an existential statement.

**Incomplete calculation.** Concrete values must be shown and the conclusion must be confirmed actually false. An example stated without checking conditions may be unconvincing.

**Ignoring hidden assumptions.** A theorem may require positive integers, continuous functions, square matrices, or sorted arrays. If assumptions are ignored, one may end up disproving a different statement from the one actually needing verification.

**Overgeneralizing from a counterexample.** A counterexample disproves the universal statement under consideration, yet does not by itself prove which alternative proposition is true. After disproving, restate the appropriate condition or property and prove it separately if needed.

## 10. Self-check exercises

For each statement, identify the domain, find a counterexample if one exists, and explain why that case is valid.

**Exercise 1 — Arithmetic.** "Every prime number is greater than 2."

**Exercise 2 — Parity.** "The sum of two odd integers is always odd."

**Exercise 3 — Algebra.** "If \(a^2=b^2\) then \(a=b\) for all real numbers \(a,b\)."

**Exercise 4 — Conditional statement.** "For every integer \(n\), if \(n^2\) is even then \(n\) is odd."

**Exercise 5 — Geometry.** "For every triangle, there are always at least two equal sides."

**Exercise 6 — Functions.** "The function \(f:\mathbb{Z}\to\mathbb{Z}\), \(f(x)=x^2\), is injective."

**Exercise 7 — Sets.** "If \(A\cap B=A\) then \(B\subseteq A\)."

**Exercise 8 — Existence.** "There exists an integer \(n\) such that \(n^2=2\)." Are a few non-satisfying values enough to disprove this statement? State an appropriate proof method.

**Exercise 9 — Algorithms.** "Binary search works properly on every array of integers." Give a counterexample input if the algorithm lacks the sorting precondition.

**Exercise 10 — Scope analysis.** An algorithm is proved correct for every sorted array. Can an unsorted array be used as a counterexample to that theorem? Explain.

**Suggested answers:**

1. Choose 2. It is a prime number yet is not greater than 2.
2. Choose \(1\) and \(3\). The sum equals \(4\), which is even.
3. Choose \(a=2,b=-2\). Their squares are equal yet the two numbers differ.
4. Choose \(n=2\). Its square is 4, which is even, yet \(n\) is not odd.
5. Choose a triangle with sides 3, 4, and 5. All triangle inequalities are satisfied yet the three sides differ, so this is a counterexample.
6. Choose \(x_1=2,x_2=-2\). Two different inputs produce the same output 4, so the function is not injective.
7. Choose \(A=\{1\}\), \(B=\{1,2\}\). Then \(A\cap B=A\) yet \(B\not\subseteq A\).
8. No. A few non-satisfying values do not prove no integer exists. Assume \(n^2=2\). Then \(n^2\) is even so \(n\) is even; set \(n=2k\), giving \(4k^2=2\), or \(2k^2=1\), absurd since the left-hand side is even while the right-hand side is odd. Thus no integer \(n\) satisfies it.
9. Choose array \([2,1]\), search for value 1. With a standard binary search implementation, the algorithm may discard the half containing the target value because the array is unsorted.
10. No. An unsorted array lies outside the input domain of the theorem, so it cannot refute the theorem. It only shows that the sorting precondition must not be omitted when applying the algorithm.

## 11. Learning summary

A counterexample is a concrete object satisfying the domain and hypotheses yet making the asserted property false. For universal statements, a single valid counterexample suffices to disprove them. For conditional statements, one must keep the premise true and make the conclusion false. For existential or uniqueness statements, examine the quantifier structure carefully before choosing how to disprove.

In computer science, counterexamples help uncover inputs that make algorithms fail, states that violate invariants, and missing conditions in specifications. A good counterexample always includes the domain, hypotheses, calculations, and a clear indication of how the conclusion is violated. This skill helps evaluate arguments rigorously and build more accurate assertions.
