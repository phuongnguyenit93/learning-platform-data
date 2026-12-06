# Integer partitions and set partitions

In advanced combinatorics, the word *partition* describes dividing an object into parts where the order among the parts is not considered important. There are two common models: partitioning an integer into a sum of positive integers and partitioning a set into nonempty blocks. The two models are related through the sizes of the blocks, but they count different objects.

These tools help model resource allocation, data grouping, clustering equivalent states, and counting discrete structures in computer science.

## 1. Integer partitions

A **partition of a positive integer** \(n\) is a way of writing \(n\) as a sum of one or more positive integers, where the order of the summands does not matter.

For example, the partitions of 5 are:

\[
\begin{aligned}
5&=5\\
 &=4+1\\
 &=3+2\\
 &=3+1+1\\
 &=2+2+1\\
 &=2+1+1+1\\
 &=1+1+1+1+1.
\end{aligned}
\]

Therefore the number of partitions of 5 is \(p(5)=7\).

We usually represent a partition in the form:

\[
\lambda=(\lambda_1,\lambda_2,\ldots,\lambda_k),
\qquad
\lambda_1\geq\lambda_2\geq\cdots\geq\lambda_k\geq1,
\]

with \(\lambda_1+\cdots+\lambda_k=n\). The numbers \(\lambda_i\) are called the parts of the partition. The function \(p(n)\) counts the number of partitions of \(n\), with the convention \(p(0)=1\): the number 0 has exactly one representation as the empty sum.

### Partitions and ordered compositions

Integer partitions do not distinguish the order of summands. For instance, \(4+1\) and \(1+4\) are the same partition of 5.

In contrast, a **composition** (an ordered sum representation) distinguishes the order of summands. Thus \(4+1\) and \(1+4\) are two different compositions. For \(n\geq1\), the number of compositions of \(n\) is \(2^{n-1}\): placing or not placing a separator in each of the \(n-1\) gaps between units.

For \(n=5\), there are \(2^4=16\) compositions but only 7 partitions. Confusing these two concepts often leads to overcounting.

### Representation by Ferrers diagrams

A partition can be represented by rows of dots, where the \(i\)-th row has \(\lambda_i\) dots. For example, the partition \(7=4+2+1\) has the diagram:

~~~text
● ● ● ●
● ●
●
~~~

Swapping rows and columns in the diagram produces the **conjugate partition**. For \(\lambda=(4,2,1)\), the column heights are \(3,2,1,1\) respectively, so the conjugate partition is:

\[
\lambda'=(3,2,1,1).
\]

Conjugation is a bijection and applying it twice returns the original partition. Therefore the number of partitions whose largest part does not exceed \(m\) equals the number of partitions with at most \(m\) parts. This is an example of using a bijection to prove that two sets of objects have the same number of elements.

## 2. Generating function for integer partitions

One way to describe a partition is to count how many times each positive integer appears. Let \(m_j\) be the number of times part \(j\) appears. Then:

\[
n=\sum_{j\geq1}j\,m_j,
\qquad m_j\geq0.
\]

For a given value \(j\), we can choose 0, 1, 2, ... parts of value \(j\). The corresponding generating function is the geometric series:

\[
1+x^j+x^{2j}+\cdots=\frac{1}{1-x^j}.
\]

Multiplying the independent choices for all \(j\), we obtain the generating function for the number of partitions:

\[
\boxed{
\sum_{n\geq0}p(n)x^n
=\prod_{j\geq1}\frac{1}{1-x^j}
}.
\]

The coefficient of \(x^n\) is precisely the number of ways to choose parts whose sum equals \(n\).

If we want to count partitions of \(n\) into exactly \(k\) parts, we add a variable \(y\) to track the number of parts:

\[
\prod_{j\geq1}\frac{1}{1-yx^j}.
\]

The coefficient \([x^n y^k]\) of this product is the number of partitions of \(n\) having exactly \(k\) parts. If all parts must not exceed \(m\), simply take the finite product:

\[
\prod_{j=1}^{m}\frac{1}{1-x^j}.
\]

### A recurrence relation

We can compute \(p(n)\) using Euler's pentagonal recurrence. Set \(p(0)=1\) and \(p(t)=0\) when \(t<0\). For \(n\geq1\):

