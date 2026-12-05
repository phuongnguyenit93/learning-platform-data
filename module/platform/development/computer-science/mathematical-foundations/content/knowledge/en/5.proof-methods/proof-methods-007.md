# Constructive existence proofs

In mathematics and computer science, many statements do not require us to find all objects satisfying a property. They only assert that **at least one such object exists**. For instance, "there is an even integer greater than \(100\)", "a connected graph has a path between every pair of vertices", or "a nonempty array has a minimum element". To prove such statements constructively, we exhibit a concrete object or describe a procedure that produces that object, and then prove that the produced object satisfies the requirement.

This lesson belongs to the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Constructive existence proofs train how to turn an existence statement into a checkable witness, while forming a foundation for algorithm design and reasoning about program correctness.

## 1. Existence statements and the meaning of a witness

An existence statement has the form:

\[
\exists x\in D:\ P(x),
\]

read as "there exists at least one element \(x\) in domain \(D\) such that property \(P(x)\) holds".

Where:

- \(D\) is the domain of objects allowed to be chosen.
- \(x\) is the object to be found or proved to exist.
- \(P(x)\) is the condition the object must satisfy.

A concrete value \(x_0\) is called a **witness** if:

\[
x_0\in D
\quad\text{and}\quad
P(x_0)\text{ is true}.
\]

Once a witness has been presented and both conditions above have been checked, we have proved the existence statement. There is no need to list every satisfying object; one valid witness is enough.

For example, the statement "there exists an even integer greater than \(10\)" is written:

\[
\exists n\in\mathbb{Z}:\ n>10\land n\text{ is even}.
\]

Choose \(n=12\). We have \(12\in\mathbb{Z}\), \(12>10\), and \(12=2\cdot 6\) so \(12\) is even. Therefore, \(12\) is a witness and the statement is proved.

Note that the witness must belong to the exact stated domain. If the problem requires an integer, a real number such as \(12.5\) cannot serve as a witness, even though it is greater than \(10\).

## 2. Structure of a constructive existence proof

For the statement \(\exists x\in D:P(x)\), the proof can be presented in three steps:

1. **Choose or construct the object.** State clearly where \(x_0\) comes from. The object may be a fixed value, an expression depending on input data, or the result of an algorithm.
2. **Check the domain.** Prove \(x_0\in D\), i.e., the constructed object has the right type and belongs to the required scope.
3. **Check the property.** Substitute \(x_0\) into the condition and prove \(P(x_0)\) is true.

Presentation template:

> Consider the object \(x_0=\ldots\). We have \(x_0\in D\). On the other hand, from the definition of \(x_0\), it follows that \(P(x_0)\). Therefore there exists \(x\in D\) such that \(P(x)\).

A witness is not always a number. It can be a set, a function, a sequence, a path in a graph, a data structure, or a configuration satisfying constraints.

## 3. Constructing a witness by formula

A direct way is to find a formula that produces the witness. The formula may depend on parameters of the statement, so the proof must show the formula works for every parameter value in the stated domain.

### Example 1: there is always an even number no smaller than a given non-negative integer

Prove:

\[
\forall n\in\mathbb{N}_0,\ \exists m\in\mathbb{N}_0:
m\geq n\land m\text{ is even}.
\]

**Construction:** for an arbitrary \(n\in\mathbb{N}_0\), choose:

\[
m=2n.
\]

**Verification:**

- Since \(n\geq 0\), we have \(m=2n\in\mathbb{N}_0\).
- \(m-n=2n-n=n\geq 0\), therefore \(m\geq n\).
- \(m=2n\) is a multiple of \(2\), so \(m\) is even.

Thus for each \(n\in\mathbb{N}_0\), the formula \(m=2n\) produces a valid witness.

### Example 2: creating an integer whose sum with a given number is odd

Prove:

\[
\forall n\in\mathbb{Z},\ \exists k\in\mathbb{Z}:
n+k\text{ is odd}.
\]

For any \(n\), choose \(k=n+1\). Since \(n\in\mathbb{Z}\), we have \(k\in\mathbb{Z}\). Moreover:

\[
n+k=n+(n+1)=2n+1.
\]

For every integer \(n\), \(2n+1\) is odd. Therefore \(k=n+1\) is a witness for every \(n\in\mathbb{Z}\), and the statement is proved.

The key point of this example is that the witness is determined from the value \(n\). We do not choose a single fixed \(k\) for all cases; we provide a construction rule applicable to each \(n\).

## 4. Constructing an object that is a set or function

In discrete mathematics, a witness is often a mathematical structure. In that case, besides stating the structure, we must prove it has the right type and satisfies the necessary conditions.

### Example: constructing an injective function from a set into its power set

