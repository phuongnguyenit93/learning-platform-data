# Images and preimages of subsets

A function does not merely map individual elements of the domain to a value in the codomain. We can also ask: which group of outputs does a group of inputs map to, and which inputs map into a given group of outputs? These two questions lead to two important concepts: the **image of a subset** and the **preimage of a subset**.

Given a function \(f:A\rightarrow B\). If \(S\subseteq A\), the image of S is the set of output values that the function produces from the elements in S. If \(T\subseteq B\), the preimage of T is the set of elements in A whose image belongs to T. The image goes from a set of inputs to a set of outputs; the preimage goes from a set of outputs back to the set of inputs satisfying the condition.

These two operations appear in algebra, analysis, set theory, and computer science. They help describe the result of a transformation, filter inputs by an output condition, analyze data, and reason about functions without needing to find an inverse function.

This lesson belongs to the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, providing foundations on functions and mathematical structures so learners can model data, specify transformations, and reason about correctness.

## Learning objectives

After this lesson, learners can:

- Distinguish the domain, codomain, and image of a function.
- Compute the image \(f(S)\) of a subset \(S\subseteq A\).
- Compute the preimage \(f^{-1}(T)\) of a subset \(T\subseteq B\).
- Explain why the preimage of a set does not require the function to have an inverse function.
- Distinguish the image of a subset from the preimage of a subset and from the image/preimage of an element.
- Use properties of images and preimages with respect to union, intersection, difference, and complement.
- Relate images and preimages to injectivity, surjectivity, function composition, and data queries.
- Solve image and preimage problems using finite examples and real-valued functions.

## 1. Review of functions and three related sets

A function:

\[
f:A\rightarrow B
\]

assigns to each element \(x\in A\) exactly one element \(f(x)\in B\).

Three concepts to distinguish:

- **Domain** A: the set of inputs allowed to be passed into the function.
- **Codomain** B: the set declared as where the output values belong.
- **Image** \(f(A)\) (image/range): the set of values that actually occur when applying the function to all elements of A.

We always have:

\[
f(A)\subseteq B
\]

The image may equal the codomain or be only a proper subset of the codomain. A function is called **surjective** if \(f(A)=B\).

For example, consider:

\[
f:\mathbb R\rightarrow\mathbb R,\qquad f(x)=x^2
\]

Every value of the function is non-negative, so:

\[
f(\mathbb R)=[0,\infty)\subsetneq\mathbb R
\]

This function is not surjective when the codomain is \(\mathbb R\). If we change the codomain to \([0,\infty)\), the same rule \(f(x)=x^2\) becomes surjective:

\[
f:\mathbb R\rightarrow[0,\infty)
\]

The value computation rule does not change, but specifying the codomain changes surjectivity. Therefore, when computing images or preimages, one must clearly state from which set to which set the function is being considered.

## 2. Image of a subset

Given a function \(f:A\rightarrow B\) and a subset \(S\subseteq A\), the **image of S under f** is the set consisting of all values f(x) as x ranges over S:

\[
f(S)=\{f(x)\mid x\in S\}
\]

Equivalently, it can be written:

\[
f(S)=\{y\in B\mid \exists x\in S,\ f(x)=y\}
\]

To determine whether an element y belongs to \(f(S)\), we check whether there exists at least one x in S such that \(f(x)=y\).

### 2.1. Example with a function on finite sets

Let:

\[
A=\{1,2,3,4\},\qquad B=\{a,b,c\}
\]

and let the function f be defined by:

| Input x | f(x) |
|---:|---|
| 1 | a |
| 2 | b |
| 3 | b |
| 4 | c |

If:

\[
S=\{2,4\}
\]

then:

\[
f(S)=\{f(2),f(4)\}=\{b,c\}
\]

If:

\[
S'=\{1,2,3\}
\]

then:

