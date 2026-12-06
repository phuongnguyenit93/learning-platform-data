# Comparing cardinalities via injections and bijections

When two sets are both finite, we usually compare the number of elements by counting. But for large or infinite sets, direct counting is no longer suitable. We need a comparison method based on pairing the elements of two sets with one another.

In mathematics, **injections** and **bijections** provide tools to compare the cardinality of sets. An injection indicates that the source set can be mapped into the target set without duplicate outputs; a bijection pairs each element of one set with exactly one element of the other and exhausts both sets. These ideas help distinguish the sizes of finite sets, countably infinite sets, and uncountably infinite sets.

## 1. Cardinality of a set

The **cardinality** of a set \(A\), denoted \(|A|\), describes the number of elements in that set.

For finite sets, cardinality is a non-negative integer:

\[
|\{a,b,c\}|=3,\qquad |\varnothing|=0
\]

Two finite sets have the same cardinality when they have the same number of elements. However, when a set is infinite, its cardinality cannot be determined by counting up to a final element, because an infinite set has no final element under ordinary counting.

We extend the notion of “same number of elements” using **one-to-one correspondence**: if each element of \(A\) can be paired with exactly one element of \(B\), while leaving no element out in either set, then the two sets have the same cardinality.

## 2. Injections, surjections, and bijections

Given two sets \(A\) and \(B\), a function \(f:A\to B\) can have the following properties.

### Injection

A function \(f\) is **injective** if:

\[
\forall a_1,a_2\in A,\quad
f(a_1)=f(a_2)\Rightarrow a_1=a_2
\]

In other words, two different inputs cannot have the same output. Each element of \(A\) is paired with a distinct element in \(B\), though there may remain elements of \(B\) that are not mapped to.

For example, the function:

\[
f:\{1,2\}\to\{a,b,c\}
\]

with \(f(1)=a\), \(f(2)=c\) is injective. The two outputs are different, while element \(b\) of the target set has no element mapping to it.

### Surjection

A function \(f:A\to B\) is **surjective** if:

\[
\forall b\in B,\quad \exists a\in A:\ f(a)=b
\]

Every element of \(B\) is the output of at least one element in \(A\). An element of \(B\) may receive inputs from multiple different elements.

For example, the function \(g:\{1,2,3\}\to\{a,b\}\) with:

\[
g(1)=a,\quad g(2)=a,\quad g(3)=b
\]

is surjective but not injective, because both 1 and 2 are mapped to \(a\).

### Bijection

A function \(f:A\to B\) is **bijective** if it is both injective and surjective. Then:

- Each element of \(A\) is paired with exactly one element of \(B\).
- Each element of \(B\) is paired with exactly one element of \(A\).

Therefore, a bijection establishes a one-to-one correspondence between the two sets.

For example, the function \(h:\{1,2,3\}\to\{a,b,c\}\) with:

\[
h(1)=a,\quad h(2)=b,\quad h(3)=c
\]

is bijective.

| Property | Can different inputs share an output? | Can target elements be unmapped? |
|---|---|---|
| Injection | No | Possibly |
| Surjection | Possibly | No |
| Bijection | No | No |

## 3. Comparing cardinalities via injections

We say that the cardinality of \(A\) is **not greater than** the cardinality of \(B\), denoted:

\[
|A|\le |B|
\]

if there exists an injection from \(A\) into \(B\).

Meaning: each element of \(A\) can be paired with a distinct element of \(B\). Set \(A\) can be placed inside \(B\), even though there may be remaining elements of \(B\) that are not paired.

For example, there is an injection:

\[
f:\{1,2\}\to\{a,b,c\}
\]

with \(f(1)=a\), \(f(2)=b\). Therefore:

\[
|\{1,2\}|\le|\{a,b,c\}|
\]

and indeed \(2<3\).

For finite sets, an injection from \(A\) to \(B\) guarantees \(|A|\le|B|\). Conversely, if \(|A|\le|B|\), we can choose enough distinct elements of \(B\) to pair with all elements of \(A\).

### Surjections can also compare finite sets

For two finite sets, if there exists a surjection \(f:A\to B\), then:

\[
|A|\ge|B|
\]

Because every element of \(B\) must be hit at least once, the source set must have at least as many elements as the target set. Multiple source elements can map to the same target element.

When dealing with infinite sets, the most commonly used definition for comparing cardinalities is injection. Surjections remain useful, but one should avoid reasoning based solely on finite-set counting intuition.

## 4. Comparing cardinalities via bijections

Two sets \(A\) and \(B\) have the **same cardinality**, denoted:

\[
|A|=|B|
\]

if there exists a bijection:

\[
f:A\to B
\]

A bijection pairs each element of \(A\) with exactly one element of \(B\), without duplication and without omission. Thus, the two sets have the same number of elements in the generalized sense, even when they are infinite.

