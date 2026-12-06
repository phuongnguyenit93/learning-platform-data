# Symmetric difference and set operations

When comparing two sets, sometimes we do not need to know the common elements or all elements appearing in at least one set. What needs to be found are the elements appearing in exactly one of the two sets. The set of such elements is called the **symmetric difference**.

Symmetric difference is closely related to union, intersection, set difference, and complement. Through transformation identities, we can convert a set expression into a form that is easier to compute, prove, or implement. In computer science, symmetric difference also corresponds to bitwise XOR, helping compare states, detect changes, and model membership-toggling operations.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. After this lesson, learners can:

- Define symmetric difference using membership conditions and using set operations.
- Compute the symmetric difference of two or more sets.
- Apply the properties of commutativity, associativity, identity element, and cancellation.
- Transform set expressions using complement, difference, union, and intersection.
- Prove set identities using the arbitrary-element method.
- Relate symmetric difference to XOR, data comparison, and bit representations of sets.

## 1. Reviewing set operations

Given two sets \(A\) and \(B\) lying within a universal set \(U\). The universal set defines the scope of elements under consideration.

Basic operations:

- **Union** \(A\cup B\): consists of elements belonging to \(A\), belonging to \(B\), or belonging to both.
- **Intersection** \(A\cap B\): consists of elements simultaneously belonging to \(A\) and \(B\).
- **Set difference** \(A\setminus B\): consists of elements belonging to \(A\) that do not belong to \(B\).
- **Complement** \(A^c\) (or \(U\setminus A\)): consists of elements belonging to \(U\) that do not belong to \(A\).

For an arbitrary element \(x\in U\), we can express the operations using conditions:

\[
\begin{aligned}
x\in A\cup B &\iff (x\in A)\lor(x\in B),\\
x\in A\cap B &\iff (x\in A)\land(x\in B),\\
x\in A\setminus B &\iff (x\in A)\land(x\notin B),\\
x\in A^c &\iff x\notin A.
\end{aligned}
\]

This element-wise expression will be the main tool for proving set identities in the following sections.

## 2. Definition of symmetric difference

The **symmetric difference** of two sets \(A\) and \(B\), denoted \(A\triangle B\), is the set consisting of elements belonging to exactly one of the two sets.

It can be written using a membership condition:

\[
x\in A\triangle B
\iff
(x\in A\land x\notin B)
\lor
(x\in B\land x\notin A).
\]

From this definition, we have the equivalent representations:

\[
\boxed{
A\triangle B
=(A\setminus B)\cup(B\setminus A)
}
\]

and:

\[
\boxed{
A\triangle B
=(A\cup B)\setminus(A\cap B)
}
\]

The first expression shows that symmetric difference is the union of the two directional differences. The second expression shows that we take all elements appearing in at least one set and then remove the elements appearing in both.

### 2.1. Direct computation example

Given:

\[
A=\{1,2,3,5\},\qquad
B=\{2,4,5,6\}.
\]

We have:

\[
A\setminus B=\{1,3\}
\]

and:

\[
B\setminus A=\{4,6\}.
\]

Therefore:

\[
A\triangle B=\{1,3,4,6\}.
\]

We can check using union and intersection:

\[
A\cup B=\{1,2,3,4,5,6\},
\]

\[
A\cap B=\{2,5\}.
\]

Hence:

\[
(A\cup B)\setminus(A\cap B)
=\{1,3,4,6\}.
\]

Both methods give the same result.

### 2.2. Membership table

For each element \(x\), assign value 1 if \(x\) belongs to the set and 0 if it does not belong to the set. Then:

| \(x\in A\) | \(x\in B\) | \(x\in A\triangle B\) | Explanation |
|---:|---:|---:|---|
| 0 | 0 | 0 | Belongs to neither set |
| 0 | 1 | 1 | Belongs only to \(B\) |
| 1 | 0 | 1 | Belongs only to \(A\) |
| 1 | 1 | 0 | Belongs to both |

