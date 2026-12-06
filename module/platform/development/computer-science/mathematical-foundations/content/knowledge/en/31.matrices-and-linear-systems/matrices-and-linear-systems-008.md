# Matrix rank and solution-set structure

A system of linear equations can have a unique solution, infinitely many solutions, or no solution. To distinguish these three cases, we do not need to solve each system from scratch separately. **Matrix rank** tells us how many linearly independent rows or columns there are; by comparing the rank of the coefficient matrix with the rank of the augmented matrix, we determine whether the system is consistent and how many degrees of freedom the solution set has.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, which builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Matrix rank and solution-set structure form the foundation of solving linear systems, data analysis, graphics, optimization, and numerical algorithms.

## 1. Systems of linear equations in matrix form

A system consisting of \(m\) linear equations in \(n\) unknowns can be written:

\[
\begin{cases}
a_{11}x_1+\cdots+a_{1n}x_n=b_1,\\
\quad\vdots\\
a_{m1}x_1+\cdots+a_{mn}x_n=b_m.
\end{cases}
\]

Set:

\[
A=
\begin{bmatrix}
a_{11}&\cdots&a_{1n}\\
\vdots&\ddots&\vdots\\
a_{m1}&\cdots&a_{mn}
\end{bmatrix},\qquad
\mathbf x=
\begin{bmatrix}x_1\\\vdots\\x_n\end{bmatrix},\qquad
\mathbf b=
\begin{bmatrix}b_1\\\vdots\\b_m\end{bmatrix}.
\]

We obtain the matrix form:

\[
\boxed{A\mathbf x=\mathbf b.}
\]

Where:

- \(A\in\mathbb R^{m\times n}\) is the **coefficient matrix**.
- \(\mathbf x\in\mathbb R^n\) is the vector of unknowns.
- \(\mathbf b\in\mathbb R^m\) is the constant vector.
- The augmented matrix is \([A\mid\mathbf b]\), formed by appending \(\mathbf b\) as the last column of \(A\).

The number of equations \(m\) and the number of unknowns \(n\) may differ. A system with more equations than unknowns can still have a unique solution if some equations are combinations of other equations; a system with fewer equations than unknowns can have infinitely many solutions or no solution depending on the data.

## 2. Row space, column space, and matrix rank

For a matrix \(A\in\mathbb R^{m\times n}\), each row is a vector in \(\mathbb R^n\), and each column is a vector in \(\mathbb R^m\).

The **row space** is the space spanned by the rows of \(A\). The **column space** is the space spanned by the columns of \(A\):

\[
\operatorname{Col}(A)
=\{A\mathbf x:\mathbf x\in\mathbb R^n\}
\subseteq\mathbb R^m.
\]

**Matrix rank**, denoted \(\operatorname{rank}(A)\) or \(\operatorname{rank}A\), is the dimension of the row space. A fundamental theorem states that the dimension of the row space equals the dimension of the column space, so:

\[
\boxed{
\operatorname{rank}(A)
=\dim\operatorname{Row}(A)
=\dim\operatorname{Col}(A).
}
\]

Rank can be understood as the maximum number of linearly independent rows, which also equals the maximum number of linearly independent columns.

If \(A\) has \(m\) rows and \(n\) columns, then:

\[
\boxed{0\leq\operatorname{rank}(A)\leq\min(m,n).}
\]

The zero matrix (every element equal to 0) has rank equal to 0. A matrix achieving the largest possible rank is called full rank along the corresponding dimension:

- Full column rank if \(\operatorname{rank}(A)=n\).
- Full row rank if \(\operatorname{rank}(A)=m\).

An \(n\times n\) square matrix of rank \(n\) is an invertible matrix; in that case the columns are linearly independent and the system \(A\mathbf x=\mathbf b\) has a unique solution for all \(\mathbf b\in\mathbb R^n\).

## 3. How to determine rank using Gaussian elimination

We usually compute rank by bringing the matrix to row echelon form or reduced row echelon form.

