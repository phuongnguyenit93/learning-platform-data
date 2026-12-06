# Stirling numbers and grouping elements

In many combinatorial problems, we need to split a set of \(n\) distinct elements into \(k\) nonempty groups. Elements within the same group have no order, and the groups themselves are not numbered. For example, dividing a set of students into working teams, where every student belongs to exactly one team and the names of the teams do not matter.

**Stirling numbers of the second kind** count precisely the number of such splits. They are also related to the number of surjective functions, the number of equivalence relations, and Bell numbers. **Stirling numbers of the first kind** count permutations by their number of disjoint cycles. These two families of numbers appear in many algebraic transformations, counting formulas, and combinatorial algorithms.

This lesson develops Stirling numbers from combinatorial interpretations, derives recurrence formulas, explicit formulas, and generating functions; then connects them to set divisions with labeled groups, Bell numbers, permutations, and dynamic programming.

## 1. Partitioning a set into groups

### 1.1. Set partition

Let \(A\) be a finite set. A **partition** of \(A\) is a collection of nonempty subsets satisfying:

1. Each block is a subset of \(A\).
2. Two distinct blocks do not intersect.
3. The union of all blocks equals \(A\).

If the partition has \(k\) blocks, we say \(A\) is divided into \(k\) groups.

For example, with:

\[
A=\{1,2,3,4\},
\]

a partition into two groups is:

\[
\big\{\{1,3\},\{2,4\}\big\}.
\]

Each element appears in exactly one block. The two blocks are nonempty, disjoint, and their union is all of \(A\).

### 1.2. Unlabeled groups

In the partition:

\[
\big\{\{1,3\},\{2,4\}\big\}
=
\big\{\{2,4\},\{1,3\}\big\}.
\]

Changing the order in which blocks are written does not create a new partition. The groups are regarded as **unlabeled**.

This differs from placing elements into labeled boxes such as box 1, box 2, box 3. When boxes are labeled, swapping the groups of box 1 and box 2 can produce a different distribution.

### 1.3. Set partitions differ from integer partitions

Two concepts often have similar names:

- A set partition divides distinct elements into nonempty blocks.
- An integer partition of \(n\) expresses \(n\) as a sum of positive integers, without regard to the order of summands.

For example, the number 4 has the integer partitions:

\[
4,\quad 3+1,\quad 2+2,\quad 2+1+1,\quad
1+1+1+1.
\]

The number of integer partitions of 4 is 5, whereas the number of ways to split the set \(\{1,2,3,4\}\) into two groups is 7. Stirling numbers of the second kind count set partitions, not integer partitions.

## 2. Stirling numbers of the second kind

### 2.1. Definition

The Stirling number of the second kind, denoted:

\[
\boxed{\left\{\begin{matrix}n\\k\end{matrix}\right\}
=S(n,k),}
\]

is the number of ways to partition a set of \(n\) distinct elements into exactly \(k\) nonempty blocks.

For example:

- \(S(3,1)=1\): there is only the way of placing all three elements into the same block.
- \(S(3,2)=3\): choose which element stands alone; the other two elements form the second block.
- \(S(3,3)=1\): each element is its own block.

### 2.2. Boundary cases

We adopt the convention:

\[
S(0,0)=1.
\]

The empty set has exactly one partition: the partition with no blocks.

For \(n>0\):

\[
S(n,0)=0,
\]

because a nonempty set cannot be divided into zero blocks.

For \(k>0\):

\[
S(0,k)=0,
\]

because the empty set cannot have nonempty blocks.

In addition:

\[
S(n,k)=0\quad\text{when }k<0\text{ or }k>n.
\]

It is impossible to divide \(n\) elements into more than \(n\) nonempty blocks.

### 2.3. Table of initial values

| \(n\backslash k\) | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| 2 | 0 | 1 | 1 | 0 | 0 | 0 | 0 |
| 3 | 0 | 1 | 3 | 1 | 0 | 0 | 0 |
| 4 | 0 | 1 | 7 | 6 | 1 | 0 | 0 |
| 5 | 0 | 1 | 15 | 25 | 10 | 1 | 0 |
| 6 | 0 | 1 | 31 | 90 | 65 | 15 | 1 |