\[
\begin{aligned}
p(n)=\sum_{j\geq1}(-1)^{j+1}\bigg(&
p\left(n-\frac{j(3j-1)}{2}\right)\\
&+p\left(n-\frac{j(3j+1)}{2}\right)\bigg).
\end{aligned}
\]

The sum above is finite because the arguments eventually become negative. The numbers \(j(3j-1)/2\) and \(j(3j+1)/2\) are called generalized pentagonal numbers. This relation allows computing the number of partitions using far fewer terms than enumerating all partitions when \(n\) is large.

## 3. Set partitions

Let \(A\) be a finite set with \(n\) elements. A **set partition** of \(A\) is a collection of nonempty, pairwise disjoint subsets whose union equals \(A\). Those subsets are called **blocks**.

If we denote the partition by \(\{B_1,B_2,\ldots,B_k\}\), the conditions are:

\[
\begin{aligned}
B_i&\neq\varnothing &&\text{for all }i,\\
B_i\cap B_j&=\varnothing &&\text{when }i\neq j,\\
B_1\cup B_2\cup\cdots\cup B_k&=A.
\end{aligned}
\]

The order of the blocks does not matter. For example, \(\{\{1\},\{2,3\}\}\) and \(\{\{2,3\},\{1\}\}\) are the same partition of the set \(\{1,2,3\}\).

### Example: Partitioning a four-element set into two blocks

The partitions of \(\{1,2,3,4\}\) into exactly two blocks are:

\[
\begin{array}{ll}
\{\{1\},\{2,3,4\}\},&
\{\{2\},\{1,3,4\}\},\\
\{\{3\},\{1,2,4\}\},&
\{\{4\},\{1,2,3\}\},\\
\{\{1,2\},\{3,4\}\},&
\{\{1,3\},\{2,4\}\},\\
\{\{1,4\},\{2,3\}\}.&
\end{array}
\]

There are 7 such partitions. Note that the two blocks are unlabeled: swapping the two blocks does not create a new result.

## 4. Stirling numbers of the second kind and Bell numbers

Denote by \(S(n,k)\), or \(\left\{\begin{smallmatrix}n\\k\end{smallmatrix}\right\}\), the **Stirling number of the second kind**: the number of ways to partition an \(n\)-element set into exactly \(k\) nonempty blocks.

Boundary values:

\[
S(0,0)=1,\qquad
S(n,0)=0\ (n>0),\qquad
S(n,n)=1.
\]

If \(k<0\) or \(k>n\), we adopt the convention \(S(n,k)=0\).

### Recurrence for Stirling numbers of the second kind

Consider the set \(\{1,2,\ldots,n\}\) and focus on element \(n\). In a partition into \(k\) blocks, there are exactly two cases:

1. Element \(n\) forms a block of its own. Removing that block leaves a partition of \(n-1\) elements into \(k-1\) blocks: there are \(S(n-1,k-1)\) ways.
2. Element \(n\) lies inside an existing block. First partition \(n-1\) elements into \(k\) blocks, then choose one of the \(k\) blocks to add \(n\) to: there are \(kS(n-1,k)\) ways.

The two cases are mutually exclusive and cover all possibilities, therefore:

\[
\boxed{S(n,k)=kS(n-1,k)+S(n-1,k-1)}.
\]

For example:

\[
S(4,2)=2S(3,2)+S(3,1)
=2\cdot3+1=7.
\]

### Table of small values

| \(n\) | \(S(n,0)\) | \(S(n,1)\) | \(S(n,2)\) | \(S(n,3)\) | \(S(n,4)\) | \(S(n,5)\) |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| 2 | 0 | 1 | 1 | 0 | 0 | 0 |
| 3 | 0 | 1 | 3 | 1 | 0 | 0 |
| 4 | 0 | 1 | 7 | 6 | 1 | 0 |
| 5 | 0 | 1 | 15 | 25 | 10 | 1 |

### Bell numbers

The **Bell** number \(B_n\) counts the total number of partitions of an \(n\)-element set, without fixing the number of blocks. Because each partition has some exact number of blocks \(k\):

\[
\boxed{B_n=\sum_{k=0}^{n}S(n,k)}.
\]

The first few values are:

\[
B_0=1,\quad B_1=1,\quad B_2=2,\quad
B_3=5,\quad B_4=15,\quad B_5=52.
\]

The convention \(B_0=1\) corresponds to the unique partition of the empty set: the empty collection of blocks. This is a useful convention so that recurrence formulas and generating functions have a consistent form.

