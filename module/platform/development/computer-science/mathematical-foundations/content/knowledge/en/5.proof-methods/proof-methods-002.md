# Direct proofs from definitions and hypotheses

In mathematics, a conclusion does not become true just because many examples give matching results. To establish a property, we need to show why the conclusion must hold in every case within the stated scope. A **direct proof** accomplishes this by starting from the hypotheses, expanding the relevant definitions, and using valid inference rules to reach the conclusion.

This is the foundational method when learning proofs in mathematical foundations for computer science. It trains how to read conditions accurately, determine the domain of variables, choose appropriate definitions, and present each step of reasoning. These skills are used when proving properties of integers, sets, relations, and functions, and when establishing program correctness.

## 1. What is a direct proof?

### 1.1. Structure of a statement to be proved

A proof requirement often has the form:

\[
P\rightarrow Q,
\]

where \(P\) is the hypothesis and \(Q\) is the conclusion. A direct proof has the structure:

1. Assume \(P\) is true.
2. From \(P\), definitions, and accepted results, deduce intermediate propositions.
3. Show that the intermediate propositions lead to \(Q\).
4. Conclude \(P\rightarrow Q\).

For example, the statement "if \(n\) is an even number then \(n^2\) is an even number" has:

- Hypothesis \(P\): \(n\) is an even integer.
- Conclusion \(Q\): \(n^2\) is an even number.

We start from the definition of an even number, substitute that representation into \(n^2\), and transform it to obtain the form of an even number.

### 1.2. Proving a quantified statement

If we need to prove:

\[
\forall x\in D,\;P(x),
\]

we choose an arbitrary element \(a\) in \(D\), then prove \(P(a)\). Because \(a\) has no special property other than belonging to \(D\), the conclusion holds for every element of the domain.

If the statement is:

\[
\forall x\in D,\; A(x)\rightarrow B(x),
\]

we choose \(a\in D\), assume \(A(a)\) is true, and prove \(B(a)\).

The important point is to preserve the scope of the hypothesis. One must not arbitrarily add conditions to \(a\), such as choosing \(a\) to be positive when the problem only gives that \(a\) is an integer.

### 1.3. Existence proof

For the statement:

\[
\exists x\in D,\;P(x),
\]

we can prove it directly by providing a witness \(a\in D\) and verifying that \(P(a)\) is true. This is a concrete construction of an object satisfying the requirement.

For example, to prove that there exists an even integer greater than 20, choose \(a=22\). We have \(22\in\mathbb{Z}\), 22 is even, and \(22>20\). Therefore, 22 is a witness.

### 1.4. Distinguishing proof from checking examples

Checking several cases can help find patterns or discover counterexamples, but is usually not enough to prove a general statement.

For example, checking \(n=2,4,6\) shows that the squares of these numbers are all even. Those trials do not prove that the square of every even integer is even. A proof must use an arbitrary even integer \(n\) and reason from the definition.

For a small finite domain, listing all elements can be a complete proof if it is confirmed that no other cases remain in the domain. For an infinite domain, checking finitely many examples cannot replace general reasoning.

## 2. Starting from definitions

Definitions are the bridge between verbal phrasing and a mathematical form that can be manipulated. When a problem uses a defined term, rewrite that term into a concrete expression before reasoning.

### 2.1. Some common definitions

| Concept | Definition |
|---|---|
| \(n\) is even | There exists \(k\in\mathbb{Z}\) such that \(n=2k\) |
| \(n\) is odd | There exists \(k\in\mathbb{Z}\) such that \(n=2k+1\) |
| \(a\mid b\) (\(a\) divides \(b\), with \(a\ne0\)) | There exists \(k\in\mathbb{Z}\) such that \(b=ak\) |
| \(A\) is a subset of \(B\) | Every element of \(A\) belongs to \(B\) |
| Function \(f\) is injective | For all \(x,y\) in the domain, \(f(x)=f(y)\) implies \(x=y\) |
| Relation \(R\) is reflexive on \(A\) | For all \(a\in A\), \(aRa\) |