The three elementary row operations are:

1. Swap two rows.
2. Multiply a row by a nonzero number.
3. Add a multiple of another row to a row.

Elementary operations do not change the matrix rank. Therefore, they can be used to create zeros and identify independent rows.

In echelon form:

- Nonzero rows lie above all-zero rows.
- The first nonzero element of each row (the pivot) lies to the right of the pivot of the row above it.
- Elements below each pivot equal 0.

Rank equals the number of pivots, which also equals the number of nonzero rows in echelon form.

### Example of computing rank

Consider:

\[
A=
\begin{bmatrix}
1&2&3\\
2&4&6\\
1&1&1
\end{bmatrix}.
\]

Perform:

\[
R_2\leftarrow R_2-2R_1,\qquad
R_3\leftarrow R_3-R_1.
\]

We obtain:

\[
\begin{bmatrix}
1&2&3\\
0&0&0\\
0&-1&-2
\end{bmatrix}.
\]

Swap row 2 and row 3, then multiply row 2 by \(-1\):

\[
\begin{bmatrix}
1&2&3\\
0&1&2\\
0&0&0
\end{bmatrix}.
\]

There are two pivots, therefore:

\[
\boxed{\operatorname{rank}(A)=2.}
\]

The first two rows after transformation are linearly independent; the remaining row equals 0. The original matrix had three rows, yet only two independent rows.

## 4. Pivots, basic variables, and free variables

When performing Gaussian elimination on the system \(A\mathbf x=\mathbf b\), we transform the rows of the augmented matrix \([A\mid\mathbf b]\). Pivot positions in the coefficient columns identify the **basic variables**. Coefficient columns without pivots correspond to **free variables**.

Suppose \(A\) has \(n\) columns and rank \(r\). When the system is consistent:

- There are \(r\) basic variables.
- There are \(n-r\) free variables.

Each free variable can take an arbitrary value in \(\mathbb R\); the basic variables are expressed in terms of those free variables and constants.

Therefore the number of free variables is precisely the dimension of the solution set for a consistent system:

\[
\boxed{\text{number of degrees of freedom}=n-\operatorname{rank}(A).}
\]

The consistency condition is very important. If a row appears of the form:

\[
[0\quad0\quad\cdots\quad0\mid c],\qquad c\neq0,
\]

then the corresponding equation is \(0=c\), which is absurd. Then the system has no solution and there is no solution set to assign a dimension according to the formula above.

## 5. Augmented matrix and the Rouché–Capelli theorem

The system:

\[
A\mathbf x=\mathbf b
\]

has a solution if and only if \(\mathbf b\) belongs to the column space of \(A\):

\[
\mathbf b\in\operatorname{Col}(A).
\]

This means there exist coefficients \(x_1,\ldots,x_n\) such that:

\[
\mathbf b=x_1\mathbf a_1+\cdots+x_n\mathbf a_n,
\]

where \(\mathbf a_i\) is the \(i\)-th column of \(A\).

Appending \(\mathbf b\) as a new column forms the augmented matrix \([A\mid\mathbf b]\). If \(\mathbf b\) is already in the column space of \(A\), adding the column does not increase the rank. If \(\mathbf b\) is not in that column space, the rank increases by 1.

Therefore:

\[
\boxed{
A\mathbf x=\mathbf b\text{ has a solution}
\iff
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b]).
}
\]

This is the Rouché–Capelli theorem, also known as the Kronecker–Capelli theorem.

Denote:

\[
r=\operatorname{rank}(A),\qquad
r'=\operatorname{rank}([A\mid\mathbf b]).
\]

We always have \(r'\geq r\), and \(r'\) can only equal \(r\) or \(r+1\), because the augmented matrix adds only one column.

## 6. Three cases of the solution set

For a system with \(n\) unknowns, set:

\[
r=\operatorname{rank}(A),\qquad
r'=\operatorname{rank}([A\mid\mathbf b]).
\]

We have three cases:

| Condition | Conclusion | Solution-set structure |
|---|---|---|
| \(r<r'\) | No solution | Empty set |
| \(r=r'=n\) | Unique solution | A single point in \(\mathbb R^n\) |
| \(r=r'<n\) | Infinitely many solutions | An affine space of dimension \(n-r\) |

### Case 1: inconsistent system

If:

\[
\operatorname{rank}(A)
<\operatorname{rank}([A\mid\mathbf b]),
\]

then \(\mathbf b\) does not belong to the column space of \(A\), so there exists no \(\mathbf x\) satisfying \(A\mathbf x=\mathbf b\).

In Gaussian elimination, this appears as a row:

\[
0x_1+\cdots+0x_n=c,\qquad c\neq0.
\]

### Case 2: unique solution

If:

\[
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])=n,
\]

then the system is consistent and has no free variables. Therefore there is exactly one solution.

This condition requires full column rank, so the number of equations must be at least the number of unknowns: \(m\geq n\).

### Case 3: infinitely many solutions

If:

\[
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])=r<n,
\]

then the system is consistent but has \(n-r>0\) free variables. Each choice of the free variables produces a solution, so there are infinitely many solutions over the real numbers.

The solution set has \(n-r\) degrees of freedom and has the structure of an affine space.

## 7. Example of a system with a unique solution

Consider the system:

\[
\begin{cases}
x+y=3,\\
2x-y=0.
\end{cases}
\]

Augmented matrix:

\[
\left[
\begin{array}{cc|c}
1&1&3\\
2&-1&0
\end{array}
\right].
\]

Perform:

\[
R_2\leftarrow R_2-2R_1:
\quad
\left[
\begin{array}{cc|c}
1&1&3\\
0&-3&-6
\end{array}
\right].
\]

Divide row 2 by \(-3\), then subtract row 2 from row 1:

\[
\left[
\begin{array}{cc|c}
1&0&1\\
0&1&2
\end{array}
\right].
\]

Hence:

\[
x=1,\qquad y=2.
\]

The coefficient matrix has two pivots, so:

\[
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])=2=n.
\]

The system has a unique solution:

\[
\boxed{(x,y)=(1,2).}
\]

## 8. Example of a system with infinitely many solutions

Consider:

\[
\begin{cases}
x+y+z=2,\\
2x+2y+2z=4.
\end{cases}
\]

Augmented matrix:

\[
\left[
\begin{array}{ccc|c}
1&1&1&2\\
2&2&2&4
\end{array}
\right].
\]

Perform \(R_2\leftarrow R_2-2R_1\):

\[
\left[
\begin{array}{ccc|c}
1&1&1&2\\
0&0&0&0
\end{array}
\right].
\]

There is only one pivot, therefore:

\[
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])=1<3.
\]

The system is consistent and has two free variables. Choose:

\[
y=s,\qquad z=t,\qquad s,t\in\mathbb R.
\]

From the first equation:

\[
x=2-s-t.
\]

Thus the solution set is:

\[
\boxed{
\mathcal S=
\{(2-s-t,s,t):s,t\in\mathbb R\}.
}
\]

It can be written in vector form:

\[
\boxed{
\mathcal S
=(2,0,0)
+s(-1,1,0)+t(-1,0,1).
}
\]

The solution set is an affine plane in \(\mathbb R^3\), of dimension 2. The two original equations actually express the same constraint; the second equation is twice the first equation.

## 9. Example of an inconsistent system

Consider:

\[
\begin{cases}
x+y=1,\\
2x+2y=3.
\end{cases}
\]

Augmented matrix:

\[
\left[
\begin{array}{cc|c}
1&1&1\\
2&2&3
\end{array}
\right].
\]

Perform \(R_2\leftarrow R_2-2R_1\):

\[
\left[
\begin{array}{cc|c}
1&1&1\\
0&0&1
\end{array}
\right].
\]

The last row corresponds to:

\[
0x+0y=1,
\]

