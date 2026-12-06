# Pascal's triangle and combinatorial identities

Pascal's triangle is an arrangement of binomial coefficients into a triangular table. Each row represents the coefficients in the binomial theorem expansion, while each interior entry equals the sum of the two entries directly above it. This simple rule generates many important combinatorial identities, used to count subsets, partition groups, choose objects from disjoint sets, and prove summation formulas.

In combinatorics, an identity can be proved by algebraic manipulation or by counting the same set of objects in two ways. The second proof method often clarifies why the two expressions are equal and helps detect modeling errors.

This lesson belongs to the **Advanced Combinatorics** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners develop skills in reasoning about correctness, analyzing algorithm growth, and modeling problems with mathematical notation and structures.

After this lesson, learners can:

- Define binomial coefficients and read rows and columns accurately in Pascal's triangle.
- Construct Pascal's triangle from boundary conditions and the rule of adding the two entries above.
- Prove Pascal's recurrence formula by an argument of including or excluding a fixed element.
- Apply symmetry and summation identities of binomial coefficients.
- Prove the hockey-stick identity, weighted sum, and sum of squares.
- Explain Vandermonde's identity by splitting a set into two parts.
- Relate Pascal's triangle to the binomial theorem expansion.
- Implement generation of Pascal's triangle and analyze computational cost.

## 1. Binomial coefficients

For integers \(n\geq0\) and \(0\leq k\leq n\), the **binomial coefficient** \(\binom nk\) is the number of ways to choose \(k\) elements from a set of \(n\) elements, when the order of selection does not matter.

Formula:

\[
\boxed{\binom nk=\frac{n!}{k!(n-k)!}}
\]

where:

\[
n!=1\cdot2\cdot3\cdots n,\qquad 0!=1.
\]

For example, the number of ways to choose 2 people from 5 people is:

\[
\binom52=\frac{5!}{2!3!}=10.
\]

Each group of 2 people is counted exactly once, without distinguishing the order of the two chosen people.

### 1.1. Boundary cases

There is exactly one way to choose zero elements from an \(n\)-element set:

\[
\boxed{\binom n0=1.}
\]

There is also exactly one way to choose all \(n\) elements:

\[
\boxed{\binom nn=1.}
\]

If \(k>n\) or \(k<0\), it is impossible to choose \(k\) elements in the usual combinatorial sense. We adopt the convention:

\[
\binom nk=0\qquad\text{when }k<0\text{ or }k>n.
\]

This convention allows summation and recurrence formulas to be written more concisely without splitting too many boundary cases.

### 1.2. Meaning of row and column indices

In Pascal's triangle:

- Row \(n\) contains the coefficients \(\binom n0,\binom n1,\ldots,\binom nn\).
- Column \(k\) contains the coefficients \(\binom nk\) when \(n\geq k\).
- Row \(n\) has exactly \(n+1\) entries.

For example, row 4 is:

\[
\binom40,\binom41,\binom42,\binom43,\binom44
=1,4,6,4,1.
\]

One must distinguish row index \(n\) from column index \(k\). The entry in row 4, column 2 is \(\binom42=6\), meaning there are 6 ways to choose 2 elements from 4 elements.

## 2. Constructing Pascal's triangle

Pascal's triangle starts at row 0. Both ends of every row equal 1. Each interior entry is the sum of the two adjacent entries in the row above.

~~~text
                         1                    n = 0
                       1   1                  n = 1
                     1   2   1                n = 2
                   1   3   3   1              n = 3
                 1   4   6   4   1            n = 4
               1   5  10  10   5   1          n = 5
             1   6  15  20  15   6   1        n = 6
~~~

For example, row 5 is built from row 4:

- The first and last entries remain 1.
- The first interior entry is \(1+4=5\).
- The next entry is \(4+6=10\).
- The middle entry is \(6+4=10\).
- The remaining entries are symmetric.

Therefore row 5 is:

\[
1,5,10,10,5,1.
\]

### 2.1. Pascal's recurrence rule

For \(n\geq1\) and \(1\leq k\leq n-1\):

\[
\boxed{
\binom nk=\binom{n-1}{k-1}+\binom{n-1}{k}.
}
\]

Together with the boundary conditions:

\[
\binom n0=\binom nn=1,
\]

this rule determines the entire Pascal's triangle.

