# Identity functions and inverse functions

A function describes a rule that assigns to each input exactly one output. In computer science, functions appear in data transformations, identifier mappings, state transitions, and program structure. Two fundamental concepts that help understand how transformations interact with one another are the **identity function** and the **inverse function**.

The identity function leaves every element unchanged. The inverse function performs the transformation in the reverse direction to recover the input from the output. However, not every function has an inverse function: to uniquely recover the input from the output across the entire chosen domain and codomain, the function must be bijective.

## 1. Review of domain, codomain, and image

A function \(f:A\rightarrow B\) consists of:

- **Domain** \(A\): the set of allowed inputs.
- **Codomain** \(B\): the set to which the output values are specified to belong.
- **Assignment rule**: each \(a\in A\) is assigned exactly one element \(f(a)\in B\).

The **image** of the function \(f\), denoted \(\operatorname{Im}(f)\) or \(f(A)\), is the set of values actually attained:

\[
f(A)=\{f(a)\mid a\in A\}\subseteq B.
\]

The image may be smaller than the codomain. For instance, with \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=x^2\), we have:

\[
f(\mathbb R)=[0,\infty)\subsetneq\mathbb R.
\]

Distinguishing the codomain from the image is very important when examining surjectivity and the existence of an inverse function.

## 2. Identity functions

For a set \(A\), the **identity function on \(A\)** is the function:

\[
\operatorname{id}_A:A\rightarrow A
\]

defined by:

\[
\operatorname{id}_A(a)=a\qquad\forall a\in A.
\]

That means the function returns the input element itself, without modifying it.

For example, if \(A=\{a,b,c\}\), then:

\[
\operatorname{id}_A(a)=a,\quad
\operatorname{id}_A(b)=b,\quad
\operatorname{id}_A(c)=c.
\]

The graph of the function is:

\[
\{(a,a)\mid a\in A\}.
\]

On the set of real numbers, the identity function has the form \(f(x)=x\), whose graph is the line \(y=x\).

### 2.1. The identity function is not a constant function

The identity function preserves each individual input:

\[
\operatorname{id}_A(x)=x.
\]

A constant function with a fixed value \(c\) returns the same result for every input:

\[
g(x)=c.
\]

These two functions coincide only in special cases. For example, on the set \(A=\{1,2,3\}\), the identity function returns 1, 2, 3 respectively; the constant function \(g(x)=1\) always returns 1.

### 2.2. Role in function composition

Given \(f:A\rightarrow B\), when composing with the identity function at the output or at the input, we do not alter \(f\):

\[
\operatorname{id}_B\circ f=f,
\qquad
f\circ\operatorname{id}_A=f.
\]

Elementwise explanation:

\[
(\operatorname{id}_B\circ f)(a)
=\operatorname{id}_B(f(a))=f(a),
\]

\[
(f\circ\operatorname{id}_A)(a)
=f(\operatorname{id}_A(a))=f(a).
\]

Therefore, the identity function plays the role of the identity element for function composition, provided the domain and codomain match.

## 3. One-to-one, surjective, and bijective functions

To have an inverse function from \(B\) to \(A\), each output must determine exactly one input. This relates to three properties.

### 3.1. Injective (one-to-one) functions

A function \(f:A\rightarrow B\) is **injective** if two different inputs cannot produce the same output. Written formally:

\[
\forall x_1,x_2\in A,\quad
f(x_1)=f(x_2)\Rightarrow x_1=x_2.
\]

Equivalently, if \(x_1\ne x_2\) then \(f(x_1)\ne f(x_2)\).

For example, \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=2x+1\), is injective. If \(2x_1+1=2x_2+1\), it follows that \(x_1=x_2\).

Conversely, \(g:\mathbb R\rightarrow\mathbb R\), \(g(x)=x^2\), is not injective because \(g(2)=g(-2)=4\).

### 3.2. Surjective functions

A function \(f:A\rightarrow B\) is **surjective** if every element of the codomain is the image of at least one element in the domain:

\[
\forall y\in B,\quad\exists x\in A:\ f(x)=y.
\]

For example, \(f:\mathbb R\rightarrow[0,\infty)\), \(f(x)=x^2\), is surjective: for each \(y\ge0\), choosing \(x=\sqrt y\) gives \(f(x)=y\).

However, the function \(g:\mathbb R\rightarrow\mathbb R\), \(g(x)=x^2\), is not surjective because there is no \(x\in\mathbb R\) such that \(x^2=-1\).

### 3.3. Bijective functions

A function \(f:A\rightarrow B\) is **bijective** if it is both injective and surjective:

- Each output in \(B\) is reached by at least one input.
- Each output in \(B\) is reached by at most one input.

