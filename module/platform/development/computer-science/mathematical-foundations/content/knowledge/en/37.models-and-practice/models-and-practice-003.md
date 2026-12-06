# Writing logical specifications and finding counterexamples

## 1. From natural-language requirements to testable propositions

A software requirement is often expressed in natural language: “the list must be sorted”, “each account has only one owner”, “the search function returns the position of the element if the element exists”. These sentences are easy to read but can still be ambiguous: is an empty list valid, how are duplicate elements handled, is the returned position 0-based or 1-based, and under what input conditions must the result hold?

**Formal specification** translates requirements into logical propositions that clearly define the domain of objects, conditions, and expected results. Thereby, we can check a design, prove the correctness of an algorithm, or find an input that exposes a false claim.

An important tool in this process is the **counterexample**. A counterexample is a specific case that satisfies the hypothesis of a claim but makes that claim false. One valid counterexample is sufficient to refute a universal proposition; conversely, testing many cases without seeing an error does not prove the proposition true.

This lesson focuses on how to write specifications using propositional logic and predicate logic, describe preconditions/postconditions, negate propositions, and systematically find counterexamples.

## 2. Components of a specification

A good specification needs to clarify four things:

1. **Objects**: are we talking about integers, arrays, graphs, accounts, or program states?
2. **Domain**: what values are allowed to appear?
3. **Conditions**: what must the input satisfy and what must the output guarantee?
4. **Scope of guarantee**: does the proposition hold for all valid inputs, only for one case, or only when an additional assumption is satisfied?

For example, the sentence “the function returns the smallest element” is not yet a complete specification. We need to know whether the input can be an empty array or not, what type of values the array contains, whether the function returns the smallest value or its index, and if multiple elements are equally smallest, which element is chosen.

A clear specification helps the implementer, the tester, and the user share the same understanding of the required behavior.

## 3. Propositional logic in specifications

### 3.1. Propositions and truth values

A **proposition** is a declarative statement that has a truth value of true or false. We usually denote propositions by \(P,Q,R\).

Examples:

- \(P\): “The integer \(n\) is even”.
- \(Q\): “\(n\) is divisible by 2”.
- \(R\): “The output array is sorted in non-decreasing order”.

In a defined domain and state, each proposition has a truth value. A question, command, or expression containing unassigned variables is usually not yet a complete proposition.

### 3.2. Logical connectives

| Symbol | Name | Meaning |
|---|---|---|
| \(\neg P\) | Negation | \(P\) is not true |
| \(P\land Q\) | Conjunction | Both \(P\) and \(Q\) are true |
| \(P\lor Q\) | Disjunction | At least one of \(P,Q\) is true |
| \(P\Rightarrow Q\) | Implication | If \(P\) is true then \(Q\) is true |
| \(P\Leftrightarrow Q\) | Equivalence | \(P,Q\) have the same truth value |

In specifications, conjunction often combines multiple mandatory conditions. Disjunction expresses valid alternatives. Implication often connects an assumption with a guarantee.

For example, a function taking a positive integer and returning its square can be described as:

\[
P(n): n>0,\qquad Q(n,r):r=n^2.
\]

The claim about behavior is \(P(n)\Rightarrow Q(n,r)\): for positive inputs, the result must equal the square of the input.

### 3.3. Truth table of implication

The proposition \(P\Rightarrow Q\) is false only in the case where \(P\) is true but \(Q\) is false:

| \(P\) | \(Q\) | \(P\Rightarrow Q\) |
|---|---|---|
| True | True | True |
| True | False | False |
| False | True | True |
| False | False | True |

This is very important when finding counterexamples. To refute \(P\Rightarrow Q\), one must find a case in which the hypothesis \(P\) is satisfied but the conclusion \(Q\) is not true.

If the hypothesis is false, the implication is still true in classical logic. This is called **vacuous truth**. Therefore, a specification with an overly strong precondition may be logically true yet guarantee nothing for many practical inputs.

### 3.4. Negating connectives

De Morgan's laws:

\[
\boxed{\neg(P\land Q)\equiv\neg P\lor\neg Q}
\]

\[
\boxed{\neg(P\lor Q)\equiv\neg P\land\neg Q}
\]

