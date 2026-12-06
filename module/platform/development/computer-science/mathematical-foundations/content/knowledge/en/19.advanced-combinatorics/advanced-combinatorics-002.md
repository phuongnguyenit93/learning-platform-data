# Binomial theorem and binomial coefficients

When expanding `(x+y)^n`, terms appear in a very regular pattern: the coefficients are `1`, `n`, `C(n,2)`, ..., `1` respectively. These coefficients are called **binomial coefficients**. They count the number of ways to choose a subset of elements from a finite set, and simultaneously determine the coefficient of each term in the expansion of a power of a sum of two expressions.

The **binomial theorem** turns a power involving many multiplications into a finite sum with a direct formula. This result connects algebra with combinatorics: the same number `C(n,k)` both counts the number of subsets of size k and tells us how many ways there are to choose k factors from which to take y when expanding the product of n factors `(x+y)`.

This lesson belongs to the **Advanced Combinatorics** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. This knowledge supports counting configurations, finding coefficients of polynomials, proving combinatorial identities, and modeling the number of cases in algorithms.

After this lesson, you will be able to:

- Define and compute the binomial coefficient `C(n,k)`.
- Use Pascal's triangle and the recurrence formula to compute binomial coefficients.
- State and prove the binomial theorem for non-negative integer exponents.
- Expand a binomial and find the coefficient of a specific monomial.
- Use fundamental identities of binomial coefficients.
- Apply the binomial theorem to counting problems, binomial probability, and algorithm analysis.

## 1. What is a binomial coefficient?

For a non-negative integer n and an integer k satisfying `0≤k≤n`, the **binomial coefficient** is defined as:

\[
\boxed{\binom nk=\frac{n!}{k!(n-k)!}.}
\]

The notation `n!` is the factorial of n:

\[
n!=n(n-1)(n-2)\cdots2\cdot1,
\qquad 0!=1.
\]

The binomial coefficient `C(n,k)` counts the number of ways to choose a subset of k elements from a set of n distinct elements, without regard to order and without repetition.

For example, the number of ways to choose 2 people from 5 people is:

\[
\binom52=\frac{5!}{2!3!}=10.
\]

Each group of two people is counted only once; the group An–Bình is the same as Bình–An.

### Some special cases

For non-negative n:

\[
\binom n0=1,\qquad \binom nn=1,
\]

because there is only one way to choose the empty set or to choose all n elements. In addition:

\[
\binom n1=n,\qquad \binom n{n-1}=n.
\]

According to the extended convention commonly used in recurrence formulas, we set:

\[
\binom nk=0\quad\text{when }k<0\text{ or }k>n.
\]

This convention allows Pascal's formula to be written more concisely without having to separate every boundary case.

## 2. Symmetry property of binomial coefficients

From the factorial formula:

\[
\binom nk
=\frac{n!}{k!(n-k)!}
=\frac{n!}{(n-k)!k!}
=\binom n{n-k}.
\]

Therefore:

\[
\boxed{\binom nk=\binom n{n-k}.}
\]

The combinatorial meaning is also very intuitive: choosing k elements to put into the group is equivalent to choosing `n−k` elements to leave outside the group. The two actions determine the same subset.

For example:

\[
\binom{10}{3}=\binom{10}{7}=120.
\]

When computing, we often use `k=min(k,n−k)` to reduce the number of multiplications in the formula.

## 3. Pascal's formula

Binomial coefficients satisfy **Pascal's identity**:

\[
\boxed{\binom nk=\binom{n-1}{k-1}+\binom{n-1}{k}}
\]

with `n≥1` and the convention that coefficients outside the valid domain equal 0.

### Proof by classifying subsets

Consider a set with n elements and choose a special element a. To choose a subset of k elements, there are two mutually exclusive cases:

1. **Containing a:** a is already chosen, so we must choose `k−1` elements from the remaining `n−1` elements. There are `C(n−1,k−1)` ways.
2. **Not containing a:** choose all k elements from the remaining `n−1` elements. There are `C(n−1,k)` ways.

The two cases cover all subsets of size k and are disjoint. By the addition rule:

\[
\binom nk=\binom{n-1}{k-1}+\binom{n-1}{k}.
\]

