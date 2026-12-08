# Sequences, Sums, Products, and Fundamental Growth Laws

> **Chapter:** Core Mathematics  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting with how programs operate on operating systems, networks, databases, and real-world problems.

Suppose a program processes one million records. If the number of steps grows **linearly** with the number of records, doubling the data roughly doubles the amount of work. If the program compares **every pair of records**, work grows roughly fourfold. And if each step eliminates half of the remaining data, the step count increases by only about one when the input size doubles. These differences come from the laws of **sequences, sums, products, and growth functions**.

This lesson provides the mathematical tools to answer "How many steps are needed as data grows?", independent of any specific programming language. It bridges mathematics to algorithms, data structures, complexity, operating systems, networks, and databases.

After this lesson, you can:

1. Read and write number sequences using indices; distinguish terms, lengths, and starting indices.
2. Recognize arithmetic progressions, geometric progressions, and recursively defined sequences.
3. Evaluate sums using \(\sum\), products using \(\prod\), and basic identities.
4. Explain intuitively or prove concisely the sums \(1+2+\cdots+n\), geometric sums, and harmonic sums.
5. Distinguish growth rates \(1\), \(\log n\), \(n\), \(n\log n\), \(n^2\), \(2^n\), and \(n!\).
6. Use these tools to analyze loops and simple recurrences while understanding the limits of complexity models.

## 1. What Is a Sequence? Values Depending on Position

A **sequence** is an **ordered** collection of values indexed by position. For example:

\[
2,\ 5,\ 8,\ 11,\ 14,\dots
\]

We can write \(a_0=2\), \(a_1=5\), \(a_2=8\), ... and use the formula:

\[
a_k=2+3k,\qquad k=0,1,2,\dots
\]

The **index** \(k\) indicates position; the **value** \(a_k\) is the term at that position. Do not confuse \(a_k\) with \(k\). In programming, arrays are usually **0-indexed**, while many mathematical formulas start indexing at **1**; both are valid as long as the range is stated.

| Index \(k\) | 0 | 1 | 2 | 3 | 4 |
|---:|---:|---:|---:|---:|---:|
| Term \(a_k=2+3k\) | 2 | 5 | 8 | 11 | 14 |

### 1.1. Two Ways to Describe a Sequence

An **explicit formula** lets you compute a term directly from its index:

\[
a_k=2+3k.
\]

A **recurrence relation** defines each term using preceding terms:

\[
a_0=2,\qquad a_{k+1}=a_k+3.
\]

Both describe the same sequence. An explicit formula is convenient for jumping straight to the \(k\)-th term; a recurrence closely matches a loop implementation or a model of state updated step by step.

A recurrence less simple than an arithmetic progression is the Fibonacci sequence:

\[
F_0=0,\quad F_1=1,\quad F_n=F_{n-1}+F_{n-2}\ \ (n\ge2).
\]

The first terms are **0, 1, 1, 2, 3, 5, 8, ...**. The formula states the relationship among terms, yet **does not specify** whether to compute them via recursion or iteration: the same sequence can be computed by algorithms with vastly different costs.

### 1.2. Finite and Infinite Sequences

A finite sequence has \(n\) elements, e.g., \(a_0,a_1,\ldots,a_{n-1}\). An infinite sequence continues for every index in its defined domain. When writing sums or products, clarify the starting and ending indices.

The two expressions:

\[
\sum_{i=0}^{n-1} a_i \qquad\text{and}\qquad
\sum_{i=1}^{n} a_i
\]

both have **n terms**, yet they use **different indices**. If \(a_i=i\), the first sum is \(0+1+\cdots+(n-1)\), while the second is \(1+2+\cdots+n\). Index boundary mismatches are a common source of *off-by-one* bugs in algorithms.

## 2. Arithmetic Progressions: Adding a Fixed Amount Each Step

An **arithmetic progression** is a sequence where the difference between consecutive terms is a constant \(d\):

\[
a_{k+1}-a_k=d.
\]

Starting from \(a_0\), the \(k\)-th term is:

\[
\boxed{a_k=a_0+kd.}
\]

For example, the sequence **3, 7, 11, 15, 19** has \(a_0=3\), \(d=4\); the fifth term in 1-based counting (index \(k=4\)) is \(3+4\times4=19\).

### 2.1. Sum of the First n Terms of an Arithmetic Progression

For \(n\ge0\) terms \(a_0,\ldots,a_{n-1}\):

\[
S_n=a_0+a_1+\cdots+a_{n-1}
=\frac{n\bigl(2a_0+(n-1)d\bigr)}{2}.
\]

Equivalently:

\[
\boxed{S_n=\frac{n(a_0+a_{n-1})}{2}.}
\]

Intuition: pair the first term with the last term, the second with the second-to-last; every pair shares the same sum \(a_0+a_{n-1}\). The formula still holds when \(n\) is odd because the middle term equals the average of the first and last.

For **3, 7, 11, 15, 19**:

\[
S_5=\frac{5(3+19)}2=55.
\]

In programming, uniformly spaced sequences arise when stepping through indices with a fixed stride, incrementing counters, scheduling periodic samples, or dividing an interval into equal ticks.