Therefore, symmetric difference is true when the two membership values differ. This is precisely the truth table of the XOR operation.

## 3. Proving equivalent representations

To prove two sets are equal, we can prove they have the same elements. Specifically, for every \(x\in U\), prove:

\[
x\in X\iff x\in Y.
\]

We prove:

\[
A\triangle B=(A\cup B)\setminus(A\cap B).
\]

Take an arbitrary element \(x\in U\). Then:

\[
\begin{aligned}
x\in A\triangle B
&\iff (x\in A\land x\notin B)\\
&\qquad\lor(x\in B\land x\notin A)\\
&\iff (x\in A\lor x\in B)\\
&\qquad\land\neg(x\in A\land x\in B)\\
&\iff x\in(A\cup B)\setminus(A\cap B).
\end{aligned}
\]

Since the equivalence holds for every \(x\in U\), the two sets are equal.

One can also prove it in two directions:

1. If \(x\in A\triangle B\), then \(x\) belongs to at least one of the two sets and does not belong to their intersection. Therefore \(x\in(A\cup B)\setminus(A\cap B)\).
2. If \(x\in(A\cup B)\setminus(A\cap B)\), then \(x\) belongs to at least one set but does not belong to both at the same time. Hence \(x\) belongs to exactly one set and \(x\in A\triangle B\).

The arbitrary-element method applies to many other identities, especially when expressions contain multiple unions, intersections, differences, and complements.

## 4. Algebraic properties of symmetric difference

Symmetric difference has many properties similar to addition. These properties help simplify expressions and prove identities.

### 4.1. Commutativity

\[
\boxed{A\triangle B=B\triangle A}
\]

The order of the two sets does not affect the result, because an element belongs to exactly one of the two sets even if we swap \(A\) and \(B\).

### 4.2. Associativity

\[
\boxed{(A\triangle B)\triangle C
=A\triangle(B\triangle C)}
\]

Because the operation is associative, we can write concisely:

\[
A\triangle B\triangle C
\]

without parentheses to indicate the order of evaluation.

An element belongs to \(A\triangle B\triangle C\) when it appears in an odd number of sets among the three sets \(A,B,C\): one set or all three sets. If it appears in exactly two sets or does not appear in any set, it does not belong to the result.

### 4.3. Identity element and self-cancellation

The empty set \(\varnothing\) is the identity element:

\[
\boxed{A\triangle\varnothing=A}
\]

Because no element belongs to \(\varnothing\), an element belonging to \(A\) belongs to exactly one of the two sets \(A\) and \(\varnothing\).

Taking the symmetric difference of a set with itself cancels out:

\[
\boxed{A\triangle A=\varnothing}
\]

Every element belonging to \(A\) appears on both sides, so it does not belong to the symmetric difference.

From this:

\[
A\triangle A\triangle B
=\varnothing\triangle B
=B.
\]

This is a useful rule when simplifying expressions with repeated sets.

### 4.4. Cancellation property

If:

\[
A\triangle B=A\triangle C
\]

then:

\[
B=C.
\]

This can be proved by taking the symmetric difference of both sides with \(A\) and using associativity:

\[
\begin{aligned}
A\triangle(A\triangle B)
&=A\triangle(A\triangle C),\\
(A\triangle A)\triangle B
&=(A\triangle A)\triangle C,\\
\varnothing\triangle B
&=\varnothing\triangle C,\\
B&=C.
\end{aligned}
\]

Thus, the symmetric difference operation allows canceling the same set on both sides, similar to how addition has additive inverses.

### 4.5. Relation to complement

With universal set \(U\), we have:

\[
\boxed{A\triangle U=A^c}
\]

because an element belonging to exactly one of \(A\) and \(U\) is precisely an element belonging to \(U\) but not belonging to \(A\).

Furthermore:

\[
\boxed{A\triangle A^c=U}
\]

because every element of \(U\) belongs to exactly one of \(A\) and its complement.

When taking both complements relative to the same universal set \(U\), we also have:

\[
\boxed{A\triangle B=A^c\triangle B^c}
\]

Indeed, an element belongs to exactly one of the two sets \(A,B\) if and only if it belongs to exactly one of the two complements \(A^c,B^c\).

## 5. Transforming sets using union, intersection, difference, and complement

Set operations can be converted among one another using standard identities. When transforming, one must preserve the universal set and the order of set difference.

### 5.1. Expressing difference via intersection and complement

\[
\boxed{A\setminus B=A\cap B^c}
\]

An element belongs to \(A\setminus B\) when it belongs to \(A\) and does not belong to \(B\). That is precisely the condition for belonging to \(A\cap B^c\).

From this identity, many expressions with set difference can be converted into expressions using only intersection and complement.

Example:

\[
(A\setminus B)\cap C
=(A\cap B^c)\cap C
=A\cap C\cap B^c.
\]

### 5.2. De Morgan's laws

With complements taken relative to the same universal set \(U\):

\[
\boxed{(A\cup B)^c=A^c\cap B^c}
\]

\[
\boxed{(A\cap B)^c=A^c\cup B^c}
\]

The first law states that an element does not belong to the union when it does not belong to \(A\) and also does not belong to \(B\). The second law states that an element does not belong to the intersection \(A\cap B\) when it lacks at least one of the two conditions of belonging to \(A\) and \(B\).

These laws generalize to multiple sets:

\[
\left(\bigcup_{i=1}^{n}A_i\right)^c
=\bigcap_{i=1}^{n}A_i^c,
\]

\[
\left(\bigcap_{i=1}^{n}A_i\right)^c
=\bigcup_{i=1}^{n}A_i^c.
\]

### 5.3. Difference of a set with a union or intersection

The following identities are often used when decomposing conditions:

\[
\boxed{A\setminus(B\cup C)
=(A\setminus B)\cap(A\setminus C)}
\]

\[
\boxed{A\setminus(B\cap C)
=(A\setminus B)\cup(A\setminus C)}
\]

The first identity states that to belong to \(A\) and not belong to \(B\cup C\), an element must belong to \(A\) while belonging to neither \(B\) nor \(C\).

The second identity states that to belong to \(A\) and not belong to the intersection \(B\cap C\), an element only needs to lack at least one of the two conditions of belonging to \(B\) and \(C\).

### 5.4. Intersection distributes over symmetric difference

For all sets \(A,B,C\):

\[
\boxed{
A\cap(B\triangle C)
=(A\cap B)\triangle(A\cap C)
}
\]

Both sides consist of elements belonging to \(A\) and belonging to exactly one of \(B,C\).

This is a useful distributive property when an expression contains intersection and symmetric difference. One should not automatically replace symmetric difference with union or intersection in other expressions; one must rely on proved identities.

## 6. Transformation formulas for symmetric difference

From the definition and basic operations, we can derive several formulas.

### 6.1. Representation via intersection and complement

\[
\boxed{
A\triangle B
=(A\cap B^c)\cup(A^c\cap B)
}
\]

The two parts on the right-hand side are disjoint: one part consists of elements belonging only to \(A\), and the remaining part consists of elements belonging only to \(B\).

### 6.2. Representation via union and intersection

\[
\boxed{
A\triangle B
=(A\cup B)\cap(A\cap B)^c
}
\]

This formula is equivalent to:

\[
(A\cup B)\setminus(A\cap B).
\]

It is suitable when an expression already has union and intersection.

### 6.3. Complement of symmetric difference

\[
\boxed{
(A\triangle B)^c
=(A\cap B)\cup(A^c\cap B^c)
}
\]

An element does not belong to the symmetric difference when it belongs to both sets or belongs to neither set. Therefore, the complement of the symmetric difference is the union of the intersection of the two sets and the intersection of the two complements.

### 6.4. Symmetric difference with three sets

By associativity:

\[
A\triangle B\triangle C
\]

can be understood as the set consisting of elements belonging to one or three of the three sets. The general formula for \(n\) sets is:

\[
x\in A_1\triangle A_2\triangle\cdots\triangle A_n
\]

if and only if \(x\) belongs to an odd number of the sets \(A_1,\ldots,A_n\).

Therefore, the multi-set symmetric difference represents the parity of the number of occurrences.

## 7. Examples of transforming set expressions

Given three sets:

\[
A=\{1,2,3,4\},\quad
B=\{3,4,5\},\quad
C=\{2,4,6\}.
\]

We need to compute:

\[
(A\triangle B)\cap C.
\]

First:

\[
A\setminus B=\{1,2\},
\qquad
B\setminus A=\{5\}.
\]

Hence:

\[
A\triangle B=\{1,2,5\}.
\]

It follows that:

\[
(A\triangle B)\cap C
=\{1,2,5\}\cap\{2,4,6\}
=\{2\}.
\]

We can use the distributive property stated earlier:

\[
\begin{aligned}
(A\triangle B)\cap C
&=(A\cap C)\triangle(B\cap C),\\
A\cap C&=\{2,4\},\\
B\cap C&=\{4\},\\
(A\cap C)\triangle(B\cap C)&=\{2\}.
\end{aligned}
\]

Both transformations give the same result.

### 7.1. Simplifying an expression

Simplify:

\[
(A\triangle B)\triangle A.
\]

Using associativity and commutativity:

\[
\begin{aligned}
(A\triangle B)\triangle A
&=A\triangle B\triangle A\\
&=A\triangle A\triangle B\\
&=\varnothing\triangle B\\
&=B.
\end{aligned}
\]

Hence:

\[
\boxed{(A\triangle B)\triangle A=B}
\]

The result shows that when a set appears twice in a symmetric difference, the two occurrences cancel each other out.

### 7.2. Recognizing incorrect identities

Not every familiar property of union and intersection holds for symmetric difference.

For instance, in general:

\[
A\triangle B\ne A\cup B.
\]

Choose \(A=\{1,2\}\), \(B=\{2,3\}\):

\[
A\triangle B=\{1,3\},\qquad
A\cup B=\{1,2,3\}.
\]

The two results differ because the common element 2 is excluded from the symmetric difference.

Similarly, symmetric difference is not idempotent:

\[
A\triangle A=\varnothing
\]

whereas:

\[
A\cup A=A,\qquad A\cap A=A.
\]

When transforming expressions, one must apply the correct properties of each operation.

## 8. Cardinality of symmetric difference

If \(A\) and \(B\) are finite sets, the number of elements in the symmetric difference is calculated by:

\[
\boxed{
|A\triangle B|
=|A|+|B|-2|A\cap B|
}
\]

Explanation: union has cardinality:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Symmetric difference removes the entire intersection from the union, so we subtract another \(|A\cap B|\):

\[
|A\triangle B|
=|A\cup B|-|A\cap B|.
\]

Combining the two formulas yields the identity above.

For example, if:

\[
|A|=12,\quad |B|=9,\quad |A\cap B|=4
\]

then:

\[
|A\triangle B|=12+9-2\cdot4=13.
\]

It can also be computed from the two disjoint parts:

\[
|A\triangle B|
=|A\setminus B|+|B\setminus A|.
\]

### 8.1. Distance between two finite sets

For finite sets, we can define:

\[
d(A,B)=|A\triangle B|.
\]

This is a distance metric on the family of finite sets:

- \(d(A,B)\geq0\).
- \(d(A,B)=0\) if and only if \(A=B\).
- \(d(A,B)=d(B,A)\).
- \(d(A,C)\leq d(A,B)+d(B,C)\).

Intuitive meaning: \(d(A,B)\) counts the number of elements that must be added or removed to turn the membership state of \(A\) into the membership state of \(B\). This distance is useful when comparing feature sets, permission sets, or edge sets of two graphs.

## 9. Symmetric difference and XOR in computer science

The XOR (exclusive OR) operation returns true when two bits differ. The truth table of XOR is identical to the membership table of symmetric difference:

| Bit \(a\) | Bit \(b\) | \(a\oplus b\) |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

If subsets of a finite universal set \(U=\{u_1,\ldots,u_n\}\) are represented by bit vectors, with each position equal to 1 when the corresponding element belongs to the set and 0 otherwise, then:

\[
\operatorname{bits}(A\triangle B)
=\operatorname{bits}(A)\oplus\operatorname{bits}(B).
\]

### 9.1. Bit representation example

Given the universal set:

\[
U=\{a,b,c,d,e\}.
\]

Suppose:

\[
A=\{a,c,e\},\qquad B=\{b,c,d\}.
\]

In the order \(a,b,c,d,e\), we have:

\[
\operatorname{bits}(A)=10101,
\]

\[
\operatorname{bits}(B)=01110.
\]

Bitwise XOR:

\[
10101\oplus01110=11011.
\]

The resulting vector represents the set:

\[
A\triangle B=\{a,b,d,e\}.
\]

The element \(c\) appears in both sets, so the two 1 bits cancel out to 0.

### 9.2. Implementation with the set type

In Python, the set type supports symmetric difference using the XOR operator or the symmetric_difference method:

~~~python
A = {1, 2, 3, 5}
B = {2, 4, 5, 6}

print(A ^ B)
# {1, 3, 4, 6}

print(A.symmetric_difference(B))
# {1, 3, 4, 6}
~~~

Related operations:

~~~python
print(A | B)  # Hợp
print(A & B)  # Giao
print(A - B)  # Hiệu A trừ B
print(A ^ B)  # Hiệu đối xứng
~~~

The order of set difference matters: A minus B can differ from B minus A. Meanwhile, symmetric difference is commutative, so A XOR B and B XOR A produce the same set.

### 9.3. Practical applications

- **Comparing two configuration versions:** symmetric difference shows which keys or options appear in only one version.
- **Detecting membership changes:** comparing two sets of users, access permissions, or features to find what was added or removed.
- **Graphs:** if edges are represented as sets, the symmetric difference of two edge sets shows the edges that differ between two graphs.
- **Bit masks:** XOR toggles bits; XORing with the same mask twice returns the state to its initial value.
- **Parity checking:** XORing multiple bits equals 1 when there is an odd number of 1 bits, corresponding to the symmetric difference of multiple sets.

One must distinguish symmetric difference from union when comparing versions. Union shows every element appearing in at least one version; symmetric difference keeps only those elements whose membership status changed between the two versions.

## 10. Procedure for solving set transformation problems

When encountering a compound expression, the following steps can be applied:

1. **Identify the universal set:** clarify the domain containing elements and the scope of complementation.
2. **Identify the operations:** distinguish union, intersection, difference, complement, and symmetric difference.
3. **Translate to membership conditions:** write \(x\in A\), \(x\notin A\), and the corresponding logical operations.
4. **Choose transformation laws:** use De Morgan's laws, \(A\setminus B=A\cap B^c\), associativity, commutativity, or properties of symmetric difference.
5. **Preserve the order of set difference:** \(A\setminus B\) is not necessarily equal to \(B\setminus A\).
6. **Check with elements or a finite example:** confirm the transformation steps and catch mistakes.
7. **State the scope:** specify whether the identity holds for all sets within the universal set under consideration or only when additional conditions hold.

When proving an identity, the arbitrary-element method is usually reliable: take an arbitrary \(x\) and transform the membership condition from the left-hand side to the right-hand side. When computing a finite example, one can list the elements or use bit vectors to verify.

## 11. Common misconceptions

**Confusing symmetric difference with union.** Union keeps common elements as well; symmetric difference removes the intersection.

**Confusing symmetric difference with ordinary set difference.** \(A\setminus B\) takes only elements belonging to \(A\) and not belonging to \(B\), whereas \(A\triangle B\) takes both the part belonging only to \(A\) and the part belonging only to \(B\).

**Assuming set difference is commutative.** In general, \(A\setminus B\ne B\setminus A\). Only symmetric difference is commutative.