And:

\[
\neg(P\Rightarrow Q)\equiv P\land\neg Q.
\]

The last rule explains the exact form of a counterexample to an implication: hypothesis true, conclusion false.

## 4. Predicates and quantifiers

### 4.1. Predicates

A **predicate** is an expression containing variables, which becomes a proposition when the variables are replaced with values from a defined domain.

Example:

\[
P(n): n\text{ is even}.
\]

For \(n=4\), \(P(4)\) is true; for \(n=5\), \(P(5)\) is false.

When writing a specification, the domain of the variable must be stated. The same formula can carry different meanings on \(\mathbb Z\), \(\mathbb N\), \(\mathbb R\), or a specific dataset.

### 4.2. Universal quantifier

The symbol \(\forall\) is read “for all”. The proposition

\[
\forall x\in D,\ P(x)
\]

asserts that the predicate \(P(x)\) holds for every element of the domain \(D\).

For example, an array \(a\) of \(n\) elements is sorted in non-decreasing order when:

\[
\boxed{
\forall i\in\mathbb Z,\ 0\le i<n-1,\quad a[i]\le a[i+1].
}
\]

If \(n\) equals 0 or 1, there exists no index \(i\) in the index set above. The universal proposition is then vacuously true. This matches the convention that an empty or single-element array is already sorted.

### 4.3. Existential quantifier

The symbol \(\exists\) is read “there exists at least one”. The proposition

\[
\exists x\in D,\ P(x)
\]

asserts that there is at least one element in \(D\) satisfying \(P\).

For example, an array contains the value \(v\) when:

\[
\exists i\in\mathbb Z,\ 0\le i<n,\quad a[i]=v.
\]

If the array is empty, this proposition is false, because there is no index witnessing the existence.

### 4.4. Unique existence

The symbol \(\exists!\) denotes “there exists a unique”. The proposition

\[
\exists!x\in D,\ P(x)
\]

means there exists an element satisfying \(P\), and every element satisfying \(P\) equals that element.

It can be expanded as:

\[
\exists x\in D:
P(x)\land
\forall y\in D\,(P(y)\Rightarrow y=x).
\]

For example, in a binary search tree with distinct keys, if a key \(k\) appears, there is a unique node containing that key. The “unique” condition is stronger than the “at least one” condition.

## 5. Negating quantified propositions

Negating quantifiers is an essential technique for checking specifications and constructing counterexamples:

\[
\boxed{\neg(\forall x\in D,\ P(x))
\equiv\exists x\in D,\ \neg P(x)}
\]

\[
\boxed{\neg(\exists x\in D,\ P(x))
\equiv\forall x\in D,\ \neg P(x)}
\]

In other words:

- To negate “every element has property \(P\)”, it suffices to exhibit one element that does not have \(P\).
- To negate “at least one element has property \(P\)”, one must prove that no element has \(P\).

For example, the negation of:

\[
\forall i,\quad a[i]\ge0
\]

is:

\[
\exists i,\quad a[i]<0.
\]

A negative element is a sufficient counterexample to refute the claim that all elements are non-negative.

Conversely, the negation of:

\[
\exists i,\quad a[i]=0
\]

is:

\[
\forall i,\quad a[i]\ne0.
\]

Merely finding one non-zero element is not enough to prove that the array does not contain 0.

### 5.1. Quantifier order matters

The following two propositions are not equivalent:

\[
\forall x\in X,\ \exists y\in Y,\ R(x,y)
\]

and

\[
\exists y\in Y,\ \forall x\in X,\ R(x,y).
\]

The first proposition allows each \(x\) to have a different \(y\). The second proposition requires a single \(y\) to be chosen to satisfy the condition for all \(x\).

For example, “every user has a password” does not mean “there is a common password for all users”.

When negating multiple nested quantifiers, each quantifier must be flipped and the inner predicate must be negated:

\[
\neg(\forall x\ \exists y\ R(x,y))
\equiv\exists x\ \forall y\ \neg R(x,y).
\]

One must not flip only the outermost quantifier and leave the rest unchanged.

## 6. Writing precondition and postcondition specifications

### 6.1. Precondition

