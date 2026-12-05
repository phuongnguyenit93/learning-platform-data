# Associativity, identity elements, and operation folding

In **Computer Science Mathematical Foundations**, many computations are performed over a sequence of values: summing a list of numbers, concatenating text segments, multiplying matrices, or combining results from multiple machines. To split a large computation into smaller parts and then combine the results, we need to know whether changing how parentheses are placed changes the result. Two key concepts for answering this question are **associativity** and **identity element**.

Associativity allows changing how operations are grouped while keeping the order of operands unchanged. An identity element is a value that leaves any element unchanged when combined with it. When a set has an associative binary operation and an identity element, we obtain a **monoid**. This structure appears in data aggregation, parallel processing, string concatenation, matrix operations, and many programming APIs.

## 1. Binary operations on a set

A **binary operation** on a set \(S\) is a rule that takes two elements of \(S\) and returns an element also belonging to \(S\). Written as:

\[
*:S\times S\rightarrow S.
\]

For \(a,b\in S\), the result of the operation is denoted \(a*b\).

The condition that the result still belongs to \(S\) is called **closure**. This is the foundational condition for being able to repeat the operation on the same set.

### Examples of binary operations

- Addition on integers: \(+: \mathbb{Z}\times\mathbb{Z}\rightarrow\mathbb{Z}\).
- Multiplication on real numbers: \(\cdot:\mathbb{R}\times\mathbb{R}\rightarrow\mathbb{R}\).
- String concatenation: if \(S\) is the set of all strings over an alphabet, concatenating two strings still produces a string belonging to \(S\).
- Multiplication of square matrices of the same size: the product of two \(n\times n\) matrices is still an \(n\times n\) matrix.

A rule may fail to be a binary operation on the set under consideration if the result sometimes leaves the set. For instance, subtraction on nonnegative natural numbers is not closed: \(3-5=-2\) does not belong to \(\mathbb{N}_0\). Therefore, before examining associativity or identity elements, one must determine whether the set and operation are closed.

## 2. Associativity

A binary operation \(*\) on \(S\) has **associativity** if for all \(a,b,c\in S\):

\[
(a*b)*c=a*(b*c).
\]

Both sides use the same three operands in the same order; the only difference is how parentheses are placed. If the equality holds for every triple of elements in the set, the operation is associative.

Associativity allows us to group a sequence of operations in multiple ways without changing the result. For example, with addition:

\[
(2+3)+4=2+(3+4)=9.
\]

Because addition on integers is associative, we can compute sums in convenient groups.

### Example: addition and multiplication

On \(\mathbb{Z}\), addition is associative:

\[
(a+b)+c=a+(b+c).
\]

Multiplication is also associative:

\[
(ab)c=a(bc).
\]

We can verify this by expanding both sides:

\[
(ab)c=abc=a(bc).
\]

### Example: string concatenation

Let \(\cdot\) be string concatenation. For three strings `"Data"`, `"Base"`, `"42"`:

\[
(\text{Data}\cdot\text{Base})\cdot\text{42}
=\text{Data}\cdot(\text{Base}\cdot\text{42})
=\text{DataBase42}.
\]

Concatenating text segments is associative: the result does not depend on how the segments are grouped, as long as the order of the segments is preserved.

### Example: matrix multiplication

Multiplication of square matrices of the same size is associative:

\[
(AB)C=A(BC).
\]

Associativity allows choosing the order in which matrix multiplications are carried out to reduce computational cost. However, matrix multiplication is not commutative in general:

\[
AB\ne BA
\]

in many cases. This shows that associativity and commutativity are two distinct properties.

## 3. Non-associative operations

Not every operation is associative. With subtraction on integers:

\[
(10-5)-2=3,
\]

but:

\[
10-(5-2)=7.
\]

Because the two results differ, subtraction is not associative.

Division is also not associative. For instance:

\[
(24/6)/2=2,
\]

whereas:

\[
24/(6/2)=8.
\]

Finding just one triple that makes the two sides different suffices to prove that an operation is not associative.

### Why must we also check the set under consideration?

Algebraic properties always depend on the specific set and operation. For example, subtraction is not closed on \(\mathbb{N}_0\), so it cannot be called a binary operation on this set under the definition in section 1. On \(\mathbb{Z}\), subtraction is closed but not associative.

An operation can have different properties when the value domain or definition changes. Therefore, the statement "this operation is associative" must specify which set the operation acts on.