### 2.2. Proof by splitting into two cases

Suppose there is a set \(U\) of \(n\) elements. We want to choose a subset \(S\) of \(k\) elements.

Pre-select a special element \(x\in U\). Every subset \(S\) belongs to exactly one of two disjoint cases:

1. **Containing \(x\):** \(x\) is already chosen, so we need to choose \(k-1\) more elements from the remaining \(n-1\) elements. There are:
   \[
   \binom{n-1}{k-1}
   \]
   ways.
2. **Not containing \(x\):** choose all \(k\) elements from the remaining \(n-1\) elements. There are:
   \[
   \binom{n-1}{k}
   \]
   ways.

The two cases are disjoint and cover all subsets of \(k\) elements. By the addition principle:

\[
\binom nk
=\binom{n-1}{k-1}+\binom{n-1}{k}.
\]

This is a combinatorial proof: the two sides count the same set of objects using two ways of classification.

### 2.3. Verification using the factorial formula

For \(1\leq k\leq n-1\), we have:

\[
\begin{aligned}
\binom{n-1}{k-1}+\binom{n-1}{k}
&=\frac{(n-1)!}{(k-1)!(n-k)!}
+\frac{(n-1)!}{k!(n-k-1)!}\\
&=\frac{k(n-1)!}{k!(n-k)!}
+\frac{(n-k)(n-1)!}{k!(n-k)!}\\
&=\frac{n(n-1)!}{k!(n-k)!}\\
&=\frac{n!}{k!(n-k)!}\\
&=\binom nk.
\end{aligned}
\]

The algebraic proof confirms the same formula. The combinatorial proof explains the counting meaning of adding the two entries above.

### 2.4. Why are both edges always 1?

In the first column, \(k=0\), there is only one way to choose the empty set. In the last column, \(k=n\), there is only one way to choose the entire set.

Therefore:

\[
\binom n0=\binom nn=1.
\]

Both edges of the triangle consist of 1s.

## 3. Symmetry of Pascal's triangle

An easily noticed property is that each row is symmetric about its middle:

\[
1,5,10,10,5,1.
\]

The corresponding identity is:

\[
\boxed{\binom nk=\binom n{n-k}.}
\]

### 3.1. Proof by formula

From the factorial formula:

\[
\begin{aligned}
\binom n{n-k}
&=\frac{n!}{(n-k)!(n-(n-k))!}\\
&=\frac{n!}{(n-k)!k!}\\
&=\binom nk.
\end{aligned}
\]

### 3.2. Proof by taking the complement

Let \(U\) be a set with \(n\) elements. Each subset \(S\subseteq U\) of \(k\) elements corresponds uniquely to its complement:

\[
U\setminus S,
\]

which has \(n-k\) elements.

Taking the complement is a bijection between the set of subsets of size \(k\) and the set of subsets of size \(n-k\). Since the two sets of objects have the same number of elements:

\[
\binom nk=\binom n{n-k}.
\]

This proof shows that symmetry arises from a one-to-one correspondence between selections.

### 3.3. Consequence for the middle entry position

If \(n\) is even, row \(n\) has a single middle entry at \(k=n/2\). If \(n\) is odd, the row has two equal middle entries.

For example:

- Row 4: \(1,4,6,4,1\), has one middle entry 6.
- Row 5: \(1,5,10,10,5,1\), has two middle entries both equal to 10.

Symmetry helps quickly verify results when building Pascal's triangle or computing binomial coefficients.

## 4. Sum of entries in a row

A fundamental identity is:

\[
\boxed{
\sum_{k=0}^{n}\binom nk=2^n.
}
\]

### 4.1. Proof by counting subsets

Let \(U\) be a set with \(n\) elements.

Each element has two independent choices: to be included in the subset or not to be included. Therefore the number of subsets of \(U\) is:

\[
2^n.
\]

On the other hand, we can classify subsets by size:

- There are \(\binom n0\) subsets of size 0.
- There are \(\binom n1\) subsets of size 1.
- ...
- There are \(\binom nn\) subsets of size \(n\).

These groups are disjoint and cover all subsets. By the addition principle:

\[
2^n=\binom n0+\binom n1+\cdots+\binom nn.
\]

Therefore:

\[
\sum_{k=0}^{n}\binom nk=2^n.
\]

### 4.2. Proof by binomial expansion