For any set \(A\), the power set of \(A\), denoted \(\mathcal{P}(A)\), is the set of all subsets of \(A\). We prove there exists an injective function:

\[
f:A\rightarrow\mathcal{P}(A).
\]

**Function construction:** for each \(a\in A\), set:

\[
f(a)=\{a\}.
\]

**Checking the function has the right type:** since \(a\in A\), the singleton set \(\{a\}\) is a subset of \(A\). Therefore \(f(a)\in\mathcal{P}(A)\), so the rule above defines a function from \(A\) to \(\mathcal{P}(A)\).

**Proving injectivity:** assume \(f(a)=f(b)\). By definition:

\[
\{a\}=\{b\}.
\]

Two singleton sets are equal only when their unique elements are equal, which implies \(a=b\). Thus \(f\) is injective.

We have constructed a concrete function and proved its injectivity property. This proof holds even when \(A\) is empty: in that case, the empty function from \(\varnothing\) to \(\mathcal{P}(\varnothing)\) is still injective.

## 5. Construction by algorithm

Sometimes there is no short formula to write the witness directly, yet we can describe an algorithm that produces it. A proof of this type must make clear:

- Which conditions the input satisfies.
- What object the algorithm produces.
- That the algorithm terminates.
- That the final result belongs to the required domain and satisfies the property to be proved.

### Example: a finite nonempty sequence of integers has a minimum element

Given an integer sequence \(A[0],A[1],\ldots,A[n-1]\), with \(n\geq 1\). We want to prove there exists an element \(m\) of the sequence such that:

\[
m\in\{A[0],\ldots,A[n-1]\}
\quad\land\quad
\forall j\in\mathbb{Z}\ (0\leq j<n\Rightarrow m\leq A[j]).
\]

We construct \(m\) by scanning the sequence:

~~~text
minimum := A[0]
i := 1
while i < n:
    if A[i] < minimum:
        minimum := A[i]
    i := i + 1
return minimum
~~~

To prove the result is a witness, use the loop invariant:

\[
\begin{aligned}
1\leq i\leq n,\quad
&minimum\in\{A[0],\ldots,A[i-1]\},\\
&\forall j\in\mathbb{Z}\ (0\leq j<i\Rightarrow minimum\leq A[j]).
\end{aligned}
\]

**Initialization:** initially \(i=1\) and \(minimum=A[0]\). Since \(n\geq 1\), index \(0\) is valid. The value \(minimum\) belongs to the scanned segment and is no greater than the only element in that segment. The invariant holds.

**Maintenance:** assume the invariant holds when \(i<n\). The algorithm compares \(A[i]\) with \(minimum\):

- If \(A[i]<minimum\), assign \(minimum=A[i]\). The new value is no greater than previously scanned elements because it is smaller than the old minimum, and also no greater than \(A[i]\).
- If \(A[i]\geq minimum\), keep \(minimum\) unchanged. The current value remains no greater than the new element and all previously scanned elements.

Then increment \(i\) to \(i+1\), so the invariant continues to hold for the extended scanned segment.

**Termination:** each iteration increments \(i\) by one and stops when \(i=n\), so the algorithm terminates in finitely many steps. Then the invariant states that \(minimum\) is an element of the entire sequence and is no greater than any element. Thus \(minimum\) is a witness for the existence of a minimum element.

This example shows that an algorithm can serve as a witness-construction method. The invariant proves that the intermediate result always retains the necessary information, and the termination condition turns that information into the conclusion for the entire input.

## 6. Role of domain and quantifiers

When proving an existence statement, the domain and order of quantifiers determine precisely what must be constructed.

Compare the two statements:

\[
\exists k\in\mathbb{Z},\ \forall n\in\mathbb{Z}: k>n
\]

and

\[
\forall n\in\mathbb{Z},\ \exists k\in\mathbb{Z}: k>n.
\]

The first statement asks for an integer \(k\) greater than every integer. No such integer can exist. The second statement allows choosing \(k\) depending on \(n\), and is true: choose \(k=n+1\).

Quantifier order cannot be swapped arbitrarily. In the second statement, the witness may vary with each \(n\); in the first statement, a single witness must work for all \(n\).

The domain has a similar effect. The statement "there exists \(x\) such that \(x^2=2\)" is true if the domain is the real numbers, with witness \(x=\sqrt{2}\), but false if the domain is the rational numbers. A witness is valid only when it both satisfies the property and belongs to the right domain.

## 7. Construction is not the same as guessing by trial

Providing a value that looks suitable is not yet a proof. The witness must be verified by reasoning based on the definitions and conditions of the problem.