## 3. Geometric Progressions: Multiplying by a Fixed Ratio Each Step

A **geometric progression** is a sequence where each term equals the previous term multiplied by a constant \(r\):

\[
b_{k+1}=r b_k,\qquad b_k=b_0 r^k.
\]

For example, with \(b_0=2\) and \(r=3\), we get **2, 6, 18, 54, ...**. The fourth term (index 3) is \(2\times3^3=54\).

### 3.1. Finite Sum of a Geometric Progression

For the first \(n\) terms with \(r\ne1\):

\[
G_n=b_0+b_0r+\cdots+b_0r^{n-1}
=b_0\,\frac{1-r^n}{1-r}.
\]

An equivalent form is:

\[
\boxed{G_n=b_0\,\frac{r^n-1}{r-1}\quad(r\ne1).}
\]

**Short proof:** write \(G_n=b_0+b_0r+\cdots+b_0r^{n-1}\), multiply both sides by \(r\), and subtract:

\[
\begin{aligned}
rG_n&=b_0r+b_0r^2+\cdots+b_0r^n,\\
G_n-rG_n&=b_0-b_0r^n,\\
(1-r)G_n&=b_0(1-r^n).
\end{aligned}
\]

Dividing by \(1-r\) when \(r\ne1\) gives the formula above.

If **\(r=1\)**, every term equals \(b_0\), so **\(G_n=nb_0\)**. Never plug \(r=1\) into a fraction with denominator \(1-r\).

For **2, 6, 18, 54**, the sum is:

\[
G_4=2\frac{3^4-1}{3-1}=2\times40=80.
\]

### 3.2. Sum of Powers of 2

A particularly frequent special case:

\[
\boxed{1+2+4+\cdots+2^{k-1}=2^k-1,\qquad k\ge0.}
\]

For example, \(1+2+4+8=15=2^4-1\). This formula counts total nodes in a complete binary tree by depth, or total data copied when a buffer doubles repeatedly.

When \(r>1\), **the last term dominates the sum**: for fixed \(r\), \(G_n\) grows on the same order as \(r^n\) when \(b_0>0\). When \(0<r<1\), terms shrink; the finite sum is bounded and approaches a limit:

\[
\sum_{k=0}^{\infty} b_0r^k=\frac{b_0}{1-r}
\quad\text{if }|r|<1.
\]

This is an **infinite series** with a convergence condition, distinct from a finite sum. If \(|r|\ge1\), this infinite-sum formula cannot be applied in general.

## 4. Summation Notation \(\sum\): Concise Writing and Exact Counting

The notation:

\[
\sum_{i=a}^{b} f(i)
\]

means adding the values \(f(a),f(a+1),\ldots,f(b)\) when \(a\le b\) with default step 1.

Example:

\[
\sum_{i=1}^{4}i^2
=1^2+2^2+3^2+4^2=30.
\]

In algorithm analysis, sums represent cumulative operations across iterations. If iteration \(i\) performs \(f(i)\) operations, total operations equal \(\sum f(i)\).

### 4.1. Basic Properties

For a constant \(c\):

\[
\sum_{i=a}^{b}c\,f(i)
=c\sum_{i=a}^{b}f(i).
\]

For two functions \(f,g\):

\[
\sum_{i=a}^{b}\bigl(f(i)+g(i)\bigr)
=\sum_{i=a}^{b}f(i)+\sum_{i=a}^{b}g(i).
\]

And when there are \(n\) terms:

\[
\sum_{i=1}^{n}c=cn.
\]

Careful: in general **summation does not distribute over multiplication** as \(\sum f(i)g(i)=(\sum f(i))(\sum g(i))\). The right-hand side contains many cross terms and usually differs from the left-hand side.

### 4.2. Empty Sum

By standard mathematical convention, if the index range is **empty**, the sum equals **0**:

\[
\sum_{i=1}^{0} f(i)=0.
\]

This matches a loop that executes zero times: if an accumulator starts at 0 and no additions run, the total remains 0. This convention keeps formulas and algorithms clean for \(n=0\).

## 5. Fundamental Sums You Must Recognize

### 5.1. Sum of Integers from 1 to n

\[
\boxed{\sum_{i=1}^{n}i=\frac{n(n+1)}2.}
\]

Example:

\[
1+2+3+4+5=15=\frac{5\times6}2.
\]

**Pairing argument:** let \(S=1+2+\cdots+n\); write it reversed as \(S=n+(n-1)+\cdots+1\). Adding term by term yields \(n\) pairs, each summing to \(n+1\):

\[
2S=n(n+1)\quad\Longrightarrow\quad S=\frac{n(n+1)}2.
\]

This formula directly counts index pairs \(i<j\) among \(n\) items: the first pairs with \(n-1\) items, the second with \(n-2\), and so on:

\[
(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}2.
\]

This is also the number of edges in a complete undirected graph on \(n\) vertices, or the number of unordered pairs chosen from \(n\) distinct items.

### 5.2. Zero-Indexed Sum

\[
\boxed{\sum_{i=0}^{n-1}i=\frac{n(n-1)}2,\qquad n\ge0.}
\]

