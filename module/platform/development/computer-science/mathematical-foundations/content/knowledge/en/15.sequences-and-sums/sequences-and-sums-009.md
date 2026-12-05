# Double sums and swapping summation order

In a nested loop, a program can traverse many index pairs `(i,j)` and add a value at each pair. Mathematics describes that operation using a **double sum**. When the index domain is a rectangle, we can sum row by row or column by column. When the bounds of the inner loop depend on the outer loop, the index domain often has a triangular shape; to swap the summation order, we must accurately re-describe the domain of index pairs.

For finite sums, changing the order of addition does not alter the result because addition is commutative and associative. However, the bounds of the two nested sums may change. Swapping the order correctly requires keeping the set of summed index pairs identical, without omitting or double-counting any pair.

This lesson belongs to the **Sequences and Summations** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, where summation notation helps model iterative computations, count operations, and analyze algorithms. The lesson focuses on the definition of finite double sums, sums over rectangular and non-rectangular domains, how to swap summation order, along with applications in nested loops and pair counting.

After the lesson, you can:

- Read and interpret double sum notation `ΣᵢΣⱼ aᵢⱼ`.
- Represent a sum over a finite index domain as a set of pairs `(i,j)`.
- Swap the order of two sums over a rectangular domain while keeping the bounds unchanged.
- Swap the order of sums over a triangular or dependent domain by re-describing the bounds.
- Verify whether an order swap preserves the index set.
- Use double sums to count pairs, sum matrices, and analyze the iteration count of algorithms.

## 1. What is a double sum?

Given two finite index sets I, J and a value `aᵢⱼ` corresponding to each pair `(i,j)∈I×J`. The **double sum** of these values is:

\[
\boxed{\sum_{i\in I}\sum_{j\in J}a_{ij}.}
\]

We interpret the notation from inside to outside:

1. Hold i fixed, compute the sum over j: `Σⱼ aᵢⱼ`.
2. Add those sums over all i in I.

Since I and J are finite, each sum has finitely many terms and the entire computation terminates.

### Small example

Given `I={1,2}` and `J={1,2,3}`, with `aᵢⱼ=i+j`. Then:

\[
\begin{aligned}
\sum_{i=1}^{2}\sum_{j=1}^{3}(i+j)
&=[(1+1)+(1+2)+(1+3)]\\
&\quad+[(2+1)+(2+2)+(2+3)]\\
&=2+3+4+3+4+5\\
&=21.
\end{aligned}
\]

It can be grouped by i:

\[
\begin{aligned}
&\sum_{j=1}^{3}(1+j)+\sum_{j=1}^{3}(2+j)\\
&=(2+3+4)+(3+4+5)=21.
\end{aligned}
\]

### Value table and reading by rows

With `aᵢⱼ=i+j`:

| i \\ j | 1 | 2 | 3 | Row sum |
|---:|---:|---:|---:|---:|
| 1 | 2 | 3 | 4 | 9 |
| 2 | 3 | 4 | 5 | 12 |
| **Column sum** | **5** | **7** | **9** | **21** |

The double sum equals the sum of all cells in the table. Summing by rows gives `9+12=21`; summing by columns gives `5+7+9=21`.

## 2. Swapping summation order on a rectangular domain

With fixed integer bounds m,n,p,q, we have:

\[
\boxed{
\sum_{i=m}^{n}\sum_{j=p}^{q}a_{ij}
=\sum_{j=p}^{q}\sum_{i=m}^{n}a_{ij}.
}
\]

The left-hand side sums over j inside and then over i outside. The right-hand side sums over i inside and then over j outside. Both sides add each element `aᵢⱼ` exactly once for:

\[
m\le i\le n,\qquad p\le j\le q.
\]

### Why can the order be swapped?

The index set of both expressions is the Cartesian product:

\[
S=\{(i,j)\mid m\le i\le n,\ p\le j\le q\}.
\]