A **precondition** is a condition that must be true before an operation is executed. The symbol \(P\) usually describes the assumptions about the input and initial state.

For example, a function that divides two real numbers may require:

\[
P(a,b): b\ne0.
\]

If a function takes an array and accesses the element at index \(i\), the precondition may be:

\[
0\le i<n.
\]

The precondition must be sufficient for the operations to be well-defined and for the postcondition to be guaranteed.

### 6.2. Postcondition

A **postcondition** describes what must be true after the operation finishes. The symbol \(Q\) usually relates the result to the initial input.

For example, for the squaring function:

\[
Q(a,r):r=a^2.
\]

For the division function:

\[
Q(a,b,r):r\cdot b=a
\]

when \(b\ne0\) and an appropriate arithmetic type is chosen. In floating-point arithmetic, the specification needs to state the allowed tolerance instead of requiring exact real-number equality.

### 6.3. Hoare triple

One way to write a program specification is a **Hoare triple**:

\[
\boxed{\{P\}\ C\ \{Q\}}
\]

Where:

- \(P\) is the precondition.
- \(C\) is the program or operation.
- \(Q\) is the postcondition.

The meaning of a Hoare triple in basic program logic is: if \(P\) is true before running \(C\), and \(C\) terminates, then \(Q\) is true after running.

This is how **partial correctness** is expressed. To conclude that the program always terminates and is therefore **total correctness**, one must additionally prove termination.

### 6.4. Example specification of a search function

Given an array \(a\) of \(n\) elements and a target value \(v\). The function returns index \(r\), or \(-1\) if not found.

Precondition:

\[
P:\ n\ge0,\quad a\text{ is an array of }n\text{ elements}.
\]

Postcondition:

\[
\begin{aligned}
Q:\quad&
(r=-1\Rightarrow
\forall i\in\mathbb Z,\ 0\le i<n,\ a[i]\ne v)\\
&\land\\
&(r\ne-1\Rightarrow
0\le r<n\land a[r]=v).
\end{aligned}
\]

This specification states that the result \(-1\) is returned only when there is no matching element, while a valid index must point directly to the target element.

If it is required to return the first occurrence, the postcondition must add:

\[
\forall i\in\mathbb Z,\ 0\le i<r,\quad a[i]\ne v.
\]

A small detail in a natural-language requirement can significantly change the specification.

## 7. Specifying a sorting algorithm

### 7.1. Two independent properties

Suppose an algorithm takes an input array \(a\) and returns an array \(b\). A correct sorting result must satisfy at least two properties:

**First, non-decreasing order:**

\[
\boxed{
\forall i\in\mathbb Z,\ 0\le i<|b|-1,\quad b[i]\le b[i+1].
}
\]

**Second, preservation of elements:**

\[
\boxed{\operatorname{multiset}(b)=\operatorname{multiset}(a).}
\]

The second property requires each value to appear the exact same number of times as in the input. Checking order alone is not enough to guarantee that the result is a permutation of the input.

### 7.2. A more complete specification

For a function **sort(a)** returning \(b\), we can describe:

\[
\begin{aligned}
P &: a\text{ is a finite array of comparable elements};\\
Q &: |b|=|a|\\
&\land\operatorname{multiset}(b)=\operatorname{multiset}(a)\\
&\land\forall i\in\mathbb Z,\ 0\le i<|b|-1,\ b[i]\le b[i+1].
\end{aligned}
\]

If the value domain has a partial order or the comparison does not induce a consistent ordering, the comparison assumption must be stated explicitly. For real numbers with NaN values, for instance, the \(\le\) relation does not have the usual properties across all values.

### 7.3. Counterexample for an incomplete specification

Suppose we only require the output to be sorted. With input:

\[
a=[1,2,4],
\]

the output:

\[
b=[1,2,3]
\]

is non-decreasing, but does not preserve the element 4 and introduces the element 3 on its own. Therefore, the output satisfies the ordering condition yet the algorithm is still wrong in the sense of sorting.

This counterexample shows that the specification must fully describe both ordering and data preservation.

## 8. Specifying loops with invariants

A **loop invariant** is a proposition that must be true at certain defined points during iteration, typically before each check of the loop condition.

