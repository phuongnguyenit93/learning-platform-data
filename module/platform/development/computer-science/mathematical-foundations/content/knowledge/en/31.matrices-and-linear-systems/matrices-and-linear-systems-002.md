# Addition, multiplication, transposition, and matrix algebra

## 1. Matrices and dimensions

A matrix is a rectangular array of elements arranged in rows and columns. A matrix with \(m\) rows and \(n\) columns is called a matrix of dimensions \(m\times n\).

We usually denote

\[
A=(a_{ij})_{m\times n},
\]

where \(a_{ij}\) is the element in row \(i\), column \(j\). The row index precedes the column index.

Example:

\[
A=
\begin{bmatrix}
1&2&0\\
-1&3&4
\end{bmatrix}
\]

is a \(2\times3\) matrix. This matrix has 2 rows and 3 columns.

Dimensions are required information when performing matrix operations. Two matrices can only be added together when they have the same dimensions; matrix multiplication requires the number of columns of the left matrix to equal the number of rows of the right matrix.

In computer science, matrices often represent tabular data, linear transformations, weights between nodes in a network, or computations on multiple vectors simultaneously.

## 2. Matrix addition

Two matrices \(A=(a_{ij})\) and \(B=(b_{ij})\) of the same dimensions \(m\times n\) can be added entrywise:

\[
\boxed{A+B=(a_{ij}+b_{ij})_{m\times n}.}
\]

The element in row \(i\), column \(j\) of the sum equals the sum of the two elements at the same position in \(A\) and \(B\).

**Example.**

\[
A=
\begin{bmatrix}
1&2\\
-1&3
\end{bmatrix},
\qquad
B=
\begin{bmatrix}
4&0\\
2&5
\end{bmatrix}.
\]

Then,

\[
A+B=
\begin{bmatrix}
1+4&2+0\\
-1+2&3+5
\end{bmatrix}
=
\begin{bmatrix}
5&2\\
1&8
\end{bmatrix}.
\]

Subtraction is defined similarly:

\[
A-B=(a_{ij}-b_{ij})_{m\times n}.
\]

Therefore, two matrices must have the same number of rows and the same number of columns to be added or subtracted.

### 2.1. Zero matrix and additive inverse

The zero matrix \(0_{m\times n}\) is the matrix of the same dimensions whose every element is 0. It acts as the additive identity element:

\[
A+0_{m\times n}=0_{m\times n}+A=A.
\]

The additive inverse (negative) of \(A\), denoted \(-A\), is formed by negating every element:

\[
-A=(-a_{ij}).
\]

Therefore,

\[
A+(-A)=0_{m\times n}.
\]

## 3. Multiplying a matrix by a scalar

Let \(c\) be a real number (or an element of the scalar field). The scalar product of \(c\) with matrix \(A\) is defined by multiplying every element of \(A\) by \(c\):

\[
\boxed{cA=(ca_{ij})_{m\times n}.}
\]

Example:

\[
-2
\begin{bmatrix}
1&-3\\
0&4
\end{bmatrix}
=
\begin{bmatrix}
-2&6\\
0&-8
\end{bmatrix}.
\]

Scalar multiplication does not change matrix dimensions. It only changes the values of the elements.

If each row or column is viewed as a vector, scalar multiplication is simply the familiar scalar multiplication on each of those vectors.

## 4. Multiplying two matrices

Matrix multiplication combines the rows of the first matrix with the columns of the second matrix.

Given

\[
A\in\mathbb F^{m\times n},\qquad
B\in\mathbb F^{n\times p}.
\]

The product \(AB\) is defined and has dimensions \(m\times p\). The element in row \(i\), column \(j\) of the product is

\[
\boxed{
(AB)_{ij}=\sum_{k=1}^{n}a_{ik}b_{kj}.
}
\]

In other words, to compute an element of the product:

1. Take row \(i\) of \(A\).
2. Take column \(j\) of \(B\).
3. Multiply the corresponding elements.
4. Sum the products together.

The dimensions can be remembered by the rule:

\[
\underbrace{(m\times n)}_{A}
\cdot
\underbrace{(n\times p)}_{B}
=
\underbrace{(m\times p)}_{AB}.
\]

The two inner dimensions must be equal; the two outer dimensions form the dimensions of the result.

### 4.1. Example of computing a matrix product

Given

\[
A=
\begin{bmatrix}
1&2&0\\
-1&1&3
\end{bmatrix},
\qquad
B=
\begin{bmatrix}
2&1\\
0&-1\\
1&2
\end{bmatrix}.
\]