For `n = 5`: \(0+1+2+3+4=10\). Do not mistakenly use \(n(n+1)/2\) for a loop running from **0 to n−1**.

### 5.3. Sum of the First Odd Numbers

\[
\boxed{\sum_{i=0}^{n-1}(2i+1)=n^2.}
\]

For example, \(1+3+5+7=16=4^2\). Each new odd number can be pictured as an **L-shaped strip of unit squares** turning an \((n-1)\times(n-1)\) square into an \(n\times n\) square.

### 5.4. Sum of Squares

\[
\boxed{\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6.}
\]

For example, \(1^2+2^2+3^2+4^2=1+4+9+16=30\). For large `n`, the numerator has degree \(n^3\), so this sum grows as **\(\Theta(n^3)\)**.

### 5.5. Sum of Cubes

\[
\boxed{\sum_{i=1}^{n}i^3
=\left(\frac{n(n+1)}2\right)^2.}
\]

For example, \(1+8+27=36=(1+2+3)^2\). The sum of cubes grows as **\(\Theta(n^4)\)**.

### 5.6. Telescoping Sum

If each term is the difference of two consecutive values:

\[
\sum_{i=1}^{n}\bigl(g(i+1)-g(i)\bigr)
=g(n+1)-g(1),
\]

because intermediate terms cancel out.

Example:

\[
\sum_{i=1}^{n}\frac{1}{i(i+1)}
=\sum_{i=1}^{n}\left(\frac1i-\frac1{i+1}\right)
=1-\frac1{n+1}.
\]

Telescoping sums arise when analyzing state changes: if step `i` moves quantity \(g\) from \(g(i)\) to \(g(i+1)\), the net change over many steps is simply **final level minus initial level**.

## 6. Harmonic Sum and Logarithmic Growth

The **harmonic sum** is:

\[
H_n=\sum_{i=1}^{n}\frac1i
=1+\frac12+\frac13+\cdots+\frac1n,\qquad n\ge1.
\]

Unlike arithmetic sums, it has no simple polynomial closed form. Despite having \(n\) terms, \(H_n\) grows very slowly. Useful bounds hold:

\[
\boxed{\ln(n+1)\le H_n\le1+\ln n,\qquad n\ge1.}
\]

These inequalities follow from comparing the area under \(y=1/x\) with unit-width rectangles. Since both bounds grow like \(\ln n\):

\[
H_n=\Theta(\log n).
\]

Inside **\(\Theta\)** notation, any fixed logarithm base greater than 1 differs only by a constant factor, so \(\log_2 n\) and \(\ln n\) are equivalent up to a constant multiple.

### 6.1. Why Does the Harmonic Sum Appear in Algorithms?

Suppose a process works across groups where the average cost at step \(i\) is proportional to \(1/i\). Total cost corresponds to \(H_n\), growing logarithmically rather than linearly. Another example is the expected number of maximum-value updates when scanning a random permutation under standard probability assumptions: the \(i\)-th element sets a new record with probability \(1/i\), so the expected number of updates is \(H_n\).

**Distinction:** \(\sum_{i=1}^{n}1/i\) is a **logarithmic** sum, whereas \(\sum_{i=1}^{n}i\) is a **quadratic** sum. Seeing \(\sum\) with \(n\) terms does not immediately reveal the complexity; you must inspect **the value of each term**.

## 7. Product Notation \(\prod\): Patterned Repeated Multiplication

The notation:

\[
\prod_{i=a}^{b}f(i)
=f(a)\times f(a+1)\times\cdots\times f(b).
\]

Example:

\[
\prod_{i=1}^{4}i=1\times2\times3\times4=24.
\]

Properties to remember:

- If any factor equals **0**, the entire product equals **0**.
- Multiplying the same number \(c\) exactly \(n\) times gives **\(c^n\)**.
- When the index range is empty, the **empty product equals 1**, because 1 is the multiplicative identity; this is dual to the empty sum equaling 0.

### 7.1. Factorial

\[
\boxed{n!=\prod_{i=1}^{n}i=1\times2\times\cdots\times n,\qquad n\ge1.}
\]

By convention, \(0!=1\). Example:

\[
5!=1\times2\times3\times4\times5=120.
\]

Factorial counts the ways to **order \(n\) distinct elements**. There are \(n\) choices for the first slot, \(n-1\) for the next, down to 1: by the product rule, there are \(n!\) permutations.

If we select and order \(k\) elements out of \(n\) distinct elements (\(0\le k\le n\)), the count is:

\[
P(n,k)=\frac{n!}{(n-k)!}.
\]

If we only **choose a subset** of \(k\) elements without caring about order:

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!}.
\]

For example, choosing 2 people from 5 gives \(\binom52=10\) pairs, while choosing an ordered **team lead and deputy** gives \(P(5,2)=20\) ways.

### 7.2. Products Grow Differently from Sums

The sum \(1+2+\cdots+n=\Theta(n^2)\), whereas the product \(1\times2\times\cdots\times n=n!\) grows vastly faster. A loop **multiplying iteratively** up to \(n!\) runs only \(n\) iterations, even though the **resulting value** grows like \(n!\).

This is an essential distinction:

> **The growth rate of the computed value** does not automatically equal **the time complexity to compute that value**.

For instance, multiplying integers 1 through `n` performs **n multiplications**. Treating each multiplication as constant cost gives \(O(n)\) steps. However, with arbitrary-precision integers, intermediate values gain more and more digits, so each multiplication costs more; a bit-level analysis requires a finer model.

## 8. Fundamental Growth Classes

In computer science, we care about **relative growth as input size \(n\) increases**, rather than a raw timing measured on one specific machine.

| Sample function | Name | Intuition when \(n\) is large |
|---|---|---|
| \(1\) | Constant | Roughly invariant with `n` |
| \(\log_2 n\) | Logarithmic | Doubling `n` adds only 1 |
| \(n\) | Linear | Doubling `n` doubles the value |
| \(n\log_2 n\) | Linearithmic | Grows faster than linear by a log factor |
| \(n^2\) | Quadratic | Doubling `n` quadruples the value |
| \(n^3\) | Cubic | Doubling `n` increases the value eightfold |
| \(2^n\) | Exponential | Incrementing `n` by 1 doubles the value |
| \(n!\) | Factorial | Increasing `n` to `n+1` multiplies by `n+1` |

For sufficiently large \(n\), these functions follow the growth hierarchy:

\[
1\prec\log n\prec n\prec n\log n\prec n^2\prec n^3\prec2^n\prec n!,
\]

where \(f\prec g\) means \(f(n)/g(n)\to0\) as \(n\to\infty\) on an appropriate domain.

### 8.1. A Concrete Numerical Table

| \(n\) | \(\log_2 n\) | \(n\) | \(n\log_2 n\) | \(n^2\) | \(2^n\) |
|---:|---:|---:|---:|---:|---:|
| 4 | 2 | 4 | 8 | 16 | 16 |
| 8 | 3 | 8 | 24 | 64 | 256 |
| 16 | 4 | 16 | 64 | 256 | 65,536 |
| 32 | 5 | 32 | 160 | 1,024 | 4,294,967,296 |

In this table, the commas in **65,536**, **1,024**, and **4,294,967,296** are thousands separators. Exponential growth rapidly dwarfs quadratic growth even when small initial values occasionally match.

### 8.2. Doubling the Input: An Intuitive Comparison

For large \(n\):

- **\(f(n)=n\):** \(f(2n)/f(n)=2\).
- **\(f(n)=n^2\):** ratio is 4.
- **\(f(n)=n^3\):** ratio is 8.
- **\(f(n)=\log_2 n\):** \(f(2n)=f(n)+1\), so the ratio approaches 1.
- **\(f(n)=n\log_2 n\):** \(f(2n)=2n(\log_2 n+1)\), so the ratio approaches 2.
- **\(f(n)=2^n\):** \(f(2n)/f(n)=2^n\), growing rapidly with `n`.

These are laws of **mathematical functions**, not promises that "a program runs slower by that exact factor" on real hardware. Actual runtime also reflects constant factors, allocation overhead, memory access patterns, data structures, and system load.

## 9. O, Ω, and Θ Notation: Describing Growth Rates Without Exact Timings

For non-negative functions \(f(n),g(n)\) for sufficiently large \(n\):

- **\(f(n)=O(g(n))\):** there exist a constant \(C>0\) and threshold \(n_0\) such that \(f(n)\le Cg(n)\) for all \(n\ge n_0\). This is an **asymptotic upper bound**.
- **\(f(n)=\Omega(g(n))\):** there exist a constant \(c>0\) and threshold \(n_0\) such that \(f(n)\ge cg(n)\) for all \(n\ge n_0\). This is an **asymptotic lower bound**.
- **\(f(n)=\Theta(g(n))\):** simultaneously \(O(g(n))\) and \(\Omega(g(n))\); the two functions have the same **asymptotic growth rate**.

Example:

\[
3n^2+5n+7=\Theta(n^2).
\]

For \(n\ge1\), \(3n^2\le 3n^2+5n+7\le15n^2\). Thus two fixed positive constants sandwich the expression by multiples of \(n^2\).

A function can belong to **multiple** `O` classes: both \(n=O(n)\) and \(n=O(n^2)\) are true. Saying an algorithm "has complexity \(O(n^2)\)" **does not automatically mean it is a tight bound**. When both matching upper and lower bounds are established, \(\Theta\) describes the rate more precisely.

**Note on cases:** to refer to worst-case, average-case, or best-case performance, **state it explicitly**. Big-O merely expresses an upper bound on **the function being analyzed**; it does not inherently mean "worst case".

## 10. From Sequences and Sums to Counting Loop Iterations

When reading a piece of code, answer two questions:

1. **How much work does each iteration or step perform?**
2. **How many times does that loop or step run?**

Then use an appropriate sum or product to count. The examples below assume basic index operations take constant cost, no I/O occurs, and \(n\) is a non-negative integer.

### 10.1. Linear Loop

~~~python
def count_once(n: int) -> int:
    count = 0
    for i in range(n):
        count += 1
    return count
~~~

`range(n)` for \(n\ge0\) yields \(n\) values: \(0,1,\ldots,n-1\). Therefore:

\[
T(n)=\sum_{i=0}^{n-1}1=n=\Theta(n).
\]

When \(n=0\), the loop does not run and returns 0. Keep this edge case in mind when deriving formulas.

### 10.2. Two Independent Loops

~~~python
def count_separate(n: int) -> int:
    count = 0
    for i in range(n):
        count += 1
    for j in range(n):
        count += 1
    return count
~~~

The total is \(n+n=2n=\Theta(n)\), **not \(n^2\)**. Sequential loops add their costs; only when one loop runs inside another do iteration counts typically multiply.

### 10.3. Two Rectangular Nested Loops

~~~python
def count_rectangle(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(n):
            count += 1
    return count
~~~

For each value of \(i\), there are \(n\) iterations of \(j\), across \(n\) values of \(i\):

\[
T(n)=\sum_{i=0}^{n-1}\sum_{j=0}^{n-1}1
=\sum_{i=0}^{n-1}n=n^2=\Theta(n^2).
\]

### 10.4. Two Triangular Nested Loops

~~~python
def count_triangle(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(i):
            count += 1
    return count
~~~

The inner loop runs **0, 1, 2, ..., n−1** times respectively:

\[
T(n)=\sum_{i=0}^{n-1}i
=\frac{n(n-1)}2=\Theta(n^2).
\]

For \(n=5\), total iterations equal \(0+1+2+3+4=10\), unlike the 25 of the rectangular loop. **Same \(\Theta(n^2)\) growth order** does not mean **the exact same operation count**.

### 10.5. Doubling Loop

~~~python
def count_doublings(n: int) -> int:
    count = 0
    size = 1
    while size < n:
        count += 1
        size *= 2
    return count
~~~

After \(k\) iterations, `size = 2**k`. For \(n\ge2\), the loop stops at the smallest integer \(k\) with \(2^k\ge n\), namely:

\[
k=\lceil\log_2 n\rceil.
\]

For \(n=8\), `size` takes values \(1\to2\to4\to8\), giving **3 iterations**. For \(n=9\), **4 iterations**. For \(n=0\) or \(n=1\), the loop does not run. Hence, if each iteration performs constant work, the cost is **\(\Theta(\log n)\) as \(n\to\infty\)**.

### 10.6. Halving Loop

~~~python
def count_halvings(n: int) -> int:
    count = 0
    while n > 1:
        count += 1
        n //= 2
    return count
~~~

For \(n\ge1\), the iteration count is \(\lfloor\log_2 n\rfloor\). For example, \(n=9\): \(9\to4\to2\to1\), running 3 iterations. For \(n=0\), it also returns 0, even though \(\log_2 0\) is **undefined**; handle boundaries explicitly rather than applying formulas blindly.

**General idea:** doubling or halving changes size exponentially, so **the number of steps to reach a threshold** typically grows logarithmically.

## 11. Total Cost Across Levels: Trees, Divide-and-Conquer, and Memory Allocation

### 11.1. Complete Binary Tree Structure

A tree with 1 node at level 0, 2 nodes at level 1, 4 nodes at level 2, ..., and \(2^{h}\) nodes at level \(h\) has total nodes:

\[
N=1+2+4+\cdots+2^h=2^{h+1}-1.
\]

This formula counts **nodes of a full binary tree across all levels 0 through h**. An arbitrary binary tree may lack nodes and thus has at most \(2^{h+1}-1\) nodes when height is the deepest level \(h\).

If a tree is kept **balanced** so node count roughly doubles per level, its height is typically \(\Theta(\log N)\). However, if the tree degenerates into a chain, height can be \(\Theta(N)\); never assume every binary tree has logarithmic height.

### 11.2. Divide-and-Conquer with Cost n Per Level

Suppose a problem of size \(n=2^k\) splits into **two subproblems of size n/2**, and non-recursive work at that level takes \(cn\) operations:

\[
T(n)=2T(n/2)+cn,\quad T(1)=d.
\]

At level 0 there is one problem of size `n`, with non-recursive cost \(cn\). At level 1 there are two problems of size `n/2`, totaling \(2c(n/2)=cn\). At level 2 there are four problems of size `n/4`, still totaling \(cn\). There are **k = log₂n** levels splitting from `n` down to 1, and \(n\) base cases at the leaves costing \(dn\).

\[
T(n)=cn\log_2 n+dn=\Theta(n\log n).
\]

This foundational model explains many divide-and-conquer algorithms, including **merge sort** under standard implementations and cost models. Recursion does not automatically yield \(O(n\log n)\): branching factor, subproblem size, and per-level work determine the outcome.

### 11.3. Doubling Capacity: Total Copy Operations

Suppose a dynamic array grows its capacity through **1, 2, 4, 8, ...**. Each time it fills up, a new buffer of double capacity is allocated and old elements are copied over. Before holding \(n\) elements, total elements copied across **all expansions** are bounded by:

\[
1+2+4+\cdots+2^{k-1}=2^k-1<2n
\]

if the final capacity is \(2^k\), with \(n\ge2\), \(2^{k-1}<n\), starting at capacity 1. For example, inserting 9 elements with a final expansion to capacity 16 copies \(1+2+4+8=15\) elements total: more than 9, yet still under \(2\times9\). Thus total copying work over `n` insertions is **\(O(n)\)**, even though **an individual insertion** can cost \(O(n)\) when resizing triggers.

This is the intuition behind **amortized cost**: \(O(n)\) total copying spread over \(n\) insertions yields \(O(1)\) amortized cost per insertion alongside constant-time element writes. To evaluate a specific library, check its documented growth strategy and performance guarantees.

## 12. Recurrences and Operation Count Estimates

Recurrences arise when an algorithm does some work at each step and calls itself on a smaller problem.

### 12.1. Reducing n by 1 Each Step

If:

\[
T(n)=T(n-1)+c,\quad T(0)=d,
\]

expanding gives:

\[
T(n)=d+\underbrace{c+c+\cdots+c}_{n\text{ times}}
=d+cn=\Theta(n)
\]

when \(c>0\). This is the simple model of processing one element and reducing the remaining size by 1.

### 12.2. Reducing n by 1, Doing n Operations Each Step

\[
T(n)=T(n-1)+cn,\quad T(0)=d.
\]

Expanding gives:

\[
T(n)=d+c\sum_{i=1}^{n}i
=d+c\frac{n(n+1)}2
=\Theta(n^2)
\]

when \(c>0\). The difference comes from **the amount of work per step**, not only the step count.

### 12.3. Halving Each Step

\[
T(n)=T(\lfloor n/2\rfloor)+c,\quad T(1)=d
\]

for \(n\ge1\) gives **\(\Theta(\log n)\)** for large `n`: the number of halvings before reaching 1 grows logarithmically. This pattern appears in binary search, assuming picking the midpoint and choosing a branch cost constant time.

**Never apply a recurrence while forgetting base cases.** Without specifying \(T(0)\) or \(T(1)\) and rounding behavior, code might fail to terminate on small inputs.

## 13. Proving Formulas by Induction

**Mathematical induction** proves a statement holds for every integer \(n\) in a specified range.

Example proof:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}2,\qquad n\ge1.
\]

