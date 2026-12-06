# Abelian groups and additive notation

In mathematics and computer science, we often combine values using an operation: adding quantities, composing transformations, merging vectors, or updating state. To understand when an operation can be combined flexibly, we study **groups**, an algebraic structure describing an operation that is associative, has an identity element, and in which every element has an inverse element.

When the operation is also commutative, the group is called a **commutative group** or **Abelian group**. Addition is the natural notation for many Abelian groups: integers, modular residues, vectors, and matrices of the same type. This structure explains why terms can be reordered or regrouped, why a contribution can be undone using its additive inverse, and how to model data aggregation.

## 1. Binary operations

Let \(G\) be a set. A **binary operation** on \(G\) is a mapping:

\[
\ast:G\times G\rightarrow G.
\]

For all \(a,b\in G\), the result \(a\ast b\) must belong to \(G\). This condition is called closure.

Examples:

- Addition on \(\mathbb Z\) is a binary operation because the sum of two integers is still an integer.
- Multiplication on \(\mathbb R\) is a binary operation because the product of two real numbers is still a real number.
- Division on \(\mathbb Z\) is not a binary operation on \(\mathbb Z\), because \(1/2\notin\mathbb Z\), and moreover division by 0 is undefined.

A group structure begins with a set together with a closed binary operation. Then, the operation must satisfy additional axioms.

## 2. Definition of a group

A **group** is a pair \((G,\ast)\), where \(G\) is a nonempty set and \(\ast\) is a binary operation on \(G\), satisfying four conditions:

1. **Associativity:** for all \(a,b,c\in G\),
   \[
   (a\ast b)\ast c=a\ast(b\ast c).
   \]
2. **Identity element:** there exists \(e\in G\) such that for all \(a\in G\),
   \[
   e\ast a=a\ast e=a.
   \]
3. **Inverse element:** for each \(a\in G\), there exists \(a^{-1}\in G\) such that:
   \[
   a\ast a^{-1}=a^{-1}\ast a=e.
   \]
4. **Closure:** for all \(a,b\in G\), \(a\ast b\in G\).

Closure is already included when requiring \(\ast:G\times G\rightarrow G\), yet it still needs to be checked when proving that a specific structure is a group.

A group does not require the operation to be commutative. The operation may give different results when swapping the order of two operands.

## 3. Commutative groups (Abelian groups)

A group \((G,\ast)\) is called a **commutative group** if, in addition to the four group axioms, the operation satisfies:

\[
a\ast b=b\ast a\qquad\forall a,b\in G.
\]

This condition is called commutativity.

In a commutative group, we can change the order of elements when combining them. Combined with associativity, we can change both the order and the placement of parentheses without changing the result.

For example, with integer addition:

\[
(2+5)+7=2+(5+7)=14,
\]

and:

\[
2+5=5+2.
\]

Associativity allows changing the grouping, while commutativity allows changing the order. These two properties are different and must be checked separately.

## 4. Additive notation in Abelian groups

For Abelian groups, additive notation is commonly used:

- The operation \(\ast\) is written as \(+\).
- The identity element \(e\) is written as \(0\).
- The inverse element of \(a\) is written as \(-a\).

The axioms become:

**Associativity**

\[
(a+b)+c=a+(b+c).
\]

**Additive identity**

\[
a+0=0+a=a.
\]

**Additive inverse (opposite)**

\[
a+(-a)=(-a)+a=0.
\]

**Commutativity**

\[
a+b=b+a.
\]

Additive notation does not mean the elements must be numbers. An Abelian group can consist of vectors, matrices, congruence classes, or other abstract objects. This notation emphasizes the structure of the operation.

## 5. Basic examples of Abelian groups

### 5.1. Integers with addition

The structure \((\mathbb Z,+)\) is an Abelian group:

- The sum of two integers is an integer.
- Addition is associative.
- The identity element is \(0\).
- The additive inverse of \(a\) is \(-a\).
- Addition is commutative.

Examples:

\[
8+(-8)=0,\qquad -3+3=0.
\]

Therefore \((\mathbb Z,+)\) is an Abelian group.

The structures \((\mathbb Q,+)\) and \((\mathbb R,+)\) are also Abelian groups. For every rational or real number \(a\), the additive inverse \(-a\) still belongs to the same set.

### 5.2. Even integers with addition

The set of even integers:

\[
2\mathbb Z=\{\ldots,-4,-2,0,2,4,\ldots\}
\]

together with addition is an Abelian group. The sum of two even numbers is still even, the identity element 0 is an even number, and the additive inverse of an even number is still even.

For example \(6+(-10)=-4\in2\mathbb Z\).