Matrix \(A\) has dimensions \(2\times3\), and \(B\) has dimensions \(3\times2\). Since the number of columns of \(A\) equals the number of rows of \(B\), the product \(AB\) exists and has dimensions \(2\times2\).

Compute each element:

\[
\begin{aligned}
(AB)_{11}&=1\cdot2+2\cdot0+0\cdot1=2,\\
(AB)_{12}&=1\cdot1+2\cdot(-1)+0\cdot2=-1,\\
(AB)_{21}&=(-1)\cdot2+1\cdot0+3\cdot1=1,\\
(AB)_{22}&=(-1)\cdot1+1\cdot(-1)+3\cdot2=4.
\end{aligned}
\]

Thus

\[
\boxed{
AB=
\begin{bmatrix}
2&-1\\
1&4
\end{bmatrix}.
}
\]

### 4.2. When is multiplication undefined?

If \(A\) has dimensions \(2\times3\) and \(C\) has dimensions \(2\times2\), then \(AC\) is undefined because the number of columns of \(A\) is 3, which differs from the number of rows of \(C\), which is 2.

However, \(CA\) is defined:

\[
(2\times2)(2\times3)=2\times3.
\]

Therefore, when writing a matrix product, dimensions must be checked in the exact order. Two matrices cannot be swapped merely to make the multiplication meaningful.

## 5. Algebraic rules for addition and scalar multiplication

For matrices \(A,B,C\) of the same dimensions and scalars \(a,b\), we have:

| Rule | Formula |
|---|---|
| Commutativity of addition | \(A+B=B+A\) |
| Associativity of addition | \((A+B)+C=A+(B+C)\) |
| Zero element | \(A+0=A\) |
| Additive inverse | \(A+(-A)=0\) |
| Distributivity over matrix addition | \(a(A+B)=aA+aB\) |
| Distributivity over scalar addition | \((a+b)A=aA+bA\) |
| Associativity of scalar multiplication | \(a(bA)=(ab)A\) |
| Scalar identity | \(1A=A\) |

These rules are verified element by element. For instance, the element at position \((i,j)\) of \(a(A+B)\) is \(a(a_{ij}+b_{ij})\), which equals \(aa_{ij}+ab_{ij}\), matching the element at the same position of \(aA+bA\).

Therefore, the set of matrices of fixed dimensions \(m\times n\), with standard addition and scalar multiplication, forms a vector space.

## 6. Algebraic rules for matrix multiplication

Matrix multiplication has important rules, but attention must be paid to the dimensions of each expression.

### 6.1. Associativity

If the dimensions are compatible to perform the multiplications, we have

\[
\boxed{(AB)C=A(BC).}
\]

For example, if \(A\) has dimensions \(m\times n\), \(B\) has dimensions \(n\times p\), and \(C\) has dimensions \(p\times q\), then both sides are \(m\times q\) matrices.

Associativity allows changing the placement of parentheses in a product of multiple matrices without changing the result. However, it does not allow changing the order of the factors.

### 6.2. Distributivity

Matrix multiplication distributes over addition on both sides:

\[
\boxed{A(B+C)=AB+AC}
\]

and

\[
\boxed{(A+B)C=AC+BC.}
\]

In the first formula, \(B,C\) must have the same dimensions and the number of columns of \(A\) must equal their number of rows. In the second formula, \(A,B\) must have the same dimensions and their number of columns must equal the number of rows of \(C\).

### 6.3. Identity matrix

The square matrix \(I_n\) has dimensions \(n\times n\), with 1s on the main diagonal and 0s elsewhere:

\[
I_n=
\begin{bmatrix}
1&0&\cdots&0\\
0&1&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&1
\end{bmatrix}.
\]

For \(A\in\mathbb F^{m\times n}\), we have

\[
\boxed{I_mA=A,\qquad AI_n=A.}
\]

The correct identity matrix size must be chosen on each side: left multiplication uses \(I_m\), right multiplication uses \(I_n\).

### 6.4. Zero matrix in multiplication

If dimensions are compatible, a product with a zero matrix is a zero matrix:

\[
A0=0,\qquad 0A=0.
\]

The dimensions of the resulting zero matrix are determined by the dimensions of the corresponding product.

A notable fact is that two nonzero matrices can still have a zero product. For instance,

\[
A=
\begin{bmatrix}
1&0\\
0&0
\end{bmatrix},
\qquad
B=
\begin{bmatrix}
0&0\\
0&1
\end{bmatrix}
\]

are both different from the zero matrix, yet