The table has a triangular shape because \(S(n,k)=0\) when \(k>n\). Each row fixes the number of elements \(n\), while the columns give the number of blocks \(k\).

## 3. Recurrence formula for Stirling numbers of the second kind

### 3.1. Splitting by the block containing the last element

Consider partitioning a set of \(n\) elements into \(k\) blocks. Pick a special element, say element \(n\). There are two mutually exclusive cases.

**Case 1: element \(n\) forms a block on its own.**

When removing the block \(\{n\}\), \(n-1\) elements remain to be split into \(k-1\) blocks. There are:

\[
S(n-1,k-1)
\]

ways.

**Case 2: element \(n\) is added to an existing block.**

Removing \(n\) from the block containing it yields a partition of \(n-1\) elements into \(k\) blocks. There are \(S(n-1,k)\) ways to form that partition. For each partition, choose one of the \(k\) blocks to add \(n\) to, so there are:

\[
kS(n-1,k)
\]

ways.

The two cases cover all partitions and are disjoint.

### 3.2. Recurrence formula

Adding the two cases:

\[
\boxed{
S(n,k)=kS(n-1,k)+S(n-1,k-1).
}
\]

The formula applies for \(n\geq1\), combined with the stated boundary values.

### 3.3. Computing some sample values

Compute \(S(4,2)\):

\[
\begin{aligned}
S(4,2)
&=2S(3,2)+S(3,1)\\
&=2\cdot3+1\\
&=7.
\end{aligned}
\]

Compute \(S(5,3)\):

\[
\begin{aligned}
S(5,3)
&=3S(4,3)+S(4,2)\\
&=3\cdot6+7\\
&=25.
\end{aligned}
\]

### 3.4. Why is there a factor of \(k\)?

In the case where the new element does not stand alone, it must be placed into one of the \(k\) existing blocks. Each old partition has exactly \(k\) choices for the block receiving the new element.

If the factor \(k\) were omitted, we would only count one way of adding the element for each old partition and would miss the different choices.

## 4. Example of listing partitions

### 4.1. Splitting four elements into two groups

Consider:

\[
A=\{1,2,3,4\}.
\]

There are two block-size types:

- One block has 1 element, and the remaining block has 3 elements.
- Both blocks have 2 elements.

The first type has four ways:

\[
\begin{aligned}
&\{\{1\},\{2,3,4\}\},\\
&\{\{2\},\{1,3,4\}\},\\
&\{\{3\},\{1,2,4\}\},\\
&\{\{4\},\{1,2,3\}\}.
\end{aligned}
\]

The second type has three ways:

\[
\begin{aligned}
&\{\{1,2\},\{3,4\}\},\\
&\{\{1,3\},\{2,4\}\},\\
&\{\{1,4\},\{2,3\}\}.
\end{aligned}
\]

In total:

\[
S(4,2)=4+3=7.
\]

### 4.2. Why is there no double counting?

In the \(2+2\) split type, if the pair \(\{1,2\}\) is chosen first, the remaining pair is forced to be \(\{3,4\}\). Choosing \(\{3,4\}\) first must not be considered a different way, because the two blocks are unlabeled.

One technique to avoid double counting is to require that the smallest element of the set lies in the block chosen first. Then each partition is represented only once.

## 5. Special cases and identities

### 5.1. One block or one element per block

For \(n\geq1\):

\[
\boxed{S(n,1)=1,\qquad S(n,n)=1.}
\]

There is only one way to put all elements into one block; there is also only one way for each element to form its own block.

### 5.2. Splitting into two blocks

For \(n\geq2\):

\[
\boxed{S(n,2)=2^{n-1}-1.}
\]

Proof: fix element 1 in the first block. Choose the remaining elements to go with 1. There are \(2^{n-1}\) subsets of the \(n-1\) elements, but we must exclude the choice containing all remaining elements because then the second block would be empty. Hence there are \(2^{n-1}-1\) ways.

### 5.3. Splitting into \(n-1\) blocks

For \(n\geq2\):

\[
\boxed{S(n,n-1)=\binom n2.}
\]

