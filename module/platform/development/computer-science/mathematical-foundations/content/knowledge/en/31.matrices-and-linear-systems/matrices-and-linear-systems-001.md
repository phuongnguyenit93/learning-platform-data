# Matrices, dimensions, and special matrix types

A matrix is an arrangement of numbers or elements in rows and columns. This structure allows representing tabular data, systems of linear equations, geometric transformations, graphs, and many computational models. In computer science, matrices appear in image processing, machine learning, graphics, network analysis, and numerical algorithms.

To work accurately with matrices, it is first necessary to read their dimensions, identify the position of each element, and distinguish the different types of matrices. Dimensions determine whether two matrices can be added or multiplied together; special structures such as the identity matrix, diagonal matrix, or symmetric matrix help recognize properties and choose the appropriate operations.

This lesson introduces matrix notation, numbers of rows and columns, basic matrix types, transposition, matrix trace, sparse matrices, and block matrices. The examples progress from how to read elements to checking dimensions in common operations.

## 1. What is a matrix?

A matrix is a rectangular array of elements arranged into rows and columns. The elements may be real numbers, complex numbers, or elements of an appropriate field or algebraic structure.

A matrix with \(m\) rows and \(n\) columns is usually denoted by:

\[
A=
\begin{bmatrix}
a_{11}&a_{12}&\cdots&a_{1n}\\
a_{21}&a_{22}&\cdots&a_{2n}\\
\vdots&\vdots&\ddots&\vdots\\
a_{m1}&a_{m2}&\cdots&a_{mn}
\end{bmatrix}
\]

Where \(a_{ij}\) is the element in row \(i\), column \(j\).

We write:

\[
\boxed{A\in\mathbb{R}^{m\times n}}
\]

if the elements of \(A\) are real numbers and the matrix has \(m\) rows and \(n\) columns. The notation \(m\times n\) is read as “m rows, n columns”.

Example:

\[
A=
\begin{bmatrix}
2&-1&4\\
0&3&5
\end{bmatrix}
\]

This matrix has 2 rows and 3 columns, so:

\[
A\in\mathbb{R}^{2\times3}
\]

The specific elements are:

\[
a_{11}=2,\quad a_{12}=-1,\quad a_{13}=4
\]

\[
a_{21}=0,\quad a_{22}=3,\quad a_{23}=5
\]

The first index always indicates the row; the second index indicates the column.

## 2. Dimensions and reading elements

The dimension (or shape) of a matrix is the pair of numbers:

\[
\operatorname{shape}(A)=(m,n)
\]

Where:

- \(m\) is the number of rows.
- \(n\) is the number of columns.
- The total number of elements is \(mn\).

For a matrix \(A\in\mathbb{R}^{m\times n}\), the valid indices of an element are:

\[
1\le i\le m,\qquad 1\le j\le n
\]

In common mathematical notation, indexing usually starts at 1. In many programming languages, arrays are 0-indexed; in that case, the element in the \(i\)-th row and \(j\)-th column in mathematical counting is usually located at array index \([i-1][j-1]\).

### Example of reading dimensions

Given:

\[
B=
\begin{bmatrix}
7&8\\
-2&0\\
5&1
\end{bmatrix}
\]

We have:

\[
B\in\mathbb{R}^{3\times2}
\]

The matrix has 3 rows, 2 columns, and 6 elements. The element \(b_{3,1}=5\), and \(b_{2,2}=0\).

Do not read this dimension as \(2\times3\). The order is always the number of rows first, followed by the number of columns.

## 3. Row matrices and column matrices

### Row matrix

A row matrix has only one row:

\[
R=
\begin{bmatrix}
3&-1&2&0
\end{bmatrix}
\]

Therefore:

\[
R\in\mathbb{R}^{1\times4}
\]

A row matrix is often used to represent a record consisting of multiple attributes or a row vector.

### Column matrix

A column matrix has only one column:

\[
C=
\begin{bmatrix}
3\\
-1\\
2\\
0
\end{bmatrix}
\]

