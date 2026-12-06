# Injections, surjections, and bijections

When describing a function, knowing only that each input yields one output is not enough to understand everything about how the function connects two sets. We also need to know whether two different inputs can produce the same output, whether every element in the target set is reached, and whether each output corresponds to exactly one input. These three questions lead to three important properties: **injectivity**, **surjectivity**, and **bijectivity**.

These properties form the foundation for analyzing functions in discrete mathematics and computer science. They help determine whether a mapping preserves the distinctness of data, covers the entire codomain, and can be inverted. Those ideas appear in identifier design, data transformation, structural representation, algorithm proofs, and comparing set sizes.

## 1. Domain, codomain, and image/range

### 1.1. Definition of a function

A function \(f:A\rightarrow B\) assigns to each element \(x\in A\) exactly one element \(f(x)\in B\).

- \(A\) is the **domain**, containing the allowed inputs.
- \(B\) is the **codomain**, containing the output values allowed by the function definition.
- \(f(x)\) is the image of \(x\) under the function \(f\).
- The **image** (or range) is the set of outputs actually achieved:

\[
f(A)=\{f(x)\mid x\in A\}\subseteq B.
\]

The codomain and the image/range are related but not necessarily equal. The codomain is specified when defining the function; the image/range is determined from the actual behavior of the function across the entire domain.

For example, consider:

\[
f:\mathbb{R}\rightarrow\mathbb{R},\qquad f(x)=x^2.
\]

The codomain is \(\mathbb{R}\), but the image/range is \([0,\infty)\), because the square of a real number is non-negative and every non-negative real number is the square of some real number.

If we change the codomain to \([0,\infty)\), we have a different function in terms of specification:

\[
g:\mathbb{R}\rightarrow[0,\infty),\qquad g(x)=x^2.
\]

The computation rule does not change, but surjectivity will change because the codomain has been narrowed.

### 1.2. Properties depend on both sets

When examining injectivity, surjectivity, or bijectivity, one must clearly state the domain and codomain. Writing only the formula \(f(x)=x^2\) is not enough to conclude whether the function is surjective or bijective.

Examples:

- \(f:\mathbb{R}\rightarrow\mathbb{R}\), \(f(x)=x^2\): neither injective nor surjective.
- \(g:\mathbb{R}\rightarrow[0,\infty)\), \(g(x)=x^2\): not injective, but surjective.
- \(h:[0,\infty)\rightarrow[0,\infty)\), \(h(x)=x^2\): both injective and surjective, hence bijective.

The three functions share the same computation rule but have different domains/codomains, so their mapping properties differ.

## 2. Injective functions

### 2.1. Definition

A function \(f:A\rightarrow B\) is called **injective** (one-to-one) if two different inputs always produce two different outputs.

Symbolic definition:

\[
\forall x_1,x_2\in A,\quad
f(x_1)=f(x_2)\rightarrow x_1=x_2.
\]

An equivalent formulation:

\[
\forall x_1,x_2\in A,\quad
x_1\ne x_2\rightarrow f(x_1)\ne f(x_2).
\]

In other words, no two distinct elements in the domain map to the same element of the codomain.

### 2.2. Example of an injective function

Consider the function:

\[
f:\mathbb{Z}\rightarrow\mathbb{Z},\qquad f(x)=3x+2.
\]

We prove \(f\) is injective. Take arbitrary \(x_1,x_2\in\mathbb{Z}\) and suppose:

\[
f(x_1)=f(x_2).
\]

By the definition of the function:

\[
3x_1+2=3x_2+2.
\]

Subtract 2 from both sides and divide by 3:

\[
x_1=x_2.
\]

Since the two inputs were chosen arbitrarily, the injectivity condition is satisfied.

### 2.3. Non-injective example

Consider:

\[
f:\mathbb{Z}\rightarrow\mathbb{Z},\qquad f(x)=x^2.
\]

We have:

\[
f(2)=4,\qquad f(-2)=4,
\]

yet \(2\ne-2\). Two different inputs yield the same output, so \(f\) is not injective.