\[
AB=
\begin{bmatrix}
0&0\\
0&0
\end{bmatrix}.
\]

Therefore, one cannot deduce from \(AB=0\) that \(A=0\) or \(B=0\).

## 7. Matrix multiplication is not commutative

Unlike addition, matrix multiplication in general does not have commutativity:

\[
\boxed{AB\ne BA\quad\text{in general}.}
\]

There are two reasons:

- One of the two products may be defined while the other is undefined.
- Even when both products are defined and have the same dimensions, the results can still differ.

**Example.** Given

\[
A=
\begin{bmatrix}
1&1\\
0&1
\end{bmatrix},
\qquad
B=
\begin{bmatrix}
1&0\\
1&1
\end{bmatrix}.
\]

We compute

\[
AB=
\begin{bmatrix}
2&1\\
1&1
\end{bmatrix},
\qquad
BA=
\begin{bmatrix}
1&1\\
1&2
\end{bmatrix}.
\]

Hence \(AB\ne BA\).

In computer science, matrix multiplication often represents performing successive transformations. The order of execution matters: transforming by \(A\) then \(B\) generally gives a different result from transforming by \(B\) then \(A\).

### 7.1. No cancellation rule like ordinary arithmetic

For real numbers, from \(ab=ac\) and \(a\ne0\), we can deduce \(b=c\). For matrices, cancellation is not always valid if the multiplying matrix is not invertible.

For instance, with

\[
A=
\begin{bmatrix}
1&0\\
0&0
\end{bmatrix},
\]

the two matrices \(B=0\) and

\[
C=
\begin{bmatrix}
0&0\\
0&1
\end{bmatrix}
\]

are different, yet \(AB=AC=0\). Therefore, from \(AB=AC\) one cannot automatically deduce \(B=C\).

Only when appropriate additional conditions hold, such as \(A\) being invertible and multiplying on the same side, can we cancel \(A\).

## 8. Transposition

For a matrix \(A\in\mathbb F^{m\times n}\), the **transpose matrix** \(A^T\) is formed by changing rows into columns and columns into rows:

\[
\boxed{(A^T)_{ij}=A_{ji}.}
\]

If \(A\) has dimensions \(m\times n\), then \(A^T\) has dimensions \(n\times m\).

Example:

\[
A=
\begin{bmatrix}
1&2&3\\
4&5&6
\end{bmatrix}
\quad\Longrightarrow\quad
A^T=
\begin{bmatrix}
1&4\\
2&5\\
3&6
\end{bmatrix}.
\]

Transposing twice recovers the original matrix:

\[
\boxed{(A^T)^T=A.}
\]

For a column vector \(x\in\mathbb R^{n\times1}\), the transpose \(x^T\) is a \(1\times n\) row vector. This is a common way to write the dot product in matrix form:

\[
x^Ty=\sum_{i=1}^{n}x_iy_i.
\]

## 9. Rules of transposition

For matrices with compatible dimensions and scalar \(c\), we have:

### 9.1. Transpose of a sum

\[
\boxed{(A+B)^T=A^T+B^T.}
\]

Swapping rows into columns does not alter the addition of corresponding elements.

### 9.2. Transpose of a scalar product

\[
\boxed{(cA)^T=cA^T.}
\]

A scalar is unchanged by transposition.

### 9.3. Transpose of a matrix product

The most important rule is

\[
\boxed{(AB)^T=B^TA^T.}
\]

The order of the factors is reversed. If \(A\) has dimensions \(m\times n\) and \(B\) has dimensions \(n\times p\), then:

- \(AB\) has dimensions \(m\times p\).
- \((AB)^T\) has dimensions \(p\times m\).
- \(B^T\) has dimensions \(p\times n\).
- \(A^T\) has dimensions \(n\times m\).
- \(B^TA^T\) has dimensions \(p\times m\).

Both sides have the same dimensions and are equal.

Do not write \((AB)^T=A^TB^T\) out of habit of preserving the order. The correct rule always reverses the order of the factors.

### 9.4. Transpose of a product of multiple matrices

From the rule above and associativity:

\[
\boxed{
(A_1A_2\cdots A_k)^T
=A_k^T\cdots A_2^TA_1^T.
}
\]

This is a useful rule when working with sequences of linear transformations or long matrix expressions.

## 10. Symmetric and skew-symmetric matrices

A square matrix \(A\) is called **symmetric** if

\[
\boxed{A^T=A.}
\]

This is equivalent to \(a_{ij}=a_{ji}\) for every pair of indices \(i,j\).

Example:

\[
A=
\begin{bmatrix}
2&-1&3\\
-1&4&0\\
3&0&5
\end{bmatrix}
\]

is a symmetric matrix.

A square matrix \(A\) is called **skew-symmetric** if

\[
A^T=-A.
\]

For a skew-symmetric matrix over the real numbers, all elements on the main diagonal equal 0, because \(a_{ii}=-a_{ii}\).

Example:

\[
S=
\begin{bmatrix}
0&2\\
-2&0
\end{bmatrix}
\]

is a skew-symmetric matrix.

Every real square matrix \(A\) can be decomposed into the sum of a symmetric matrix and a skew-symmetric matrix:

\[
\boxed{
A=\frac{A+A^T}{2}+\frac{A-A^T}{2}.
}
\]

These two components respectively satisfy the symmetric and skew-symmetric conditions.

## 11. Matrices representing successive transformations

A matrix can represent a linear transformation on vectors. If \(x\) is a column vector and \(A\) is the transformation matrix, the result is \(Ax\).

If \(A\) is applied first and then \(B\) is applied, we obtain

\[
B(Ax)=(BA)x.
\]

Therefore, the matrix of the composite transformation is \(BA\), meaning the transformation acting later lies on the left in the matrix product.

This point explains why multiplication is not commutative. In computer graphics, a point may be sequentially translated (in homogeneous coordinates), rotated, and scaled. Changing the order of the transformations usually changes the final position.

Associativity allows grouping successive transformations:

\[
C(BA)=(CB)A.
\]

We can change how parentheses are placed without changing the order of execution.

## 12. Adjacency matrices and the meaning of matrix powers

For a finite directed graph with \(n\) vertices, the adjacency matrix \(A\in\{0,1\}^{n\times n}\) is defined by

\[
A_{ij}=
\begin{cases}
1,&\text{if there is an edge from vertex }i\text{ to vertex }j,\\
0,&\text{if there is no such edge.}
\end{cases}
\]

When multiplying the adjacency matrix by itself, the entry \((A^2)_{ij}\) counts the number of walks consisting of exactly two edges from \(i\) to \(j\), if the graph is unweighted and each edge is counted by its multiplicity. A walk may repeat vertices; this concept is broader than a simple path without repeated vertices.

More generally, \((A^k)_{ij}\) counts the number of walks consisting of exactly \(k\) edges from \(i\) to \(j\). The reason is that each multiplication sums the products corresponding to all choices of intermediate vertices.

This application shows that matrix multiplication is not just an arithmetic manipulation; it also combines information across intermediate steps. Matrix power computations are used in network analysis, graph algorithms, and discrete state models.

## 13. Computational cost and implementation notes

With direct matrix multiplication, if \(A\) has dimensions \(m\times n\) and \(B\) has dimensions \(n\times p\), each result element requires \(n\) multiplications and approximately \(n-1\) additions. There are \(mp\) result elements, so the computation time under the basic algorithm is

\[
O(mnp).
\]

For two square matrices of size \(n\times n\), the cost is \(O(n^3)\).

Some notes when implementing:

- Check dimensions before multiplying to avoid incompatibility errors.
- Choose a numeric type suited to the value range; integers can overflow and floating-point numbers have rounding errors.
- For sparse matrices, nonzero elements can be leveraged to reduce the number of operations and memory.
- Do not reorder factors when optimizing an expression unless that reordering has been proven valid.
- When computing \((AB)^T\), one can use \(B^TA^T\), but the reversed order must be preserved.

For a product of multiple matrices, associativity allows choosing parenthesization to reduce cost. For instance, multiplying matrices of different dimensions in an appropriate order can reduce intermediate operations, even though the order of the matrices in the product must still be preserved.

## 14. Summary table of rules

| Operation | Rule | Condition |
|---|---|---|
| Addition | \(A+B=B+A\) | \(A,B\) same dimensions |
| Addition | \((A+B)+C=A+(B+C)\) | Three matrices same dimensions |
| Scalar multiplication | \(a(A+B)=aA+aB\) | \(A,B\) same dimensions |
| Matrix multiplication | \((AB)C=A(BC)\) | Compatible dimensions |
| Matrix multiplication | \(A(B+C)=AB+AC\) | Compatible dimensions |
| Matrix multiplication | \((A+B)C=AC+BC\) | Compatible dimensions |
| Identity | \(I_mA=A,\ AI_n=A\) | \(A\in\mathbb F^{m\times n}\) |
| Transposition | \((A+B)^T=A^T+B^T\) | \(A,B\) same dimensions |
| Transposition | \((cA)^T=cA^T\) | \(c\) is a scalar |
| Transposition | \((AB)^T=B^TA^T\) | \(AB\) is defined |

