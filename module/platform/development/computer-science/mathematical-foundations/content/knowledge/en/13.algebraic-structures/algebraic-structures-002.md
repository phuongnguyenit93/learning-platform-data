# Semigroups, monoids, and identity elements

In many problems, we need to combine multiple values using the same operation: adding numbers, concatenating strings, joining lists, multiplying matrices, or taking the union of sets. When the combination is associative, we can change how parentheses are placed without changing the result. If the operation also has a neutral value that leaves any value unchanged when combined with it, the resulting structure is called a **monoid**. If it only has associativity without requiring a neutral element, we have a **semigroup**.

Semigroups and monoids are fundamental algebraic structures. They help describe data-combining operations precisely and form the foundation for result aggregation, parallel processing, string concatenation, set union, function composition, and many structures in computer science.

## 1. Binary operations and closure

### 1.1. Binary operation

Given a set \(S\). A **binary operation** on \(S\) is a function:

\[
\star:S\times S\rightarrow S.
\]

For each pair of elements \(a,b\in S\), the operation assigns a unique element \(a\star b\in S\).

Examples:

- Addition on integers: \(+:\mathbb{Z}\times\mathbb{Z}\rightarrow\mathbb{Z}\).
- Multiplication on real numbers: \(\cdot:\mathbb{R}\times\mathbb{R}\rightarrow\mathbb{R}\).
- String concatenation on the set of strings: \(\mathbin{\|}:S\times S\rightarrow S\).
- Union on the power set: \(\cup:\mathcal{P}(U)\times\mathcal{P}(U)\rightarrow\mathcal{P}(U)\).

A binary operation must determine a result for every pair of inputs in the chosen domain, and the result must remain inside that same set.

### 1.2. Closure

A set \(S\) is **closed under** the operation \(\star\) if:

\[
\forall a,b\in S,\quad a\star b\in S.
\]

Examples:

- Integers are closed under addition because the sum of two integers is always an integer.
- Integers are not closed under ordinary division, because \(1/2\notin\mathbb{Z}\).
- Finite strings over an alphabet \(\Sigma\) are closed under concatenation because concatenating two finite strings still produces a finite string.

Closure is a necessary condition for \(\star\) to genuinely be a binary operation on \(S\). If a result can lie outside \(S\), we must change the underlying set or change the operation.

### 1.3. An operation can have different properties

An operation may or may not have the following properties:

- **Commutativity:** \(a\star b=b\star a\).
- **Associativity:** \((a\star b)\star c=a\star(b\star c)\).
- **Having an identity element:** there exists \(e\) such that \(e\star a=a\star e=a\).
- **Having an absorbing element:** there exists \(z\) such that \(z\star a=a\star z=z\).
- **Idempotence:** \(a\star a=a\).

These properties are largely independent. For example, square matrix multiplication is associative and has an identity element, but in general is not commutative. String concatenation is associative, but not commutative.

## 2. Associativity

### 2.1. Definition

A binary operation \(\star\) on \(S\) is **associative** if for all \(a,b,c\in S\):

\[
\boxed{(a\star b)\star c=a\star(b\star c).}
\]

Associativity allows changing where parentheses are placed when combining multiple elements while keeping the order of the elements unchanged.

Example with addition:

\[
(2+3)+4=2+(3+4)=9.
\]

Example with multiplication:

\[
(2\cdot3)\cdot4=2\cdot(3\cdot4)=24.
\]

### 2.2. Associativity differs from commutativity

Associativity changes how parentheses are placed, whereas commutativity changes the order of operands.

With string concatenation:

\[
(\text{"ab"}\mathbin{\|}\text{"c"})\mathbin{\|}\text{"d"}
=\text{"ab"}\mathbin{\|}(\text{"c"}\mathbin{\|}\text{"d"})
=\text{"abcd"}.
\]

String concatenation is associative, but not commutative:

\[
\text{"ab"}\mathbin{\|}\text{"cd"}
\ne
\text{"cd"}\mathbin{\|}\text{"ab"}.
\]

Therefore, associativity allows changing the grouping, but does not allow arbitrarily swapping the order.

### 2.3. Examples of non-associative operations

Subtraction on integers is not associative:

\[
(8-3)-2=3,
\]

while:

\[
8-(3-2)=7.
\]

Two different parenthesizations yield different results, so subtraction is not associative.

Division is also not associative. Therefore, when evaluating expressions containing subtraction or division, the order of execution and parentheses matter.

### 2.4. Why is associativity useful?

If an operation is associative, we can split a sequence into groups, compute the result of each group, and then combine the group results. For example:

\[
(((a\star b)\star c)\star d)
=(a\star b)\star(c\star d).
\]

This supports:

- Aggregating data from multiple parts.
- Computing sums in batches.
- Splitting work into parallel tasks.
- Building expression trees or reduction trees.

If the operation is not associative, changing the grouping can change the result, so a batching optimization could make the program incorrect.

## 3. Semigroups

### 3.1. Definition

A **semigroup** is a nonempty set \(S\) together with a binary operation \(\star\) on \(S\) satisfying associativity:

\[
\forall a,b,c\in S,\quad
(a\star b)\star c=a\star(b\star c).
\]

We usually denote this structure by \((S,\star)\).

A semigroup only requires:

1. The operation has a defined result for every pair of elements.
2. The result still belongs to \(S\).
3. The operation is associative.

A semigroup is not required to have an identity element, is not required to be commutative, and is not required to have inverses.

### 3.2. Examples of semigroups

**Positive integers with addition**

\[
(\mathbb{N}^{+},+),\qquad
\mathbb{N}^{+}=\{1,2,3,\ldots\}.
\]

The sum of two positive integers is still a positive integer and addition is associative. However, the additive identity would have to be 0, and \(0\notin\mathbb{N}^{+}\). Therefore, this structure is a semigroup but not a monoid.

**Nonempty strings with concatenation**

Let \(\Sigma^{+}\) be the set of nonempty strings over a nonempty alphabet \(\Sigma\). Concatenating two nonempty strings produces a nonempty string and is associative. The empty string is not in \(\Sigma^{+}\), so the structure has no identity element.

**Square matrices**

The set of all \(n\times n\) square matrices with \(n\geq1\) over a field, with matrix multiplication, forms a semigroup because multiplication is closed and associative. In fact, this structure also has the identity matrix, so it is a monoid.

### 3.3. Examples that are not semigroups

The set of integers with subtraction does not form a semigroup because subtraction is not associative.

The set of integers with division also does not form a semigroup: besides division not being associative, division by 0 is undefined.

When checking whether a structure is a semigroup, both closure and associativity must be checked. Having only one of the two conditions is not enough.

## 4. Identity elements

### 4.1. Definition of a two-sided identity element

Given a binary operation \(\star\) on a set \(S\). An element \(e\in S\) is called an **identity element** (neutral element) if:

\[
\boxed{\forall a\in S,\quad
e\star a=a\star e=a.}
\]

This includes both conditions:

- Left identity: \(e\star a=a\).
- Right identity: \(a\star e=a\).

An element satisfying only one of the two conditions is not enough to be an identity element under the standard definition of a monoid.

### 4.2. Examples of identity elements

| Set and operation | Identity element \(e\) | Reason |
|---|---|---|
| \((\mathbb{Z},+)\) | \(0\) | \(0+a=a+0=a\) |
| \((\mathbb{Z},\cdot)\) | \(1\) | \(1\cdot a=a\cdot1=a\) |
| \((\Sigma^*,\mathbin{\|})\) | \(\varepsilon\) | Concatenating the empty string does not change the string |
| \((\mathcal{P}(U),\cup)\) | \(\varnothing\) | \(A\cup\varnothing=\varnothing\cup A=A\) |
| \((\mathcal{P}(U),\cap)\) | \(U\) | \(A\cap U=U\cap A=A\) |
| Functions \(A\rightarrow A\) with composition | \(\operatorname{id}_A\) | Composing with the identity function leaves the function unchanged |
| Square matrices of order \(n\) with multiplication | \(I_n\) | \(I_nA=AI_n=A\) |

Here \(\Sigma^*\) is the set of all finite strings, including the empty string \(\varepsilon\).

### 4.3. The identity element is unique

If an operation has an identity element, then that element is unique.

**Proof.** Suppose both \(e\) and \(e'\) are identity elements. Because \(e\) is a left identity and \(e'\) is a right identity:

\[
e\star e'=e'.
\]

On the other hand, because \(e'\) is a left identity and \(e\) is a right identity:

\[
e\star e'=e.
\]

It follows that:

\[
e=e'.
\]

Hence the identity element, if it exists, is unique.

### 4.4. Left and right identity elements

A structure can have left or right identity elements without having a two-sided identity.

For example, on the set \(S=\{a,b\}\), define:

\[
x\star y=x.
\]

For every \(x\in S\), we have \(x\star e=x\) for any \(e\in S\), so every element is a right identity. However, \(e\star x=e\), which does not equal \(x\) for all \(x\), so there is no left identity if \(S\) has more than one element.

This explains why the definition of a monoid requires a two-sided identity element.

### 4.5. Identity element vs. absorbing element

An identity element leaves the other element unchanged:

\[
e\star a=a\star e=a.
\]

An absorbing element always makes the result equal to itself:

\[
z\star a=a\star z=z.
\]

For example, in integer multiplication:

- \(1\) is the identity element.
- \(0\) is the absorbing element.

These two roles are different. On the set of integers, \(0\ne1\).

## 5. Monoids

### 5.1. Definition

A **monoid** is a nonempty set \(M\) and a binary operation \(\star\) on \(M\) satisfying:

1. **Closure:** \(a\star b\in M\) for all \(a,b\in M\).
2. **Associativity:** \((a\star b)\star c=a\star(b\star c)\) for all \(a,b,c\in M\).
3. **Identity element:** there exists \(e\in M\) such that \(e\star a=a\star e=a\) for all \(a\in M\).

We denote a monoid by \((M,\star,e)\), where \(e\) is the unique identity element.

Every monoid is a semigroup. A semigroup with a two-sided identity element is a monoid.

### 5.2. Arithmetic monoid examples

**Nonnegative natural numbers with addition**

\[
(\mathbb{N}_0,+,0),\qquad
\mathbb{N}_0=\{0,1,2,\ldots\}.
\]

Addition is closed and associative; 0 is the identity element. Therefore this is a monoid.

**Integers with multiplication**

\[
(\mathbb{Z},\cdot,1).
\]

Multiplication is closed and associative; 1 is the identity element. The number 0 is an absorbing element, not an identity.

### 5.3. String monoid

Let \(\Sigma\) be an alphabet. The set \(\Sigma^*\) consists of all finite strings over \(\Sigma\), including the empty string \(\varepsilon\).

With string concatenation:

\[
(xy)z=x(yz)
\]

and:

\[
\varepsilon x=x\varepsilon=x.
\]

Therefore:

\[
(\Sigma^*,\mathbin{\|},\varepsilon)
\]

is a monoid.

Example:

\[
(\text{"ab"}\mathbin{\|}\text{"c"})\mathbin{\|}\varepsilon
=\text{"abc"}.
\]

The string monoid is used in text processing, compilers, protocols, and message construction.

### 5.4. Function monoid

Given a set \(A\), consider the set of all functions from \(A\) to itself:

\[
\operatorname{End}(A)=\{f\mid f:A\rightarrow A\}.
\]

The operation is function composition:

\[
(f\circ g)(x)=f(g(x)).
\]

Function composition is associative:

\[
(f\circ g)\circ h=f\circ(g\circ h).
\]

The identity function:

\[
\operatorname{id}_A(x)=x
\]

is the identity element because:

\[
\operatorname{id}_A\circ f
=f\circ\operatorname{id}_A=f.
\]

Therefore \((\operatorname{End}(A),\circ,\operatorname{id}_A)\) is a monoid. Function composition is not commutative in general.

### 5.5. Matrix monoid

The set of square matrices of order \(n\) over a field forms a monoid under matrix multiplication:

\[
(M_n(F),\cdot,I_n).
\]

Matrix multiplication is associative, and the identity matrix \(I_n\) satisfies:

\[
I_nA=AI_n=A.
\]

For \(n\geq2\), matrix multiplication is not commutative in general: it is possible to have \(AB\ne BA\). A monoid does not require commutativity.

## 6. Comparing semigroups and monoids

| Feature | Semigroup | Monoid |
|---|---|---|
| Underlying set | Nonempty | Nonempty |
| Binary operation and closure | Yes | Yes |
| Associativity | Required | Required |
| Two-sided identity element | Not required | Required |
| Commutativity | Not required | Not required |
| Inverse for every element | Not required | Not required |

Examples:

- \((\mathbb{N}^{+},+)\) is a semigroup without an identity in the set.
- \((\mathbb{N}_0,+,0)\) is a monoid.
- \((\Sigma^+,\mathbin{\|})\) is a semigroup.
- \((\Sigma^*,\mathbin{\|},\varepsilon)\) is a monoid.

Adding an identity element to the underlying set can turn a semigroup into a monoid while preserving the original combination rule on the old elements.

## 7. Powers in semigroups and monoids

### 7.1. Powers in a semigroup

For an element \(a\) of a semigroup, define positive powers:

\[
a^1=a,\qquad a^{n+1}=a^n\star a.
\]

By associativity, we have:

\[
a^m\star a^n=a^{m+n}
\]

for positive integers \(m,n\).

This notation does not necessarily denote arithmetic multiplication. It represents combining \(a\) with itself multiple times using the operation \(\star\).

### 7.2. Powers in a monoid

In a monoid, we also have the zero-th power:

\[
a^0=e.
\]

Since \(e\) is the identity element:

\[
a^0\star a=a\star a^0=a.
\]

For \(m,n\in\mathbb{N}_0\):

\[
a^m\star a^n=a^{m+n}.
\]

The identity element makes it possible to define the result for the case of zero combinations.

### 7.3. Empty product

In a monoid, the product of an empty sequence of elements is defined to be the identity element:

\[
\prod_{i\in\varnothing}a_i=e.
\]

Examples:

- The empty sum equals 0 in the additive monoid.
- The empty product equals 1 in the multiplicative monoid.
- Concatenating an empty list of strings produces the empty string.
- The union of an empty family of sets equals the empty set.

This convention makes formulas and data-aggregation algorithms work uniformly even when the input is empty.

## 8. Properties not assumed by default in a monoid

A monoid has a basic structure, but does not automatically possess all other algebraic properties.

### 8.1. Not necessarily commutative

A monoid does not necessarily satisfy:

\[
a\star b=b\star a.
\]

For instance, string concatenation and matrix multiplication can both be non-commutative. If data order matters, the order must not be reversed when combining.

### 8.2. Not necessarily having inverses

An element \(b\) is a two-sided inverse of \(a\) if:

\[
a\star b=b\star a=e.
\]

A monoid does not require every element to have an inverse. For example, in the monoid of integers with multiplication, the number 2 has no inverse in \(\mathbb{Z}\).

An algebraic structure with an associative operation, an identity element, and every element having a two-sided inverse is called a **group**. A group is a stronger structure than a monoid.

### 8.3. Not necessarily having cancellation

Left cancellation has the form:

\[
a\star b=a\star c\Rightarrow b=c.
\]

Right cancellation has the form:

\[
b\star a=c\star a\Rightarrow b=c.
\]

A monoid is not required to have cancellation. In the monoid of integers with multiplication:

\[
0\cdot2=0\cdot3,
\]

but \(2\ne3\). Thus the factor 0 cannot be cancelled.

### 8.4. Not necessarily idempotent

An operation is idempotent if:

\[
a\star a=a
\]

for all \(a\). Set union and set intersection are idempotent:

\[
A\cup A=A,\qquad A\cap A=A.
\]

Integer addition is not idempotent in general, because \(a+a\ne a\) when \(a\ne0\).

## 9. Subsemigroups and submonoids

### 9.1. Subsemigroup

A nonempty subset \(T\subseteq S\) is a **subsemigroup** if it is closed under the operation of \(S\):

\[
\forall a,b\in T,\quad a\star b\in T.
\]

Associativity is inherited from the semigroup \(S\), so it does not need to be proved again if the operation on \(T\) is simply the restriction of the operation from \(S\).

For example, the set of positive integers is a subsemigroup of \((\mathbb{Z},+)\).

### 9.2. Submonoid

A subset \(N\subseteq M\) is a **submonoid** if:

1. \(N\) is nonempty.
2. \(N\) is closed under the operation of \(M\).
3. \(N\) contains the identity element \(e\) of \(M\).

Then the operation restricted to \(N\) remains associative and \(e\) remains the identity.

For example, the set of even integers:

\[
2\mathbb{Z}=\{\ldots,-4,-2,0,2,4,\ldots\}
\]

is a submonoid of \((\mathbb{Z},+,0)\), because the sum of two even numbers is still even and the set contains 0.

The set of positive integers is not a submonoid of \((\mathbb{Z},+,0)\), because it does not contain the identity element 0.

## 10. Monoid homomorphisms

### 10.1. Preserving the operation

Given two monoids \((M,\star,e_M)\) and \((N,\diamond,e_N)\). A function:

\[
\varphi:M\rightarrow N
\]

is a **monoid homomorphism** if:

\[
\varphi(a\star b)=\varphi(a)\diamond\varphi(b)
\]

for all \(a,b\in M\), and at the same time:

\[
\varphi(e_M)=e_N.
\]

The first condition preserves how two elements are combined. The second condition preserves the identity element.

### 10.2. Example

Consider the function:

\[
\varphi:\mathbb{Z}\rightarrow\mathbb{Z},\qquad
\varphi(n)=2n.
\]

With addition:

\[
\varphi(a+b)=2(a+b)=2a+2b
=\varphi(a)+\varphi(b).
\]

In addition:

\[
\varphi(0)=0.
\]

Therefore \(\varphi\) is a homomorphism from the monoid \((\mathbb{Z},+,0)\) to itself.

Homomorphisms allow transforming one structure into another representation while preserving combination and identity. In software, this idea supports data representation conversion, result mapping, and consistency checking between aggregations.

## 11. Applications in computer science

### 11.1. Data aggregation and the reduce operation

A reduce operation combines multiple values using the same operation. If the operation is associative, we can group data into batches, compute the result of each batch, and then combine the batch results.

With a monoid \((M,\star,e)\), the aggregation can handle even an empty list:

    result = e
    for value in input_values:
        result = result ⋆ value
    return result

If the input list is empty, the result is still defined as \(e\). If the operation is associative, the list can be split into segments and the segment results combined in the original order.

### 11.2. Parallel processing and MapReduce

Suppose we need to sum a large dataset. We split the data into multiple parts:

\[
S_1,S_2,\ldots,S_k.
\]

Each part is summed independently, and then the partial sums are added:

\[
\sum S=\left(\sum S_1\right)+\cdots+\left(\sum S_k\right).
\]

Addition is associative and has identity 0, so grouping does not change the mathematical result.

In MapReduce and distributed processing systems, aggregation operations should be designed as monoids whenever possible. Associativity supports tree-based reduction; the identity element defines the result for an empty partition.

If the operation is not commutative, the system must still preserve operand order when combining segments. Associativity does not permit arbitrarily reordering data.

### 11.3. String concatenation and output construction

Strings with concatenation form a monoid:

\[
(\Sigma^*,\mathbin{\|},\varepsilon).
\]

This allows constructing output from multiple text fragments. Each component can be generated separately and then concatenated in the proper order. The empty string is the neutral result when a component produces no content.

### 11.4. Set union and deduplication

Under union:

\[
(\mathcal{P}(U),\cup,\varnothing)
\]

is a commutative and idempotent monoid. When taking the union of multiple result sets, the grouping order does not affect the result, and adding an element that is already present does not change the set.

Idempotence is useful when multiple processing branches can detect the same event: taking the union of result sets automatically deduplicates.

### 11.5. Composition of transformations

State transformations can be represented by functions \(f:A\rightarrow A\). Function composition forms a monoid with the identity function as the identity element.

For example, a sequence of update operations can be represented by:

\[
f_3\circ f_2\circ f_1.
\]

Associativity allows grouping segments of operations, while the identity function represents a segment that makes no changes.

### 11.6. Analyzing the design of an aggregation

When designing a data aggregation operation, answer:

- Is the value set closed under the aggregation operation?
- Is the aggregation operation associative?
- Is there a neutral value for the case of no data?
- Does the input order need to be preserved?
- Is the aggregation commutative or idempotent, if the algorithm wants to reorder or eliminate duplicates?

These questions help determine whether the structure at hand is a semigroup, a monoid, or a structure with stronger properties.

## 12. Procedure for checking a structure

To determine whether \((S,\star)\) is a semigroup or a monoid, one can proceed in order:

1. **Identify the set \(S\):** explicitly state valid elements and domain conventions.
2. **Identify the operation:** describe the result \(a\star b\) for any two inputs.
3. **Check closure:** prove that the result always belongs to \(S\).
4. **Check associativity:** take arbitrary \(a,b,c\in S\) and prove that both parenthesizations are equal.
5. **Find the identity element:** simultaneously solve \(e\star a=a\) and \(a\star e=a\) for all \(a\in S\).
6. **Conclude:** if closed and associative, it is a semigroup; if it also has a two-sided identity, it is a monoid.
7. **Check additional properties when needed:** commutativity, inverses, cancellation, or idempotence are not assumed by default.

To disprove associativity, it suffices to find one triple \(a,b,c\) that makes the two sides different. To disprove the existence of an identity, one must prove that no element satisfies both identity conditions for all elements of the set.

## 13. Common mistakes

- **Forgetting closure:** a formula may look reasonable, yet the result can lie outside the underlying set.
- **Confusing associativity with commutativity:** associativity changes parentheses; commutativity changes operand order.
- **Checking only one side of the identity:** an identity must satisfy both \(e\star a=a\) and \(a\star e=a\).
- **Assuming the identity is always 0 or 1:** the identity value depends on the set and operation; for string concatenation it is the empty string, for set union it is the empty set.
- **Confusing the identity with an absorbing element:** the identity leaves elements unchanged, whereas an absorbing element forces the result to equal itself.
- **Assuming every semigroup is a monoid:** a semigroup does not require an identity.
- **Assuming a monoid must be commutative:** string concatenation and matrix multiplication are non-commutative examples.
- **Assuming a monoid has inverses:** inverses for all elements are an additional requirement to have a group.
- **Using parallel reduction for a non-associative operation:** changing the grouping can alter the result.
- **Ignoring empty inputs:** if an algorithm can receive an empty list, an identity value is needed to define a consistent aggregation result.

## 14. Self-check

1. What is a binary operation on a set \(S\)?
2. How do closure and associativity differ?
3. Write the definition of a semigroup using notation.
4. Write the condition for \(e\) to be a two-sided identity element.
5. Why is the identity element of an operation unique if it exists?
6. Explain why \((\mathbb{N}^{+},+)\) is a semigroup but not a monoid.
7. Why is \((\Sigma^*,\mathbin{\|},\varepsilon)\) a monoid?
8. Distinguish the identity element and the absorbing element in integer multiplication.
9. Is a monoid required to be commutative or to have inverses?
10. Why is associativity useful for parallel processing?
11. How is the empty product defined in a monoid?
12. What conditions must a submonoid satisfy?

**Suggested answers:**

1. It is a function \(\star:S\times S\rightarrow S\), assigning each pair of elements an element of \(S\).
2. Closure requires the result to belong to the set; associativity requires \((a\star b)\star c=a\star(b\star c)\).
3. A nonempty set with a closed and associative binary operation.
4. \(e\star a=a\star e=a\) for all \(a\in S\).
5. If \(e,e'\) are both identities, then \(e=e\star e'=e'\).
6. Addition is closed and associative on positive integers, but the identity 0 does not belong to the set.
7. String concatenation is closed, associative, and the empty string \(\varepsilon\) is a two-sided identity.
8. \(1\) is the identity because \(1a=a1=a\); \(0\) is absorbing because \(0a=a0=0\).
9. No. A monoid is not required to be commutative or to have inverses.
10. Because data can be grouped into batches, each batch computed, and the results combined without changing operand order.
11. It is the identity element \(e\).
12. A nonempty subset closed under the operation and containing the identity of the parent monoid.

## 15. Connection to subsequent topics

Semigroups describe combination operations that are closed and associative; monoids add an identity element to handle the case of zero operands as well. These structures explain why many aggregations in computer science can be grouped, batched, or processed in parallel.

When a monoid additionally has inverses for all elements, we obtain a group. When the operation is also commutative, idempotent, or has a compatible order structure, we can study even stronger algebraic properties. Always begin by identifying the underlying set, operation, closure, associativity, and identity element before using theorems or optimizations based on that structure.