To refute injectivity, only one pair of distinct inputs with the same image is needed. This is a counterexample sufficient to draw a conclusion.

If we change the domain to the non-negative integers:

\[
g:\mathbb{N}\rightarrow\mathbb{N},\qquad g(x)=x^2,
\]

then \(g\) is injective, because for \(x_1,x_2\in\mathbb{N}\), \(x_1^2=x_2^2\) implies \(x_1=x_2\) when both are non-negative.

### 2.4. How to test injectivity

To prove a function is injective:

1. Take two arbitrary inputs \(x_1,x_2\) in the domain.
2. Assume \(f(x_1)=f(x_2)\).
3. Use the formula or definition of the function to manipulate the equation.
4. Prove \(x_1=x_2\).

To prove a function is not injective, find \(x_1\ne x_2\) such that \(f(x_1)=f(x_2)\).

One must not merely check a few distinct inputs and conclude the function is injective. To prove it, one must reason for two arbitrary inputs.

### 2.5. Visual intuition

In a mapping diagram, injectivity means that each element in the codomain receives at most one arrow from the domain. There may be elements in the codomain receiving no arrow at all; that does not violate injectivity.

Injectivity guarantees that input information is not made ambiguous by the function: if we know an output and know that this output actually came from an input, then there is no second distinct input that also produces that output.

## 3. Surjective functions

### 3.1. Definition

A function \(f:A\rightarrow B\) is called **surjective** (onto) if every element of the codomain is the image of at least one element in the domain.

\[
\forall y\in B,\quad
\exists x\in A,\quad f(x)=y.
\]

This is equivalent to:

\[
f(A)=B.
\]

Unlike injectivity, surjectivity does not forbid multiple inputs from producing the same output. It only requires that no element in the codomain is left out.

### 3.2. Example of a surjective function

Consider:

\[
f:\mathbb{R}\rightarrow[0,\infty),\qquad f(x)=x^2.
\]

To prove surjectivity, take an arbitrary \(y\in[0,\infty)\). Then \(y\geq0\), so its non-negative square root \(\sqrt{y}\in\mathbb{R}\) exists. Choose:

\[
x=\sqrt{y}.
\]

We have:

\[
f(x)=(\sqrt{y})^2=y.
\]

Thus for every \(y\) in the codomain we can find an \(x\) in the domain such that \(f(x)=y\). The function is surjective.

### 3.3. Non-surjective example

Consider:

\[
f:\mathbb{R}\rightarrow\mathbb{R},\qquad f(x)=x^2.
\]

Every output value is non-negative. For instance, there exists no \(x\in\mathbb{R}\) such that:

\[
x^2=-1.
\]

Because \(-1\in\mathbb{R}\) yet no element in the domain maps to \(-1\), the function is not surjective onto \(\mathbb{R}\).

### 3.4. How to test surjectivity

To prove surjectivity:

1. Take an arbitrary \(y\) in the codomain \(B\).
2. Solve the equation \(f(x)=y\) for \(x\), or directly construct an \(x\).
3. Prove that the found value \(x\) belongs to the domain \(A\).
4. Substitute back to confirm \(f(x)=y\).

To prove non-surjectivity, simply find one \(y\in B\) that has no preimage in \(A\).

A common mistake is finding a solution to \(f(x)=y\) where that solution does not belong to the domain. In that case, surjectivity has not been proved.

### 3.5. Visual intuition

In a mapping diagram, surjectivity means that each element in the codomain receives at least one arrow. An element in the codomain may receive two or more arrows; that case is still surjective.

Surjectivity ensures that the function covers the entire codomain, but does not ensure that each output uniquely determines an input.

## 4. Bijective functions

### 4.1. Definition

A function \(f:A\rightarrow B\) is **bijective** (a one-to-one correspondence) if it is both injective and surjective.

This can be written:

\[
\begin{aligned}
&\forall x_1,x_2\in A,\;
f(x_1)=f(x_2)\rightarrow x_1=x_2,\\
&\forall y\in B,\;\exists x\in A,\;f(x)=y.
\end{aligned}
\]

