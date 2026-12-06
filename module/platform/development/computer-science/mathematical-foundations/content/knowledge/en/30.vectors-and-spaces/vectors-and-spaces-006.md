# Linear independence and linear dependence

A group of vectors may contain multiple distinct directions of information, or some vectors may be generated from the remaining ones. **Linear independence** describes the case where no vector in the group can be expressed as a linear combination of the other vectors. **Linear dependence** occurs when there exists a nontrivial linear combination equal to the zero vector.

These two concepts are foundational for determining bases, dimension, matrix rank, and the uniqueness of coordinates. In computation, they tell us whether the columns of a matrix contain redundant linear information, whether a system of equations has a unique solution, and whether a feature set can be reduced while preserving the same span.

In the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, linear independence and dependence connect linear algebra to data representation, solving systems of equations, rank analysis, and algorithm modeling. This lesson establishes the definition over a number field, presents checks via Gaussian elimination and determinants, proves key properties, and relates them to span, bases, and applications.

## 1. Context: vectors and vector spaces

A **vector space** \(V\) over a field \(\mathbb F\) is a set equipped with vector addition and scalar multiplication, satisfying the familiar algebraic axioms. The field \(\mathbb F\) is usually:

- \(\mathbb R\): the field of real numbers.
- \(\mathbb C\): the field of complex numbers.
- \(\mathbb Q\): the field of rational numbers.

Examples of vector spaces:

- \(\mathbb R^n\), consisting of vectors with \(n\) real coordinates.
- \(\mathbb C^n\), consisting of vectors with \(n\) complex coordinates.
- The space of polynomials of degree at most \(d\), denoted \(P_d\).
- The space of continuous functions on an interval, with pointwise addition and scalar multiplication.

The zero vector of \(V\), denoted \(\mathbf 0\), is the additive identity:

\[
\mathbf v+\mathbf 0=\mathbf v
\]

Every vector \(\mathbf v\) has an additive inverse \(-\mathbf v\), such that:

\[
\mathbf v+(-\mathbf v)=\mathbf 0
\]

In this lesson, the vectors considered belong to the same vector space over the same field. One cannot test a linear combination if vectors lie in different spaces without specifying an embedding or transformation bringing them into the same space.

## 2. Linear combinations

Given vectors:

\[
\mathbf v_1,\mathbf v_2,\ldots,\mathbf v_k\in V
\]

and scalars:

\[
c_1,c_2,\ldots,c_k\in\mathbb F
\]

The expression:

\[
\boxed{
c_1\mathbf v_1+c_2\mathbf v_2+\cdots+c_k\mathbf v_k
}
\]

is called a **linear combination** of the given vectors.

The coefficients \(c_i\) may equal 0. For instance:

\[
2(1,0)-3(0,1)=(2,-3)
\]

is a linear combination of \((1,0)\) and \((0,1)\).

The set of all linear combinations of \(\mathbf v_1,\ldots,\mathbf v_k\) is called the subspace spanned by them, denoted:

\[
\operatorname{span}\{\mathbf v_1,\ldots,\mathbf v_k\}
\]

or \(\operatorname{span}(S)\) if \(S\) is a set of vectors.

Example:

\[
\operatorname{span}\{(1,0),(0,1)\}=\mathbb R^2
\]

because every vector \((a,b)\) can be written as:

\[
(a,b)=a(1,0)+b(0,1)
\]

Conversely:

\[
\operatorname{span}\{(1,2)\}
\]

is only the line through the origin in the direction \((1,2)\), not all of \(\mathbb R^2\).

## 3. Definition of linear independence

A finite family of vectors:

\[
\mathbf v_1,\ldots,\mathbf v_k
\]

is called **linearly independent** if the equation:

\[
c_1\mathbf v_1+\cdots+c_k\mathbf v_k=\mathbf 0
\]

has only the solution:

\[
\boxed{c_1=c_2=\cdots=c_k=0}
\]

This solution is called the trivial solution.

If there exists at least one tuple of coefficients not all equal to 0 such that:

\[
c_1\mathbf v_1+\cdots+c_k\mathbf v_k=\mathbf 0
\]

then the family of vectors is called **linearly dependent**.

In short:

- Linearly independent: the only linear combination equal to the zero vector has all coefficients equal to 0.
- Linearly dependent: there is a linear combination equal to the zero vector with at least one nonzero coefficient.