To have \(n-1\) nonempty blocks from \(n\) elements, there must be exactly one block containing two elements and all remaining blocks must be singletons. We only need to choose the pair of elements to be grouped together, which gives \(\binom n2\) choices.

### 5.4. Splitting into \(n-2\) blocks

For \(n\geq3\), there are two forms:

- One block contains three elements, and the remaining elements stand alone.
- Two blocks each contain two elements, and the remaining elements stand alone.

Therefore:

\[
\boxed{
S(n,n-2)=\binom n3+3\binom n4.
}
\]

In the second case, choose four elements and pair them into two pairs. There are exactly 3 ways to pair four elements into two unordered pairs.

### 5.5. Sum over the number of blocks

For a fixed \(n\), the sum:

\[
\sum_{k=0}^{n}S(n,k)
\]

counts all partitions of an \(n\)-element set, regardless of the number of blocks. This sum is the Bell number \(B_n\), presented in a later section.

## 6. Connection with surjective functions

### 6.1. Functions from an \(n\)-element set to \(k\) labels

Consider a function:

\[
f:A\rightarrow\{1,2,\ldots,k\}.
\]

Each label \(i\) determines a group:

\[
B_i=f^{-1}(\{i\}).
\]

The function is **surjective** if and only if every group \(B_i\) is nonempty. In that case the groups have labels \(1,\ldots,k\), so this is a split into \(k\) groups with distinct labels.

### 6.2. Counting surjective functions

First divide \(A\) into \(k\) unlabeled blocks: there are \(S(n,k)\) ways. Then assign \(k\) different labels to the \(k\) blocks: there are \(k!\) ways.

Therefore the number of surjective functions from an \(n\)-element set to a \(k\)-element set is:

\[
\boxed{k!S(n,k).}
\]

### 6.3. Comparing three problems

| Problem | Number of ways |
|---|---:|
| Assign each element to one of \(k\) labeled boxes, boxes may be empty | \(k^n\) |
| Assign to \(k\) labeled boxes, all boxes nonempty | \(k!S(n,k)\) |
| Split into \(k\) unlabeled groups, all groups nonempty | \(S(n,k)\) |

Distinguishing labeled and unlabeled is the most important step when choosing a formula.

### 6.4. Example

There are 5 students to be split into 2 nonempty groups, where the two groups do not have distinct labels:

\[
S(5,2)=2^4-1=15.
\]

If the two groups are named the Red group and the Blue group, the number of ways is:

\[
2!S(5,2)=2\cdot15=30.
\]

If each student chooses one of the two groups independently and a group may be empty, the number of ways is:

\[
2^5=32.
\]

The other two ways out of the 32 cases are when all students choose the same group; they are not splits into two nonempty groups.

## 7. Explicit formula via the inclusion–exclusion principle

### 7.1. Counting surjective functions via inclusion–exclusion

There are \(k^n\) functions from an \(n\)-element set to \(k\) labels. We want to count those functions that use every label.

Let \(E_i\) be the set of functions not using label \(i\). If \(j\) omitted labels are fixed, each element has \(k-j\) choices, so there are:

\[
(k-j)^n
\]

functions avoiding all \(j\) of those labels.

By the inclusion–exclusion principle, the number of surjective functions is:

\[
\sum_{j=0}^{k}(-1)^j\binom kj(k-j)^n.
\]

### 7.2. Formula for Stirling numbers of the second kind

Since the number of surjective functions equals \(k!S(n,k)\), we have:

\[
k!S(n,k)
=\sum_{j=0}^{k}(-1)^j\binom kj(k-j)^n.
\]

Re-indexing \(j\mapsto k-j\):

\[
\boxed{
S(n,k)=\frac1{k!}
\sum_{j=0}^{k}(-1)^{k-j}
\binom kj j^n
}
\]

for \(1\leq k\leq n\). The case \(S(0,0)=1\) is handled separately.

### 7.3. Example computing \(S(4,2)\)

Applying the formula:

\[
\begin{aligned}
S(4,2)
&=\frac1{2!}\left[
(-1)^2\binom20 0^4
+(-1)^1\binom21 1^4
+(-1)^0\binom22 2^4
\right]\\
&=\frac12(0-2+16)\\
&=7.
\end{aligned}
\]