A bijection establishes a one-to-one correspondence between two sets:

- Each element of \(A\) maps to exactly one element of \(B\), by the definition of a function.
- Each element of \(B\) is reached by at least one element of \(A\), by surjectivity.
- No two different elements of \(A\) map to the same element of \(B\), by injectivity.

Combining the last two conditions, each element of \(B\) has exactly one preimage in \(A\).

### 4.2. Example of a bijective function

Consider:

\[
f:\mathbb{Z}\rightarrow\mathbb{Z},\qquad f(x)=x+5.
\]

**Injectivity:** if \(f(x_1)=f(x_2)\), then:

\[
x_1+5=x_2+5\Rightarrow x_1=x_2.
\]

**Surjectivity:** take an arbitrary \(y\in\mathbb{Z}\). Choose \(x=y-5\). Since \(y\) is an integer, \(x\) is also an integer, and:

\[
f(x)=(y-5)+5=y.
\]

The function is both injective and surjective, hence bijective.

### 4.3. Example of a bijection between two different sets

Consider:

\[
f:\mathbb{N}\rightarrow 2\mathbb{N},\qquad f(n)=2n,
\]

with the convention \(\mathbb{N}=\{0,1,2,\ldots\}\) and \(2\mathbb{N}=\{0,2,4,\ldots\}\).

The function is injective because:

\[
2n_1=2n_2\Rightarrow n_1=n_2.
\]

The function is surjective onto \(2\mathbb{N}\) because every element \(y\in2\mathbb{N}\) has the form \(y=2k\) with \(k\in\mathbb{N}\); choosing \(n=k\) gives \(f(n)=y\).

Therefore \(f\) is bijective. This example shows that two sets can have the same cardinality even when one set is a proper subset of the other.

### 4.4. Comparison table of the three properties

| Property | Condition on inputs | Condition on outputs |
|---|---|---|
| Injective | Different inputs do not have the same image | Each codomain element has at most one preimage |
| Surjective | Different inputs are not required to have different images | Each codomain element has at least one preimage |
| Bijective | Injective and surjective | Each codomain element has exactly one preimage |

## 5. Comparison through familiar examples

The functions below help clearly show how properties change with domain and codomain:

| Function | Injective? | Surjective? | Explanation |
|---|---|---|---|
| \(f:\mathbb{R}\rightarrow\mathbb{R}, f(x)=x^2\) | No | No | \(f(1)=f(-1)\), and there are no negative images |
| \(g:\mathbb{R}\rightarrow[0,\infty), g(x)=x^2\) | No | Yes | Every non-negative number has a square root, but opposite inputs give the same square |
| \(h:[0,\infty)\rightarrow[0,\infty), h(x)=x^2\) | Yes | Yes | Strictly increasing on the non-negative domain, and every \(y\geq0\) has \(x=\sqrt y\) |
| \(p:\mathbb{R}\rightarrow(0,\infty), p(x)=e^x\) | Yes | Yes | Strictly increasing exponential function, and its image is all positive real numbers |
| \(q:\mathbb{R}\rightarrow\mathbb{R}, q(x)=e^x\) | Yes | No | No output is 0 or negative |
| \(r:\mathbb{Z}\rightarrow\{0,1,2\}, r(n)=n\bmod 3\) | No | Yes | Different integers can have the same remainder, but all three remainders are achieved |

Here \(n\bmod 3\) is the remainder in the set \(\{0,1,2\}\) when dividing \(n\) by 3. For negative integers, the modulo convention must be defined consistently; programming languages may have different rules for representing remainders.

## 6. Inverse functions and their relation to bijections

### 6.1. Definition of an inverse function

For a function \(f:A\rightarrow B\), a function \(g:B\rightarrow A\) is called an inverse function of \(f\) if:

\[
g(f(x))=x\quad\forall x\in A
\]

and

\[
f(g(y))=y\quad\forall y\in B.
\]