This is the core definition. Geometric methods, Gaussian elimination, and determinants are all ways of testing this coefficient condition.

### 3.1. Why must the trivial solution be excluded?

For any family of vectors, we always have:

\[
0\mathbf v_1+\cdots+0\mathbf v_k=\mathbf 0
\]

If we only required the existence of a combination equal to the zero vector, every family of vectors would be called dependent. Therefore, the definition must require at least one nonzero coefficient to distinguish the two cases.

### 3.2. Equivalent form: one vector formed from the others

The family \(\mathbf v_1,\ldots,\mathbf v_k\) is linearly dependent if and only if at least one vector can be expressed as a linear combination of the remaining vectors.

Indeed, if:

\[
c_1\mathbf v_1+\cdots+c_k\mathbf v_k=\mathbf 0
\]

with some coefficient \(c_j\ne0\), we move the other terms to the right-hand side and divide by \(c_j\):

\[
\boxed{
\mathbf v_j
=
-\sum_{i\ne j}\frac{c_i}{c_j}\mathbf v_i
}
\]

Conversely, if one vector is a linear combination of the remaining vectors, moving everything to one side produces a nontrivial linear relation.

Hence, linear dependence can be understood as having at least one vector in the group that adds no new direction.

## 4. Examples in two and three dimensions

### 4.1. Two independent vectors in \(\mathbb R^2\)

Consider:

\[
\mathbf v_1=(1,0),\qquad
\mathbf v_2=(0,1)
\]

Suppose:

\[
c_1(1,0)+c_2(0,1)=(0,0)
\]

Comparing coordinates:

\[
(c_1,c_2)=(0,0)
\]

It follows that:

\[
c_1=c_2=0
\]

Thus the two vectors are linearly independent.

### 4.2. Two dependent vectors in \(\mathbb R^2\)

Consider:

\[
\mathbf u_1=(1,2),\qquad
\mathbf u_2=(2,4)
\]

We see that:

\[
\mathbf u_2=2\mathbf u_1
\]

or:

\[
2\mathbf u_1-\mathbf u_2=\mathbf 0
\]

The coefficients \(2,-1\) are not all 0, so the two vectors are linearly dependent.

Geometrically, the two vectors lie on the same line through the origin.

### 4.3. Three independent vectors in \(\mathbb R^3\)

Consider the three unit vectors:

\[
\mathbf e_1=(1,0,0),\quad
\mathbf e_2=(0,1,0),\quad
\mathbf e_3=(0,0,1)
\]

If:

\[
c_1\mathbf e_1+c_2\mathbf e_2+c_3\mathbf e_3=\mathbf 0
\]

then:

\[
(c_1,c_2,c_3)=(0,0,0)
\]

Therefore the three vectors are linearly independent. They simultaneously span all of \(\mathbb R^3\), so they form a basis.

### 4.4. Three dependent vectors in \(\mathbb R^3\)

Consider:

\[
\mathbf v_1=(1,0,1),\quad
\mathbf v_2=(0,1,1),\quad
\mathbf v_3=(1,1,2)
\]

We have:

\[
\mathbf v_3=\mathbf v_1+\mathbf v_2
\]

or:

\[
\mathbf v_1+\mathbf v_2-\mathbf v_3=\mathbf 0
\]

This is a nontrivial relation, so the three vectors are linearly dependent.

### 4.5. Three vectors in \(\mathbb R^2\)

Any three vectors in \(\mathbb R^2\) are linearly dependent. For instance:

\[
(1,0),\quad(0,1),\quad(1,1)
\]

satisfy the relation:

\[
(1,0)+(0,1)-(1,1)=(0,0)
\]

This does not depend on the specific values of the vectors: the space \(\mathbb R^2\) has dimension only 2, so it cannot contain three linearly independent vectors.

## 5. Geometric perspective

In \(\mathbb R^2\):

- A single vector different from \(\mathbf 0\) is independent by itself.
- Two vectors are independent when they are not collinear.
- Two vectors are dependent when one is a scalar multiple of the other.
- Any group of at least three vectors is dependent.

In \(\mathbb R^3\):

- A single vector different from \(\mathbf 0\) is independent.
- Two vectors are independent if they are not collinear.
- Three vectors are independent if they do not all lie in a plane passing through the origin.
- If three vectors lie in the same plane through the origin, they are dependent.
- Any group of at least four vectors is dependent.

One must distinguish “pairwise non-collinear” from “collectively independent”. Three vectors:

\[
(1,0),\quad(0,1),\quad(1,1)
\]

are pairwise non-collinear, yet all three together are dependent. Therefore checking pairs is not enough to conclude independence for a group of three or more vectors.

## 6. Key properties

### 6.1. A family containing the zero vector is always dependent

If a family contains \(\mathbf 0\), we choose the coefficient of the zero vector to be 1 and all remaining coefficients to be 0. Then:

\[
1\mathbf 0+0\mathbf v_2+\cdots+0\mathbf v_k=\mathbf 0
\]

This is a nontrivial relation. Hence the family is linearly dependent.

### 6.2. A single nonzero vector forms an independent family

For a single vector \(\mathbf v\ne\mathbf 0\), if:

\[
c\mathbf v=\mathbf 0
\]

then \(c=0\). Hence a set consisting of a single nonzero vector is independent.

Conversely, a set consisting only of the zero vector is dependent.

### 6.3. Two vectors are dependent if and only if they are collinear

For two vectors \(\mathbf u,\mathbf v\), they are dependent when there exist \(a,b\), not both 0, such that:

\[
a\mathbf u+b\mathbf v=\mathbf 0
\]

If \(a\ne0\), we have \(\mathbf u=-(b/a)\mathbf v\). If \(a=0\), then \(b\ne0\) and \(\mathbf v=\mathbf 0\). Thus two vectors are dependent when one vector is a multiple of the other, including the case where one of the two is the zero vector.

### 6.4. Every subset of an independent family is independent

Suppose \(\{\mathbf v_1,\ldots,\mathbf v_k\}\) is independent. Take any subset. If that subset were dependent, we would have a nontrivial linear relation on the vectors in the subset. Assigning coefficient 0 to the omitted vectors yields a nontrivial relation of the entire family, contradicting independence.

Therefore every subset of an independent family is independent.

### 6.5. Every family containing a dependent family is dependent

If a subset already has a nontrivial linear relation equal to the zero vector, adding more vectors cannot eliminate that relation. Simply set the coefficients of the new vectors to 0.

Therefore every family containing a dependent family is dependent.

### 6.6. Adding a new vector to an independent family

Suppose \(\mathbf v_1,\ldots,\mathbf v_k\) are independent. The extended family:

\[
\mathbf v_1,\ldots,\mathbf v_k,\mathbf w
\]

is independent if and only if:

\[
\boxed{
\mathbf w\notin
\operatorname{span}\{\mathbf v_1,\ldots,\mathbf v_k\}
}
\]

If \(\mathbf w\) belongs to the old span, it is a linear combination of the previous vectors, so the whole family is dependent. If \(\mathbf w\) does not belong to the old span, a linear relation equal to 0 with a nonzero coefficient on \(\mathbf w\) would express \(\mathbf w\) as a linear combination of the old vectors, contradicting the assumption. Hence the coefficient of \(\mathbf w\) must be 0; the previous independence forces all remaining coefficients to be 0 as well.

### 6.7. Upper bound on the number of independent vectors

If \(V\) has finite dimension \(n\), every family consisting of more than \(n\) vectors is linearly dependent.

In particular:

\[
\boxed{
k>n
\implies
\mathbf v_1,\ldots,\mathbf v_k
\text{ are dependent}
}
\]

The converse is not true: a family with at most \(n\) vectors can still be dependent. For example, two vectors in \(\mathbb R^3\) can be collinear.

## 7. Testing via a homogeneous system of equations

For vectors in \(\mathbb R^m\), place them as the columns of a matrix:

\[
A=
\begin{bmatrix}
|&|&&|\\
\mathbf v_1&\mathbf v_2&\cdots&\mathbf v_k\\
|&|&&|
\end{bmatrix}
\]

A linear combination equal to the zero vector:

\[
c_1\mathbf v_1+\cdots+c_k\mathbf v_k=\mathbf 0
\]

is equivalent to the matrix equation:

\[
\boxed{A\mathbf c=\mathbf 0}
\]

where:

\[
\mathbf c=
\begin{bmatrix}
c_1\\c_2\\\vdots\\c_k
\end{bmatrix}
\]

Therefore:

\[
\boxed{
\begin{aligned}
&\mathbf v_1,\ldots,\mathbf v_k
\text{ are independent}\\
&\iff A\mathbf c=\mathbf 0
\text{ has only the solution }\mathbf c=\mathbf 0
\end{aligned}
}
\]

