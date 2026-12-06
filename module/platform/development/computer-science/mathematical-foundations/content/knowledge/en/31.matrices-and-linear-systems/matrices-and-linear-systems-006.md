# Elementary row operations, echelon form, and Gaussian elimination

In the chapter **Matrices and Linear Systems**, this lesson presents how to transform a system of linear equations into an easier-to-solve form using elementary row operations. The three allowed operations are swapping two rows, multiplying a row by a nonzero number, and adding a multiple of another row to a row. They preserve the solution set of the system when applied simultaneously to the augmented matrix. Repeating these operations brings the matrix to echelon form, from which we use back substitution to find solutions, determine rank, and classify the system as having no solution, a unique solution, or infinitely many solutions.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it develops reasoning about correctness, algorithm growth analysis, and problem modeling using mathematical notation and structures. Gaussian elimination is the foundation of solving linear systems in simulation, graphics, optimization, signal processing, data analysis, and many computer science algorithms.

After this lesson, learners can:

- Write a system of linear equations in augmented matrix form.
- State and correctly apply the three elementary row operations.
- Explain why row operations preserve the solution set.
- Recognize row echelon form and reduced row echelon form.
- Identify pivots, basic variables, and free variables.
- Perform Gaussian elimination and back substitution to solve a system.
- Use Gauss–Jordan elimination to bring a matrix to reduced row echelon form.
- Classify a system using the ranks of the coefficient matrix and the augmented matrix.
- Find a basis of the solution space of a homogeneous system.
- Understand the role of row swapping, pivot selection, and numerical error in computation.

## 1. Systems of linear equations and augmented matrices

A system of m linear equations in n unknowns has the form:

\[
\begin{cases}
a_{11}x_1+a_{12}x_2+\cdots+a_{1n}x_n=b_1,\\
a_{21}x_1+a_{22}x_2+\cdots+a_{2n}x_n=b_2,\\
\qquad\vdots\\
a_{m1}x_1+a_{m2}x_2+\cdots+a_{mn}x_n=b_m.
\end{cases}
\]

We write the system compactly in the form:

\[
\boxed{Ax=b,}
\]

where:

- A is the m×n coefficient matrix.
- x is the column vector of n unknowns.
- b is the column vector of m right-hand side constants.

The **augmented matrix** records both the coefficients and the right-hand side simultaneously:

\[
[A\mid b].
\]

For example, the system:

\[
\begin{cases}
x+2y-z=3,\\
2x-y+z=1,\\
3x+y=4
\end{cases}
\]

has the augmented matrix:

\[
\left[
\begin{array}{rrr|r}
1&2&-1&3\\
2&-1&1&1\\
3&1&0&4
\end{array}
\right].
\]

During Gaussian elimination, operations are performed on entire rows of the augmented matrix, including the right-hand side column. If only the coefficient matrix is transformed without transforming the right-hand side correspondingly, the system of equations will be altered.

## 2. Three elementary row operations

The three elementary row operations are:

1. **Swap two rows:** replace row i and row j with each other, denoted Rᵢ↔Rⱼ.
2. **Multiply a row by a nonzero number:** replace Rᵢ by cRᵢ, with c≠0.
3. **Add a multiple of one row to another row:** replace Rᵢ by Rᵢ+cRⱼ, with i≠j.

Example:

\[
\begin{bmatrix}
1&2\\
3&4
\end{bmatrix}
\xrightarrow{R_2\leftarrow R_2-3R_1}
\begin{bmatrix}
1&2\\
0&-2
\end{bmatrix}.
\]

The third operation eliminated the element 3 at row 2, column 1.

### Why do these operations preserve solutions?

Each row of the augmented matrix represents an equation. The three operations correspond to equivalent manipulations on the system of equations:

- Changing the order of two equations does not change the solution conditions.
- Multiplying both sides of an equation by a nonzero number does not change the solution set.
- Adding a multiple of another equation to an equation does not change the solution set, because the operation can be reversed by subtracting that multiple back.

Each operation has an inverse operation of the same type. Therefore the two systems before and after transformation have the same solution set. We say they are **row equivalent**.

The condition c≠0 in row scaling is mandatory. If an equation is multiplied by 0, information can be erased and a non-equivalent system can be created.