To use an invariant to prove an algorithm, three steps are usually needed:

1. **Initialization**: the invariant holds before the first iteration.
2. **Maintenance**: if the invariant holds before an iteration and the loop continues, it still holds after that iteration.
3. **Termination**: combine the invariant with the stopping condition to deduce the postcondition.

### 8.1. Example: sum of array elements

Suppose the input is an array \(a\) having at least \(n\) elements and \(n\ge0\). Consider the algorithm computing the sum of the first \(n\) elements:

~~~text
sum = 0
i = 0
while i < n:
    sum = sum + a[i]
    i = i + 1
return sum
~~~

Choose the invariant at the start of each condition check:

\[
\boxed{
sum=\sum_{j=0}^{i-1}a[j]
\quad\land\quad 0\le i\le n.
}
\]

**Initialization:** before the loop, \(i=0\), \(sum=0\). An empty sum equals 0, so the invariant holds.

**Maintenance:** suppose \(i<n\) and the invariant holds. After the addition statement:

\[
sum_{\mathrm{new}}
=\sum_{j=0}^{i-1}a[j]+a[i]
=\sum_{j=0}^{i}a[j].
\]

After incrementing \(i\) by 1, the invariant continues to hold.

**Termination:** the loop stops when \(i\ge n\). Combined with \(i\le n\) in the invariant, we have \(i=n\), so:

\[
sum=\sum_{j=0}^{n-1}a[j].
\]

This is the desired postcondition.

If we need to prove that the algorithm always terminates, we can use the variant quantity \(n-i\). This quantity is non-negative while the loop runs and decreases by 1 after each iteration, so the loop terminates in finitely many steps.

## 9. Counterexamples and how to refute a claim

### 9.1. Counterexample for a universal proposition

A claim of the form:

\[
\forall x\in D,\ P(x)
\]

is refuted if we find an \(x_0\in D\) such that:

\[
\boxed{\neg P(x_0).}
\]

There is no need to find many cases. One valid counterexample is enough.

For example, the claim “every prime number is odd” is refuted by the number 2: 2 is a prime number but is not odd.

### 9.2. Counterexample for an implication

For the proposition:

\[
\forall x,\quad P(x)\Rightarrow Q(x),
\]

a counterexample needs to satisfy:

\[
P(x_0)\land\neg Q(x_0).
\]

For example, the claim “if \(n^2\) is divisible by 2 then \(n\) is divisible by 4” is false. Choose \(n=2\): \(n^2=4\) is divisible by 2, but \(n=2\) is not divisible by 4.

### 9.3. Counterexample for an algorithmic claim

Suppose a function **contains(a, v)** is claimed to return **true** if and only if \(v\) appears in the array. A wrong implementation might only check the first element:

~~~text
contains(a, v):
    return a[0] == v
~~~

With input \(a=[4,7,9]\), \(v=9\), the target element exists yet the function returns **false**. This is a counterexample to the completeness of the function.

With an empty-array input, the program can also perform an out-of-bounds access. This case shows that a precondition must be specified or empty inputs must be handled separately.

### 9.4. A counterexample is not a random example

A case is a counterexample only when it:

- Belongs to the stated domain.
- Satisfies all hypotheses of the claim.
- Makes the conclusion false.

If we choose an input outside the valid domain, we have not refuted the claim within the scope of the specification. For example, if a function is only defined for \(n>0\), the input \(n=-1\) is not a valid counterexample to the function's guarantee.

## 10. Strategies for systematically finding counterexamples

Instead of trying completely random inputs, analyze the structure of the proposition and find cases likely to expose omitted assumptions.

### 10.1. Test the smallest sizes

For algorithms on arrays or strings, try:

- Size 0.
- Size 1.
- Size 2.

Small cases help detect index errors, assumptions about the first/last element, and loop conditions.

### 10.2. Test boundary values

For numeric domains, check:

- The smallest and largest allowed values.
- Negative numbers, 0, and positive numbers if the domain permits.
- Values right next to a threshold.
- Values that may cause overflow or loss of precision.

With a constraint \(x>0\), values such as \(x=0\), \(x=\varepsilon\), and very large \(x\) help check how the model handles boundaries and scale.