Therefore:

\[
C\in\mathbb{R}^{4\times1}
\]

A column matrix is often called a column vector. In linear algebra, vectors are usually represented as column matrices for convenience in matrix multiplication.

### Distinguishing row vectors and column vectors

The two matrices:

\[
R=\begin{bmatrix}1&2&3\end{bmatrix},
\qquad
C=\begin{bmatrix}1\\2\\3\end{bmatrix}
\]

have the same values in order, but different dimensions:

\[
R\in\mathbb{R}^{1\times3},\qquad
C\in\mathbb{R}^{3\times1}
\]

Therefore they are not the same matrix. Row or column orientation directly affects compatibility when multiplying matrices.

## 4. Rectangular matrices and square matrices

### Rectangular matrix

A matrix whose number of rows differs from its number of columns is called a rectangular matrix.

Example:

\[
A=
\begin{bmatrix}
1&2&3\\
4&5&6
\end{bmatrix}
\in\mathbb{R}^{2\times3}
\]

This is a rectangular matrix because \(2\ne3\).

### Square matrix

A matrix whose number of rows equals its number of columns is called a square matrix. If it has \(n\) rows and \(n\) columns, we call it a square matrix of order \(n\):

\[
A\in\mathbb{R}^{n\times n}
\]

Example:

\[
M=
\begin{bmatrix}
2&1\\
-3&4
\end{bmatrix}
\]

is a square matrix of order 2.

A square matrix has a main diagonal consisting of the elements:

\[
a_{11},a_{22},\ldots,a_{nn}
\]

Concepts such as determinant, trace, inverse matrix, and eigenvalues are usually defined for square matrices.

## 5. Zero matrix

A zero matrix is a matrix in which all elements are equal to 0. Common notation is \(O\) or \(0\), accompanied by dimensions when distinction is needed:

\[
O_{m\times n}=
\begin{bmatrix}
0&0&\cdots&0\\
0&0&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&0
\end{bmatrix}
\]

Example:

\[
O_{2\times3}=
\begin{bmatrix}
0&0&0\\
0&0&0
\end{bmatrix}
\]

A zero matrix can be a rectangular matrix or a square matrix. When added to a matrix of the same dimensions, it does not change that matrix:

\[
A+O_{m\times n}=A
\]

When multiplying a compatible matrix by a zero matrix, the result is a zero matrix with dimensions determined by the matrix multiplication rule.

## 6. Identity matrix

The identity matrix of order \(n\), denoted \(I_n\), is a square matrix whose elements on the main diagonal equal 1 and all off-diagonal elements equal 0:

\[
\boxed{
I_n=
\begin{bmatrix}
1&0&\cdots&0\\
0&1&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&1
\end{bmatrix}
}
\]

Example:

\[
I_3=
\begin{bmatrix}
1&0&0\\
0&1&0\\
0&0&1
\end{bmatrix}
\]

The identity matrix plays a role similar to the number 1 in multiplication. If \(A\) has compatible dimensions:

\[
AI_n=A,\qquad I_mA=A
\]

Specifically, for \(A\in\mathbb{R}^{m\times n}\):

\[
AI_n=A,\qquad I_mA=A
\]

The order index of the identity matrix must match the corresponding dimension of the matrix \(A\).

## 7. Diagonal matrix

A diagonal matrix is a square matrix in which all elements off the main diagonal are equal to 0:

\[
D=
\begin{bmatrix}
d_1&0&\cdots&0\\
0&d_2&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&d_n
\end{bmatrix}
\]

Example:

\[
D=
\begin{bmatrix}
2&0&0\\
0&-1&0\\
0&0&5
\end{bmatrix}
\]

The values \(d_1,\ldots,d_n\) on the diagonal may be zero or nonzero. The identity matrix is a special case of a diagonal matrix when every diagonal element equals 1.

Diagonal matrices are usually easy to compute with. For instance, multiplying a vector by a diagonal matrix merely scales each corresponding coordinate:

\[
D
\begin{bmatrix}
x_1\\x_2\\x_3
\end{bmatrix}
=
\begin{bmatrix}
2x_1\\-x_2\\5x_3
\end{bmatrix}
\]

## 8. Scalar matrix

A scalar matrix is a diagonal matrix whose elements on the main diagonal are all equal to the same number \(c\):

\[
\boxed{cI_n}
\]

Example:

\[
3I_3=
\begin{bmatrix}
3&0&0\\
0&3&0\\
0&0&3
\end{bmatrix}
\]

A scalar matrix represents uniform scaling in every coordinate when multiplied by a vector:

\[
(cI_n)x=cx
\]

If \(c=1\), we obtain the identity matrix. If \(c=0\), we obtain the square zero matrix of order \(n\).

## 9. Upper triangular and lower triangular matrices

A triangular matrix is a square matrix in which half of the off-diagonal elements equal 0.

### Upper triangular matrix

A matrix \(U\) is upper triangular if:

\[
u_{ij}=0\quad\text{when }i>j
\]

Example:

\[
U=
\begin{bmatrix}
2&1&-3\\
0&4&5\\
0&0&7
\end{bmatrix}
\]

All elements below the main diagonal are equal to 0.

### Lower triangular matrix

A matrix \(L\) is lower triangular if:

\[
l_{ij}=0\quad\text{when }i<j
\]

Example:

\[
L=
\begin{bmatrix}
2&0&0\\
-1&4&0\\
3&5&7
\end{bmatrix}
\]

All elements above the main diagonal are equal to 0.

Triangular matrices appear in Gaussian elimination, LU decomposition, and solving systems of linear equations. Triangular systems can be solved sequentially by forward substitution or back substitution.

## 10. Symmetric matrix

A square matrix \(A\) is called **symmetric** if:

\[
\boxed{A^T=A}
\]

Where \(A^T\) is the transpose matrix. The equivalent element-wise condition is:

\[
a_{ij}=a_{ji}
\]

Example:

\[
A=
\begin{bmatrix}
1&2&-1\\
2&5&0\\
-1&0&3
\end{bmatrix}
\]

This matrix is symmetric because elements symmetric across the main diagonal are equal.

Symmetric matrices have many useful properties. For a real symmetric matrix, all eigenvalues are real numbers and there exists an orthonormal basis of eigenvectors. Matrices of this form appear in covariance matrices, undirected graphs, and optimization problems.

## 11. Skew-symmetric matrix

A square matrix \(A\) is called skew-symmetric if:

\[
\boxed{A^T=-A}
\]

Element-wise:

\[
a_{ij}=-a_{ji}
\]

On the main diagonal, \(i=j\), we have:

\[
a_{ii}=-a_{ii}\Rightarrow a_{ii}=0
\]

for a matrix over the real numbers.

Example:

\[
K=
\begin{bmatrix}
0&2&-1\\
-2&0&4\\
1&-4&0
\end{bmatrix}
\]

This matrix is skew-symmetric. Elements at two positions symmetric across the main diagonal are opposite in sign, while the main diagonal is 0.

Real skew-symmetric matrices appear in representing infinitesimal rotations, cross products, and some models in mechanics.

## 12. Transpose of a matrix

The transpose of a matrix \(A\), denoted \(A^T\), is formed by swapping rows into columns and columns into rows.

If:

\[
A\in\mathbb{R}^{m\times n}
\]

then:

\[
\boxed{A^T\in\mathbb{R}^{n\times m}}
\]

and the element is defined by:

\[
(A^T)_{ij}=a_{ji}
\]

Example:

\[
A=
\begin{bmatrix}
1&2&3\\
4&5&6
\end{bmatrix}
\]

then:

\[
A^T=
\begin{bmatrix}
1&4\\
2&5\\
3&6
\end{bmatrix}
\]

The dimensions change from \(2\times3\) to \(3\times2\).

Some important properties:

\[
(A^T)^T=A
\]

\[
(A+B)^T=A^T+B^T
\]