Swapping the order only changes how the elements of S are grouped into rows or columns. Every pair `(i,j)` still appears exactly once. Because finite addition is associative and commutative, the sum does not change.

### Example

Compute:

\[
S=\sum_{i=1}^{2}\sum_{j=1}^{3}(2i-j).
\]

Sum over j first:

\[
\begin{aligned}
S&=[(2-1)+(2-2)+(2-3)]\\
 &\quad+[(4-1)+(4-2)+(4-3)]\\
 &=0+6=6.
\end{aligned}
\]

Swap the order:

\[
S=\sum_{j=1}^{3}\sum_{i=1}^{2}(2i-j).
\]

Compute column by column:

\[
\begin{aligned}
S&=[(2-1)+(4-1)]\\
 &\quad+[(2-2)+(4-2)]\\
 &\quad+[(2-3)+(4-3)]\\
 &=4+2+0=6.
\end{aligned}
\]

Summing by rows also gives row i=1 as `1+0+(−1)=0`, row i=2 as `3+2+1=6`, total equal to 6. Both ways equal 6.

## 3. Dependent index domains: triangular sums

Not every double sum has fixed inner bounds. Consider:

\[
S=\sum_{i=1}^{n}\sum_{j=1}^{i}a_{ij}.
\]

For each i, the index j runs from 1 to i. The set of index pairs is:

\[
T=\{(i,j)\mid1\le j\le i\le n\}.
\]

This is a triangular domain consisting of pairs on or above/below the diagonal depending on axis orientation. If we swap the order, we must describe the same set T in terms of j first:

\[
1\le j\le n,\qquad j\le i\le n.
\]

Therefore:

\[
\boxed{
\sum_{i=1}^{n}\sum_{j=1}^{i}a_{ij}
=\sum_{j=1}^{n}\sum_{i=j}^{n}a_{ij}.
}
\]

### Visualizing the index domain

For n=4, the pairs `(i,j)` taken are:

```text
i là hàng, j là cột

          j=1  j=2  j=3  j=4
i=1        x
i=2        x    x
i=3        x    x    x
i=4        x    x    x    x
```

In the original summation order, we go row by row: row i=1 has j=1; row i=2 has j=1,2; row i=3 has j=1,2,3; row i=4 has j=1,2,3,4.

After swapping the order, we go column by column: column j=1 has i=1,2,3,4; column j=2 has i=2,3,4; column j=3 has i=3,4; column j=4 has i=4. Every cell is still taken exactly once.

### Numerical example

Compute:

\[
S=\sum_{i=1}^{3}\sum_{j=1}^{i}(i+j).
\]

In the original order:

\[
\begin{aligned}
S&=(1+1)+[(2+1)+(2+2)]\\
 &\quad+[(3+1)+(3+2)+(3+3)]\\
 &=2+(3+4)+(4+5+6)\\
 &=2+7+15=24.
\end{aligned}
\]

Swap the order:

\[
S=\sum_{j=1}^{3}\sum_{i=j}^{3}(i+j).
\]

Expand by column:

\[
\begin{aligned}
S&=[(1+1)+(2+1)+(3+1)]\\
 &\quad+[(2+2)+(3+2)]\\
 &\quad+[(3+3)]\\
 &=2+3+4+4+5+6\\
 &=24.
\end{aligned}
\]

The two ways group the same six index pairs, so they yield the same result.

## 4. Swapping order with a reversed triangular domain

Another common form is:

\[
S=\sum_{i=1}^{n-1}\sum_{j=1}^{n-i}a_{ij}.
\]

The index domain is:

\[
S_I=\{(i,j)\mid i\ge1,\ j\ge1,\ i+j\le n\}.
\]

With j fixed, i runs from 1 to `n−j`, while j runs from 1 to `n−1`. Therefore:

\[
\boxed{
\sum_{i=1}^{n-1}\sum_{j=1}^{n-i}a_{ij}
=\sum_{j=1}^{n-1}\sum_{i=1}^{n-j}a_{ij}.
}
\]

