# Bell numbers and total set partitions

When dividing a set into groups, we are often interested in the number of ways to split without naming or ordering individual groups. For example, dividing a group of students into teams without distinguishing which team comes first, or clustering objects with the same characteristics into nonempty clusters. The mathematical structure describing such a division is a **set partition**.

The number of ways to partition an \(n\)-element set is called the **Bell number**, denoted \(B_n\). If we need to count the number of partitions into exactly \(k\) groups, we use the **Stirling number of the second kind**, denoted \(S(n,k)\). These two sequences are closely related and have many applications in combinatorics, clustering, equivalence relations, and algorithm analysis.

## 1. Partition of a set

Let \(A\) be a finite set. A **partition** of \(A\) is a collection of nonempty subsets \(A_1,A_2,\ldots,A_k\) satisfying:

1. Each block \(A_i\) is nonempty.
2. Two distinct blocks are pairwise disjoint:
   \[
   A_i\cap A_j=\varnothing\qquad(i\ne j).
   \]
3. The union of all blocks equals the original set:
   \[
   A_1\cup A_2\cup\cdots\cup A_k=A.
   \]

The sets \(A_i\) are called the **blocks** of the partition.

Importantly, the blocks are unordered. Two ways of writing:

\[
\{\{a,b\},\{c\}\}
\quad\text{and}\quad
\{\{c\},\{a,b\}\}
\]

represent the same partition. The order of elements inside a block also has no significance:

\[
\{a,b\}=\{b,a\}.
\]

Thus, we are counting ways to split into nonempty, unlabeled, and unordered groups.

## 2. Example of listing partitions

Consider the set:

\[
A=\{a,b,c\}.
\]

All partitions of \(A\) are:

1. One block:
   \[
   \{\{a,b,c\}\}.
   \]
2. Two blocks:
   \[
   \{\{a,b\},\{c\}\},
   \quad
   \{\{a,c\},\{b\}\},
   \quad
   \{\{b,c\},\{a\}\}.
   \]
3. Three blocks:
   \[
   \{\{a\},\{b\},\{c\}\}.
   \]

There are 5 partitions in total. There are no other partitions because the number of blocks can only be 1, 2, or 3.

We can summarize by the number of blocks:

| Number of blocks \(k\) | Splits | Number of ways |
|---:|---|---:|
| 1 | \(\{\{a,b,c\}\}\) | 1 |
| 2 | Choose a pair and a single element | 3 |
| 3 | Each element is its own block | 1 |
| **Total** | | **5** |

This example shows that when counting partitions, we must avoid overcounting due to reordering the blocks.

## 3. Stirling numbers of the second kind

The Stirling number of the second kind \(S(n,k)\) is the number of ways to partition an \(n\)-element set into exactly \(k\) nonempty blocks.

Boundary conditions:

\[
S(0,0)=1,
\]

\[
S(n,0)=0\quad(n>0),
\qquad
S(0,k)=0\quad(k>0).
\]

In addition:

\[
S(n,k)=0\quad\text{when }k>n.
\]

The convention \(S(0,0)=1\) corresponds to the fact that the empty set has exactly one partition: the partition with zero blocks. This convention makes recurrence and general formulas work consistently.

Some initial values:

| \(n\backslash k\) | 0 | 1 | 2 | 3 | 4 | 5 |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| 2 | 0 | 1 | 1 | 0 | 0 | 0 |
| 3 | 0 | 1 | 3 | 1 | 0 | 0 |
| 4 | 0 | 1 | 7 | 6 | 1 | 0 |
| 5 | 0 | 1 | 15 | 25 | 10 | 1 |

For example, \(S(4,2)=7\): there are 7 ways to split a 4-element set into exactly two nonempty blocks.

## 4. Recurrence of Stirling numbers of the second kind

For \(n\ge1\) and \(1\le k\le n\), Stirling numbers of the second kind satisfy:

\[
\boxed{S(n,k)=kS(n-1,k)+S(n-1,k-1)}.
\]

### 4.1. Proof by considering the last element

Choose a special element \(x\) in the \(n\)-element set. Consider the block containing \(x\). There are exactly two mutually exclusive cases:

**Case 1: the block containing \(x\) also has other elements.**

Remove \(x\) from that block. We are left with a partition of \(n-1\) elements into \(k\) nonempty blocks. There are \(S(n-1,k)\) ways to form the remaining partition. To restore the original partition, \(x\) can be added to any one of the \(k\) blocks. Therefore the number of ways is:

\[
kS(n-1,k).
\]

**Case 2: \(x\) forms a block of its own.**

Removing the block \(\{x\}\) leaves a partition of \(n-1\) elements into \(k-1\) blocks. There are:

\[
S(n-1,k-1)
\]

ways.

The two cases cover all partitions and are disjoint, so we add the counts:

\[
S(n,k)=kS(n-1,k)+S(n-1,k-1).
\]

### 4.2. Sample calculations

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

## 5. Bell numbers

The Bell number \(B_n\) is the total number of partitions of an \(n\)-element set, with no restriction on the number of blocks. Since the number of blocks can range from 0 to \(n\):

\[
\boxed{B_n=\sum_{k=0}^{n}S(n,k)}.
\]

For \(n>0\), the terms \(S(n,0)\) equal 0; the \(k=0\) term only contributes when \(n=0\).

The first Bell numbers:

| \(n\) | \(B_n\) | Meaning |
|---:|---:|---|
| 0 | 1 | The empty set has one empty partition |
| 1 | 1 | One element has only one way to split |
| 2 | 2 | One block or two singleton blocks |
| 3 | 5 | Five partitions as listed |
| 4 | 15 | Fifteen partitions |
| 5 | 52 | Fifty-two partitions |
| 6 | 203 | Two hundred and three partitions |
| 7 | 877 | Eight hundred and seventy-seven partitions |
| 8 | 4,140 | Four thousand one hundred and forty partitions |

Example for \(n=4\):

\[
\begin{aligned}
B_4
&=S(4,1)+S(4,2)+S(4,3)+S(4,4)\\
&=1+7+6+1\\
&=15.
\end{aligned}
\]

## 6. Direct recurrence of Bell numbers

We have a recurrence using only Bell numbers:

\[
\boxed{B_{n+1}=\sum_{k=0}^{n}\binom nk B_{n-k}}.
\]

By the symmetry of binomial coefficients, the formula can also be written:

\[
B_{n+1}=\sum_{k=0}^{n}\binom nk B_k.
\]

### 6.1. Proof of the Bell recurrence

Consider a set with \(n+1\) elements and pick a special element \(x\). In every partition, \(x\) lies in exactly one block. Suppose that block has \(k\) additional elements besides \(x\):

1. Choose \(k\) elements out of the remaining \(n\) elements to put into \(x\)'s block: there are \(\binom nk\) ways.
2. Partition the remaining \(n-k\) elements arbitrarily: there are \(B_{n-k}\) ways.

The values \(k=0,1,\ldots,n\) form mutually exclusive cases covering all partitions. Therefore:

\[
B_{n+1}=\sum_{k=0}^{n}\binom nkB_{n-k}.
\]

### 6.2. Computing the next Bell number

From \(B_0=1,B_1=1,B_2=2,B_3=5,B_4=15\), we compute:

\[
\begin{aligned}
B_5
&=\binom40B_4+\binom41B_3+\binom42B_2\\
&\quad+\binom43B_1+\binom44B_0\\
&=15+4\cdot5+6\cdot2+4\cdot1+1\\
&=52.
\end{aligned}
\]

## 7. Relationship between partitions and equivalence relations

Every equivalence relation on a set \(A\) induces a partition of \(A\) into equivalence classes:

\[
[a]=\{b\in A\mid b\sim a\}.
\]

The equivalence classes are nonempty, pairwise disjoint or equal, and their union equals \(A\). Keeping only the distinct classes yields a partition.

Conversely, from a partition, we define the relation:

\[
a\sim b
\iff a,b\text{ lie in the same block}.
\]

This relation is reflexive, symmetric, and transitive, so it is an equivalence relation.

The two constructions are inverses of each other. Therefore:

\[
\boxed{B_n=\text{number of equivalence relations on an }n\text{-element set}.}
\]

This is an important interpretation of Bell numbers.

## 8. Exponential generating function of Bell numbers

The exponential generating function (EGF) of the Bell number sequence is:

\[
\boxed{
\sum_{n=0}^{\infty}B_n\frac{x^n}{n!}
=\exp(e^x-1)
}.
\]

The formula can be understood from combinatorial structure:

- A block is a nonempty subset of elements.
- A partition is an unordered set of nonempty blocks.
- The EGF of a nonempty block is \(e^x-1\).
- The EGF of a set of blocks is the exponential of the block EGF, namely \(\exp(e^x-1)\).