\[
f(S')=\{a,b\}
\]

Note that element b appears only once in the image set even though two inputs 2 and 3 both map to b. A set does not record multiplicities.

### 2.2. Image of the empty set and image of the entire domain

The image of the empty set is the empty set:

\[
f(\varnothing)=\varnothing
\]

Because there are no input elements in the empty set to produce output values.

The image of the entire domain is precisely the image of the function:

\[
f(A)=\{f(x)\mid x\in A\}
\]

This is the set of actual values that the function achieves, and it always lies within the codomain B.

### 2.3. Example with a real-valued function

Consider:

\[
f:\mathbb R\rightarrow\mathbb R,\qquad f(x)=x^2
\]

With \(S=[-2,1]\), the smallest square value is 0 (at x = 0) and the largest is 4 (at x = -2). Since the function is continuous on the closed interval and attains every intermediate value, we have:

\[
f([-2,1])=[0,4]
\]

With \(S=[1,3]\), the function is increasing on this interval, so:

\[
f([1,3])=[1,9]
\]

With \(S=\{-2,1,3\}\), the image is a finite set:

\[
f(S)=\{4,1,9\}
\]

When computing the image, apply the function to every element of the input set and eliminate duplicate values. For infinite sets, one must use properties of the function and the structure of the domain rather than merely substituting a few sample values.

## 3. Preimage of a subset

Given a function \(f:A\rightarrow B\) and a subset \(T\subseteq B\), the **preimage of T under f** (or inverse image) is the set of all inputs in A whose output value belongs to T:

\[
f^{-1}(T)=\{x\in A\mid f(x)\in T\}
\]

We can also write:

\[
f^{-1}(T)=\{x\in A\mid \exists y\in T,\ f(x)=y\}
\]

To check whether x belongs to \(f^{-1}(T)\), we compute f(x) and check whether the result belongs to T.

### 3.1. Example with a function on finite sets

Continuing with the function:

| Input x | f(x) |
|---:|---|
| 1 | a |
| 2 | b |
| 3 | b |
| 4 | c |

With \(T=\{b\}\), we find the inputs mapped to b:

\[
f^{-1}(\{b\})=\{2,3\}
\]

With \(T'=\{a,c\}\):

\[
f^{-1}(T')=\{1,4\}
\]

With \(T''=\{a,b,c\}=B\):

\[
f^{-1}(B)=A=\{1,2,3,4\}
\]

The preimage of a value can contain multiple elements. In the example above, b has two inputs, 2 and 3. The preimage can also be empty if no input maps into the chosen output set.

### 3.2. Preimage of a single element

The preimage of an element y is understood as the preimage of the singleton set \(\{y\}\):

\[
f^{-1}(\{y\})=\{x\in A\mid f(x)=y\}
\]

This set is sometimes called the **fiber** of f at y. It can be:

- Empty if no input maps to y.
- Containing exactly one element if only one input maps to y.
- Containing multiple elements if multiple inputs produce the same output.

For example, with \(f(x)=x^2\) on \(\mathbb R\):

\[
f^{-1}(\{4\})=\{-2,2\}
\]

but:

\[
f^{-1}(\{-4\})=\varnothing
\]

because the square of a real number cannot equal -4.

### 3.3. Example with the squaring function

Consider \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=x^2\). For the output set:

\[
T=[1,4]
\]

we need to find all x satisfying:

\[
1\leq x^2\leq4
\]

This is equivalent to:

\[
-2\leq x\leq-1
\quad\text{or}\quad
1\leq x\leq2
\]

Therefore:

\[
f^{-1}([1,4])=[-2,-1]\cup[1,2]
\]

With \(T=(-\infty,4]\):

\[
x^2\leq4\Longleftrightarrow -2\leq x\leq2
\]

so:

\[
f^{-1}((-\infty,4])=[-2,2]
\]

A preimage is computed by solving the condition \(f(x)\in T\), not by finding an inverse function expression.

## 4. A preimage is not always an inverse function

The notation \(f^{-1}(T)\) may lead learners to think that f must have an inverse function. In fact, **the preimage of a subset is defined for every function** \(f:A\rightarrow B\), even when the function is not injective or not surjective.

One must distinguish:

| Concept | Input | Result |
|---|---|---|
| Image of set S | \(S\subseteq A\) | Set \(f(S)\subseteq B\) |
| Preimage of set T | \(T\subseteq B\) | Set \(f^{-1}(T)\subseteq A\) |
| Inverse function | One element \(y\in B\) | One element \(x\in A\), if f has an inverse |

The inverse function \(f^{-1}:B\rightarrow A\) exists as a two-sided function when f is bijective (both injective and surjective). Then each y in B has exactly one x in A such that \(f(x)=y\).

If f is not injective, a y may have multiple inputs. If f is not surjective, some y in B have no inputs at all. In those two situations, one cannot define a two-sided inverse function on all of B in the usual way, yet the preimage \(f^{-1}(T)\) still always makes sense as a subset of A.

For example, with \(f(x)=x^2\) from \(\mathbb R\) to \(\mathbb R\), there is no two-sided inverse function because f is neither injective nor surjective. Nevertheless, \(f^{-1}([1,4])\) is still well-defined and equals \([-2,-1]\cup[1,2]\).

## 5. Properties of images

The image of a subset has several useful properties when working with set operations.

### 5.1. Monotonicity

If \(S\subseteq T\subseteq A\), then:

\[
f(S)\subseteq f(T)
\]

**Explanation.** Every element in f(S) is f(x) for some x in S. Since S is contained in T, x also belongs to T, hence f(x) belongs to f(T).

This property states that enlarging the input set cannot shrink the image set.

### 5.2. Image of a union

For two subsets S and T of A:

\[
f(S\cup T)=f(S)\cup f(T)
\]

This equality also holds for the union of an arbitrary family of subsets:

\[
f\left(\bigcup_{i\in I}S_i\right)
=\bigcup_{i\in I}f(S_i)
\]

An input belongs to the union if it belongs to at least one component set. Its output value therefore belongs to the image of at least one component set.

### 5.3. Image of an intersection

We always have:

\[
f(S\cap T)\subseteq f(S)\cap f(T)
\]

But in general the inclusion sign cannot be replaced with an equality sign.

For example, consider \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=x^2\), and:

\[
S=\{-1\},\qquad T=\{1\}
\]

We have \(S\cap T=\varnothing\), so:

\[
f(S\cap T)=\varnothing
\]

Meanwhile:

\[
f(S)=\{1\},\qquad f(T)=\{1\}
\]

so:

\[
f(S)\cap f(T)=\{1\}
\]

The two images share the element 1 because two different inputs produce the same output. This is why images do not necessarily preserve intersections.

If f is injective, then:

\[
f(S\cap T)=f(S)\cap f(T)
\]

for all \(S,T\subseteq A\). Injectivity prevents two disjoint input sets from producing a common output value.

### 5.4. Image of a difference and complement

Images do not in general preserve differences or complements. For two sets S, T:

\[
f(S)\setminus f(T)\subseteq f(S\setminus T)
\]

But the reverse inclusion may fail. An element x belonging to S but not to T may have the same image as an element of T. Then f(x) belongs to f(T), and is thus excluded from \(f(S)\setminus f(T)\).

Similarly, in general:

\[
f(A\setminus S)\ne B\setminus f(S)
\]

In particular, if f is not surjective, there are elements in B not belonging to f(A), so they cannot appear in the image of any subset of A.

## 6. Properties of preimages

Unlike images, preimages preserve basic set operations exactly. This is one of the reasons preimages are very convenient in reasoning and querying.

### 6.1. Preimage of the empty set and the codomain

We have:

\[
f^{-1}(\varnothing)=\varnothing
\]

because no output belongs to the empty set, and:

\[
f^{-1}(B)=A
\]

because every input maps to an element in B by the definition of a function \(f:A\rightarrow B\).

### 6.2. Monotonicity

If \(U\subseteq V\subseteq B\), then:

\[
f^{-1}(U)\subseteq f^{-1}(V)
\]

If f(x) belongs to U and U is contained in V, then f(x) also belongs to V. Therefore x belongs to the preimage of V.

### 6.3. Preimage of a union and intersection

For two subsets U and V of B:

\[
f^{-1}(U\cup V)=f^{-1}(U)\cup f^{-1}(V)
\]

and:

\[
f^{-1}(U\cap V)=f^{-1}(U)\cap f^{-1}(V)
\]

These equalities hold because:

\[
f(x)\in U\cup V
\]

if and only if f(x) belongs to U or V; at the same time:

\[
f(x)\in U\cap V
\]

if and only if f(x) belongs to both U and V.

The properties extend to an arbitrary family of subsets:

\[
f^{-1}\left(\bigcup_{i\in I}U_i\right)
=\bigcup_{i\in I}f^{-1}(U_i)
\]

\[
f^{-1}\left(\bigcap_{i\in I}U_i\right)
=\bigcap_{i\in I}f^{-1}(U_i)
\]

For the intersection of an empty family, we use the convention that the intersection of the empty family in B is B; the corresponding formula gives \(f^{-1}(B)=A\).

### 6.4. Preimage of a complement

Complements must be understood relative to the underlying universe set. If \(U\subseteq B\), the complement of U in B is \(B\setminus U\). Then:

\[
f^{-1}(B\setminus U)=A\setminus f^{-1}(U)
\]

**Explanation.** An input x belongs to the left-hand side when f(x) does not belong to U. This is equivalent to x not belonging to the preimage of U.

Preimages also preserve differences:

\[
f^{-1}(U\setminus V)
=f^{-1}(U)\setminus f^{-1}(V)
\]

These identities are versions of De Morgan's laws when translating conditions on outputs back to conditions on inputs.

### 6.5. Summary table

| Set operation | Direct image | Preimage |
|---|---|---|
| Empty set | \(f(\varnothing)=\varnothing\) | \(f^{-1}(\varnothing)=\varnothing\) |
| Whole set | \(f(A)\subseteq B\) | \(f^{-1}(B)=A\) |
| Union | Preserved: \(f(S\cup T)=f(S)\cup f(T)\) | Preserves union |
| Intersection | Only \(f(S\cap T)\subseteq f(S)\cap f(T)\) | Preserves intersection |
| Complement | Not preserved in general | Preserves relative complement |
| Difference | Not preserved in general | Preserves difference |
| Inclusion | Preserves inclusion direction | Preserves inclusion direction |

## 7. Relationship between images, preimages, and injectivity/surjectivity

Images and preimages allow expressing injectivity and surjectivity in the language of sets.

### 7.1. Injectivity and preimage of an element

Function f is injective if:

\[
f(x_1)=f(x_2)\rightarrow x_1=x_2
\]

This is equivalent to the preimage of each element y in B having at most one element:

\[
|f^{-1}(\{y\})|\leq1
\]

If the preimage of some y contains two different inputs, the function is not injective.

### 7.2. Surjectivity and nonempty preimages

Function f is surjective if every element of B is the image of at least one element in A. This is equivalent to:

\[
\forall y\in B,\quad f^{-1}(\{y\})\ne\varnothing
\]

Or:

\[
f(A)=B
\]

### 7.3. Bijectivity

Function f is bijective when each element y in B has exactly one input:

\[
\forall y\in B,\quad |f^{-1}(\{y\})|=1
\]

Then f has an inverse function \(f^{-1}:B\rightarrow A\). In the bijective case, the inverse function on elements and the preimage operation on subsets are related by:

\[
f^{-1}(T)=\{f^{-1}(y)\mid y\in T\}
\]

Here the right-hand side uses the actual inverse function. If f is not bijective, only the left-hand side is always defined; one cannot write the right-hand side using an ordinary inverse function.

## 8. Images and preimages under composite functions

Given two functions:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C
\]