Definitions must be used on the right domain. For instance, the even-number representation \(n=2k\) assumes \(n\) and \(k\) are integers. One cannot apply this definition verbatim to an arbitrary real number.

### 2.2. Splitting hypotheses into usable information

Suppose the problem gives \(a\) is even and \(b\) is odd, with \(a,b\in\mathbb{Z}\). From the definitions, we can write:

\[
\exists m\in\mathbb{Z}: a=2m,
\qquad
\exists n\in\mathbb{Z}: b=2n+1.
\]

These are concrete pieces of information that can be substituted into the expression to be analyzed. Naming \(m,n\) separately avoids confusion between the two witnesses.

When there are multiple hypotheses, it is good practice to write each hypothesis in a suitable form before starting transformations. This helps control exactly what is permitted to be used.

## 3. Direct proof examples about integers

### 3.1. The sum of two even integers is even

**Proposition:** For all \(a,b\in\mathbb{Z}\), if \(a\) and \(b\) are both even, then \(a+b\) is even.

**Proof.** Assume \(a,b\) are two even integers. By the definition of an even number, there exist \(m,n\in\mathbb{Z}\) such that:

\[
a=2m,\qquad b=2n.
\]

Then:

\[
a+b=2m+2n=2(m+n).
\]

Since \(m,n\) are integers, \(m+n\in\mathbb{Z}\). Therefore \(a+b\) has the form \(2k\) with \(k\) an integer, so \(a+b\) is even. \(\square\)

The key point of the proof is bringing the sum to the exact form in the definition of an even number. We do not need to list specific even numbers.

### 3.2. The sum of an even integer and an odd integer is odd

**Proposition:** If \(a\) is even and \(b\) is odd, with \(a,b\in\mathbb{Z}\), then \(a+b\) is odd.

**Proof.** Since \(a\) is even and \(b\) is odd, there exist \(m,n\in\mathbb{Z}\) such that:

\[
a=2m,\qquad b=2n+1.
\]

It follows that:

\[
a+b=2m+(2n+1)=2(m+n)+1.
\]

Since \(m+n\) is an integer, the sum \(a+b\) has the form \(2k+1\), so it is odd by definition. \(\square\)

### 3.3. The product of two odd integers is odd

**Proposition:** If \(a,b\in\mathbb{Z}\) are both odd, then \(ab\) is odd.

**Proof.** Since \(a,b\) are odd, there exist \(m,n\in\mathbb{Z}\) such that:

\[
a=2m+1,\qquad b=2n+1.
\]

Multiplying the two expressions:

\[
\begin{aligned}
ab
&=(2m+1)(2n+1)\\
&=4mn+2m+2n+1\\
&=2(2mn+m+n)+1.
\end{aligned}
\]

Since \(2mn+m+n\) is an integer, \(ab\) has the form \(2k+1\). Hence \(ab\) is odd. \(\square\)

### 3.4. The product of two consecutive integers is even

**Proposition:** For all \(n\in\mathbb{Z}\), the product \(n(n+1)\) is even.

**Proof.** Consider two cases according to the parity of \(n\).

- If \(n\) is even, then \(n=2k\) with \(k\in\mathbb{Z}\). Then \(n(n+1)=2k(n+1)\), so the product is even.
- If \(n\) is odd, then \(n=2k+1\) with \(k\in\mathbb{Z}\). Then \(n+1=2(k+1)\), so \(n(n+1)=2n(k+1)\), which is also even.

Every integer is even or odd, so the two cases above cover the entire domain \(\mathbb{Z}\). Therefore \(n(n+1)\) is always even. \(\square\)

This is still a direct proof: we split into cases by definition, then in each case transform the hypotheses to reach the conclusion.

### 3.5. Transitivity of the divisibility relation

**Proposition:** If \(a\mid b\) and \(b\mid c\), with \(a,b,c\in\mathbb{Z}\), then \(a\mid c\). By convention for divisibility, divisors are nonzero.

**Proof.** By the definition of divisibility, from \(a\mid b\) it follows that there exists \(k\in\mathbb{Z}\) such that:

\[
b=ak.
\]