For example, to prove "there exists a prime number greater than \(100\)", choosing \(101\) and merely asserting "\(101\) is prime" is not enough if primality has not been verified. We need to check possible prime divisors not exceeding \(\sqrt{101}\), namely \(2,3,5,7\); \(101\) is not divisible by any of them, so \(101\) is prime and is a valid witness.

For a witness produced by an algorithm, running a few test inputs also does not replace a proof for all valid inputs. One must prove the construction procedure always terminates and always returns an object meeting the requirement.

Points to check:

- **Right domain:** does the object have the right type, set, or bounds?
- **Sufficient conditions:** does the witness satisfy every clause of \(P(x)\)?
- **Parameter dependence:** if the statement has the form \(\forall n\,\exists x\), does the construction formula work for all \(n\)?
- **Termination:** if constructed by an algorithm, is the procedure guaranteed to stop?
- **Boundary cases:** does the formula or algorithm handle the smallest value, empty set, or boundary inputs according to the hypotheses?

## 8. Distinguishing existence, uniqueness, and efficient construction

The following three ideas are related but not synonymous:

| Concept | What is asserted |
|---|---|
| Existence | At least one object satisfies the property |
| Unique existence | Exactly one object satisfies the property |
| Efficient construction | There is a procedure to find or create the object with controlled resource cost |

A constructive existence proof gives us a witness. It does not automatically prove the witness is unique. To prove uniqueness, an additional argument is needed showing that any object satisfying the property equals the chosen witness.

Similarly, a construction may be mathematically correct yet very time-consuming. For instance, scanning all subsets of an \(n\)-element set can find a subset satisfying a condition if one exists, but the number of subsets is \(2^n\). Proving that a procedure can find a witness differs from proving that the procedure runs efficiently.

In computer science, three questions must be separated: whether a witness exists, whether an algorithm can find it, and how much time/memory the algorithm needs to find it.

## 9. Process for writing a constructive existence proof

When solving a problem, the following sequence can be applied:

1. Write the statement in the form \(\exists x\in D:P(x)\), or clearly identify the quantifiers if there are multiple variables.
2. Identify the domain \(D\) and split the property \(P(x)\) into small conditions.
3. Look at the structure of the conditions to guess a witness: a constant, a formula in terms of parameters, an existing element, or the output of an algorithm.
4. Define the witness accurately.
5. Prove the witness belongs to the domain.
6. Check each condition of the property one by one.
7. If using an algorithm, prove the correctness of the steps and termination.
8. Conclude by returning to the existential quantifier of the problem.

A clear proof is usually shorter than the exploration spent discovering the witness. The writer may try many values during exploration, but the final proof should present the witness and the reason it is always valid.

## 10. Self-check exercises

**Exercise 1.** Prove that there exists an even positive integer greater than \(n\), for every \(n\in\mathbb{N}_0\). Give a formula constructing the witness.

**Exercise 2.** Prove that for every integer \(n\), there exists an integer \(k\) such that \(n+k\) is even.

**Exercise 3.** Given a set \(A\), construct a function from \(A\) into \(\mathcal{P}(A)\) and prove that the function is injective.

**Exercise 4.** A finite sequence of integers has at least one element. Describe how to construct a minimum element and state the invariant that helps prove the algorithm correct.

**Exercise 5.** Explain the difference between the two statements \(\exists k\in\mathbb{Z}\,\forall n\in\mathbb{Z}:k>n\) and \(\forall n\in\mathbb{Z}\,\exists k\in\mathbb{Z}:k>n\). Which statement is true?

### Suggested answers

1. Choose \(m=2(n+1)\). Since \(n\geq 0\), \(m\) is an even positive integer and \(m-n=n+2>0\), so \(m>n\).
2. Choose \(k=n\). Then \(n+k=2n\) is even and \(k\in\mathbb{Z}\).
3. Set \(f(a)=\{a\}\). Since \(\{a\}\subseteq A\), the image belongs to \(\mathcal{P}(A)\). If \(f(a)=f(b)\), the two singleton sets are equal so \(a=b\); therefore the function is injective.
4. Initialize the minimum variable to the first element, then scan the remaining elements and update whenever a smaller value is encountered. Invariant: after scanning up to position \(i-1\), the minimum variable is a scanned element and is no greater than any element in the scanned segment.
5. The first statement demands one integer greater than every integer, so it is false. The second statement allows \(k\) to depend on \(n\), choosing \(k=n+1\), so it is true.

## Conclusion

A constructive existence proof relies on providing a concrete witness or a procedure that produces a witness. A complete proof must confirm that the witness belongs to the right domain and satisfies all conditions of the statement. When the witness depends on parameters or is produced by an algorithm, one must prove the construction rule holds for all valid inputs and terminates when required. This method connects mathematical reasoning with data structure design, algorithms, and correctness proofs in computer science.