In that case we write \(g=f^{-1}\).

The two identities mean:

- Starting from \(x\in A\), applying \(f\) and then \(f^{-1}\) returns back to \(x\).
- Starting from \(y\in B\), applying \(f^{-1}\) and then \(f\) returns back to \(y\).

### 6.2. A function has an inverse if and only if it is bijective

A function \(f:A\rightarrow B\) has a two-sided inverse function \(f^{-1}:B\rightarrow A\) if and only if \(f\) is bijective.

**First direction: having an inverse implies injective and surjective.**

- If \(f(x_1)=f(x_2)\), apply \(f^{-1}\) to both sides:

  \[
  f^{-1}(f(x_1))=f^{-1}(f(x_2)).
  \]

  This implies \(x_1=x_2\), so \(f\) is injective.

- For every \(y\in B\), choose \(x=f^{-1}(y)\in A\). Then \(f(x)=y\), so \(f\) is surjective.

**Second direction: being bijective implies having an inverse.**

Because \(f\) is surjective, for each \(y\in B\) there is at least one \(x\in A\) such that \(f(x)=y\). Because \(f\) is injective, that \(x\) is unique. We can define:

\[
f^{-1}(y)=\text{the unique element }x\in A
\text{ such that }f(x)=y.
\]

This definition forms a function from \(B\) to \(A\), and by construction, it satisfies the two identities of an inverse function.

Therefore, bijectivity is precisely the condition to invert a function across the entire codomain in a uniquely determined way.

### 6.3. Example of computing an inverse function

Consider:

\[
f:\mathbb{R}\rightarrow\mathbb{R},\qquad f(x)=3x-4.
\]

Set \(y=3x-4\). Solve for \(x\):

\[
x=\frac{y+4}{3}.
\]

Thus:

\[
f^{-1}(y)=\frac{y+4}{3}.
\]

Check:

\[
f^{-1}(f(x))
=\frac{(3x-4)+4}{3}=x
\]

and

\[
f(f^{-1}(y))
=3\left(\frac{y+4}{3}\right)-4=y.
\]

### 6.4. Why is injectivity alone or surjectivity alone not enough?

- If a function is injective but not surjective, some elements of the codomain have no preimage. One cannot define an inverse function on all of \(B\), though the function can be inverted on the image \(f(A)\).
- If a function is surjective but not injective, an output may come from multiple inputs. One cannot pick a single unique input as the value of the inverse function while still satisfying the two-sided inversion requirement.

For example, \(f:\mathbb{R}\rightarrow[0,\infty)\), \(f(x)=x^2\) is surjective but not injective. The value 4 has two preimages, 2 and \(-2\), so there is no two-sided inverse function from \([0,\infty)\) to \(\mathbb{R}\).

## 7. Properties of function composition

Given two functions:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C.
\]

The composition \(g\circ f:A\rightarrow C\) is defined by:

\[
(g\circ f)(x)=g(f(x)).
\]

Some useful properties:

- If both \(f\) and \(g\) are injective, then \(g\circ f\) is injective.
- If both \(f\) and \(g\) are surjective, then \(g\circ f\) is surjective.
- If \(g\circ f\) is injective, then \(f\) is injective.
- If \(g\circ f\) is surjective, then \(g\) is surjective.
- If both \(f\) and \(g\) are bijective, then \(g\circ f\) is bijective.

### 7.1. Proof that the composition of two injections is injective

Assume both \(f\) and \(g\) are injective. Take \(x_1,x_2\in A\) and assume:

\[
(g\circ f)(x_1)=(g\circ f)(x_2).
\]

By the definition of composition:

\[
g(f(x_1))=g(f(x_2)).
\]

Because \(g\) is injective, it follows that \(f(x_1)=f(x_2)\). Because \(f\) is injective, it follows that \(x_1=x_2\). Therefore \(g\circ f\) is injective.

### 7.2. Proof that the composition of two surjections is surjective

