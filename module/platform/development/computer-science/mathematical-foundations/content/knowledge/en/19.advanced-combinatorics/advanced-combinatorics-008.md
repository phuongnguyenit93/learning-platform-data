# Catalan numbers and Catalan structures

## 1. What are Catalan numbers?

The Catalan sequence is an integer sequence that appears in many problems counting ordered and non-crossing structures. The \(n\)-th Catalan number, denoted \(C_n\), is defined by

\[
C_0=1,\qquad
C_{n+1}=\sum_{i=0}^{n}C_iC_{n-i}\quad(n\ge0).
\]

A few initial values:

| \(n\) | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| \(C_n\) | 1 | 1 | 2 | 5 | 14 | 42 | 132 |

The closed-form formula for Catalan numbers is

\[
\boxed{C_n=\frac{1}{n+1}\binom{2n}{n}}.
\]

Catalan numbers are not merely a formula. The same value \(C_n\) counts many different types of objects, provided a one-to-one correspondence (bijection) can be constructed between them. Recognizing these bijections helps us translate a difficult problem into a more familiar model.

## 2. Valid parenthesis sequences and Dyck paths

A sequence of parentheses consisting of \(n\) pairs of parentheses is **valid** if:

- The total number of opening parentheses equals the total number of closing parentheses.
- In every prefix of the sequence, the number of opening parentheses is no less than the number of closing parentheses.

For example, with 3 pairs of parentheses, the valid sequences are:

~~~text
((()))
(()())
(())()
()(())
()()()
~~~

There are 5 sequences, hence \(C_3=5\).

We can convert a parenthesis sequence into a lattice path:

- Each opening parenthesis corresponds to an up step \(U=(1,1)\).
- Each closing parenthesis corresponds to a down step \(D=(1,-1)\).

A valid parenthesis sequence corresponds to a path starting at height 0, ending at height 0 after \(2n\) steps, and never going below the horizontal axis. Such a path is called a **Dyck path** of semilength \(n\).

For instance, the parenthesis sequence open-close-open-close-close-close is converted into the steps \(U,U,D,U,D,D\). The condition that every prefix has at least as many opening parentheses as closing parentheses is precisely the condition that the path never goes below height 0.

Because this conversion can be reversed uniquely, the number of valid parenthesis sequences with \(n\) pairs equals the number of Dyck paths of semilength \(n\), which is \(C_n\).

## 3. Deriving the recurrence formula by structural decomposition

Consider a nonempty valid parenthesis sequence. We can write that sequence uniquely in the form

\[
(\ A\ )\ B,
\]

where \(A\) and \(B\) are both valid parenthesis sequences. The part inside the outermost pair of parentheses is \(A\); the remaining part after that pair of parentheses is \(B\).

Suppose \(A\) has \(i\) pairs of parentheses. Because the entire sequence has \(n+1\) pairs, \(B\) has \(n-i\) pairs. There are \(C_i\) ways to choose \(A\) and \(C_{n-i}\) ways to choose \(B\). Summing over all values \(i\) from 0 to \(n\), we obtain

\[
C_{n+1}=\sum_{i=0}^{n}C_iC_{n-i}.
\]

This is the **Catalan convolution**. Its meaning is that a structure of size \(n+1\) is formed by combining two substructures whose sizes add up to \(n\), with an enclosing pair of components.

**Example computing \(C_4\):**

\[
\begin{aligned}
C_4
&=C_0C_3+C_1C_2+C_2C_1+C_3C_0\\
&=1\cdot5+1\cdot2+2\cdot1+5\cdot1\\
&=14.
\end{aligned}
\]

## 4. Proving the closed-form formula using the reflection principle

To count Dyck paths of semilength \(n\), first consider all paths consisting of \(n\) up steps and \(n\) down steps. We do not require them to avoid the region below the horizontal axis. The number of such paths is

\[
\binom{2n}{n},
\]

because we only need to choose \(n\) out of \(2n\) positions to place up steps.

Now exclude the **bad** paths, meaning those that go down to height \(-1\) at least once. For each bad path, find the first time the path reaches height \(-1\), then reflect (swap up steps with down steps and vice versa) the entire segment from the start up to that point.