### Example with two finite sets

Let:

\[
A=\{1,2,3\},\qquad B=\{x,y,z\}
\]

The function \(f:A\to B\) defined by:

\[
f(1)=x,\quad f(2)=y,\quad f(3)=z
\]

is bijective. Therefore \(|A|=|B|=3\).

### Bijections and inverse functions

A function \(f:A\to B\) has an inverse function \(f^{-1}:B\to A\) that is a total function if and only if \(f\) is bijective.

If \(f\) is bijective, each \(b\in B\) has a unique \(a\in A\) such that \(f(a)=b\). We define \(f^{-1}(b)=a\). Then:

\[
f^{-1}(f(a))=a,\qquad f(f^{-1}(b))=b
\]

The inverse function shows that a bijection is not only a way of pairing elements, but also allows going backward from each output to its unique corresponding input.

## 5. Cantor–Bernstein–Schröder theorem

For finite sets, if there is an injection from \(A\) into \(B\) and an injection from \(B\) into \(A\), the two sets must have the same number of elements. This result still holds for infinite sets and is stated in the **Cantor–Bernstein–Schröder theorem**:

> If there exist an injection \(f:A\to B\) and an injection \(g:B\to A\), then there exists a bijection from \(A\) to \(B\).

This can be written as:

\[
|A|\le|B|\land|B|\le|A|
\Rightarrow |A|=|B|
\]

The theorem is very useful when directly constructing a bijection is difficult, while finding two injective embeddings in both directions is easy.

### How to use the theorem

To prove that two sets have the same cardinality:

1. Find an injection \(f:A\to B\).
2. Find an injection \(g:B\to A\).
3. Verify the injectivity of both functions.
4. Apply the Cantor–Bernstein–Schröder theorem to conclude that a bijection exists.

The theorem guarantees the existence of a bijection, even if we do not necessarily write out its explicit formula.

## 6. Infinite sets and paradoxes of counting intuition

A set \(A\) is **infinite** if it does not have a finite number of elements. A notable property of an infinite set is that there can exist a bijection between that set and a proper subset of itself.

### Natural numbers and even numbers

Let:

\[
\mathbb{N}_0=\{0,1,2,3,\ldots\}
\]

and the set of non-negative even natural numbers:

\[
E=\{0,2,4,6,\ldots\}
\]

We have \(E\subsetneq\mathbb{N}_0\), since for instance \(1\notin E\). However, consider the function:

\[
f:\mathbb{N}_0\to E,\qquad f(n)=2n
\]

This function is injective because:

\[
f(m)=f(n)\Rightarrow2m=2n\Rightarrow m=n
\]

The function is also surjective onto \(E\): every non-negative even number has the form \(2n\) with \(n\in\mathbb{N}_0\). Therefore \(f\) is bijective and:

\[
|\mathbb{N}_0|=|E|
\]

This does not happen with non-empty finite sets. It shows that the intuition “a proper subset must have fewer elements” does not apply to all infinite sets.

## 7. Countable sets

A set is called **countable** if it is finite or can be placed in a bijection with \(\mathbb{N}_0\). An infinite set that has a bijection with \(\mathbb{N}_0\) is called **countably infinite**.

Equivalently, a set is at most countable if one can construct an injection from it into \(\mathbb{N}_0\).

### Integers are countably infinite

The set of integers:

\[
\mathbb{Z}=\{\ldots,-2,-1,0,1,2,\ldots\}
\]

seems “denser” than \(\mathbb{N}_0\), because it also contains negative numbers. However, we can list the integers in the order:

\[
0,-1,1,-2,2,-3,3,\ldots
\]

A concrete bijection \(f:\mathbb{Z}\to\mathbb{N}_0\) is:

\[
f(z)=
\begin{cases}
2z,&z\ge0\\
-2z-1,&z<0
\end{cases}
\]

A few values:

| \(z\) | \(f(z)\) |
|---:|---:|
| 0 | 0 |
| -1 | 1 |
| 1 | 2 |
| -2 | 3 |
| 2 | 4 |
| -3 | 5 |
| 3 | 6 |

Non-negative integers are mapped to even numbers; negative integers are mapped to odd numbers. The two image groups are disjoint and together cover all of \(\mathbb{N}_0\). Thus \(f\) is bijective and \(\mathbb{Z}\) is also countably infinite.

### Product of two countable sets

The set of pairs of natural numbers:

\[
\mathbb{N}_0\times\mathbb{N}_0
\]

is also countably infinite. The pairs can be listed along diagonals:

\[
(0,0),(0,1),(1,0),(0,2),(1,1),(2,0),\ldots
\]

Each pair appears on a diagonal \(m+n=k\), and each diagonal has only finitely many pairs. Listing sequentially by \(k=0,1,2,\ldots\) places every pair into a list indexed by natural numbers.