## 3. Row echelon form

A matrix is in **row echelon form** (REF) if it satisfies:

1. All rows consisting entirely of 0s lie below rows with nonzero elements.
2. The first nonzero element of each nonzero row, called the **pivot** or leading entry, lies to the right of the pivot of the row above it.
3. All elements below each pivot are equal to 0.

For example, the following matrix is in echelon form:

\[
\begin{bmatrix}
1&2&-1&4\\
0&3&5&2\\
0&0&2&7\\
0&0&0&0
\end{bmatrix}.
\]

The pivots lie in column 1, column 2, and column 3 respectively. The pivots shift to the right as we move downward, forming a staircase shape.

Pivots do not have to equal 1. The following matrix is also in echelon form:

\[
\begin{bmatrix}
2&1&0\\
0&-5&3\\
0&0&4
\end{bmatrix}.
\]

Row echelon form is not unique: the same matrix can be transformed into many different REF matrices by different sequences of row operations.

## 4. Reduced row echelon form

A matrix is in **reduced row echelon form** (RREF) if it satisfies the conditions of REF and additionally:

1. Every pivot equals 1.
2. In a column containing a pivot, every element other than the pivot equals 0, including elements above the pivot.

Example:

\[
\begin{bmatrix}
1&0&2&0&5\\
0&1&-3&0&1\\
0&0&0&1&4\\
0&0&0&0&0
\end{bmatrix}
\]

is in reduced row echelon form. Columns 1, 2, and 4 are pivot columns.

Every matrix has a unique reduced row echelon form. Therefore RREF is useful for reading rank, basic variables, free variables, and the general solution independently of intermediate elimination choices.

## 5. Pivots and free variables

When reducing the augmented matrix to REF or RREF:

- A **pivot column** is a column containing a pivot of the coefficient matrix.
- A **basic variable** (pivot variable) is a variable corresponding to a pivot column.
- A **free variable** is a variable corresponding to a column without a pivot.

If there are n variables and the rank of the coefficient matrix equals r, then there are r pivot variables and n−r free variables.

For example, the coefficient matrix in RREF:

\[
\begin{bmatrix}
1&0&2&0\\
0&1&-3&0\\
0&0&0&1
\end{bmatrix}
\]

has pivots in columns 1, 2, and 4. If the columns correspond to x₁,x₂,x₃,x₄, then x₁,x₂,x₄ are pivot variables and x₃ is a free variable.

Note: when considering the system Ax=b, the last column of the augmented matrix is the right-hand side column, not a variable column. Do not count that column as a variable when determining the number of free variables.

## 6. Gaussian elimination

**Gaussian elimination** is the procedure of using elementary row operations to bring the augmented matrix to echelon form. Then we solve from the last row upward using back substitution.

General procedure:

1. Find a column with a nonzero element to serve as a pivot in the unreduced part of the matrix.
2. If necessary, swap rows to bring the pivot element to the current row.
3. Use row-addition of a multiple to make the elements below the pivot equal 0.
4. Move to the next row and the column to the right of the chosen pivot.
5. Continue until no pivots remain or all rows have been examined.
6. Check for contradictory rows, then back-substitute if the system has a solution.

Columns without a pivot may correspond to free variables. If a column under consideration has only 0 elements in the remaining part, skip that column and move to the next column.

## 7. Complete example: solving a system by Gaussian elimination

Consider the system:

\[
\begin{cases}
x+y+z=6,\\
2x+3y+z=11,\\
x-y+2z=5.
\end{cases}
\]

Augmented matrix:

\[
\left[
\begin{array}{rrr|r}
1&1&1&6\\
2&3&1&11\\
1&-1&2&5
\end{array}
\right].
\]

**Step 1:** use row 1 to eliminate the elements below the first pivot:

\[
R_2\leftarrow R_2-2R_1,\qquad
R_3\leftarrow R_3-R_1.
\]

We obtain:

\[
\left[
\begin{array}{rrr|r}
1&1&1&6\\
0&1&-1&-1\\
0&-2&1&-1
\end{array}
\right].
\]

**Step 2:** use the pivot in row 2, column 2 to eliminate the element below:

\[
R_3\leftarrow R_3+2R_2.
\]

Result:

\[
\left[
\begin{array}{rrr|r}
1&1&1&6\\
0&1&-1&-1\\
0&0&-1&-3
\end{array}
\right].
\]

The matrix is now in echelon form. The equivalent system is:

\[
\begin{cases}
x+y+z=6,\\
y-z=-1,\\
-z=-3.
\end{cases}
\]

**Step 3:** back substitution:

\[
z=3,
\]

\[
y-z=-1\Longrightarrow y=2,
\]

\[
x+y+z=6\Longrightarrow x=1.
\]

Thus the unique solution is:

\[
\boxed{(x,y,z)=(1,2,3).}
\]

Check in the original system:

\[
1+2+3=6,\quad
2+3(2)+3=11,\quad
1-2+2(3)=5.
\]

All three equations hold.

## 8. Gauss–Jordan elimination

**Gauss–Jordan elimination** further transforms the REF matrix into RREF by:

- Dividing each pivot row by its pivot value so the pivot equals 1.
- Eliminating the elements above each pivot so each pivot column has only a single 1.

For example, from the echelon matrix:

\[
\left[
\begin{array}{rrr|r}
1&1&1&6\\
0&1&-1&-1\\
0&0&-1&-3
\end{array}
\right]
\]

we normalize the last row, then eliminate the elements above the column 3 pivot, and then eliminate the element above the column 2 pivot. The resulting RREF is:

\[
\left[
\begin{array}{rrr|r}
1&0&0&1\\
0&1&0&2\\
0&0&1&3
\end{array}
\right].
\]

Reading directly gives x=1, y=2, z=3.

Gaussian elimination typically stops at REF and uses back substitution; Gauss–Jordan continues to RREF. Both preserve solutions. Gauss–Jordan typically performs more operations, but RREF is convenient when expressing general solutions or determining inverse matrices.

## 9. Classifying systems of linear equations

Given the system Ax=b, where A has n columns. Let:

\[
r=\operatorname{rank}(A),\qquad
r' =\operatorname{rank}([A\mid b]).
\]

The Rouché–Capelli theorem states that the system has a solution if and only if:

\[
\boxed{\operatorname{rank}(A)
=\operatorname{rank}([A\mid b]).}
\]

If the system has a solution:

- It has a unique solution when r=n.
- It has infinitely many solutions when r<n; the number of free variables is n−r.

If r<r', the system has no solution.

### Direct sign in the echelon matrix

A row of the form:

\[
[0\quad0\quad\cdots\quad0\mid c],
\qquad c\ne0,
\]

corresponds to the equation 0=c, which is absurd. Therefore the system has no solution.

If there is no contradictory row, the system has a solution. When all variables are pivot variables, the solution is unique; if free variables remain, the system has infinitely many solutions.

## 10. Example of an inconsistent system

Consider:

\[
\begin{cases}
x+y=2,\\
2x+2y=5.
\end{cases}
\]

Augmented matrix:

\[
\left[
\begin{array}{rr|r}
1&1&2\\
2&2&5
\end{array}
\right].
\]

Perform:

\[
R_2\leftarrow R_2-2R_1
\]

giving:

\[
\left[
\begin{array}{rr|r}
1&1&2\\
0&0&1
\end{array}
\right].
\]

The last row represents 0=1, so the system has no solution. The rank of the coefficient matrix equals 1, whereas the rank of the augmented matrix equals 2.

## 11. Example of a system with infinitely many solutions

Consider:

\[
\begin{cases}
x+2y-z=1,\\
2x+4y-2z=2,\\
3x+6y-3z=3.
\end{cases}
\]

After row operations, we obtain:

\[
\left[
\begin{array}{rrr|r}
1&2&-1&1\\
0&0&0&0\\
0&0&0&0
\end{array}
\right].
\]

The system leaves only the equation:

\[
x+2y-z=1.
\]

Choose y=s, z=t as two free variables. Then:

\[
x=1-2s+t.
\]

General solution:

\[
\boxed{
(x,y,z)=(1-2s+t,\ s,\ t),\quad s,t\in\mathbb R.
}
\]

The system has rank 1 and 3 variables, so there are 3−1=2 free variables.

## 12. Homogeneous systems

The system:

\[
Ax=0
\]

is called a **homogeneous system**. This system always has the trivial solution x=0.