The reflection produces a path with \(n+1\) up steps and \(n-1\) down steps. Conversely, every path with \(n+1\) up steps and \(n-1\) down steps can uniquely recover the original bad path by reflecting up to the first time it reaches height \(1\). Therefore, the number of bad paths is

\[
\binom{2n}{n-1}.
\]

The number of Dyck paths equals the total number of paths minus the number of bad paths:

\[
\begin{aligned}
C_n
&=\binom{2n}{n}-\binom{2n}{n-1}\\
&=\binom{2n}{n}\left(1-\frac{n}{n+1}\right)\\
&=\boxed{\frac{1}{n+1}\binom{2n}{n}}.
\end{aligned}
\]

The reflection argument shows that the factor \(1/(n+1)\) appears because we exclude precisely the paths that violate the non-negativity condition, rather than just being a formal division.

## 5. Structures counted by Catalan numbers

### 5.1. Ordered full binary trees

A full binary tree is a tree in which every internal node has exactly two children: a left child and a right child. The left and right positions are distinguished, so it is an ordered tree.

The number of full binary trees with \(n\) internal nodes is \(C_n\). By convention, a tree with only one leaf and no internal nodes corresponds to \(C_0=1\).

To see the recurrence, consider the root node. If the left subtree has \(i\) internal nodes, then the right subtree has \(n-1-i\) internal nodes. There are \(C_iC_{n-1-i}\) ways to choose the two subtrees. Summing over all \(i\):

\[
C_n=\sum_{i=0}^{n-1}C_iC_{n-1-i}.
\]

Changing the index yields the Catalan recurrence stated above.

For example, with 3 internal nodes there are 5 ordered full binary tree shapes. This is also the number of shapes of binary search trees with 3 distinct keys already ordered, if we only count shapes and do not count insertion orders.

### 5.2. Full parenthesizations of an associative operation

With \(n+1\) operands in a fixed order, there are \(C_n\) ways to fully parenthesize an associative binary operation.

For example, with four operands \(a,b,c,d\), there are 5 ways:

\[
\begin{aligned}
&(((ab)c)d),\\
&((a(bc))d),\\
&(a((bc)d)),\\
&(a(b(cd))),\\
&((ab)(cd)).
\end{aligned}
\]

Each parenthesization corresponds to an ordered full binary tree: the operands are leaves, and the operations are internal nodes. Thus the number of parenthesizations for \(n+1\) operands is \(C_n\).

The condition that the operands keep their order is very important. If permuting the operands is allowed, it becomes a different counting problem.

### 5.3. Triangulations of a convex polygon

A convex polygon with \(n+2\) vertices has exactly \(C_n\) ways to be divided into triangles by diagonals that do not intersect inside the polygon.

To establish the recurrence, fix one edge as the base edge. In every triangulation, the base edge belongs to exactly one triangle. Choosing the third vertex of that triangle splits the remaining part into two smaller polygons on either side. If the two parts correspond to indices \(i\) and \(n-1-i\), the number of ways to combine them is \(C_iC_{n-1-i}\). Summing over all choices of the third vertex yields the Catalan recurrence.

For instance, a convex pentagon has \(C_3=5\) triangulations.

### 5.4. Non-crossing partitions

Place \(n\) points in order on a circle. A partition divides the points into disjoint blocks. A partition is called **non-crossing** if there do not exist two blocks containing points that alternate in circular order, such as two blocks having points appearing in the order \(a,b,c,d\), where \(a,c\) belong to one block and \(b,d\) belong to the other block.

The number of non-crossing partitions of \(n\) points is \(C_n\). This concept appears in combinatorics, algebra, and probability theory.

## 6. Recognition table of Catalan models

| Object | Parameter corresponding to \(C_n\) |
|---|---|
| Valid parenthesis sequences | \(n\) pairs of parentheses |
| Dyck paths | \(n\) up steps and \(n\) down steps |
| Ordered full binary trees | \(n\) internal nodes |
| Full parenthesizations | \(n+1\) operands in fixed order |
| Triangulations of a convex polygon | Polygon with \(n+2\) vertices |
| Non-crossing partitions | \(n\) points in circular order |

The models in the table have different descriptions, yet their counts are equal thanks to the existence of bijections. When encountering a new problem, look for a way to represent its structure as one of the models above or prove a recurrence with the same initial condition and the same decomposition formula.