For example with n=5 and `aᵢⱼ=1`, the original sum has:

\[
4+3+2+1=10
\]

terms. After swapping the order, the number of terms for each j is also:

\[
4+3+2+1=10.
\]

This is a way to count the number of positive integer pairs `(i,j)` satisfying `i+j≤5`.

## 5. General method for swapping order

When the bounds of the inner sum depend on the outer variable, do not mechanically swap the two summation symbols. Start from the domain of index pairs.

Suppose the sum has the form:

\[
S=\sum_{i=a}^{b}\sum_{j=L(i)}^{U(i)}a_{ij}.
\]

The index set is:

\[
\mathcal I=\{(i,j)\mid a\le i\le b,\ L(i)\le j\le U(i)\}.
\]

To put j on the outside, perform:

1. Determine the minimum and maximum values that j can take over the entire domain.
2. Hold j fixed and find all i satisfying the original inequalities.
3. Write the new lower and upper bounds of i in terms of j.
4. Verify that the described pairs `(i,j)` equal the original set `𝓘` exactly.
5. Rewrite the sum in the new order and verify with a small example.

### Example: domain between two lines

Consider:

\[
S=\sum_{i=1}^{4}\sum_{j=i}^{4}a_{ij}.
\]

Index domain:

\[
\mathcal I=\{(i,j)\mid1\le i\le4,\ i\le j\le4\}.
\]

Holding j fixed, we have `1≤j≤4` and `1≤i≤j`. Therefore:

\[
\boxed{
\sum_{i=1}^{4}\sum_{j=i}^{4}a_{ij}
=\sum_{j=1}^{4}\sum_{i=1}^{j}a_{ij}.
}
\]

For n=4, the domain consists of the pairs:

```text
          j=1  j=2  j=3  j=4
i=1        x    x    x    x
i=2             x    x    x
i=3                  x    x
i=4                       x
```

In the original form, we go row by row from the main diagonal to the right. In the new form, we go column by column from row 1 down to the main diagonal. Both ways traverse the same set of cells.

## 6. Factoring a double sum into single sums

On a rectangular domain, if the term factors into a product of a function depending only on i and a function depending only on j:

\[
a_{ij}=u_i v_j,
\]

then:

\[
\boxed{
\sum_{i=m}^{n}\sum_{j=p}^{q}u_i v_j
=\left(\sum_{i=m}^{n}u_i\right)
\left(\sum_{j=p}^{q}v_j\right).
}
\]

Indeed, for fixed i, `uᵢ` does not depend on j, so:

\[
\sum_{j=p}^{q}u_i v_j
=u_i\sum_{j=p}^{q}v_j.
\]

Continuing to sum over i:

\[
\sum_{i=m}^{n}u_i\left(\sum_{j=p}^{q}v_j\right)
=\left(\sum_{j=p}^{q}v_j\right)\sum_{i=m}^{n}u_i.
\]

### Example

\[
\sum_{i=1}^{3}\sum_{j=1}^{2}ij
=\left(1+2+3\right)(1+2)=6\cdot3=18.
\]

Computing directly also gives:

\[
(1+2)+(2+4)+(3+6)=3+6+9=18.
\]

The rectangular domain condition is important: if the bounds of j depend on i, we cannot automatically factor into a product of two independent sums as above.

## 7. Double sums with a constant and element counting

If each index pair contributes 1, the double sum counts the number of pairs in the domain:

\[
\sum_{(i,j)\in\mathcal I}1=|\mathcal I|.
\]

For a rectangular domain with m values of i and n values of j:

\[
\sum_{i=1}^{m}\sum_{j=1}^{n}1=mn.
\]

For the triangular domain `1≤j≤i≤n`:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}1
=1+2+\cdots+n
=\frac{n(n+1)}2.
\]

This result counts the number of pairs `(i,j)` satisfying `1≤j≤i≤n`, or the number of index pairs with `j≤i`.

