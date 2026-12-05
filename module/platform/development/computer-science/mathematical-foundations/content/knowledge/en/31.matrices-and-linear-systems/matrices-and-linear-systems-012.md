# Sparse matrices, block matrices, and structural properties

In many computer science problems, matrices have very large dimensions while most of their elements equal 0. For example, a graph with millions of vertices usually has far fewer edges than the square of the number of vertices; a system of equations describing local interactions also usually links each variable with only a few other variables. Storing and computing as if every element were nonzero wastes memory and time.

Another way of organizing is to exploit matrix structure. **Sparse matrices** store mainly the nonzero elements. **Block matrices** partition a matrix into subregions to represent meaningful groups of variables or groups of relationships. These two ideas help reveal the structure of linear systems, design efficient operations, and choose appropriate algorithms.

## 1. Sparse matrices and nonzero density

A matrix \(A\in\mathbb{R}^{m\times n}\) is called a **sparse matrix** when most of its elements equal 0. The number of nonzero elements is denoted:

\[
\operatorname{nnz}(A)
=|\{(i,j):a_{ij}\neq0\}|.
\]

The density of a matrix is the fraction of nonzero elements:

\[
\boxed{
\operatorname{density}(A)
=\frac{\operatorname{nnz}(A)}{mn}
}.
\]

The sparsity ratio is sometimes defined as \(1-\operatorname{density}(A)\). The convention should be stated clearly when using these two terms.

Example:

\[
A=
\begin{bmatrix}
0&5&0&0&0\\
0&0&0&2&0\\
7&0&0&0&0\\
0&0&0&0&9
\end{bmatrix}.
\]

The matrix has 4 rows, 5 columns, and 4 nonzero elements. Therefore:

\[
\operatorname{density}(A)=\frac{4}{4\cdot5}=0.2.
\]

Only 20% of the elements are nonzero; the remaining 80% are zeros. In this case, storing only the four nonzero values along with their position information can save considerable memory compared to storing all 20 elements.

There is no fixed density threshold for classifying every matrix as sparse or dense. The representation decision also depends on matrix size, index type, data type, hardware, and commonly performed operations.

## 2. Why are sparse matrix representations needed?

For a dense \(m\times n\) matrix, direct storage requires \(O(mn)\) memory cells. A matrix-vector multiplication:

\[
\mathbf{y}=A\mathbf{x}
\]

typically requires \(O(mn)\) multiplications and additions.

If a sparse matrix has \(z=\operatorname{nnz}(A)\) nonzero elements, we only need to store the nonzero values along with position information. With common sparse formats, memory usually takes the form \(O(z+m)\) or \(O(z+n)\), depending on row-wise or column-wise organization. Sparse matrix-vector multiplication can be performed in \(O(z)\) time because only nonzero elements need to be traversed, plus the cost of initializing the result if counted separately.

For example, if a \(100\,000\times100\,000\) matrix has only about 500\,000 nonzero elements, dense storage requires \(10^{10}\) elements, whereas a sparse representation only needs to store about 500\,000 values and the associated indices. This difference can determine whether the problem can run within available memory.

Nevertheless, sparse matrices are not always faster. If a matrix is nearly dense, the overhead of storing indices and indirect access can outweigh the benefits. Multiplying sparse matrices together can also create many new nonzero elements, a phenomenon called **fill-in**. Therefore specific structure and operations must be considered.

## 3. COO representation: storing coordinates of nonzero elements

The **COO** (Coordinate format) stores each nonzero element as a triple:

\[
(\text{row},\text{column},\text{value}).
\]

For the example matrix above, we have:

| Row | Column | Value |
|---:|---:|---:|
| 0 | 1 | 5 |
| 1 | 3 | 2 |
| 2 | 0 | 7 |
| 3 | 4 | 9 |

Indices in the table follow the 0-based convention used in many programming languages.

COO is easy to build from input data because each element only needs its position and value recorded. It is also convenient when merging data from multiple sources or constructing a matrix element by element.

The drawback is that to quickly access a row or column, the triples usually must be searched or sorted. If the data contains multiple triples at duplicate positions, libraries may merge them by summing the values; this rule must be understood to avoid creating unintended data.