**Forgetting the universal set when taking a complement.** \(A^c\) is always understood relative to a universal set \(U\). Changing \(U\) can change the complement.

**Misapplying De Morgan's laws.** The complement of a union is the intersection of the complements; the complement of an intersection is the union of the complements.

**Assuming \(A\triangle A=A\).** The symmetric difference of a set with itself is the empty set, because every element appears twice and cancels out.

**Using unproved transformations.** When unsure whether an identity holds, test a small example to find errors, then prove or disprove it using membership conditions.

## 12. Self-check exercises

**Exercise 1 — Computing symmetric difference.** Given \(A=\{1,2,4,6\}\) and \(B=\{2,3,6,7\}\). Compute \(A\triangle B\) in two ways: union of two differences and union minus intersection.

**Exercise 2 — Proving commutativity.** Use the membership definition to prove:

\[
A\triangle B=B\triangle A.
\]

**Exercise 3 — Simplification.** Simplify the expression:

\[
A\triangle B\triangle A\triangle C\triangle C.
\]

**Exercise 4 — Transforming set difference.** Prove:

\[
A\setminus(B\cup C)
=(A\setminus B)\cap(A\setminus C).
\]

**Exercise 5 — Cardinality.** Given \(|A|=15\), \(|B|=11\), \(|A\cap B|=6\). Compute \(|A\triangle B|\).

**Exercise 6 — Complement.** Prove for a universal set \(U\):

\[
A\triangle U=A^c.
\]

**Exercise 7 — XOR.** Given bit vectors \(A=11010\), \(B=01100\), compute \(A\oplus B\) and interpret which positions have different membership states.

**Exercise 8 — Identifying the condition.** When does \(A\triangle B=A\cup B\)? State a necessary and sufficient condition.

**Exercise 9 — Set distance.** Given \(A=\{a,b,c\}\), \(B=\{b,d\}\). Compute \(d(A,B)=|A\triangle B|\) and explain its meaning.

**Suggested answers:**

1. \(A\setminus B=\{1,4\}\), \(B\setminus A=\{3,7\}\), so \(A\triangle B=\{1,3,4,7\}\). On the other hand, \(A\cup B=\{1,2,3,4,6,7\}\), \(A\cap B=\{2,6\}\); taking union minus intersection also gives \(\{1,3,4,7\}\).
2. From the definition, the condition "\(x\) belongs to exactly one of \(A,B\)" does not change when swapping the order of the two sets.
3. Because \(A\triangle A=\varnothing\), \(C\triangle C=\varnothing\), and \(\varnothing\triangle B=B\), the result is \(B\).
4. An element belongs to the left-hand side when it belongs to \(A\), does not belong to \(B\), and does not belong to \(C\). This is also the exact condition for belonging to the right-hand side.
5. \(15+11-2\cdot6=14\).
6. An element belongs to \(A\triangle U\) when it belongs to \(U\) but does not belong to \(A\), i.e., belongs to \(A^c\).
7. \(11010\oplus01100=10110\). Positions 1, 3, and 4 have different bits in the given order.
8. If and only if \(A\cap B=\varnothing\). If two sets are disjoint, there are no common elements to be excluded from the union.
9. \(A\triangle B=\{a,c,d\}\), so \(d(A,B)=3\). Three elements have different membership states between the two sets.

## 13. Learning conclusion

The symmetric difference \(A\triangle B\) consists of elements belonging to exactly one of the two sets. It can be represented as the union of two differences, or as the union minus the intersection. Commutativity, associativity, the identity element, and self-cancellation help simplify expressions; De Morgan's laws and the formula expressing difference via intersection with complement support transforming compound set expressions.

In computer science, symmetric difference corresponds to XOR: a result bit equals 1 when two membership states differ. Consequently, this concept is used to compare versions, detect changes, manipulate bit masks, and measure distance between finite sets. When solving problems, determine the universal set, domain, and membership conditions before applying transformation identities.