If the homogeneous system has a nonzero solution, the columns are linearly dependent.

This is the general test for vectors in coordinate space. We do not need geometric intuition when the dimension is large; we just solve the homogeneous system of equations.

## 8. Gaussian elimination and matrix rank

### 8.1. Rank criterion

The rank of a matrix \(A\), denoted \(\operatorname{rank}(A)\), is the maximum number of linearly independent columns, and also equals the number of pivots in its row echelon form.

For a matrix with \(k\) columns:

\[
\boxed{
\mathbf v_1,\ldots,\mathbf v_k
\text{ are independent}
\iff
\operatorname{rank}(A)=k
}
\]

If:

\[
\operatorname{rank}(A)<k
\]

then at least one column is a linear combination of the remaining columns.

By the rank–nullity theorem:

\[
\operatorname{rank}(A)+\operatorname{nullity}(A)=k
\]

where nullity is the dimension of the solution space of \(A\mathbf c=\mathbf 0\). Thus the system has only the trivial solution if and only if the rank equals the number of columns.

### 8.2. Steps of Gaussian elimination

To test whether vectors are independent:

1. Arrange the vectors as columns of a matrix \(A\).
2. Use elementary row operations to reduce \(A\) to echelon form.
3. Count the number of pivot columns.
4. If every column has a pivot, the vectors are independent.
5. If there is a non-pivot column, the vectors are dependent.

Elementary row operations correspond to left-multiplying the matrix by an invertible matrix. Therefore they preserve the solution set of \(A\mathbf c=\mathbf 0\), and hence preserve the linear independence of the columns.

### 8.3. Dependence example via Gaussian elimination

Consider:

\[
\mathbf v_1=
\begin{bmatrix}1\\2\\1\end{bmatrix},\quad
\mathbf v_2=
\begin{bmatrix}0\\1\\1\end{bmatrix},\quad
\mathbf v_3=
\begin{bmatrix}1\\3\\2\end{bmatrix}
\]

Form the matrix:

\[
A=
\begin{bmatrix}
1&0&1\\
2&1&3\\
1&1&2
\end{bmatrix}
\]

Gaussian elimination:

\[
\begin{bmatrix}
1&0&1\\
2&1&3\\
1&1&2
\end{bmatrix}
\longrightarrow
\begin{bmatrix}
1&0&1\\
0&1&1\\
0&1&1
\end{bmatrix}
\longrightarrow
\begin{bmatrix}
1&0&1\\
0&1&1\\
0&0&0
\end{bmatrix}
\]

There are two pivots, so:

\[
\operatorname{rank}(A)=2<3
\]

The three vectors are linearly dependent. Indeed:

\[
\mathbf v_3=\mathbf v_1+\mathbf v_2
\]

### 8.4. Independence example via Gaussian elimination

Consider:

\[
A=
\begin{bmatrix}
1&0&0\\
0&1&0\\
0&0&1
\end{bmatrix}
\]

The matrix has three pivots, equal to the number of columns. The three columns are linearly independent and form the standard basis of \(\mathbb R^3\).

## 9. Determinant criterion in square spaces

If there are exactly \(n\) vectors in \(\mathbb R^n\), we form the square matrix \(A\) with those vectors as columns. Then:

\[
\boxed{
\mathbf v_1,\ldots,\mathbf v_n
\text{ are independent}
\iff
\det(A)\ne0
}
\]

If:

\[
\det(A)=0
\]

then the columns are linearly dependent.

For example, consider:

\[
\mathbf v_1=
\begin{bmatrix}1\\0\\1\end{bmatrix},\quad
\mathbf v_2=
\begin{bmatrix}0\\1\\1\end{bmatrix},\quad
\mathbf v_3=
\begin{bmatrix}1\\1\\0\end{bmatrix}
\]

The matrix with these columns:

\[
A=
\begin{bmatrix}
1&0&1\\
0&1&1\\
1&1&0
\end{bmatrix}
\]

Determinant:

\[
\det(A)=-2\ne0
\]

Therefore the three vectors are linearly independent.

### 9.1. Geometric meaning of the determinant

In \(\mathbb R^2\), the absolute value of the determinant of two column vectors equals the area of the parallelogram they form. If the determinant is 0, the area is 0, and the two vectors are collinear.