The composite function \(g\circ f:A\rightarrow C\) is defined by:

\[
(g\circ f)(x)=g(f(x))
\]

For a subset \(S\subseteq A\), the image under the composite function is:

\[
(g\circ f)(S)=g(f(S))
\]

We apply f first to take S into B, then apply g to take the result into C.

For a subset \(U\subseteq C\), the preimage under the composite function satisfies:

\[
(g\circ f)^{-1}(U)=f^{-1}(g^{-1}(U))
\]

The order is read from inside out: first find the elements of B mapped by g into U; then find the elements of A mapped by f into the set just found.

For example, if f converts Celsius temperature to an intermediate value and g converts that value to Fahrenheit, the preimage of a Fahrenheit interval is found by successively pulling the condition back through g and then through f. This reasoning also applies to chains of data transformations.

## 9. Applications in computer science

Images and preimages give us a way to describe a transformation over an entire group of inputs and a way to filter inputs by an output condition.

### 9.1. Filtering data by output condition

Suppose a function computes the final score from each record:

\[
score:Students\rightarrow\mathbb R
\]

Let \(T=[8,\infty)\) be the set of scores from 8 upward. Then:

\[
score^{-1}(T)
=\{s\in Students\mid score(s)\geq8\}
\]

The preimage of T is precisely the set of students scoring at least 8. We do not need the function score to have an inverse; we only need to check the output condition of each record.