This is an application of the exponential generating function rule for the structure "set of nonempty sets". Generating functions help derive recurrence formulas and study the growth rate of Bell numbers.

### 8.1. Dobinski's formula

Another representation of Bell numbers is Dobinski's formula:

\[
\boxed{
B_n=\frac1e\sum_{k=0}^{\infty}\frac{k^n}{k!}
}
\qquad(n\ge1).
\]

This is a convergent infinite sum, even though every Bell number is a finite integer. The formula is useful in proofs and analytic studies, though it is not the most efficient direct method for computing large Bell numbers because it requires approximating an infinite series.

## 9. Another formula for Stirling numbers of the second kind

Stirling numbers of the second kind can also be expressed using the inclusion–exclusion principle:

\[
\boxed{
S(n,k)=\frac1{k!}
\sum_{j=0}^{k}(-1)^{k-j}\binom kj j^n
}
\]

for \(1\le k\le n\).

Explanation:

1. Consider functions from an \(n\)-element set to \(k\) labels, equivalent to distributing elements into \(k\) labeled boxes.
2. Requiring every box to be nonempty means counting surjective mappings.
3. By inclusion–exclusion, the number of surjections is:
   \[
   \sum_{j=0}^{k}(-1)^{k-j}\binom kj j^n.
   \]
4. Each partition into \(k\) unlabeled blocks has exactly \(k!\) ways to attach \(k\) distinct labels to the blocks.

Dividing by \(k!\) yields \(S(n,k)\).

Example:

\[
\begin{aligned}
S(4,2)
&=\frac1{2!}\left(2^4-\binom21 1^4\right)\\
&=\frac{16-2}{2}\\
&=7.
\end{aligned}
\]

## 10. Algorithms for computing Stirling and Bell numbers

The recurrence of Stirling numbers enables computation by dynamic programming. We build the table in increasing order of \(n\), because each cell depends only on the previous row:

~~~text
S[0][0] = 1

for n = 1 .. N:
    S[n][0] = 0
    for k = 1 .. n:
        S[n][k] = k * S[n-1][k] + S[n-1][k-1]

for n = 0 .. N:
    B[n] = sum(S[n][k] for k = 0 .. n)
~~~

If computing the entire table \(S(n,k)\) up to \(n=N\):

- The number of cells to compute is \(O(N^2)\).
- The time in the arithmetic operations model is \(O(N^2)\).
- The space to store the entire table is \(O(N^2)\).

If only one Stirling row is needed at each step, one can update in decreasing order of \(k\) to use \(O(N)\) space, avoiding overwriting values from the previous row that have not yet been used.

Another approach is to use the Bell recurrence:

~~~text
B[0] = 1

for n = 0 .. N-1:
    B[n+1] = 0
    for k = 0 .. n:
        B[n+1] += choose(n, k) * B[n-k]
~~~

This method also requires \(O(N^2)\) arithmetic operations if computing all \(B_0,\ldots,B_N\) sequentially. In practical implementations, Bell numbers grow very quickly so arbitrary-length integers are needed; the bit cost of addition and multiplication grows with the size of the numbers and is no longer constant.

## 11. Applications in computer science

### 11.1. Unlabeled clustering

When dividing \(n\) objects into nonempty clusters without naming the clusters, the number of ways to split is \(B_n\). If exactly \(k\) clusters are required, the number of ways is \(S(n,k)\).

For example, splitting 4 tasks into 2 groups without distinguishing group 1 and group 2 has:

\[
S(4,2)=7
\]

ways. If the two groups have fixed labels, the number of assignments differs: each unlabeled partition can be assigned two labels in \(2!\) ways when both groups are nonempty.

### 11.2. Equivalence relations and class grouping

In databases or data processing, an equivalence rule groups records into classes sharing the same characteristics. For instance, the relation "has the same normalized code" partitions a set of records into classes. Bell numbers count the possible equivalence relations on a finite set if no extra constraints are imposed.

### 11.3. State space analysis

An algorithm can group states into equivalence classes to reduce the number of cases that need to be examined. Partitions describe ways of dividing states into groups; Stirling numbers count ways to form exactly \(k\) groups and Bell numbers count all possible numbers of groups.

### 11.4. Counting ways to group data

When dividing elements into unordered groups, such as task groups, attribute groups, or groups of objects with the same behavior, Bell numbers are a natural counting model. If the groups must satisfy constraints on size or element types, the problem must be adjusted and \(B_n\) cannot be applied directly without checking assumptions.