## 4. CSR representation: compressed by rows

The **CSR** (Compressed Sparse Row) format stores a matrix row by row using three arrays:

- **data**: the nonzero values.
- **indices**: the column indices corresponding to each value in data.
- **indptr**: the start and end positions of each row's data in the two arrays above.

For the example matrix:

\[
A=
\begin{bmatrix}
0&5&0&0&0\\
0&0&0&2&0\\
7&0&0&0&0\\
0&0&0&0&9
\end{bmatrix},
\]

it can be represented as:

\[
\begin{aligned}
\text{data}&=[5,2,7,9],\\
\text{indices}&=[1,3,0,4],\\
\text{indptr}&=[0,1,2,3,4].
\end{aligned}
\]

The array indptr has length \(m+1\), starting at 0 and ending at the number of nonzero elements. The nonzero elements of row \(i\) lie in the slice:

\[
\text{data}[\text{indptr}[i]:\text{indptr}[i+1]].
\]

The corresponding column indices lie in the same slice of indices.

If a row has no nonzero elements, two consecutive values in indptr are equal. This example has no empty rows, so each row has exactly one nonzero element.

CSR is particularly well suited for:

- Traversing row by row.
- Matrix-vector multiplication.
- Summing or processing nonzero elements by row.
- Storing sparse matrices used in iterative algorithms.

Inserting a new element into the middle of a CSR structure is usually more expensive than in COO because data may need to be shifted and pointers updated. Therefore, CSR is usually constructed after the building or preprocessing stage.

## 5. CSC representation: compressed by columns

The **CSC** (Compressed Sparse Column) format organizes data similarly to CSR, but by columns:

- **data**: the nonzero values.
- **indices**: the corresponding row indices.
- **indptr**: the start and end positions of each column's data.

CSC has an indptr length equal to \(n+1\), where \(n\) is the number of columns. The nonzero elements of column \(j\) lie in:

\[
\text{data}[\text{indptr}[j]:\text{indptr}[j+1]].
\]

CSC is suitable when an algorithm frequently traverses or processes column by column, such as accessing variables affecting an equation or performing column-wise operations.

### Comparison of formats

| Format | Structure | Favorable operations | Common limitations |
|---|---|---|---|
| COO | List of row, column, value triples | Building and merging data | Individual row/column access is inconvenient |
| CSR | Compressed by rows | Row traversal, matrix-vector multiplication | Hard to insert/delete elements |
| CSC | Compressed by columns | Column traversal, column-wise operations | Hard to insert/delete elements |
| Dense | Stores all elements | Direct access, dense operations | Wasteful when most elements equal 0 |

There is no single best sparse format for every problem. Choose according to how data is built, how it is accessed, and the dominant operations.

## 6. Sparse matrix-vector multiplication

For \(A\in\mathbb{R}^{m\times n}\) and \(\mathbf{x}\in\mathbb{R}^n\), the product:

\[
\mathbf{y}=A\mathbf{x}
\]

has components:

\[
y_i=\sum_{j=1}^{n}a_{ij}x_j.
\]

If \(a_{ij}=0\), that term contributes nothing to the sum. Therefore only the nonzero elements of row \(i\) need to be traversed.

With CSR, the algorithm can be written:

~~~python
def csr_matvec(data, indices, indptr, x):
    row_count = len(indptr) - 1
    y = [0] * row_count

    for row in range(row_count):
        total = 0
        for pos in range(indptr[row], indptr[row + 1]):
            col = indices[pos]
            total += data[pos] * x[col]
        y[row] = total

    return y
~~~

With the example matrix and \(\mathbf{x}=(x_1,x_2,x_3,x_4,x_5)^T\), we obtain:

\[
A\mathbf{x}
=
\begin{bmatrix}
5x_2\\
2x_4\\
7x_1\\
9x_5
\end{bmatrix}.
\]

Each nonzero element is processed once, so the time is \(O(z+m)\) when including initializing the result vector, with \(z=\operatorname{nnz}(A)\). Auxiliary space for the result is \(O(m)\).