Combining the two conditions, each \(y\in B\) has exactly one \(x\in A\) such that \(f(x)=y\).

Precisely this property allows defining the inverse function \(f^{-1}:B\rightarrow A\).

## 4. Definition of an inverse function

Given a bijective function \(f:A\rightarrow B\), the **inverse function** of \(f\), denoted \(f^{-1}\), is the function:

\[
f^{-1}:B\rightarrow A
\]

such that:

\[
f^{-1}(f(a))=a\qquad\forall a\in A,
\]

and:

\[
f(f^{-1}(b))=b\qquad\forall b\in B.
\]

In other words, \(f\) turns input \(a\) into output \(b\), while \(f^{-1}\) takes \(b\) and recovers \(a\).

The two identities can be written using composition:

\[
f^{-1}\circ f=\operatorname{id}_A,
\qquad
f\circ f^{-1}=\operatorname{id}_B.
\]

These are the two key conditions to confirm that a given function is truly the inverse of \(f\).

The notation \(f^{-1}\) here denotes the **inverse function**. It does not mean taking \(1/f(x)\). These two notations describe two different operations: the inverse function maps an output back to an input, whereas \(1/f(x)\) is the multiplicative reciprocal of a numerical value when \(f(x)\ne0\).

### 4.1. Example: linear function

Let:

\[
f:\mathbb R\rightarrow\mathbb R,\qquad f(x)=3x-2.
\]

To find the inverse function, set \(y=3x-2\), then solve the equation for \(x\):

\[
y=3x-2
\quad\Rightarrow\quad
x=\frac{y+2}{3}.
\]

Therefore:

\[
f^{-1}(y)=\frac{y+2}{3}.
\]

Check the compositions:

\[
f^{-1}(f(x))
=\frac{(3x-2)+2}{3}=x,
\]

\[
f(f^{-1}(y))
=3\left(\frac{y+2}{3}\right)-2=y.
\]

Thus the function found is indeed the inverse function.

### 4.2. Example: squaring on the non-negative domain

Consider:

\[
f:[0,\infty)\rightarrow[0,\infty),\qquad f(x)=x^2.
\]

On this domain, the function is injective because if \(x_1^2=x_2^2\) and \(x_1,x_2\ge0\), then \(x_1=x_2\). The function is also surjective because for every \(y\ge0\), there exists \(x=\sqrt y\ge0\) such that \(x^2=y\).

Hence the function is bijective and has the inverse function:

\[
f^{-1}:[0,\infty)\rightarrow[0,\infty),
\qquad f^{-1}(y)=\sqrt y.
\]

If we keep the domain as all of \(\mathbb R\), the function \(x^2\) is not injective, so it has no inverse as a function \(\mathbb R\rightarrow\mathbb R\). Restricting the domain eliminated the collision between \(x\) and \(-x\).

## 5. Why does an inverse exist if and only if the function is bijective?

We prove both directions.

**Direction 1: If \(f\) has an inverse function, then \(f\) is bijective.**

Suppose there exists \(g:B\rightarrow A\) such that:

\[
g\circ f=\operatorname{id}_A,\qquad
f\circ g=\operatorname{id}_B.
\]

To prove injectivity, suppose \(f(x_1)=f(x_2)\). Apply \(g\) to both sides:

\[
g(f(x_1))=g(f(x_2))
\Rightarrow x_1=x_2.
\]

Thus \(f\) is injective.

To prove surjectivity, take any \(y\in B\). Choose \(x=g(y)\in A\). Then:

\[
f(x)=f(g(y))=y.
\]

Thus every \(y\in B\) has a preimage, so \(f\) is surjective.

**Direction 2: If \(f\) is bijective, then it has an inverse function.**

Because \(f\) is surjective, for each \(y\in B\) there exists at least one \(x\in A\) such that \(f(x)=y\). Because \(f\) is injective, that \(x\) is unique. We define:

\[
f^{-1}(y)=\text{the unique element }x\in A
\text{ such that }f(x)=y.
\]

This definition yields exactly one output in \(A\) for each \(y\in B\), so \(f^{-1}\) is a function. By definition, both composition identities in Section 4 hold.

Conclusion:

\[
f:A\rightarrow B\text{ has an inverse}
\iff f\text{ is bijective}.
\]

## 6. Left inverses and right inverses

Sometimes we encounter a function that has a recovery operation valid in only one direction. Given \(f:A\rightarrow B\) and \(g:B\rightarrow A\):

- If \(g\circ f=\operatorname{id}_A\), we call \(g\) a **left inverse** of \(f\). This condition implies \(f\) is injective.
- If \(f\circ g=\operatorname{id}_B\), we call \(g\) a **right inverse** of \(f\). This condition implies \(f\) is surjective.
- If both identities hold, \(g\) is a two-sided inverse and \(f\) is bijective.