### 10.3. Test duplicate data and special orders

For arrays, one should check:

- All elements equal.
- Already increasing array.
- Completely decreasing array.
- Many duplicate values.
- The target element located at the start, middle, end, or absent.

These data often expose hidden assumptions about uniqueness, ordering, or multiplicity.

### 10.4. Find points making the hypothesis true and the conclusion false

For \(P\Rightarrow Q\), split the problem into two questions:

1. Is there any input that makes \(P\) true?
2. Among those inputs, is there any case that makes \(Q\) false?

This is a direct translation from logic to search strategy.

### 10.5. Shrink the counterexample

Once an input that causes the error to appear is found, try simplifying it while preserving the error:

- Reduce the array size.
- Reduce the magnitude of numbers.
- Remove unnecessary elements.
- Shorten strings or paths in a graph.
- Eliminate conditions that do not affect the error.

Small counterexamples are usually easier to understand, easier to reproduce, and easier to turn into regression tests.

## 11. Distinguishing counterexamples, testing, and proofs

These three activities are related but have different roles:

| Activity | Goal | Conclusion that can be drawn |
|---|---|---|
| Testing | Run the program on some inputs | Can detect bugs on the executed cases |
| Finding counterexamples | Find a case refuting a universal claim | One valid counterexample suffices to prove the claim false |
| Proof | Reason for all cases in the stated domain | Guarantees the proposition holds under the assumptions and model |

Testing that finds no errors does not mean the program is correct for all inputs. However, specification-based testing helps turn abstract requirements into cases that can be run automatically.

A mathematical counterexample can become a regression test case. After fixing the bug, we keep that test case to ensure the old bug does not reappear.

## 12. Writing better specifications by clarifying quantifiers

### 12.1. “Every” and “some”

The sentence “every user has access permission” differs from “some users have access permission”. The first uses a universal quantifier, and the second uses an existential quantifier.

In a system:

\[
\forall u\in Users,\ HasAccess(u)
\]

and

\[
\exists u\in Users,\ HasAccess(u)
\]

are two completely different requirements.

### 12.2. “At least one” and “exactly one”

If an account must have exactly one primary profile, one can write:

\[
\forall a\in Accounts,\quad
\exists!p\in Profiles,\ PrimaryOf(p,a).
\]

If one only writes \(\exists p\), the specification allows multiple primary profiles to belong to the same account.

### 12.3. Constraining relations between elements

The requirement “each order must belong to a valid customer” can be expressed as:

\[
\forall o\in Orders,\quad
\exists c\in Customers,\ BelongsTo(o,c).
\]

If it is also required that each order belongs to only one customer, uniqueness must be added:

\[
\forall o\in Orders,\ \exists!c\in Customers,\ BelongsTo(o,c).
\]

The specification must express the exact allowed multiplicity of the relation, not merely state in general that “there is a link”.

## 13. Turning requirements into specifications step by step

A practical workflow that can be used for mathematical, algorithmic, or software problems:

1. **Extract nouns and quantities**: identify objects, input variables, results, and states.
2. **Fix the domain**: state clearly the type, value range, size, and constraints.
3. **Write hypotheses**: use conjunction to gather input conditions.
4. **Write guarantees**: describe the result that must hold after the operation finishes.
5. **Choose quantifiers**: determine whether the requirement applies to all elements, there exists an element, or there exists a unique element.
6. **Clarify quantifier order**: check which variable depends on which variable.
7. **Consider boundaries**: empty inputs, duplicate elements, extreme values, and cases with no solution.
8. **Negate the requirement**: determine the exact form of a violating case.
9. **Find counterexamples**: try small and boundary cases, then shrink the failing case.
10. **Turn counterexamples into tests**: record the input, actual output, and expected output.
11. **Prove the remaining part**: after addressing the found counterexamples, a proof is still needed if the requirement is a universal guarantee.

## 14. Common mistakes