## 7. Operations between sparse matrices

### Adding two matrices

For two matrices of the same dimensions:

\[
C=A+B,\qquad c_{ij}=a_{ij}+b_{ij}.
\]

An element of C can be nonzero if at least one corresponding element of A or B is nonzero. Therefore:

\[
\operatorname{nnz}(C)
\leq\operatorname{nnz}(A)+\operatorname{nnz}(B).
\]

Equality does not necessarily hold because two nonzero elements can cancel each other upon addition. With CSR having sorted column indices in each row, the element lists of two rows can be merged similarly to the merge operation in merge sort.

### Matrix multiplication

For \(A\in\mathbb{R}^{m\times k}\), \(B\in\mathbb{R}^{k\times n}\):

\[
C=AB,\qquad
c_{ij}=\sum_{\ell=1}^{k}a_{i\ell}b_{\ell j}.
\]

An element \(c_{ij}\) can be nonzero if there exists at least one index \(\ell\) such that both \(a_{i\ell}\) and \(b_{\ell j}\) are nonzero. Therefore the product of two sparse matrices can become denser than the inputs.

This phenomenon is called **fill-in** (generation of nonzero elements). It is particularly important in LU decomposition, Cholesky decomposition, and solving sparse linear systems. Elimination order or row/column permutations can significantly affect the amount of fill-in.

Do not assume that multiplying two sparse matrices always has complexity \(O(\operatorname{nnz}(A)+\operatorname{nnz}(B))\). Cost depends on index structure, the number of products contributing to each result element, and the amount of fill-in generated.

## 8. What is a block matrix?

A **block matrix** is a matrix partitioned into rectangular subregions called blocks. Each block is itself a matrix. Example:

\[
A=
\begin{bmatrix}
A_{11}&A_{12}\\
A_{21}&A_{22}
\end{bmatrix}.
\]

If \(A\) has \(m_1+m_2\) rows and \(n_1+n_2\) columns, the block dimensions must be compatible:

- \(A_{11}\) has dimensions \(m_1\times n_1\).
- \(A_{12}\) has dimensions \(m_1\times n_2\).
- \(A_{21}\) has dimensions \(m_2\times n_1\).
- \(A_{22}\) has dimensions \(m_2\times n_2\).

Block partitioning often reflects groups of variables, groups of equations, system components, or data regions with distinct relationships.

For example, in a multi-component model, the vector of unknowns can be partitioned:

\[
\mathbf{x}=
\begin{bmatrix}
\mathbf{x}_1\\
\mathbf{x}_2
\end{bmatrix},
\qquad
\mathbf{b}=
\begin{bmatrix}
\mathbf{b}_1\\
\mathbf{b}_2
\end{bmatrix}.
\]

Then the system \(A\mathbf{x}=\mathbf{b}\) becomes:

\[
\begin{cases}
A_{11}\mathbf{x}_1+A_{12}\mathbf{x}_2=\mathbf{b}_1,\\
A_{21}\mathbf{x}_1+A_{22}\mathbf{x}_2=\mathbf{b}_2.
\end{cases}
\]

Block representation clarifies which component of the solution affects which group of equations.

## 9. Addition and multiplication of block matrices

Block matrix addition is performed block by block when the row and column partitions are compatible:

\[
\begin{bmatrix}
A_{11}&A_{12}\\
A_{21}&A_{22}
\end{bmatrix}
+
\begin{bmatrix}
B_{11}&B_{12}\\
B_{21}&B_{22}
\end{bmatrix}
=
\begin{bmatrix}
A_{11}+B_{11}&A_{12}+B_{12}\\
A_{21}+B_{21}&A_{22}+B_{22}
\end{bmatrix}.
\]

For multiplication, the block partitioning of the columns of the first matrix must be compatible with the block partitioning of the rows of the second matrix. When that condition holds:

\[
\begin{bmatrix}
A_{11}&A_{12}\\
A_{21}&A_{22}
\end{bmatrix}
\begin{bmatrix}
B_{11}&B_{12}\\
B_{21}&B_{22}
\end{bmatrix}
=
\begin{bmatrix}
A_{11}B_{11}+A_{12}B_{21}
&
A_{11}B_{12}+A_{12}B_{22}\\
A_{21}B_{11}+A_{22}B_{21}
&
A_{21}B_{12}+A_{22}B_{22}
\end{bmatrix}.
\]