Another recurrence relation for Bell numbers is:

\[
\boxed{B_{n+1}=\sum_{k=0}^{n}\binom{n}{k}B_k}.
\]

This can be proved by considering the block containing a fixed element, say element \(n+1\). Choose \(n-k\) remaining elements to be in the same block; the \(k\) unchosen elements are partitioned arbitrarily into blocks. Summing over all \(k\) gives the formula above.

## 5. Generating functions of Stirling and Bell numbers

The exponential generating function of Stirling numbers of the second kind in \(n\), for fixed \(k\), is:

\[
\boxed{
\sum_{n\geq0}S(n,k)\frac{x^n}{n!}
=\frac{(e^x-1)^k}{k!}
}.
\]

The meaning of this expression can be understood through forming \(k\) nonempty blocks: each block is a nonempty subset, represented by \(e^x-1\); the \(k\) unlabeled blocks produce the factor dividing by \(k!\).

Summing over all block counts \(k\), we get the exponential generating function of the Bell numbers:

\[
\begin{aligned}
\sum_{n\geq0}B_n\frac{x^n}{n!}
&=\sum_{k\geq0}\frac{(e^x-1)^k}{k!}\\
&=\boxed{e^{e^x-1}}.
\end{aligned}
\]

Exponential generating functions are particularly well suited for set partition structures because the elements of the set are treated as individually labeled.

## 6. Relationship between the two types of partitions

A set partition into \(k\) blocks produces an integer partition of \(n\): take the size of each block and sort the sizes in non-increasing order. For example:

\[
\{\{1,4\},\{2\},\{3,5,6\}\}
\quad\longrightarrow\quad
(3,2,1).
\]

However, many different set partitions can have the same sequence of block sizes. Therefore, knowing only the integer partition of \(n\) is not enough to determine a specific set partition.

We can use integer partitions to group cases when computing \(S(n,k)\). Suppose \(\lambda\) is an integer partition of \(n\) with exactly \(k\) parts. Let \(m_s(\lambda)\) be the number of times size \(s\) appears in \(\lambda\). The number of set partitions whose block sizes match \(\lambda\) is:

\[
\frac{n!}{
  \left(\prod_{i=1}^{k}\lambda_i!\right)
  \left(\prod_{s\geq1}m_s(\lambda)!\right)
}.
\]

The factor \(\lambda_i!\) removes the ordering within each block. The factor \(m_s(\lambda)!\) removes swapping of blocks of the same size. Therefore:

\[
\boxed{
S(n,k)=
\sum_{\substack{\lambda\vdash n\\\text{with }k\text{ parts}}}
\frac{n!}{
  \left(\prod_i\lambda_i!\right)
  \left(\prod_{s\geq1}m_s(\lambda)!\right)
}
}.
\]

For example, with \(n=4,k=2\), there are two integer partitions of 4 into two parts:

- \((3,1)\): the number of ways to split the set into a block of 3 elements and a block of 1 element is \(4!/(3!1!)=4\).
- \((2,2)\): the number of ways to split into two blocks of 2 elements is \(4!/(2!2!2!)=3\); the final factor \(2!\) removes swapping the two blocks.

Hence \(S(4,2)=4+3=7\), matching the Stirling recurrence.

## 7. Computation by dynamic programming

### Counting integer partitions

We can compute \(p(n)\) using dynamic programming. Let *dp[t]* be the number of partitions of \(t\) using only parts not exceeding the value *part* currently considered. Initialize *dp[0] = 1*. When adding a part type of value *part*, iterate the sum upward to allow using that part multiple times:

~~~python
def integer_partition_count(n):
    if n < 0:
        raise ValueError("n must be non-negative")

    dp = [0] * (n + 1)
    dp[0] = 1

    for part in range(1, n + 1):
        for total in range(part, n + 1):
            dp[total] += dp[total - part]

    return dp[n]


print(integer_partition_count(5))  # 7
~~~

The outer *part* loop ensures each multiset of parts is considered in a canonical order, thereby avoiding counting order permutations as new results. The algorithm uses \(O(n)\) space and \(O(n^2)\) updates.

### Counting set partitions into exactly k blocks

Using the Stirling recurrence, we only need to store the current row of values:

~~~python
def stirling_second_kind(n, k):
    if n < 0 or k < 0 or k > n:
        return 0
    if n == 0:
        return 1
    if k == 0:
        return 0

    dp = [0] * (k + 1)
    dp[0] = 1

    for size in range(1, n + 1):
        next_dp = [0] * (k + 1)
        for blocks in range(1, min(size, k) + 1):
            next_dp[blocks] = (
                blocks * dp[blocks] + dp[blocks - 1]
            )
        dp = next_dp

    return dp[k]


print(stirling_second_kind(4, 2))  # 7
~~~

The algorithm has \(O(nk)\) time and \(O(k)\) space. If the Bell number \(B_n\) is needed, one can compute the values \(S(n,k)\) for \(0\leq k\leq n\) and sum them.

## 8. Choosing the right model when solving problems

| Problem question | Suitable model | Commonly used quantity |
|---|---|---|
| Split a number into a sum of positive integers, ignoring summand order | Integer partition | \(p(n)\) |
| Split \(n\) distinct objects into exactly \(k\) nonempty groups, unlabeled groups | Set partition | \(S(n,k)\) |
| Split \(n\) objects into any number of groups, unlabeled groups | Set partition | \(B_n\) |
| Distribute objects into \(k\) labeled boxes, boxes allowed to be empty | Function from an \(n\)-element set to a \(k\)-element set | \(k^n\) |
| Distribute into \(k\) labeled boxes and no box is empty | Surjective function | \(k!S(n,k)\) |

The two labeled-box cases must be distinguished from set partitions. If the boxes are unlabeled, renaming two boxes does not create a new split; in that case the number of ways to split into \(k\) nonempty groups is \(S(n,k)\).

In computer science, set partitions also appear when dividing elements according to an equivalence relation. Each equivalence class is a block; the classes form a partition of the original set. For example, when grouping strings by the same normalized value, each group of strings sharing the same normalized value forms a block.

## 9. Common mistakes and how to check

- **Confusing partitions with compositions:** partitions do not consider the order of parts; compositions do consider order.
- **Confusing Stirling numbers with Bell numbers:** \(S(n,k)\) fixes the number of blocks, while \(B_n\) sums over all block counts.
- **Treating blocks as labeled:** in \(S(n,k)\), swapping blocks does not create a new partition.
- **Allowing empty blocks:** the definition of a set partition requires every block to be nonempty.
- **Overcounting when blocks have the same size:** when counting by block sizes, one must divide by \(m_s!\) for each repeated size \(s\).
- **Wrong dynamic programming loop order:** when counting integer partitions, one must control the update order so the problem does not turn into counting ordered sequences.

Some useful quick checks:

\[
S(n,1)=1,\qquad S(n,n)=1,\qquad
B_n=\sum_{k=0}^{n}S(n,k).
\]

For integer partitions, we always have \(p(0)=1\), \(p(1)=1\), \(p(2)=2\), \(p(3)=3\), \(p(4)=5\), \(p(5)=7\). These small values help detect bugs in programs or hand calculations.

## 10. Self-check exercises

**Exercise 1.** List all integer partitions of 4 and determine \(p(4)\).

**Answer:** \(4\), \(3+1\), \(2+2\), \(2+1+1\), \(1+1+1+1\). Hence \(p(4)=5\).

**Exercise 2.** How many ways are there to split the set \(\{a,b,c,d,e\}\) into exactly two nonempty blocks?

**Answer:**

\[
S(5,2)=2S(4,2)+S(4,1)=2\cdot7+1=15.
\]

**Exercise 3.** How many ways are there to split a four-element set into any number of groups?

**Answer:**

\[
B_4=S(4,1)+S(4,2)+S(4,3)+S(4,4)
=1+7+6+1=15.
\]

**Exercise 4.** How many ways are there to distribute four distinct objects into two labeled boxes so that both boxes have at least one object?

**Answer:** The number of ways is \(2!S(4,2)=2\cdot7=14\). Each unlabeled partition has two ways to assign its two blocks to the two labeled boxes.

**Exercise 5.** A set partition has block sizes \((2,2,1)\). How many partitions of the set \(\{1,2,3,4,5\}\) have exactly these block sizes?

**Answer:**

\[
\frac{5!}{2!\,2!\,1!\,2!}=15.
\]

The final factor \(2!\) removes swapping the two blocks that both have size 2.

When solving these problems, clearly identify the objects being divided, whether the parts are labeled, whether order matters, and whether empty parts are allowed. Those modeling decisions determine which counting formula to use.