Example of deducing injectivity from a left inverse: if \(f(x_1)=f(x_2)\), apply \(g\) to both sides:

\[
x_1=g(f(x_1))=g(f(x_2))=x_2.
\]

Example of deducing surjectivity from a right inverse: for each \(y\in B\), choose \(x=g(y)\). Then \(f(x)=f(g(y))=y\).

These two concepts help analyze transformations that can recover only partial information or guarantee only one side of the condition.

## 7. Inverse functions and inverse relations

For a relation \(R\subseteq A\times B\), the **inverse relation** is defined by:

\[
R^{-1}=\{(b,a)\mid(a,b)\in R\}\subseteq B\times A.
\]

The inverse relation swaps the two components of each pair.

If \(f:A\rightarrow B\) is a function, its graph is:

\[
G_f=\{(a,f(a))\mid a\in A\}.
\]

Swapping the components in the graph produces:

\[
G_f^{-1}=\{(f(a),a)\mid a\in A\}.
\]

This set of pairs is always a relation from \(B\) to \(A\), but it is not necessarily the graph of a function. If \(f\) is not injective, an output value can be paired with multiple inputs, causing the inverse relation to no longer be a function.

If \(f\) is injective, the inverse relation is a function from \(f(A)\) to \(A\). If we want the inverse relation to be a function defined on all of \(B\), we additionally need \(f\) to be surjective. Therefore, the inverse function \(f^{-1}:B\rightarrow A\) exists precisely when \(f\) is bijective.

## 8. Properties of inverse functions

When \(f:A\rightarrow B\) is bijective, several important properties hold:

### 8.1. Inverse of the inverse

\[
(f^{-1})^{-1}=f.
\]

Reversing direction twice returns to the original transformation.

### 8.2. The identity function is self-inverse

\[
(\operatorname{id}_A)^{-1}=\operatorname{id}_A.
\]

Because the identity function already leaves every element unchanged, applying it in the reverse direction still does not change any element.

### 8.3. Inverse of a composition

Let \(f:A\rightarrow B\) and \(g:B\rightarrow C\) both be bijective. Then:

\[
(g\circ f)^{-1}=f^{-1}\circ g^{-1}.
\]

The order is reversed. To recover the original input, one must first invert the transformation that was performed last, and only then invert the earlier transformation.

Check:

\[
\begin{aligned}
(f^{-1}\circ g^{-1})\circ(g\circ f)
&=f^{-1}\circ(g^{-1}\circ g)\circ f\\
&=f^{-1}\circ\operatorname{id}_B\circ f\\
&=\operatorname{id}_A.
\end{aligned}
\]

Similarly, composing in the other direction equals \(\operatorname{id}_C\).

### 8.4. Uniqueness

If \(g,h:B\rightarrow A\) are both inverse functions of \(f:A\rightarrow B\), then:

\[
g=g\circ\operatorname{id}_B
=g\circ(f\circ h)
=(g\circ f)\circ h
=\operatorname{id}_A\circ h=h.
\]

Therefore, a bijective function has exactly one inverse function.

## 9. How to find and verify an inverse function

For a real-valued function given by a formula, you can follow this procedure:

1. State the domain and codomain clearly.
2. Check whether the function is injective and surjective on the two chosen sets.
3. Write \(y=f(x)\).
4. Solve the equation for \(x\) to express \(x\) in terms of \(y\).
5. Rename the variable if needed to write the formula \(f^{-1}(x)\).
6. Verify both compositions \(f^{-1}(f(x))=x\) and \(f(f^{-1}(y))=y\) on their respective domains.

Do not merely perform algebraic manipulation and conclude an inverse function exists. The equation may yield multiple values of \(x\) for the same \(y\), or some values in the codomain may have no preimage.

**Example.** Consider \(f(x)=x^2+1\) with both domain and codomain equal to \(\mathbb R\). Solving \(y=x^2+1\) gives:

\[
x=\pm\sqrt{y-1}.
\]

For \(y>1\), there are two opposite values of \(x\); for \(y<1\), there is no real value of \(x\). Therefore the function is not bijective and has no inverse \(\mathbb R\rightarrow\mathbb R\).

If we restrict it to:

\[
f:[0,\infty)\rightarrow[1,\infty),\qquad f(x)=x^2+1,
\]

then the function is bijective and:

\[
f^{-1}(y)=\sqrt{y-1},\qquad y\ge1.
\]

## 10. Applications in computer science

### 10.1. Encoding and decoding