### Pascal's triangle

We can use Pascal's formula to construct the rows of binomial coefficients. Both ends of each row equal 1; each interior number equals the sum of the two numbers directly above it.

```text
n = 0:                 1
n = 1:               1   1
n = 2:             1   2   1
n = 3:           1   3   3   1
n = 4:         1   4   6   4   1
n = 5:       1   5  10  10   5   1
n = 6:     1   6  15  20  15   6   1
```

Row n contains the coefficients:

\[
\binom n0,\binom n1,\ldots,\binom nn.
\]

For example, row n=5 is `1,5,10,10,5,1`, so:

\[
(x+y)^5=x^5+5x^4y+10x^3y^2
+10x^2y^3+5xy^4+y^5.
\]

## 4. Binomial theorem

For two commuting variables or expressions x,y and a non-negative integer n, the **binomial theorem** states:

\[
\boxed{
(x+y)^n=\sum_{k=0}^{n}\binom nk x^{n-k}y^k.
}
\]

Writing the expansion term by term:

\[
\begin{aligned}
(x+y)^n={}&\binom n0x^n
+\binom n1x^{n-1}y\\
&+\binom n2x^{n-2}y^2+\cdots\\
&+\binom n{n-1}xy^{n-1}+\binom nny^n.
\end{aligned}
\]

In the k-th term:

- The coefficient is `C(n,k)`.
- The exponent of x is `n−k`.
- The exponent of y is k.
- The sum of the two exponents always equals n.

Since k runs from 0 to n, the expansion has exactly `n+1` terms before like terms can be combined.

### Example: expanding `(x+2y)^4`

Applying the theorem:

\[
(x+2y)^4=\sum_{k=0}^{4}\binom4k x^{4-k}(2y)^k.
\]

Computing each term:

\[
\begin{aligned}
(x+2y)^4={}&x^4+4x^3(2y)+6x^2(2y)^2\\
&+4x(2y)^3+(2y)^4\\
={}&x^4+8x^3y+24x^2y^2\\
&+32xy^3+16y^4.
\end{aligned}
\]

Notice that the coefficients 4, 6, 4 come from row n=4 of Pascal's triangle; the coefficient 2 in `2y` is further raised to the power k.

### Example: expansion with a minus sign

For `(2x−3y)^4`, view the expression as `(2x+(-3y))^4`:

\[
\begin{aligned}
(2x-3y)^4={}&(2x)^4+4(2x)^3(-3y)\\
&+6(2x)^2(-3y)^2+4(2x)(-3y)^3\\
&+(-3y)^4\\
={}&16x^4-96x^3y+216x^2y^2\\
&-216xy^3+81y^4.
\end{aligned}
\]

The sign of a term depends on the power k of `−3y`: even k gives a positive sign, odd k gives a negative sign.

## 5. Proof of the binomial theorem by counting

We have:

\[
(x+y)^n=(x+y)(x+y)\cdots(x+y)
\]

consisting of n identical factors.

When expanding the product, each term is formed by choosing x or y from each factor. To form the monomial:

\[
x^{n-k}y^k,
\]

we must choose y from exactly k factors and choose x from the remaining `n−k` factors.

The number of ways to choose k factors out of n factors from which to take y is:

\[
\binom nk.
\]

Each choice produces the same monomial `x^(n−k)y^k`. Therefore the coefficient of this monomial is `C(n,k)`. Summing all possibilities from k=0 to k=n, we obtain:

\[
(x+y)^n=\sum_{k=0}^{n}\binom nkx^{n-k}y^k.
\]

This is a combinatorial proof: the binomial coefficient appears because it counts the number of ways to choose which factors contribute y.

## 6. Proof of the binomial theorem by induction

We can also prove the formula by induction on n.

### Base case

For `n=0`:

\[
(x+y)^0=1.
\]

The right-hand side also equals:

\[
\sum_{k=0}^{0}\binom0k x^{0-k}y^k=1.
\]

Thus the formula holds for n=0.

### Inductive step

Suppose the formula holds for n:

\[
(x+y)^n=\sum_{k=0}^{n}\binom nkx^{n-k}y^k.
\]

Multiply both sides by `(x+y)`:

\[
\begin{aligned}
(x+y)^{n+1}
&=(x+y)\sum_{k=0}^{n}\binom nkx^{n-k}y^k\\
&=\sum_{k=0}^{n}\binom nkx^{n+1-k}y^k\\
&\quad+\sum_{k=0}^{n}\binom nkx^{n-k}y^{k+1}.
\end{aligned}
\]

Re-index the second sum by setting `j=k+1`, then combine terms with the same power:

\[
\begin{aligned}
(x+y)^{n+1}
={}&x^{n+1}+y^{n+1}\\
&+\sum_{k=1}^{n}
\left(\binom nk+\binom n{k-1}\right)
x^{n+1-k}y^k.
\end{aligned}
\]

By Pascal's formula:

\[
\binom nk+\binom n{k-1}=\binom{n+1}{k}.
\]

The two boundary terms also have coefficient 1, equal to `C(n+1,0)` and `C(n+1,n+1)`. Therefore:

\[
(x+y)^{n+1}
=\sum_{k=0}^{n+1}\binom{n+1}{k}x^{n+1-k}y^k.
\]

The inductive step is complete. By the principle of mathematical induction, the theorem holds for every non-negative integer n.

## 7. Finding the coefficient of a monomial

The binomial theorem gives the coefficient directly without expanding the entire expression.

In:

\[
(ax+by)^n,
\]

the general term is:

\[
\binom nk(ax)^{n-k}(by)^k
=\binom nk a^{n-k}b^k x^{n-k}y^k.
\]

Therefore, the coefficient of `x^(n−k)y^k` is:

\[
\boxed{\binom nk a^{n-k}b^k.}
\]

If we need to find the coefficient of `x^r y^s`, first check `r+s=n`. If the sum of exponents does not equal n, that monomial does not appear in the degree-n binomial expansion.

### Example: coefficient of `x³y²` in `(x+2y)^5`

We have `n=5`, the exponent of y is `k=2`, so the coefficient is:

\[
\binom52\cdot1^{3}\cdot2^2
=10\cdot4=40.
\]

Thus the required coefficient is 40.

### Example: coefficient of `x²` in `(3x+2)^4`

To get `x²`, we choose two factors contributing `3x`, meaning k for the exponent of the constant 2 is 2:

\[
\binom42(3x)^2 2^2
=6\cdot9\cdot4\,x^2
=216x^2.
\]

The coefficient of `x²` is 216.

### Example: coefficient of `x⁴y³` in `(2x−y)^7`

Here the sum of exponents is `4+3=7`, matching the degree of the binomial. The exponent of `−y` is 3:

\[
\binom73(2x)^4(-y)^3
=35\cdot16\cdot(-1)x^4y^3.
\]

The coefficient is `−560`.

## 8. Important identities

The binomial theorem produces many useful identities by substituting specific values for x and y.

### Sum of coefficients in a row

Set `x=1`, `y=1`:

\[
2^n=(1+1)^n
=\sum_{k=0}^{n}\binom nk.
\]

Therefore:

\[
\boxed{\sum_{k=0}^{n}\binom nk=2^n.}
\]

Combinatorial meaning: an n-element set has `2ⁿ` subsets, because each element is either chosen or not chosen.

### Alternating sum

Set `x=1`, `y=−1`:

\[
0=(1-1)^n
=\sum_{k=0}^{n}(-1)^k\binom nk
\]

for `n≥1`. Therefore:

\[
\boxed{\sum_{k=0}^{n}(-1)^k\binom nk=0\quad(n\ge1).}
\]

This result also states that the sum of coefficients at even positions equals the sum of coefficients at odd positions in row n of Pascal's triangle.

### Sum weighted by k

Differentiate both sides of:

\[
(1+x)^n=\sum_{k=0}^{n}\binom nkx^k
\]

with respect to x:

\[
n(1+x)^{n-1}
=\sum_{k=1}^{n}k\binom nkx^{k-1}.
\]

Set `x=1`:

\[
\boxed{\sum_{k=0}^{n}k\binom nk=n2^{n-1}}
\]

for `n≥1`. The formula counts the total number of pairs `(S,a)`, where S is a subset of an n-element set and a is a marked element belonging to S: there are n choices for a and `2^(n−1)` ways to choose the remaining elements.