The solutions of the homogeneous system form the kernel space of A:

\[
\ker(A)=\{x:Ax=0\}.
\]

By the rank–nullity theorem:

\[
\boxed{\operatorname{rank}(A)+\dim\ker(A)=n,}
\]

where n is the number of columns of A. Therefore:

- If rank(A)=n, the unique solution is the trivial solution.
- If rank(A)<n, the system has nontrivial solutions and the solution space has dimension n−rank(A).

### Example

Consider:

\[
\begin{cases}
x+2y-z=0,\\
2x+4y-2z=0.
\end{cases}
\]

The two equations are dependent. The remaining independent equation is:

\[
x=-2y+z.
\]

Set y=s, z=t, we have:

\[
\begin{bmatrix}x\\y\\z\end{bmatrix}
=s\begin{bmatrix}-2\\1\\0\end{bmatrix}
+t\begin{bmatrix}1\\0\\1\end{bmatrix}.
\]

The two vectors in the representation form a basis of the solution space.

## 13. Matrix rank and the meaning of pivots

The **rank** of a matrix is the number of pivots in its echelon form. Rank does not change under elementary row operations.

Equivalent interpretations of the rank of A:

- Maximum number of linearly independent rows.
- Maximum number of linearly independent columns.
- Number of pivots in REF or RREF.
- Dimension of the row space and column space.

When reducing A to RREF:

- The pivot positions identify the pivot columns.
- The pivot columns of the **original matrix** form a basis of the column space of A.
- The nonzero rows of RREF form a basis of the row space of A.

Do not conclude that the pivot columns of RREF form a basis of the original column space: row operations can change the columns themselves as vectors in the target space, even though they preserve rank.

## 14. Solving a system with RREF and parameterizing solutions

When the augmented matrix is in RREF, each pivot row typically expresses one pivot variable as a combination of free variables and constants.

Procedure to express the solution:

1. Identify the pivot columns in the coefficient matrix part.
2. Variables corresponding to non-pivot columns are chosen as free parameters.
3. Read each equation to express the pivot variables in terms of the parameters.
4. Write the solution in vector form or parametric form.
5. Substitute back into the original system to check.

For example, if the RREF of the augmented matrix is:

\[
\left[
\begin{array}{rrrr|r}
1&0&2&-1&3\\
0&1&-3&4&2\\
0&0&0&0&0
\end{array}
\right],
\]

then:

\[
\begin{cases}
x_1+2x_3-x_4=3,\\
x_2-3x_3+4x_4=2.
\end{cases}
\]

Set x₃=s, x₄=t, we get:

\[
\begin{aligned}
x_1&=3-2s+t,\\
x_2&=2+3s-4t,\\
x_3&=s,\\
x_4&=t.
\end{aligned}
\]

Two free parameters indicate that the solution set is an affine plane in R⁴.

## 15. Invertible matrices and finding the inverse matrix

Gaussian elimination also allows checking invertibility and finding the inverse of a square matrix A.

Augment A with the identity matrix of the same dimensions:

\[
[A\mid I].
\]

If row operations can reduce the left part to I, we obtain:

\[
[I\mid A^{-1}].
\]

This happens if and only if A is invertible. If the left part cannot achieve full rank, A is not invertible.

Example:

\[
A=\begin{bmatrix}1&2\\3&4\end{bmatrix},
\qquad
[A\mid I]=
\left[
\begin{array}{rr|rr}
1&2&1&0\\
3&4&0&1
\end{array}
\right].
\]

Gauss–Jordan elimination yields:

\[
\left[
\begin{array}{rr|rr}
1&0&-2&1\\
0&1&\frac32&-\frac12
\end{array}
\right].
\]

Therefore:

\[
\boxed{
A^{-1}=
\begin{bmatrix}
-2&1\\
\frac32&-\frac12
\end{bmatrix}.
}
\]

We can verify by multiplying AA⁻¹=I.

In numerical computation, one should not compute the explicit inverse by default to solve Ax=b; solving the system via factorization or elimination is usually more efficient and stable.

## 16. Effect of row operations on the determinant

For a square matrix, the three elementary operations affect the determinant as follows:

| Operation | Effect on determinant |
|---|---|
| Swap two rows | Reverses the sign of the determinant |
| Multiply a row by c | Determinant is multiplied by c |
| Add c times another row to a row | Determinant is unchanged |

Therefore, Gaussian elimination can be used to compute determinants: reduce the matrix to upper triangular form, tracking row swaps and row scalings. The determinant of a triangular matrix equals the product of the elements on the main diagonal.

If an all-zero row appears in a square matrix, the determinant equals 0 and the matrix is not invertible.

## 17. Pivot selection and row swapping

During elimination, a pivot is the element used to eliminate other elements in the column. If the element at the intended pivot position is 0 while a nonzero element remains below, we need to swap rows to bring a nonzero element to the pivot position.

Example:

\[
\begin{bmatrix}
0&2\\
1&3
\end{bmatrix}
\xrightarrow{R_1\leftrightarrow R_2}
\begin{bmatrix}
1&3\\
0&2
\end{bmatrix}.
\]

If the entire remaining portion of the column under consideration is equal to 0, that column has no pivot at the current step; we move to the next column.

### Pivot selection in floating-point arithmetic

In exact arithmetic, any nonzero pivot can be used to eliminate. In floating-point arithmetic, a very small pivot can cause large multipliers and amplify rounding errors.

**Partial pivoting** usually selects the element with the largest absolute value in the current column, from the current row downward, and swaps rows to bring it to the pivot position. This technique improves numerical stability in many practical problems.

If a matrix is nearly singular or poorly conditioned, results may still be sensitive to errors. In such cases, condition number, arithmetic precision, and an appropriate factorization method should be considered.

## 18. Gaussian elimination algorithm in pseudocode

For an augmented matrix M with m rows and n variable columns, Gaussian elimination pseudocode can be described as:

~~~text
gaussian_elimination(M, m, n):
    pivot_row = 0
    pivot_columns = []

    for col from 0 to n - 1:
        find a row r >= pivot_row with M[r, col] != 0

        if no such row exists:
            continue

        swap M[pivot_row] with M[r]

        for i from pivot_row + 1 to m - 1:
            factor = M[i, col] / M[pivot_row, col]
            M[i] = M[i] - factor * M[pivot_row]

        append col to pivot_columns
        pivot_row = pivot_row + 1

        if pivot_row == m:
            break

    return M, pivot_columns
~~~

The pseudocode above produces echelon form, assuming comparison with 0 has exact meaning. With floating-point real numbers, a tolerance threshold and pivot selection strategy are required; a number near 0 should not be checked mechanically using exact equality comparison.

After obtaining REF:

- Check for rows with 0 coefficients but nonzero right-hand side to detect no solution.
- If the system is consistent, use back substitution to find the solution.
- Use non-pivot columns to identify free variables.

## 19. Computational complexity

For a dense square matrix of size n×n, standard Gaussian elimination requires a number of operations proportional to:

\[
O(n^3).
\]

This is the cubic arithmetic complexity commonly used to describe solving a system by direct elimination. Memory for storing the matrix is O(n²) if updated in place.

For a rectangular m×n matrix, the number of operations depends on the number of rows, number of columns, and pivot structure; a general bound for dense elimination is on the order of the operations on the remaining blocks, often described as O(mn min(m,n)).

Sparse matrices have many 0 elements. Direct elimination can create new nonzero elements, a phenomenon called **fill-in**. Pivot order and row/column permutations can significantly affect time and memory.

For large and sparse systems, iterative methods such as Jacobi, Gauss–Seidel, or conjugate gradient may be more suitable depending on matrix properties and accuracy requirements. These methods do not replace Gaussian elimination in all cases; the choice depends on size, sparsity, structure, and conditioning.

## 20. Applications in computer science

### Solving constraint systems

Linear conditions in resource models, flow balancing, electrical circuits, or geometry problems can be represented as Ax=b. Gaussian elimination helps check consistency and find solutions.

### Computer graphics

Computing intersections, recovering coordinates, solving geometric constraints, or finding transformation parameters often leads to linear systems. Matrix coefficients represent constraints, while the solution gives the sought coordinates or parameters.

### Machine learning and regression

Some least-squares optimization formulas lead to normal equations. Solving the system requires attention to rank, conditioning, and numerical stability; for ill-conditioned design matrices, QR or SVD is usually preferred over forming an explicit inverse.