If the diagonal is excluded, i.e., taking only `1≤j<i≤n`, the number of pairs is:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i-1}1
=0+1+\cdots+(n-1)
=\frac{n(n-1)}2.
\]

This is the number of unordered pairs of two distinct indices chosen from n indices.

## 8. Applications in nested loops and algorithm analysis

Double sums directly describe the number of times a loop body executes when each iteration is identified by an index pair.

### Rectangular loop

```text
for i = 1 to m:
    for j = 1 to n:
        process(i, j)
```

The loop body executes exactly:

\[
\sum_{i=1}^{m}\sum_{j=1}^{n}1=mn
\]

times. If each processing step takes constant time, the running time is `Θ(mn)`.

### Triangular loop

```text
for i = 1 to n:
    for j = 1 to i:
        process(i, j)
```

The number of executions is:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}1
=\frac{n(n+1)}2.
\]

Therefore the complexity is `Θ(n²)`. Having the inner loop run i times instead of n times does not make the loop linear; the total number of iterations still grows quadratically.

### Counting comparisons between elements

Suppose an algorithm compares each pair of positions `i<j` exactly once:

```text
for i = 1 to n - 1:
    for j = i + 1 to n:
        compare(A[i], A[j])
```

The number of comparisons is:

\[
\sum_{i=1}^{n-1}\sum_{j=i+1}^{n}1
=\frac{n(n-1)}2.
\]

Swapping the order:

\[
\sum_{j=2}^{n}\sum_{i=1}^{j-1}1
=\sum_{j=2}^{n}(j-1)
=\frac{n(n-1)}2.
\]

Both ways of counting describe the same set of pairs `i<j`: one fixes i, the other fixes j.

### Sum of matrix elements

For a matrix A with m rows and n columns, the sum of all elements is:

\[
S=\sum_{i=1}^{m}\sum_{j=1}^{n}A_{ij}.
\]

We can traverse by row or by column:

```text
sum = 0
for i = 1 to m:
    for j = 1 to n:
        sum = sum + A[i][j]
```

Swapping the traversal order:

```text
sum = 0
for j = 1 to n:
    for i = 1 to m:
        sum = sum + A[i][j]
```

The two loops add the same m·n elements and therefore yield the same sum. In real programs, traversal order can affect cache performance due to how the matrix is stored in row-major or column-major order, even though the mathematical result does not change.

## 9. Caution when swapping order for infinite sums

This lesson considers **finite sums**. With finitely many terms, addition is commutative and associative, so swapping the order poses no convergence issues.

For infinite sums, this conclusion cannot be generalized arbitrarily. If a double series is not absolutely convergent, changing the order may change the sum or cause the sum to no longer be defined in the same way. Theorems for swapping the order of infinite sums require separate convergence assumptions.

For example, Fubini's theorem for series or integrals has appropriate convergence conditions; one must not use finite-sum rules to swap the order of an unverified infinite sum. When a problem has finite bounds, we do not face this convergence obstacle.

## 10. Common mistakes

- **Swapping two summation signs while keeping dependent bounds unchanged:** if the inner bound depends on the outer variable, the new bounds must be derived from the same index domain.
- **Omitting pairs on the boundary:** one must check whether inequalities have `≤` or `<`.
- **Counting a pair twice:** clarify whether the domain includes both `(i,j)` and `(j,i)` or only one of them.
- **Confusing row sums with column sums:** the final total is the same, but intermediate sums differ.
- **Factoring into a product of two sums on a triangular domain:** the formula factoring a sum into a product requires a rectangular product domain and terms factorable as `uᵢvⱼ`.
- **Using invalid bounds:** when solving conditions for i in terms of j, all original constraints must be preserved.
- **Confusing a double sum with the product of two sums:** `ΣᵢΣⱼ aᵢⱼ` does not in general equal `(Σᵢ aᵢ)(Σⱼ aⱼ)`.
- **Not checking a small example:** substituting n with 2 or 3 and listing the pairs often helps detect wrong bounds.
- **Swapping the order of infinite sums without checking convergence:** the rules in this lesson apply directly only to finite sums.
- **Equating iteration count with complexity while ignoring loop body cost:** a double sum counts iterations; if each iteration has non-constant cost, the corresponding cost must be summed.