which is a contradiction. Therefore:

\[
\operatorname{rank}(A)=1,\qquad
\operatorname{rank}([A\mid\mathbf b])=2.
\]

The two ranks are unequal, so the system has no solution:

\[
\boxed{\mathcal S=\varnothing.}
\]

## 10. Solution space of a homogeneous system

A linear system is called **homogeneous** if:

\[
\boxed{A\mathbf x=\mathbf0.}
\]

A homogeneous system always has at least one solution, namely:

\[
\mathbf x=\mathbf0.
\]

The set of all solutions of a homogeneous system is called the **null space** or **kernel** of \(A\):

\[
\boxed{
\operatorname{Null}(A)
=\{\mathbf x\in\mathbb R^n:A\mathbf x=\mathbf0\}.
}
\]

This is a subspace of \(\mathbb R^n\), because:

- It contains the zero vector.
- If \(\mathbf u,\mathbf v\) are solutions, then \(A(\mathbf u+\mathbf v)=0\).
- If \(\mathbf u\) is a solution and \(c\in\mathbb R\), then \(A(c\mathbf u)=0\).

### Rank–nullity theorem

For \(A\in\mathbb R^{m\times n}\):

\[
\boxed{
\operatorname{rank}(A)
+\operatorname{nullity}(A)=n,
}
\]

where:

\[
\operatorname{nullity}(A)=\dim\operatorname{Null}(A).
\]

Therefore:

\[
\boxed{\dim\operatorname{Null}(A)=n-r.}
\]

This is the rank–nullity theorem. It explains why a homogeneous system has \(n-r\) free variables when the rank of the matrix is \(r\).

### Example

Consider the system:

\[
\begin{cases}
x+y+z=0,\\
x-y+z=0.
\end{cases}
\]

Adding and subtracting the two equations:

\[
2x+2z=0\Rightarrow x=-z,
\]

\[
2y=0\Rightarrow y=0.
\]

Set \(z=t\), we obtain:

\[
\mathbf x=t(-1,0,1),\qquad t\in\mathbb R.
\]

The matrix has rank 2 and 3 unknowns, so the solution space has dimension:

\[
3-2=1.
\]

The solutions form a line passing through the origin.

## 11. The solution set of a nonhomogeneous system is an affine space

Consider a consistent system:

\[
A\mathbf x=\mathbf b.
\]

Choose a particular solution \(\mathbf x_p\), i.e.,

\[
A\mathbf x_p=\mathbf b.
\]

If \(\mathbf z\in\operatorname{Null}(A)\), then:

\[
\begin{aligned}
A(\mathbf x_p+\mathbf z)
&=A\mathbf x_p+A\mathbf z\\
&=\mathbf b+\mathbf0\\
&=\mathbf b.
\end{aligned}
\]

Therefore every vector \(\mathbf x_p+\mathbf z\) is a solution.

Conversely, if \(\mathbf x\) is any solution, then:

\[
A(\mathbf x-\mathbf x_p)
=A\mathbf x-A\mathbf x_p
=\mathbf b-\mathbf b
=\mathbf0.
\]

It follows that \(\mathbf x-\mathbf x_p\in\operatorname{Null}(A)\), or \(\mathbf x=\mathbf x_p+\mathbf z\) with \(\mathbf z\in\operatorname{Null}(A)\).

Therefore:

\[
\boxed{
\mathcal S
=\mathbf x_p+\operatorname{Null}(A).
}
\]

This is the complete description of the solution-set structure of a consistent system.

- If \(\operatorname{Null}(A)=\{\mathbf0\}\), the solution set contains only \(\mathbf x_p\).
- If the null space is nontrivial (has positive dimension), the solution set has infinitely many points.
- The solution set is translated from the subspace \(\operatorname{Null}(A)\), so it is an **affine space**.

Unlike a subspace, the affine space of a nonhomogeneous system generally does not contain the origin.

## 12. Geometry of the solution set