### 5.3. Residue classes with modular addition

For a positive integer \(n\), consider the set of congruence classes:

\[
\mathbb Z_n=\{[0],[1],\ldots,[n-1]\}.
\]

Define addition:

\[
[a]+[b]=[a+b].
\]

This operation is well-defined because if a representative is replaced by a number congruent to it, the class of the sum does not change.

We have:

- The sum of two classes is still a class in \(\mathbb Z_n\).
- Addition is associative and commutative because integer addition has these two properties.
- The identity element is \([0]\).
- The inverse of \([a]\) is \([-a]\), because \([a]+[-a]=[0]\).

Hence \((\mathbb Z_n,+)\) is an Abelian group.

**Example modulo 5:**

\[
[3]+[4]=[7]=[2].
\]

The additive inverse of \([3]\) is \([2]\), because:

\[
[3]+[2]=[5]=[0].
\]

### 5.4. Vectors with addition

Vectors in \(\mathbb R^n\) form an Abelian group under coordinate-wise addition:

\[
(x_1,\ldots,x_n)+(y_1,\ldots,y_n)
=(x_1+y_1,\ldots,x_n+y_n).
\]

The identity element is the zero vector:

\[
\mathbf 0=(0,\ldots,0),
\]

and the additive inverse of \(\mathbf x\) is:

\[
-\mathbf x=(-x_1,\ldots,-x_n).
\]

Example:

\[
(2,-1,4)+(3,5,-2)=(5,4,2).
\]

Vector addition is associative and commutative because addition on each coordinate has these two properties.

### 5.5. Matrices of the same size with addition

The set of all \(m\times n\) matrices over a field, with entrywise addition, is an Abelian group. The zero matrix serves as the identity; the additive inverse matrix is obtained by negating every entry.

The same-size condition is crucial: two matrices can only be added under this operation when their respective numbers of rows and columns are equal.

## 6. Examples that are not Abelian groups

To determine whether a structure is a group, finding a single violated axiom is enough to refute it.

### 6.1. Natural numbers with addition

If \(\mathbb N=\{0,1,2,\ldots\}\), addition is closed, associative, commutative, and has identity 0. However, the additive inverse of 3 is \(-3\), which does not belong to \(\mathbb N\). Therefore \((\mathbb N,+)\) is not a group.

It is a **commutative monoid**: it has an associative operation and an identity element, without requiring every element to have an inverse.

If natural numbers are taken to start from 1, the structure \((\{1,2,\ldots\},+)\) does not even have an identity element in the set.

### 6.2. Integers with subtraction

Subtraction is not associative:

\[
(8-3)-2=3,
\]

but:

\[
8-(3-2)=7.
\]

Therefore \((\mathbb Z,-)\) is not a group.

### 6.3. Integers with multiplication

Multiplication on \(\mathbb Z\) is closed, associative, commutative, and has identity 1. However, the element 2 has no multiplicative inverse in \(\mathbb Z\), because there is no integer \(x\) satisfying \(2x=1\). Hence \((\mathbb Z,\cdot)\) is not a group.

### 6.4. Permutation composition

The set of permutations of a finite set together with composition forms a group. With at least three elements, this group is not commutative in general.

For instance, on \(\{1,2,3\}\), the permutation swapping 1 and 2 does not commute with the permutation swapping 2 and 3: performing these two swaps in different orders can yield different results.

This example shows that a group can have full identity and inverses while still not being an Abelian group.

## 7. Properties deduced from the group axioms

From the axioms, we can prove several useful properties.

### 7.1. The identity element is unique