Assume both \(f\) and \(g\) are surjective. Take an arbitrary \(z\in C\). Because \(g\) is surjective, there exists \(y\in B\) such that \(g(y)=z\). Because \(f\) is surjective, there exists \(x\in A\) such that \(f(x)=y\). Then:

\[
(g\circ f)(x)=g(f(x))=g(y)=z.
\]

Thus every \(z\in C\) has a preimage in \(A\), so \(g\circ f\) is surjective.

One should not reverse these implications arbitrarily. For example, \(g\circ f\) being injective does not force \(g\) to be injective on all of \(B\), because some elements of \(B\) may not belong to the image of \(f\).

## 8. Mappings between finite sets

For two finite sets \(A,B\), denote by \(|A|\) and \(|B|\) their numbers of elements.

### 8.1. Injectivity and set size

If there exists an injection \(f:A\rightarrow B\), then:

\[
|A|\leq|B|.
\]

The reason is that each element of \(A\) needs a distinct image in \(B\), so \(B\) must have at least as many elements as \(A\).

### 8.2. Surjectivity and set size

If there exists a surjection \(f:A\rightarrow B\), then:

\[
|A|\geq|B|.
\]

Every element of \(B\) must be reached by at least one element of \(A\). Several elements of \(A\) may map to the same element of \(B\), so \(A\) cannot have fewer elements than \(B\).

### 8.3. When two finite sets have the same number of elements

If \(A,B\) are finite and \(|A|=|B|\), then for every function \(f:A\rightarrow B\):

- \(f\) is injective if and only if \(f\) is surjective.
- If either property holds, then the function is bijective.

This is a characteristic property of finite sets. For infinite sets, a function can be injective without being surjective even when the two sets have the same cardinality.

### 8.4. Example

Let:

\[
A=\{a,b,c\},\qquad B=\{1,2,3\}.
\]

The mapping:

\[
f(a)=1,\quad f(b)=2,\quad f(c)=3
\]

is bijective because each element of \(B\) is reached exactly once.

If we replace it with:

\[
g(a)=1,\quad g(b)=1,\quad g(c)=2,
\]

then \(g\) is not injective because \(a,b\) share the image 1; at the same time it is not surjective because element 3 of \(B\) has no preimage.

## 9. Applications in computer science

### 9.1. Identifiers and uniqueness

A system may map each object to an identifier. If it is required that two different objects must not share the same identifier, the mapping needs to be injective on the set of objects under consideration.

For example, mapping from employee IDs to employee records must ensure that no two different employees share the same ID. When using a hash function, collisions can occur; therefore a hash function in general is not an injective mapping over the entire input domain.

### 9.2. Covering the entire codomain

A data conversion API can be specified as surjective if every valid value in the codomain can be produced from at least one valid input.

For example, when mapping internal states to a set of public states, if a public state is defined yet no internal state maps to it, the mapping is not surjective onto that set of public states.

### 9.3. Reversible transformations

When encoding and decoding are required to recover data exactly, we usually need a bijection between the valid states of the two representations.

If two different inputs are merged into the same code, the decoding process cannot tell what the original input was. If a target code cannot be produced, the decoding function also cannot accept every code in the codomain. A bijection eliminates both problems within the specified domain.

In practical design, one must clearly define the valid data domain, normalization rules, and handling of out-of-domain data before concluding that a transformation is bijective.

### 9.4. Indexing and data structures

An array with \(n\) slots can be viewed as a mapping from the index set \(\{0,1,\ldots,n-1\}\) to memory cells or stored elements. If each index corresponds to exactly one cell and each cell in the considered range has exactly one index, the index–position mapping is bijective.

When designing a lookup table or storage structure, determining whether the mapping is injective, surjective, or bijective helps detect:

- Whether two keys can point to the same record.
- Whether there is any record unreachable via keys.
- Whether a key can be uniquely recovered from a record.

### 9.5. Property-based testing

Instead of checking only a few specific inputs, tests can be built around properties:

- For injectivity: generate two different inputs and check that their images are different.
- For surjectivity: pick values in the codomain and find corresponding inputs.
- For bijectivity: test both directions, and check that both compositions with the inverse return the original input.