The explicit formula is useful in proofs and algebraic manipulations. When computing many small or medium values, the recurrence formula is usually more convenient and avoids cancellation between large numbers.

## 8. Exponential generating function of Stirling numbers of the second kind

### 8.1. Exponential generating function

For fixed \(k\), the exponential generating function of the sequence \(S(n,k)\) is:

\[
\sum_{n=0}^{\infty}S(n,k)\frac{x^n}{n!}.
\]

Result:

\[
\boxed{
\sum_{n=0}^{\infty}S(n,k)\frac{x^n}{n!}
=\frac{(e^x-1)^k}{k!}.
}
\]

### 8.2. Combinatorial explanation

The exponential generating function of one nonempty block on a labeled set is:

\[
e^x-1=\sum_{m=1}^{\infty}\frac{x^m}{m!}.
\]

The power \((e^x-1)^k\) describes an ordered sequence of \(k\) nonempty blocks, because the blocks are assigned positions 1 through \(k\). Dividing by \(k!\) to remove the ordering among the blocks yields partitions into \(k\) unlabeled blocks.

Therefore:

\[
\frac{(e^x-1)^k}{k!}
\]

is the exponential generating function for partitioning a labeled set into exactly \(k\) blocks.

### 8.3. Why is the exponential generating function suitable?

In combinatorial problems on sets of distinct elements, the size of the labeled set matters. The coefficient \(x^n/n!\) is used to record structures on \(n\) distinct elements. Exponential generating functions help combine disjoint components according to the rules of structural combinatorics.

## 9. Bell numbers: counting all partitions of a set

### 9.1. Definition

The Bell number \(B_n\) is the number of ways to partition an \(n\)-element set into any number of nonempty blocks:

\[
\boxed{B_n=\sum_{k=0}^{n}S(n,k).}
\]

Initial values:

\[
B_0=1,\quad B_1=1,\quad B_2=2,\quad
B_3=5,\quad B_4=15,\quad B_5=52.
\]

### 9.2. Recurrence of Bell numbers

Consider partitioning the set \(\{1,2,\ldots,n+1\}\). Let \(j\) be the number of elements in the block containing the special element \(n+1\), not counting itself.

Choose \(j\) elements from the remaining \(n\) elements to put in the same block as \(n+1\):

\[
\binom nj
\]

ways. The remaining elements number \(n-j\) and are partitioned arbitrarily:

\[
B_{n-j}
\]

ways.

Summing over \(j\):

\[
B_{n+1}=\sum_{j=0}^{n}\binom nj B_{n-j}.
\]

Changing the index gives the equivalent form:

\[
\boxed{
B_{n+1}=\sum_{j=0}^{n}\binom nj B_j.
}
\]

### 9.3. Exponential generating function of Bell numbers

Summing the exponential generating functions over the number of blocks:

\[
\begin{aligned}
\sum_{n=0}^{\infty}B_n\frac{x^n}{n!}
&=\sum_{k=0}^{\infty}
\sum_{n=0}^{\infty}S(n,k)\frac{x^n}{n!}\\
&=\sum_{k=0}^{\infty}\frac{(e^x-1)^k}{k!}\\
&=\exp(e^x-1).
\end{aligned}
\]

Therefore:

\[
\boxed{
\sum_{n=0}^{\infty}B_n\frac{x^n}{n!}
=e^{e^x-1}.
}
\]

### 9.4. Example: \(B_4=15\)

From row \(n=4\) of the Stirling number table:

\[
B_4=S(4,1)+S(4,2)+S(4,3)+S(4,4)
\]

\[
=1+7+6+1=15.
\]

The Bell number combines all possibilities: one group, two groups, three groups, or four groups.

## 10. Stirling numbers of the first kind and cycles of permutations

### 10.1. Permutations as disjoint cycles

Every finite permutation can be uniquely represented as disjoint cycles, disregarding the order in which cycles are written and disregarding the starting position within each cycle.

For example, the permutation:

\[
1\mapsto2,\quad2\mapsto1,\quad
3\mapsto4,\quad4\mapsto5,\quad5\mapsto3
\]