Two things must not be applied as general rules:

\[
AB=BA
\quad\text{and}\quad
(AB)^T=A^TB^T.
\]

Matrix multiplication is generally not commutative; the transpose of a product reverses the order of the factors.

## 15. Self-check exercises

**Exercise 1.** Given

\[
A=
\begin{bmatrix}
1&2\\
3&-1
\end{bmatrix},
\qquad
B=
\begin{bmatrix}
0&4\\
2&5
\end{bmatrix}.
\]

Compute \(A+B\), \(2A-B\), and \(A^T\).

**Exercise 2.** Given

\[
A=
\begin{bmatrix}
1&2&0\\
0&-1&3
\end{bmatrix},
\qquad
B=
\begin{bmatrix}
2&1\\
1&0\\
-1&4
\end{bmatrix}.
\]

Compute \(AB\) and state the dimensions of the result.

**Exercise 3.** Explain why matrix multiplication does not have commutativity. Give an example where both \(AB\) and \(BA\) are defined yet differ.

**Exercise 4.** Let \(A\) have dimensions \(2\times3\), \(B\) have dimensions \(3\times4\), and \(C\) have dimensions \(4\times2\). Determine the dimensions of \((AB)C\) and \(A(BC)\).

**Exercise 5.** Prove \((AB)^T=B^TA^T\) by examining the element in row \(i\), column \(j\) of both sides.

**Exercise 6.** Let \(A\) be a square matrix and \(A^T=A\). What does this condition mean for the elements \(a_{ij}\)?

**Exercise 7.** If \(AB=0\), can we conclude \(A=0\) or \(B=0\)? Give a counterexample.

**Check answers:**

- Exercise 1:

\[
A+B=
\begin{bmatrix}
1&6\\
5&4
\end{bmatrix},
\qquad
2A-B=
\begin{bmatrix}
2&0\\
4&-7
\end{bmatrix},
\]

\[
A^T=
\begin{bmatrix}
1&3\\
2&-1
\end{bmatrix}.
\]

- Exercise 2: The product has dimensions \(2\times2\):

\[
AB=
\begin{bmatrix}
1\cdot2+2\cdot1+0\cdot(-1)&
1\cdot1+2\cdot0+0\cdot4\\
0\cdot2+(-1)\cdot1+3\cdot(-1)&
0\cdot1+(-1)\cdot0+3\cdot4
\end{bmatrix}
=
\begin{bmatrix}
4&1\\
-4&12
\end{bmatrix}.
\]

- Exercise 3: Matrix multiplication combines rows of the left matrix with columns of the right matrix, so order matters. Example:
  \[
  A=\begin{bmatrix}1&1\\0&1\end{bmatrix},\quad
  B=\begin{bmatrix}1&0\\1&1\end{bmatrix}
  \]
  gives
  \[
  AB=\begin{bmatrix}2&1\\1&1\end{bmatrix},\quad
  BA=\begin{bmatrix}1&1\\1&2\end{bmatrix}.
  \]

- Exercise 4: \(AB\) has dimensions \(2\times4\), so \((AB)C\) has dimensions \(2\times2\). \(BC\) has dimensions \(3\times2\), so \(A(BC)\) also has dimensions \(2\times2\).

- Exercise 5: The \((i,j)\) element of \((AB)^T\) is
  \[
  (AB)_{ji}=\sum_k a_{jk}b_{ki}.
  \]
  The \((i,j)\) element of \(B^TA^T\) is
  \[
  \sum_k (B^T)_{ik}(A^T)_{kj}
  =\sum_k b_{ki}a_{jk}.
  \]
  The two sums are equal because elements in the scalar field have commutative multiplication.

- Exercise 6: We have \(a_{ij}=a_{ji}\) for all \(i,j\); elements at two positions symmetric across the main diagonal are equal.

- Exercise 7: No. Choose
  \[
  A=\begin{bmatrix}1&0\\0&0\end{bmatrix},
  \qquad
  B=\begin{bmatrix}0&0\\0&1\end{bmatrix}.
  \]
  Both are nonzero matrices, yet \(AB=0\).

Addition and scalar multiplication act entrywise, while matrix multiplication combines rows with columns and depends strictly on order and dimensions. Transposition swaps rows into columns and reverses the order in a product. Mastering these rules helps compute accurately, transform matrix expressions validly, and understand how matrices describe data as well as linear transformations in computer science.