### Coding and signal processing

Linear transformations, signal recovery, or decoding certain codes can be modeled using linear systems over the real numbers or finite fields. Gaussian elimination also applies over finite fields, provided division is only performed by nonzero elements.

## 21. Common mistakes

| Mistake | Why is it wrong or insufficient? | How to fix |
|---|---|---|
| Transforming only the coefficient matrix, skipping the right-hand side | The new system of equations is no longer equivalent | Perform operations on entire rows of the augmented matrix |
| Multiplying a row by 0 | Can lose an equation | Only multiply by a nonzero constant |
| Adding a multiple of a row with the wrong sign | The element to eliminate may increase instead of becoming 0 | Compute the multiplier and check every column |
| Assuming pivots must always lie on the main diagonal | Rectangular matrices or matrices with free columns do not have pivots at every diagonal position | Find pivots in order of current column and row |
| Stopping at REF and reading the solution as if it were RREF | Pivot variables may still depend on variables in rows above or free variables | Use back substitution or continue with Gauss–Jordan |
| Confusing the right-hand side column with a variable | Gives wrong count of free variables and coefficient matrix rank | Only count the n coefficient columns when counting variables |
| Concluding no solution just because there are free variables | Free variables usually create infinitely many solutions if the system is consistent | Check for contradictory rows first |
| Assuming a homogeneous system can have no solution | x=0 is always a solution | Distinguish between the trivial solution and nontrivial solutions |
| Using determinants for rectangular matrices | Determinants are only defined for square matrices | Use rank and pivots |
| Ignoring floating-point errors | Small pivots can amplify errors | Use pivoting, tolerance, and numerically stable methods |
| Computing the inverse to solve every system | Costly and usually less stable than direct solving | Solve Ax=b using factorization or elimination |

## 22. Workflow for solving a system by Gaussian elimination

When given a system of linear equations, follow these steps:

1. **Identify the number of unknowns and equations:** form the coefficient matrix A and right-hand side vector b.
2. **Form the augmented matrix:** write [A|b] and keep the order of variable columns consistent.
3. **Select a pivot:** find a nonzero element in the column under consideration; swap rows if needed.
4. **Eliminate below:** use adding a multiple of a row to set elements below the pivot to 0.
5. **Repeat:** move to the next row and the column to the right.
6. **Check for contradictions:** look for a row with all coefficients equal to 0 but nonzero right-hand side.
7. **Back substitute:** if the system has a solution and the matrix is in REF, solve from the last row upward.
8. **Parameterize:** assign parameters to free variables and express pivot variables in terms of them.
9. **Classify:** use rank or the number of pivots to conclude whether there is a unique solution or infinitely many solutions.
10. **Verify:** substitute the solution into the original system or compute the residual Ax−b.

Before concluding, ask yourself:

- Were the operations applied to the entire augmented rows?
- Did every row scaling have a nonzero multiplier?
- Are the pivots truly nonzero and have the target elements been reduced to 0?
- Are there any contradictory rows?
- Does the number of free variables equal the number of variables minus the rank of the coefficient matrix?
- Does the solution found satisfy the original system?
- If computed with real numbers, is the result sensitive to errors or small pivots?

## 23. Key takeaways

- The three elementary operations are swapping rows, scaling a row by a nonzero number, and adding a multiple of one row to another.
- Applying operations to entire rows of the augmented matrix preserves the solution set.
- REF has pivots shifting to the right as you go down and elements below pivots equal to 0.
- RREF has pivots equal to 1 and each pivot is the only nonzero element in its pivot column.
- Gaussian elimination reduces the matrix to REF and uses back substitution; Gauss–Jordan continues to RREF.
- The number of pivots equals the matrix rank; non-pivot columns of the coefficient matrix correspond to free variables.
- The system Ax=b has a solution when rank(A)=rank([A|b]); a unique solution when rank equals the number of variables; if rank is less than the number of variables, there are infinitely many solutions.
- A homogeneous system always has the 0 solution; it has nontrivial solutions when rank is less than the number of variables.
- Gaussian elimination can be used to find rank, a basis of the solution space, and the inverse matrix.
- In floating-point computation, pivot selection and condition number affect stability.