By the binomial theorem:

\[
(x+y)^n=\sum_{k=0}^{n}\binom nk x^{n-k}y^k.
\]

Substituting \(x=1,y=1\):

\[
2^n=(1+1)^n
=\sum_{k=0}^{n}\binom nk.
\]

Both proofs yield the same result: one based on counting subsets, the other based on algebraic expansion.

### 4.3. Example

The sum of row 5 of Pascal's triangle is:

\[
1+5+10+10+5+1=32=2^5.
\]

The sum of row 8 is:

\[
\sum_{k=0}^{8}\binom8k=2^8=256.
\]

This identity is a quick way to check whether a Pascal row has been computed correctly.

## 5. Alternating-sign sum

Another identity is:

\[
\boxed{
\sum_{k=0}^{n}(-1)^k\binom nk=0
\quad\text{when }n\geq1.
}
\]

For \(n=0\), the sum equals 1.

### 5.1. Proof by the binomial theorem

Substitute \(x=1,y=-1\) into the binomial expansion:

\[
(1-1)^n
=\sum_{k=0}^{n}\binom nk(-1)^k.
\]

For \(n\geq1\), the left-hand side equals 0. Therefore:

\[
\sum_{k=0}^{n}(-1)^k\binom nk=0.
\]

### 5.2. Number of subsets of even and odd size

Let \(E\) be the number of subsets of even size and \(O\) be the number of subsets of odd size of an \(n\)-element set.

We have:

\[
E+O=2^n
\]

because the total number of subsets is \(2^n\).

From the alternating-sign sum:

\[
E-O=0
\]

when \(n\geq1\), since each even-sized subset contributes \(+1\), while each odd-sized subset contributes \(-1\).

Solving the system:

\[
\boxed{E=O=2^{n-1}\quad(n\geq1).}
\]

For example, for a 4-element set, there are \(2^3=8\) even-sized subsets and 8 odd-sized subsets.

## 6. Weighted sum of a Pascal row

Another useful identity is:

\[
\boxed{
\sum_{k=0}^{n}k\binom nk=n2^{n-1}
\quad(n\geq1).
}
\]

The factor \(k\) weights the number of subsets of size \(k\).

### 6.1. Proof by counting pairs

Consider a set \(U\) with \(n\) elements. Count ordered pairs \((S,x)\) such that:

\[
S\subseteq U,\qquad x\in S.
\]

**Way 1: choose the subset first.**

If \(S\) has \(k\) elements, there are \(\binom nk\) ways to choose \(S\), and then \(k\) ways to choose \(x\in S\). The total number of pairs is:

\[
\sum_{k=0}^{n}k\binom nk.
\]

**Way 2: choose the marked element first.**

There are \(n\) ways to choose \(x\in U\). After choosing \(x\), each remaining element may or may not belong to \(S\), so there are \(2^{n-1}\) ways to choose \(S\) containing \(x\).

The total number of pairs is:

\[
n2^{n-1}.
\]

Both ways count the same set of pairs, hence:

\[
\sum_{k=0}^{n}k\binom nk=n2^{n-1}.
\]

### 6.2. Example

For \(n=4\):

\[
\begin{aligned}
&0\binom40+1\binom41+2\binom42
+3\binom43+4\binom44\\
&=0+4+12+12+4=32.
\end{aligned}
\]

The formula gives:

\[
4\cdot2^3=32.
\]

This identity also gives the sum of the sizes of all subsets of an \(n\)-element set.

## 7. Hockey-stick identity

In Pascal's triangle, the sum of entries along a slanted diagonal can equal an entry at the end of that diagonal. The shape of the numbers on the diagonal evokes the shaft and blade of a hockey stick, so the identity is named the **hockey-stick identity**.

For \(0\leq r\leq n\):

\[
\boxed{
\sum_{k=r}^{n}\binom kr
=\binom{n+1}{r+1}.
}
\]

### 7.1. Example

For \(r=2,n=5\):

\[
\begin{aligned}
\binom22+\binom32+\binom42+\binom52
&=1+3+6+10\\
&=20\\
&=\binom63.
\end{aligned}
\]

### 7.2. Proof by choosing the largest element

Consider the set:

\[
U=\{1,2,\ldots,n+1\}.
\]

We need to count the number of subsets of \(r+1\) elements. There are:

\[
\binom{n+1}{r+1}
\]