### Vandermonde's identity

For non-negative integers r,s and k, we have:

\[
\boxed{
\sum_{j=0}^{k}\binom rj\binom s{k-j}
=\binom{r+s}{k}.
}
\]

If an index lies outside the valid range, the corresponding binomial coefficient equals 0 by the stated convention.

Proof by counting: there are two disjoint sets, one with r elements and one with s elements. To choose k elements from their union, we choose j elements from the first set and `k−j` elements from the second set. Summing over all j gives the left-hand side. Choosing k elements directly from the total of `r+s` elements gives the right-hand side. The two ways count the same set of objects.

## 9. Binomial coefficients in counting subsets and case partitioning

Since `C(n,k)` counts the number of subsets of size k, we can classify all subsets by the number of elements chosen:

\[
\sum_{k=0}^{n}\binom nk=2^n.
\]

For example, a set of 4 elements has:

- 1 subset of size 0.
- 4 subsets of size 1.
- 6 subsets of size 2.
- 4 subsets of size 3.
- 1 subset of size 4.

The total is `1+4+6+4+1=16=2⁴` subsets.

This is an example of **case partitioning**: every subset belongs to exactly one group according to its size. The groups are disjoint and cover the entire power set.

### Counting subsets of even and odd size

For `n≥1`, the number of subsets of even size equals the number of subsets of odd size. From the alternating sum:

\[
\sum_{k\text{ even}}\binom nk
-\sum_{k\text{ odd}}\binom nk=0.
\]

Combining with the total number of all subsets being `2ⁿ`, we deduce that each type has:

\[
2^{n-1}
\]

subsets. One can pair each subset not containing a fixed element a with the set obtained by adding a; this pairing flips the parity of the size and forms a bijection between the two groups.

## 10. Applications in binomial probability

Suppose n independent trials are performed, each trial having two outcomes: success with probability p and failure with probability `1−p`. Let X be the number of successes. To have exactly k successes:

1. Choose k positions out of n trials as the success positions: there are `C(n,k)` ways.
2. For each choice, the probability of that outcome sequence is `p^k(1−p)^(n−k)`.

Since the outcome sequences are mutually exclusive, we obtain the binomial distribution:

\[
\boxed{P(X=k)=\binom nkp^k(1-p)^{n-k}.}
\]

This is a direct application of the binomial coefficient: it counts the number of positions where k successes can be placed.

For example, toss a fair coin 5 times. The probability of getting heads exactly 2 times is:

\[
P(X=2)=\binom52\left(\frac12\right)^2
\left(\frac12\right)^3
=10\cdot\frac1{32}=\frac{10}{32}=\frac5{16}.
\]

The conditions of independence and identical success probability p in each trial are important. If the trials are dependent or the success probability changes, this binomial formula no longer applies directly.

## 11. Computing binomial coefficients in programs

One can compute `C(n,k)` directly from factorials:

\[
\binom nk=\frac{n!}{k!(n-k)!}.
\]

However, computing three factorials separately can produce very large intermediate numbers. A more efficient method uses symmetry and sequential multiplication and division:

```text
binomial(n, k):
    if k < 0 or k > n:
        return 0

    k = min(k, n - k)
    result = 1

    for i = 1 to k:
        result = (result * (n - k + i)) // i

    return result
```

With exact integers, the division in each iteration is an exact integer division because after iteration i, the result equals:

\[
\binom{n-k+i}{i}.
\]

The algorithm performs O(k) arithmetic steps, with `k=min(k,n−k)`. In programming languages using fixed-width integers, the result can exceed the numeric type's range; arbitrary-precision integers or overflow checking should be used. If many coefficients in the same row are needed, Pascal's triangle can be built using dynamic programming.

### Building Pascal's triangle with dynamic programming

```text
pascalRow(n):
    C[0..n] = 0
    C[0] = 1

    for i = 1 to n:
        for k = i down to 1:
            C[k] = C[k] + C[k - 1]

    return C[0..n]
```

The inner loop runs downward so that the value `C[k−1]` still belongs to the previous row before being updated. If it runs upward on the same one-dimensional array, a newly updated value can be reused in the same row and produce an incorrect result.