has the cycle representation:

\[
(1\ 2)(3\ 4\ 5).
\]

This permutation has two cycles.

### 10.2. Definition

The unsigned Stirling number of the first kind, denoted:

\[
\boxed{c(n,k)=\left[{n\atop k}\right],}
\]

is the number of permutations of \(n\) elements having exactly \(k\) disjoint cycles.

The signed Stirling number of the first kind is usually denoted:

\[
s(n,k)=(-1)^{n-k}c(n,k).
\]

This sign convention is useful in formulas with falling factorials.

### 10.3. Recurrence formula

Consider a permutation of \(n\) elements and the new element \(n\). There are two cases:

**Case 1: \(n\) forms its own cycle \((n)\).**

Removing that cycle leaves a permutation of \(n-1\) elements with \(k-1\) cycles:

\[
c(n-1,k-1)
\]

ways.

**Case 2: \(n\) is inserted into an existing cycle.**

From a permutation of \(n-1\) elements with \(k\) cycles, there are \(n-1\) positions to insert \(n\) immediately after an existing element in the cycle representation. Number of ways:

\[
(n-1)c(n-1,k).
\]

It follows that:

\[
\boxed{
c(n,k)=c(n-1,k-1)+(n-1)c(n-1,k).
}
\]

For signed Stirling numbers of the first kind \(s(n,k)=(-1)^{n-k}c(n,k)\), the corresponding recurrence is:

\[
\boxed{
s(n,k)=s(n-1,k-1)-(n-1)s(n-1,k).
}
\]

### 10.4. Boundary values

\[
c(0,0)=1,\qquad
c(n,0)=0\quad(n>0),
\]

\[
c(n,n)=1,\qquad
c(n,1)=(n-1)!\quad(n\geq1).
\]

For \(k<0\) or \(k>n\), set \(c(n,k)=0\).

### 10.5. Table of initial values

| \(n\backslash k\) | 0 | 1 | 2 | 3 | 4 |
|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 | 0 |
| 2 | 0 | 1 | 1 | 0 | 0 |
| 3 | 0 | 2 | 3 | 1 | 0 |
| 4 | 0 | 6 | 11 | 6 | 1 |

For example, \(c(4,2)=11\): there are 11 permutations of four elements with exactly two cycles.

### 10.6. Exponential generating function of the first kind

For fixed \(k\):

\[
\boxed{
\sum_{n=k}^{\infty}c(n,k)\frac{x^n}{n!}
=\frac{(-\ln(1-x))^k}{k!}.
}
\]

For signed Stirling numbers of the first kind:

\[
\sum_{n=k}^{\infty}s(n,k)\frac{x^n}{n!}
=\frac{(\ln(1+x))^k}{k!}.
\]

## 11. Distinguishing the two kinds of Stirling numbers

| Feature | Second kind \(S(n,k)\) | Unsigned first kind \(c(n,k)\) |
|---|---|---|
| Objects counted | Set partitions into \(k\) blocks | Permutations with \(k\) cycles |
| Structure | Nonempty, unlabeled blocks | Disjoint cycles |
| Recurrence | \(S(n,k)=kS(n-1,k)+S(n-1,k-1)\) | \(c(n,k)=(n-1)c(n-1,k)+c(n-1,k-1)\) |
| Value at \(k=1\) | \(S(n,1)=1\) | \(c(n,1)=(n-1)!\) |
| Value at \(k=n\) | \(S(n,n)=1\) | \(c(n,n)=1\) |

The same interpretation must not be used for both families of numbers. The second kind counts groups of a partition; the first kind counts cycles in a permutation.

## 12. Connection with falling and rising factorials

### 12.1. Falling factorial

Definition of the falling factorial:

\[
x^{\underline n}
=x(x-1)(x-2)\cdots(x-n+1),
\qquad x^{\underline0}=1.
\]

Signed Stirling numbers of the first kind appear in the expansion:

\[
\boxed{
x^{\underline n}
=\sum_{k=0}^{n}s(n,k)x^k.
}
\]

Example:

\[
x^{\underline3}=x(x-1)(x-2)
=x^3-3x^2+2x.
\]

Therefore:

\[
s(3,3)=1,\quad s(3,2)=-3,\quad s(3,1)=2.
\]

### 12.2. Rising factorial

Definition of the rising factorial:

\[
x^{\overline n}
=x(x+1)(x+2)\cdots(x+n-1),
\qquad x^{\overline0}=1.
\]

Unsigned Stirling numbers of the first kind appear in:

\[
\boxed{
x^{\overline n}
=\sum_{k=0}^{n}c(n,k)x^k.
}
\]

Example:

\[
x^{\overline3}=x(x+1)(x+2)
=x^3+3x^2+2x.
\]

### 12.3. Expanding ordinary powers using Stirling numbers of the second kind

We have:

\[
\boxed{
x^n=\sum_{k=0}^{n}S(n,k)x^{\underline k}.
}
\]

Example for \(n=3\):

\[
\begin{aligned}
x^3
&=S(3,1)x^{\underline1}
+S(3,2)x^{\underline2}
+S(3,3)x^{\underline3}\\
&=x+3x(x-1)+x(x-1)(x-2).
\end{aligned}
\]

Expanding the right-hand side gives \(x^3\).

These formulas show that the two kinds of Stirling numbers relate to each other as change-of-basis coefficients between the ordinary power basis and the factorial basis.

## 13. Stirling transform

### 13.1. Transforming a sequence

Given a sequence \(a_0,a_1,\ldots\), define a new sequence:

\[
b_n=\sum_{k=0}^{n}S(n,k)a_k.
\]

This is the Stirling transform of the second kind. It arises when an object can be decomposed into blocks, and each block structure or sequence of blocks has \(a_k\) possibilities according to size or block count.

### 13.2. Inverse transform

The matrix of Stirling numbers of the second kind and the matrix of signed Stirling numbers of the first kind are inverse matrices in the triangular sense:

\[
\boxed{
a_n=\sum_{k=0}^{n}s(n,k)b_k.
}
\]

For example, if \(b_n=\sum_{k=0}^{n}S(n,k)a_k\), then applying the sum with \(s(n,k)\) recovers the sequence \(a_n\).

### 13.3. Meaning

This transform helps convert between two representations:

- Representation in terms of ordinary powers \(x^n\).
- Representation in terms of falling factorials \(x^{\underline k}\).

In combinatorics, falling factorials often appear when choosing elements in order; ordinary powers often appear when each element has an independent choice. Stirling numbers connect these two counting styles.

## 14. Dynamic programming algorithm for Stirling numbers of the second kind

### 14.1. Based on the recurrence

From:

\[
S(n,k)=kS(n-1,k)+S(n-1,k-1),
\]

we can compute the values in increasing order of \(n\). Each cell depends only on two cells in the previous row.

### 14.2. Two-dimensional table

~~~python
def stirling_second_kind(n, k):
    if n < 0 or k < 0 or k > n:
        return 0

    dp = [[0] * (k + 1) for _ in range(n + 1)]
    dp[0][0] = 1

    for i in range(1, n + 1):
        for j in range(1, min(i, k) + 1):
            dp[i][j] = j * dp[i - 1][j] + dp[i - 1][j - 1]

    return dp[n][k]
~~~

For a pair \((n,k)\), the algorithm requires \(O(nk)\) updates and \(O(nk)\) memory cells.

### 14.3. Memory optimization

Since the current row only needs the previous row, a one-dimensional array can be used. Update \(j\) in decreasing order so as not to overwrite values from the previous row while they are still needed:

~~~python
def stirling_second_kind_1d(n, k):
    if n < 0 or k < 0 or k > n:
        return 0

    dp = [0] * (k + 1)
    dp[0] = 1

    for i in range(1, n + 1):
        for j in range(min(i, k), 0, -1):
            dp[j] = j * dp[j] + dp[j - 1]
        dp[0] = 0

    return dp[k]
~~~

The algorithm still uses \(O(nk)\) updates but only requires \(O(k)\) space.

### 14.4. Why update in decreasing order?

When computing:

\[
dp[j]=j\cdot dp[j]+dp[j-1],
\]