## 12. Distinguishing closely related counting problems

Not every way of splitting into groups is counted by Bell numbers. One must determine whether groups can be empty, whether they are labeled, and whether they are ordered.

| Problem | Commonly used quantity |
|---|---|
| Split \(n\) elements into nonempty, unlabeled blocks | \(B_n\) |
| Split \(n\) elements into exactly \(k\) nonempty, unlabeled blocks | \(S(n,k)\) |
| Assign \(n\) elements to \(k\) labeled boxes, empty boxes allowed | \(k^n\) |
| Assign \(n\) elements to \(k\) labeled boxes, no box empty | \(k!S(n,k)\) |
| Arrange \(n\) elements in an order | \(n!\) |

Example with \(n=3,k=2\):

- Split into exactly two unlabeled blocks: \(S(3,2)=3\).
- Assign to two labeled boxes with no box empty: \(2!S(3,2)=6\).
- Assign to two labeled boxes, empty boxes allowed: \(2^3=8\).

Labeled assignments correspond to independent choices for each element; unlabeled splits only record the structure of the blocks.

## 13. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Counting two block orders as two different partitions | Blocks are unordered | Treat a partition as a set of blocks |
| Allowing empty blocks | Partition definition requires every block to be nonempty | Exclude empty groups |
| Confusing \(B_n\) with \(S(n,k)\) | Bell counts all numbers of blocks, Stirling counts exactly \(k\) blocks | Check whether the number of blocks is fixed |
| Forgetting the case \(S(0,0)=1\) | Breaks boundary and recurrence formulas | Use the empty partition convention |
| Confusing partitions with mappings into labeled boxes | Labeled boxes create an order/label for groups | Check whether groups are labeled |
| Using \(k^n\) to count unlabeled partitions | \(k^n\) counts functions into \(k\) labeled boxes, allowing empty boxes | Use \(S(n,k)\) or \(B_n\) |
| Dividing by \(k!\) when blocks have equal sizes without justification | Not all labeling problems have the same number of label swaps under all constraints | Determine the exact counting and symmetry |
| Treating arithmetic operation count as the full algorithm cost | Bell numbers have rapidly growing bit lengths | Consider both exact arithmetic cost and memory |

## 14. Self-check exercises

**Question 1.** Define a partition of a set \(A\). Why cannot blocks be empty?

**Question 2.** List all partitions of the set \(\{a,b,c\}\) and deduce \(B_3\).

**Question 3.** Compute \(S(4,2)\) using the Stirling recurrence.

**Question 4.** Compute \(B_4\) from Stirling numbers of the second kind.

**Question 5.** Explain why an equivalence relation on \(A\) determines a partition of \(A\).

**Question 6.** How many ways are there to assign 4 elements to 2 labeled boxes so that both boxes are nonempty?

**Question 7.** Write the exponential generating function of the Bell number sequence.

**Question 8.** State the recurrence used to compute \(S(n,k)\) and the meaning of the two cases in its proof.

### Answer hints

1. It is a collection of nonempty, pairwise disjoint subsets whose union equals \(A\). An empty block contains no elements and therefore does not form a group in the division.
2. There is one 1-block partition, three 2-block partitions, and one 3-block partition; in total \(B_3=5\).
3. \(S(4,2)=2S(3,2)+S(3,1)=2\cdot3+1=7\).
4. \(B_4=S(4,1)+S(4,2)+S(4,3)+S(4,4)=1+7+6+1=15\).
5. Equivalence classes cover \(A\), are nonempty, and are pairwise disjoint; every element belongs to its own class.
6. \(2!S(4,2)=2\cdot7=14\) ways.
7. \(\sum_{n\ge0}B_nx^n/n!=\exp(e^x-1)\).
8. \(S(n,k)=kS(n-1,k)+S(n-1,k-1)\). The special element is either added to one of the \(k\) existing blocks, or forms a new singleton block.

## Conclusion

A partition splits a set into nonempty, pairwise disjoint, unordered blocks. Stirling numbers of the second kind \(S(n,k)\) count partitions into exactly \(k\) blocks; Bell numbers \(B_n=\sum_{k=0}^nS(n,k)\) count all partitions of an \(n\)-element set. The recurrences of Stirling and Bell enable dynamic programming computation, while the exponential generating function \(\exp(e^x-1)\) and Dobinski's formula provide analytic representations. Bell numbers also count the number of equivalence relations on a finite set, so they arise naturally in clustering and state class grouping.