Multiplication order within each block product is crucial. In general \(AB\neq BA\), even when dimensions allow performing both multiplications.

## 10. Block diagonal matrices

A block matrix of the form:

\[
A=
\begin{bmatrix}
A_1&0&\cdots&0\\
0&A_2&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&A_r
\end{bmatrix}
\]

is called a **block diagonal matrix**. All off-diagonal blocks are zero matrices of appropriate dimensions.

If each block \(A_i\) is a square matrix, the system:

\[
A\mathbf{x}=\mathbf{b}
\]

can be decoupled into independent systems:

\[
A_i\mathbf{x}_i=\mathbf{b}_i,\qquad i=1,\ldots,r.
\]

If every \(A_i\) is invertible, A is invertible and:

\[
A^{-1}=
\begin{bmatrix}
A_1^{-1}&0&\cdots&0\\
0&A_2^{-1}&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&A_r^{-1}
\end{bmatrix}.
\]

The determinant of a block diagonal matrix equals the product of the determinants of the diagonal blocks:

\[
\det(A)=\prod_{i=1}^{r}\det(A_i).
\]

The structural meaning is that the groups of variables do not interact with each other in the system under consideration. Each block can be solved separately, computations can be parallelized, or each block can be stored independently.

## 11. Block triangular matrices

An upper block triangular matrix has the form:

\[
A=
\begin{bmatrix}
A_{11}&A_{12}\\
0&A_{22}
\end{bmatrix}.
\]

The system \(A\mathbf{x}=\mathbf{b}\) is equivalent to:

\[
\begin{cases}
A_{11}\mathbf{x}_1+A_{12}\mathbf{x}_2=\mathbf{b}_1,\\
A_{22}\mathbf{x}_2=\mathbf{b}_2.
\end{cases}
\]

If \(A_{22}\) is invertible, we solve the second equation to find \(\mathbf{x}_2\), then substitute into the first equation to find \(\mathbf{x}_1\), provided \(A_{11}\) is also solvable as required by the problem. This is the structure of back substitution in solving triangular systems.

For a lower block triangular matrix, the solving order usually proceeds from the top block downward, corresponding to forward substitution.

If the diagonal blocks are square, the determinant of a block triangular matrix equals the product of the determinants of the diagonal blocks. The matrix is invertible if and only if all diagonal blocks are invertible.

## 12. Block sparse matrices

A matrix can be sparse at the element level and simultaneously have block structure. A **block sparse matrix** has many zero subblocks, while some remaining blocks contain many nonzero elements.

Example:

\[
A=
\begin{bmatrix}
A_{11}&0&0\\
A_{21}&A_{22}&0\\
0&A_{32}&A_{33}
\end{bmatrix}.
\]

Here only a few block positions are used. Each block can be a small dense matrix or itself a sparse matrix.

Block representation is beneficial when:

- Variables are naturally grouped by object or component.
- Interactions occur mainly within a group or between neighboring groups.
- Operations on a block can leverage optimized dense matrix libraries.
- The block structure remains stable across many computation steps.

However, choosing blocks that are too large can store many zeros inside blocks; choosing blocks that are too small increases index storage and management overhead. Block size must suit the data structure and hardware.

## 13. Structural meaning in linear systems

A matrix is not just a table of numbers. The positions of nonzero elements indicate which variables participate in which equations; block grouping indicates which components relate to each other.

### Network models

The adjacency matrix of a graph represents connections between vertices. For sparse graphs, each vertex has only a few neighbors so the adjacency matrix is typically sparse. The Laplacian matrix of an undirected graph is also usually sparse and has symmetric structure.

### Physical and engineering models

In the finite element method, variables at nearby nodes typically interact directly. The coefficient matrix therefore has many zero entries and can have banded or block structure.

### Multi-component systems

A model can consist of multiple variable groups such as states of servers, controllers, and queues. A block matrix indicates which component affects which component. A 0 block indicates no direct link in the linear model under consideration.