If S is the group of students in a class, the image \(score(S)\) is the set of score levels that actually appear in the class. Two students can produce the same score, so the number of elements in the image may be smaller than the number of students.

### 9.2. Database queries

A filter query can often be modeled by a preimage. Suppose the function \(department:Employees\rightarrow Departments\) assigns each employee to a department. For a set of departments U:

\[
department^{-1}(U)
=\{e\in Employees\mid department(e)\in U\}
\]

This is the set of employees belonging to one of the departments in U.

If U is the union of two department sets U1 and U2, the preimage property gives:

\[
department^{-1}(U_1\cup U_2)
=department^{-1}(U_1)\cup department^{-1}(U_2)
\]

Because of this, a filter condition combined with OR can be decomposed into the union of result sets. A condition combined with AND corresponds to the intersection of preimages.

### 9.3. Program state analysis

Suppose the state transition function is:

\[
step:States\rightarrow States
\]

For a set of safe states Safe, the preimage:

\[
step^{-1}(Safe)
\]

is the set of states that after one transition step will reach a safe state. This set can be used when analyzing the precondition of a transition step.

If we need to find states that can reach a group of target states in multiple steps, we can iterate the preimage operation and combine the result sets. In nondeterministic systems, a more general state transition relation may be more suitable than a single-valued function; in that case, one must clearly define whether we are considering states with at least one safe transition or where every transition is safe.