From \(b\mid c\), there exists \(\ell\in\mathbb{Z}\) such that:

\[
c=b\ell.
\]

Substituting the expression for \(b\):

\[
c=(ak)\ell=a(k\ell).
\]

Since \(k,\ell\in\mathbb{Z}\), we have \(k\ell\in\mathbb{Z}\). By the definition of divisibility, \(a\mid c\). \(\square\)

This example shows how to use two independent hypotheses: expand each definition, then combine the expressions to produce the exact form needed to prove.

## 4. Direct proofs about sets and relations

### 4.1. Proving a set is a subset

By definition:

\[
A\subseteq B
\quad\Longleftrightarrow\quad
\forall x\;(x\in A\rightarrow x\in B).
\]

To prove \(A\subseteq B\), we take an arbitrary element \(x\in A\) and then prove \(x\in B\).

For example, prove:

\[
A\cap B\subseteq A.
\]

**Proof.** Take an arbitrary \(x\) in \(A\cap B\). By the definition of the intersection of two sets, \(x\in A\) and \(x\in B\). In particular, \(x\in A\). Since \(x\) was chosen arbitrarily, it follows that \(A\cap B\subseteq A\). \(\square\)

### 4.2. Proving transitivity of a relation

A relation \(R\) on a set \(A\) is transitive if:

\[
\forall x,y,z\in A,\;
(xRy\land yRz)\rightarrow xRz.
\]

For example, the relation \(\leq\) on the integers is transitive.

**Proof.** Take arbitrary \(x,y,z\in\mathbb{Z}\) and assume \(x\leq y\), \(y\leq z\). By the definition of order:

\[
y-x\geq0,\qquad z-y\geq0.
\]

Adding the two inequalities:

\[
z-x=(y-x)+(z-y)\geq0.
\]

Therefore \(x\leq z\). Since \(x,y,z\) were chosen arbitrarily, the relation \(\leq\) is transitive on \(\mathbb{Z}\). \(\square\)

When a property has already been proved or is a foundational result permitted to be used, it can be cited. There is no need to reprove every basic theorem in each exercise, but one must avoid using the very conclusion being proved as a hypothesis.

### 4.3. Proving two sets are equal

Two sets are equal if and only if they have the same elements:

\[
A=B
\quad\Longleftrightarrow\quad
\forall x\;(x\in A\leftrightarrow x\in B).
\]

A common way to prove this is to prove two inclusions:

1. Prove \(A\subseteq B\).
2. Prove \(B\subseteq A\).

Example:

\[
A\cap B=B\cap A.
\]

For every element \(x\):

\[
\begin{aligned}
x\in A\cap B
&\leftrightarrow (x\in A\land x\in B)\\
&\leftrightarrow (x\in B\land x\in A)\\
&\leftrightarrow x\in B\cap A.
\end{aligned}
\]

Because the two sets have the same elements, they are equal. \(\square\)

## 5. Direct proofs about functions

### 5.1. Proving a function is injective

A function \(f:A\rightarrow B\) is called injective if:

\[
\forall x,y\in A,\;f(x)=f(y)\rightarrow x=y.
\]

To prove injectivity, we start by assuming \(f(x)=f(y)\) for arbitrary \(x,y\) in the domain, then manipulate to deduce \(x=y\).

For example, consider the function \(f:\mathbb{Z}\rightarrow\mathbb{Z}\) defined by:

\[
f(x)=3x+2.
\]

**Proof that \(f\) is injective.** Take arbitrary \(x,y\in\mathbb{Z}\) and assume \(f(x)=f(y)\). Then:

\[
3x+2=3y+2.
\]

Subtracting 2 from both sides, then dividing both sides by 3, we obtain \(x=y\). Since this holds for all \(x,y\in\mathbb{Z}\), the function \(f\) is injective. \(\square\)

The domain is part of the definition. An expression may be injective on one domain but not injective on another domain. For example, \(f(x)=x^2\) is not injective on \(\mathbb{Z}\), because \(f(1)=f(-1)\) while \(1\ne-1\).

### 5.2. Proving a function preserves a property