In \(\mathbb R^3\), the absolute value of the determinant of three column vectors equals the volume of the parallelepiped. If the determinant is 0, the volume is 0, and the three vectors lie in the same plane through the origin.

In higher dimensions, the determinant continues to represent the signed volume scaling factor. A nonzero determinant indicates that the vectors form a complete coordinate system of the space.

### 9.2. When not to use the determinant?

The determinant applies directly only to square matrices. If there are \(k\) vectors in \(\mathbb R^m\) with \(k\ne m\), we should use matrix rank or solve the system \(A\mathbf c=\mathbf 0\).

In particular, if \(k>m\), the vectors are definitely dependent because the number of vectors exceeds the dimension. If \(k<m\), rank still needs to be checked; one cannot conclude independence merely from having fewer vectors than the dimension.

## 10. Linear independence, span, and basis

A set of vectors can be independent without spanning the whole space; it can also span the whole space while being dependent.

### 10.1. Independence alone is not enough to span the whole space

In \(\mathbb R^3\), the two vectors:

\[
(1,0,0),\quad(0,1,0)
\]

are linearly independent yet span only the plane \(z=0\), not all of \(\mathbb R^3\).

### 10.2. Spanning the whole space alone is not enough for independence

In \(\mathbb R^2\), the three vectors:

\[
(1,0),\quad(0,1),\quad(1,1)
\]

span all of \(\mathbb R^2\), since the first two vectors already suffice. However, all three are dependent because the third vector is the sum of the first two.

### 10.3. Basis

A set of vectors \(B\) is a **basis** of a vector space \(V\) if:

1. \(B\) is linearly independent.
2. \(B\) spans all of \(V\).

Thus, a basis is a system of vectors that is both non-redundant and sufficient to represent every vector in the space.

In a space of finite dimension \(n\), every basis has exactly \(n\) vectors. The number \(n\) is called the dimension of the space:

\[
\dim(V)=n
\]

### 10.4. Uniqueness of coordinates in a basis

If \(B=\{\mathbf b_1,\ldots,\mathbf b_n\}\) is a basis, each vector \(\mathbf v\in V\) has a unique representation:

\[
\mathbf v=c_1\mathbf b_1+\cdots+c_n\mathbf b_n
\]

Existence comes from the spanning condition. Uniqueness comes from independence: if there were two representations, subtracting the two expressions would produce a linear relation equal to 0. Because the basis vectors are independent, every difference coefficient must equal 0.

This is why linear independence is essential for coordinate representation, data decoding, and constructing basis systems in computation.

## 11. Results deduced from dimension

In a finite-dimensional vector space of dimension \(n\):

- Every family of more than \(n\) vectors is dependent.
- Every independent family has at most \(n\) vectors.
- Every family spanning the whole space has at least \(n\) vectors.
- A family of exactly \(n\) independent vectors is automatically a basis.
- A family of exactly \(n\) vectors spanning the whole space is automatically independent.

The last two results are very useful when checking a set of \(n\) vectors in an \(n\)-dimensional space. One only needs to prove independence or prove spanning, and the other condition follows automatically.

For example, in \(\mathbb R^3\), if there are three independent vectors, they form a basis. If three vectors span all of \(\mathbb R^3\), they must also be independent.

## 12. Infinite-dimensional vector spaces

The definition of linear independence still applies to families of vectors in infinite-dimensional spaces. An arbitrary family is called independent if every finite linear relation equal to the zero vector has all coefficients equal to 0.

In other words, for a possibly infinite family, each linear relation may use only finitely many vectors:

\[
\sum_{i\in I_0}c_i\mathbf v_i=\mathbf 0
\]

where \(I_0\) is a finite index set.

For example, in the polynomial space \(P(\mathbb R)\), the family:

\[
1,x,x^2,x^3,\ldots
\]

is linearly independent. Indeed, if:

\[
c_0+c_1x+\cdots+c_dx^d=0
\]

is the zero polynomial, all of its coefficients must equal 0:

\[
c_0=c_1=\cdots=c_d=0
\]

This shows that the polynomial space is infinite-dimensional: there does not exist a finite number of vectors that can span every polynomial.

## 13. Applications in computer science

### 13.1. Data rank analysis

Suppose each column of a data matrix represents a feature. If a column is a linear combination of the other columns, that feature adds no new linear dimension.

Example:

\[
x_3=x_1+x_2
\]

then the three feature columns are linearly dependent. The data matrix does not have rank 3; a linear model may face non-uniquely determined parameters if based solely on those features.