1. **Omitting the variable's domain.** A proposition may be true on integers yet false on real numbers, or vice versa.
2. **Using the wrong quantifier.** “All” and “exists” are not interchangeable.
3. **Swapping quantifier order.** \(\forall x\exists y\) usually differs from \(\exists y\forall x\).
4. **Negating quantifiers incorrectly.** Negating \(\forall\) gives \(\exists\) and the inner predicate must be negated.
5. **Omitting a postcondition clause.** A properly sorted output does not necessarily preserve the input data.
6. **Using an out-of-domain counterexample.** A case that does not satisfy the precondition does not refute a conditional guarantee.
7. **Mistaking a few test cases for a proof.** Finite testing does not prove a claim holds for infinitely many inputs.
8. **Confusing vacuous truth with a useful guarantee.** A precondition that is never true makes the Hoare triple vacuously true, yet the operation applies to no practical input.
9. **Ignoring termination.** The postcondition of partial correctness is only required when the program terminates; termination must be proved separately if a full guarantee is wanted.

## 15. Self-check exercises

**Exercise 1.** Write the negation of the proposition:

\[
\forall n\in\mathbb Z,\quad n^2\ge0.
\]

The negation is:

\[
\exists n\in\mathbb Z,\quad n^2<0.
\]

No integer satisfies this condition, because the square of an integer is always non-negative. Hence the original proposition is true.

**Exercise 2.** Find a counterexample to the claim “every prime number is odd”.

Choose \(n=2\). The number 2 is prime yet even, so the claim is false.

**Exercise 3.** Find a counterexample to the proposition “if \(n^2\) is even then \(n\) is divisible by 4”, for \(n\in\mathbb Z\).

Choose \(n=2\). Then \(n^2=4\) is even, but \(2\) is not divisible by \(4\). The hypothesis is true and the conclusion is false.

**Exercise 4.** Write the postcondition for a function returning the smallest value of a non-empty array \(a\).

If the function returns \(m\), the postcondition is:

\[
\boxed{
m\in\{a[0],\ldots,a[n-1]\}
\land
\forall i\in\{0,\ldots,n-1\},\ m\le a[i].
}
\]

The precondition needs \(n>0\). The two parts of the postcondition ensure \(m\) is both an element of the array and no greater than any element.

**Exercise 5.** Why is the condition “the output array is sorted” not enough to specify a sorting algorithm?

Because the algorithm could return a different array that is still sorted. For example, input \([1,2,4]\), output \([1,2,3]\) satisfies ordering but does not preserve the elements. An additional condition that the output multiset equals the input multiset is needed.

**Exercise 6.** Negate the proposition:

\[
\forall x\in X,\ \exists y\in Y,\ R(x,y).
\]

The negation is:

\[
\boxed{\exists x\in X,\ \forall y\in Y,\ \neg R(x,y).}
\]

That means there exists at least one \(x\) that has no \(y\) making the relation \(R(x,y)\) true.

**Exercise 7.** A program has the Hoare triple \(\{P\}C\{Q\}\). Does that automatically prove \(C\) always terminates?

No. Under partial correctness, a Hoare triple guarantees \(Q\) if the program starts in a state satisfying \(P\) and terminates. To prove total correctness, one must additionally prove that the program always terminates.

**Exercise 8.** A search function returns an index \(r\). Write the condition to guarantee that if \(r=-1\) then the value \(v\) does not appear in the array.

\[
\boxed{
r=-1\Rightarrow
\forall i\in\mathbb Z,\ 0\le i<n,\ a[i]\ne v.
}
\]

This is the no-omission condition: if the function reports not found, there must be no element equal to \(v\).

**Exercise 9.** Given the proposition “there exists a negative element in the array”. What is the negation of this proposition?

\[
\exists i,\ a[i]<0
\]

has the negation:

\[
\boxed{\forall i,\ a[i]\ge0.}
\]

To prove the array has no negative elements, one must check or prove that every element is non-negative.

**Exercise 10.** A test suite passes on 1,000 inputs. Can we conclude the algorithm is correct for all inputs?

No. Test cases only confirm behavior on the executed inputs. To guarantee correctness for all inputs in the domain, a proof or a formal verification method with an equivalent guarantee is required.

The exercises check quantifier negation, counterexamples for universal and conditional propositions, writing pre/postconditions, algorithm specifications, and the limits of testing.