Suppose \(f:\mathbb{Z}\rightarrow\mathbb{Z}\) is defined by \(f(n)=2n\). We prove that every output value is even.

Take an arbitrary \(n\in\mathbb{Z}\). By definition:

\[
f(n)=2n.
\]

Since \(n\) is an integer, the expression \(2n\) has the form \(2k\) with \(k=n\in\mathbb{Z}\). Therefore \(f(n)\) is even. The conclusion holds for every input of the function.

## 6. Organizing a clear proof

A proof that is easy to check usually has four parts:

1. **Statement of goal:** state accurately what needs to be proved, including variable domains and conditions.
2. **Hypotheses:** record what is permitted to be used.
3. **Argument:** expand definitions, perform manipulations, and explain the necessary steps.
4. **Conclusion:** relate the obtained result back to the original statement.

You can use the following template for an implication statement:

    Proof: For all x in D, if P(x) then Q(x).

    Take an arbitrary x in D.
    Assume P(x) is true.
    By the definition of ..., we have ...
    From the hypotheses and the manipulation ..., it follows that Q(x).
    Since x is arbitrary, conclude that the statement holds for all x in D.

Not every problem needs full sentences matching the template, but the reader must be able to identify what is assumed, what is an inference step, and what is the conclusion.

### 6.1. Choosing the right definition to start with

Certain keywords in a problem often suggest the definition to use:

| Phrase in the problem | Expansion direction |
|---|---|
| Even number | Write \(n=2k\), \(k\in\mathbb{Z}\) |
| Odd number | Write \(n=2k+1\), \(k\in\mathbb{Z}\) |
| Divisible | Write one number as the product of the other and an integer |
| Belongs to the intersection of two sets | Write that it belongs to both sets simultaneously |
| Subset | Take an arbitrary element of the first set |
| Injective | Assume two images are equal and prove the two inputs are equal |
| Reflexive | Take an arbitrary element and prove it is related to itself |

If the definition contains an existential quantifier, introduce a witness and state the witness's domain. If the definition contains a universal quantifier, take an arbitrary object and preserve arbitrariness throughout the argument.

### 6.2. When case splitting is needed

Case splitting is appropriate when the domain is covered by a fixed number of cases and each case can be handled separately. For instance, any integer is either even or odd.

For the argument to be complete, one must show:

- The cases cover all possibilities in the domain.
- In each case, the conclusion holds.

Do not omit cases or assume two cases are mutually exclusive if that is not true.

### 6.3. Using known results

In a proof, definitions, axioms, and previously proved theorems can be used. When citing a result, ensure:

- The result has actually been established or is permitted to be used.
- The hypotheses of the result are satisfied in the current problem.
- The cited conclusion applies to the domain under consideration.

If a theorem only holds for positive integers, it cannot be applied to all integers without checking the condition.

## 7. Applications in computer science

### 7.1. Proving a data-processing function satisfies a specification

Suppose the requirement for a function is: given a nonempty list of integers, return a minimum element of the list.

To prove that the result \(m\) is a minimum element, two properties must be established:

\[
m\in A
\]

and

\[
\forall x\in A,\;m\leq x.
\]

The first property ensures the result is actually an element in the list. The second property ensures no element is smaller than it. Proving only one of the two properties is not sufficient.

When designing an algorithm to scan a nonempty list, we can initialize the minimum value to the first element. The loop invariant then states that after processing the first \(i\) elements (with \(i\geq1\)), the variable stores the minimum value in the processed segment. The invariant is proved by induction on the number of iterations; in the update step, comparing the new element with the current minimum maintains the property.

### 7.2. Proving preconditions and postconditions

A program or function can be described by:

- **Precondition:** what must be true before execution.
- **Postcondition:** what must be true after execution if the program terminates as assumed.

To prove partial correctness, we assume the precondition is true, then use the statements and their semantic rules to deduce the postcondition.

For example, a function that increments an integer:

    def increment(x):
        return x + 1