**Base case:** for \(n=1\), the left-hand side is 1 and the right-hand side is \(1(1+1)/2=1\).

**Inductive hypothesis:** assume the formula holds for some \(n=k\ge1\):

\[
1+2+\cdots+k=\frac{k(k+1)}2.
\]

**Inductive step:** consider \(n=k+1\):

\[
\begin{aligned}
1+\cdots+k+(k+1)
&=\frac{k(k+1)}2+(k+1)\\
&=\frac{(k+1)(k+2)}2.
\end{aligned}
\]

This matches the formula for \(n=k+1\), so by the principle of induction, the formula holds for all \(n\ge1\).

### 13.1. Why Does Induction Relate to Loops?

A **loop invariant** has an analogous structure:

1. Holds before the first iteration (*initialization*).
2. If it holds before a step, it still holds after executing the step (*maintenance*).
3. When the loop ends, combine with the termination condition to deduce the result (*termination*).

For example, after processing indices \(0,1,\dots,k-1\), `total` equals \(\sum_{i=0}^{k-1}a_i\). This holds initially at \(k=0\) because the empty sum is 0; after adding \(a_k\), it holds for \(k+1\). At \(k=n\), the program returns the sum of the whole sequence.

Induction **proves correctness of formulas or algorithms**; passing a few test cases does not replace a proof for all valid inputs.

## 14. Python Practice: Computing Sequences, Sums, Products, and Step Counts

The snippets below are **educational examples** illustrating the formulas, not benchmarked runtime measurements.

### 14.1. Comparing Direct Summation vs. Formula