ways to choose.

Now classify the subsets by their largest element. If the largest element is \(k+1\), then the remaining \(r\) elements must be chosen from:

\[
\{1,2,\ldots,k\}.
\]

There are:

\[
\binom kr
\]

ways to choose the remaining elements.

The largest element can take values \(r+1,r+2,\ldots,n+1\), corresponding to \(k=r,r+1,\ldots,n\). These cases are disjoint and cover all subsets of size \(r+1\).

Therefore:

\[
\binom{n+1}{r+1}
=\sum_{k=r}^{n}\binom kr.
\]

### 7.3. Connection to Pascal's rule

From Pascal's formula:

\[
\binom{k+1}{r+1}
=\binom k{r+1}+\binom kr.
\]

It follows that:

\[
\binom kr
=\binom{k+1}{r+1}-\binom k{r+1}.
\]

Summing from \(k=r\) to \(n\), intermediate terms cancel in a telescoping sum:

\[
\sum_{k=r}^{n}\binom kr
=\binom{n+1}{r+1}-\binom r{r+1}.
\]

Since \(\binom r{r+1}=0\), we obtain the hockey-stick formula.

## 8. Vandermonde's identity

Let \(A,B\) be two disjoint sets with \(m,n\) elements respectively. The number of ways to choose \(r\) elements from the union \(A\cup B\) is:

\[
\binom{m+n}{r}.
\]

We can also classify by the number of elements chosen from \(A\).

If we choose \(k\) elements from \(A\), we must choose \(r-k\) elements from \(B\). The number of ways is:

\[
\binom mk\binom n{r-k}.
\]

Summing all possibilities:

\[
\boxed{
\binom{m+n}{r}
=\sum_{k=0}^{r}\binom mk\binom n{r-k}.
}
\]

Under the convention that binomial coefficients equal 0 outside the valid range, the formula still holds when \(k>m\) or \(r-k>n\).

### 8.1. Example

There are two disjoint groups of people, the first group has 4 people and the second group has 3 people. The number of ways to choose 3 people from the total of 7 people is:

\[
\binom73=35.
\]

Classifying by the number of people chosen from the first group:

\[
\begin{aligned}
\binom73
&=\binom40\binom33
+\binom41\binom32\\
&\quad+\binom42\binom31
+\binom43\binom30\\
&=1+12+18+4\\
&=35.
\end{aligned}
\]

### 8.2. Proof by binomial expansion

We have:

\[
(1+x)^m(1+x)^n=(1+x)^{m+n}.
\]

Expanding the two factors on the left-hand side:

\[
\left(\sum_{k=0}^{m}\binom mkx^k\right)
\left(\sum_{j=0}^{n}\binom njx^j\right).
\]

The coefficient of \(x^r\) in the product is:

\[
\sum_{k=0}^{r}\binom mk\binom n{r-k}.
\]

The coefficient of \(x^r\) on the right-hand side is \(\binom{m+n}{r}\). Comparing coefficients yields Vandermonde's identity.

## 9. Sum of squares of binomial coefficients

An important formula is:

\[
\boxed{
\sum_{k=0}^{n}\binom nk^2=\binom{2n}{n}.
}
\]

### 9.1. Proof by splitting a set into two parts

Let \(A,B\) be two disjoint sets, each having \(n\) elements. The union \(A\cup B\) has \(2n\) elements.

We want to choose \(n\) elements from the union. There are:

\[
\binom{2n}{n}
\]

ways.

Classify by the number of elements chosen from \(A\). If \(k\) elements are chosen from \(A\), we must choose \(n-k\) elements from \(B\). The number of ways is:

\[
\binom nk\binom n{n-k}.
\]

By symmetry:

\[
\binom n{n-k}=\binom nk.
\]

Thus the number of ways in this case is \(\binom nk^2\). Summing over all \(k\):

\[
\binom{2n}{n}
=\sum_{k=0}^{n}\binom nk^2.
\]

### 9.2. Example

For \(n=3\), row 3 is \(1,3,3,1\). Sum of squares:

\[
1^2+3^2+3^2+1^2=20.
\]

On the other hand:

\[
\binom63=20.
\]

Both sides are equal.

## 10. Adjacent-entry identity

Two binomial coefficients in the same row and in two consecutive columns satisfy the relation:

\[
\boxed{
\binom n{k+1}
=\binom nk\frac{n-k}{k+1}
}
\]

for \(0\leq k<n\).

Proof from the factorial formula:

\[
\begin{aligned}
\frac{\binom n{k+1}}{\binom nk}
&=
\frac{n!}{(k+1)!(n-k-1)!}
\cdot
\frac{k!(n-k)!}{n!}\\
&=\frac{n-k}{k+1}.
\end{aligned}
\]

Therefore:

\[
\binom n{k+1}
=\binom nk\frac{n-k}{k+1}.
\]

This formula allows generating consecutive entries in a row without having to recompute two large factorials at every column.

For example, row 6 starts with:

\[
\binom60=1.
\]

From there:

\[
\binom61=1\cdot\frac61=6,
\]

\[
\binom62=6\cdot\frac52=15,
\]

\[
\binom63=15\cdot\frac43=20.
\]

The remaining entries are obtained by symmetry:

\[
1,6,15,20,15,6,1.
\]

In integer implementation, multiplication and division must be performed in a way that avoids floating-point error; the final expression is always an integer, but intermediate divisions must be handled carefully.

## 11. Binomial theorem

The binomial theorem relates binomial coefficients to expanding powers of a sum of two terms:

\[
\boxed{
(x+y)^n
=\sum_{k=0}^{n}\binom nk x^{n-k}y^k.
}
\]

For example:

\[
(x+y)^3=x^3+3x^2y+3xy^2+y^3.
\]

The coefficients \(1,3,3,1\) are row 3 of Pascal's triangle.

### 11.1. Explanation by choosing factors

Write:

\[
(x+y)^n=(x+y)(x+y)\cdots(x+y)
\]

with \(n\) factors.

When expanding, each term is formed by choosing \(x\) or \(y\) from each factor.

To obtain the monomial \(x^{n-k}y^k\), we must choose \(y\) from exactly \(k\) of the \(n\) factors, and choose \(x\) from the remaining factors.

The number of ways to choose positions for the \(k\) letters \(y\) is:

\[
\binom nk.
\]

Therefore the coefficient of \(x^{n-k}y^k\) is \(\binom nk\).

### 11.2. Expansion example

For \(n=4\):

\[
\begin{aligned}
(x+y)^4
&=\binom40x^4+\binom41x^3y
+\binom42x^2y^2\\
&\quad+\binom43xy^3+\binom44y^4\\
&=x^4+4x^3y+6x^2y^2+4xy^3+y^4.
\end{aligned}
\]

The coefficient of each monomial is read directly from row 4 of Pascal's triangle.

### 11.3. Some corollaries

Substitute \(x=1,y=1\):

\[
\sum_{k=0}^{n}\binom nk=2^n.
\]

Substitute \(x=1,y=-1\):

\[
\sum_{k=0}^{n}(-1)^k\binom nk=0
\quad(n\geq1).
\]

Substitute \(x=1,y=t\):

\[
(1+t)^n=\sum_{k=0}^{n}\binom nk t^k.
\]

Differentiating with respect to \(t\) and setting \(t=1\) gives the weighted sum:

\[
\sum_{k=0}^{n}k\binom nk=n2^{n-1}.
\]

The identities of the previous sections are therefore all connected to the same expansion.

## 12. Generating Pascal's triangle algorithmically

Pascal's triangle can be constructed directly from the recurrence rule, without computing factorials.

### 12.1. Algorithm to generate all rows

For each row \(n\):

- Set the first and last entries to 1.
- For each interior column \(k\), add the two entries above:
  \[
  P[n][k]=P[n-1][k-1]+P[n-1][k].
  \]

Pseudocode:

~~~text
pascalTriangle(N):
    triangle = [[1]]

    for n = 1 to N:
        previous = triangle[n - 1]
        current = array of length n + 1

        current[0] = 1
        current[n] = 1

        for k = 1 to n - 1:
            current[k] = previous[k - 1] + previous[k]

        append current to triangle

    return triangle
~~~

The algorithm generates rows from 0 to \(N\).

### 12.2. Python implementation

~~~python
def pascal_triangle(n):
    triangle = [[1]]

    for row_index in range(1, n + 1):
        previous = triangle[-1]
        current = [1]

        for column in range(1, row_index):
            current.append(
                previous[column - 1] + previous[column]
            )

        current.append(1)
        triangle.append(current)

    return triangle