### 9.4. Graphics and geometric transformations

A geometric transformation can be modeled by a function:

\[
T:\mathbb R^2\rightarrow\mathbb R^2
\]

For a region S in the plane, the image T(S) is the region obtained after the transformation. The preimage \(T^{-1}(U)\) of region U is all initial points transformed into U.

For example, if T translates every point 3 units to the right, the preimage of a region with x-coordinate from 5 to 8 is the original region with x-coordinate from 2 to 5. In computer graphics, preimages help determine the source point or region corresponding to a target region.

### 9.5. Checking properties after transformation

Suppose an encode function maps messages to codes:

\[
encode:Messages\rightarrow Codes
\]

If ValidCodes is the set of accepted codes, then:

\[
encode^{-1}(ValidCodes)
\]

is the set of messages that produce a valid code. The image of a group of messages S:

\[
encode(S)
\]

is the set of codes that can be generated from that group.

The two concepts help separate questions about inputs from questions about outputs. They are useful in specification, testing, and analyzing data transformation steps.

## 10. Procedure for computing images and preimages

When solving a problem, follow this sequence:

1. **State the function clearly.** Identify \(f:A\rightarrow B\), not just the formula f(x).
2. **Identify the set under consideration.** An image takes a subset of A; a preimage takes a subset of B.
3. **If computing an image:** take every x in S, compute f(x), collect the results into a set, and remove duplicates.
4. **If computing a preimage:** write the condition \(f(x)\in T\), then solve to find all x in A.
5. **Check the domain.** Exclude solutions that do not belong to the domain A.
6. **Use set properties.** Decompose unions, intersections, or complements when it simplifies the computation.
7. **Verify the result.** For an image, every value must belong to B; for a preimage, every element must belong to A and have its image in T.