## 4. Associativity is not synonymous with commutativity

Two properties that are often confused:

- **Associativity:** changes where parentheses are placed while preserving operand order.
- **Commutativity:** swaps two operands without changing the result.

Commutativity is written:

\[
a*b=b*a.
\]

An operation can be associative without being commutative.

### Example: string concatenation

String concatenation is associative:

\[
(\text{a}\cdot\text{b})\cdot\text{c}
=\text{a}\cdot(\text{b}\cdot\text{c}).
\]

Yet it is not commutative:

\[
\text{a}\cdot\text{b}=\text{ab}
\ne
\text{ba}=\text{b}\cdot\text{a}.
\]

### Example: matrix multiplication

Matrix multiplication is associative, yet in general not commutative. When optimizing how matrix multiplications are grouped, we may change parentheses, yet we must not arbitrarily swap the order of matrices.

This point is important in parallel processing: associativity allows splitting a sequence into segments and combining results in a tree structure, yet if the operation is not commutative, the order of the segments must be preserved.

## 5. Identity elements

An element \(e\in S\) is called a **two-sided identity** of the operation \(*\) if for all \(a\in S\):

\[
e*a=a*e=a.
\]

Combining with \(e\) does not change the value of \(a\). We also call \(e\) the neutral element of the operation.

### Example: addition

On integers, the number 0 is the identity element of addition:

\[
0+a=a+0=a.
\]

### Example: multiplication

On integers, the number 1 is the identity element of multiplication:

\[
1\cdot a=a\cdot1=a.
\]

### Example: string concatenation

The empty string `""`, mathematically denoted \(\varepsilon\), is the identity element of concatenation:

\[
\varepsilon\cdot s=s\cdot\varepsilon=s.
\]

### Example: matrix multiplication

For \(n\times n\) square matrices, the identity matrix \(I_n\) satisfies:

\[
I_nA=AI_n=A.
\]

The identity matrix has entries equal to 1 on the main diagonal and 0 elsewhere.

### Table of examples

| Set and operation | Identity element |
|---|---|
| \(\mathbb{Z}\) with addition | \(0\) |
| \(\mathbb{Z}\) with multiplication | \(1\) |
| Strings with concatenation | Empty string |
| \(n\times n\) square matrices with multiplication | Identity matrix \(I_n\) |
| Functions from \(X\) to \(X\) with composition | Identity function \(id_X\) |

## 6. Left identity, right identity, and two-sided identity

Sometimes an element preserves values only when placed on one side:

- \(e_L\) is a **left identity** if \(e_L*a=a\) for all \(a\in S\).
- \(e_R\) is a **right identity** if \(a*e_R=a\) for all \(a\in S\).
- \(e\) is a **two-sided identity** if it is simultaneously a left identity and a right identity.

In some structures, only a one-sided identity can be found. When saying an operation has an identity element in the standard sense of the monoid definition, we require a two-sided identity.

If both a left identity \(e_L\) and a right identity \(e_R\) exist, they must be equal. Indeed:

\[
e_L*e_R=e_R
\]

because \(e_L\) is a left identity; simultaneously:

\[
e_L*e_R=e_L
\]

because \(e_R\) is a right identity. Therefore \(e_L=e_R\), and this element is a two-sided identity.

## 7. The identity element is unique

If an operation is closed and has a two-sided identity, then that identity is unique.