for row in pascal_triangle(5):
    print(row)
~~~

Output:

~~~text
[1]
[1, 1]
[1, 2, 1]
[1, 3, 3, 1]
[1, 4, 6, 4, 1]
[1, 5, 10, 10, 5, 1]
~~~

### 12.3. Complexity analysis

Row \(n\) has \(n+1\) entries. To generate all rows from 0 to \(N\), the total number of entries computed is:

\[
1+2+\cdots+(N+1)
=\frac{(N+1)(N+2)}2.
\]

Therefore:

- Time to perform additions is \(O(N^2)\).
- Space to store the entire triangle is \(O(N^2)\).

This is an analysis in terms of the number of arithmetic operations. Binomial coefficients can be very large, so if arbitrary-length integers are used, the actual cost of each addition also depends on the number of bits of the stored numbers.

### 12.4. Storing only one row

If only row \(N\) is needed, there is no need to keep the entire triangle. One can update an array in decreasing column order:

~~~python
def pascal_row(n):
    row = [1]

    for i in range(1, n + 1):
        row.append(1)

        for j in range(i - 1, 0, -1):
            row[j] += row[j - 1]

    return row


print(pascal_row(5))
~~~

Output:

~~~text
[1, 5, 10, 10, 5, 1]
~~~

One must update from right to left. If updated from left to right, a newly updated value can be reused in the same pass, breaking Pascal's formula.

This approach uses \(O(N)\) memory cells and \(O(N^2)\) additions to generate row \(N\).

## 13. Choosing how to prove combinatorial identities

An equality between expressions containing binomial coefficients can be proved in several ways. Choosing an appropriate method makes the solution clearer and less error-prone.

### 13.1. Algebraic proof

Use the factorial formula:

\[
\binom nk=\frac{n!}{k!(n-k)!}.
\]

This method is suitable when the expression has few binomial coefficients and can be simplified directly.

For example, proving symmetry:

\[
\binom nk=\binom n{n-k}.
\]

### 13.2. Combinatorial proof by double counting

Identify a concrete set of objects, then count that set in two different ways.

For example:

- \(\sum_k\binom nk=2^n\): count all subsets by size or by the choice to include/exclude each element.
- \(\sum_k k\binom nk=n2^{n-1}\): count pairs consisting of a subset and a marked element in the subset.
- Vandermonde's identity: count ways to choose \(r\) elements from the union of two disjoint sets according to the number of elements taken from the first set.

This is often the most insightful proof method because each term has a clear counting interpretation.

### 13.3. Proof by binomial expansion

If the identity involves a sum of coefficients, alternating signs, or the coefficient of a power, the binomial expansion is often concise.

One can compare the coefficients of the same power in two equal expressions to deduce the identity.

### 13.4. Proof by induction

If a formula relates row \(n\) to row \(n-1\), Pascal's rule can provide a natural inductive step.

An inductive proof requires:

1. Stating the proposition to prove and the index domain.
2. Checking the base case.
3. Assuming the proposition holds at index \(n\).
4. Using the recurrence formula or algebraic manipulation to prove it at \(n+1\).
5. Concluding the proposition holds over the entire domain.

One must not skip the base case or use a coefficient outside the valid domain.

## 14. Common mistakes

**Confusing row with column.** \(\binom nk\) lies in row \(n\), column \(k\); row \(n\) has \(n+1\) entries.

**Indexing the first row as 1.** In the convention for Pascal's triangle in this lesson, the first row is row 0 and has only one entry, 1.

**Forgetting the two boundary conditions.** The recurrence formula applies only to interior columns; both ends of a row always equal 1.

**Swapping the positions of the two coefficients in Pascal's rule.** The entry \(\binom nk\) equals \(\binom{n-1}{k-1}+\binom{n-1}{k}\), i.e., the entry above-left and the entry above-right.

**Confusing combinations with k-permutations.** \(\binom nk\) counts unordered selections. If order matters, a different counting model is needed.

**Forgetting symmetry.** One can check \(\binom nk\) against \(\binom n{n-k}\). If the two values differ, there is usually a calculation or indexing error.

**Mis-adding classification cases.** In a combinatorial proof, the cases must be disjoint and cover all objects to be counted.