A common mistake is solving the equation \(f(x)=y\) for a single value y and treating that as the preimage of the entire set T. For a set T consisting of multiple values or an interval, one must find all x such that f(x) belongs to T.

## 11. Common mistakes

**Confusing codomain with image.** B is the declared output set; \(f(A)\) is the values the function actually reaches. They are equal only when f is surjective.

**Reversing the direction of image and preimage.** An image takes a subset of A and returns a subset of B. A preimage takes a subset of B and returns a subset of A.

**Assuming a preimage requires an inverse function.** The preimage of a set is defined for every function. A two-sided inverse function exists only when the function is bijective.

**Assuming each output has only one input.** If a function is not injective, multiple elements in A may map to the same element in B. Therefore, the preimage of a single element may contain multiple inputs.

**Assuming images preserve intersections.** In general we only have \(f(S\cap T)\subseteq f(S)\cap f(T)\). Equality holds for all S, T if f is injective.

**Taking complements with respect to the wrong universal set.** The complement of T must be taken in B; the complement of a preimage must be taken in A.

**Failing to exclude out-of-domain solutions.** When solving the condition \(f(x)\in T\), algebraic solutions must still belong to the domain A to be included in the preimage.

**Confusing the image of a set with a list containing duplicates.** The image is a set, so duplicate output values are counted only once.

## 12. Self-check exercises

### Exercise 1: Computing an image on a finite set

Given \(A=\{1,2,3,4\}\), \(B=\{a,b,c\}\), with \(f(1)=a\), \(f(2)=b\), \(f(3)=b\), \(f(4)=c\). Compute \(f(\{1,3,4\})\).

**Answer:** \(f(\{1,3,4\})=\{a,b,c\}\).

### Exercise 2: Computing a preimage on a finite set

With the same function as in Exercise 1, compute \(f^{-1}(\{b,c\})\).

**Answer:** \(f^{-1}(\{b,c\})=\{2,3,4\}\), because these inputs map to b or c.

### Exercise 3: Image of the squaring function

Given \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=x^2\). Compute \(f([-1,3])\).

**Answer:** The minimum value is 0 at x = 0 and the maximum is 9 at x = 3. Therefore \(f([-1,3])=[0,9]\).

### Exercise 4: Preimage of an interval

With the function in Exercise 3, compute \(f^{-1}([4,9])\).

**Answer:** Solving \(4\leq x^2\leq9\) gives \(-3\leq x\leq-2\) or \(2\leq x\leq3\). Thus \(f^{-1}([4,9])=[-3,-2]\cup[2,3]\).

### Exercise 5: Distinguishing preimage and inverse function

With \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=x^2\), is the expression \(f^{-1}(\{4\})\) meaningful? Does f have a two-sided inverse function?

**Answer:** The preimage is meaningful and equals \(\{-2,2\}\). Function f does not have a two-sided inverse function because it is not injective: \(f(-2)=f(2)\) while \(-2\ne2\).

### Exercise 6: Properties of images and preimages

For every function f and subsets S, T of the domain, which statement is always true: \(f(S\cap T)=f(S)\cap f(T)\) or \(f(S\cap T)\subseteq f(S)\cap f(T)\)?

**Answer:** The inclusion statement is always true. Equality may fail if f is not injective; for example \(f(x)=x^2\), \(S=\{-1\}\), \(T=\{1\}\).

### Exercise 7: Data filtering

Given \(department:Employees\rightarrow Departments\). Interpret \(department^{-1}(\{Sales,Engineering\})\).

**Answer:** This is the set of all employees belonging to the Sales or Engineering department. The function department does not need to have an inverse function.

## Conclusion

The image of a subset S under a function f is the set of output values produced from the elements of S. The preimage of a subset T is the set of inputs whose output value belongs to T. Images preserve unions but do not necessarily preserve intersections; preimages preserve unions, intersections, complements, and differences. Preimages are defined for every function and do not require an inverse function. When clearly distinguishing the domain, codomain, and image, learners can use these two operations to describe transformations, filter data, and prove properties of functions in computer science.