## 11. Procedure for swapping the order of a finite double sum

When encountering a double sum whose order needs to be swapped, follow these steps:

1. **Write the index domain:** convert the bounds into conditions on the pair `(i,j)`.
2. **Draw or list the domain:** for small n, make a cell grid or list of pairs to clearly see the boundaries.
3. **Choose the new outer variable:** determine the minimum and maximum values of that variable.
4. **Find the bounds of the new inner variable:** hold the outer variable fixed and solve the original inequalities.
5. **Write the new sum:** place the correct lower bound, upper bound, and summation order.
6. **Verify both domains:** ensure both forms select the exact same set of pairs, each pair once.
7. **Test small values:** expand with n=2 or n=3 to catch errors.
8. **Compute the sum:** only after confirming domain equivalence, proceed to simplify or compute.

| Original domain form | Form after swapping order |
|---|---|
| `m≤i≤n`, `p≤j≤q` | `p≤j≤q`, `m≤i≤n` |
| `1≤j≤i≤n` | `1≤j≤n`, `j≤i≤n` |
| `i≥1`, `j≥1`, `i+j≤n` | `1≤j≤n−1`, `1≤i≤n−j` |
| `1≤i≤n`, `i≤j≤n` | `1≤j≤n`, `1≤i≤j` |

## 12. Self-check exercises

**Exercise 1 – Sum over a rectangle.** Compute \(\sum_{i=1}^{2}\sum_{j=1}^{3}(i+2j)\) by summing by rows, then swap the order and sum by columns. Verify both results.

**Exercise 2 – Triangular domain.** Rewrite \(\sum_{i=1}^{5}\sum_{j=1}^{i}a_{ij}\) with j on the outside and i on the inside. Explain the new bounds using inequalities on the index domain.

**Exercise 3 – Reversed triangular domain.** Swap the order of \(\sum_{i=1}^{5}\sum_{j=1}^{6-i}a_{ij}\). Clearly write the domain of index pairs before and after swapping.

**Exercise 4 – Domain above the diagonal.** Swap the order of \(\sum_{i=1}^{n}\sum_{j=i}^{n}a_{ij}\). With n=3, list all index pairs to verify.

**Exercise 5 – Pair counting.** Use a double sum to count the number of pairs `(i,j)` satisfying `1≤i<j≤n`. Then explain why the result equals `n(n−1)/2`.

**Exercise 6 – Factoring sums.** Prove on a rectangular domain that \(\sum_{i=1}^{m}\sum_{j=1}^{n}u_iv_j=(\sum_{i=1}^{m}u_i)(\sum_{j=1}^{n}v_j)\). State why this formula cannot be applied directly to a dependent triangular domain.

**Exercise 7 – Loop analysis.** Given an outer loop running `i=1..n` and an inner loop running `j=i..n`. Write the sum counting the number of iterations, swap the summation order, and determine the asymptotic complexity.

**Exercise 8 – Matrix sum.** Describe two traversal orders to compute the sum of elements of an m×n matrix. Prove both ways give the same result and the same number of element accesses.

**Synthesis exercise:** An algorithm traverses all index pairs `(i,j)` with `1≤i≤n` and `i≤j≤n`, then performs a check with constant cost. Write the sum counting the number of checks; swap the order of the two sums; list the index domain when n=4; compute the number of checks in closed form; and deduce a tight asymptotic bound. Explain how to verify that swapping the order does not drop or duplicate any pair.

Finite double sums add values associated with a domain of index pairs. On a rectangular domain, swapping the order only changes row and column grouping. On a dependent domain, one must rewrite the domain using inequalities and then derive the new bounds. Keep the set of index pairs unchanged before computing the sum to ensure the order swap is accurate.