An encoding can be modeled by a function \(E:A\rightarrow B\), mapping original data to encoded form. If unique decoding is required for every valid code, the encoding must be injective on the data domain; if every element of \(B\) is desired to be a valid code, surjectivity onto \(B\) is needed. When both conditions hold, the decoding function is the inverse function:

\[
D=E^{-1},\qquad D(E(x))=x.
\]

If two different data items are mapped to the same code, it is impossible to decode uniquely from that code alone.

### 10.2. Unit conversion

Converting Celsius temperature to Fahrenheit via:

\[
F(C)=\frac95C+32.
\]

This function is bijective on \(\mathbb R\), and the inverse conversion is:

\[
C(F)=\frac59(F-32).
\]

Applying the two conversions successively in both directions recovers the original value.

### 10.3. Identifier mapping

When a system assigns identifiers to objects, if it is required that each identifier uniquely identifies one object and every object has an identifier, the mapping between the set of objects and the set of identifiers must be bijective. If identifiers can be shared, the mapping is not injective; if there are unused identifiers, the mapping is not surjective onto the declared set of identifiers.

### 10.4. Data transformations

A transformation that has an inverse helps restore a previous state. In system design, one must determine what information is retained. If a transformation discards data or collapses multiple inputs into the same output, it cannot have an inverse on the original domain.

For example, converting a list of numbers into a set of distinct values loses order and multiplicity. Many lists can produce the same set, so it is impossible to recover the exact original list from the resulting set alone.

## 11. Common mistakes

| Mistake | Why it is wrong | How to check |
|---|---|---|
| Assuming every function has an inverse | A function may fail to be injective or surjective | Check both conditions on the domain and codomain |
| Checking only injectivity | Outputs in the codomain may have no preimage | Check surjectivity |
| Confusing image with codomain | The image can be a proper subset of the codomain | Write \(f(A)\subseteq B\) explicitly |
| Replacing \(f^{-1}\) with \(1/f\) | The inverse function is mapping inversion, not arithmetic reciprocal | Check the composition formula with the identity function |
| Forgetting to reverse order when inverting a composition | The transformation applied last must be inverted first | Use \((g\circ f)^{-1}=f^{-1}\circ g^{-1}\) |
| Checking only one direction of composition | One may have proved only a left or right inverse | Check both identities |
| Omitting the domain and codomain | Bijectivity depends on the two chosen sets | Write the domain and codomain before finding the inverse |
| Using a root formula while ignoring multiple roots or domain | It may produce multiple values or invalid values | Check injectivity and radical conditions |

## 12. Self-check exercises

**Question 1.** Define the identity function on a set \(A\). Why is the identity function the identity element of function composition?

**Question 2.** Given \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=5x+10\), find \(f^{-1}\) and verify both compositions.

**Question 3.** Does \(g:\mathbb R\rightarrow\mathbb R\), \(g(x)=x^2\), have an inverse function? Explain using injectivity and surjectivity.

**Question 4.** Which restrictions on domain and codomain give \(g(x)=x^2\) an inverse that is the principal square root?

**Question 5.** Given \(f:A\rightarrow B\) and \(g:B\rightarrow A\), if \(g\circ f=\operatorname{id}_A\), what can be concluded about \(f\)? If \(f\circ g=\operatorname{id}_B\), what can be concluded?

**Question 6.** If both \(f\) and \(g\) are bijective, write the formula for the inverse of \(g\circ f\) and explain why the order is reversed.

### Suggested answers

1. \(\operatorname{id}_A(a)=a\) for all \(a\in A\). We have \(\operatorname{id}_B\circ f=f\) and \(f\circ\operatorname{id}_A=f\).
2. \(y=5x+10\Rightarrow x=(y-10)/5\). Hence \(f^{-1}(y)=(y-10)/5\); substituting into both compositions yields the original variable.
3. No. The function is not injective because \(g(1)=g(-1)\), and not surjective onto \(\mathbb R\) because it takes no negative values.
4. Choose \(g:[0,\infty)\rightarrow[0,\infty)\). Then \(g^{-1}(y)=\sqrt y\).
5. \(g\circ f=\operatorname{id}_A\) implies \(f\) is injective; \(f\circ g=\operatorname{id}_B\) implies \(f\) is surjective.
6. \((g\circ f)^{-1}=f^{-1}\circ g^{-1}\). When inverting a sequence of transformations, one must invert the one performed last first.

## Conclusion

The identity function on \(A\) leaves every element unchanged and serves as the identity element of function composition. The inverse function reverses the direction of a mapping and recovers the input from the output. A function \(f:A\rightarrow B\) has an inverse on all of \(B\) if and only if it is bijective: injectivity guarantees each output has at most one preimage, while surjectivity guarantees each output has at least one preimage. When applying these in computer science, examine the domain and codomain clearly, check data recoverability, and verify both compositions.