the two values on the right-hand side must belong to row \(i-1\). If \(j\) is iterated in increasing order, **dp[j - 1]** has already been replaced by the value of the current row, causing the formula to use wrong data.

When \(j\) is iterated in decreasing order, **dp[j - 1]** has not yet been updated and is still the value from the previous row.

### 14.5. Big integers

The value \(S(n,k)\) grows rapidly. In languages with arbitrary-precision integers such as Python, integer arithmetic preserves exact results. In languages using fixed-width integer types, one must choose a sufficiently large type or compute modulo a number if the problem only asks for the remainder.

If computing modulo \(M\), every addition and multiplication in the recurrence can be taken modulo \(M\), because the formula only uses integer operations compatible with congruence.

## 15. Algorithm for Stirling numbers of the first kind

The recurrence:

\[
c(n,k)=c(n-1,k-1)+(n-1)c(n-1,k)
\]

has a similar structure. Dynamic programming table:

~~~python
def stirling_first_kind_unsigned(n, k):
    if n < 0 or k < 0 or k > n:
        return 0

    dp = [[0] * (k + 1) for _ in range(n + 1)]
    dp[0][0] = 1

    for i in range(1, n + 1):
        for j in range(1, min(i, k) + 1):
            dp[i][j] = dp[i - 1][j - 1] + (i - 1) * dp[i - 1][j]

    return dp[n][k]
~~~

The main difference is the factor \(n-1\), reflecting the number of positions to insert the new element into existing cycles.

## 16. Applications in computer science and modeling

### 16.1. Splitting tasks into nonempty groups

A set of \(n\) distinct tasks needs to be split into \(k\) processing groups, with no empty groups and group names unimportant. The number of ways is:

\[
S(n,k).
\]

If the groups are assigned to \(k\) distinct servers, the number of distributions is:

\[
k!S(n,k).
\]

If a server may receive no tasks, the number of assignments is simply \(k^n\).

### 16.2. Equivalence relations

Each partition of a set corresponds uniquely to an equivalence relation:

- Two elements are equivalent when they lie in the same block.
- The blocks are the equivalence classes.

Therefore \(S(n,k)\) is also the number of equivalence relations on an \(n\)-element set that have exactly \(k\) equivalence classes.

Applications include grouping objects by the same attribute, clustering equivalent states, and constructing equivalence classes in algorithms.

### 16.3. Decomposing data into components

In some problems, each group is a component with its own structure. We can:

1. Split the labeled set into \(k\) blocks.
2. Assign a structure to each block.
3. Aggregate the number of ways by size or number of blocks.

Exponential generating functions and Stirling numbers support counting problems of this kind, especially when objects are built from disjoint components.

### 16.4. Counting cycles in permutations

Stirling numbers of the first kind are used when permutations need to be classified by their number of cycles, such as in studying permutation structure, analyzing algorithms on permutations, and algebraic formulas with rising or falling factorials.

### 16.5. Analysis of combinatorial algorithms

Dynamic programming based on the recurrence enables computing the number of set divisions without enumerating every partition. This is an important advantage when the number of ways grows very rapidly with \(n\), making generating all objects expensive.

## 17. Procedure for choosing a counting model

When a problem refers to "splitting into groups", check:

1. **Are the elements distinct?** If the elements are identical, the labeled-set partition model may not be appropriate.
2. **Can groups be empty?** Stirling numbers of the second kind require nonempty groups.
3. **Are the groups labeled?** If unlabeled, use \(S(n,k)\); if labeled and all groups are nonempty, use \(k!S(n,k)\).
4. **Is it mandatory to use every group?** If not, it may be a problem of assigning to boxes allowing empty boxes, with \(k^n\) ways when boxes are labeled.
5. **Are there group size constraints?** If so, a constrained recurrence or generating function must be constructed.
6. **Are all numbers of groups counted?** If so, sum \(S(n,k)\) over \(k\) to get the Bell number.
7. **Is the object a partition or cycles of a permutation?** If cycles, consider Stirling numbers of the first kind.

Identifying the exact object being counted is often more important than memorizing a formula.

## 18. Common mistakes