for \(A,B\) of the same dimensions, and:

\[
(AB)^T=B^TA^T
\]

when the product \(AB\) is defined.

The order in the transpose-of-a-product formula is reversed.

## 13. Trace of a matrix

The trace of a square matrix \(A\), denoted \(\operatorname{tr}(A)\), is the sum of the elements on the main diagonal:

\[
\boxed{
\operatorname{tr}(A)=\sum_{i=1}^{n}a_{ii}
}
\]

Example:

\[
A=
\begin{bmatrix}
2&1&0\\
4&-3&5\\
1&2&6
\end{bmatrix}
\]

then:

\[
\operatorname{tr}(A)=2+(-3)+6=5
\]

The trace is only defined for square matrices. Some properties:

\[
\operatorname{tr}(A+B)
=\operatorname{tr}(A)+\operatorname{tr}(B)
\]

if \(A,B\) have the same order, and:

\[
\operatorname{tr}(A^T)=\operatorname{tr}(A)
\]

If \(A\) and \(B\) have compatible dimensions so that both \(AB\) and \(BA\) are square matrices, then:

\[
\operatorname{tr}(AB)=\operatorname{tr}(BA)
\]

The trace is used in linear algebra, statistics, and machine learning, for example in loss function expressions or sums of squares.

## 14. Sparse matrices and dense matrices

### Sparse matrix

A sparse matrix is a matrix in which most elements are equal to 0.

Example:

\[
S=
\begin{bmatrix}
0&0&0&8\\
0&0&0&0\\
2&0&0&0\\
0&0&5&0
\end{bmatrix}
\]

This matrix has 16 elements but only 3 nonzero elements. Instead of storing all elements, we can store the positions and values of the nonzero elements.

Commonly used formats include:

- COO: stores a list of triples (row, column, value).
- CSR: stores nonzero values row by row using arrays of values, column indices, and row pointers.
- CSC: stores similarly to CSR but column by column.

Sparse matrices appear in adjacency matrices of large graphs, equation systems from computational meshes, and machine learning models with many zero features.

### Dense matrix

A dense matrix has most elements nonzero. Example:

\[
D=
\begin{bmatrix}
1&2&3\\
4&5&6\\
7&8&9
\end{bmatrix}
\]

For dense matrices, storing as a two-dimensional array or contiguous memory region is usually convenient and supports optimized linear algebra libraries.

The sparse/dense distinction relates to storage and algorithms. A matrix can have large dimensions and still be sparse; one should not choose a storage structure based solely on the number of rows and columns.

## 15. Block matrices

A block matrix is a matrix partitioned into rectangular sub-groups called blocks. Example:

\[
M=
\begin{bmatrix}
A&B\\
C&D
\end{bmatrix}
\]

Where \(A,B,C,D\) are submatrices with compatible dimensions to assemble into one large matrix.

Specific example:

\[
M=
\left[
\begin{array}{cc|c}
1&2&5\\
3&4&6\\ \hline
7&8&9
\end{array}
\right]
\]

We can view \(M\) as consisting of block \(A\) of size \(2\times2\), block \(B\) of size \(2\times1\), block \(C\) of size \(1\times2\), and block \(D\) of size \(1\times1\).

Block matrices help organize systems of equations with multiple groups of variables, represent model structure, and optimize computations on parts of data.

When adding or multiplying block matrices, not only the overall dimensions but also the dimensions of each corresponding block must be compatible.

## 16. Checking dimensions in operations

Dimensions are not just descriptive information. They determine which operations can be performed.

### Matrix addition and subtraction

Two matrices can only be added or subtracted directly when they have the same dimensions:

\[
A,B\in\mathbb{R}^{m\times n}
\]

The result also has dimensions \(m\times n\), with:

\[
(A+B)_{ij}=a_{ij}+b_{ij}
\]

Example:

\[
\begin{bmatrix}
1&2\\
3&4
\end{bmatrix}
+
\begin{bmatrix}
5&6\\
7&8
\end{bmatrix}
=
\begin{bmatrix}
6&8\\
10&12
\end{bmatrix}
\]