**Using wrong bounds in the hockey-stick identity.** For \(\sum_{k=r}^{n}\binom kr\), the result is \(\binom{n+1}{r+1}\), not \(\binom n{r+1}\).

**Forgetting disjointness in Vandermonde or inclusion–exclusion.** When classifying by the number of elements chosen from each group, one must ensure the two groups are disjoint and every choice is counted exactly once.

**Updating the Pascal array from left to right.** That causes a new entry to use an already updated value from the same row. When updating in place, one must traverse columns from right to left.

**Ignoring integer limits.** Binomial coefficients grow rapidly; fixed-width integer types can overflow when computing large rows.

## 15. Self-check exercises

**Exercise 1 — Reading Pascal's triangle.** Write row 6 of Pascal's triangle and determine \(\binom63\).

**Exercise 2 — Recurrence rule.** Use Pascal's rule to compute \(\binom72\) from two coefficients in row 6.

**Exercise 3 — Symmetry.** Prove using the factorial formula that \(\binom n{k}=\binom n{n-k}\).

**Exercise 4 — Row sum.** Compute the sum of coefficients in row 7 without adding each entry individually.

**Exercise 5 — Alternating sum.** Compute:

\[
\sum_{k=0}^{6}(-1)^k\binom6k.
\]

Explain using the binomial expansion.

**Exercise 6 — Number of even and odd subsets.** A set has 5 elements. How many subsets have even size and how many subsets have odd size?

**Exercise 7 — Weighted sum.** Compute:

\[
\sum_{k=0}^{5}k\binom5k.
\]

**Exercise 8 — Hockey-stick.** Compute:

\[
\binom22+\binom32+\binom42+\binom52+\binom62.
\]

Use the hockey-stick identity to verify.

**Exercise 9 — Vandermonde.** A set consists of two disjoint groups with 5 and 4 elements. Write the sum representing the number of ways to choose 3 elements from the union of the two groups, classified by the number of elements taken from the first group.

**Exercise 10 — Sum of squares.** Express:

\[
\sum_{k=0}^{4}\binom4k^2
\]

as a single binomial coefficient.

**Exercise 11 — Binomial expansion.** Expand \((x+2y)^4\) using row 4 of Pascal's triangle.

**Exercise 12 — Algorithm.** Why, when updating a Pascal row in an array in place, must indices be traversed from right to left? What can happen if traversed from left to right?

**Answer hints:**

1. Row 6 is \(1,6,15,20,15,6,1\), so \(\binom63=20\).
2. \(\binom72=\binom61+\binom62=6+15=21\).
3. From the factorial formula, \(\binom n{n-k}=n!/((n-k)!k!)=\binom nk\).
4. The sum of row 7 is \(2^7=128\).
5. Equals \((1-1)^6=0\).
6. The total number of even subsets equals the total number of odd subsets, each type \(2^{5-1}=16\).
7. Equals \(5\cdot2^4=80\).
8. Equals \(\binom73=35\).
9. \(\binom50\binom43+\binom51\binom42+\binom52\binom41+\binom53\binom40=\binom93=84\).
10. Equals \(\binom84=70\).
11. \((x+2y)^4=x^4+8x^3y+24x^2y^2+32xy^3+16y^4\).
12. Traverse from right to left so that the two values from the previous row have not been overwritten. If traversed from left to right, the newly updated left element can be reused, causing coefficients to be added repeatedly in the same pass.

## 16. Learning conclusion

Pascal's triangle is constructed from two boundary conditions equal to 1 and the recurrence rule:

\[
\binom nk=\binom{n-1}{k-1}+\binom{n-1}{k}.
\]

This rule has a natural combinatorial proof: split the subsets to be chosen into cases that contain or do not contain a fixed element. The rows of the triangle are symmetric because taking the complement creates a bijection between subsets of size \(k\) and size \(n-k\).

From Pascal's triangle and the binomial theorem, we obtain many identities: row sum \(2^n\), alternating sum, weighted sum, hockey-stick identity, Vandermonde's identity, and sum of squares of binomial coefficients. Each formula can be explained by an appropriate counting argument or by algebraic expansion.

In computer science, these identities support analyzing numbers of configurations, counting subsets, partitioning groups, designing combinatorial algorithms, and verifying programs that generate binomial coefficients. When using a formula, clearly determine the index domain, boundary cases, and why the counting cases form a complete partition.