### Parallel computation

If a matrix is block diagonal or has multiple independent regions, operations on each block can be executed in parallel. For matrices with only general sparse structure, data partitioning needs to minimize communication between processors and balance workload.

## 14. Analyzing linear systems using block structure

Consider the system:

\[
\begin{bmatrix}
A_{11}&0\\
0&A_{22}
\end{bmatrix}
\begin{bmatrix}
\mathbf{x}_1\\
\mathbf{x}_2
\end{bmatrix}
=
\begin{bmatrix}
\mathbf{b}_1\\
\mathbf{b}_2
\end{bmatrix}.
\]

Equivalent system:

\[
A_{11}\mathbf{x}_1=\mathbf{b}_1,\qquad
A_{22}\mathbf{x}_2=\mathbf{b}_2.
\]

If each block is much smaller than the full system, solving separately can save memory and time. If the blocks are independent, they can also be solved concurrently.

Conversely, with a block matrix:

\[
\begin{bmatrix}
A_{11}&A_{12}\\
A_{21}&A_{22}
\end{bmatrix},
\]

the off-diagonal blocks describe interactions between the two groups of variables. If they are nonzero, the two groups cannot be arbitrarily solved independently.

In some problems, if \(A_{11}\) is invertible, we can use the **Schur complement** to reduce the block system. The Schur complement of \(A_{11}\) is:

\[
S=A_{22}-A_{21}A_{11}^{-1}A_{12}.
\]

When the necessary invertibility conditions are satisfied, solving the system can be organized via blocks \(A_{11}\) and \(S\). An explicit inverse should not be computed in numerical implementations; instead use linear system solves with \(A_{11}\) to compute the required products. This approach appears in variable elimination, coupled models, and domain decomposition methods.

## 15. Python examples with sparse matrices and block matrices

The following snippet illustrates CSR matrix-vector multiplication using three data arrays:

~~~python
data = [5, 2, 7, 9]
indices = [1, 3, 0, 4]
indptr = [0, 1, 2, 3, 4]
x = [10, 20, 30, 40, 50]

y = [0] * (len(indptr) - 1)
for row in range(len(y)):
    for pos in range(indptr[row], indptr[row + 1]):
        y[row] += data[pos] * x[indices[pos]]

print(y)  # [100, 80, 70, 450]
~~~

The example shows that only four nonzero elements are traversed. If stored as a dense matrix, the algorithm would have to inspect all 20 positions.

Block matrices can be represented using submatrices. Example:

~~~python
A11 = [[2, 0], [0, 3]]
A12 = [[0, 0], [0, 0]]
A21 = [[0, 0], [0, 0]]
A22 = [[4, 1], [1, 2]]

# A is block diagonal: solve each diagonal block separately.
b1 = [6, 9]
b2 = [9, 8]

x1 = [b1[0] / 2, b1[1] / 3]
# A22 * x2 = b2 is a separate 2-by-2 system.
~~~

This is an illustration of structural decoupling, not a general solver. In practical applications, numerically stable linear system solving algorithms should be used instead of direct division in the general case.

## 16. Procedure for choosing a representation

When designing storage structures and algorithms for matrices, you can proceed as follows:

1. **Identify dimensions:** record the number of rows \(m\), number of columns \(n\), and number of nonzero elements.
2. **Measure density:** compute \(\operatorname{nnz}(A)/(mn)\).
3. **Inspect the zero pattern:** are nonzero elements concentrated by rows, by columns, in bands, or in blocks?
4. **Identify the dominant operations:** matrix-vector multiplication, row traversal, column traversal, addition, matrix multiplication, or solving systems?
5. **Choose the format:** COO is convenient for construction; CSR favors rows; CSC favors columns; dense matrices suit cases where most elements are nonzero.
6. **Look for block structure:** check whether groups of variables and groups of equations can be partitioned naturally.
7. **Benchmark actual performance:** compare runtime, memory, and fill-in on representative data.

Do not choose a format based solely on the fraction of zero elements. Access patterns and subsequent operations can be more important than a single density number.

## 17. Common mistakes