Suppose both \(e\) and \(e'\) are two-sided identities. Because \(e\) is a left identity:

\[
e*e'=e'.
\]

Because \(e'\) is a right identity:

\[
e*e'=e.
\]

It follows that:

\[
e=e'.
\]

Therefore, an operation cannot have two distinct two-sided identity elements. If a problem yields two distinct candidates, at least one candidate fails the identity definition across the entire set.

## 8. Associativity and identity form a monoid

A **semigroup** is a nonempty set together with a binary operation that is closed and associative.

A **monoid** is a semigroup that additionally has a two-sided identity element.

We can summarize:

| Structure | Closure | Associativity | Identity element |
|---|---:|---:|---:|
| Set with binary operation | Yes | Not required | Not required |
| Semigroup | Yes | Yes | Not required |
| Monoid | Yes | Yes | Yes |
| Group | Yes | Yes | Yes, and every element has an inverse |

A monoid is a sufficient structure to fold/group a sequence of elements and handle the empty-sequence case. Commutativity or inverses are not needed.

### Monoid examples

1. \((\mathbb{Z},+,0)\): integers with addition and identity 0.
2. \((\mathbb{N}_0,\times,1)\): nonnegative natural numbers with multiplication and identity 1.
3. \((Strings,\cdot,\varepsilon)\): strings with concatenation and the empty string \(\varepsilon\).
4. \((M_n,\times,I_n)\): \(n\times n\) square matrices with multiplication and the identity matrix.
5. \((X^X,\circ,id_X)\): set of functions from \(X\) to \(X\), with composition and the identity function.

A monoid is not necessarily a group. For instance, nonnegative integers with addition form a monoid with identity 0, yet the element 2 has no inverse in the set of nonnegative integers under addition, because there is no nonnegative integer \(x\) such that \(2+x=0\).

## 9. Why does associativity allow folding and grouping operations?

Consider a sequence of elements:

\[
a_1*a_2*\cdots*a_n.
\]

If the operation is associative, we can place parentheses in many ways without changing the order of elements and without changing the result. For example:

\[
((a*b)*c)*d
\]

has the same result as:

\[
a*(b*(c*d)).
\]

We can evaluate from left to right, from right to left, or split the sequence into small groups and combine each group's result.

With a non-associative operation, changing parentheses can alter the result. In that case, an optimizer or parallel algorithm is not allowed to arbitrarily regroup operations without additional proof.

### Empty sequence and the role of the identity

If a sequence has at least one element, we can combine the elements by associativity. If the sequence is empty, there are no operands to start the computation. In a monoid, the identity element provides the natural result for this case:

\[
\operatorname{fold}(\varnothing)=e.
\]

For example, the sum of an empty list is defined to be 0; the product of an empty list is defined to be 1; concatenating zero strings returns the empty string.

This convention is not arbitrary: it makes aggregation work uniformly on empty lists and preserves properties when splitting data into parts.

## 10. Application: reduction and data aggregation

**Reduction** is the operation of taking multiple values and combining them into one result using an operation. Examples:

- Summing elements.
- Multiplying elements.
- Concatenating text segments.
- Merging result sets.
- Combining key-value maps according to a rule.

If the combine operation is associative, data can be split into multiple groups, each group processed separately, and the group results combined further.

### Example: summing by groups

Suppose the list is:

\[
[2,3,5,7,11,13].
\]

We can split it into two groups:

\[
[2,3,5]\quad\text{and}\quad[7,11,13].
\]

Compute each group sum:

\[
s_1=2+3+5=10,
\]

\[
s_2=7+11+13=31.
\]

Then:

\[
s_1+s_2=10+31=41.
\]

Because addition is associative, the result equals the sequential sum of the whole list.

### Python example

```python
from functools import reduce
from operator import add, mul

values = [2, 3, 5, 7, 11, 13]

total = reduce(add, values, 0)
product = reduce(mul, values, 1)

empty_total = reduce(add, [], 0)
empty_product = reduce(mul, [], 1)

print(total)          # 41
print(product)        # 30030
print(empty_total)    # 0
print(empty_product)  # 1
```

The third parameter of `reduce` is the initial value, which plays the role of the identity element. Thanks to it, the function still returns the right result when the list is empty.

## 11. Associativity and parallel processing

In parallel processing, we often split the input into multiple segments, compute local results on each segment, and then combine the local results. This structure can be represented as a tree:

```mermaid
flowchart TD
    A["Dãy đầu vào"] --> B["Nhóm trái"]
    A --> C["Nhóm phải"]
    B --> D["Kết quả trái"]
    C --> E["Kết quả phải"]
    D --> F["Gộp kết quả"]
    E --> F
```

If the combine operation is associative, how groups are arranged in the tree does not change the mathematical result. The identity element allows a group with no data to still produce a result that can be combined further.

However, if the operation is not commutative, the order of segments must still be preserved. For example, string concatenation is associative but not commutative. A system can concatenate the result of the first segment before the next segment, yet must not swap the two segments if it wants to preserve the original string.

### When can the order be changed?

- **Associative only:** grouping may be changed, operand order must be preserved.
- **Both associative and commutative:** both grouping and operand order may be changed while keeping the result unchanged.
- **Not associative:** grouping must not be arbitrarily changed.

This is an important distinction when designing reduction APIs or distributed data processors. A combine function must declare or guarantee the properties on which the underlying algorithm relies.

## 12. Real-number error: machine addition is not always strictly associative

In exact real arithmetic, addition is associative. However, computers typically store floating-point real numbers with finite precision. Therefore, floating-point addition may not be strictly associative due to rounding at each step.

Illustrative example with finite precision:

\[
(10^{16}+(-10^{16}))+1=1,
\]

whereas:

\[
10^{16}+((-10^{16})+1)
\]

may evaluate to 0 in a floating-point format where the addition \((-10^{16})+1\) rounds to \(-10^{16}\).

This does not invalidate the associativity of addition on mathematical real numbers; it shows that the operation executed on floating-point representations does not obey the exact same algebraic rules. Therefore, a parallel sum may differ slightly from a sequential sum.

When high precision is needed, compensated summation algorithms, suitable decimal types, integers in the smallest unit, or a deterministic reduction order can be used. The choice depends on the system's error tolerance and performance requirements.

## 13. Example: designing a safe combine operation

Suppose a data analytics system needs to merge sets of error codes generated by multiple machines. Choose the set \(S\) to be all finite subsets of the error-code domain and the combine operation to be set union:

\[
A*B=A\cup B.
\]

Set union is associative:

\[
(A\cup B)\cup C=A\cup(B\cup C).
\]

The identity element is the empty set:

\[
A\cup\varnothing=\varnothing\cup A=A.
\]

Set union is also commutative:

\[
A\cup B=B\cup A.
\]

Therefore, the system can partition data by machine, merge results across multiple groups, and reorder group results while still obtaining the same set of error codes. Duplicate codes appear only once in the result because of set semantics.

Python example:

```python
machine_a = {"E101", "E205"}
machine_b = {"E205", "E310"}
machine_c = {"E404"}

all_errors = machine_a | machine_b | machine_c
print(all_errors)
```

Merging via set union has associativity, commutativity, and an identity element. This is a convenient structure for distributed result aggregation.

## 14. Common mistakes

| Mistake | Correct understanding |
|---|---|
| Assuming parentheses can be changed for any operation | Regrouping is only valid freely when the operation is associative on the set under consideration. |
| Confusing associativity with commutativity | Associativity changes parenthesis placement; commutativity swaps operands. |
| Assuming an identity element only needs to hold on one side | A monoid requires a two-sided identity: \(e*a=a*e=a\). |
| Ignoring closure | Results must belong to the same set for the binary operation to be defined on that set. |
| Thinking an operation can have multiple two-sided identities | If it exists, the two-sided identity is unique. |
| Assuming a monoid needs inverses for all elements | Inverses are an additional requirement of a group, not a monoid. |
| Reordering data merely because the operation is associative | If not commutative, operand order must be preserved. |
| Assuming floating-point addition is strictly associative | Finite rounding can make the result depend on grouping. |
| Not defining the result for an empty sequence | Use the identity element as the initial value for reduction when the structure is a monoid. |

## 15. Self-check

**Question 1.** What basic condition must a binary operation on a set \(S\) satisfy?

**Hint:** For all \(a,b\in S\), the result \(a*b\) must belong to \(S\); this is closure.

**Question 2.** Is subtraction on integers associative?

**Hint:** No. \((10-5)-2=3\), whereas \(10-(5-2)=7\).

**Question 3.** How does associativity differ from commutativity?

**Hint:** Associativity changes parenthesization while keeping order; commutativity swaps two operands.

**Question 4.** What is the identity element of string concatenation?

**Hint:** The empty string, because concatenating the empty string on the left or right leaves the string unchanged.

**Question 5.** Why can a monoid handle an empty sequence?

**Hint:** The identity element provides the combined result for a sequence with zero elements.

**Question 6.** Can string concatenation be split into groups for parallel processing?

**Hint:** Yes, because concatenation is associative. However, the order of segments must be preserved because concatenation is not commutative.

**Question 7.** Why can a floating-point sum differ between sequential and parallel computation?

**Hint:** Rounding at each step causes addition on finite representations to no longer be strictly associative.

## 16. Connection to subsequent topics

Associativity and identity elements form the foundation of semigroups and monoids. They explain why many computations can be grouped, folded via trees, or processed in parallel. When inverse elements are added, the structure can become a group; when commutativity is added, we have a commutative monoid.

In computer science, identify the value set, operation, and closure first; then check associativity and the identity element. If you wish to reorder data, additionally check commutativity. These conditions help design reductions, data-aggregation APIs, and parallel algorithms whose results match the mathematical model.