Suppose \(e\) and \(e'\) are both identity elements. Because \(e\) is an identity:

\[
e\ast e'=e'.
\]

Because \(e'\) is an identity:

\[
e\ast e'=e.
\]

It follows that \(e=e'\). Therefore the identity element is unique.

### 7.2. The inverse of each element is unique

Suppose \(b\) and \(c\) are both inverses of \(a\). Then:

\[
b=b\ast e
=b\ast(a\ast c)
=(b\ast a)\ast c
=e\ast c=c.
\]

We used associativity and the inverse conditions to deduce \(b=c\). Therefore each element has exactly one inverse.

### 7.3. Cancellation laws

In a group, if:

\[
a\ast b=a\ast c,
\]

then multiplying both sides on the left by \(a^{-1}\):

\[
a^{-1}\ast(a\ast b)=a^{-1}\ast(a\ast c).
\]

Using associativity and the identity, it follows that \(b=c\). This is the left cancellation law. Similarly, there is the right cancellation law.

In additive notation:

\[
a+b=a+c\Rightarrow b=c.
\]

The cancellation law is the basis for solving equations in a group.

### 7.4. Equations have a unique solution

In a group written additively, the equation:

\[
a+x=b
\]

has a unique solution:

\[
x=(-a)+b.
\]

For an Abelian group, we can also write \(x=b-a\). In a non-commutative group, the exact order must be preserved: the solution to \(a\ast x=b\) is \(x=a^{-1}\ast b\), whereas the solution to \(x\ast a=b\) is \(x=b\ast a^{-1}\).

## 8. The role of addition in Abelian groups

Addition in an Abelian group provides four important capabilities.

### 8.1. Combining multiple contributions

Associativity allows splitting a large sum into smaller groups:

\[
(a_1+a_2)+(a_3+a_4)
=a_1+(a_2+(a_3+a_4)).
\]

This is useful when aggregating data in batches, across partitions, or over multiple steps. Partial sums can be computed and then added to obtain the overall sum.

### 8.2. Order independence

Commutativity allows changing the order of terms:

\[
a+b=b+a.
\]

Therefore, when adding independent contributions, the processing order does not change the mathematical result. This is a useful property in parallel or distributed aggregation, provided the actual representation and addition preserve that property faithfully.

### 8.3. A contribution can be undone

The additive inverse allows removing a contribution that was added:

\[
(a+b)+(-b)=a.
\]

For example, a counter that adds 7 and then adds \(-7\) returns to its initial value if the domain and operation allow negative numbers.

In quantity models that only allow nonnegative numbers, it is not always possible to undo via subtraction while remaining inside the valid domain. In that case the structure may only be a monoid, or the state domain must be extended.

### 8.4. The zero element represents "no contribution"

The identity element 0 allows representing an empty batch of data or a non-contributing source:

\[
a+0=0+a=a.
\]

This helps algorithms handle the no-data case without needing to create a separate addition rule.

## 9. Repeated addition and integer multiples

In an Abelian group written additively, for \(a\in G\) and an integer \(k\), we define the integer multiple \(ka\):

- If \(k>0\), \(ka\) is the sum of \(k\) copies of \(a\).
- If \(k=0\), \(0a=0_G\), where \(0_G\) is the identity element.
- If \(k<0\), \(ka=(-k)(-a)\).

Example in \(\mathbb Z_7\):

\[
3[2]=[2]+[2]+[2]=[6].
\]

And:

\[
-[2]=[-2]=[5].
\]

Repeated addition creates a connection between groups and modular arithmetic, and is also the foundation for structures such as cyclic groups.

## 10. Cyclic groups and modular examples

A group is called **cyclic** if there exists an element \(g\) such that every element in the group is an integer multiple of \(g\) (in additive notation). The element \(g\) is called a generator.

The additive group \(\mathbb Z_n\) is cyclic, generated by \([1]\):

\[
[0],[1],[2],\ldots,[n-1]
\]

are all obtained by adding \([1]\) to itself an appropriate number of times.

Example in \(\mathbb Z_5\):

\[
[0],\ [1],\ [1]+[1]=[2],\
[3],\ [4].
\]

After adding \([1]\) 5 times, we return to \([0]\):

\[
5[1]=[5]=[0].
\]

This is the mathematical model for a cyclic counter with \(n\) states.

## 11. Abelian groups and other operations

Not every Abelian group is represented by real-number addition.

- **XOR on fixed-length bit strings:** the identity element is the all-zeros string; each string is its own inverse because \(x\oplus x=0\). XOR is associative and commutative, so it forms an Abelian group.
- **Nonzero real numbers with multiplication:** \((\mathbb R\setminus\{0\},\cdot)\) is an Abelian group. The identity is 1, and the inverse of \(a\) is \(1/a\).
- **Integers coprime to modulus \(n\):** the set of classes having representatives coprime to \(n\), under multiplication modulo \(n\), forms an Abelian group. Each element has a multiplicative inverse modulo \(n\).

These examples show that "Abelian group" describes an axiomatic structure, while addition is simply a common notation.

## 12. Applications in computer science

### 12.1. Batch data aggregation

Suppose each data partition produces a local sum. If addition is associative and commutative, partitions can be processed in any order and their results merged. The identity element handles empty partitions; the additive inverse can support correcting or removing a contribution.

This is why data processing systems often require aggregation operations to be associative. Commutativity makes merge ordering more flexible. However, floating-point numbers have rounding errors, so machine addition may not be strictly associative like addition on \(\mathbb R\).

### 12.2. Cyclic counters

A counter with \(n\) states can use the additive group \(\mathbb Z_n\). On each increment, \([1]\) is added to the state; when passing the last state, it wraps around to \([0]\).

This appears in ring buffer indices, round-robin schedules, packet counters, and modular sequence numbers.

### 12.3. XOR and bit checks

XOR on bit strings can be used to combine bit masks or compute parity. Because \(x\oplus x=0\), applying the same XOR mask twice restores the original string:

\[
(x\oplus k)\oplus k=x.
\]

This property explains why certain bit transformations are self-inverting. XOR does not by itself create a secure cryptosystem; cryptographic security requires separate components and analysis.

### 12.4. Correcting contributions

In a system that records the total count of events, if an event was added to the total but is later determined to be invalid, its additive inverse can be added to make a correction. This approach must ensure that the event is applied and undone exactly once, and that intermediate states remain valid.

## 13. Procedure for checking an Abelian group

When given a set \(G\) and an operation \(\ast\), check in sequence:

1. **Check the domain:** is \(G\) nonempty and is the operation defined for every pair of elements?
2. **Check closure:** does the result of any two elements still belong to \(G\)?
3. **Check associativity:** prove \((a\ast b)\ast c=a\ast(b\ast c)\) for every triple.
4. **Find the identity:** determine \(e\) such that \(e\ast a=a\ast e=a\).
5. **Find inverses:** for each \(a\), find an element \(a^{-1}\) such that composition on both sides gives \(e\).
6. **Check commutativity:** prove \(a\ast b=b\ast a\) for every pair.

If any step fails, the structure is not a group or not an Abelian group. For a finite set, a Cayley table can be constructed to check the operation results, but associativity still must be checked or deduced from a known structure.

## 14. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Checking only commutativity and concluding it is a group | Associativity, identity, inverses, and closure are also needed | Check all four group axioms before checking commutativity |
| Confusing associativity with commutativity | Changing grouping differs from changing order | Write the two equalities separately |
| Assuming every additive operation forms a group | The set may lack additive inverses or an identity element | Check the domain and additive inverses |
| Using natural numbers as an additive group | Positive numbers lack additive inverses in the set | Extend to integers or identify the monoid structure |
| Assuming subtraction is associative | \((a-b)-c\) generally differs from \(a-(b-c)\) | Test a triple of values or prove algebraically |
| Forgetting that inverses must belong to \(G\) | An inverse outside the set does not satisfy the axiom | Check closure of additive inverses as well |
| Treating all groups as commutative | Permutation composition can be non-commutative | Distinguish general groups from Abelian groups |
| Ignoring real-number errors in programs | Floating-point addition may not be strictly associative | Analyze the numerical model and rounding errors |

## 15. Self-check exercises

**Question 1.** State the four axioms of a group and the additional condition for a group to be Abelian.

**Question 2.** Prove that \((\mathbb Z,+)\) is an Abelian group.

**Question 3.** Why is \((\mathbb N,+)\), with \(\mathbb N=\{0,1,2,\ldots\}\), not a group?

**Question 4.** Determine the identity element and the additive inverse of \([4]\) in \(\mathbb Z_9\).

**Question 5.** Does addition of matrices of the same size form an Abelian group? State the identity element and additive inverse.

**Question 6.** Explain why permutation composition forms a group but is not commutative in general.

**Question 7.** Why are associativity and commutativity useful when aggregating data from multiple partitions?

### Suggested answers

1. Closure, associativity, existence of identity, every element has an inverse; an Abelian group also requires \(a\ast b=b\ast a\).
2. The sum of integers is an integer; addition is associative and commutative; the identity is 0; the inverse of \(a\) is \(-a\).
3. The number 3 has no additive inverse in \(\mathbb N\), because \(-3\notin\mathbb N\).
4. The identity is \([0]\); the inverse of \([4]\) is \([5]\), because \([4]+[5]=[9]=[0]\).
5. Yes. The identity is the zero matrix of the same size; the additive inverse is obtained by negating each entry.
6. Permutations have associative composition, have the identity permutation, and each permutation has an inverse permutation. Two different swaps can give different results when composed in reverse order.
7. Associativity allows grouping local results; commutativity allows changing the processing order; the identity handles empty partitions. The additive inverse can support correcting contributions.

## Conclusion

An Abelian group is a nonempty set together with a binary operation that is closed, associative, has an identity element, has inverses for all elements, and additionally satisfies commutativity. When additive notation is used, the identity element is written as 0 and the inverse of \(a\) is \(-a\). Integers, modular residue classes, vectors, and matrices with addition are typical examples. The Abelian group structure explains how to combine, reorder, include a neutral element, and undo contributions; this is a useful foundation when modeling aggregations and state in computer science.