- **Assuming a sparse matrix only needs to store values:** positions must also be stored to know which row and column a value belongs to.
- **Confusing row index with column index in COO:** each triple must follow the exact row, column, value order of the format convention.
- **Confusing CSR with CSC:** CSR compresses by rows; CSC compresses by columns.
- **Misreading the pointer array:** in CSR, row \(i\) uses the range from indptr[i] up to before indptr[i+1].
- **Assuming sparse times sparse stays sparse:** multiplication can create fill-in and make the result denser.
- **Adding incompatible blocks:** addition requires each corresponding block to have the same dimensions.
- **Multiplying blocks with mismatched partitions:** the column count of each block in the left matrix must match the row count of the corresponding block in the right matrix.
- **Treating a zero block as having no indirect influence:** a 0 block only indicates no direct interaction in the current representation; groups can still interact through other blocks.
- **Arbitrarily decoupling a system with nonzero off-diagonal blocks:** the variable groups interact and cannot be solved independently without transforming the system first.
- **Choosing block size out of habit:** it needs to be measured on the actual structure and hardware.

## 18. Self-check exercises

**Exercise 1.** A matrix has dimensions \(100\times200\) and 1,000 nonzero elements. Compute the nonzero density.

**Answer:**

\[
\operatorname{density}(A)
=\frac{1000}{100\cdot200}
=0.05=5\%.
\]

**Exercise 2.** In CSR, a matrix has 3 rows and the indptr array is [0, 2, 2, 5]. How many nonzero elements does each row have?

**Answer:** Row 0 has \(2-0=2\) elements; row 1 has \(2-2=0\) elements; row 2 has \(5-2=3\) elements.

**Exercise 3.** Given:

\[
A=
\begin{bmatrix}
0&4&0\\
2&0&0\\
0&0&5
\end{bmatrix},
\qquad
\mathbf{x}=
\begin{bmatrix}1\\2\\3\end{bmatrix}.
\]

Compute \(A\mathbf{x}\).

**Answer:**

\[
A\mathbf{x}
=
\begin{bmatrix}
4\cdot2\\
2\cdot1\\
5\cdot3
\end{bmatrix}
=
\begin{bmatrix}8\\2\\15\end{bmatrix}.
\]

**Exercise 4.** When should CSR be chosen over CSC?

**Answer:** When operations frequently traverse by rows, such as matrix-vector multiplication or processing nonzero elements of each equation. If traversing is primarily by columns, CSC is usually more convenient.

**Exercise 5.** Given the block diagonal matrix:

\[
A=
\begin{bmatrix}
A_1&0\\
0&A_2
\end{bmatrix}.
\]

If \(A_1,A_2\) are both invertible, describe the solution of \(A\mathbf{x}=\mathbf{b}\).

**Answer:** Partition \(\mathbf{x}=(\mathbf{x}_1^T,\mathbf{x}_2^T)^T\) and \(\mathbf{b}=(\mathbf{b}_1^T,\mathbf{b}_2^T)^T\). Solve independently:

\[
A_1\mathbf{x}_1=\mathbf{b}_1,\qquad
A_2\mathbf{x}_2=\mathbf{b}_2.
\]

The solution of the full system is the concatenation of the two block solutions.

**Exercise 6.** Why can multiplying two sparse matrices produce a dense matrix?

**Answer:** An element \(c_{ij}\) can be nonzero if there exists an intermediate index \(\ell\) such that both \(a_{i\ell}\) and \(b_{\ell j}\) are nonzero. Many such connecting paths can create nonzero elements at many positions, causing fill-in.

**Exercise 7.** A block matrix is upper block triangular. Why can the system be solved in order from the last block to the first block?

**Answer:** The bottom block depends only on the variables in the last block. After solving that block, substitute the solution into the upper block's equation to continue solving. This is the principle of back substitution extended to the block level.

Sparse matrices exploit the fact that many elements equal 0 to save storage and operations. Block matrices exploit how variables and equations are grouped into components with clear relationships. When row, column, and block structures are properly understood, we can choose suitable representations, reduce computational cost, and organize solving linear systems more effectively.