- **Confusing labeled groups with unlabeled groups:** swapping the order of blocks does not create a new partition.
- **Allowing empty groups when using \(S(n,k)\):** the definition of Stirling numbers of the second kind requires every block to be nonempty.
- **Confusing \(S(n,k)\) with \(c(n,k)\):** the second kind counts set partitions; the first kind counts permutations by number of cycles.
- **Forgetting the case \(S(0,0)=1\):** the empty set has one empty partition.
- **Using the wrong recurrence:** the factor \(k\) belongs to the second-kind recurrence; the factor \(n-1\) belongs to the unsigned first-kind recurrence.
- **Forgetting the factor \(k!\) when groups are labeled:** \(S(n,k)\) counts unlabeled groups.
- **Using \(k^n\) for a problem requiring every group to be nonempty:** \(k^n\) allows empty boxes.
- **Double-counting blocks:** swapping two unlabeled blocks does not create a new way.
- **Applying the inclusion–exclusion formula with wrong signs:** signs must alternate according to the number of excluded labels.
- **Updating dynamic programming in the wrong direction:** a one-dimensional array needs \(k\) iterated downward to preserve the previous row's data.
- **Ignoring integer limits:** Stirling numbers grow rapidly and can exceed fixed-width integer types.

## 19. Self-check

1. What objects does the Stirling number of the second kind \(S(n,k)\) count?
2. Why is \(S(0,0)=1\)?
3. Explain the two cases in the recurrence \(S(n,k)=kS(n-1,k)+S(n-1,k-1)\).
4. Compute \(S(4,2)\) using the recurrence.
5. Why is \(S(n,2)=2^{n-1}-1\) for \(n\geq2\)?
6. How many surjective functions are there from an \(n\)-element set to a \(k\)-element set?
7. Distinguish \(k^n\), \(k!S(n,k)\), and \(S(n,k)\).
8. How does the Bell number \(B_n\) relate to Stirling numbers of the second kind?
9. What does the unsigned Stirling number of the first kind \(c(n,k)\) count?
10. Why does the first-kind recurrence have the factor \(n-1\)?
11. What relationship does the formula \(x^n=\sum_{k=0}^{n}S(n,k)x^{\underline k}\) express?
12. Why does one-dimensional dynamic programming update \(k\) in decreasing order?

**Answer hints:**

1. The number of partitions of a set of \(n\) distinct elements into \(k\) nonempty, unlabeled blocks.
2. The empty set has exactly one partition consisting of zero blocks.
3. The new element standing alone creates \(S(n-1,k-1)\) ways; if added to one of the \(k\) old blocks, there are \(kS(n-1,k)\) ways.
4. \(S(4,2)=2S(3,2)+S(3,1)=2\cdot3+1=7\).
5. Fix element 1 in one block; choose a nonempty subset of the remaining \(n-1\) elements to go with it, but do not choose all of them.
6. \(k!S(n,k)\).
7. \(k^n\) for labeled boxes that may be empty; \(k!S(n,k)\) for labeled, nonempty boxes; \(S(n,k)\) for unlabeled, nonempty groups.
8. \(B_n=\sum_{k=0}^{n}S(n,k)\).
9. The number of permutations of \(n\) elements having exactly \(k\) disjoint cycles.
10. The new element can be inserted after one of the \(n-1\) existing elements.
11. Conversion between ordinary powers and falling factorials.
12. So that the value **dp[j - 1]** still belongs to the previous row before being used in the recurrence formula.

## 20. Connection to upcoming topics

Stirling numbers of the second kind describe how to split a labeled set into nonempty blocks; Bell numbers sum the possibilities over the number of blocks; Stirling numbers of the first kind classify permutations by their number of cycles. The recurrence formulas follow directly from examining the placement of a new element, while the explicit formula uses the inclusion–exclusion principle to count surjective functions.

In advanced combinatorics, Stirling numbers also serve as conversion coefficients between ordinary powers and factorials. They connect structural counting, equivalence relations, generating functions, and dynamic programming. When solving a grouping problem, clearly determine whether groups are labeled, whether they may be empty, and whether the object being counted is a partition or cycles before choosing a formula.