~~~python
def sum_first_n_loop(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    total = 0
    for i in range(1, n + 1):
        total += i
    return total


def sum_first_n_formula(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    return n * (n + 1) // 2


for n in (0, 1, 5, 10, 100):
    assert sum_first_n_loop(n) == sum_first_n_formula(n)
~~~

**Step-count model:** the loop performs \(n\) additions, whereas the formula uses a fixed number of multiplications, additions, and integer divisions — \(O(1)\) **in basic arithmetic operations**, assuming constant cost per operation. For very large arbitrary-precision Python integers, multiplication and storage do not have strictly constant cost in bit length.

### 14.2. Arithmetic and Geometric Progressions

~~~python
def arithmetic_sequence(first: int, difference: int, count: int):
    if count < 0:
        raise ValueError("count must be non-negative")
    return [first + i * difference for i in range(count)]


def geometric_sequence(first: int, ratio: int, count: int):
    if count < 0:
        raise ValueError("count must be non-negative")
    return [first * ratio**i for i in range(count)]


assert arithmetic_sequence(3, 4, 5) == [3, 7, 11, 15, 19]
assert geometric_sequence(2, 3, 4) == [2, 6, 18, 54]
assert arithmetic_sequence(3, 4, 0) == []
~~~

Building a list of \(n\) elements requires **\(\Omega(n)\) space for the elements themselves** in a fixed-size element model. If only one term \(a_k\) is needed, compute it directly by formula without materializing the entire sequence.

### 14.3. Computing Factorial Iteratively

~~~python
def factorial(n: int) -> int:
    if n < 0:
        raise ValueError("factorial requires n >= 0")
    product = 1
    for i in range(2, n + 1):
        product *= i
    return product


assert factorial(0) == 1
assert factorial(1) == 1
assert factorial(5) == 120
~~~

Here `product` starts at 1 because the **empty product equals 1**. Starting at 0 would make every result 0 regardless of subsequent factors.

### 14.4. Counting Pairwise Comparisons

~~~python
def count_unordered_pairs(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(i + 1, n):
            count += 1
    return count


for n in (0, 1, 2, 5, 10):
    assert count_unordered_pairs(n) == n * (n - 1) // 2
~~~

For \(n\) distinct indexed items, this snippet counts each pair \(i<j\) once. The formula matches **\((n-1)+(n-2)+\cdots+1\)**. Both \(n=0\) and \(n=1\) yield 0 pairs.

## 15. From Mathematics to Software Design Choices

### 15.1. Algorithms and Data Structures

If an element is searched frequently, choosing the right data structure can change the growth law. Scanning an unstructured list typically examines up to **n elements** in the worst case; binary search on a **sorted** array needs only **\(\log n\)** comparisons. However, initial sorting and update costs must be included when comparing an entire workflow.

A hash table can offer near-constant expected lookup cost under suitable models, yet one cannot claim every operation on every input is `O(1)`. Sequences and sums help state each type of cost conditionally.

### 15.2. Operating Systems and Memory

A program growing a buffer incrementally can trigger repeated copies. Growing by a fixed unit and copying all data each time can yield \(1+2+\cdots+n=\Theta(n^2)\) total work. Growing by powers of 2 bounds total copying by a **geometric series**, giving linear total cost in the appropriate model.

However, copy operations are not the entire runtime observed by the OS: allocation, paging, disk access, CPU caches, and system load all affect measurements.

### 15.3. Computer Networks

Sending \(n\) packets with a fixed per-packet processing cost yields linear total processing. If a protocol or program exchanges messages between **every pair of nodes**, the pair count is \(n(n-1)/2\), growing quadratically. Sequences and sums predict communication volume, while actual latency also depends on round-trip time, throughput, concurrent connections, and network limits.

### 15.4. Databases

Scanning all \(n\) rows to apply a constant-time predicate models as **\(\Theta(n)\)** work in rows read. Combining every row of an `n`-row table A with every row of an `m`-row table B can produce **\(nm\)** candidate pairs under a nested-loop model, though a real DBMS may pick another plan (such as an index scan or hash join).

Therefore, formulas like \(n\), \(n\log n\), or \(nm\) model **specific execution strategies**, rather than claiming every SQL query always runs in one fixed asymptotic class.

## 16. Common Calculation and Reasoning Errors

| Mistake | Example | Fix |
|---|---|---|
| Off-by-one index limits | Using \(n(n+1)/2\) for \(\sum_{i=0}^{n-1}i\) | Count terms and test small `n` |
| Confusing sequence with sum | \(a_n=2^n\) does not mean \(\sum_{i=0}^{n}a_i=2^n\) | Separate single term from sum of terms |
| Confusing sum with product | \(\sum i\) and \(\prod i\) grow very differently | Use the right symbol and operation |
| Forgetting empty cases | Assigning the same value to empty sum and empty product | Remember empty sum = 0, empty product = 1 |
| Applying geometric sum with \(r=1\) | Dividing by \(1-r=0\) | Handle \(G_n=nb_0\) separately |
| Evaluating \(\log 0\) | Counting halving loops for \(n=0\) | Handle boundary inputs outside the log formula |
| Assuming two loops always mean \(n^2\) | Two sequential loops of `n` iterations each | Add sequential blocks; check nesting |
| Confusing output value with runtime | "Computing \(n!\) must take \(n!\) steps." | Count the algorithm's operations |
| Confusing `O` with `Θ` | Having an upper bound and claiming a tight rate | Prove a matching lower bound if needed |
| Ignoring arithmetic assumptions | Treating arbitrary-precision integer multiplication as O(1) | State operation-cost vs. bit-cost model |

**Quick formula sanity check:** always plug in \(n=0\) (if in domain), \(n=1\), and a small value like \(n=4\) by direct addition/multiplication. Small checks do not replace proofs, yet quickly catch index or sign errors.

## 17. Practice Exercises

**Exercise 1 — Sequences and Indices.** Given \(a_0=5\), \(a_{k+1}=a_k+4\). Write \(a_k\), the first five terms, and their sum.

**Exercise 2 — Geometric Sum.** Compute \(3+6+12+24+48\) by formula; if one more term is appended, what is the new term?

**Exercise 3 — Basic Sums.** Compute \(\sum_{i=0}^{9}i\) and \(\sum_{i=1}^{10}i\). Explain why the results differ even though each sum has 10 terms.

**Exercise 4 — Sum of Odd Numbers.** Compute \(1+3+\cdots+19\) without adding term by term. How many terms are there?

**Exercise 5 — Products and Permutations.** Compute \(6!\). How many ways are there to choose 2 ordered distinct roles from 6 people, and how many ways to choose an unordered group of 2 people?

**Exercise 6 — Counting Loop Iterations.** For \(n=6\), how many times does the inner body of `for i in range(n): for j in range(i): ...` execute? Write the formula in `n` and its \(\Theta\) order.

**Exercise 7 — Doubling and Halving.** Given `size=1`, loop `size*=2` while `size<n`. For \(n=17\), how many iterations run? For \(n=16\)? Explain using powers of 2.

**Exercise 8 — Harmonic Sum.** Write \(H_4\) as an exact reduced fraction. From \(\ln(n+1)\le H_n\le1+\ln n\), state the growth order of \(H_n\).

**Exercise 9 — Recurrence.** Given \(T(0)=1\) and \(T(n)=T(n-1)+2n\), find a closed formula for \(T(n)\) and its growth order for large `n`.

**Exercise 10 — Divide-and-Conquer.** For \(n=16\) and recurrence \(T(n)=2T(n/2)+n\), \(T(1)=1\): what is the total non-recursive cost at each split level? Compute \(T(16)\).

**Exercise 11 — Choosing the Right Model.** An engineering team says "The loop returns \(2^n\), so the algorithm has complexity \(O(2^n)\)." Is this claim sufficiently justified? Provide a counterexample.

**Exercise 12 — Design Thinking.** A system checks every pair of servers in a network of \(n\) servers. If server count increases from 100 to 200, by what factor does the number of unordered pairs grow? Compare the exact ratio with the asymptotic ratio.

### Hints and Answers

1. \(a_k=5+4k\). First five terms: **5, 9, 13, 17, 21**; sum \(5(5+21)/2=\mathbf{65}\).
2. Geometric progression \(b_0=3\), \(r=2\), \(n=5\). Sum \(3(2^5-1)=\mathbf{93}\); next term is **96**.
3. \(\sum_{i=0}^{9}i=9\times10/2=\mathbf{45}\); \(\sum_{i=1}^{10}i=10\times11/2=\mathbf{55}\). The second drops 0 and includes 10.
4. There are **10** odd terms from 1 to 19; sum equals \(10^2=\mathbf{100}\).
5. \(6!=\mathbf{720}\). Two ordered roles: \(6\times5=\mathbf{30}\) ways; unordered pair: \(\binom62=\mathbf{15}\) ways.
6. \(0+1+2+3+4+5=\mathbf{15}\); generally \(n(n-1)/2=\Theta(n^2)\).
7. For \(n=17\), values after each iteration are \(2,4,8,16,32\): **5 iterations**. For \(n=16\): **4 iterations**. In general \(\lceil\log_2 n\rceil\) for \(n\ge2\).
8. \(H_4=1+\tfrac12+\tfrac13+\tfrac14=\mathbf{25/12}\); the two logarithmic bounds imply \(\Theta(\log n)\).
9. \(T(n)=1+2\sum_{i=1}^{n}i=\mathbf{1+n(n+1)}=\Theta(n^2)\).
10. Each non-leaf level totals **16**: problem sizes 16, 8, 4, 2 across **4 levels**. The leaf level has 16 base cases \(T(1)=1\), totaling 16; so \(T(16)=4\times16+16=\mathbf{80}\).
11. Not justified. For instance, code simply returning `2 ** n` has very few source-level operations; output value grows exponentially while step count depends on the arithmetic model. If writing out the entire binary output is required, account for output bit length (\(n+1\) bits for \(2^n\)) and generation/storage cost.
12. For 100 servers: \(100\times99/2=\mathbf{4,950}\) pairs. For 200 servers: \(200\times199/2=\mathbf{19,900}\) pairs. Exact ratio \(19900/4950\approx\mathbf{4.02}\), approaching **4** for large `n`, consistent with quadratic growth.

## 18. Self-Assessment Checklist

- [ ] I can distinguish a **term \(a_k\)** from its **index \(k\)** and from a sum of terms.
- [ ] I recognize **arithmetic** and **geometric progressions** and can write their explicit and recursive formulas.
- [ ] I can read index bounds in \(\sum\) and \(\prod\), including empty ranges.
- [ ] I can compute \(\sum i\), \(\sum i^2\), sums of odd numbers, and finite geometric sums.
- [ ] I remember \(0!=1\) and distinguish **sums** from **products** and **factorials**.
- [ ] I understand why the harmonic sum grows logarithmically.
- [ ] I distinguish \(O\), \(\Omega\), and \(\Theta\), as well as upper bounds from tight growth orders.
- [ ] I can count **sequential**, **nested**, **triangular**, and **doubling/halving** loops using sums or logarithms.
- [ ] I can compute total cost across tree levels or simple recurrences.
- [ ] I do not confuse the growth rate of the **computed value** with the cost of **executing the computation**.
- [ ] I state operation-cost and domain assumptions before concluding complexity.

**Core takeaway:** **sequences** describe values evolving step by step; **sums** accumulate work; **products** model repeated choices or multiplicative factors. With these tools, we recognize growth laws and explain why algorithms diverge dramatically as inputs scale. Mastering them leads from small counting problems to algorithm analysis, data structures, memory management, networking, and data processing in real systems.