Rank analysis helps detect redundant features, perfect multicollinearity, and opportunities to reduce the representation.

### 13.2. Solving systems of linear equations

The system:

\[
A\mathbf x=\mathbf b
\]

has a unique solution if and only if the columns of \(A\) are linearly independent and the system is consistent. For a matrix with \(n\) columns, the independence condition is:

\[
\operatorname{rank}(A)=n
\]

If the columns are dependent, there exists a nonzero vector in the solution space of the homogeneous system \(A\mathbf x=\mathbf 0\). When the system has a particular solution, adding a nonzero homogeneous solution produces another solution, so the solution is not unique.

### 13.3. Data representation and dimensionality reduction

An independent set of vectors creates distinct linear directions. If the vectors are dependent, some directions can be removed without changing the span.

Methods such as rank analysis, QR decomposition, and singular value decomposition (SVD) use linear independence structure to find the effective dimension, build orthonormal bases, or approximate data by a lower-dimensional subspace.

### 13.4. Graph and combinatorial analysis

In certain graph models, vectors representing edges, cycles, or constraints can be arranged into a matrix. Rank and linear dependence relations help determine the number of independent constraints, the dimension of the cycle space, and the structure of systems of equations on graphs.

## 14. Notes for computation on computers

In exact mathematics, coefficients are considered over \(\mathbb R\), \(\mathbb Q\), or \(\mathbb C\), and Gaussian elimination uses exact arithmetic. On a computer, data is usually stored using floating-point numbers, so rounding errors can cause a nearly singular matrix to be misjudged as full-rank or rank-deficient.

Some considerations:

- For small integer or rational data, exact arithmetic can be used if computational cost permits.
- For floating-point data, a tolerance threshold must be chosen based on data scale and application goals.
- QR with pivoting and SVD are usually more stable when evaluating numerical rank.
- A very small singular value does not necessarily equal 0 algebraically; it may indicate near linear dependence.
- One must distinguish **exact dependence** from **approximate dependence**.

For example, the two vectors:

\[
(1,1),\qquad(1,1+10^{-12})
\]

are exactly independent in \(\mathbb R^2\), yet nearly parallel. A numerical algorithm may treat the matrix formed by them as nearly singular depending on the tolerance.

Therefore, numerical rank results must be interpreted together with data precision and the chosen tolerance criterion.

## 15. Procedure for testing linear independence

When given a group of vectors, follow this sequence:

1. **Identify the space:** all vectors must belong to the same vector space over the same field.
2. **Count the number of vectors and the dimension:** if the number of vectors exceeds the finite dimension, immediately conclude they are dependent.
3. **Check for the zero vector or duplicate/multiple vectors:** if there is a zero vector or one vector is a multiple of another, the group is dependent.
4. **Write the general relation:** set \(c_1\mathbf v_1+\cdots+c_k\mathbf v_k=\mathbf 0\).
5. **Form the matrix:** place the vectors as columns to obtain the system \(A\mathbf c=\mathbf 0\).
6. **Gaussian elimination:** find the rank or solve the homogeneous system.
7. **Conclude:** if only the trivial solution exists, they are independent; if a nonzero solution exists, they are dependent.
8. **Use the determinant when appropriate:** use it directly only if the matrix is square.
9. **Interpret the relation:** if dependent, point out one vector as a linear combination of the others.
10. **Numerical check:** for floating-point data, state the tolerance threshold and the possibility of near dependence.

### 15.1. Method selection table

| Situation | Appropriate method |
|---|---|
| One or two vectors in a small space | Check the definition directly or geometrically |
| Multiple vectors in \(\mathbb R^m\) | Form a matrix and perform Gaussian elimination |
| Exactly \(n\) vectors in \(\mathbb R^n\) | Can use the determinant |
| Number of vectors exceeds dimension | Conclude dependent immediately |
| Want to find a specific dependence relation | Solve \(A\mathbf c=\mathbf 0\) |
| Floating-point numerical data | QR pivoting or SVD with an appropriate tolerance |

## 16. Common mistakes