This example shows that a set having multiple components or coordinates does not necessarily make its cardinality larger than the set of natural numbers.

## 8. Not all infinite sets have the same cardinality

There exist infinite sets that cannot be placed in a bijection with \(\mathbb{N}_0\). Such sets are called **uncountable**.

An important result is that the set of real numbers in the interval \([0,1]\) is uncountable. The idea of Cantor's diagonal proof shows that it is impossible to list all real numbers in this interval as a list \(x_0,x_1,x_2,\ldots\).

Suppose there is a complete list and choose for each number a decimal representation that does not end with infinitely many 9s:

\[
x_0=0.d_{00}d_{01}d_{02}\ldots
\]

\[
x_1=0.d_{10}d_{11}d_{12}\ldots
\]

\[
x_2=0.d_{20}d_{21}d_{22}\ldots
\]

\[
\vdots
\]

We construct a number \(y=0.c_0c_1c_2\ldots\) by choosing:

\[
c_n=
\begin{cases}
1,&d_{nn}\ne1\\
2,&d_{nn}=1
\end{cases}
\]

The number \(y\) belongs to \([0,1]\), but differs from \(x_n\) at the \((n+1)\)-th decimal position (with list indices starting at 0). Therefore \(y\) differs from every number in the list, contradicting the assumption that the list contains all real numbers in \([0,1]\).

Hence \([0,1]\) is uncountable. This result shows that there are different levels of infinite cardinality.

## 9. How to choose a tool to compare two sets

When comparing the cardinalities of \(A\) and \(B\), one can follow this sequence:

1. **Identify the type of set:** finite, countably infinite, or unknown.
2. **To prove \(|A|\le|B|\):** construct an injection \(A\to B\).
3. **To prove \(|A|=|B|\):** construct a bijection \(A\to B\), or find injections in both directions and use the Cantor–Bernstein–Schröder theorem.
4. **To disprove a specific bijection:** find two different elements with the same image, or find a target element with no preimage.
5. **To prove a set is uncountable:** prove no complete enumeration exists, usually by a diagonal argument.
6. **Check domain and formula:** ensure the function is defined on the entire source domain and its image lies within the target codomain.

A mapping formula is only a candidate. To use it as a proof, one must verify the exact properties required by the conclusion.

## 10. Common mistakes

- **Confusing injection with bijection:** an injection does not require every target element to be used.
- **Confusing surjection with injection:** a surjection allows multiple source elements to map to the same target element.
- **Concluding two sets have the same cardinality from a single injection:** one injection only proves the direction \(|A|\le|B|\).
- **Counting elements intuitively for infinite sets:** a proper subset of an infinite set can still have the same cardinality as the original set.
- **Forgetting to check surjectivity:** a formula may be injective yet miss elements of the codomain.
- **Forgetting to check injectivity:** every target element may be reached, yet some are hit by multiple inputs.
- **Confusing codomain with range:** to prove surjectivity, one must prove the range equals the entire codomain.
- **Using a finite segment listing to prove countability:** an enumeration covering every element is needed, not just the initial elements.
- **Using the Cantor–Bernstein theorem while missing one injection direction:** injections in both directions are required.

## 11. Self-check

**Exercise 1.** What properties does the function \(f:\{1,2\}\to\{a,b,c\}\) with \(f(1)=a\), \(f(2)=c\) have?

The function is injective but not surjective, because \(a,c\) have preimages while \(b\) does not.

**Exercise 2.** What properties does the function \(g:\{1,2,3\}\to\{a,b\}\) with \(g(1)=a\), \(g(2)=a\), \(g(3)=b\) have?

The function is surjective but not injective, because every target element is hit yet 1 and 2 have the same image.

**Exercise 3.** Why does \(n\mapsto2n\) prove that \(\mathbb{N}_0\) and the set of non-negative even numbers have the same cardinality?

Because this function is injective and surjective onto the set of non-negative even numbers: each \(n\) gives a distinct even number, and every non-negative even number has the form \(2n\).

**Exercise 4.** To prove \(|A|=|B|\) using the Cantor–Bernstein–Schröder theorem, what needs to be constructed?

An injection from \(A\) to \(B\) and an injection from \(B\) to \(A\) are needed. The theorem guarantees the existence of a bijection between the two sets.

**Exercise 5.** Why can an infinite list \(x_0,x_1,\ldots\) still miss a real number in \([0,1]\)?

Because a diagonal argument can produce a number \(y\) that differs from \(x_n\) at the \((n+1)\)-th decimal place for every \(n\ge0\). Therefore \(y\) does not appear at any position in the list.

Injections help prove that one set can be embedded into another; bijections confirm that two sets have the same cardinality. When working with infinite sets, these mappings replace direct counting and make it possible to distinguish different levels of infinity through rigorous mathematical reasoning.