## 12. Common mistakes

- **Confusing `C(n,k)` with k-permutations:** binomial coefficients count unordered groups; k-permutations count ordered sequences.
- **Forgetting the condition `0≤k≤n`:** if using the extended convention, coefficients outside the domain equal 0.
- **Swapping exponents in the general term:** for index k, the exponent of x is `n−k`, and of y is k.
- **Omitting coefficients from inner expressions:** in `(ax+by)^n`, the term includes `a^(n−k)b^k`.
- **Sign errors with subtraction binomials:** one must use `(-y)^k`, so signs alternate with k.
- **Expanding the whole expression unnecessarily to find a coefficient:** determine the exponents first, then take just the single general term.
- **Forgetting the sum of exponents:** every monomial in the expansion of `(x+y)^n` has a total exponent equal to n.
- **Confusing Pascal's row indexing:** row n has n+1 elements, starting at `C(n,0)` and ending at `C(n,n)`.
- **Using the alternating sum for n=0:** `(1−1)^0=1`; the conclusion that the alternating sum equals 0 only holds when `n≥1`.
- **Using the binomial distribution when trials are not independent:** the probability formula requires independent Bernoulli trials with the same success probability.
- **Updating the Pascal array in increasing order:** this can mistakenly use values from the current row instead of the previous row.

## 13. Procedure for solving binomial theorem problems

When encountering an expression or counting problem involving binomial coefficients, follow these steps:

1. **Identify n:** the exponent of the binomial must be a non-negative integer to use the standard finite expansion.
2. **Write the general term:** `C(n,k)x^(n−k)y^k` or `C(n,k)(ax)^(n−k)(by)^k`.
3. **Determine k:** based on the target exponent or the number of times one type of factor is chosen.
4. **Check the domain:** ensure `0≤k≤n`; if outside the domain, the coefficient is 0.
5. **Compute the coefficient:** use the factorial formula, symmetry property, or Pascal's triangle.
6. **Keep signs and inner coefficients:** properly handle coefficients of x,y and negative signs if present.
7. **Verify:** the sum of exponents of the monomial must equal n; for small expansions, cross-check against Pascal's row.

When the problem is counting subsets, classify by size k and sum `C(n,k)` over all k. When it is a probability problem, check the assumptions of independence and constant success probability before using the binomial distribution.

## 14. Self-check exercises

**Exercise 1 – Binomial coefficients.** Compute `C(8,3)`, `C(8,5)` and explain why the two results are equal.

**Exercise 2 – Pascal.** Use Pascal's formula to compute `C(7,3)` from two coefficients in row 6. Explain the meaning of the two cases in the combinatorial proof.

**Exercise 3 – Expansion.** Fully expand `(x+3y)^4` using the binomial theorem.

**Exercise 4 – Negative sign.** Expand `(2x−y)^5`. State the sign pattern of the terms.

**Exercise 5 – Finding a coefficient.** Find the coefficient of `x²y³` in `(3x+2y)^5` without expanding the entire expression.

**Exercise 6 – Sum of coefficients.** Use the binomial theorem to prove that the sum of coefficients in row n of Pascal's triangle equals `2ⁿ`.

**Exercise 7 – Alternating sum.** Prove that the sum of coefficients at even positions equals the sum of coefficients at odd positions when `n≥1`.

**Exercise 8 – Vandermonde.** Use counting to explain `Σⱼ C(r,j)C(s,k−j)=C(r+s,k)`.

**Exercise 9 – Probability.** An independent trial has success probability 0.3. Perform it 6 times; calculate the probability of having exactly 2 successes according to the binomial distribution.

**Comprehensive exercise:** A set has 10 elements. Compute the number of subsets of sizes 0, 1, 2, 3, and 10; use symmetry to simplify the calculation; prove the total number of subsets equals `2¹⁰`; then explain why the number of subsets of even size equals the number of subsets of odd size.

The binomial coefficient is both the number of ways to choose k elements from n elements and the coefficient of the term `x^(n−k)y^k` in the expansion of `(x+y)^n`. Identify the index k accurately, keep exponents and signs exact, and use Pascal's triangle or identities to compute quickly and verify results.