1. **Forgetting the nontrivial solution condition:** the combination equation equal to 0 always has the all-zero solution; one must find a nonzero solution to conclude dependence.
2. **Confusing the number of vectors with the dimension:** having at most \(n\) vectors in an \(n\)-dimensional space does not guarantee independence.
3. **Checking only pairwise:** three vectors can be pairwise non-collinear while the whole group is still dependent.
4. **Assuming every vector must be nonzero:** if one vector is 0, the entire family is immediately dependent.
5. **Using the determinant for non-square matrices:** rank or the homogeneous system must be used in the general case.
6. **Miscounting pivots:** pivots must be counted in the row echelon matrix, not merely nonzero rows before reducing to echelon form.
7. **Confusing independence with spanning:** independence means non-redundant; spanning means sufficient to cover the space.
8. **Confusing dependence with equal vectors:** two vectors can be distinct yet dependent if one is a multiple of the other.
9. **Ignoring the scalar field:** linear independence is considered over a specific field; changing the field can change the result in certain spaces.
10. **Treating near dependence as exact dependence:** a matrix with a very small but nonzero determinant is still invertible in exact arithmetic.
11. **Concluding a system has a solution solely from independence:** independent columns ensure the system \(A\mathbf x=\mathbf b\) has at most one solution; consistency is still needed for a solution to exist.
12. **Not stating the dependence relation:** when concluding dependence, pointing out the nontrivial coefficients makes the result directly verifiable.

## 17. Self-check exercises

**Exercise 1.** State the definition of linear independence for \(\mathbf v_1,\ldots,\mathbf v_k\).

**Answer:** If:

\[
c_1\mathbf v_1+\cdots+c_k\mathbf v_k=\mathbf 0
\]

has only the solution \(c_1=\cdots=c_k=0\), then the family of vectors is linearly independent.

**Exercise 2.** Can a family containing the zero vector be independent?

**Answer:** No. Choosing the coefficient of the zero vector as 1 and the remaining coefficients as 0 produces a nontrivial relation.

**Exercise 3.** Can three vectors in \(\mathbb R^2\) be linearly independent?

**Answer:** No. The number of vectors exceeds the dimension, so they are always dependent.

**Exercise 4.** Check whether the two vectors \((1,2)\) and \((3,6)\) are independent.

**Answer:** No, because:

\[
(3,6)=3(1,2)
\]

so they are dependent.

**Exercise 5.** Given three vectors:

\[
\mathbf v_1=(1,0,1),\quad
\mathbf v_2=(0,1,1),\quad
\mathbf v_3=(1,1,2)
\]

Find a dependence relation.

**Answer:**

\[
\mathbf v_1+\mathbf v_2-\mathbf v_3=\mathbf 0
\]

**Exercise 6.** A matrix \(A\) has 4 columns and \(\operatorname{rank}(A)=4\). Are the columns independent?

**Answer:** Yes. The rank equals the number of columns, so the system \(A\mathbf c=\mathbf 0\) has only the trivial solution.

**Exercise 7.** When can the determinant be used to test independence of vectors in \(\mathbb R^n\)?

**Answer:** When there are exactly \(n\) vectors, forming an \(n\times n\) square matrix. They are independent if and only if the determinant is nonzero.

**Exercise 8.** Must an independent family of vectors span the entire space?

**Answer:** No. For example, the two vectors \((1,0,0)\), \((0,1,0)\) are independent in \(\mathbb R^3\), yet span only the plane \(z=0\).

**Exercise 9.** Why do dependent columns prevent the system \(A\mathbf x=\mathbf b\) from having a unique solution if it is consistent?

**Answer:** Because there exists \(\mathbf z\ne\mathbf 0\) such that \(A\mathbf z=\mathbf 0\). If \(\mathbf x_0\) is a solution, then \(\mathbf x_0+\mathbf z\) is also a solution and differs from \(\mathbf x_0\).

## Conclusion

A family of vectors is linearly independent when the relation:

\[
c_1\mathbf v_1+\cdots+c_k\mathbf v_k=\mathbf 0
\]

has only the solution where all coefficients equal 0. If there is a nontrivial solution, the family of vectors is dependent and at least one vector can be expressed in terms of the remaining vectors.

In finite-dimensional spaces, independence is tested using the homogeneous system \(A\mathbf c=\mathbf 0\), matrix rank, or the determinant in the square case. Independence combined with the spanning condition forms a basis; a basis guarantees that every vector has unique coordinates.

When applying these concepts, one must correctly identify the space and scalar field, distinguish independence from spanning, test the entire group rather than only pairs, and be cautious with numerical errors in computer calculations. These principles are foundational for solving linear systems, data analysis, dimensionality reduction, and reasoning about the structure of vector spaces.