In \(\mathbb R^n\), if the system is consistent and \(\operatorname{rank}(A)=r\), the solution set has dimension \(n-r\).

Some geometric cases:

| Solution-set dimension | Typical shape |
|---:|---|
| 0 | A single point |
| 1 | An affine line |
| 2 | An affine plane |
| \(k\) | A \(k\)-dimensional affine space |

In \(\mathbb R^3\):

- One independent equation usually defines a plane if the system is consistent.
- Two independent equations can intersect along a line.
- Three independent equations can determine a single point.
- Contradictory equations can have no common point.

This is the geometric interpretation of the number of pivots and the number of free variables. For higher dimensions, we use the concept of an affine space instead of three-dimensional visualization.

## 13. Rank and linear transformations

A matrix \(A\in\mathbb R^{m\times n}\) defines a linear transformation:

\[
T:\mathbb R^n\to\mathbb R^m,\qquad
T(\mathbf x)=A\mathbf x.
\]

The image of the map is the column space:

\[
\operatorname{Im}(T)=\operatorname{Col}(A).
\]

Therefore:

\[
\dim\operatorname{Im}(T)=\operatorname{rank}(A).
\]

The kernel of the map is the null space:

\[
\ker(T)=\operatorname{Null}(A).
\]

The rank–nullity theorem becomes:

\[
\dim\ker(T)+\dim\operatorname{Im}(T)=n.
\]

From the mapping viewpoint:

- \(T\) is injective if and only if \(\ker(T)=\{\mathbf0\}\), equivalently \(\operatorname{rank}(A)=n\).
- \(T\) is surjective if and only if \(\operatorname{rank}(A)=m\).
- If \(m=n\), injectivity and surjectivity are equivalent; then \(A\) is invertible.

This connects solution-set structure with properties of linear transformations.

## 14. Full rank and implications for systems of equations

### Full column rank

If:

\[
\operatorname{rank}(A)=n,
\]

then the null space contains only the zero vector. The system \(A\mathbf x=\mathbf b\), if consistent, has a unique solution.

If \(m>n\), the system has more equations than unknowns. Full column rank can still occur; some equations may be redundant without losing uniqueness.

### Full row rank

If:

\[
\operatorname{rank}(A)=m,
\]

then the map \(T:\mathbb R^n\to\mathbb R^m\) is surjective. Every \(\mathbf b\in\mathbb R^m\) has at least one solution.

This can only occur when \(n\geq m\). If \(n>m\), each consistent system has at least \(n-m\) degrees of freedom; when rank reaches \(m\), the dimension of the solution set is exactly \(n-m\).

### Square matrices

For \(A\in\mathbb R^{n\times n}\), the following conditions are equivalent:

- \(\operatorname{rank}(A)=n\).
- The columns of \(A\) are linearly independent.
- \(\operatorname{Null}(A)=\{\mathbf0\}\).
- \(A\) is invertible.
- \(\det(A)\neq0\).
- For all \(\mathbf b\), the system \(A\mathbf x=\mathbf b\) has a unique solution.

These criteria are different perspectives on the same linear structure.

## 15. Procedure for analyzing a system using rank

For the system \(A\mathbf x=\mathbf b\), we can solve and classify according to the procedure:

1. Identify the number of equations \(m\), number of unknowns \(n\), coefficient matrix \(A\), and vector \(\mathbf b\).
2. Form the augmented matrix \([A\mid\mathbf b]\).
3. Use elementary row operations to bring the augmented matrix to echelon form.
4. Find the pivots in the coefficient columns and determine the rank \(r\) of \(A\).
5. Check for rows of the form \(0=\text{nonzero number}\). If present, the system has no solution.
6. Compute the rank \(r'\) of the augmented matrix or use the contradictory row directly.
7. If \(r\neq r'\), conclude no solution.
8. If \(r=r'=n\), conclude a unique solution and read the values of the variables by back substitution or reduced row echelon form.
9. If \(r=r'<n\), identify free variables, express basic variables in terms of them, and write the parametric solution.
10. If a structural description is needed, find a particular solution and a basis of \(\operatorname{Null}(A)\), then write \(\mathcal S=\mathbf x_p+\operatorname{Null}(A)\).

During Gaussian elimination, the same row operation must be applied to the entire augmented matrix, including the \(\mathbf b\) column. Transforming only the coefficient matrix while ignoring the constant column changes the system being solved.

## 16. Implementing Gaussian elimination and determining rank

The following Python snippet illustrates Gaussian elimination with real numbers. The function returns echelon form, rank, and the list of pivot columns. In real numerical applications, an error tolerance suited to the data scale must be chosen.

~~~python
def row_echelon(matrix, eps=1e-10):
    """Return row-echelon form, rank, and pivot-column indices."""
    a = [list(map(float, row)) for row in matrix]
    if not a:
        return a, 0, []

    rows = len(a)
    cols = len(a[0])
    if any(len(row) != cols for row in a):
        raise ValueError("Matrix rows must have equal length")

    pivot_columns = []
    pivot_row = 0

    for col in range(cols):
        # Select the largest available pivot in this column.
        best = max(
            range(pivot_row, rows),
            key=lambda r: abs(a[r][col]),
            default=pivot_row,
        )
        if pivot_row >= rows or abs(a[best][col]) <= eps:
            continue

        a[pivot_row], a[best] = a[best], a[pivot_row]
        pivot = a[pivot_row][col]

        for r in range(pivot_row + 1, rows):
            factor = a[r][col] / pivot
            for c in range(col, cols):
                a[r][c] -= factor * a[pivot_row][c]
            if abs(a[r][col]) <= eps:
                a[r][col] = 0.0

        pivot_columns.append(col)
        pivot_row += 1
        if pivot_row == rows:
            break

    return a, len(pivot_columns), pivot_columns

matrix = [
    [1, 2, 3],
    [2, 4, 6],
    [1, 1, 1],
]

echelon, rank, pivots = row_echelon(matrix)
print("rank =", rank)          # 2
print("pivot columns =", pivots)
~~~

For an \(m\times n\) matrix, Gaussian elimination has time complexity on the order of \(O(mn\min(m,n))\) in the basic arithmetic model; for an \(n\times n\) square matrix, the complexity is \(O(n^3)\). The code above uses partial pivoting and a threshold eps to reduce the effect of floating-point errors; this is an educational illustration and does not replace tested linear algebra libraries for large systems.

## 17. Numerical sensitivity and rank in practical computation

With exact integer or rational data, pivots can be determined by exact arithmetic. With floating-point data, a very small value can be:

- Mathematically zero, yet exhibiting rounding error.
- A genuinely nonzero value that is very small relative to the other elements.

Therefore, numerical algorithms usually use **partial pivoting**: choose the element with the largest absolute value in the remaining part of the column as the pivot, then swap the corresponding row to the pivot position.

The threshold eps should be chosen relative to the data magnitude and arithmetic precision. A fixed threshold does not suit all matrices. In numerically sensitive problems, SVD (singular value decomposition) and a relative threshold on the singular values can be used to estimate numerical rank.

Numerical rank depends on the chosen threshold; it can differ from the exact algebraic rank when a matrix is nearly singular.

## 18. Common mistakes

- **Counting the number of rows instead of the number of independent rows:** a matrix may have many linearly dependent rows; rank is the number of pivots.
- **Confusing coefficient matrix rank with augmented matrix rank:** both must be compared to check consistency.
- **Ignoring contradictory rows:** a row \(0=1\) makes the system inconsistent, even though the coefficient matrix can still have low rank.
- **Concluding infinitely many solutions solely because there are fewer equations than unknowns:** consistency must be checked first.
- **Forgetting the number of free variables:** when the system is consistent, the dimension of the solution set is \(n-\operatorname{rank}(A)\).
- **Saying a nonhomogeneous solution set is a subspace:** in general it is an affine space; only a homogeneous system has a subspace as its solution set.
- **Assuming every square system has a unique solution:** this holds only when the coefficient matrix has full rank.
- **Transforming rows inconsistently on the augmented matrix:** operations must be applied to the constant column as well.
- **Confusing pivots with arbitrary nonzero elements:** a pivot is the leading element in each row of echelon form.
- **Ignoring real-number errors:** in floating-point computation, pivoting and appropriate thresholds are needed.

## 19. Self-check exercises

**Exercise 1.** Find the rank of the matrix:

\[
A=\begin{bmatrix}
1&2&3\\
2&4&6\\
1&1&1
\end{bmatrix}.
\]

**Exercise 2.** A matrix \(A\) has 5 columns and rank equal to 3. What is the dimension of the null space of \(A\)?

**Exercise 3.** The system \(A\mathbf x=\mathbf b\) has 4 unknowns, \(\operatorname{rank}(A)=4\), and \(\operatorname{rank}([A\mid\mathbf b])=4\). How many solutions does the system have?

**Exercise 4.** A system has 5 unknowns, coefficient matrix rank equal to 2, and augmented matrix rank also equal to 2. How many free variables are there and what is the dimension of the solution set?

**Exercise 5.** If \(\operatorname{rank}(A)=2\) while \(\operatorname{rank}([A\mid\mathbf b])=3\), does the system have a solution? Why?

**Exercise 6.** Write the solution set of the system:

\[
\begin{cases}
x+y+z=2,\\
2x+2y+2z=4.
\end{cases}
\]

**Exercise 7.** For a homogeneous system \(A\mathbf x=\mathbf0\), why does the system always have a solution?

**Exercise 8.** If \(A\) is an \(n\times n\) square matrix and \(\operatorname{rank}(A)=n\), state the conclusions about invertibility and the solution of \(A\mathbf x=\mathbf b\).

**Exercise 9.** Given \(A\in\mathbb R^{3\times5}\) with rank 3. Is the map \(T(\mathbf x)=A\mathbf x\) surjective? What is the dimension of the null space?

**Exercise 10.** A Gaussian elimination produces the last row \([0\quad0\quad0\mid -2]\). Can the system have a solution?

### Suggested answers

1. Gaussian elimination yields two pivots, so \(\operatorname{rank}(A)=2\).
2. By the rank–nullity theorem, nullity \(=5-3=2\).
3. Both ranks are equal so the system is consistent; rank equals the number of unknowns so the solution is unique.
4. There are \(5-2=3\) free variables; the solution set is a 3-dimensional affine space.
5. No. The two ranks differ, so \(\mathbf b\) does not belong to the column space of \(A\).
6. \(\mathcal S=\{(2-s-t,s,t):s,t\in\mathbb R\}\).
7. \(\mathbf x=\mathbf0\) always satisfies \(A\mathbf0=\mathbf0\).
8. \(A\) is invertible, the null space contains only the zero vector, and for every \(\mathbf b\in\mathbb R^n\), the system has the unique solution \(\mathbf x=A^{-1}\mathbf b\).
9. Yes. Rank equals the number of rows so the map from \(\mathbb R^5\) to \(\mathbb R^3\) is surjective; nullity \(=5-3=2\).
10. No. The last row represents \(0=-2\), which is a contradiction.

## Conclusion

Matrix rank is the dimension of the row space, which also equals the dimension of the column space and the number of pivots after Gaussian elimination. The Rouché–Capelli theorem states that the system \(A\mathbf x=\mathbf b\) is consistent when the rank of the coefficient matrix equals the rank of the augmented matrix. If the common rank equals the number of unknowns, the solution is unique; if it is less than the number of unknowns, the system has infinitely many solutions with \(n-r\) degrees of freedom. The solution set of a homogeneous system is the null space, while the solution set of a consistent nonhomogeneous system is a translation of the null space, i.e., an affine space. These results turn solution classification into a rank-determination problem and deepen understanding of the structure of linear systems.