If the precondition is \(x\in\mathbb{Z}\), the postcondition to be proved is that the result \(r\) belongs to \(\mathbb{Z}\) and \(r>x\). By the function definition, \(r=x+1\). Since \(x\) is an integer, \(x+1\) is an integer; also \(x+1>x\). Thus the postcondition is satisfied.

This is a direct proof: take the precondition, expand the program behavior, and deduce the postcondition.

### 7.3. Proving loop invariants

A loop invariant is a proposition that must be maintained across iterations. An invariant proof usually has three steps:

1. **Initialization:** prove the invariant holds before the first iteration.
2. **Maintenance:** assume the invariant holds at the start of an iteration and prove it still holds after the loop body.
3. **Termination:** combine the invariant with the stopping condition to deduce the postcondition.

The first two steps are direct proofs from the current state and the update rules. The termination step connects the maintained information to the result to be proved.

### 7.4. Testing and proof

Testing runs the program on concrete inputs. It can detect bugs and provide evidence that some cases work properly. A mathematical proof reasons over the entire stated input domain and the assumptions of the model.

Therefore, testing and proof play complementary roles:

- Testing helps discover concrete counterexamples, implementation bugs, and deviations from the specification.
- Proof establishes general properties provided the hypotheses and arguments are valid.

A passing test suite does not automatically prove that the program is correct for all inputs.

## 8. Common mistakes in direct proofs

- **Using what must be proved as a hypothesis:** this is circular reasoning. Every step must rely on the initial hypotheses or a previously proved result.
- **Only giving examples:** a few true cases do not prove a general statement over an infinite domain.
- **Ignoring the domain of variables:** definitions of even numbers, ordering, or injectivity must be applied on the correct domain.
- **Failing to declare a witness:** from an existential definition, one must explicitly state which integer or object is chosen.
- **Choosing an element with a special property:** when proving universally, the element must be arbitrary in the domain.
- **Skipping reasoning steps:** the reader needs to see why the next expression follows from the previous one.
- **Incomplete case splitting:** the cases must cover the entire domain under consideration.
- **Using a theorem with wrong conditions:** always check the hypotheses of the cited result.
- **Proving an incomplete specification:** for instance, proving a result is minimum while forgetting to prove it belongs to the input set.

A helpful self-check is to reread the proof from start to finish and ask at each step: "Which hypothesis, definition, or result does this information come from?". If it cannot be answered, that step needs to be explained or replaced.

## 9. Self-check

1. In a direct proof of \(P\rightarrow Q\), where do we start and what must we reach?
2. By definition, what form does an even integer have?
3. Why can we conclude from \(a=2m\), \(b=2n+1\) that \(a+b\) is odd?
4. To prove \(A\cap B\subseteq A\), from which set must we choose an element?
5. To prove a function \(f\) is injective, from which hypothesis must we start?
6. Why does testing one thousand inputs not automatically prove a function is correct for all inputs?
7. What are the three main steps for proving a loop invariant?

**Suggested answers:**

1. Assume the hypothesis \(P\) is true, then use definitions and inference rules to deduce \(Q\).
2. \(n=2k\) with \(k\in\mathbb{Z}\).
3. The sum equals \(2m+2n+1=2(m+n)+1\), which has the definitional form of an odd number.
4. Take an arbitrary \(x\) in \(A\cap B\), then use the definition of intersection to deduce \(x\in A\).
5. Assume \(f(x)=f(y)\) for arbitrary \(x,y\) in the domain, then deduce \(x=y\).
6. Because there may still be untested inputs; a general proof must cover the entire domain according to the hypotheses.
7. Initialization, maintenance, and termination.

## 10. Connection to upcoming topics

Direct proof is the foundation for learning other proof methods, because every method requires identifying hypotheses, the domain under consideration, and the conclusion. Expanding definitions turns concepts like even numbers, divisibility, subsets, or injectivity into concrete conditions that can be reasoned about.

In computer science, the same style of reasoning is used to prove function specifications, data structure properties, loop invariants, and postconditions. When encountering a proof requirement, start by writing out the domain and hypotheses clearly, selecting the relevant definitions, and creating a checkable chain of reasoning to the conclusion.