A \(2\times3\) matrix cannot be directly added to a \(3\times2\) matrix.

### Matrix multiplication

If:

\[
A\in\mathbb{R}^{m\times n},\qquad
B\in\mathbb{R}^{n\times p}
\]

then the product \(AB\) is defined and has dimensions:

\[
\boxed{AB\in\mathbb{R}^{m\times p}}
\]

The number of columns of the first matrix must equal the number of rows of the second matrix.

The element in row \(i\), column \(j\) of the product is:

\[
(AB)_{ij}=\sum_{k=1}^{n}a_{ik}b_{kj}
\]

Example:

\[
A=
\begin{bmatrix}
1&2&3\\
4&5&6
\end{bmatrix}_{2\times3},
\qquad
B=
\begin{bmatrix}
1&0\\
0&1\\
1&1
\end{bmatrix}_{3\times2}
\]

Then \(AB\) has dimensions \(2\times2\):

\[
AB=
\begin{bmatrix}
4&5\\
10&11
\end{bmatrix}
\]

The product \(BA\) is also defined in this example but has dimensions \(3\times3\), and in general:

\[
AB\ne BA
\]

Matrix multiplication is not commutative.

### Multiplication with a column vector

If \(A\in\mathbb{R}^{m\times n}\) and \(x\in\mathbb{R}^{n\times1}\), then:

\[
Ax\in\mathbb{R}^{m\times1}
\]

The result is a column vector with \(m\) elements. This is the central operation when representing systems of linear equations.

## 17. Matrix types and inclusion relationships

A matrix can belong to multiple types simultaneously. For example, the identity matrix is simultaneously a square matrix, a diagonal matrix, and a symmetric matrix.

Several relationships can be kept in mind:

- Every identity matrix is a diagonal matrix.
- Every scalar matrix is a diagonal matrix.
- Every real diagonal matrix is symmetric.
- Upper triangular and lower triangular matrices must both be square matrices.
- The zero matrix of order \(n\) is simultaneously upper triangular and lower triangular, as well as a diagonal matrix.
- A real skew-symmetric matrix has main diagonal elements equal to 0.

Not every square matrix is symmetric or triangular. Identifying a matrix type must be based on specific element conditions, not solely on its general shape.

## 18. Applications of matrices in computer science

### Representing tabular data

A dataset with \(m\) records and \(n\) attributes can be represented by an \(m\times n\) matrix. Each row corresponds to a record, and each column corresponds to an attribute.

### Computer graphics

Rotations, translations (when using homogeneous coordinates), scaling, and coordinate transformations can be represented by matrix multiplication. Matrix dimensions and structure determine how transformations are composed.

### Graphs and networks

The adjacency matrix \(A\) of a graph with \(n\) vertices is an \(n\times n\) square matrix. The element \(a_{ij}\) indicates whether there is an edge from vertex \(i\) to vertex \(j\), or the edge weight if it is a weighted graph. Sparse graphs typically produce sparse adjacency matrices.

### Machine learning

Training data is often organized into a feature matrix. Weights of a linear model can also be a matrix or vector. Matrix multiplications enable processing multiple samples simultaneously.

### Solving systems of equations

A linear system consisting of \(m\) equations and \(n\) unknowns can be written in the form:

\[
Ax=b
\]

Where \(A\) is the \(m\times n\) coefficient matrix, \(x\) is the \(n\times1\) vector of unknowns, and \(b\) is the \(m\times1\) right-hand side vector.

This notation separates the structure of the system from individual equations and forms the foundation for Gaussian elimination, matrix factorizations, and numerical methods.

## 19. Common mistakes