## 7. Computing Catalan numbers with dynamic programming

From the recurrence, we can compute Catalan numbers sequentially from small to large. Each value depends only on the values preceding it.

~~~text
Catalan(n):
    C[0] = 1
    for m = 1 to n:
        C[m] = 0
        for i = 0 to m - 1:
            C[m] = C[m] + C[i] * C[m - 1 - i]
    return C[n]
~~~

The outer loop executes \(n\) times. For each \(m\), the inner loop executes \(m\) times. The total number of multiplications and additions is

\[
\sum_{m=1}^{n}m=\frac{n(n+1)}{2},
\]

so the computation time is \(O(n^2)\) arithmetic operations and the space is \(O(n)\) integers.

Catalan numbers grow very fast. In practical implementations, fixed-width integer types can overflow when \(n\) is large; arbitrary-length integers or modular arithmetic should be used if the problem only requires the remainder.

If a single value is needed and exact combinatorial arithmetic is available, one can use the closed-form formula

\[
C_n=\binom{2n}{n}/(n+1).
\]

When using modular arithmetic, one must not divide by \(n+1\) blindly: modular division is only valid when \(n+1\) has a multiplicative inverse modulo the modulus being used. The dynamic programming recurrence with modular addition and multiplication avoids this inverse requirement.

## 8. Growth rate

Using Stirling's formula for factorials, we have the approximation

\[
\boxed{C_n\sim\frac{4^n}{\sqrt{\pi}\,n^{3/2}}}.
\]

Therefore, Catalan numbers grow nearly exponentially as \(4^n\), with an additional decay factor of \(n^{3/2}\). This explains why the number of structures can be very large even when the number of nodes, parenthesis pairs, or vertices increases only moderately.

In algorithm analysis, two tasks must be distinguished: computing the value \(C_n\) using dynamic programming takes \(O(n^2)\) arithmetic operations by the recurrence above, whereas enumerating all \(C_n\) structures must take at least time proportional to the number of structures output. An enumeration algorithm cannot run in polynomial time in \(n\) if the output size grows exponentially.

## 9. Common confusions

- **Forgetting the prefix condition:** a sequence with \(n\) opening and \(n\) closing parentheses is not necessarily a valid parenthesis sequence. For example, **)(()** has equal numbers of opening and closing parentheses, yet the very first prefix violates the condition.
- **Counting all balanced paths:** \(\binom{2n}{n}\) also counts paths that go below the horizontal axis. Catalan numbers count only non-negative paths.
- **Confusing indices:** \(C_n\) counts parenthesis sequences with \(n\) pairs, full binary trees with \(n\) internal nodes, or parenthesizations for \(n+1\) operands.
- **Ignoring ordering:** ordered binary trees distinguish the left subtree and the right subtree. If ordering is dropped, the number of structures is no longer necessarily a Catalan number.
- **Confusing tree shape with insertion order:** \(C_n\) counts the number of binary search tree shapes with \(n\) distinct keys in a fixed order. It does not directly count the number of insertion permutations that produce each shape.

## 10. Self-check exercises

**Exercise 1.** How many valid parenthesis sequences consist of 4 pairs of parentheses? Compute using the Catalan recurrence and check with the closed-form formula.

**Exercise 2.** A convex polygon has 7 vertices. How many ways are there to triangulate the polygon using non-intersecting diagonals?

**Exercise 3.** How many ways are there to fully parenthesize the multiplication of 5 matrices in a given order?

**Exercise 4.** Explain why the number of ordered full binary trees with 3 internal nodes equals the number of valid parenthesis sequences with 3 pairs.

**Check answers:**

- Exercise 1: \(C_4=14\).
- Exercise 2: \(C_5=42\).
- Exercise 3: \(C_4=14\).
- Exercise 4: Each internal node of the tree is represented by a pair of parentheses enclosing the representations of the left subtree and the right subtree; leaves correspond to empty structures. Decomposition at the root yields the same Catalan recurrence and creates a one-to-one correspondence.

Catalan numbers are a tool for recognizing and counting ordered recursive structures. Once the substructures, how they combine, and the validity conditions are identified, we can establish a recurrence, prove a closed-form formula, and choose an algorithm suited to the problem scale.