Finite testing helps uncover bugs, but does not replace a general proof if the input domain is infinite or too large.

## 10. Procedure for solving problems on injections, surjections, and bijections

When encountering a problem, you can follow this sequence:

1. **Write the full function:** state \(f:A\rightarrow B\), the formula, and domain conditions.
2. **Determine the image/range:** find or describe \(f(A)\) to compare with \(B\).
3. **Test injectivity:** assume two images are equal and prove the two inputs are equal.
4. **Test surjectivity:** take an arbitrary output in \(B\), solve \(f(x)=y\), and verify that the solution belongs to \(A\).
5. **Conclude bijectivity:** conclude only when both properties have been proved.
6. **If an inverse is needed:** solve \(y=f(x)\) for \(x\), determine the domain and codomain of the inverse, and verify both compositions.

For finite problems, a mapping table can be constructed to spot inputs sharing an image or unreached outputs. For general problems, one must use the definitions and prove the claim for all elements in the domain.

## 11. Common mistakes

- **Not stating the codomain:** surjectivity cannot be determined if the set to be covered is unknown.
- **Confusing codomain with image/range:** the image/range consists of outputs actually achieved and is always a subset of the codomain.
- **Confusing injectivity with surjectivity:** injectivity concerns whether inputs collide in their images; surjectivity concerns whether any part of the codomain is missed.
- **Checking only a few input pairs:** that does not prove injectivity across the entire domain.
- **Finding solutions outside the domain:** a solution to \(f(x)=y\) must belong to \(A\) to prove \(y\) has a valid preimage.
- **Confusing existence with uniqueness:** surjectivity only requires at least one preimage; injectivity guarantees there are not two different preimages.
- **Concluding an inverse exists when only injective:** a function that is injective but not surjective has no inverse on the entire codomain.
- **Forgetting to check both compositions:** a two-sided inverse must recover both input and output within the proper domains.
- **Generalizing from finite sets to infinite sets:** the property "injectivity is equivalent to surjectivity" when two sets have the same finite size does not apply in general to infinite sets.

## 12. Self-check

1. Distinguish the domain, codomain, and image/range of a function.
2. Write the definition of injectivity using quantifiers.
3. To refute injectivity, what kind of counterexample must be found?
4. Write the definition of surjectivity using quantifiers.
5. Why is \(f:\mathbb{R}\rightarrow\mathbb{R}\), \(f(x)=x^2\) not surjective?
6. How many preimages does a bijective function have for each element of the codomain?
7. State the necessary and sufficient condition for a function to have a two-sided inverse.
8. If there is an injection \(A\rightarrow B\) between two finite sets, what is the relation between \(|A|\) and \(|B|\)?
9. Why is a hash function in general not injective on the entire input domain?

**Suggested answers:**

1. The domain contains the inputs; the codomain is the declared output set; the image/range consists of the outputs actually reached.
2. \(\forall x_1,x_2\in A,\;f(x_1)=f(x_2)\rightarrow x_1=x_2\).
3. Two distinct inputs \(x_1\ne x_2\) that have the same image.
4. \(\forall y\in B,\;\exists x\in A,\;f(x)=y\).
5. Because negative real numbers, such as \(-1\), have no preimage under squaring.
6. Exactly one preimage.
7. The function must be bijective, i.e., both injective and surjective.
8. \(|A|\leq|B|\).
9. The input domain is usually larger than the finite output code domain, so multiple inputs can share the same hash code.

## 13. Connections to subsequent topics

Injections, surjections, and bijections provide three complementary perspectives on a function: preserving input distinctness, covering the codomain, and creating a one-to-one correspondence. They help determine the image/range, prove the existence and uniqueness of preimages, and establish conditions under which a function can be inverted.

In computer science, these properties support identifier design, data conversion, index mapping, API completeness checking, and proving correctness of encodings. When analyzing a function, always state the domain and codomain clearly before concluding about injectivity, surjectivity, or bijectivity.