- **Reversing dimension order:** \(m\times n\) always has \(m\) rows and \(n\) columns.
- **Confusing row and column indices:** \(a_{ij}\) is row \(i\), column \(j\).
- **Treating row vectors and column vectors as the same dimensions:** \(1\times n\) differs from \(n\times1\).
- **Adding matrices of different dimensions:** direct addition requires two matrices with the same shape.
- **Wrong multiplication condition:** \(AB\) requires the number of columns of \(A\) to equal the number of rows of \(B\).
- **Assuming \(AB=BA\):** matrix multiplication is generally not commutative; one direction may even be defined while the other is undefined.
- **Confusing the identity matrix with the zero matrix:** the identity matrix has 1s on the main diagonal, while the zero matrix has all elements equal to 0.
- **Assuming a diagonal matrix can be rectangular:** by basic definition, a diagonal matrix is a square matrix.
- **Confusing symmetric with skew-symmetric:** symmetric satisfies \(A^T=A\), skew-symmetric satisfies \(A^T=-A\).
- **Computing the trace for a rectangular matrix:** the trace is defined for square matrices.
- **Assuming all large matrices are dense:** sparse matrices can have very few nonzero elements and require separate storage representations.
- **Ignoring block order:** assembling a block matrix must ensure that the numbers of rows and columns of the blocks are compatible.

## 20. Workflow for identifying and working with matrices

When encountering a new matrix, proceed in the following order:

1. **Read dimensions:** count the number of rows first, then the number of columns.
2. **Identify element domain:** real numbers, complex numbers, or another element type.
3. **Check shape:** row, column, rectangular, or square.
4. **Inspect elements:** is it a zero, identity, diagonal, triangular, symmetric, or skew-symmetric matrix?
5. **Look for storage structure:** dense or sparse matrix; can it be partitioned into blocks?
6. **Check operations:** verify dimensions before adding, subtracting, transposing, or multiplying.
7. **State result dimensions clearly:** for example, \(A_{m\times n}B_{n\times p}\) produces an \(m\times p\) matrix.
8. **Verify with a small example:** compute element by element to catch index or order errors.

## 21. Self-check

**Exercise 1.** What are the dimensions of a matrix with 4 rows and 3 columns, and how many elements does it have?

\[
4\times3,\qquad 4\cdot3=12\text{ elements}
\]

**Exercise 2.** Given:

\[
A=
\begin{bmatrix}
2&5&1\\
0&-3&4
\end{bmatrix}
\]

Determine its dimensions and \(a_{2,2}\).

The dimensions are \(2\times3\), and \(a_{2,2}=-3\).

**Exercise 3.** Can a \(3\times5\) matrix be directly added to a \(5\times3\) matrix?

No. Two matrices must have the same number of rows and the same number of columns.

**Exercise 4.** If \(A\) has dimensions \(4\times2\) and \(B\) has dimensions \(2\times6\), what are the dimensions of the product \(AB\)?

\[
AB\in\mathbb{R}^{4\times6}
\]

**Exercise 5.** Which of the following matrices is the identity matrix of order 2?

\[
\begin{bmatrix}1&0\\0&1\end{bmatrix}
\]

This is \(I_2\), because the main diagonal elements equal 1 and the off-diagonal elements equal 0.

**Exercise 6.** Is the matrix:

\[
A=
\begin{bmatrix}
1&2\\
2&3
\end{bmatrix}
\]

symmetric?

Yes, because \(A^T=A\).

**Exercise 7.** Can a real skew-symmetric matrix have nonzero diagonal elements?

No. From \(A^T=-A\), it follows that \(a_{ii}=-a_{ii}\), so \(a_{ii}=0\).

**Exercise 8.** An adjacency matrix of a graph has 10,000 vertices, but each vertex is only connected to a few other vertices. What storage type should be considered?

A sparse matrix representation or adjacency list should be considered, because most elements of the adjacency matrix are equal to 0.

Matrices organize data into rows and columns; dimensions indicate the number of rows and columns and determine operation compatibility. Basic forms such as row, column, square, zero, identity, diagonal, triangular, symmetric, and skew-symmetric matrices help recognize the structure of data and models. By reading indices accurately, checking dimensions properly, and choosing an appropriate storage representation, we have the foundation to study matrix transformations, determinants, and solving linear systems.
